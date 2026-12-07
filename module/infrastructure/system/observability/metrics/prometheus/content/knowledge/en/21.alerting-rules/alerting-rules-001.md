# Relationship Between PromQL Expressions, Alerting Rules, and Alertmanager

## 1. How Does an Alert Go from a Metric to the On-Call Engineer?

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects time-series metrics via scraping, service discovery, and relabeling, stores the data in TSDB, enables PromQL querying, and supports recording/alerting rules. Alertmanager is the next component in the **metric-based alerting** pipeline, helping operations teams avoid manually reading hundreds of lines of PromQL results to detect incidents.

A common question is: "If an instance's `up` metric equals 0 for two minutes, who decides this is an alert and who sends the message to the on-call engineer?" The answer is **three layers with distinct responsibilities**:

1. **PromQL expression** describes the condition using ingested data: for example `up{job="checkout"} == 0`.
2. **Alerting rule in Prometheus** evaluates the expression on a schedule, manages the `inactive → pending → firing` state lifecycle, and creates alert objects with labels/annotations.
3. **Alertmanager** receives alerts from Prometheus, **groups, deduplicates, applies silences/inhibition, and routes to receivers** such as webhooks, email, or on-call systems. It does not run PromQL against Prometheus's TSDB itself.

```mermaid
flowchart LR
    A["Application / exporter<br/>/metrics"] -->|scrape| B["Prometheus TSDB"]
    B --> C["PromQL expression"]
    C --> D["Alerting rule evaluator<br/>inactive/pending/firing"]
    D -->|sends firing alerts<br/>and resolved updates| E["Alertmanager"]
    E --> F["Group and deduplicate"]
    F --> G["Route, silence, inhibition"]
    G --> H["Receiver<br/>webhook/email/on-call"]
    H --> I["On-call engineer investigates"]
    I -.->|fixes root cause| A
```

**A PromQL row returning a large value does not automatically mean a notification has been sent.** For a notification to happen, you need a rule, an evaluation schedule, a firing state, a working Prometheus → Alertmanager connection, routing, and an operational receiver.

### Learning Objectives

After this lesson in the **Alerting Rules** chapter, you will be able to:

- Distinguish **PromQL queries**, **alerting rules**, **recording rules**, and **Alertmanager**.
- Explain the evaluation schedule, `for`, `keep_firing_for`, and the `inactive/pending/firing/resolved` lifecycle.
- Write rule configurations and Prometheus–Alertmanager connections with verifiable YAML.
- Understand how labels distinguish each alert instance while annotations provide context, as well as `group_by`/`route`/`receiver` and deduplication behavior.
- Diagnose why a PromQL condition is true yet **an alert is not firing**, or why an alert is firing yet **no notification is sent**.
- Design alerts that reduce noise, are safe, include runbooks and tests, and have clear semantics in multi-replica environments.

## 2. Distinguishing Four Commonly Confused Concepts

| Component | Where does it live? | What does it do? | What does it **not** do? |
| --- | --- | --- | --- |
| **PromQL expression** | Prometheus query engine | Selects series, computes rates/sums/ratios, filters conditions | Does not create an evaluation schedule or send notifications |
| **Recording rule** | Prometheus rule engine | Periodically evaluates PromQL and saves results as new series | Does not generate firing alerts on its own |
| **Alerting rule** | Prometheus rule engine | Periodically evaluates PromQL, creates/maintains alert state per label set | Does not decide on-call schedules/Slack/email or deduplicate across Prometheus replicas |
| **Alertmanager** | Standalone alerting service | Receives alerts, groups, routes, silences, inhibits, deduplicates, sends to receivers | Does not execute PromQL queries against TSDB |

A recording rule can be reused by an alerting rule:

```yaml
groups:
  - name: checkout-rules
    rules:
      - record: checkout:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="checkout"}[5m])
          )

      - alert: CheckoutTrafficUnexpectedlyHigh
        expr: checkout:http_requests:rate5m > 1000
        for: 5m
        labels:
          severity: warning
```

The first rule **writes a new metric** into Prometheus; the second rule **generates an alert** if the request rate exceeds the threshold. The figure of 1000 requests/second is purely an example assumption, not a universal threshold. If the metric is missing or the `service` label is absent, the configuration must be adjusted to match actual data.

### 2.1. Configuration Lives in Two Separate Processes

There are typically three groups of files:

- **`prometheus.yml`**: scrape jobs, `rule_files`, and where to send alerts via `alerting.alertmanagers`.
- **`*.rules.yml`**: defines rule groups, `expr`, `for`, `labels`, `annotations`.
- **`alertmanager.yml`**: route tree, receivers, grouping, inhibition, mute/time intervals, and notification delivery settings.

Do not put Alertmanager's `route`/`receivers` inside `prometheus.yml` expecting Prometheus to send emails. Do not put PromQL inside `alertmanager.yml` expecting Alertmanager to query TSDB.

## 3. How PromQL Expresses "Needs Investigation"

Suppose Prometheus is scraping each exporter of the checkout service. The auto-generated metric:

```promql
up{job="checkout"}
```

Might return:

```text
up{job="checkout",instance="checkout-a:8080"} 1
up{job="checkout",instance="checkout-b:8080"} 0
up{job="checkout",instance="checkout-c:8080"} 1
```

`up=1` means the **most recent scrape succeeded**, while `up=0` means the scrape failed. An instance experiencing a real business-logic failure can still have `up=1`; this metric reflects **scrape endpoint status**, not directly end-to-end health.

The condition:

```promql
up{job="checkout"} == 0
```

keeps only elements with `up=0`. In the example, the result has **one element**:

```text
{job="checkout",instance="checkout-b:8080"} 0
```

An element remaining in the vector **is treated as an active alert condition**, even though its sample value is **0**. This is where learners often get confused:

- **Comparison without `bool`** acts as a filter: series that satisfy the condition appear; their values remain the sample values.
- An element with value 0 **still makes the alerting rule active**, because Prometheus checks the **presence** of elements in the result.
- An empty vector means no alert instance is active from that query at that evaluation.

**Do not write the following just to "make the expression return true":**

```promql
up{job="checkout"} == bool 0
```

The `bool` operator produces **0 or 1 for every input series that has data**. When used as an alerting rule, elements carrying **value 0 still exist**, so targets that are `up=1` can also become alert instances. For standard alert conditions, use **`== 0` without `bool`**, or explicitly filter the elements that should alert.

### 3.1. The "No Elements" Problem When a Target Disappears

When a target is removed from the scrape list by service discovery, its `up` series may **disappear from the current vector** rather than turning into `up=0` forever. Therefore `up == 0` is suitable when a target **is still managed by Prometheus but fails to scrape**; it does not automatically guarantee detecting every host/Pod that the system **is supposed to manage but is no longer in discovery**.

To detect an entire job having no samples for 10 minutes, you can try:

```promql
absent_over_time(up{job="checkout"}[10m])
```

This expression fires when **there is no matching `up` sample** in the range. It does **not** detect a single replica disappearing from discovery if other replicas remain. To alert on specific missing replicas, you need an **expected target set** or desired/available replica metrics from Kubernetes/inventory; it cannot be fully inferred from the currently present targets alone.

### 3.2. Business Queries Differ from Scrape Conditions

For example, an HTTP counter metric exposed by the application by `code`:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout",code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
> 0.05
```

This expression filters services with a **5xx ratio > 5%** over 5 minutes, provided both numerator and denominator exist, vector matching is valid, and the denominator is meaningful. If there are no 5xx series because the exporter does not emit series for unseen status codes, the result may be **empty** rather than returning 0; if traffic is very low, the ratio fluctuates sharply. When designing real rules, you must consider zero-traffic, no-data, and **minimum traffic volume** policies.

**Do not conflate them:** PromQL determines **what condition is measurable from metrics**, while whether that situation warrants sending a notification to which team depends on **rules and routing**.

## 4. Alerting Rules: Turning an Expression into a Stateful Signal

An alerting rule in Prometheus is YAML containing `alert`, `expr`, optional `for`, `keep_firing_for`, `labels`, and `annotations`.

```yaml
groups:
  - name: checkout-availability
    interval: 30s
    rules:
      - alert: CheckoutInstanceScrapeDown
        expr: up{job="checkout"} == 0
        for: 2m
        keep_firing_for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Failed to scrape {{ $labels.instance }}"
          description: "Prometheus cannot scrape target {{ $labels.job }}/{{ $labels.instance }}."
          runbook_url: "https://runbooks.example.internal/checkout/scrape-down"
```

Where:

| Field | Role |
| --- | --- |
| `groups[].name` | Group name to organize multiple rules, displayed in rule engine status |
| `groups[].interval` | Evaluation interval for rules in the **group**; if omitted, uses `global.evaluation_interval` |
| `alert` | Alert name; Prometheus automatically attaches it to the `alertname` label |
| `expr` | PromQL evaluated periodically; **each remaining element of the instant vector** creates an alert instance |
| `for: 2m` | Condition must persist continuously for this duration before transitioning to firing |
| `keep_firing_for: 5m` | After an alert is firing, keep it firing for a duration even if the condition temporarily clears, to reduce flapping |
| `labels` | Adds/overrides identifying and routing labels, e.g., `severity`, `team` |
| `annotations` | Adds context for the on-call engineer: summary, runbook, dashboard, explanation |

**Note:** The URL `runbooks.example.internal` is illustrative only; replace it with a real runbook with appropriate access permissions. Never place tokens or secrets in labels/annotations.

### 4.1. `expr` Does Not Need to Return "true"

Suppose two instances both experience scrape failures:

```promql
up{job="checkout"} == 0
```

returns two elements with labels `instance="a"` and `instance="b"`. Prometheus creates **two independent alert instances** for the same `CheckoutInstanceScrapeDown` name, each with its own label set. Alertmanager may group both alerts into **one notification**, but that **does not turn them into the same alert identity**.

If an aggregation query drops the `instance` label:

```promql
count by (job) (up{job="checkout"} == 0) > 0
```

then the rule creates only one alert instance per `job` when at least one target is DOWN; the on-call engineer can no longer tell directly which target failed from the alert's label set alone. Grouping in PromQL and grouping in Alertmanager serve **two different purposes**.

### 4.2. Labels Are Identity, Annotations Are Description

In a simple system:

```text
alertname="CheckoutInstanceScrapeDown"
job="checkout"
instance="checkout-b:8080"
severity="warning"
team="platform"
```

is a label set identifying an alert instance. These labels are used by Alertmanager for grouping, routing, deduplication, and silencing. If you change `severity`, `team`, or `instance`, label-wise it can create a **different identity**, leading to a new notification.

Annotations like `summary`, `description`, `runbook_url` are not alert identity keys; they provide context for the receiver. A frequently changing dashboard URL should not become a high-cardinality label. Avoid putting dynamic timestamps, request IDs, or continuously changing descriptions into `labels`.

## 5. Lifecycle of an Alert Instance

Prometheus evaluates each rule on a schedule. For an alert instance identified by a consistent label set, the main states are:

- **Inactive:** the expression does not return a matching element, or the condition has not started.
- **Pending:** the expression returns a matching element, but the `for` duration has not elapsed yet.
- **Firing:** the condition has persisted for `for`; Prometheus sends the active alert to configured Alertmanagers.
- **Resolved:** the condition no longer holds and, if `keep_firing_for` is configured, the hold-down period has ended; this is typically a **state transition event**, not a state Prometheus keeps forever as an active element.

```mermaid
stateDiagram-v2
    [*] --> Inactive
    Inactive --> Pending: expression has series / for > 0
    Inactive --> Firing: expression has series / for = 0
    Pending --> Firing: condition continuous for >= for
    Pending --> Inactive: condition disappears before for
    Firing --> Firing: still holds / or within keep_firing_for
    Firing --> Inactive: condition cleared and keep_firing_for expired
```

**Do not confuse:** Alertmanager **does not decide when a condition transitions from pending to firing**. This state is managed by the Prometheus rule evaluator. Alertmanager receives active alerts sent by Prometheus and manages notification delivery.

### 5.1. Timeline with `for: 2m`

Suppose the group interval is 30 seconds, rule:

```yaml
- alert: CheckoutInstanceScrapeDown
  expr: up{job="checkout"} == 0
  for: 2m
```

Assume instance A's series was previously scraped successfully and the expression starts returning the DOWN element at the **12:00:30** evaluation, then stays continuously DOWN:

| Evaluation time | `expr` result for A | State in Prometheus | Meaning |
| --- | --- | --- | --- |
| 12:00:00 | No element | Inactive | Alert has not started |
| 12:00:30 | Has element | **Pending** | Starts counting `for` |
| 12:01:00 | Has element | Pending | Only 30 seconds |
| 12:01:30 | Has element | Pending | Only 1 minute |
| 12:02:00 | Has element | Pending | Only 1 minute 30 seconds |
| 12:02:30 | Has element | **Firing** | Reached 2 minutes from 12:00:30 |
| 12:03:00 | Has element | Firing | Still active |

The `for` duration does not guarantee firing at the exact second the real fault occurred. It is measured at **rule evaluation timestamps**; Prometheus only sees the condition through available actual scrape samples. The time from when the system fails to when the on-call engineer receives a notification also includes scrape interval, evaluation schedule, alert transmission, grouping wait, and receiver latency.

### 5.2. Condition Disappears Before `for` Expires

If A is DOWN at 12:00:30 but UP again before 12:02:30, and the next evaluation sees the query no longer returning element A, the pending state **returns to inactive**. A subsequent DOWN period usually has to restart counting `for` from scratch.

This is how `for` avoids alerting on a brief scrape blip. However, setting `for` too long delays notification of a severe outage. Choose `for` based on monitoring goals, not a rigid "universal standard."

### 5.3. `keep_firing_for` Handles Flapping After Firing

With the rule:

```yaml
- alert: CheckoutInstanceScrapeDown
  expr: up{job="checkout"} == 0
  for: 2m
  keep_firing_for: 5m
```

suppose the alert is already firing and at 12:05:00 the condition no longer returns an element. Prometheus **can continue keeping the alert in the firing state for 5 minutes**, provided the condition does not reappear and alter the hold-down progress. If the condition still does not return, the alert is resolved after this period.

The goal is to prevent intermittent UP/DOWN flapping from toggling firing/resolved notifications back and forth. However, **`keep_firing_for` should not be used to mask prolonged scrape data loss**: on-call engineers need to know when telemetry is missing, and alert resolution does not necessarily prove the service is healthy.

### 5.4. `for` Differs from `group_wait` and `repeat_interval`

| Parameter | Belongs to which system? | Starts from when? | Function |
| --- | --- | --- | --- |
| `evaluation_interval` / group `interval` | **Prometheus** | Rule evaluation schedule | Controls how often PromQL runs |
| `for` | **Prometheus alerting rule** | When an alert instance first satisfies the condition | Requires condition persistence before firing |
| `keep_firing_for` | **Prometheus alerting rule** | After condition stops holding while already firing | Delays firing termination to avoid flapping |
| `group_wait` | **Alertmanager** | When a new alert group first has content to send | Waits to batch more alerts before the first notification |
| `group_interval` | **Alertmanager** | After a group notification | Minimum interval to send updates for changes in the group |
| `repeat_interval` | **Alertmanager** | After notifications sent for the group/receiver | Re-sends reminders while alerts are still firing on an appropriate cadence |

These timings can be affected by outages, restarts, HA peers, and receiver retries, so **do not add durations together to promise a message-delivery SLA accurate to the second**.

## 6. How Does Prometheus Know Where to Send Alerts to Alertmanager?

In `prometheus.yml`, Prometheus needs to be configured for **two separate things**:

1. **Load rule files** via `rule_files` so the rule engine creates alert instances.
2. **Declare Alertmanager targets** in `alerting.alertmanagers` to send active/resolved alerts via API.

Condensed configuration example:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/checkout-alerts.yml

alerting:
  alertmanagers:
    - scheme: http
      static_configs:
        - targets:
            - alertmanager-a.monitoring.svc:9093
            - alertmanager-b.monitoring.svc:9093

scrape_configs:
  - job_name: checkout
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-a.internal:8080
          - checkout-b.internal:8080
```

The addresses above illustrate a lab/Kubernetes environment; adjust them to actual DNS, ports, TLS, and network policies. In production, you can use **service discovery** for Prometheus, Alertmanager, and scrape targets instead of static addresses. If Alertmanager sits behind HTTPS, configure `scheme: https` and appropriate auth/TLS for your deployment.

### 6.1. Data Flow Across Two Types of Connections

```mermaid
flowchart TD
    E["Checkout exporter /metrics<br/>port 8080"] -->|Prometheus scrapes on interval| P["Prometheus"]
    RF["/etc/prometheus/rules/checkout-alerts.yml"] -->|rule_files| P
    P -->|HTTP POST alerts API| AM["Alertmanager :9093"]
    AM -->|route| REC["Webhook / email / on-call"]
    P -.->|PromQL queries for dashboards| G["Grafana"]
```

**Prometheus → Alertmanager is an alert-delivery flow**, not a regular metric scrape path. Prometheus can scrape Alertmanager's own metrics to monitor Alertmanager health, but that scrape **does not replace alert-sending configuration**.

### 6.2. One Prometheus Can Send to Multiple Alertmanagers

Prometheus is typically configured to send alerts to **all Alertmanager instances** of an Alertmanager HA cluster; the Alertmanager cluster exchanges state to prevent duplicate notifications. Do not put an arbitrary HTTP load balancer in front and expect deduplication to work automatically if the backend Alertmanagers are **independent clusters that do not share state**.

If multiple Prometheus replicas evaluate the same rules (HA), design **identical alert labels for the same event** and appropriate Alertmanager routes. A label such as `prometheus_replica="a"` versus `prometheus_replica="b"` makes the two alert identities different and **prevents expected deduplication**, unless the pipeline drops/normalizes the HA-specific replica label by design.

### 6.3. Alertmanager Does Not Read `rule_files` Directly

A change to `checkout-alerts.yml` requires Prometheus to reload/restart to load rules; Alertmanager **does not inspect this rule file itself**. Similarly, editing `alertmanager.yml` changes Alertmanager's routing/receiver configuration; **it does not change the PromQL expression** inside Prometheus.

These are two separate deployment and validation paths, even when managed together by orchestration.

## 7. What Does Alertmanager Receive?

When a rule produces a firing alert instance, Prometheus sends an alert object with information such as:

```text
labels:
  alertname: CheckoutInstanceScrapeDown
  job: checkout
  instance: checkout-b:8080
  severity: warning
  team: platform

annotations:
  summary: Failed to scrape checkout-b:8080
  description: Prometheus cannot scrape the metrics endpoint.
  runbook_url: https://runbooks.example.internal/checkout/scrape-down

startsAt: timestamp when the alert began existing in firing context
endsAt: expected expiration/resolve timestamp according to delivery state
```

The above is a **human-readable representation**, not the exact JSON of the Alertmanager API. The actual API format includes timestamps, `generatorURL`, `labels`, and `annotations`. Alertmanager receives information **already decided by the rule evaluator**; it does not query TSDB to ask why `up=0`.

### 7.1. Alert Name Is Not the Only Notification Identity

Two alerts with the same `alertname` but different `instance` are **two alert instances**. One notification can contain both if routing/`group_by` allows. Conversely, if labels are identical while annotations change, Alertmanager generally treats it as the **same alert identity** with updated content, not a new alert just because the description text changed.

Routing labels like `team` and `severity` should have a **small, stable set of values**. Putting the current timestamp into a label can create a new fingerprint on every evaluation, causing alert explosions and preventing `for` from accumulating continuously under a single identity.

## 8. Configuring Alertmanager: Route, Group, and Receiver

Example of a simple `alertmanager.yml`, assuming two internal webhook services receiving alerts:

```yaml
global:
  resolve_timeout: 5m

route:
  receiver: platform-oncall
  group_by: ['alertname', 'job', 'team']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: critical-oncall
      matchers:
        - 'severity="critical"'

receivers:
  - name: platform-oncall
    webhook_configs:
      - url: http://notify-gateway.monitoring.svc:8080/alertmanager/platform
        send_resolved: true

  - name: critical-oncall
    webhook_configs:
      - url: http://notify-gateway.monitoring.svc:8080/alertmanager/critical
        send_resolved: true
```

This is a **routing learning example**, not a production-ready configuration. The two internal URLs are hypothetical; real deployment requires a compatible webhook server, security policies, and proper TLS/auth. Never send production alerts to an uncontrolled service.

### 8.1. Reading the Route Tree

For an alert with:

```text
alertname="CheckoutInstanceScrapeDown"
severity="warning"
team="platform"
job="checkout"
instance="checkout-b:8080"
```

the child route `severity="critical"` **does not match**, so the alert goes to the default receiver `platform-oncall`.

For the same alert with `severity="critical"`, the child route **matches** and Alertmanager sends it to `critical-oncall`. In this example there is only one child route, so the behavior is straightforward; in a large route tree, route order and the `continue` flag can send an alert down one or multiple branches depending on configuration.

### 8.2. `group_by` Does Not Discard Alert Instances

Suppose three instances all share `alertname="CheckoutInstanceScrapeDown"`, `job="checkout"`, and `team="platform"`. Because the group key includes `alertname/job/team` but **not `instance`**, all three alert instances can be **combined into one notification group**.

The instances are still preserved in the alerts list inside the group. Grouping **differs from PromQL aggregation**: Alertmanager does not compute `sum(up)`, does not strip original labels from alert instances, and does not turn three DOWN targets into a single condition in Prometheus.

If you add `instance` to `group_by`, each instance typically forms its own group, increasing notification volume. If grouping is too broad, the on-call engineer may receive a notification packed with unrelated alerts. Choose group keys based on **incident handling scope** and on-call ownership.

### 8.3. Wait and Repeat Parameters

- **`group_wait: 30s`:** waits before the first notification to batch nearby alerts together; helps deliver one grouped message instead of many individual ones.
- **`group_interval: 5m`:** interval between group updates after an initial notification when there are changes to notify.
- **`repeat_interval: 4h`:** interval to re-notify an unresolved firing condition; should be aligned with `group_interval` and notification retention.

In Alertmanager, `repeat_interval` is checked within group interval logic; therefore it should generally be a sensible multiple of `group_interval`. Do not treat these values as exact external timers: receivers can fail, networks can lag, or HA deduplication can occur.

### 8.4. Receiver Is the Outbound Notification Channel

A `receiver` defines where and how to send: webhook, email, or chat/on-call integrations supported by the deployed Alertmanager version. A receiver **is not necessarily a person**; it can be a gateway forwarding to another system with its own retry/rate limits.

Alertmanager may receive an alert and show it as firing in the UI yet **fail to send a notification** if the receiver URL is wrong, blocked by a firewall, missing credentials, misrouted, or suppressed by silence/inhibition. When investigating, check both **routing and delivery metrics/logs**, not just alert state in Prometheus.

## 9. Deduplication, Inhibition, and Silence Are Not the Same Function

Three noise-reduction mechanisms are often loosely grouped together as "Alertmanager filtering alerts." In reality:

| Mechanism | When is it used? | What still exists? | What is affected? |
| --- | --- | --- | --- |
| **Deduplication** | Prometheus re-sends the same alert or multiple HA Prometheus servers send alerts with unified identity | Alert firing in Prometheus and Alertmanager | Prevents sending a new notification for each identical data copy |
| **Grouping** | Multiple alert instances belong to the same incident context | Each alert instance keeps its own labels | Combines one or more alerts into a single notification |
| **Inhibition** | A higher-priority source alert is firing; temporarily suppresses notifications for related target alerts | Target alert still exists | Suppresses notifications for target alerts |
| **Silence** | Controlled maintenance over a time window and matcher set | Alert can still be active/firing | Suppresses matching notifications during the silence window |

**None of these mechanisms modify TSDB data or stop PromQL from returning elements.** An alert can still appear in Prometheus as firing while Alertmanager intentionally withholds notifications due to silence/inhibition.

### 9.1. Deduplication in HA Systems

Suppose `prometheus-a` and `prometheus-b` evaluate the same rule with the same data source/labels:

```text
alertname="CheckoutInstanceScrapeDown"
job="checkout"
instance="checkout-b:8080"
severity="critical"
team="platform"
```

If the same identity is sent to an Alertmanager HA cluster, Alertmanager can deduplicate notification copies. If one replica automatically adds `replica="a"` and the other adds `replica="b"` to alert labels, the two label sets **differ**, so they are no longer the same alert instance from a deduplication perspective.

Therefore, when deploying Prometheus HA, inspect **external labels** and design alert relabeling around the actual HA topology. Never blindly strip `cluster`/`namespace` labels just to deduplicate, as that can merge **two genuinely distinct incidents**.

### 9.2. Inhibition: Critical Suppressing Related Warnings

Suppose a completely unreachable host generates a `severity="critical"` alert while multiple exporters on that host emit `warning` alerts for scrape failures. To limit alert storms, you can configure **inhibition** in `alertmanager.yml`:

```yaml
inhibit_rules:
  - source_matchers:
      - 'severity="critical"'
    target_matchers:
      - 'severity="warning"'
    equal:
      - job
      - instance
```

Illustrative example: if a critical alert and a warning alert match on `job` and `instance`, the warning can be inhibited while the critical alert is active. **This is not universally safe for every team**: if two alerts share `job`/`instance` but have different root causes, suppressing the warning may hide important information.

Notably, Alertmanager treats **an absent label and an empty-valued label** as equivalent when matching `equal` labels. If both alerts lack `instance`, they may be treated as having the same instance for the inhibition condition. Choose a sufficiently specific `equal` label set and ensure alert sources always carry the expected identifying labels; test with real data before enabling inhibition broadly.

### 9.3. Silence: Time-Bounded Notification Suppression During Maintenance

During maintenance on an instance, an operator can create a silence in the Alertmanager UI or API, with:

```text
Matchers:
  alertname = CheckoutInstanceScrapeDown
  instance  = checkout-b:8080

Starts: maintenance start time
Ends:   authorized end time
Comment: replacing NIC on checkout-b
Created by: authorized operator account
```

During that window, Alertmanager **does not send notifications** for alerts matching the silence. However, Prometheus continues evaluating the expression, the rule can still be firing, and the alert remains visible in monitoring tools. Once the silence expires, an alert that is still firing can resume sending notifications according to routing and intervals.

Silences should have a **narrow scope, clear reason, and explicit expiration**—avoid silencing `severity="critical"` across the entire environment for days. Never use a silence to "fix" a semantically broken alert; fix the rule and test after maintenance.

### 9.4. Mute Time Intervals Differ from Manual Silences

Alertmanager can be configured with **mute time intervals** for recurring schedules or planned windows. This is a routing/notification policy, distinct from someone creating a manual silence via UI/API. Neither changes PromQL results in Prometheus.

If the use case is reducing after-hours notifications while still receiving critical alerts, you can design routes with appropriate mute intervals while ensuring emergency notification paths always exist for incidents that genuinely need to wake the on-call engineer.

## 10. Alertmanager Does Not Replace Proper Alert Design Principles

An overly sensitive, mislabeled, or data-starved alert **cannot be fundamentally fixed** merely with `group_wait`, `repeat_interval`, or silences.

### 10.1. Avoid Alerting on Metrics That Do Not Represent Health

For example:

```promql
node_cpu_seconds_total{mode="idle"} < 1000
```

This is a raw idle-time counter, not CPU%. This alert can fire right after host boot even with no load. To alert on sustained non-idle CPU, use:

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
) > 90
```

and then weigh `for`, target coverage, iowait/steal, workload, and SLOs. The 90% threshold is only an example; do not copy it blindly to every host.

### 10.2. Choose Windows and Persistence Conditions Purposefully

An expression:

```promql
rate(http_requests_total{job="checkout"}[1m]) > 1000
```

can react quickly, but becomes noisy if the scrape interval is 30 seconds and a scrape is missed. A `[5m]` window combined with `for: 5m` may be stabler but slower. You must balance **sensitivity**, **reliability**, and **detection time**; do not use `for: 30m` for a total checkout failure if the SLO only permits a few minutes of disruption.

### 10.3. Prioritize Impact-Driven Conditions

Useful alerts typically point to what the on-call engineer needs to act on: elevated failed requests, degraded tail latency, high missing-scrape rate, TSDB running out of disk, or alert delivery failures. An alert that merely says "CPU 80%" without clear workload, owner, SLO, and remediation steps often generates noise.

The module covers topics ranging from scraping, discovery/relabeling, TSDB, PromQL, Grafana, and alerting rules to performance/cardinality. **The three-layer relationship in this lesson applies to every metric**: the expression must be meaningful, the rule turns it into a stateful signal, and Alertmanager delivers that signal to the right people via notification policies.

## 11. Label and Annotation Design Techniques for Alerts

### 11.1. Commonly Useful Labels

| Label | Purpose | Notes |
| --- | --- | --- |
| `alertname` | Identifies alert type | Generated by Prometheus from `alert` field |
| `severity` | Priority level: warning/critical/... | Finite set of values, not changed arbitrarily |
| `team` | Owning team and routing | Must align with Alertmanager routes |
| `service` | Affected service | Use a stable name rather than deployment hash |
| `cluster` | Distinguishes environment/cluster | Keep if multiple clusters share hostnames |
| `namespace` | Distinguishes Kubernetes namespace | Useful when Pod or service names repeat |
| `job`, `instance` | Traces back to scrape target | Do not drop when alerting per instance |
| `environment` | Dev/staging/prod | Route production separately if policy requires |

A continuously changing label like `request_id`, `trace_id`, `current_value`, or `timestamp` is a **bad** choice for alert identity. If the label value changes on every evaluation, `for` state fragments, many alert instances are spawned, and deduplication breaks.

### 11.2. Information to Put in Annotations

```yaml
annotations:
  summary: "Checkout scrape failing on {{ $labels.instance }}"
  description: >-
    Job {{ $labels.job }} cannot be scraped.
    Check the metrics endpoint, network, timeout, and service discovery.
  runbook_url: "https://runbooks.example.internal/prometheus/scrape-down"
  dashboard_url: "https://grafana.example.internal/d/checkout-overview"
```

Links are examples only; replace them with real URLs. When templating, Prometheus supports variables such as `$labels` and `$value` in labels/annotations, whereas Alertmanager notification templates have a **different context** (such as `.CommonLabels` and `.Alerts`). Do not copy a template expression between the two systems without verifying supported context.

### 11.3. Where Should Recipient Details Live?

`team="platform"` in an alert label can serve as routing metadata. However, recipient emails/webhook URLs/bearer tokens must live in **Alertmanager configuration or a secret store**, never inside metric labels. On-call rotations change on schedule, so on-call rotation logic belongs in the appropriate on-call/receiver system rather than constantly editing PromQL to assign people.

## 12. Observability of the Alerting Pipeline Itself

The alerting system itself can break: Prometheus can fail rule evaluations, fail to reach Alertmanager, Alertmanager can misroute, or a receiver can fail. Therefore you must monitor **the entire pipeline**, not just business applications.

### 12.1. Checking Rule State in Prometheus

In the Prometheus UI, **Status → Rules** and **Alerts** (exact UI paths/locations may vary by version) show groups/rules, evaluation results, and pending/firing alerts.

Prometheus also exposes synthetic series:

```promql
ALERTS{alertname="CheckoutInstanceScrapeDown"}
```

When alert instances are pending/firing, the `ALERTS` metric can have `alertstate="pending"` or `alertstate="firing"` with value 1. This series is **rule-engine state**, not a metric generated by Alertmanager. When an alert ends, the series can become stale or stop returning instant results.

To view firing alerts:

```promql
ALERTS{
  alertname="CheckoutInstanceScrapeDown",
  alertstate="firing"
}
```

Prometheus also exposes rule/alert state APIs under `/api/v1/rules` and `/api/v1/alerts` for exact point-in-time checks; prefer the API/UI when checking pending/firing rather than guessing from `up`.

### 12.2. Checking Prometheus Internal Metrics

Commonly useful internal metrics (depending on version and exporter/endpoint configuration):

```promql
prometheus_rule_evaluation_failures_total
```

```promql
prometheus_notifications_errors_total
```

```promql
prometheus_notifications_queue_length
```

If rule evaluation failures increase, check PromQL errors, missing series, matching errors, and query engine capacity/resources. If notification errors or queue length rise, inspect Prometheus connectivity to Alertmanager and TLS/DNS/endpoint settings. **Not every Prometheus release exposes this exact metric set with identical labels**, so verify against Prometheus's own `/metrics`.

### 12.3. Checking Alertmanager Metrics

Alertmanager can expose:

```promql
alertmanager_notifications_total
```

```promql
alertmanager_notifications_failed_total
```

Depending on version, they include labels such as `integration`/`receiver` for investigation. A rising failure rate indicates a notification delivery issue but **does not tell you which specific receiver failed until you inspect labels/logs**.

Use the **Alertmanager UI** to see which alerts are received, grouped, silenced, or inhibited. Check Alertmanager and receiver gateway logs if notifications do not arrive. Note that Prometheus does not natively read receiver logs: a dedicated logging/observability system is needed for end-to-end investigation.

### 12.4. Diagnostic Table by Bottleneck

| Observation | Primary suspect | Investigation direction |
| --- | --- | --- |
| Raw metric has data but rule is inactive | Incorrect `expr` filter, label mismatch, or logic bug | Run exact `expr` at the same evaluation timestamp |
| Rule stays Pending for a long time | `for` not yet met or series keeps changing identity | Check interval, labels, scrape gaps |
| Rule Firing in Prometheus, absent in Alertmanager | `alerting.alertmanagers` unconfigured, network/TLS error, queue | Alertmanager target status, notification errors |
| Alertmanager sees alert, receiver gets no message | Wrong route, silence/inhibition, webhook/email error | Route tree, silence list, delivery logs/metrics |
| Message arrives late | `for`, group wait, interval, retries, or queue | Build a timeline per layer |
| Multiple identical notifications | Differing labels between HA replicas, overlapping routes, independent AM clusters | Check label fingerprints, HA peers, `continue` flag |
| Alert does not resolve after condition clears | `keep_firing_for`, scrape gap, lost resolved notification | Check alert state in both systems |
| Alert vanishes when target disappears | Selector no longer has series rather than `up=0` | Design expected target inventory / no-data rule |

## 13. Runbook: PromQL Is Right, Yet On-Call Receives No Alert

An effective workflow follows the **direction of data flow**:

```mermaid
flowchart TD
    A["Symptom: no notification received"] --> B{"Does raw metric have fresh samples?"}
    B -->|No| C["Check scrape, discovery, relabeling, staleness"]
    B -->|Yes| D{"Run expr alone: any elements?"}
    D -->|No| E["Check selector, threshold, bool, rate, no-data"]
    D -->|Yes| F{"Is rule loaded and firing?"}
    F -->|No| G["Check rule_files, eval interval, for,<br/>evaluation errors, label identity"]
    F -->|Yes| H{"Did Alertmanager receive it?"}
    H -->|No| I["Check alertmanager targets,<br/>TLS/DNS, queue, and notify errors"]
    H -->|Yes| J{"Silenced/inhibited/routed elsewhere?"}
    J -->|Yes| K["Check route tree, group_by,<br/>silences, and inhibition"]
    J -->|No| L["Check receiver, auth, retries,<br/>notification failure metrics/logs"]
```

### 13.1. Step 1 — Verify Scrape and Metric

```promql
up{job="checkout"}
```

Then check the business metric needed in `expr`. If the metric was dropped by relabeling, the exporter failed, scrapes timed out, or discovery no longer keeps the target, Prometheus cannot generate an alert for a condition that has no input.

**Do not unconditionally use `or vector(0)`** to force an expression to "have a number": it can hide a total loss of the data source. An alert for missing metrics must explicitly define **which targets are expected to exist**.

### 13.2. Step 2 — Run `expr` Verbatim

For rule:

```promql
up{job="checkout"} == 0
```

run the exact same expression in the Prometheus UI at the most recent timestamp. Does it return elements with the expected `job/instance`? If not, inspect selectors and raw data. If it returns elements yet the rule is inactive, verify **the loaded rule file**, evaluation interval, rule engine errors, and timing differences between your manual query and the rule evaluation timestamp.

For ratios:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout",code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

inspect **numerator and denominator** separately. Mismatched labels cause vector matching to find no pair; a zero denominator can yield NaN/Inf; a too-short window may lack enough samples for `rate()`. These are PromQL/data issues, not Alertmanager issues.

### 13.3. Step 3 — Check Pending/Firing and Timing

Open **Prometheus Alerts/Rules** or call the API:

```bash
curl -fsS http://prometheus.monitoring.svc:9090/api/v1/alerts
```

The address is illustrative only. Distinguish:

- Alert **not in list**: rule is inactive or not loaded.
- Alert **pending**: condition is present but `for` has not elapsed.
- Alert **firing**: condition has been met long enough to be sent.
- Rule evaluation error: query may have errored or failed to run; check logs/metrics.

If `keep_firing_for` is set, an alert may keep firing after `expr` stops returning elements at the current time; this is **configured behavior**.

### 13.4. Step 4 — Check Prometheus → Alertmanager Connectivity

Open Alertmanager endpoints/targets status in Prometheus and check logs. Misconfigured hostnames, HTTP schemes, TLS trust, auth, or network policies can prevent a firing rule from **reaching Alertmanager**. Inspect Prometheus notification queue/error metrics.

If using two Alertmanager instances in **two unpeered clusters**, duplicate notifications may be sent twice. Check the actual cluster topology rather than just seeing two IPs in config.

### 13.5. Step 5 — Check Alertmanager UI and Receiver

If Alertmanager received the alert, verify:

- What label set does the alert have? Do `team` and `severity` match route requirements?
- Is an active silence matching these labels?
- Is an inhibition source active and matching `equal` labels?
- Did an earlier child route match, or did `continue` send across multiple routes?
- Is the group within `group_wait`/`group_interval` so the notification hasn't gone out yet?
- Does the receiver exist, are credentials/TLS valid, and did the webhook/email gateway respond successfully?

When notification delivery fails, Alertmanager can retry. However, a message delayed by receiver retries differs from **a rule not firing**. Use timestamps across Prometheus, Alertmanager, and the receiver to reconstruct a timeline instead of guessing.

### 13.6. Step 6 — Verify Resolved End-to-End

When the metric source recovers:

1. Verify `expr` no longer returns the alert instance.
2. Wait for `keep_firing_for` to expire if configured.
3. Check whether Prometheus alert state is inactive.
4. Check whether Alertmanager received and processed the resolved update according to delivery state.
5. Check whether the receiver has `send_resolved: true` if recovery notifications are expected.

Receiving no "resolved" message **does not necessarily mean it is still firing**: the receiver may be configured for firing-only, or Alertmanager processed it while the on-call channel does not send recovery messages. Conversely, a resolved message **does not automatically prove** the system is completely healthy if the alert expression only measures scrape status.

## 14. Syntax Checking and Testing Rules Before Production

### 14.1. Different Validation Tools for the Two Systems

For Prometheus files:

```bash
promtool check config prometheus.yml
promtool check rules checkout-alerts.yml
```

For Alertmanager files:

```bash
amtool check-config alertmanager.yml
```

These commands catch structural/syntax/config issues, but **do not prove** that an alert actually fires on current TSDB data or that a receiver has working network, secrets, send permissions, and valid endpoints. Runtime verification remains mandatory.

### 14.2. Using `promtool test rules` to Verify `for`

Example test file **illustrative only**, matching the `CheckoutInstanceScrapeDown` rule in Section 4:

```yaml
rule_files:
  - checkout-alerts.yml

evaluation_interval: 30s

tests:
  - interval: 30s
    input_series:
      - series: 'up{job="checkout",instance="checkout-b:8080"}'
        values: '1 0 0 0 0 0 0 0 0'

    alert_rule_test:
      - eval_time: 1m
        alertname: CheckoutInstanceScrapeDown
        exp_alerts: []

      - eval_time: 3m
        alertname: CheckoutInstanceScrapeDown
        exp_alerts:
          - exp_labels:
              job: checkout
              instance: checkout-b:8080
              severity: warning
              team: platform
            exp_annotations:
              summary: "Failed to scrape checkout-b:8080"
              description: "Prometheus cannot scrape target checkout/checkout-b:8080."
              runbook_url: "https://runbooks.example.internal/checkout/scrape-down"
```

With samples 30 seconds apart, the instance is DOWN starting at **0:30**; at **1:00** it is only pending, whereas at **3:00** it has lasted 2 minutes and is firing assuming no state reset. Run:

```bash
promtool test rules checkout-alerts.test.yml
```

To execute this for real, you must save the rule and test files **together in a test environment**. The example above does not create those files on your machine and has not been executed. Before running tests across Prometheus versions, check `keep_firing_for` semantics and supported timestamp/annotation fields in that version.

### 14.3. Testing Routes and Receivers

A passing rule test only proves **Prometheus rule** logic, not that Alertmanager routes correctly or that webhooks work. Also verify:

- Does a `severity="warning"` alert reach `platform-oncall`?
- Does a `severity="critical"` alert reach `critical-oncall`?
- Do two alerts sharing a group key merge into one notification as policy intends?
- Does a silence suppress the target notification for the right duration?
- When the alert recovers, does the receiver receive resolved if configured?

Only send test alerts to **authorized test receivers/gateways**; never push fake incidents to production on-call channels.

## 15. End-to-End Walkthrough: Three Instances, One Receiver

Suppose checkout has three replicas:

```text
At 12:00:
up{job="checkout",instance="a"} 1
up{job="checkout",instance="b"} 0
up{job="checkout",instance="c"} 0
```

The rule `up{job="checkout"} == 0` returns **two elements** (b, c). If they stay DOWN continuously past `for: 2m`, Prometheus has **two alert instances** with the same `alertname="CheckoutInstanceScrapeDown"` but different `instance` labels.

Alertmanager has route `group_by: ['alertname','job','team']`, so if both share `team="platform"`, they can be sent in **one notification** to `platform-oncall` after `group_wait`:

```text
Notification:
  Group: CheckoutInstanceScrapeDown / checkout / platform
  Firing alerts: 2
    - instance=b
    - instance=c
  Receiver: platform-oncall
```

Afterward:

- If **b** recovers while **c** stays DOWN, Prometheus updates b's state independently; Alertmanager can send a group update notification per `group_interval`/receiver rules.
- If **c** remains firing for hours, Alertmanager can re-notify per `repeat_interval`.
- If someone creates a silence only for `instance="c"`, notifications for c are suppressed for the silence duration; b **is not automatically silenced**.
- If a critical alert inhibits c's warning via `job/instance`, c can still be firing in Prometheus and present in Alertmanager, while the warning notification is suppressed.

This example illustrates three distinct levels:

1. **Two query elements** (PromQL).
2. **Two alert instances** (Prometheus).
3. **One notification group** potentially holding two alerts (Alertmanager).

Never infer that "Alertmanager sent one message = only one target is DOWN."

## 16. Common Design and Operational Mistakes

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Using `up == bool 0` alerts on every instance | `bool` keeps value-0 elements for UP series; rules check presence | Use `up == 0` without `bool` |
| `expr` has results in UI, yet rule isn't firing | `for` not yet met, different evaluation schedule, or changing label identity | Check Pending/ActiveAt/evaluation interval |
| A brief outage produces no notification | `for` and `group_wait` may intentionally filter/wait | Compare against response requirements and timeline |
| Rule firing, yet invisible in Alertmanager | Wrong `alerting.alertmanagers`, DNS/TLS/network error | Check alertmanager targets and Prometheus notification metrics |
| Alertmanager sees firing, yet sends nothing | Silence, inhibition, route/receiver, or `group_wait` | Check route tree, silences, notification logs |
| Duplicate messages from HA replicas | Different labels or unpeered AM instances | Normalize HA identity, check cluster topology |
| Same alertname yet message count spikes | Each Pod/route spawns a separate alert instance; overly granular group key | Design appropriate labels and grouping |
| Notification goes to wrong team | Wrong `team` label or route matcher/order error | Inspect actual labels, route order, and `continue` |
| Alert stays unresolved after metric recovers | `keep_firing_for` active or data not yet evaluated | Inspect Prometheus state, window, and timings |
| Resolved message never arrives | `send_resolved` disabled or receiver doesn't send | Check receiver config and delivery |
| Scrape metrics exist, yet alert vanishes when replica leaves discovery | No `up=0` for unmanaged targets | Combine with desired replicas / inventory source |
| Error ratio alert empty on service with zero 5xx | Numerator series absent, not numeric 0 | Design zero-error / no-data policy |
| One rule collides labels across two objects | Aggregation drops `cluster/instance` or labels overridden | Keep strong enough identity before alerting |
| `for` never reached | Dynamic label changes on every evaluation | Move dynamic data out of labels into annotations |
| Rule errors as replicas scale up | PromQL many-to-many vector matching / overloaded query | Check aggregation, matching keys, evaluation failures |
| Config valid, yet alerts aren't sent | Runtime error, secret, receiver endpoint, or `rule_files` not loaded | Test end-to-end on staging |
| Alert disappears because a Grafana panel has no data | Confusing datasource/dashboard query with rule engine | Check Prometheus rule UI/API directly |

### 16.1. Do Not Confuse Alertmanager with Grafana Alerting

Grafana has **its own alerting system** capable of evaluating expressions, creating rules, contact points, and notification policies. This lesson covers **Prometheus native alerting rules paired with Alertmanager**. A Grafana dashboard is purely a visualization tool unless you explicitly configure Grafana Alerting.

When both Prometheus Alertmanager and Grafana Alerting monitor the same symptom, the two systems can send **duplicate notifications**. Establish single ownership for each alert, severity/receiver policies, and on-call docs; never assume they deduplicate across each other just because they share a Prometheus datasource.

### 16.2. Reducing Alerting Cost and Cardinality

A rule generating alerts **per series** can turn into hundreds of thousands of alert instances if metrics carry dynamic label values. For instance, `http_requests_total{user_id=...}` blows up TSDB; keeping per-user series directly in `expr` also triggers an alert storm.

Best practices:

1. **Choose actionable units**: service, cluster, instance, or namespace—not request ID.
2. **Aggregate counters properly** using `rate` before `sum by` to strip unnecessary label dimensions.
3. **Retain labels needed for routing/triage**; for per-instance alerts, do not accidentally drop `instance`.
4. **Avoid templating timestamps into labels**, as it breaks alert identity stability.
5. **Monitor rule engine load**, alert instance counts, and notification rates after rolling out a new rule.
6. **Tune `for` and `group_by` to reduce noise**, but never use them to mask a broken expression or uncontrolled metric cardinality.

### 16.3. Securing the Notification Pipeline

Alert labels and annotations can contain system names, hostnames, or incident descriptions. When notifications travel through email, webhooks, or on-call SaaS, data can cross internal infrastructure boundaries. Therefore:

- Do not put passwords, tokens, customer data, session IDs, or sensitive payloads in labels/annotations.
- Store receiver credentials in a secret store or authorized secure configuration mechanism; use TLS when sending outside trusted networks.
- Restrict access to the Alertmanager API/UI: permission to create silences or alter routes directly affects alert delivery.
- Restrict permissions to modify rules and Alertmanager configs, keeping changes reviewed and audited.
- Periodically test backup notification channels; never let a single receiver/gateway become a single point of failure in on-call workflows.

## 17. Practice Exercises with Answers

### Exercise 1 — Two Targets DOWN, How Many Alerts Received?

PromQL at a timestamp:

```text
up{job="checkout",instance="a"} 1
up{job="checkout",instance="b"} 0
up{job="checkout",instance="c"} 0
```

Rule `up{job="checkout"} == 0` with `for: 0m`.

**Question:** How many elements does PromQL return, how many firing alert instances does Prometheus create, and how many notifications is Alertmanager guaranteed to send?

**Answer:** The query returns **two elements** (b, c), and Prometheus creates **two firing alert instances**. The notification count is **not fixed**: it could be one group containing both, or multiple groups/messages depending on `group_by`, routes, timers, silences, and receivers. Never assume "2 alerts = 2 messages."

### Exercise 2 — Why Does `bool` Cause False Alerts?

A colleague writes:

```promql
up{job="checkout"} == bool 0
```

**Question:** If an instance is UP, can it still create an alert instance?

**Answer:** **Yes**. The expression with `bool` keeps the element for the `up=1` series while setting its result value to **0**. Rules evaluate **element presence**, not whether sample 0 means false. Fix it to:

```promql
up{job="checkout"} == 0
```

### Exercise 3 — Calculating the `for` Timeline

A rule group evaluates every 30 seconds; `for: 2m`. A target first appears in query results at **10:00:30** and keeps appearing continuously.

**Answer:** Pending starts at **10:00:30**; if subsequent evaluations remain valid, by **10:02:30** 2 minutes have elapsed and it fires. This does not guarantee the receiver gets a message at exactly 10:02:30 due to Alertmanager delivery and grouping/delivery delays.

### Exercise 4 — Alert Firing, Yet No Message

Prometheus UI shows `CheckoutInstanceScrapeDown` as **Firing**, while Alertmanager UI **does not see the alert**.

**Answer:** Investigate **the connection between the two processes**, rather than editing `expr` first: check `alerting.alertmanagers`, DNS, endpoint scheme/TLS, firewall, Prometheus queue/errors, and logs. Only if Alertmanager has already received it should you investigate routes/silences/receivers.

### Exercise 5 — Alertmanager Receives It, Yet Suppresses It

Alertmanager UI shows a warning for instance B, but a critical alert with the same labels configured as an **inhibition source** is active. The warning is not sent.

**Answer:** This may be **correctly configured inhibition behavior**, not a lost rule. Check `source_matchers`, `target_matchers`, `equal`, and the critical alert's state. Verify whether `equal` omitted `cluster` or `namespace`, causing unrelated alerts to be inhibited. The warning alert can still be firing in Prometheus.

### Exercise 6 — Difference Between Silence and `for`

A maintenance team wants to mute notifications for instance C from 14:00 to 15:00; the `up==0` rule uses `for: 2m`.

**Answer:** Use a **time-bounded silence** matching the instance label (and appropriate `alertname`/`cluster`) in Alertmanager. `for` is the persistence duration **before firing** and must never be used as a maintenance schedule mechanism; changing `for: 1h` would delay alerts outside the maintenance window as well.

### Exercise 7 — HA Prometheus and Deduplication

Two replicas evaluate the same rule:

```text
Prometheus A: {alertname="InstanceDown",instance="a",replica="a"}
Prometheus B: {alertname="InstanceDown",instance="a",replica="b"}
```

**Answer:** The two label sets differ, so Alertmanager may treat them as **two alert identities** instead of deduplicating them as the same event. Design external labels/alert relabeling and Alertmanager HA appropriately. Never strip labels that distinguish two **genuinely different clusters** just to make them look identical.

### Exercise 8 — Alerting on a Target Missing from Discovery

The checkout job has three replicas. Replica C was dropped from discovery due to a config error; A and B still scrape normally.

**Question:** Is `up{job="checkout"} == 0` guaranteed to alert on C? Is `absent_over_time(up{job="checkout"}[10m])` guaranteed to alert on C?

**Answer:** **No** to both. If C is no longer a target, `up{instance="c"}` may not exist; meanwhile A/B ensure the job still has `up` in the range, so job-wide `absent_over_time` will not fire. You must check **desired replicas/expected targets** via inventory, Kubernetes, or an independent source.

### Exercise 9 — Recording Rule vs. Alerting Rule

A rule:

```yaml
- record: checkout:http_5xx:rate5m
  expr: sum(rate(http_requests_total{job="checkout",code=~"5.."}[5m]))
```

**Question:** Will configuring only this rule send notifications?

**Answer:** **No.** It computes and writes a new time series. To alert, add an **alerting rule** using that result (with appropriate thresholds/traffic/windows) and configure Prometheus to send to Alertmanager and the right receiver.

### Exercise 10 — Grouping Alerts vs. Aggregating Metrics

Three instances are DOWN; you want each instance to still have its own alert, yet the on-call engineer receives a single combined notification.

**Answer:** Keep `expr: up{job="checkout"} == 0` per instance and let Alertmanager `group_by` omit `instance`, e.g., `['alertname','job','team']`. Do not aggregate away `instance` in PromQL just to cut message count, as that loses per-target identity in the alert.

### Exercise 11 — Why Do Dynamic Labels Break `for`?

A rule adds:

```yaml
labels:
  observed_at: '{{ $value }}'
```

to an alert on a continuously increasing counter.

**Answer:** `$value` can change on every evaluation, causing the **alert's label set to change** and making alert identity unstable. The rule may fail to maintain the same alert across `for`, spawning new alerts or noise. Move dynamic values into **annotations**, keeping labels for stable identification/routing.

### Exercise 12 — Choosing the Right Testing Tools

You have three files: `prometheus.yml`, `checkout-alerts.yml`, and `alertmanager.yml`.

**Answer:** Use:

```bash
promtool check config prometheus.yml
promtool check rules checkout-alerts.yml
amtool check-config alertmanager.yml
```

For pending/firing logic, add `promtool test rules <test-file.yml>` once a test file is prepared. Passing syntax checks does not prove the notification pipeline works; test Alertmanager routes and receivers separately.

## 18. Production Prometheus Alerting Checklist

| Question to verify | Passing criteria |
| --- | --- |
| Are metrics reliable? | Scrape, discovery, relabeling, and counter semantics verified |
| Is `expr` business-meaningful? | Condition, units, window, and zero/no-data policy are clear |
| Is the alert properly scoped? | Labels retain cluster/service/instance enough for action |
| Was `bool` avoided where inappropriate? | Rule returns **only elements that should alert** |
| Are `for` and interval reasonable? | Tested against short/long outages and response requirements |
| Is `keep_firing_for` purposeful? | Reduces flapping without masking prolonged missing data |
| Is the rule loaded and evaluating? | Prometheus UI/API and rule evaluation metrics are healthy |
| Does Prometheus reach the right AM cluster? | Alertmanager targets, TLS/auth, and notification errors verified |
| Are HA labels consistent? | Alert identities match for the same incident, differ for distinct incidents |
| Are routes and receivers accurate? | Warnings/criticals reach the responsible receiving team |
| Is grouping balanced? | Avoids per-replica spam while preserving instance info |
| Are silences/inhibitions safe? | Narrow scope, clear owner, no accidental suppression of unrelated incidents |
| Is resolved handling understood? | `keep_firing_for` and receiver `send_resolved` behavior verified |
| Is the pipeline itself monitored? | Rule failures, notification failures, and AM/receiver health tracked |
| Are secrets and endpoints protected? | TLS, secret management, and proper API/UI access controls in place |
| Are runbooks and dashboards linked? | Notifications include helpful context/URLs for on-call engineers |
| Was it tested before rollout? | `promtool`, `amtool`, test rules, and staging receiver tests run |
| Can it be rolled back? | Rules/routing versioned, reload and config restoration procedure known |

## 19. Summary

**PromQL describes the condition. Prometheus alerting rules turn that condition into stateful alert instances. Alertmanager decides where, when, and whether notifications for those alerts are grouped, silenced, or inhibited.**

Operational flow to remember:

```text
Exporter --scrape--> Prometheus TSDB
                          |
                          v
                     PromQL expr
                          |
                          v
                    Alerting rule
              inactive -> pending -> firing
                          |
                          v
                 Prometheus sends alerts
                          |
                          v
                     Alertmanager
             group / dedup / route / inhibit / silence
                          |
                          v
                    Receiver / on-call
```

Three key takeaways:

1. **A PromQL result does not send notifications by itself.** You need an alerting rule, firing state, connection to Alertmanager, and a working receiver.
2. **One alert instance does not equal one notification.** Prometheus creates alert instances by labels; Alertmanager may batch multiple alert instances or suppress notifications without deleting the rule.
3. **Missing messages have many distinct causes.** Investigate sequentially from metric/`expr` to rule state, Prometheus → Alertmanager transport, route/silence/inhibition, and receiver.

When writing alerts for TSDB, scrape health, discovery, PromQL, latency, or cardinality, always define measurement scope, timing, identity, ownership, and remediation steps. A good alerting system ensures on-call engineers **receive actionable alerts**, rather than merely producing rows of firing state.

### Official References

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `alert`, `expr`, `for`, `keep_firing_for`, labels, and annotations.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): relationship between recording rules, rule groups, and the query engine.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `rule_files`, `evaluation_interval`, `alerting.alertmanagers`, and service discovery.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): behavior of comparison operators with/without `bool` when producing vectors for alerts.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): testing `for` and alert results with `promtool test rules`.
- [Prometheus — Alertmanager overview](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, inhibition, silences, routing, deduplication, and HA.
- [Prometheus — Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/): route tree, receivers, timings, inhibit rules, and notification settings.
- [Prometheus — Notification template examples](https://prometheus.io/docs/alerting/latest/notification_examples/): Alertmanager template data when formatting notification content.
