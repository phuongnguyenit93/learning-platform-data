# Configuring Grouping, Update Intervals, and Repeat Intervals

In Prometheus Alertmanager, a single alert condition can materialize as multiple alert instances simultaneously. If each instance sends its own notification, on-call engineers quickly receive dozens of messages for the same incident. Alertmanager solves this with grouping and three timing parameters that control notification delivery: `group_wait`, `group_interval`, and `repeat_interval`. Proper configuration batches signals that belong together, sends updates when incident scope changes, and reminds responders while an issue remains unresolved.

This lesson explains how to choose group keys, distinguish the three intervals, configure them across routes, predict delivery timing, test behavior, and tune settings based on user impact and on-call team capacity.

## 1. What Is an Alert Group?

Prometheus sends alert instances to Alertmanager with labels such as `alertname`, `service`, `environment`, `severity`, `region`, and `team`. Alertmanager evaluates its route tree to determine the receiver and grouping policy. Alerts routed through the same branch that share identical values for all labels listed in `group_by` are merged into a single alert group.

For example, 30 instances of `HighErrorRate` across 30 pods sharing `checkout-api`, `prod`, and `ap-southeast-1` can produce a single consolidated notification. The responder sees one incident group listing the affected instances rather than 30 identical pages.

Grouping only batches notifications; it does not merge alert rule states, alter Prometheus evaluation conditions, or stop individual alerts from firing. Each alert instance retains its own labels, annotations, start timestamp, and state.

## 2. Choosing the Group Key (`group_by`)

`group_by` is the list of labels defining the boundaries of a group. Alerts sharing matching values for those labels are grouped together within the same route. Choose labels reflecting a unit that one person or team can investigate and resolve together.

A common choice:

```yaml
group_by: [alertname, service, environment, team, region]
```

These labels keep condition types, services, environments, owning teams, and affected regions distinct. However, no single list fits every system:

- **`alertname`:** keeps different symptom types separate when they require different instructions or actions. Omitting it merges different alert types into one notification.
- **`service`:** avoids mixing incidents from unrelated services.
- **`environment`:** keeps production alerts separate from staging or development.
- **`team`:** useful when ownership differs; requires standardized values and consistent routing.
- **`region`:** essential when regions can fail independently or require separate failovers.
- **`cluster`, `namespace`, `route`, or `component`:** include only if responders actually triage along that dimension and its values have controlled cardinality.

Do not include every label in `group_by`. Grouping by `pod`, `instance`, `container_id`, or high-churn dimensions turns nearly every alert into its own group, defeating grouping. Conversely, grouping solely by `service` can lump together incidents in two independent regions or business flows that need separate actions.

If different severities require different priorities, recipients, or handling, ensure routes separate them or include `severity` in an appropriate group key. Inspect both the route tree and the grouping key together; `group_by` alone does not predict the final receiver.

### The special `...` setting

In Alertmanager, `group_by: ['...']` instructs Alertmanager to group by all labels. Because alert instances almost always differ in at least one label, this effectively disables grouping and increases notification volume. Use it only when you intentionally want one notification per alert instance; normally, list a small set of meaningful labels.

## 3. Distinguishing the Three Timing Parameters

The three parameters serve distinct roles:

| Parameter | Controls | When does it take effect? |
|---|---|---|
| `group_wait` | Wait before sending the first notification of a new group | When a group is newly created |
| `group_interval` | Wait before sending updates for a previously notified group | When new alerts join or group state changes requiring notification |
| `repeat_interval` | Wait before resending an already-delivered notification while alerts remain firing | When the group has no new changes yet still contains unresolved alerts |

### `group_wait`: batching alerts that arrive close together

When a new group appears, Alertmanager waits `group_wait` before dispatching the initial notification. This pause gives related alerts time to arrive and merge into the same notification. It also avoids paging immediately if a brief glitch self-recovers.

If every alert in the group resolves before `group_wait` expires, Alertmanager may skip sending the initial firing notification for that group. Consequently, setting `group_wait` too long slows detection for critical incidents; setting it too short produces multiple fragmented notifications as an outage unfolds.

### `group_interval`: updating an already-notified group

After the initial notification, if new alerts join the group or group state changes require notice, `group_interval` governs how long Alertmanager waits before sending the next update. This batches closely spaced updates into one delivery.

`group_interval` also sets the cadence at which Alertmanager checks `repeat_interval` resends. Therefore, actual reminder timing aligns to group evaluation ticks; choosing a large `group_interval` can delay both new updates and reminders past expectations.

### `repeat_interval`: reminding while an incident persists

`repeat_interval` is how long Alertmanager waits after a successful notification before resending for alerts that are still firing. It reminds responders that an incident remains unresolved; it is not the alert rule evaluation interval.

Repeats are evaluated on `group_interval` ticks, so actual resend times may round up to the next group check. Pick `repeat_interval` as a clean multiple of `group_interval` so reminder schedules stay predictable. If `repeat_interval` exceeds Alertmanager's data retention window, it can be bounded by retention limits; verify environment retention settings.

## 4. Illustrative Timeline

Suppose a route uses:

```yaml
group_wait: 30s
group_interval: 5m
repeat_interval: 1h
```

Illustrative sequence:

```text
00:00  Alert A fires; new group created
00:10  Alert B matching the same group arrives
00:30  Initial notification sent containing A and B
02:00  Alert C matching the same group arrives
05:30  Update notification may be sent containing A, B, and C
06:00  Alert B resolves; group now holds A and C
10:30  Update notification may be sent reflecting changed group state
~1h after last successful send
       If group still has firing alerts and no new updates, reminder sent
```

This timeline illustrates the general mechanism only. Exact timestamps depend on when Alertmanager receives alerts, matched route, successful delivery status, group evaluation schedule, and whether alerts resolve or change mid-wait. Verify behavior using tests and notification logs on your deployed version.

## 5. Configuring at Root and Child Routes

These three parameters live inside the route tree. Child routes inherit settings from their parent unless overridden. This lets you set global defaults and customize specific branches for critical pages, warnings, or services with distinct requirements.

Example:

```yaml
route:
  receiver: default-team
  group_by: [alertname, service, environment, team, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="critical"
        - environment="prod"
      receiver: production-pager
      group_wait: 10s
      group_interval: 1m
      repeat_interval: 30m

    - matchers:
        - severity="warning"
      receiver: team-chat
      group_wait: 1m
      group_interval: 10m
      repeat_interval: 6h

receivers:
  - name: default-team
    webhook_configs:
      - url: "https://notify.example.invalid/default"
  - name: production-pager
    webhook_configs:
      - url: "https://notify.example.invalid/pager"
  - name: team-chat
    webhook_configs:
      - url: "https://notify.example.invalid/chat"
```

`.invalid` URLs are illustrative placeholders—never use them in production. Replace them with real endpoints and configure authentication, TLS, timeouts, retries, and secret management per organizational policy. This example also assumes receivers are defined and the route tree is validated against your running Alertmanager version.

Here, production critical alerts use a short `group_wait` to reduce page latency and a shorter `repeat_interval` for timely reminders. Warnings batch longer and repeat less frequently to cut noise. These numbers are starting points; tune them based on SLOs, responder turnaround, and the cost of missed notifications.

## 6. Choosing Values Based on Impact

Never copy one set of timers blindly to every alert. Consider:

- **Urgency:** does the incident block users from completing critical business flows?
- **Blast radius velocity:** can a failure spread across instances or regions within seconds?
- **Self-healing likelihood:** do transient glitches or deployment rollouts trigger short-lived alerts?
- **Investigation time:** how long does the on-call team need to diagnose and act?
- **Incident persistence:** if an alert is still firing an hour later, does the responder need a reminder?
- **Notification capacity:** does the team operate across shifts, time zones, or multiple paging channels?

Starting points for discussion:

| Alert category | `group_wait` | `group_interval` | `repeat_interval` |
|---|---:|---:|---:|
| Critical production requiring rapid response | 5–15 seconds | 1–2 minutes | 15–30 minutes |
| Production warning needing noise batching | 30–60 seconds | 5–10 minutes | 2–6 hours |
| Informational or non-paging alert | 1–2 minutes | 10–15 minutes | 6–24 hours or per policy |

These are not mandatory defaults. A system experiencing brief yet high-impact outages needs low `group_wait`; a slow-moving capacity alert can tolerate longer waits. Repeating too often causes fatigue; repeating too rarely leaves lingering incidents forgotten. Once an on-call team acknowledges and is actively mitigating an issue, inhibition, time-bounded silences, or dedicated update policies can reduce repeated reminders while keeping the firing state and incident open.

## 7. Designing Grouping Around Action

Choose group keys by asking: "If these alerts fire together, can the responder investigate and resolve them as a single unit of work?"

Examples:

| Group key | Behavior | When appropriate | Risk |
|---|---|---|---|
| `[alertname, service, environment, region]` | Batches instances of one alert type within one service and region | Regional incidents with a single owning team | Add `team` if ownership differs |
| `[alertname, service, environment, team]` | Batches by service and team, potentially across regions | Centralized responder with identical action across regions | Can obscure individual regions unless labels appear in message body |
| `[service, environment]` | Merges different alert types for the same service | Only when tied to one incident and shared response workflow | Mixes alerts with unrelated causes or severities |
| `[...]` | Nearly every label set forms a separate group | Cases requiring individual per-instance notices | High notification volume, loses grouping benefit |

Do not group by a dimension solely because a dashboard slices by it. Dashboards often need finer breakdowns; alert groups must balance context against actionability.

Notification templates should display `.GroupLabels` to show why alerts were grouped, `.CommonLabels` for shared labels, and `.Alerts` so responders can inspect individual instances. If the group key omits `region`, the template should still display each alert's `region` when multiple regions appear in the same group.

## 8. Relationship to Inhibition, Silences, and Alert State

Grouping, inhibition, and silences solve distinct problems:

- **Grouping:** merges related alerts into a single notification.
- **Inhibition:** suppresses notifications for child/symptom alerts when a root-cause source alert in the same scope is firing.
- **Silence:** temporarily mutes notifications for alerts matching specific matchers with a documented reason and owner.

Never use `repeat_interval` as a substitute for inhibition or silences. If a parent alert indicates an entire region lost connectivity, inhibition cuts duplicate child pages. For scheduled maintenance, a time-bounded silence with an explicit reason is appropriate. Alerts still continue firing while inhibited or silenced; these mechanisms govern notifications only.

Similarly, do not stretch `group_wait` or `group_interval` excessively just to hide noise. Fix the root cause of excessive alerts, clean up labels or expressions, and align grouping to incidents.

## 9. Testing Configuration and Behavior

Before deploying, verify both static configuration and live notification flows:

1. **Syntax check:** run `amtool check-config` on the Alertmanager configuration; confirm routes, receivers, and durations are valid.
2. **Inheritance check:** confirm child routes inherit or override the exact intended parameters.
3. **New group check:** trigger multiple alerts in the same group within `group_wait`; verify the first notification batches them.
4. **Early resolve check:** resolve alerts before `group_wait` expires; confirm behavior matches policy.
5. **New alert arrival check:** add an alert to an already-notified group; verify an update goes out on `group_interval`.
6. **Reminder check:** keep an alert firing with no changes; measure resend timing against `repeat_interval` and group ticks.
7. **Group split check:** vary a label included in `group_by`; verify separate groups form as intended.
8. **Multi-receiver route check:** verify critical and warning alerts reach their separate channels with their distinct timers.
9. **Slow or failing provider check:** verify retries, timeouts, and delivery states neither drop alerts nor cause storms.
10. **Post-resolve check:** verify resolved notifications are sent per config and reminders stop once no firing alerts remain in the group.

Prometheus rule tests (`promtool test rules`) verify rule firing/resolved conditions; they do not replace testing grouping and notification behavior in Alertmanager. Use staging or a test receiver to inspect timestamps, group labels, notification logs, and actual delivery to endpoints.

### Scenario test table

| Scenario | Expectation |
|---|---|
| Multiple instances, same service, region, alertname | One group notification listing multiple alerts |
| One alert in a different region | Separate group if `region` is in `group_by` |
| New alert joins notified group | Update sent per `group_interval` |
| Alert stays firing with no changes | Reminder sent per `repeat_interval` and group ticks |
| Alert resolves before first notification | Initial firing notification may be skipped for that group |
| Child route overrides timers | Child branch uses its overridden values |

## 10. Monitoring Grouping and Repeat Quality

After deployment, track:

- Notification count per incident and per service.
- Ratio of alerts batched into groups vs. standalone alert instances.
- Latency from alert firing to first notification.
- Latency from group change to update notification.
- Reminder count before an incident is acknowledged or resolved.
- Duplicate notification rate, missed notifications, and unacknowledged escalations.
- Responder feedback on whether groups accurately capture root cause and scope.

If notification counts fall yet responders miss independent incidents, grouping is too broad. If notification counts nearly match raw alert instance counts, grouping may be too narrow or relies on high-cardinality labels. If reminders pile up without driving action, revisit `repeat_interval`, escalation policies, and acknowledgement workflows.

## 11. Common Configuration Mistakes

- **Confusing the three timers:** using `group_wait` to delay all updates or `repeat_interval` to control rule evaluation cadence.
- **`group_wait` too long:** critical pages arrive late or brief outages resolve before any initial notice is sent.
- **`group_interval` too long:** new alerts or significant group changes are not delivered promptly.
- **`repeat_interval` too short:** responders get nagged repeatedly without useful updates.
- **`repeat_interval` too long:** lingering incidents receive no reminders and risk being forgotten.
- **Grouping by all labels:** nearly every alert instance forms its own group.
- **Grouping too broadly:** different regions, teams, or incident types get lumped together.
- **Ignoring route inheritance:** child routes unintentionally inherit defaults or override timers incorrectly.
- **Ignoring retention:** reminder intervals exceed data retention and behave unexpectedly.
- **Validating syntax only:** valid YAML still sends notifications to the wrong recipients or at the wrong times.

## 12. Checklist Before Deployment

- [ ] `group_by` includes only labels meaningful for a single unit of operational action.
- [ ] `alertname`, `service`, `environment`, `team`, and `region` align with response boundaries.
- [ ] Instance IDs or high-cardinality labels are excluded from `group_by` unless explicitly justified.
- [ ] `group_wait` balances urgency against batching related alerts.
- [ ] `group_interval` is short enough for important updates without creating notification storms.
- [ ] `repeat_interval` gives useful reminders to responders.
- [ ] Child routes inherit or override settings cleanly as designed.
- [ ] `repeat_interval` is evaluated alongside `group_interval` ticks and retention.
- [ ] Inhibition and silences are used properly with tight scope and duration.
- [ ] Notification templates display group labels and individual alert instances clearly.
- [ ] `amtool check-config` and staging tests pass.
- [ ] Measured timings for initial delivery, updates, reminders, and resolution.

## Conclusion

`group_by` determines which alerts batch together; `group_wait` sets the wait before the first notification; `group_interval` governs update cadence for notified groups; `repeat_interval` sends reminders while alerts remain firing. Choose group keys around a shared unit of action, tune timers to impact severity, and test routes live. When these three intervals are configured deliberately, Alertmanager cuts duplicate noise while ensuring critical updates reach the right responders.
