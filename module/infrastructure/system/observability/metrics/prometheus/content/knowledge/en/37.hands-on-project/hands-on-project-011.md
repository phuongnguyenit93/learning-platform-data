# Completing Dashboards, Backup Procedures, and System Diagnostic Dossiers

## 1. Final capstone: from metrics to an operable system

A mature **OBSERVABILITY_METRICS_PROMETHEUS** system is not merely Prometheus scraping `/metrics`, Grafana drawing charts, or Alertmanager sending a test notification. Operators must be able to answer three questions when an incident strikes:

1. **See accurately:** Does the dashboard detect service failures, missing targets, stale data, query errors, and monitoring itself going down?
2. **Recover reliably:** If retention changes, a volume is lost, or a Prometheus upgrade fails, where is the data backup, up to which timestamp can it be restored, and how long does recovery take?
3. **Explain thoroughly:** Can you reconstruct the timeline, PromQL/log/config evidence, hypotheses, root cause, decisions, and mitigation effectiveness?

This comprehensive capstone requires completing **three independently verifiable deliverables**: an operational dashboard, a rehearsed backup–restore procedure, and a diagnostic dossier. Scraping, service discovery/relabeling, label design, PromQL, recording/alerting rules, TSDB, Grafana, remote write, performance, and cardinality are exercised throughout.

> **Practice boundary:** All examples run in an **authorized lab/staging environment** using synthetic data. Do not enable the Admin API, delete WAL/blocks, change PVCs/retention, disrupt networking, fire notifications to production on-call responders, or restore data into an active in-use volume on your own. The configuration snippets are learning templates; pin versions/digests and verify stack compatibility before applying.

## 2. Completion criteria: three deliverables and evidence

| Deliverable | Mandatory contents | Acceptance evidence |
| --- | --- | --- |
| **D1. Health dashboard** | Service SLI, target/discovery coverage, TSDB, rules, remote/alert delivery; distinguish No Data from zero | Dashboard JSON/provisioning revision, timestamped screenshots, panel query catalog, and test cases |
| **D2. Backup and restore** | TSDB snapshot/off-volume strategy; manifest/checksums, RPO/RTO, restore on isolated instance, and rollback | Snapshot name, backup URI, checksums, test logs, restored query timestamps, actual RPO/RTO |
| **D3. Diagnostic dossier** | Topology, baseline, symptoms, hypotheses, evidence, decision tree, root cause, mitigation/verification, preventive actions | Dossier Markdown/JSON, UTC timeline, sanitized API logs, Grafana panel links, reviewer sign-off |

**Passing** does not mean merely having three filenames. You must prove the dashboard detects simulated faults, the backup is genuinely readable, and the diagnostic dossier separates measured evidence from speculation.

## 3. Capstone architecture diagram and failure domains

```mermaid
flowchart TD
  E["Synthetic checkout exporter"] -->|scrape 15s| P["Prometheus main"]
  N["Optional node exporter"] -->|scrape| P
  P --> T["Local TSDB: WAL/head/blocks"]
  P -->|"recording + alert rules"| A["Alertmanager test"]
  P -->|"PromQL HTTP API"| G["Grafana lab"]
  P -->|"Remote Write (optional)"| R["Remote backend"]
  T -->|"TSDB snapshot"| S["Snapshots on local data path"]
  S -->|"off-volume copy + checksums"| B["Backup repository"]
  B -->|"isolated restore"| X["Restored Prometheus test"]
  W["Independent watchdog (separate instance)"] -->|"probe main"| P
  W -->|"test notification path"| A
  G --> D["Evidence: dashboards, queries, timestamps"]
  X --> D
  A --> D
```

Do not assume a watchdog is fully independent simply because it runs in a separate container: if it shares host/storage/network/Alertmanager with main, it still has a **shared failure domain**. Production-grade acceptance requires identifying failure domains and a notification route that remains alive when primary monitoring dies.

## 4. Input environment and transparent assumptions

| Attribute | Illustrative lab value |
| --- | --- |
| Topology | One main Prometheus, one demo exporter, Grafana, test Alertmanager; optional watchdog |
| Cluster identity | `cluster="lab-hcm"`, `environment="staging"` |
| Scrape interval | 15s |
| Rule evaluation interval | 30s |
| Dashboard refresh | 30s or slower depending on cost budget |
| Backup | TSDB snapshot + off-volume transfer + verified restore |
| Data | Synthetic requests, request duration, readiness/event timestamp |
| RPO | 5 minutes **target**, must measure and accept actual missing gap |
| RTO | 30 minutes **target**, not a promise |
| Fault scope | Only stop/modify the authorized demo exporter and lab Prometheus |

These values are **exercise parameters**, not recommendations for every production cluster. Prometheus, Grafana, Python client, Docker/Compose, and Alertmanager versions/digests must be pinned to match where the lab runs.

## 5. Submission conventions and suggested repository structure

```text
observability-capstone/
  README.md
  compose.yaml
  .env.example                       # version pins, never secrets
  prometheus/
    prometheus.yml
    rules/
      checkout.rules.yml
      platform.rules.yml
    tests/
      checkout.test.yml
  exporter/
    demo.py
    requirements.lock                # version + hash pinned
  alertmanager/
    alertmanager.yml
  grafana/
    provisioning/
      datasources/prometheus.yaml
      dashboards/provider.yaml
    dashboards/platform-health.json
  backups/
    README.md                        # instructions, not raw secrets
  evidence/
    evidence-manifest.json
    dashboard-query-catalog.md
    restore-test.md
    incident-dossier.md
    checksums.sha256
  runbooks/
    monitoring-down.md
    missing-target.md
    tsdb-restore.md
```

**This is a structure for a hypothetical lab repository.** The lesson worker writes this Markdown only; do not create those files on the learner's machine or inside the module outside the assigned scope.

## 6. Role assignments and acceptance standards

| Role | Authority and responsibilities |
| --- | --- |
| Platform/SRE owner | Prometheus config, data contract, quality gates, rollback |
| App instrumentation owner | Metric naming/labels, request/histogram semantics |
| Dashboard owner | Grafana panels, variables, No Data/threshold behavior |
| Backup/storage owner | Snapshot, off-volume retention, restore drill, RPO/RTO |
| Alert delivery owner | Route/silence/test receiver, independent watchdog |
| Reviewer | Reproduce results, inspect evidence, and approve/reject |

One learner can wear all hats in a sandbox, but real operations require independent ownership for decisions that delete data or alter shared failure domains.

## 7. Planning across four phases

```text
Phase 1. Foundation
  -> Metric contracts, identity, scrape, recording/alerting rules

Phase 2. Dashboard
  -> Datasource, panels, targets, labels, query cost, No Data

Phase 3. Recovery
  -> Snapshot, off-volume, hash, isolated restore, RPO/RTO

Phase 4. Diagnostics and acceptance
  -> Fault drills, evidence, causal analysis, rollback, review
```

Each phase has **gating checkpoints**: do not mark the dashboard PASS when the metric source lacks a contract; do not mark backup PASS before a restore test; do not close an incident until healthy conditions are proven restored.

## 8. Choosing a metric contract before building the dashboard

Suggested synthetic series:

| Metric | Type | Stable labels | Meaning |
| --- | --- | --- | --- |
| `demo_requests_total` | Counter | `service,code` | Total simulated requests |
| `demo_request_duration_seconds_bucket` | Classic Histogram bucket | `service,le` | Processing duration distribution |
| `demo_request_duration_seconds_sum` | Histogram sum | `service` | Total observed latency |
| `demo_request_duration_seconds_count` | Histogram count | `service` | Observation count |
| `demo_last_event_timestamp_seconds` | Gauge | `service` | Timestamp of latest business event |
| `demo_inflight_requests` | Gauge | `service` | Simulated in-flight operations count |
| `up{job="demo-checkout"}` | Prometheus-generated | `job,instance` | Target scrape status |
| `prometheus_tsdb_head_series` | Gauge | Prometheus job | Local TSDB cardinality |

**Labels forbidden in a production-like demo:** raw URLs containing IDs, `request_id`, `user_id`, email, tokens, unbounded dynamic pod UIDs. The `code` label has a small value set; `service` is a finite name. Total series count can be predicted and checked during the exercise.

## 9. Naming labels to connect four layers

```text
Metric labels:  service="checkout", code="200"
Target labels:  job="demo-checkout", instance="demo-checkout:9464"
External:       cluster="lab-hcm", environment="staging"
Alert labels:   alertname, severity, team, service
Remote labels:  cluster, replica (if HA)
```

Prometheus **target labels**, **metric labels**, and **external labels** do not appear identically in every query. External labels are added when communicating with certain external systems (remote write/alerts), and do not automatically appear in every local PromQL query. Do not force a local Grafana datasource to filter `cluster="lab-hcm"` when local series lack that label.

## 10. Separating the data path from the verification path

Dashboards using the main Prometheus instance lose data when main dies. Therefore, the acceptance dossier includes two types of evidence:

- **In-band:** main's own metrics: `up`, scrape duration, WAL/head, rule duration, HTTP API.
- **Out-of-band:** independent probe/monitor targeting main endpoints and the canary/notification route.

If main dies completely, you cannot ask **main itself** to generate an alert saying it died. That failure must be detected by another evaluator or an external uptime probe. Never let the entire “Prometheus down” test consist merely of a Grafana panel turning into No Data with no alert reaching a receiver.

## 11. Initializing the sandbox with Docker Compose: safety requirements

In the hypothetical lab repository, use Docker Compose or an equivalent staging Kubernetes namespace. **Do not use default `latest` tags**. Specify variables in `.env` using *verified tagged/digest-pinned image references*:

```dotenv
# This is a template; fill in verified and approved refs.
PROMETHEUS_IMAGE=prom/prometheus@sha256:<digest>
ALERTMANAGER_IMAGE=prom/alertmanager@sha256:<digest>
GRAFANA_IMAGE=grafana/grafana@sha256:<digest>
PYTHON_IMAGE=python@sha256:<digest>
```

The `<digest>` placeholders are not valid literal image references: replace them with real digests before running. Never commit tokens or Grafana passwords into a public `.env`; secrets belong in a secret manager or a separate file ignored by Git. Preflight checklist: Docker/Compose compatibility, CPU-architecture-matching image refs, sufficient RAM/disk for Prometheus, and backup mount permissions.

### Compose template

```yaml
# compose.yaml — staging/local only
services:
  prometheus:
    image: ${PROMETHEUS_IMAGE:?pin_image}
    container_name: prometheus-capstone-lab
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=7d
      # Lab ONLY: allows taking TSDB snapshots via Admin API.
      - --web.enable-admin-api
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./prometheus/rules:/etc/prometheus/rules:ro
      - prom_data:/prometheus
    networks: [observability_lab]

  demo-checkout:
    image: ${PYTHON_IMAGE:?pin_image}
    command: >
      sh -c "python -m pip install --disable-pip-version-check
      -r /app/requirements.lock &&
      python /app/demo.py"
    environment:
      FAIL_EVERY: "50"
      SERVICE: "checkout"
    volumes:
      - ./exporter:/app:ro
    networks: [observability_lab]

  lab-webhook:
    image: ${PYTHON_IMAGE:?pin_image}
    command: python /app/webhook_sink.py
    volumes:
      - ./exporter:/app:ro
    networks: [observability_lab]

  alertmanager:
    image: ${ALERTMANAGER_IMAGE:?pin_image}
    command:
      - --config.file=/etc/alertmanager/alertmanager.yml
    ports:
      - "127.0.0.1:9093:9093"
    volumes:
      - ./alertmanager/alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
    networks: [observability_lab]

  grafana:
    image: ${GRAFANA_IMAGE:?pin_image}
    ports:
      - "127.0.0.1:3000:3000"
    environment:
      GF_SECURITY_ADMIN_PASSWORD__FILE: /run/secrets/grafana_admin_password
    secrets: [grafana_admin_password]
    volumes:
      - ./grafana/provisioning:/etc/grafana/provisioning:ro
      - ./grafana/dashboards:/var/lib/grafana/dashboards:ro
      - grafana_data:/var/lib/grafana
    networks: [observability_lab]

networks:
  observability_lab:
    internal: false

volumes:
  prom_data:
  grafana_data:

secrets:
  grafana_admin_password:
    # Local gitignored file; create with restricted permissions in the lab.
    file: ./secrets/grafana_admin_password
```

Note that Compose here is a **lab template**: `internal: false` lets containers route outbound depending on host policy; in production-like staging, block unnecessary egress and never mount production secrets. HTTP ports bind only to loopback. The `./secrets/grafana_admin_password` file must exist before running Compose, remain outside Git, and never use a default password; Grafana supports `GF_SECURITY_ADMIN_PASSWORD__FILE` with Docker secrets. `--web.enable-admin-api` grants data-deletion power through other APIs; never use this Compose setup to provide a shared service outside the sandbox.

## 12. Demo exporter with real metrics instead of random dashboard numbers

Create `exporter/demo.py` in your **separate lab repository**. The Python client library `prometheus_client` should be version-pinned in `requirements.lock` (including hashes where workflow rules require them).

Example dependency pin at the time of writing:

```text
# exporter/requirements.lock
prometheus-client==0.26.0
```

This release was published on PyPI in July 2026; when deploying, check compatibility with your Python runtime and optionally generate a hash-pinned lockfile from a trusted index. The sample Compose file should also set a strong Grafana admin password via a **lab secret mount/secret manager** instead of default credentials, even when ports bind only to loopback.

```python
import os
import time

from prometheus_client import Counter, Gauge, Histogram, start_http_server

SERVICE = os.getenv("SERVICE", "checkout")
FAIL_EVERY = max(1, int(os.getenv("FAIL_EVERY", "50")))

REQUESTS = Counter(
    "demo_requests_total",
    "Synthetic checkout operations",
    ["service", "code"],
)
DURATION = Histogram(
    "demo_request_duration_seconds",
    "Synthetic operation duration",
    ["service"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)
LAST_EVENT = Gauge(
    "demo_last_event_timestamp_seconds",
    "Unix event time of last synthetic operation",
    ["service"],
)
INFLIGHT = Gauge(
    "demo_inflight_requests",
    "Synthetic operations currently being processed",
    ["service"],
)

for code in ("200", "500"):
    REQUESTS.labels(SERVICE, code).inc(0)
INFLIGHT.labels(SERVICE).set(0)

start_http_server(9464, addr="0.0.0.0")
counter = 0

while True:
    counter += 1
    code = "500" if counter % FAIL_EVERY == 0 else "200"
    with INFLIGHT.labels(SERVICE).track_inprogress():
        REQUESTS.labels(SERVICE, code).inc()
        DURATION.labels(SERVICE).observe(0.60 if code == "500" else 0.045)
        LAST_EVENT.labels(SERVICE).set(time.time())
    time.sleep(0.2)
```

### Meaning

- One simulated request runs roughly every 200ms; these are **not real HTTP business requests**.
- `FAIL_EVERY=50` corresponds to roughly 2% errors over long intervals; `FAIL_EVERY=5` corresponds to roughly 20%, generating data for the alerting drill.
- The classic histogram includes bucket, sum, and count, allowing p95 calculation via `histogram_quantile`.
- `LAST_EVENT` captures the event timestamp, distinct from Prometheus's scrape timestamp.
- No dynamic user IDs or request IDs appear in labels.

**Do not use this synthetic exporter as a production SLI.** It only provides verifiable test data for practice.

## 13. Test webhook receiver to observe alert delivery

In `exporter/webhook_sink.py`, use the Python standard library. This endpoint is **for the lab network only**:

```python
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

MAX_BODY = 65536

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/alerts":
            self.send_error(404)
            return
        n = int(self.headers.get("Content-Length", "0"))
        if n <= 0 or n > MAX_BODY:
            self.send_error(413)
            return
        try:
            payload = json.loads(self.rfile.read(n))
            items = [
                {
                    "name": a.get("labels", {}).get("alertname"),
                    "status": a.get("status"),
                }
                for a in payload.get("alerts", [])
            ]
        except (ValueError, TypeError, AttributeError):
            self.send_error(400)
            return
        print(json.dumps({"received": items}), flush=True)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

This receiver **is not proof that a real on-call responder was paged**. It only confirms Alertmanager successfully POSTed to the lab webhook; do not log raw alert labels so PII/secrets cannot leak into logs.

## 14. Prometheus config: scraping and rule evaluations

```yaml
# prometheus/prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: lab-hcm
    environment: staging

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-checkout
    metrics_path: /metrics
    static_configs:
      - targets: ["demo-checkout:9464"]
        labels:
          service: checkout
          team: platform
```

### Checking label logic

`service="checkout"` can come from both target static labels and exporter metric labels. If two places set the same label to different values, `honor_labels` behavior determines the outcome; do not arbitrarily enable `honor_labels: true` to mask conflicts. The demo uses matching values; production should designate **one owner for the label contract**.

### Do not blindly use `external_labels` in local Grafana selectors

A local query `up{cluster="lab-hcm"}` may return empty even when `up{job="demo-checkout"}` has samples. External labels apply on outbound paths/alerting; if local dashboards filter by cluster, attach the actual label to targets or use an appropriate datasource/multi-cluster contract.

## 15. Recording rules: stabilizing dashboards and reducing repeated queries

```yaml
# prometheus/rules/checkout.rules.yml
groups:
  - name: demo-checkout-sli
    interval: 30s
    rules:
      - record: job:demo_requests:rate5m
        expr: |
          sum by (job, service) (
            rate(demo_requests_total{job="demo-checkout"}[5m])
          )

      - record: job:demo_errors:rate5m
        expr: |
          sum by (job, service) (
            rate(demo_requests_total{
              job="demo-checkout",code=~"5.."
            }[5m])
          )

      - record: job:demo_errors:ratio5m
        expr: |
          job:demo_errors:rate5m
          /
          clamp_min(job:demo_requests:rate5m, 1e-9)

      - record: job:demo_latency_p95:seconds
        expr: |
          histogram_quantile(
            0.95,
            sum by (job, service, le) (
              rate(demo_request_duration_seconds_bucket{
                job="demo-checkout"
              }[5m])
            )
          )
```

### Correctness conditions

- Recording metrics appear only after enough samples accumulate in the 5m window and evaluation succeeds.
- `demo_errors:ratio5m` is the error ratio over valid requests; **never** treat an empty vector as a 0% error rate.
- `clamp_min` prevents division by zero, yet **does not** solve missing data: separate coverage and freshness panels are required.
- `histogram_quantile` applies to classic histograms after `sum by (le,...)`; do not take `avg(p95)` across multiple instances as a system-wide p95.
- Dashboards must show whether the alert/rule engine is running, avoiding mistaking a stale recording metric for a healthy application.

## 16. Alerting rules for the exercise, not routed to real on-call

```yaml
# Append within the rules list or in a separate group in a lab file.
groups:
  - name: demo-checkout-alerts
    interval: 30s
    rules:
      - alert: DemoCheckoutTargetDown
        expr: up{job="demo-checkout"} == 0
        for: 1m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Demo checkout target down"

      - alert: DemoCheckoutHighErrorRatio
        expr: |
          (job:demo_errors:ratio5m{job="demo-checkout"} > 0.05)
          and on (job, service)
          (job:demo_requests:rate5m{job="demo-checkout"} > 0.1)
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Synthetic checkout error ratio over 5%"

      - alert: DemoCheckoutEventStale
        expr: |
          time() - demo_last_event_timestamp_seconds{
            job="demo-checkout"
          } > 120
        for: 1m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Checkout event timestamp has not advanced"
```

**Important:** If the exporter dies and the series goes stale/disappears, `DemoCheckoutEventStale` may **not fire** because the expression returns an empty vector. `DemoCheckoutTargetDown` catches scrape failures; to detect a target vanishing from discovery, an independently monitored **expected inventory** is required.

## 17. Alertmanager route to sandbox webhook

```yaml
# alertmanager/alertmanager.yml
global:
  resolve_timeout: 5m

route:
  receiver: lab-webhook
  group_wait: 10s
  group_interval: 30s
  repeat_interval: 4h
  group_by: [alertname, job]

receivers:
  - name: lab-webhook
    webhook_configs:
      - url: http://lab-webhook:8000/alerts
        send_resolved: true
```

### Practice

1. Validate Alertmanager config parsing: `amtool check-config` using a compatible binary.
2. When a synthetic alert fires, inspect `ALERTS` in Prometheus.
3. Verify the alert identity/receiver in the Alertmanager UI.
4. Check `docker compose logs lab-webhook` for a sanitized log entry.
5. Keep the test endpoint **without host port mapping**, and send zero notifications to production channels.

Grafana showing a firing alert does not prove the receiver got it. If Alertmanager or the webhook is down, separate firing state from delivery state.

## 18. Grafana provisioning: version-controlling datasource and dashboard together

```yaml
# grafana/provisioning/datasources/prometheus.yaml
apiVersion: 1
datasources:
  - name: Prometheus Lab
    uid: prometheus-lab
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
    jsonData:
      timeInterval: 15s
```

```yaml
# grafana/provisioning/dashboards/provider.yaml
apiVersion: 1
providers:
  - name: capstone-health
    type: file
    updateIntervalSeconds: 30
    disableDeletion: true
    allowUiUpdates: false
    options:
      path: /var/lib/grafana/dashboards
```

Grafana supports multiple dashboard schemas/versions, with differences between **classic JSON and dashboard v2 resource format**. Pick a format matching your pinned version, verify import/provisioning, and commit the resulting exported file; do not promise one JSON fits all releases. Provisioned files are the **source of truth**: editing a dashboard in the UI may be overwritten when provisioning reloads. <https://grafana.com/docs/grafana/latest/administration/provisioning/>.

## 19. Starting up, running parsers, and reading data paths

In the **lab repo** after creating all files and substituting placeholders:

```bash
# Do not run these commands against a production cluster.
docker compose config
docker compose up -d
docker compose ps

# Check main Prometheus over loopback port.
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsSG http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=up{job="demo-checkout"}'

# Inspect alerts in the lab environment.
curl -fsS http://127.0.0.1:9090/api/v1/alerts
```

**Note:** The demo exporter requires `prometheus_client` matching `requirements.lock`. Main containers may take time pulling images or replaying WAL; readiness is the precondition to begin testing, not proof that metric families are already populated. Wait through multiple scrape/rule evaluation cycles before checking outputs.

## 20. Preflight test suite to catch mistakes early

```bash
# Run with promtool/amtool matching your pinned versions.
promtool check config prometheus/prometheus.yml
promtool check rules prometheus/rules/checkout.rules.yml
amtool check-config alertmanager/alertmanager.yml

# Once the fixture is created:
promtool test rules prometheus/tests/checkout.test.yml
```

`promtool check config` resolves rule references along paths that may differ outside the container. With `rule_files: /etc/prometheus/rules/*.yml`, a full check must **mount the exact path inside a validation container** or validate the rendered config in a matching environment. Never ignore a host `check config` reporting “file not found”; separate syntax-only checks from full validation in your workflow.

## 21. Unit test catching premature firing and recovery

In `prometheus/tests/checkout.test.yml`, create a minimal fixture for **DemoCheckoutTargetDown** (the alerts from Section 16 should be saved in a separate file, such as `checkout-alerts.rules.yml`, rather than adding a second root `groups` key to the same file):

```yaml
rule_files:
  - ../rules/checkout-alerts.rules.yml

evaluation_interval: 30s
tests:
  - name: target-down-pending-firing-recovery
    interval: 30s
    input_series:
      - series: 'up{job="demo-checkout",instance="demo-checkout:9464",service="checkout",team="platform"}'
        # 0=healthy, 30s=down, 60s=down, 90s=down, 120s=recovery
        values: '1 0 0 0 1'
    alert_rule_test:
      - eval_time: 60s
        alertname: DemoCheckoutTargetDown
        exp_alerts: []
      - eval_time: 90s
        alertname: DemoCheckoutTargetDown
        exp_alerts:
          - exp_labels:
              job: demo-checkout
              instance: demo-checkout:9464
              service: checkout
              team: platform
              severity: warning
            exp_annotations:
              summary: Demo checkout target down
      - eval_time: 120s
        alertname: DemoCheckoutTargetDown
        exp_alerts: []
```

### Interpretation

- Alert triggers initially at 30s, is not firing yet at 60s, and fires at 90s once `for: 1m` is met.
- After `up=1` at 120s, the alert clears from firing results.
- `exp_alerts: []` asserts no firing alerts at that timestamp; it **does not distinguish pending from inactive**, so use API/staging tests if you need to inspect pending state explicitly.
- Do not skip expected labels/annotations with an “empty” fixture just to pass, since `team`/`severity` are routing contracts.

Canonical source: [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/).

## 22. Expected target inventory: distinguishing down from missing

A scraped target experiencing connection failures produces `up=0`. A target removed from service discovery or job configuration loses its `up` series after staleness handling. These must be tracked differently.

In a **separate rules file**, define a **fixed** lab target inventory:

```yaml
groups:
  - name: demo-target-inventory
    interval: 30s
    rules:
      - record: monitoring_expected_target
        expr: vector(1)
        labels:
          job: demo-checkout
          instance: demo-checkout:9464

      - alert: DemoCheckoutTargetMissing
        expr: |
          monitoring_expected_target{job="demo-checkout"}
          unless on (job, instance)
          up{job="demo-checkout"}
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Demo checkout target absent from discovery"
```

### Minimal verification table

| Scenario | Target `up` | Down alert | Missing alert |
| --- | --- | --- | --- |
| Healthy | 1 | No | No |
| Exporter stopped, target still configured | 0 | Yes after `for` | No |
| Target removed from discovery | No series | No | Yes after `for` |
| Main Prometheus dies | No evaluator | Does not self-page | Does not self-page |

Generating a constant inventory inside **the same Prometheus** illustrates missing-target logic for the lab, yet **is not independent of that Prometheus or its GitOps config**. In production, expected inventory should derive from a trusted desired-state/controller source with an owner, coverage check, and separate watchdog detecting evaluator death.

## 23. Dashboard layout: from overall status down to root cause

Design the `Platform & Checkout Health` dashboard with six rows:

| Row | Contents | Status rule |
| --- | --- | --- |
| A. Trust signals | Prometheus availability (external), source sample age, expected target coverage | Unknown ≠ Healthy |
| B. Checkout service | Throughput, error ratio, p95 latency, in-flight | No traffic ≠ missing source |
| C. Discovery & scrape | Target `up`, scrape duration, scraped samples, missing targets | Down differs from absent |
| D. Prometheus engine | TSDB head series, append rate, WAL/blocks disk, CPU/RSS | Capacity headroom, rule failures |
| E. Alerts & delivery | Pending/firing, rule evaluation, Alertmanager route/ack | Firing differs from delivered |
| F. Recovery & remote | Backup freshness/last restore pass, optional remote write lag | Verified backup differs from file exists |

The top row turns green only with **positive proof**. A panel blank due to a datasource error must read *Unknown/Error*, never defaulting to 0.

## 24. Panel catalog: queries that must work before writing JSON

| ID | Panel | PromQL | Unit |
| --- | --- | --- | --- |
| A1 | Main self-scrape | `up{job="prometheus"}` | 0/1 |
| A2 | Checkout scrape | `up{job="demo-checkout"}` | 0/1 |
| A3 | Target missing | `monitoring_expected_target unless on(job,instance) up{job="demo-checkout"}` | target list |
| B1 | Requests/s | `job:demo_requests:rate5m` | req/s |
| B2 | Error ratio | `100*job:demo_errors:ratio5m` | % |
| B3 | p95 duration | `job:demo_latency_p95:seconds` | seconds |
| B4 | Business event age | `time()-demo_last_event_timestamp_seconds` | seconds |
| B5 | In-flight synthetic ops | `demo_inflight_requests` | count |
| C1 | Scrape duration | `scrape_duration_seconds{job="demo-checkout"}` | seconds |
| C2 | Scraped samples | `scrape_samples_scraped{job="demo-checkout"}` | samples/scrape |
| D1 | TSDB active series | `prometheus_tsdb_head_series` | series |
| D2 | Local append rate | `rate(prometheus_tsdb_head_samples_appended_total[5m])` | samples/s |
| D3 | Process RSS | `process_resident_memory_bytes{job="prometheus"}` | bytes |
| D4 | TSDB blocks storage | `prometheus_tsdb_storage_blocks_bytes` | bytes |
| E1 | Rule missed evaluations | `increase(prometheus_rule_group_iterations_missed_total[15m])` | count |
| E2 | Active firing | `ALERTS{alertstate="firing"}` | alert list |
| F1 | Remote write pending | `prometheus_remote_storage_samples_pending` | samples |
| F2 | Remote write sent age | `time()-prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | seconds |

**Note:** Self-metrics can change names or labels across Prometheus releases. Only add a panel after verifying the series on the running binary's `/metrics` endpoint. F1/F2 are optional; if no remote backend is configured, display *Not applicable* per configuration rather than painting a fake green 0.

## 25. Panel A1: why main self-scrape still has a blind spot

```promql
up{job="prometheus"}
```

When main Prometheus dies, queries against it fail; there is no way for main itself to evaluate `up{job="prometheus"}==0` and page. Therefore:

1. A1 measures self-scrape **only while main is alive**.
2. An independent watchdog scrapes `prometheus:9090` or probes `/-/ready` from a separate failure domain.
3. The watchdog sends notifications over a route that stays operational when main dies.
4. The dashboard displays watchdog status only if the independent source is genuinely queryable; otherwise label the limitation explicitly.

In a single-machine capstone, an optional watchdog only exercises the logic; to earn *resilience* credit, failure-domain separation must be demonstrated.

## 26. Panel A3: expected target count needs an independent denominator

```promql
# Expected identities without an up series.
monitoring_expected_target{job="demo-checkout"}
  unless on(job,instance)
up{job="demo-checkout"}

# Expected target count.
count(monitoring_expected_target{job="demo-checkout"})

# Currently discovered target count.
count(up{job="demo-checkout"})
```

### Hypothetical scenario

```text
Expected=3
Discovered=2
Scrape successful=2

avg(up) = 100% across 2 discovered targets
Expected coverage = 2/3 = 66.7%
Expected scrape success = 2/3 = 66.7%
```

Never call `avg(up)=1` “100% availability” over the expected fleet. In the current lab expected=1, yet learners must model the multi-target case in their diagnostic dossier to prove denominator awareness.

## 27. Panel B2: avoid defaulting error ratio to zero when series are missing

```promql
100 *
(
  sum by(job,service) (
    rate(demo_requests_total{
      job="demo-checkout",code=~"5.."
    }[5m])
  )
  /
  clamp_min(
    sum by(job,service) (
      rate(demo_requests_total{job="demo-checkout"}[5m])
    ),
    1e-9
  )
)
```

A zero rate when the exporter properly exposes its counter with no traffic is valid. An **empty vector** after an exporter drops from targets or recording rules stop evaluating indicates missing data; render it as No Data/Unknown instead of blindly appending `or vector(0)`.

### Panel mechanics

- Stat/gauge error ratio displaying `%`.
- Adjacent `up`/source-presence indicator.
- Thresholds (e.g., under 1%, 1–5%, over 5%) must be tested against live data; with a 2% baseline on the synthetic exporter, a 5% threshold cleanly isolates lab faults.
- When `requests/s` approaches 0, an `error ratio > 5%` alert gets noisy; the sample rule guards with a demand gate of `> 0.1` req/s.

## 28. Panel B3: p95 latency from histogram

```promql
histogram_quantile(
  0.95,
  sum by (job, service, le) (
    rate(demo_request_duration_seconds_bucket{
      job="demo-checkout"
    }[5m])
  )
)
```

In classic histograms, `le` buckets are **cumulative**. Always preserve `le` when aggregating, and apply `rate` **before** `sum` to handle per-series counter resets. Never compute system-wide p95 via `avg(per-Pod p95)`. Native histograms use different queries and require backend support; this project uses classic histograms for straightforward inspection.

### Defining thresholds

Suppose the SLO is p95 under 250ms under normal lab load; during fault injection, the histogram receives 600ms samples. In practice, p95 is only meaningful given sufficient sample volume: pair it with `rate(demo_request_duration_seconds_count[5m])` or request rate so decisions are not made on a handful of samples.

## 29. Panel B4: event freshness vs. sample freshness

```promql
# Scrape sample age — did Prometheus just fetch a sample?
time() - timestamp(demo_last_event_timestamp_seconds{
  job="demo-checkout"
})

# Business event age — has the processing loop recently done work?
time() - demo_last_event_timestamp_seconds{
  job="demo-checkout"
}
```

When the exporter still serves `/metrics` with fresh scrape timestamps while the business loop stalls, the first metric stays small while the second climbs. Dashboards must display **both or label them distinctly**. If the metric vanishes completely, both age queries return empty; pair with a presence/inventory check and never interpret empty as 0s.

## 30. Panel D: TSDB and disk headroom

```promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])

rate(prometheus_tsdb_head_samples_appended_total[5m])

prometheus_tsdb_storage_blocks_bytes

prometheus_tsdb_wal_storage_size_bytes
```

### Also measure outside Prometheus

```text
Filesystem/PVC capacity and available bytes
Container RSS/working set and memory limit
Query CPU/latency/HTTP error rates
WAL/head/compaction errors and disk IO
Backup snapshot directory size and free-space reserve
```

Never sum `blocks + WAL + head` and expect it to equal `df`: filesystem metadata, temporary compaction files, snapshots, and other files create discrepancies. On Kubernetes, use `kubelet_volume_stats_*` if exposed by CSI; otherwise rely on an alternative node/storage collector.

## 31. Minimal dashboard JSON template ready for provisioning

In `grafana/dashboards/platform-health.json` inside the lab repository, start from this **classic dashboard JSON**, then expand it per the catalog. It references the exact `prometheus-lab` datasource UID from provisioning:

```json
{
  "uid": "capstone-platform-health",
  "title": "Capstone | Platform & Checkout Health",
  "tags": ["lab", "prometheus", "capstone"],
  "timezone": "utc",
  "schemaVersion": 39,
  "version": 1,
  "refresh": "30s",
  "time": {"from": "now-1h", "to": "now"},
  "panels": [
    {
      "id": 1,
      "title": "Checkout scrape up",
      "type": "stat",
      "datasource": {"type": "prometheus", "uid": "prometheus-lab"},
      "gridPos": {"h": 6, "w": 8, "x": 0, "y": 0},
      "targets": [
        {
          "refId": "A",
          "expr": "up{job=\"demo-checkout\"}",
          "instant": true
        }
      ],
      "fieldConfig": {
        "defaults": {"unit": "none", "noValue": "No Data"},
        "overrides": []
      },
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": false}
      }
    },
    {
      "id": 2,
      "title": "Error ratio",
      "type": "timeseries",
      "datasource": {"type": "prometheus", "uid": "prometheus-lab"},
      "gridPos": {"h": 8, "w": 12, "x": 0, "y": 6},
      "targets": [
        {
          "refId": "A",
          "expr": "100 * job:demo_errors:ratio5m{job=\"demo-checkout\"}"
        }
      ],
      "fieldConfig": {
        "defaults": {"unit": "percent", "min": 0, "max": 100},
        "overrides": []
      }
    },
    {
      "id": 3,
      "title": "TSDB head series",
      "type": "timeseries",
      "datasource": {"type": "prometheus", "uid": "prometheus-lab"},
      "gridPos": {"h": 8, "w": 12, "x": 12, "y": 6},
      "targets": [
        {"refId": "A", "expr": "prometheus_tsdb_head_series{job=\"prometheus\"}"}
      ],
      "fieldConfig": {
        "defaults": {"unit": "short"},
        "overrides": []
      }
    }
  ]
}
```

**Version caveat:** `schemaVersion` and panel JSON fields vary across Grafana releases; this is a **classic format starter**, so import/provision it on your exact pinned Grafana version and re-export the Grafana-validated JSON before committing. Dashboard v2 is a different resource schema; never arbitrarily wrap classic JSON inside schema v2. Complete dashboards also require annotations, thresholds, panel links, variable definitions, and consistency checks.

## 32. Grafana variables for accurate filtering without query fan-out

| Variable | Type | Example value | Matcher |
| --- | --- | --- | --- |
| `job` | Query/constant | `demo-checkout` | `job=~"$job"` if multi-value |
| `instance` | Query | `demo-checkout:9464` | `instance=~"$instance"` if multi-value |
| `service` | Query | `checkout` | `service=~"$service"` if multi-value |
| `environment` | Constant per datasource | `staging` | Filter only if series **carry** the label |

### Defining variables

In Grafana, pick the Prometheus datasource and query variables supported by your plugin version. Single-value variables can use `job="$job"`, whereas multi-value/All variables generally require `job=~"$job"`. Bound `All` carefully so regexes do not match every job when the dashboard needs tenant scoping.

**Avoid three mistakes:** using `=` with multi-value regex expansion; filtering by `cluster` on local metrics lacking that label; and letting `All` expand across too many jobs, spiking query CPU.

## 33. Dashboards go false-green if zero replaces No Data

Common mistake:

```promql
job:demo_errors:ratio5m or vector(0)
```

When the left-hand vector is empty, `vector(0)` creates **an unlabeled series** with value 0. It fails to fill per-`job/service` zeros accurately and hides rule/scrape outages. A green error-ratio panel while source metrics are missing is false-green.

### Desired behavior

| Input | Error ratio panel | Scrape health panel | Overall |
| --- | --- | --- | --- |
| Requests present, errors=0 | 0% | Up | Conditionally healthy |
| Requests present, 20% errors | 20% | Up | Degraded |
| Requests=0 with metric present | 0% or N/A per SLO | Up | Idle/Unknown demand |
| Metric name deleted | No Data | Up | Data contract failed |
| Target discovered yet down | No Data/stale | Down | Unavailable |
| Target vanished from SD | No Data | Missing inventory | Unavailable |
| Main Prometheus dead | Datasource error | Watchdog external down | Monitoring outage |

Color mapping is an **acceptance specification**, not mere decoration. Every panel state must be verified with fault injection and timestamps.

## 34. Dashboard annotations as causal evidence

Add annotations from approved deploy/incident sources:

```text
12:01Z Deploy demo exporter v1
12:05Z Change FAIL_EVERY=5 (20% synthetic errors)
12:08Z High error alert begins firing
12:09Z Alertmanager test webhook ACK
12:12Z Revert FAIL_EVERY=50
12:16Z Alert resolves after evaluation behavior
```

**These timestamps are illustrative only**, not live run output. In your submission, take timestamps from real events/CI/logs. A red screenshot alone does not prove a deploy caused the issue without correlation, before/after metrics, and falsifying competing hypotheses.

## 35. Dashboard drilldowns: every panel must link to where fixes happen

| Panel | Suggested link | Expected inspection |
| --- | --- | --- |
| Target down | Prometheus `/targets` filtered by job | Last scrape error / relabel state |
| Target missing | `/service-discovery` and expected inventory | Missing identity and selector |
| Errors/latency | App service runbook/logs/traces (if available) | Blast radius and scope |
| Rule failures | Prometheus `/rules` / rules API | Rule expression / health / duration |
| TSDB head/PVC | Storage dashboard, TSDB status API | Top series / cardinality / disk |
| Remote write lag | Queue/receiver diagnostics | Sender / receiver / visibility |
| Alert delivery | Alertmanager UI / test receiver | Route / silence / ACK |
| Backup age | Backup manifest + restore report | Last VERIFIED recovery point |

**Links should carry context** (`job`, `instance`, time range, environment) while never embedding tokens or PII in URL query parameters.

## 36. A dedicated panel for rule evaluation and freshness

```promql
# Rule evaluation failures, using metrics present in your running version.
increase(prometheus_rule_evaluation_failures_total[15m])

# Missed rule group iterations.
increase(prometheus_rule_group_iterations_missed_total[15m])

# Group evaluation duration relative to interval.
100 *
prometheus_rule_group_last_duration_seconds
/
clamp_min(prometheus_rule_group_interval_seconds, 0.001)

# Check whether a recording output produces fresh samples.
time() - timestamp(job:demo_requests:rate5m)
```

**Explanation:** a rule group's health flag can stay green even when its expression returns an empty vector due to missing input; always check **output presence**. If the evaluation-failure metric itself vanishes, the dashboard must show Unknown rather than zero.

## 37. Testing Alertmanager delivery end-to-end

Exercise `DemoCheckoutHighErrorRatio` after injecting synthetic errors:

```text
Demo exporter emits 20% errors
  -> Prometheus recording ratio > 5%
  -> Alert pending for 2m
  -> Prometheus ALERTS{alertstate="firing"}
  -> Alertmanager receives alert
  -> Route lab-webhook
  -> HTTP 2xx + sanitized webhook log
```

### Evidence to capture

1. Error ratio before/after changing `FAIL_EVERY`, with UTC timestamps.
2. `ALERTS`/`/api/v1/alerts` showing pending/firing transitions per `for`.
3. Alertmanager UI/route matched the receiver with no silences/inhibitions blocking it.
4. Test webhook logs showing `alertname` + `firing`/`resolved`, without raw secrets.
5. Delay from alert firing to webhook receipt within test budget.

**Never equate a test webhook ACK with an acknowledged on-call page.** Production must verify real channels/receivers per policy, without triggering real production paging during a drill.

## 38. No Data for a missing metric is also a mandatory test

Simulate renaming `demo_requests_total` to `demo_ops_total` **in the lab** while `/metrics` keeps returning HTTP 200 and `up=1`. Then:

1. The `up` panel remains green.
2. Recording rules built on `demo_requests_total` return an empty vector.
3. The error-ratio panel loses data and should display No Data in Grafana.
4. The error-ratio alert stops firing due to an empty vector; this does not mean the application is healthy.
5. A metric-contract/presence alert must report the missing metric family.

Approve the dashboard only after the learner demonstrates **this condition is never shown as 0% errors / Healthy**.

## 39. Backup freshness panels require independent metrics or manifests

You cannot trust a “backup process exited 0” signal if snapshots never transferred or restores fail. Expose **verified outcomes** from a dedicated backup job, for example:

```text
monitoring_backup_last_verified_timestamp_seconds{
  cluster="lab-hcm",backup_type="tsdb"
} 1796550000

monitoring_backup_restore_test_success{
  cluster="lab-hcm",backup_type="tsdb"
} 1
```

These metrics represent a **custom contract emitted by a backup controller/exporter**, **not built-in Prometheus metrics**. Never hardcode fixed timestamps in production; update them from actual verify/restore runs. If the backup controller loses its series, freshness queries return empty; pair with an independent presence check.

### Query

```promql
time() - monitoring_backup_last_verified_timestamp_seconds{
  backup_type="tsdb"
}

monitoring_backup_restore_test_success{backup_type="tsdb"}
```

Never substitute a “snapshot created” timestamp for “backup verified” before transfer and restore checks finish.

## 40. Quantitative definition of dashboard DONE

A reviewer can mark DONE when:

- Datasource connections are properly scoped with read-only access and no admin token.
- Every PromQL panel has a metric contract, unit, threshold, owner, and runbook link.
- All six dashboard rows match the catalog and implement **No Data** handling.
- Dashboard variables never mix tenants/HA replicas or filter on missing external labels.
- Normal, high-error, down, missing, and stale fault cases have expected panel states.
- An out-of-band watchdog is **documented or actually deployed** per exercise scope.
- Alert pipeline and webhook tests have receipt evidence.
- Query CPU and refresh intervals are bounded to avoid self-induced overload.
- Dashboard JSON has been **re-exported from the live Grafana version** and committed to source control.

Never sign off solely on a single screenshot: it captures one instant in time and fails to prove state transitions during faults.

## 41. Selecting the capstone backup strategy before touching data

This capstone uses a Prometheus TSDB snapshot **with head included** via the lab API, then copies it to **another volume/backup store**. Where the Admin API is disallowed, choose a **cold backup after gracefully stopping** the lab Prometheus or a CSI snapshot verified by a restore drill.

| Option | When to use | Risks / limitations |
| --- | --- | --- |
| Prometheus TSDB snapshot | Need a consistent TSDB snapshot while running | Admin API is powerful; snapshot starts on local data path |
| Snapshot `skip_head=true` | Larger RPO explicitly accepted | Recent uncompacted head samples may be omitted |
| Cold copy after graceful stop | Admin API forbidden and lab downtime allowed | No scraping/alerts while instance is stopped |
| CSI VolumeSnapshot | Kubernetes PVC/CSI supports snapshots | May be crash-consistent only; requires restore test |
| Remote backend | Long-term backend with DR design exists | Does not reconstruct exact local TSDB by default |

Never treat a `snapshots/` directory on the same Docker volume as a **volume-loss backup**. If that volume is deleted, local snapshots disappear too; copy to a different failure domain and test restoration.

## 42. RPO and RTO must be measured on data samples, not snapshot names

- **Target RPO:** at most 5 minutes of historical data loss.
- **Target RTO:** restore queries, scraping, and alerting within 30 minutes.
- **Time source:** consistent UTC across Prometheus, backup host, and restore test.
- **Sample cutoff:** newest recoverable timestamp across representative metric families, not API call timestamp.
- **RTO measurement:** from decision/start of recovery until query/alert/scrape contracts pass, not merely file-copy time.

### Example

```text
14:00  Snapshot request started
14:02  Snapshot completed
14:06  Transfer+checksum verified
14:15  Restore drill completes
14:20  Change applied
14:32  Change fails and incident starts

Pre-change snapshot may be at best ~30m behind failure,
so RPO 5m is NOT proven without a more recent verified source.
```

**Core point:** having a backup and an RPO goal does not mean the RPO goal is met. If the spec requires 5 minutes, learners must measure real gaps or cite tested complementary mechanisms (HA/remote/backup cadence).

## 43. Understanding TSDB layout before copying

```text
/prometheus/
  <ULID-block-A>/
    meta.json
    index
    chunks/
    tombstones
  <ULID-block-B>/
  wal/
  chunks_head/
  snapshots/
    <timestamp-random-name>/
      <blocks...>
```

In Prometheus, compacted blocks store older data while head + WAL hold recent samples and support crash recovery. Storage documentation recommends **snapshots for backups**; copying live data without a snapshot risks missing or corrupting uncompacted state. Never copy actively written WAL/`chunks_head` files and call it a consistent backup. <https://prometheus.io/docs/prometheus/latest/storage/>.

## 44. Enabling Admin API only in an isolated lab to take TSDB snapshots

The Compose template sets `--web.enable-admin-api` on the lab instance with HTTP bound to `127.0.0.1`. This flag is **disabled by default** in Prometheus because Admin APIs also expose data-deletion endpoints; never copy it casually to production.

```bash
# Approved lab localhost only.
curl -fsS -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot?skip_head=false'
```

Typical response:

```json
{
  "status": "success",
  "data": {"name": "20261206T040000Z-abcdef12"}
}
```

Prometheus generates `data.name`; never guess it. The snapshot lives under `<data-dir>/snapshots/<name>`. If the endpoint returns 403/404 due to disabled admin APIs or security policy, **do not bypass or open public routes**; switch to an approved backup strategy.

## 45. `skip_head`: an RPO trade-off that must never be hidden

```bash
# Compare modes in the lab; only when authorized.
curl -fsS -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot?skip_head=true'
```

| Value | Scope | Must disclose |
| --- | --- | --- |
| `false` | Includes head data exportable by the snapshot API | Disk/time overhead and exact sample cutoff |
| `true` | Skips data residing only in uncompacted head | Recent data gap and larger RPO |

Never choose `skip_head=true` solely for speed while claiming a 5-minute RPO. Restore both snapshots **into two fresh directories** and query the newest accessible timestamp to demonstrate the difference.

## 46. Snapshot disk usage and retention limits

In the lab:

```promql
prometheus_tsdb_storage_blocks_bytes
prometheus_tsdb_wal_storage_size_bytes
prometheus_tsdb_head_series
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

Also inspect `df`, Docker named-volume size, and storage backend free space. Snapshot materialization, WAL, compaction, and live block retention increase peak disk demand. **Never delete WAL to make room for a snapshot**; if space runs short, revise the backup plan, expand storage properly, or abort the change.

### Back-of-envelope sizing

Assuming 10,000 samples/s × 7 days × 1.5 bytes/sample ≈ 9.1 GB of compressed block data **excluding overhead**. The 1–2 bytes/sample figure is a documentation rule of thumb, not a storage guarantee; series churn, labels/index, histograms, WAL/head, and snapshots can raise footprint substantially.

## 47. Moving the snapshot to a separate backup volume

Assuming `/mnt/backup-lab` is **genuinely separate storage**, mounted with proper permissions, use the Compose container name:

```bash
# Replace SNAP with data.name from the API response; never overwrite existing backups.
SNAP="20261206T040000Z-abcdef12"
DEST="/mnt/backup-lab/prometheus/$SNAP"

test -d /mnt/backup-lab/prometheus
test ! -e "$DEST"
mkdir -p "$DEST"

# Docker cp from the named volume mounted in the lab Prometheus container.
docker cp \
  "prometheus-capstone-lab:/prometheus/snapshots/$SNAP/." \
  "$DEST/"
```

### Conditions

- `DEST` sits on a separate volume/failure domain, not a folder on the same disk.
- Do not use `docker cp` on live `/prometheus/wal` instead of the snapshot API.
- `docker cp` is not a verified transfer protocol: checksums, manifest, offsite encryption, and restore testing remain mandatory.
- Stage into a **temporary prefix** and publish `BACKUP_VERIFIED` only after verification in real pipelines.
- On Kubernetes without Docker, export via a backup job or CSI controller with equivalent safeguards.

**The command above is a lab example**; large transfers should use resumable/atomic publishing tools, access controls, and policy-compliant checksum verification.

## 48. Hashing contents and building the manifest

On the backup volume:

```bash
cd "/mnt/backup-lab/prometheus/$SNAP"

# Write checksum manifest outside the snapshot tree.
find . -type f -print0 | LC_ALL=C sort -z \
  | xargs -0 -r sha256sum \
  > "/mnt/backup-lab/prometheus/$SNAP.sha256"

# Verify against the transferred copy.
sha256sum -c "/mnt/backup-lab/prometheus/$SNAP.sha256"
```

### Sample JSON manifest

```json
{
  "schema_version": 1,
  "change_id": "LAB-CHANGE-011",
  "source_cluster": "lab-hcm",
  "source_prometheus_version": "<verified-version>",
  "snapshot_name": "20261206T040000Z-abcdef12",
  "snapshot_skip_head": false,
  "off_volume_uri": "<verified-backup-uri>",
  "backup_verified_utc": "<real-utc-time>",
  "checksum_manifest": "<real-sha256>",
  "restore_test_run_id": "<real-test-run-id>",
  "rpo_target_seconds": 300,
  "rto_target_seconds": 1800,
  "state": "PENDING_RESTORE_TEST"
}
```

**Never transition state to `RESTORE_VERIFIED` before restore and query checks pass.** Checksums confirm transferred bytes match their hashes, not that the snapshot holds sufficient samples or starts/queries cleanly. Storing the manifest in the same writable location does not guard against tampering with both hashes and data; production DR may need immutable storage or attestation.

## 49. Protecting secrets and data in backups

Prometheus labels sometimes leak hostnames, tenant paths, or sensitive strings due to poor instrumentation. Therefore:

1. Encrypt backups at rest and in transit.
2. Separate permissions for reading, uploading, deleting, and restoring.
3. Never commit bearer tokens or Grafana/remote-write credentials to Git or public artifacts.
4. Use least-privilege service identities for backup jobs.
5. Enforce retention/legal-hold policies; never arbitrarily purge backups to save cost.
6. Ensure snapshots are not swept up by Compose/Helm lifecycle pruning.
7. If running a lab outside personal hardware, purge synthetic data per policy after sign-off and never copy production labels.

**Having hashes and version control does not replace security.** Native snapshots address data consistency, not access control or durability.

## 50. Restoring **into a new TSDB directory** for acceptance

Never open the original backup directly with a test Prometheus instance: starting the process writes lockfiles, replays WAL, or runs compaction that mutates files. Create a clone:

```bash
# Approved lab and fresh paths only.
BACKUP="/mnt/backup-lab/prometheus/$SNAP"
RESTORE="/mnt/restore-lab/prometheus-$SNAP"

test -d "$BACKUP"
test ! -e "$RESTORE"
mkdir -p "$RESTORE"
cp -a "$BACKUP"/. "$RESTORE"/

# Using promtool compatible with the source TSDB snapshot:
promtool tsdb list "$RESTORE"
```

The snapshot API writes block directories; copy the **contents of the snapshot into the new data root**, rather than nesting `snapshots/` at the wrong directory level. Never splice WAL from a different point in time onto snapshot blocks.

### Preparing an isolated runtime

- Test Prometheus opens its own dedicated data directory with a single writer process.
- Disable `remote_write` configs targeting production backends.
- Configure no real Alertmanager routes and scrape no production targets.
- Use an isolated hostname, port, and lab namespace with restricted egress.
- Set retention large enough so startup compaction does not immediately purge historical blocks.
- Match backup compatibility; never assume a downgraded binary reads newer TSDB formats.

## 51. Restore smoke test: query timestamps inside the snapshot

If a backup ended at 14:00, an instant `up` query at 15:00 returns empty because 14:00 data has exceeded the staleness lookback. That **does not mean the backup is broken**.

```promql
# Evaluate at a timestamp inside the snapshot window.
up{job="demo-checkout"}

rate(demo_requests_total{job="demo-checkout"}[5m])

count_over_time(up{job="demo-checkout"}[1h])
```

Via HTTP API:

```bash
# Replace EVAL_UNIX_SECONDS with an actual timestamp recorded in the manifest.
curl -fsSG 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="demo-checkout"}' \
  --data-urlencode "time=$EVAL_UNIX_SECONDS"
```

Port 19090 is only an example for an **isolated restore instance**; the lesson does not automatically bind a service there. Provision an isolated runtime and network controls ensuring zero outbound writes. Evaluate backup completeness by *min/max recoverable timestamps*, not merely `/-/ready`.

## 52. Measuring RPO and RTO with real observations

Define:

\[
\mathrm{RPO}_{\mathrm{actual}} =
T_{\mathrm{failure}} - T_{\mathrm{latest\ recoverable\ sample}}.
\]

\[
\mathrm{RTO}_{\mathrm{actual}} =
T_{\mathrm{service\ verified}} - T_{\mathrm{recovery\ start}}.
\]

For example, if the failure happened at 14:32 and the newest recoverable sample is 14:01, actual RPO is **31 minutes**, even though the backup job finished at 14:06. If recovery began at 14:35 and dashboards/queries/alerts became verified operational at 15:05, RTO is **30 minutes**.

### Required disclosures

- Compute RPO per critical metric family if they differ; never cherry-pick the best-looking metric.
- RTO covers startup, copying, pod/VM provisioning, WAL replay/TSDB opening, restore query validation, and cutover.
- If the 5m/30m RPO/RTO targets are missed, report **FAIL/WAIVER**; never loosen targets post-hoc to declare PASS.
- If HA or a remote backend meets RPO, claim credit only when coverage, query visibility, and restore paths are **tested**, never assumed.

## 53. Kubernetes CSI VolumeSnapshot as a complementary option

For Prometheus running on a PVC in staging Kubernetes, CSI VolumeSnapshot can be used:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: prometheus-pre-change-lab
  namespace: monitoring-lab
spec:
  volumeSnapshotClassName: csi-lab-snapshotclass
  source:
    persistentVolumeClaimName: prometheus-data-lab
```

**Never copy this YAML onto a live cluster**, as class and PVC names are placeholders. CSI drivers, snapshot controller/CRDs, `VolumeSnapshotClass`, and RBAC must align. `readyToUse=true` does not guarantee application consistency or query readiness; restore into a new PVC and test Prometheus on it.

## 54. Restoring a PVC from VolumeSnapshot: one data source, one writer

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: prometheus-restore-lab
  namespace: monitoring-lab
spec:
  storageClassName: csi-lab-storageclass
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
  dataSource:
    name: prometheus-pre-change-lab
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
```

Storage size must meet the snapshot/provider minimum; **20Gi is only an example**. Never overwrite the PVC of a running Prometheus instance. Storage-level snapshots may be crash-consistent rather than application-consistent; run startup checks, inspect WAL replay, query historical ranges, and record downtime/RPO per driver behavior. Reference: <https://kubernetes.io/docs/concepts/storage/volume-snapshots/>.

## 55. Backup DONE takes more than files and checksums

Reviewers mark D2 pass only when:

1. Change ID, source Prometheus version/digest, UTC snapshot time, and `skip_head` option are recorded.
2. The snapshot has been transferred **outside the source failure domain**.
3. Backup files and manifest checksums verify cleanly.
4. Access controls, encryption, and retention policies are enforced.
5. Restore testing runs on a **fresh data directory/volume with isolated network and config**.
6. Restored Prometheus displays expected blocks/time ranges and returns matching sample queries.
7. Actual RPO and RTO are **measured**, not merely copied from targets.
8. Config/retention rollbacks are not falsely expected to resurrect purged blocks.
9. A rollback plan covers lost PVCs, wrong paths, downgrades, and historical data gaps.
10. Restore evidence links exact backup ID, commit/image version, and reviewer sign-off.

A newly created backup that has not passed a restore drill must stay **`PENDING_VERIFICATION`**, never counted as a proven fallback.

## 56. A diagnostic dossier is not a folder of dashboard screenshots

A **diagnostic dossier** documents how a team moves from symptoms to root cause using evidence. It is not a one-line “incident fixed” note or a raw dump of container logs.

### Minimum fields

| Field | Question answered |
| --- | --- |
| `incident_id` | Which incident, linked to which change/PR? |
| `start/end UTC` | When did it start, and how long did impact last? |
| `scope` | Which cluster, job, service, replicas, dashboards, and tenants? |
| `symptoms` | What did users/on-call observe, and which metrics measured it? |
| `baseline` | What did healthy pre-fault behavior look like? |
| `hypotheses` | What candidate causes existed, and how were alternatives falsified? |
| `evidence` | Queries, HTTP APIs, config hashes, logs, timestamps, affected labels |
| `root cause` | Underlying failure mechanism, not merely the surface symptom |
| `mitigation` | Actions taken, approver, and rollback side effects |
| `verification` | How data, queries, and alerts were proven recovered |
| `prevention` | Tests, alerts, process improvements, and follow-up owners |

**Strict rule:** every claim must cite an observation with source/UTC timestamp and confidence boundary; if root cause remains unproven, mark **`UNCONFIRMED`** rather than fabricating one.

## 57. Diagnostic dossier template for the capstone

```markdown
# Diagnostic Dossier — INC-LAB-011

## Summary
- Severity:
- Start UTC / End UTC:
- Service / Cluster / Job / Tenant:
- User impact:
- Monitoring impact:

## Baseline and change context
- Known-good timeframe:
- Git commit / image digest / deploy ID:
- Expected targets and metric families:
- Prometheus/Alertmanager/Grafana versions:

## Symptoms and timeline
| UTC | Observation | Source/Query | Confidence |
| --- | --- | --- | --- |

## Hypothesis table
| Candidate cause | Predicted signals | Test | Outcome |
| --- | --- | --- | --- |

## Root cause and contributing factors
- Trigger:
- Mechanism:
- Why existing controls did not stop it:

## Mitigation and recovery
- Action / Owner / Approval:
- Before and after metrics:
- Remaining data gaps / RPO:

## Verification
- Dashboard state:
- API query:
- Alert route / webhook ACK:
- Backup or restore impact:

## Follow-ups
- Prevention item / Owner / Deadline:
- Regression test / Link:
- Review approval:
```

This is a **template to copy into your lab repository**; never populate it with guesses or example timestamps from the lesson text.

## 58. Evidence catalog: sourcing proof from the right layer

| Layer | Usable sources | Limitations |
| --- | --- | --- |
| App | Exporter metrics, app logs, traces if any | Missing logs / clock skew |
| Discovery | `/service-discovery` / `/api/v1/targets` | Affected by broken SD/config itself |
| PromQL | `/api/v1/query`, `query_range` | Bad selectors/ranges/steps can yield empty results |
| Rules | `/api/v1/rules`, rule group self-metrics | Does not prove Alertmanager delivery |
| TSDB | Head series, append rate, WAL/blocks, TSDB status | Does not directly describe business symptoms |
| Alertmanager | UI, route config, notification metrics | Send attempt != receiver ACK |
| Grafana | Query Inspector, dashboard JSON/UID | Screenshots may display cached/stale data |
| Backup | Snapshot API result, offsite manifest, hashes, restore query | File exists / hash pass != restore pass |
| GitOps | Commit SHA, rendered manifests, image digest, change ID | Checked-in code != observed runtime |
| Watchdog | Independent probes/notifications | Shares failure domain if poorly placed |

### Rule of thumb

When Grafana shows No Data, query the **Prometheus API directly** before blaming the exporter. When Prometheus reports Remote Write sent, query the **remote backend** before assuming data arrived. When snapshot returns 200, run a **restore query** before calling the backup healthy.

## 59. Collecting API evidence safely with timestamps

In the lab:

```bash
# Returns runtime details that may include topology;
# store sanitized output in a controlled evidence repository.
curl -fsS http://127.0.0.1:9090/api/v1/status/buildinfo

curl -fsSG http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=up{job="demo-checkout"}'

curl -fsSG http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=job:demo_errors:ratio5m'

curl -fsS http://127.0.0.1:9090/api/v1/targets
curl -fsS http://127.0.0.1:9090/api/v1/rules
```

HTTP 200 with `data.result: []` does not mean the query found metrics. The dossier must record **selector, evaluation time, result type, series count, sample timestamps, and warnings/errors**, not just HTTP status.

### Time ranges

When comparing before and after, pin identical UTC timestamps and match query `step` to the scrape interval. Never rely solely on an auto-downsampled Grafana chart to establish a 15s-resolution data gap.

## 60. Hypothesis matrix for a No Data dashboard

Suppose the checkout panel displays No Data while Prometheus `/-/ready` returns 200:

| Hypothesis | Prediction | Test | How to falsify |
| --- | --- | --- | --- |
| Exporter dead | `up=0`, HTTP scrape error | `/targets` and `up` | `up=1` and family exists |
| Target dropped by SD | No `up` series | Expected inventory `unless` | Target still discovered |
| Metric renamed | `up=1`, old family empty | Scoped `{__name__=~"demo_.*"}` | Old family still present |
| Rules not evaluating | Source present, recording missing | `/rules`, group failures/duration | Recording output fresh |
| Bad Grafana filter | Direct PromQL has data | Query Inspector / datasource UID | Grafana query matches direct query |
| TSDB time/retention | History missing by range | Query pinned UTC windows, blocks | Restored data covers window |
| Wrong remote tenant | Local data present, remote empty | Write/read tenant identities | Same tenant, receiver query OK |

**Never run an unrestricted `{__name__=~".*"}` wildcard across a high-cardinality production TSDB** to hunt for metrics. Use a narrow prefix, `/api/v1/label/__name__/values` with proper bounds/limits, or authorized read-only TSDB status views.

## 61. Distinguishing correlation, contributing factor, and root cause

Suppose after a deployment the error ratio spikes and the exporter restarts:

- **Symptom:** high error ratio, p95 climbs.
- **Correlation:** coincided with applying a config change.
- **Hypothesis:** the rollout caused the exporter loop to return errors.
- **Evidence:** `FAIL_EVERY` changed from 50 to 5, error rate rose, rollback restored baseline, and zero target scrape failures occurred.
- **Root cause in the lab:** synthetic error config was changed; Prometheus TSDB was not corrupted.
- **Contributing factor:** alert thresholds, notification routes, or test receivers were missing or untested.

Never label “high CPU” the root cause when high CPU is a symptom of a retry storm. State the **causal mechanism** and the checks run to falsify competing explanations.

## 62. Self-monitoring Prometheus needs an external path when main dies

```text
Bad:
  Main Prometheus -> self scrape -> its own alert rule
  Process crashes -> no evaluator, no alert

Better:
  Independent monitor/watchdog -> main probe
  Independent notification route -> test receiver/on-call
```

If both main and the watchdog share one machine in the lab, record **shared failure domain** in the dossier and do not mark production-grade independent alerting PASS. In production, the watchdog can be another Prometheus instance, an external probe/uptime service, or provider platform monitoring.

## 63. Data lost to retention vs. a broken Grafana query

A historical No Data panel splits into two branches:

1. **Data actually purged:** blocks exceeded retention, and direct `query_range` at the old timestamp also returns nothing; a verified backup restore can recover history.
2. **Data intact, read path broken:** direct Prometheus queries over the exact window return samples; Grafana's datasource, tenant, labels, timezone, or step is wrong.

### How to record in the dossier

```text
Evidence A: old sample at 10:00Z returned by direct API? yes/no
Evidence B: block ULID time range includes 10:00Z? yes/no
Evidence C: restore instance returns same historical series? yes/no
Evidence D: Grafana datasource/selector/time range matches? yes/no

Conclusion: DATA_LOSS / QUERY_PATH / INCONCLUSIVE
```

Never trigger a TSDB restore against live storage when the root cause is merely a wrong Grafana selector.

## 64. Diagnostic dossier for rising TSDB cardinality

Measurements:

```promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])

rate(prometheus_tsdb_head_series_removed_total[5m])

process_resident_memory_bytes{job="prometheus"}
```

### Verifiable conclusion

If a deployment introduces a `request_id` label and active series plus series creation rate jump sharply while request rate stays flat, that is **label cardinality explosion**. If samples/s climbs steadily while active series stay flat, check for shortened scrape intervals or higher traffic.

The dossier must include: before/after deploy hashes, metric name/label contracts, measured series delta, RSS/CPU/query impact, remediation (drop/allowlist at the instrumentation source), and a regression test.

## 65. An incident dossier must close with post-fix verification checks

```text
Pre-fix:
  demo error ratio    = 20%
  target up           = 1
  rule firing         = 1
  webhook ACK         = yes

Action:
  restore FAIL_EVERY from 5 to 50 in lab

Post-fix:
  error ratio settles near 2% after rate window
  target up           = 1
  alert resolves      = yes
  p95 returns to normal
  no TSDB backup/data gap
```

**Numbers are illustrative targets**, not proof from an actual run. If an alert has not resolved yet due to `for`, query window lag, or notification interval, document the exact mechanism rather than faking a pass.

### Definition of D3 DONE

A reviewer can reproduce the dossier using the exact commit/UTC range, distinguish hypotheses from observed evidence, find zero leaked secrets, review a clear recovery/rollback decision, and verify follow-up owners and documented open limitations.

## 66. Runbook A — Target down or vanished from discovery?

**Symptom:** Checkout dashboard shows No Data or `up=0`.

1. Record `job,instance,service` and the UTC failure timestamp.
2. Query `up{job="demo-checkout"}` directly on main Prometheus.
3. If `up=0`, inspect `/targets` for the last scrape error, port, TLS, or connectivity failure.
4. If the `up` series is gone, compare `monitoring_expected_target unless on(job,instance) up`.
5. Check configs, ServiceMonitors, SD selectors, static targets, and relabel history.
6. Check exporter logs, process readiness, and network path — not just Grafana.
7. If the exporter still returns 200 yet the metric family is missing, inspect instrumentation renames or metric relabeling.
8. Never patch around it with `or vector(0)`, which masks missing data.
9. After fixing, verify `up=1`, expected metric families present, and fresh sample timestamps.
10. Save before/after queries, config revision, error logs, and hypothesis outcomes.

### Conclusion to record

**DOWN:** target stays discovered yet scrapes fail. **MISSING:** expected target no longer has a series. **NO DATA:** could be neither; check Grafana queries, rules, or metric families.

## 67. Runbook B — Synthetic error ratio spikes; pinpoint the trigger change

**Symptom:** Error ratio exceeds 5%, webhook receives the alert.

1. Capture request rate and error ratio before and after over matching time ranges.
2. Check `up` to rule out scrape failures.
3. Inspect `demo_requests_total{code="500"}` and counter rates.
4. Compare histogram p95 and sample/traffic volume.
5. Correlate deploy / `FAIL_EVERY` change annotations on the UTC timeline.
6. Never infer root cause purely from two events happening around the same time.
7. In the lab, revert `FAIL_EVERY` to baseline with approval.
8. Watch the 5m rate window: error ratio declines **gradually**, not instantaneously back to 2%.
9. Confirm the alert resolves and the webhook receives the resolved event.
10. Document causal mechanism, impact, evidence, and regression test in the dossier.

**Expected resolution here:** synthetic error injection is the root cause when config and before/after metrics match; Prometheus TSDB is intact.

## 68. Runbook C — `up=1` yet event timestamp is stale

**Symptom:** App exporter remains scrapeable, yet business events stop advancing.

```promql
time() - timestamp(demo_last_event_timestamp_seconds)
time() - demo_last_event_timestamp_seconds
```

1. If sample age stays small while event age climbs, exposition is alive but processing logic may be stuck.
2. Inspect process/worker logs and inbound business workload.
3. Check whether the exporter caches stale values while still returning HTTP 200.
4. If both queries return empty, pivot back to target/series presence diagnostics.
5. Check source clock/NTP if event timestamps lie in the future or yield negative ages.
6. Never extend dashboard lookback just to make event age look “green”.
7. After remediation, confirm the event timestamp updates and age drops.
8. Record both ages, workload state, and application root cause in the dossier.

**Key lesson:** sample freshness and business-event freshness measure two independent properties; dashboards need both.

## 69. Runbook D — Grafana shows No Data while Prometheus API has series

**Symptom:** Grafana panel is empty while direct queries on Prometheus return samples.

1. Check Grafana datasource UID `prometheus-lab` and internal URL `http://prometheus:9090`.
2. Open Query Inspector and record expression, HTTP status, step, and time range.
3. Compare the panel query against a direct query at the **same UTC timestamp**.
4. Check `job`/`instance`/`service` variables and multi-value regex formatting.
5. Check whether a local-datasource panel mistakenly filters on `cluster` (external labels only).
6. Check Grafana API permissions, datasource auth, TLS, and tenant headers.
7. Inspect caching, refresh settings, `Min step`, and windows too short for `rate`.
8. If returning 401/403/502/504, debug gateway/network issues before rewriting PromQL.
9. After fixing, verify panel samples match the direct API and No Data mapping remains accurate.
10. Save screenshots, dashboard JSON hash, Query Inspector output, and before/after states.

**Never restore a TSDB when data is already intact in Prometheus API.** Fix the read path without touching stored data.

## 70. Runbook E — Missing recording rules or slow rule evaluation

**Symptom:** `job:demo_requests:rate5m` lacks samples or Grafana recording panels go stale.

1. Verify raw `demo_requests_total` has data and enough points across 5m.
2. Inspect `/api/v1/rules`: group loaded, health, and last evaluation.
3. Check `prometheus_config_last_reload_successful` after deploy.
4. Check `prometheus_rule_evaluation_failures_total`, missed iterations, and last duration.
5. Validate PromQL syntax, label aggregations, and counter reset handling.
6. Compare evaluation interval against last evaluation duration, CPU, and TSDB query load.
7. If a recording metric vanishes due to empty vectors, do not call healthy rule engine status “healthy data”.
8. Never merely raise `evaluation_interval` to hide costly queries; optimize expensive joins/series.
9. Re-run `promtool check rules` and `test rules` on the matching version in CI.
10. After fixing, verify fresh output series and working dashboards/alerts.

**Record:** before/after expressions, group identity, evaluation metrics, CI run SHA, and any data gap caused by missing rules.

## 71. Runbook F — Alert firing yet webhook receives nothing

**Symptom:** `ALERTS{alertstate="firing"}` contains the series, while `docker compose logs lab-webhook` shows no receipt.

1. Inspect actual firing labels (`severity,team,job,service`).
2. Check Prometheus `alerting.alertmanagers` and network connectivity to `alertmanager:9093`.
3. Verify whether the Alertmanager UI received the alert identity.
4. Check the route tree, receiver name, silences/inhibitions, and `group_wait`.
5. Verify webhook URL `http://lab-webhook:8000/alerts`, container DNS, and networking.
6. Check Alertmanager notification failure counters/logs for your version.
7. Check the test sink process, HTTP status, handler path, and body-size limit.
8. Never claim “alert delivered” from Prometheus firing state alone.
9. After fixing, trigger a synthetic alert or authorized canary and verify webhook 2xx/receipt.
10. Record alert ID, route, receiver ACK time, failures, and corrective action.

**If main Prometheus dies completely**, rules have no evaluator; a watchdog external to main is mandatory. If Alertmanager and the webhook share a failure domain, note that test boundary.

## 72. Runbook G — TSDB series/RSS growing and disk nearing full

**Symptom:** `prometheus_tsdb_head_series` and process RSS climb rapidly, and snapshots threaten to fill the volume.

1. Record before/after series counts, created/removed rates, and samples appended/s.
2. Check recent deploys for dynamic labels like `request_id`, URL paths, or tenant IDs.
3. Inspect read-only TSDB status/cardinality pages supported by your version.
4. Distinguish rising sample rate from rising **active series count**.
5. Check WAL, head, blocks, snapshot directories, and actual filesystem free space.
6. Check compaction errors, CPU throttling, OOMKills, and query p95 latency.
7. Under emergency pressure, protect verified backups before destructive actions.
8. Fix metric label contracts, SDK views, or metric relabeling via change review.
9. Never delete WAL or old blocks manually to force recovery.
10. After fixing, track series churn, RSS, compaction, disk trends, data freshness, and gaps.

**Do not** merely lengthen dashboard refresh intervals to mask a cardinality spike; ingestion/TSDB load is separate from query refresh cost.

## 73. Runbook H — TSDB snapshot API succeeds yet backup fails acceptance

**Symptom:** `POST /admin/tsdb/snapshot` returns success, yet the reviewer rejects the backup.

1. Record exact `snapshot data.name` from the API response.
2. Verify `skip_head`/RPO target and source version.
3. Confirm the snapshot tree is non-empty and free disk space stays sufficient.
4. Copy the snapshot to storage **outside Prometheus's volume**.
5. Verify hashes, file counts/sizes, access rights, and encryption.
6. Write the manifest with checksums, creation UTC, and backup URI.
7. Clone the backup into a fresh data directory/volume.
8. Launch an **isolated restore Prometheus**, inspect blocks, and query historical samples.
9. Compute newest recoverable sample, actual RPO, and measured RTO.
10. Only now mark `BACKUP_VERIFIED`; otherwise leave as `PENDING/FAILED`.

**A snapshot on the same PVC does not survive losing the PVC.** Never offer `curl 200` or SHA-256 verification alone as sufficient evidence.

## 74. Runbook I — Storage rolled back yet historical data is gone

**Symptom:** after shortening retention or switching PVCs/TSDB paths, Prometheus is Ready yet historical queries return nothing.

1. Leave the current PVC intact so new incoming samples are preserved.
2. Inspect TSDB path, volume mounts, permissions, and oldest block timestamps.
3. Check retention time/size settings and whether blocks were already purged.
4. If it was purely a wrong mount, revert to the **preserved old volume**, ensuring a single writer.
5. If blocks were already deleted, reverting YAML will not resurrect history.
6. Restore a pre-change verified snapshot into an **isolated historical instance**.
7. Never casually mix blocks/WAL from two points in time inside a live TSDB.
8. Build a unified read path if infrastructure supports it, checking dedup/overlap.
9. Measure RPO and any failback sample gap; never promise zero loss.
10. Record the data gap, change decision, and policy fix in the diagnostic dossier.

**Config rollback, failing back to an old PVC, and snapshot restore are three distinct actions**, each carrying its own RPO and consequences.

## 75. Runbook J — Remote Write queue lag or remote query missing metrics

**Applies only when the capstone configures the optional receiver.**

1. Confirm samples exist locally in Prometheus with the expected family, labels, and timestamps.
2. Check each remote destination/replica individually rather than aggregating all queues.
3. Inspect `prometheus_remote_storage_samples_pending` and highest-sent timestamp age.
4. Compare samples in/s, sent/s, and retried/failed/dropped rates for your version.
5. Verify `write_relabel_configs` and `external_labels` are not filtering or altering identity.
6. For DNS/TLS/auth timeouts, inspect sender egress, proxies, and tenant configs.
7. For 429/5xx responses, inspect receiver quotas, ingesters, and request paths instead of blindly increasing shards.
8. If HTTP 2xx succeeds yet remote queries return empty, verify tenant headers, indexing/cache lag, and query labels.
9. Use a timestamped remote canary to measure query visibility rather than relying solely on HTTP ACKs.
10. Document risks of WAL truncation, `sample_age_limit`, partial writes, and data gaps.

### When does a backlog drain?

Let `λ` be incoming samples/s and `μ` be accepted send rate/s. Only while `μ > λ` holds sustainably does a backlog drain; drain time approximates `B/(μ−λ)` where `B` is total remaining backlog, which **does not automatically equal a single `samples_pending` gauge**. If the receiver chronically lacks capacity, adding queue shards will not fix the root bottleneck.

## 76. Lab A — Launching the stack, verifying baseline data, and committing baseline

**Goal:** every lab component is healthy, the exporter emits accurate metrics, rules receive input, and Grafana reads Prometheus.

### Preparation

1. Pin Docker images and `prometheus-client==0.26.0` (or an approved compatible pinned version).
2. Create the Grafana admin password file via the lab secret mechanism and gitignore it.
3. Run `docker compose config` to validate variable interpolation and mount paths.
4. Run `promtool`/`amtool` of the **exact runtime version** to verify rules/configs.
5. Run `docker compose up -d`; never expose ports to the public Internet.

### Verification commands

```bash
docker compose ps

curl -fsS http://127.0.0.1:9090/-/ready
curl -fsSG http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=up{job="demo-checkout"}'
curl -fsSG http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=demo_requests_total{code="200"}'
```

### Acceptance criteria

| Criterion | Expected |
| --- | --- |
| Prometheus Ready | 200/Ready |
| Main & checkout targets | `up=1` |
| Synthetic counters | Values climb over successive cycles |
| Histogram | `_bucket`, `_sum`, `_count` present |
| Recording rules | Produce rates/ratios after warm-up |
| Alertmanager/UI | Config valid, test webhook reachable |
| Grafana | Valid datasource UID, panel queries return samples |

**Do not expect p95 or error rate in the very first second.** `rate[5m]` needs at least two samples and sufficient evaluation time. If a target shows `up=0`, debug Docker networking and internal service names before editing the dashboard.

### Evidence to submit

Baseline JSON or sanitized screenshots with UTC timestamps, image digests, Git SHA, metric query outputs showing series labels, and target inventory counts.

## 77. Lab B — Building the six-row dashboard and verifying rendered values

**Goal:** complete D1 by expanding the three-panel starter JSON into the **six-row** catalog (Sections 23–24) without hiding No Data.

### Steps

1. Import/provision classic JSON compatible with your pinned Grafana version.
2. Verify datasource UID `prometheus-lab` and 30s refresh.
3. Add Stat panels for main availability, checkout availability, and missing expected targets.
4. Add Time series panels for throughput, error ratio, p95, and event age.
5. Add a table for targets, scrape status, duration, and samples scraped.
6. Add the TSDB head/RSS/append/disk/compaction row.
7. Add the rules/alerts/Alertmanager row.
8. Add the backup verification / optional remote row, marked N/A clearly if unconfigured.
9. Set units: req/s, %, seconds, bytes, series count.
10. Add links to runbooks, Query Inspector, and deploy/incident annotations.
11. Test `All`/multi-value dropdown variables to prevent fan-out.
12. Export the updated JSON back into source control.

### Proving accurate behavior

| Fault test | Error panel | Scrape panel | Overall |
| --- | --- | --- | --- |
| Baseline | ~2% | Up | Healthy |
| High errors | >5% | Up | Degraded |
| Exporter stop | No Data after staleness | Down | Unavailable |
| Job removed | No Data | Missing inventory | Unavailable |
| Prometheus main down | Datasource error | External watchdog down | Monitoring outage |

### Acceptance criteria

The dashboard never shows Healthy when data sources vanish; Grafana provisioning is the reviewed source; p95/API queries do not overload Prometheus; every panel has a documented query and owner.

## 78. Lab C — Target down and target missing drills

**Only in an authorized Compose/lab namespace.** Ensure watchdog/evidence remains available when the demo exporter stops.

### Branch A: Down

1. Record UTC `T0` and query `up{job="demo-checkout"}==1`.
2. Execute against the **lab stack**: `docker compose stop demo-checkout`.
3. Confirm the target remains discovered by Prometheus as a static target.
4. After the next scrape, `up=0` and `DemoCheckoutTargetDown` transitions pending → firing per `for`.
5. Confirm `monitoring_expected_target unless on(job,instance) up` returns empty.
6. Restart the lab exporter and verify `up=1` and alert resolution.

### Branch B: Missing

1. In a **separate lab Git commit**, remove job `demo-checkout` from Prometheus config while keeping the expected inventory rule.
2. Validate config and restart **only lab Prometheus** per procedure, preserving the Docker volume.
3. After staleness/lookback, `up{job="demo-checkout"}` has no series left.
4. Expected inventory `unless` returns the missing target; `DemoCheckoutTargetMissing` fires after `for`.
5. Revert the lab config and verify the target returns.

**Never execute this fault injection against production.** Before stopping lab Prometheus, note which self-evaluated alerts go dark during the restart.

### Answer

`up=0` means the target is in the scrape pool but failing. Missing `up` means either a missing target or a non-matching selector; only a trustworthy expected inventory proves missingness. Both differ from a metric family disappearing while `up=1`.

## 79. Lab D — Error ratio, histogram p95, and alert delivery drill

**Goal:** demonstrate D1 and part of D3 via correlation + evidence.

### Baseline

The exporter injects 1 error per 50 ops (~2% long-run rate); record baseline ratio, throughput, p95, and labels.

### Fault

1. Set `FAIL_EVERY` to 5 **in the lab** via source-of-truth config.
2. Restart/recreate only the demo exporter via lab Compose.
3. Observe that the `demo_requests_total` Counter reset is handled cleanly.
4. Watch `rate[5m]` and the recording ratio climb gradually across the 5m window.
5. Verify error ratio > 5% alongside throughput > 0.1 ops/s.
6. After `for: 2m` continuously true, the alert fires.
7. Verify Alertmanager routing and test webhook receipt.
8. Revert `FAIL_EVERY=50`, wait for the ratio to drop and the alert to resolve.
9. Record before–during–after UTC timestamps, counters, ratio, p95, and notifications.

### Mandatory points to explain

- Counter resets on restart are handled by `rate`, never turning request volume negative.
- Error ratio does not jump instantaneously after env updates due to the 5m rolling window.
- Histogram p95 is bucket-interpolated, not an exact raw-sample quantile.
- Alert firing and webhook receipt are two independent checks.

### Result

Learners submit a **complete diagnostic dossier** containing 2–3 hypotheses, falsification tests, and an evidence-backed root cause — never just a screenshot of a red alert.

## 80. Lab E — Metric family vanishes while `up=1`

**Goal:** distinguish instrumentation/data-contract failure from scrape availability.

### Scenario

The lab exporter continues returning HTTP 200 on `/metrics`, while instrumentation code changes:

```text
Before: demo_requests_total
After:  demo_ops_total
```

### Experiment

1. Baseline: `up=1`, `demo_requests_total` has series, recording ratio returns samples.
2. Make a **lab** code commit renaming the metric and restart the exporter.
3. Wait for Prometheus staleness handling.
4. Query `up`, old metric, new metric, and `job:demo_requests:rate5m`.
5. Inspect `/rules`/rule group health and output freshness separately.
6. Confirm the Grafana ratio panel displays No Data, **never 0%**.
7. Design a metric-contract/presence check:

```promql
absent(demo_requests_total{job="demo-checkout"})
```

8. Revert the lab change; verify the metric family and recording output recover.
9. Record labelsets and sample timestamps, not merely boolean presence.

### Answer

`up=1` can coexist with a **missing SLI metric family** caused by instrumentation bugs, contract breaks, or drop filters. `absent(...)` triggers only when the entire selector returns empty, so it cannot catch a single missing instance while another instance still emits that series.

## 81. Lab F — Snapshot, off-volume checksums, and manifest

**Goal:** advance D2 to byte-verified backup status, **without yet** claiming restore verification.

### Procedure

1. Preflight check: Admin API enabled only in sandbox, port 9090 bound to loopback.
2. Record source Prometheus version/digest, data path, retention, and baseline time range.
3. Record free disk/PVC headroom before taking the snapshot.
4. POST `/api/v1/admin/tsdb/snapshot?skip_head=false`.
5. Parse `data.name` and verify the resulting snapshot directory.
6. Copy the snapshot to `/mnt/backup-lab` on separate media.
7. Compute SHA-256 checksums across all regular files and verify after copy.
8. Verify backup URI, permissions, encryption, and retention policy.
9. Write `backup-manifest.json` in state `PENDING_RESTORE_TEST`.
10. Keep the local snapshot until the external copy passes policy verification.

### Negative test

Copy a **separate test clone**, flip one byte inside it, and verify `sha256sum -c` reports a mismatch. Never modify the original immutable backup.

### Acceptance criteria

The manifest records source version, snapshot name, `skip_head`, creation UTC, off-volume URI, checksums, and responsible owner. **Never mark restore PASS** solely because the snapshot API and checksums passed.

## 82. Lab G — Restore drill and measuring RPO/RTO

**Staging/lab only**, using a distinct data directory/volume from the original.

### Sequence

1. Create a fresh restore directory, confirming it did not pre-exist and is not a live path.
2. Copy the verified snapshot from backup (never mount the backup source directly).
3. Run `promtool tsdb list` on the clone with a compatible binary.
4. Launch an isolated restore Prometheus instance **with zero remote write, outbound alerts, or production scrapes**.
5. Query fixed UTC windows before the snapshot: 10m, 1h, 24h, or windows actually holding data.
6. Verify metric names, labelsets, sample timestamps, and sample counts.
7. Measure the newest recoverable sample timestamp for critical series.
8. Compute RPO between simulated failure time and newest recoverable sample.
9. Measure RTO until API/query and required functionality pass validation.
10. Write the restore-test report and flip manifest state to `RESTORE_VERIFIED` **if and only if** all gates pass.

### Worked calculation

```text
Failure simulated: 14:32 UTC
Newest recoverable sample: 14:01 UTC
Restore started: 14:35 UTC
Restore query verified: 15:04 UTC
```

**Answer:** RPO is 31 minutes; RTO from recovery start to verification is 29 minutes. The 5-minute RPO target **FAILS**, while the 30-minute RTO target can PASS if all required checks finish. Never alter timestamps to make numbers pass.

### If RPO fails

Propose additional backup cadence, HA, or remote-backend architecture, and re-rehearse. Never claim “zero data loss” merely because the restored Prometheus reports Ready.

## 83. Lab H — Closing the diagnostic dossier, rollback, and presenting results

**Goal:** tie D1, D2, and D3 into one cohesive change story.

### Final scenario

```text
12:00 Baseline checkout + Prometheus healthy
12:10 Approved lab change: synthetic failure rate rises
12:14 Dashboard detects error ratio and alert fires
12:15 Test webhook receives notification
12:18 Operator rolls back demo exporter change
12:23 Error ratio returns to accepted baseline
12:25 Backup snapshot is created and transferred
12:31 Off-volume hashes verified
12:45 Isolated restore drill passes (or records RPO gap)
12:50 Diagnostic dossier reviewed
```

**These timestamps are hypothetical only.** In real submissions, record actual measured timestamps.

### Submission package

1. Complete dashboard link/JSON with owner and version.
2. Catalog of PromQL panels, units, No Data policies, and expected metrics.
3. Rules YAML + `promtool`/`amtool` validation logs and test fixtures.
4. Alertmanager test webhook ACK logs (sanitized).
5. Backup manifest, SHA-256 checksums, backup storage identity, and restore report.
6. Actual measured RPO/RTO (or explicit fail disclosure).
7. Incident dossier with hypotheses, before/after data, root cause, and UTC timeline.
8. Rollback plan and outcome, including any data gaps.
9. Risk assessment / remaining limitations (single-host lab, security).
10. Reviewer sign-off pinned to exact commit/artifact.

### Defense review questions

- If main Prometheus dies, which alert still works?
- If Grafana shows empty panels while the PromQL API returns samples, where is the fault?
- If a snapshot on the same PVC is deleted, does any restore copy exist outside the failure domain?
- If RPO fails while RTO passes, can recovery be declared fully successful?
- If Remote Write pending drops to 0, does that prove no data was dropped?

**General answer:** rely on independent verification sources, layered evidence, and transparent disclosure of unmet gates. A “green dashboard” or “Pod Running” never suffices to close an incident.

## 84. Self-assessment exercises (30 Q&A)

### Exercise 1 — What are the three capstone deliverables?

**Answer:** A Grafana dashboard accurately rendering data and No Data; a TSDB backup with off-volume transfer, checksums, restore drill, and measured RPO/RTO; and a diagnostic dossier with timeline, hypotheses, evidence, root cause, and verification.

### Exercise 2 — Does `up{job="demo-checkout"}=1` prove healthy app SLIs?

**Answer:** No. An exporter can serve HTTP 200 metrics while error ratio is high or business events are stale; separate SLIs and event freshness checks are required.

### Exercise 3 — How does target `up=0` differ from a missing `up` series?

**Answer:** `up=0` means the target stays present in the scrape pool yet fails; missing `up` results from discovery removal, selectors, or staleness and needs an expected inventory to confirm absence.

### Exercise 4 — Does `absent(up{job="demo-checkout"})` catch a single missing target?

**Answer:** No. It triggers only when the entire selector returns empty. Catching one missing target among many requires independent expected identities and `unless on(...)`.

### Exercise 5 — Why is an expected inventory generated from the same broken SD insufficient?

**Answer:** Both expected and actual series vanish together, keeping the missing-target alert silent. Expected inventory should come from an independent source of truth with freshness checks and an owner.

### Exercise 6 — Are Grafana error ratio “0%” and No Data the same?

**Answer:** No. `0%` is a valid observed value, whereas No Data means missing vectors or query errors. `or vector(0)` creates false-green panels.

### Exercise 7 — How do `time()-timestamp(metric)` and `time()-metric_value` differ?

**Answer:** The first measures scrape sample age; the second is valid only when the gauge itself stores a Unix event timestamp and measures business event age.

### Exercise 8 — Why must a p95 recording rule preserve `sum by(le,...)`?

**Answer:** Classic histogram buckets require `le` so `histogram_quantile` understands cumulative buckets. Compute `rate` before aggregation to handle resets properly.

### Exercise 9 — Is `avg(p95)` across 5 Pods equal to fleet p95?

**Answer:** No. Quantiles cannot be averaged directly; aggregate histogram buckets first, then compute the quantile.

### Exercise 10 — Why doesn't a 5s Grafana refresh make Prometheus scrape every 5s?

**Answer:** Dashboard refresh only sends more HTTP queries. Scrape and evaluation intervals are configured independently, and frequent queries can add CPU load.

### Exercise 11 — Does `job="$job"` always work for a Grafana multi-value All variable?

**Answer:** No. Multi-value variables expand into regex patterns; use `job=~"$job"` and guard against excessive fan-out or access leakage.

### Exercise 12 — Does `external_labels.cluster` appear on every local `up` query?

**Answer:** No. External labels apply on outbound paths; local PromQL may omit them. Only filter on labels guaranteed by the series contract.

### Exercise 13 — Do Counter restarts make `rate` permanently negative?

**Answer:** No. `rate` adjusts for counter resets inside the range window, provided enough samples exist with consistent family/labels.

### Exercise 14 — Does a firing alert in Prometheus prove notification delivery?

**Answer:** No. Verify Prometheus → Alertmanager routing → webhook/receiver acknowledgment, accounting for silences, inhibitions, and transport failures.

### Exercise 15 — Can main Prometheus page when its own process crashes?

**Answer:** No. No evaluator remains alive. An independent watchdog and notification path with real failure-domain separation are required.

### Exercise 16 — Is a TSDB snapshot stored on the same Docker volume a DR backup?

**Answer:** Not yet. Losing the volume destroys both data and snapshot; transfer off-volume, enforce access controls, and rehearse restoration.

### Exercise 17 — What does `skip_head=true` do?

**Answer:** It omits recent data residing only in the uncompacted head, widening RPO; never assume the newest recoverable sample matches snapshot completion time.

### Exercise 18 — Why enable the Admin API only in the lab?

**Answer:** Beyond snapshots, the Admin API includes routes that alter or delete data; production requires strict security approval and auth/network isolation, or cold/CSI backups instead.

### Exercise 19 — Does passing SHA-256 verification prove a backup can restore?

**Answer:** No. Hashes verify intact byte transfer, yet the snapshot itself may be incomplete, corrupted, or version-incompatible. Open a clone and query historical windows.

### Exercise 20 — Why never run restore tests directly against an immutable backup?

**Answer:** Starting Prometheus creates locks and mutates files via WAL replay/compaction. Always restore into a fresh clone/PVC with a single writer and outbound alerting/remote-write disabled.

### Exercise 21 — Does CSI VolumeSnapshot `readyToUse=true` guarantee application consistency?

**Answer:** No. Driver snapshots may be only crash-consistent; test startup, inspect WAL replay/blocks, and query history.

### Exercise 22 — With a 5m RPO target and newest recoverable sample 31m before failure, does it PASS?

**Answer:** No. Actual RPO is 31m, failing the 5m target even if the restored Prometheus returns `/-/ready`.

### Exercise 23 — Does RTO measure only `docker cp` or Pod startup time?

**Answer:** No. RTO spans recovery start until approved query, alert, and scrape contracts pass verification.

### Exercise 24 — Does rolling back retention from 7d to 30d recover already deleted blocks?

**Answer:** No. Restore from snapshots or a remote backend if available, typically into an isolated historical instance to avoid overwriting fresh samples.

### Exercise 25 — Can you mix today's WAL with last week's snapshot blocks?

**Answer:** Not safely by default. It risks duplicates, out-of-order samples, corruption, and format mismatch; use verified procedures, never ad-hoc manual copying.

### Exercise 26 — Is a green dashboard screenshot a diagnostic dossier?

**Answer:** No. You need a UTC timeline, query/config/version evidence, hypotheses and falsification, root cause, mitigation, verification, and follow-ups.

### Exercise 27 — Why pin exact UTC timestamps when comparing historical queries?

**Answer:** To avoid comparing different evaluation times or steps, which turns staleness/lookback or downsampling artifacts into misleading data-loss claims.

### Exercise 28 — Does HTTP 2xx on Remote Write prove queries on the remote backend see samples?

**Answer:** No. Tenant mismatches, write relabeling, asynchronous indexing/query lag, or partial writes can still hide samples; run a remote canary query.

### Exercise 29 — After adding a `user_id` label spikes head series, how should you respond?

**Answer:** Measure cardinality/churn and load, fix the instrumentation label contract/allowlist, and monitor TSDB memory and queries. Never delete WAL or endlessly throw RAM at it.

### Exercise 30 — When is the capstone fully accepted?

**Answer:** D1 dashboard accurately renders healthy and fault/No Data states with an owner; D2 off-volume backups pass isolated restore tests with measured RPO/RTO; D3 dossier presents reproducible evidence, root cause, and verification; configs/tests match source SHA with zero leaked secrets or hidden blockers.

## 85. 100-point rubric and non-negotiable gates

| Category | Points | Criteria |
| --- | ---: | --- |
| A. Source/metric contracts | 10 | Valid config/target labels, exporter counters/histogram/timestamps, zero dynamic labels |
| B. PromQL + rules | 15 | Valid queries, recording rules, alert `for`, negative unit tests |
| C. Grafana dashboard | 20 | Six rows, units, variables, No Data, drilldowns, bounded query cost |
| D. Alert delivery/watchdog | 10 | Test receiver ACK, firing vs. delivery separated, main-down watchdog plan |
| E. Backup | 15 | TSDB snapshot, off-volume copy, checksums, manifest, security |
| F. Restore + rollback | 15 | Isolated restore, historical queries, RPO/RTO measured, failback plan |
| G. Diagnostic dossier | 10 | Hypotheses/evidence/root cause/UTC timeline, before–after verification |
| H. Reproducibility | 5 | Git SHA, pinned versions, CI logs, reviewer sign-off |
| **Total** | **100** | Zero credit for unauthorized production changes |

### Reference score bands

- **90–100:** Strong; dashboard and recovery include negative test cases; dossier gives evidence-backed root cause.
- **75–89:** Meets core requirements while missing some automation or edge-case coverage.
- **60–74:** Needs additional lab work, tests, or evidence; not ready as a production change template.
- **Below 60:** End-to-end operability not yet demonstrated.

### Mandatory gates to PASS, regardless of score

1. **Zero production secrets or raw PII** in artifacts/logs.
2. **Zero unauthorized destructive operations** on production data.
3. **D2 restore test must PASS or explicitly report FAIL**; never accept “backup exists” without restore verification.
4. Dashboard must **never go false-green** when datasources or metric families vanish.
5. The dossier must present **observed evidence** without fabricating timestamps, ACKs, or test results.

If any mandatory gate fails, the outcome is **BLOCKED** and cannot be offset by dashboard aesthetics.

## 86. Capstone acceptance checklist (80 checkpoints)

### A. Scope, versions, and access control

1. Lab repository includes README, setup commands, and owner?
2. Compose or Kubernetes namespace is genuinely an authorized sandbox?
3. Prometheus, Grafana, and Alertmanager image versions/digests are pinned?
4. Python Prometheus client version is pinned and checked for compatibility?
5. No `latest` or unverified images used on any release gate?
6. Prometheus, Grafana, and Alertmanager ports are not accidentally exposed publicly?
7. Grafana admin password is changed from default and not committed to Git?
8. Admin API enabled only in the lab or via approved production change control?
9. Alertmanager webhook points solely to a test receiver, never paging real responders?
10. Zero production Remote Write credentials present in restore/test instances?

### B. Metric contract and Prometheus pipeline

11. `demo_requests_total` is a Counter with bounded `service,code` cardinality?
12. Latency histogram has `_bucket`/`_sum`/`_count` in seconds?
13. Event timestamp Gauge reflects Unix time rather than sample counts?
14. Source `/metrics` exposes all expected metric families?
15. Prometheus target labels `job,instance,service` are accurate?
16. External labels are handled properly without breaking empty local filters?
17. Target `up=1` and scraped samples exist?
18. Expected target inventory is defined instead of relying solely on counting `up`?
19. Both target-down and target-missing cases are tested separately?
20. Recording rules load cleanly and emit fresh samples?
21. Error rate applies `rate` before `sum`, and histogram p95 aggregates over `le`?
22. Alert `for` durations and firing labels/annotations match contracts?
23. `promtool check config`/`check rules`/`test rules` run on matching versions?
24. `amtool check-config` and receiver routing tests executed?
25. Unit tests cover negative cases and expected non-firing intervals?

### C. Grafana dashboard

26. Dashboard JSON and provisioning files are stored in source control?
27. Datasource UID matches between dashboard JSON and provisioning?
28. Dashboard JSON schema is imported, provisioned, and re-exported on the target Grafana version?
29. Dashboard covers all six catalog rows rather than just the three sample panels?
30. Panel units, thresholds, and refresh intervals are justified?
31. Target up, error %, request rate, and p95 panels show data at baseline?
32. Sample freshness and business event freshness have separate panels?
33. Dashboard distinguishes zero traffic, No Data, and datasource errors?
34. No unguarded `or vector(0)` turning missing data green?
35. Multi-value variables use proper regex matching without unbounded fan-out?
36. Target-missing inventory/alerts appear on the dashboard?
37. TSDB head series, append rate, memory, and disk headroom panels exist?
38. Rule evaluation failures and missed iterations panels exist where exposed?
39. Alert firing and test receiver acknowledgment are shown distinctly?
40. Optional remote write panels mark N/A clearly if no remote backend exists?
41. Dashboard panels link to Prometheus targets/rules and runbooks?
42. Deploy/incident annotations include UTC timestamps and real revisions?
43. Tested healthy, high errors, down, missing, renamed metric, and stale scenarios?
44. Zero false-green outcomes across metric-loss drills?
45. Query load, refresh rates, and time steps verified not to overload Prometheus?

### D. Backup and restore

46. RPO/RTO plan, source failure domains, and backup owner documented?
47. TSDB path, Prometheus version/digest, and retention time/size recorded?
48. Snapshot `skip_head` option chosen intentionally against real RPO?
49. Admin API used solely in sandbox or under change approval?
50. Disk and compaction headroom checked before creating snapshots?
51. Snapshot API `data.name` captured and referenced accurately?
52. Snapshot copied to a **separate volume/failure domain**?
53. Backup copy has a hash manifest verified cleanly?
54. Backups excluded from lifecycle pruning that might accidentally delete them?
55. Off-volume backups have encryption, access control, and retention policies?
56. Source, creation UTC, version, and `skip_head` recorded in manifest?
57. `RESTORE_VERIFIED` never applied prior to running the actual restore test?
58. Restore runs on a **fresh clone/new PVC** while original backup stays immutable?
59. Never two Prometheus writers opening the same TSDB directory concurrently?
60. Restore instance sends zero alerts or remote-write traffic to production?
61. TSDB blocks inspected on the clone via `promtool tsdb list`?
62. Historical PromQL queries use UTC timestamps inside the snapshot window?
63. Critical metric families, labelsets, and series counts reconciled?
64. Newest recoverable sample and **actual RPO** recorded?
65. End-to-end restore duration and **actual RTO** recorded?
66. Any missed RPO/RTO target explicitly reported as FAIL/WAIVER?
67. Fallback plan exists when Admin API is forbidden (cold/CSI restore tested)?
68. Retention rollback is clearly understood not to resurrect deleted blocks?
69. Old PVC/backups retained per observation window and change policy?
70. Stop/rollback conditions defined for path, PVC, and version migrations?

### E. Diagnostics, verification, and handover

71. Dossier records incident ID, UTC timeline, affected cluster/job/instance?
72. Pre-fault baseline metrics, query labels, and timestamps included?
73. Multiple hypotheses documented with confirmation/falsification tests rather than one guess?
74. Root cause explains the **mechanism**, distinct from contributing factors?
75. Missing metrics distinguished from Grafana datasource/query errors?
76. Alert firing, Alertmanager routing, and receiver ACK have separate evidence?
77. Before/after/rollback verification and remaining data gaps documented?
78. Evidence scrubbed of secrets/PII and tied to exact Git SHA/image digests?
79. Runbook links, follow-up owners/deadlines, and reviewer sign-off present?
80. **D1/D2/D3 all proven through tests**, with zero concealed blockers?

## 87. Final handover report to the reviewer

A concise summary report accompanying the artifact bundle can follow this format:

```text
CAPSTONE: Prometheus platform observability
REVISION: <git-sha>
TEST ENVIRONMENT: isolated lab/staging
VERSIONS: Prometheus/Grafana/Alertmanager/<pinned image digests>

D1 DASHBOARD:
  STATUS: PASS | FAIL
  UID: capstone-platform-health
  PANELS: <count>
  NO_DATA_TEST: <pass/fail/evidence>
  ALERT_DELIVERY_TEST: <pass/fail/evidence>

D2 BACKUP/RESTORE:
  STATUS: RESTORE_VERIFIED | FAILED | NOT_RUN
  SNAPSHOT_NAME: <from API>
  OFF_VOLUME_URI: <backup id>
  HASH_VERIFIED: <pass/fail>
  LATEST_RECOVERABLE_SAMPLE_UTC: <actual>
  RPO_TARGET/ACTUAL: <seconds>
  RTO_TARGET/ACTUAL: <seconds>

D3 DIAGNOSTICS:
  STATUS: PASS | FAIL
  INCIDENT_ID: <id>
  ROOT_CAUSE: <supported conclusion>
  MITIGATION: <action>
  POST_FIX_VERIFICATION: <evidence>

SCORE: <n>/100
MANDATORY_GATES: ALL_PASS | BLOCKED
UNRESOLVED_RISKS: <facts or none>
REVIEWER/DATE: <sign-off>
```

**Never record `PASS` or `RESTORE_VERIFIED` in a real submission without running the corresponding checks.** For single-host labs, state independent-watchdog and failure-domain coverage limits clearly rather than claiming production HA compliance.

## 88. Summary: completing the observe–recover–explain lifecycle

A complete capstone does not stop at “deploying Prometheus + Grafana”; it proves the full operational lifecycle:

```mermaid
flowchart TD
  A["Instrument & scrape"] --> B["Validate data contracts"]
  B --> C["Record/alert and render dashboard"]
  C --> D["Fault drills: error, missing, stale"]
  D --> E["Diagnose using independent evidence"]
  E --> F["Snapshot + off-volume backup"]
  F --> G["Isolated restore and RPO/RTO"]
  G --> H["Decision, rollback, prevention"]
  H --> I["Evidence & reviewer sign-off"]
```

### Five key conclusions

1. **Accurate data beats pretty charts:** zero, No Data, stale, target down, and target missing are distinct states that dashboards must render faithfully.
2. **Rule firing does not mean notification delivered:** verify Alertmanager routing and receiver acknowledgment; an external watchdog must sit outside main Prometheus to catch main-down events.
3. **A snapshot is not a backup:** only off-volume transfer, integrity verification, and an isolated restore yield a trustworthy copy.
4. **Rollback does not resurrect history:** changing retention, PVCs, paths, or TSDB versions can cause data loss or incompatibility; report RPO and gaps honestly.
5. **Diagnostic dossiers are operational assets:** commits, UTC timestamps, queries, hypotheses, root causes, actions, before/after data, and reviewer sign-offs enable reproducible incident learning and future prevention.

**Definition of completion:** the dashboard reflects truth without false-green states, backups restore cleanly in live drills, and the diagnostic dossier proves root cause and mitigation effectiveness. If any of those three falls short, the capstone still has work remaining even when containers are running and Grafana screenshots look normal.

### Official references and versions to verify

- [Prometheus — Overview, data model, labels and time series](https://prometheus.io/docs/introduction/overview/)
- [Prometheus — Configuration reference: scrape, relabeling, alertmanager, external labels](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — PromQL query basics, staleness/lookback](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Functions: rate, absent, timestamp, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules: for, pending, firing and ALERTS](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Unit testing for rules with promtool](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Prometheus — promtool check config/rules/test rules reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — HTTP API: query, query_range, targets, rules, snapshot](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Storage: TSDB/WAL, snapshots, local retention and backup](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Remote Write tuning and WAL/queue limitations](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Security model for endpoints and Admin API](https://prometheus.io/docs/operating/security/)
- [Grafana — Provision dashboards and data sources](https://grafana.com/docs/grafana/latest/administration/provisioning/)
- [Grafana — Configure Docker secrets and admin password](https://grafana.com/docs/grafana/latest/setup-grafana/configure-docker/)
- [Grafana — Prometheus data source variables](https://grafana.io/docs/grafana/latest/datasources/prometheus/template-variables/)
- [Grafana — Prometheus datasource troubleshooting](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/)
- [Alertmanager — Configuration and notification routing](https://prometheus.io/docs/alerting/latest/configuration/)
- [Kubernetes — VolumeSnapshots and CSI capabilities](https://kubernetes.io/docs/concepts/storage/volume-snapshots/)
- [Kubernetes — Persistent volumes and expansion limitations](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Prometheus Python client — Official docs](https://prometheus.github.io/client_python/)
- [PyPI — prometheus-client versions and release artifacts](https://pypi.org/project/prometheus-client/)
