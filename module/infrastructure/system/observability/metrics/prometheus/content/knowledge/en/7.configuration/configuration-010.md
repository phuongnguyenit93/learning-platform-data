# Verifying Active Configuration and Behavior When New Configuration Is Invalid

You edit <code>prometheus.yml</code> to add a new scrape job, then open **Status → Targets** and do not see the job. A colleague checks the file on disk and insists "the YAML is valid". Who is right? Both of you may be observing **two different states**: *the desired configuration on the filesystem* and *the configuration actually loaded into the Prometheus process's memory*. Editing a file does not mean applying it; triggering a reload does not guarantee the reload succeeded.

In the **Configuration** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson covers verifying active configuration across layers: startup flags, YAML files, runtime HTTP APIs, self-monitoring metrics, target discovery, scraping, and rules. This is a core skill when operating Prometheus across time-series collection, service discovery/relabeling, PromQL, recording/alerting rules, Grafana, TSDB, and cardinality management.

After this lesson, you will be able to:

- Distinguish **the file being edited**, **the file Prometheus actually reads**, and **the active configuration snapshot**.
- Inspect the running configuration via <code>/api/v1/status/config</code>, startup flags via <code>/api/v1/status/flags</code>, and reload outcomes via runtime info/metrics.
- Use <code>promtool check config</code> and <code>promtool check rules</code> to catch errors before applying.
- Reload via <code>SIGHUP</code> or <code>/-/reload</code> when lifecycle is enabled, while understanding security boundaries of each method.
- Explain behavior when a new configuration is invalid during **reload** versus **startup**, and distinguish config errors from network failures making targets <code>DOWN</code>.
- Execute a reproducible lab: initial config → valid reload → intentional invalid reload → recovery → verifying effectiveness.

## 1. Three-State Model of Prometheus Configuration

Before troubleshooting, separate these three artifacts:

| State | Where Does It Live? | Question to Answer | How to Inspect |
|---|---|---|---|
| **Desired config** | Files in Git, ConfigMaps, templates, deployment vars | Which config do we want Prometheus to run? | Git diff, manifests, change review |
| **Present config file** | Filesystem **seen by the Prometheus process** | What is actually at that path? Was it mounted/updated properly? | Check <code>--config.file</code>, file inside container/pod |
| **Loaded/effective config** | State loaded by Prometheus | Which scrape/rule settings is Prometheus using right now? | <code>GET /api/v1/status/config</code>, Status → Configuration |

Depending on flags, version, and deployment method, there is another critical layer: **command-line flags**. For instance, TSDB location, web listen address, or auto-reload behavior may be controlled by flags and cannot be inferred just by opening <code>prometheus.yml</code>.

~~~mermaid
flowchart LR
    A["Git / deployment<br/>desired configuration"] --> B["Filesystem<br/>prometheus.yml and rule files"]
    B --> C["Validate<br/>promtool"]
    C --> D{"Reload / startup<br/>succeeded?"}
    D -->|"Yes"| E["Loaded configuration<br/>in Prometheus"]
    D -->|"No, on reload"| F["Log error<br/>invalid new config not applied"]
    E --> G["Targets + Rules + TSDB<br/>PromQL / Grafana"]
    F -.->|"Check current snapshot"| E
~~~

**Never conclude from a single piece of evidence.** Examples:

- The host file changed while the container mounts a **different** file: Prometheus never reads the new content.
- The container file changed without a reload, or auto-reload is off: the process keeps running the previously loaded config.
- Reload was rejected due to a format error: the new configuration is not applied.
- Reload succeeded yet the new target is unreachable: the job appears in config and Targets, yet <code>up=0</code>.
- Rules may be loaded yet evaluate no series because data is not ready or expression logic is wrong.

## 2. Identifying the Exact Process and Configuration Path

Prometheus reads its main configuration file via <code>--config.file</code>, typically defaulting to <code>prometheus.yml</code> in the working directory if omitted. In containers, <code>/etc/prometheus/prometheus.yml</code> is common, yet **never guess** from habit.

Direct startup example:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus
~~~

In Docker Compose, inspect **both `command` and `volumes`**:

~~~yaml
services:
  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus_data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"

volumes:
  prometheus_data:
~~~

In this example, editing <code>./prometheus.yml</code> in the right Compose directory updates what the container sees at <code>/etc/prometheus/prometheus.yml</code>. If you accidentally edit a copy in another folder or the bind mount points to another file, changes never reach Prometheus.

**Make sure you are querying the right Prometheus instance.** A system may have multiple Prometheus replicas, Prometheus Agent, reverse proxies, or load balancers. Querying <code>localhost:9090</code> locally, a production URL, and a pod port-forward may hit **three different servers**. Confirm the server/replica via deployment inventory, operational labels, and build/runtime info.

### Inspecting Effective Command-Line Flags

~~~bash
curl -s http://localhost:9090/api/v1/status/flags
~~~

A successful response looks like:

~~~json
{
  "status": "success",
  "data": {
    "config.file": "/etc/prometheus/prometheus.yml",
    "storage.tsdb.path": "/prometheus",
    "web.listen-address": "0.0.0.0:9090"
  }
}
~~~

This is a **condensed example**, not the entire JSON returned by the server; fields and values vary by version. This API reveals flag values of the **responding process**, especially useful when startup scripts or Helm/charts override commands. Flag values are primarily applied at startup; editing YAML or sending <code>SIGHUP</code> cannot change them.

## 3. Viewing the Loaded Configuration via HTTP API

The most important endpoint in this lesson:

~~~http
GET /api/v1/status/config
~~~

Example using `curl` and `jq`:

~~~bash
# View full JSON response.
curl -sS http://localhost:9090/api/v1/status/config

# With jq: print YAML returned by Prometheus.
curl -fsS http://localhost:9090/api/v1/status/config | jq -r '.data.yaml'
~~~

The response includes <code>status: "success"</code> and <code>data.yaml</code>, a string holding the **currently loaded configuration** re-serialized to YAML; comments from the original file are not preserved. Contents may be normalized or show explicit defaults, so **never treat byte-for-byte differences from the source file as proof of a failed reload**. Compare meaningful fields: <code>scrape_configs</code>, <code>job_name</code>, <code>static_configs</code>, <code>relabel_configs</code>, <code>rule_files</code>, <code>alerting</code>, etc.

In the Prometheus UI, **Status → Configuration** also displays the loaded configuration (exact menu labels may vary by UI version).

**Crucial distinctions:**

- <code>curl /api/v1/status/config</code> reads the **currently loaded snapshot**, not simply re-opening a file on disk.
- <code>cat /etc/prometheus/prometheus.yml</code> reads the **file currently inside the container**, which does not prove a reload succeeded.
- <code>kubectl get configmap ...</code> reads the **Kubernetes config source**, which does not prove the pod mount updated.
- <code>docker compose config</code> validates/displays the **interpolated Compose manifest**, not the Prometheus configuration actually loaded.

Config, flags, and log endpoints can expose sensitive infrastructure details. Restrict access per operational policy; never paste tokens or secrets from APIs into tickets or public dashboards.

## 4. Verifying Reload Status via Runtime Info and Self-Metrics

To determine whether the most recent reload succeeded or failed, use **two complementary sources**:

### 4.1. Runtime Information

~~~bash
curl -fsS http://localhost:9090/api/v1/status/runtimeinfo | jq '.data | {
  reloadConfigSuccess,
  lastConfigTime,
  startTime
}'
~~~

Key fields:

| Field | Meaning |
|---|---|
| <code>reloadConfigSuccess</code> | Recent success/failure result of loading/reloading configuration |
| <code>lastConfigTime</code> | Timestamp of the **most recent successful config load**, not of every attempt |
| <code>startTime</code> | Startup timestamp of the Prometheus process |

Exact fields in <code>/api/v1/status/runtimeinfo</code> can vary between versions; do not treat sample fields in docs as a fixed contract. Without <code>jq</code>, inspect the JSON response directly and locate the matching keys.

### 4.2. Two Self-Monitoring Metrics

Prometheus exports metrics about itself at <code>/metrics</code>. Two most useful metrics:

~~~promql
# 1: most recent load/reload succeeded; 0: failed.
prometheus_config_last_reload_successful

# Unix timestamp (seconds) of the most recent successful load/reload.
prometheus_config_last_reload_success_timestamp_seconds
~~~

If Prometheus self-scrapes via a job such as <code>prometheus</code>, you can query directly or filter:

~~~promql
prometheus_config_last_reload_successful{job="prometheus"}

# Seconds elapsed since the last successful reload.
time() - prometheus_config_last_reload_success_timestamp_seconds{job="prometheus"}
~~~

Do not misread the second metric: **it does not record the timestamp of the last failed reload**. After a failed reload, the timestamp **remains at the previous success time**, while <code>prometheus_config_last_reload_successful</code> switches to <code>0</code>.

If queries return nothing, first check whether Prometheus self-scrapes and uses the expected <code>job</code> label. Runtime APIs and direct HTTP <code>/metrics</code> remain useful when self-scraping is unconfigured or broken.

### Example Alert Tracking Reload Failures

~~~yaml
groups:
  - name: prometheus-configuration
    rules:
      - alert: PrometheusConfigurationReloadFailed
        expr: prometheus_config_last_reload_successful == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus failed to load new configuration"
          description: "Inspect reload logs, active config, and run promtool checks."
~~~

This rule illustrates monitoring logic. If self-scraping breaks or the metric disappears, <code>== 0</code> **may not trigger an alert**; production environments should combine <code>up</code>, <code>absent()</code>, or independent external monitoring rather than keeping all failure detection for Prometheus **inside Prometheus itself**.

## 5. Validating Configuration Before Reload: Using promtool

Prometheus ships with <code>promtool</code>. For new files, validate **before putting them into active service**:

~~~bash
# Check main config; also checks several referenced resources.
promtool check config prometheus.yml

# Check recording/alerting rule files directly when editing rules.
promtool check rules rules.yml
~~~

Key points:

- <code>promtool check config</code> validates syntax and configuration constraints, and may read/validate referenced files such as rule files depending on version capabilities.
- <code>promtool check rules</code> catches rule, YAML, or PromQL syntax errors. If config uses <code>rule_files</code>, ensure the rule files readable by **the Prometheus process** are also valid.
- On supported versions, <code>promtool check config --syntax-only prometheus.yml</code> checks only syntax per flag scope and **does not replace** full validation of referenced files and paths.
- <code>promtool</code> does not prove target DNS resolves, exporters are listening, or firewalls allow scraping. Valid configuration can still result in <code>up=0</code>.
- When checks run on a laptop while Prometheus runs in a container, rule or credential paths in config may **exist only inside the container**, producing different results. For operational certainty, validate in the same filesystem/path context or an equivalent staging image.

A valid configuration example for practice:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

If this file is saved as <code>prometheus.yml</code> and the target points to Prometheus itself, run <code>promtool check config prometheus.yml</code> before reloading. After a successful reload, the target becomes visible under Status → Targets.

## 6. Reload Methods and Usage Conditions

Saving a YAML file does not automatically update the running process in every deployment. Prometheus supports the following reload methods:

| Method | Example | Conditions/Notes |
|---|---|---|
| <code>SIGHUP</code> signal | <code>kill -HUP &lt;PID&gt;</code> | System can deliver signals to the Prometheus process |
| HTTP management endpoint | <code>curl -X POST http://127.0.0.1:9090/-/reload</code> | Must enable <code>--web.enable-lifecycle</code> |
| Auto-reload (on supported versions) | <code>--config.auto-reload</code> | Check flag on your running version and deployment setup |
| Restart/recreate | systemd, Docker, Kubernetes rollout | Re-reads config at startup; can disrupt service if new file is invalid |

### 6.1. Reloading via Signal

~~~bash
# Example on Linux; replace PID with the Prometheus process PID.
kill -HUP <PID>
~~~

With Docker Compose when **Prometheus is the container's main process**, you can signal via container tooling:

~~~bash
# Run from Docker management environment; adjust container name as needed.
docker kill --signal=HUP prometheus
~~~

This sends a signal, **not a stop command by default**; still, verify the exact container and process. Different container names, entrypoint wrappers, or supervisors can change how signals reach Prometheus.

### 6.2. Reloading via HTTP API

If Prometheus was started with <code>--web.enable-lifecycle</code>, run:

~~~bash
curl -fsS -X POST http://127.0.0.1:9090/-/reload
~~~

The endpoint requests re-reading the main configuration and rule files. By default it is **disabled**; without the flag, requests cannot trigger reload as intended. Never use HTTP GET for this endpoint: the supported method is POST (or PUT depending on management API docs).

**Security:** enabling lifecycle also exposes sensitive admin endpoints such as <code>/-/quit</code>. Never expose management APIs to the Internet or untrusted networks just for reload convenience. Prefer loopback, management networks, firewalls, authenticated reverse proxies, or sending <code>SIGHUP</code> through authorized orchestration.

### 6.3. Auto-Reload Is Not Always Enabled

Modern Prometheus versions include <code>--config.auto-reload</code> and <code>--config.auto-reload-interval</code>; command-line docs state auto-reload is **disabled by default** unless configured. Older versions, images, or Prometheus Operator may use other orchestration, such as a config-reloader sidecar automatically calling reload.

Never assume "file changed = reloaded" simply because a ConfigMap or volume mount exists. Verify via **flags**, the loaded configuration endpoint, and reload metrics. In particular, when using a sidecar, distinguish **the sidecar sending a reload request** from **Prometheus actually accepting the configuration**.

## 7. What Happens When the New Configuration Is Invalid?

Key point in official documentation: **if the new configuration is malformed/invalid, changes are not applied on reload**.

### 7.1. When Prometheus Is Running and Receives an Invalid Reload Request

Suppose Prometheus already loaded config A, and an operator edits the file to broken config B and triggers reload:

1. Prometheus attempts to read and validate config B.
2. Loading/reloading config B fails; **B does not become the active configuration**.
3. Prometheus **keeps running** with the previously applied valid configuration, barring unrelated errors.
4. <code>prometheus_config_last_reload_successful</code> becomes <code>0</code>; the last successful load timestamp does not advance.
5. Logs record the reload error; <code>/api/v1/status/config</code> confirms the old configuration remains in use.
6. Once the file is fixed and reloaded successfully, the success metric returns to <code>1</code>, the config snapshot updates, and new jobs/rules appear.

Never equate "process is still alive" with "new config took effect". Nor should you treat a failed reload as automatically rolling back the **file on disk**: broken file B remains at the config path and can break the next Prometheus restart.

### 7.2. When Prometheus Starts From Scratch With an Invalid File

If the Prometheus process **does not yet have valid config A in memory** (e.g., a newly created container or service restart), an invalid <code>prometheus.yml</code> can cause **startup failure and process exit**. This differs sharply from a failed reload in an already-running process.

At that point:

- You cannot expect Prometheus to boot from the old config just because an earlier reload succeeded.
- You may be unable to query <code>/api/v1/status/config</code>, <code>/-/ready</code>, or self-scrape metrics from an exited process.
- Fix the source file in deployment configuration, validate with <code>promtool</code>, and restart safely.

### 7.3. Distinguishing a Valid File From a DOWN Target

Example:

~~~yaml
scrape_configs:
  - job_name: service-demo
    static_configs:
      - targets: ["nonexistent-host.invalid:9100"]
~~~

This snippet is **syntactically valid**. Prometheus can load it cleanly, yet DNS resolution fails so scraping fails. In that case, **successful reload** and **<code>up{job="service-demo"} = 0</code>** occur simultaneously.

Do not conclude from `promtool check config` PASSING that networking is healthy; the tool checks **schema/syntax** rather than replacing live connectivity tests. Inspect Status → Targets and Last Error to distinguish DNS, TCP, HTTP, auth, TLS, and scrape timeouts.

## 8. Lab: Valid Reload, Invalid Reload, and Recovery

This lab assumes a test environment with Prometheus, <code>promtool</code>, `curl`, and a Prometheus API at <code>http://127.0.0.1:9090</code>. Never introduce intentional errors in production. The config file is named <code>prometheus.yml</code> and all edits are made in a **lab copy**. You can run a local binary or Docker with controlled mounts.

### 8.1. Step 1 — Create Valid Config A

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

Run <code>promtool check config prometheus.yml</code>. Start Prometheus with this file. Check:

~~~bash
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsS http://127.0.0.1:9090/api/v1/status/config | jq -r '.data.yaml'
curl -fsS http://127.0.0.1:9090/api/v1/status/runtimeinfo | jq '.data.reloadConfigSuccess'
~~~

In the PromQL UI:

~~~promql
up{job="prometheus"}
prometheus_config_last_reload_successful
prometheus_config_last_reload_success_timestamp_seconds
~~~

In a stable environment, expect self-scraping to succeed and reload success to equal <code>1</code>. If Prometheus runs in a container, <code>localhost:9090</code> in this config still refers to the **Prometheus container itself**, not the host.

### 8.2. Step 2 — Add Valid Config B

Edit <code>prometheus.yml</code> to keep the existing job and add a test job:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo-extra
    static_configs:
      - targets: ["localhost:9191"]
~~~

Suppose there is no exporter on port 9191. That is **intentional** to illustrate the difference between *loading configuration* and *scraping successfully*.

~~~bash
promtool check config prometheus.yml

# Choose a reload method suitable for your environment:
# kill -HUP <PID>
# Or, only if --web.enable-lifecycle is enabled:
curl -fsS -X POST http://127.0.0.1:9090/-/reload
~~~

After reloading, verify <code>/api/v1/status/config</code> includes job <code>demo-extra</code>, runtime <code>reloadConfigSuccess = true</code>, and success metric equals <code>1</code>.

When querying:

~~~promql
up{job="demo-extra"}
~~~

The target may return <code>0</code> because no service listens on port 9191. **This is not evidence of a failed reload.** To see the actual error, inspect the target's <code>Last Error</code>.

### 8.3. Step 3 — Intentionally Set Invalid Config C

In the **lab**, change a valid duration field to an unparseable value:

~~~yaml
global:
  scrape_interval: definitely-not-a-duration
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

Here, **the YAML itself still parses structurally**, yet <code>scrape_interval</code> is not a valid Prometheus duration. This cleanly demonstrates that "valid YAML syntax" does not guarantee "valid Prometheus config".

~~~bash
# Must report a validation error: never reload in a real deployment workflow.
promtool check config prometheus.yml

# LAB ONLY: intentionally request reloading the broken config.
# If HTTP lifecycle is enabled:
curl -i -X POST http://127.0.0.1:9090/-/reload
~~~

Expected observations:

| Check | Expected After Reloading Invalid C |
|---|---|
| <code>promtool check config</code> | **FAIL**; returns error message and non-zero exit code |
| HTTP reload / signal | Reload error in response/logs; with signals, verify via logs/metrics |
| <code>/api/v1/status/config</code> | Still reflects **previously loaded Config B**, without the bad duration |
| <code>prometheus_config_last_reload_successful</code> | <code>0</code> |
| <code>prometheus_config_last_reload_success_timestamp_seconds</code> | Remains at the previous success timestamp |
| <code>/-/ready</code> | Process usually stays ready unless an unrelated error occurred |
| <code>up{job="demo-extra"}</code> | Job from B remains configured; may still equal <code>0</code> since no exporter exists |

**Do not rely solely on the HTTP status of reload**: inspect error text, logs, success metrics, and the config endpoint. Exact status codes or messages vary across versions or signaling methods. What matters most is that **invalid Config C is not applied**, not a specific HTTP status code.

### 8.4. Step 4 — Fix the Error and Verify Recovery

Restore <code>scrape_interval: 15s</code> and keep or remove the demo job as intended. Re-run <code>promtool check config</code>; proceed only when it PASSES. Then reload and cross-check:

~~~bash
promtool check config prometheus.yml
curl -fsS -X POST http://127.0.0.1:9090/-/reload
curl -fsS http://127.0.0.1:9090/api/v1/status/config | jq -r '.data.yaml'
curl -fsS http://127.0.0.1:9090/api/v1/status/runtimeinfo | jq '.data | {
  reloadConfigSuccess,
  lastConfigTime
}'
~~~

If lifecycle is not enabled, use <code>SIGHUP</code> instead and **omit the POST command**. Verify <code>prometheus_config_last_reload_successful == 1</code> and the success timestamp updated. Leave the lab with a valid configuration both on **disk** and in the **running process**; leaving invalid C on disk risks failing the next restart.

## 9. Why Can `promtool` PASS While Live Configuration Still Fails?

To conclude "configuration is active", distinguish four types of verification:

| Verification | Answers | Cannot Answer Alone |
|---|---|---|
| <code>promtool check config</code> | Are YAML/schema and referenced resources valid? | Did Prometheus reload? Are targets reachable? |
| <code>/api/v1/status/config</code> | Which config contents did the server load? | Are exporters serving good metrics? |
| Reload metrics/runtime/logs | Did the latest load/reload succeed? | Do all rules produce semantically right business data? |
| Status → Targets/Rules, PromQL | How are discovery, scraping, rules, and series behaving? | Does Git/ConfigMap match the deployment plan? |

Common scenarios:

1. **Wrong file path:** an admin edits <code>/opt/prometheus/prometheus.yml</code> while the process runs with <code>--config.file=/etc/prometheus/prometheus.yml</code>.
2. **Mount did not update as expected:** volume mount or ConfigMap changed in the control plane while the container file stayed unchanged; mount modes like <code>subPath</code> update differently from regular mounts.
3. **Reload never triggered:** file is updated on disk, yet the reload endpoint is disabled, signals never reach the process, or auto-reload is off.
4. **Referenced rule file broken:** main config parses validly, yet rule path differs by environment or rules contain errors.
5. **Config parses yet scrape target fails:** wrong hostname, closed port, wrong <code>metrics_path</code>, or mismatched TLS/auth.
6. **Target filter drops targets:** service discovery finds targets yet <code>relabel_configs</code> drops them; no corresponding <code>up</code> series exists.
7. **Metric filter drops desired series:** target shows <code>up=1</code>, yet <code>metric_relabel_configs</code> drops the metric; not a reload problem.
8. **Config loaded yet not immediately observable:** scrape and rule evaluation intervals haven't fired yet, or TSDB/query lookback/staleness leaves expressions empty for now.

For deep verification, trace the chain:

~~~text
--config.file / flags
        ↓
config file inside runtime
        ↓
promtool / reload status / last successful timestamp
        ↓
/api/v1/status/config
        ↓
Status → Service Discovery / Targets / Rules
        ↓
PromQL: up, scrape_samples_scraped, rule metrics
~~~

## 10. Rule Configuration and Reload Behavior When Auxiliary Files Fail

Prometheus configures rule files via <code>rule_files</code>, for example:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

Rule files are loaded alongside runtime configuration. Broken rule YAML or invalid PromQL expressions can cause rule reloading to fail; invalid new rule changes are not applied. Therefore:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
promtool check rules /etc/prometheus/rules/alerts.yml
~~~

Once errors are fixed and reload succeeds, inspect **Status → Rules** or <code>/api/v1/rules</code> before checking specific recording-rule or alerting-rule series. Do not use old historical data from a recording-rule series to conclude the rule is still evaluating: historical data remains in the TSDB until retention expires, and instant queries follow lookback/staleness rules.

<code>--web.config.file</code> for Prometheus HTTP/TLS configuration belongs to a separate context from scrape/rule settings in <code>prometheus.yml</code>. Certificates, secrets, and web configs must be managed and checked with appropriate tools and paths. Never infer from `promtool check config prometheus.yml` PASSING that **every** file used by the web server is valid.

## 11. Safe Configuration Release Process

In production, avoid editing active files directly without controls. A minimal release process:

1. **Create reviewable changes:** use Git, managed templates/Helm/manifests, and separate per-environment configurations.
2. **Validate early:** run <code>promtool check config</code> and <code>promtool check rules</code> in a runtime-equivalent environment, verifying referenced paths and read/write permissions.
3. **Assess impact:** review new jobs, scrape intervals, relabeling, target counts, new metrics, and expected cardinality; avoid unbounded label growth in TSDB.
4. **Prepare rollback:** preserve verified good config and rule files along with a filesystem/container restore path; rollbacks must cover both files and affected labels.
5. **Deploy atomically:** update files atomically where possible to avoid watchers/reloaders reading half-written files during multi-file updates.
6. **Trigger reload appropriately:** signal, protected lifecycle API, or operator/sidecar mechanism; never assume auto-reload.
7. **Verify across layers:** check reload metrics/runtime info, <code>/api/v1/status/config</code>, Status → Targets, Rules, PromQL, alerts, and Grafana.
8. **Complete or roll back:** if anything fails, restore valid files on disk, re-run `promtool`, and reload. Never settle for the server merely staying alive on the old config.

### Short Post-Change Checklist

| Question | Evidence |
|---|---|
| Is this the right instance to modify? | URL/replica, flags, process, container/pod |
| Is the file read by the server accurate? | <code>--config.file</code> and file contents at runtime |
| Are config/rules valid? | <code>promtool</code> exit codes |
| Did reload execute and succeed? | Logs + success metric + last success timestamp |
| Is the new config active? | <code>/api/v1/status/config</code> reflects expected changes |
| Are targets and rules active? | Targets/Rules, <code>up</code>, PromQL data |
| Is data meaningful and cost reasonable? | Right labels, cardinality, queries, dashboards |
| Is the file on disk still safe for restart? | Re-validated config after rollback/edits |

## 12. Real-World Diagnostic Scenarios

| Symptom | What Could It Be? | Verification Action |
|---|---|---|
| Edited file yet <code>/status/config</code> stays old | Wrong file edited or not reloaded | Compare <code>--config.file</code>, mounts, logs, reload metrics |
| <code>promtool</code> errors and reload metric is 0 | Invalid new configuration | Read exact error, fix YAML/rules, re-check and reload |
| Reload succeeded yet new target is <code>DOWN</code> | DNS/TCP/HTTP/permission mismatch | Status → Targets, Last Error, test connection from Prometheus's network namespace |
| Reload succeeded yet new target is missing | Not discovered, dropped by relabel, or viewing wrong instance | Config API, Status → Service Discovery, Targets |
| Prometheus self-metrics missing in PromQL | No self-scrape, job label changed, or scrape failing | Open <code>/metrics</code> directly, check Prometheus's own <code>up</code> |
| Query still shows series from deleted rule | Historical data in TSDB or lookback | Inspect active Rules and sample timestamps |
| Runtime reload success is true yet Grafana unchanged | Dashboard uses different datasource/server or un-updated query | Cross-check datasource, labels, range/step, and server |
| Prometheus fails to come up after restart | Broken file left on disk even though prior failed reload spared running process | Inspect startup logs, run `promtool` on active file/mount |
| Reload returns 200 yet desired config still missing | Reloaded a **different** config from the edited file | Confirm file via flags, inspect <code>/status/config</code> snapshot |
| Changed TSDB parameter and sent only <code>SIGHUP</code> | Parameter is a CLI flag, not a YAML setting | Check <code>/api/v1/status/flags</code>, plan restart if needed |

**Never treat <code>/-/healthy</code> and <code>/-/ready</code> as configuration tests.** Healthy indicates the process responds to health checks; ready indicates readiness to serve queries per Prometheus criteria. They **do not confirm** a new file was applied, targets are UP, or rules produce right results.

## 13. Self-Verification Exercises

**Exercise 1 — Distinguishing three states.** A <code>prometheus.yml</code> file on the host was modified, yet <code>/api/v1/status/config</code> still shows the old job. State three possible causes: **wrong file/mount edited**, **not reloaded**, **reload failed**. Check each before editing PromQL.

**Exercise 2 — Failed reload vs. failed startup.** Prometheus is running with config A. Config B has <code>scrape_interval: definitely-not-a-duration</code>. After requesting reload, A can continue running and the success metric becomes 0. Yet if the process restarts from broken file B, **startup can fail**. Explain why "last good in memory" is not a backup copy on disk.

**Exercise 3 — Inspecting active configuration.** Use <code>GET /api/v1/status/config</code> to check whether <code>job_name: demo-extra</code> is present. Use <code>GET /api/v1/status/flags</code> to check <code>config.file</code>. These two APIs answer **two different questions**.

**Exercise 4 — Why is config valid while `up` is 0?** Job <code>demo-extra</code> targets <code>localhost:9191</code>, where no service listens. <code>promtool check config</code> PASSES and reload success = 1, yet <code>up=0</code>. Conclusion: **valid configuration, unsuccessful scrape**.

**Exercise 5 — Monitoring failed reloads.** Write the expression:

~~~promql
prometheus_config_last_reload_successful == 0
~~~

Then identify its limitation: if Prometheus's own self-scrape metrics **have no data**, the expression will not become true on its own. Design self-scrape monitoring and/or external monitoring.

**Exercise 6 — Rollback checklist.** You are asked to fix a broken rule file in production. Reasonable steps are: identify the referenced file → restore the known-good rule file on disk → run <code>promtool check config</code> and <code>check rules</code> → reload → check success metric/runtime → verify config API, Rules, and PromQL. Never stop at "error logs stopped appearing".

## 14. Official References

- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): how Prometheus uses files/flags, reloads, and behaves when new configuration is invalid.
- [Prometheus – HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/status/config</code>, <code>/api/v1/status/flags</code>, <code>/api/v1/status/runtimeinfo</code>, Targets, and Rules.
- [Prometheus – Management API](https://prometheus.io/docs/prometheus/latest/management_api/): <code>/-/reload</code>, <code>/-/healthy</code>, <code>/-/ready</code>, and <code>--web.enable-lifecycle</code>.
- [Prometheus – promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): <code>check config</code>, <code>check rules</code>, validation flags, and exit codes.
- [Prometheus – Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): <code>--config.file</code>, runtime flags, and auto-reload in applicable versions.
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): validating and reloading rule files.

**Conclusion:** never confuse "file saved" with "Prometheus applied it". A trustworthy sequence is **identify exact instance and file → run `promtool` → controlled reload → inspect runtime metrics/logs → read loaded config → verify Targets, Rules, and PromQL**. When reload encounters invalid configuration, Prometheus rejects the broken changes and the running process typically keeps the previous valid configuration; however, **the invalid file on disk remains a risk for the next restart**. Only when both *running state* and *restartability* are verified is a configuration change truly complete.
