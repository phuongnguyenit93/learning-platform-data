# Declaring scrape_configs, rule_files, and Alertmanager Targets

## Lesson Objectives

Prometheus operates along a processing pipeline: **find targets → scrape metrics → store in TSDB → evaluate PromQL and rules → send alerts to Alertmanager → route notifications**. Three configuration blocks in `prometheus.yml` play the primary role in connecting those stages:

- `scrape_configs` defines **where, when, and with which labels** Prometheus collects metrics.
- `rule_files` declares the files containing **recording rules** and **alerting rules** that Prometheus must load and evaluate.
- `alerting.alertmanagers` specifies the **Alertmanager destinations** where Prometheus sends evaluated alerts.

This lesson belongs to the **Configuration** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module and focuses on connecting the time-series metric collection model with PromQL, rule evaluation, and the alerting system. After this lesson, you will be able to:

1. Write a valid `prometheus.yml` with self-scraping, an application job, and Alertmanager.
2. Distinguish target discovery, target relabeling, and metric relabeling.
3. Create recording rules and alerting rules, and understand `for`, evaluation intervals, and the pending/firing lifecycle.
4. Configure Prometheus to send alerts to the right Alertmanager and distinguish **sending** configuration from Alertmanager's **route/receiver** configuration.
5. Validate configurations with `promtool`, test the alert pipeline, and troubleshoot common issues.
6. Apply core principles for limiting cardinality, securing connections, and rolling out changes safely.

## 1. Overall Prometheus Configuration

Prometheus reads a YAML file specified via `--config.file`. A minimal configuration is typically structured as follows:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]
~~~

| Block | Function | Operational Outcome |
|---|---|---|
| `global` | Default settings: scrape timing, rule evaluation timing, and shared parameters | Sets collection and evaluation cadence |
| `scrape_configs` | Each element defines a **scrape job**: targets, discovery, endpoints, labels, relabeling, security | Prometheus creates targets and collects samples |
| `rule_files` | One or more paths/globs to rule files | Prometheus loads rule groups into the engine |
| `alerting.alertmanagers` | Addresses, protocols, and discovery for target Alertmanagers | Firing alerts are sent to Alertmanager |

YAML does not require placing these blocks in this exact order, though keeping a consistent structure makes reviews easier. `rule_files` is a **list of paths/globs**, not where all rules are written inline. `alerting.alertmanagers` specifies **alert destinations**, not email/Slack recipients.

### 1.1. Operational Flow

~~~mermaid
flowchart LR
    SD["Discovery / static_configs"] --> RL["Target relabeling"]
    RL --> SC["Scrape /metrics"]
    SC --> MR["Metric relabeling"]
    MR --> DB["TSDB: samples + labels"]
    DB --> RE["Rule evaluator (PromQL)"]
    RF["rule_files"] --> RE
    RE --> RR["Recording rule: new metrics"]
    RR --> DB
    RE --> AF["Alerting rule: pending / firing"]
    AF --> AL["Alert relabeling + external labels"]
    AL --> AM["Alertmanager API v2"]
    AM --> RT["Grouping / routing / silences / inhibition"]
    RT --> RC["Receivers"]
~~~

**Separation of responsibilities:** Prometheus decides which conditions warrant alerting; Alertmanager receives alerts, groups, deduplicates, silences, or inhibits them according to rules, and dispatches them through configured receivers.

## 2. Configuring a Scrape Job With scrape_configs

Each job needs a unique name in the `scrape_configs` list. A job typically describes a **workload type or target group** such as `prometheus`, `node`, or `payment-api`.

### 2.1. Commonly Used Fields

| Field | Meaning | Example |
|---|---|---|
| `job_name` | Job name; typically becomes the `job` label on series | `payment-api` |
| `scrape_interval` | Job-specific scrape interval, overriding the global default | `15s` |
| `scrape_timeout` | Time limit for a single scrape; must not exceed scrape interval | `10s` |
| `metrics_path` | Metrics endpoint path | `/metrics` |
| `scheme` | HTTP/HTTPS protocol | `https` |
| `static_configs` | Fixed list of targets and static labels | `targets: ["api:8080"]` |
| `file_sd_configs`, `kubernetes_sd_configs`, ... | Dynamic target discovery | Used when infrastructure changes |
| `relabel_configs` | Processes **target** labels, filters/rewrites addresses before scrape | `keep`, `drop`, `replace` |
| `metric_relabel_configs` | Processes **samples** right before TSDB ingestion | Drop overly costly metrics |
| `basic_auth`, `authorization`, `tls_config` | Security settings when connecting to metrics endpoints | Credentials file, CA, certificate |

Example of a static application job:

~~~yaml
scrape_configs:
  - job_name: payment-api
    scrape_interval: 15s
    scrape_timeout: 10s
    metrics_path: /metrics
    scheme: http
    static_configs:
      - targets:
          - payment-api-a:8080
          - payment-api-b:8080
        labels:
          environment: staging
          service: payment-api
~~~

Prometheus periodically queries the endpoints:

~~~text
http://payment-api-a:8080/metrics
http://payment-api-b:8080/metrics
~~~

Note: `payment-api-a` and `payment-api-b` are **illustrative DNS names**; they only work if Prometheus's network can resolve and reach them. With Docker, `localhost` inside the Prometheus container refers only to that container itself. With Kubernetes, use Service names or service discovery according to cluster topology and requirements.

### 2.2. Job, Instance, and Target Labels

When scraping, Prometheus typically attaches:

- `job`: from `job_name`.
- `instance`: defaults to the final target address (`__address__`) if no `instance` label is already defined.
- Custom labels such as `service`, `environment`: from configuration, discovery, or application exposition.

A resulting series may look like:

~~~text
http_requests_total{
  job="payment-api",
  instance="payment-api-a:8080",
  environment="staging",
  service="payment-api",
  method="POST",
  code="200"
}
~~~

`job` and `instance` labels can participate in PromQL like `sum by (job)` or `sum by (service)`. They are also vital in alerting: a single-target failure should preserve `instance`, whereas a service-wide error alert should aggregate intentionally.

Avoid high-cardinality labels such as request IDs, transaction IDs, user IDs, dynamic full URLs, or error messages containing variable data. Those labels create huge series counts and increase TSDB, PromQL, and remote-write costs.

### 2.3. Target Relabeling vs. Metric Relabeling

**Target relabeling** happens after discovery and **before scraping**. It commonly selects targets, rewrites addresses, and attaches stable labels. Internal labels starting with `__` (such as `__address__`, `__scheme__`, `__metrics_path__`, or `__meta_*` from discovery) are used during this step; unused internal labels are dropped before storing series.

**Metric relabeling** happens **after scraping, before ingestion**. It is used to drop or modify sample labels. It does not save network bandwidth since the endpoint has already been scraped, and **does not apply to auto-generated series like `up`**.

Example:

~~~yaml
scrape_configs:
  - job_name: payment-api
    static_configs:
      - targets:
          - payment-api-a:8080
          - payment-api-b:8080

    relabel_configs:
      - target_label: service
        replacement: payment-api
        action: replace

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'payment_debug_.*'
        action: drop
~~~

In this example, `relabel_configs` adds the target label `service`. `metric_relabel_configs` drops metrics starting with `payment_debug_` **after they have been received over HTTP**, reducing sample volume written to the TSDB. This is only an example when debug metrics are unneeded; check which dashboards/rules use those metrics before deploying.

| Question | `relabel_configs` | `metric_relabel_configs` |
|---|---|---|
| When does it run? | Before scrape | After scrape, before ingestion |
| Can it drop an entire target? | Yes | No, only drops samples |
| Does it reduce HTTP requests to dropped targets? | Yes | No |
| Does it use discovery metadata? | Yes, `__meta_*` labels when available | Usually internal metadata is no longer present |
| Does it affect auto-generated `up`? | Can drop target before it is scraped | Does not apply to `up` |

### 2.4. Service Discovery for Dynamic Infrastructure

In multi-replica systems, addresses change with deployment schedules. Using service discovery reduces manual static configuration.

Example job reading targets from files updated by a service discovery management system:

~~~yaml
scrape_configs:
  - job_name: payment-api
    scrape_interval: 15s
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/payment-*.yml
        refresh_interval: 30s
~~~

A corresponding discovery file has the format:

~~~yaml
- targets:
    - payment-api-a:8080
    - payment-api-b:8080
  labels:
    service: payment-api
    environment: staging
~~~

This is an **illustrative discovery file format**, not a file you must create in this lesson. In Kubernetes, `kubernetes_sd_configs` provides metadata labels for pods/services/endpoints; use `relabel_configs` to select the right objects and avoid scraping unintended workloads. `__meta_kubernetes_*` labels vary by discovery role, so check the exact role in use.

**Testing discovery:** check Prometheus's `/targets` page or run:

~~~bash
promtool check service-discovery prometheus.yml payment-api
~~~

`promtool check service-discovery` helps inspect discovered targets and relabeling results, though it does not replace verifying that scrapes actually succeed at runtime.

## 3. Declaring rule_files

The `rule_files` block is a list of paths or globs to YAML files containing **rule groups**:

~~~yaml
rule_files:
  - /etc/prometheus/rules/*.rules.yml
~~~

Example host/container deployment layout:

~~~text
/etc/prometheus/
├── prometheus.yml
└── rules/
    ├── api.rules.yml
    └── infrastructure.rules.yml
~~~

Absolute paths in the example avoid confusion over the process's working directory. When using Docker or Kubernetes, files referenced in `rule_files` must **actually be mounted/provided to the container** at the exact path. A glob not matching expected files can leave rule groups unloaded even when `prometheus.yml` itself looks valid.

### 3.1. Rule Groups and Evaluation Intervals

An `api.rules.yml` file can include both recording rules and alerting rules:

~~~yaml
groups:
  - name: api-availability
    interval: 30s
    rules:
      - record: job:targets_up:sum
        expr: sum by (job) (up)

      - alert: TargetScrapeFailed
        expr: up == 0
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Scrape failed: {{ $labels.job }} / {{ $labels.instance }}"
          description: "Prometheus could not scrape target for at least 2 minutes."
~~~

**Components:**

- `groups`: list of rule groups; each group has a `name`.
- `interval`: group evaluation interval; overrides `global.evaluation_interval` if declared.
- `record`: name of a new series computed from PromQL and written back to the TSDB; commonly used for repeated queries or heavy aggregations.
- `alert`: alert name; the PromQL expression identifies violating elements.
- `for`: condition must remain true for this duration before the alert transitions to firing.
- `labels`: metadata used for routing, such as `severity` and `team`; should have a stable value set.
- `annotations`: descriptive content, supporting templates like `{{ $labels.job }}`, `{{ $labels.instance }}`, and `{{ $value }}`.

**Note:** `TargetScrapeFailed` only detects targets already known to Prometheus whose scrapes return `up == 0`. If a target disappears completely from discovery, it may no longer have an `up` series for this rule to detect. Use expected-target checks or appropriate `absent()` queries. If Prometheus itself stops completely, it cannot evaluate self-alerts; an external monitoring mechanism such as probing or HA is needed.

### 3.2. Recording Rules and Alerting Rules Serve Different Purposes

| Rule Type | What Does It Produce? | When to Use? |
|---|---|---|
| Recording rule | New time series, e.g., `job:targets_up:sum` | Frequently repeated calculations; reducing expensive Grafana queries |
| Alerting rule | Pending/firing alert instances | Detecting abnormal conditions requiring tracking or notification |

Example adding a recording rule for request traffic of a service with `http_requests_total`:

~~~yaml
groups:
  - name: api-traffic
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))

      - alert: APIErrorRatioHigh
        expr: |
          (
            sum by (job) (
              increase(http_requests_total{code=~"5.."}[10m])
            )
            /
            clamp_min(
              sum by (job) (increase(http_requests_total[10m])),
              1
            )
          ) > 0.05
          and on (job)
          (
            sum by (job) (increase(http_requests_total[10m])) > 100
          )
        for: 5m
        labels:
          severity: warning
          team: api
        annotations:
          summary: "HTTP 5xx accounts for over 5% of requests for {{ $labels.job }}"
~~~

This rule assumes instrumentation uses the `code` label for HTTP status. If your instrumentation actually uses `status` or `status_code`, adjust the selector to match the metric contract. Numerator/denominator count requests over 10 minutes with a `> 100` request condition to curb noisy low-traffic alerts. `clamp_min` prevents division by zero here, while the request-volume condition remains necessary to interpret a ratio only when enough observations exist.

A common mistake is writing `sum(rate(...))` expecting it to handle restarts per instance automatically: run `rate()` or `increase()` **per series before aggregating**, because counters can reset independently.

### 3.3. Pending, Firing, and Resolved Alerts

With `for: 2m`:

1. The rule evaluates and returns a vector element → the alert for that labelset moves to **pending**.
2. The condition stays true for a full 2 minutes → the alert moves to **firing**.
3. Prometheus sends the alert state to Alertmanager via the system's alert dispatch mechanism.
4. The condition stops being true → the alert resolves, unless `keep_firing_for` is used to hold the firing state for an additional period.

Do not interpret `for: 2m` as Prometheus waiting 2 minutes before evaluating. The rule still evaluates every `evaluation_interval` or `groups[].interval`.

In Prometheus, you can check the **Alerts** tab or query:

~~~promql
ALERTS{alertname="TargetScrapeFailed",alertstate="pending"}
~~~

~~~promql
ALERTS{alertname="TargetScrapeFailed",alertstate="firing"}
~~~

These are auto-generated series representing active alerts. When the condition ceases to hold, the related series is marked stale.

### 3.4. Why Are Alerting Rules Alone Not Enough to Send Notifications?

If you have complete `rule_files` without declaring Alertmanager, Prometheus can still evaluate and display firing alerts, **but has no destination to process notifications**. Conversely, declaring Alertmanager without rules or firing alerts generates no notifications.

You need **properly evaluated rules**, **a Prometheus → Alertmanager connection**, and **Alertmanager routes/receivers** if you want the system to deliver notifications.

## 4. Declaring Alertmanager Destinations in prometheus.yml

A minimal configuration with Alertmanager using internal DNS:

~~~yaml
alerting:
  alertmanagers:
    - scheme: http
      api_version: v2
      static_configs:
        - targets:
            - alertmanager:9093
~~~

This configuration lives **on Prometheus**. `alertmanager:9093` is the Alertmanager target name that the Prometheus process must be able to reach. Alertmanager listens on port **9093** by default in common setups; adjust for your real environment.

### 4.1. Commonly Used Fields

| Field | Purpose |
|---|---|
| `alerting.alertmanagers` | List of Alertmanager destination groups |
| `static_configs[].targets` | Fixed `host:port` addresses; do not include `http://` in targets |
| `scheme` | HTTP or HTTPS |
| `api_version` | Alertmanager API version; use `v2` |
| `path_prefix` | Prefix if Alertmanager is reverse-proxied under another path |
| `timeout` | Connection/send timeout per target |
| `relabel_configs` | Filters/adjusts **Alertmanager target discovery** before sending |
| `authorization`, `basic_auth`, `tls_config` | Authenticates and encrypts connections to Alertmanager |

Example using HTTPS with an internal CA certificate and token file:

~~~yaml
alerting:
  alertmanagers:
    - scheme: https
      api_version: v2
      authorization:
        type: Bearer
        credentials_file: /etc/prometheus/secrets/alertmanager.token
      tls_config:
        ca_file: /etc/prometheus/certs/ca.pem
      static_configs:
        - targets: ["alertmanager.internal.example:9093"]
~~~

Token/CA paths are **illustrative**: files must be mounted and readable by the Prometheus process. Never put real tokens directly into Git, dashboards, documentation, or metric labels. If the environment uses mTLS, also configure the appropriate client certificate and private key. Do not set `insecure_skip_verify: true` as a temporary workaround for certificate errors in production.

### 4.2. Distinguishing Four Relabeling Scopes

Keys with similar names are easy to confuse:

| Key | Applies To | Timing | Effect |
|---|---|---|---|
| `scrape_configs[].relabel_configs` | Scrape targets | Before scrape | Select/modify targets and labels |
| `scrape_configs[].metric_relabel_configs` | Metric samples | After scrape, before TSDB | Modify/drop samples at ingestion |
| `alerting.alert_relabel_configs` | Alert labels | After external labels, before sending to Alertmanager | Normalize labels sent to Alertmanager |
| `alerting.alertmanagers[].relabel_configs` | Alertmanager targets | After Alertmanager discovery | Select/modify Alertmanager destinations |

Example: in an HA Prometheus pair with different `replica` labels, you can drop the `replica` label **on outbound alerts** so both replicas send alerts with the same fingerprint to Alertmanager:

~~~yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica

  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]
~~~

Only use this if your HA architecture, external labels, and actual deduplication requirements allow it. `alert_relabel_configs` does not remove labels from samples stored in the TSDB. Do not drop critical environment/cluster-distinguishing labels, as doing so can merge alerts from two separate systems erroneously.

### 4.3. Multiple Alertmanagers and Discovery

In HA setups, Prometheus can configure multiple Alertmanagers:

~~~yaml
alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-a:9093
            - alertmanager-b:9093
~~~

These are **two Alertmanager peers configured as two targets**, not a single inferred load-balancer URL. With an Alertmanager cluster, configure Alertmanager's own peer/clustering mechanism and verify deduplication, routing, silences, and cluster status. Prometheus sends alerts to all discovered Alertmanagers; avoid relying solely on a single DNS alias or load balancer if that creates a single point of failure.

For Kubernetes, you can use `kubernetes_sd_configs` for Alertmanager discovery and `relabel_configs` to select the right endpoints. Discovery choice should match the existing network/cluster architecture.

## 5. Inside Alertmanager Is a Separate Configuration File

**Prometheus does not define email/Slack/Webhook receivers inside `prometheus.yml`.** Alertmanager has its own configuration file, usually `alertmanager.yml`:

~~~yaml
global:
  resolve_timeout: 5m

route:
  receiver: lab-null
  group_by: ["alertname", "job"]
  group_wait: 5s
  group_interval: 5m
  repeat_interval: 1h

receivers:
  - name: lab-null
~~~

This example uses a **receiver without external outbound integrations**, ideal for verifying Prometheus delivers alerts to the Alertmanager UI without sending real messages. Alerts still appear in Alertmanager, while the `lab-null` receiver sends no email, chat, or webhook.

In production, replace this receiver with authenticated, tested integrations (email, webhook, PagerDuty, Slack, etc.). Do not commit secrets directly in repository files; prefer a secrets manager, properly permissioned mounted files, or your platform's secret management mechanism.

### 5.1. Role of Route Fields

| Field | Purpose |
|---|---|
| `receiver` | Destination name for notifications on this route |
| `group_by` | Labels used to group alerts together |
| `group_wait` | Initial wait time to batch newly arriving alerts |
| `group_interval` | Minimum interval between notification updates for an existing group |
| `repeat_interval` | Repeat cycle while an alert remains firing |
| `routes` | Child routes matching labels like `severity`, `team` |
| `inhibit_rules` | Rules suppressing dependent alerts when a root alert is firing |
| `mute_time_intervals` / silences | Options to suppress notifications during maintenance windows |

When an alert carries `severity="critical"` and `team="platform"`, Alertmanager decides the route based on those labels. Labels used for routing should be **stable** and never contain transaction IDs, emails, or sensitive data.

### 5.2. Example Routing by Severity

~~~yaml
route:
  receiver: platform-default
  group_by: ["alertname", "cluster"]
  routes:
    - receiver: platform-critical
      matchers:
        - severity="critical"
      group_wait: 0s
      repeat_interval: 30m

receivers:
  - name: platform-default
  - name: platform-critical
~~~

This is an illustrative routing example. Neither receiver above has integrations configured, so **no real notifications are emitted**. In production, declare integrations for each receiver and test notification/resolution behavior.

Distinction: **Prometheus decides which alerts are firing; Alertmanager decides who/which team receives notifications, when, and how notifications are grouped**.

## 6. Complete Lab Example: Prometheus Self-Scraping and Sending Alerts to Alertmanager

This lab uses three configuration files and one Compose file to demonstrate how the blocks connect. Learners can create these examples in their own lab directory; this lesson **does not create those files in the repository**.

### 6.1. Lab Directory Structure

~~~text
prometheus-lab/
├── compose.yaml
├── prometheus.yml
├── alertmanager.yml
└── rules/
    └── base.rules.yml
~~~

### 6.2. prometheus.yml

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: local-lab
    environment: dev

rule_files:
  - /etc/prometheus/rules/*.rules.yml

scrape_configs:
  - job_name: prometheus
    metrics_path: /metrics
    static_configs:
      - targets: ["prometheus:9090"]

alerting:
  alertmanagers:
    - scheme: http
      api_version: v2
      static_configs:
        - targets: ["alertmanager:9093"]
~~~

The two DNS names `prometheus` and `alertmanager` are **Docker Compose service names**, allowing containers on the same default network to reach one another. `external_labels` is used when Prometheus communicates with external systems such as remote storage or Alertmanager; **do not** expect those labels to be added to all local query results at `/api/v1/query`.

### 6.3. rules/base.rules.yml

~~~yaml
groups:
  - name: lab-rules
    interval: 30s
    rules:
      - record: job:targets_up:sum
        expr: sum by (job) (up)

      - alert: TargetScrapeFailed
        expr: up == 0
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Target {{ $labels.instance }} is DOWN"

      # Enable in lab to verify the alert pipeline;
      # remove this rule after testing.
      - alert: LabPipelineSmokeTest
        expr: vector(1)
        for: 1m
        labels:
          severity: info
          team: lab
        annotations:
          summary: "Test alert from Prometheus"
~~~

`vector(1)` always returns an element with value 1, so the test alert moves from **pending** to **firing** after `for: 1m` and the evaluation cycles. **Do not use this rule in production:** it is always firing and will generate repeated notifications if a receiver has a real integration.

### 6.4. alertmanager.yml

~~~yaml
global:
  resolve_timeout: 5m

route:
  receiver: lab-null
  group_by: ["alertname", "job"]
  group_wait: 5s
  group_interval: 5m
  repeat_interval: 1h

receivers:
  - name: lab-null
~~~

### 6.5. compose.yaml

~~~yaml
services:
  prometheus:
    image: prom/prometheus:v3.16.0
    restart: unless-stopped
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=15d
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules:/etc/prometheus/rules:ro
      - prometheus-data:/prometheus
    depends_on:
      - alertmanager

  alertmanager:
    image: prom/alertmanager:v0.35.1
    restart: unless-stopped
    command:
      - --config.file=/etc/alertmanager/alertmanager.yml
      - --storage.path=/alertmanager
    ports:
      - "127.0.0.1:9093:9093"
    volumes:
      - ./alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
      - alertmanager-data:/alertmanager

volumes:
  prometheus-data:
  alertmanager-data:
~~~

Image tags are **pinned version examples at the time of writing**, not instructions to always pull the latest release automatically. In real deployments, verify releases and pin approved image digests per internal policy. Ports bind only to the host loopback to avoid exposing UIs to external networks; if remote access is needed, configure proper protection.

### 6.6. Running the Lab and Verifying

From the directory containing the sample files:

~~~bash
docker compose config
docker compose up -d

docker compose ps
docker compose logs --tail=50 prometheus
docker compose logs --tail=50 alertmanager
~~~

Validate using the exact `promtool` bundled with Prometheus:

~~~bash
docker compose exec prometheus \
  /bin/promtool check config /etc/prometheus/prometheus.yml

docker compose exec prometheus \
  /bin/promtool check rules /etc/prometheus/rules/base.rules.yml
~~~

Validate Alertmanager configuration using `amtool` in its container image:

~~~bash
docker compose exec alertmanager \
  /bin/amtool check-config /etc/alertmanager/alertmanager.yml
~~~

Next, open:

- Prometheus: `http://127.0.0.1:9090`; check **Status → Targets** and **Alerts**.
- Alertmanager: `http://127.0.0.1:9093`; check **Alerts**.
- Run queries `up{job="prometheus"}` and `job:targets_up:sum`. After at least one successful scrape and one evaluation cycle, the expected value is **1** for self-scraping.
- After the evaluation interval and `for` duration, `LabPipelineSmokeTest` becomes firing in Prometheus and then appears in Alertmanager if the connection works.

You can also inspect via the API:

~~~bash
curl -fsS http://127.0.0.1:9090/-/ready

curl -G -fsS \
  --data-urlencode 'query=up{job="prometheus"}' \
  http://127.0.0.1:9090/api/v1/query

curl -fsS http://127.0.0.1:9090/api/v1/rules
curl -fsS http://127.0.0.1:9090/api/v1/alertmanagers
curl -fsS http://127.0.0.1:9090/api/v1/alerts
~~~

**Interpretation:** `/-/ready` returning success proves Prometheus is ready to handle requests; it does **not** confirm scrapes, rules, or Alertmanager are healthy. `/api/v1/alertmanagers` shows active/discovered Alertmanager destinations, and `/api/v1/alerts` shows alert states. Cross-check Alertmanager's UI or API to confirm it has **received** the alert.

Once testing finishes, **delete the `LabPipelineSmokeTest` rule**, re-validate, and reload the configuration; if left active, the rule will keep generating intentional alerts.

## 7. Validating and Reloading Configuration Changes

### 7.1. Safe Steps

1. Edit `prometheus.yml` or files in `rules/`.
2. Validate YAML and rule syntax using `promtool` of the **same version** as the deployed server.
3. Review diffs in source control; verify new paths, mounts, secrets, and targets actually exist.
4. Reload configuration via a reload mechanism or controlled restart.
5. Check logs, active configuration, targets, rules, and Alertmanager discovery.
6. Verify metrics, alerts, and dashboards; observe for at least a few appropriate scrape/evaluation cycles.

Validation commands on a machine with binaries installed:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
promtool check rules /etc/prometheus/rules/base.rules.yml
~~~

In the Docker Compose lab, run the corresponding two commands inside the Prometheus container as shown in Section 6.6.

### 7.2. Reload vs. Restart

Prometheus can **reload** configuration and rule files upon receiving **SIGHUP**. If `--web.enable-lifecycle` is enabled, you can also send an HTTP POST to `/-/reload`; this endpoint must be tightly protected because it can alter running configuration.

Example from an environment authorized to send signals:

~~~bash
docker compose kill -s SIGHUP prometheus
~~~

In a lab you may use:

~~~bash
docker compose restart prometheus
~~~

`restart` introduces a shorter or longer interruption depending on the environment, so evaluate HA and downtime in production. Invalid configuration on reload is rejected and the previous running configuration remains active; however, **do not treat this as a complete rollback mechanism**. Still run `promtool` and verify real outcomes.

Alertmanager has its **own configuration file** and can be reloaded via SIGHUP or POST `/-/reload` depending on Alertmanager settings. Changing `prometheus.yml` does not automatically update routes or receivers in `alertmanager.yml`.

### 7.3. How to Tell the Server Loaded It Correctly

Check:

- Prometheus's **Status → Configuration** page.
- `/api/v1/status/config` endpoint to see the configuration currently used by the server.
- `/api/v1/rules`: which rule groups are loaded and their evaluation status.
- `/api/v1/targets`: how targets are discovered and scraped.
- `/api/v1/alertmanagers`: list of active/discovered Alertmanagers.
- Reload logs; config reload / rule evaluation metrics if needed.

A modified file on the host **does not prove** Prometheus loaded it if the mount is wrong, no reload occurred, or the reload failed.

## 8. Diagnosing Failures Step by Step Along the Chain

| Symptom | Common Cause | Where to Investigate |
|---|---|---|
| Target missing from `/targets` | Wrong `static_configs`, discovery returns no targets, dropped by `relabel_configs` | Check active config, discovery, and post-relabel labels |
| Target present but `up=0` | DNS/network, wrong port/path, timeout, TLS/auth, or invalid exposition | Check scrape error in Targets page and HTTP response |
| Scrape succeeds but metric missing | App not exposing it, metric renamed, dropped by `metric_relabel_configs` | Inspect `/metrics` and metric relabel config |
| `rule_files` declared but no rules | Wrong path/glob, missing volume mount, unparseable file, or not reloaded | `promtool check config`, logs, and `/api/v1/rules` |
| Recording rule has no data | PromQL returns empty vector, insufficient data window, rule not loaded | Query underlying expression, inspect rule evaluation |
| Alert stays pending or never fires | `for` not met yet, expression state/label churning, evaluation lacks data | Check Alerts tab and PromQL expression |
| Alert firing but Alertmanager does not receive it | Wrong `alertmanager:9093` DNS, auth/TLS, protocol, or network | Check `/api/v1/alertmanagers` and Prometheus logs |
| Alertmanager receives alert but sends no notification | Route matcher mismatch, receiver lacks integration, silence, or inhibition | Check Alertmanager UI, routing tree, and receiver config |
| Duplicate alerts | Different `replica` labels, missing HA dedup, or unstable labels | Check `external_labels`, `alert_relabel_configs`, and Alertmanager cluster |
| Noisy alerts during low traffic | Error ratio computed over tiny sample count, short window | Add minimum observation count, `for`, and proper SLO |
| RAM/TSDB spikes after change | Dynamic metric labels, frequent scrapes, many histogram buckets | Check active series, cardinality, scrape volume |
| Configuration changes have no effect | Not reloaded, wrong mount, new file not read | Compare host/container file with active config |

### 8.1. Debugging in Order

When an expected alert does not arrive:

1. **Target:** Is `up` equal to 1? If not, fix scraping/discovery first.
2. **Data:** Does the input metric have the right series and values? Was it dropped by metric relabeling?
3. **PromQL:** Run the alert rule's expression directly; does it return **vector elements**?
4. **Rule:** Is the rule loaded, and is it pending/firing/healthy or failing evaluation?
5. **Alertmanager:** Is the destination active, and can Prometheus reach it?
6. **Routing:** Did Alertmanager receive the alert, does the receiver have an integration, and are there silences/inhibitions?
7. **Notification:** Did external systems like email/webhook return errors, hit quotas, or get blocked?

Isolating each stage prevents editing the wrong receiver when the real fault lies in scraping or metrics.

## 9. Configuration Security and Performance

### 9.1. Security

- Scrape endpoints only from authorized networks/namespaces; never let `/metrics` expose tokens, emails, transaction IDs, or unnecessary sensitive data.
- Use `https`, `authorization`/`basic_auth`, and `tls_config` as required by targets; store secrets in protected mounted files or a secrets management system.
- Verify real certificates; avoid `insecure_skip_verify` in production.
- Protect Prometheus UI/API and reload endpoints; restrict access internally or through an authenticated reverse proxy.
- Use test receivers during testing; enable real notifications only after routes/permissions are verified.
- Keep meaningful environment, owning team, and cluster values in labels; do not leak secrets through annotations or logs.

### 9.2. Performance and Cardinality

- Choose `scrape_interval` matching SLOs and metric change rates; overly short intervals increase samples/s and storage cost.
- Keep `scrape_timeout` appropriate and never greater than the interval.
- Set a suitable rule evaluation interval: too frequent increases CPU/query load, too sparse slows incident detection.
- Use recording rules for expensive, frequently repeated queries; pick aggregations that preserve operationally useful labels.
- Watch series churn under dynamic discovery; avoid adding labels that change on every deploy or transaction unless necessary.
- Plan retention and TSDB capacity; when using Grafana or remote write, verify each backend's suitability for your series count and sample volume.

## 10. Applied Exercises

**Exercise A — Target not visible.** You add:

~~~yaml
scrape_configs:
  - job_name: api
    static_configs:
      - targets: ["localhost:8080"]
~~~

Prometheus runs in one container and the API runs in another container. `up{job="api"}` equals 0. Why?

**Hint:** `localhost` inside the Prometheus container does not refer to the API container. Use Docker Compose service DNS or a network address reachable from the Prometheus process; check `/targets` and actual connectivity.

**Exercise B — Metric disappears after adding metric relabeling.** Prometheus scrapes successfully, yet `http_requests_total` no longer appears. Inside `metric_relabel_configs` there is an `action: drop` rule with a metric-name regex matching `http_.*`. What should you check?

**Hint:** The rule dropped samples before TSDB ingestion; `up` can still be 1. Confirm data at the endpoint, adjust the regex, and review the metric contract of rules/dashboards.

**Exercise C — Alert firing, no email arrives.** `TargetScrapeFailed` is firing in Prometheus and appears in the Alertmanager UI. The Alertmanager file uses the `lab-null` receiver.

**Hint:** The Prometheus → Alertmanager path works, but the receiver currently has no email integration. Configure the appropriate route/receiver in Alertmanager and test safely.

**Exercise D — Multiple HA replicas produce duplicate alerts.** Two Prometheus instances generate identical alerts differing only by the `replica` label.

**Hint:** Inspect `external_labels`, `alert_relabel_configs` applied before sending, and Alertmanager cluster/dedup settings. Only drop the `replica` label when these are genuinely two replicas of the same alert source.

**Exercise E — Rule exists in file but is inactive.** `promtool check rules` PASSES, yet `/api/v1/rules` shows no rules.

**Hint:** Check whether `rule_files` points to the right file at the **path inside the container**, whether the file is mounted, and whether the server reloaded successfully. Also check `/api/v1/status/config`.

## 11. Pre-Production Checklist

- [ ] `scrape_configs` covers all critical jobs; discovery targets are actually found.
- [ ] `job_name` is unique; `job`/`instance`/`service` labels are clear with reasonable cardinality.
- [ ] `scrape_interval` and `scrape_timeout` are intentional; scrape endpoints use TLS/auth where required.
- [ ] Clear distinction among `relabel_configs`, `metric_relabel_configs`, `alert_relabel_configs`, and Alertmanager target relabeling.
- [ ] `rule_files` points to valid files/globs existing in the runtime environment; `promtool check config` and `promtool check rules` PASS.
- [ ] Alerting rules tested for low traffic, missing data, counter resets, and real time windows.
- [ ] `alerting.alertmanagers` uses correct DNS/port/scheme/API/auth; active/discovered Alertmanagers verified.
- [ ] Alertmanager has proper routes/receivers and has been safely tested end-to-end.
- [ ] HA/external monitoring plan exists to detect Prometheus down, Alertmanager down, or telemetry loss.
- [ ] Configuration is version-controlled, secrets are protected, changes are validated, and reloads/restarts are controlled.
- [ ] Reviewed `/targets`, `/rules`, `/alerts`, and corresponding APIs after changes.
- [ ] Removed always-firing smoke-test rules from production configuration.

**Key takeaway:** `scrape_configs` brings data into Prometheus; `rule_files` turns that data into aggregated metrics or alert conditions; `alerting.alertmanagers` delivers alerts to the notification-processing system. The three blocks work together properly only when **targets are scrapable, rules are actually loaded, alerts transition to firing, and Alertmanager receives/routes accurately**.

## References

1. [Prometheus — Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
2. [Prometheus — Getting started: scrape jobs and recording rules](https://prometheus.io/docs/prometheus/latest/getting_started/)
3. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
4. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
5. [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
6. [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
7. [Prometheus — Alertmanager concepts](https://prometheus.io/docs/alerting/latest/alertmanager/)
8. [Prometheus — Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/)
