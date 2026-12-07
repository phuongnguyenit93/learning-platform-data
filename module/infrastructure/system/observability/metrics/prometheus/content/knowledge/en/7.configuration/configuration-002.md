# Distinguishing Startup Flags From Reloadable Configuration

## Lesson Objectives

During Prometheus operations, although both fall under "changing configuration", some changes only require **reloading the YAML file**, whereas others strictly require **restarting the process**. Confusing these two groups can leave scrapes running on the old schedule, retention unchanged despite expectations, or queries disrupted by unnecessary restarts.

This lesson belongs to the **Configuration** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, part of the Prometheus operations path covering scraping, discovery, relabeling, and PromQL through recording/alerting rules, TSDB, Grafana, performance, and cardinality.

After this lesson, you will be able to:

1. Identify **startup flags (command-line flags)** and **runtime configuration in YAML**.
2. Determine which changes take effect after a **reload** and which require a **restart**.
3. Validate configuration files, reload them in a controlled manner, and confirm the new configuration is applied.
4. Handle failed reloads, label changes that break metric series continuity, or flags that fail to take effect.
5. Apply change workflows in service, container, or Kubernetes environments.

## 1. Two Configuration Layers of Prometheus

Prometheus typically receives configuration through **two layers with independent application mechanisms**:

- **Command-line flags:** passed when the process starts, such as the config file path, HTTP listen address, TSDB path, and retention policy. Changing flag values requires updating the launch command and **restarting** the process.
- **YAML configuration file:** pointed to by the `--config.file` flag. This file describes scrape targets, discovery, relabeling, default intervals, remote metric destinations, rules, and alert receivers. Supported configuration sections can be **reloaded** without restarting.

These two layers are related: **the `--config.file` flag specifies which file to read**, while **the contents of that file** govern how Prometheus operates many functions after startup. Changing the path in the flag and editing the contents of the active file are two distinct operations.

| Criterion | Startup Flags | Reloadable YAML File |
| --- | --- | --- |
| Where defined | `prometheus ...` command, systemd unit, container/Pod args | File pointed to by `--config.file` and referenced rule files |
| When read | At process startup | At startup and on each successful reload |
| Examples | `--web.listen-address`, `--storage.tsdb.path`, `--storage.tsdb.retention.time`, `--agent` | `global.scrape_interval`, `scrape_configs`, `rule_files`, `alerting`, `remote_write` |
| How to activate changes | Restart or replace process with new startup configuration | Reload configuration via an enabled and supported mechanism |
| Risks to manage | Process downtime, TSDB/WAL, directory path or permission changes | Syntax errors, dropped targets, label shifts, remote write stalls, or broken rules |

**Version note:** Prometheus evolves continuously; flag names, reloadable scope, and auto-reload mechanisms may vary across versions. Check `prometheus --version`, `prometheus --help`, and documentation for your exact version before applying changes in production. Do not assume that saving a YAML file means Prometheus is using the new YAML.

## 2. Startup Flags: Process Lifecycle Decisions

Example of running Prometheus Server in a lab environment:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --storage.tsdb.retention.time=15d \
  --web.listen-address=127.0.0.1:9090 \
  --web.enable-lifecycle
~~~

The example command uses Unix/Linux shell syntax. On Windows, Docker, or systemd, parameter-passing syntax differs, but **the meaning of the flags remains the same**.

| Flag | Practical Effect | What If Modified? |
| --- | --- | --- |
| `--config.file` | Selects the main YAML file | Restart to change the **file path**; contents of the currently selected file can be reloaded |
| `--web.listen-address` | Selects IP and port for HTTP/PromQL API | Restart to change the listening socket |
| `--web.external-url` | Sets the public URL when behind a reverse proxy | Restart to change the URL |
| `--web.enable-lifecycle` | Enables lifecycle management endpoints such as `/-/reload` | Restart to enable/disable |
| `--storage.tsdb.path` | Selects local data directory for Server mode | Restart; must manage directory permissions and data |
| `--storage.tsdb.retention.time` | Limits time retention for local TSDB data | Restart to change value |
| `--storage.tsdb.retention.size` | Limits storage size retention for local TSDB data | Restart to change value |
| `--query.max-concurrency` | Limits maximum concurrent queries | Restart to change value |
| `--log.level` | Adjusts process log level | Restart to change flag value |
| `--agent` | Runs Agent mode specialized for scraping and remote write | Restart; switching modes also requires redesigning storage and querying |

For instance, changing `--storage.tsdb.retention.time=15d` to `30d` in a manifest or service unit **cannot be applied with POST `/-/reload`**. You must update the launch command and restart/recreate the process. Verify sufficient disk capacity and data scope after restarting: changing retention does not recover data already deleted by the TSDB.

Prometheus Server mode includes a local TSDB to serve PromQL and recording/alerting rules. **Agent mode** retains collection and forwarding via remote write, but does not provide PromQL querying or local rule evaluation the way Server mode does. Therefore, switching `--agent` should not be treated like changing an ordinary scrape parameter.

## 3. Runtime YAML: Scrape, Rules, Alerting, and Remote Write

Suppose `/etc/prometheus/prometheus.yml` contains the following:

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    environment: lab
    cluster: training-01

rule_files:
  - /etc/prometheus/rules/checkout.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: checkout
    metrics_path: /metrics
    scrape_interval: 20s
    static_configs:
      - targets:
          - "checkout-1.internal:9100"
          - "checkout-2.internal:9100"
        labels:
          team: payments
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*"
        action: drop
~~~

Key details in this example:

- `global.scrape_interval` sets a 15-second default; the `checkout` job overrides it with 20 seconds, while the `prometheus` job uses the default.
- `scrape_timeout` must suit the scrape interval; here, 10 seconds is shorter than both intervals.
- `rule_files` lists rule files. When editing rule contents, ensure Prometheus reloads configuration/rules using your deployment's mechanism.
- `static_configs` specifies fixed targets and labels. With `kubernetes_sd_configs`, `consul_sd_configs`, `file_sd_configs`, and other supported discovery types, targets can change continuously according to the discovery source.
- `metric_relabel_configs` in the `checkout` job drops samples whose names begin with `debug_` **before ingestion**. This reduces stored series, though dropped metrics are no longer available for PromQL, recording rules, or remote write from the filtered data.

A recording/alerting rule referenced in `rule_files` might look like:

~~~yaml
groups:
  - name: checkout-availability
    interval: 30s
    rules:
      - record: checkout:up:ratio
        expr: avg(up{job="checkout"})
      - alert: CheckoutScrapeFailing
        expr: up{job="checkout"} == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus cannot scrape {{ $labels.instance }}"
~~~

This is a **syntax example**, not a complete production alert suite. The `up == 0` alert only sees targets that still exist in data but fail to scrape; if a target disappears from discovery, you need expected-target checks, `absent()`, or appropriate discovery monitoring. The `avg(up)` recording rule is also just a **scrape health** indicator and does not fully represent service SLO compliance.

Other YAML sections commonly reloaded include:

| Configuration Section | Effect | What to Confirm After Reload |
| --- | --- | --- |
| `scrape_configs` | Targets, interval, path, auth, TLS, discovery | Expected targets appear; `up` and sample counts are reasonable |
| `relabel_configs` | Label transformations or target filtering before scrape | No unintended target drops or label corruption |
| `metric_relabel_configs` | Sample transformation/filtering before ingestion | Critical metrics for SLOs and alerts remain intact |
| `rule_files`, `global.evaluation_interval` | Loading and periodic evaluation of rules | Valid rules, groups evaluating, no query errors |
| `alerting.alertmanagers` | Specifies where alerts are sent | Alerts routed to the right Alertmanager |
| `remote_write` | Sends metrics to a remote backend | No sustained backlog, backend receives expected data |
| `remote_read` | Connects to a compatible read backend | Queries work, performance and access permissions are correct |

**Common confusion about discovery:** updating the **contents of a file** watched by `file_sd_configs` can be detected automatically by file discovery without necessarily reloading all of `prometheus.yml`. However, changing the **`file_sd_configs` block itself** in the main YAML still requires a configuration reload. Other discovery sources also have their own update lifecycles; distinguish **discovery refresh** from **configuration reload**.

## 4. How Does Reloading Work?

When a reload is requested, Prometheus re-reads the configuration file currently pointed to by `--config.file`, parses and validates its contents, and applies reloadable parts if valid. Some components may be reset during application, so even though reloading avoids restarting the whole process, it can still have brief impacts on scraping, rules, or remote write. If configuration errors are detected, Prometheus reports a reload failure; do not assume new contents are applied merely because a command was sent.

Two common ways to trigger a reload manually:

**Method A: SIGHUP signal on supported operating systems**

~~~bash
# Linux example: replace <PID> with the actual PID of the prometheus process.
kill -HUP <PID>
~~~

**Method B: HTTP lifecycle endpoint**

~~~bash
# Works only when the process was started with --web.enable-lifecycle.
curl --fail --silent --show-error \
  --request POST \
  http://127.0.0.1:9090/-/reload
~~~

`SIGHUP` is a Unix/Linux mechanism; this command cannot be assumed to work on Windows. In containers/Kubernetes, use a signaling or HTTP mechanism appropriate to the process namespace, network, and operational permissions. **HTTP reload must be protected**: place Prometheus behind an administrative network, authentication/reverse proxy, or appropriate loopback binding. The `--web.enable-lifecycle` flag also exposes other lifecycle features, so never expose this endpoint to the public Internet.

Some releases and deployment tools include mechanisms that automatically watch file changes and trigger reloads. Do not rely on that unless you have verified your running version, flags, and reloader tool. To be certain, inspect **the reload timestamp and reload status**, rather than just checking the file on disk.

### How to Confirm Prometheus Is Actually Using the New Configuration

Prometheus exports self-monitoring metrics, which typically include:

~~~promql
# 1 when the most recent reload succeeded, 0 when it failed.
prometheus_config_last_reload_successful

# Unix timestamp of the most recent successful configuration reload.
prometheus_config_last_reload_success_timestamp_seconds
~~~

Use these alongside **Status → Configuration**, **Status → Targets**, the Rules page, and process logs to cross-check. If you changed targets, confirm new targets are discovered and scraped; if you changed rules, confirm groups/rules appear on the Rules page; if you changed remote write, check queues and the backend. A metric showing the last reload succeeded **does not automatically prove all business changes are semantically correct**.

## 5. Safe YAML Change Workflow

Suppose you need to add `checkout-3.internal:9100` to the `checkout` job. The operational workflow should include these steps:

1. **Identify where changes take effect:** check the filename actually referenced by `--config.file`, the active config, and related rule files. In container environments, paths inside the container may differ from host paths.
2. **Prepare the change:** add targets or adjust relabeling, and verify `job`, `instance`, `route`, `status_code`, and labels used in dashboards/rules.
3. **Validate before applying:** use a `promtool` version compatible with the running Prometheus.
4. **Reload:** use a signal, HTTP call, or configured reloader mechanism.
5. **Inspect results and observe:** check logs, reload metrics, Targets list, `up`, series count, rules, and remote write.
6. **If an error occurs:** restore the previous valid YAML and reload again; confirm the system returns to the desired state.

Validation commands:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
promtool check rules /etc/prometheus/rules/checkout.yml
~~~

`promtool check config` validates the Prometheus configuration and can catch many errors in referenced rule files. `promtool check rules` validates individual rule files being edited. Passing syntax checks still **does not replace** verifying that targets are actually reachable, the remote-write backend accepts samples, labels remain appropriate, or PromQL reflects the intended logic.

After reloading, basic PromQL checks to cross-verify are:

~~~promql
# Check scraping for each instance in the job.
up{job="checkout"}

# Determine how many series currently exist for the job in up results.
count(up{job="checkout"})

# Check current series count in the TSDB head (Server mode).
prometheus_tsdb_head_series
~~~

If 3 targets are expected but only 2 `up` series appear, check discovery and relabeling—do not conclude "the third target has up = 0". `up = 0` only appears for targets known to Prometheus whose scrape failed. With metric relabeling changes, check retained metrics per job and instance.

## 6. Workflow for Changing Flags That Require a Restart

Suppose you need to change retention from 15 days to 30 days and move Prometheus to port 9091. These are **flag** changes:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --storage.tsdb.retention.time=30d \
  --web.listen-address=127.0.0.1:9091
~~~

To take effect, update the launch command in your service manager/manifest and **restart or recreate** the process. Check these prerequisites before acting:

- Disk space fits the retention and actual cardinality. Longer retention can increase disk usage; deleted blocks cannot be recovered.
- Keep the same TSDB path and volume if you want to retain existing data; do not accidentally initialize an empty directory or mount with wrong permissions.
- Check whether Grafana, reverse proxies, health checks, firewalls, or other scrapers depend on port 9090; those components must be updated accordingly.
- Check whether the deployment has redundancy/HA; evaluate the impact of downtime, WAL replay, and rule evaluation schedules when the process comes back up.
- If using remote write, verify the queue drains backlog and the backend does not suffer prolonged missing samples after restart.

In Kubernetes, flags usually reside in `args` inside a Deployment/StatefulSet Pod template. Changing `args` creates new Pods via controller rollout; editing only a ConfigMap containing YAML does not necessarily restart the process. If a ConfigMap is mounted via `subPath`, changes may also not appear automatically inside the mounted file: verify the actual volume update and reloader behavior.

In some environments, charts or operators generate `prometheus.yml` from custom resources. In that case, **the source of truth to edit is the configuration managed by the chart/operator**, rather than editing the generated file directly inside the container only for the next reconcile to overwrite it.

## 7. Practical Scenarios: Deciding Between Reload and Restart

| Change Request | Appropriate Action | How to Verify Afterward |
| --- | --- | --- |
| Change `checkout` job scrape interval from 20s to 30s | Edit YAML, validate, reload | New targets scrape at expected interval; check sample freshness |
| Add or remove targets in `static_configs` | Edit YAML, validate, reload | Targets and `up` reflect the expected target set |
| Rename `route` label via `metric_relabel_configs` | Edit YAML, validate, reload | PromQL, dashboards, alerts, and cardinality remain appropriate |
| Change recording rule expression or alert `for` duration | Edit rule file, validate, reload | Rule status, query results, and alerts reflect new logic |
| Change `remote_write` endpoint | Edit YAML, validate, reload | Destination backend receives samples, queue does not build backlog |
| Change `--storage.tsdb.retention.time` | Change flag, restart | Process runs with new flags and retention/disk looks healthy |
| Change `--web.listen-address` | Change flag, restart | API and Grafana reach the new address |
| Enable `--web.enable-lifecycle` | Change flag, restart | `POST /-/reload` works over a protected management path |
| Edit a file watched by `file_sd_configs` without changing job config | Let file discovery update via its own mechanism | Targets list reflects the updated discovery file |
| Switch from Server mode to Agent mode | Redesign data flow, change flag, restart | Agent sends remote write; external system handles queries/rules |

### Example A — Reload Reports a Syntax Error

You edit `scrape_configs` with wrong YAML indentation. When `promtool check config` reports an error, stop before reloading and fix it immediately. If only caught after triggering a reload, inspect error logs, fix or restore the known-good YAML, trigger reload again, and check `prometheus_config_last_reload_successful`. Never treat an HTTP endpoint accepting the request as success.

### Example B — Reload Succeeds, Dashboards Go Blank

You rename the `service` label to `app` using relabeling. Prometheus may reload cleanly, yet a Grafana query `sum by (service) (...)` stops returning expected results because new time series carry a different label set. Cross-check label structure in PromQL, update dashboards/rules, and consider the impact on older series within retention. This is a **configuration semantics** issue, not a syntax error.

### Example C — Changed Retention in YAML, Still Stuck at 15 Days

You arbitrarily add `retention: 30d` under `global`. That is not a valid Prometheus YAML field for TSDB retention. `promtool` will catch invalid fields. You need to change the corresponding startup flag, then restart and verify. Do not assume every operational option belongs in YAML.

## 8. What to Monitor After Every Change

A small scrape/discovery/label change can sometimes multiply series counts severalfold. For example, adding `user_id` to per-request metrics causes high cardinality even when the YAML reloads cleanly. When changing configuration, check all of these:

- **Coverage:** targets actually discovered, `up`, scrape errors, samples scraped, and dropped samples.
- **Query quality:** PromQL, recording rules, alerting rules, SLI/SLO, and Grafana dashboards still yield semantically accurate numbers.
- **Resources:** active series count, ingestion rate, CPU/RAM, WAL/TSDB size, rule evaluation duration, and query latency.
- **Remote write:** latency, queue/backlog, send errors, retries, label configuration, and backend compatibility.
- **Operational safety:** credentials in config should use proper secret mechanisms and file permissions; restrict lifecycle endpoints; keep a tested rollback path.

Also distinguish **reloading Prometheus** from updating **Alertmanager** and **Grafana** configurations: each component has its own configuration, reload, and deployment mechanism. Reloading Prometheus does not automatically update the internal configuration of those tools.

## 9. Self-Check Exercises

**Exercise 1.** You changed `scrape_interval: 15s` to `30s` in `prometheus.yml` and `promtool check config` succeeded. Afterward, graphs still show samples 15 seconds apart. What must you verify?

**Hint:** Verify the process uses the right file via `--config.file`; whether configuration was reloaded; whether the job has its own `scrape_interval` overriding global; and inspect actual targets/scrapes.

**Exercise 2.** You need to reduce local TSDB retention from 30 days to 7 days without losing data that has not been backed up yet. Can HTTP reload solve this immediately?

**Hint:** Retention is a startup flag. Plan data protection before changing the flag and restarting; shorter retention can cause older data to be deleted under the new policy.

**Exercise 3.** You see `prometheus_config_last_reload_successful == 1`, yet `up{job="checkout"}` has no series left. Why?

**Hint:** A successful reload only means the configuration was accepted. Targets may have been dropped by discovery or relabeling, or the job/labels were renamed. Check Targets, existing labels, and the discovery source.

**Exercise 4.** A team adds `--web.enable-lifecycle` to a service unit file and immediately sends `POST /-/reload`, getting an error. Where is the mistake?

**Hint:** Flags are only read at process startup. You must restart the service properly, protect the administrative endpoint, and only then use HTTP reload for YAML changes.

## 10. Application Checklist

- [ ] Know the Prometheus version and actual startup command.
- [ ] Classify the change as **flags requiring restart**, **YAML needing reload**, or **discovery data updated separately**.
- [ ] Back up or commit the pre-change configuration in version control.
- [ ] Validate YAML with `promtool check config` and rule files with `promtool check rules`.
- [ ] Trigger reload or restart via the mechanism appropriate for your environment.
- [ ] Inspect reload results, logs, and Targets/Rules status instead of only checking command exit codes.
- [ ] Verify `up`, labels, series count, critical queries, and alerts.
- [ ] For remote write, confirm the backend receives data and queues are not accumulating sustained backlog.
- [ ] For restarts, verify TSDB path, retention, endpoints, access permissions, and HA impact.
- [ ] Have a verified rollback ready if the change misses its goal.

**Key takeaway:** the difference between reload and restart stems from **where a parameter is declared and its application lifecycle**. Use YAML for reloadable scrape/discovery/relabeling/rules/remote write work; use flags for process characteristics, HTTP listeners, and TSDB settings that require a restart. To operate safely, **validate first, trigger the right mechanism, and verify with data after the change**.

## References

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Getting started and reloading configuration](https://prometheus.io/docs/prometheus/latest/getting_started/)
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
