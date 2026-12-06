# Avoiding Grouping by Volatile Labels That Fragment Notifications

An outage can cause multiple instances, pods, or workers to emit alerts together. If Alertmanager groups by labels whose values change continuously, each distinct value can create its own notification group. Instead of receiving one notification for a service outage, the on-call engineer receives dozens or hundreds of tiny notifications, each containing only a few alerts. This is a common source of noise in alerting systems.

In **DEVOPS_ALERTING_STRATEGY**, grouping must bundle alerts sharing the same handling context into useful notifications while preserving enough detail for investigation. This lesson explains how to choose **`group_by`**, identify volatile labels, distinguish notification grouping from alert identity and deduplication, tune delivery timings, and test to avoid creating too many tiny groups.

## 1. Distinguishing Alert Instance and Notification Group

One alert rule can generate multiple alert instances. Each instance is identified by its own label set—for example, **`alertname`**, **`service`**, **`environment`**, **`cluster`**, and **`pod`**. If multiple pods exceed the CPU threshold together, each pod can create a different instance because its **`pod`** value differs.

Alertmanager can bundle multiple instances into one notification group based on the labels declared in **`group_by`**. Those labels define notification group boundaries.

| Concept | Role | Example |
|---|---|---|
| Alert instance | A specific alert occurrence with its own label set | HighCpu on checkout, pod checkout-7f8a |
| Fingerprint | Identifier computed from an alert's label set | Changing labels can produce a different fingerprint |
| Notification group | Set of alert instances bundled into one notification | Checkout pods in the same cluster |
| Deduplication | Limits resending the same notification state/group per the notification log | Avoids resending the same message on every rule evaluation |
| Inhibition | Suppresses notifications for a target alert when a source alert and label conditions match | ServiceDown inhibits HighLatency for the same service |

Grouping does not delete or merge the identities of alert instances. If three pods create three alert instances and are grouped together, the notification group still contains three separate alerts. This reduces message volume while keeping details for investigation.

## 2. Why Volatile Labels Create Many Tiny Notifications

Alertmanager builds groups from combinations of label values in **`group_by`**. When a label included in grouping takes many distinct values, the number of notification groups can grow rapidly.

For example, 40 pods emit `HighMemory` for the `checkout` service:

| alertname | service | cluster | pod |
|---|---|---|---|
| HighMemory | checkout | prod-a | checkout-6b7c-01 |
| HighMemory | checkout | prod-a | checkout-6b7c-02 |
| HighMemory | checkout | prod-a | checkout-6b7c-03 |
| ... | ... | ... | ... |
| HighMemory | checkout | prod-a | checkout-6b7c-40 |

With this configuration:

~~~yaml
route:
  receiver: platform-oncall
  group_by: [alertname, service, cluster, pod]
~~~

**`pod`** is part of the group key. Each pod with a different value creates its own group. The on-call engineer may receive 40 notifications even though all alerts reflect one memory surge in the same service and cluster.

If the goal is one notification for the service-level outage, remove **`pod`** from **`group_by`**:

~~~yaml
route:
  receiver: platform-oncall
  group_by: [alertname, service, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Alerts sharing **`alertname`**, **`service`**, and **`cluster`** are then grouped together. The **`pod`** label can remain on each alert instance and appear inside the notification body so the on-call engineer knows which pods are affected.

This is a key point: removing a label from **`group_by`** does not strip the label from the alert. It only changes notification group boundaries; per-instance detail is preserved.

## 3. Identifying Volatile Labels

Volatile labels take many values or change frequently during an alert's lifecycle. Some labels are needed for instance-level investigation, yet are usually unsuitable for splitting service-level notification groups.

| Label | Why It Easily Creates Many Groups | Typical Proper Usage |
|---|---|---|
| **pod** | Pod names change on rollouts, autoscaling, or restarts | Keep on the alert instance; group by pod only when per-pod handling is required |
| **instance** | Each host or process has a distinct value | Use for investigation; group at service/cluster level if the same team responds |
| **container_id** | ID changes whenever a container is recreated | Avoid putting in **`group_by`** |
| **request_id** or **trace_id** | Almost every request has a unique value | Put in logs/traces or controlled annotations, not as grouping labels |
| **user_id** or **session_id** | Can have massive cardinality and sensitive data | Never use as a grouping label; avoid placing in alert labels |
| Dynamic **path** | Resource IDs in URLs turn every path into a distinct value | Use route templates such as `/orders/{order_id}` |
| **version** | Changes on every new release deployment | Group by version only if distinguishing rollouts is needed; otherwise keep in alert details |
| **error_message** | Error text can embed variable data | Put in logs or annotations, not as a group key |

Not every multi-valued label is bad. **`region`**, **`cluster`**, **`service`**, **`team`**, or **`severity`** can be important distinguishing dimensions when they change the owner, impact scope, or response. Identify which labels genuinely create a separate unit of work for the on-call engineer.

### Volatile Labels and Cardinality

Cardinality is the number of distinct label-value combinations that can appear. **`request_id`** can have millions of values, whereas **`environment`** usually has only a handful. Putting high-cardinality labels into alert labels can create huge numbers of alert instances; putting them into **`group_by`** can also create huge numbers of notification groups.

These two issues are related but distinct:

- Dynamic labels in alert identity increase alert instance counts and create churn, even if omitted from **`group_by`**.
- Dynamic labels in **`group_by`** split alert instances into excessive notification groups, even if each instance has a stable identity.

Therefore, merely removing a label from **`group_by`** reduces notification counts without fixing the creation of millions of alert instances if the dynamic label remains on the alert itself. Fix both PromQL/label design and grouping.

## 4. Choosing `group_by` by Unit of Action

Start by asking: at what unit does the recipient handle alerts? That may be service, cluster, region, team, or a business flow. The labels in **`group_by`** should represent that boundary.

| Handling Unit | Suggested Grouping | When Appropriate |
|---|---|---|
| Service in a cluster | [alertname, service, cluster] | Multiple instances reflect a single service issue |
| Service by region | [alertname, service, region] | Each region can have independent outages or mitigations |
| Owning team | [alertname, team, environment] | A team receives a group of alerts sharing type and environment |
| Journey/route | [alertname, service, route] | Routes have different owners or investigation paths |
| Individual instance | [alertname, service, instance] | Each host/instance requires an independent responder |

A common production grouping retains **`alertname`**, **`service`**, **`environment`**, and **`cluster`**. If two different teams receive the same alert type, add **`team`** to avoid mixing work across owners. If `severity` leads to different receivers or response flows, ensure routing/grouping does not bundle different response tiers into one notification.

Example:

~~~yaml
route:
  receiver: default-notifications
  group_by:
    - alertname
    - service
    - environment
    - cluster
    - team
    - severity
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Do not add every available label to **`group_by`**. Each added label can split an existing group into smaller ones. Add a label only when differing values change the owner, action, severity, or handling scope.

### Balancing Overly Broad vs. Overly Narrow Groups

Overly broad grouping can mix unrelated issues into one notification. For instance, grouping solely by **`severity`** mixes alerts across many services and teams, making ownership unclear.

Overly narrow grouping creates too many notifications. For example, adding **`pod`**, **`instance`**, **`container_id`**, or **`request_id`** to the group key can turn every instance or request into its own group.

The goal is to group alerts the recipient can handle together while preserving dimensions needed to keep impact scope visible.

## 5. Do Not Accidentally Use `group_by: ['...']`

Alertmanager supports the special value **`...`** in **`group_by`**, meaning group by all labels. This configuration effectively disables aggregation because any label difference creates a distinct group key.

Example:

~~~yaml
route:
  receiver: default-notifications
  group_by: ['...']
~~~

If an alert carries **`pod`**, **`instance`**, **`version`**, or another dynamic label, every value participates in the group key. This usually runs counter to bundling related alerts into one notification.

Use **`['...']`** only when you genuinely want every label combination to form its own notification group and have evaluated the notification load. For normal operations, explicitly declare the stable labels to group on.

## 6. Preserving Instance Details Inside Grouped Notifications

When omitting **`pod`** or **`instance`** from **`group_by`**, the on-call engineer still needs to know which instances are failing. Keep those labels on each alert instance and use a notification template to list member alerts.

Example alert rule:

~~~yaml
groups:
  - name: service-resource-alerts
    rules:
      - alert: HighMemory
        expr: process_resident_memory_bytes > 1.5e9
        for: 5m
        labels:
          service: checkout
          environment: production
          team: commerce-platform
          severity: ticket
        annotations:
          summary: "High process memory on {{ $labels.instance }}"
          description: "Instance {{ $labels.instance }} is exceeding memory threshold."
          runbook_url: "https://runbooks.example/services/memory"
~~~

If the resulting metric contains **`instance`** or **`pod`**, that label stays on each alert instance. Alertmanager can group by **`alertname`**, **`service`**, **`environment`**, and **`team`**, without grouping by **`instance`**.

A concise notification template can enumerate instances in the group:

~~~gotemplate
{{ define "group.summary" -}}
{{ .CommonLabels.alertname }} on {{ .CommonLabels.service }}
{{ end }}

{{ define "group.details" -}}
{{ range .Alerts }}
- {{ .Labels.instance }}: {{ .Annotations.summary }}
{{ end }}
{{ end }}
~~~

**.CommonLabels** holds labels shared across the group; **.Alerts** holds member alerts. If a label differs across members, it will not necessarily appear in **.CommonLabels**, yet it can still be read from **.Labels** on each alert.

For very large groups, avoid printing hundreds of instance lines in a single message. Show the alert count, a few leading examples, and a dashboard link to view all members. This keeps messages readable while still enabling investigation.

## 7. Tuning `group_wait`, `group_interval`, and `repeat_interval`

Grouping determines which alerts share a group. Timing parameters decide when initial notifications, updates, and reminders are sent.

| Parameter | Role | If Too Short | If Too Long |
|---|---|---|---|
| **group_wait** | Wait before the first notification of a new group so related alerts have time to appear | Initial message may miss alerts from the same outage arriving moments later | Delays the first notification |
| **group_interval** | Wait between update deliveries for an existing group when changes occur | Sends updates too frequently | New information arrives late |
| **repeat_interval** | Interval before reminding when a group still has unresolved alerts | Responders receive too many reminders | Long-running groups get reminded infrequently |

Example configuration:

~~~yaml
route:
  receiver: platform-oncall
  group_by: [alertname, service, environment, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

These values are examples. Critical pages may need shorter **`group_wait`**; less urgent ticket alerts can allow longer batching. Measure end-to-end time from firing condition to responder receipt to verify grouping does not delay response past targets.

**`group_wait`** cannot fix an overly granular grouping key. If **`pod`** remains in **`group_by`**, increasing **`group_wait`** merely makes each pod's group wait longer; it will not merge pods into one shared group. Fix the grouping label set first, then tune delivery timers.

## 8. Distinguishing Grouping from Deduplication

Grouping and deduplication address two different sources of noise:

- Grouping combines multiple related alert instances into one notification group.
- Deduplication prevents resending notifications for the same group/state based on notification history and alert state.
- Repeat notifications are periodic reminders sent per **`repeat_interval`** while a group still has unresolved alerts.

For example:

- 20 pods emit **`HighCpu`** for the same service and cluster: grouping bundles them into one notification group.
- One **`HighCpu`** alert stays firing across multiple rule evaluations: deduplication avoids resending the same notification on every evaluation.
- The group stays firing after 4 hours: a repeat notification can be sent per **`repeat_interval`**.

If each alert carries a different **`request_id`** and **`request_id`** is a label, requests create multiple alert instances. If **`request_id`** is also in **`group_by`**, they create multiple notification groups too. Deduplication will not automatically collapse alerts with different fingerprints into one alert. Strip inappropriate labels from alert identity and choose the right grouping key.

## 9. Grouping and Routing Must Be Consistent

Alertmanager evaluates routes to select receivers and grouping policies for matching alerts. A group should not mix alerts requiring different receivers or response policies.

For example, pages and tickets should be routed separately:

~~~yaml
route:
  receiver: default-notifications
  group_by: [alertname, service, environment, cluster, team]
  routes:
    - matchers:
        - severity="page"
      receiver: production-oncall
      group_by: [alertname, service, environment, cluster]
    - matchers:
        - severity="ticket"
      receiver: team-ticket-queue
      group_by: [alertname, service, environment, team]
~~~

This example tailors grouping to each receiver. The `page` route groups by service and cluster so on-call sees impact scope; the `ticket` route groups by service and team so the owning team manages backlog work.

When designing routes, verify:

- Alerts missing **`team`** or **`severity`** fall safely into a default receiver.
- Different teams are not merged if they require independent handling.
- Child routes inherit or override grouping policies as intended.
- Whether an alert can match multiple routes or just one depending on **`continue`**.
- Critical page notifications are not delayed by grouping policies meant for tickets.

Do not use grouping as a substitute for routing. Grouping decides which alerts appear together in one notification; routing decides where notifications go.

## 10. When Should Volatile Labels Stay in `group_by`?

Instance-level grouping is sometimes intentional. For example:

- Each database node is managed by a different team.
- Each region has its own failover procedure.
- Each cluster sits in a distinct security or operational boundary.
- The alert requires direct action on the exact host, and a multi-host group would cause confusion.

In these cases, `instance`/`region`/`cluster` may belong in **`group_by`**. Even then, evaluate whether a single summary notification listing all targets helps the recipient act faster.

The decision should not rest on whether a label has many or few values. It should rest on whether targets share the same owner, the same action, and the same response tier.

## 11. Process for Optimizing Grouping When Tiny Notifications Proliferate

When you notice notification groups spiking abnormally, review in this order:

1. **Measure group counts:** break down notification groups by **`alertname`**, service, receiver, and time window.
2. **Inspect group keys:** list all labels in **`group_by`** on the routes handling the alerts.
3. **Find high-cardinality labels:** check distinct values for `pod`, `instance`, `path`, `version`, or other dynamic labels.
4. **Determine the unit of action:** ask on-call whether they genuinely need a separate notification for each value.
5. **Drop unnecessary dimensions:** remove volatile labels from **`group_by`**, keeping them on individual alerts if needed for investigation.
6. **Check alert identity:** if dynamic labels still generate excessive alert instances, fix the expression or labels at the source.
7. **Preserve owner/severity boundaries:** do not merge alerts across teams or response tiers that need separate handling.
8. **Tune delivery timings:** set **`group_wait`**, **`group_interval`**, and **`repeat_interval`** after the group key is sound.
9. **Test:** emit alerts in the same group, different groups, staggered arrival times, and partial resolves.
10. **Monitor after changes:** compare notification group counts, member alert counts, page latency, and actionable alert ratios.

Do not focus solely on notification reduction. If fewer messages leave responders unable to tell which service or region is affected, grouping has become too broad.

## 12. Grouping and Deduplication Test Scenarios

A test suite should verify that related alerts are grouped, unrelated alerts remain separate, and group updates arrive on schedule.

| Scenario | Expected Result | What to Verify |
|---|---|---|
| 20 pods firing for one service/cluster | One notification group if `pod` is not in the group key | All 20 alert instances remain inside the group |
| Two different services firing together | Two separate groups if `service` is in the group key | No mixing of owners or actions |
| Same service across two clusters | Two separate groups if `cluster` requires independent handling | Infrastructure scope is preserved |
| Multiple alerts with same group key arriving within `group_wait` | One initial notification containing arriving alerts | Collection window does not unduly delay pages |
| New alert arrives after first notification | Group update sent per `group_interval` | New alert appears in the notification |
| Same state evaluated repeatedly | Not resent on every evaluation | Deduplication works |
| Group stays firing long-term | Repeated per `repeat_interval` | Reminder cadence is appropriate |
| Partial alert resolve in group | Update accurately shows remaining firing and resolved alerts per config | Does not mistakenly close the entire group |
| `pod` label changes due to rollout | Old/new instances update while service-level grouping stays stable | Does not trigger a storm of tiny groups |
| `request_id` label appears | Test catches abnormal identity/group cardinality | Request ID does not participate in grouping |
| `group_by: ['...']` enabled | Test shows many groups across full label sets | Kept only if intentionally desired |
| Page and ticket firing together | Routed to respective receivers and group policies | Response policies do not mix |

You can use **`amtool`** to validate Alertmanager syntax before deployment, then send test alerts through a test receiver. During exercises, record group keys, member alert counts, arrival timestamps, send timestamps, and receiving endpoints.

## 13. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Grouping by `pod` or `instance` by default | Each instance spawns a tiny notification | Group by service/cluster; keep `pod` in alert details |
| Grouping by `request_id` or `trace_id` | Nearly every request creates a group | Remove dynamic labels from alert identity and group key |
| Using `group_by: ['...']` | All labels participate in grouping, collapsing aggregation | Explicitly declare stable labels |
| Grouping only by `severity` | Mixes multiple services/owners into one message | Add appropriate `service`, `team`, or `cluster` |
| Stripping all instance labels from alerts too | Loses ability to identify failing targets | Keep instance labels on alerts; remove only from `group_by` |
| Increasing `group_wait` to fix too many groups | Notifications remain split and simply arrive later | Fix the group key first |
| Using dedup instead of grouping | Multiple alerts with different identities still create many messages | Design `group_by` around the unit of action |
| Overly broad grouping across teams | Unclear accountability | Keep `owner`/`team` in routes or group keys |
| Checking only notification count | Can hide member alerts or add latency | Check group count, alerts per group, and delivery latency |

## 14. Checklist Before Putting Grouping into Operations

- [ ] Distinguished alert instance, fingerprint, and notification group.
- [ ] Identified the unit of handling: service, cluster, region, team, or instance.
- [ ] **`group_by`** contains only stable, operationally meaningful labels.
- [ ] Pod/instance/container IDs are not grouped separately when on-call operates at the service level.
- [ ] Request IDs, trace IDs, user IDs, and dynamic paths do not participate in grouping.
- [ ] Granular labels remain on individual alert instances when needed for investigation.
- [ ] **`group_by: ['...']`** is not enabled unintentionally.
- [ ] Grouping does not mix services, owners, or severities requiring separate receivers.
- [ ] **`group_wait`**, **`group_interval`**, and **`repeat_interval`** fit urgency levels.
- [ ] Distinguished grouping from deduplication, inhibition, and routing.
- [ ] Tested same-group alerts, separate-group alerts, staggered arrivals, and partial resolves.
- [ ] Baseline and post-change metrics exist for notification groups, member alerts, and delivery latency.

A good grouping configuration bundles alerts sharing the same handling context into a single notification, keeps instance labels for investigation, and prevents volatile values from shattering an incident into scores of tiny groups. When group keys accurately match the unit of action and deduplication and delivery timers are properly configured, on-call engineers receive fewer notifications while clearly seeing which services and targets need attention.
