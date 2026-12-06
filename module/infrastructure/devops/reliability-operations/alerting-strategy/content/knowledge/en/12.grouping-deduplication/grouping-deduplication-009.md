# Managing New Members, Resolved Members, and Existing Groups

Alertmanager does not just bundle alerts into a single initial notification. Throughout an incident, alert instances can appear, change state, or resolve at different times. A group may have already sent a notification while continuing to receive new members; some members may resolve while others remain firing. Without understanding this lifecycle, the on-call team can easily receive too many notifications, miss critical updates, or mistakenly believe an entire incident is over when only one member alert recovered.

In `DEVOPS_ALERTING_STRATEGY`, grouping and deduplication must help recipients track an incident over time. This lesson focuses on how Alertmanager creates and maintains notification groups, how new members join, how resolved members leave, how existing groups are handled, and how to test changes across the notification lifecycle.

## 1. Distinguishing Alert Instance and Notification Group

An **alert instance** is a specific alert identified by its alert name and label set. For example, `HighErrorRate` for the `checkout` service in the Singapore region is one instance; the same alert in another region is a different instance because its labels differ.

A **notification group** is a collection of alerts bundled by Alertmanager according to a route and the labels in `group_by`. A group can contain one or more alert instances, and its membership can change as an incident unfolds.

Example of two alert instances:

```text
HighErrorRate{
  service="checkout",
  region="ap-southeast-1",
  instance="checkout-01"
}

HighErrorRate{
  service="checkout",
  region="ap-southeast-1",
  instance="checkout-02"
}
```

If the route uses:

```yaml
group_by: [alertname, service, region]
```

both instances above belong to the same notification group because they share `alertname`, `service`, and `region`. The `instance` label still differentiates each alert within the group without creating separate groups.

If `instance` is added to `group_by`, each replica can create its own notification group. The on-call engineer receives more notifications even though all replicas may be impacted by a single service-level outage.

## 2. Group Keys and Grouping Labels

Alertmanager uses the route together with the labels selected in `group_by` to identify a notification group. Choosing labels is therefore a decision about how operations wants to view an incident.

For example:

```yaml
route:
  receiver: operations-chat
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

With this configuration, alerts sharing the same name, service, environment, and region are grouped together within the same route. Labels such as `pod`, `instance`, `container`, or `endpoint` can differ across members without splitting the group.

Select `group_by` based on action scope:

- Keep `service` if the service-owning team handles alerts together.
- Keep `region` if regional errors need separate investigation or routing.
- Keep `environment` so production and staging do not mix.
- Keep `alertname` if different alert types require separate notifications.
- Keep `cluster`, `route_group`, or `tenant_tier` only when those dimensions change the owner or action.

Do not put labels that vary per request, timestamp, or exception message into the group key. If those labels are used to identify alert instances, every new value creates a separate member and bloats the notification group.

## 3. Lifecycle of a Notification Group

A group typically passes through the following stages:

1. **Non-existent:** no firing alert currently matches the route and grouping label set.
2. **Created:** the first alert fires and arrives at Alertmanager; the group begins waiting `group_wait` before the initial notification.
3. **Collecting initial members:** related alerts arriving during the wait window can be added to the same group.
4. **Notified:** the first notification is sent to the receiver.
5. **Active:** new alerts can join, existing alerts can update annotations or state, and members can resolve.
6. **Updated or repeated:** Alertmanager sends a notification when the group changes according to `group_interval`, or sends a reminder per `repeat_interval` while firing alerts remain.
7. **No firing members left:** all alerts in the group have resolved or expired. If the receiver supports and enables resolved notifications, a recovery notification may be sent; the group then becomes inactive and can be cleaned up from tracked state.

This is an operational model for understanding notifications, not a guarantee that every receiver renders every transition identically. Exact delivery timing also depends on rule evaluation cycles, alert updates, receiver settings, and channel delivery reliability.

## 4. New Members Joining a Waiting Group

When the first alert fires, Alertmanager starts `group_wait`. If another alert matching the same route and grouping label values appears within this window, it is added to the group before the first notification is sent.

Timeline example:

| Time | Event | Outcome |
|---|---|---|
| 10:00:00 | `HighErrorRate` on pod A fires | Creates group and starts `group_wait: 30s` |
| 10:00:12 | Same alert on pod B fires, same service/region | Pod B joins the waiting group |
| 10:00:30 | `group_wait` expires | First notification can summarize both pod A and pod B |

Collecting members during the wait window avoids sending one notification for pod A followed immediately by another notification for pod B when both belong to the same incident.

If a new member arrives after the first notification has been sent, the group does not return to the initial wait state. The new alert is added to the existing group, and the change is typically sent in the next update cycle according to `group_interval`.

## 5. New Members Joining an Already-Notified Group

Suppose the `checkout/production/ap-southeast-1` group sent a notification at 10:00. At 10:03, a new alert from pod C with matching grouping labels starts firing.

Alertmanager treats this as a change to the existing group. An update notification is sent on the `group_interval` schedule rather than creating a brand-new group just because `instance` differs. Templates should display both the firing member count and the new or relevant members so the on-call engineer sees the expanding scope.

Example update content:

```text
[UPDATE] Checkout error rate — ap-southeast-1

Alert group is still active.
Firing: 3 instances (previously: 2)
New member: checkout-03
Impact: HTTP 5xx 7.8% over 5 minutes
Action: continue investigating payment gateway dependency.
Runbook: /runbooks/checkout/high-error-rate
```

Alertmanager does not inherently track which pod is "new" in an incident sense unless the template stores or computes the diff. The example above illustrates desired output; to identify exact new members, a chat bot or incident management system may need to compare the current notification against previously received state. At a minimum, templates can list all firing alerts and the current member count.

## 6. Resolved Members While the Group Is Still Firing

Member alerts do not necessarily end at the same time. If pod A recovers while pod B keeps failing, the group remains active because firing members still exist.

Example:

| Time | Pod A | Pod B | Group State |
|---|---|---|---|
| 10:00 | Firing | Firing | Active, 2 firing |
| 10:08 | Resolved | Firing | Active, 1 firing and 1 resolved in update if sent |
| 10:15 | Resolved | Resolved | No firing members remaining |

An intermediate update notification can report that pod A recovered while pod B still needs attention. Never phrase this as "service has recovered" when only one member or one replica resolved.

Templates can display counts and separate statuses:

```gotemplate
Firing: {{ len .Alerts.Firing }}
Resolved: {{ len .Alerts.Resolved }}
{{ range .Alerts.Firing }}
- Failing: {{ .Labels.instance }} — {{ .Annotations.summary }}
{{ end }}
{{ range .Alerts.Resolved }}
- Recovered: {{ .Labels.instance }} — {{ .Annotations.summary }}
{{ end }}
```

`.Alerts.Firing` and `.Alerts.Resolved` reflect the notification group contents at send time. Do not treat the resolved list inside a single notification as a complete historical log of every member that ever belonged to the group; notification logs and incident systems are the proper place for long-term history.

## 7. When All Members Resolve

Once every alert in the group resolves, the group has no firing members left. Alertmanager can send a resolved notification if the corresponding receiver supports and enables `send_resolved`.

Webhook receiver example:

```yaml
receivers:
  - name: operations-webhook
    webhook_configs:
      - url: "https://notify.example/alertmanager"
        send_resolved: true
```

`send_resolved` is configured per integration. Confirm that your actual receiver supports this field and check the default behavior in your running version. If disabled or unsupported by the integration, recipients will not receive a recovery message even though the alert state ended in Alertmanager.

When sending a resolved notice, the content should state clearly:

- Which group or incident recovered.
- Which member alerts resolved, if provided by the receiver.
- Recovery time or the time resolution was recorded.
- Whether any firing members remain.
- Whether follow-up work remains on the ticket or incident.

Resolved alerts do not automatically mean an incident is closed. The incident commander may still need to verify SLI stability, confirm data recovery, and file root-cause remediation tickets.

## 8. `group_wait`, `group_interval`, and `repeat_interval` Across the Lifecycle

Three timers control different lifecycle phases:

| Setting | When Applied | Effect |
|---|---|---|
| `group_wait` | New group is created | Waits for related members to appear before the first notification |
| `group_interval` | Group has already notified and has reportable changes | Throttles when updates are sent for an existing group |
| `repeat_interval` | Group has been notified and still has firing alerts | Sends reminders if the group remains unresolved |

Example:

```yaml
route:
  receiver: operations-chat
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

With this configuration, a new group waits 30 seconds before the first notification. Afterward, if a new member joins or members change state, updates are throttled on a 5-minute cycle. If the group remains firing with no reportable changes, notifications repeat every 4 hours.

`repeat_interval` is typically aligned with `group_interval` evaluation cycles, so actual send times may be slightly later than the configured value. Furthermore, increasing `group_wait` does not replace `for` in Prometheus: `for` governs how long an alert condition must hold before firing, whereas `group_wait` begins after Alertmanager receives the alert.

## 9. Deduplication and Grouping Are Not the Same Task

These two mechanisms are related yet distinct:

- **Deduplication:** limits resending the same notification state when no reportable change exists, based on alert/group identity and the notification log.
- **Grouping:** combines multiple alert instances sharing a route and group labels into the same notification.

Grouping does not delete alert instances and does not merge metric data. Deduplication does not automatically bundle different alerts into one group. If a single incident unintentionally produces alerts with differing labels, Alertmanager may still treat them as separate members.

For example, `request_id` or timestamps inside alert labels alter fingerprints on every request. Nearly identical alerts then fail to deduplicate as expected, and notification groups can bloat with too many members. Keep alert labels stable, using only labels needed for scope, severity, and routing.

Alertmanager's notification log helps manage notification resends; HA configuration and notification state must follow the documentation for your running version. Never treat grouping/deduplication as a fix for high cardinality in Prometheus.

## 10. When Does an Alert Create a New Group?

An alert can create a new group if it traverses a different route or has a different value on any label chosen in `group_by`. For example:

- Different `service`: usually requires a separate group due to different owners.
- Different `region`: requires a separate group if regional actions are independent.
- Different `environment`: production and staging should not mix.
- Different `alertname`: different failure types may require different content or workflows.
- Route changes: different receivers or route branches can place alerts into different groups.

Changing `group_by` can cause existing groups to split or merge under the new configuration. Before deploying, predict how notification group counts and recipients will change. Test on staging or a limited route to observe behavior.

Do not omit a label from `group_by` just to reduce notification counts if that label distinguishes owners or actions. If you bundle multiple regions into one group, templates must clearly report each region and its state.

## 11. How Inhibition and Silences Affect Groups

Inhibition and silences govern notification delivery; they do not delete members from alert state simply because notifications are suppressed.

- **Inhibition:** suppresses notifications for secondary alerts when a source alert meets conditions and relevant labels match. Secondary alerts still exist and can keep firing.
- **Silence:** temporarily mutes notifications for alerts matching matchers during a specified period. Alerts retain state and remain visible in the UI.
- **Resolved:** the alert genuinely terminates according to the state sent to Alertmanager; this is a member lifecycle transition.

For example, a region connectivity loss alert can inhibit service-level alerts in the same region to prevent a storm of secondary notices. If the source alert resolves, secondary alerts that are still firing may begin notifying again per rules. Therefore, never treat a suppressed notification as proof that a member resolved.

Silences require an owner, reason, and expiration. Once a silence expires, alerts still firing can notify again per state and notification schedule. Test the scenario where a silence expires while a group remains active.

## 12. Templates That Accurately Reflect Group State

A template should display shared data at the top, followed by firing and resolved members. Example:

```gotemplate
{{ define "ops.group.lifecycle" -}}
{{ if eq .Status "firing" }}[FIRING]{{ else }}[RESOLVED]{{ end }}
{{ .CommonLabels.alertname }}

Service: {{ .CommonLabels.service }}
Environment: {{ .CommonLabels.environment }}
Region: {{ .CommonLabels.region }}

Firing members: {{ len .Alerts.Firing }}
{{ range .Alerts.Firing }}
- {{ .Labels.instance }}: {{ .Annotations.summary }}
{{ end }}

Resolved members: {{ len .Alerts.Resolved }}
{{ range .Alerts.Resolved }}
- {{ .Labels.instance }}: {{ .Annotations.summary }}
{{ end }}

{{ if .CommonAnnotations.runbook }}
Runbook: {{ .CommonAnnotations.runbook }}
{{ end }}
{{ end }}
```

This example assumes the group shares `alertname`, `service`, `environment`, and `region`. If any of those labels is not shared across all members, `.CommonLabels` will not include it; templates must iterate over individual alerts to display exact values. Likewise, an annotation is only common when every alert in the group has identical text. Do not access `.CommonAnnotations.runbook` without checking existence if a receiver can receive groups spanning multiple runbooks.

For large groups, avoid printing hundreds of lines. Display counts, a few representative members, and a link to the detailed view. Keep content readable on mobile screens.

## 13. Full Configuration Example for Group Lifecycle

The example below groups alerts by service, environment, and region; separates `page` and `warning` to different receivers; and enables resolved notifications on webhooks:

```yaml
route:
  receiver: operations-chat
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: oncall-webhook
      group_wait: 10s
      repeat_interval: 30m
    - matchers:
        - severity="warning"
      receiver: operations-chat

receivers:
  - name: operations-chat
    webhook_configs:
      - url: "https://notify.example/operations"
        send_resolved: true

  - name: oncall-webhook
    webhook_configs:
      - url: "https://notify.example/oncall"
        send_resolved: true
```

URLs in the example are illustrative placeholders. Production requires environment-specific endpoints, authentication, retries, timeouts, and secret protection. Actual receiver configuration must be verified against your Alertmanager version.

With this setup, alerts sharing `alertname`, `service`, `environment`, and `region` on a route join the same group. Pages use a shorter initial wait than warnings to reduce notification latency; new members in existing groups are updated per the matching route's `group_interval`. Resolved notifications are sent if the integration accepts and supports them.

## 14. Scenarios to Test

Test the group lifecycle using synthetic alert data or a staging environment:

1. **Single member:** first alert fires, creates a group, and sends a notification after `group_wait`.
2. **Multiple members within `group_wait`:** second alert arrives before the wait expires; first notification includes both.
3. **New member after first notification:** new alert shares group labels; group updates per `group_interval` without unexpectedly creating an independent group.
4. **Different region:** alert in another region creates a separate group when `region` is in `group_by`.
5. **One member resolves:** group still has firing members; update message does not declare the entire service recovered.
6. **All members resolve:** receiver with `send_resolved` enabled receives completion notice; incident status updates per workflow.
7. **Receiver does not send resolved:** confirm operators still have a way to see resolution in the UI or incident system.
8. **New members in active group:** verify template reflects accurate counts and current state.
9. **Repeat notification:** group stays firing without changes; reminds per `repeat_interval`.
10. **Silence expires:** alerts still firing are handled again per notification policy.
11. **Inhibition lifted:** secondary alerts still firing can notify; not confused with resolved state.
12. **`group_by` or route change:** verify groups split/merge and new receivers receive the right alerts.
13. **Volatile alert labels:** confirm request ID/timestamp do not generate multiple fingerprints and bloat groups.
14. **Alertmanager HA:** verify replicas send notifications per cluster config without unintended duplicate sends.

During testing, record a timeline capturing alert firing/resolved times, group creation time, initial notification, updates, repeats, and resolved notifications. Compare observed timings against configuration to catch delays or duplicate sends.

## 15. Common Mistakes

- **Adding `instance` to `group_by` too early:** every replica creates a separate notification despite a single service-level outage.
- **Omitting `region` when owners act per region:** regions merge together, obscuring impact scope.
- **Assuming new alerts always notify immediately:** new members in an already-notified group typically wait for the next `group_interval` update.
- **Treating one resolved member as the entire group resolved:** other members may still be firing.
- **Forgetting to enable `send_resolved`:** recipients see no recovery notice on the receiver even though the alert ended.
- **Using `.CommonLabels` for non-common values:** templates render blank or misleading context when a group spans multiple values.
- **Confusing inhibition with resolved:** suppressed notifications do not mean alerts have ended.
- **Using grouping to fix cardinality:** groups only organize notifications; they do not remove series or source alert instances.
- **Not testing route/`group_by` changes:** configuration edits can split or merge groups and generate new notifications.
- **Not storing incident history:** notifications are ephemeral snapshots; incident/ticket systems are needed to retain timelines and long-term decisions.

## 16. Pre-Release Checklist

For every route and notification group, confirm:

- Are alert instances identified by a stable and meaningful label set?
- Does `group_by` reflect the right owner and action scope?
- Are new alerts arriving during `group_wait` bundled into the first notification?
- Are new alerts arriving after the first notification updated per `group_interval`?
- Are resolved members displayed separately while the group remains firing?
- When all members resolve, do receivers send and process the completion notice?
- Is `send_resolved` configured properly for each integration?
- Does `repeat_interval` match severity and acknowledgment workflows?
- Are grouping, deduplication, inhibition, and silences clearly distinguished?
- Do templates handle `.CommonLabels`, `.CommonAnnotations`, `.Alerts.Firing`, and `.Alerts.Resolved` safely?
- Have route or `group_by` changes been tested for group count and recipient impact?
- Has the notification timeline been verified against actual receiver behavior?

Managing new members, resolved members, and existing groups ensures notifications accurately reflect how an incident unfolds. When group identity stays stable, new members update in a controlled manner, resolved members are reported accurately, and receivers emit clear resolution states, the on-call team can follow an incident across multiple transitions without drowning in fragmented messages or mistakenly assuming a service has fully recovered.
