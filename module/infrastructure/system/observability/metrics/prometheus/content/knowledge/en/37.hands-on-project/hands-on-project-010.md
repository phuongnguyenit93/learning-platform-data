# Building Two Replicas and Reconciling Data or Alerts When One Host Is Lost

**Project scenario:** the `checkout` service already emits metrics for Prometheus. When there is only one Prometheus Server, a host maintenance window, crash, or disk loss can cause the system to **stop scraping**, **stop evaluating alerting rules**, and make dashboards unqueryable. The goal of this project is to deploy **two independent Prometheus replicas** that both scrape the service, send alerts to Alertmanager, and experiment when **one replica loses connectivity/is stopped**. Then distinguish the data still collected by the surviving replica from the missing data in the dead replica's TSDB, and verify that notifications still reach their destination.

This lesson belongs to the **Hands-on Project** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module: learning to operate Prometheus from time-series, scrape/discovery/relabeling, PromQL, label design, recording/alerting rules, TSDB, and Grafana integration to performance and cardinality. The project combines all those topics around a **high availability (HA) and failover verification** problem. There are no additional academic constraints from `SPECIAL_NOTE`.

> **Important distinction:** two containers on **the same host** allow practicing **one process/replica being stopped**, but **cannot survive losing the entire Docker host**. To test losing **a real physical host/VM**, place the two Prometheus instances on **two failure domains**, each with its own storage; the exporter, Alertmanager, and verification system must sit outside the host where the fault is injected. The lesson includes that extended option and does not call a single-host lab host-level HA.

## 1. Objectives and deliverables

After this lesson, the practitioner must be able to:

1. Explain why Prometheus HA uses **two instances scraping together** without **sharing a TSDB**.
2. Stand up two Prometheus Servers with the same scrape/rule config and different `replica` labels.
3. Have a lab HTTP exporter emitting a Counter, a Gauge/heartbeat, and a `process_start_time_seconds` metric.
4. Stand up Alertmanager and a lab webhook to **observe real notifications**, rather than stopping at an `ALERTS` query.
5. Understand how `external_labels` and `alert_relabel_configs` preserve HA identity during remote-write while dropping the replica label from alert identity.
6. Verify target discovery/`up`, sample freshness, Counter `rate`, and error ratio on both instances.
7. Inject a **controlled** fault by stopping replica A and verify that replica B still collects samples.
8. Prove that replica B detects A is unscrapeable via `up{job="prometheus"}==0`.
9. Distinguish Prometheus `firing` from Alertmanager receiving an alert and the webhook receiving a notification.
10. Recover replica A and reconcile the sample gap **on A only**; do not claim A was “backfilled” by B.
11. Test the reverse with B, reason about the case where **both** replicas die, and explain the need for external monitoring.
12. Design a real architecture on **two independent hosts**, with an Alertmanager/query path outside the shared failure domain.
13. Use `promtool test rules` to test the pending/firing/resolved timeline of a replica-down alert.
14. Evaluate the necessity of **HA dedup at the remote backend** and query failover for Grafana.
15. Write a result report, production checklist, and rollback runbook.

**Outputs the learner creates in the lab:** `compose.yaml`, two Prometheus config files, `rules.yml`, `alertmanager.yml`, `app.py`, `webhook.py`, and `peer-down.test.yml`. These filenames appear **in Markdown examples**; the worker must not create them outside the lesson.

## 2. Target architecture and failure domains

```mermaid
flowchart TB
    APP["Demo app exporter :8080"]
    PA["Prometheus A :9090\nSeparate TSDB A\nreplica=a"]
    PB["Prometheus B :9090\nSeparate TSDB B\nreplica=b"]
    AM["Alertmanager :9093"]
    WH["Webhook receiving notifications"]
    API["Grafana / API clients"]
    APP -->|"scrape"| PA
    APP -->|"scrape"| PB
    PA -->|"scrape peer + self"| PA
    PA -->|"scrape peer"| PB
    PB -->|"scrape peer"| PA
    PB -->|"scrape peer + self"| PB
    PA -->|"relabelled alerts"| AM
    PB -->|"relabelled alerts"| AM
    AM --> WH
    API -.->|"select datasource A or B"| PA
    API -.->|"select datasource A or B"| PB
```

The `scrape` arrows represent **Prometheus pulling metrics**, not the exporter pushing data into Prometheus. Both A and B select the same app target. Each replica has its **own WAL, Head, TSDB blocks, retention, and rule state**.

### 2.1. “What stays alive” table when A is stopped

| Component | Before A stops | While A is stopped, B is healthy | After A restarts |
|---|---|---|---|
| Demo app/exporter | Emits metrics | Still serves B | Still serves both |
| Prometheus A | Scrape + rule eval | **Inactive** | Resumes scrape + rule eval |
| A's TSDB | Writes local samples | **No new samples** | Has a gap to record |
| Prometheus B | Scrape + rule eval | **Continues operating** | Continues operating |
| B's TSDB | Writes local samples | **Continues getting samples** | Not reset by A |
| Alertmanager | Receives A/B alerts | Receives alerts from B | Receives from A/B again |
| Webhook | Receives notifications | Can receive A-down alert | Receives resolved per policy |
| Grafana pointing **only to A** | Queryable | **Loses datasource** | Can query A again |
| Grafana pointing to **B** | Queryable | Still queryable | Still queryable |

**Two Prometheus servers do not automatically sync local samples.** If a dashboard needs to query across replicas or maintain continuous history on one endpoint, add a **query layer with failover/dedup**, or an appropriate remote-storage backend; that is a **separate** architectural component, not provided out of the box simply by running two processes.

### 2.2. Three commonly confused concepts

- **HA replication:** two Prometheus servers scrape the same targets to preserve data collection/rules when one instance dies.
- **Sharding:** splitting targets into disjoint subsets to scale capacity; if one shard dies, targets belonging to that shard may stop being scraped unless that shard has a replica.
- **Remote write:** sending samples to another backend; it does not mean the local TSDBs of A and B mirror each other.

This project uses **HA replication**, not sharding.

## 3. Prerequisites and safety boundaries

### 3.1. Lab environment

- A machine running Docker Engine + Docker Compose V2 (or Docker Desktop on Windows/macOS).
- Bash or PowerShell terminal can be used; some loop examples are shown separately.
- Lab host ports: `18080` (app), `19090` (Prometheus A), `29090` (Prometheus B), `19093` (Alertmanager).
- Connectivity to pull container images approved by the organization.
- A dedicated lab directory, **containing no production credentials**.
- Someone observing the lab dashboards/logs during fault injection.

### 3.2. Do not test against production

Only stop containers/VMs **dedicated to the lab**. Do not `kill -9` production Prometheus, break network connectivity on a real host, or shut down a customer-facing exporter. The lab can use container stop (graceful shutdown) to prove **A stops scraping**; real crashes/power loss introduce additional WAL/I/O risks and should be tested in advanced drills with an owner and backups.

### 3.3. Versions in the examples

This lesson illustrates with `prom/prometheus:v3.5.0`, `prom/alertmanager:v0.28.1`, and the Python image `python:3.12-alpine`. These are **lab tags**, not an assertion that they are the latest or organization-standardized versions. Before deploying, check image availability, digests, security notes, and binary/flag compatibility. Do not use `latest` in production.

### 3.4. What counts as PASS?

The lab passes when there is **evidence** across all four groups:

1. **Availability:** When A stops, B remains `Ready` and the `demo-app` target has `up=1`.
2. **Data:** B continues recording new sample timestamps for the app; A has no samples during A's downtime.
3. **Alert:** B fires `PrometheusReplicaEndpointDown`, Alertmanager receives it, and the webhook receives a notification; `LabHeartbeat` does not spam duplicate alerts due to the replica label.
4. **Recovery:** A returns, B observes A `up=1`, and the alert resolves; A starts with its own TSDB and does not automatically backfill the gap from B.

**Do not mark PASS just because Docker Compose shows container B is running.**

## 4. Label design and alert identity

Each Prometheus server has:

```yaml
global:
  external_labels:
    cluster: training-ha
    replica: a # A uses a, B uses b
```

**`external_labels` are attached when sending data outside Prometheus** (remote write, federation, alerts) according to each mechanism; they **do not appear by default in local instant-vector `up` output**. Do not write a local query `up{replica="a"}` and conclude the system is broken when it returns empty.

### 4.1. Why is `replica` needed in remote write?

Two Prometheus servers scrape the same exporter, producing nearly duplicate logical samples. A long-term/HA dedup backend needs to distinguish the source and apply dedup rules based on the replica/HA group label. If you drop `replica` before remote write and the backend lacks HA ingestion rules, you may encounter duplicates, out-of-order samples, or unwanted overwrites.

### 4.2. Why **drop** `replica` before Alertmanager?

An alert like `LabHeartbeat` is evaluated by both A and B, so both instances send the same logical business alert. If the alert identity includes `replica=a` or `replica=b`, Alertmanager will treat them as **two different alerts** and send duplicate notifications.

In both Prometheus configs, configure under **`alerting`**:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - api_version: v2
      static_configs:
        - targets: ["alertmanager:9093"]
```

Alert relabeling runs after external labels are applied when sending alerts, thus removing `replica` from the **alert identity** while preserving `cluster`. **Do not arbitrarily drop `instance` or `job`**: the peer-down alert needs `instance` to know which replica is unreachable.

### 4.3. Conditions for Alertmanager dedup to work properly

- Same `alertname`, same expression/rule labels/annotations serving the same purpose.
- Same label set **after alert relabeling** for the same logical alert.
- `replica` is dropped **only on the alert path**, without losing identity at the remote backend.
- Alertmanager route/grouping/repeat policy is verified via webhook logs.

If A and B run different rule versions, labels like `team/severity/namespace` may differ and Alertmanager treats them as two distinct alerts — it does not automatically deduplicate everything solely by `alertname`.

## 5. Lab project structure

Example paths learners can create **in a separate lab directory**:

```text
prometheus-ha-lab/
├── compose.yaml
├── prometheus-a.yml
├── prometheus-b.yml
├── rules.yml
├── alertmanager.yml
├── app.py
├── webhook.py
└── peer-down.test.yml
```

**These files are only illustrative for learners to build the lab**; the worker writes a single Markdown lesson and does not create lab files inside the module repository.

## 6. `compose.yaml` — two Prometheus instances and observability services

Create `compose.yaml` in the lab directory:

```yaml
name: prometheus-ha-lab

services:
  demo-app:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/app.py"]
    volumes:
      - ./app.py:/app/app.py:ro
    ports:
      - "127.0.0.1:18080:8080"
    networks:
      - ha-lab

  webhook:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/webhook.py"]
    volumes:
      - ./webhook.py:/app/webhook.py:ro
    networks:
      - ha-lab

  alertmanager:
    image: prom/alertmanager:v0.28.1
    command:
      - --config.file=/etc/alertmanager/alertmanager.yml
      - --storage.path=/alertmanager
    volumes:
      - ./alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
      - alertmanager_data:/alertmanager
    ports:
      - "127.0.0.1:19093:9093"
    depends_on:
      - webhook
    networks:
      - ha-lab

  prometheus-a:
    image: prom/prometheus:v3.5.0
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=24h
      - --web.listen-address=0.0.0.0:9090
    volumes:
      - ./prometheus-a.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules.yml:/etc/prometheus/rules.yml:ro
      - prometheus_a_data:/prometheus
    ports:
      - "127.0.0.1:19090:9090"
    depends_on:
      - demo-app
      - alertmanager
    networks:
      - ha-lab

  prometheus-b:
    image: prom/prometheus:v3.5.0
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=24h
      - --web.listen-address=0.0.0.0:9090
    volumes:
      - ./prometheus-b.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules.yml:/etc/prometheus/rules.yml:ro
      - prometheus_b_data:/prometheus
    ports:
      - "127.0.0.1:29090:9090"
    depends_on:
      - demo-app
      - alertmanager
    networks:
      - ha-lab

networks:
  ha-lab: {}

volumes:
  prometheus_a_data: {}
  prometheus_b_data: {}
  alertmanager_data: {}
```

### 6.1. Why does each replica use its own volume?

`prometheus_a_data` stores A's TSDB, and `prometheus_b_data` stores B's TSDB. Do not share one volume to “sync” them because Prometheus local TSDB **is not a multi-writer database**; two processes writing concurrently can contend on locks or cause corruption. Data resilience in this lesson comes from **two independent scrapes**, not a shared filesystem.

### 6.2. Why bind host ports to `127.0.0.1`?

Port mappings only open on the lab machine's loopback to reduce endpoint exposure risk. Inside the Docker network, containers still call each other by service name: `demo-app:8080`, `prometheus-a:9090`, `prometheus-b:9090`, and `alertmanager:9093`. **Do not use `localhost` as a scrape target between containers** because each container has its own loopback interface.

### 6.3. `depends_on` does not guarantee a service is Ready

Basic Docker Compose `depends_on` controls startup order; it does not prove the application inside is ready. The first few scrapes may record `up=0` while the app/Alertmanager are starting up. Wait for health endpoints to respond and several scrape intervals to pass before taking a baseline.

### 6.4. A single host is still a single point of failure

If the Docker host dies or loses power, **all** services in Compose, including Alertmanager/webhook, go down. A two- or three-host lab is required if you need to test a real failure domain; Compose is only a convenient way to simulate stopping **one replica**.

### 6.5. Do not set `restart: always` in basic fault injection

This lesson uses `docker compose stop prometheus-a` to create an outage long enough for the alert `for` duration. If Compose or an orchestrator immediately auto-restarts the container, the target downtime may be too short for the alert to fire; restart policy must be explicitly controlled in the **lab**. In production, automatic restarts are usually desired behavior.

## 7. `app.py` — HTTP exporter with Counter and heartbeat

This simple app uses only the Python standard library to avoid framework dependencies, supporting:

- `GET /ok`: increments the 200 response code Counter and returns HTTP 200.
- `GET /fail`: increments the 500 response code Counter and returns HTTP 500 **intentionally**.
- `GET /metrics`: exposes the 200/500 Counter, heartbeat Gauge, and process start timestamp.

```python
# app.py — run in the lab only.
import time
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

lock = threading.Lock()
counts = {"200": 0, "500": 0}
started = time.time()


class Handler(BaseHTTPRequestHandler):
    def respond(self, code: int, payload: bytes, content_type: str):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/metrics":
            with lock:
                success = counts["200"]
                failed = counts["500"]

            lines = [
                "# HELP lab_http_requests_total Synthetic HTTP requests.",
                "# TYPE lab_http_requests_total counter",
                f'lab_http_requests_total{{service="checkout",code="200"}} {success}',
                f'lab_http_requests_total{{service="checkout",code="500"}} {failed}',
                "# HELP lab_heartbeat Whether lab exporter is alive.",
                "# TYPE lab_heartbeat gauge",
                'lab_heartbeat{service="checkout"} 1',
                "# HELP lab_process_start_time_seconds Process start time.",
                "# TYPE lab_process_start_time_seconds gauge",
                f'lab_process_start_time_seconds{{service="checkout"}} {started:.3f}',
            ]
            data = ("\n".join(lines) + "\n").encode("utf-8")
            self.respond(
                200,
                data,
                "text/plain; version=0.0.4; charset=utf-8",
            )
            return

        if path == "/ok" or path == "/fail":
            code = "200" if path == "/ok" else "500"
            with lock:
                counts[code] += 1
            self.respond(int(code), b"lab response\n", "text/plain")
            return

        self.respond(404, b"not found\n", "text/plain")

    def log_message(self, format_string, *args):
        # Reduce log noise from Prometheus scrapes every 15s.
        pass


if __name__ == "__main__":
    print("lab exporter listening on :8080", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

### 7.1. Why doesn't `/metrics` increment the request Counter?

Both Prometheus instances scrape `/metrics`. If the exporter counted scrape requests themselves as “business requests”, adding replica B would artificially inflate request counts even when the application receives no extra traffic. Here, the Counter only increments when the learner calls `/ok` or `/fail`. Therefore, **the SLO request ratio does not depend on the number of scrapers**.

### 7.2. Why don't A's and B's Counters always match at a given query time?

A and B scrape on two independent schedules with jitter; if traffic arrives between their scrapes, A might store value 50 while B has already stored 51 at an instant query. **The source Counter is single**, but **the observed samples do not share exact timestamps**. Compare correctly using labels, freshness, `rate/increase` trends, and reasonable tolerance; do not expect bitwise equality at every instant.

### 7.3. Restarting the app vs. restarting Prometheus

If `demo-app` restarts, its in-process Counters reset to 0 and `lab_process_start_time_seconds` changes; this is a **Counter reset at the exporter**. If only Prometheus A restarts, the source Counter remains intact and B keeps scraping normally. When evaluating HA, avoid accidentally restarting the app and blaming a Counter reset on a failover bug.

### 7.4. Do not use this app in production

The demo exporter lacks authentication, authorization, rate limiting, HTTP timeouts, cardinality controls, or distributed storage. It illustrates Prometheus semantics for the lab, not a production exporter template.

## 8. `webhook.py` — recording Alertmanager notifications

The webhook receives HTTP POST JSON payloads from Alertmanager and prints useful fields to logs:

```python
# webhook.py — test receiver, do not use in production.
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length < 1 or length > 1_000_000:
            self.send_response(413)
            self.end_headers()
            return

        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self.send_response(400)
            self.end_headers()
            return

        print(
            "notification",
            "group_status=", payload.get("status"),
            "receiver=", payload.get("receiver"),
            "group_labels=", payload.get("groupLabels"),
            flush=True,
        )
        for alert in payload.get("alerts", []):
            print(
                "  alert=",
                alert.get("status"),
                alert.get("labels"),
                flush=True,
            )

        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()


if __name__ == "__main__":
    print("webhook listening on :8081", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8081), Handler).serve_forever()
```

### 8.1. Why do we need a webhook in addition to the Alertmanager UI?

Alertmanager's `/api/v2/alerts` shows alert states and received labels; it **does not prove on its own that an external receiver actually received an HTTP notification**. Webhook logs provide an extra layer of proof. Production integrations such as email/PagerDuty have their own retry, auth, and delivery status mechanisms that cannot be inferred from a lab webhook.

### 8.2. Reading logs safely

```bash
docker compose logs --tail=100 webhook
```

In the lab, labels contain no secrets. In production, webhook payloads may include annotations, URLs, and internal identifiers; do not print raw JSON payloads to unprotected logs.

## 9. `prometheus-a.yml` — replica A configuration

```yaml
# prometheus-a.yml
global:
  scrape_interval: 15s
  evaluation_interval: 15s
  external_labels:
    cluster: training-ha
    replica: a

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: demo-app
    metrics_path: /metrics
    static_configs:
      - targets:
          - demo-app:8080

  - job_name: prometheus
    metrics_path: /metrics
    static_configs:
      - targets:
          - prometheus-a:9090
          - prometheus-b:9090

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - api_version: v2
      static_configs:
        - targets:
            - alertmanager:9093
```

### 9.1. Two jobs serving two purposes

- `job="demo-app"` shows that **business metrics** continue to be collected when one Prometheus replica dies.
- `job="prometheus"` scrapes **both A and B** so the surviving instance detects the peer has `up=0`.

If each replica only scraped `localhost:9090`, when A dies A cannot alert on itself and B does not know A is dead. The configuration must include peer targets (or an independent external monitor).

### 9.2. Do not attach `replica=a` to all raw target labels

`external_labels.replica` distinguishes the **Prometheus source when sending data/alerts outbound**, rather than being a label attached to exporter metrics at scrape time. If you write `metric_relabel_configs` to stamp `replica` onto raw series and then mix replicas in global queries, you must understand the cost and HA dedup implications. The lab keeps external labels simple and separates local vs. outbound semantics.

### 9.3. Where does `alert_relabel_configs` belong?

It belongs **inside the `alerting` block** in the Prometheus configuration, at the same indentation level as `alertmanagers`. Putting it at top level fails validation in strict parsers. Run `promtool check config` to catch errors before starting.

## 10. `prometheus-b.yml` — replica B with identical logic, distinct identity

```yaml
# prometheus-b.yml
global:
  scrape_interval: 15s
  evaluation_interval: 15s
  external_labels:
    cluster: training-ha
    replica: b

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: demo-app
    metrics_path: /metrics
    static_configs:
      - targets:
          - demo-app:8080

  - job_name: prometheus
    metrics_path: /metrics
    static_configs:
      - targets:
          - prometheus-a:9090
          - prometheus-b:9090

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - api_version: v2
      static_configs:
        - targets:
            - alertmanager:9093
```

### 10.1. Contract diff between A and B

| Field | A | B | Reason |
|---|---|---|---|
| `scrape_interval` | 15s | 15s | Easy comparison |
| `evaluation_interval` | 15s | 15s | Same logic schedule |
| `cluster` external label | training-ha | training-ha | Same logical HA group |
| `replica` external label | a | b | Distinguish data emitter |
| `rule_files` | rules.yml | rules.yml | Identical alerting logic |
| `demo-app` target | demo-app:8080 | demo-app:8080 | Same business source |
| `prometheus` targets | A and B | A and B | Detect peer down |
| Local TSDB volume | Dedicated A | Dedicated B | No multi-writer |
| Host API port | 19090 | 29090 | Compare/query each source |

**Only identity and storage differ**; there is no “A is leader, B is passive standby”. Both actively scrape and evaluate rules simultaneously. Plain Prometheus Server performs no leader election.

### 10.2. Checking for drift in production

If A runs rule version N and B runs N+1, dedup/alerting can diverge. Manage both via GitOps/templates, pin release/config digests, and compare `/api/v1/status/config` and `/api/v1/rules` on each instance. **Metric relabeling drift** can cause A and B to store different labels even for a shared exporter.

## 11. `rules.yml` — heartbeat, peer-down, and recording rule

```yaml
# rules.yml
groups:
  - name: lab-ha
    interval: 15s
    rules:
      - alert: LabHeartbeat
        expr: lab_heartbeat{job="demo-app",service="checkout"} == 1
        for: 30s
        labels:
          severity: info
        annotations:
          summary: "Lab exporter is alive"
          description: "Synthetic alert to inspect HA dedup."

      - alert: PrometheusReplicaEndpointDown
        expr: up{job="prometheus"} == 0
        for: 30s
        labels:
          severity: warning
        annotations:
          summary: "Prometheus target {{ $labels.instance }} down"
          description: "Another Prometheus replica can no longer scrape this endpoint."

      - record: service:lab_http_requests:rate2m
        expr: |
          sum by (service, code) (
            rate(lab_http_requests_total{job="demo-app"}[2m])
          )
```

### 11.1. `LabHeartbeat` is not a production alert

This is an alert **intentionally firing continuously while the exporter is healthy** to verify that **both Prometheus servers emit the same logical alert**, and Alertmanager treats them as a single alert identity after dropping the replica label. Do not use this in production because it creates permanent notifications. In the lab, the webhook is a safe sink.

### 11.2. How does `PrometheusReplicaEndpointDown` detect failure?

When A stops, B continues scraping `prometheus-a:9090`. Failed scrapes produce `up{job="prometheus",instance="prometheus-a:9090"} = 0`. The rule enters **pending**, and after continuously satisfying `for:30s` transitions to **firing**. When A returns and scraping succeeds, the expression no longer matches target A; the alert becomes **resolved** on the next evaluation.

If A **disappears from service discovery** completely (no `up` series left), `up==0` cannot reliably detect it. Separate expected-target inventory and `absent`/external monitoring are needed for dynamic discovery.

### 11.3. Why doesn't peer-down testing replace external monitoring?

If **both A and B die together** due to losing the shared Docker host, no engine remains to evaluate this rule. A system outside the failure domain (blackbox probe, cloud monitor, external Alertmanager, uptime monitoring) must probe the A/B endpoints to detect that scenario.

### 11.4. Counter rate recording rule

`service:lab_http_requests:rate2m` sums by `service,code` from a single exporter to observe 200/500 rates. Do not aggregate raw Counters across **both Prometheus replicas** in an un-deduplicated global query; the same events would be counted twice. Local queries on A/B view only one copy of the data.

### 11.5. Rule file and alert labels

`severity` is a label added by the rule. `job,instance,service` from the vector expression are preserved according to PromQL matching semantics. `cluster,replica` are **outbound external labels**, of which `replica` is dropped by alert relabeling before Alertmanager. Inspect labels in both Prometheus `/api/v1/alerts` and Alertmanager `/api/v2/alerts` to see both layers.

## 12. `alertmanager.yml` — grouping alerts and sending to webhook

```yaml
# alertmanager.yml
global:
  resolve_timeout: 1m

route:
  receiver: lab-webhook
  group_by:
    - alertname
    - cluster
    - service
  group_wait: 5s
  group_interval: 30s
  repeat_interval: 2h

receivers:
  - name: lab-webhook
    webhook_configs:
      - url: http://webhook:8081/
        send_resolved: true
```

### 12.1. Why isn't grouping alone enough for dedup?

`group_by` determines notification groups; it **does not remove the `replica` label from alert identity**. Two alerts with different labels can belong to the same group while still being treated as two distinct alert instances. Therefore, `alert_relabel_configs` on the Prometheus side is required to align the logical identity before sending, and then Alertmanager grouping/repeat policies take effect.

### 12.2. How `group_wait` and `group_interval` affect expectations

- `group_wait:5s`: wait before sending the first notification for a group.
- `group_interval:30s`: interval to wait before sending updates for a group after the previous one.
- `repeat_interval:2h`: do not repeatedly resend an unchanged alert too quickly.
- `send_resolved:true`: the webhook can receive resolved notifications when an alert ends.

Therefore, “B switches to firing” **does not mean** the webhook receives an HTTP request at the exact evaluation timestamp. Track alert state and notification logs as three separate milestones.

### 12.3. The lab Alertmanager is still a SPOF

There is only **one** Alertmanager container. If it dies, both A and B keep evaluating rules, but the notification path breaks. Production requires an HA Alertmanager cluster or a managed service placed across appropriate failure domains. Later sections examine that architecture.

## 13. Adding the rule test file to Compose to run `promtool` inside the container

So you can later run `peer-down.test.yml` using the image's own binary, add **one read-only mount** to `prometheus-a`:

```yaml
# Add under volumes of prometheus-a in compose.yaml:
- ./peer-down.test.yml:/etc/prometheus/peer-down.test.yml:ro
```

This is **one additional line** under the existing `volumes` list, not a standalone Compose configuration. Learners must create `peer-down.test.yml` before running `docker compose up`. Alternatively, run `promtool` on the host if the matching version is installed; mounting the test file on replica B is unnecessary.

### 13.1. File bind-mount caveat on Docker Desktop

If the host file path does not exist yet, some Docker environments create a **directory** instead of binding a file as intended, causing container startup failure. Therefore, create all snippet files before running Compose and validate with `docker compose config`.

## 14. `peer-down.test.yml` — testing the alert timeline before running the lab

Create the test file:

```yaml
# peer-down.test.yml
rule_files:
  - /etc/prometheus/rules.yml

evaluation_interval: 15s

tests:
  - name: one-replica-lost-and-restored
    interval: 15s
    input_series:
      - series: 'up{job="prometheus",instance="prometheus-a:9090"}'
        values: '1 1 0 0 0 1 1'

    alert_rule_test:
      - eval_time: 45s
        alertname: PrometheusReplicaEndpointDown
        exp_alerts: []

      - eval_time: 1m
        alertname: PrometheusReplicaEndpointDown
        exp_alerts:
          - exp_labels:
              job: prometheus
              instance: prometheus-a:9090
              severity: warning
            exp_annotations:
              summary: "Prometheus target prometheus-a:9090 down"
              description: "Another Prometheus replica can no longer scrape this endpoint."

      - eval_time: 1m15s
        alertname: PrometheusReplicaEndpointDown
        exp_alerts: []
```

**Timeline:** at t=0,15s `up=1`; at t=30s it flips to 0 and becomes pending; at t=45s `for:30s` is not yet satisfied; at t=60s 30s has elapsed so it fires; at t=75s `up=1` returns so it stops firing. The evaluation interval is 15s, matching the rule.

### 14.1. Running the unit test inside the container

After finishing the lab files and starting container A:

```bash
docker compose exec prometheus-a /bin/promtool --version
docker compose exec prometheus-a /bin/promtool check config /etc/prometheus/prometheus.yml
docker compose exec prometheus-a /bin/promtool check rules /etc/prometheus/rules.yml
docker compose exec prometheus-a /bin/promtool test rules /etc/prometheus/peer-down.test.yml
```

If the target image places `promtool` at a different path, check the image documentation or run the corresponding host binary with adjusted paths. This unit test simulates `up` input; it **does not test the Docker network**, send notifications, or inject faults against containers.

### 14.2. What cases does this test not cover?

`up==0` does not detect a target that has **vanished from discovery** if no `up` series remains. In production, add expected-target inventory checks, `absent`/external monitors, and scenarios where both replicas stop together.

## 15. Starting the lab and checking readiness

From the `prometheus-ha-lab` directory after saving all eight files:

```bash
docker compose config
docker compose up -d
docker compose ps
```

### 15.1. Checking container logs

```bash
docker compose logs --tail=100 demo-app
docker compose logs --tail=100 prometheus-a
docker compose logs --tail=100 prometheus-b
docker compose logs --tail=100 alertmanager
docker compose logs --tail=100 webhook
```

Check for bind-mount errors, target config parsing issues, TSDB permissions, HTTP bind errors, and rule file loading. A successful `docker compose up -d` only confirms Docker started the containers, not that the applications inside are ready.

### 15.2. Endpoints from the Docker host

| Component | URL | Purpose |
|---|---|---|
| Demo app | `http://127.0.0.1:18080/metrics` | Raw metrics and Content-Type |
| Prometheus A | `http://127.0.0.1:19090` | Query/targets/rules for A |
| Prometheus B | `http://127.0.0.1:29090` | Query/targets/rules for B |
| Alertmanager | `http://127.0.0.1:19093` | Alert states/groups |
| Webhook | No host port exposed | `docker compose logs webhook` |

### 15.3. Readiness

```bash
curl -fsS http://127.0.0.1:19090/-/ready
curl -fsS http://127.0.0.1:29090/-/ready
curl -fsS http://127.0.0.1:18080/metrics
```

Prometheus `/-/ready` does not reflect full target/rule health. If the first few scrapes show `up=0` due to startup ordering, re-check after several scrape intervals rather than concluding the exporter is dead.

## 16. Generating traffic and verifying raw counters

### 16.1. Bash on Linux/macOS/WSL

```bash
for i in $(seq 1 50); do
  curl -s -o /dev/null http://127.0.0.1:18080/ok
done

for i in $(seq 1 5); do
  curl -s -o /dev/null http://127.0.0.1:18080/fail
done

curl -fsS http://127.0.0.1:18080/metrics
```

`/fail` returns HTTP 500 **by design**, so do not use `curl -f` to require success. If the app just started with no other traffic:

```text
lab_http_requests_total{service="checkout",code="200"} 50
lab_http_requests_total{service="checkout",code="500"} 5
lab_heartbeat{service="checkout"} 1
```

The cumulative event ratio is `5/(50+5) ≈ 9.09%`. This figure **does not have to equal** the `rate[2m]` ratio at every timestamp: the query window may contain only part of the burst and sample timestamps are staggered.

### 16.2. PowerShell on Windows

```powershell
1..50 | ForEach-Object {
    curl.exe -s -o NUL http://127.0.0.1:18080/ok
}
1..5 | ForEach-Object {
    # HTTP 500 is expected; only discard response body.
    curl.exe -s -o NUL http://127.0.0.1:18080/fail
}
curl.exe -s http://127.0.0.1:18080/metrics
```

In some PowerShell editions, `curl` is an alias for `Invoke-WebRequest`. Use `curl.exe` to invoke the real CLI; do not copy Bash `for i in $(seq...)` syntax into PowerShell 5.1.

### 16.3. Generating sustained traffic to observe rate

```bash
for i in $(seq 1 6); do
  curl -s -o /dev/null http://127.0.0.1:18080/ok
  curl -s -o /dev/null http://127.0.0.1:18080/fail
  sleep 15
done
```

Generating synthetic traffic over several scrape cycles gives `rate[2m]` rising data instead of flat Counters. If there are zero requests in the window, both numerator and denominator rates can be 0, so `0/0` returns `NaN` rather than defaulting to `0%`.

## 17. Baseline: verify A and B scrape the same target

On **both** Prometheus servers, run:

```promql
up{job="demo-app"}
```

Expected on each instance:

```text
{job="demo-app",instance="demo-app:8080"} 1
```

Then:

```promql
up{job="prometheus"}
```

When both A and B are healthy, each instance sees two Prometheus targets:

```text
{job="prometheus",instance="prometheus-a:9090"} 1
{job="prometheus",instance="prometheus-b:9090"} 1
```

### 17.1. Check target counts, not just sum of `up`

```promql
count by (job) (up)
```

With this config:

```text
{job="demo-app"} 1
{job="prometheus"} 2
```

If a target vanishes from discovery, `sum(up)` cannot distinguish “two targets, one failing” from “only one target left, passing”. Cross-check against expected inventory by `job,instance` and each Prometheus server's `/targets` page.

### 17.2. Check rule evaluation

```promql
ALERTS{alertname="LabHeartbeat",alertstate="firing"}
```

```promql
service:lab_http_requests:rate2m
```

`LabHeartbeat` fires after `for:30s`; the recording metric needs at least two Counter samples within `[2m]`. If queried too early, the recording output may be empty. **Do not interpret No Data as zero**.

### 17.3. Querying via the HTTP API

```bash
curl --silent --show-error --get \
  http://127.0.0.1:19090/api/v1/query \
  --data-urlencode 'query=up{job="demo-app"}'

curl --silent --show-error --get \
  http://127.0.0.1:29090/api/v1/query \
  --data-urlencode 'query=up{job="demo-app"}'
```

The JSON must have `status:"success"` and `data.result` containing `up=1`. A success response with `result:[]` means a valid query with no matching series, not `up=0`.

## 18. Baseline: compare Counter, rate, and sample freshness

Run these queries separately on A and B, recording **query time, labels, and values** in the report.

### 18.1. Raw Counters

```promql
lab_http_requests_total{job="demo-app",service="checkout"}
```

After sending 50 HTTP 200 requests and 5 HTTP 500 requests, both Prometheus instances will pick up those values in subsequent scrapes. Values may not match at the **same wall-clock query time** if scrape schedules are offset while the app just received traffic.

### 18.2. Rate per response code

```promql
sum by (service, code) (
  rate(lab_http_requests_total{job="demo-app"}[2m])
)
```

Compare with the recording rule:

```promql
service:lab_http_requests:rate2m
```

This is a requests/second rate; after a sufficiently long idle period, the rate returns to zero as long as the Counter still has enough samples. Do not swap `increase(counter)` for `rate(counter)` while keeping the same threshold — the two functions have different units.

### 18.3. 5xx error ratio per service

```promql
sum by (service) (
  rate(lab_http_requests_total{code="500"}[2m])
)
/
sum by (service) (
  rate(lab_http_requests_total[2m])
)
```

This is a **ratio of sums**, avoiding unweighted averages of per-Pod ratios in real projects. In this lab, only one app emits the Counter. The ratio can be `NaN` when there are no requests in the window even though the exporter is healthy. Do not use it as the sole criterion to prove failover.

### 18.4. Timestamp/freshness is the strongest evidence

```promql
time() - timestamp(lab_heartbeat{job="demo-app"})
```

The value is the age of the selected sample in seconds at query time, typically close to the scrape interval when the target is scraped regularly. Looking only at the Gauge `lab_heartbeat=1`, an instant selector can still return a stale sample within the lookback window; you must check **timestamp** to prove fresh samples are arriving.

### 18.5. Counting real samples in the window

```promql
count_over_time(lab_heartbeat{job="demo-app"}[2m])
```

With a 15s scrape interval, several samples are expected within 2 minutes, though **do not assert it must always be exactly 8 samples**: left-open range boundaries, scrape jitter, target startup, and missed scrapes can change the count. Compare A and B with timestamp context; do not use `query_range` step count as scrape sample count.

## 19. Baseline: verify Alertmanager dedup while both A and B are alive

Once the app is being scraped and `LabHeartbeat` passes `for`, query each Prometheus:

```promql
ALERTS{alertname="LabHeartbeat",alertstate="firing"}
```

Both **A and B should** evaluate one logical `LabHeartbeat` alert as firing. From the Docker host:

```bash
curl -fsS http://127.0.0.1:19093/api/v2/alerts
docker compose logs --tail=100 webhook
```

### 19.1. Check actual labels in Alertmanager

A `LabHeartbeat` alert sent by A and B must share identical logical labels after `alert_relabel_configs`:

```text
alertname = LabHeartbeat
cluster   = training-ha
job       = demo-app
instance  = demo-app:8080
service   = checkout
severity  = info
replica   = <absent from outbound alert>
```

In Alertmanager's API output, locate `alertname` and verify there are not two alerts differing only by `replica`. Extra metadata/annotations/receivers fields may appear. **Do not rely on exact JSON array ordering**.

### 19.2. Why won't logs necessarily have just one line?

The webhook may receive initial notifications, group updates, resolved notifications, or retries; `group_wait/group_interval/repeat_interval` affect timing. What needs to be proven is not “literally one log line since lab startup”, but that **one logical alert identity** does not produce two parallel notifications for the same state from both replicas firing.

### 19.3. Controlled negative test

In a separate lab run, if you remove `alert_relabel_configs` from **both** Prometheus configs and reload/restart properly, Alertmanager can show two alerts with `replica=a` and `replica=b`. This demonstrates why dedup requires an **identity contract**. **Never run such a test in production**, and restore the proper config immediately after testing.

## 20. Mark the baseline before fault injection

Record a timestamp `T0` and query results in the report:

```text
T0: <UTC/Unix timestamp>
Prometheus A: ready=YES; demo-app up=1; self up=1; peer up=1
Prometheus B: ready=YES; demo-app up=1; self up=1; peer up=1
Counter 200/500: <source value and each replica query value>
Freshness A: <seconds>
Freshness B: <seconds>
ALERTS LabHeartbeat: firing on A and B
Alertmanager: one logical LabHeartbeat identity
Webhook: notifications received per lab route
```

### 20.1. If baseline does not pass

**Do not stop A to test failover** if B is not yet scraping the app or able to send alerts to Alertmanager. If failover fails, you will not know whether A's outage caused it or the baseline configuration was already broken. Fix the baseline first.

### 20.2. Use timestamps instead of vague descriptions like “just now”

Record exact UTC timestamps for stop/restart, scrape failure start, alert pending/firing, and webhook receipt. When comparing `query_range` later, use identical start/end/step parameters. This separates expected `for`/grouping timing from actual latency.

## 21. Fault injection #1 — stop replica A, keep B running

**Mandatory precondition:** Section 20 baseline PASSED, and actions target lab containers only.

From the project directory:

```bash
docker compose stop prometheus-a
docker compose ps
```

This stops **process/container A** in a controlled way. It **does not shut down the Docker host** and does not damage A's volume. Do not confuse this scenario with power loss or disk failure. Record timestamp `T1` when the command returns.

### 21.1. Observe A's API no longer serves requests

```bash
curl --connect-timeout 2 --max-time 5 \
  http://127.0.0.1:19090/-/ready
```

Expect the connection to fail or not return HTTP ready. **Do not rely on a single exact error/status code as the sole criterion**: depending on the environment, a stopped container's Docker port may refuse connections, time out, or return a reverse-proxy error.

### 21.2. Verify B remains ready

```bash
curl -fsS http://127.0.0.1:29090/-/ready
```

On B:

```promql
up{job="prometheus",instance="prometheus-b:9090"}
```

Expect `1` because B still scrapes itself. If B is not ready, stop the test: redundancy protection has already been lost.

### 21.3. Do not restart the app at the same time

Keep `demo-app` and `alertmanager` running normally, because the test targets **losing collector A**. Simultaneously restarting the exporter causes a Counter reset and a scrape gap on both replicas, obscuring the real root cause.

## 22. B detects A is lost via `up=0`

On Prometheus B, after B fails one scrape of A:

```promql
up{job="prometheus",instance="prometheus-a:9090"}
```

Expect **0** while target A remains declared in `static_configs`. B still retains both Prometheus targets in inventory; one is healthy, one is failing.

### 22.1. Separate failed targets from absent targets

```promql
up{job="prometheus"} == 0
```

And:

```promql
absent(up{job="prometheus",instance="prometheus-a:9090"})
```

When A remains in the scrape pool but the request fails, the first expression returns A's series with value 0, whereas `absent(...)` returns empty because `up` still exists. If `absent` returns a value, that target identity **has no series at query time**; check SD/relabeling/config instead of immediately assuming process A crashed.

### 22.2. Pending and firing timeline

```text
T1: A container stops.
T2: B fails to scrape A → up(A)=0.
T2: PrometheusReplicaEndpointDown enters pending on B.
T3: Condition holds true for for:30s → firing on B.
T4: Alertmanager receives alert from B.
T5: Webhook receives notification per group_wait/group_interval.
```

Between T1 and T2 there can be scrape/evaluation scheduling delay. T2 to T3 depends on `for`; T4 to T5 depends on Alertmanager grouping/delivery. **Do not expect all events to occur inside a single 15s cycle**.

### 22.3. Query alert state on B

```promql
ALERTS{
  alertname="PrometheusReplicaEndpointDown",
  alertstate="pending"
}
```

```promql
ALERTS{
  alertname="PrometheusReplicaEndpointDown",
  alertstate="firing"
}
```

Query during each respective phase; pending and firing will not appear together for the same alert. You can inspect `/api/v1/alerts` on B to view full labels, `activeAt`, and state.

### 22.4. PASS criteria for the detection step

- B still self-scrapes (`up(B)=1`).
- B observes `up(A)=0`, not merely an empty vector.
- Alert transitions to pending and then firing while A remains down.
- Alert labels contain `instance="prometheus-a:9090"`, `severity="warning"`, and the proper outbound cluster label.
- Evidence comes from Prometheus itself, not just Docker status.

## 23. Prove business data continues to be collected by B

While A is still stopped, send **new** traffic to the demo app:

```bash
for i in $(seq 1 12); do
  curl -s -o /dev/null http://127.0.0.1:18080/ok
done
for i in $(seq 1 3); do
  curl -s -o /dev/null http://127.0.0.1:18080/fail
done
```

Record timestamp `T_traffic` when sending traffic. After B's next scrapes, query on **B**:

```promql
lab_http_requests_total{job="demo-app",service="checkout"}
```

Expect the 200 Counter to increase by 12 and the 500 Counter by 3 compared to the latest baseline **if the exporter did not restart and no other traffic was sent**.

### 23.1. Scrape health independent of A

```promql
up{job="demo-app",instance="demo-app:8080"}
```

Expect `1` on B. This signals the app endpoint is reachable; it does not prove the Counter is increasing if the application receives no requests.

### 23.2. Freshness on B

```promql
time() - timestamp(lab_heartbeat{job="demo-app"})
```

Expect the latest sample age to remain near the scrape cadence, rather than climbing steadily throughout A's downtime. A single query right around an interrupted scrape can vary; repeat the query and record timestamps.

### 23.3. Sample count in the window

```promql
count_over_time(lab_heartbeat{job="demo-app"}[5m])
```

B continues collecting fresh samples throughout A's downtime unless the app or network also fails. With `scrape_interval:15s` and a healthy target, a 5-minute window holds many observations; the exact count depends on boundary alignment/scrape jitter, so do not enforce a rigid threshold of 20 at all times.

### 23.4. Rate and recording rule on B

```promql
service:lab_http_requests:rate2m{service="checkout"}
```

```promql
sum by (service) (
  rate(lab_http_requests_total{code="500"}[2m])
)
/
sum by (service) (
  rate(lab_http_requests_total[2m])
)
```

These queries should return data once enough samples exist after new traffic arrives. When traffic stops and the denominator rate reaches 0, the ratio can become `NaN`; use heartbeat/freshness alongside `up` to confirm the pipeline is alive.

### 23.5. Core takeaway

**B collecting new samples does not mean A is getting new samples.** The two TSDBs are independent. While A is stopped, no process writes data into A's TSDB. The data B retains is **its own separate historical copy** and does not flow back into A automatically.

## 24. Reconciling Alertmanager and webhook while A is down

From the Docker host:

```bash
curl -fsS http://127.0.0.1:19093/api/v2/alerts
docker compose logs --tail=200 webhook
```

Look for the alert:

```text
alertname = PrometheusReplicaEndpointDown
instance  = prometheus-a:9090
job       = prometheus
severity  = warning
cluster   = training-ha
replica   = <dropped on alert delivery path>
```

### 24.1. Do not confuse the 3 states

| State | Where observed | What it proves |
|---|---|---|
| `firing` | Prometheus B `/api/v1/alerts` | Rule engine evaluated condition true for `for` |
| Alert present | Alertmanager `/api/v2/alerts` | Alertmanager accepted the logical alert |
| POST logged | `docker compose logs webhook` | Notification reached webhook and HTTP handler processed it |

Do not automatically assume webhook delivery from Prometheus `ALERTS`. If Alertmanager has not delivered it yet, inspect `group_wait`, `group_interval`, retries, destination URL, logs, and group state; do not increase `for` just to “fix” webhook connectivity.

### 24.2. `LabHeartbeat` must keep firing

B is still scraping the app, so B's `LabHeartbeat` keeps firing and Alertmanager keeps the same logical alert identity. When A stops, no new duplicate `LabHeartbeat` alert should appear simply because A stopped sending; since `replica` was dropped, both replicas sent the same identity.

### 24.3. Avoid counting notifications by number of sending processes

Do not expect “two Prometheus servers send two notifications” or “each alert produces literally one HTTP request end-to-end”. Alertmanager grouping/retries/resolved/repeat schedules can produce multiple POSTs over time; compare **logical labels, group status, and notification timestamps**, rather than dividing raw POST count by replica count.

## 25. Restarting A and verifying recovery state

After recording the alert and business data on B:

```bash
docker compose start prometheus-a
docker compose ps
curl -fsS http://127.0.0.1:19090/-/ready
```

Record timestamp `T_recover`. Wait for A to become ready and resume scraping the app and B on schedule.

### 25.1. B sees A again

On **B**:

```promql
up{job="prometheus",instance="prometheus-a:9090"}
```

Expect a transition from `0` back to `1`. After an evaluation cycle, `PrometheusReplicaEndpointDown` stops firing; Alertmanager marks it resolved and the webhook can log a `resolved` status per configuration.

### 25.2. A sees targets again

On **A**:

```promql
up{job="demo-app"}
```

```promql
up{job="prometheus"}
```

Expect both the app and A/B to be healthy, matching the baseline.

### 25.3. False-positive alerts at startup

Immediately after A starts, scrape targets may not yet be ready or have enough samples; alerts may briefly enter pending. Document grace periods/`for` durations and observe across multiple cycles instead of disabling alerts globally over an expected startup event.

### 25.4. No automatic backfill into A's TSDB

While A was stopped, B stored new samples in **B's volume**. When A restarts:

- A reopens its own TSDB, replays **A's** WAL, and does not read B's volume.
- A scrapes the app and receives the **current Counter value**, which may be higher than the last value before stopping.
- A **does not synthesize** sample timestamps for the period A was not scraping.
- A long PromQL `increase` can estimate growth between old and new samples, but **cannot reconstruct per-request timelines** or the samples missed during the gap.

This is the central grading point of the lesson: **HA keeps one collector recording data; it does not replicate local history between two servers.**

## 26. Comparing sample counts between A and B after recovery

Once A is running again, run the same query at the same evaluation timestamp against both TSDBs:

```promql
count_over_time(lab_heartbeat{job="demo-app"}[10m])
```

If A was stopped long enough inside the measurement window, A normally has **fewer samples than B** due to missed scrapes. However, do not hardcode an exact difference without accounting for scrape jitter, startup delays, and range boundaries.

### 26.1. Choosing a window covering the outage

Set `start = T1 − a baseline margin`, `end = T_recover + a recovery margin`. Query B and A at an evaluation timestamp E while the data is still within retention:

```bash
curl --silent --show-error --get \
  http://127.0.0.1:19090/api/v1/query \
  --data-urlencode 'query=count_over_time(lab_heartbeat{job="demo-app"}[10m])' \
  --data-urlencode 'time=1765000000'

curl --silent --show-error --get \
  http://127.0.0.1:29090/api/v1/query \
  --data-urlencode 'query=count_over_time(lab_heartbeat{job="demo-app"}[10m])' \
  --data-urlencode 'time=1765000000'
```

**`1765000000` is an example timestamp only.** Replace it with an E inside your **actual measured** outage window; using a timestamp outside the lab data range causes both to return empty.

### 26.2. `query_range` is not a list of raw scrapes

```bash
curl --silent --show-error --get \
  http://127.0.0.1:19090/api/v1/query_range \
  --data-urlencode 'query=lab_heartbeat{job="demo-app"}' \
  --data-urlencode 'start=1764999400' \
  --data-urlencode 'end=1765000600' \
  --data-urlencode 'step=15s'
```

`query_range` performs **instant-vector evaluation at step timestamps**, which can pick up **old samples within the lookback window** and draw a continuous line even when no new scrapes occurred. Do not mistake `query_range` point counts for raw sample counts. To prove real missed scrapes, use `count_over_time`, `timestamp()`/raw samples, and logs.

### 26.3. Comparing queries at identical timestamps

When comparing A and B, do not run “A query now, B query a moment later” while new traffic is arriving. Pass the same `time=E`, match canonical labels, and compare values within tolerance. For Counters and rates, do not demand exact equality when scrape schedules differ.

### 26.4. What if A was down longer than the retention window?

When the outage falls outside the lab's `--storage.tsdb.retention.time=24h`, local TSDB data may have expired. Measure within retention and save evidence promptly; do not conclude “both TSDBs are synced” from queries that only examine post-recovery data.

## 27. Fault injection #2 — stop B to verify symmetry

After both A and B stabilize again, run the reverse test:

```bash
docker compose stop prometheus-b
curl -fsS http://127.0.0.1:19090/-/ready
```

On A, query:

```promql
up{job="prometheus",instance="prometheus-b:9090"}
```

Expect `0`; after `for:30s`, A fires `PrometheusReplicaEndpointDown` with `instance="prometheus-b:9090"`, and Alertmanager/webhook receive the notification per policy.

### 27.1. Symmetry is more than two identical commands

- A keeps scraping `demo-app` while B is down.
- A keeps evaluating `LabHeartbeat` and the recording rule.
- Alertmanager receives the B-down alert.
- B's local TSDB receives no new samples while stopped.
- After recovering B, A sees `up(B)=1`.
- No double notifications occur because A/B labels share the same dedup contract.

### 27.2. Recover B immediately after the test

```bash
docker compose start prometheus-b
docker compose ps
```

Do not finish the lab leaving one replica stopped; record the recovery timestamp and `up(B)` status. If the test fails, inspect logs, scrape targets, firewall/container DNS, and the Alertmanager connection before injecting further faults.

## 28. What happens if both replicas die?

In a single-host lab, stopping both A and B or shutting down the Docker host causes:

| Component | Behavior |
|---|---|
| Prometheus A/B | No scraping, no queries, no rule evaluation |
| Demo app | May stay running if only Prometheus stopped; dies if host dies |
| Local TSDB A/B | No new samples |
| Alertmanager on **same Docker host** | May keep running if only A/B stopped, dies if host dies |
| `PrometheusReplicaEndpointDown` | **No surviving Prometheus left to evaluate** |
| Grafana pointing directly to A/B | Cannot fetch new data |
| External uptime monitor outside host | Can detect both endpoints down |

**You cannot rely on a completely dead monitoring system to report that it is dead.** That is why production needs **monitoring outside the failure domain**, such as an uptime monitor in another cluster/region, cloud probe, or independent observability system.

### 28.1. Keep the “both down” test separate from the HA pass test

Stopping both replicas is a **negative control** proving the limits of in-band monitoring. Do not fail the two-replica HA test simply because internal alerts do not fire when both instances are dead — that is an architectural limitation addressed by external monitoring.

### 28.2. Do not shut down real hosts without authorization

On real infrastructure, only simulate host loss via hypervisor/cluster management with change approval and backups, or use firewall isolation on lab VMs. Never reboot production nodes for a test.

## 29. A Grafana datasource does not automatically fail over just because two Prometheus instances exist

Suppose Grafana datasource `PROM-A` points to `http://prometheus-a:9090`. When A dies:

- Grafana keeps querying **A's endpoint**.
- B is healthy, yet Grafana **does not automatically switch** to B unless a failover path is designed.
- Panels may report `No data`/connection errors even though B continues collecting samples.

### 29.1. Separate two-datasource model

You can configure two datasources `PROM-A` and `PROM-B` (in the lab, host-mapped URLs `127.0.0.1:19090` and `:29090` if Grafana runs on the host). Compare panels with the same query to verify B stays healthy when A dies.

**Note:** if Grafana runs in its own container, `127.0.0.1` refers to Grafana's container loopback; you must use Docker service names or the appropriate network. Do not copy host localhost addresses into a containerized datasource config.

### 29.2. “Manual datasource switching” is not an HA query endpoint

Switching from A to B lets an operator inspect live data, but does not give dashboards self-healing recovery. A centralized query tier or an HTTP router/health-check designed to pick a healthy endpoint is needed.

### 29.3. A load balancer solves only part of the problem

A load balancer pointing to A/B, health-checking `/-/ready`, and routing queries to a healthy replica can **maintain recent query availability**. However:

- A and B scrape schedules differ → numeric results may not match identically.
- Historical queries returned by A vs. B may differ around outages.
- If a user request spans inconsistent backends, duplicate samples or unexpected label shifts may appear.
- A load balancer does not merge two TSDBs into one unified or deduplicated history.

For accurate global multi-replica queries, consider **Thanos Query, Mimir/Cortex, or a backend designed for HA dedup**.

### 29.4. Dashboards should expose data freshness

Having one panel for exporter `up` on a surviving query backend is not enough; add panels for **sample age**, receiver lag, query errors, and datasource availability so an outage is not hidden when a datasource is redirected.

## 30. Scaling out to two real hosts/VMs

This is what truly satisfies **“losing one machine”**. Place components as follows:

```text
VM / Host A — Failure domain A:
  Prometheus A
  local TSDB volume A

VM / Host B — Failure domain B:
  Prometheus B
  local TSDB volume B

VM / Host C or managed service — Failure domain C:
  Demo app or separate metrics endpoint
  Alertmanager / notification path
  External health monitor
  (optionally remote storage/query layer)
```

### 30.1. Real-world topology diagram

```mermaid
flowchart LR
    APP["App/exporters\nVM C or external"] -->|"scrape"| A["VM A\nPrometheus A\nPV A"]
    APP -->|"scrape"| B["VM B\nPrometheus B\nPV B"]
    A <-->|"Peer scrape over network"| B
    A -->|"Alert v2"| AM["Alertmanager\nVM C / managed"]
    B -->|"Alert v2"| AM
    AM --> WEB["Receiver/on-call"]
    EXT["External monitor\noutside A/B"] --> A
    EXT --> B
    Q["Global query / Grafana"] -.-> A
    Q -.-> B
```

### 30.2. Use real DNS/IPs, not single-host Docker service names across hosts

In single-host Compose, `prometheus-a`/`prometheus-b` are Docker network DNS names. Across independent hosts, use stable addresses such as:

```yaml
scrape_configs:
  - job_name: demo-app
    static_configs:
      - targets:
          - demo-app.lab.internal:8080

  - job_name: prometheus
    static_configs:
      - targets:
          - prom-a.lab.internal:9090
          - prom-b.lab.internal:9090
```

The Alertmanager target must also switch to a cross-host reachable address:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - api_version: v2
      static_configs:
        - targets:
            - alertmanager.lab.internal:9093
```

The `.lab.internal` addresses are **placeholders to illustrate architecture**; use managed DNS/routing/TLS in a real two-host lab. Do not expose HTTP management endpoints to the Internet.

### 30.3. Verify failure-domain independence

Two VMs are not necessarily independent if they share a hypervisor host or storage controller; two Pods are not independent if scheduled onto the same node. Verify:

- Each replica runs on a separate compute node/host.
- Local volumes do not share a single point of failure (or have an appropriate storage SLA).
- Network paths to the exporter/Alertmanager do not depend on host A.
- The Alertmanager/notification path is not in the failure domain of the machine being shut down.
- An external monitor outside A/B detects when both go down.
- DNS/TLS/credentials remain valid from B when A dies.
- VM A can be rolled back without affecting B.

### 30.4. Approved host-loss test scenario

1. Capture A/B baseline while both machines are healthy.
2. Verify Alertmanager/externals reside on host C.
3. Stop VM A via the lab hypervisor or isolate VM A's network per the change plan.
4. From host C, query B and Alertmanager.
5. Verify B sees A unavailable and keeps scraping the app on C.
6. Verify the external monitor also detects A down.
7. Restore VM A and check the local TSDB gap and Alertmanager resolution.
8. Repeat the reverse on VM B if the lab permits.

**If Host A hosts the demo app or Alertmanager too**, the test triggers multiple failure points simultaneously; isolate them from the failure domain under test.

## 31. Alertmanager HA in production architecture

The Compose version uses only **one** Alertmanager. In production, deploy an Alertmanager HA cluster across independent failure domains (or a managed service with an appropriate SLA) so one AM node loss does not sever notifications.

### 31.1. Prometheus sends to all Alertmanager peers

Each Prometheus server should use discovery/static configs pointing to **all** Alertmanager nodes per Alertmanager HA recommendations, rather than one standalone AM host without failover. Exact configuration depends on AM node count, TLS/auth, and network topology.

### 31.2. Alertmanager HA does not replace rule evaluation HA

AM can deduplicate and route notifications, but it **does not scrape metrics or evaluate PromQL recording/alerting rules**. If both A and B die, AM will not synthesize `PrometheusReplicaEndpointDown`; an external monitor is required.

### 31.3. Grouping, silences, and gossip

Alertmanager HA uses mesh/gossip to share notification state and silences according to its release mechanics. Do not assume every network partition or receiver retry guarantees exactly-once delivery. Test actual notification dedup and failure modes in a suitable lab rather than judging solely by the number of AM processes.

## 32. Remote write and global query: when are they needed?

To maintain more durable history than each replica's local TSDB, each Prometheus can add **`remote_write`** pointing to the same long-term backend designed for HA ingestion/dedup:

```text
Exporter → Prometheus A (external_labels: cluster=training-ha, replica=a)
         → Remote backend HA ingestion
Exporter → Prometheus B (external_labels: cluster=training-ha, replica=b)
         → Remote backend HA ingestion
                              ↓
                      Global query → Grafana
```

### 32.1. Do not sum two copies

If the backend stores both A and B series and you query:

```promql
sum without (replica) (
  rate(lab_http_requests_total[5m])
)
```

that **adds the two replicas**, rather than deduplicating them. For the same logical requests, the summed rate nearly doubles. You must configure **dedup logic** in the receiver/query layer using HA group/replica labels and ensure stable source labels.

### 32.2. Dedup does not share one universal setting across backends

- Thanos has its own query-layer dedup and sidecar/store integration.
- Mimir/Cortex has its own HA tracker/ingester semantics, labels, and tenant policies.
- A generic remote-write receiver may **not deduplicate at all**.
- A Grafana datasource typically just forwards queries to an endpoint; it does not automatically merge two logical series into one.

Read your backend's documentation; do not assume setting `replica` makes every system deduplicate automatically.

### 32.3. HA traffic and resource cost

Two replicas scrape the same exporters, so sample operations, remote-write network traffic, and TSDB disk usage can nearly double compared to a single collector, even if backend dedup reduces logical query results. As load grows, monitor `scrape_duration_seconds`, sample appended rate, cardinality, WAL/remote queue memory, and disk budget.

### 32.4. Losing A leaves no global gap if B keeps shipping

When A dies, B continues remote-writing samples to the backend. If the backend ingests/deduplicates properly, global queries still see continuous data during A's downtime. However, A's local TSDB still has a gap, and the backend can still lag if remote-write queues or network paths fail. **Collection HA and storage HA are two separate contracts to measure independently**.

## 33. Analyzing Counter resets and divergence between two TSDBs

Suppose an exporter emits a source Counter on schedule:

```text
Time           Exporter Counter      A scrape     B scrape
10:00:00              100               100          100
10:00:15              110               110          110
10:00:30              120               120          120
10:00:45              130               130          130
10:01:00              140            A stopped       140
10:01:15              150            A stopped       150
10:01:30              160            A stopped       160
10:01:45              170            A stopped       170
10:02:00              180               180          180
```

This is an idealized table for reasoning; in reality, A and B scrapes are not synchronized to the exact second.

### 33.1. What does A observe after recovery?

A has samples before 10:01 and after 10:02; it **lacks samples 140, 150, 160, 170 at timestamps inside the outage**. Its first new sample after restart may be 180. Running `rate(counter[5m])` on A uses existing samples and extrapolation; it can estimate an average rate across the gap, but it **cannot recover missing series timestamps**.

### 33.2. What does B observe?

B has continuous samples throughout the outage. Thus B holds better evidence of when traffic rose or fell and evaluates alerts more accurately while A was stopped. That is the value of two independent scrapers.

### 33.3. Source Counter reset vs. collector gap

If the exporter restarts at 10:01, B observes the Counter drop and `rate` handles the reset on B. Because A is stopped, it may miss the drop; if the new Counter surpasses the previous value before A returns, the reset may be **masked**. Do not claim `resets(...)=0` on A proves the exporter never restarted.

### 33.4. Never compare by summing two TSDBs

```promql
sum without (replica) (lab_http_requests_total)
```

On an un-deduplicated backend, this expression sums two observations of **the same logical Counter**, double-counting it. In HA, compare old/new by querying A and B separately or using a deduplicating query layer; never sum raw counters from two collectors.

## 34. Verifying complete expected-target inventory

In the lab, both A and B use `static_configs` listing both Prometheus endpoints, so when A stops, B continues recording:

```promql
up{job="prometheus",instance="prometheus-a:9090"}
```

with value 0. However, in Kubernetes or dynamic service discovery, the `prometheus-a` target can **vanish completely from discovery results** after Pod deletion. In that case:

```promql
up{job="prometheus"} == 0
```

may have no series for A; the engine **cannot fire an alert from a series that no longer exists**.

### 34.1. Check expected count

With two static endpoints:

```promql
count(up{job="prometheus"})
```

Expect two series while targets remain discovered. If the count drops to one, investigate SD/target relabeling instead of reading `sum(up)==1` and assuming “one dead, one alive”.

### 34.2. `absent` requires a stable selector identity

```promql
absent(up{job="prometheus",instance="prometheus-a:9090"})
```

This makes sense for a **fixed expected address** for A. With ephemeral Pod names and frequent auto-scaling, `absent` alerts can produce false positives. Production should use a dedicated expected-inventory/heartbeat keyed by logical replica slot or external monitoring.

### 34.3. Discovery lost for both

If a relabel/drop bug strips both A and B from the target list, both Prometheus servers can stay running while **failing to monitor each other**. Test SD configs and target counts after deploy; do not treat `prometheus_config_last_reload_successful=1` as proof that SD returns all expected replicas.

## 35. Label and cardinality audit for HA architecture

| Label | Scope | Keep? | Notes |
|---|---|---|---|
| `cluster` | Same HA group | Yes in external labels | Must stay stable for backend/AM identification |
| `replica` | Prometheus A/B | Yes outbound; drop on alert path | Do not drop before checking backend dedup |
| `job` | Scrape config | Yes on local series | Separates demo-app/prometheus |
| `instance` | Target address | Yes | Needed to identify peer A/B |
| `service` | Checkout app | Yes | Business-level aggregation |
| `code` | Response code 200/500 | Yes | Error-classification counter |
| `pod` | Workload instance in Kubernetes | Query-dependent | Do not overload Pod identity as HA replica label |
| `tenant` | Query/storage isolation | Yes if multi-tenant | Preserve across remote-query joins |

### 35.1. Cardinality when replicating scrapes

Two Prometheus Servers read the same target → each local TSDB holds roughly **the same raw series count** (local A does not double by itself). If both remote-write into a backend **without dedup**, the backend may store **two copies of each logical series** differing by `replica`.

### 35.2. Churn when restarting A

Restarting Prometheus A **does not create new metric labelsets** if scrape configs and target labels remain unchanged. If Pod names or `instance` labels change due to scheduling, new local series identities appear and old series go stale. Compare `job,instance,cluster,namespace` before/after to distinguish process restarts from relabel drift.

### 35.3. Monitor Head series

```promql
prometheus_tsdb_head_series
```

Check separately on A and B. A sudden cardinality spike on B alone while A is stopped may indicate B is scraping extra targets or a job collision, **not normal HA behavior**. Compare under matching traffic, time, and target sets.

## 36. Demo app health alerts vs. Prometheus peer alerts

`LabHeartbeat` only exists and fires while the app emits `lab_heartbeat=1`. If the app dies and the series goes stale, the expression:

```promql
lab_heartbeat{job="demo-app"} == 1
```

can **return empty** and resolve the alert, rather than reporting the app is down. Do not use a heartbeat-alive alert as a service-down monitor.

### 36.1. App scrape failure rule (extension)

Add to the rule group if you want to test another failure source:

```yaml
- alert: DemoAppScrapeDown
  expr: up{job="demo-app"} == 0
  for: 30s
  labels:
    severity: warning
  annotations:
    summary: "Demo app target {{ $labels.instance }} is unreachable"
```

This is **one rule entry** under `groups[].rules` in `rules.yml`, not a standalone YAML file. When the app stops serving `/metrics` while staying a static target, A and B can both fire the alert; after dropping the `replica` label on the alert path, Alertmanager treats them as the same logical alert.

### 36.2. Losing the app vs. losing Prometheus

- App dies: both A and B record `up{job="demo-app"}=0`; exporter stops emitting metrics.
- A dies: B records `up{job="demo-app"}=1` and `up{job="prometheus",instance="prometheus-a:9090"}=0`.
- Both A and B die: no engine remains to evaluate app-down or peer-down rules.
- Alertmanager dies: Prometheus servers can fire alerts, but the delivery path fails.

These failures require **different runbooks** and protection via separate failure domains.

## 37. Performance and load capacity when adding replicas

HA is not free. Two scrapers send concurrent HTTP GET requests to exporters, increasing query load on `/metrics`; two TSDBs concurrently write WAL, chunks/index, and evaluate recording rules.

### 37.1. Compare baselines before/after adding B

```promql
scrape_duration_seconds{job="demo-app"}
```

```promql
scrape_samples_scraped{job="demo-app"}
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

```promql
prometheus_tsdb_head_series
```

Inspect these metrics separately on A and B. Internal metric names or labels may differ between releases, so verify `HELP/TYPE` on live endpoints rather than assuming every metric exists on every binary.

### 37.2. Limits to test

- `scrape_interval` must exceed the `scrape_timeout` budget.
- Exporter CPU/bandwidth can handle two concurrent scrapes.
- Sample payload size and cardinality stay within limits.
- Disk IOPS/retention handle two writers on independent volumes.
- Rule evaluation duration stays within the group schedule.
- Remote-write queues have enough capacity without blindly increasing shards when the backend rejects writes.
- Recording output does not inflate cardinality by retaining unnecessary labels.

### 37.3. Signs that adding B backfired

If the exporter becomes overloaded, both A and B can report `up=0` at once; HA turned the source into a bottleneck. Scale exporter capacity, reduce metric count, or tune scrape intervals within SLO limits, rather than merely throwing resources at Prometheus.

## 38. Securing lab endpoints and data

The Compose example binds APIs to `127.0.0.1` to avoid exposing HTTP endpoints externally. With two real VMs:

1. Use HTTPS/TLS or reverse-proxy authentication matching policy.
2. Restrict source IPs for exporters, the Prometheus query API, and Alertmanager.
3. Do not enable `--web.enable-admin-api` unnecessarily; admin APIs can alter TSDB data.
4. Store remote-write/Alertmanager tokens in a secret store; never place them in Git or URL query strings.
5. Block unnecessary egress from the lab webhook.
6. Keep cluster/replica identifiers free of secrets.
7. Do not write full Alertmanager payloads into public logs.
8. Enforce RBAC on Grafana, query federation, and external monitors.

### 38.1. Lab ports are not production recommendations

`19090/29090/19093` are arbitrary host ports chosen to avoid service conflicts. Production should not reuse these ports; manage namespaces, network policies, and service discovery appropriately.

### 38.2. Managing fault injection

Every stop/start must have an owner, timestamp, exact scope, and recovery path. Do not run `docker compose down -v` without backups: the `-v` flag **deletes named volumes** and destroys local data needed as outage evidence.

## 39. Failure matrix and expected evidence

| Incident | A/B scrape app | Peer-down alert | App-down alert | Who still sends notifications? |
|---|---|---|---|---|
| Normal | Both A and B | No | No | Both senders; AM deduplicates logical alerts |
| A stopped | B only | B sees A down | No | B via AM |
| B stopped | A only | A sees B down | No | A via AM |
| App stopped | Neither scrapes app successfully | No | Both A/B if rule present | A/B via AM |
| Alertmanager stopped | A/B still scrape | Rules still evaluate | Rules still evaluate | **No delivery via AM** |
| Both A and B stopped | No | **No engine to evaluate** | No engine to evaluate | External monitor must act |
| Docker host lost | All containers stop | No | No | No, if AM shares same host |
| A VM lost, B/AM elsewhere | B continues | B can fire | No | B to external AM |
| B loses path to app, A healthy | Only A scrapes successfully | Not if B still reachable | B may see app-down alone | A/B alerts may differ; investigate network partition |

**Distinguishing host failure from network partition:** B failing to scrape A may be caused by firewall/DNS/TLS issues rather than A's process crashing. An `up=0` alert measures **scrapeability from the observer's vantage point**, not guaranteed physical root cause.

## 40. Runbook A — B does not detect when A stops

**Symptom:** `docker compose stop prometheus-a` ran, yet B does not show `PrometheusReplicaEndpointDown` firing.

### 40.1. Diagnostic tree

```text
Is Prometheus B /-/ready still OK?
  ├── No → B is unhealthy; check startup/TSDB/config/network
  └── Yes
      ├── Is up{job="prometheus",instance="prometheus-a:9090"} = 0?
      │   ├── Yes → check rule loading, pending state, for duration, eval interval
      │   └── No
      │       ├── up=1 → did A truly stop? Proxy/alternate endpoint?
      │       └── empty → target lost from discovery, wrong selector/job
      └── Rule firing but no notification → Runbook C
```

### 40.2. First queries

```promql
up{job="prometheus"}
```

```promql
count by (job) (up)
```

If only B appears in `up`, inspect `prometheus-b.yml`: does B list target A, does Docker network DNS resolve it, or is a `relabel_configs` regex dropping A?

### 40.3. Rule status

```bash
curl -fsS http://127.0.0.1:29090/api/v1/rules
curl -fsS http://127.0.0.1:29090/api/v1/alerts
docker compose logs --tail=100 prometheus-b
```

Verify group `lab-ha` is loaded, the rule expression is valid, and check `lastError/health`, `for`, and pending/firing state. If A was stopped only briefly, `for:30s` has not elapsed yet; that is expected behavior.

### 40.4. Network partition consideration

`up(A)=0` from B means B cannot scrape A. A may still be running while the B→A network path is severed. Check from an independent external monitor to distinguish **process failure** from **network isolation** before rebooting a real host.

### 40.5. Closure criteria

B is Ready, B scrapes the app and itself, B retains the expected A target, A down appears as `up=0`, the alert satisfies `for`, and Alertmanager holds the event with the right `instance` label.

## 41. Runbook B — B is alive but business samples are missing

**Symptom:** B is `Ready`, `up{job="prometheus",instance="prometheus-b:9090"}=1`, yet `lab_http_requests_total` stops updating.

### 41.1. Check three independent signals

```promql
up{job="demo-app"}
```

```promql
time() - timestamp(lab_heartbeat{job="demo-app"})
```

```promql
count_over_time(lab_heartbeat{job="demo-app"}[5m])
```

- `up=0`: B's scrape request failed; check DNS/app/protocol/timeout.
- `up=1` but heartbeat absent: HTTP 200 exporter response may omit the family or metric relabeling dropped it.
- Heartbeat fresh but Counter flat: there may simply be **no business traffic**; send synthetic requests and inspect raw `/metrics`.
- Counter rises on exporter but B misses it: inspect scrape timestamps, label schema, job name, sample limits, and metric relabeling.
- `rate` empty while raw Counter fresh: window may contain only one sample, or metric name/labelset changed.

### 41.2. Compare HTTP source and TSDB

```bash
curl -fsS http://127.0.0.1:18080/metrics
curl --silent --show-error --get \
  http://127.0.0.1:29090/api/v1/query \
  --data-urlencode 'query=lab_http_requests_total{job="demo-app"}'
```

If the source is valid yet B returns empty, check `/targets` and Prometheus logs; do not debug Grafana before fixing the local API query.

### 41.3. Never treat a constant heartbeat as proof of application traffic

`lab_heartbeat=1` proves the exporter returns samples and heartbeat; it does not prove checkout requests are handled properly. Also test `/ok`, `/fail`, and Counter increments against synthetic requests.

### 41.4. Closure criteria

B retains fresh samples, `service,code` labels are intact, HTTP source and TSDB align within scrape cadence, the rate recording rule outputs valid values given sufficient samples, and B's alert path works.

## 42. Runbook C — Prometheus firing but Alertmanager/webhook receives nothing

**Symptom:** `ALERTS{alertstate="firing"}` on B shows the alert, yet no notification appears in webhook logs.

### 42.1. Check Alertmanager discovery

```bash
curl -fsS http://127.0.0.1:29090/api/v1/alertmanagers
curl -fsS http://127.0.0.1:19093/-/ready
curl -fsS http://127.0.0.1:19093/api/v2/alerts
docker compose logs --tail=100 alertmanager
docker compose logs --tail=100 webhook
```

- Alert firing only on Prometheus: check `alertmanagers` target, API v2, DNS, HTTP/TLS/auth.
- Alert present in Alertmanager: inspect route/grouping, group wait, and receiver/webhook URL.
- Webhook HTTP errors: inspect `webhook` container, port 8081, and JSON handler.
- Webhook receives it but downstream misses it: for email/PagerDuty integrations, inspect those providers separately.

### 42.2. Why might the webhook not appear immediately?

With `group_wait:5s` and `group_interval:30s`, notifications arrive **after** the alert starts firing. Retries can also produce multiple POSTs. If an alert resolves before `group_wait` elapses and never emits a firing notification, that is standard Alertmanager grouping behavior, not proof of broken connectivity.

### 42.3. Inspect labels before/after alert relabeling

In B's local `ALERTS`, the `replica` external label may not appear. In Alertmanager, `cluster=training-ha` is added outbound, while `replica` must be absent if relabeling worked. If `replica` remains, verify the placement of `alert_relabel_configs` and the effective config on the running binary.

### 42.4. Closure criteria

`firing` on B → matching logical alert in Alertmanager → webhook POST handled with HTTP 200; resolved notification per `send_resolved` if the test runs long enough; no secrets leaked in logs.

## 43. Runbook D — duplicate `LabHeartbeat` notifications appear

**Symptom:** while both A and B are healthy, the webhook receives duplicate similar notifications and the Alertmanager API shows two alerts differing only by `replica`.

### 43.1. Check alert identity

```text
Alert A: {alertname=LabHeartbeat,cluster=training-ha,replica=a,...}
Alert B: {alertname=LabHeartbeat,cluster=training-ha,replica=b,...}
```

If you observe two labelsets like that, `alert_relabel_configs` was not loaded or was misplaced. Fix:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
```

This is a **snippet omitting `alertmanagers`**, not a complete valid config; keep the `alertmanagers` section from Sections 9/10.

### 43.2. Avoid fixing the wrong layer

- Do not delete `external_labels.replica` from **remote write** just to stop Alertmanager duplicates.
- Do not use `sum without(replica)` in PromQL, because it does not affect Alertmanager alert identity.
- Do not disable the rule on B: you lose alerting coverage when A dies.
- Do not coalesce by dropping `instance/service/cluster` if doing so collides identities of two **business-distinct** alerts.

### 43.3. When labels match yet logs still show multiple entries

One logical alert can trigger multiple notifications due to **`repeat_interval`**, status transitions, group updates, or network retries. Check timestamps, `groupKey`, alert labels, `status`, and Alertmanager logs to tell real duplicate paging apart from normal notification lifecycle events.

### 43.4. Closure criteria

Alertmanager holds one logical `LabHeartbeat` identity, B continues sending when A is down, no double paging occurs for the same state, and the `replica` label remains preserved in remote storage if used.

## 44. Runbook E — A restarts but historical data does not match B

**Symptom:** A is Ready, yet `count_over_time` on A is lower than B for a window covering the outage; dashboards make it look like “A lost data”.

### 44.1. This may be the expected result

A stopped and performed no scrapes during that window. A does not read B's TSDB on restart. The source Counter may jump to the current value without generating intermediate raw samples for each scrape B performed earlier.

### 44.2. Separate source resets from collector downtime

- Compare `lab_process_start_time_seconds` before/after; if the app restarted, a Counter reset is a separate event.
- Check historical `up{job="demo-app"}` on A and B if available.
- Query `count_over_time(lab_heartbeat[window])` at the same evaluation timestamp E.
- Check `time()-timestamp(lab_heartbeat)` right now, not just the heartbeat value.
- If A's TSDB **writes zero samples even after restarting**, check mounts, permissions, and config.
- If A's data directory changed or mounted a fresh volume, verify the named volume mapping.
- If querying a historical range beyond retention, do not draw conclusions from past missing data.

### 44.3. When continuous query history is required

Use an external query layer or HA-capable remote storage to serve B's data across A's gap, rather than forcing A to backfill timestamps it never scraped. If **zero data loss when both A and B stop** is required, design source buffering or alternative monitoring, as two collectors alone cannot solve that.

### 44.4. Closure criteria

Both A and B are Ready and scraping normally; A's past gap is explained and documented with evidence, the shared query backend retains data per SLA (if deployed), and there is no TSDB corruption or duplicate ingestion.

## 45. Runbook F — peer-down false positive during network partition

**Symptom:** B sees `up(A)=0`, yet A is still running and the exporter still serves data as observed elsewhere.

### 45.1. Possible causes

- B's DNS fails to resolve A's name.
- A firewall or network policy blocks the B→A path.
- TLS/credentials expired only on B.
- A's reverse proxy is unreachable while A's process keeps running.
- B's scrape times out due to congestion while users can still query A.
- Target A changed hostname/port and B has not reloaded.

### 45.2. Check from multiple vantage points

1. Query A from independent host C.
2. Inspect B's scrape error message for target A.
3. Check the Docker network or host firewall in the lab.
4. Check Prometheus effective config and expected instance labels.
5. Check metric data freshness on A if its API is still reachable.
6. Determine whether the outage is **monitoring connectivity** or **service process**.

### 45.3. Alert policy

The name `PrometheusReplicaEndpointDown` should be interpreted as **endpoint unscrapeable**. Annotations can say “unreachable from peer”, avoiding asserting a server crash without external evidence. In production, you can separate `PrometheusProcessDown` from an independent external probe and network-path alerts from peers.

### 45.4. Closure criteria

DNS/firewall/TLS/process root cause identified, peer scrape connectivity restored, alerts resolved, and no label changes made that break expected inventory.

## 46. Cleanup and retaining evidence after the lab

After recording all required evidence, stop the lab:

```bash
docker compose down
```

Per Docker Compose behavior, this command stops and removes Compose-managed containers and networks while **preserving named volumes** by default. Therefore A and B's TSDBs remain available for later inspection; verify your environment's specific volume policy.

### 46.1. Do not run `down -v` automatically

```text
docker compose down -v
```

This command is **quoted here as a warning**, not a default step: `-v` deletes declared named volumes, including the lab's historical TSDB data. Only run it after cleanup/retention approval, ensuring all needed evidence has been saved and verifying the exact Compose project.

### 46.2. Evidence to retain

- Config SHA/digests of `compose.yaml`, Prom A/B, rules, and Alertmanager.
- Image tags/digests and `promtool` versions.
- Timestamps T0/T1/T2/T3/T4/T_recover.
- A/B query outputs before, during, and after the outage.
- Alertmanager alert labels and webhook notification records.
- Source Counter increments and sample freshness.
- `promtool test rules` output if executed.
- Conclusions comparing TSDB A vs. TSDB B across the outage.
- Known limitations and rollback/cleanup owners.

### 46.3. Do not leave the lab webhook running indefinitely

If container logs contain internal hostnames/labels, enforce retention limits or delete them per lab policy once necessary evidence is archived. Never commit raw logs into source repositories.

## 47. Extended exercises and guided answers

### 47.1. Exercise A — replace `up==0` with an expected-inventory check

**Requirement:** in production service discovery, target A can disappear from `up` when its Pod is deleted. Design a way to detect a missing logical replica slot.

**Guidance:** use an expected-inventory metric from an independent source, such as `prometheus_expected_replica{cluster="prod",replica="a"} 1`, paired with a heartbeat/blackbox probe seeing each replica. The query must join on the exact inventory labels `cluster,replica`. If both the inventory metric and `up` depend on the same failed Prometheus, an external monitor is still needed when both are down.

**Avoid:** pinning `absent(up{instance="prometheus-pod-uuid-old"})` if Pod names rotate frequently; that creates false positives during rollouts.

### 47.2. Exercise B — recognize when Alertmanager is lost while rules still fire

**Requirement:** stop only the lab Alertmanager without stopping A or B. Observe.

**Expected:** A and B continue scraping and evaluating `LabHeartbeat`, and `ALERTS` still fires; notifications no longer reach the webhook via AM. After recovering AM, verify reconnection and retries per policy.

**Significance:** rule evaluation HA does not equal notification delivery HA. Production must deploy AM across independent failure domains or as an HA AM cluster.

### 47.3. Exercise C — test improper dedup with duplicated label series

**Requirement:** ingest two logical metric series for the same Counter events carrying `replica=a` and `replica=b` into a test backend, then query `sum without(replica)`.

**Answer:** if both series track the same events, summing nearly doubles the values/rates. Dedup by HA group/replica must occur at the receiver/query layer rather than aggregating them as two independent workloads.

### 47.4. Exercise D — comparing 5xx ratio from A and B

Send 90 requests to `/ok` and 10 to `/fail` after app startup; calculate the raw cumulative error ratio 10/100=10%. After several scrapes, query:

```promql
sum by (service) (
  rate(lab_http_requests_total{code="500"}[2m])
)
/
sum by (service) (
  rate(lab_http_requests_total[2m])
)
```

**Question:** why might this not equal exactly 10% at every evaluation timestamp?

**Answer:** `rate` only inspects a 2m window, which may capture part of the traffic, A/B scrape misalignment, Counter resets if the app restarts, and extrapolation. If no new requests arrive inside the range, the denominator rate is 0 and the ratio is undefined. Do not expect 10% cumulative ratio for every windowed rate evaluation.

### 47.5. Exercise E — peer down while source stays healthy

Sever only the B→A network path in a controlled sandbox while keeping A's process running. Verify:

- B observes `up(A)=0`.
- A remains queryable from host C.
- B keeps scraping the app.
- `PrometheusReplicaEndpointDown` only proves the endpoint is unreachable from B.
- The external monitor confirms A's process is still running.

**Answer:** this is a network partition/viewpoint issue; do not record the root cause as “A crashed” without further evidence.

### 47.6. Exercise F — one replica lacks recording rule output

Suppose A produces recording metric `service:lab_http_requests:rate2m`, while B lacks it due to rule config drift. Inspect:

```promql
increase(prometheus_rule_evaluation_failures_total[10m])
```

and the rule inventory via `/api/v1/rules` on each instance.

**Answer:** use Git commits/config digests + `/api/v1/status/config` to pinpoint differing rule files rather than adding `or vector(0)` to fake data on B. Fix rule loading and verify output labels and timestamps.

### 47.7. Exercise G — upgrade the single-host lab to real host loss

Design a component diagram and table:

```text
A VM: Prometheus A + PV A
B VM: Prometheus B + PV B
C VM/managed: exporter + Alertmanager + external probe
Query tier: global query or switchable datasource
```

**Answer:** configure target DNS across real networks, separate PVs, AM/monitors outside the host under test, and a control path to stop/restore VM A. If both A and B share one hypervisor host, the setup does not yet achieve true HA failure domains.

### 47.8. Exercise H — prove A does not backfill

After keeping A stopped for several scrape intervals, restart A and query:

```promql
count_over_time(lab_heartbeat{job="demo-app"}[10m])
```

at the same timestamp on A and B, then compare `query_range` over the same period.

**Answer:** B typically holds more samples than A inside the outage window; `query_range` may still plot points via lookback selection of stale/older samples, which does not prove A scraped at every step. A does not automatically copy B's TSDB.

## 48. Self-check questions and brief answers

1. **Do two HA Prometheus servers use master/standby by default?** No; both actively scrape and evaluate rules.
2. **Should A and B share one TSDB volume?** No; local TSDB is not designed for multi-writer access.
3. **Do two replicas copy each other's WAL by default?** No.
4. **Why can't a single Docker host survive a host outage?** Both containers share the same failure domain.
5. **What is `external_labels.replica` for?** Distinguishing outbound source / HA grouping at the backend.
6. **Do `external_labels` always appear in local `up`?** No.
7. **Why drop the `replica` label before Alertmanager?** So both sources share the same logical alert identity.
8. **Should `replica` be dropped before remote write?** Not by default; check the backend's HA dedup contract.
9. **Where does `alert_relabel_configs` go?** Inside `alerting`.
10. **Do two Prometheus servers sending `LabHeartbeat` create two logical alerts by default?** Only if their identities differ; relabeling aligns them.
11. **Does Alertmanager `group_by` automatically strip the `replica` identity?** No.
12. **Can `LabHeartbeat` firing while healthy serve as a service-down alert?** No.
13. **Which rule detects A unreachable from B in the lab?** `up{job="prometheus",instance="prometheus-a:9090"}==0`.
14. **Does `up==0` guarantee detecting a target removed from discovery?** No.
15. **If A dies, can A page on its own?** No.
16. **Can B page when A dies?** Yes, provided B and the AM/notification path remain healthy.
17. **If both A and B die, do peer-down rules still evaluate?** No.
18. **What is needed to detect both dying?** A monitor outside the A/B failure domain.
19. **When does `for:30s` start counting?** When the expression evaluates continuously true, not necessarily the exact container stop time.
20. **What does Alertmanager `group_wait` do?** Delays the initial group notification.
21. **Does `firing` in Prometheus prove the webhook received the notification?** No.
22. **Which API shows alerts in Prometheus?** `/api/v1/alerts`.
23. **Which API shows alerts received by Alertmanager?** `/api/v2/alerts`.
24. **What HTTP method does the lab webhook receive?** HTTP POST JSON.
25. **If the exporter `/metrics` returns HTTP 200 yet Prometheus shows `up=0`, why?** Format, Content-Type, parse, or sample limit errors.
26. **Does incrementing a Counter on `/metrics` scrapes reflect real business events?** No, not in this app design.
27. **What do `/ok` and `/fail` do?** Increment the 200 and 500 Counters respectively.
28. **Should adding B cause the source request Counter to increase?** No; the exporter does not count scrapes as business traffic.
29. **Why do A and B samples differ by a few seconds?** Independent scrape schedules and jitter.
30. **What does `time()-timestamp(heartbeat)` measure?** Age of the currently selected sample.
31. **Does `count_over_time` count requests?** No, it counts samples.
32. **Do `query_range` points equal raw scrape samples?** No, they are evaluation steps.
33. **Does B collecting samples while A is stopped fill A's TSDB?** No.
34. **Where does A read data from after restarting?** Local A TSDB/WAL, then fresh scrapes from targets.
35. **Does a Counter jumping after downtime mean timestamps were backfilled?** No.
36. **Can `rate` estimate across a gap?** Yes when enough samples exist, without reconstructing the raw timeline.
37. **If there are no requests, is error ratio 0/0 equal to 0%?** No, it is undefined/`NaN`.
38. **If the app restarts, what can both Prometheus servers see?** A Counter reset and a changed process start timestamp.
39. **Does `promtool test rules` stop Docker containers?** No, it tests synthetic fixtures.
40. **Why test labels alongside values?** Missing `cluster/namespace` can unintentionally collapse distinct alerts or data.
41. **Does Grafana datasource A switch to B automatically when A is down?** No, unless failover is configured.
42. **Does a load balancer synchronize TSDB history?** No, it only routes queries.
43. **What problem do Thanos Query or global backends solve?** Query merging, dedup, and failover per supported architecture.
44. **Does `sum without(replica)` deduplicate HA data?** No, it sums and can double-count.
45. **Can Alertmanager HA evaluate PromQL when both A and B die?** No.
46. **If VM A is lost while B is on the same hypervisor host, are they independent?** Not necessarily.
47. **Is a single `up(A)=0` on B proof that A's process crashed?** No, it could be a network partition.
48. **Should `docker compose down -v` be used as default cleanup?** No, it deletes named volumes and data.
49. **What evidence must be retained?** Timestamps, configs, A/B queries, alerts, webhook logs, and restore checks.
50. **What is required to sign off on single-replica failure?** B keeps scraping/recording/evaluating rules, alert path works, A's gap is explained, and recovery is verified.

## 49. Lab acceptance and production readiness checklist

| Item | PASS when |
|---|---|
| Scope | Experiment verified as lab-only |
| Docker Compose | `docker compose config` valid and services start |
| A/B config | Identical scrape/rules, distinct external `replica` |
| TSDB | A/B use independent named volumes |
| Exporter | `/metrics` exposes 200/500 Counters + heartbeat + start time |
| HTTP header | Prometheus text exposition uses valid Content-Type |
| Self scrape | Each replica observes its own `up` equal to 1 |
| Peer scrape | Each replica has both A/B targets in inventory |
| App scrape | Both A and B see `up{job="demo-app"}=1` at baseline |
| Counter semantics | `/ok` and `/fail` increment the right counters |
| Scrapes do not fake traffic | `/metrics` does not increment business request counters |
| Recording rule | `service:lab_http_requests:rate2m` outputs when enough samples exist |
| PromQL rate | `rate` before `sum`, errors/total on matching population |
| Rule test | `promtool test rules` verifies pending→firing→resolved timeline |
| Baseline labels | `job,instance,service,code` accurate |
| External labels | `cluster=training-ha`, `replica=a/b` accurate outbound |
| Alert relabel | Drops only `replica` on the alert path |
| Alertmanager API | Prometheus sends alerts via v2 |
| AM logical dedup | `LabHeartbeat` has a single logical identity |
| Webhook | Receives POST notifications and logs alert/status |
| Before fault | Both A and B ready, targets healthy with samples |
| Fault A | Stops only `prometheus-a`, leaving app/AM/B running |
| Detection B | B queries `up(A)=0` and `up(B)=1` |
| Alert B | Peer-down alert fires on B after `for` |
| Delivery | AM receives alert and webhook receives notification |
| Business data | B continues collecting new samples during A's outage |
| Freshness | `time()-timestamp(heartbeat)` on B stays fresh |
| Sample count | B records observations throughout the outage window |
| Recovery A | A returns, B observes `up(A)=1` |
| Resolved | Peer-down alert clears; AM/webhook state matches |
| TSDB gap | A has a missing sample gap, not claimed as auto-backfilled |
| Counter jump | Distinguishes new value from missed historical samples |
| Fault B | Reverse test executed and B recovered cleanly |
| Both-down limit | Explains need for an external monitor |
| Grafana | Understands datasource pointing to A does not auto-failover |
| Long-term data | Does not confuse `sum without(replica)` with dedup |
| Real host plan | Has VM/host A and B on independent failure domains |
| External AM/monitor | Not hosted on the machine under fault injection |
| Security | Management APIs reachable only within authorized scope |
| Retention | Evidence saved before data expires from retention |
| Cleanup | Named volumes preserved until sign-off |
| Rollback | Recovery commands and responsible owner documented |
| Report | Includes timestamps, query outputs, logs, labels, PASS/FAIL |

### 49.1. Non-negotiable gate conditions

Even with a high rubric total, the lab **does not pass** if any of the following fail:

- B stops scraping the app when A is stopped.
- No proof Alertmanager/webhook received the alert while B was firing.
- A and B share a single read-write TSDB data directory.
- The report claims A was backfilled from B despite lacking any replication mechanism.
- The report claims “host-level HA” while both replicas and Alertmanager run on the same host.
- Production fault injection was run outside approved scope.

### 49.2. Definition of PASS for “losing one machine”

With single-host Docker Compose, record **SIMULATED_REPLICA_FAILURE_PASS** upon completion. Only record **HOST_FAILURE_PASS** after deploying across two separate hosts/failure domains with an external notification path and **executing** a successful controlled VM/host-loss test.

## 50. Handover report template and grading rubric

### 50.1. Experiment report

```text
PROJECT_ID: prometheus-two-replicas-failover
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
LESSON: hands-on-project-010
OWNER: <practitioner>

ENVIRONMENT
  Docker Compose project: prometheus-ha-lab
  Failure domains: one Docker host / two independent VMs
  Prometheus A image: <verified tag/digest>
  Prometheus B image: <verified tag/digest>
  Alertmanager image: <verified tag/digest>
  Scrape interval: 15s
  Evaluation interval: 15s
  Alert for: 30s
  Storage A: independent named volume/PV
  Storage B: independent named volume/PV

BASELINE
  T0 (UTC): <timestamp>
  A ready: PASS / FAIL / NOT_RUN
  B ready: PASS / FAIL / NOT_RUN
  A→app up: 1 / 0 / ABSENT
  B→app up: 1 / 0 / ABSENT
  A→B up: 1 / 0 / ABSENT
  B→A up: 1 / 0 / ABSENT
  Counter source 200/500: <numbers>
  LabHeartbeat logical alerts in AM: <count>

FAULT_INJECTION_A
  Stop timestamp T1: <UTC>
  B observed up(A)=0 at: <UTC>
  B alert pending at: <UTC>
  B alert firing at: <UTC>
  AM accepted at: <UTC>
  Webhook notified at: <UTC>
  B sample freshness: <seconds>
  B sample count in window: <count>
  A endpoint reachable during outage: YES / NO
  Result: PASS / FAIL / NOT_RUN

RECOVERY_A
  Restart timestamp: <UTC>
  B observed up(A)=1 at: <UTC>
  Alert resolved: YES / NO / NOT_RUN
  A count_over_time after recovery: <count>
  B count_over_time same E/window: <count>
  A local sample gap explained: YES / NO
  Result: PASS / FAIL / NOT_RUN

FAULT_INJECTION_B
  A observed up(B)=0: YES / NO / NOT_RUN
  Alert route works: YES / NO / NOT_RUN
  B recovered: YES / NO / NOT_RUN

LIMITATIONS
  Host-loss actually tested: YES / NO
  External monitor outside A/B: YES / NO
  Alertmanager HA: YES / NO
  Global query failover: YES / NO
  Remote backend HA dedup: YES / NO

FINAL
  Status: PASS / FAIL / INCOMPLETE
  Scope: REPLICA_PROCESS_FAILURE / REAL_HOST_FAILURE
  Blockers: <specify or NONE>
  Evidence: <redacted URLs or paths>
  Cleanup confirmed: YES / NO
  Reviewers: <SRE / Observability team>
```

**Do not auto-fill PASS if the learner has not executed the actual commands.** The Markdown lesson provides instructions and sample scenarios only; it does not run Docker itself or create lab files outside the assigned Markdown file.

### 50.2. Suggested 100-point rubric

| Category | Max points | Must demonstrate |
|---|---:|---|
| Architecture, config, isolated storage | 15 | A/B and failure domains explained |
| Baseline scrape + metrics | 15 | `up`, Counter, freshness, labels |
| A failure and B data | 20 | B keeps scraping/samples, A down |
| Peer-down alert and AM/webhook | 20 | pending/firing/delivery/dedup |
| A recovery and TSDB gap | 10 | Recovery, resolved, sample comparison |
| B test and both-dead scenario | 5 | Symmetry and external monitoring |
| Two-host/query HA design | 10 | Separate failure domains, AM and query path |
| Evidence, cleanup, and security | 5 | Report, no secrets, rollback |
| **Total** | **100** | |

A course may adopt a threshold of **≥85 points plus passing all critical gates** to certify completion; this is a **grading suggestion**, not an official Prometheus standard.

### 50.3. Completion tiers

- **Demo complete:** Two containers scrape the same exporter; stopping A leaves B running.
- **Observability complete:** Includes freshness/sample-count queries, pending/firing alert states, and webhook proof.
- **HA design complete:** Includes remote query/AM/external monitor design and failure-domain analysis.
- **Host-loss verified:** Actually tested losing an isolated VM/host A while B/AM/monitor outside the failure domain stayed operational.

**Do not collapse these tiers into “we have HA” while skipping real deployment prerequisites.**

## 51. References and final summary

The references below help practitioners verify configurations against their running versions. Some official pages track `latest`; when deploying to production, verify guidance for your exact binary tag and receiver version.

- [Prometheus — FAQ: High availability](https://prometheus.io/docs/introduction/faq/#can-prometheus-be-made-highly-available): why identical Prometheus instances are run and send alerts to Alertmanager.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `external_labels`, `alert_relabel_configs`, `alertmanagers`, and static/service discovery.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, alert labels, and pending/firing states.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups and output labelsets.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules`, `alert_rule_test`, input samples, and expected annotations.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`, `check rules`, and `test rules`.
- [Prometheus — PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range selectors, lookback, staleness.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `count_over_time`, `timestamp`, and `absent`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): query/query_range, targets, rules, and Alertmanager discovery.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB, WAL, retention, and persistence.
- [Prometheus — Remote Write tuning](https://prometheus.io/docs/practices/remote_write/): queues, WAL, reliability, and memory considerations.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): when extending the project to latency/p95 SLOs.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, inhibition, routing, and dedup.
- [Prometheus — Alertmanager HA](https://prometheus.io/docs/alerting/latest/alertmanager/#high-availability): deploying an Alertmanager cluster and sending alerts to peers.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): securing HTTP/admin/remote endpoints.
- [Thanos — Query component](https://thanos.io/tip/components/query.md/): query aggregation/dedup when using Thanos.
- [Docker Compose — Overview](https://docs.docker.com/compose/): running multi-service applications with Compose.
- [Docker Compose — down command](https://docs.docker.com/reference/cli/docker/compose/down/): difference between `down` and `down -v` regarding named volumes.

**Final conclusion:** two independent Prometheus Servers provide **redundant metric collection and rule evaluation** when one replica stops, but **do not mirror local TSDBs**, **do not provide automatic Grafana datasource failover**, and **cannot report their own failure if both die**. To prove HA meets its goals, verify **(1) `up`/target inventory, (2) sample freshness and actual sample count, (3) alert pending/firing + Alertmanager + webhook delivery, (4) the missing data gap in the stopped replica's TSDB, and (5) recovery and independent failure domains**. Single-host Docker Compose practices replica failure; host-level HA requires two separate hosts/VMs with the exporter, Alertmanager, and external monitor outside the host receiving the fault.
