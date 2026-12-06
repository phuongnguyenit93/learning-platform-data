# Practice Lab: Configuring Grouping, Deduplication, and Dependency-Based Inhibition

In this lab, you configure Alertmanager so a failure burst produces just the right number of notifications for the on-call team to act on. Alerts of the same type across multiple instances are grouped into one notification; duplicates with identical label sets are recognized as the same alert; and symptoms in dependent services are inhibited when the corresponding root-cause alert is already firing.

This lab belongs to the **Practice Labs** chapter of the `DEVOPS_ALERTING_STRATEGY` module. The module focuses on designing actionable operational alerts based on service health signals, SLOs, and user impact. This section dives into reducing notification noise through grouping, deduplication, and inhibition.

## Learning Outcomes

Upon completion, you will be able to:

- Distinguish an alert identity, a notification group, and a repeated notification delivery.
- Choose `group_by` labels to group instances sharing the same handling context while keeping different services or dependencies separate.
- Configure `group_wait`, `group_interval`, and `repeat_interval` according to the on-call team's tolerable latency.
- Write `inhibit_rules` reflecting cause-and-symptom relationships using key labels such as `cluster`, `service`, and `dependency`.
- Test both cases that must group/inhibit and negative cases that must not group/inhibit.
- Explain why an inhibited alert can still remain in the firing state.

## Lab Context

A payment platform has a `checkout` service running on two instances that depends on the `orders-db` database. When `orders-db` loses connectivity, Prometheus may simultaneously detect:

1. `DependencyUnavailable`: the database is unavailable — this is the root cause.
2. `ServiceDependencyFailure`: requests from `checkout` to `orders-db` are failing — this is a dependency-level symptom.
3. `HighErrorRate` or `HighLatency`: `checkout` error ratio or latency increases — this is the user-impact signal.

If every instance sends a separate notification and every symptom pages on-call, a single database outage can trigger numerous duplicate pages. The lab goal is to route the root-cause notification to the database team, group same-service instances appropriately, and inhibit symptoms already explained by the root cause.

Relationship diagram used in the lab:

```mermaid
flowchart TD
    DB[orders-db unavailable] --> DEP[checkout dependency failures]
    DEP --> ERR[High error rate]
    DEP --> LAT[High latency]
    DB -. inhibits .-> DEP
    DOWN[checkout service down] -. inhibits .-> ERR
    DOWN -. inhibits .-> LAT
```

## 1. Standardize Labels Before Configuring

Grouping and inhibition are only reliable when alerts share consistent label conventions. In this lab, standardize on these labels:

| Label | Meaning | Requirement |
|---|---|---|
| `cluster` | Environment cluster where the incident occurs | Required on all alerts in the lab |
| `service` | Affected service | Required on service-level alerts; root dependency alerts may omit this label |
| `dependency` | Component the service depends on | Required on dependency and dependency-symptom alerts |
| `team` | Owning team receiving the alert | Required for notification routing |
| `severity` | Severity level | Use `critical` for root causes in examples, `warning` for symptoms |
| `instance` | Instance or pod detecting the signal | May vary across replicas; exclude from `group_by` |

The `dependency` value must use the exact same canonical name on both the cause alert and the symptom alert. For instance, both must say `dependency="orders-db"`; never mix `orders-db` and `orders_db`.

Two rules to remember:

- Alerts with the exact same complete label set are treated by Alertmanager as a single alert identity. Two submissions with the same identity do not create two independent alerts.
- Alerts with different label sets can still belong to the same notification group if the differing labels are omitted from `group_by`. For example, two pods with different `instance` values but matching `alertname`, `cluster`, `service`, `dependency`, `team`, and `severity` are grouped together.

Grouping does not replace deduplication. Deduplication handles copies of the same alert identity; grouping combines multiple alerts with distinct identities into one notification. Inhibition suppresses notifications for a symptom alert while a matching cause alert is firing and key labels match.

## 2. Prepare Sample Alerts

In Prometheus, create or map equivalent rules as shown below. Metrics in the examples are simulated lab metrics; in real systems, replace them with existing metrics or recording rules. Ensure metric series retain the appropriate `cluster`, `service`, and `dependency` labels.

```yaml
groups:
  - name: checkout-dependency
    rules:
      - alert: DependencyUnavailable
        expr: dependency_up{dependency="orders-db"} == 0
        for: 2m
        labels:
          severity: critical
          team: database
        annotations:
          summary: "Dependency {{ $labels.dependency }} is unavailable"
          description: "Check health and connectivity to {{ $labels.dependency }} in cluster {{ $labels.cluster }}."

      - alert: ServiceDependencyFailure
        expr: service_dependency_error_ratio > 0.05
        for: 5m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "{{ $labels.service }} failing calls to {{ $labels.dependency }}"
          description: "Dependency error ratio exceeded 5% over 5 minutes."

      - alert: ServiceDown
        expr: checkout_service_up == 0
        for: 1m
        labels:
          severity: critical
          team: payments
        annotations:
          summary: "Checkout service is unavailable"
          description: "Inspect checkout instances in cluster {{ $labels.cluster }}."

      - alert: HighErrorRate
        expr: service_http_error_ratio{service="checkout"} > 0.05
        for: 5m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "HTTP error rate elevated for {{ $labels.service }}"
          description: "Error rate exceeded 5% over 5 minutes."

      - alert: HighLatency
        expr: service_http_request_duration_seconds:p99{service="checkout"} > 1
        for: 5m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "p99 latency elevated for {{ $labels.service }}"
          description: "p99 latency exceeded 1 second over 5 minutes."
```

These expressions illustrate label flow and dependency relationships. If actual metrics lack `service`, `cluster`, or `dependency` labels, enrich them via metrics or recording rules before testing inhibition. Do not hardcode a static label value just to make rules match if that value does not accurately reflect what is being measured.

## 3. Configure Grouping, Routing, and Inhibition

Create the following sample Alertmanager configuration. Replace the webhook URL with your lab notification endpoint. You can point all three receivers to the same mock webhook as long as it logs the receiver name and payload for inspection.

```yaml
global:
  resolve_timeout: 5m

route:
  receiver: platform-oncall
  group_by: ['alertname', 'cluster', 'service', 'dependency', 'team', 'severity']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: database-oncall
      matchers:
        - 'team="database"'
    - receiver: payments-oncall
      matchers:
        - 'team="payments"'

receivers:
  - name: platform-oncall
    webhook_configs:
      - url: 'http://alert-sink:8080/alerts'
        send_resolved: true
  - name: database-oncall
    webhook_configs:
      - url: 'http://alert-sink:8080/alerts'
        send_resolved: true
  - name: payments-oncall
    webhook_configs:
      - url: 'http://alert-sink:8080/alerts'
        send_resolved: true

inhibit_rules:
  - source_matchers:
      - 'alertname="DependencyUnavailable"'
      - 'severity="critical"'
    target_matchers:
      - 'alertname="ServiceDependencyFailure"'
      - 'severity="warning"'
    equal: ['cluster', 'dependency']

  - source_matchers:
      - 'alertname="ServiceDown"'
      - 'severity="critical"'
    target_matchers:
      - 'alertname=~"HighErrorRate|HighLatency"'
      - 'severity="warning"'
    equal: ['cluster', 'service']
```

### Why choose these values?

- `group_by` separates alert type, cluster, service, dependency, team, and severity. `instance` is excluded from the grouping key so multiple instances of the same signal appear in one notification. Including `instance` in `group_by` typically creates one group per pod and multiplies notifications.
- `group_wait: 30s` gives alerts in the same group a brief window to arrive before the first delivery. Raising this value improves grouping when signals arrive staggered, at the cost of delaying the initial notification.
- `group_interval: 5m` is the wait period before sending updates for an already-notified group. It is not the initial wait before the first notification.
- `repeat_interval: 4h` caps reminders for a group that remains firing without changes. Choose a repeat interval aligned with on-call policy; Alertmanager may align repeat timing to `group_interval`.
- Team-based routes send root cause `DependencyUnavailable` to `database-oncall` and service alerts to `payments-oncall`. Child routes inherit grouping settings from the parent route.
- The first inhibition rule suppresses `ServiceDependencyFailure` only when `critical` `DependencyUnavailable` is firing in the same `cluster` and for the same `dependency`.
- The second rule suppresses `warning` `HighErrorRate` and `HighLatency` when `critical` `ServiceDown` is firing in the same `cluster` and `service`.

`equal` specifies the labels that must have matching values on both source and target alerts. In Alertmanager, if a label listed in `equal` is absent on both the source and target alerts, they may still be treated as matching on that label. Therefore, require real non-empty values for `cluster` and `dependency`/`service` on relevant alerts; never leave key labels blank or missing.

Inhibition only blocks notifications for the target alert. It does not delete the alert, stop it from firing, or halt Prometheus rule evaluation. Target alerts remain visible in the Alertmanager UI or API for investigation.

## 4. Validate Syntax Before Loading Configuration

Run from the directory containing the config files:

```bash
amtool check-config alertmanager.yml
promtool check rules alert-rules.yml
```

Load configs only when both commands report valid. If the lab uses a different Alertmanager version than the target environment, confirm it supports the `source_matchers` and `target_matchers` syntax used here. When debugging YAML errors, check indentation of `routes`, `receivers`, and each list item under `inhibit_rules`.

## 5. Test Grouping and Deduplication

Assume Alertmanager listens at `http://localhost:9093` and `amtool` is in your PATH.

### 5.1 Submit the same alert twice

Send the exact same label set twice:

```bash
amtool alert add --alertmanager.url=http://localhost:9093 alertname=HighErrorRate cluster=prod-a service=checkout dependency=orders-db team=payments severity=warning instance=checkout-1
amtool alert add --alertmanager.url=http://localhost:9093 alertname=HighErrorRate cluster=prod-a service=checkout dependency=orders-db team=payments severity=warning instance=checkout-1
```

Both submissions share the exact same full label set and thus represent one alert. Expected result: Alertmanager maintains only one alert with that identity; submitting the command twice does not create two independent records.

### 5.2 Submit an alert from a second instance

Send another alert with the same context but a different `instance`:

```bash
amtool alert add --alertmanager.url=http://localhost:9093 alertname=HighErrorRate cluster=prod-a service=checkout dependency=orders-db team=payments severity=warning instance=checkout-2
```

This time there are two distinct alerts because `instance` differs. However, `instance` is not in `group_by`, so after `group_wait` you expect a single notification group containing both `checkout` alerts. Inspect active alerts using:

```bash
amtool alert query --alertmanager.url=http://localhost:9093
```

Inspect the webhook payload to confirm one group contains two alerts. If you see two separate notifications, check whether a child route overrides `group_by` and verify the grouping labels truly match.

### 5.3 Change the service to test group boundaries

Send a similar alert using `service=catalog`. This alert must form a separate group because `service` is part of `group_by`. Repeat with `cluster=prod-b`; alerts from a different cluster must also form a separate group. Separating groups lets on-call responders see exact impact scope and avoids merging unrelated incidents into one notification.

## 6. Test Dependency-Based Inhibition

### 6.1 Confirm root cause inhibits symptom

Send the symptom alert first, then send the root-cause alert:

```bash
amtool alert add --alertmanager.url=http://localhost:9093 alertname=ServiceDependencyFailure cluster=prod-a service=checkout dependency=orders-db team=payments severity=warning instance=checkout-1
amtool alert add --alertmanager.url=http://localhost:9093 alertname=DependencyUnavailable cluster=prod-a dependency=orders-db team=database severity=critical instance=orders-db-1
```

Expected result:

- `DependencyUnavailable` is delivered to receiver `database-oncall`.
- `ServiceDependencyFailure` remains visible as firing but sends no separate notification while the source alert fires and key labels match.
- A `ServiceDependencyFailure` alert in `cluster=prod-b` is not inhibited by the source alert in `cluster=prod-a`, even with the same `dependency=orders-db`.

Retry with `dependency=inventory-db` on the target alert. That alert is also not inhibited by the `orders-db` source because the `dependency` values do not match.

### 6.2 Confirm service outage inhibits symptoms

Send a `HighErrorRate` alert for `checkout`, then send `ServiceDown` with matching cluster and service:

```bash
amtool alert add --alertmanager.url=http://localhost:9093 alertname=HighErrorRate cluster=prod-a service=checkout team=payments severity=warning instance=checkout-1
amtool alert add --alertmanager.url=http://localhost:9093 alertname=ServiceDown cluster=prod-a service=checkout team=payments severity=critical instance=checkout-1
```

`ServiceDown` must be sent to `payments-oncall`; `HighErrorRate` is inhibited while the source keeps firing. Changing the target alert's `service` to `catalog` prevents inhibition. The same rule applies to `HighLatency`.

### 6.3 Test when the source stops firing

Once `DependencyUnavailable` resolves, the corresponding inhibition ceases to apply. If `ServiceDependencyFailure` is still firing, Alertmanager may send notifications per the group's state and update schedule. Verify this in the lab by resolving the source alert via your data stream or API, then observing the subsequent notification. Never assume a symptom is fixed simply because its notification was previously inhibited.

## 7. Expected Results Matrix

| Scenario | Expected result | Reason |
|---|---|---|
| Identical label set submitted twice | One alert identity | Deduplication recognizes the same alert |
| Two different instances sharing `group_by` labels | One notification group containing two alerts | `instance` is excluded from the group key |
| Different `service` or `cluster` | Separate groups | Differing values in `group_by` labels |
| `DependencyUnavailable` and `ServiceDependencyFailure` sharing `cluster`, `dependency` | Symptom inhibited | Matches first inhibition rule |
| Different `cluster` or `dependency` | Not inhibited | Key labels do not match |
| `ServiceDown` and symptom alerts sharing `cluster`, `service` | `HighErrorRate`/`HighLatency` inhibited | Matches second inhibition rule |
| Source alert resolves while target still fires | Target alert may be notified again | Inhibition condition is no longer true |

## 8. Troubleshooting Common Errors

| Symptom | Cause to check | Resolution |
|---|---|---|
| Each pod still creates its own notification | `instance`, `pod`, or `container` still in `group_by`; child route overrides grouping | Remove instance-identifying labels from the group key when grouping by service; inspect effective route config |
| Two services' alerts grouped together | Missing `service` label or `service` omitted from `group_by` | Standardize `service` label and include it in the group key |
| Inhibition not working | Source alert not firing; wrong alert name/matcher; `cluster`, `dependency`, or `service` values differ | Inspect active alerts and compare exact source/target labels |
| Unrelated alerts inhibited | Label in `equal` missing on both sides or key too broad | Mandate non-empty key labels; add labels capturing the exact dependency boundary |
| Root cause also inhibited | Overly broad source/target matchers or inverted inhibition rule | Explicitly target cause alerts in `source_matchers` and symptom alerts in `target_matchers` |
| First notification delayed | `group_wait` too long or alert waiting for Prometheus `for` duration | Measure `for` and `group_wait` separately; intentionally shorten if user impact requires faster alerting |
| Excessive repeat notifications | `repeat_interval` too short or alert constantly flapping states/labels | Adjust repeat cadence and stabilize labels; do not mask a flapping alert with repeat intervals |

## 9. Completion Criteria

The lab is complete when you prove all of the following:

- [ ] Config passes `amtool check-config` and rules pass `promtool check rules`.
- [ ] Two submissions with identical labels do not create two alert identities.
- [ ] Two distinct instances are grouped into one notification group by `alertname`, `cluster`, `service`, `dependency`, `team`, and `severity`.
- [ ] Different clusters or services create independent groups.
- [ ] `DependencyUnavailable` inhibits only symptoms sharing the same `cluster` and `dependency`.
- [ ] `ServiceDown` inhibits only error/latency signals sharing the same `cluster` and `service`.
- [ ] Inhibited alerts remain observable as firing; when the source resolves, still-firing symptoms can notify again.
- [ ] You can explain the trade-offs between reducing notification volume, initial notification latency, and per-instance visibility.

## 10. Self-Assessment Questions

1. If you add `instance` to `group_by`, how does the notification count change when a service has 20 pods?
2. Why are two alerts with different `instance` labels not duplicates, even though they can share the same notification group?
3. Why is `equal: ['cluster', 'dependency']` safer than `equal: ['cluster']` when multiple dependencies exist?
4. What can happen if both the source alert and target alert omit the `dependency` label declared in `equal`?
5. When should `HighErrorRate` notifications be preserved even while `DependencyUnavailable` is firing, such as when the symptom shows user impact crossing a critical threshold?

When applying to real systems, choose group keys at the unit a single on-call responder can handle together, and only add inhibition when the cause-and-symptom relationship is solid. Every inhibition rule needs negative tests proving that incidents in other clusters, services, or dependencies still notify.
