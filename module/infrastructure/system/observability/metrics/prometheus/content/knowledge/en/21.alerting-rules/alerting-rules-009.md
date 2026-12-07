# Configuring Delivery to Alertmanager and End-to-End Path Verification

An alert appears as **Firing** in the Prometheus UI, yet zero messages arrive for the operations on-call team. That does not mean the PromQL rule is broken: Prometheus might not have discovered Alertmanager, TLS might be failing, Alertmanager might be waiting on `group_wait`, the alert might be silenced/inhibited, a route might target a different receiver, or the webhook might be failing. Looking only at `expr` output cannot prove the alert delivery path works.

This lesson belongs to the **Alerting Rules** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, connecting Prometheus operations from time-series modeling, scraping, discovery, and relabeling to PromQL, recording/alerting rules, TSDB, Grafana, and performance/cardinality. The focus is **configuring Prometheus to deliver alerts to Alertmanager** and **verifying every hop from data condition to receiver delivery**, including alert resolution.

**Clarify responsibilities upfront:** Prometheus **evaluates expressions and decides Pending/Firing**; Alertmanager **receives firing alerts, identifies/deduplicates, groups, routes, silences/inhibits, and sends notifications**. Alertmanager never runs PromQL to decide whether a service is failing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the hops **metrics → rule evaluation → firing alert → Alertmanager API v2 → route → receiver**.
2. Distinguish `alerting.alertmanagers` in `prometheus.yml` from `route` and `receivers` in `alertmanager.yml`.
3. Write a minimal config for Prometheus to push alerts via API v2 and Alertmanager to forward them to a **lab webhook receiver**.
4. Distinguish **Pending**, **Firing**, **Resolved** states and timers `for`, `group_wait`, `group_interval`, `repeat_interval`.
5. Use `promtool` and `amtool` to validate configurations before loading.
6. Verify each hop via `/api/v1/rules`, `/api/v1/alerts`, `/api/v1/alertmanagers`, `/api/v2/alerts`, and receiver logs.
7. Safely trigger test alerts in a lab, then verify **both firing and resolved notifications**.
8. Diagnose cases where Prometheus fires yet Alertmanager receives nothing, or Alertmanager receives yet delivers nothing.
9. Recognize the impact of label sets, external labels, alert relabeling, silences/inhibition, HA, TLS, and networking.
10. Design an operational checklist and metrics monitoring **the alerting pipeline itself**.

## 2. Alert Delivery Architecture

```mermaid
flowchart LR
    APP["Application / exporter"] --> SCR["Prometheus scrape"]
    SCR --> TSDB["TSDB: time series"]
    TSDB --> EVAL["PromQL rule evaluation"]
    EVAL -->|Pending, not sent yet| P["Prometheus Alerts UI"]
    EVAL -->|Firing| SEND["Notification queue / HTTP client"]
    SEND -->|POST API v2| AM["Alertmanager"]
    AM --> GROUP["Dedup, grouping, routing"]
    GROUP --> FILTER["Silences, inhibition, time intervals"]
    FILTER --> RCV["Receiver: webhook / email / paging"]
    RCV --> HUMAN["On-call engineer / downstream system"]
```

Prometheus data sources can be collected via `static_configs` or service discovery and transformed by target/metric relabeling. Those steps determine **which series exist and which labels they carry**; those labels can later become alert labels. Thus scrape/discovery bugs sometimes leave rules **without data**, generating no alerts to send.

| Component | Responsibility | Primary config location |
|---|---|---|
| Exporter / instrumentation | Exposes metrics, labels, Counters/Gauges | Application or exporter |
| Prometheus scrape | Collects and stores samples | `prometheus.yml` |
| Alerting rule | Defines condition, `for` wait, labels/annotations | `alerts.yml` in `rule_files` |
| Prometheus alert delivery | Discovers Alertmanager and pushes alerts over HTTP | `alerting.alertmanagers` in `prometheus.yml` |
| Alertmanager | Groups, routes, deduplicates, reduces noise | `alertmanager.yml` |
| Receiver | Receives and processes notifications | `receivers` and downstream integrations |

**Two separate HTTP paths:** Prometheus typically posts to **Alertmanager API v2**, e.g., `http://alertmanager:9093/api/v2/alerts`. Alertmanager later sends a **webhook POST** to the receiver's own endpoint, e.g., `http://webhook-listener:8080/alertmanager`. Never put a receiver URL directly in `alerting.alertmanagers`, and never configure Prometheus's URL as a receiver in place of Alertmanager.

## 3. Three Lifecycle States of an Alert

Given a rule:

```yaml
- alert: ExampleHighErrorRate
  expr: job:http_5xx:ratio5m{job="api"} > 0.05
  for: 2m
  labels:
    severity: warning
  annotations:
    summary: "Job api HTTP 5xx ratio exceeded 5%"
```

| State | When | Sent to Alertmanager? |
|---|---|---|
| **Inactive** | Expression returns no breaching elements | **No**, except clearing a previously firing alert |
| **Pending** | Expression holds, yet `for` has not continuously elapsed | **Not yet** sent as firing |
| **Firing** | Condition held for `for` (or rule omits `for`) | **Yes**, Prometheus begins sending/refreshing to configured Alertmanagers |
| **Resolved** | Previously firing alert stops holding or terminates per rules | Prometheus updates state; Alertmanager may emit resolved notifications per receiver and timing |

**Note:** Alertmanager UI shows received **firing/active** alerts, not Prometheus Pending rules. Checking Alertmanager while a rule is Pending and seeing an empty list is normal behavior. Start debugging at **Prometheus Alerts/Rules** to confirm whether the rule ever entered Firing.

### 3.1. `for` Is Not `group_wait`

- `for: 2m` belongs to the **Prometheus rule**: condition must stay true long enough to become Firing.
- `group_wait: 30s` belongs to the **Alertmanager route**: Alertmanager holds a new group briefly to gather more alerts and let inhibition apply before the first notification.
- `group_interval` belongs to **Alertmanager**: interval for checking updates in a previously notified group.
- `repeat_interval` belongs to **Alertmanager**: reminder interval when an unchanged group keeps firing.

If a rule has `for: 2m` and a route has `group_wait: 30s`, the first notification **cannot** arrive during Pending. Real timings also depend on evaluation intervals, network latency, batching, and receivers; never treat summed durations as absolute bounds.

## 4. Minimal Lab Stack and Safety Scope

We use four components:

```text
Prometheus Server  :9090
Alertmanager       :9093
Webhook listener   :8080
Prometheus rule    DemoAlertDelivery
```

**Example networking convention:** hostnames `prometheus`, `alertmanager`, and `webhook-listener` are service names on **the same internal container/DNS network**. When running all three directly on one host, substitute appropriate addresses such as `127.0.0.1:9093` when truly sharing the host. Inside a container, `localhost` refers to **that container itself**, not sibling containers or necessarily the host.

The lab uses a webhook receiver that prints JSON to the console. **Never** expose this receiver to the Internet or route it to real email/pagers. The test rule `vector(1)` is strictly for the lab—**never deploy it to production**, as it stays permanently firing and spams receivers or pagers.

Config snippets below are **templates for learners to create in a lab environment**; this article does not create runtime config files in the documentation repository.

## 5. Prometheus Configuration: `prometheus.yml`

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s
  external_labels:
    cluster: observability-lab

rule_files:
  - /etc/prometheus/alerts.yml

alerting:
  alertmanagers:
    - api_version: v2
      scheme: http
      timeout: 10s
      static_configs:
        - targets:
            - alertmanager:9093

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets:
          - prometheus:9090
```

**Explanation:**

1. `evaluation_interval: 15s` sets the default rule evaluation cadence; groups can override `interval`.
2. `rule_files` points to the **path inside Prometheus's runtime environment** for `alerts.yml`, not the Alertmanager config file.
3. `alerting.alertmanagers` defines **where Prometheus pushes alerts**. `api_version: v2` is required on modern Prometheus; Alertmanager API v1 was removed in newer releases.
4. `scheme: http` suits only trusted lab networks. In production, use HTTPS/mTLS or a secured reverse proxy.
5. `static_configs.targets` specifies the host:port of the **Alertmanager Server** (HTTP API destination), not the webhook receiver port.
6. `external_labels.cluster` identifies the lab's alert source. External labels can be attached when delivering alerts to Alertmanager; see the HA section on deduplication.

**Scraping Prometheus itself is not required for `vector(1)` to work**, since `vector(1)` synthesizes a vector in PromQL, yet `scrape_configs` provides Prometheus Server self-metrics to inspect the test system.

### 5.1. Alertmanager Discovery Beyond `static_configs`

In cloud/Kubernetes deployments, Alertmanager can be discovered via `kubernetes_sd_configs`, `file_sd_configs`, or matching service discovery mechanisms. `relabel_configs` inside `alertmanagers` selects/transforms **Alertmanager target endpoints**, unlike `alert_relabel_configs` which transforms **labels on alerts prior to sending**.

**Keep them distinct:**

| Mechanism | Operates on |
|---|---|
| `scrape_configs[*].relabel_configs` | Scrape targets |
| `scrape_configs[*].metric_relabel_configs` | Samples before local ingest |
| `alerting.alertmanagers[*].relabel_configs` | Discovered Alertmanager targets |
| `alerting.alert_relabel_configs` | Labels of alerts **before sending** to Alertmanager |

Never put `alert_relabel_configs` inside `scrape_configs` expecting Prometheus to alter alert labels. Never try to use metric relabeling to "patch" already-created alerts.

## 6. Test Rule Configuration: `alerts.yml`

```yaml
groups:
  - name: alert-delivery-lab
    interval: 15s
    rules:
      - alert: DemoAlertDelivery
        expr: vector(1)
        for: 30s
        labels:
          severity: warning
          team: observability-lab
          environment: lab
        annotations:
          summary: "Testing Prometheus → Alertmanager alert delivery path"
          description: "Simulated alert with value {{ $value }}; lab use only."
          runbook_url: "https://prometheus.io/docs/alerting/latest/alertmanager/"
```

On every evaluation, `vector(1)` returns one element with value 1, so the condition stays continuously present. `for: 30s` requires persistence across evaluations before entering **Firing**.

An alert instance is identified by its **label set**, comprising `alertname`, rule labels, plus any labels attached at appropriate stages. `annotations` carry explanatory context without participating in identity/deduplication. In practice, labels should represent routing/ownership dimensions like `team`, `severity`, `environment`, `cluster`; avoid request IDs, timestamps, or dynamic strings that mutate fingerprints constantly.

### 6.1. Validating and Keeping the Test Rule Safe

```bash
promtool check rules /etc/prometheus/alerts.yml
```

This checks only rule structure and syntax; it **does not send a notification** or prove webhooks received anything. After finishing the lab, **delete/disable** the test rule to stop perpetual alerts. Replacing `expr` with `vector(0) > 0` makes the instant vector empty so the alert leaves Firing on the next evaluation (unless `keep_firing_for` or similar is configured).

### 6.2. Real Rules Using Metric Sources

```yaml
groups:
  - name: checkout-production
    interval: 30s
    rules:
      - alert: CheckoutHigh5xxRate
        expr: |
          (
            sum by (job, environment) (
              rate(http_requests_total{
                job="checkout",
                environment="production",
                status=~"5[0-9]{2}"
              }[5m])
            )
            /
            on (job, environment)
            sum by (job, environment) (
              rate(http_requests_total{
                job="checkout",
                environment="production"
              }[5m])
            )
          ) > 0.05
        for: 10m
        labels:
          severity: warning
          team: checkout
        annotations:
          summary: "HTTP 5xx ratio exceeded 5% on {{ $labels.job }}"
          description: "Current value: {{ $value }} (0–1 ratio)."
```

**Limitations of the real example:** if the 5xx numerator lacks series, division may return no result for that job; if the denominator is 0, the ratio becomes `NaN`. Define zero-fallback/no-traffic policies and independent scrape monitoring per SLO requirements. Before production, verify exporter HTTP status label names, check traffic rates, and unit-test rules on fixtures.

## 7. Alertmanager Configuration: `alertmanager.yml`

```yaml
global:
  resolve_timeout: 5m

route:
  receiver: lab-webhook
  group_by: [alertname, team, environment]
  group_wait: 10s
  group_interval: 30s
  repeat_interval: 5m

receivers:
  - name: lab-webhook
    webhook_configs:
      - url: http://webhook-listener:8080/alertmanager
        send_resolved: true
```

### 7.1. Reading Top to Bottom

- `route.receiver` is the **root route**'s default receiver. Any alert not routed by matching child routes lands here.
- `group_by` defines labels used to **batch multiple alert instances into one notification group**. It does not alter individual alert identities.
- `group_wait: 10s` briefly holds a new group before first delivery; alerts that resolve before this expires may emit no notification.
- `group_interval: 30s` is the cadence for checking updates within a group **after its first notification**.
- `repeat_interval: 5m` applies when a group has no new changes yet remains firing. Set it as a **multiple of `group_interval`**.
- `webhook_configs.url` is the HTTP URL **called by Alertmanager**—here the lab listener, never Prometheus's endpoint.
- `send_resolved: true` lets the webhook receive resolved notifications per Alertmanager notification logic. It **does not guarantee** Pending-only alerts generate resolved messages.

**Difference from `for`:** `group_wait`, `group_interval`, and `repeat_interval` affect only Alertmanager notifications; they do not change when Prometheus marks an alert Firing.

### 7.2. `resolve_timeout` Is Not a Fixed Expiry for All Alerts

`global.resolve_timeout` mainly governs expiration for alerts **that omit an explicit `endsAt`** when the alert source stops refreshing them. Prometheus actively refreshes and updates alert lifecycles; never read `resolve_timeout: 5m` as "every alert auto-closes after exactly 5 minutes."

### 7.3. Validating Alertmanager Config

```bash
amtool check-config /etc/alertmanager/alertmanager.yml
```

`amtool check-config` verifies syntax/structure such as receiver names, routes, and integration settings. It **does not POST to real webhooks**, validate downstream passwords/tokens, or prove DNS/networking works.

If invalid, fix and recheck before reloading. Never modify production routes to debug casually, as you could misroute batches of live alerts.

## 8. Simple Webhook Listener to Observe Notifications

A lab webhook receiver can be written with Python's standard library. This code is strictly for **controlled internal networks**—no auth/TLS, no durable storage, and no deduplication:

```python
# webhook_listener.py -- lab use only
import json
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        size = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(size)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.send_response(400)
            self.end_headers()
            return
        print(
            json.dumps(
                {
                    "receiver": payload.get("receiver"),
                    "status": payload.get("status"),
                    "groupLabels": payload.get("groupLabels"),
                    "alerts": payload.get("alerts"),
                },
                ensure_ascii=False,
                indent=2,
            ),
            flush=True,
        )
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok\n")


HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Run on a host/container on the lab network:

```bash
python3 webhook_listener.py
```

When running in Docker, ensure `webhook-listener` resolves to the right container and port 8080. If the listener runs directly on the host while Alertmanager runs in a container, `http://127.0.0.1:8080` **inside the Alertmanager container** will not reach the host. Use proper DNS, bridge networking, or gateway addresses rather than opening public ports.

**Note:** HTTP 2xx from the listener proves only that the listener received and accepted the HTTP request—**not that downstream paging/email delivered to humans**. In this lab, the console listener is our **final observable destination**, verifying end-to-end delivery to the configured receiver.

## 9. What Is Inside an Alertmanager Webhook Payload?

A condensed sample notification structure:

```json
{
  "receiver": "lab-webhook",
  "status": "firing",
  "groupLabels": {
    "alertname": "DemoAlertDelivery",
    "team": "observability-lab",
    "environment": "lab"
  },
  "commonLabels": {
    "alertname": "DemoAlertDelivery",
    "team": "observability-lab",
    "environment": "lab",
    "severity": "warning",
    "cluster": "observability-lab"
  },
  "alerts": [
    {
      "status": "firing",
      "labels": {
        "alertname": "DemoAlertDelivery",
        "team": "observability-lab",
        "environment": "lab",
        "severity": "warning",
        "cluster": "observability-lab"
      },
      "annotations": {
        "summary": "Testing Prometheus → Alertmanager alert delivery path"
      },
      "startsAt": "2026-01-01T00:00:00Z",
      "endsAt": "2026-01-01T00:05:00Z",
      "generatorURL": "http://prometheus:9090/graph"
    }
  ]
}
```

**This JSON is illustrative**, not output from a live system: timestamps, `generatorURL`, label counts/values, and extra fields (`version`, `externalURL`, `groupKey`, `commonAnnotations`, `truncatedAlerts`, etc.) vary by setup. Notably, a Firing alert still carries an `endsAt` in the future because Prometheus refreshes its state continuously; **never assume an existing `endsAt` means the alert resolved**. Inspect `status` and lifecycle updates.

### 9.1. Labels, Annotations, and `groupLabels`

| Field | Role |
|---|---|
| `alerts[].labels` | Identity and attributes of each individual alert instance |
| `alerts[].annotations` | Human-readable details such as summary/description/runbook; does not identify alerts |
| `groupLabels` | Label values used as the notification group key |
| `commonLabels` | Labels shared identically across every alert in the notification |
| `status` | Notification group status (`firing`/`resolved`) |
| `alerts[].status` | Status of each individual alert in the group |

**One notification can hold multiple alerts**, and an alert may stay Firing in Alertmanager with no new notification sent due to deduplication/timers. Webhook consumers must iterate **over the `alerts[]` list** rather than assuming one alert per POST.

## 10. Preparing and Checking Before Starting the Lab

Before loading configs:

```bash
# Use exact file paths inside the environment containing promtool/amtool.
promtool check rules /etc/prometheus/alerts.yml
promtool check config /etc/prometheus/prometheus.yml
amtool check-config /etc/alertmanager/alertmanager.yml
```

All three commands should exit with **status 0** on valid files. Verify non-syntax requirements:

1. Prometheus **actually mounts** `prometheus.yml` and `alerts.yml` at the expected paths.
2. Alertmanager has its own `alertmanager.yml`, and receiver `lab-webhook` matches the route.
3. Hostname `alertmanager` seen by **Prometheus** and `webhook-listener` seen by **Alertmanager** resolve inside the lab network.
4. Port 9093 is reachable from Prometheus to Alertmanager, and port 8080 from Alertmanager to the listener.
5. `api_version: v2` and URL paths are valid; do not send alerts to deprecated Alertmanager `/api/v1/alerts`.
6. No pre-existing silences, inhibitions, or routes mute or hijack the test alert.

Once all services are running, check readiness:

```bash
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsS http://127.0.0.1:9093/-/ready
```

`127.0.0.1` assumes ports are published to the host running `curl`. Passing readiness probes only proves HTTP endpoints are ready—**not** that alerts traverse the full pipeline.

## 11. End-to-End Walkthrough: Verifying Every Hop

Proceed strictly in order, collecting evidence at each hop.

### Hop 1 — Has Prometheus Loaded the Rule?

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'
```

Look for group `alert-delivery-lab`, rule `DemoAlertDelivery`, expression `vector(1)`, `for`, and evaluation health. In the Prometheus UI, **Status → Rules** or **Alerts** (depending on version) displays the same state.

**If the rule is missing**, inspect `rule_files`, mount paths, reload errors, and Prometheus logs—do not troubleshoot Alertmanager networking before Prometheus generates the alert.

### Hop 2 — Has the Rule Transitioned Pending → Firing?

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

Look for `alertname="DemoAlertDelivery"` in `pending` or `firing`. `expr: vector(1)` always returns an element, yet `for: 30s` needs evaluation cycles to transition.

**Pending is not a delivery failure.** Until Firing, Prometheus has no firing alert to forward. If stuck Pending forever, check `evaluation_interval`, changing labels/expr across evaluations, CPU load, or rule group evaluation failures.

### Hop 3 — Did Prometheus Discover the Right Alertmanager?

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alertmanagers'
```

Output lists `activeAlertmanagers` and `droppedAlertmanagers`. Your lab Alertmanager URL must appear in **active** with matching `scheme`/host/port/API path.

**Note:** "active" means the endpoint is configured/discovered as a delivery target, **not** that POSTs succeed or downstream receivers work. A wrong URL can still appear in discovery while failing connections continuously.

### Hop 4 — Did Alertmanager Receive the Alert?

```bash
curl -fsS 'http://127.0.0.1:9093/api/v2/alerts'
```

Find `DemoAlertDelivery` with `team`/`environment`/`severity` labels. Alertmanager UI also provides label filters and silence status. If Prometheus is Firing yet Alertmanager lacks the alert, check DNS, TLS/auth, HTTP errors, notification queue, Alertmanager logs, and **Prometheus → Alertmanager** networking.

To inspect managed groups:

```bash
curl -fsS 'http://127.0.0.1:9093/api/v2/alerts/groups'
```

The groups API shows the selected receiver and group labels. **Presence in Alertmanager does not guarantee notification dispatch**, because grouping, deduplication, silences, inhibition, and time intervals apply next.

### Hop 5 — Did the Webhook Receiver Get the POST?

Watch `webhook-listener` logs. You should see JSON with `receiver="lab-webhook"`, status `firing`, and `alerts[].labels.alertname="DemoAlertDelivery"`.

If Alertmanager UI displays the alert yet the listener sees nothing, check:

- Did routes and child routes pick the expected `receiver`?
- Is the alert `silenced` or `inhibited`?
- Has `group_wait` elapsed while the alert remained firing?
- Did `mute_time_intervals` / `active_time_intervals` exclude the current time?
- Is the listener genuinely reachable from **Alertmanager**?
- Did the webhook return 2xx, 4xx, 5xx, or time out?
- Do Alertmanager notification logs and metrics show integration errors?

**Never test using real email/pager channels** when you only need to prove the pipeline. An internal webhook returning HTTP 200 and logging payloads proves delivery without waking on-call engineers.

## 12. Evidence Table Across All Hops

| Stage | Question | Evidence / tool |
|---|---|---|
| Rule file | Valid syntax and expression? | `promtool check rules` |
| Prometheus config | Points to Alertmanager API v2? | `promtool check config`, `/api/v1/status/config` |
| Rule engine | Rule loaded and evaluating? | `/api/v1/rules?type=alert` |
| Alert state | Pending or Firing? | `/api/v1/alerts`, `ALERTS{alertstate="firing"}` |
| AM discovery | Alertmanager target active? | `/api/v1/alertmanagers` |
| HTTP transport | POSTs succeeding? | Prometheus notification queue/error metrics & logs |
| Alertmanager ingress | Alert received with expected labels? | `/api/v2/alerts` |
| Routing / grouping | Which receiver does the group hit? | `/api/v2/alerts/groups` and route config |
| Suppression | Silenced/inhibited/muted? | Alertmanager UI/API |
| Notification | Receiver called? | Alertmanager metrics/logs, receiver logs |
| Consumer | Accepted and processed? | HTTP status + webhook consumer app |
| Recovery | Resolved notification observed? | Flip rule to inactive, inspect AM & receiver |

Crucially, **never skip evidence hops**. Prometheus UI showing "Firing" proves only that the rule engine marked it Firing; it proves nothing about Alertmanager visibility or notification delivery.

## 13. Safely Testing the Resolved Lifecycle

Once you have confirmed the webhook received a `firing` notification, edit **only in the lab environment**:

```yaml
groups:
  - name: alert-delivery-lab
    interval: 15s
    rules:
      - alert: DemoAlertDelivery
        expr: vector(0) > 0
        for: 30s
        labels:
          severity: warning
          team: observability-lab
          environment: lab
        annotations:
          summary: "Testing resolved notification"
```

`vector(0) > 0` returns an empty instant vector because non-`bool` comparison filters out value-0 elements. From the next evaluation onward, the prior alert clears (assuming no `keep_firing_for`).

After validating configs and reloading Prometheus cleanly, check:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
curl -fsS 'http://127.0.0.1:9093/api/v2/alerts'
```

In the webhook listener, expect a **matching resolved notification** provided the firing alert was previously sent, the receiver sets `send_resolved: true`, Alertmanager routing/timers allow it, and no silence/inhibition blocks it. Timing depends on `group_interval` and deduplication; **it may not arrive the exact second the rule changed**.

If an alert only entered Pending and cleared before `group_wait` or before its first notification, **neither firing nor resolved** is sent—that is normal behavior, not a resolution bug. Run a complete end-to-end cycle confirming firing delivery before testing resolved.

### 13.1. What Changes If `keep_firing_for` Is Set?

An alerting rule might include:

```yaml
- alert: IntermittentServiceFailure
  expr: probe_success{job="blackbox"} == 0
  for: 2m
  keep_firing_for: 5m
```

`keep_firing_for` lets Prometheus **hold firing status briefly** after the expression stops matching, curbing intermittent recovery flapping. It is distinct from Alertmanager's `group_wait` and `repeat_interval`. When testing resolution, account for this hold period.

**Never conclude resolved notifications are broken while Prometheus intentionally holds Firing.** Always inspect rule config and source state first.

## 14. Separating Alerts from Notifications: Deduplication and Grouping

An HTTP job with five downed instances can spawn **five alert instances** with differing `instance` labels, yet Alertmanager can send **one notification listing all five** if `group_by` uses only `alertname`, `job`, `environment`.

Example:

```yaml
route:
  receiver: platform-oncall
  group_by: [alertname, job, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

**Never count received messages to estimate alert count.** Inspect `alerts[]` inside the payload and `groupLabels`. Likewise, a group staying firing does not make Alertmanager re-send every `evaluation_interval`; deduplication and repeat timers govern re-delivery.

### 14.1. Grouping Does Not Alter Alert Fingerprints

When two alerts differing in `instance` share one notification group, they remain **two distinct alert instances**. Dropping or overwriting `instance` via `alert_relabel_configs` before sending turns them into **identical label sets**, causing Alertmanager to deduplicate them into one alert—an identity change with real consequences, not mere message grouping.

To batch messages and cut noise, tune `group_by` and routing before stripping identifying alert labels.

## 15. Route Trees: Handling Multiple Receiving Teams

Sample production configuration:

```yaml
route:
  receiver: platform-default
  group_by: [cluster, alertname, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: checkout-oncall
      matchers:
        - team="checkout"
        - severity=~"warning|critical"
      group_by: [alertname, service, environment]
    - receiver: database-oncall
      matchers:
        - team="database"
      group_by: [alertname, cluster, database]

receivers:
  - name: platform-default
    webhook_configs:
      - url: https://hooks.internal.example/platform
  - name: checkout-oncall
    webhook_configs:
      - url: https://hooks.internal.example/checkout
  - name: database-oncall
    webhook_configs:
      - url: https://hooks.internal.example/database
```

**This is an illustrative configuration**; `hooks.internal.example` URLs do not represent real endpoints. Production integrations use Slack, email, PagerDuty, Opsgenie, or internal webhooks with proper secrets and security controls.

**How routing works:**

1. Root route is always the entry point and holds the default receiver.
2. Alertmanager evaluates child routes in declaration order; matching routes apply.
3. Once a child route matches without `continue: true`, evaluation of **sibling routes** stops; deeper nested routes still follow the tree.
4. If no child route matches, the root receiver handles the alert.
5. Settings such as `group_wait`/`group_interval`/`repeat_interval` can be inherited from parents depending on config; `group_by` changes batching without mutating alert labels.

**Never fix an unmatched route by stuffing every team into a broad regex matcher**; that risks leaking or misrouting sensitive alerts. Verify actual alert labels and route matchers step by step.

## 16. Silences, Inhibition, and Mutes Do Not Mean Lost Alerts

Alertmanager can **receive and hold alert state while intentionally suppressing notifications**.

| Mechanism | Purpose | Example |
|---|---|---|
| **Silence** | Suppresses notifications matching a matcher set for a time window, typically for maintenance | Database upgrade underway |
| **Inhibition** | Firing source alert suppresses related target alerts | `NodeDown` mutes noisy `ServiceDown` alerts on the same node |
| **mute_time_intervals** | Mutes a route during defined hours/days | Low-priority alerts muted outside business hours |
| **active_time_intervals** | Sends on a route only during defined hours | Shift-based escalation |
| **Grouping/dedup** | Batches/avoids re-sending unchanged notifications | Multiple instances with same `alertname` combined into one message |

### 16.1. Inhibition Example

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="NodeDown"
    target_matchers:
      - severity="warning"
    equal:
      - cluster
      - instance
```

When `NodeDown` is firing for a given `cluster,instance`, warnings sharing that `cluster,instance` can be inhibited. **Crucial warning:** if a label in `equal` is **missing on both sides**, Alertmanager treats both as equal for that label. Ensure source and target carry consistent scope labels to avoid suppressing alerts overly broadly.

### 16.2. Debugging When Alertmanager Has the Alert Yet Receiver Gets Nothing

Check silence/inhibition state in UI/API and verify:

- Exact receiver picked by routing.
- Whether the group cleared `group_wait`.
- Whether the alert is silenced, inhibited, or muted by a time interval.
- Whether a similar notification already went out and sits inside `repeat_interval`.
- Whether the webhook/downstream returned 2xx.

**Never assume an alert appearing in `/api/v2/alerts` must fire a notification immediately.** Suppression may be intentional or a misconfiguration.

## 17. Alert Labels, `external_labels`, and HA Prometheus

### 17.1. Label Precedence and Uniqueness

An alert carries source labels from PromQL, labels declared on the rule, and external labels attached by Prometheus on delivery. Once sent to Alertmanager, **labels determine alert identity**; annotations do not affect fingerprints.

Adding a time-varying label:

```yaml
labels:
  severity: warning
  request_id: "{{ $value }}"
```

constantly mutates the label set and spawns brand-new alerts instead of updating the existing one; `request_id` here is an **anti-pattern**, not a recommended practice. Put changing values in **annotations** for context, keeping labels stable and low-cardinality.

### 17.2. Two HA Prometheus Servers Evaluating the Same Alert

Suppose two Prometheus replicas `prom-a` and `prom-b` scrape and evaluate the same rule:

```yaml
global:
  external_labels:
    cluster: production
    prometheus_replica: prom-a
```

The second replica sets `prometheus_replica: prom-b`. Sent unmodified, Alertmanager sees **two distinct alert identities** for the same incident because their label sets differ.

A common pattern letting Alertmanager deduplicate HA Prometheus alerts:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
  alertmanagers:
    - api_version: v2
      static_configs:
        - targets:
            - alertmanager-1:9093
            - alertmanager-2:9093
```

**Explanation:**

- `alert_relabel_configs` runs **after external labels** right before pushing alerts to Alertmanager.
- Drop only the **HA replica identifier** when both Prometheus servers truly evaluate identical logical alerts. Never drop `cluster`, `environment`, or `instance` where they distinguish separate systems.
- With an Alertmanager HA cluster, configure Prometheus to push to **all Alertmanager replicas** per HA design, not a single fragile endpoint. Alertmanager peers gossip silence/notification state to deduplicate messages across the cluster; configure cluster peering and networking explicitly.

**Never add `alert_relabel_configs` to production** before verifying external labels and deduplication requirements. Dropping a label that separates distinct business alerts breaks identity and causes false suppression.

## 18. Secure Connectivity: HTTP(S), Authentication, and Secrets

Lab networks allow `scheme: http`; production must treat Prometheus → Alertmanager and Alertmanager → Receiver links as carrying **potentially sensitive operational data** needing TLS, authentication, and network controls.

### 18.1. Prometheus Calling Alertmanager Over HTTPS

```yaml
alerting:
  alertmanagers:
    - api_version: v2
      scheme: https
      static_configs:
        - targets: [alertmanager.internal.example:9093]
      tls_config:
        ca_file: /etc/prometheus/pki/ca.crt
      authorization:
        credentials_file: /etc/prometheus/secrets/alertmanager-token
```

This example **assumes** Alertmanager or a front-end proxy enforces TLS and Bearer authentication. Standalone Alertmanager **does not become a protected endpoint automatically** merely because Prometheus sends a bearer token; configure matching server/proxy auth. CA and secret files must exist inside the Prometheus container with proper read permissions.

### 18.2. Alertmanager Calling an HTTPS Webhook

```yaml
receivers:
  - name: secure-webhook
    webhook_configs:
      - url: https://hooks.internal.example/prometheus-alerts
        send_resolved: true
        http_config:
          authorization:
            credentials_file: /etc/alertmanager/secrets/webhook-token
```

**Never hardcode API keys/tokens** in lab guides, Git, or annotations. For Slack/email/paging, use `*_file` fields, secret managers, or Kubernetes Secrets supported by your version/integration, enforcing least privilege and rotation.

### 18.3. Common Security Errors During End-to-End Checks

| Symptom | Possible cause | Investigation |
|---|---|---|
| TLS handshake failure | Missing CA, mismatched hostname/SAN, bad proxy cert | Check CA chain, DNS, and server certificate |
| HTTP 401/403 from Alertmanager | Missing/wrong token, proxy auth mismatch | Check auth config and mounted secret |
| HTTP 404 | Wrong API path, reverse proxy `path_prefix`, or webhook URL | Check actual path and ingress rewrites |
| Connection refused | Wrong host/port or service not listening | Check process, network policy, and listener |
| Timeout | Routing/firewall, DNS, upstream overload, or slow webhook | Test connectivity from the exact source pod/container |

**Avoid** `insecure_skip_verify: true` as a permanent "quick fix" for CA issues: it disables TLS peer identity verification. Use trusted certificates and matching paths/hostnames instead.

## 19. API v2 Paths, `path_prefix`, and Reverse Proxies

In standard setups, Prometheus sends to Alertmanager API v2 at `/api/v2/alerts`. If Alertmanager sits behind a reverse proxy under a path prefix, `path_prefix`/rewrites/ingress must match consistently.

```yaml
alerting:
  alertmanagers:
    - api_version: v2
      scheme: https
      path_prefix: /alertmanager
      static_configs:
        - targets: [alerts.example.internal:443]
```

This is a **template for setups whose reverse proxy genuinely serves Alertmanager under `/alertmanager`**. Never add `path_prefix` when Alertmanager serves at root `/`. With ingress, also check external URLs, path rewriting, and readiness probes to avoid URI mismatches.

**Never mix Prometheus `/api/v1/alerts` with Alertmanager `/api/v2/alerts`:**

- `GET http://prometheus:9090/api/v1/alerts`: reads alert state in **Prometheus's rule engine**.
- `GET http://alertmanager:9093/api/v2/alerts`: reads alerts **managed by Alertmanager**.
- `POST http://alertmanager:9093/api/v2/alerts`: ingress API for clients pushing alerts (used by Prometheus).

In Prometheus 3.x, Alertmanager API v1 is unsupported; set `api_version: v2` and ensure a compatible Alertmanager.

## 20. Testing via Manual API POST vs. True End-to-End

To **isolate only Alertmanager → receiver**, you can POST a test alert directly into Alertmanager API v2 in an **isolated lab**, bypassing Prometheus:

```bash
curl -fsS -X POST \
  -H 'Content-Type: application/json' \
  --data '[
    {
      "labels": {
        "alertname": "ManualAlertmanagerProbe",
        "team": "observability-lab",
        "environment": "lab",
        "severity": "warning"
      },
      "annotations": {
        "summary": "Direct Alertmanager ingress API probe; bypasses Prometheus"
      }
    }
  ]' \
  'http://127.0.0.1:9093/api/v2/alerts'
```

In API v2, POST sends a **JSON array** of alerts; omitting `startsAt`/`endsAt` lets Alertmanager assign current start time and `resolve_timeout` expiration if unrefreshed. Never treat this manual alert as a real incident, and avoid running it casually against production Alertmanager since it still dispatches notifications.

**Conclusion of a direct test:** receiving the webhook proves only **Alertmanager ingress → route → receiver**. It **does not prove Prometheus evaluated rules, cleared `for`, discovered Alertmanager, or completed HTTP delivery**. True end-to-end testing requires the `DemoAlertDelivery` flow originating in Prometheus (Sections 6–13).

### 20.1. Manually Posted Alerts Need Clear Lifecycles

Custom API clients must **periodically refresh firing alerts** or set an explicit `endsAt`. Otherwise Alertmanager resolves them on timeout. Prometheus handles refreshing automatically; never build a custom HTTP client replacing Prometheus solely to generate alerts from PromQL.

## 21. Pipeline Self-Monitoring: Prometheus and Alertmanager Metrics

An alerting system must observe **itself**. Common Prometheus metrics:

```promql
# Number of Alertmanager endpoints discovered by Prometheus.
prometheus_notifications_alertmanagers_discovered
```

```promql
# Successfully sent notifications/sec, if exposed by your version.
rate(prometheus_notifications_sent_total[5m])
```

```promql
# Notification delivery errors increasing over 5m.
increase(prometheus_notifications_errors_total[5m])
```

```promql
# Notification manager queue depth and capacity.
prometheus_notifications_queue_length
```

```promql
prometheus_notifications_queue_capacity
```

Verify these against your running Prometheus Server's `/metrics`; names and labels can change across releases. Rising `queue_length` alongside `errors_total` warrants immediate investigation because Prometheus is falling behind sending alerts. Yet rising `sent_total` **does not** prove emails/pages reached humans: it measures only the **Prometheus-to-Alertmanager hop**.

### 21.1. Alertmanager Metrics

```promql
# Notifications dispatched per integration.
rate(alertmanager_notifications_total[5m])
```

```promql
# Failed notifications over the window.
increase(alertmanager_notifications_failed_total[5m])
```

```promql
# Active alerts managed by Alertmanager, depending on metric/version.
alertmanager_alerts
```

`alertmanager_notifications_total` usually carries labels distinguishing integrations; preserve actual exporter labels when aggregating so you know which receiver/integration failed. Even when Alertmanager reports success (receiver returned HTTP 2xx), a webhook consumer can fail **after accepting**; verifying end-user receipt requires downstream metrics/logs.

### 21.2. Are "Alerts About the Alerting System" Enough?

If the Prometheus Server stops completely, that server cannot evaluate `up{job="prometheus"} == 0` on itself. Critical deployments need **independent monitoring paths**: a second Prometheus, external blackbox probes, dead-man's switches/heartbeats, or out-of-band monitors outside the tested pipeline.

**An alerting setup that fails to monitor its own delivery path** can fail silently: every application alert stays Firing in TSDB while zero notifications leave due to a broken Alertmanager or network link.

## 22. Troubleshooting Table When Notifications Do Not Arrive

| Observed symptom | Possible cause | First check |
|---|---|---|
| Rule missing in Prometheus | Unconfigured `rule_files`, bad path, failed reload | `/api/v1/rules?type=alert`, logs, `promtool check config` |
| Rule stuck Pending | `for` unmet or condition flapping | `/api/v1/alerts`, raw expression, evaluation cadence |
| Firing yet `activeAlertmanagers` empty | Unconfigured / bad discovery / relabel dropped target | `/api/v1/alertmanagers` |
| Active AM has wrong URL | Wrong hostname, port, scheme, API path | Check `prometheus.yml` and target URL |
| Firing, AM lacks alert | HTTP POST DNS/TLS/auth/firewall error, full queue | Prometheus notification metrics/logs |
| AM has alert yet no notification | `group_wait` active, dedup timer, silenced/inhibited | Routes, UI silences, groups API |
| AM has alert yet wrong route | `team/severity/environment` labels mismatch | Inspect labels and matchers |
| AM picks right receiver, POST 401/403 | Wrong downstream credentials/authorization | AM logs, integration metrics, secret mounts |
| AM POST 404 | Wrong webhook path or ingress rewrite | URL and receiver access logs |
| Webhook 5xx/timeout | Consumer failing or overloaded | Retries/backoff, receiver logs and metrics |
| Firing notified yet no resolved | Not yet inactive, `keep_firing_for`, `send_resolved=false`, group timers | Prometheus Alerts, AM route, and webhook config |
| Two HA Prometheus send duplicates | Differing external replica labels create two fingerprints | `alert_relabel_configs` and Alertmanager HA |
| Notifications lost on AM restart | No HA/persistence, receiver unavailable | Storage/peers config, retries, monitoring |
| No alert when metric vanishes | Expression returns empty vector, not true | `up`, expected inventory, properly scoped `absent()` |
| More notifications than expected | Overly granular `group_by`, changing labels, tiny `repeat_interval` | Label fingerprints, group keys, and timers |
| Zero AM errors yet humans see nothing | Downstream returned 2xx yet failed internally | Consumer logs/queues/acks to end recipients |

### 22.1. Debugging Rule of Thumb

**Start from the last hop with verified evidence:**

- **Not yet Firing:** check rule/samples—do not touch Alertmanager.
- **Firing yet missing from AM:** check config/network/HTTP transport.
- **In AM yet no notification:** check routes/silences/inhibition/timers.
- **AM POST succeeded yet "lost":** check webhook consumer and downstream.

Change **one variable at a time** in the lab and re-test. Changing `for`, routes, and webhook URLs simultaneously makes it impossible to know which fix worked.

## 23. Practice Exercise 1 — Predicting Delivery Path and States

### Problem Data

Prometheus has rule `DemoAlertDelivery` with:

```yaml
expr: vector(1)
for: 30s
```

Group evaluation interval `15s`, Alertmanager route:

```yaml
group_wait: 10s
group_interval: 30s
repeat_interval: 5m
```

### Questions

1. At the first evaluation returning `1`, what is the alert state? **Pending**.
2. If the condition holds continuously across subsequent ticks, when can it become Firing? Once `for` has elapsed per evaluation timestamps.
3. Before Firing, has Alertmanager received this alert? **No** firing alert has been sent yet.
4. Once AM receives Firing, must the webhook receive it immediately? **No**—`group_wait`, routes/silences/inhibition, and networking apply.
5. If an alert resolves **before `group_wait` finishes**, is a notification guaranteed? **No**.
6. Does an unchanged Firing group re-notify every 15s evaluation? **No**—repeats follow `group_interval` and `repeat_interval`.
7. After changing the expression to `vector(0) > 0`, why might the resolved notification not arrive instantly? Due to rule state/reload rules, grouping/notification cadence, and `send_resolved`.

**Report requirement:** sketch a timeline of evaluation ticks marking Pending, Firing, and receiver notifications; avoid asserting absolute timestamps without knowing actual evaluation ticks and runtime latency.

## 24. Practice Exercise 2 — Verifying API Hops and Webhook

### Preparation

In an isolated lab network, deploy:

- `prometheus.yml` from Section 5.
- `alerts.yml` from Section 6.
- `alertmanager.yml` from Section 7.
- Listener from Section 8.

Ports/hostnames and mount paths must match your environment. **Never use production receivers**. Never grant broad permissions to the lab webhook listener outside the lab network.

### Steps

1. Run three checks: `promtool check rules`, `promtool check config`, and `amtool check-config`.
2. Start all services with valid configs; verify Prometheus/Alertmanager readiness.
3. Query `/api/v1/rules?type=alert` and note group `alert-delivery-lab`.
4. Query `/api/v1/alerts` repeatedly across evaluation cycles, observing Pending → Firing.
5. Query `/api/v1/alertmanagers` and confirm the Alertmanager URL appears active.
6. Query `/api/v2/alerts` on Alertmanager and verify labels and status.
7. Inspect `/api/v2/alerts/groups`, receiver, and group labels.
8. Check listener logs and capture a `firing` webhook POST with the right `alertname`.
9. Change `expr` to `vector(0) > 0` and reload; confirm the alert becomes inactive/resolved and the webhook gets resolved if eligible.
10. Remove the test rule so no phantom alerts linger.

### Passing Criteria

| Evidence | Expectation |
|---|---|
| `promtool` / `amtool` | Valid configurations |
| Prometheus Rules API | Rule has right name/expr with zero evaluation errors |
| Prometheus Alerts API | Observed Pending, then Firing |
| Alertmanager discovery | Correct target endpoint active |
| Alertmanager Alerts API | Received matching alert and labels |
| Groups API | Correct group/receiver per routing |
| Listener | Received `firing` JSON POST returning HTTP 2xx |
| Resolved | Alert stopped firing; resolved notification verified if firing was sent earlier |
| Cleanup | No `vector(1)` rule remaining in operational configs |

If Alertmanager received the alert yet the listener got nothing, the test **failed**: debug routing/network rather than marking it passing.

## 25. Practice Exercise 3 — Fault Injection Per Hop

In the lab, inject **one deliberate fault** per run:

| Injected fault | Expected observation | Right layer to fix |
|---|---|---|
| Change hostname `alertmanager` to a non-existent name | Prometheus Firing, AM receives nothing, notification errors climb | DNS / `alertmanagers` target |
| Change `scheme: http` to `https` while AM serves HTTP | TLS connection failure | Scheme / TLS config |
| Remove `rule_files` from `prometheus.yml` | Rule no longer loaded | Prometheus Server config |
| Change `for: 30s` to `for: 10m` and check immediately | Rule stays Pending | Understand `for`, don't blame AM |
| Typo in `team` fails child route match | Goes to root/default receiver | Check labels and route matchers |
| Create silence for `alertname="DemoAlertDelivery"` | AM sees alert yet suppresses notification | Inspect/expire silence in lab |
| Change webhook URL path to `/wrong` | Listener may still return 200 if ignoring path, or 404 if checking path | Check URL/route and receiver logs |
| Make listener return HTTP 500 | AM notification failures/retries climb | Fix consumer, don't disable rule |
| Set `send_resolved: false` | Firing still sends, resolved notification skipped | Webhook receiver config |
| Differing `prometheus_replica` external labels on HA pair | Duplicate identities/notifications may appear | Dedup labels + `alert_relabel_configs` |

**Path caveat:** the Python listener in Section 8 parses JSON on any POST **without validating `self.path`**, so `/wrong` still returns 200. To test 404 path mismatches, add a path check in the lab listener or use a route-checking consumer. Lesson: **HTTP 200 alone never proves a request hit the intended business endpoint** if the receiver accepts arbitrary paths.

## 26. Practicing Routing, Suppression, and Label-Based Grouping

Scenario with three alerts:

```text
{alertname="HighLatency",team="checkout",environment="production",instance="a"}
{alertname="HighLatency",team="checkout",environment="production",instance="b"}
{alertname="DatabaseDown",team="database",environment="production",instance="db-1"}
```

Suppose root route `group_by: [alertname, team, environment]`:

1. Both `HighLatency` alerts belong to **the same group**, despite differing `instance` labels.
2. `DatabaseDown` enters a separate group because `alertname` and `team` differ.
3. Adding `instance` to `group_by` splits the two `HighLatency` alerts into two groups, increasing notification count.
4. A route matching `team="database"` with a dedicated receiver sends `DatabaseDown` there independently of checkout alerts.
5. A silence matching `alertname="HighLatency"` and `environment="production"` leaves those alerts inside Alertmanager while **suppressing notifications** for the silence window.

**Exercise:** draw a two-tier route tree marking group keys and receiver names. Never mutate alert identities to force grouping when `group_by` already solves it cleanly.

## 27. Production Operational Recommendations

### Label and Routing Design

- Use stable labels with clear ownership, e.g., `team`, `service`, `severity`, `environment`, `cluster`.
- Keep fluctuating values (current values, messages, runbook URLs) in annotations rather than identity unless truly distinguishing alerts.
- Pick `group_by` to curb noise while retaining context; never lump unrelated critical alerts into an unreadable mega-message.
- Configure a safe default root receiver so alerts **missing child routes** are still triaged reliably.
- Use scoped, time-bounded silences and review inhibition rules to prevent accidental over-suppression.

### Availability and Security

- Point Prometheus to Alertmanager replicas following proper HA topology.
- Protect Prometheus → AM and AM → receiver links with TLS/auth where needed.
- Keep NetworkPolicies/firewalls and DNS/service discovery aligned.
- Store tokens/CAs in secret mounts; never commit plaintext credentials.
- Validate reloads/configs with `promtool`/`amtool` before changes, using rollout/canary and rollback plans.
- Separate lab test receivers from production paging/email with explicit cleanup steps.

### Monitoring Alert Quality

- Monitor Prometheus rule evaluation failures, Alertmanager discovery, notification queues, and errors.
- Monitor Alertmanager notification failures by integration/receiver.
- Maintain synthetic heartbeats / dead-man's switches via an **independent observation path** for critical pipelines.
- Periodically verify both **Firing** and **Resolved** delivery to chosen receivers.
- Equip alerting rules with dedicated **missing-data / scrape-failure** checks rather than letting empty queries stay silent.

## 28. Pre-Sign-Off Checklist for End-to-End Operation

| Item | Passing criteria |
|---|---|
| Prometheus Server | Ready, running expected `prometheus.yml` |
| Rule file | `promtool check rules` PASS, listed in `rule_files` and loaded |
| Rule state | Observed Firing past `for`, not only Pending |
| Alertmanager endpoints | `/api/v1/alertmanagers` active with expected target URL |
| API version | Using Alertmanager API v2 and right path prefix |
| Network | Prometheus → AM and AM → receiver reachable |
| Alertmanager config | `amtool check-config` PASS, routes/receivers accurate |
| Alert labels | `alertname/team/severity/environment/cluster` complete and stable |
| Grouping | Group keys and alerts per notification match policy |
| Suppression | Silences/inhibition/time intervals tested |
| Receiver | Received real POST with expected labels/state, returning 2xx |
| Resolved | Alert clears Firing; resolved received if configured and timing allows |
| HA | No duplicate identities from replica labels; AM peers synced |
| Security | TLS/auth/secrets and network permissions meet policy |
| Observability | Metrics for notification failures, queues, and receiver logs present |
| Operational safety | Lab alerts cleaned up; no test pages sent to production |
| Runbook | On-call knows how to debug from the last verified hop |

## 29. Self-Assessment Questions

1. **Does Prometheus or Alertmanager run the alert's PromQL expression?** Prometheus.
2. **Are Pending alerts sent to Alertmanager as firing alerts?** No; they must satisfy `for`.
3. **What does `alerting.alertmanagers` configure?** HTTP endpoints where Prometheus pushes alerts to Alertmanager.
4. **What does `receivers` configure?** Notification targets called by Alertmanager, such as webhooks, email, and paging.
5. **Is `group_wait` the same as `for`?** No; one delays notifications in AM, while the other sets firing requirements in Prometheus.
6. **If Alertmanager has the alert yet the webhook gets nothing, is it always a bug?** No; it may be waiting in grouping or intentionally silenced/inhibited/muted.
7. **Do `/api/v1/alerts` and `/api/v2/alerts` belong to the same server?** No; API v1 is on Prometheus, API v2 is on Alertmanager.
8. **Does manually POSTing an alert to the AM API verify the Prometheus rule engine?** No.
9. **Can two HA Prometheus servers keep distinct `prometheus_replica` labels on alerts and still deduplicate cleanly?** No; inspect labels and `alert_relabel_configs`.
10. **If a webhook returns 200, are end users guaranteed to have received the page?** No; receivers may run further internal pipelines.
11. **Does `send_resolved: true` guarantee resolved messages for alerts that never fired a notification?** Not guaranteed.
12. **If all alerts vanish from Prometheus due to scrape failure, can Alertmanager run PromQL to compensate?** No; maintain independent missing-data and pipeline monitoring.

## 30. Official References

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): syntax for `alert`, `expr`, `for`, `keep_firing_for`, labels/annotations.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `alerting.alertmanagers`, API v2, discovery, `path_prefix`, `alert_relabel_configs`, and security.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/alerts`, `/api/v1/rules`, `/api/v1/alertmanagers`.
- [Prometheus — Alertmanager overview](https://prometheus.io/docs/alerting/latest/alertmanager/): routing, grouping, deduplication, silences, inhibition, and HA.
- [Prometheus — Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/): `route`, `group_wait`, `group_interval`, `repeat_interval`, receivers, and webhook integrations.
- [Prometheus — Alertmanager Alerts API](https://prometheus.io/docs/alerting/latest/alerts_api/): API v2 `/api/v2/alerts`, payloads, labels/annotations, start/end timestamps.
- [Prometheus — Alertmanager Management API](https://prometheus.io/docs/alerting/latest/management_api/): `/-/ready`, `/-/healthy`, reload.
- [Prometheus — Alertmanager High Availability](https://prometheus.io/docs/alerting/latest/high_availability/): peering, state sync, and deduplicating notifications.
- [Prometheus — Alertmanager notification templates](https://prometheus.io/docs/alerting/latest/notifications/): notification formatting and template data.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): checking rules/configs before deployment.
- [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/): symptom-based alerting, actionable context, curbing noise.

**Remember:** A "Firing" alert in Prometheus **is only halfway there**. The full path requires **rule loaded and evaluated → Prometheus discovers/connects to Alertmanager over API v2 → Alertmanager receives alert with proper labels → routing/grouping/suppression permits delivery → receiver gets notification and succeeds → resolved state also verified**. When notifications go missing, debug from **the last hop with verified evidence** instead of randomly tweaking rules, Alertmanager routes, and networking all at once.
