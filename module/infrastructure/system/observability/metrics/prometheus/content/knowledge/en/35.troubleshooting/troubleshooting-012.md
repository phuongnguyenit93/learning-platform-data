# Rules Not Loaded, Slow to Evaluate, or Failing to Transition to Firing

## Lesson Objectives

One team deploys an alerting rule for service errors, yet after reloading Prometheus, the **Rules** tab does not show the rule. Another team sees the rule present, yet missed evaluations rise and recording series show gaps. A third team has a PromQL expression that looks "right" in Grafana, yet the alert remains **inactive** or stays **pending** without transitioning to **firing**. The exact same symptom—"no alert"—can stem from three causes in three completely different layers.

This lesson belongs to the **Troubleshooting** chapter in the **OBSERVABILITY_METRICS_PROMETHEUS** module, connecting the full operational chain from scraping, discovery, and relabeling to PromQL, recording/alerting rules, TSDB, Grafana, performance, and cardinality. The focus is **moving from symptom to evidence**, identifying the offending layer before editing configurations or lowering alert thresholds.

After completing this lesson, you will be able to:

1. Classify rule incidents into **not loaded**, **loaded but failing/slow evaluation**, **evaluated successfully but not active/firing**, or **firing without notification**.
2. Inspect `rule_files`, paths/globs, YAML/PromQL, file read permissions, and differences between **on-disk configuration** and **loaded configuration**.
3. Use `promtool check config`, `promtool check rules`, and `promtool test rules` and accurately interpret what scope those checks prove.
4. Verify reloads via `/-/reload` or SIGHUP, `/api/v1/status/config`, `/api/v1/status/runtimeinfo`, `prometheus_config_last_reload_successful`, and `/api/v1/rules`.
5. Analyze rule group evaluation duration, `evaluation_interval`, rule-group misses, execution failures, query timeouts, resource limits, and cardinality/query cost.
6. Read rule API health/lastEvaluation/evaluationTime/lastError and self-metrics without confusing **no samples** with a **value of 0**.
7. Analyze `for`, `keep_firing_for`, `activeAt`, `ALERTS`, expression matching, staleness, and label identity when an alert does not fire.
8. Identify `bool` mistakes, missing vectors, overly short range windows, histogram type mismatches, data lag, and query offsets.
9. Distinguish **rule firing** from **Alertmanager receipt/notification delivery**, including routing/silences/inhibition/dedup.
10. Practice **decision runbooks**, test fixtures, a safe lab, expected/actual evidence tables, and recurrence prevention checklists.

> **Scope and safety:** This material uses terminology and APIs from Prometheus **server mode** and Alertmanager, aligned with official documentation for rules, management API, HTTP API, and promtool. Some metrics/APIs/flags change across versions; always record `prometheus --version` and `promtool --version` and inspect actual `/metrics`. The hosts, files, and figures below are **lab examples**, not commands executed against production. Do not edit production rules, send synthetic alerts to real pagers, expose public lifecycle/admin APIs, or corrupt TSDB just to test.

## 1. Diagnostic Map: Trace the Pipeline Before Making Changes

### 1.1. Four Layers of "No Alert"

| Layer | Primary symptom | First evidence | What NOT to rush into |
|---|---|---|---|
| **Load/config** | Rule does not appear in Rules API | `/api/v1/rules`, loaded config, reload status | Changing the `expr` threshold |
| **Evaluation** | Rule present but health err, long duration, missed ticks | `lastError`, `evaluationTime`, rule self metrics | Removing `for` |
| **State/PromQL** | Rule healthy but inactive/pending | Query `expr` at exact timestamp, `/api/v1/alerts`, `activeAt` | Concluding Alertmanager is broken |
| **Delivery** | Rule firing but no email/chat | Alertmanager API/group/silence/receiver logs | Changing the rule expression |

"Prometheus didn't send an alert" is an incomplete description: record **which layer it reached** and what evidence exists.

### 1.2. Decision Tree

```mermaid
flowchart TD
  A["No alert or rule output seen"] --> B{"Rule present in /api/v1/rules?"}
  B -->|No| C["Check rule_files, glob, promtool, reload"]
  B -->|Yes| D{"Rule health OK, evaluating on schedule?"}
  D -->|No| E["lastError, duration/interval, missed eval, query limits"]
  D -->|Yes| F{"Instant PromQL expr returns elements?"}
  F -->|No| G["Selector, no-data, stale, offset, range, bool"]
  F -->|Yes| H{"Pending or firing?"}
  H -->|Pending| I["activeAt, for, identity churn, evaluation gaps"]
  H -->|Firing| J{"Alertmanager received it?"}
  J -->|No| K["Sender/discovery/TLS/network"]
  J -->|Yes| L["group_wait, silence, inhibition, receiver delivery"]
  C --> Z["Fix the right layer + regression test"]
  E --> Z
  G --> Z
  I --> Z
  K --> Z
  L --> Z
```

### 1.3. One Opening Question That Saves Most of the Time

> **Does this rule appear in `/api/v1/rules` of the exact Prometheus instance responsible for evaluating it?**

If **no**, investigate loading first; any `for`/`rate` analysis at this point is headed in the wrong direction. If **yes**, read `health` and the latest evaluation; only if **healthy** should you move on to PromQL and state.

### 1.4. Distinguish Recording Rules from Alerting Rules

```yaml
groups:
  - name: api
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))

      - alert: APIErrorRateHigh
        expr: job:http_requests:rate5m > 100
        for: 5m
```

- **Recording rules** generate new time series when the expression returns samples and the evaluation writes successfully. They have **no** pending/firing state.
- **Alerting rules** turn instant-vector elements into alert instances, supporting `for` and optionally `keep_firing_for`. They **do not send emails directly**; Prometheus must integrate with Alertmanager.

Do not use `ALERTS` to check whether a recording rule appended a sample, or query a recording metric name to conclude an alert has fired.

### 1.5. Data to Capture Immediately Upon Receiving an Incident

```text
Incident time UTC:
Prometheus URL / cluster / shard / replica:
Prometheus version, mode:
Rule filename, group, alert/record name:
Expected expr, interval, for, keep_firing_for:
rule_files effective patterns:
Rule visible in API?:
health / lastError / lastEvaluation / evaluationTime:
Expression result at evaluation timestamp:
ALERTS pending/firing, activeAt:
Alertmanager receipt and delivery:
Scrape/rule/data freshness:
Recent deployments/reloads/recording rule changes:
```

Keep necessary technical details, but avoid pasting tokens, PII, or full queries containing secrets into tickets without access controls.

## 2. Rule Lifecycle: From On-Disk File to State

### 2.1. Rules Do Not Auto-Load Just Because a File Exists

Prometheus only loads rule files declared in **`rule_files`** of the running Prometheus configuration. Creating a new YAML file in a directory without matching a pattern or performing a valid reload/restart **does not guarantee** the rule is present.

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

rule_files:
  - /etc/prometheus/rules/*.yml
  - /etc/prometheus/alerts/*.yaml
```

Globs are evaluated against the filesystem seen by the **Prometheus process**, not the filesystem of the machine where you are typing commands. `/etc/prometheus/rules/*.yml` will not match `foo.yaml` or files sitting in an improperly mounted volume.

### 2.2. Paths in Containers / Kubernetes

```text
Git repository:         deploy/rules/api.yml
ConfigMap volume path:  /etc/prometheus/alerts/api.yml
Prometheus rule_files:  /etc/prometheus/rules/*.yml
```

Here the pattern points to a **different directory** from the volume; the file genuinely exists in both the repo and the container, yet the rule still fails to load. Check the mount and effective `rule_files` inside the server. Do not read a config file on a laptop and assume it is mounted on the pod.

### 2.3. Groups and Rule Execution in Prometheus Server

```text
Configuration loaded
   ↓
rule_files expanded / parsed
   ↓
Groups registered
   ↓ every group.interval or global.evaluation_interval
Evaluate PromQL
   ↓
  ├─ Recording rule → append output samples to TSDB
  └─ Alerting rule → pending/firing state → alert sender
                                        ↓
                                  Alertmanager
```

An error can appear at each distinct stage: unmatched file, parse failure, query timeout, output limit, append conflict, empty expression, or muted notification route.

### 2.4. `rule_files` Is Separate from `scrape_configs`

Prometheus still scraping targets and reporting `up=1` **does not prove** rules loaded. Conversely, rules can load even if the source metric is currently absent. The two pipelines maintain separate state.

### 2.5. Per-Group Evaluation Interval

```yaml
groups:
  - name: api-errors
    interval: 30s
    rules:
      - alert: APIErrorRateHigh
        expr: sum(rate(http_requests_total{code=~"5.."}[5m])) > 10
        for: 5m
```

`interval` on a group **overrides** `global.evaluation_interval` for that group. If an operator calculates `for` assuming 1m ticks while the group has `interval: 30s`, the timeline is wrong from the start.

### 2.6. Group Evaluation Order

Within a single group, rules are evaluated **sequentially** at the same evaluation timestamp (per the recording rules docs). A recording rule defined earlier can be consumed by a later rule when the engine executes sequentially. **Across groups**, do not rely on unguaranteed ordering; design explicit dependencies/offsets instead.

### 2.7. Output Impacts TSDB

A recording rule outputting an instant vector can produce many time series. If output labels collide after aggregation/relabeling, TSDB can encounter append errors. If a result contains too many series and exceeds `group.limit`, **the entire output of that rule evaluation is discarded**; for alerting rules, active/pending states may be cleared. This is an evaluation error, **not** a query returning a normal empty vector.

### 2.8. Role of PromQL and Labels

An alert instance is identified by **alert name and label set**. If the expression or rule labels change on every evaluation (for example placing `current_value: '{{ $value }}'` inside `labels`), Pending may reset continuously.

### 2.9. Version/Mode

Prometheus **Agent mode** does not implement full local query/rule evaluation like server mode; do not expect identical endpoint/rule behavior to server mode. With Thanos Ruler, Mimir/Cortex, or Grafana-managed alerts, the engine/config/API differs. In this lesson, when operating the **Prometheus server** rule manager, verify the mode and binary first.

## 3. Diagnosing "Not Loaded" From Configuration and File Paths

### 3.1. Shortest Inspection Order

1. Identify the **exact Prometheus instance** expected to have the rule.
2. Check whether `/api/v1/rules` lists the rule/group.
3. Check **effective** `rule_files` in `/api/v1/status/config`.
4. Check whether the pattern matches files on the process filesystem.
5. Check file readability, valid YAML content, rule names, and expressions.
6. Check config reload success/last time/logs.
7. Only after the rule is present and its health is read should you test behavior.

### 3.2. Example Valid Configuration

```yaml
global:
  evaluation_interval: 1m

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

This example is only valid when `127.0.0.1` actually points to Prometheus in that network namespace; the goal is to illustrate `rule_files`, not a complete production deployment.

### 3.3. Extension/Glob Mismatch

```text
File:          /etc/prometheus/rules/api.yaml
Pattern:       /etc/prometheus/rules/*.yml
Result:        no match.
```

Fix the pattern or filename according to the active configuration and reload in a controlled manner. Do not treat "file is mounted" as proof it was loaded.

### 3.4. Volume Mount / Kubernetes Operator Errors

When Prometheus runs under an operator, configuration sources may come from CRDs/Selectors/Namespaces and get rendered into rule files. If a `PrometheusRule` CRD is not matched by selectors or lacks RBAC, creating the object does not guarantee Prometheus loaded it. **Do not claim** every operator uses the same layout or label selectors; consult the version-specific config/operator documentation and the Rules API output. The final rule manager can still only confirm loading via API and metrics.

### 3.5. Read Permissions

A file may exist in a container while the process UID/GID lacks read permission, or a parent directory lacks execute permission. Prometheus logs and the reload result will show the actual error; fix permissions per policy instead of using `chmod 777` in production.

### 3.6. YAML Indentation Errors

**Wrong**:

```yaml
groups:
  - name: api
    rules:
    - alert: APIIsDown
    expr: up{job="api"} == 0
    for: 5m
```

`expr`/`for` are misaligned relative to the rule list item; parsing/YAML schema may fail. **Right**:

```yaml
groups:
  - name: api
    rules:
      - alert: APIIsDown
        expr: up{job="api"} == 0
        for: 5m
```

Do not rely solely on a generic YAML linter; `promtool check rules` validates both Prometheus rule structure and PromQL.

### 3.7. Wrong Key or Value Type

Rule files must follow `groups` → `name` → `rules` → `alert`/`record` → `expr`. Wrong keys such as `alerts:` instead of `rules:` are invalid under the Prometheus rule spec. `for` is a duration such as `5m`, not free-form text like `five minutes`.

### 3.8. Duplicate Group Names in the Same File

Prometheus documentation requires group names to be **unique within a file**. If you copy a group template and keep the same name, check with promtool; do not assume Prometheus merges two groups the way you intend.

### 3.9. Rule Expression Parse Errors

Example:

```promql
sum by(job)(rate(http_requests_total[5m])
```

A missing `)` causes PromQL parsing to fail; the error is not caused by data. Run `promtool check rules` before reloading. Alerts with broken annotation templates can also hit evaluation/template errors; check syntax/templates separately.

### 3.10. Rule Uses a Feature Unavailable on the Binary

A rule uses a newer PromQL function/feature or a config field like `query_offset` that an older server does not support. A newer `promtool` on a laptop might pass while the older runtime fails. Record `promtool version` and `prometheus --version`; ideally validate with the same release/compatible feature set and canary rollouts.

### 3.11. Not Every Subdirectory Level Is Auto-Loaded

The pattern `/etc/prometheus/rules/*.yml` normally matches files only at that directory level; `/etc/prometheus/rules/api/latency.yml` will not match automatically. For multi-level layouts, use exact patterns supported by Prometheus/config globs; do not assume `**/*.yml` behaves like a shell glob in every version.

### 3.12. Load Triage Summary

If the rule does not show up in `/api/v1/rules`, capture **effective config, rule paths/mounts, promtool output, and reload status/logs**. Only once the rule appears should you move to the evaluation and firing branches.

## 4. `promtool`: Verify Config and Rules Before Reload

### 4.1. Two Validation Commands Serving Two Different Layers

```bash
promtool check config /etc/prometheus/prometheus.yml
promtool check rules /etc/prometheus/rules/api.yml
```

- `check config` parses the Prometheus server configuration, including sections such as `global`, `scrape_configs`, and references to rule files.
- `check rules` validates a specific rule file, its PromQL, and the corresponding schema.

**Do not equate the two:** `check rules` passing does not prove the file is referenced by the loaded config; `check config` passing on a local file does not prove that exact file is running on the process/replica you are investigating.

### 4.2. Validate Every Rule File in Deployment Scope

If Prometheus config matches multiple files, validate **all files that will be loaded**. One broken rule file in the glob set can prevent a reload from applying changes as expected.

In a CI runner **that already has the file list provided by the pipeline**, you can run:

```bash
promtool check rules rules/api.yml rules/database.yml rules/storage.yml
```

The file paths above are student project examples only; do not scan repositories outside authorized scope. Always use the matching version of the Prometheus binary that executes the rules.

### 4.3. Exit Code Is the Signal, Not "Looks OK" in Stdout

Per Prometheus docs, `promtool check rules` exits `0` when valid and nonzero when invalid. In CI, fail the build on nonzero exit; do not parse arbitrary stdout text and treat exit 1 as PASS.

### 4.4. Linters Do Not Solve Missing Data

The rule:

```yaml
- alert: APIIsDown
  expr: imaginary_metric > 0
  for: 5m
```

can **parse validly**, even if `imaginary_metric` has never been scraped. Therefore `promtool check rules` passing **does not prove** PromQL has data, matches the right label selectors, or that the alert will fire.

### 4.5. Rule Unit Tests With Synthetic Input

```bash
promtool test rules /tmp/alert-rule-tests.yml
```

A `promtool test rules` fixture can verify firing alert sets at `eval_time` milestones and PromQL expression results. It runs offline without connecting to Alertmanager. It does not prove a pending alert appears in the runtime API or that notifications reach on-call.

### 4.6. Errors Unit Tests Can Catch

- `for` removed, causing firing too early.
- Grouping labels accidentally changed from per-instance to aggregate.
- Threshold changed from 5% to 50%.
- Annotation template outputs the wrong instance.
- Metric rename makes the expression empty on a new fixture.
- Recovery before firing still unexpectedly emits a firing alert.
- Two-instance alert expected, yet only one instance emitted.

### 4.7. Errors Unit Tests **Cannot** Catch Alone

- Prometheus container failed to mount the rule file.
- Rule group hits query timeout under production load.
- Scrape target goes stale or disappears from service discovery.
- Alertmanager route/silence/receiver is misconfigured.
- Prometheus server process is not ready yet due to WAL replay.
- Runtime version differs from the `promtool` version under test.

### 4.8. Should You Modify a Rule "Just to Make Tests Pass"?

No. When a test reports an alert is not firing at a threshold, first verify whether the expected condition and `activeAt` are right. Running a test fixture at `t=4m` on a `for: 5m` rule and expecting firing is a **test expectation error**, not a reason to shorten `for` to get green tests.

### 4.9. Do Not Edit Files Before Confirming the Source of Truth

In Helm/Prometheus Operator/GitOps, editing a file directly inside a container may be overwritten by a controller. Manual edits followed by restarts can bring the bug back. Identify the authoritative declaration source and deploy via a versioned workflow so post-reload checks prove what is running.

### 4.10. CI → Runtime Handoff Evidence Pack

```text
Git revision:
promtool version:
rule_paths:
rule_files globs:
check config exit code:
check rules exit code:
test rules exit code:
deploy revision:
reload timestamp/status:
/api/v1/rules matched?:
rule evaluation health:
```

A single line saying `promtool PASS` cannot substitute for this evidence pack.

## 5. Reloading Prometheus: A New File Is Not Automatically New Active Config

### 5.1. Two Common Reload Methods

The Prometheus Management API provides:

```text
POST /-/reload
PUT  /-/reload
```

This endpoint is **disabled by default** and only enabled when the process runs with `--web.enable-lifecycle`. Another approach is sending `SIGHUP` to the Prometheus process through an appropriate management mechanism.

**Do not enable `--web.enable-lifecycle` and expose the port to a public network just to test**; reload and quit endpoints carry administrative impact.

### 5.2. Example Command in an Authorized Environment

```bash
# Only when the lifecycle API is enabled and the caller is authorized.
curl -fsS -X POST http://prometheus-lab:9090/-/reload
```

The HTTP request may succeed at the network layer yet still fail to prove all new rules are active if a process/proxy/config is wrong. Use the reload status metric, Rules API, and logs as proof.

### 5.3. Failed Reloads Must Not Be Assumed to Wipe Running Config

Prometheus docs note that rule-file changes apply only when all rules are valid; when a reload fails, parts of the previous configuration can remain active depending on the component/change. Safe handling:

1. Preserve the currently loaded config revision.
2. Do not assume the new local file took effect.
3. Inspect the reload result/logs.
4. Fix the root cause in the source of truth, validate, and redeploy/reload.

### 5.4. Successful Reload Metric

```promql
prometheus_config_last_reload_successful
```

This is a Gauge whose value is `1` if the latest config reload/load succeeded and `0` if it failed (among standard Prometheus self-metrics). Depending on the release, it may also export the timestamp:

```promql
prometheus_config_last_reload_success_timestamp_seconds
```

Do not interpret `1` as proof that **rule X is in the file**; it only proves a valid reload occurred for the config read by that process. Verify rule X in `/api/v1/rules`.

### 5.5. Runtimeinfo API

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/status/runtimeinfo'
```

Some versions return:

```json
{
  "status": "success",
  "data": {
    "reloadConfigSuccess": true,
    "lastConfigTime": "2026-12-01T09:00:00Z"
  }
}
```

This abbreviated JSON is an **example** only. Docs note that fields in runtimeinfo may vary by version. Record the exact timestamp/instance when using it as evidence.

### 5.6. Effective Config API

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/status/config'
```

This API returns the YAML of the **loaded configuration**, not necessarily the local file on the operator's workstation. Inspect `rule_files` paths, evaluation interval, and selectors. Original YAML comments may be absent because the API re-serializes the configuration.

### 5.7. Effective Flags

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/status/flags'
```

Verify mode, query limits, lifecycle-related settings, and `rules.alert.for-*` (if present). Flags vary between newer and older Prometheus releases; do not assume defaults from this lesson if the binary overrides them.

### 5.8. Mismatch Between Config and Mounted Rule Files

`/api/v1/status/config` only shows **patterns** such as `/etc/prometheus/rules/*.yml`, not necessarily the contents of every rule file by path. To verify a specific rule, use `/api/v1/rules` (which includes file/name fields) and inspect mounted files in an authorized environment.

### 5.9. One Replica Reloaded, the Other Did Not

With HA Prometheus A/B, if A reloaded version 2 while B remains on version 1:

- Rules API behind a load balancer may alternate between returning two different lists.
- Alert statuses/notifications may diverge.
- A deduping Grafana datasource can mask the drift.

Query **each Prometheus instance directly** during labs/incidents, comparing reload timestamps/versions and rule groups. Do not treat `sum(config_reload_successful) = 2` as proof of the **same revision**.

### 5.10. `/-/ready` Is Not Rule Readiness

`/-/ready` returns 200 when Prometheus is ready to serve traffic, yet **does not guarantee** every rule evaluated successfully on its last run. Per docs, `/-/healthy` always returns 200 as a basic health endpoint, so do not use it to prove rule syntax/evaluation health.

### 5.11. Do Not Use Restart as the First Troubleshooting Step

If a rule is simply missing due to a wrong glob, restarting will not fix the glob and can disrupt self-monitoring or trigger WAL replay. If reload fails, read logs and fix first. A restart is a controlled administrative action with a concrete cause, not a substitute for diagnosis.

### 5.12. Reload Acceptance Checklist

```text
Correct Prometheus server/shard/replica? YES
Config source-of-truth revision? known
promtool check config? PASS
promtool check rules? PASS
Reload result? success
Config reload metric? 1 at correct process
Last config time? after rollout
Effective rule_files patterns? expected
/api/v1/rules includes exact file/group/name? YES
Rule health? ok
Rule lastEvaluation advancing? YES
```

Missing lines do not pinpoint root cause on their own, but they identify **which layer** still requires investigation.

## 6. Inspecting the Rule Manager via API Instead of Guessing From Screens

### 6.1. `GET /api/v1/rules`

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/rules'

curl -fsS 'http://prometheus-lab:9090/api/v1/rules?type=alert'

curl -fsS 'http://prometheus-lab:9090/api/v1/rules?type=record'
```

This endpoint lists **loaded rules** and evaluation metadata; use the `type=alert|record` filter per your version docs. Do not rely solely on UI text search, as the UI may have a different tab/filter selected.

### 6.2. Fields to Read in the Response

Responses commonly include:

```text
groups[].name
groups[].file
groups[].interval
groups[].lastEvaluation
groups[].evaluationTime
groups[].rules[].name
groups[].rules[].query
groups[].rules[].type
groups[].rules[].health
groups[].rules[].lastError
groups[].rules[].lastEvaluation
groups[].rules[].evaluationTime
groups[].rules[].alerts (alerting rules)
```

This field list is **for reference only**; the schema can change across Prometheus versions. Some fields/modes are optional—inspect the actual response. Do not hardcode scripts to fail if newer fields do not exist on your running release.

### 6.3. `health=ok`, `err`, and `unknown`

`health` reports the rule's evaluation status. A rule can be:

- `ok`: the latest evaluation reported no error.
- `err`: evaluation failed; read `lastError`.
- `unknown`: no evaluation has occurred yet or state is indeterminate.

**`health=ok` does not mean condition true.** An alert expression can return an empty vector and still report evaluation `ok`; a recording rule can produce no output series when input is absent and still be healthy.

### 6.4. `lastEvaluation` vs `evaluationTime`

- `lastEvaluation`: timestamp when the latest evaluation occurred.
- `evaluationTime`: duration of that evaluation.

If `lastEvaluation` stalls for much longer than `interval`, the group may not be running, the server may not be ready, queries may be backed up, or the API call hit the wrong instance. If `evaluationTime` approaches or exceeds `interval`, the group risks missing ticks.

### 6.5. Abbreviated Example Response

```json
{
  "status": "success",
  "data": {
    "groups": [
      {
        "name": "api-health",
        "file": "/etc/prometheus/rules/api.yml",
        "interval": 60000,
        "lastEvaluation": "2026-12-01T10:01:00Z",
        "evaluationTime": 0.045,
        "rules": [
          {
            "name": "APIIsDown",
            "type": "alerting",
            "query": "up{job=\"api\"} == 0",
            "health": "ok",
            "lastError": "",
            "evaluationTime": 0.001
          }
        ]
      }
    ]
  }
}
```

Numbers and timestamps in this response are **constructed for illustration**. In the API, `interval` is often reported in milliseconds while `evaluationTime` is in seconds. Do not compare `60000` with `0.045` without normalizing units.

### 6.6. The `alerts` Field Can Be Empty While the Rule Is Healthy

`[]` in `rules[].alerts` means the rule currently has no active alerts at that snapshot, which can happen because the expression is false, data is missing, label filters do not match, or the rule has not run yet. It is **not** a load error by itself if the rule is present with `health=ok`.

### 6.7. `/api/v1/alerts` for Inspecting Pending/Firing

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/alerts'
```

This endpoint returns active alert instances with `labels`, `annotations`, `state` (pending/firing), `activeAt`, and `value` depending on version. Use it to see why an alert has not transitioned to firing; compare UTC timestamps and labels rather than alert name alone.

### 6.8. When the API Looks Empty Because of a Load Balancer

If `prometheus.lab` is a Service routing to multiple replicas, each request to `/rules` or `/alerts` may hit a different process. Capture the exact URL/certificate/instance label; when seeing "rule flickers in and out", rule out LB drift before analyzing `for`.

### 6.9. Filtering Rule APIs When There Are Thousands of Groups

Newer Prometheus versions support filters `rule_name[]`, `rule_group[]`, `file[]`, and `group_limit` pagination (release-dependent). You can target a specific rule instead of fetching every group:

```bash
curl -G 'http://prometheus-lab:9090/api/v1/rules' \
  --data-urlencode 'type=alert' \
  --data-urlencode 'rule_name[]=APIIsDown'
```

If your release does not support these filters, fall back to the unfiltered endpoint; do not conclude a rule is absent merely because a filter parameter is unsupported or mismatched.

### 6.10. Read the Raw API When Dashboards Disagree

Grafana may point to Thanos/Mimir or a different cluster, whereas Prometheus UI points to the local server. When an alert rule disagrees with a panel, query the expression and rule state directly on the **exact local rule evaluator**; do not assume every datasource applies the same lookback, tenant, or dedup rules.

## 7. Slow Rule Evaluation: Measuring Duration, Interval, and Missed Ticks

### 7.1. Three Quantities to View Together

```promql
prometheus_rule_group_last_duration_seconds
prometheus_rule_group_interval_seconds
prometheus_rule_group_iterations_missed_total
```

- **Last duration:** time consumed by the **most recent group evaluation** (Gauge).
- **Interval:** expected interval between evaluations of the group (Gauge).
- **Missed iterations:** count of scheduled evaluations skipped because the rule group was still running (Counter).

These common metrics include a `rule_group` label and sometimes file/instance depending on version and self-scrape config. Inspect your actual `/metrics` and keep labels distinguishing HA replicas; do not assume group names are globally unique across a cluster.

### 7.2. Duration/Interval Ratio

```promql
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

When labels on both gauges match, the ratio shows what fraction of its deadline the last run consumed:

| Duration | Interval | Ratio | Interpretation |
|---:|---:|---:|---|
| 0.5s | 30s | 0.017 | Ample headroom |
| 10s | 30s | 0.33 | Not missing yet; watch trend |
| 27s | 30s | 0.90 | Near deadline; sensitive to jitter/load |
| 35s | 30s | 1.17 | At risk of skipping the next tick |

**Ratio > 1** is a strong warning signal, though not an exact equality "`missed = 1`" if scheduler/timestamps differ. The **missed counter** and `lastEvaluation` confirm actual misses.

### 7.3. Alerting on Missed Evaluations

```promql
increase(prometheus_rule_group_iterations_missed_total[15m]) > 0
```

This Counter increments when a scheduled evaluation is skipped because the previous group run has not finished, per recording rules docs. Such an alert belongs to **Prometheus observability**, not directly indicating an application fault.

Do not use:

```promql
prometheus_rule_group_iterations_missed_total > 0
```

as a "currently missing" alert because a Counter may have incremented long ago; use `increase`/`rate` over an appropriate window to catch recent events.

### 7.4. Why Does a Slow Group Drop Ticks?

Rule groups normally run on `interval`. If the prior evaluation is still running when the next tick arrives, Prometheus **skips** the next run instead of piling up unbounded concurrent executions of the same group. Recording rules docs note the group continues skipping until the in-flight evaluation completes or times out.

Consequences:

- Recording rules suffer **data gaps** in output.
- Alert conditions may not be observed at expected ticks.
- `for`/`keep_firing_for` become hard to predict against an ideal timeline.
- Alertmanager is not the place to fix missed evaluations.

### 7.5. `lastEvaluation` Is Recent History, Not a Future Schedule

The Rules API returns `lastEvaluation` and `evaluationTime`. If `lastEvaluation` fails to advance across multiple intervals even though the process stays `up=1`, check whether the rule manager is blocked, check version/ready state, query timeouts, and logs.

### 7.6. Recording Actual Timeline

Example 30s group interval:

```text
Expected ticks: 10:00:00  10:00:30  10:01:00  10:01:30
Actual start:   10:00:00            10:01:00  10:01:30
First run:      duration=48s
Outcome:        missed scheduled tick 10:00:30
```

This is an explanatory model, not a real scheduler trace. Confirm actual timestamps using missed counters, evaluation metadata, and logs.

### 7.7. Sum of Rule Durations vs Group Duration

Newer versions export metrics such as:

```promql
prometheus_rule_group_last_rule_duration_sum_seconds

prometheus_rule_evaluation_duration_seconds
```

The first can represent the sum of individual rule evaluations (especially with parallelism); the second is typically a Summary of individual rule evaluation durations. **Do not assume** group duration equals the sum of rule durations in every version: overhead, parallelism, TSDB append/state handling, and concurrency change the relationship.

Before relying on the first metric, **check actual exported names** on `/metrics`, as releases can rename fields. Group total duration/interval ratio remains the core operational signal.

### 7.8. Do Not Average Summary Quantiles Across Replicas

```promql
prometheus_rule_group_duration_seconds{quantile="0.99"}
```

When this Summary metric is exported, quantiles are computed per process over its summary window. Do not compute `avg by(cluster)(...quantile="0.99")` and call it cluster p99. For fleet overviews, use per-replica group last duration/ratio alongside missed/error counters.

### 7.9. Budget-Based Alerting Rules

```promql
(
  prometheus_rule_group_last_duration_seconds
  /
  prometheus_rule_group_interval_seconds
) > 0.8
```

If sustained for 10 minutes on a group, alert on "approaching deadline". **`0.8` is only an example**; volatile workloads may require a lower threshold. Combine with:

```promql
increase(prometheus_rule_group_iterations_missed_total[10m]) > 0
```

to detect actual missed ticks. Do not treat a ratio of 0.79 as safe when evaluations have heavy tails and you only inspect the latest sample.

### 7.10. Match Metric Units

`prometheus_rule_group_last_duration_seconds` is in **seconds**, as is `prometheus_rule_group_interval_seconds`. API `groups[].interval` may be in **milliseconds** in JSON. Always normalize units in comparison tables before concluding duration > interval.

### 7.11. A Rule Group Is a Bottleneck Unit

A group with 20 sequential rules can become slow because of **just one** heavy rule query. Identify the offending rule via per-rule evaluation times from the API, query logs, or authorized profiling; do not widen the entire group interval or disable all rules before knowing the root cause.

### 7.12. Inspect Charts Over at Least Two Windows

- 5m: recent burst issues.
- 1h: missed counts and duration p95/trend.
- 24h: post-deploy drift or TSDB growth.

If a group evaluates every 15m, a 5m window may lack enough samples or counter increments for interpretation. Adjust windows to match the real interval.

## 8. Why Rule Evaluation Gets Slow: Query Cost, Data, and Resources

### 8.1. Diagnose From Signals, Do Not Guess

| Symptom | Primary suspect | Additional evidence |
|---|---|---|
| Duration grows as series count rises | Cardinality/index scan | `prometheus_tsdb_head_series`, TSDB API |
| CPU rises, samples/s flat, query duration grows | Rule PromQL/Grafana contention | CPU cores, engine queries |
| Disk IO saturated, compaction running | TSDB blocks/index IO | Node/PVC/disk telemetry |
| One rule group slow while others fast | Heavy expression/group-specific | Per-rule eval time |
| Many groups slow simultaneously | Global CPU/RAM/query concurrency | Process/Go/engine metrics |
| Slow only on long ranges/regex | Range-vector fan-out | Query plan/selector cardinality |
| Query timeout or too many samples | Query limits, volume | `lastError`, flags, logs |
| Recording outputs many series | High-cardinality recording result | Rule group output/TSDB head |

### 8.2. Overly Broad Regex Matchers

```promql
sum(rate(http_requests_total{job=~".+"}[5m]))
```

Selecting every job carrying `http_requests_total` can trigger huge scans. If you only care about `api`:

```promql
sum by(job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Do not optimize by stripping label groupings needed for alert identity; choose selectors based on business scope.

### 8.3. Unbounded Labels Explode Matching Series

Example metric:

```text
http_requests_total{route="/checkout/12345",user_id="u987",...}
```

`route` carrying raw IDs instead of route templates can generate hundreds of thousands of series. A recording rule scanning all of them before `sum` still pays high input cardinality cost even when outputting one series. Fix instrumentation or controlled metric relabeling; do not simply tack `sum` onto the end and expect query cost to drop proportionally.

### 8.4. Long Range-Vector Windows

```promql
sum(rate(http_requests_total[30d]))
```

A rule running every 30s while scanning 30 days of data can read massive sample volumes. If the goal is a 5m error rate, use `[5m]`. If 30d statistics are truly needed, consider appropriate pre-aggregation/downsampling recording rules rather than scanning full history on every evaluation.

### 8.5. Subquery Fan-Out

```promql
max_over_time(
  (
    sum by (job) (rate(http_requests_total[5m]))
  )[24h:10s]
)
```

A 24h subquery at 10s resolution produces roughly 8,640 evaluation steps **per output series** (plus input scans), making it very expensive when evaluated every minute. Pick resolution and range to fit your SLO; use recorded time series for repeated window aggregations.

### 8.6. Unnecessary Joins and Many-to-Many

```promql
rate(container_cpu_usage_seconds_total[5m])
* on(pod) group_left(node)
kube_pod_info
```

If `pod` is not unique across namespaces/clusters, the join can fail with many-to-many errors or produce wrong semantics. Use `on(cluster,namespace,pod)` and ensure one side is unique. A vector-matching evaluation error **is not "condition false"**; read `lastError` instead of waiting for the alert to fire.

### 8.7. Heavy Regex and `label_replace` in Queries

Repeated `label_replace` over millions of series with complex regex raises CPU/allocations; normalizing labels at instrumentation/relabeling time is better when feasible. However, altering label schemas affects dashboards, rules, and Alertmanager; migrate with regression tests.

### 8.8. Histogram Queries

Classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

If a classic histogram has 50 buckets × hundreds of routes/instances, input query cost is high. For native histograms, the expression differs:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

Do not run classic `_bucket` queries once a source switches completely to native histograms and call the empty vector a "healthy service". Verify metric type/representation first.

### 8.9. Query Warnings/Infos

The HTTP query API can return `warnings` or `infos` (feature/version-dependent), such as when mixed float/native histogram samples cause partial results to be dropped. A graph showing fewer series than expected is not necessarily caused by absent targets; inspect the full payload and version-specific annotations.

### 8.10. Query Limits/Timeouts

```text
execution exceeded time limit
query processing would load too many samples
too many series / max samples
```

Exact messages vary by engine/version; logs and API `lastError` provide proof. With the `query-cost` feature in newer Prometheus versions, additional series/sample-read/time limits exist; verify server flags and documentation.

### 8.11. Concurrent Query Contention

Prometheus enforces query concurrency limits, and some releases offer `--rules.max-concurrent-evals`. When heavy Grafana queries and rule evaluations compete for CPU/memory, durations can climb without traffic changing. Check `prometheus_engine_queries`, process CPU/RSS, query duration, and cache/storage IO; do not blindly raise concurrency infinitely (risking OOM).

### 8.12. Garbage Collection and TSDB Compaction

Go heap GC, Head compaction, WAL writes/checkpoints, and mmap disk reads can temporarily slow queries/rules. Compare `prometheus_tsdb_head_series`, `process_resident_memory_bytes`, CPU, disk IO, and compaction counters. If one query is consistently slow, fix the query first; if the whole engine stays slow for hours, evaluate capacity/sharding/storage.

### 8.13. Investigative Queries Have Side Effects

Running a 30-day `query_range` at 1s step across all TSDB during an incident can slow the server down further. During incidents, prioritize:

1. Rules API `health`/`lastError`.
2. Per-group self-metrics.
3. Querying the expression at **a single timestamp** with bounded labels.
4. Narrowing range/step as needed.
5. Enabling query logging/profiling only after weighing overhead/privacy.

### 8.14. Optimize Using a Before/After Measurement Loop

```text
Baseline group duration / missed / CPU / Head series
  → candidate expression change
  → promtool tests and staging
  → measure same workload
  → canary rollout
  → compare rule duration, output labels, and alert state
```

Do not accept an optimization solely because duration dropped if it **drops essential labels**, resets `for`, or alters business thresholds.

## 9. Evaluation Errors Differ From Slow Evaluation and Empty Expressions

### 9.1. Three Distinct Outcomes

| Evaluation outcome | API/metric | Effect |
|---|---|---|
| **Success + nonempty vector** | `health=ok`, vector has elements | Recording writes output; alert can become pending/firing |
| **Success + empty vector** | `health=ok`, expression empty | Recording writes no output; alert inactive |
| **Failed evaluation** | `health=err`, `lastError`, failure Counter increments | No successful result; not treated as condition false |

A rule "not firing" because of a query error must be investigated differently from a healthy rule whose expression does not match.

### 9.2. Evaluation Failure Counter

```promql
prometheus_rule_evaluation_failures_total
```

This Counter tracks total failed rule evaluations. To detect recent errors:

```promql
increase(prometheus_rule_evaluation_failures_total[15m]) > 0
```

Do not alert continuously off raw Counter `> 0` after a past error. Use exported labels to tie failures to rule group/rule type/instance when available, and check API `lastError` for the exact message.

### 9.3. Understanding `group.limit`

Per recording-rules docs: when the number of **alert instances** or **recorded series** produced by a rule exceeds the group's `limit`, the result of that run is discarded; for alerting rules, **active/pending/inactive alert states for that rule may be cleared** and the evaluation records an error (without writing stale markers per docs).

```yaml
groups:
  - name: api-limits
    limit: 100
    rules:
      - alert: APITooManyErrors
        expr: rate(http_requests_total{code=~"5.."}[5m]) > 1
        for: 5m
```

If the expression returns 5,000 label sets (> 100), **do not** expect Prometheus to pick "the first 100 alerts" and proceed. This is an **evaluation failure** that can wipe alert state; check `lastError` and input cardinality.

### 9.4. Do Not Bypass Limits With `limit: 0` Regardless of Load

`limit: 0` disables this output cap on the group; it can allow huge volumes of alert instances/time series, triggering memory spikes or Alertmanager storms. The root cause is often raw request IDs or missing aggregation; fix the query/labels before adjusting the budget.

### 9.5. Template Evaluation Errors

An annotation template referencing a nonexistent label/series or invalid syntax can cause unexpected rule evaluation errors (severity depends on context). Check `promtool check rules`, runtime `lastError`, and test expected annotations. Best practice is keeping templates simple:

```yaml
annotations:
  summary: 'Instance {{ $labels.instance }} is down'
  description: 'Current value {{ $value }}'
```

Put dynamic values in **annotations**, never in identity labels.

### 9.6. Append Conflicts on Recording Rules

If recording rule `record: job:http_requests:rate5m` writes a series with the exact same metric name, label set, and timestamp as another source, TSDB can reject duplicate/out-of-order samples. Inspect rule output labels, recording name uniqueness, write/relabel pipelines, and TSDB append errors; do not only check PromQL parsing.

### 9.7. Stale Output and Data Gaps

When a recording rule runs slowly or misses evaluations, its output exhibits gaps; Prometheus applies staleness semantics when an expression returns empty for previously recorded series. Do not fill every missing sample with 0 on dashboards and treat the recording rule as healthy.

### 9.8. Evaluation Error Does Not Mean Instant "Resolved"

Do not infer an alert condition cleared simply because rule status is `err`. Check Prometheus actual active alerts, version rule state policy, and source data; an evaluation error can mask a broken application. A dedicated alert for rule engine health is essential.

### 9.9. Evaluation Error Triage Branch

1. Retrieve `lastError` and timestamp from `/api/v1/rules`.
2. Query the exact expression at the matching Prometheus time/offset if any.
3. Classify as parse/runtime/limit/timeout/many-to-many/append.
4. Read failure/missed/duration metrics.
5. Check source data and resource budgets.
6. Fix the query/config in a lab, validate, canary, and re-measure.

### 9.10. Self-Monitoring Alerts for the Rule Engine

```promql
increase(
  prometheus_rule_evaluation_failures_total{job="prometheus-self"}[15m]
) > 0

increase(
  prometheus_rule_group_iterations_missed_total{job="prometheus-self"}[15m]
) > 0
```

Alerts covering **Prometheus rule engine health** should also be monitored by an external observer or peer HA Prometheus: when Prometheus itself goes down, self-scrapes and self-evaluated alerts can vanish.

## 10. "Failing to Transition to Firing": Understanding `for` and Alert States

### 10.1. `for` Measures Duration Across Evaluations

```yaml
groups:
  - name: api-health
    interval: 1m
    rules:
      - alert: APIIsDown
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: critical
```

If instance `api-a` first matches at the **10:02** evaluation and stays matching continuously afterward:

| Tick UTC | `up` | Expr result | Alert state |
|---|---:|---|---|
| 10:00 | 1 | Empty | inactive |
| 10:01 | 1 | Empty | inactive |
| 10:02 | 0 | Element | pending, `activeAt=10:02` |
| 10:03 | 0 | Element | pending |
| 10:04 | 0 | Element | pending |
| 10:05 | 0 | Element | **firing** |
| 10:06 | 1 | Empty | inactive if no grace |

`for: 3m` is **not** "3 error samples", "3 failed scrapes", or "3 minutes since the app actually went down" regardless of scrape/evaluation cadence. It counts from when **rule evaluation first sees the matching alert instance**.

### 10.2. Pending Resets Before Threshold

```text
10:02 condition true → pending
10:03 condition true → pending
10:04 condition false → inactive
10:05 condition true → NEW pending
10:08 condition true → firing if continuous since 10:05
```

A recovery before `for` clears pending; the next occurrence must accumulate again. If a rule stays pending endlessly, check **whether the expression matches continuously at every tick and whether labels remain stable**.

### 10.3. `keep_firing_for` Only Applies After Firing

```yaml
- alert: APIIsDown
  expr: up{job="api"} == 0
  for: 3m
  keep_firing_for: 5m
```

`keep_firing_for` keeps an **already-firing alert** firing for a grace window once the condition stops matching; it does not keep pending alive when an alert has never fired. Increasing grace to fix an alert stuck in pending is targeting the **wrong layer**.

### 10.4. Signals to Inspect

```promql
ALERTS{alertname="APIIsDown",alertstate="pending"}

ALERTS{alertname="APIIsDown",alertstate="firing"}
```

Prometheus stores synthetic `ALERTS` series with value **1** while active in the corresponding state, then marks them stale when that state ends. **Do not** assume ending a state writes a sample value of `0`.

### 10.5. `/api/v1/alerts` and `activeAt`

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/alerts'
```

Inspect `labels`, `state=pending|firing`, `activeAt`, and `value`. If `activeAt` shifts from 10:02 to 10:04, that is evidence the prior instance reset or changed identity (or state restoration/reload intervened), not simply "Prometheus forgot how to count `for`".

### 10.6. No `for` Clause

If `for` is omitted or `0s`, the alert can fire immediately **on the very first evaluation** returning an element. However, Alertmanager notifications may still arrive later due to `group_wait`, routing, or receiver latency—do not treat email arrival time as firing time.

### 10.7. Slow Evaluation Prevents Precise `for` Counting

If a group interval is 30s while duration regularly runs 45s, missed iterations can delay first-match observation or skip intermediate ticks. Even though `for` measures duration since `activeAt`, condition continuity during skipped ticks is not continuously observed. Check `missed_total` and `lastEvaluation` instead of promising "firing at exactly 3m after app failure".

### 10.8. Rule Time Offset

If a group sets `query_offset: 2m`, an evaluation at wall-clock 10:05 can query **data as of 10:03** (exact details vary by version/semantics). `activeAt` and condition arrival shift accordingly. When comparing a current Grafana query with the rule manager, evaluate the expression at the **same effective time**.

### 10.9. Same Alert Name With Different Labels Means Different Instances

```text
APIIsDown{job="api",instance="a",severity="critical"}
APIIsDown{job="api",instance="b",severity="critical"}
```

Two instances track independent `activeAt` timers. If A has been failing for 5m while B only started 1m ago, A can be firing while B is pending; there is no shared `for` clock across an entire alertname.

### 10.10. Do Not Treat a Grafana Dashboard as the Sole Source of State

Grafana might query another server, use a different step/offset, or display downsampled averages. To diagnose no-firing, query the expression **on the exact Prometheus instance evaluating the rule** and read API state at the same UTC timestamp.

### 10.11. Alert Expressions Returning Value 0 Are Still Active

```promql
up{job="api"} == 0
```

When `up=0`, filter comparison keeps a vector element whose **sample value is 0**. The alerting rule considers this element active; it **does not require** value > 0.

Common mistake:

```promql
up{job="api"} == bool 0
```

When `up=1`, a `bool` comparison produces a sample value of `0`, **yet it is still a vector element**; used directly in an alert rule, it becomes active and causes false firing. Use the filter comparison `== 0` for this alert.

### 10.12. Test `for` With Fixtures, Not Just by Stopping Services

A test case should assert:

```text
t0 healthy: no firing
t1 first match: pending, no firing
t2 before for: still no firing
t3 at for threshold: firing
t4 recovery: inactive if keep=0
t5 new match: pending from zero
```

`promtool alert_rule_test` checks only **firing alerts**, so no-firing assertions do not prove pending state on their own. Combine with `/api/v1/alerts`/`ALERTS` in a runtime lab when full state verification is required.

## 11. Empty Expressions, Staleness, Zero, and No-Data: Top No-Firing Causes

### 11.1. Alerts Appear Only When Instant-Vector Results Contain Elements

Prometheus expression:

```promql
up{job="api"} == 0
```

returns:

- `up=0`: matching element.
- `up=1`: empty (condition false).
- `up` completely **absent**: empty (no data to decide).

Both empty cases have very different operational meanings. Distinguish them by querying `up{job="api"}` and checking target inventory.

### 11.2. Scrape Failure Differs From Target Disappearing From Discovery

**Target still discovered, HTTP scrape fails:**

```text
up{job="api",instance="api-a"} = 0
```

**Target dropped from service discovery or loses label set:**

```text
up{job="api",instance="api-a"} may become stale / vanish
```

Thus `up==0` cannot reliably detect "an entire target vanished" when it drops out of discovery. Maintain expected-target inventory and a separate no-data/target-count alert.

### 11.3. How to Use `absent`

```promql
absent(up{job="api"})
```

Returns an element when **no `up{job="api"}` series exists at all** at query time, yet does not catch a single missing instance if peer instances still report data.

```promql
absent_over_time(up{job="api"}[10m])
```

Returns an element when no samples exist across the 10m window for that selector (subject to staleness/range semantics). Do not use `absent_over_time` as a replacement for `up==0` on targets still being scraped unsuccessfully.

### 11.4. Missing Samples Differ From Stale Markers

Prometheus instant selectors apply a **lookback delta**; when a single scrape misses a sample without a staleness marker yet, the query can select the nearest valid sample within lookback. A staleness marker stops the instant selector from picking old samples from the stale timestamp onward.

Do not assume "no new sample at `t=10:02`" automatically means "instant query at `10:02` is empty" without checking lookback/staleness semantics.

### 11.5. Overly Short Range-Vector Windows

```promql
rate(http_requests_total[1m]) > 100
```

With a 60s scrape interval, many evaluation windows contain only **one sample** or not enough for `rate`. The expression can evaluate empty and reset pending even under real high load.

Proper fix: pick a range wide enough for **at least several samples** given scrape cadence/jitter, then measure the result. Do not lengthen `for` endlessly to mask empty query inputs.

### 11.6. Wrong Labels in Selectors

Source example:

```promql
up{job="api-server",namespace="prod"}
```

Rule:

```promql
up{job="api",namespace="production"} == 0
```

The metric exists, yet labels fail to match. Inspect actual `/api/v1/series` over a narrow time scope and `/api/v1/targets`, checking target relabeling, external labels, and remote datasources; do not blindly swap selectors.

### 11.7. Expression on Disk Differs From Effective Expression

Editing `expr` in Git without deploying/reloading leaves Prometheus evaluating the old query; Grafana running the new query yields different results. The `query` field in the Rules API is the authoritative check for the running expression.

### 11.8. Zero Traffic When Computing Error Ratios

```promql
sum by (job) (rate(http_requests_total{code=~"5.."}[5m]))
/
sum by (job) (rate(http_requests_total[5m]))
> 0.05
```

When there is zero traffic, the denominator is 0 or missing, so the ratio can yield NaN, empty, or Inf depending on samples and labels. Never call an empty result "0% errors" when data is simply insufficient. Test zero-traffic and minimum-traffic guards:

```promql
(
  sum by (job)(rate(http_requests_total{code=~"5.."}[5m]))
  /
  sum by (job)(rate(http_requests_total[5m]))
  > 0.05
)
and on(job)
(
  sum by (job)(rate(http_requests_total[5m])) > 1
)
```

`> 1` means requests/s in this example; tune against your baseline. If the goal is detecting **unexpected zero traffic**, create a separate expected-traffic alert.

### 11.9. `or vector(0)` Can Mask Problems

```promql
rate(http_requests_total[5m]) or vector(0)
```

An unconditional zero fallback can turn dashboards "green" right when metrics disappear, or create label-less elements that break alert logic. Use fallbacks only when semantics are crystal clear; never treat zero as proof that scraping succeeded.

### 11.10. Metric Type/Naming Mismatch When Switching Histograms

Classic:

```promql
histogram_quantile(
  0.95, sum by (job, le) (rate(request_duration_seconds_bucket[5m]))
)
```

Native:

```promql
histogram_quantile(
  0.95, sum by (job) (rate(request_duration_seconds[5m]))
)
```

If instrumentation switches to native histograms while the rule still looks for `_bucket`, the query may return empty; the rule stays **`health=ok` yet never fires**. Check `__name__` inventory and native histogram support/version instead of mistaking empty results for low latency.

### 11.11. Dependent Recording Rule Has No Data

Alert:

```promql
job:http_requests:rate5m > 100
```

If recording rule `job:http_requests:rate5m` has not loaded or evaluated successfully yet, the dependent alert stays empty even though raw `http_requests_total` has data. Inspect the recording rule API, metric query, and dependency groups—not just the alert group.

### 11.12. Observing Data Freshness

```promql
time() - timestamp(up{job="api"})
```

The unit is **seconds since the latest sample chosen by the instant selector**. This freshness check is helpful, though you must understand lookback, exporter-supplied timestamps, and stale markers; if the series is already missing, this expression returns empty too rather than "infinity".

### 11.13. Query at the Exact Evaluation Time

If a rule group has `query_offset: 2m`, it evaluates data shifted backward in time. Grafana querying at "now" can show an element the rule has not evaluated yet. Use `/api/v1/query?time=...` on the exact process/time window/offset to reproduce it.

### 11.14. When Data Is Insufficient, Report Data Quality Explicitly

Well-designed alerting separates:

```text
ServiceDown         = target discovered, up=0
ServiceNotObserved  = expected target/metric absent
RuleEngineUnhealthy = rule eval failures/missed
```

Do not demand that a single `up==0` expression catch every monitoring failure, or abuse `bool` to coerce zeros and trigger false positives.

## 12. Label Identity, Pending Resets, State Restoration, and HA

### 12.1. Identity Matters More Than Rule Name

Two alerts sharing an `alertname` with different `instance` labels are two separate instances:

```text
APIIsDown{job="api",instance="api-a",severity="warning"}
APIIsDown{job="api",instance="api-b",severity="warning"}
```

Each instance maintains its own `activeAt`/pending timer. If an aggregator accidentally strips `instance`, multiple alerts collapse into one; conversely, injecting unbounded labels spawns thousands of instances and floods Alertmanager.

### 12.2. Dynamic Label Bug Using `$value`

**Wrong**:

```yaml
- alert: APIQueueHigh
  expr: queue_depth{job="api"} > 100
  for: 10m
  labels:
    severity: warning
    current_depth: '{{ $value }}'
```

When `queue_depth` changes 120 → 121 → 123, `current_depth` creates a **new alert label set** on every evaluation; `for` can reset repeatedly and never reach threshold.

**Right**:

```yaml
- alert: APIQueueHigh
  expr: queue_depth{job="api"} > 100
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: 'Queue depth high on {{ $labels.instance }}'
    description: 'Current depth={{ $value }}'
```

Dynamic values belong in **annotations**; labels should carry stable identity/routing dimensions.

### 12.3. Do Not Rely Only on Labels Shown in Grafana

A source metric with `team="payments"` overridden by rule labels `team: platform` adopts the rule label per Prometheus docs. When routing or `activeAt` differs, compare the label set **after rule processing** in `/api/v1/alerts`, not just raw metric labels.

### 12.4. Grouping Changes Identity

```promql
sum(rate(http_requests_total{status=~"5.."}[5m])) > 10
```

This expression yields a single aggregated alert without `job` or `instance`. If per-service granularity is needed:

```promql
sum by(job) (
  rate(http_requests_total{status=~"5.."}[5m])
) > 10
```

If per-instance is needed, use `sum by(job,instance)`. Do not retain `request_id` or raw URL paths in alerts unless backed by a cardinality budget.

### 12.5. Changing Severity/Team Can Reset Pending

Deploying a change from `severity: warning` → `severity: critical` changes the final alert identity; rules/Alertmanager may treat it as a brand-new pending instance while resolving the old alert. Rollout testing must cover names, labels, reload timing, and routing—not expression syntax alone.

### 12.6. HA Replicas Are Two Independent Rule Evaluators

HA Prometheus replicas A/B can evaluate a rule producing the same logical application label set:

```text
prometheus-a: APIIsDown{job="api",instance="api-a"}
prometheus-b: APIIsDown{job="api",instance="api-a"}
```

If A/B send identical final labels to Alertmanager, Alertmanager can dedup them; if each replica injects `replica=a/b` via external labels without normalization design, they become two separate identities.

Distinguish **local Prometheus rule state**, **final labels received by Alertmanager**, and **notification dedup behavior**.

### 12.7. Prometheus Has `for` State Restoration After Outages

Prometheus server provides flags (version-dependent):

```text
--rules.alert.for-outage-tolerance
--rules.alert.for-grace-period
```

In current CLI docs, defaults may be **1h** and **10m**. These two knobs assist restoring pending `for` timers after Prometheus outages; they are **not** `for`/`keep_firing_for` in rule YAML and not Alertmanager `group_wait`.

### 12.8. Restarts Do Not Universally Reset or Universally Preserve Pending

Prometheus can restore pending state via `ALERTS_FOR_STATE` samples and config flags, yet cannot guarantee preservation if the outage exceeds tolerance, rule label identity changes, data is missing, or restore conditions are unmet.

Therefore both "every restart resets `for`" and "`for` always survives restarts" are unsafe universal rules. In staging, test the **exact binary version, flags, and outage durations**.

### 12.9. `ALERTS_FOR_STATE` Differs From `ALERTS`

Prometheus uses synthetic `ALERTS_FOR_STATE` series internally to support persisting/restoring `for` start times per its implementation:

- `ALERTS`: active pending/firing alert instances currently generated by rules.
- `/api/v1/alerts`: snapshot of active state and `activeAt`.
- `ALERTS_FOR_STATE`: state-restoration helper data, **not a notification log** and not the sole source for current pending state.

### 12.10. Rule Reloads Must Also Test State

Prometheus updates groups upon reload. If expression, group interval, labels, `query_offset`, or group config change, rule state retention/transfer can vary by implementation. Do not bundle multiple parameter edits in one rollout and assume you know why pending reset. Test one change at a time on canary.

### 12.11. Local Labels Differ From External Labels

`external_labels` may be attached when sending alerts to Alertmanager or remote systems while absent from local metric queries. When comparing identity, record all four:

```text
Metric labels at evaluation:
Rule output labels:
Prometheus external labels:
Alertmanager received labels:
```

Missing any one of the four layers can mislead operators on whether two alerts share identity.

### 12.12. Two Instances Failing at Staggered Times

With `for: 3m` and 1m evaluation:

```text
api-a first match at t2 → firing t5
api-b first match at t4 → firing t7
```

At `t5`, having A firing while B is pending is **correct**. Do not call B "stuck in pending" when it has only been active for 1 minute.

### 12.13. Evidence of Label Churn

```text
10:02: APIQueueHigh{instance="api-a",current_depth="121"}
10:03: APIQueueHigh{instance="api-a",current_depth="123"}
```

Same alertname, changing identity. Fix the labels and verify `activeAt` remains stable across `for`. Raising `for` only makes the problem worse.

## 13. Recording-Rule Dependencies and Query Offset

### 13.1. Dependency Through Recorded Series

```yaml
groups:
  - name: api-recording
    interval: 30s
    rules:
      - record: job:api_errors:rate5m
        expr: |
          sum by(job) (
            rate(http_requests_total{code=~"5.."}[5m])
          )

  - name: api-alerts
    interval: 30s
    rules:
      - alert: APIErrorsHigh
        expr: job:api_errors:rate5m > 20
        for: 5m
```

An alert can be healthy yet inactive if the recording metric does not exist yet, is delayed, or went stale.

### 13.2. Investigation Workflow

```promql
http_requests_total{job="api"}

job:api_errors:rate5m

job:api_errors:rate5m > 20
```

If raw metric has data yet recorded metric is missing → investigate recording rule load/evaluation/append. If recorded metric has data yet the comparison is empty → inspect threshold/time/labels. If expression returns elements yet alert stays pending → inspect `for`/identity.

### 13.3. Do Not Rely on Ordering Across Groups

Rules in the same group run sequentially, yet **never** assume two independent groups execute in a fixed order at the same wall-clock tick. If an alert group runs ahead of a recording group, it can observe the previous sample; design dependencies, intervals, and query offsets using real timing data.

### 13.4. Query Offset Has Trade-Offs

```yaml
groups:
  - name: api-alerts
    interval: 30s
    query_offset: 1m
    rules:
      - alert: APIErrorsHigh
        expr: job:api_errors:rate5m > 20
        for: 5m
```

An offset gives remote/scrape/recording data time to arrive, yet **increases detection and recovery latency**. Never crank up offset merely to make tests pass.

### 13.5. Global Rule Query Offset

Current releases support `global.rule_query_offset` as a default, overridden by per-group `query_offset`. When two groups return divergent results, inspect effective offsets via the loaded config API.

### 13.6. Scrape Interval Does Not Equal Evaluation Interval

```text
Scrape every 60s
Recording every 30s
Alert group every 30s
```

Several evaluations will observe the exact same prior sample; `rate(...[1m])` may lack 2 samples. Do not drop evaluation interval to 1s to "make rate update faster" if inputs only scrape every 60s.

### 13.7. New Recording Rules Have No Automatic Backfill

A brand-new rule generates recorded samples starting from its first evaluation; it does not backfill 30 days of history. Multi-day dashboard gaps prior to deployment are expected and do not mean the rule failed to load.

### 13.8. Output Limits Can Make Recorded Metrics Disappear

Exceeding group `limit` discards output and sets `health=err`. Raise limits only once cardinality causes are understood; otherwise a rule can inject millions of series into TSDB.

### 13.9. Same-Group Dependencies Also Carry Cost

Rules within the same group execute sequentially at the same evaluation timestamp per docs; a chain of multiple expensive computations increases total group duration. Balance sequential dependencies against group interval rather than blindly splitting across groups while expecting synchronized outputs.

### 13.10. Rule Names Are Data Contracts

Replacing a raw expression with recorded series `job:api_errors:rate5m` introduces a distinct metric with its own naming, labels, evaluation cadence, and freshness. Test recording outputs before repointing alerts and dashboards so alerts never point at ungenerated names.

### 13.11. `for` Starts According to the Recorded Condition

If a recorded metric arrives one minute later, pending onset shifts correspondingly; `for: 5m` counts from the alert's **first matching evaluation**, not from the underlying app event.

### 13.12. Measuring Freshness of Recorded Samples

```promql
time() - timestamp(job:api_errors:rate5m)
```

Measured in seconds; if the recorded series goes stale, this expression may return empty. Combine `lastEvaluation` with missed/error counters to distinguish no-data from delayed data.

## 14. Firing Without Notification: That Is the Alertmanager Branch

### 14.1. Confirm Prometheus State First

If:

```promql
ALERTS{alertname="APIErrorsHigh",alertstate="firing"}
```

returns an element with value 1, the rule has passed the `for` stage. Remaining investigation belongs in the alert sender / Alertmanager; **do not lower thresholds or delete `for`** to "force an email".

### 14.2. Which Alertmanager Endpoints Does Prometheus See?

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/alertmanagers'
```

Inspect active vs dropped endpoints alongside DNS/host/port connectivity, scheme, TLS/auth/tenant, network policy, and path prefixes. An unreachable Alertmanager keeps rules firing indefinitely without delivering notifications.

### 14.3. Did Alertmanager Receive the Alert?

```text
GET http://alertmanager-lab:9093/api/v2/alerts
GET http://alertmanager-lab:9093/api/v2/alerts/groups
```

If Alertmanager sees the alert, continue checking routing, silences, inhibition, and group timing. If not, check Prometheus alert sender queues, backoffs, failures, and logs—especially when HA Prometheus replicas inject distinct external labels.

### 14.4. Four Timers Commonly Confused

| Parameter | Layer | Function |
|---|---|---|
| `for` | Prometheus | How long condition must hold before firing |
| `keep_firing_for` | Prometheus | Hold firing after condition turns false |
| `group_wait` | Alertmanager | Wait before sending first notification in a group |
| `group_interval` / `repeat_interval` | Alertmanager | Cadence for group updates / repeat notifications |

They do not sum into a single fixed SLA. Alertmanager scheduling, retries, receiver latency, dedup, and silences/inhibitions also play a role.

### 14.5. Silences and Inhibition Are Not Rule Failures

A firing alert can be suppressed by:

- A silence matching `alertname`/`team`/`severity`.
- Inhibition from an upstream alert (such as cluster unavailable).
- Mute/active time intervals.
- Route-based grouping and dedup.

Inspect Alertmanager APIv2 flags/groups and config; never disable production silences just to test without proper authority and change approval.

### 14.6. `group_wait` Can Swallow Brief Firing Bursts

An alert firing for 20s and then resolving with `group_wait=30s` may produce **zero firing notifications** even though the rule worked correctly. This is intentional behavior to prevent notification storms from transient blips.

### 14.7. Mismatched Routing Labels

`severity=page` when a route matcher only matches `severity=critical` sends the alert to a fallback/default route or skips the expected receiver. Compare **final labels** inside Alertmanager, not just raw PromQL source labels.

### 14.8. HA Dedup

Two HA Prometheus replicas can emit the same logical alert. If Alertmanager sees matching final labels per design, dedup collapses them into one notification; if labels differ, two alerts/notifications can appear. Test expected behavior against your HA design rather than counting emails as a proxy for firing alerts.

### 14.9. Receiver HTTP 200 Does Not Prove Human Receipt

A webhook HTTP 200 shows the receiver accepted the payload at one hop; Slack/email/pager services may still encounter downstream queues, rate limits, or missing human ack. Delivery SLO verification requires proof reaching the target channel/ack mechanism.

### 14.10. Safe Testing via an Internal Sink

In a lab, route alerts to an internal HTTP notification sink:

```text
received_at_utc
alertname / labels / groupKey
status firing|resolved
startsAt / endsAt
receiver
webhook HTTP status
```

Never send synthetic alerts into production Alertmanager, and never log PII/secrets. This is integration testing, **not** a substitute for Prometheus rule unit tests.

## 15. Runbook A: Rule Not Loaded

### 15.1. Trigger Condition

The rule exists in Git/ConfigMap and `promtool check rules` passes, yet `/api/v1/rules` on the target process **lacks the rule**.

### 15.2. Step A1 — Confirm the Exact Instance

Record Prometheus URL, cluster/shard/replica, version, and mode. If queries traverse a load-balanced Service, determine which backend answered. One replica may have loaded while another has not.

### 15.3. Step A2 — Effective Config

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/status/config'
```

Inspect `rule_files` (not just Git); verify glob matches filenames, extensions, and directories **on the container filesystem**.

### 15.4. Step A3 — Inspect Mounted Paths

In an environment where administrative access is authorized, verify the file exists at the path Prometheus sees, checking symlinks, UID permissions, ConfigMap mounts, and source-of-truth revision. Do not edit files in production outside the change process.

### 15.5. Step A4 — Check Syntax and Config

```bash
promtool check rules /etc/prometheus/rules/api.yml
promtool check config /etc/prometheus/prometheus.yml
```

Run against the exact files and matching/compatible version; do not assume container loading matches a laptop promtool run.

### 15.6. Step A5 — Check Reload Status

```promql
prometheus_config_last_reload_successful

prometheus_config_last_reload_success_timestamp_seconds
```

Via API:

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/status/runtimeinfo'
```

Cross-check rollout UTC time, parse/permission logs, and expected revision. Never expose public lifecycle APIs merely to trigger reloads.

### 15.7. Step A6 — Controlled Reload

After fixing the source of truth and validating, trigger reload via the approved mechanism (`SIGHUP`, or `POST /-/reload` if enabled). Wait for the Rules API to show the exact group/file/name and confirm health/`lastEvaluation` advancing.

### 15.8. Step A7 — Confirm Other Rules Were Not Lost

A glob edit can silently exclude older files. Compare before/after rule group inventories and CI expectations instead of checking only for the single new rule.

### 15.9. Rollback

If config reload fails: identify which config revision remains active, roll back Git/ConfigMap per standard process, and re-validate. Never delete active rule files or restart all HA replicas simultaneously.

### 15.10. Root Cause Classification

```text
RULE_NOT_FOUND
RULE_FILE_GLOB_MISMATCH
RULE_FILE_NOT_MOUNTED
RULE_PERMISSION_DENIED
RULE_SYNTAX_ERROR
RULE_UNSUPPORTED_VERSION
CONFIG_RELOAD_FAILED
WRONG_PROMETHEUS_INSTANCE
```

Back each code with concrete evidence (API, logs, paths, versions) rather than logging a generic "Prometheus bug".

## 16. Runbook B: Group/Rule Slow or Failing Evaluation

### 16.1. Trigger Condition

The rule appears in the API, yet:

```text
health=err
lastError non-empty
high evaluationTime
group duration/interval near or above 1
missed iterations increasing
recorded metrics showing gaps
```

### 16.2. Step B1 — Measure the Exact Group

```promql
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds

increase(prometheus_rule_group_iterations_missed_total[15m])
```

Filter to specific `instance`/`rule_group`, avoiding summing across HA replicas that could hide one lagging replica.

### 16.3. Step B2 — Check Failure Counter

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

If > 0, inspect `lastError` and logs to classify: timeout, max samples, many-to-many, template error, output limit, or append/storage error. If zero errors yet high duration, focus on performance.

### 16.4. Step B3 — Identify Expensive Rules

Fetch `groups[].rules[].evaluationTime` and `lastEvaluation` via API. In a 10-rule group where 9 rules take 1ms and one takes 20s, optimize the **20s rule** rather than stretching intervals everywhere.

### 16.5. Step B4 — Reproduce With Bounded PromQL

Run the expression at the exact evaluation timestamp with constrained matchers/ranges—never issue multi-day `step=1s` `query_range` calls against a stressed TSDB. Check input series counts, regexes, vector joins, subquery steps, and histogram buckets.

### 16.6. Step B5 — Check Saturation

```promql
rate(process_cpu_seconds_total[5m])
process_resident_memory_bytes
prometheus_tsdb_head_series
```

Pair with disk IO/PVC metrics, Go GC, compaction, concurrent Grafana queries, and recording outputs. Never raise `--query.max-concurrency` or `--rules.max-concurrent-evals` blindly to "evaluate faster".

### 16.7. Step B6 — Fix the Query Instead of Masking Errors

Options include:

- Narrow exact job/namespace labels.
- Reduce unbounded dimensions upstream.
- Remove unnecessary `label_replace`/regex.
- Coarsen overly dense subquery ranges/resolutions.
- Use recording rules/aggregations per explicit contracts.
- Set group interval realistically for actual query runtime.
- Scale/shard targets if saturation hits architectural limits.

Do not remove `for` so an alert fires before the rule misses ticks; that does not resolve skipped evaluations.

### 16.8. Step B7 — Compare Before and After

Record duration p95/peak, ratio, missed count, failure count, CPU/RSS, and recorded output labels. Tests must verify alert semantics did not change unintentionally.

### 16.9. Step B8 — Alert on Engine Health

Deploy a dedicated alert monitoring failures and missed ticks, ideally evaluated by an external observer or HA peer so it does not rely solely on the failing process.

### 16.10. Root Cause Categories

```text
QUERY_TIMEOUT
QUERY_TOO_MANY_SAMPLES
MANY_TO_MANY_MATCHING
RULE_GROUP_OUTPUT_LIMIT
RULE_EVALUATION_MISSED
QUERY_COST_CARDINALITY
QUERY_DEPENDENCY_DELAY
CPU_MEMORY_DISK_SATURATION
TSDB_APPEND_ERROR
```

## 17. Runbook C: Healthy Rule Not Transitioning to Firing

### 17.1. Trigger Condition

The rule is present in `/api/v1/rules`, `health=ok`, and `lastEvaluation` advances; yet no firing alert appears for an expected incident.

### 17.2. Step C1 — Read the Exact Running `expr`

Pull `rules[].query` from the API rather than Git if reload has not been verified. Run an instant query on the **exact Prometheus evaluator** at the matching `lastEvaluation`/`query_offset`.

### 17.3. Step C2 — Does the Expression Return Elements?

- **Empty:** check selectors, missing metrics, stale targets, range-window/scrape mismatches, recording dependencies, and unit/metric names.
- **Nonempty:** read `/api/v1/alerts` for pending/firing, `activeAt`, and label sets.
- **Query error:** return to Runbook B instead of treating it as condition false.

### 17.4. Step C3 — If Pending, Compute `for` From `activeAt`

For example, first matching tick 10:02, `for: 5m`, group interval 1m → earliest firing 10:07 if continuously matching. Still pending at 10:06 is **correct**.

### 17.5. Step C4 — Did Pending Reset?

Compare `activeAt` across ticks; if it resets:

- Did the metric drop or go stale mid-window?
- Did the value oscillate across the threshold?
- Are dynamic labels like `current_value` present?
- Did a rule reload or HA replica switch occur?
- Did an evaluation error or output limit clear state?

Fix the exact cause before altering `for`.

### 17.6. Step C5 — Data Quality

Inspect `up`, `scrape_samples_scraped`, `scrape_duration_seconds`, `/api/v1/targets`, and expected discovery inventory. A target **removed from discovery** causes `up` to disappear rather than become `0`.

### 17.7. Step C6 — Recording Dependencies and Offsets

If the alert consumes a recorded metric, confirm recording rule load/health, sample freshness, and group order/offset. If the source migrated from classic to native histograms, check metric naming/type and query warnings.

### 17.8. Step C7 — Label Identity and HA

Query labels/`activeAt` directly from each replica's API. Querying through an LB can alternate between replica A and replica B, creating the illusion of "pending resetting".

### 17.9. Step C8 — Ruling Out Alertmanager

If Prometheus is **not firing yet**, Alertmanager cannot be why the rule failed to transition states. Only move to the delivery branch once Prometheus reports firing yet receivers see nothing.

### 17.10. Root Cause Categories

```text
EXPR_EMPTY
EXPR_BOOL_SEMANTICS
METRIC_MISSING_OR_STALE
SELECTOR_LABEL_MISMATCH
INSUFFICIENT_RANGE_SAMPLES
RECORDING_DEPENDENCY_NOT_READY
PENDING_FOR_NOT_ELAPSED
PENDING_RESET_DUE_TO_FLAP
PENDING_RESET_DUE_TO_LABEL_CHURN
STATE_RESTORE_RELOAD_EFFECT
WRONG_HA_REPLICA
```

## 18. Self-Monitoring Dashboards and Alerts for the Rule Manager

### 18.1. Three Essential Dashboard Groups

| Group | Metric/API | Question |
|---|---|---|
| Load/reload | `prometheus_config_last_reload_successful`, runtimeinfo | Did the latest config pass? |
| Rule inventory | `/api/v1/rules` | Are rule/group/file present on the process? |
| Evaluation health | `prometheus_rule_evaluation_failures_total` | Are any evaluations failing? |
| Evaluation timing | `prometheus_rule_group_last_duration_seconds`, `...interval_seconds` | Is duration close to deadline? |
| Missed ticks | `prometheus_rule_group_iterations_missed_total` | Are scheduled evaluations being skipped? |
| Alert state | `ALERTS{alertstate="pending"}`, `ALERTS{alertstate="firing"}` | Which instances are pending/firing? |
| Source completeness | `up`, `scrape_samples_*`, recorded freshness | Does the expression have data? |
| Resources | CPU, RSS, TSDB Head, disk | Is the query engine under resource pressure? |

Dashboards must preserve appropriate `instance`/`cluster`/`replica` labels. Never aggregate away HA replicas and mask a single degraded instance.

### 18.2. Group Duration Ratio Panel

```promql
100 *
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

Unit: **% evaluation budget**. If both metrics carry differing label sets at runtime, vector-match intentionally; never drop `rule_group` and collapse everything together.

### 18.3. Alerting on Missed Evaluations

```yaml
groups:
  - name: prometheus-rule-health
    interval: 30s
    rules:
      - alert: PrometheusRuleGroupMissedEvaluations
        expr: |
          increase(
            prometheus_rule_group_iterations_missed_total{
              job="prometheus-self"
            }[15m]
          ) > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: 'Prometheus rule group missed evaluations'
```

The 15m window surfaces recent missed counter increments while `for: 5m` suppresses noise; tune both to each group's interval and SLO.

### 18.4. Alerting on Rule Evaluation Failures

Another rule under `rules:` in the group from section 18.3:

```yaml
      - alert: PrometheusRuleEvaluationsFailed
        expr: |
          increase(
            prometheus_rule_evaluation_failures_total{
              job="prometheus-self"
            }[15m]
          ) > 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: 'Prometheus recorded rule evaluation failures'
```

This is a **fragment**, not a standalone YAML file; merge it into a group and validate with `promtool check rules` before applying.

### 18.5. Alerting on Duration Near Deadline

```promql
(
  prometheus_rule_group_last_duration_seconds
  /
  prometheus_rule_group_interval_seconds
) > 0.8
```

`0.8` is an illustrative threshold, not a universal capacity ceiling. Pair with `for`, a calibrated baseline, the missed counter, and trend analysis.

### 18.6. Alerting on Failed Config Reloads

```promql
prometheus_config_last_reload_successful{job="prometheus-self"} == 0
```

Filter comparison emits an element whenever the Gauge equals 0, without needing `bool`. If the self-metric vanishes because the process crashed, a separate external observer must catch it.

### 18.7. Ratio Recording Rule

```yaml
groups:
  - name: rule-perf
    interval: 30s
    rules:
      - record: prometheus:rule_group_duration_interval:ratio
        expr: |
          prometheus_rule_group_last_duration_seconds
          /
          prometheus_rule_group_interval_seconds
```

This recording rule stores one series per group/instance, adding minimal ingest/cardinality. Do not create a recording rule keyed by raw dynamic alert labels.

### 18.8. `absent` Does Not Know Expected Group Inventory

```promql
absent(prometheus_rule_group_last_duration_seconds)
```

detects missing metrics **within selector scope**; it does not know "group X went missing out of 500 groups". Maintain an independent expected inventory (Git/Operator/API snapshot) or monitor critical groups by explicit selector.

### 18.9. Self-Monitoring Has Limits

If the Prometheus rule engine goes down, it may stop evaluating alerts about itself. An external Prometheus, blackbox prober, or HA peer must watch `/-/ready`, scrape freshness, disk space, and the Rules API to avoid a single point of failure.

### 18.10. Dashboards Can Slow Down Rules Themselves

Never refresh 50 heavy regex panels every second across the entire TSDB while the rule engine is overloaded. Troubleshooting dashboards should lean on lightweight self-metrics, scoped selectors, reasonable ranges/steps, and avoid continuous heavy cardinality API scans.

### 18.11. Dashboard Acceptance Criteria

Operators must be able to answer:

- Which process just reloaded, and what config revision/last status applies?
- Are the rule, group, and file loaded?
- What are `health`, `lastError`, and `lastEvaluation`?
- What are current duration/interval and missed counts?
- Does the condition vector match at effective query time?
- Which alert instances are pending/firing, with what `activeAt`?
- Did Alertmanager receive the alert and deliver notifications?

## 19. Unit Tests: Proving Expressions, Firing, and `promtool` Boundaries

### 19.1. A Four-Layer Verification Suite

```text
CONFIG PARSE      → promtool check config
RULE PARSE        → promtool check rules
PROMQL/FIRING     → promtool test rules
RUNTIME & NOTIFY  → /api/v1/rules, /api/v1/alerts, Alertmanager lab
```

A passing `promtool` run does not prove mounted files, reloads, absence of group timeouts, runtime pending state, or sent emails.

### 19.2. Example Files in a Standalone Lab

```text
lab/
├── prometheus.yml
├── api.rules.yml
└── api.rule-tests.yml
```

These filenames are study examples only. Do not create them inside the documentation repository being authored.

### 19.3. `api.rules.yml`

```yaml
groups:
  - name: api-health
    interval: 1m
    rules:
      - alert: APIIsDown
        expr: up{job="api"} == 0
        for: 3m
        labels:
          team: platform
          severity: page
        annotations:
          summary: 'API {{ $labels.instance }} is down'
```

### 19.4. `api.rule-tests.yml` With Two Failure Waves

```yaml
rule_files:
  - api.rules.yml

evaluation_interval: 1m

tests:
  - name: down-pending-firing-recover-and-repeat
    interval: 1m
    input_series:
      - series: 'up{job="api",instance="api-a:8080"}'
        # t=0..11m, each token is one minute
        values: '1 1 0 0 0 0 1 1 0 0 0 0'

    alert_rule_test:
      # t=0: healthy
      - eval_time: 0m
        alertname: APIIsDown
        exp_alerts: []

      # t=2: pending, not firing
      - eval_time: 2m
        alertname: APIIsDown
        exp_alerts: []

      # t=4: still pending
      - eval_time: 4m
        alertname: APIIsDown
        exp_alerts: []

      # t=5: firing (first matching at t2 + 3m)
      - eval_time: 5m
        alertname: APIIsDown
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              team: platform
              severity: page
            exp_annotations:
              summary: 'API api-a:8080 is down'

      # t=6: recovered, no grace
      - eval_time: 6m
        alertname: APIIsDown
        exp_alerts: []

      # t=8: new pending period
      - eval_time: 8m
        alertname: APIIsDown
        exp_alerts: []

      # t=11: second firing
      - eval_time: 11m
        alertname: APIIsDown
        exp_alerts:
          - exp_labels:
              job: api
              instance: api-a:8080
              team: platform
              severity: page
            exp_annotations:
              summary: 'API api-a:8080 is down'

    promql_expr_test:
      - expr: 'up{job="api"} == 0'
        eval_time: 2m
        exp_samples:
          - labels: 'up{job="api",instance="api-a:8080"}'
            value: 0

      - expr: 'up{job="api"} == 0'
        eval_time: 6m
        exp_samples: []
```

### 19.5. Offline Validation

```bash
promtool check rules api.rules.yml
promtool test rules api.rule-tests.yml
```

Ensure `promtool` matches or is compatible with your Prometheus server release. A nonzero exit code indicates a failed unit test/config check and must not be ignored in CI.

### 19.6. `exp_alerts: []` Does Not Prove Pending

At `t2`, expected firing alerts are empty even though the alert is **pending**. At `t6`, it is likewise empty while the alert is **inactive**. Because `alert_rule_test` asserts only **firing alerts**, it cannot prove pending state alone. Use `/api/v1/alerts` or `ALERTS{alertstate="pending"}` at runtime to verify pending.

### 19.7. Recovery-Before-Firing Fixture

Another case:

```text
t0=1
t1=0 → pending
t2=0 → pending
t3=1 → inactive
t4=0 → new pending
t5=0 → pending
t6=0 → pending
t7=0 → firing
```

Test `t3`/`t6` no firing and `t7` firing. This catches regressions where code accidentally carries pending duration across two separate failure intervals.

### 19.8. Missing/Stale Syntax in `promtool`

Per official unit testing docs:

```text
_     = missing sample
stale = staleness marker
1+0x3 = 1 1 1 1
```

`_` does not always turn an instant vector empty right away because of lookback; `stale` prevents the selector from continuing to read stale samples. Use `promql_expr_test` at individual `eval_time` milestones to verify actual conditions.

### 19.9. Testing Dynamic Alert Labels

Run a staging test with `current_depth: '{{ $value }}'` in rule labels and a Gauge input changing every minute. Pending will keep resetting; afterward move the dynamic value to annotations and verify the firing timeline recovers. Never run this experiment on a paging production alert.

### 19.10. Slow Rules Cannot Be Tested Solely With `promtool`

`promtool test rules` executes on tiny inputs and can pass even when the production expression times out scanning 10 million samples. Performance acceptance requires staging load/capacity tests, group duration/missed counters, and CPU/RAM/IO metrics.

### 19.11. Testing `group.limit` Safely

In an isolated lab, set a tiny output limit and supply inputs generating slightly over a dozen alerts to observe the error—never generate millions of series. Verify exact error and active-state behavior against the runtime API of your running version.

### 19.12. CI Acceptance Matrix

```text
RULE_SYNTAX             PASS
PROMQL_EXPECTED_OUTPUT  PASS
FIRING_TIMELINE_TEST    PASS
RULE_LOADED_RUNTIME     NOT_RUN
RULE_EVALUATION_HEALTH  NOT_RUN
PENDING_STATE_RUNTIME   NOT_RUN
ALERTMANAGER_RECEIPT    NOT_RUN
NOTIFICATION_DELIVERY   NOT_RUN
OVERALL                 UNIT_TESTS_ONLY
```

Never report "end-to-end PASS" when only YAML syntax and synthetic PromQL have been checked.

## 20. Safe Lab: Reproducing All Three Incident Branches

> **Use only authorized lab/staging environments.** Do not halt production workloads, expose `--web.enable-lifecycle` publicly, craft queries designed to trigger OOM, delete TSDB/WAL, or send notifications to real on-call responders. Without a live Prometheus lab, run a **dry-run** using assumed inputs/outputs and mark results `SIMULATED` or `NOT_RUN` instead of reporting a runtime PASS.

### 20.1. Minimal Lab Architecture

```mermaid
flowchart LR
  E["Mock API exporter"] --> P["Prometheus server lab"]
  P --> Q["API /rules /alerts /query"]
  P --> M["Self /metrics: rule duration/failures/missed"]
  P --> AM["Alertmanager lab (optional)"]
  AM --> W["Internal webhook sink"]
  Q --> R["Lab report"]
  M --> R
  W --> R
```

The Prometheus lab exposes readable APIs/metrics; use `mock-exporter.lab:9200` as a non-production HTTP target.

### 20.2. Preparation

- Prometheus server mode; record `prometheus --version`.
- Compatible `promtool`; record `promtool --version`.
- Mock lab exporter serving `/metrics`, with a **lab-only stop/restore toggle**.
- Prometheus self-scrape job exposing `prometheus_rule_*` and reload metrics.
- One group defining alert `APIIsDown`.
- Alertmanager lab + webhook sink if testing notifications.
- Access to logs and labels of the **exact** instance.

### 20.3. Prometheus Lab Config

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]
  - job_name: api
    static_configs:
      - targets: ["mock-exporter.lab:9200"]
```

Inside a container, `127.0.0.1` hits the target Prometheus process only when network namespaces align. Otherwise use the specific lab host/service name instead of assuming identical topology.

### 20.4. Lab Rule

```yaml
groups:
  - name: api-health
    interval: 1m
    rules:
      - alert: APIIsDown
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: warning
          team: lab
        annotations:
          summary: 'Mock API {{ $labels.instance }} is down'
```

Save under a path matched by `rule_files`, e.g., `/etc/prometheus/rules/api.yml` in the lab. Do not read or write outside this lesson's workspace—this section is a student practice guide.

### 20.5. Step 1 — Syntax Check

```bash
promtool check config /etc/prometheus/prometheus.yml
promtool check rules /etc/prometheus/rules/api.yml
```

Expect exit 0 for both. Otherwise fix YAML/schema in the lab before testing runtime behavior.

### 20.6. Step 2 — Verify Healthy Source

```bash
curl -G 'http://prometheus-lab:9090/api/v1/query' \
  --data-urlencode 'query=up{job="api"}'
```

Expect `up{job="api",instance="mock-exporter.lab:9200"}=1`. If `up` is empty, you already have a discovery/mount issue—do not proceed assuming stopping the exporter will yield `up=0`.

### 20.7. Step 3 — Reproduce "Rule Not Loaded"

In a **separate lab config copy**, intentionally point the `rule_files` glob at an **unmatched** path (for example changing `*.yml` to `*.yaml` while the file is `api.yml`). Reload safely via the lab mechanism.

Expected:

- `/api/v1/status/config` reflects the new pattern (once config reload succeeds).
- `/api/v1/rules` **no longer lists `APIIsDown`** when the glob does not match.
- Standalone `promtool check rules /etc/.../api.yml` can still PASS.

Key takeaway: passing syntax checks does not prove loading. Restore the glob, reload again, and confirm the rule returns before continuing.

### 20.8. Step 4 — Test Broken YAML on a Copy

In a lab-only file, introduce an indentation error or broken PromQL syntax and run `promtool check rules` to observe nonzero exit. **No** need to push a broken file to production to demonstrate failure. If the lab permits testing failed reloads, capture `prometheus_config_last_reload_successful=0` and last error logs, then roll back the file.

### 20.9. Step 5 — Capture Loaded Rules API

```bash
curl -fsS \
  'http://prometheus-lab:9090/api/v1/rules?type=alert'
```

Record `group/file/rule/query/health/lastEvaluation/evaluationTime`. This serves as **proof the rule is loaded**.

### 20.10. Step 6 — Baseline Duration/Interval

```promql
prometheus_rule_group_last_duration_seconds

prometheus_rule_group_interval_seconds

prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

Wait at least a few evaluations to collect data; do not treat an empty metric as `duration=0`. Record instance/group labels.

### 20.11. Step 7 — Check Missed/Failure Baselines

```promql
increase(prometheus_rule_group_iterations_missed_total[15m])

increase(prometheus_rule_evaluation_failures_total[15m])
```

In a healthy lab you normally expect zero failures/misses; however, right after process startup when sample history is short, `increase` may return empty. Record `NO_DATA` instead of a false PASS.

### 20.12. Step 8 — Observe Query Performance Safely Without Overloading

Inspect only a simple recorded query with bounded labels/data in the lab, e.g.:

```promql
sum by(job) (rate(prometheus_http_requests_total[5m]))
```

Compare duration before and after adding one rule to the lab group, **without expecting** a single lightweight rule to force missed ticks. To study the slow branch without risky stress testing, use a **modeled table**:

```text
Group interval 30s
Run durations  0.5s, 1s, 29s, 43s
Missed count   0, 0, 0, +1 (hypothetical model)
```

Walk through the ratio and miss event; tag this table `SIMULATED` and never report having triggered real missed evaluations on live Prometheus.

### 20.13. Step 9 — Inject Source Failure Without Deleting Target Discovery

Stop the HTTP mock exporter **while keeping the target in scrape config**. First query:

```promql
up{job="api"} == 0
```

It should return a matching element; if the target disappears altogether, adjust the injection method or document a separate `NO_DATA` branch.

### 20.14. Step 10 — Capture `activeAt` While Pending

```bash
curl -fsS 'http://prometheus-lab:9090/api/v1/alerts'
```

Record `state=pending`, `activeAt`, and label set. `activeAt` is the anchor for `for: 3m`, not the moment the tester clicked stop on the exporter.

### 20.15. Step 11 — Verify Firing

```promql
ALERTS{alertname="APIIsDown",alertstate="pending"}

ALERTS{alertname="APIIsDown",alertstate="firing"}
```

While pending, expect the pending series at value 1 and firing empty; once the condition holds continuously across `for` evaluations, expect firing series at value 1 and API state `firing`.

### 20.16. Step 12 — Recover Before Threshold in a Second Run

Restore the mock exporter after ~1–2 minutes in pending, **before** `t_first_match + 3m`. Expected: the rule returns to inactive without firing. If it still fires, inspect the actual first match, group interval, labels, and effective rule `for` instead of blaming Prometheus.

### 20.17. Step 13 — Recover After Firing

Restore the exporter after firing; check `up=1` and `up==0` empty. Without `keep_firing_for`, the rule returns to inactive on the next non-matching evaluation. Alertmanager resolved/delivery timing runs on its own schedule; do not expect an email at that exact second.

### 20.18. Step 14 — Test Discovery Disappearance Separately

In an isolated run, remove the mock target from scrape config/discovery and observe `up{job="api"}` going stale/absent. `up==0` may not fire. Test `absent_over_time` with an appropriate window and capture expected-target-count requirements in your test plan.

### 20.19. Step 15 — Inspect Alertmanager If Present

```text
Prometheus /api/v1/alerts: firing
Alertmanager /api/v2/alerts: received
Webhook sink: received firing or intentionally suppressed
Prometheus after recovery: inactive
Alertmanager after recovery: resolved
Webhook sink: resolved if send_resolved/policy allows
```

If no Alertmanager lab is running, mark `NOT_RUN`; a rules lab can end at the Prometheus API without pretending notifications were tested.

### 20.20. Step 16 — Roll Back and Document Report

Restore the rule glob config and mock exporter health so the lab stops firing. Never wipe an active TSDB just to "clean up a lab" unless explicitly part of test teardown procedures.

| Check | Expected | Actual | Result |
|---|---|---|---|
| Rule matches glob | Present in `/api/v1/rules` | (Fill in) | |
| Invalid glob | Rule missing from API | | |
| Invalid YAML | `promtool` nonzero | | |
| Reload status | PASS with valid file | | |
| Rule health | `ok` on valid query | | |
| Group duration ratio | Under lab budget | | |
| Missed evaluations | Zero during light test | | |
| `up=0` | Expression returns element | | |
| Pending `activeAt` | First matching eval | | |
| Firing | `activeAt + 3m` by ticks | | |
| Recovery | Inactive after nonmatch tick | | |
| Missing discovery | Query `up==0` can be empty | | |
| Alertmanager received | If lab connected | | |
| Notification | Matches sink policy | | |

### 20.21. Lab Pass Criteria

Learners can explain why:

- Rule-file syntax PASS differs from rule load PASS.
- Reload success differs from rule-specific API inventory.
- High duration/interval ratio and missed Counter measure different things.
- `health=err` is not equivalent to condition false.
- Nonempty query result drives pending; `for` counts from `activeAt`.
- Missing/stale differs from `up=0`.
- Rule firing differs from notification delivered.
- All failure injections stay inside the lab with zero production impact.

## 21. Twenty Scenario Exercises With Solutions

**Assumptions:** Questions on the Prometheus rule manager assume **server mode**. When prompts give `t0, t1, ...`, each step represents a **1-minute evaluation tick** with source data already ingested, unless noted otherwise. Figures are hypothetical for triage practice, not production measurements.

### 21.1. Exercise 1 — `promtool` Passes Yet Rule Is Invisible

`promtool check rules /etc/prometheus/alerts/api.yaml` passes. Prometheus `rule_files: ['/etc/prometheus/alerts/*.yml']`. `/api/v1/rules` lacks the rule. First root cause?

**Solution:** glob `*.yml` **does not match** `api.yaml`. Align the pattern or file extension in the source of truth, validate, reload safely, and verify the Rules API. Do not tweak `expr` or `for` before the rule loads.

### 21.2. Exercise 2 — YAML in Git Differs From YAML in Container

Git holds rule `APIIsDown` and the ConfigMap updated, yet `/api/v1/status/config` on server A still points to `/etc/prometheus/rules/old/*.yml`. An engineer claims "Prometheus cached the wrong query". Conclusion?

**Solution:** there is no evidence process A loaded the rule. Check mounted files/Operator selectors, effective `rule_files` paths, and config reload/revision. The query engine is not responsible for auto-loading files outside configured patterns.

### 21.3. Exercise 3 — Reload Status = 0

After `POST /-/reload` in a lab, `prometheus_config_last_reload_successful=0`. Prometheus still reports `up=1`. Can the new rule be assumed loaded?

**Solution:** **no**. `up=1` proves HTTP self-scraping succeeded, not config reload. Inspect logs, `promtool`, effective config, and rules API, fix root cause, and reload again.

### 21.4. Exercise 4 — Two HA Replicas Have Different Rule Inventories

Prometheus A has `APIIsDown`; B does not. A dashboard behind a Service sometimes sees the rule and sometimes loses it. Is this a flapping rule-state bug?

**Solution:** first suspect **HA config/reload drift or load balancing**. Query A and B directly and compare `/api/v1/rules`, reload timestamps, rule mounts, and revisions. Do not tune alert thresholds while inventories differ.

### 21.5. Exercise 5 — API `health=ok`, Alert Not Firing

`/api/v1/rules` reports `APIIsDown health=ok` and `alerts:[]`. Running `up{job="api"}==0` on the same server returns empty. Is the rule engine broken?

**Solution:** **not necessarily**. Evaluation can succeed while the condition is false or source metrics are missing. Query `up{job="api"}` and `/api/v1/targets` to distinguish `up=1` from absent `up`. `health=ok` does not prove condition true.

### 21.6. Exercise 6 — Duration/Interval Ratio

A group has last duration 27s and interval 30s. What are the ratio and risk?

**Solution:** `27/30 = 0.9`, consuming 90% of its budget. Does not prove a missed tick by itself, yet sits very close to deadline; check `prometheus_rule_group_iterations_missed_total`, duration trends, and query/resource cost.

### 21.7. Exercise 7 — Group Evaluates 45s Every 30s

Prometheus rule group interval is 30s, and one evaluation takes 45s. According to docs, what can happen to scheduled ticks?

**Solution:** if the group has not finished when the next tick arrives, Prometheus **skips the evaluation** rather than overlapping unbounded runs; missed Counter rises. Recording outputs can show gaps. Optimize query/capacity or adjust interval appropriately instead of disabling `for`.

### 21.8. Exercise 8 — Missed Counter = 100

`prometheus_rule_group_iterations_missed_total=100`, yet it has not increased in the last hour. An engineer sets an alert on raw `metric > 0`. Appropriate?

**Solution:** unsuitable for new incidents because a Counter accumulates since process start; use `increase(...[15m]) > 0` or `rate` over a fitting window. Raw `> 0` fires forever even after misses stop.

### 21.9. Exercise 9 — `group.limit=100`, 3,000 Alerts Returned

A rule expression returns 3,000 instances while the group specifies `limit: 100`. An engineer thinks Prometheus randomly picks 100 alerts to emit. True?

**Solution:** **false**. Per docs, exceeding the limit **discards the rule's result**, can clear active/pending alert states for alerting rules, and logs the evaluation as an error. Fix high-cardinality queries/labels or manage limits explicitly, and read `lastError`.

### 21.10. Exercise 10 — Many Query Errors Yet Alert Never Fires

`prometheus_rule_evaluation_failures_total` climbs and `lastError` shows many-to-many matching. Should the alert expression be treated as false?

**Solution:** **no**. That is an **evaluation failure**, not a valid empty vector. Fix join uniqueness and matching labels, test PromQL in a lab, and deploy a rule-engine-health alert so loss of monitoring isn't overlooked.

### 21.11. Exercise 11 — First Match and `for`

Rule `for: 4m`, interval 1m. First matching evaluation happens at 10:03; condition remains true continuously afterward. Earliest firing time?

**Solution:** **10:07** (`10:03 + 4m`). Tick 10:03 only initiates pending; 10:06 cannot fire merely because "4 bad samples" occurred.

### 21.12. Exercise 12 — Pending Reset

`for: 3m`, matching t1–t2, false at t3, matching again t4–t7. Expected first firing?

**Solution:** **t7**, because pending reset at t3. `keep_firing_for` (if configured) does not apply to an alert that **never fired**.

### 21.13. Exercise 13 — Dynamic `$value` Label

Rule `queue_depth > 100` stays true for 20 minutes, yet label `current_depth: '{{ $value }}'` changes every minute. Why doesn't it fire despite `for: 5m`?

**Solution:** final alert identity mutates with value, spawning a fresh instance and resetting pending. Move `$value` to annotations, keep labels stable, and re-verify `activeAt` across ticks.

### 21.14. Exercise 14 — Misused `bool`

`up{instance="api-a"}=1`. Can alert expression `up{instance="api-a"} == bool 0` become active?

**Solution:** **yes**. A `bool` comparison emits an element with sample value 0 for a healthy target; Prometheus treats any returned vector element as active regardless of sample value. Use filter comparison `up == 0`, not `bool`.

### 21.15. Exercise 15 — Target Dropped From Discovery

A Kubernetes Service changes, causing `up{job="api",instance="old"}` to become stale/absent. `up{job="api"} == 0` does not fire. Can the service be assumed healthy?

**Solution:** **no**. Dropping a target from discovery makes `up` **disappear**, not turn to 0. Separate expected-target inventory/no-data alerting from failed-scrape checks.

### 21.16. Exercise 16 — `rate[1m]` With 60s Scrape Interval

Alert `rate(http_requests_total[1m]) > 100` stays healthy yet always returns empty. Why?

**Solution:** many windows fail to contain at least two samples for `rate`, especially with jitter or missed scrapes. Expand the range window appropriately relative to scrape interval, verify input series with `promql_expr_test` at ticks, and never "fix" this by lowering `for`.

### 21.17. Exercise 17 — Missing Recording Dependency

`http_requests_total` has data, yet `job:api_errors:rate5m` never appears. Dependent alert `job:api_errors:rate5m > 20` does not fire. What to inspect first?

**Solution:** check whether the recording rule is **loaded, `health=ok`, `lastEvaluation` advancing, within output limit, using right source labels, and appending without errors**. Only once the recorded series exists should you debug thresholds/`for` on the dependent alert.

### 21.18. Exercise 18 — Query Offset

At wall-clock 10:05 the source error rate spikes sharply. Alert group sets `query_offset: 2m`. Why does Grafana "now" show a breach while the rule stays inactive?

**Solution:** the rule may evaluate data as of **10:03** prior to the breach; first matching eval shifts later. Query at the exact effective evaluation timestamp/offset and balance detection latency against ingestion lag rather than blindly removing the offset.

### 21.19. Exercise 19 — Prometheus Firing, No Email

`ALERTS{alertname="APIIsDown",alertstate="firing"} = 1`; Alertmanager API has the alert while a `team=platform` silence is active. Is the rule broken?

**Solution:** **no**. The rule fired, and Alertmanager is intentionally suppressing notifications via the silence. Layered classification: `RULE_STATE=PASS`, `ALERTMANAGER_RECEIPT=PASS`, `NOTIFICATION=EXPECTED_SUPPRESSED`. Do not alter `expr`/`for` to bypass a silence.

### 21.20. Exercise 20 — Restart While Pending

Rule `for: 30m`; Prometheus restarts after 15m pending. One engineer insists `for` definitely resets; another insists it definitely resumes at minute 15. Who is right?

**Solution:** neither can make an absolute universal claim. Prometheus supports `ALERTS_FOR_STATE` and flags `--rules.alert.for-outage-tolerance` / `--rules.alert.for-grace-period`; actual behavior depends on version, outage duration, persisted state, and rule labels. Test your exact setup, record `activeAt` before/after restart, and inspect rule evaluation health.

### 21.21. Capstone Scenario — Three Chained Failures

A team deploys alerting for a checkout API:

```text
Environment: staging
Prometheus: server mode, HA replicas A/B
Group: checkout-alerts, interval=30s
Alert: CheckoutErrorRateHigh
Expr: checkout:errors:rate5m / checkout:requests:rate5m > 0.05
for: 5m
Alertmanager: group_wait=30s, silence team=checkout active

T0: Rule is in Git; /rules API lacks it on A, shows it on B.
T1: A reloads after mounting the file; rule appears.
T2: API health=err; lastError=too many samples.
T3: Expression optimized; health=ok, input recorded
    metric sometimes empty, alert stays inactive.
T4: Recorded dependency stabilizes; alert pending from 10:02.
T5: At 10:06 alert still pending; 10:07 firing.
T6: Alertmanager receives alert, yet Slack sees no message.
```

**Questions:**

1. Why is T0 a load/HA-drift issue rather than a `for` issue?
2. At T2, why should an empty expression not be assumed condition false?
3. When `health=ok` at T3 yet the recorded metric is missing, where do you look?
4. Why is remaining pending at 10:06 still valid?
5. When Slack gets no message at T6, which layer applies best?
6. Propose remediation and regression checks at each layer.

**Sample Solution:**

1. A and B have different rule inventories. Inspect rule file mounts/globs/reloads on **A** instead of debugging state for an unloaded rule.
2. `lastError=too many samples` is a **query evaluation failure**: reduce range/cardinality/cost or allocate an appropriate budget instead of treating it as a valid false comparison.
3. Inspect raw source metrics, recording rule load/health/`lastEvaluation`/output labels, group dependencies/order/offsets, scrape freshness, and possible staleness.
4. `for: 5m` counts from `activeAt=10:02`, so 10:06 is only 4m elapsed; **10:07** is earliest firing assuming continuous match.
5. Alertmanager has the alert while silence `team=checkout` is active: notification may be **intentionally policy-suppressed**, not a Prometheus rule failure.
6. Verification sequence: (i) A/B both load matching rule revisions, `/api/v1/rules` and reload metrics pass; (ii) failure/missed counters stay stable and duration/interval stay in budget; (iii) recorded inputs are sufficient/stable and `expr` matches; (iv) pending/`activeAt`/firing API checks pass; (v) Alertmanager routing/silence/sink behaves as expected. Build lab regression fixtures for matching/empty, threshold/`for`, HA labels, and notification policy.

**Pass condition:** classify **each layer separately** and never tweak `for` to compensate for load drift, timeouts, missing recordings, or Alertmanager silences.

## 22. Operational Checklists, Lookup Table, and References

### 22.1. Pre-Deployment Checks

- [ ] Rule source of truth is clear (Git/ConfigMap/Operator) and deployment revision is recorded.
- [ ] `rule_files` paths/globs in effective config match **mounted files**, extensions, and namespaces.
- [ ] Rule file defines `groups`, unique group names per file, valid rules/`expr` schema.
- [ ] Compatible-release `promtool check config` and `promtool check rules` pass.
- [ ] `promtool test rules` covers healthy, bad input, before-firing, firing, and recovery cases.
- [ ] Recording dependencies are documented as tested data contracts.
- [ ] Labels/annotations follow conventions, without `$value` as a dynamic label.
- [ ] Group `limit` will not drop valid outputs; if set to 0, cardinality is reviewed.
- [ ] `evaluation_interval`, group interval, and `query_offset` fit scrape/ingest latency.
- [ ] Changes to `for`/`keep_firing_for` are reviewed against detection/recovery SLOs.
- [ ] Rollback plan exists for rule files, reloads, and alert routing.
- [ ] No public lifecycle/admin APIs enabled, nor CI posting synthetic production alerts.

### 22.2. Runtime Rule Load Checks

- [ ] Correct **Prometheus server mode**, instance, shard, and HA replica identified.
- [ ] `/api/v1/status/config` reflects expected `rule_files` patterns post-rollout.
- [ ] Files are visible to the process and readable, with no ConfigMap/glob mismatch.
- [ ] Reload success metric on the **exact process** is 1 with post-rollout timestamp.
- [ ] `/api/v1/status/runtimeinfo` and logs report no reload failures.
- [ ] `/api/v1/rules` lists exact filename, group, rule name, and query.
- [ ] Across HA, all replicas loaded the same revision with no LB-masked drift.
- [ ] Neither `up=1` nor `/-/healthy=200` is used as proof rules loaded or are healthy.
- [ ] When fixing broken config, verify which older revision remains active and review rollback.

### 22.3. Evaluation Health and Performance Checks

- [ ] Rule `health` and `lastError` inspected.
- [ ] `lastEvaluation` advances in step with group interval.
- [ ] `evaluationTime` and `prometheus_rule_group_last_duration_seconds` normalized to seconds.
- [ ] `last_duration / interval` ratio compared against baseline/budget across multiple points.
- [ ] `increase(prometheus_rule_group_iterations_missed_total[15m])` checked.
- [ ] `increase(prometheus_rule_evaluation_failures_total[15m])` checked.
- [ ] Rule-group output limit is not discarding results or clearing alert state.
- [ ] Errors from many-to-many, timeout, max samples, or type mismatches are not mislabeled "condition false".
- [ ] Query cost reviewed across cardinality, range, subquery resolution, regex, joins, and histograms.
- [ ] CPU/RSS/TSDB Head/IO and concurrent query/rule workloads captured.
- [ ] Query concurrency and group limits are not raised blindly without resource headroom.
- [ ] After rule optimization, labels, recorded outputs, and alert state verified unchanged in semantics.
- [ ] When a group misses evaluations, impact on recording gaps and `for` timeline assessed.

### 22.4. Alert Not-Firing Checks

- [ ] Rule is confirmed loaded, `health=ok`, and `lastEvaluation` recent.
- [ ] Expression read from Rules API rather than assuming Git matches runtime.
- [ ] Expression queried against the **exact Prometheus process** at exact evaluation timestamp/query offset.
- [ ] Result **empty**, sample value `0`, and query error clearly separated.
- [ ] No raw `bool` comparison generating false active alerts.
- [ ] Label selectors match source data; metric renames and relabeling checked.
- [ ] For `rate`/`increase`, range window holds enough samples for scrape interval/jitter.
- [ ] `up=0` (scrape failed) separated from absent `up` (target disappeared).
- [ ] Expected target inventory/no-data monitoring covers targets dropping out of discovery.
- [ ] Dependent recording series exists, has fresh samples, and evaluates healthily.
- [ ] Classic vs native histogram naming/types match the PromQL query.
- [ ] `/api/v1/alerts` confirms accurate pending/firing state, `activeAt`, and label sets.
- [ ] `for` counted from first matching evaluation rather than arbitrary app/scrape timestamps.
- [ ] Pending resets checked for condition flapping or dynamic labels.
- [ ] `keep_firing_for` scoped strictly to already-firing alerts.
- [ ] State restore/restart behavior verified by version/flags if incidents involve outages.
- [ ] Pending not assumed solely from `promtool exp_alerts: []`.

### 22.5. Notification Checks

- [ ] Prometheus **firing** state verified before debugging delivery.
- [ ] `/api/v1/alertmanagers` shows active expected Alertmanager endpoints.
- [ ] Alertmanager APIv2 received the alert with expected **final labels**.
- [ ] Grouping, `group_wait`, `group_interval`, and `repeat_interval` tracked separately from `for`.
- [ ] Route matchers and receivers match team/severity.
- [ ] Silences, inhibition, and mute/active time intervals checked.
- [ ] HA dedup and external labels verified.
- [ ] `send_resolved` and receiver notification policies understood.
- [ ] Delivery sink/webhook logs prove notifications arrived or were skipped per policy.
- [ ] Intentionally silenced alerts are not misreported as rule evaluation failures.
- [ ] Never test synthetic failures against production SMS/Slack/PagerDuty without change authorization.

### 22.6. One-Page Lookup Table

| What you observe | Inspect right away | Next step |
|---|---|---|
| Rule absent from UI | `/api/v1/rules` on exact instance | Path/glob/mount/reload |
| Valid rule file, missing from API | `/api/v1/status/config` | Effective `rule_files` & deploy |
| Latest reload failed | `prometheus_config_last_reload_successful`, logs | Fix syntax/permissions, roll back |
| Rule `health=unknown` | `lastEvaluation` & startup/reload state | Wait for valid eval or debug manager |
| Rule `health=err` | `lastError` & failure Counter | Query limit/timeout/matching/append |
| Duration near interval | Group ratio, missed ticks | Optimize query, check capacity |
| Missed iterations ↑ | `increase(...missed_total[15m])` | Group queries running too slowly |
| No recording output | Source input + recording rule API | Dependency/query/limit/append |
| Alert always inactive | Query `expr` at exact timestamp | Labels/no-data/threshold |
| Alert stuck pending | `activeAt` across ticks | `for`/flapping/label churn |
| `up==0` never fires | Does `up` series exist? | Target discovery vs failed scrape |
| Alert fires then vanishes | Nonmatch condition, grace, rule error/limit | Separate real recovery vs engine fault |
| Firing yet no email | `/api/v1/alertmanagers`, Alertmanager API | Route/silence/inhibition/delivery |
| Restart during pending | `ALERTS_FOR_STATE` & for-restore flags | Test exact version/outage |
| Grafana breaches, local rule doesn't | Datasource/offset/eval timestamp | Query the rule evaluator directly |

### 22.7. Six Rules Not to Confuse

**1. A file on disk is not yet a loaded rule.** Use `rule_files`, reload status, and API inventory to prove loading; `promtool` validates only the supplied files.

**2. Healthy evaluation is not yet a true condition.** A `health=ok` rule returning empty is normal; a `health=err` query error is not a false condition.

**3. Duration, missed ticks, and failures are three separate signals.** Ratio near 1 indicates pressure; missed Counter confirms skipped ticks; failure Counter signals execution errors.

**4. `for` tracks `activeAt` per alert identity.** Missing/stale metrics, condition flapping, label churn, and restarts/reloads can alter pending progress.

**5. Recording inputs and query offsets form a separate layer.** An alert can miss matches because a recorded metric is ungenerated or delayed even when raw sources are healthy.

**6. Prometheus firing does not equal notification delivered.** Alertmanager groups, silences, inhibits, routes, and retries; pinpoint the layer before altering rules.

### 22.8. Official Prometheus Documentation

- [Prometheus — Defining recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): `rule_files`, syntax, group interval/limit/query_offset, execution order, rule evaluation delay, and missed iterations.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, label/annotation templates, `ALERTS` pending/firing, and Alertmanager interaction.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules` fixtures, `alert_rule_test` (firing), `promql_expr_test`, `_`/`stale`, and timing.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `rule_files`, `evaluation_interval`, `rule_query_offset`, `scrape_configs`, and Alertmanager discovery.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/healthy`, `/-/ready`, `/-/reload`, and flag-protected lifecycle APIs.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/rules`, `/api/v1/alerts`, `/api/v1/status/config`, `/api/v1/status/runtimeinfo`, `/api/v1/alertmanagers`, and queries.
- [Prometheus — PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant selectors, range selectors, staleness, lookback, offset.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): filter comparisons vs `bool`, vector matching, and grouping.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `absent`, `absent_over_time`, `timestamp`.
- [Prometheus — Prometheus command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--rules.alert.for-outage-tolerance`, `--rules.alert.for-grace-period`, query limits, and query/rule concurrency flags.
- [Prometheus — promtool CLI reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`, `check rules`, and `test rules`.
- [Prometheus — TSDB / Storage](https://prometheus.io/docs/prometheus/latest/storage/): storage behavior, recording-rule history, and disk/TSDB pressure.

### 22.9. Alertmanager and Source References

- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/): routing tree, `group_wait`, `group_interval`, `repeat_interval`, receivers, silences/inhibition, and `send_resolved`.
- [Alertmanager — Alerts API](https://prometheus.io/docs/alerting/latest/alerts_api/): v2 alert payloads, `startsAt`/`endsAt`, and client resend/resolve behavior.
- [Alertmanager — High availability](https://prometheus.io/docs/alerting/latest/high_availability/): HA dedup/notification log and limitations.
- [Prometheus source — rules/group.go](https://github.com/prometheus/prometheus/blob/main/rules/group.go): Group evaluation metrics, missed ticks, and `for` state restoration implementation; **check the exact Git tag matching your running binary**.
- [Prometheus source — rules/alerting.go](https://github.com/prometheus/prometheus/blob/main/rules/alerting.go): `ALERTS`/`ALERTS_FOR_STATE`, active label identity, pending/firing states; source code can change across releases.
- [Prometheus mixin alerts](https://github.com/prometheus/prometheus/blob/main/documentation/prometheus-mixin/alerts.libsonnet): example alerts for rule evaluation failures/missed iterations, for design reference rather than blind threshold copying.

### 22.10. Limitations to Document in Reports

This guide focuses on the **Prometheus server rule manager**. Under Prometheus Agent mode, Thanos Ruler, Mimir/Cortex ruler, Grafana-managed alerts, or managed-cloud engines, rule APIs, no-data handling, and state restoration can differ. Where environments enable experimental query-cost or concurrent rule evaluations, check release notes and version config before relying on specific ordering or metric names.

Passing a `promtool` test file does not replace checking real ingestion, data freshness, performance under load, or Alertmanager end-to-end delivery. Never mark runtime checks PASS based solely on paper calculations or reading lesson examples.

**Conclusion:** To resolve "rules not loaded, slow to evaluate, or not firing", follow the sequence **loaded → healthy evaluation → expression returns elements → pending across `for` → firing → Alertmanager receipt/delivery**. Back every step with API, PromQL, or log evidence from the **exact Prometheus process and timestamp**, fix the offending layer, run regression tests, and only then roll out broadly.
