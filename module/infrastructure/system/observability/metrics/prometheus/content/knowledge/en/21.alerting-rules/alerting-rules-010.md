# Boundaries with Alertmanager-Handled Routing, Grouping, and Suppression

## 1. An Alert Is Firing Yet Nobody Gets Notified: Where Is the Fault?

Monday morning, Prometheus displays `CheckoutErrorRateHigh` as **FIRING**. Yet the on-call engineer receives zero messages. Checking `up`, HTTP 5xx queries, and rule evaluations shows everything working normally. Another day, a single outage hits 12 instances and on-call gets flooded with 24 near-identical messages.

Neither problem necessarily originates in PromQL. Prometheus alerting generally divides responsibilities across two boundaries:

- **Prometheus alerting rules:** define abnormal conditions, run PromQL periodically, maintain `inactive` / `pending` / `firing` states, and push active alerts to Alertmanager.
- **Alertmanager:** receives alerts, routes to receivers, **groups**, deduplicates, applies **silences**, **inhibition**, and **mute time intervals**, manages delivery cadence, and sends/retries notifications to email, webhooks, or paging tools.

**Key takeaway:** an alert can be **firing in Prometheus while silenced, inhibited, or waiting in a group inside Alertmanager**. That is not a contradiction. Conversely, Alertmanager configuration **cannot stop a PromQL expression from matching** or fix broken source metrics.

This lesson belongs to the **Alerting Rules** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. Its scope links metric sources, scraping/discovery/relabeling, label design, and PromQL to alerting/recording rules, TSDB, Grafana, and performance/cardinality. The focus is the **technical boundary between detection and notification delivery**.

After this lesson, you will be able to:

1. Point accurately to the component responsible for conditions, `for`, labels, routing, grouping, and suppression.
2. Explain why `pending` differs from `firing` and why `group_wait` is not `for`.
3. Design route trees, receivers, `matchers`, route precedence, and `continue` aligned with owning teams.
4. Choose `group_by`, `group_wait`, `group_interval`, and `repeat_interval` without flooding on-call channels.
5. Distinguish **silences**, **inhibition**, and **mute time intervals** from editing alerting rules or disabling scrapes.
6. Understand how deduplication works and risks from unstable labels and Prometheus HA.
7. Validate configs/rules and practice with a lab sending strictly to an internal webhook.
8. Troubleshoot "Prometheus firing yet no notification" and "one incident spawns too many notifications."

## 2. Architecture Diagram: Two Independent Systems Working Together

~~~mermaid
flowchart LR
    EXP["Application / Exporter"] --> SCR["Prometheus scrape / TSDB"]
    SCR --> RULE["Prometheus alert rule evaluator"]
    RULE -->|"pending / firing"| PUI["Prometheus Alerts UI"]
    RULE -->|"Active alerts + labels + annotations"| AM["Alertmanager"]
    AM --> ROUTE["Route tree selects receivers"]
    ROUTE --> GRP["Grouping / dedup / notification timing"]
    GRP --> SUP["Silence / inhibition / mute window"]
    SUP --> RECV["Webhook / email / on-call receiver"]
    RECV --> ONCALL["On-call engineer responds"]
~~~

This diagram is a conceptual model. Inside Alertmanager, routing, grouping, suppression, and notification pipelines interact closely; do not assume every implementation executes those stages as a rigid synchronous linear pipeline.

| Task | Handled primarily in | Example |
| --- | --- | --- |
| Detect latency breaching threshold | **Prometheus rule `expr`** | `histogram_quantile(... ) > 0.8` |
| Require condition to persist 5 minutes | **Prometheus `for`** | `for: 5m` |
| Curb firing state flapping right after clearing | **Prometheus `keep_firing_for`** | `keep_firing_for: 2m` if version supports |
| Attach `severity`, `service`, `team` to alerts | **Prometheus alert labels**, source metric/target labels | `severity: critical` |
| Choose responsible on-call team | **Alertmanager route `matchers`** | `team="payments"` |
| Merge 15 instances into one notification group | **Alertmanager `group_by`** | `['alertname','service','environment']` |
| Wait briefly to batch co-occurring alerts | **Alertmanager `group_wait`** | `30s` |
| Pace group updates and periodic reminders | **Alertmanager `group_interval` / `repeat_interval`** | `5m` / `4h` |
| Mute notifications during a maintenance window | **Alertmanager silence or mute interval** | Silence until maintenance ends |
| Suppress warning when related critical is firing | **Alertmanager inhibition** | Critical on same instance inhibits warning |
| Detect zero error data arriving | **Separate Prometheus rule checking data presence** | `absent(up{job="api"})` |
| Specify email, webhook, or paging integration | **Alertmanager receivers/integrations** | Internal webhook |

### 2.1. Prometheus Does Not Configure "Notification Channels" Inside Each Rule

An alerting rule:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRateHigh
        expr: |
          (
            sum by (service, environment) (
              rate(http_requests_total{job="app",status=~"5.."}[5m])
            )
            /
            sum by (service, environment) (
              rate(http_requests_total{job="app"}[5m])
            )
          ) > 0.03
        for: 5m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "HTTP 5xx for {{ $labels.service }} exceeded 3%"
          description: "Separate 5xx RPS, total RPS, and check target UP"
~~~

This rule declares **when an alert occurs and what it looks like**; it does not declare email addresses or webhooks. **Alertmanager** configuration decides next steps based on those labels.

### 2.2. Alertmanager Does Not Run PromQL

Alertmanager receives **alert objects** carrying labels such as:

~~~text
alertname="CheckoutErrorRateHigh"
service="checkout"
environment="prod"
severity="warning"
team="payments"
~~~

plus descriptive annotations. It **has no raw time series to recompute HTTP 5xx ratios**. A route matcher `service="checkout"` compares **labels**, not a PromQL selector against TSDB.

## 3. Alert Lifecycle in Prometheus and the Impact of `for`

### 3.1. Three States to Distinguish

| State | Meaning | Notification consequence |
| --- | --- | --- |
| **Inactive** | `expr` produces no active alert | No corresponding active alert to send |
| **Pending** | Condition holds yet has not persisted for `for` | Not firing yet; never treat as a page |
| **Firing** | Condition persisted for `for`, or no `for` configured | Prometheus sends active alert to Alertmanager for handling |

Example `for: 3m`, rule evaluated every 30s:

~~~text
10:00  expr starts returning true condition   → pending
10:01  condition still true                   → pending
10:02  condition still true                   → pending
10:03  condition still true                   → firing (approx per evaluation)
10:04  condition turns false                  → inactive if no keep-firing
~~~

Actual timestamps depend on evaluation timing, data freshness, and scrapes. `for` filters **condition persistence**, not notification batching.

### 3.2. What If `expr` Returns an Empty Vector?

Suppose expression:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
> 0.03
~~~

If the numerator lacks series, the denominator fails to match, or telemetry drops out, the expression **returns no element**, rather than an explicit value-0 false. The alert never fires. That is a **PromQL/data completeness** issue—unfixable by tuning Alertmanager routes.

Safe practice: build separate alerts for `up == 0`, expected target inventories, missing series, and scrape/rule evaluation failures; never treat Alertmanager silence as proof of service health.

### 3.3. `keep_firing_for` Is Not `repeat_interval`

Example on Prometheus versions supporting it:

~~~yaml
groups:
  - name: demo-alerts
    rules:
      - alert: CheckoutSustainedErrors
        expr: demo_error_signal > 0
        for: 2m
        keep_firing_for: 3m
        labels:
          severity: warning
~~~

`keep_firing_for` tells Prometheus to **maintain firing state briefly after the condition last held**, reducing flapping on fast-oscillating values. Check exact behavior for your deployed version.

By contrast, `repeat_interval` belongs to **Alertmanager** and controls when to send **reminders for a still-firing alert group**, not how long Prometheus keeps it firing.

### 3.4. How Many Instances Does an Alert Spawn?

Example expression:

~~~promql
demo_service_failure_state{job="demo"} >= 1
~~~

If two targets labeled `instance="api-a:8000"` and `instance="api-b:8000"` both breach threshold, Prometheus creates **two alert instances** with two distinct label sets. Alertmanager can **combine them into one notification group** if grouped by `alertname,service,environment` without `instance`.

**Batching notifications never erases the identities of those two alert instances**: the group payload still lists individual alerts, and responders can view specific instances in annotations.

## 4. Labels Are the Contract Between Rules and Notification Routes

### 4.1. Labels Should Be Stable With Clear Ownership

| Label | Common purpose | How to manage |
| --- | --- | --- |
| `alertname` | Incident class | Auto-populated from rule `alert` field |
| `service` | Affected service | From metric label or rule label with consistent naming |
| `environment` | Prod/staging/lab | From target metadata; never omit when routing by environment |
| `severity` | Critical/warning/info | Rule labels per alerting policy |
| `team` | Owning on-call unit | Rule label or managed ownership rule |
| `cluster` / `region` | Blast radius | Bounded-cardinality metric/target metadata |
| `instance` | Specific target | From Prometheus scrape labels when preserved by expression |

Alertmanager **does not look up an ownership table** to guess teams from service names. If a route matches `team="payments"` yet the alert lacks `team` or carries `billing`, the route misses and sends to default or another receiver.

### 4.2. `group_by` Does Not Modify Original Alert Labels

Suppose:

~~~text
{alertname="DemoServiceDegraded",service="checkout",environment="lab",instance="api-a:8000"}
{alertname="DemoServiceDegraded",service="checkout",environment="lab",instance="api-b:8000"}
~~~

Setting `group_by: ['alertname', 'service', 'environment']` makes Alertmanager **send one notification group**, without turning two alerts into one series/recorded metric and without stripping `instance` from individual alerts.

If separate escalations per cluster are needed, include `cluster` in `group_by` or split routes; never include `pod_uid`, request IDs, or volatile labels in group keys, as they shatter groups and inflate notifications.

### 4.3. Annotations Are Information, Never for Routing

~~~yaml
annotations:
  summary: "Checkout failing on {{ $labels.instance }}"
  runbook_url: "https://example.invalid/runbook/checkout"
~~~

Annotations carry descriptions/links; routes and inhibition match **labels**. Put stable classification attributes like `team` and `severity` in labels instead of parsing message text. `example.invalid` is placeholder only; substitute real runbook URLs in your environment.

### 4.4. Prometheus HA and `external_labels`

When two Prometheus replicas evaluate the same alert, Alertmanager **deduplicates** them if alerts carry **identical label sets** and arrive at the same Alertmanager cluster. If each replica attaches `replica="a"` / `replica="b"`, Alertmanager treats them as **two alert identities** and sends duplicates.

Manage HA label strategy, `external_labels`, and routing explicitly; never strip labels to force deduplication if doing so erases real cluster boundaries. In Alertmanager HA, mesh/replication and dedup must also be tested against your actual topology—do not assume identical receiver lists alone provide working HA.

## 5. How Does Prometheus Send Alerts to Alertmanager?

Alerting rules live in rule files, whereas Alertmanager addresses live on the **Prometheus server**:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/alerts.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager:9093

scrape_configs:
  - job_name: api
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
~~~

Prometheus evaluates rules and pushes active alerts to Alertmanager over the supported HTTP API. Outside shared container networks, `alertmanager:9093` is just an example hostname; configure proper discovery, network routing, TLS, and auth.

**Two separate failure classes:**

1. Prometheus **is not firing**: check PromQL, `for`, rule loading, scrapes, labels, missing vectors.
2. Prometheus **is firing yet fails to deliver to Alertmanager**: check `alerting.alertmanagers`, connectivity, endpoint/API, Prometheus notification queue/errors, and logs.

Never tweak inhibition/silences to fix a broken connection between Prometheus and Alertmanager.

## 6. Routing in Alertmanager: Route Tree and Match Precedence

### 6.1. Root Route, Nested Routes, and Fallback

Alertmanager uses `route` to evaluate matchers and pick a `receiver`. The root route is the default path; child routes can override receivers, timings, and grouping:

~~~yaml
route:
  receiver: fallback
  group_by: ['alertname', 'service', 'environment']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: payments-critical
      matchers:
        - team="payments"
        - severity="critical"

    - receiver: payments-warning
      matchers:
        - team="payments"
        - severity="warning"

    - receiver: platform-critical
      matchers:
        - severity="critical"
~~~

Explanation:

- `receiver: fallback` ensures alerts matching no child route still have an explicit destination.
- `payments-critical` catches alerts with **both `team="payments"` and `severity="critical"`**.
- `payments-warning` catches team payments warnings.
- `platform-critical` catches remaining criticals after prior routes.
- Child routes **are evaluated in order**. A matching route stops checking subsequent siblings by default because `continue` defaults to false.

An alert `team="payments",severity="critical"` goes to `payments-critical`. An alert `team="platform",severity="critical"` goes to `platform-critical`. An alert missing both `team` and `severity` goes to `fallback`.

### 6.2. Matchers and Missing-Label Pitfalls

Example:

~~~yaml
matchers:
  - team="payments"
  - severity=~"critical|warning"
~~~

Multiple matchers on the same route combine with **AND**. Matchers support equality, inequality, or regex depending on syntax. If `team` is missing, `team="payments"` does not match. Inspect **actual alert labels** rather than assuming what rule authors intended to attach.

### 6.3. `continue: true` Can Produce Multiple Notifications

~~~yaml
routes:
  - receiver: security
    matchers:
      - team="security"
    continue: true

  - receiver: platform-critical
    matchers:
      - severity="critical"
~~~

With `continue: true`, an alert that is both security and critical routes to **both sibling routes** when the next route also matches. This is intentional when two teams must coordinate, yet causes **duplicate notifications** if the route tree isn't reviewed carefully.

**Never enable `continue` on every route "just in case nothing gets missed."** Design clear primary owners, fallbacks, escalations, and operational ownership instead.

### 6.4. Receivers Define Delivery Channels

Illustrative config with an internal webhook:

~~~yaml
receivers:
  - name: fallback
    webhook_configs:
      - url: http://webhook:8080/notify
        send_resolved: true

  - name: payments-critical
    webhook_configs:
      - url: http://webhook:8080/notify
        send_resolved: true

  - name: payments-warning
    webhook_configs:
      - url: http://webhook:8080/notify
        send_resolved: true

  - name: platform-critical
    webhook_configs:
      - url: http://webhook:8080/notify
        send_resolved: true
~~~

In production, receivers integrate with on-call tools, email, or ticketing webhooks. Never store tokens/API keys directly in committed files; use secret management and scoped access.

`send_resolved: true` dispatches recovery notifications when alert groups resolve per receiver/webhook semantics. **Resolved notifications do not mean Alertmanager fixed the outage**: they report only that firing ended or alerts vanished at the source.

## 7. Grouping and Delivery Cadence: Four Frequently Confused Fields

### 7.1. `group_by` Sets Notification Group Boundaries

~~~yaml
route:
  receiver: fallback
  group_by: ['alertname', 'service', 'environment']
~~~

Two alert instances sharing `alertname,service,environment` with different `instance` labels share one group; alerts with another `alertname` go into a separate group. Adding `instance` to `group_by` isolates each instance into its own group, raising notification counts sharply.

**Grouping is not PromQL aggregation**: it never averages, sums errors, or alters SLI values. To fire one service-level alert instead of hundreds of instance alerts, aggregate with `sum by(service)` or similar inside the Prometheus rule. Both tools solve different problems.

### 7.2. `group_wait` — Wait Before Initial Notification

~~~yaml
group_wait: 30s
~~~

When Alertmanager sees the first alert of a new group, it waits briefly for related alerts or inhibition sources to arrive before sending the first message. Thus a Prometheus firing alert **does not automatically trigger an instant notification**.

### 7.3. `group_interval` — Update Cadence for an Existing Group

~~~yaml
group_interval: 5m
~~~

After a group notification goes out, Alertmanager waits this long before checking/sending updates for **newly added or resolved alerts in that same group**. Do not mistake `group_interval` for "send a notification every 5 minutes even when nothing changed."

### 7.4. `repeat_interval` — Reminders While a Group Keeps Firing

~~~yaml
repeat_interval: 4h
~~~

When a group remains firing with no new changes, Alertmanager can re-notify after `repeat_interval`, subject to scheduling and notification state retention. Best practice sets `repeat_interval` as a **multiple of `group_interval`** to avoid rounding to the next group check.

### 7.5. Timeline Comparison Table

Suppose `for: 2m`, evaluation 30s, `group_wait: 30s`, `group_interval: 5m`, and `repeat_interval: 4h`:

| Relative time | Component | Event |
| --- | --- | --- |
| T=0 | Prometheus | Condition first holds, alert pending |
| Around T=2m | Prometheus | `for` met, alert firing |
| Around T=2m+30s | Alertmanager | First notification sent if still active, unsuppressed, and receiver healthy |
| After first notification | Alertmanager | New alerts in same group batched into updates per `group_interval` |
| ~4h after prior message if firing unchanged | Alertmanager | Reminder sent per `repeat_interval` |

This is a conceptual timeline, **not a strict latency SLA**: scrape jitter, evaluation scheduling, Alertmanager HA timing, and webhook/network latency apply.

### 7.6. Mistake: Using Grouping to "Cure" Overly Sensitive Alerts

If `cpu_usage > 0.8` oscillates every 15 seconds, raising `group_wait` hides notification noise yet **leaves detection logic, state, and stability broken in Prometheus**. Fix chattering alerts at `expr`, window, `for`, or `keep_firing_for`, then use Alertmanager to manage delivery.

## 8. Silences, Inhibition, and Mute Schedules: Three Distinct Mechanisms

### 8.1. Silences Are Temporary Objects With Matchers and Expiry

Silences in Alertmanager are created via UI, API, or CLI tools with:

- **Matchers:** label set matched by the silence, e.g., `alertname="DemoServiceOutage"` and `environment="lab"`.
- **Start/end time:** active window (immediate or scheduled).
- **Created by/comment:** author and reason for audit/troubleshooting.

Silences **suppress notifications** for matching alerts during their window; they never make `expr` false, fix `up`, delete active alerts, or guarantee recovery.

**Risk:** a broad silence like `environment="prod"` mutes all production alerts across every team. Always preview matched alerts, set explicit expiration, add reason/owner, and verify post-maintenance.

### 8.2. Inhibition Suppresses Alerts Conditionally Based on Another Alert

Example: while critical `DemoServiceOutage` is firing on instance A, suppress warning `DemoServiceDegraded` on instance A too:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="DemoServiceOutage"
      - severity="critical"
    target_matchers:
      - alertname="DemoServiceDegraded"
      - severity="warning"
    equal:
      - service
      - environment
      - instance
~~~

A matching **firing source alert** suppresses matching **firing target alerts** when all labels listed in `equal` match identically. Because `instance` is in `equal`, critical on instance A **does not suppress** warning on instance B.

Note: in Alertmanager, `equal` compares label values, and **absent or empty labels** on both sides count as equal. If `instance`/`service` is accidentally missing on both source and target, inhibition can suppress far more broadly than intended. Ensure compared labels exist reliably and test missing-label cases.

**Inhibition does not stop alert rules:** Prometheus keeps showing both critical and warning as firing. Alertmanager only stops sending notifications for inhibited warnings.

### 8.3. Inhibition Is Not Acknowledgement

When a critical alert suppresses a warning, that does not mean anyone acknowledged the incident. Alertmanager still needs a working route/receiver for the critical alert. If the critical route points to a broken channel, inhibition leaves **critical undelivered while warnings are muted**. Test routes and fallbacks end-to-end.

### 8.4. Mute Time Intervals for Recurring Schedules

Example weekly mute schedule:

~~~yaml
time_intervals:
  - name: scheduled-maintenance
    time_intervals:
      - weekdays: ['sunday']
        times:
          - start_time: '01:00'
            end_time: '02:00'
        location: 'Asia/Ho_Chi_Minh'
~~~

Used in a child route:

~~~yaml
routes:
  - receiver: payments-warning
    matchers:
      - team="payments"
      - severity="warning"
    mute_time_intervals:
      - scheduled-maintenance
~~~

`mute_time_intervals` enforces a **scheduled routing policy** without creating manual silences each week. Verify timezone and route inheritance behavior against your running Alertmanager config. In production, verify whether warnings should be muted during maintenance while keeping emergency critical paths open.

### 8.5. Choosing the Right Mechanism

| Need | Suitable mechanism | Avoid |
| --- | --- | --- |
| Short approved maintenance with auto-expiry | **Silence** with narrow matchers and comment | Deleting rule from repo and forgetting to restore |
| Suppress dependent warnings during a critical outage | **Inhibition** between source/target alerts | Indefinite service-wide silence |
| Quiet recurring alerts on schedule | **Mute time interval** on route | Setting `for: 24h` to "avoid weekend pages" |
| Alert flapping from noisy metric | Tune `expr`, window, `for`, `keep_firing_for` in Prometheus | Permanent silences |
| Split alerts by on-call team | **Route matchers/receivers** | Relying on people scanning Grafana |
| Single outage fires many instance alerts | **Grouping**; consider service-level detection | Deleting instance alerts and losing detail |

**Both silences and mute intervals suppress notifications, yet differ in governance:** silences are runtime objects with matchers/expiry/comments; mute intervals are scheduled rules inside routing configuration.

## 9. States in Prometheus and Alertmanager Can Diverge

### 9.1. Truth Matrix

| Prometheus | Alertmanager | Immediate notification? | Interpretation |
| --- | --- | --- | --- |
| Pending | Has not received firing alert | **No** | `for` not yet met |
| Firing | Entered group, inside `group_wait` | **Not yet** | Waiting to batch group |
| Firing | Active, routed to healthy receiver | **Yes (eligible)** | Subject to timers and network |
| Firing | Silenced | **No** while silence matches | Condition still holds |
| Firing | Inhibited | **No** for inhibited target | Related source alert active |
| Firing | Route muted by schedule | **No** during mute window | Schedule does not alter expression |
| Firing | Webhook delivery failed | **Unsuccessful** | Inspect retries/errors/destination |
| Inactive/resolved | Alertmanager processing resolved | **Possibly** resolved notification | If receiver and timing permit |

Actual delivery also depends on HA, deduplication, receiver settings, and routing. "Firing" is necessary for an active alert in the pipeline, **never proof a notification reached on-call**.

### 9.2. Inhibition Does Not Retroactively Recall Sent Messages

If a warning already dispatched before the critical alert fired, inhibition prevents **subsequent warning notifications** yet cannot un-send earlier emails, tickets, or pages. `group_wait` gives criticals a chance to arrive together to cut noise, though it cannot guarantee every critical source arrives before the initial notification.

## 10. End-to-End Lab: Prometheus Firing, Alertmanager Route/Group/Inhibit/Silence

This lab is designed **never to send real email, SMS, Slack, or pages**. All notifications go to an HTTP webhook **confined inside a Docker Compose network** that prints received payloads to container logs. Two exporters simulate `level=0` (healthy), `level=1` (warning), and `level=2` (critical). State-mutating endpoints are strictly for the lab—**never expose metric-mutating endpoints on production apps**.

Diagram:

~~~mermaid
flowchart TD
    A["api-a: demo_service_failure_state"] --> P["Prometheus: 2 alert rules"]
    B["api-b: demo_service_failure_state"] --> P
    P -->|"firing"| AM["Alertmanager"]
    AM --> CR["Route payments-critical"]
    AM --> WR["Route payments-warning"]
    CR --> I["Inhibit warning on same instance when critical active"]
    WR --> I
    I --> WEB["Webhook receiver: logs internally"]
~~~

Create **six files** `app.py`, `webhook.py`, `prometheus.yml`, `alerts.yml`, `alertmanager.yml`, and `compose.yaml` in an **isolated lab folder**. These snippets are for learners to create and run; this task writes only the assigned Markdown files.

### 10.1. File `app.py` — Simulated Exporter with Adjustable State

~~~python
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

from prometheus_client import CONTENT_TYPE_LATEST, Gauge, generate_latest

failure_state = Gauge(
    "demo_service_failure_state",
    "Synthetic service failure level: 0 healthy, 1 degraded, 2 outage.",
)
failure_state.set(int(os.environ.get("INITIAL_LEVEL", "0")))


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, body, content_type="text/plain; charset=utf-8"):
        payload = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/metrics":
            self.respond(200, generate_latest(), CONTENT_TYPE_LATEST)
            return

        if url.path == "/set":
            # Lab only! Never create a metric-mutating endpoint like this in production.
            value = parse_qs(url.query).get("level", [""])[0]
            if value not in ("0", "1", "2"):
                self.respond(400, "level must be 0, 1 or 2\n")
                return
            failure_state.set(int(value))
            self.respond(200, f"failure level={value}\n")
            return

        self.respond(404, "Not found\n")

    def log_message(self, format_string, *args):
        return


HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

`demo_service_failure_state` is a **Gauge**, so do not use `rate()` when checking thresholds. Each exporter exposes one state sample, while Prometheus attaches `service`, `environment`, `team`, and `instance` labels upon scraping.

### 10.2. File `webhook.py` — Receiver Logging JSON Notifications

~~~python
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/notify":
            self.send_response(404)
            self.end_headers()
            return
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        alerts = [
            {
                "status": a.get("status"),
                "alertname": a.get("labels", {}).get("alertname"),
                "instance": a.get("labels", {}).get("instance"),
                "severity": a.get("labels", {}).get("severity"),
            }
            for a in payload.get("alerts", [])
        ]
        print(
            json.dumps(
                {
                    "status": payload.get("status"),
                    "receiver": payload.get("receiver"),
                    "groupLabels": payload.get("groupLabels"),
                    "alerts": alerts,
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")


ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
~~~

The webhook prints only harmless lab labels. In production, payloads may carry sensitive details, links, or labels: enforce authentication, authorization, retry/idempotency handling, and never dump payloads containing secrets straight to logs.

### 10.3. File `prometheus.yml` — Scraping and Forwarding to Alertmanager

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/alerts.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
        labels:
          service: checkout
          environment: lab
          team: payments
~~~

This is **Prometheus** config, not Alertmanager. Both exporters share service/environment/team and differ in `instance`. Prometheus knows only Alertmanager's **address**; it knows nothing about the downstream webhook.

### 10.4. File `alerts.yml` — Same Gauge Triggering Warning and Critical

~~~yaml
groups:
  - name: demo-service-health
    interval: 15s
    rules:
      - alert: DemoServiceDegraded
        expr: demo_service_failure_state{job="demo"} >= 1
        for: 30s
        labels:
          severity: warning
        annotations:
          summary: "Service {{ $labels.service }} degraded on {{ $labels.instance }}"
          description: "Simulated fault level >=1; lab only"

      - alert: DemoServiceOutage
        expr: demo_service_failure_state{job="demo"} >= 2
        for: 30s
        labels:
          severity: critical
        annotations:
          summary: "Service {{ $labels.service }} critical outage on {{ $labels.instance }}"
          description: "Simulated fault level >=2; lab only"
~~~

At `level=1`, warning holds while critical is false. At `level=2`, **both expressions match**; past `for`, Prometheus holds **both alert instances firing for the same instance**. This cleanly demonstrates Alertmanager inhibition.

`team="payments"` comes from target labels, while `severity` comes from rules. To route by `team`, never drop `team` in an upstream PromQL aggregation.

### 10.5. File `alertmanager.yml` — Routing, Grouping, Inhibition, and Webhook

~~~yaml
global:
  resolve_timeout: 5m

route:
  receiver: fallback
  group_by: ['alertname', 'service', 'environment']
  group_wait: 20s
  group_interval: 1m
  repeat_interval: 5m
  routes:
    - receiver: payments-critical
      matchers:
        - team="payments"
        - severity="critical"

    - receiver: payments-warning
      matchers:
        - team="payments"
        - severity="warning"

receivers:
  - name: fallback
    webhook_configs:
      - url: http://webhook:8080/notify
        send_resolved: true

  - name: payments-critical
    webhook_configs:
      - url: http://webhook:8080/notify
        send_resolved: true

  - name: payments-warning
    webhook_configs:
      - url: http://webhook:8080/notify
        send_resolved: true

inhibit_rules:
  - source_matchers:
      - alertname="DemoServiceOutage"
      - severity="critical"
    target_matchers:
      - alertname="DemoServiceDegraded"
      - severity="warning"
    equal:
      - service
      - environment
      - instance
~~~

In this configuration:

1. Root `fallback` still has a receiver.
2. Critical alerts for payments route to `payments-critical`.
3. Warning alerts for payments route to `payments-warning`.
4. Alerts sharing `alertname,service,environment` batch together; `instance` stays inside member alerts.
5. Warnings on **the same instance** as a matching critical get inhibited.
6. Every receiver posts to the **internal** webhook; `receiver` in the payload reveals which route matched.

**Understand accurately:** because critical and warning differ in `alertname`, they land in separate notification groups under `group_by`. Inhibition still suppresses matching warnings—suppression does not require sharing one notification group.

### 10.6. File `compose.yaml`

~~~yaml
services:
  api-a:
    image: python:3.12-slim
    environment:
      INITIAL_LEVEL: "0"
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  api-b:
    image: python:3.12-slim
    environment:
      INITIAL_LEVEL: "0"
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  webhook:
    image: python:3.12-slim
    working_dir: /app
    command: ["python", "webhook.py"]
    volumes:
      - ./webhook.py:/app/webhook.py:ro

  alertmanager:
    image: prom/alertmanager:latest
    command:
      - --config.file=/etc/alertmanager/alertmanager.yml
      - --storage.path=/alertmanager
    volumes:
      - ./alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
      - alertmanager-data:/alertmanager
    ports:
      - "127.0.0.1:9093:9093"
    depends_on:
      - webhook

  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./alerts.yml:/etc/prometheus/alerts.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - api-a
      - api-b
      - alertmanager

volumes:
  prometheus-data:
  alertmanager-data:
~~~

Only Prometheus and Alertmanager UIs/APIs bind to host `127.0.0.1`. The webhook and exporters publish no host ports. Still, services inside the Compose network can reach them; this is not a multi-tenant or production network.

The lab uses `latest` tags and installs Python packages on startup for brevity. In real operations, **pin versions/digests and dependencies**, enforce resource limits, auth/TLS/network policies, and ensure no one can flip `level` via HTTP GET as in this demo.

### 10.7. Running and Checking Configurations

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=50 api-a
docker compose logs --tail=50 alertmanager

docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml

docker compose exec prometheus \
  promtool check rules /etc/prometheus/alerts.yml

docker compose exec alertmanager \
  amtool check-config /etc/alertmanager/alertmanager.yml
~~~

Open:

~~~text
Prometheus UI:      http://127.0.0.1:9090/
Prometheus Alerts:  http://127.0.0.1:9090/alerts
Prometheus Targets: http://127.0.0.1:9090/targets
Alertmanager UI:    http://127.0.0.1:9093/
~~~

Both `api-a:8000` and `api-b:8000` targets must be UP before testing alerts. Initial startup may wait briefly for `pip install`; inspect logs and verify live metrics are scraped.

~~~promql
up{job="demo"}

demo_service_failure_state{job="demo"}

ALERTS{alertname=~"DemoServiceDegraded|DemoServiceOutage"}
~~~

Initially at `level=0`, neither rule fires; `ALERTS` only emits samples for active recorded alert states, so its absence cannot prove service health if scraping broke.

### 10.8. Experiment A — Single Instance Warning

In the lab folder, change `api-b` state:

~~~bash
docker compose exec api-b python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/set?level=1').read().decode())"
~~~

Observe:

1. `demo_service_failure_state{instance="api-b:8000"}=1`.
2. Prometheus alert `DemoServiceDegraded` transitions **pending** → **firing** after `for:30s` and evaluation ticks.
3. Alertmanager receives the warning and routes to `payments-warning`.
4. After `group_wait:20s` (barring suppression), webhook logs record the notification.

~~~bash
docker compose logs --tail=30 webhook
~~~

Illustrative payload:

~~~json
{
  "status": "firing",
  "receiver": "payments-warning",
  "groupLabels": {
    "alertname": "DemoServiceDegraded",
    "service": "checkout",
    "environment": "lab"
  },
  "alerts": [
    {
      "status": "firing",
      "alertname": "DemoServiceDegraded",
      "instance": "api-b:8000",
      "severity": "warning"
    }
  ]
}
~~~

This is an **illustrative expected structure**, not a captured runtime log. Exact delivery timing depends on evaluation, group timers, and connectivity; repeated notifications may occur per `repeat_interval`.

### 10.9. Experiment B — Same Warning Across Two Instances Gets Grouped

Set `api-a` to level 1:

~~~bash
docker compose exec api-a python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/set?level=1').read().decode())"
~~~

Past `for`, Alertmanager holds warnings for both instances. Since `group_by` **excludes `instance`**, warnings sharing `alertname,service,environment` batch **into the same notification group**. However:

- If `api-b`'s notification already went out, `api-a` is a **new alert in an existing group**, likely appearing in the next update after `group_interval`.
- Grouping never alters **alert instance count** in Prometheus.
- One group payload carries multiple alerts with differing `instance` labels.

Never conclude grouping failed merely because the initial message lacked both instances; check when each alert transitioned to firing.

### 10.10. Experiment C — Critical on `api-a` Inhibits Warning on `api-a`

Set `api-a` to level 2:

~~~bash
docker compose exec api-a python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/set?level=2').read().decode())"
~~~

Verify in Prometheus:

~~~promql
ALERTS{alertname="DemoServiceDegraded",instance="api-a:8000",alertstate="firing"}

ALERTS{alertname="DemoServiceOutage",instance="api-a:8000",alertstate="firing"}
~~~

Once critical passes `for`:

- Prometheus **keeps both warning and critical firing** on `api-a`.
- Alertmanager routes critical to `payments-critical`.
- The inhibition rule matches source `DemoServiceOutage,critical`, target `DemoServiceDegraded,warning`, and identical `service,environment,instance`.
- Warning **for `api-a`** is inhibited from notifications while the source holds.
- Warning **for `api-b`** can still notify because `instance` differs.

To confirm suppression, inspect **Alertmanager UI / API** and webhook logs—never expect `ALERTS` in Prometheus to vanish just because Alertmanager inhibited the alert.

### 10.11. Experiment D — Silence Critical During Maintenance While Still Firing

In the Alertmanager UI at `http://127.0.0.1:9093/`, create a **silence** matching:

~~~text
alertname = DemoServiceOutage
instance  = api-a:8000
~~~

Set a short duration, e.g., **5 minutes**, comment "Lab silence test," and creator info. While the silence is active:

- Critical `DemoServiceOutage` on `api-a` **stays firing in Prometheus** while level remains 2.
- Alertmanager suppresses matching critical notifications.
- Inhibition continues evaluating source/target states and matchers; **never assume silencing a critical source automatically un-inhibits and sends the warning**. Observe actual inhibit/silence status directly.
- Never silence all `severity="critical"` just to demo the UI; keep scopes narrow.

Afterward, let the silence expire or expire it via the UI, confirming Alertmanager resumes delivering notifications per routing cadence. Expiring a silence may not trigger an instant webhook message; normal timers still govern delivery.

### 10.12. Experiment E — Resolve and Observe the Webhook

Reset both exporters:

~~~bash
docker compose exec api-a python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/set?level=0').read().decode())"

docker compose exec api-b python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/set?level=0').read().decode())"

docker compose logs --tail=50 webhook
~~~

Once conditions clear, Prometheus marks alerts inactive (per evaluation cadence/semantics). Alertmanager can send `status="resolved"` notifications if `send_resolved: true` and prior group state was notified appropriately. **Never assume every never-notified or suppressed alert sends a resolved webhook.**

### 10.13. Inspecting via HTTP API

~~~bash
# Prometheus: alert state from rule evaluator.
curl -s http://127.0.0.1:9090/api/v1/alerts

# Alertmanager: active/resolved alerts and suppression state via API.
curl -s http://127.0.0.1:9093/api/v2/alerts

# Current notification/alert groups.
curl -s http://127.0.0.1:9093/api/v2/alerts/groups

# List of silences and statuses.
curl -s http://127.0.0.1:9093/api/v2/silences
~~~

API output changes over time; to diagnose why an alert produced no notification, check labels, Alertmanager receiver, `status.silencedBy` / `status.inhibitedBy` (per response schema), routes, and webhook logs. Do not draw conclusions from a single GET taken before `for` or `group_wait` elapsed.

### 10.14. Stopping the Lab

~~~bash
docker compose down
~~~

`docker compose down` preserves named volumes `prometheus-data` and `alertmanager-data` by default. Restarting may retain prior history/state via retention and persistence. Never delete volumes containing data you want to keep.

## 11. Testing Configs and Rules Before Production

### 11.1. Two Separate Validation Layers

**Detection layer (Prometheus):**

~~~bash
promtool check config prometheus.yml
promtool check rules alerts.yml
promtool test rules alert-rule-tests.yml
~~~

**Delivery layer (Alertmanager):**

~~~bash
amtool check-config alertmanager.yml
~~~

`promtool` validates rule files and expressions per your tool version. `amtool check-config` validates Alertmanager configuration against its schema. **Neither proves the downstream webhook receives messages**, verifies on-call schedules, or replaces controlled end-to-end testing.

### 11.2. Simple Unit Test for Pending/Firing

File `unit-test-alerts.yml` illustrates testing an alert held longer than `for`. Assume `alerts.yml` holds `DemoServiceOutage` from Section 10:

~~~yaml
rule_files:
  - alerts.yml

evaluation_interval: 15s

tests:
  - interval: 15s
    input_series:
      - series: 'demo_service_failure_state{job="demo",service="checkout",environment="lab",team="payments",instance="api-a:8000"}'
        values: '2x15'

    alert_rule_test:
      - eval_time: 15s
        alertname: DemoServiceOutage
        exp_alerts: []

      - eval_time: 45s
        alertname: DemoServiceOutage
        exp_alerts:
          - exp_labels:
              job: demo
              service: checkout
              environment: lab
              team: payments
              instance: api-a:8000
              severity: critical
            exp_annotations:
              summary: 'Service checkout critical outage on api-a:8000'
              description: 'Simulated fault level >=2; lab only'
~~~

Run with:

~~~bash
promtool test rules unit-test-alerts.yml
~~~

At T=15s, `for:30s` has not elapsed so it is not firing. At T=45s, given continuous input from T=0 and 15s evaluation, it fires. This test **checks only Prometheus rules**; silences, inhibition, and routing must be tested separately on Alertmanager. When using different tool versions, compare fixture syntax and actual errors rather than assuming examples run verbatim.

### 11.3. Routing Tests and Minimum Scenarios

Where your `amtool` version supports direct route testing, use the version's route-test subcommands. Regardless of tooling, verify **at least** this scenario matrix:

| Alert labels | Expected receiver | Notes |
| --- | --- | --- |
| `team=payments, severity=critical` | `payments-critical` | Matches first child route |
| `team=payments, severity=warning` | `payments-warning` | Matches second child route |
| `team=platform, severity=critical` | `fallback` in lab config | No platform route in lab |
| Missing `team`, `severity=warning` | `fallback` | Catches missing ownership labels |
| Two warnings differing in `instance`, sharing `alertname/service/environment` | One notification group | May update per `group_interval` |
| Critical + warning on same `instance` | Critical sent, warning inhibited | Both still firing in Prometheus |
| Critical `api-a`, warning `api-b` | Neither inhibits the other | `instance` included in `equal` |
| Critical silenced | Zero critical notifications during silence | Must remain firing in Prometheus |

Route tests to a **staging/test receiver** before connecting real on-call channels; never send fake pages to production rotations just to verify configs.

### 11.4. Testing Label Changes During Deployments

Changing `job`, `service`, `team`, `region`, `severity`, or `instance` can:

- Change alert identity, impacting deduplication.
- Break route matching, falling back to `fallback`.
- Split or merge groups unexpectedly.
- Break inhibition when `equal` labels stop aligning.
- Orphans active silences so they stop matching new alerts.

For major label changes, run side-by-side or canary checks and verify Alertmanager routing. Never assume a firing PromQL rule automatically notifies the same people as before.

## 12. Observing the Alerting Pipeline Itself

### 12.1. Which Layers Need Monitoring?

A system does not "have alerting" merely because YAML was committed:

~~~mermaid
flowchart TD
    MET["Does raw metric have data?"] --> PR["Is PromQL expr right?"]
    PR --> STATE["Does alert fire on time?"]
    STATE --> TRAN["Does Prometheus deliver to Alertmanager?"]
    TRAN --> MATCH["Do route / silence / inhibit match?"]
    MATCH --> HOOK["Did receiver accept it?"]
    HOOK --> HUMAN["Did on-call respond?"]
~~~

Every arrow can fail **independently**. For example:

- Metric dropped by `metric_relabel_configs`: PromQL empty, rule never fires.
- Alert firing yet `alertmanagers` points to wrong hostname: transport failure.
- Alertmanager gets alert yet `team` route mismatches: goes to fallback or wrong receiver.
- Receiver returns HTTP 500: Alertmanager logs errors/retries, zero messages processed.
- Receiver returns HTTP 200: proves HTTP endpoint answered successfully, **not** that an engineer read it or opened a ticket.

### 12.2. Checking Prometheus

~~~promql
# Alert instances currently pending/firing exposed under ALERTS.
ALERTS{alertname="DemoServiceOutage"}

# Scrape success of metrics source.
up{job="demo"}

# Check rule evaluator errors on versions exposing this metric.
rate(prometheus_rule_evaluation_failures_total[5m])

# Errors sending notifications to Alertmanager, if metric exists.
rate(prometheus_notifications_errors_total[5m])
~~~

Internal metric names and labels vary by Prometheus release. Verify against raw metrics and `/metrics` on your live Prometheus rather than hardcoding internal metrics that don't exist in your version.

Inspect:

~~~text
Prometheus /alerts
Prometheus /rules
Prometheus /api/v1/alerts
Prometheus /api/v1/rules
Prometheus /status
~~~

`/alerts` shows rule detection state. It cannot confirm "email notification delivered" after Alertmanager processing.

### 12.3. Checking Alertmanager

Useful self-monitoring metrics on supported versions:

~~~promql
# Notifications dispatched per integration.
rate(alertmanager_notifications_total[5m])

# Notification delivery errors to integrations.
rate(alertmanager_notifications_failed_total[5m])

# Active alerts known to Alertmanager (not service RPS).
alertmanager_alerts
~~~

In practice, **Prometheus must scrape Alertmanager** to query these metrics. Section 10's lab scrapes only Prometheus and the two exporters; thus these three queries are **reference queries** and have no data unless you add a scrape job for Alertmanager:

~~~yaml
scrape_configs:
  - job_name: alertmanager
    static_configs:
      - targets: ["alertmanager:9093"]
~~~

After adding the job to Prometheus config, reload/restart per procedure, verify `up{job="alertmanager"}`, and check metric names. Never treat `alertmanager_notifications_total > 0` as proof current alerts reached the right person; it is merely an event counter over time.

### 12.4. Health and Status Checks

~~~text
Prometheus up{job="alertmanager"} = 1?
Is Alertmanager UI/API reachable?
Are receiver webhooks or on-call integrations healthy?
Are notification failures/retries spiking abnormally?
Are overly broad or un-expired silences active?
Are too many routes falling through to fallback?
~~~

Organizations typically need an external **dead-man's switch / heartbeat monitor**: the system emits a periodic end-to-end signal, and an external system confirms arrival or alerts via a separate channel. Never rely solely on Prometheus monitoring Prometheus; when it dies completely, its rules stop running.

### 12.5. `resolve_timeout` Does Not Replace `for`

~~~yaml
global:
  resolve_timeout: 5m
~~~

`resolve_timeout` configures how Alertmanager marks an alert resolved when source updates **lack an explicit expiration timestamp**, per API/integration semantics. It does **not** mean alerts must hold for 5 minutes before firing; that is `for` inside Prometheus. With modern Prometheus as the alert source, never rely on `resolve_timeout` as a substitute for sending resolved updates and verifying connectivity.

## 13. Useful vs. Counterproductive Noise-Reduction Practices

### 13.1. Suppress Warnings Caused by Related Criticals, Never Unrelated Alerts

Reasonable dependency hierarchy:

~~~text
Database cluster unreachable (critical)
  ├─ Checkout DB latency high (warning)
  ├─ Checkout retry rate high (warning)
  └─ Checkout connection pool pending high (warning)
~~~

When root-cause database critical fires, scoped warnings can be inhibited to cut noise. However, "any critical in `environment=prod`" **must never** suppress every warning in production:

~~~yaml
# DANGEROUS DESIGN EXAMPLE: scope far too broad; never use directly.
inhibit_rules:
  - source_matchers:
      - severity="critical"
    target_matchers:
      - severity="warning"
    equal:
      - environment
~~~

If all alerts share `environment="prod"`, one unrelated critical silences warnings across every service. Match specific sources/alert names and relational scope labels like `cluster,service,instance` matching real topology.

### 13.2. Overly Broad Grouping Hides Severity

~~~yaml
# Usually far too broad for most systems:
group_by: ['team']
~~~

A single group for all team alerts merges outages across 10 services and 3 regions into one massive unreadable message, while `group_interval` **delays notifying newly arriving alerts**.

A safer group key set where suitable:

~~~yaml
group_by: ['alertname', 'service', 'environment']
~~~

Add `region` if incidents must split per region. If per-instance pages are wanted, consider keeping `instance` while accepting higher notification volume. No single `group_by` fits every service.

### 13.3. Overly Narrow Grouping Triggers Notification Storms

~~~yaml
# Easily turns a rollout into hundreds of notification groups.
group_by: ['alertname', 'instance', 'pod_uid']
~~~

With continuously rotating `pod_uid` labels, Alertmanager sees new group keys and spawns many groups. View incidents at the **decision-making granularity** (service/cluster), keeping per-instance details in descriptions or dashboard links.

### 13.4. Indefinite Silences Blind Alerting

Silences do not replace remediation. Every production silence needs:

- Creator and linked ticket/runbook as justification.
- Minimal matchers specifying `service/environment/alertname` and blast radius.
- Explicit expiration—never open-ended indefinitely.
- Verification of matched alerts before and during the silence.
- Regular reviews of active silences.

When maintenance causes real faults, Prometheus still records metrics and alert states; that is why silences beat disabling instrumentation or deleting rules. Yet if Alertmanager/UI goes down too, keep config management accessible from infrastructure tooling.

### 13.5. Mutes and Inhibition Do Not Replace Escalation Policies

Critical alerts route to primary on-call, then escalate automatically if unacknowledged. Ownership rules and multi-tier escalation normally live in **on-call management systems** or downstream integrations. Alertmanager controls routing/delivery per receivers and timings; it does not verify human acknowledgement or remediation.

## 14. Integrating Grafana, On-Call, and SLO Operations

### 14.1. Grafana Dashboards Are Not Alert Delivery Systems

Grafana can:

- Query Prometheus and plot metric charts.
- Let responders investigate alerts via dashboard links.
- Run **Grafana-managed alerting** separately if configured.

Never assume every alert "shown in Grafana" is a **Prometheus alerting rule routed through the same Alertmanager**. Know whether rules run in Prometheus or Grafana, which Alertmanager holds notification policies, and how many independent pipelines exist.

### 14.2. Linking Dashboards and Runbooks in Annotations

~~~yaml
annotations:
  summary: "{{ $labels.service }} has high 5xx error ratio"
  description: "Check throughput, error ratio, and p95 latency"
  runbook_url: "https://example.invalid/runbooks/checkout-high-errors"
  dashboard_url: "https://example.invalid/dashboards/checkout"
~~~

In production, replace example URLs with properly authorized addresses; never embed static tokens/secrets in URLs. Alertmanager/receiver templates can render annotations into notifications, while **routing must still rely on stable labels**.

### 14.3. SLO Burn-Rate Alerts Need Both Definition and Routing

An alerting rule catching elevated burn rate:

~~~yaml
groups:
  - name: slo-burn
    rules:
      - alert: CheckoutErrorBudgetBurnHigh
        expr: |
          (
            (
              sum by (service) (
                rate(http_requests_total{
                  service="checkout",status=~"5.."
                }[5m])
              )
              /
              sum by (service) (
                rate(http_requests_total{service="checkout"}[5m])
              )
            ) / 0.001
          ) > 14.4
        for: 2m
        labels:
          severity: critical
          team: payments
        annotations:
          summary: "Checkout burning error budget rapidly"
~~~

This is a **single illustrative expression over a 5-minute window**, not a full multi-window SLO alerting suite. To curb noise, combine fast/slow windows, check traffic volume and numerator/denominator completeness, and calibrate thresholds to your 30-day SLO or target period.

Prometheus decides when `CheckoutErrorBudgetBurnHigh` fires. Alertmanager decides which on-call team gets paged, how it batches with co-occurring service alerts, whether maintenance silences apply, and whether HA duplicates get suppressed.

### 14.4. Duplicate Notifications From Multiple Evaluation Engines

Running both Prometheus alert rules and Grafana-managed alerts for the same symptom can produce differing alert names or label sets, firing **two notifications**. Alertmanager only deduplicates matching configured alert identities; it cannot infer two alerts belong together just because their annotations match.

Assign one authoritative alert owner, or implement intentional incident-management deduplication downstream. Document which alerts come from Prometheus, Grafana, or other monitors to simplify debugging.

## 15. Security, Access Control, and Alertmanager High Availability

### 15.1. Which Endpoints Need Protection?

Prometheus and Alertmanager expose APIs/UIs for viewing alerts/routes and creating/managing silences. Anyone authorized to create broad silences can **blind critical pages to on-call** without editing a single line of PromQL.

Recommendations:

1. Restrict network access to Alertmanager API/UI and config/reload endpoints.
2. Enforce TLS/auth and RBAC via infrastructure/reverse proxies or managed provider controls.
3. Keep email/webhook/on-call integration credentials in secret stores rather than docs or source code.
4. Audit silence creation/edits and routing updates against ticket/change management.
5. Keep PII, tokens, raw URLs, and customer data out of alert labels/annotations.
6. Ensure receivers handle HTTPS/certificates, retries, rate limits, and idempotency appropriately.

### 15.2. Alertmanager HA Configuration and Duplicates

Systems may run multiple Prometheus and multiple Alertmanager instances. Proper HA requires:

- Prometheus instances able to push to all managed Alertmanager nodes.
- Alertmanager replicas configured in an HA gossip cluster when clustering is needed.
- Consistent alert labels across Prometheus replicas for deduplication while preserving genuinely distinct sources.
- Identical routing/receiver configurations across Alertmanager replicas.
- Testing failover, silence replication, notification deduplication, and network partitions.

**Never promise "exactly-once notification" across arbitrary network partitions or retries.** Receivers/incident tools should handle occasional duplicate deliveries idempotently. A webhook HTTP 200 confirms HTTP receipt, not completion of downstream work.

### 15.3. Alertmanager Storage and HA Differ From TSDB Retention

Prometheus TSDB stores raw/recorded metrics; Alertmanager manages **alerts, silences, and notification state** for delivery. These are two separate state stores:

- Deleting/silencing an alert in Alertmanager never deletes the underlying Counter in Prometheus TSDB.
- Prometheus retention expiration is unrelated to silence expiry.
- On Alertmanager restart, grouping/silence state depends on persistence/HA config; test behavior against your actual storage path and topology.
- Never infer "resolved" merely because someone deleted a silence or a Grafana panel changed color.

## 16. Runbook for Lost, Duplicate, and Silenced Alerts

### 16.1. Diagnostic Table

| Symptom | Suspected layer | Verification and fix |
| --- | --- | --- |
| Metrics look healthy yet no firing alert | PromQL/threshold | Run `expr` directly, check units and time range |
| Rule stuck pending without firing | Prometheus `for`/evaluation | Verify condition continuity, scrape jitter, `for` |
| Prometheus fails to load alert rule | Config/rule loading | `promtool check rules`, `/rules`, logs, `rule_files` |
| Rule expression empty after deploy | Metric labels or dropped target | `up`, raw selectors, vector matching, relabeling |
| Prometheus firing yet invisible in Alertmanager | Alertmanager discovery/network | `alerting.alertmanagers`, HTTP connectivity, notification errors |
| Alertmanager sees it yet sends to fallback | Labels or route order | Compare matchers, `team/severity`, nested routes, `continue` |
| Alertmanager sees it yet delays notification | Group timing | `group_wait`, `group_interval`, `repeat_interval` |
| Alert firing yet shows `silencedBy` | Silence | Check matchers, comment, start/end, owner |
| Warning firing yet shows `inhibitedBy` | Inhibition | Find source critical and `equal` labels |
| Notifications skipped during maintenance | Mute time interval | Schedule, timezone, route scope |
| Webhook keeps returning 500/timeout | Receiver/integration | Webhook logs, network, TLS, retry metrics |
| Single instance fires duplicate notifications | Labels/HA/route `continue` | Compare alert labels, HA replica labels, overlapping routes |
| Outage across 20 pods sends 20 pages | Overly narrow `group_by` | Omit pod/instance from group key where sensible, keep in annotations |
| New instance added yet no immediate message | `group_interval` | Group already notified; waiting for next update tick |
| Critical stopped yet warning still silent | State/timing/suppression | Check active silence/inhibition and group timing |
| Resolved notification arrived yet incident ongoing | Downstream workflow | Compare against live condition, ticket/ack status |
| Wrong team paged after label change | Label contract/routing | Check `team` from rule and metadata; roll back labels |
| Silence matches too many alerts | Overly broad matchers | Narrow scope, expire, audit/approve |
| `up==0` produces no notification | Alert rule/data path or Alertmanager | Confirm rule firing then trace pipeline layer by layer |
| Prometheus died silently | Self-monitoring limitation | External heartbeat / HA / out-of-band monitoring |

### 16.2. Ten-Step Diagnostic Procedure

1. **Identify the specific alert:** `alertname,service,environment,instance,severity,team` and expected timestamps.
2. **Check raw metrics:** raw time series, scrape targets, discovery, timestamps/staleness, sample density.
3. **Run `expr` directly:** are elements breaching threshold, and do labels match?
4. **Inspect Prometheus `/alerts`:** inactive, pending, or firing? Has `for` elapsed?
5. **Inspect `/rules` and logs:** rule loaded, evaluation errors, recent last evaluation?
6. **Check Prometheus → Alertmanager transport:** `alertmanagers` config, endpoints, error/retry metrics.
7. **Inspect Alertmanager active alerts:** did the alert arrive with accurate labels/annotations?
8. **Check route, group, and suppression:** which receiver, `group_by`, `group_wait`, `group_interval`, silence, inhibition, mute time?
9. **Check receiver:** webhook/email/on-call delivery errors, HTTP status, secrets/TLS/network, downstream ack.
10. **Verify continuously and roll back:** check for duplicates/gaps post-deploy, fix the exact layer, and document the incident.

**Investigation rule:** start at the first layer whose output diverges from expectations; never tweak Alertmanager timeouts to cure an empty PromQL expression, and never hack PromQL to bypass an active silence.

### 16.3. When Many Notifications Arrive at Once

Diagnose in sequence:

~~~text
One alert instance or many alert instances?
  → If many: how many label sets did Prometheus expr emit?
One receiver or multiple receivers?
  → If multiple: route order, continue, duplicate pipelines?
One groupLabel or many groupLabels?
  → If many: does group_by keep pod/instance/high-cardinality labels?
Same alert identity from multiple Prometheus servers?
  → Check external_labels and HA dedup.
Repeating over time?
  → Check repeat_interval, notify retries, receiver acknowledgements.
~~~

Never silence all alerts as your first reaction to a notification storm: you risk hiding brand-new critical incidents. To damp noise urgently, use tight matchers, short expiry, and assign an owner.

## 17. Self-Test Questions and Exercises

1. Does the question "Did 5xx RPS exceed 10?" belong to Prometheus or Alertmanager?
2. Which component answers "Should this alert route to payments or platform?"
3. How does `for: 2m` affect `pending` and `firing` states?
4. How does `group_wait: 30s` differ from `for: 30s`?
5. How does `keep_firing_for` differ from `repeat_interval`?
6. For what reasons might a firing alert produce zero notifications?
7. Can two alerts differing in `instance` yet sharing `alertname,service,environment` belong to one group?
8. Does grouping alter alert instance count in Prometheus?
9. Why does the root route need a fallback `receiver`?
10. An alert matches two sibling routes and the first has `continue: false`: what happens?
11. When should you use `continue: true`, and what is its risk?
12. What does route `team="payments",severity="critical"` do if an alert lacks `team`?
13. Why should `team` be an alert label rather than only annotation text?
14. What issue can `group_by: ['team']` cause across multiple services?
15. What issue can `group_by: ['pod_uid']` cause during rolling deployments?
16. Distinguish `group_interval` from `repeat_interval`.
17. What fields does a silence need to be used safely during maintenance?
18. Does inhibition make Prometheus stop firing the target warning?
19. Why use `equal: [service,environment,instance]` instead of just `environment`?
20. If both source and target lack `instance`, what can happen?
21. Why can't a previously sent warning be recalled after a critical alert fires later?
22. When do `mute_time_intervals` fit better than manual silences?
23. Does `up=1` on `/metrics` mean business API requests are healthy?
24. When Prometheus fires yet Alertmanager UI shows nothing, which layers must you inspect?
25. When Alertmanager UI shows the alert yet webhook logs show nothing, what do you check?
26. What did Lab Experiment C show about `api-a` vs. `api-b` warnings when `api-a` turned critical?
27. After creating a silence for `DemoServiceOutage`, does the source critical stay firing in Prometheus?
28. Why doesn't a resolved notification prove an incident ticket was closed?
29. How do differing `replica` labels across two HA Prometheus nodes affect deduplication?
30. When is sending notifications to two receivers intentional, and when is it a bug?
31. Does `amtool check-config` prove a webhook works?
32. Why is an external heartbeat / dead-man's switch valuable outside the monitoring system?
33. With Grafana-managed alerts running alongside Prometheus, what duplicate-pipeline risk exists?
34. Name three good labels for routing and three values never to put in alert labels.
35. Why can't `resolve_timeout` replace `for`?
36. Build a checklist for migrating a route from payments to platform without dropping alerts.

**Guided answers:**

- (1) Prometheus `expr`. (2) Alertmanager routes. (3) Requires condition to persist continuously for `for` before firing.
- (4) `for` delays firing; `group_wait` delays a group's first notification. (5) `keep_firing_for` holds firing state; `repeat_interval` re-sends notifications.
- (6) Pending, `group_wait`, silence, inhibition, mute interval, route/receiver error, notification timing/network. (7) Yes, if group key omits `instance`. (8) No.
- (9) Catches alerts unmatched by child routes. (10) Stops checking remaining siblings after matching. (11) Needed when two owners must be notified, yet risks duplicates.
- (12) Does not match; may fall through to fallback. (13) Routing matches labels. (14) Merges incidents from different services too broadly. (15) Group churn / notification storm.
- (16) Updating groups on changes vs. reminding on unchanged firing groups. (17) Narrow matchers, start/end, owner, comment, expiry.
- (18) No. (19) Suppress only within the related entity's scope. (20) Missing/empty values count as equal, causing overly broad inhibition.
- (21) Inhibition only suppresses future sends. (22) Recurring scheduled mutes. (23) No, that reflects scrape endpoint health.
- (24) Alertmanager endpoint config, network, delivery errors, logs, alert labels. (25) Route match, `group_wait`, silence/inhibit/mute, webhook response, and container logs.
- (26) `api-a` warning is inhibited by same-instance critical; `api-b` warning still sends. (27) Yes, while the expression holds.
- (28) Alertmanager does not manage ticket workflow completion. (29) Two differing label identities can cause duplicates. (30) Intentional dual-team notification vs. unintended `continue`.
- (31) No, it only validates config syntax/structure. (32) A dead Prometheus cannot alert on itself. (33) Both systems evaluating one outage can page twice.
- (34) Good: `service`, `team`, `severity`; avoid `request_id`, `token`, `user_id`. (35) One handles Alertmanager expiration without end updates; the other controls Prometheus pending duration.
- (36) Inventory alerts/labels/receivers, test routing, canary webhook, verify notifications, check fallback, keep config rollback, and audit.

## 18. Production Readiness Checklist for Alertmanager

### 18.1. Prometheus and Rule Logic

- [ ] Alert `expr` reflects real faults with reliable metrics and adequate scrape density.
- [ ] Reasonable `for`/`keep_firing_for` curb flapping without acting as routing substitutes.
- [ ] Alert output labels stay stable (`service,environment,team,severity`), free of PII/secrets/high cardinality.
- [ ] Prometheus declares accurate Alertmanager endpoints with needed HA/network/TLS/auth.
- [ ] Dedicated alerts catch lost scrapes / data absence rather than treating empty vectors as healthy.
- [ ] New alerts pass `promtool check rules` and `promtool test rules`.

### 18.2. Alertmanager and Notifications

- [ ] Root fallback receiver and explicit priority route tree exist with zero unintended route shadowing.
- [ ] `matchers` target real labels and are tested for missing-label edge cases.
- [ ] `continue` is used sparingly and intentionally without unwanted duplicate paging.
- [ ] `group_by` matches incident scope without pod UIDs or volatile labels.
- [ ] `group_wait`, `group_interval`, and `repeat_interval` match urgency and notification rate limits.
- [ ] Inhibition distinguishes source/target cleanly with specific `equal` keys, avoiding blank-label over-suppression.
- [ ] Silences enforce owners, comments, tight matchers, expiry, and periodic audits.
- [ ] Mute time intervals match timezones, schedules, and routes, reviewed with on-call teams.
- [ ] Receivers are tested end-to-end against test channels with proper secrets and retries.
- [ ] `amtool check-config` PASSES and live Alertmanager loaded the right config.
- [ ] Notification failures, dedup, HA, and receiver delivery are monitored.

### 18.3. On-Call Responders and Operational Safety

- [ ] Suitable runbook and dashboard links live in alert annotations.
- [ ] Acknowledgement/escalation workflows exist in downstream on-call tooling.
- [ ] Out-of-band monitoring (heartbeat/dead-man's switch) watches Prometheus/Alertmanager.
- [ ] Tested behavior when targets vanish, Alertmanager restarts, webhooks time out, and silences expire.
- [ ] Never trigger real production pages when testing configs; use test webhooks/channels.
- [ ] Every route/grouping/inhibition change has an owner and rollback plan.
- [ ] Alertmanager API/silences are access-controlled, restricting who can alter notification policies.

## 19. Official References and Conclusion

Cross-check exact syntax and semantics against **your deployed Prometheus/Alertmanager version**:

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — `alert`, `expr`, `for`, `keep_firing_for`, labels, and annotations.
- [Prometheus — Alertmanager overview](https://prometheus.io/docs/alerting/latest/alertmanager/) — routing, grouping, inhibition, silences, and HA.
- [Prometheus — Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/) — routes, receivers, matchers, `group_by`, time intervals, and inhibition rules.
- [Prometheus — Notification template reference](https://prometheus.io/docs/alerting/latest/notifications/) — templates and notification data.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `alerting.alertmanagers` and rule files.
- [Prometheus — Rule unit testing](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/) — `promtool test rules`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `/api/v1/alerts` and `/api/v1/rules`.
- [Alertmanager — Management API](https://prometheus.io/docs/alerting/latest/management_api/) — querying and managing Alertmanager state via API.
- [Alertmanager — amtool CLI](https://github.com/prometheus/alertmanager#amtool) — checking configs and managing state via `amtool`; match to your running version.

**Conclusion:** **Prometheus detects faults and tracks alert state**, whereas **Alertmanager governs notification distribution**. `for` differs from `group_wait`; `keep_firing_for` differs from `repeat_interval`; grouping is not PromQL aggregation; silences, inhibition, and mute intervals **never stop an alert rule from firing**. When a firing alert produces zero notifications, inspect sequentially **rule → connectivity → route → group timing → suppression → receiver → on-call** instead of editing the wrong layer. A well-built configuration ensures critical incidents **reach the right responders** while curbing noise without blinding essential operational signals.
