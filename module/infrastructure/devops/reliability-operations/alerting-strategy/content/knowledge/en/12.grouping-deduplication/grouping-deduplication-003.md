# Configuring Group Wait and Group Update Intervals

In **DEVOPS_ALERTING_STRATEGY**, grouping combines multiple related alerts into a single actionable notification. Two key Alertmanager parameters are `group_wait` and `group_interval`: `group_wait` delays the first notification so alerts from the same incident have time to arrive and be grouped together; `group_interval` determines the wait period before sending an update for a group that has already been notified. Proper configuration reduces how often the on-call engineer is woken up while keeping updates timely as the incident scope changes.

These two parameters only control notification timing. They do not change alert firing conditions, do not replace `for` or `keep_firing_for`, and do not determine severity. To choose the right values, you must understand how groups are formed, when the first notification is sent, and which changes require immediate notification.

## 1. How Does Grouping Work?

An alert typically carries multiple labels such as `alertname`, `service`, `cluster`, `region`, `instance`, `severity`, and `team`. Alertmanager uses the labels specified in `group_by` to build notification groups.

Example configuration:

```yaml
route:
  receiver: platform-oncall
  group_by: [alertname, service, cluster]
```

Alerts with the same `alertname`, `service`, and `cluster` values are placed into the same group, even if they differ in `instance` or other labels omitted from `group_by`.

Suppose the following three alerts are emitted:

| Alert | alertname | service | cluster | instance | Group |
|---|---|---|---|---|---|
| A | High5xxRate | checkout | prod-a | pod-1 | checkout/prod-a/High5xxRate |
| B | High5xxRate | checkout | prod-a | pod-2 | checkout/prod-a/High5xxRate |
| C | High5xxRate | checkout | prod-b | pod-3 | checkout/prod-b/High5xxRate |

Alerts A and B belong to the same group; C belongs to a different group because the cluster differs. The on-call engineer receives one notification for the `prod-a` group instead of two separate notifications for each pod.

Grouping does not delete individual alerts. Each alert retains its own fingerprint and state; the group notification lists firing or resolved alerts according to the receiver configuration. This reduces message volume while preserving details for investigation.

## 2. Choose `group_by` Before Choosing Timing

`group_wait` and `group_interval` are only meaningful when group boundaries are designed properly. If a group is too broad, one notification can mix unrelated incidents. If a group is too narrow, the on-call engineer still receives too many notifications.

Label selection principles:

- **`alertname`:** generally helps group instances sharing the same symptom type; omitting this label can combine multiple different alert types into one group.
- **`service`:** helps group alerts belonging to the same service and route them to the owning team.
- **`cluster` or `region`:** preserves deployment scope if incidents in different regions must be handled separately.
- **`severity`:** add to `group_by` if P1 and P3 require separate notifications, priorities, and receiving channels.
- **`instance` or `pod`:** add only when the on-call engineer must handle each instance individually; otherwise, this label typically fragments groups.
- **`team`:** useful when the same `alertname` can belong to multiple owning teams.

Do not place continuously changing values such as request ID, timestamp, trace ID, or metric values into labels. Volatile labels alter fingerprints and group keys, creating many tiny groups and weakening deduplication. Place variable data in annotations for display inside notifications.

If you want each alert sent separately, Alertmanager supports `group_by: ['...']` to group by all labels. This usually defeats the benefit of grouping and should only be used when recipients truly need each alert independently.

## 3. `group_wait`: Wait Time Before the First Notification

`group_wait` is the duration Alertmanager waits after a new group is created before sending the first notification. The purpose is to allow related alerts arriving close together to be combined into the same notification.

For example:

- At 10:00:00, the first `High5xxRate` alert for `checkout/prod-a` arrives at Alertmanager and creates a new group.
- `group_wait` is configured to 30 seconds.
- At 10:00:12, a similar alert from a second pod arrives with the same group key.
- At 10:00:20, a latency alert for the same service arrives; if it shares the same group key per configuration, it is also added to the group.
- At 10:00:30, Alertmanager sends the first notification containing all alerts grouped so far.

Without this wait window, the first alert could send a notification immediately, and subsequent alerts would trigger extra notifications or updates moments later. `group_wait` creates a short buffer to collect signals from the same incident wave.

### Choosing `group_wait`

- Use a short value for P1 pages when every second counts or the first alert alone is sufficient to begin action.
- Use a slightly longer value when multiple related alerts typically appear seconds apart and bundling them improves diagnosis.
- Do not set it too long if the on-call engineer needs a fast response; this time adds directly to the latency from when the alert reaches Alertmanager to the first notification.
- Account for telemetry propagation time, rule evaluation intervals, and routing latency before choosing.

An important caveat: if an alert resolves before `group_wait` expires, Alertmanager may not send any notification for that group. Therefore, do not use a long `group_wait` for alerts where the initial notification is the only evidence on-call needs for a brief yet severe outage.

## 4. `group_interval`: Wait Period Before Sending Group Updates

Once a group's first notification has been sent, subsequent changes within the group do not necessarily trigger an immediate notification. `group_interval` is the wait period before Alertmanager sends an update notification for that group.

For example:

- At 10:00:30, the first notification for the `checkout/prod-a` group is sent.
- At 10:01:00, a new alert from another pod with the same group key appears.
- `group_interval` is 5 minutes.
- Alertmanager waits for the group's update cycle before sending the next notification, rather than immediately sending a new message for each alert.

This wait period also applies when group contents change, such as when one alert in the group resolves while another remains firing. Update notifications let the on-call engineer see the new state without receiving a message for every minor change.

### Choosing `group_interval`

- **Short:** fast updates when incident scope grows, important alerts are added, or resolved states must be known early; in exchange, notification volume may rise.
- **Long:** batches multiple changes and reduces noise; in exchange, the on-call engineer sees new information later.
- **By severity:** P1 pages can use a short group interval; P3/P4 alerts can use a longer cycle or channel-specific policies.
- **By incident cadence:** choose so update timing matches coordination cadence and response targets.

Do not use `group_interval` to hide new alerts that require immediate routing. If alerts have different severities or belong to different teams, review routes and grouping so they are not delayed inside an inappropriate group.

## 5. Distinguishing `group_wait`, `group_interval`, and `repeat_interval`

These three parameters are frequently confused:

| Parameter | When Does It Start Counting? | Purpose | Impact |
|---|---|---|---|
| `group_wait` | When a new group is created | Batch alerts before the first notification | Delays the initial page to collect additional related alerts |
| `group_interval` | After a group notification, when a group update needs to be sent | Batch subsequent changes | Controls the latency of update notifications |
| `repeat_interval` | After the previous notification when alerts remain firing and no new updates are pending | Remind about active alerts | Sends a reminder after an interval, not a group change update |

`repeat_interval` is rounded up to the nearest multiple of `group_interval`. For example, `group_interval: 4m` and `repeat_interval: 65m` can result in a 68-minute repeat cycle. Choose a repeat interval that is a clean multiple of the group interval for predictable behavior.

Do not increase `repeat_interval` to fix overly frequent update notifications; adjust `group_interval` and `group_by` instead. Likewise, do not increase `group_interval` as a substitute for `repeat_interval`: one controls group updates, while the other controls reminders for alerts still firing.

## 6. Sample Alertmanager Configuration

The example below sets defaults for service groups and a dedicated route for page alerts:

```yaml
route:
  receiver: ops-notifications
  group_by: [alertname, service, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
  - matchers:
    - severity="page"
    receiver: oncall-pager
    group_wait: 10s
    group_interval: 2m
    repeat_interval: 30m

receivers:
- name: ops-notifications
  webhook_configs:
  - url: "https://notify.example.invalid/ops"
    send_resolved: true
- name: oncall-pager
  webhook_configs:
  - url: "https://pager.example.invalid/alerts"
    send_resolved: true
```

In this example:

- The default group waits 30 seconds before the first notification, waits 5 minutes between group updates, and repeats after 4 hours if alerts remain firing.
- The `severity="page"` route uses shorter intervals for faster paging.
- Child routes inherit `group_by` from the parent route unless overridden; timing parameters are overridden for the child route as configured.
- `send_resolved: true` instructs the receiver to send a resolution notification when alerts resolve.

This is an illustrative configuration. Replace receiver endpoints, matchers, and labels for your real environment; validate syntax using Alertmanager's config checking tool before deployment.

## 7. Reading the Timeline of a Notification Group

Suppose a group has `group_wait: 30s`, `group_interval: 4m`, and `repeat_interval: 1h`:

| Time | Event | Expected Behavior |
|---|---|---|
| 09:00:00 | Alert A creates a new group | Starts `group_wait` |
| 09:00:10 | Alert B with the same group key appears | Added to the waiting group |
| 09:00:30 | `group_wait` expires | Sends first notification containing A and B |
| 09:01:00 | Alert C in the same group appears | Records change, waits for `group_interval` |
| 09:04:30 | Next update cycle arrives | Sends update notification with C and current group state |
| 09:05:00 | Alert A resolves, B and C still firing | Records change; does not send immediately |
| 09:08:30 | Next update cycle arrives | May send notification showing A resolved and B/C firing if receiver sends resolved |
| Afterward | No changes, B/C still firing | Sends reminder per `repeat_interval` |

The timestamps in the table are an illustrative model to clarify ordering. Actual delivery times depend on when Alertmanager receives alerts, group processing cycles, alert states, retries, and receiver latency. Measure end-to-end in staging to confirm the actual schedule.

## 8. Handling Alerts Resolved While Waiting in a Group

Several edge cases should be tested explicitly:

- **Alert resolves before `group_wait` ends:** the first notification may be skipped because the group finished before being sent. For critical alerts, use a short `group_wait` and verify actual behavior.
- **One alert in the group resolves while another stays firing:** the group remains active; the update notification can include both firing and resolved lists depending on the receiver and template.
- **All alerts in the group resolve after the first notification:** Alertmanager can send a final notification reporting the group has ended if the integration enables `send_resolved`.
- **Alert resolves while silenced or inhibited:** notification suppression policies can affect whether recipients see the update. Do not assume resolved messages always bypass these mechanisms.

In notification templates, you can separate firing and resolved alerts so recipients interpret the state accurately:

```gotemplate
{{ if .Alerts.Firing }}
Active: {{ len .Alerts.Firing }} alert(s)
{{ range .Alerts.Firing }}
- {{ .Labels.alertname }} / {{ .Labels.service }}
{{ end }}
{{ end }}

{{ if .Alerts.Resolved }}
Resolved: {{ len .Alerts.Resolved }} alert(s)
{{ range .Alerts.Resolved }}
- {{ .Labels.alertname }} / {{ .Labels.service }}
{{ end }}
{{ end }}
```

Templates must be verified against real receiver payloads; never display "resolved" alone if part of the group still has firing alerts.

## 9. Keeping Grouping Stable When Routing Across Multiple Teams

Grouping applies within a route context. An alert can traverse a parent route and match a child route by severity or team. Route design must ensure alerts from the same incident are grouped at the appropriate receiver and alerts from different teams are not unintentionally combined.

Principles:

- Route by stable labels such as `team`, `service`, `severity`, or `environment`.
- Set `group_by` on the parent route for shared defaults; override on child routes only with clear justification.
- Do not group P1 and P3 into the same notification if response policies differ.
- If a single incident emits multiple alert names, consider grouping by `service`, `cluster`, and an incident label rather than `alertname` alone.
- If a child route needs to send notifications to multiple receivers, understand `continue` behavior and avoid unintended duplicate sends.

For example, `High5xxRate`, `HighLatency`, and `QueueBacklog` for `checkout` may reflect one incident. If grouping only uses `alertname`, the on-call engineer may receive three separate pages. If grouping uses `service` and `cluster`, they can be grouped together; however, ensure the alerts share the same severity and receiving team so the notification remains actionable.

## 10. Choosing Values by Severity and Service Characteristics

No single set of timings is optimal for every alert. Use the starting values below for testing, then adjust based on detection time and noise levels:

| Notification Type | Reference `group_wait` | Reference `group_interval` | Rationale |
|---|---:|---:|---|
| P1 page, high impact requiring immediate response | 5–15s | 1–2m | Minimizes page latency and critical update delay |
| P2, multiple related signals needing grouping | 20–45s | 3–5m | Balances speed with aggregated context |
| P3/P4, no off-hours response required | 1–2m or digest | 10–15m or channel policy | Reduces frequent chatter for minor changes |

These values are starting points, not mandatory standards. A crystal-clear P1 alert can use `group_wait: 0s` or a very short wait. A noisy multi-alert group may need a longer collection window, provided you verify it does not miss response targets.

When selecting values, budget total latency:

\[
T_{notify} = T_{detect} + T_{route/group} + T_{delivery}
\]

Here `T_detect` includes scrape/evaluation and `for` duration; `T_route/group` includes `group_wait` for the first notification or `group_interval` for updates; `T_delivery` is the time the provider takes to deliver the notification to the recipient. This is a time-budgeting model, not an exact formula for every path.

If the P1 goal is for on-call to receive a page within 1 minute, do not check `group_wait` alone. Measure detection time, rule evaluation, Alertmanager, webhook/pager delivery, and the receiving device.

## 11. Common Configuration Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| `group_wait` too long | Initial page arrives late; brief alerts may resolve before sending | Shorten for high severity, verify actual timeline |
| `group_wait` too short | Multiple back-to-back notifications for the same incident wave | Increase slightly if related alerts usually arrive close together |
| `group_interval` too short | Group updates too frequent, causing responder noise | Increase interval or improve grouping/labels |
| `group_interval` too long | New alerts or resolved states are reported late | Shorten for critical routes or split routes |
| Unnecessary grouping by `instance` | One service outage creates many per-pod groups | Drop volatile labels from `group_by` unless separate handling is needed |
| Group too broad | Alerts with different severities/teams mixed into one notification | Add splitting labels or design separate routes |
| Using `repeat_interval` to control updates | Group changes are not reported promptly | Use `group_interval` for updates and repeat for reminders |
| Adding request ID to labels | Group key/fingerprint changes constantly | Move volatile data to annotations |

## 12. Testing Group Wait and Update Intervals

Before enabling configuration in production, test the following scenarios:

- [ ] First alert creates a group and notification is sent after `group_wait` as expected.
- [ ] Alerts with the same group key arriving within `group_wait` are bundled into the first notification.
- [ ] Alerts with a different group key create separate groups and hit the right route.
- [ ] New alerts in an already-notified group are updated per `group_interval`.
- [ ] One alert resolving while another fires is accurately reflected in the update notification.
- [ ] Alerts resolving before `group_wait` expires behave according to paging policy.
- [ ] All alerts in a group resolving produces a resolution notice if the receiver enables `send_resolved`.
- [ ] `repeat_interval` repeats on schedule and is an appropriate multiple of `group_interval`.
- [ ] Child routes inherit or override grouping/timing as intended.
- [ ] Silences/inhibition do not inadvertently mask critical alerts without an alternative path.
- [ ] Receiver channels have retry/fallback and log delivery failures.
- [ ] End-to-end latency from alert firing to actual arrival on the on-call device is measured.

You can generate synthetic alerts with matching and differing labels to verify group keys. Test staggered arrival times, arrivals after the first notification, partial resolves, and full-group resolves. Record the timeline to compare against the configured `group_wait` and `group_interval`.

## 13. Post-Deployment Monitoring and Tuning

Evaluate grouping effectiveness using these metrics:

- **First notification latency:** time from when Alertmanager receives the first alert to the first notification.
- **Group update latency:** time from a group change to the update notification.
- **Notifications per incident:** average number of notifications per incident.
- **Group size:** number of alerts per group and their actual relevance.
- **Missed/late page:** incidents requiring paging that were delayed by `group_wait`, `group_interval`, or overly broad grouping.
- **Duplicate notification rate:** repeated notifications for the same group state with no new information.
- **Resolved update delay:** time from alert resolution until recipients receive the resolution update.

If notification counts remain high, review labels and group keys before increasing all wait timers. If pages arrive late, identify whether the latency comes from detection, `group_wait`, `group_interval`, or delivery. If group notifications are hard to parse, narrow grouping or improve templates to separate firing/resolved and show scope.

Good `group_wait` and `group_interval` settings balance speed and context. `group_wait` gives related alerts a chance to appear before the first notification; `group_interval` batches subsequent changes into controlled updates. When group keys accurately reflect incidents and timers align with severity, on-call engineers receive fewer duplicate notifications while staying promptly informed as situations evolve.
