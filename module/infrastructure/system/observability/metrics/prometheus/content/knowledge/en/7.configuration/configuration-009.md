# Reloading via SIGHUP or HTTP When the Corresponding Capability Is Enabled

## 1. Why Must Prometheus Configuration Be Reloaded?

Prometheus reads configuration from a YAML file, typically `prometheus.yml`, to determine **targets to scrape**, collection intervals, service discovery, target/metric relabeling, recording and alerting rule groups, and related integrations. When an operator edits the file on disk, **the running Prometheus process does not automatically apply every change immediately**. You must trigger a **reload** using one of two main mechanisms:

1. **Send the `SIGHUP` signal** to the **Prometheus process**.
2. **Send HTTP `POST /-/reload`**, **only when the process was started with `--web.enable-lifecycle`**.

This belongs to the **Configuration** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. Reloading lets you apply scrape, discovery/relabeling, and recording/alerting rule changes without intentionally stopping and restarting Prometheus. Still, you must understand reload limits, verify results, and restrict permissions for sending administrative HTTP commands.

### After This Lesson, Readers Will Be Able To

- Distinguish **editing a file**, **validating configuration**, **reloading**, and **restarting**.
- Use `promtool` to validate config/rule syntax before applying.
- Reload on Linux/systemd or in Docker Compose via `SIGHUP`.
- Enable and use HTTP reload **only within a protected administrative network**.
- Verify via logs, self-metrics, config APIs, and live targets/rules.
- Safely restore a previous configuration if reload fails or a syntactically valid change breaks business logic.

Official sources: [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) and [Prometheus management API](https://prometheus.io/docs/prometheus/latest/management_api/).

## 2. How Does Reload Differ From Restart?

| Action | What Happens? | Can Startup Flags Be Changed? | Common Impact |
| --- | --- | --- | --- |
| Edit `prometheus.yml` on disk | Changes file contents; running process may still use prior config | No | No runtime change until reloaded |
| `promtool check config` | Parses/validates file to catch misconfigurations | No | Does not alter running server state |
| **Reload** | Running process attempts to load new config and rule files | **No** | Does not intentionally restart server; targets/rules may change |
| **Restart** | Stops process and starts it again | **Yes**, if launch command was updated | Causes a process outage window; scrapes may miss samples |
| **Recreate container** | Creates a new container with updated Compose image/command/mounts | **Yes** | Applies Compose and command changes; ensure TSDB volume is preserved |

**Reload is not hot-reloading every program setting.** Options passed on the command line—such as `--web.enable-lifecycle`, `--storage.tsdb.path`, `--storage.tsdb.retention.time`, and certain web/storage flags—are decided at **startup**. When modifying those flags in Docker Compose or a systemd unit, you must **restart/recreate** via your process manager.

If the new YAML file is **invalid**, Prometheus reports a reload failure and **continues running with the previously valid configuration**. That lowers risk, yet is no excuse to skip testing: a *syntactically valid* file can still point to wrong targets, drop labels, alter alerts, or break dashboards.

### Recommended Change Flow

```mermaid
flowchart TD
    A["Edit config / rule files"] --> B["promtool check config<br/>and check rules"]
    B --> C{"Checks pass?"}
    C -->|No| D["Fix errors, do not reload"]
    D --> A
    C -->|Yes| E{"Only reloadable config/<br/>rules changed?"}
    E -->|No, startup flag changed| F["Plan restart/recreate"]
    E -->|Yes| G["Send SIGHUP<br/>or POST /-/reload if enabled"]
    G --> H["Check HTTP/logs<br/>and reload self-metrics"]
    H --> I{"New config<br/>applied properly?"}
    I -->|No| J["Analyze error / restore<br/>previous config"]
    J --> B
    I -->|Yes| K["Verify targets,<br/>rules, PromQL, alerts"]
```

## 3. Example Configuration File Before Reload

Suppose Prometheus runs on the same Docker network as an `api` app, while Prometheus itself exposes metrics at `localhost:9090` **inside the container**. Contents of `prometheus.yml`:

```yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: api
    metrics_path: /metrics
    scrape_timeout: 10s
    static_configs:
      - targets: ["api:8000"]
        labels:
          environment: lab
```

In this sample:

- `global.scrape_interval: 30s` sets the default scrape cadence; individual jobs can override it.
- `evaluation_interval: 30s` sets the default rule evaluation cadence.
- `rule_files` tells Prometheus to read rule files inside the container.
- The `prometheus` job self-scrapes the server; the `api` job scrapes the app via Docker service DNS.
- `scrape_timeout: 10s` must not exceed its corresponding `scrape_interval`.

**Change task:** to sample more frequently, edit:

```diff
 global:
-  scrape_interval: 30s
+  scrape_interval: 15s
   evaluation_interval: 30s
```

After saving the file, **do not assume the interval has changed** merely because the file on the host is updated. Run `promtool`, trigger a reload, and inspect the running config.

### Checking Which File the Process Actually Uses

The `--config.file` startup flag determines which file Prometheus reads. The path inside a container **may differ** from the host path due to bind mounts; check your service's mounts and startup args. Example Compose mount:

```yaml
volumes:
  - ./prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
  - ./prometheus/rules:/etc/prometheus/rules:ro
command:
  - "--config.file=/etc/prometheus/prometheus.yml"
  - "--storage.tsdb.path=/prometheus"
```

Editing `./prometheus/prometheus.yml` on the host updates the bind-mounted file inside the container; **editing the file does not trigger a reload automatically**. If the file was **COPY'd into the image** at build time instead of bind-mounted, you must build/deploy a new image/container to bring the new contents into runtime—reloading the old process will not pull files from a new image.

## 4. Mandatory Step: Validate Configuration With promtool

Before touching the running process, validate syntax and referenced rule files.

### On Linux or a Host With promtool

```bash
promtool check config /etc/prometheus/prometheus.yml

# You can also validate a single rule file separately:
promtool check rules /etc/prometheus/rules/alerts.yml
```

`promtool check config` validates configuration against the `promtool` version's schema and checks referenced rule files (unless disabled via flags). `promtool check rules` is handy when modifying recording/alerting rules and wanting an isolated check. Run **a `promtool` version matching the server** or closely compatible with the server's config schema; an outdated `promtool` may reject newer fields.

### In Docker Compose

Suppose the `prometheus` service is running and the file is mounted at `/etc/prometheus/prometheus.yml`:

```powershell
docker compose exec prometheus /bin/promtool check config /etc/prometheus/prometheus.yml
```

If the server is not running yet, use a temporary container with the same service definition and bind mounts:

```powershell
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml
```

Proceed only when the command exits with **exit code 0** and no errors. These checks do not verify whether `api:8000` is reachable, TLS certificates are valid, or remote write permissions work. This is a **static check**; verify at runtime after reloading.

### Common Errors During `check config`

| Error | Why It Happens | Resolution |
| --- | --- | --- |
| Bad YAML indentation | Invalid structure in `scrape_configs` or `static_configs` | Fix indentation levels; never insert tabs |
| Unsupported field | Using a newer Prometheus config field on an older binary | Check running version and matching documentation |
| Cannot read rule file | Wrong mount path, missing file, or lacking read permission | Inspect path inside runtime and file permissions |
| Invalid PromQL expression in rule | Missing parenthesis, invalid matcher, or unsupported function | Run `promtool check rules`, fix expression |
| `scrape_timeout` exceeds interval | Invalid timing configuration | Lower timeout or raise interval |

## 5. Reloading via SIGHUP: Common Mechanism on Linux

`SIGHUP` is a POSIX signal handled by Prometheus to reload configuration. The key point is sending the signal **to the actual Prometheus process**, not to a wrapper shell, unrelated process, or different container.

### Method 1 — Linux Server Under systemd

For a service named `prometheus.service`:

```bash
sudo systemctl kill --signal=HUP --kill-whom=main prometheus.service
```

This tells systemd to send `SIGHUP` to the service's **main process** without stopping the service. Unit names may vary across installations. `systemctl reload prometheus` **only works if the unit defines reload behavior**, such as `ExecReload`; never assume every unit has it configured.

If managing the process manually and you have verified the exact PID, you can use:

```bash
kill -HUP "$PROMETHEUS_PID"
```

`PROMETHEUS_PID` here is a **PID verified by the administrator**, not a guessed PID or `1` out of habit. When Prometheus runs in a container, the PID on the host and inside the container can differ.

### Method 2 — Prometheus Running in Docker Compose

Suppose `compose.yaml` has a service named `prometheus` running Prometheus directly as its main process. On the host:

```powershell
docker compose kill --signal=SIGHUP prometheus
```

Despite the command name `kill`, `--signal=SIGHUP` sends **SIGHUP**, not `SIGKILL`. If the main process handles the signal properly, Prometheus will **reload and keep running**. Never omit the signal flag: `docker compose kill prometheus` sends a termination signal by default and is not a reload.

Verify the container stays up and inspect logs:

```powershell
docker compose ps prometheus
docker compose logs --tail=100 prometheus
```

**Requirement:** the image/entrypoint must forward signals to the Prometheus process. If Compose uses a wrapper like `sh -c "prometheus ..."` without `exec`, PID 1 may be the shell and sending `SIGHUP` to the container is not guaranteed to reach Prometheus. Prefer exec-form `command` and inspect logs afterward.

### Method 3 — Standalone Container

If you have a standalone Prometheus container with a verified name:

```bash
docker kill --signal=HUP prometheus-server
```

Here `prometheus-server` is an **example container name**, not a required service name. Signal behavior mirrors Compose. This reloads **one process/container**; it does not modify host files or roll out other replicas.

## 6. Reloading Over HTTP: Lifecycle Capability Must Be Enabled at Startup

Prometheus provides the `/-/reload` administrative endpoint. To use it, the server must be **started with the startup flag**:

```text
--web.enable-lifecycle
```

This flag is **disabled by default**. When disabled, HTTP reload is **unavailable** even though `/api/v1/query` and the web UI continue working. The required HTTP method is **POST**, not GET:

```bash
curl --request POST http://127.0.0.1:9090/-/reload
```

On Windows PowerShell:

```powershell
curl.exe -i -X POST http://127.0.0.1:9090/-/reload
```

`-i` displays the **HTTP status** and response body, including error details. A successful response indicates the server accepted the request and processed the reload; still check self-metrics/APIs/targets/rules to confirm business outcomes.

### Safely Enabling HTTP Lifecycle in a Docker Compose Lab

Example `prometheus` service section in `compose.yaml` (keep remaining sections appropriate to your environment):

```yaml
services:
  prometheus:
    image: prom/prometheus:v3.5.5
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
      - "--web.enable-lifecycle"
    ports:
      # Allow access from the host loopback only in the lab.
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./prometheus/rules:/etc/prometheus/rules:ro
      - prometheus-data:/prometheus

volumes:
  prometheus-data:
```

**Security warning:** `--web.enable-lifecycle` also enables **HTTP shutdown** (the `/-/quit` administrative endpoint). Anyone able to reach these administrative endpoints according to deployment permissions can reload or stop Prometheus. Enable it only within a **trusted management network** with access controls (firewalls, authenticated reverse proxy, TLS, and network policies). Never expose these endpoints directly to the Internet, especially not via an unprotected `0.0.0.0:9090` binding in a demo.

### Changing a Startup Flag Requires Recreate, Not Reload

If a running container does **not** yet have the lifecycle flag, merely adding `--web.enable-lifecycle` to `compose.yaml` and sending `SIGHUP` will **not enable the HTTP endpoint**. Flags are read when the process starts.

After updating Compose, apply command changes via controlled recreate:

```powershell
docker compose up -d --no-deps --force-recreate prometheus
docker compose ps prometheus
```

This introduces a startup interruption. **`docker compose restart prometheus` does not apply new `compose.yaml` changes such as command/flags** unless the container is recreated. If the new config includes `--web.enable-lifecycle`, verify access restrictions before bringing the service back into use.

Only then can you send HTTP reloads for **subsequent edits to `prometheus.yml`**:

```powershell
docker compose exec prometheus /bin/promtool check config /etc/prometheus/prometheus.yml
curl.exe -i -X POST http://127.0.0.1:9090/-/reload
```

In Kubernetes, some Prometheus packaging solutions use a **config-reloader sidecar/controller** that orchestrates reloads automatically when configuration changes. Avoid enabling HTTP lifecycle or sending `HUP` directly to arbitrary pods when your platform already manages a standard workflow; respect configuration ownership and rollout procedures.

## 7. Post-Reload: Three-Layer Verification of Success

A `SIGHUP` command does not return an HTTP success/failure code for config parsing; an HTTP 2xx does not tell you whether new application endpoints are healthy. Verify **loaded configuration**, **scrape/rule health**, and **data usability**.

### Layer 1 — Prometheus Logs

```powershell
docker compose logs --tail=100 prometheus
```

Look for reload messages, loaded config path, parsing/rule loading errors, or target warnings. Log formatting and field names vary across versions; do not require log lines to match one specific example verbatim.

### Layer 2 — Configuration Self-Metrics

Prometheus provides helpful self-metrics:

```promql
# 1: most recent config reload succeeded; 0: failed
prometheus_config_last_reload_successful

# Unix timestamp of the most recent successful config reload
prometheus_config_last_reload_success_timestamp_seconds

# Seconds elapsed since the most recent successful load
time() - prometheus_config_last_reload_success_timestamp_seconds
```

`prometheus_config_last_reload_successful=1` signals success in **loading configuration**, not that scrape targets return valid data. If self-scraping is disabled or failing, selectors may be empty: **never infer success from the absence of `0`**.

Example alert monitoring the reload mechanism itself:

```yaml
groups:
  - name: prometheus-configuration-health
    rules:
      - alert: PrometheusConfigReloadFailed
        expr: prometheus_config_last_reload_successful == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus failed to load new configuration"
```

This rule works only if Prometheus scrapes itself and `rule_files` includes the rule file; if the server stops completely, internal rules cannot evaluate either. Critical deployments should monitor Prometheus availability independently.

### Layer 3 — Configuration API and Target/Rule Status

Read the **currently loaded configuration**, not the unapplied file on the host:

```powershell
curl.exe -s http://127.0.0.1:9090/api/v1/status/config
curl.exe -s http://127.0.0.1:9090/api/v1/targets
curl.exe -s http://127.0.0.1:9090/api/v1/rules
```

- `/api/v1/status/config` returns the active configuration (in JSON), letting you confirm `scrape_interval` and jobs changed.
- `/api/v1/targets` shows discovered targets, labels, and recent scrape errors.
- `/api/v1/rules` shows active recording/alerting rules and evaluation states.

In the Prometheus UI, check **Status → Configuration**, **Status → Targets**, and **Status → Rules** (menu names may vary by UI version).

Queries to verify data after reload:

```promql
up{job="api"}
scrape_duration_seconds{job="api"}
scrape_samples_scraped{job="api"}
count by (job) (up)
```

If you increased scrape frequency from 30s to 15s, seeing the new config in the API confirms the config loaded; actual sample cadence should be observed across several cycles. If a new target shows `up=0`, the reload **may have succeeded** while the connection to the target **is failing** — troubleshoot that separately.

## 8. Reloading Rule Files and Alerting: What to Verify

A common scenario is editing `recording_rules.yml` or `alerts.yml` under `rule_files` and reloading.

Example:

```yaml
rule_files:
  - /etc/prometheus/rules/*.yml
```

Inside the rule file:

```yaml
groups:
  - name: api-performance
    interval: 30s
    rules:
      - record: job:api_http_requests:rate5m
        expr: sum by (job) (rate(api_http_requests_total[5m]))

      - alert: ApiHighErrorRatio
        expr: |
          (
            sum by (job) (rate(api_http_requests_total{code=~"5.."}[5m]))
            /
            sum by (job) (rate(api_http_requests_total[5m]))
          ) > 0.05
        for: 10m
        labels:
          severity: warning
```

Before reloading, run `promtool check config` and/or `promtool check rules`. After reloading:

1. Verify group and rule names via `/api/v1/rules`.
2. Check reload self-metrics and evaluation errors in logs.
3. Read recording rule outputs via PromQL, such as `job:api_http_requests:rate5m`.
4. Check whether alerts are `inactive`, `pending`, or `firing` matching conditions and `for`.
5. If you changed labels or recording rule names, update dependent dashboards/alerts; new series **do not automatically replace historical series**.

**Do not assume an in-flight `for` timer is preserved verbatim across major rule structure or alert identity changes.** Depending on the exact edit and version, state transitions may behave differently from expectations. When updating rules in production, watch several evaluation cycles and keep a rollback plan ready.

## 9. Valid Configurations Can Still Cause Data Discrepancies

Three common examples:

### A. Changing a Job Name

```diff
-  - job_name: api
+  - job_name: checkout-api
```

Without compensating relabeling, the `job` label on scraped metrics changes from `api` to `checkout-api`. To the TSDB, these are **new series** because the label set changed. Dashboards querying `{job="api"}` can suddenly stop showing new data even though the reload succeeded.

### B. Dropping Distinguishing Labels in Relabeling

If metric relabeling causes two distinct series to share the same metric name and final label set, Prometheus **does not automatically sum the two values**. Duplicate sample/timestamp collisions and ingestion errors can occur. To aggregate across instances, use `sum by(...)` in PromQL or fix instrumentation at the source; avoid stripping distinguishing labels just to cut cardinality.

### C. Adding Targets or Changing Service Discovery

A new configuration can be valid while hostnames are wrong, TLS mismatches, or targets do not exist. Reload can still succeed while `up=0`, series counts drop, or scraped sample counts fall. Inspect `/api/v1/targets` and per-job health queries after changing discovery or target relabeling.

In larger environments, validating YAML alone is **not enough**: use staging, config reviews, tests of critical PromQL, version-controlled changes, and cardinality monitoring (`prometheus_tsdb_head_series`, `scrape_samples_post_metric_relabeling`).

## 10. Troubleshooting When HTTP Reload Fails

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `POST /-/reload` rejected (e.g., 403) | `--web.enable-lifecycle` not enabled or blocked by protection layer | Use `SIGHUP` or enable lifecycle via **safe restart/recreate** |
| HTTP 404 | URL/proxy not forwarding `/-/reload` or hitting wrong server | Check host, port, reverse proxy, path |
| HTTP 405/wrong method | Sent GET instead of POST | Use `POST` |
| HTTP 5xx or log reports reload failed | Invalid YAML/rules, unreadable file, validation failure | `promtool check config`, inspect logs, fix error |
| HTTP request succeeds yet change is missing | Wrong file edited, different mount, startup flag changed, target/label mismatch | Check `--config.file`, `/api/v1/status/config`, and mount paths |
| `SIGHUP` has no effect in Compose | Signal not reaching Prometheus due to wrapper/entrypoint | Check main process and logs; use direct process/exec form |
| New job shows `UP=0` after reload | DNS, endpoint, credentials, firewall, or TLS issue | Troubleshoot target; do not treat as parser error |
| Rule missing | Rule file outside `rule_files`, unmounted, or broken | Check file inside container, `promtool`, and `/api/v1/rules` |
| `prometheus_config_last_reload_successful` empty | Prometheus not self-scraping or scrape failing | Enable/restore self-scrape, check logs/API |

### Recovery Procedure When New Config Has Errors

1. **Do not change multiple things at once.** Identify the problematic change and preserve logs/evidence.
2. If reload was rejected, Prometheus usually remains running on the previously loaded config. Do not spam commands; fix the file **until valid** first.
3. If reload succeeded yet broke scrapes/rules, **restore the known-good YAML/rules**, using version control to prevent drift.
4. Run `promtool check config`, then re-send `SIGHUP` or HTTP reload as enabled.
5. Verify self-metrics, `/api/v1/status/config`, targets, rules, PromQL, and dashboards.
6. If the change involved startup flags or unreloadable mounts, perform a **controlled restart/recreate** instead of retrying reload repeatedly.

When rolling back a change that altered labels or metric names, series created while the broken config was active **do not disappear instantaneously** from the TSDB. Historical data remains subject to retention; account for series-identity splits when comparing charts.

## 11. Securing Admin Endpoints and Operational Practices

`/-/reload` is a **server state-mutating action**, unlike read-only PromQL queries. When lifecycle is enabled, enforce **least privilege**:

- Grant reload/shutdown access only to authorized operators or trusted automation.
- Restrict network access via loopback, firewalls, network policies, and reverse proxies; never rely on obscure URLs alone.
- Use TLS/authentication at the management boundary or web config matching your platform; never forward `/-/reload` to public endpoints.
- Do not enable `--web.enable-lifecycle` just to check `/-/ready` or `/api/v1/query` — those read endpoints **do not require** lifecycle.
- In GitOps/Prometheus Operator setups, follow your platform's configuration and reloader mechanisms; avoid ad-hoc out-of-band edits.
- Log timestamp, operator/actor, config commit, and post-reload verification results for incident audits.

**Recommendation:** if managing a single Prometheus on Linux/Docker where `SIGHUP` can be sent safely, you usually **do not need HTTP lifecycle enabled**. Enable the HTTP endpoint only when there is a clear automation need with proper network isolation and administrative access control.

## 12. Controlled Practice: Changing the Scrape Interval

Suppose a Docker Compose lab has Prometheus with a bind-mounted `prometheus.yml`, service `prometheus`, and a working `api` job. This exercise changes only the interval from 30s to 15s.

### Step 1 — Record Pre-Change State

In the UI or API, check `/api/v1/status/config` and expressions:

```promql
prometheus_config_last_reload_successful
up{job="api"}
scrape_duration_seconds{job="api"}
```

Save the working config in version control. Edit only `prometheus.yml`; do not change command, image, or volumes.

### Step 2 — Edit and Validate

Change `global.scrape_interval` to `15s`. Then:

```powershell
docker compose exec prometheus /bin/promtool check config /etc/prometheus/prometheus.yml
```

If the command reports an error, **do not reload**. Fix the file and re-check.

### Step 3 — Reload Using Exactly One Mechanism

Prefer `SIGHUP` when lifecycle is not enabled:

```powershell
docker compose kill --signal=SIGHUP prometheus
```

Or, if `--web.enable-lifecycle` was intentionally enabled and restricted to a management network:

```powershell
curl.exe -i -X POST http://127.0.0.1:9090/-/reload
```

**Do not send both commands** for the same change. If one mechanism fails, diagnose why before switching to the other.

### Step 4 — Verify

```powershell
docker compose logs --tail=100 prometheus
curl.exe -s http://127.0.0.1:9090/api/v1/status/config
curl.exe -s http://127.0.0.1:9090/api/v1/targets
```

Check `prometheus_config_last_reload_successful` and confirm the loaded `scrape_interval`. Observe several scrapes and `up{job="api"}`. Only when everything matches should you mark the change complete.

### Step 5 — Test a Failed Reload in the Lab (Never in Production)

To see automatic fallback to the prior config, intentionally introduce an error **in a test environment** using an invalid top-level key, e.g., adding `not_a_valid_prometheus_field: true` at the root of `prometheus.yml`:

```yaml
not_a_valid_prometheus_field: true
```

`promtool check config` should catch the error. If you send a reload anyway in an **isolated lab**, Prometheus will report failure and keep running the previous config. After the exercise, remove the invalid key, re-check with `promtool`, and reload the valid config. Never intentionally break configurations on systems serving users.

## 13. Reinforcement Exercises

**Question 1.** You edited `prometheus.yml` and verified the file on the host changed. Why does `/api/v1/status/config` still display the old values?

**Answer:** Prometheus applies new configuration only after a successful reload or appropriate restart. Also verify whether you edited the **exact file the process reads**, especially with bind mounts.

**Question 2.** `POST /-/reload` is rejected even though the PromQL UI works. What should you do?

**Answer:** Check `--web.enable-lifecycle`, access controls, and proxies. You can use `SIGHUP` instead. To enable the flag, update the startup command and perform a controlled restart/recreate; do not try enabling it inside `prometheus.yml`.

**Question 3.** After reload, `prometheus_config_last_reload_successful=1` yet `up{job="api"}=0`. Is that a contradiction?

**Answer:** No. A successful reload only proves the config loaded validly. Connecting to target `api` can still fail due to DNS, port, network, certificate, or endpoint issues.

**Question 4.** When editing a rule file, is sending `SIGHUP` enough to be sure alerts will work properly?

**Answer:** Not enough. Run `promtool check config`/`check rules` first, then verify groups via `/api/v1/rules`, source PromQL data, `for` duration, and pending/firing state after reload.

**Question 5.** You edit `--storage.tsdb.retention.time` in `compose.yaml` and send `SIGHUP`. Does it take effect?

**Answer:** No. That is a startup flag; recreate/restart the process with the new command and verify TSDB volumes. Reload only reloads configuration components Prometheus supports reloading.

**Question 6.** An automated pipeline wants to call HTTP reload from outside the corporate network. Should you expose port 9090 publicly and enable lifecycle?

**Answer:** No. Design a dedicated administrative path with authentication, encryption, firewall/network policies, and least privilege. Prefer internal operations or `SIGHUP` over exposing an endpoint capable of mutating state and shutting down the server.

## 14. Checklist Before Closing a Change

1. Identified the **exact Prometheus instance, config file, and server version**?
2. Classified whether the change is **reloadable config/rules** or a **startup flag requiring restart**?
3. Saved a **prior configuration snapshot** for rollback?
4. Ran `promtool check config` (and `check rules` when editing rules) with a compatible version?
5. Verified files/`rule_files` are mounted and readable **inside the runtime**?
6. Chose **`SIGHUP`** or **HTTP `POST`** appropriately, avoiding sending termination signals by mistake?
7. If using HTTP lifecycle, restricted **network, access permissions, and management paths**?
8. Checked logs, `prometheus_config_last_reload_successful`, and last successful reload timestamp?
9. Inspected `/api/v1/status/config`, `/api/v1/targets`, and `/api/v1/rules`?
10. Queried PromQL to verify `up`, business metrics, and key recording rules?
11. Evaluated impact of **changing job/instance/labels** on cardinality, series history, and Grafana dashboards?
12. Recorded results, findings, and rollback readiness in the change log?

**Takeaway:** *Changing a file does not automatically mean it is loaded*. For Prometheus running on Linux, **`SIGHUP`** reloads without enabling HTTP management endpoints. **`POST /-/reload` is available only when `--web.enable-lifecycle` is enabled at startup**, and must be strictly protected. Whichever mechanism you use, **`promtool` → reload → runtime verification** forms one unified workflow.

### Official References

- [Prometheus – Configuration: reload via SIGHUP / HTTP](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Management API (`/-/reload`, `/-/quit`)](https://prometheus.io/docs/prometheus/latest/management_api/)
- [Prometheus – Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus – HTTP API (`/api/v1/status/config` and targets/rules)](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Docker Compose – Service commands](https://docs.docker.com/reference/cli/docker/compose/)
