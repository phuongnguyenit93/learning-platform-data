# Monitoring Configuration Reload Outcomes and Running Version

## 1. Operational Problem: Editing a File Does Not Mean Prometheus Applied It

Across the **OBSERVABILITY_METRICS_PROMETHEUS** module, we operate Prometheus from scraping, service discovery, relabeling, label design, and PromQL to recording/alerting rules, TSDB, Grafana, HA, and cardinality. One aspect that often gets overlooked is monitoring **Prometheus itself**: which configuration was actually loaded successfully, when the last successful reload occurred, which binary version is truly running, and whether replicas are consistent.

Suppose operations edits `prometheus.yml` to add a `payments` job. The YAML file on disk or in Git has changed, yet dashboards still show no metrics. Several causes are possible:

- The updated file **has not been mounted** into the running container.
- The updated file was mounted, but **no reload was triggered**.
- Reload **failed**, so the process continues running the previous configuration.
- Reload succeeded, but targets were **dropped by relabeling**, not discovered, or failed to scrape.
- Prometheus's container image was bumped in the manifest, yet the **old Pod has not been replaced**.
- Two Prometheus HA replicas are running **different versions or different configurations**.
- Query/Grafana is pointing at **another Prometheus instance**, not the one just modified.

Checking only `docker compose ps`, Kubernetes Pod `Running`, or HTTP `/-/ready` cannot distinguish those cases. You need to combine **config reload status, last successful reload timestamp, active config, build information, flags, and verification of effects on targets and rules**.

### Learning Objectives

After this lesson, you will be able to:

1. Read `prometheus_config_last_reload_successful` and `prometheus_config_last_reload_success_timestamp_seconds` with their exact semantics.
2. Recognize that `prometheus_build_info` reports the version/revision exposed by the running process, not the desired version in Git.
3. Distinguish preflight `promtool check config`, runtime reload, and health/readiness endpoints.
4. Use `/api/v1/status/config`, `/api/v1/status/runtimeinfo`, `/api/v1/status/buildinfo`, and `/api/v1/status/flags`.
5. Identify cases where reload succeeded yet targets/rules fail to work properly, and detect configuration drift.
6. Design recording/alerting rules and dashboards to monitor config and release state per instance.
7. Test a valid change and a failed reload in an isolated Docker Compose lab.
8. Handle version mismatch, config mount failures, GitOps rollouts, ConfigMap reloads, SIGHUP, and lifecycle endpoints.
9. Establish safe triage, rollback, audit, and release verification workflows.
10. Practice with operational scenarios, answers, a production checklist, and official references.

**Scope:** Focuses on **configuration reload outcomes and the running Prometheus version**. Other internal TSDB/query/SD metrics are mentioned only when verifying the impact of new configuration, rather than turning this into a monitoring guide for every subsystem.

## 2. Four Distinct States to Track

| State | Question | Appropriate Source of Evidence |
| --- | --- | --- |
| **Desired** | Which config and image do Git/Helm/ConfigMaps intend? | Manifest, Git commit, release controller |
| **On-disk** | Inside the container, what content does `--config.file` point to? | Mount/volume/file inspection inside the exact container |
| **Active** | What config did the process **load and apply**? | `status/config`, reload metrics, runtime info |
| **Observed behavior** | Do new jobs/targets/rules behave as intended? | `/targets`, `/rules`, `up`, rule metrics, and sample queries |
| **Running binary** | Which version/revision is the process actually executing? | `prometheus_build_info`, `status/buildinfo`, runtime image digest |

Never collapse those evidence sources into a single "deployment succeeded" badge. A new Git commit does **not** prove a reload succeeded; a successful reload does **not** prove new targets are scraping; an image tag in a manifest does **not** prove the new process has started.

### Change Path Diagram

```mermaid
flowchart LR
  G["Git/Helm desired config"] --> V["Preflight: promtool"]
  V --> F["File/ConfigMap mounted"]
  F --> R["Reload: SIGHUP or POST /-/reload"]
  R --> M{"Reload succeeded?"}
  M -->|"Yes"| A["New active config"]
  M -->|"No"| OLD["Previous config stays active"]
  A --> T["Targets / Rules / Series"]
  OLD --> AL["Alert and investigate"]
  B["Image deployment"] --> P["Process binary"]
  P --> BI["Build info / version"]
```

**Two separate tracks:** changing YAML/rule files can usually be reloaded; **changing immutable binary flags or the Prometheus version** requires restarting or rolling out the process properly. A reload never turns an old image into a new version.

## 3. Core Configuration Reload Metrics

Prometheus exposes self-metrics at `/metrics`. When Prometheus scrapes itself, those series are written to local TSDB.

```text
# HELP prometheus_config_last_reload_successful Whether the last configuration reload attempt was successful.
# TYPE prometheus_config_last_reload_successful gauge
prometheus_config_last_reload_successful 1

# HELP prometheus_config_last_reload_success_timestamp_seconds Timestamp of the last successful configuration reload.
# TYPE prometheus_config_last_reload_success_timestamp_seconds gauge
prometheus_config_last_reload_success_timestamp_seconds 1765000000
```

Numbers are **illustrative**, not actual lab timestamps.

| Metric | Meaning | Values / Key Points |
| --- | --- | --- |
| `prometheus_config_last_reload_successful` | Whether the **last reload attempt** succeeded | Gauge `1` success, `0` failure |
| `prometheus_config_last_reload_success_timestamp_seconds` | Unix seconds timestamp of the **last successful reload** | Does not necessarily change after a failed reload attempt |
| `prometheus_build_info` | Build info of the running Prometheus binary | Gauge `1` with labels like `version`, `revision`, `branch`, and Go/platform info depending on version |
| `process_start_time_seconds` | Process start timestamp | Distinguishes config reload from process restart |
| `up{job="prometheus-self"}` | Self-scrape success or failure | Insufficient to conclude config is valid or a new build is running |

**Do not confuse the timestamp of the last successful reload with the timestamp of the last reload attempt.** When a new attempt is rejected, `prometheus_config_last_reload_successful` can drop to `0` while the **last successful reload timestamp remains unchanged**.

### Querying via PromQL

```promql
prometheus_config_last_reload_successful{job="prometheus-self"}
```

```promql
prometheus_config_last_reload_success_timestamp_seconds{job="prometheus-self"}
```

```promql
time() -
prometheus_config_last_reload_success_timestamp_seconds{job="prometheus-self"}
```

The last expression returns **seconds elapsed since the last successful reload** at evaluation time. A large number is **not automatically an error**: an instance whose config has remained stable for 30 days can still be healthy.

## 4. Handling Three Cases: Success, Failed, and Missing

| Scenario | Self `up` | Last reload success | Success timestamp | Interpretation |
| --- | ---: | ---: | --- | --- |
| Process running, config loaded cleanly | 1 | 1 | Has success time | Proves only that loading succeeded |
| Process running, latest reload attempt failed | 1 | 0 | Usually retains previous timestamp | Intended config is not applied yet |
| Process cannot scrape itself | 0 or no series | May be stale/absent | May be stale/absent | Never infer "reload succeeded" from old metrics |
| Config edited without triggering reload | 1 | 1 | Retains old timestamp | **Drift between file and active config** may exist |
| Reload succeeded, target job misconfigured | 1 | 1 | Updated | Reload OK **does not equal scrape OK** |
| Process restarted with new image | 1 once back | 1 if startup config valid | New timestamp | Must verify `build_info` + `process_start_time_seconds` |

### Safe Alert for Reload Failure

```promql
prometheus_config_last_reload_successful{job="prometheus-self"} == 0
```

This expression preserves each failing series. Use `for: 2m` or a suitable window to avoid transient noise, keeping in mind how failed reloads behave: `0` can persist until a subsequent reload succeeds.

### Why `absent` Differs From `==0`

```promql
absent(prometheus_config_last_reload_successful{job="prometheus-self"})
```

This signals when **no matching series exists at evaluation time**, rather than when a reload attempt failed. When Prometheus dies, a rule engine running **inside that dead Prometheus** cannot alert on itself. External monitoring, an HA Ruler, or an independent Prometheus is required for health and instance coverage.

## 5. Build Information: Where Is the Running Version Proven?

Prometheus exposes `prometheus_build_info`, for example:

```text
prometheus_build_info{
  version="3.5.0",
  revision="EXAMPLE_REVISION",
  branch="HEAD",
  goversion="goX.Y.Z"
} 1
```

This is an **illustrative schema**, not an exact revision or Go version. On a live binary, extra labels like `goos`, `goarch`, `tags`, or others may appear depending on release.

### Fleet PromQL Queries

```promql
count by (version) (
  prometheus_build_info{job="prometheus-self"}
)
```

Reports how many scraped series/instances exist per version. If the scrape config only sees one instance, do not assume it represents the entire HA fleet.

```promql
count by (cluster, version) (
  prometheus_build_info{job="prometheus-self"}
)
```

Only group by `cluster` when series genuinely carry distinct `cluster` labels. Otherwise, aggregation may merge multiple sources and distort rollout checks.

### When Does `build_info` Change?

When the process is replaced with another binary/image and the new process's self-metrics are scraped. **Reloading YAML never changes `version` or `revision`.** Flags like `--storage.tsdb.retention.time`, `--web.enable-lifecycle`, and `--config.file` belong to startup flags; changing them in a manifest without restarting the process does not make them take effect.

### Distinguishing Image Tag From Image Digest

A Helm chart may specify image tag `v3.5.0`, yet a process may still run an old image because the Pod hasn't rolled out, a container is stuck, or targets point to another replica. Conversely, mutable tags can be overwritten if registry policies permit. For release auditing, cross-check **running build info/revision, image digest, deployment revision, and start time**. `prometheus_build_info` does not directly verify image signatures or supply-chain provenance.

## 6. Four Valuable Status APIs in This Lesson

| Endpoint | Returns | Operational Question |
| --- | --- | --- |
| `GET /api/v1/status/config` | **Loaded** configuration YAML | Which rules/jobs/scrape settings are active? |
| `GET /api/v1/status/runtimeinfo` | Runtime fields like `reloadConfigSuccess`, `lastConfigTime`, `startTime` | Did reload succeed? Did the process restart? |
| `GET /api/v1/status/buildinfo` | `version`, `revision`, `branch`, `buildUser`, `buildDate`, `goVersion` per version | Which binary is truly running? |
| `GET /api/v1/status/flags` | Effective flags at process startup | Are `config.file`, web flags, TSDB retention, and log level right? |

These endpoints are part of the **Prometheus HTTP API**, commonly on port `9090`. In a simple lab:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
```

### Caveats to Know

1. `status/config` returns **serialized active configuration**, not necessarily preserving comments, ordering, or whitespace from the file on disk. Never compare raw hashes of the API JSON against a Git file hash to claim drift.
2. `runtimeinfo` has keys that vary across Prometheus versions; do not write automation assuming every key stays fixed forever.
3. `buildinfo` covers binary build info, not job or alert rule lists.
4. `flags` reflects process startup flags, **not** the full YAML configuration.
5. These endpoints can expose operational/topology details; **enforce proper access controls** and avoid pasting full responses into public logs.

## 7. Runtimeinfo: `reloadConfigSuccess` and `lastConfigTime`

Abbreviated example:

```json
{
  "status": "success",
  "data": {
    "reloadConfigSuccess": true,
    "lastConfigTime": "2026-12-06T02:00:00Z",
    "startTime": "2026-12-05T20:00:00Z",
    "serverTime": "2026-12-06T02:05:00Z"
  }
}
```

Timestamps are **illustrative only**, not reflecting a live machine. `reloadConfigSuccess` shows the last reload attempt outcome; `lastConfigTime` tracks the last successful config load; `startTime` reflects the process lifecycle. Compare them to separate:

- Successful reload without process restart: `lastConfigTime` advances, `startTime` stays constant.
- Failed reload: `reloadConfigSuccess=false`, `lastConfigTime` keeps the prior successful timestamp.
- Upgrade/restart: `startTime` changes, and `buildinfo.version/revision` may change.

If the API shows success while PromQL differs, verify **whether the API call hit the same Prometheus replica**, check scrape lag/staleness, Query API evaluation time, and proxy caching before suspecting a bug.

## 8. `status/config`: Proof of What Configuration Is Actually Active

Abbreviated response example:

```json
{
  "status": "success",
  "data": {
    "yaml": "global:\n  scrape_interval: 15s\nscrape_configs:\n- job_name: prometheus-self\n  static_configs:\n  - targets: ['prometheus:9090']\n"
  }
}
```

`data.yaml` is a **YAML string embedded inside JSON**, not a JSON object with a top-level `scrape_configs` property. Scripts must decode the JSON first, then parse the YAML content or inspect target fields deliberately.

### When the On-Disk File Differs From the API

Common causes:

1. Operators **have not triggered a reload** or the reload endpoint is disabled/blocked.
2. Reload was attempted but had **invalid YAML / invalid Prometheus config**, so the new config was rejected.
3. File is mounted at the wrong path, or Prometheus uses a different `--config.file`.
4. Kubernetes ConfigMap/Secret updated, yet a **`subPath`** volume mount does not automatically receive projected volume updates.
5. A load balancer routed the `status/config` request to **another replica**.
6. An unintended proxy cached the response.

Do not **byte-for-byte compare** `status/config` responses against Git files: YAML comments may be stripped, defaults serialized, and key order altered. Compare **semantic content** on key fields, or verify a controlled **revision marker** via active status.

### Never Dump Full Config Logs Carelessly

`status/config` can reveal internal paths, endpoints, relabeling rules, discovery metadata, and sensitive fields depending on deployment setup. Access it only over authenticated internal channels—never paste full JSON responses into public chats/tickets or export raw YAML into a `config_yaml=...` metric label.

## 9. `status/flags`: Why Changing Command-Line Flags Requires Restart

Prometheus divides configuration into two domains:

- **YAML config file:** scrape jobs, rule file references, global scrape/evaluation settings, remote write, and most reloadable settings.
- **Process flags:** file paths, web listener/`--web.enable-lifecycle`, TSDB storage settings, and startup feature toggles. Per Prometheus docs, most system parameters are **startup-only** and require restarting/rolling out the binary.

Docker Compose example:

```yaml
command:
  - --config.file=/etc/prometheus/prometheus.yml
  - --storage.tsdb.path=/prometheus
  - --storage.tsdb.retention.time=24h
  - --web.listen-address=0.0.0.0:9090
```

Changing `--storage.tsdb.retention.time=24h` to `48h` in a manifest does **not** take effect via `POST /-/reload` until the process is replaced. Verify with:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
```

The response returns keys and values as strings. Flag names can vary across releases; consult `prometheus --help` or version-matched docs instead of blindly copying flags.

### Upgrading the Prometheus Image

Changing `prom/prometheus:v3.5.0` to another image tag updates only the **desired image**. Roll out/recreate the container, then verify `buildinfo`, `prometheus_build_info`, and `process_start_time_seconds`. **Never** use a YAML reload in place of a binary upgrade.

## 10. Health, Readiness, and Reload Success: Three Different Signals

The Prometheus Management API provides:

```text
GET /-/healthy
GET /-/ready
POST /-/reload   (when --web.enable-lifecycle is enabled)
```

Per documentation, `/-/healthy` returns HTTP 200 when healthy; `/-/ready` returns 200 when Prometheus is ready to serve requests/queries. Those endpoints **do not prove the latest reload succeeded**, nor do they prove a target is discovered or an alert rule is firing properly.

### Illustrative Table

| Situation | `/-/healthy` | `/-/ready` | Reload metric | What to Do |
| --- | --- | --- | --- | --- |
| Clean startup and valid reload | 200 | 200 when ready | 1 | Verify targets/rules |
| Invalid reload while process stays up | 200 | May remain 200 | **0** | Read logs, old config remains active, fix |
| New target DOWN after valid reload | 200 | 200 | 1 | Debug SD/relabel/scrape |
| Process down | Unreachable | Unreachable | Self series stale/absent in external monitor | External probe/failover |
| LB routes to replica on old version | 200 | 200 | May be 1 | Check `buildinfo` + revision per replica |

**Never alert solely on HTTP 200.** A deployment can report "healthy" while running an **outdated config** and ignoring critical security or monitoring updates.

## 11. Reload Mechanisms: SIGHUP and the HTTP Lifecycle Endpoint

Prometheus supports:

1. Sending **`SIGHUP`** to the Prometheus process.
2. HTTP **`POST /-/reload`** (or PUT per Management API) when started with **`--web.enable-lifecycle`**.

According to the configuration documentation, if the new configuration is **invalid**, the changes are **not applied**, and the running process continues serving the previous configuration. Inspect metrics, logs, and APIs to confirm what occurred.

```bash
# Only in an isolated lab with --web.enable-lifecycle:
curl -sS -o /dev/null -w '%{http_code}\n' \
  -X POST 'http://127.0.0.1:9090/-/reload'
```

HTTP 200 indicates the reload endpoint processed the request successfully, but does not prove new jobs have targets or samples. In failure labs, HTTP may return 5xx; always cross-check `prometheus_config_last_reload_successful`, `runtimeinfo`, and logs.

### When the Lifecycle Endpoint Is Disabled

```text
--web.enable-lifecycle
```

**Disabled by default.** Never enable this flag on a publicly exposed Prometheus just for convenient `curl` reloads: it also exposes other lifecycle actions such as `/-/quit`. In Kubernetes and production, prefer a controlled rollout/reload controller, process-namespace signaling, or strict network/authentication policies.

### Things to Check When Using SIGHUP

SIGHUP signals the **running** process; it is neither a restart nor a binary swap. Inside containers/Pods, the right PID/process namespace must receive the signal. Never send signals to guessed PIDs. In a Docker Compose lab, you can run:

```bash
docker compose kill -s HUP prometheus
```

This sends SIGHUP to the container of service `prometheus`; do not run it in production without understanding signal handlers and orchestrator behavior. Never use `kill -9`, which terminates the process instead of reloading it.

## 12. Preflight With promtool: Validate Before Calling Reload

`promtool check config` validates Prometheus configuration syntax and schema against the chosen `promtool` version, including referenced rule files and supported sub-configs.

```bash
promtool check config prometheus.yml
promtool check rules rules.yml
```

In our Docker lab, we run **`promtool` from inside the exact same Prometheus image tag** to prevent schema skew between the checker and server.

### Validation Scope

| What You Need to Know | `promtool check config` | Runtime Verification |
| --- | --- | --- |
| Valid YAML/schema | Usually verifiable | Reload still reads actual mounted files |
| Rule file syntax | Verifiable; run `check rules` separately as needed | Were rule groups actually loaded? |
| Exporter reachable | **Not guaranteed** | Targets/`up`/scrape errors |
| SD permissions/discovery | Not guaranteed | `/targets`, `/service-discovery`, logs |
| New binary running | **No** | `prometheus_build_info`/buildinfo |
| Live config updated | **No** | `status/config`, reload metrics |
| Rule firing accurately | **No** | `/rules`, test data, alerts |

### Watch Out for `promtool` Version Drift

A config valid in a newer Prometheus version **may contain fields or features unknown to an older binary**. Never run only the latest `promtool` on a developer laptop and assume production will accept the reload. Match the target server binary version, validate in CI, **and** verify at runtime.

## 13. Rule Reloads Also Need Post-Success Verification

Prometheus config `rule_files` lists rule files to load:

```yaml
rule_files:
  - /etc/prometheus/rules.yml
```

When config reloads, Prometheus also reloads referenced rule files. A rule file with **bad syntax** can cause the entire config reload to fail. Conversely, a syntactically valid rule can still be semantically wrong, match zero metrics, or evaluate too slowly.

### Layer-by-Layer Verification

```bash
promtool check rules /etc/prometheus/rules.yml
```

After reload:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

And check evaluation metrics such as:

```promql
prometheus_rule_evaluation_failures_total
```

That metric tracks **rule evaluation failures** and does not replace `prometheus_config_last_reload_successful`. If a reload fails, old rule groups may keep running; inspect `/rules` and logs directly rather than assuming a dashboard displaying old rule data means the new rule loaded.

### Rule Versioning Is a Separate Requirement

Prometheus does not automatically emit a `git_commit` label on `prometheus_build_info`. To know which Git commit your rule files match, pair deployment auditing with a trusted external marker. Never attach full rule/config contents or secret hashes to time-series labels.

## 14. Config Drift: Desired, Mounted, Active, and Behavior

A configuration change needs at least **four confirmations**:

1. **CI:** desired YAML/rules pass appropriate validators.
2. **Deployment:** the mounted file inside the container actually holds the new content.
3. **Runtime:** `status/config` and reload metrics confirm the process loaded it.
4. **Behavior:** targets, rules, and PromQL reflect actual impact.

### Case Study: Green CI, Unchanged Alerts

A Git commit adds rule `HighErrorRate`. The CI pipeline runs `promtool check rules` and passes. Helm rollout updates the ConfigMap, yet the Prometheus Pod mounts `rules.yml` via `subPath`, so it never receives the new file. `prometheus_config_last_reload_successful` stays 1 from an older reload. `status/config` still lists the right `rule_files` path, yet `/api/v1/rules` lacks the new group.

**Remediation:** Check the ConfigMap mount method, checksum annotations/reloader controller, and actual on-disk file content; trigger a reload once the file updates. Do not adjust PromQL thresholds before verifying the rule actually loaded.

### Case Study: File Updated, API Still Old

The new file is mounted, yet reload is rejected due to a duplicate scrape job name or invalid duration. Logs record the error, the success metric flips to `0`, and `status/config` retains the previous config. Fix the YAML/rules, revalidate, and re-trigger reload—do not reflexively restart or delete TSDB.

## 15. Monitoring Multiple Prometheus Replicas and Detecting Version Skew

In an HA setup, two Prometheus replicas typically scrape an equivalent set of targets. During a rolling upgrade:

```text
Replica A: prometheus_build_info{version="3.5.0"} 1
Replica B: prometheus_build_info{version="3.6.0"} 1
```

This is **illustrative data**, not claiming specific releases are installed in your environment. Mixed versions can be a **valid temporary phase** of a rolling deployment. If it persists beyond the rollout window, investigate Pod rollouts, image digests, dependency compatibility, and alerting behavior.

### Grouping by Proper Scope

```promql
count by (cluster, version) (
  prometheus_build_info{job="prometheus-self"}
)
```

This is helpful when metrics carry a `cluster` label and each Prometheus has a unique `instance`. To count how many distinct versions exist per cluster:

```promql
count by (cluster) (
  count by (cluster, version) (
    prometheus_build_info{job="prometheus-self"}
  )
)
```

A value `> 1` indicates **version skew** within that cluster. Still scope cleanly by job/fleet: do not mix Prometheus servers with Thanos Ruler or exporters that happen to share similar metric names.

### Why Not Use `topk(1, ...)` to Check Rollouts?

`topk(1)` keeps only one active version, which can hide an un-upgraded replica. Always pull the **full inventory**, querying by `version,revision,instance,cluster`, and verify against expected replica counts.

### Same Version, Different Revision

Matching `version="3.5.0"` does not guarantee identical binaries: inspect `revision`, build metadata, and image digests. Rebuilds or supply-chain updates can introduce differences. Dashboards alerting on both version skew and revision skew should recognize legitimate build-platform differences rather than treating a `goversion` bump as a service outage.

## 16. Tracking Process Start and Combining Build Info With Reload

`process_start_time_seconds` is a gauge holding the process startup timestamp. It separates **config reloads** from **process restarts**.

```promql
time() - process_start_time_seconds{job="prometheus-self"}
```

returns uptime in seconds at evaluation time if samples exist.

```promql
changes(process_start_time_seconds{job="prometheus-self"}[1h])
```

detects changes in startup timestamp on the same series identity over an hour. However, if a series drops and recreates with different labels, `changes()` will not link them across identities; pair with deployment events, Kubernetes restart counts, and `buildinfo`.

### Interpretation Combinations

| Build Version | Process Start | Last Reload Timestamp | Likely Cause |
| --- | --- | --- | --- |
| Unchanged | Unchanged | Newer | Config reload on existing process |
| New | New | New | Rolling upgrade / restart |
| Unchanged | New | New | Restart using same binary |
| Unchanged | Unchanged | Unchanged | No evidence of recent reload |
| New on one replica | Unchanged on peer | Differs | In-progress rolling upgrade or drift |

**You cannot pinpoint root cause from three numbers alone:** correlate release controllers, logs, signals, Git revisions, file mounts, and targets. `process_start_time_seconds` can also originate from other exporters if `job` filtering is sloppy.

## 17. Alerting Rules: Reload Failures, Lost Self-Monitoring, and Version Skew

Example rules file for an **external** monitoring Prometheus or fleet-management Prometheus:

```yaml
groups:
  - name: prometheus-config-version-health
    interval: 30s
    rules:
      - alert: PrometheusConfigReloadFailed
        expr: |
          prometheus_config_last_reload_successful{
            job="prometheus-self"
          } == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus reload failed: {{ $labels.instance }}"
          description: "Last reload attempt failed; inspect logs and active config"

      - alert: PrometheusSelfMetricsMissing
        expr: |
          up{job="prometheus-self"} == 0
          or
          absent_over_time(
            prometheus_build_info{job="prometheus-self"}[5m]
          )
        for: 3m
        labels:
          severity: critical
        annotations:
          summary: "Missing Prometheus self-metrics"

      - alert: PrometheusVersionSkew
        expr: |
          count by (cluster) (
            count by (cluster, version) (
              prometheus_build_info{job="prometheus-self"}
            )
          ) > 1
        for: 30m
        labels:
          severity: warning
        annotations:
          summary: "Multiple Prometheus versions running in {{ $labels.cluster }}"
```

### Important Limitations of These Examples

- **Missing self-metrics rule:** `absent_over_time` with a broad selector only fires when **every matching series vanishes**, not when a **single expected replica** drops out of service discovery. Identifying a specific lost instance requires an independent expected-target inventory, such as per-endpoint probes or a desired-replicas metric.
- **Version skew rule:** assumes series carry `cluster`; without it, grouping can merge unrelated instances. Production setups should scope even more tightly (`environment`/`tenant`).
- **Running inside Prometheus itself:** if the process dies, rule evaluation dies with it; missing-metrics alerts require external monitoring or an independent HA ruler.
- `for: 30m` is an **assumed rollout window**; tune it to your real release SLO to avoid false pages during normal rolling upgrades.
- Reload-failed rules track loading status only, not whether targets or rules actually work.

### Should You Alert When No Reload Occurred Recently?

```promql
time() -
prometheus_config_last_reload_success_timestamp_seconds{job="prometheus-self"}
  > 86400
```

This only makes sense if a **deployment policy** mandates every instance receives new config at least every 24 hours. In stable systems, going 10 days without a reload is normal. Under GitOps, compare **desired revision vs observed revision** rather than inferring drift from last-reload age.

## 18. Recording Rules: Standardizing Dashboards Without Masking Failure Sources

Across multi-instance deployments, a recording rule can count replicas failing reload:

```yaml
groups:
  - name: prometheus-configuration-observability
    interval: 30s
    rules:
      - record: cluster:prometheus_config_reload_failed:count
        expr: |
          count by (cluster) (
            prometheus_config_last_reload_successful{
              job="prometheus-self"
            } == 0
          )

      - record: cluster:prometheus_build_versions:count
        expr: |
          count by (cluster) (
            count by (cluster, version) (
              prometheus_build_info{job="prometheus-self"}
            )
          )
```

Note that `count(expr == 0)` **does not automatically produce zero series** for healthy clusters; when nothing fails, output can be empty. If a panel needs `0` per **expected cluster**, join with an inventory metric carrying expected labels or handle display explicitly; never append `or vector(0)` unconditionally on critical alerts, as that turns **missing sources** into fake "healthy" readings.

### Why Keep Per-Instance Drill-Down?

An aggregate count only says "2 of 10 replicas failed", not which instance, version, or file path. Always keep panels linking to:

```promql
prometheus_config_last_reload_successful{job="prometheus-self"}
```

```promql
prometheus_build_info{job="prometheus-self"}
```

along with a workflow to inspect logs and `status/config` on the **exact instance**. Avoid stuffing full JSON configs into metric labels for dashboards; that causes high cardinality and leaks configuration.

## 19. Designing a Grafana Dashboard for Config and Version

A dashboard should answer five questions:

| Panel | Suggested PromQL / API | Meaning |
| --- | --- | --- |
| Reload health per instance | `prometheus_config_last_reload_successful` | 0/1 outcome of last reload attempt |
| Time since last successful reload | `time() - prometheus_config_last_reload_success_timestamp_seconds` | Landmark timestamp, not an incident by itself |
| Running version/revision | `prometheus_build_info` | Distinguishes binary version and commit |
| Process uptime/restarts | `time()-process_start_time_seconds` | Separates restarts from reloads |
| Self-scrape availability | `up{job="prometheus-self"}` | Confirms self-metrics are being collected |

### Panel Design to Prevent Misreading

- **Reload Stat panel:** highlight `0` as warning, while displaying No data as **unknown/missing**, never forcing it to healthy.
- **Version table:** display `instance,cluster,version,revision`, avoiding `max(version)` (`version` is a string label, not numeric).
- **Last reload:** format Unix seconds as human-readable timestamp or age. Grafana timezone display settings do not alter timestamps inside Prometheus.
- **Annotations:** overlay CI/CD deployment rollouts from a dedicated source; do not expect `build_info` to know GitOps events on its own.
- **Drilldown:** link to runbooks and Prometheus Status APIs through an authenticated gateway—never embed credentials or tokens in panel URLs.

### Dashboards Are Not the Sole Audit Source

Grafana's Query API can cache results, point to the wrong remote cluster, or blur missing series. During incidents, compare metrics and Status APIs directly from the **target instance endpoint** alongside deployment revisions and logs.

## 20. HA and Alerting Path: Don't Rely Solely on Prometheus to Report Its Own Death

Self-scraping `prometheus:9090` works well while the process is up. Yet if Prometheus fails to start due to an **invalid startup config**, there are no self-metrics and no rule engine to alert.

```mermaid
flowchart LR
  P1["Prometheus A"] -->|"/metrics"| X["External monitoring Prometheus / Ruler"]
  P2["Prometheus B"] -->|"/metrics"| X
  X --> AM["Alertmanager"]
  AM --> OC["On-call"]
  P1 -->|"local self scrape"| L["Local diagnostic metrics"]
```

### Minimum Requirements

1. Run an **external independent probe** or management Prometheus aware of all expected replicas.
2. Probe `/-/ready`, TLS/network reachability, and inspect build/reload metrics per endpoint.
3. Compare observed replicas against **desired replica count**, not just `sum(up)`.
4. Keep Alertmanager and notification paths independent of the Prometheus being monitored.
5. With `remote_write` to a central backend, monitor the remote-write pipeline too; missing central data can stem from a dead sender or WAN issue.
6. If the external monitor is itself Prometheus, monitor it and define its failover policy as well.

**A self-monitoring metric is not an end-to-end guarantee.** Always know who watches the watcher.

## 21. Security and Audit: Lock Down Status APIs and Lifecycle Endpoints

Reading `/api/v1/status/config`, `status/flags`, `/targets`, logs, and lifecycle endpoints requires appropriate authorization:

- `status/config` can expose internal endpoints, relabeling rules, config paths, and topology.
- `status/flags` reveals startup parameters and enabled features useful to an attacker.
- `/-/reload` and `/-/quit` are **mutating management endpoints** when `--web.enable-lifecycle` is enabled.
- Prometheus supports `--web.config.file` for TLS/Basic Auth, though Basic Auth alone **is not per-label tenant RBAC**.
- Never expose port `9090` or management APIs publicly without ingress/auth; enforce strict network/IP policies.
- Apply least privilege to CI/CD, reload controllers, and service accounts; never allow Grafana viewers to invoke lifecycle APIs arbitrarily.
- With `curl`/logs, avoid printing full `status/config` outputs or sensitive headers into public CI artifacts.

### HTTPS/TLS Does Not Alter Reload Outcomes

TLS secures transport; it will not flip `prometheus_config_last_reload_successful` to 1 when config is invalid. During security incidents or auth changes, separate **API connection failures** from **config reload failures**—both matter, and they are fixed at different layers.

## 22. Lab: Distinguishing Valid Config, Successful Reload, Failed Reload, and Running Build

This lab uses **Prometheus v3.5.0** and a simple Python exporter:

```mermaid
flowchart LR
  E["Demo exporter :8000"] -->|"scrape"| P["Prometheus :9090"]
  P --> TSDB[("Local TSDB")]
  P --> SM["Self metrics /metrics"]
  SM --> P
  F["prometheus.yml + rules.yml"] -->|"SIGHUP or /-/reload"| P
  P --> S["Status APIs, buildinfo"]
  S --> C["curl / browser"]
```

Step by step, you will:

1. Start with a **valid baseline config**: `prometheus_config_last_reload_successful=1`.
2. Inspect `prometheus_build_info` and `status/buildinfo` to record the running version.
3. Change a **safe target label** to `config_stage="updated"`, validate, and reload.
4. Prove **`status/config` changes and reload success metrics/timestamps update**, while version and process start time stay constant.
5. Intentionally test an **invalid config in the isolated lab** to watch reload get rejected, the metric flip to `0`, and active config remain the previous valid version.
6. Restore the valid file, reload again, and confirm the metric returns to `1`.
7. Observe the difference between source metrics, `up`, rules, and health endpoints.

### What This Lab Does Not Do

- Does not upgrade the live Prometheus binary mid-lab; it teaches **how to verify version during rollouts**.
- Does not enable the Admin API, remote write receiver, or public HTTP access.
- Does not include credentials, PII, or production endpoints.
- Does not test config errors in production to demonstrate rollback.
- Does not claim HA or external alerting coverage since the lab runs one Prometheus instance.

### Pass Criteria

| Phase | Reload Metric | Loaded Config | Build Version |
| --- | --- | --- | --- |
| Baseline start | 1 | `config_stage=baseline` | Lab image version |
| Valid reload | 1 | `config_stage=updated` | Unchanged |
| Invalid reload | **0** | Remains `updated` | Unchanged |
| Restore + valid reload | 1 | `updated` | Unchanged |

## 23. Preparing Files and Ports for the Lab

In a terminal supporting Docker Compose V2:

```bash
mkdir -p prometheus-config-observability-lab/config
mkdir -p prometheus-config-observability-lab/exporter
cd prometheus-config-observability-lab
```

Directory structure:

```text
prometheus-config-observability-lab/
├── compose.yaml
├── config/
│   ├── prometheus.yml
│   └── rules.yml
└── exporter/
    └── exporter.py
```

### Tools and Images

| Image / Tool | Role | Notes |
| --- | --- | --- |
| `prom/prometheus:v3.5.0` | Prometheus server + image-bundled `promtool` | Tag pinned for this lab |
| `python:3.12-alpine` | Demo exporter | Stdlib only, no external dependencies |
| Docker Compose V2 | Runs services | Uses `docker compose` CLI |
| `curl` | Verifies API/HTTP status | Installed on host terminal |

The Prometheus container publishes **`127.0.0.1:9090:9090`**; the exporter listens only as `demo-exporter:8000` on the Compose network. Even bound to host loopback, containers on the shared Docker network can reach Prometheus; the lab has no auth and emits only harmless synthetic data.

### Do Not Reuse Volumes From Other Demos

The lab creates a dedicated volume to retain TSDB state across reload tests. **Never** reuse a path or volume belonging to a production Prometheus. Files in the table are **learner-created examples**, not workspace files outside this lesson.

## 24. Python Exporter: Counter and Gauge to Test Config Impact

Create `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

START = monotonic()


def make_metrics():
    seconds = max(0, int(monotonic() - START))
    lines = [
        "# HELP demo_reload_probe_total Synthetic successful events.",
        "# TYPE demo_reload_probe_total counter",
        'demo_reload_probe_total{service="checkout"} ' + str(2 * seconds),
        "# HELP demo_reload_queue_depth Synthetic queue size.",
        "# TYPE demo_reload_queue_depth gauge",
        'demo_reload_queue_depth{service="checkout"} 3',
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")


class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is supported")
            return
        body = make_metrics()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), MetricsHandler).serve_forever()
```

**Metric semantics:** `demo_reload_probe_total` is a Counter increasing at roughly 2/s by uptime; `demo_reload_queue_depth` is a constant Gauge equal to 3. Neither holds secrets, PII, or dynamic labels. On exporter restart, the Counter resets; PromQL `rate()` handles resets given enough samples.

### Why Add an Exporter?

It verifies config changes **beyond API metadata alone**: changing `config_stage` changes the labelset of `demo_*` series. Even after a successful reload, you must still verify target discovery, `up`, and raw queries.

## 25. Baseline Prometheus Configuration

Create `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s
  external_labels:
    cluster: course-config-lab

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: prometheus-self
    scrape_interval: 5s
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-exporter
    scrape_interval: 5s
    static_configs:
      - targets: ["demo-exporter:8000"]
        labels:
          config_stage: baseline
```

Explanation:

- `prometheus-self` scrapes Prometheus itself inside the Docker network.
- `demo-exporter` scrapes the Python Counter/Gauge with label **`config_stage=baseline`** marking the active config.
- `external_labels.cluster` is an outbound integration label; it **does not automatically appear on all local raw time series**. The lab does not filter local `demo_*` queries by `cluster`.
- `rule_files` loads the rule file below. If the file is missing or malformed, startup/reload can fail.

### Important Note on Marker Labels

`config_stage` is a **simulated teaching label showing how config edits alter series**, not a rule to attach every Git SHA onto all production metrics. A frequently changing label across millions of series triggers **cardinality churn, stale series, and TSDB footprint growth**. In production, use deployment metadata or a bounded inventory metric rather than injecting commit hashes into every time series.

## 26. Rules File to Verify Loaded Configuration

Create `config/rules.yml`:

```yaml
groups:
  - name: demo-config-lab
    interval: 30s
    rules:
      - record: job:demo_reload_probe:rate1m
        expr: |
          sum by (job, config_stage) (
            rate(demo_reload_probe_total[1m])
          )

      - alert: PrometheusConfigReloadFailedLab
        expr: |
          prometheus_config_last_reload_successful{
            job="prometheus-self"
          } == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Last configuration reload attempt failed"
```

With one lab Prometheus and **no Alertmanager configured**, alerts can appear in `/api/v1/alerts` once `for` elapses, though they **will not dispatch emails or chat messages**. During quick tests fixed under 1 minute, the alert may not advance from Pending to Firing; reload metric `0` is the more immediate evidence.

### Why Preserve `config_stage` in the Recording Rule?

Changing the marker from `baseline` to `updated` changes source series identity. Grouping solely by `sum by(job)` during the transition mixes old and new labelsets, especially around overlap and staleness. Keeping `config_stage` lets you **clearly see both phases** instead of mistaking it for a business Counter jump.

### Do Not Treat Syntax Alone as Working Rules

`promtool check rules` proves the rule file parses; `/api/v1/rules` proves the group loaded; you must still inspect query outputs and evaluation failures to verify intended behavior.

## 27. Docker Compose With a Lab-Only Lifecycle Endpoint

Create `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "-u", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config:/etc/prometheus:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=24h
      - --web.listen-address=0.0.0.0:9090
      - --web.enable-lifecycle
    depends_on:
      - demo-exporter

volumes:
  prometheus-data:
```

### Why Mount the Whole `./config` Directory?

Prometheus sees both `prometheus.yml` and `rules.yml` in a read-only directory mount. Prometheus **never writes** these files: you edit them on the host and trigger reloads. Mounting the directory also avoids editor atomic-rename issues common with single-file bind mounts.

### Why Enable `--web.enable-lifecycle`?

Solely to observe HTTP `POST /-/reload` in an isolated environment. Because this flag also unlocks `/-/quit`, **never copy this Compose config verbatim into production** or expose the port publicly. Production should rely on SIGHUP or a reviewed reloader/controller protected by auth and network policy.

### What `depends_on` Does Not Do

`depends_on` only orders container startup; it **does not guarantee** the exporter is ready before the first scrape. Targets may start with `up=0` briefly before flipping to `1`. Do not declare the config broken from one early startup scrape.

## 28. Validate Config/Rules With promtool and Start the Lab

Inside `prometheus-config-observability-lab`:

```bash
# Validate Compose syntax:
docker compose config

# Run promtool from the exact lab Prometheus image:
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules.yml
```

Expect both config and rules checks to pass with exit code 0. Fix any errors **before startup**. `docker compose config` validates only Compose YAML, not Prometheus scrape jobs or rule expressions.

### Start Services

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=100 prometheus
docker compose logs --tail=60 demo-exporter
```

### Probe Readiness and HTTP Endpoints

```bash
curl -fsS 'http://127.0.0.1:9090/-/healthy'
curl -fsS 'http://127.0.0.1:9090/-/ready'
```

Both should return HTTP 200 once Prometheus starts cleanly; this confirms only baseline process readiness. If Prometheus refuses to start due to invalid config, inspect **container logs** and host YAML files—never expect self-scrape metrics from a process that failed to launch.

### Why Not Verify by "Checking Grafana"?

Grafana may query another instance or serve cached responses. A working dashboard does not prove the **config revision** and **build** of the container you are operating on. In the lab, query `127.0.0.1:9090` directly.

## 29. Experiment 1: Capture Baseline Reload Status and Build Version

### A. Configuration Reload Status

```bash
curl -fsSG \
  --data-urlencode 'query=prometheus_config_last_reload_successful{job="prometheus-self"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Expect a vector returning `"1"` once self-scrape runs. If empty in the first few seconds, verify the scrape target and wait through initial **scrape/evaluation cycles** rather than guessing the metric is broken.

### B. Last Successful Load Timestamp

```bash
curl -fsSG \
  --data-urlencode 'query=prometheus_config_last_reload_success_timestamp_seconds{job="prometheus-self"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Expect a Unix timestamp in seconds; subtract from `time()` to compute age, or check `runtimeinfo.lastConfigTime` for a readable timestamp.

### C. Binary Version

```bash
curl -fsSG \
  --data-urlencode 'query=prometheus_build_info{job="prometheus-self"}' \
  'http://127.0.0.1:9090/api/v1/query'

curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
```

Expect `version="3.5.0"` if the Compose tag was pulled cleanly, matching actual build revision and Go metadata. Never fabricate revisions. If API `buildinfo` differs from scraped `build_info` labels, check time/cache/instance mapping.

### D. Query Config and Flags

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
```

`status/config.data.yaml` should show `demo-exporter` with `config_stage: baseline`. `status/flags` should display `config.file`, TSDB flags, and lifecycle flag; `runtimeinfo.reloadConfigSuccess` should be `true`.

### E. Scrape and Recording Rule

```promql
up{job="demo-exporter",config_stage="baseline"}
```

```promql
demo_reload_queue_depth{job="demo-exporter",config_stage="baseline"}
```

```promql
sum by (config_stage) (
  rate(demo_reload_probe_total[1m])
)
```

Expect `up=1`, Gauge `3`, and Counter rate ~`2/s` once enough samples arrive. Inspect:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
```

to verify the `demo-config-lab` group loaded. This supplies **behavioral evidence** alongside `reload_success=1`.

## 30. Experiment 2: Valid Reload Without Changing Prometheus Version

In `config/prometheus.yml`, edit only the static target label of `demo-exporter`:

```diff
   - job_name: demo-exporter
     scrape_interval: 5s
     static_configs:
       - targets: ["demo-exporter:8000"]
         labels:
-          config_stage: baseline
+          config_stage: updated
```

**Do not alter metric names or add sensitive values**, since the goal is solely to verify config application.

### A. Validate First

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
```

If exit code is non-zero in production, abort reload. In the lab, fix any mistake until it passes.

### B. Trigger Reload

```bash
curl -sS -o /dev/null -w 'reload HTTP status: %{http_code}\n' \
  -X POST 'http://127.0.0.1:9090/-/reload'
```

Expect HTTP 200 when config/rules are valid and the endpoint is enabled. In production, use authorized gateways rather than exposing `--web.enable-lifecycle` publicly.

### C. Verify Three Checkpoints

**Checkpoint 1 — Reload result:**

```promql
prometheus_config_last_reload_successful{job="prometheus-self"}
```

Expect `1` after the next self-scrape.

**Checkpoint 2 — Active config:**

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
```

Expect `config_stage: updated` in loaded YAML and a newer `lastConfigTime` than before reload. Compare timestamps only after actually triggering reload, rather than assuming time elapsed implies a reload happened.

**Checkpoint 3 — Observed series:**

```promql
up{job="demo-exporter",config_stage="updated"}
```

```promql
demo_reload_queue_depth{job="demo-exporter",config_stage="updated"}
```

Expect the new target `up=1` and Gauge `3` after subsequent scrapes.

### D. Verify What Should NOT Change

```promql
prometheus_build_info{job="prometheus-self"}
```

must continue showing the **same binary version and revision**. `process_start_time_seconds` should remain unchanged as well because this was a reload, not a restart. This proves **config reload and binary upgrade are distinct operations**.

### E. An Important Side Effect of Label Changes

The old series with `config_stage="baseline"` **is not deleted immediately from TSDB history**. Instant queries switch to the new series after a few scrapes and staleness handling, while `query_range` over past windows still returns `baseline` labelsets. That is another reason never to attach changing Git SHAs to **every** business series just to track rollouts.

## 31. Experiment 3: Intentionally Inducing a Broken Config — Lab Only

**Perform this only in the Docker Compose lab created here**—never push invalid config to production Prometheus just to "test rollback".

### A. Back Up the Valid File

```bash
cp config/prometheus.yml config/prometheus.yml.good
```

`prometheus.yml.good` is a **lab backup file**, unreferenced by `rule_files` and ignored by Prometheus. Keep it handy to restore `updated`.

### B. Introduce an Invalid Global Duration

In `config/prometheus.yml`:

```diff
 global:
-  scrape_interval: 15s
+  scrape_interval: deliberately-not-a-duration
   evaluation_interval: 15s
```

This is valid YAML scalar syntax yet **invalid as a Prometheus duration**, so `promtool check config` must fail. Leave everything else untouched.

### C. Verify Preflight Failure

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
```

Expect a **non-zero exit status** and an invalid-duration error. This is the desired negative test outcome. **In production, pipelines must stop here** and never trigger reload.

### D. In the Lab, Deliberately Trigger Invalid Reload to Observe Rollback Guard

```bash
curl -sS -o /dev/null -w 'reload HTTP status: %{http_code}\n' \
  -X POST 'http://127.0.0.1:9090/-/reload'
```

Expect an HTTP error (typically 5xx) and an explanatory log entry:

```bash
docker compose logs --tail=120 prometheus
```

**This step is not a recommended deployment command**; it demonstrates the runtime guardrail rejecting invalid config.

### E. Verify Process Does Not Switch to Invalid Config

```promql
prometheus_config_last_reload_successful{job="prometheus-self"}
```

Expect `0` after the next self-scrape (representing the **last reload attempt**), while:

- `/-/ready` may still return 200 since the previous config remains active.
- `status/config` still holds `config_stage: updated` and `scrape_interval: 15s` globally (the prior active YAML).
- `runtimeinfo.reloadConfigSuccess` shows `false`.
- `runtimeinfo.lastConfigTime` remains the **previous successful reload time**.
- `prometheus_build_info` and process start time stay unchanged.
- `up{job="demo-exporter",config_stage="updated"}` may still equal `1`.

**Takeaway:** HTTP ready 200 and live KPI charts **do not mean your newly edited config took effect**. Keeping the old config avoids immediate downtime, yet can leave critical security or monitoring edits **unapplied**.

### F. Reload Result Does Not Store History of Every Attempt

`prometheus_config_last_reload_successful` is a **Gauge tracking the latest attempt**, not a labeled counter of all reloads. If you fix and reload successfully **before the next self-scrape**, the `0` state may **never be captured in TSDB**. Keep independent audit logs and deployment events with adequate scrape cadence rather than treating this metric as a complete reload log.

## 32. Experiment 4: Restore Config and Reload Successfully

Restore the valid file:

```bash
cp config/prometheus.yml.good config/prometheus.yml
```

Validate:

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
```

Reload:

```bash
curl -sS -o /dev/null -w 'reload HTTP status: %{http_code}\n' \
  -X POST 'http://127.0.0.1:9090/-/reload'
```

Re-verify:

```promql
prometheus_config_last_reload_successful{job="prometheus-self"}
```

```promql
prometheus_config_last_reload_success_timestamp_seconds{
  job="prometheus-self"
}
```

Expect the success gauge to return to `1` and the last successful timestamp to advance past the pre-failure watermark, subject to timestamp resolution and sample freshness. `status/config` still reflects valid `updated` config; `buildinfo.version` remains unchanged.

### What If It Fails After Restore?

Inspect logs and check which file is actually mounted; never restart Prometheus blindly and assume `up=1` means fixed. If `.good` backups are ever kept in source control, review them to avoid leaking credentials; our lab file contains only harmless demo settings.

## 33. Experiment 5: Inspect Active Rules, Process Start, and Build Info

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
```

Run PromQL:

```promql
job:demo_reload_probe:rate1m
```

```promql
prometheus_build_info{job="prometheus-self"}
```

```promql
process_start_time_seconds{job="prometheus-self"}
```

A recording rule yields output only after evaluation once `rate()` has sufficient samples. If `job:demo_reload_probe:rate1m` is not visible immediately, check rule evaluation interval, raw Counter samples, query range, and `/rules`—do not mistake that for a reload failure when `reload_success=1`.

### Checking Running Version via CLI

Typical Prometheus images place the binary at `/bin/prometheus`:

```bash
docker compose exec prometheus /bin/prometheus --version
```

Cross-check release and revision with `/api/v1/status/buildinfo`. If a custom image stores the binary elsewhere, check image docs. Never rely on `docker compose images` alone, since image metadata may differ from the running binary.

### Why Not Upgrade the Image Mid-Lab?

A version upgrade entails reading release notes, checking TSDB compatibility, backups/rollbacks, validation, and maintenance windows. This lab **focuses strictly on observing** build info without mixing compatibility-breaking upgrades into the config-reload lesson.

## 34. Tricky Failure: Reload Metric Is 1, Yet Config Does Not Match Expectations

`prometheus_config_last_reload_successful=1` means **the most recent reload attempt succeeded**; it does not answer "was the newest Git commit actually applied?". That distinction is vital in GitOps pipelines.

### Troubleshooting Matrix

| Evidence | Possible Explanation | Next Check |
| --- | --- | --- |
| New Git commit, old mounted file, old active, reload 1 | Deployment never delivered the file | CD job, ConfigMap, Volume/Pod revision |
| New Git, new mounted file, old active, reload 1 | Reload was never triggered | Controller logs, SIGHUP/HTTP audit |
| New Git, new mounted file, old active, reload 0 | Reload was rejected | Prometheus logs, `promtool`, rule files |
| New Git, new active, reload 1, target DOWN | Config valid, runtime target broken | Targets, SD/relabel, network, exporter |
| New Git, new active, rule group missing | Wrong rule path or group missing | `rule_files`, `/api/v1/rules`, logs |
| New image manifest, old buildinfo | Pod/binary not rolled out, or querying old replica | Pod IDs, image digests, endpoints |
| New buildinfo, old config | Binary upgraded without matching config rollout | Active config, mounts, reload result |
| One replica reload 0, peer 1 | HA drift | Query each replica and compare rollout history |

### Why `lastConfigTime` Alone Still Falls Short

A fresh timestamp may simply reflect reloading **the exact same old file**. A reloader polling periodically can refresh the timestamp even when mounted `prometheus.yml` has not changed. Confirming GitOps convergence requires **comparing actual content or controlled revision markers**, not age alone.

### Safe Config Fingerprinting

You do not need to dump full YAML into Prometheus labels. An operations system can expose a dedicated deployment inventory metric:

```text
deployment_config_revision_info{
  component="prometheus",
  cluster="course-lab",
  revision="course-rev-2026-12-a"
} 1
```

This is only a **suggested metric contract**; Prometheus does not generate it natively. The revision must come from a trusted release system, **never embed secrets or secret hashes**, and never be attached across millions of business series. Desired and observed revision metrics should map per **instance/cluster**—never use global aggregation that masks drift.

## 35. Kubernetes, Prometheus Operator, and ConfigMap/Rule File Updates

In Kubernetes, ConfigMaps and Secrets mount in several ways. When config changes, Prometheus **does not automatically reload every Pod** solely because a Kubernetes API object updated; operators and controllers use specific automation mechanisms that must be verified.

```mermaid
flowchart LR
  G["Git/Helm/Prometheus CR"] --> K["Kubernetes API / ConfigMap"]
  K --> M["Projected volume / config-reloader"]
  M --> H["SIGHUP or /-/reload"]
  H --> P["Prometheus active YAML / rules"]
  P --> Q["/status/config, /rules, /targets"]
  O["Deployment / StatefulSet image"] --> B["Pod process binary"]
  B --> BI["prometheus_build_info"]
```

### Five Items to Verify

1. **Prometheus Operator version/CRDs:** How do `Prometheus` and `PrometheusRule` custom resources reconcile into Pods and generated config?
2. **ConfigMap/Secret volumes:** Does the file update where the process reads it? With **`subPath`** mounts, projected volume updates **do not propagate** like normal directory mounts.
3. **Config reloader:** Is a sidecar/controller watching files and issuing reloads? Check logs, HTTP failures, and permissions.
4. **Rollout controller:** Do changes to flags, images, PVCs, or rules trigger Pod recreation or only object updates?
5. **Observed endpoints:** Call `status/config` and `buildinfo` against **each individual Pod**, not through a Service VIP that round-robins unpredictably.

### Example Commands When Permitted on the Cluster

```bash
kubectl -n monitoring get pods -l app.kubernetes.io/name=prometheus
kubectl -n monitoring get prometheus
kubectl -n monitoring get prometheusrules
```

Labels and CRDs vary across Helm charts and operators; commands may return nothing if namespaces or selectors differ or Operator is absent. **Never guess resource names from examples to delete or restart Pods.**

### Checking Version per Pod

Instead of calling a single load-balanced endpoint, access each Pod/instance through authorized paths (internal service discovery or controlled port-forward) and query:

```text
GET /api/v1/status/buildinfo
GET /api/v1/status/runtimeinfo
GET /api/v1/status/config
```

Compare against desired image digests and ConfigMap revisions. Because viewing config can expose sensitive internals, enforce RBAC/TLS/auth and never dump full responses into public chats.

### Rolling Upgrades and Mixed Versions

During a real rollout, two replicas legitimately run two versions temporarily. Define an **allowable rollout window** in your SLO, annotate deployment events, and alert only when skew persists too long. If a new version parses rules or flags differently, test compatibility prior to cutover.

## 36. Reload / Config / Version Triage Runbook

### Symptom and First-Check Table

| Symptom | Possible Cause | First Verification |
| --- | --- | --- |
| Prometheus process won't start | Invalid startup YAML/rules, bad permissions/flags | Logs, `promtool check config`, file path |
| `/-/ready` 200, reload metric 0 | Failed reload, old config still active | Logs + `status/config` |
| `/-/ready` 200, reload metric 1, new job absent | Job missing from active config or dropped by SD | `status/config`, `/targets`, `/service-discovery` |
| `status/config` differs from Git | Unmounted file update or missing reload | Exact path, revision, controller logs |
| `status/config` matches desired, `up=0` | Network/exporter/TLS/auth scrape error | Targets `lastError` and exporter |
| `/api/v1/rules` missing group | Rule path/syntax/mount issue | `rule_files`, `promtool check rules` |
| `/api/v1/rules` loaded, zero output | Missing input, un-evaluated yet, bad PromQL | Raw metrics, evaluation failures |
| `prometheus_build_info` shows old version | No rollout/restart yet, querying wrong instance | Pod/image/process identity |
| `prometheus_build_info` shows two versions | Rolling update or drift | Instance list, rollout age, digest |
| `status/flags` differs from manifest | Pod not recreated or wrong manifest | Actual command/image/deployment |
| `process_start_time_seconds` changed, same version | Process restarted on same binary | Pod events, OOM/restart reasons |
| API returns 403/404 | Proxy/auth/path mismatch or lifecycle flag off | HTTP route, auth, flags |
| `POST /-/reload` returns 404 | Lifecycle endpoint disabled or blocked | `--web.enable-lifecycle`, proxy |
| `POST /-/reload` returns 5xx | Config/rules reload failed | Prometheus logs, `promtool` |
| Reload metric missing series | Self-scrape broken or target excluded | External probe, `up`, SD inventory |
| Last reload timestamp very old | Often normal if nothing deployed | Compare desired revision / change ticket |
| Last reload timestamp fresh, job still old | Reloaded the old file again | Active config + mounted file + Git |
| Grafana reports old version | Datasource/remote query cache/replica | Query each instance directly |
| Config failure alert not firing | `for` not met, rule evaluator down, unlinked Alertmanager | `/rules`, `/alerts`, external monitor |

### Step 1 — Confirm Endpoint and Process Identity

Identify `cluster,environment,instance,pod,revision`. If hitting a load balancer, pin directly to the target replica endpoint. Check `/-/ready` and `buildinfo` to verify the exact binary—**never start by editing YAML** when you might be querying the wrong server.

### Step 2 — Compare Desired vs Mounted

Retrieve desired config from Git/deployment controller, then check which path `--config.file` points to on the running process. Confirm the file is mounted cleanly with proper permissions, resolving any symlinks, projected volumes, or config-reloader behavior; never assume YAML on a laptop matches YAML inside a Pod.

### Step 3 — Run Preflight Validation

Execute `promtool check config` and `check rules` matching the target version. If validation fails, halt the rollout or revert the config file per process—never repeatedly trigger reloads on known invalid YAML.

### Step 4 — Verify Runtime State

Read `prometheus_config_last_reload_successful`, timestamps, `status/runtimeinfo`, and `status/config`. Separate three conclusions:

- **Reload 0:** last attempt failed.
- **Reload 1 with old active YAML:** desired revision wasn't delivered or an old file was reloaded.
- **Reload 1 with new active YAML:** config applied; proceed to behavioral checks.

### Step 5 — Verify Impact on Targets and Rules

Via Prometheus UI or HTTP API, inspect:

```text
GET /api/v1/targets
GET /api/v1/rules
GET /api/v1/alerts
GET /api/v1/status/config
```

Confirm expected jobs, instance labels, `up`, and sample counts. For rules, verify expressions, evaluation failures, and presence of input metrics.

### Step 6 — Check Version and Flags

Compare `prometheus_build_info.version/revision` and `status/buildinfo` against the desired image digest; compare `status/flags` against the manifest. If binary or flags changed, schedule a proper restart/rollout rather than sending `/-/reload`.

### Step 7 — Recover and Mitigate

For invalid config, repair or roll back to a validated version, execute a controlled reload, and confirm the metric returns to `1`. During partial rollouts, check whether the healthy HA replica is still serving—never delete WAL/TSDB or kill all replicas over a YAML typo.

### Step 8 — Close the Incident

Record root cause, change window, failed/successful reload events, config revision, running version, affected targets/rules, and any observability blind spots. Add CI checks or controller reconciliation guards to prevent recurrence. Redact config secrets from logs.

## 37. Releasing Config and Binaries Without Blinding Monitoring

A practical release flow:

1. **Review:** clear diffs and intent; classify YAML/rules vs process flags vs binary upgrades.
2. **CI preflight:** `promtool check config`, `promtool check rules`, and version/feature checks.
3. **Canary:** deploy to a test cluster/instance first, verifying target/rule coverage and security.
4. **Apply:** update mounted files and reload, or roll out Pods/binaries when flags/images change.
5. **Observe:** `reload_success`, `lastConfigTime`, `buildinfo`, `runtime/start time`, active config, targets, and rules.
6. **Check parity:** verify HA replica parity, version convergence, rule consistency, and sample availability.
7. **Rollback:** keep tested config/images ready; revert broken configs without wiping unrelated healthy jobs.
8. **Audit:** log change tickets, commit SHAs, desired image digests, and per-instance outcomes into an access-controlled audit trail.

### Operational SLOs Should Track Change Events

Rather than alerting on "no reload in 24 hours", track **each deployment event**:

- `T0`: desired revision released.
- `T1`: mounted files updated across expected replicas.
- `T2`: reload success / active revision verified.
- `T3`: targets/rules exhibit updated behavior and query data stabilizes.

Defining a policy like "every replica must reach `T3` within a 10-minute rollout window" creates meaningful alerts compared to timestamp age alone. Ten minutes is **illustrative**; tune to your real SLO and fleet scale.

### Config Version Markers Need a Trusted Source

`prometheus_build_info` tracks **binary** version, not the Git revision of `prometheus.yml`. To confirm config revisions, link GitOps release audits with `status/config` or emit a trusted low-cardinality inventory metric. **Never** embed raw config YAML or credentials inside metric labels, alerts, or dashboards.

## 38. Practice Exercises and Answers

These exercises focus on **asserting only what has been verified** and recognizing each signal's limits. Values, revisions, and endpoints unless stated otherwise are synthetic examples.

### Exercise 1 — Which Metric Reports the Latest Reload Outcome?

A Prometheus process stays running after attempting to load a malformed config. What is the most direct metric?

**Answer:** `prometheus_config_last_reload_successful`. `0` means the last reload attempt failed, `1` means succeeded. Do not substitute `up` or `/-/ready`.

### Exercise 2 — Which Moment Does the Timestamp Metric Record?

After a failed reload at 09:30, `prometheus_config_last_reload_success_timestamp_seconds` still points to 09:00. Why?

**Answer:** The metric records the **timestamp of the last successful load**. Because the failed attempt did not succeed, the prior timestamp stays unchanged.

### Exercise 3 — Calculating Age

Write PromQL returning seconds elapsed since the last successful config load.

**Answer:**

```promql
time() - prometheus_config_last_reload_success_timestamp_seconds
```

Remember that an old timestamp is not automatically a fault when no configuration updates were expected.

### Exercise 4 — Is a 30-Day Age an Incident?

Prometheus shows reload success `1` with last success 30 days ago and zero releases during that month. Should it trigger a critical page automatically?

**Answer:** **Not by default.** Without desired config changes, 30 days without reload can be completely normal. Alert against **expected rollouts/revisions and deadlines**, not raw age alone.

### Exercise 5 — Separating Health From Reload

`/-/healthy` and `/-/ready` return HTTP 200, yet `prometheus_config_last_reload_successful=0`. Is that a contradiction?

**Answer:** **No.** The process remains healthy and ready while the **new config was rejected**, continuing to run the previous valid configuration.

### Exercise 6 — Preflight Before Reload

Which command validates an edited Prometheus YAML file with a matching binary prior to deployment?

**Answer:** `promtool check config path/to/prometheus.yml`; rule files can be checked via `promtool check rules path/to/rules.yml`. Always match the target server's `promtool` version.

### Exercise 7 — Does Config Validation Check Networking?

`promtool check config` passes. Does that guarantee target `payments:8080` will show `up=1`?

**Answer:** **No.** Validation does not verify DNS, network/TLS/auth/exporter reachability, or runtime relabeling behavior. Check `/targets`, `up`, and scrape logs after reloading.

### Exercise 8 — Active Config API

Which endpoint returns the YAML configuration currently **loaded** by Prometheus?

**Answer:** `GET /api/v1/status/config`. `data.yaml` is serialized YAML inside a JSON string; comments and formatting are not guaranteed to match the raw file.

### Exercise 9 — Comparing Git SHA256 Against `status/config`

The raw byte hashes differ while the fields appear identical. Is that sufficient proof of config drift?

**Answer:** **Not yet.** The API may serialize whitespace, defaults, or comments differently. Perform semantic field comparison or check a controlled marker alongside the actual mounted file.

### Exercise 10 — Runtimeinfo Fields

In `/api/v1/status/runtimeinfo`, which two fields report reload outcome and last successful load timestamp?

**Answer:** `reloadConfigSuccess` and `lastConfigTime`. `startTime` is process startup time, not the timestamp of config changes.

### Exercise 11 — Build Version

Does `prometheus_build_info{version="3.5.0"} 1` tell you the version of your scrape configuration?

**Answer:** No, the `version` label describes the **Prometheus binary build**, not the Git commit/version of `prometheus.yml` or exporters.

### Exercise 12 — Why Check Revision?

Two instances share the same `version` yet have different `revision` labels. Can you assume they are identical?

**Answer:** **Not necessarily.** Cross-check build metadata, image digests, and rollout policies. A version string alone does not guarantee bit-for-bit identical binaries.

### Exercise 13 — Process Flags API

You changed `--storage.tsdb.retention.time` in Compose and only sent a POST reload. Which endpoint shows active flags, and what step applies the change?

**Answer:** `GET /api/v1/status/flags`; changing process flags requires **restarting/recreating/rolling out the process**, not reloading YAML.

### Exercise 14 — Can Reload Upgrade Prometheus From 3.5 to 3.6?

A team updates the container image in Git and sends `POST /-/reload`, yet `prometheus_build_info` still shows the old version. Why?

**Answer:** Reload only refreshes YAML config/rules inside the existing process; **binary upgrades require replacing the process/container/Pod**. Verify deployment/image digests and per-instance `buildinfo`.

### Exercise 15 — Required Flag for HTTP Reload

`POST /-/reload` returns 404 with no interfering proxy. Which startup condition does Prometheus require?

**Answer:** `--web.enable-lifecycle`. It is disabled by default; enabling it also exposes actions like `/-/quit`, so never expose it publicly.

### Exercise 16 — Reloading Without HTTP Lifecycle

On a Linux host with process control permissions, which signal triggers reload?

**Answer:** **`SIGHUP`** sent to the exact Prometheus process. It does not apply flag changes or restart the process; inspect logs, reload metrics, and Status APIs afterward.

### Exercise 17 — Lab Baseline

Under the baseline lab config, what should `up{job="demo-exporter",config_stage="baseline"}` equal?

**Answer:** `1` once the exporter is ready and scraped. If missing or briefly 0 at startup, inspect target status and startup timing.

### Exercise 18 — Lab Valid Reload

After changing `config_stage: baseline` to `updated` and reloading successfully, which three confirmations matter most?

**Answer:** `reload_success=1`, `status/config` showing `updated`, and `up` / `demo_reload_queue_depth` carrying `config_stage="updated"` after subsequent scrapes. Build version stays unchanged.

### Exercise 19 — Why `baseline` Series Remain in `query_range`

You updated the target label to `updated`, yet historical range queries still show `baseline`. Did rollback fail?

**Answer:** **No.** Old series with old labelsets persist in **historical TSDB** until retention expires. Instant queries and historical range queries reflect different windows.

### Exercise 20 — Lab Invalid Config

Does `scrape_interval: deliberately-not-a-duration` cause Prometheus to revert to built-in defaults?

**Answer:** **No.** Invalid reloads are rejected and the **previous valid active config** stays running; confirm via `status/config` and logs.

### Exercise 21 — Alert Not Firing Immediately

`PrometheusConfigReloadFailedLab` uses `for: 1m`. You break the config and fix it 10 seconds later, so no alert fires. Was the test broken?

**Answer:** **Not necessarily.** The condition did not persist for 1 minute, and self-scrapes/evaluations might miss brief failures. Rely on HTTP status, logs, and runtime APIs.

### Exercise 22 — Last Attempt Metric Lacks Full History

A reload fails and is fixed before the next scrape. Will querying `prometheus_config_last_reload_successful` always reveal a `0` sample?

**Answer:** **No.** The gauge reflects only the point-in-time state at each scrape. Audit pipelines require independent logs and change events rather than treating this series as a complete reload ledger.

### Exercise 23 — Can Prometheus Self-Alert When Dead?

Prometheus scrapes itself and evaluates `up{job="prometheus-self"}==0`. If that process crashes, is the alert guaranteed to fire?

**Answer:** **No.** When the process dies, its rule evaluator stops too. Use external monitoring or an HA ruler with an expected-endpoints list.

### Exercise 24 — One Replica Vanishes From Discovery

Management Prometheus scrapes 2 of 3 replicas while the 3rd disappears from discovery. Will `absent(prometheus_build_info{job="prometheus-self"})` detect the missing 3rd replica?

**Answer:** **No.** Because two replicas still match the selector, `absent()` stays quiet and misses a **single lost instance**. Compare observed targets/series against an expected replica inventory.

### Exercise 25 — Mixed Versions in a Cluster

In cluster A, two replicas expose versions `3.5.0` and `3.6.0`. Write PromQL counting distinct versions per cluster.

**Answer:**

```promql
count by (cluster) (
  count by (cluster, version) (
    prometheus_build_info{job="prometheus-self"}
  )
)
```

Cluster A should return `2` assuming accurate `cluster` labels. Whether that skew breaches the rollout window requires checking rollout policy.

### Exercise 26 — New Image Manifest, Old `buildinfo`

Helm values updated the image tag, yet one Pod's `prometheus_build_info` still shows the old release. What should you inspect?

**Answer:** Rollout status and Pod identity, actual container image ID/digest, `imagePullPolicy`, replica endpoint routing, process start time, and `buildinfo`—not merely reloading YAML.

### Exercise 27 — ConfigMap `subPath`

A ConfigMap updated, yet Prometheus's `subPath`-mounted config file stayed old. Is this a PromQL bug or deployment issue?

**Answer:** A **volume delivery/deployment** issue. Inspect mount strategy and config reloader/rollout controllers; never rewrite PromQL before the process receives the new file.

### Exercise 28 — Rule Syntax Passed, Output Empty

`promtool check rules` and config reload both succeeded, yet `job:demo_reload_probe:rate1m` is missing. What should you inspect?

**Answer:** Whether the group appears in `/rules`, whether the evaluation interval has elapsed, whether raw Counter history has at least two samples in range, label/expr matching, and evaluation failures. Passing syntax does not guarantee data output.

### Exercise 29 — What Should Stay Out of Inventory Metrics?

To monitor config revisions, should you emit `config_yaml_info{yaml="full YAML with credentials"} 1`?

**Answer:** **No.** It introduces high cardinality and leaks config/secrets into TSDB, queries, and remote write. Use a **low-cardinality, stable revision ID** from a trusted deploy source and verify active details through protected APIs.

### Exercise 30 — Proving a Rollout Is Complete

List minimum checks after deploying Prometheus config and binary updates to an HA cluster.

**Answer:** (1) Desired Git/config and image digest confirmed; (2) `promtool` config/rules PASS; (3) mounted files verified; (4) each replica shows `reload_success=1` and `status/config` matches desired; (5) `buildinfo`/`process_start_time_seconds`/`flags` reflect target binary and flags; (6) targets, samples, and rules operate properly; (7) all expected replicas present with mixed versions confined to rollout window; (8) external monitoring, alerts, and audit logs function independently.

## 39. Configuration & Version Monitoring Deployment Checklist

### A. Designing Evidence Sources

- [ ] Clearly separate **Git desired**, **on-disk config**, **active config**, **observed behavior**, and **running binary**.
- [ ] Derive release/change identifiers from a trusted deployment system, not improvised timestamps.
- [ ] Assign clear ownership, reviews, rollback versions, and target environments for configs/rules.
- [ ] Never equate a merged Git file with a reloaded Prometheus.
- [ ] Never treat HTTP 200 on `/-/healthy` or `/-/ready` as proof of reload success.
- [ ] Ensure a single Grafana datasource does not obscure distinct replicas via LB, caching, or selectors.
- [ ] Maintain expected fleet/replica inventory externally from currently active series.
- [ ] Tag each endpoint cleanly with `cluster,environment,instance` and deployment revision.

### B. Pre-Deployment

- [ ] Run `promtool check config` matching the exact target server version.
- [ ] Run `promtool check rules` whenever alerting or recording rules change.
- [ ] Verify no duplicate scrape job names, invalid durations, mismatched YAML types, or missing rule files.
- [ ] Confirm file paths and read permissions inside containers/Pods.
- [ ] Review target discovery, relabeling, and cardinality impacts.
- [ ] Check that rules have valid input series and sensible thresholds, not just valid syntax.
- [ ] Classify process flag edits as **restart/recreate/rollout**, not reloads.
- [ ] Review release notes, storage/query compatibility, and rollback plans before image upgrades.
- [ ] Enable lifecycle endpoints only behind verified auth and network isolation.
- [ ] Test canaries and rollbacks in staging or an isolated environment.

### C. Observing Reload Results

- [ ] Confirm `prometheus_config_last_reload_successful` exists with accurate `job/instance`.
- [ ] Alert and investigate `0`; handle missing series distinctly from `0`.
- [ ] Format `prometheus_config_last_reload_success_timestamp_seconds` cleanly as a Unix timestamp.
- [ ] Remember this timestamp marks the **last successful reload**, not the last failed attempt.
- [ ] Avoid alerting on "long time without reload" unless an explicit deployment cadence policy exists.
- [ ] Capture redacted reload events in HTTP/controller audit logs since brief failures may miss scrapes.
- [ ] Cross-check `runtimeinfo.reloadConfigSuccess` and `lastConfigTime` during triage.
- [ ] Read `status/config` from the specific replica and compare key semantic fields against desired config.
- [ ] Audit ConfigMaps, projected volumes, and reloader state in GitOps pipelines.
- [ ] Confirm previous active config stays safely active on reload errors and roll back/fix cleanly.

### D. Observing Version and Process

- [ ] Scrape `prometheus_build_info`, capturing `version` and `revision` where provided.
- [ ] Confirm `/api/v1/status/buildinfo` matches the running binary per endpoint.
- [ ] Confirm `/api/v1/status/flags` reflects updated startup flags after restarts.
- [ ] Use `process_start_time_seconds` to spot restarts rather than confusing them with reloads.
- [ ] Verify image digests and container IDs at the orchestrator layer.
- [ ] Bound HA version skew to a defined rollout window, expecting convergence afterward.
- [ ] Never run `max(version)` on string labels to determine "latest version".
- [ ] Never assume matching `version` strings prove identical revisions or image digests.
- [ ] Avoid bloating cardinality by attaching every Git SHA to all business metrics.
- [ ] Surface release and Pod restart events as annotations or audit entries.

### E. Verifying Impact on Metrics and Rules

- [ ] Confirm new jobs/targets appear under `/api/v1/targets` with intended labels.
- [ ] Check `up` and scrape errors while remembering missing targets won't appear at all.
- [ ] Never equate `reload_success=1` with all targets being `UP`.
- [ ] Confirm new rule groups appear under `/api/v1/rules`.
- [ ] Verify recording rules emit expected outputs and alerting rules evaluate cleanly.
- [ ] Monitor rule evaluation failures separately from config reload failures.
- [ ] Account for old/new series, staleness, and retention after label updates instead of misreading as data loss.
- [ ] Never delete TSDB/WAL to troubleshoot a config loading problem.
- [ ] Provide drill-down links to exact instances and active Status APIs.
- [ ] Protect rollouts from simultaneously taking down all replicas or local critical alerts in a cluster.

### F. Self-Monitoring and Security

- [ ] Deploy external monitoring / HA rulers to detect dead processes and missing replicas.
- [ ] Maintain an explicit expected-endpoint list externally rather than relying on broad `absent()` selectors.
- [ ] Keep Alertmanager/notification paths isolated from the monitored Prometheus instance.
- [ ] Restrict query logs, `status/config`, and `status/flags` APIs appropriately.
- [ ] Never expose `--web.enable-lifecycle` unprotected to public networks.
- [ ] Apply least-privilege permissions for auth, TLS, and service accounts.
- [ ] Redact raw configs, secrets, and credentials from labels and public audit logs.
- [ ] Enforce rollout timeouts and automatic/documented rollback policies.
- [ ] Conduct canary and failure-injection drills **only in authorized labs or staging**.
- [ ] Ensure on-call runbooks distinguish startup errors, failed reloads, SD/scrape bugs, rules issues, and binary mismatches.

### G. Expected Lab Outcomes

- [ ] `docker compose config` and `promtool check config/rules` pass on baseline.
- [ ] `prometheus_build_info` and `status/buildinfo` return true running info.
- [ ] `prometheus_config_last_reload_successful=1` at valid startup.
- [ ] `status/config` starts with `config_stage: baseline`.
- [ ] After valid reload, loaded config shows `config_stage: updated` alongside matching `up`/Gauge series.
- [ ] `process_start_time_seconds` and `buildinfo.version` remain unchanged across reload.
- [ ] With invalid duration, `promtool` fails and **only in the lab** the reload endpoint returns an error.
- [ ] After failed reload, the success gauge flips to `0` while prior valid active config continues running.
- [ ] After restore/reload, the success gauge returns to `1` and the success timestamp advances.
- [ ] `/rules` lists the rule group; empty recording output in the first seconds is not mistaken for reload failure.
- [ ] Do not claim production HA/upgrade testing was performed since Compose runs one Prometheus.
- [ ] Never wipe production volumes or expose HTTP management APIs publicly.

## 40. Official Documentation, Stopping the Lab, and Summary

### Prometheus Documentation on Configuration and Reloads

- **Configuration:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/ — separates command-line flags from YAML config, SIGHUP, and reloads.
- **Management API:** https://prometheus.io/docs/prometheus/latest/management_api/ — `/-/healthy`, `/-/ready`, `/-/reload`, and `--web.enable-lifecycle` security scope.
- **HTTP API:** https://prometheus.io/docs/prometheus/latest/querying/api/ — `/api/v1/status/config`, `status/flags`, `status/runtimeinfo`, `status/buildinfo`, targets/rules.
- **Getting started / reloading config:** https://prometheus.io/docs/prometheus/latest/getting_started/ — signal reload procedures on POSIX systems.
- **Security Model:** https://prometheus.io/docs/operating/security/ — restricting HTTP endpoints and risks of lifecycle/admin APIs.
- **HTTPS and Authentication:** https://prometheus.io/docs/prometheus/latest/configuration/https/ — securing web/API access with TLS and Basic Auth.
- **Recording Rules:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/ — loading and validating rule files.
- **Alerting Rules:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/ — `for`, labels/annotations, and rule evaluation.
- **Querying Basics:** https://prometheus.io/docs/prometheus/latest/querying/basics/ — vector selectors, lookback, staleness, and evaluation.
- **PromQL Functions:** https://prometheus.io/docs/prometheus/latest/querying/functions/ — `time`, `timestamp`, `changes`, `absent_over_time`.
- **Prometheus Query Log:** https://prometheus.io/docs/guides/query-log/ — enabling query logs, related metrics, and logging risks.

### Implementation / Mixin Sources

- **Prometheus mixin alerts (source code):** https://github.com/prometheus/prometheus/blob/main/documentation/prometheus-mixin/alerts.libsonnet — reference patterns for configuration failure alerts.
- **Kubernetes ConfigMaps:** https://kubernetes.io/docs/concepts/configuration/configmap/ — ConfigMap updates and limitations of mounted files / `subPath`.
- **Kubernetes volumes, subPath:** https://kubernetes.io/docs/concepts/storage/volumes/#using-subpath — mount update semantics.
- **Prometheus Operator documentation:** https://prometheus-operator.dev/docs/ — reconciliation of `Prometheus` and `PrometheusRule` resources.
- **Grafana Prometheus data source:** https://grafana.com/docs/grafana/latest/datasources/prometheus/ — PromQL querying from the right datasource.

### Version Compatibility

Docs tagged `latest` may list fields or flags that differ from your running Prometheus version. Before copying snippets:

1. Query `/api/v1/status/buildinfo` or `prometheus_build_info` to confirm the **actual running version/revision**.
2. Inspect `prometheus --help` and `promtool` from the **matching version** for supported flags and schemas.
3. Verify `/api/v1/status/runtimeinfo` on your target version, as properties vary across releases.
4. Test rules, alerts, and PromQL behavior in staging; identical syntax can behave differently under different labelsets or data availability.
5. Enforce authorization before permitting CI or controllers to invoke `/-/reload` or read full config.

**Special note:** `prometheus_config_last_reload_successful` and its timestamp are process self-metrics, not a permanent event ledger. `prometheus_build_info` reflects **binary** metadata, not the Git revision of configuration files. These boundaries shape how you design dashboards, release audits, and incident response.

### Stopping the Lab

Once experiments finish, inside `prometheus-config-observability-lab`:

```bash
docker compose down
```

This stops containers and networks while preserving the named volume `prometheus-data` by default. To start completely clean again, use a **new Compose project** or clean up **only verified lab-owned volumes**. Never run `docker compose down --volumes` or wipe TSDB/WAL on production or shared projects. If the lab `config/prometheus.yml` is still in the invalid state, **restore the valid copy** before restarting; starting fresh with invalid config prevents Prometheus from coming up to report reload metrics.

### Ten Principles to Remember

1. **Desired config in Git differs from mounted files, active config, and runtime behavior.**
2. **`prometheus_config_last_reload_successful` tracks the latest reload attempt**, not a full history log of attempts.
3. **The last successful reload timestamp does not move on failed attempts**, and days without reloads can be completely normal.
4. **HTTP 200 on `/-/healthy`/`/-/ready` does not prove newly edited YAML took effect.**
5. **`promtool check config/rules` is preflight validation**, never a substitute for runtime `status/config`, targets, and rules checks.
6. **`status/config` exposes active YAML**, `status/runtimeinfo` reports reload/process state, and `status/flags` reveals startup flags.
7. **`prometheus_build_info`/`status/buildinfo` identify the running binary version/revision**, not the config Git commit.
8. **YAML/rules edits can reload; binary or process flag updates require restart/rollout** per deployment policy.
9. **HA version skew, missing replicas, and self-downs require external monitoring**; a dead Prometheus cannot run alert rules.
10. **A successful reload begins post-verification**, never ends it: check targets, rules, labelsets, sample freshness, and rollback readiness.

**Conclusion:** **Monitoring configuration reload outcomes and running versions** is essential to Prometheus self-monitoring. A reliable workflow pairs **preflight `promtool` checks**, **`prometheus_config_last_reload_successful` and its timestamp** to catch failures, **`/api/v1/status/config`** to verify applied YAML, **`prometheus_build_info`/`status/buildinfo` and `status/flags`** to verify binaries and startup flags, and finally **Targets/Rules/PromQL** to confirm real-world impact. Never rely on readiness endpoints, Git commits, reload timestamps, or a "green" dashboard alone as proof every replica matches intent. When processes crash, reloads fail, or rollouts stall, **external monitoring, release audits, API access controls, and controlled rollbacks** expose gaps between **intended configuration** and **actual state** before a small typo becomes a total observability blind spot.
