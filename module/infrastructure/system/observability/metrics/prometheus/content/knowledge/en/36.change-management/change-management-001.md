# Managing Configuration, Rules, and Dashboards with Git

## 1. Scenario: Editing a Rule in Git While the Grafana Dashboard Still Points to the Old Version

An operations team is managing Prometheus through three separate paths:

- Engineer A SSHs into the host and manually edits `/etc/prometheus/prometheus.yml` to add a scrape job.
- Engineer B modifies a recording rule in Git, unaware that a dashboard is still using the old metric name.
- Engineer C changes a panel in the Grafana UI and clicks Save; the Grafana Pod is recreated, and the dashboard is overwritten by the provisioning file back to the version in Git.

When an alert disappears, no one can answer **which configuration is actually running**, who approved it, when it was loaded into runtime, and how to roll it back.

The solution does not stop at "putting YAML in Git." It requires a **desired state → validation → approval → deployment → runtime load → verification → rollback** workflow covering Prometheus, recording/alerting rules, Alertmanager, and Grafana.

This lesson belongs to the **Change Management** chapter, titled **"Managing Configuration, Rules, and Dashboards with Git"**, in the `OBSERVABILITY_METRICS_PROMETHEUS` module. The module scope spans from time-series collection via scraping, discovery/relabeling, PromQL, rules, and TSDB to Grafana, performance, and cardinality. `SPECIAL_NOTE` passed by prime is empty; there are no additional academic constraints.

### Objectives

Learners will:

1. Distinguish Git as the **declarative source of truth** from deployed files and the configuration **loaded by the process**.
2. Create an appropriate repository layout for `prometheus.yml`, rule files/tests, Alertmanager config, and Grafana dashboards JSON/provisioning.
3. Design conventions for owners/branch reviews/CODEOWNERS, stable dashboard `uid`, and metric labels.
4. Practice `promtool check config`, `check rules`, `test rules`, and understand the limits of each step.
5. Design a GitOps/CI/CD pipeline and staging → canary → production validation.
6. Understand Prometheus `SIGHUP` and `POST /-/reload`, as well as failed reload behavior.
7. Manage Grafana dashboards via file provisioning and understand overwrites during UI edits.
8. Manage Operator CRDs `ServiceMonitor`, `PodMonitor`, and `PrometheusRule` through Git.
9. Check the impact of changes to scraping, relabeling, recording rules, histograms, and alert routing.
10. Detect drift when files in Git differ from the actual runtime.
11. Keep credentials/secrets out of the repository and constrain high-risk changes.
12. Maintain concrete rollback plans and runbooks for config/rule/dashboard incidents.
13. Complete a small Git repo lab, review a PR + intentional failing test, and test restore.
14. Distinguish STEP 4 documentation authoring from the STEP 6 academic QA cycle.

## 2. Four Git Objects to Manage

| Resource | Common Format | Application Mechanism | Consequence if Wrong |
| --- | --- | --- | --- |
| Prometheus server config | `prometheus.yml` YAML; flags via deployment | File + reload, or Operator reconciliation | Targets disappear, double scraping, ingestion spikes |
| Recording/alerting rules | `*.rules.yml` or `PrometheusRule` | Prometheus rule loader/reload | Incorrect SLIs and alerts, slow rule groups |
| Alertmanager routing | `alertmanager.yml`/`AlertmanagerConfig` | Alertmanager reload or controller | On-call misses alerts, wrong routing |
| Grafana dashboard | JSON and provisioning/provider YAML | File watcher/polling, API, Terraform/Operator | Panel No Data, JSON overwritten, duplicate UID |

**Reloading Prometheus does not automatically reload Grafana dashboards.** Similarly, changing a dashboard file does not automatically fix Prometheus rules. The right controller must be identified for each resource.

### 2.1. Desired State vs. Actual State

```mermaid
flowchart LR
    G["Git commit desired state"] --> C["CI checks & reviews"]
    C --> D["CD / GitOps sync"]
    D --> F["ConfigMap/Secret/files mounted"]
    F --> L["Reload/reconcile/provision"]
    L --> R["Actual running state"]
    R --> V["Runtime readback & telemetry"]
    V -->|"Drift / regression"| G
```

A successful commit/merge **does not prove** that the process has loaded the new file.

### 2.2. Definition of "Done" by Resource Type

For scrape config, verify `Status → Configuration`, Targets, and `up`. For rule files, verify `/api/v1/rules`, firing behavior, and expected labels. For dashboards, verify the correct UID, datasource, panel queries, and file version. For Alertmanager, test **notification delivery** to an authorized test receiver.

## 3. Git Is Where Changes Are Decided; Runtime Is Where They Are Verified

### 3.1. Recommended Workflow

1. Create an issue/CR describing the goal and service scope.
2. Create a branch and edit config/rules/dashboards.
3. Write tests and impact analysis for labels/SLIs/cardinality.
4. Open a PR, requesting reviewers per CODEOWNERS and on-call.
5. CI validates syntax/schema, PromQL tests, JSON, and security.
6. Merge and lock the version SHA/tag/artifact digest.
7. Sync to staging and observe canary indicators.
8. Deploy to production with bounded blast radius.
9. Read back runtime, verifying state and metric quality.
10. Record rollout timestamp and results; roll back if incorrect.

### 3.2. Break-Glass Edits

During a severe incident, operations may need to make temporary direct edits if policy permits. Afterward:

- Log who made the edit, the reason, the time, and the diff.
- Reconcile the change back into Git or roll back the temporary edit per the owner.
- Prevent the GitOps controller from automatically overwriting the fix without awareness.
- Do not turn "break-glass" into a routine deployment path.

### 3.3. Ownership Must Be Clear

- **Platform/observability**: Prometheus config, infrastructure alerts.
- **Service team**: metrics contract, business queries.
- **SRE/on-call**: severity, routing, escalation.
- **Dashboard owner**: panels, variables, datasource references.
- **Security**: credentials and CI/CD permissions.

Approving a PR does not replace the fact that someone must be **directly accountable for an incident** if the change is wrong.

## 4. Sample Repository Structure

```text
observability-config/
├── README.md
├── CODEOWNERS
├── prometheus/
│   ├── base/
│   │   ├── prometheus.yml
│   │   └── rules/
│   │       ├── checkout.rules.yml
│   │       └── platform.rules.yml
│   ├── environments/
│   │   ├── staging/
│   │   │   └── targets.yml
│   │   └── production/
│   │       └── targets.yml
│   └── tests/
│       ├── checkout.test.yml
│       └── platform.test.yml
├── alertmanager/
│   └── alertmanager.yml
├── grafana/
│   ├── provisioning/
│   │   ├── dashboards/
│   │   │   └── dashboards.yml
│   │   └── datasources/
│   │       └── prometheus.yml
│   └── dashboards/
│       ├── checkout-overview.json
│       └── prometheus-self.json
├── kubernetes/
│   ├── base/
│   │   ├── servicemonitor-checkout.yml
│   │   └── prometheusrule-checkout.yml
│   └── overlays/
│       ├── staging/
│       └── production/
└── ci/
    └── validate.sh
```

This is a **reference layout**, not existing files. There is no need to maintain both plain Prometheus YAML and Operator CRDs simultaneously if only one deployment style is used.

### 4.1. Base and Overlays

- **Base**: metric naming, queries, rule semantics, shared dashboards.
- **Staging**: test receivers, canary targets, test data.
- **Production**: endpoints/retention/HA labels, routing, and resource budgets.
- **Secrets**: stored in a credential store, with only references in Git.

Do not put production tokens into an `.env` file and commit it, even in a private Git repository.

### 4.2. Ownership-Aligned Files

For example, `checkout.rules.yml` belongs to the checkout and observability teams; `platform.rules.yml` belongs to platform. Place tests near rules, but **do not** let CI silently skip tests because a path pattern does not match.

## 5. Dependency Graph: Why Changing One Label Requires Checking Multiple Resources

```mermaid
flowchart TD
    APP["App metrics /metrics"] --> SD["Discovery + target relabel"]
    SD --> TSDB["Prometheus TSDB"]
    TSDB --> REC["Recording rules"]
    REC --> ALERT["Alert rules"]
    ALERT --> AM["Alertmanager"]
    AM --> PAGER["On-call"]
    TSDB --> G["Grafana panels"]
    REC --> G
```

### 5.1. Example: Changing the Job Label

Changing `job="checkout"` to `job="checkout-backend"`:

- The query `up{job="checkout"}` may return empty.
- A recording rule `sum by(job)` produces series with a different label.
- Alert selectors on the old job **stop firing**.
- Grafana variables querying the old job show no data.
- Remote-write relabeling based on `job` may inadvertently drop samples.
- Historical data still carries the old label, so dashboards may break across the rollout boundary.

### 5.2. Changing Histogram Buckets

Changing bucket boundaries in a classic histogram alters `_bucket{le=...}` series. Check p95/SLI, relabeling, recording rules, and corresponding queries, and evaluate the increase in cardinality/TSDB memory.

### 5.3. Changing a Recording Rule Name

If `service:http_requests:rate5m` is renamed, all consumers (alerts/dashboards/APIs) must have a migration plan. You can dual-emit the old and new metrics for a limited period, but **do not sum both** as two independent traffic sources.

### 5.4. Changing Alert Severity/Route

Changing `severity=critical` to `warning` can alter recipients and reduce paging even though the expression is unchanged. On-call review is mandatory for escalation changes.

## 6. Prometheus Config in Git

```yaml
# prometheus/base/prometheus.yml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: demo-cluster

rule_files:
  - /etc/prometheus/rules/*.rules.yml

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: checkout
    static_configs:
      - targets: ["checkout.internal:8080"]
        labels:
          service: checkout
          env: staging
    relabel_configs:
      - source_labels: [env]
        action: keep
        regex: staging
```

Hostnames are hypothetical lab examples. When running containers/Pods, Prometheus's `127.0.0.1` is not the loopback of another Pod.

### 6.1. Do Not Confuse YAML Config with Startup Flags

Flags such as `--storage.tsdb.path`, `--storage.tsdb.retention.time`, and `--web.listen-address` typically require a process rollout/restart when changed. Sections like `scrape_configs`, `rule_files`, `remote_write`, and `global` live in YAML and can be **reloaded**.

### 6.2. Officially Documented Reload Mechanisms

Prometheus supports:

- Sending `SIGHUP` to the process.
- `POST /-/reload` if `--web.enable-lifecycle` is enabled.

```bash
# On the proper host/container with process management permissions:
kill -HUP "$PROMETHEUS_PID"
```

```bash
# Only when the lifecycle endpoint is secured and permitted:
curl -fsS -X POST 'http://127.0.0.1:9090/-/reload'
```

**Do not expose lifecycle/admin APIs publicly** for convenient CI calls. Do not use `GET /-/reload` as a health check.

### 6.3. Failed Reloads

When the new configuration is invalid, Prometheus does not apply the change and may continue running the previous configuration. Therefore, you need:

```promql
prometheus_config_last_reload_successful
```

and the `GET /api/v1/status/config` API / Status → Configuration to prove the file was loaded, not merely that the Git commit was merged.

### 6.4. Rule Files Must Match the Mounted Path

`rule_files: ["/etc/prometheus/rules/*.rules.yml"]` only works when CD syncs the files to that exact path and reloads rules. A file present in Git but missing in the Pod will not create recording rules.

## 7. Three Levels of `promtool` Validation

### 7.1. Static Config

```bash
promtool check config prometheus/base/prometheus.yml
```

PASS indicates the config parses and matches schema; it does not guarantee targets are reachable or runtime has reloaded.

### 7.2. Parsing Rule Files

```bash
promtool check rules prometheus/base/rules/checkout.rules.yml
```

PASS shows the rule file is valid, **not** that the PromQL is business-correct.

### 7.3. Unit Testing Queries and Alerts

```bash
promtool test rules prometheus/tests/checkout.test.yml
```

Synthetic metrics + expected values/labels + alert evaluation times. It does not execute HTTP scrapes, Kubernetes discovery, or real Alertmanager notifications.

| Step | Catches | Does Not Catch |
| --- | --- | --- |
| `check config` | Invalid YAML schema | Wrong actual targets |
| `check rules` | Expression/parser errors | Miscalculated error ratio |
| `test rules` | Wrong computed values/timing on test data | RBAC/network/TSDB runtime |
| Staging | Real scrape discovery/queries | Every possible production failure |
| Runtime verify | Loaded config, real targets/rules/panels | All future failures |

### 7.4. Do Not Edit Expected Values Just to Make Tests Pass

If a test expects a 5% error rate but the rule returns 25%, inspect the weighting/aggregation and label scope; do not copy actual values into expected values without understanding the behavior.

## 8. PR Template for Reviewability

```markdown
## Goal
Reduce CheckoutHighErrorRatio alert noise in staging.

## Scope
- Recording rule: compute weighted ratio across the entire service.
- Alert: add traffic >= 1 RPS condition.
- Dashboard: display numerator, denominator, and ratio.

## Impact
No changes to target discovery, scrape interval, or remote_write.

## Risks
May miss errors during low-traffic windows.
Separate availability alert remains active.

## Testing
promtool check config/rules
promtool test rules: happy path + no traffic + high errors
Dashboard JSON schema/lint and staging panel queries

## Deployment
staging -> canary production -> full rollout

## Rollback
Revert commit and reconcile to previous revision;
verify runtime reload/target/rule/dashboard readback.

## Owner
Service owner, observability reviewer, on-call.
```

### 8.1. Reference CODEOWNERS

```text
/prometheus/             @observability-team
/prometheus/base/rules/checkout.rules.yml @checkout-team @observability-team
/alertmanager/           @oncall-platform
/grafana/dashboards/     @observability-team
```

Team names are illustrative; reviewer policies must be configured on the actual Git host. Do not assume having `CODEOWNERS` automatically replaces branch protections/required approvals.

## 9. Atomic Changes with Compatibility Planning

### 9.1. When to Bundle Multiple Files in One PR?

If renaming a recording rule affects dashboards and alerts, bundling them in one change set can enable **synchronized review**. If components deploy on different cadences, a multi-step migration with backward compatibility is needed instead.

### 9.2. Avoid Massive PRs

A PR that changes 20 scrape jobs, 40 alerts, and a datasource UID at once creates a wide blast radius, difficult rollback, and weak causal evidence. Split by one-goal/one-risk domain whenever possible.

### 9.3. Step-by-Step Rule Name Migration

1. Create the new recording metric in parallel (measure sample increase).
2. Switch alerts/dashboards to reference the new name.
3. Validate queries, labels, freshness, and error budgets.
4. Remove the old metric once no consumers remain.
5. Record the cutover timestamp and impact on historical graphs.

**Do not** sum the same measurement from both old and new metrics as if they were two independent workloads.

## 10. Managing Recording/Alerting Rules as Code

A rule file `prometheus/base/rules/checkout.rules.yml`:

```yaml
groups:
  - name: checkout-sli
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by(service) (
            rate(http_requests_total[5m])
          )

      - record: service:http_errors:ratio5m
        expr: |
          sum by(service) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
          /
          sum by(service) (
            rate(http_requests_total[5m])
          )

      - alert: CheckoutHighErrorRatio
        expr: |
          (service:http_errors:ratio5m > 0.05)
          and on(service)
          (service:http_requests:rate5m > 1)
        for: 10m
        labels:
          severity: warning
          team: checkout
        annotations:
          summary: "Checkout has high HTTP 5xx error ratio"
          description: "5xx ratio exceeds 5% and traffic >1 RPS for 10 minutes."
          runbook_url: "https://runbooks.example.net/checkout/high-5xx"
```

The runbook URL is **illustrative** and must be replaced with a controlled runbook address in a real system.

### 10.1. Why Compute Rate Before Ratio?

- `http_requests_total` is a Counter.
- `rate(...[5m])` computes per-series rates and handles counter resets.
- `sum by(service)` produces the service-wide rate.
- Dividing total 5xx/s by total all/s yields the weighted error ratio.

Do not use `avg(error_ratio_per_instance)` if instances receive different request volumes.

### 10.2. Alerts with a Traffic Gate

If there is no traffic, the error ratio can be empty/NaN. The condition `service:http_requests:rate5m > 1` filters out very low-traffic windows **per the example policy**. A separate availability/zero-traffic alert is needed if zero traffic is an incident; do not treat a traffic gate as "sufficient monitoring."

### 10.3. `for: 10m` Is a State Requirement

The condition must remain true across evaluations for a full 10 minutes. Changing `for` can reduce noise but delays detection; reviewers must factor in alert evaluation interval, scrape interval, and business SLOs.

### 10.4. Ordering Within the Same Group

Recording rules precede their dependent alerts. Within the same rule group, Prometheus evaluates rules in list order; when split across different groups, do not assume the production scheduler executes them in file order.

### 10.5. Naming Convention

The `level:metric:operations` format such as `service:http_requests:rate5m` tells readers the aggregation level and transformation. Choose a consistent convention rather than renaming all existing rules just for stylistic preference.

## 11. Rule Unit Tests Accompanying the PR

A minimal `prometheus/tests/checkout.test.yml` file to verify hand calculations:

```yaml
rule_files:
  - ../base/rules/checkout.rules.yml

evaluation_interval: 1m

tests:
  - name: checkout-high-error-ratio
    interval: 1m
    input_series:
      - series: 'http_requests_total{service="checkout",instance="a",code="200"}'
        values: '0+48x14'
      - series: 'http_requests_total{service="checkout",instance="a",code="500"}'
        values: '0+12x14'
      - series: 'http_requests_total{service="checkout",instance="b",code="200"}'
        values: '0+96x14'
      - series: 'http_requests_total{service="checkout",instance="b",code="500"}'
        values: '0+24x14'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m'
        eval_time: 6m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout"}'
            value: 3

      - expr: 'service:http_errors:ratio5m'
        eval_time: 6m
        exp_samples:
          - labels: 'service:http_errors:ratio5m{service="checkout"}'
            value: 0.2

    alert_rule_test:
      - eval_time: 8m
        alertname: CheckoutHighErrorRatio
        exp_alerts: []

      - eval_time: 12m
        alertname: CheckoutHighErrorRatio
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: warning
              team: checkout
            exp_annotations:
              summary: "Checkout has high HTTP 5xx error ratio"
              description: "5xx ratio exceeds 5% and traffic >1 RPS for 10 minutes."
              runbook_url: "https://runbooks.example.net/checkout/high-5xx"
```

### 11.1. Hand-Calculating Expected Results

Per minute:

- A: 48 successes + 12 errors = 60 req/min → 1 RPS; 0.2 errors/s.
- B: 96 successes + 24 errors = 120 req/min → 2 RPS; 0.4 errors/s.
- Total: 180 req/min = 3 RPS; errors 36 req/min = 0.6/s.
- Ratio: `0.6/3 = 0.2` (20%).

At `t=6m`, linear counters have enough data for `rate[5m]`, so expected values are clear. The rule conditions `0.2 > 0.05` and traffic `3 > 1` are true once enough initial samples exist (in synthetic tests typically t≈1m), so t=8m has not yet met `for: 10m`, whereas t=12m has if uninterrupted.

### 11.2. Check Labelsets Too

When querying a recording rule, output has the **new metric name** `service:http_errors:ratio5m` and label `service="checkout"`. Unit tests must assert both name and labels; a `0.2` result with the wrong namespace/instance can cause dashboards or Alertmanager routes to miss alerts.

### 11.3. Test Negative Cases

Do not test only the happy path. At minimum add:

- 0% errors with >1 RPS → alert does not fire.
- 20% errors with <1 RPS → traffic gate prevents firing.
- Entire metric family missing → empty vector; do not treat as 0%.
- Two instances with different request volumes → weighted ratio is accurate.
- A counter reset → `sum(rate(...))` remains sensible.
- `service` label changes → alert selectors must be reviewed.
- High error ratio sustained for less than `for` → pending, not firing.
- One false evaluation mid-window → pending timer resets.

### 11.4. Do Not Present Unit Tests as Production End-to-End Tests

`promtool test rules` uses synthetic data and **does not** prove ServiceMonitor/RBAC, scrape TLS, remote write, or notification delivery. It is one layer in the test pyramid.

## 12. CI Pipeline: Validate Before Merging

An example `ci/validate.sh` script for learner reference:

```bash
#!/usr/bin/env bash
set -euo pipefail

promtool --version

# Validate Prometheus configuration schema.
promtool check config --syntax-only prometheus/base/prometheus.yml

# Validate rule file syntax/PromQL.
promtool check rules prometheus/base/rules/checkout.rules.yml
promtool check rules prometheus/base/rules/platform.rules.yml

# Evaluate rules with synthetic samples/expected outputs.
promtool test rules prometheus/tests/checkout.test.yml
promtool test rules prometheus/tests/platform.test.yml

# Validate JSON parsing for each Grafana dashboard.
for dashboard in grafana/dashboards/*.json; do
  jq -e . "$dashboard" >/dev/null
done

# Add checks for duplicate dashboard uid/schema/queries
# using tools matching the Grafana version in real CI.
```

**This is an example, not an executed CI run.** The files `platform.rules.yml`/`platform.test.yml` need valid content in a lab before running the whole script; if only creating checkout files in the lab, omit the platform lines.

**Explanation of `--syntax-only`:** the `prometheus.yml` in the example uses the production container's absolute path `/etc/prometheus/rules/*.rules.yml`. In CI where this path is not mounted, `promtool check config --syntax-only` verifies configuration structure while **skipping checks on referenced files**. The subsequent `check rules` and `test rules` commands check the files in the repository. For the release artifact, you must still run `promtool check config` **without** `--syntax-only` on the rendered file tree/paths or staging mount matching runtime to verify actual references. Do not use `--syntax-only` as a replacement for full release validation.

### 12.1. Why Use `set -euo pipefail`?

When a validator returns a non-zero exit code, the pipeline fails; do not mask errors with `|| true` or continue and report success.

### 12.2. Pin the `promtool` Version

Ideally CI runs the same major/minor version as the target Prometheus runtime. Schema checks, PromQL features, and histogram semantics can change across versions. A test passing on a newer binary does not guarantee an older production server accepts the same rule.

### 12.3. JSON Parsing Is Not Enough

`jq -e .` proves the JSON parses, **not** that:

- The Grafana dashboard schema is valid for the current instance.
- The datasource UID exists.
- Panel targets contain syntactically/semantically valid PromQL.
- Dashboard UIDs are unique across the entire repository.
- Variables and time ranges work.
- The dashboard renders properly under the theme/timezone/access rights.

Supplement validation with Grafana API/staging checks and query smoke tests.

### 12.4. CI Should Not Have Production Write Access

PR validators should ideally be read-only, without production Grafana admin tokens or Kubernetes cluster-admin permissions. A separate deployment job after approval holds the permissions to sync to the respective environment.

## 13. Pre-Deploy Validation: Checking Semantics and Cost

### 13.1. Scrape Configuration

A PR changing:

```yaml
global:
  scrape_interval: 15s
```

from 30s to 15s can **nearly double samples/s** given the same active time series and successful scrapes. For 100,000 stable series:

\[
\frac{100\,000}{30} \approx 3\,333\ \text{samples/s},
\quad
\frac{100\,000}{15} \approx 6\,667\ \text{samples/s}.
\]

This is an estimate, excluding native histograms, target churn, recording rule outputs, or metric filtering. The PR must include impact estimates for CPU, WAL/TSDB, remote-write, and disk retention.

### 13.2. Target Relabeling

An incorrect `keep` regex can drop all targets before scraping, causing `up{job="checkout"}` to vanish rather than become 0. Unit/static validation is insufficient; test sample SD metadata, staging target inventory, and canary queries.

### 13.3. Metric Relabeling

Dropping a series family post-scrape can leave dashboards/alerts empty even while the target stays UP. Review `scrape_samples_scraped` vs. `scrape_samples_post_metric_relabeling`, recording rule dependencies, and metric name tags.

### 13.4. Remote Write

Modifying `write_relabel_configs` or the `remote_write` endpoint can leave local data healthy while remote Grafana loses metrics. Check sender/receiver configs, credentials, queue pending/lag, remote last sample age, and tenant accuracy.

### 13.5. TSDB Retention and Flags

Changing retention/disk budgets may require a restart and delete historical data according to policy. Rolling back config **does not restore deleted blocks**. This is a data-risk change requiring a storage backup/recovery strategy.

## 14. Grafana Dashboard JSON in Git: UID Is Identity

An example dashboard `grafana/dashboards/checkout-overview.json`, in the **Classic dashboard model**:

```json
{
  "id": null,
  "uid": "checkout-overview",
  "title": "Checkout Overview",
  "tags": ["checkout", "observability"],
  "timezone": "browser",
  "schemaVersion": 39,
  "version": 1,
  "refresh": "30s",
  "time": {"from": "now-1h", "to": "now"},
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "title": "HTTP RPS",
      "gridPos": {"h": 8, "w": 12, "x": 0, "y": 0},
      "datasource": {"type": "prometheus", "uid": "prometheus-primary"},
      "targets": [
        {
          "refId": "A",
          "expr": "service:http_requests:rate5m{service=\"checkout\"}",
          "legendFormat": "{{service}}"
        }
      ],
      "fieldConfig": {"defaults": {"unit": "reqps"}, "overrides": []},
      "options": {}
    }
  ]
}
```

### 14.1. Stable `uid`

- `uid: checkout-overview` establishes a stable identity, keeping URLs and cross-links consistent.
- Do not generate a new random UID on every export; this can create duplicate dashboards and break hyperlinks.
- Avoid UID collisions across dashboards in the **same Grafana instance**.
- `id: null` is not the UID; numeric IDs are assigned by the Grafana DB and should not be hardcoded across environments.

### 14.2. Datasource UID Is a Contract

Panels point to datasource `uid="prometheus-primary"`. Datasource provisioning must create that exact UID in target environments. Datasource variables can be used when the architecture spans multiple environments; referencing a nonexistent UID breaks panels.

### 14.3. Classic vs. Grafana Dashboard v2 Resources

Newer Grafana versions add V2/Kubernetes-style dashboard resource models. The JSON snippet above illustrates the widely used **Classic model**. Choose the resource type/format supported by your organization's Grafana version and provisioning mechanism; do not place an API wrapper object `{"dashboard": ...,"overwrite": true}` into a file where the provider expects a Classic dashboard model without verifying the format.

### 14.4. UI Exports Must Be Normalized Before Commit

After exporting:

- Remove instance-specific numeric `id`.
- Preserve `uid` and query targets.
- Strip useless info, transient timestamps, and unnecessary environment metadata.
- Verify valid JSON and consistent key ordering/formatting for readable PR diffs.
- Do not commit secrets/URLs containing tokens in panel links.

## 15. Grafana Provisioning: Dashboards Synced from Files

Example `grafana/provisioning/dashboards/dashboards.yml`:

```yaml
apiVersion: 1

providers:
  - name: git-dashboards
    orgId: 1
    type: file
    disableDeletion: false
    updateIntervalSeconds: 30
    allowUiUpdates: false
    options:
      path: /var/lib/grafana/dashboards
      foldersFromFilesStructure: true
```

Prerequisite: CD syncs the `grafana/dashboards` directory from the approved Git version into `/var/lib/grafana/dashboards` in the Grafana container/host. Having the provider file without mounted dashboard files will not create panels.

### 15.1. `allowUiUpdates: false` Protects Git as Truth

Users cannot directly save modifications to provisioned dashboards via the UI. Changes must go through Git and sync. If `allowUiUpdates: true` is enabled, edits saved in the DB can still **be overwritten by the provisioning file** when the source updates; they are not written back to Git.

### 15.2. `updateIntervalSeconds` and Filesystem Watchers

Per Grafana docs:

- `updateIntervalSeconds` greater than 10s uses periodic polling.
- 10s or less may use filesystem watch events.
- Some bind mounts/network filesystems/ConfigMap syncs do not reliably emit watch events; **30s polling** is often more predictable in those environments.

Do not claim Grafana always refreshes immediately after a file change: wait for polling or inspect logs/provisioned state.

### 15.3. `disableDeletion` Has Specific Risks

With `disableDeletion: false`, removing a dashboard file from the provisioning source can cause Grafana to delete the corresponding dashboard in the DB. Thus, a PR deleting a JSON file is a **deletion with real operational impact**, requiring review and backup/export when needed. `disableDeletion: true` prevents this deletion but can leave unmanaged dashboards behind, so a drift policy is still required.

### 15.4. `version` in JSON Is Not an Overwrite Lock

Grafana provisioning can overwrite a dashboard from a file even if the `version` in JSON is lower than the version stored in the DB. Do not use `"version": 9999` as a guard against UI edits.

### 15.5. Folders from File Structure

`foldersFromFilesStructure: true` builds the folder hierarchy from files. Do not simultaneously set `folder` or `folderUid` in the same provider if using folders-from-files per the docs. Keep the folder structure simple and version-compatible.

## 16. Grafana Datasources Also Need Declaration

Example `grafana/provisioning/datasources/prometheus.yml`:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus Primary
    uid: prometheus-primary
    type: prometheus
    access: proxy
    url: http://prometheus.monitoring.svc:9090
    isDefault: true
    editable: false
    jsonData:
      httpMethod: POST
```

This is a **reference** configuration; the DNS name is only valid in a cluster with that service. Do not use `localhost` inside a Grafana Pod to point to a separate Prometheus Pod.

### 16.1. Auth/Secrets for Datasources

If Prometheus requires a Bearer token/TLS, use provisioning `secureJsonData` with values injected via a secret store or managed environment mechanism. **Do not commit plaintext tokens** in YAML files or dashboard JSON.

### 16.2. Correct URL Does Not Mean Queries Have Data

After provisioning, run a query smoke test:

```promql
up{job="prometheus-self"}
```

and dashboard queries. Distinguish an unreachable datasource, empty results due to label changes, missing metric families, and unloaded recording rules.

### 16.3. Dashboard Variables Are Also an API Contract

A `$service` variable with `label_values(service)` or version-appropriate Grafana variable query can leave dropdowns empty if the `service` label changes in Prometheus. Keep variable definitions in JSON and review them alongside relabel/rule changes.

## 17. Alertmanager Config and Where Alerts Route

An illustrative Alertmanager config:

```yaml
global:
  resolve_timeout: 5m

route:
  receiver: "staging-null-sink"
  group_by: ["alertname", "team"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: "staging-webhook"
      matchers:
        - team="checkout"
        - severity="warning"

receivers:
  - name: "staging-null-sink"
  - name: "staging-webhook"
    webhook_configs:
      - url: "https://alerts-staging.example.net/ingest"
        send_resolved: true
```

**Note:** URLs/receivers are hypothetical staging examples with no production credentials. Do not deploy the sample directly without verifying policy, allowlists, TLS, and actual receivers. On some installations, regex/matcher syntax requires checking the Alertmanager version.

### 17.1. Validate Alertmanager Separately

Use the version-matching `amtool` binary:

```bash
amtool check-config alertmanager/alertmanager.yml
```

This tool is **distinct from `promtool`**; Prometheus rule tests do not prove Alertmanager routes work properly.

### 17.2. Notification Routes Have Blast Radius

Changing `group_by`, `group_interval`, `repeat_interval`, matchers, or receivers can cause alert floods or drop notifications. Review with on-call, run staging test notifications, and monitor Alertmanager errors before/after.

### 17.3. Alertmanager Config Needs Its Own Apply Mechanism

Depending on packaging, Alertmanager has its own reload endpoint/SIGHUP/Operator reconciliation. Do not assume reloading Prometheus automatically reloads Alertmanager config. Avoid exposing operational endpoints to untrusted networks.

## 18. Kubernetes and Prometheus Operator: Git Manages CRDs Instead of Generated Config

When deploying with Prometheus Operator, much of scrape/rule management happens via Kubernetes Custom Resources (CRs) rather than manually editing `prometheus.yml` inside a Pod:

- `Prometheus`: declares instance/replicas, selectors, and other policies.
- `ServiceMonitor`: selects Services and endpoints to scrape.
- `PodMonitor`: selects Pods.
- `PrometheusRule`: recording/alerting rule groups.
- `Alertmanager` and `AlertmanagerConfig`: configures alert routing via Operator mechanisms when used.

### 18.1. ServiceMonitor as a Git Manifest

Example `kubernetes/base/servicemonitor-checkout.yml`:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: payments
  labels:
    team: checkout
spec:
  namespaceSelector:
    matchNames:
      - payments
  selector:
    matchLabels:
      app: checkout
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
```

**Prerequisite:** The Kubernetes Service in namespace `payments` must have `metadata.labels.app=checkout` and `spec.ports[].name=metrics`. `endpoints.port` in a ServiceMonitor references the **named Service port**, not a container port or numeric port directly.

### 18.2. Which ServiceMonitors Does the Prometheus CR Select?

Illustrative excerpt in `Prometheus.spec`:

```yaml
spec:
  serviceMonitorNamespaceSelector:
    matchNames:
      - payments
  serviceMonitorSelector:
    matchLabels:
      team: checkout
```

- Namespace selector selects the **namespace containing the ServiceMonitor**.
- ServiceMonitor selector matches **metadata labels of the ServiceMonitor CR**.
- `ServiceMonitor.spec.namespaceSelector` selects namespaces **containing Kubernetes Services**.
- `ServiceMonitor.spec.selector` matches **Service.metadata.labels**.

A valid CR applied by GitOps may still **not be selected by Prometheus** if selectors at any layer do not match.

### 18.3. PrometheusRule CR Versioned in Git

Example `kubernetes/base/prometheusrule-checkout.yml`:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-availability
  namespace: payments
  labels:
    team: checkout
spec:
  groups:
    - name: checkout-availability
      interval: 1m
      rules:
        - alert: CheckoutTargetDown
          expr: up{job="checkout"} == 0
          for: 3m
          labels:
            severity: warning
            team: checkout
          annotations:
            summary: "Checkout target failed to be scraped"
```

Verify the actual `job` label after Operator-generated relabeling; `up{job="checkout"}` may be empty if the scrape pool name is Operator-generated and relabeling does not assign `job=checkout`.

### 18.4. Which PrometheusRules Does the Prometheus CR Select?

Excerpt:

```yaml
spec:
  ruleNamespaceSelector:
    matchNames:
      - payments
  ruleSelector:
    matchLabels:
      team: checkout
```

If a `PrometheusRule` does not match the selectors, it will not be in Prometheus's generated rule files; editing the expression in Git alone cannot make it active.

### 18.5. Do Not Manually Edit Generated Secrets/ConfigMaps

The Operator typically creates and maintains internal resources to pass configuration to Prometheus. Editing generated files directly can be overwritten by reconciliation, cause drift, or break the audit trail. Modify the managed **source CR/Helm values/Kustomize overlay**.

### 18.6. Reconciliation Does Not Replace Validation

The Operator can load resources/sync valid changes, but not every applied `PrometheusRule` automatically lands on the target server. Inspect generated config, `/api/v1/rules`, rule health, and alerts post-deploy.

## 19. GitOps Controllers: What Argo CD/Flux Do and Do Not Do

A GitOps controller compares desired manifests in Git against live Kubernetes resources and syncs according to policy.

```mermaid
flowchart LR
    PR["PR merged to Git"] --> SRC["Source commit SHA"]
    SRC --> GITOPS["Argo CD / Flux reconciliation"]
    GITOPS --> CRD["PrometheusRule, ServiceMonitor, ConfigMaps"]
    CRD --> OP["Operator / reloader"]
    OP --> P["Prometheus runtime"]
    P --> VERIFY["Readback: targets / rules / metrics"]
```

### 19.1. GitOps Can Report Synced While Runtime Is Still Wrong

A `ServiceMonitor` CR accepted by the Kubernetes API does not guarantee the Prometheus CR selector picked it up. A `PrometheusRule` selected by the Operator does not prove the PromQL expression produces valid data, fires as intended, or reaches Alertmanager.

Therefore, **post-reconcile runtime verification** is required, not just checking `Synced` in the Argo CD UI.

### 19.2. Argo CD Auto-Sync and Drift

Argo CD can auto-sync when desired and live states diverge; `selfHeal` is a separate policy for reconciling out-of-band manual edits. Do not assume automated sync always self-heals every manual edit.

With `prune`, deleting a manifest from Git can trigger **deletion of the live resource**. This carries a large blast radius: a PR deleting a `PrometheusRule` can wipe out alerts, while deleting a `ServiceMonitor` drops targets.

### 19.3. Sync Ordering and CRDs

When installing a new stack, ensure CRDs/Operator exist before applying `PrometheusRule` or `ServiceMonitor`. If the controller does not yet recognize the kind, sync fails with resource mapping errors. Use tool-appropriate dependencies/sync waves/Helm sequencing; do not assume Kubernetes understands a CR before its CRD is registered.

### 19.4. Kustomize Overlay for Staging

An illustrative `kubernetes/overlays/staging/kustomization.yml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base/servicemonitor-checkout.yml
  - ../../base/prometheusrule-checkout.yml
namespace: payments
commonLabels:
  environment: staging
```

This is an overlay example; check your Kustomize version (some fields/features vary by version) and namespace/label selectors. Avoid accidentally introducing labels that break Prometheus CR `serviceMonitorSelector`/`ruleSelector` matching; inspect the rendered manifests.

### 19.5. Commands to Inspect Diffs Before Applying

```bash
kubectl kustomize kubernetes/overlays/staging
kubectl diff -k kubernetes/overlays/staging
```

These commands are for learners to inspect in an authorized environment, **not actions executed by the worker**. When using Argo CD/Flux GitOps, let the controller apply approved changes rather than mixing manual `kubectl apply` with auto-reconciliation on the same resource.

### 19.6. Rollback Under Auto-Sync

Do not just run `kubectl rollout undo` on a GitOps-managed resource and consider it done. The controller may reapply the desired state from Git. Durable recovery typically means **reverting the commit/changing the desired revision and re-syncing**, or following a controlled pause-reconciliation procedure for emergency intervention.

## 20. Managing Secrets, Credentials, and Permissions with Git

### 20.1. Items Never Allowed in Plaintext in Git

- `remote_write.authorization.credentials` and bearer tokens.
- Prometheus Kubernetes API tokens/Client TLS private keys.
- Plaintext Grafana `secureJsonData` after export.
- Alertmanager SMTP passwords, Slack/webhook secrets, PagerDuty keys.
- Cloud discovery IAM access keys or credentials embedded in URLs.
- Customer PII used as labels/annotations.

**A private repository is not a secret store.** If a token enters commit history, deleting it from the working tree does not purge it from clones/caches; rotate/revoke it and follow security history-remediation procedures.

### 20.2. Putting References in Git

Example Prometheus remote-write config referencing a securely mounted credential file:

```yaml
remote_write:
  - url: https://metrics-backend.example.net/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
```

Common ways to supply the file include Kubernetes Secrets with clear ownership, External Secrets Operator, CSI Secret Store, Vault/managed secret managers, or equivalents. Creating a Kubernetes Secret from plaintext YAML in Git is not safe either.

### 20.3. Scope and Least Privilege

- CI PR validator: read repository/test configs only, no prod write keys.
- CD GitOps controller: apply permissions scoped to **only the required namespaces/resources**.
- Prometheus ServiceAccount: list/watch discovery resources, not `cluster-admin` unnecessarily.
- Grafana provisioning job: permissions to update dashboards/datasources within folder/org scope.
- Alertmanager config owner: permissions to modify notification routing bounded by policy.

### 20.4. Secrets and Rollback

Reverting Git does not automatically rotate an exposed token. If credentials changed during a rollout, rollback must verify **whether the old secret is still valid**; never reactivate a revoked token.

### 20.5. Secret Scanning

Combine secret scanning in CI/pre-commit with reviews for changes mentioning `password`, `apiKey`, `authorization`, or `bearerToken`. Even if a scanner reports clean, enforce secret reference policies and permission boundaries.

## 21. Detecting Drift Between Git and Runtime

`Drift` means the running state diverges from the source of truth or the recently deployed state.

| Layer | How to Check | Example Drift |
| --- | --- | --- |
| Git HEAD/commit | `git rev-parse HEAD`, release tag | Branch differs from built commit |
| Deployed artifact | Container image digest/config bundle SHA | Pod runs an older chart revision |
| Kubernetes resources | GitOps OutOfSync/diff, `kubectl get -o yaml` | Resource edited manually |
| Prometheus config loaded | `GET /api/v1/status/config` | Reload failed, old config still active |
| Prometheus rules loaded | `GET /api/v1/rules`, UI Rules | New rule file not mounted/reloaded |
| Target discovery | `GET /api/v1/targets`, Status → Targets | ServiceMonitor ignored by selector |
| Alertmanager | Config/status endpoint and alert delivery test | New route not loaded |
| Grafana dashboard | UID/version/panel JSON API | UI edit not in Git, file overwritten |
| Grafana datasource | Datasource UID/URL/config test | Dashboard points to wrong datasource |

### 21.1. Runtime Config API

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

The API returns the loaded YAML configuration, useful for comparing **semantics** against the expected state. Do not post output publicly, as it can expose endpoints/metadata even when sensitive secrets are redacted in some contexts.

### 21.2. Rule Readback

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
```

Check `groups`, `rules`, `health`, `lastError`, timestamps, expression, and alert state if present. Verify on the exact Prometheus replica/shard and rule group rather than merely seeing a metric name in Git.

### 21.3. Config Reload Metric

```promql
prometheus_config_last_reload_successful
```

If 0, the latest reload failed. However, 1 **does not** prove the process loaded the latest commit; the last successful reload may have been hours ago. Combine with `prometheus_config_last_reload_success_timestamp_seconds`, version hashes, runtime APIs, and deploy events.

### 21.4. Grafana UI Dashboard Drift

A provisioned dashboard with `allowUiUpdates: true` may store DB edits absent from Git. When the provisioning file changes, Grafana overwrites the DB, easily losing work. For Git as truth, set `allowUiUpdates: false` or maintain an explicit export-diff-PR process.

### 21.5. Avoid Raw String YAML Diffs to Claim Divergence

Runtime config may normalize defaults, quoting/field order, or include rendered Helm/Kustomize templates. Compare semantic/rendered manifests and test behavior rather than whitespace diffs. Still, raw hashes of deployed artifacts remain useful for traceability.

## 22. Post-Deploy Observation After Every Change

After every rollout, check at minimum:

### 22.1. Scrape/Target Health

```promql
count by(job) (up)
```

```promql
sum by(job) (up == 0)
```

Counting `up=0` **does not** detect targets dropped completely from discovery/relabeling. An expected target inventory (from Kubernetes/CMDB/ServiceMonitor or baseline) is needed alongside this query.

### 22.2. TSDB Series and Append Rate

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

Metric labels/names may vary across versions; verify actual exposition. Use these to detect cardinality/ingest spikes after adding scrape jobs, modifying relabeling, or increasing scrape frequency.

### 22.3. Rule Failures and Missed Iterations

```promql
increase(prometheus_rule_evaluation_failures_total[10m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[10m])
```

Do not look only at firing alert counts, because a slow rule engine can miss conditions. If the Prometheus process dies, an external observer is required.

### 22.4. Remote Write Backlog

Depending on version, check `prometheus_remote_storage_samples_pending`, send errors, queue lag, and remote backend freshness. A local successful config reload does not prove the remote backend received samples.

### 22.5. Grafana UI/Queries

- Datasource health and UID are provisioned properly.
- Panel queries return data in the recent window.
- Dashboard variables show expected values.
- No Data/Error is distinguished from 0.
- Dashboard UID/URL did not change on deploy.
- Panel transformations/units (s, %, bytes) match the dashboard contract.

### 22.6. Alertmanager

- Alerts are actually sent to Alertmanager.
- Receiver routes match `team`/`severity` labels.
- Contact points/webhooks/SMTP deliver successfully.
- Watchdog/external dead-man heartbeat (if used) detects "silent alerting."

## 23. Canary and Multi-Stage Rollouts

### 23.1. What Is a Canary in Observability Changes?

You do not necessarily need a separate canary application; you can:

- Run a test Prometheus instance/shard against an isolated target set.
- Select a staging namespace or small ServiceMonitor.
- Apply the Grafana dashboard in a separate staging folder/staging UID.
- Evaluate new recording/alerting rules via shadow metrics or a staging rule evaluator.
- Use a separate validation tenant in remote storage rather than production.

### 23.2. Do Not Create Duplicate Ingest Paths into the Same TSDB

A canary Prometheus and production Prometheus scraping the same exporter into **two separate TSDBs** do not double-count within a single backend. However, if both `remote_write` the same raw metrics into **one tenant/backend** and a dashboard sums both copies, numbers can double. Separate tenancy/labels and query selectors properly.

### 23.3. Rollout Phases

| Phase | Objective | Promotion Gate |
| --- | --- | --- |
| PR/CI | Syntax, unit tests, security, and lint | No errors, owner approval |
| Staging | Real discovery/scrape/rules/dashboards | Staging queries and alerts accurate |
| Canary production | Small blast radius | Targets/ingest/cardinality/alert delivery stable |
| Full production | Apply across shards/replicas | No regressions, full coverage |
| Verification | Compare actual state and SLOs | Evidence to close the change |

### 23.4. Notes on HA Replicas

If A and B form an HA Prometheus pair, sequential rollout can preserve coverage. However, check external labels, remote-write HA dedup, Alertmanager routing, rule evaluations, and mixed-config-version behavior during transition. Do not assume HA guarantees zero gaps.

### 23.5. Controlling Alerting-Related Changes

A critical alert should not be deleted/silenced without an alternate detector. When modifying thresholds, keep "known bad" test cases and monitor notification volume. Canary rules can carry separate staging labels/routing to avoid duplicate production paging.

## 24. Rollback Is Not `git reset` on a Laptop

### 24.1. Types of Rollback

| Change Type | Typical Rollback | What Must Be Verified |
| --- | --- | --- |
| Scrape config YAML | Revert commit → deploy old file → reload | Targets/labels/`up` restored |
| Rule expression/alert | Revert rules → reload | Rule health + expected firing |
| Prometheus Operator CRDs | Revert manifests → GitOps reconcile | CR selection/generated config/rules |
| Grafana JSON | Revert file → sync provisioning | Same stable UID, panels/datasource |
| Grafana datasource | Revert datasource provisioning | Correct URL/UID/auth |
| Alertmanager route | Revert config → apply/reload | Test notification reaches right receiver |
| Startup flags/TSDB retention | Revert deployment flags/rollout | Pod health, storage/history consequences |

### 24.2. A Rollback May Not Restore Historical Data

If a retention change deleted blocks, reverting config does not automatically restore them. If duplicate scraping wrote extra samples for an hour, reverting fixes future data while that hour of history still holds duplicates. If a labelset changed, the post-rollout history retains the new labels.

### 24.3. Do Not Roll Back by Randomly Deleting TSDB/WAL

Deleting TSDB to "clean up" bad series risks total data loss. Follow backup/restore policies and operational risk assessment. The first step is usually stopping generation of bad samples, then addressing historical queries/annotations.

### 24.4. GitOps Must Stop Pulling the Broken Revision

When rolling back a live resource manually while desired Git still holds the error, the controller may sync the error right back. Durable rollback means **reverting the desired commit/manifest**, or pausing reconciliation per runbook for controlled intervention.

### 24.5. Rollback May Require Two Compatibility Steps

If a dashboard queries an old recording rule name that was deleted, reverting only the dashboard or only the rule is insufficient. Trace the dependency graph and sequence producer/consumer restoration to avoid No Data during rollback.

## 25. Compatibility Matrix: Restart, Reload, or Provision?

| Change | Runtime Owner | Typical Application | Key Verification |
| --- | --- | --- | --- |
| `global.scrape_interval` | Prometheus | Config reload | Sample rate/targets |
| `scrape_configs`/`relabel_configs` | Prometheus | Config reload | SD/Targets/labels/`up` |
| `rule_files`/rule YAML | Prometheus | File config/rules reload | `/api/v1/rules`, rule errors |
| `remote_write` | Prometheus | Config reload | Queues/remote freshness |
| TSDB retention/startup flags | Prometheus process/deployment | Restart/rollout | Storage health/history |
| `ServiceMonitor`/`PodMonitor` CR | Prometheus Operator | Resource reconciliation | Target discovery/port labels |
| `PrometheusRule` CR | Prometheus Operator | Reconcile/rule reload | Rule group loaded/healthy |
| Alertmanager routes | Alertmanager | Own config reload/reconcile | Delivery test |
| Grafana dashboard file | Grafana provisioning | File scan/watch/API sync | UID/panel queries |
| Grafana datasource provisioning | Grafana | Provisioning lifecycle/version | UID/auth/query |
| Git branch policy/CODEOWNERS | Git host | Administrative config | Required reviews enforced |

These are **typical** mechanisms and do not replace release notes or specific Helm/GitOps controller implementations. Some charts/Operators use reloader sidecars; some mounts require Pod restarts to update files. Read runtime status rather than guessing from filenames.

## 26. Impacts Invisible in a PR Diff

### 26.1. Cardinality Blast Radius

A relabel rule copying `pod_uid`, `request_id`, raw URLs, or user IDs into metric labels can multiply series counts, increasing Go heap, WAL/TSDB, query cost, and remote-write backlog. Reviews must go beyond counting changed YAML lines.

### 26.2. Rules and Historical Time Windows

Increasing `evaluation_interval` or changing `[5m]` to `[1m]` affects alert `for`, rate extrapolation, and sample sparsity. Changing intervals requires reviewing alert behavior under low traffic and counter resets.

### 26.3. Dashboard Query Cardinality

Broad regex selectors, `group_left` vector joins with high match counts, or large `topk` queries can time out panels and degrade Prometheus query engine/rule evaluation latency.

### 26.4. HA and Duplication

Adding a Prometheus replica without configuring remote backend HA deduplication can double aggregated metrics. Even if a Git diff only adds `replicas: 2`, review external labels, replica identity, receiver dedup, and SLO queries.

### 26.5. Notification Security

Adding a webhook URL or configuring a new receiver can send alert labels/annotations containing internal details outside the organization. Enforce allowlists, TLS/auth, data minimization, and owner approval.

## 27. Git-as-Code Lab: Preparing a Reviewable Change

**Goal:** create a test repository (not a production repo), put Prometheus config/rules/tests/dashboard into Git, run validation, create a small diff, and simulate a revert. This exercise is for the learner to run independently; the worker **does not run the lab and does not create files outside the assigned Markdown**.

### 27.1. Prerequisites

- Linux/macOS or WSL; `bash` shell.
- `git`, `promtool` matching the target Prometheus version.
- `jq` for JSON validation and `curl` if running smoke tests against a separate staging server.
- A **new** temporary directory, without overwriting real data/TSDB.
- No production tokens, API keys, or addresses in sample files.

Example:

```bash
LAB="$(mktemp -d -t prometheus-gitops-XXXXXX)"
cd "$LAB"
git init

mkdir -p prometheus/base/rules prometheus/tests
mkdir -p grafana/dashboards grafana/provisioning/dashboards
mkdir -p ci
```

### 27.2. Create Sample Files

Learners create:

```text
prometheus/base/prometheus.yml
prometheus/base/rules/checkout.rules.yml
prometheus/tests/checkout.test.yml
grafana/dashboards/checkout-overview.json
grafana/provisioning/dashboards/dashboards.yml
ci/validate.sh
```

Use the example contents from Sections 6, 10, 11, 12, 14, and 15. Adjust `rule_files`/paths, datasource UID, and mounts accordingly if actually running Prometheus/Grafana in the lab.

### 27.3. Pre-Commit Checks

```bash
promtool check config --syntax-only prometheus/base/prometheus.yml
promtool check rules prometheus/base/rules/checkout.rules.yml
promtool test rules prometheus/tests/checkout.test.yml
jq -e . grafana/dashboards/checkout-overview.json >/dev/null
git diff --check
```

In `checkout.test.yml`, `rule_files` must point to a rules file locatable **from how `promtool` resolves paths in the execution environment**. If unsure, run a minimal test by copying the rules/test pair into the same directory and using `rule_files: [checkout.rules.yml]` from there; avoid silently passing against a different file of the same name.

### 27.4. Commit the Baseline

```bash
git add prometheus grafana ci
git diff --cached --check
git commit -m "chore(observability): establish versioned Prometheus and Grafana baseline"
git log --oneline -1
```

Git may require a commit identity in the lab repository. Do not modify the user's `--global` config without permission; you can use `git -c user.name=... -c user.email=... commit ...` with a practice identity.

### 27.5. Open a Change Branch

```bash
git switch -c change/checkout-alert-window
```

For example, change alert `for: 10m` to `for: 5m`. Since this lets the alert fire earlier, you must **update the expected alert timeline** in `checkout.test.yml` and explain the noise/latency trade-off.

### 27.6. Inspect Diff Before PR

```bash
git diff -- prometheus/base/rules/checkout.rules.yml
git diff -- prometheus/tests/checkout.test.yml
git diff --check
```

Reviewers must inspect *both* threshold/`for`, test data, labels, dashboard dependencies, and rollout notes; do not ignore blast radius just because the diff is two lines.

### 27.7. Write a PR Description with Acceptance Criteria

Write: "Alert fires at t=6m instead of t=11m if the condition starts true at t=1m," illustrating the shift from `for=10m` to `for=5m`. Choose timestamps based on actual evaluation interval/test data rather than vague phrasing like "a bit faster."

### 27.8. Test in Staging Before Production

If an authorized staging Prometheus exists:

1. Deploy rules via the proper owner pipeline.
2. Read back `/api/v1/rules` to check expression/health.
3. Verify alert state against safe staging data.
4. Verify the Alertmanager test receiver without paging production on-call.
5. Monitor missed evaluations, rule group duration, and load.

### 27.9. Practice Rollback

In the lab environment, you can use `git revert` on the change commit if committed and you want to preserve history:

```bash
git log --oneline
git revert <CHANGE_COMMIT_SHA>
```

`<CHANGE_COMMIT_SHA>` is only a placeholder in the shell example, not a literal command to copy verbatim; replace it with the actual SHA and review the diff before running. In a GitOps environment, the next step is **merging/syncing the new revision** and verifying runtime, not just reverting on a laptop.

### 27.10. Deliverables

Learners submit:

- A baseline commit.
- A small PR/diff with matching test updates.
- Log output from `check config`/`check rules`/`test rules`/JSON parse.
- A completed canary verification checklist.
- A rollback plan naming exact files, revision, and recovery criteria.

## 28. Negative Lab: A Syntactically Valid Change That Is Business-Incorrect

Suppose the team wants the service-wide error ratio and writes:

```promql
avg by(service) (
  sum by(service, instance) (
    rate(http_requests_total{code=~"5.."}[5m])
  )
  /
  sum by(service, instance) (
    rate(http_requests_total[5m])
  )
)
```

The expression **parses cleanly** but takes an **unweighted average** of per-instance ratios.

### 28.1. Construct Easy-to-Verify Numbers

- Instance a: 1 request/s, 50% errors.
- Instance b: 9 requests/s, 0% errors.

Correct calculation:

\[
\frac{0.5+0}{1+9}=0.05=5\%.
\]

Averaging the two instance ratios:

\[
\frac{50\%+0\%}{2}=25\%.
\]

### 28.2. Prove the Bug with a Test

Create a `promql_expr_test` with linearly increasing synthetic counters and expected value `0.05`, not `0.25`. `promtool check rules` still passes because syntax is valid, while `promtool test rules` must FAIL if the unweighted expression is used.

### 28.3. Intentional Fix

Use:

```promql
sum by(service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by(service) (
  rate(http_requests_total[5m])
)
```

After fixing, the test PASSES for the constructed case, then add missing-data and zero-traffic cases. Do not change expected to 25% just to make CI green.

### 28.4. SLO Risk

If the error ratio alert is wrong due to an unweighted average, the service may over-page or fail to page during high-load errors. This illustrates why Git management must include **semantic unit tests**, not just YAML linting.

## 29. Negative Lab: Editing a Dashboard in the UI and Being Overwritten by Provisioning

Assume Grafana dashboard `uid=checkout-overview` is managed by a file provider.

### 29.1. With `allowUiUpdates: false`

Users cannot save changes directly in the provisioned dashboard; they must export/PR/sync. This is the desired behavior for Git-as-source-of-truth.

### 29.2. With `allowUiUpdates: true`

Users can save a copy in the Grafana DB. When the source file in Git/synced filesystem changes, Grafana provisioning **overwrites** the DB dashboard even if the JSON `version` is lower.

### 29.3. Staging Verification Exercise

In an **authorized Grafana staging instance**:

1. Import/provision the dashboard with `uid=checkout-overview`.
2. Verify the dashboard URL/UID.
3. Edit the title/panel per the enabled mechanism and record the UI result.
4. Update the JSON file in the staging mount (correct provider).
5. Wait for polling, e.g., `updateIntervalSeconds=30`.
6. Observe the dashboard revert/overwrite to the source file.
7. Return to `allowUiUpdates=false` if policy selects Git as source of truth.

Do not run experiments on production dashboards used for incident response.

### 29.4. Why Is a Stable UID Necessary?

If every export generates a new UID, Grafana may create a separate dashboard instead of updating the right one, breaking links in runbooks and alert annotations. Unit/JSON lint alone cannot catch this; check uniqueness across the repo and runtime lookups.

## 30. Runbook: Prometheus Reload Does Not Apply New Config

### 30.1. Symptoms

- GitOps Synced or new Deployment completed.
- `Status → Configuration` still shows the old scrape job.
- `prometheus_config_last_reload_successful=0`.
- Target inventory/recording rules do not reflect the PR.
- Logs show parse errors/missing rule files/invalid relabel config.

### 30.2. Gather Evidence Before Fixing

Record: commit SHA, deployed artifact revision, apply time, config source path, Prometheus server/Pod, reload attempt/error, runtime API output. Avoid pasting secrets into public issues.

### 30.3. Run Validators

```bash
promtool check config --syntax-only prometheus/base/prometheus.yml
promtool check rules prometheus/base/rules/checkout.rules.yml
```

On the rendered release artifact mapped to exact paths, also run `promtool check config` **without `--syntax-only`** to check referenced files. Missing paths or mounted files often explain runtime failure despite passing repo CI syntax checks.

### 30.4. Verify the Loaded File

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

This is a demo endpoint. For production TLS/auth, call the secured endpoint on the exact process. Check `--config.file`, ConfigMap mounts, reloader/Operator logs, and the artifact SHA.

### 30.5. Fix and Perform Controlled Reload

Fix the owner-approved source config/rule file → deploy → reload via SIGHUP, secured lifecycle API, or Operator flow. If changing startup flags, perform a rollout/restart instead of waiting for a reload.

### 30.6. Verification

- `prometheus_config_last_reload_successful=1` for the new reload.
- `Status → Configuration` shows expected jobs/labels.
- `/api/v1/rules` lists rule groups with healthy status.
- Targets and scrape counts match expectations.
- Ingest/cardinality stay within budget.
- No unexpected alert flood or No Data.

### 30.7. Roll Back if Unrecovered

Revert the PR/change and redeploy the previous known-good artifact. Ensure the controller does not pull the broken revision back; flag the incident and archive evidence.

## 31. Runbook: Dashboard Is Correct in Git, but Grafana Still Does Not Show Changes

### 31.1. Check Which Filesystem Received the Change

- Which commit SHA was synced?
- Is the JSON file present at `options.path` inside the **Grafana container**?
- Are the dashboard provider name/`orgId` correct?
- Do Grafana provisioning logs show parse/permission errors?

### 31.2. Polling/Watch Semantics

If the provider uses `updateIntervalSeconds<=10` relying on filesystem watches and the mount does not emit watch events, dashboards may lag or fail to reload as expected. Try increasing the interval to `30` to force polling in staging; do not reload/restart production outside change process.

### 31.3. Check JSON Model and UID

- JSON parses with `jq`.
- File format matches Grafana version/provider (Classic/V2).
- `uid` does not collide with another dashboard.
- Folder/provider is not mismatched.
- Referenced datasource UID exists.

### 31.4. UI Edit Conflicts

If `allowUiUpdates=true`, UI edits in the DB may be overwritten by the file. Return to Git as truth and state the policy clearly; to keep UI changes, export → review → commit before syncing other files.

### 31.5. Deleted File Side Effects

If a PR deletes dashboard JSON and `disableDeletion=false`, provisioning may delete the dashboard from the DB. Restore the file from the old Git revision and re-sync; check URL/UID to preserve links.

### 31.6. Verification

Dashboard UID is stable, panel queries return samples in the recent window, templating variables work, service SLIs are accurate, and users see the new file version.

## 32. Runbook: After a Rule Change, Alerts Disappear or Flood

### 32.1. Classify Symptoms

- Alert query returns no series: metric name/labels changed, recording rule missing.
- Alert stays Pending forever: condition not sustained for `for` or evaluation failures.
- Alert Firing but not reaching on-call: Alertmanager route/receiver/network/silences.
- Alert storm: overly sensitive threshold/`for`, duplicate replicas, broad matcher, label explosion.

### 32.2. Check Rule Runtime First

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

Use an authorized, authenticated real endpoint rather than relying solely on the Git file. Check `health`, `lastError`, and pending/firing `state`.

### 32.3. Query Source Metrics

Separate numerator/denominator and label selectors; avoid querying only the boolean alert expression when it returns an empty vector. Check target `up`, recording rule outputs, timestamp freshness, and remote backend if used.

### 32.4. Check Alertmanager Independently

- Were alerts sent from Prometheus?
- Do routes match `team`/`severity` properly?
- Are silences/inhibitions blocking delivery?
- Does the test receiver/notification channel receive alerts?
- Is the Watchdog heartbeat still reaching the external checker?

### 32.5. Responding to Flooding

Do not delete all alerts to stop noise. Use time-bounded, owner-tracked silences when needed, fix thresholds/labels or routes via PR, and maintain alternate detectors for critical incidents. List all affected alerts.

### 32.6. Rollback

Revert the corresponding rule/config/Alertmanager change. If both expression and route changed, roll back both in an order that preserves detection and notification.

## 33. Runbook: GitOps Reports Synced, but ServiceMonitor Has No Targets

GitOps applying a `ServiceMonitor` manages the Kubernetes resource, not Prometheus's selection of it.

### 33.1. Check Selectors

- Does the Prometheus CR `serviceMonitorNamespaceSelector` include the Monitor's namespace?
- Does `serviceMonitorSelector` match the Monitor's metadata labels?
- Does the Monitor's `spec.namespaceSelector` select the Service's namespace?
- Does the Monitor's `spec.selector` match **Service.metadata.labels**?
- Does `Service.spec.selector` match Pods and have EndpointSlices?

### 33.2. Named Service Port

`ServiceMonitor.spec.endpoints[].port` selects `Service.spec.ports[].name`, not the numeric port. Renaming a port in the Service can drop targets from generated scrape configs.

### 33.3. RBAC

The runtime Prometheus SA needs list/watch on Pods/Services/EndpointSlices depending on discovery role. Broad Operator controller SA permissions do not substitute for runtime SA permissions.

### 33.4. Inspect Generated Config

If the Monitor is unselected, the job is absent from `Status → Configuration`. If the job exists but targets are dropped, inspect relabeling/discovered labels via `/api/v1/targets`. If targets are UP but metrics are absent, inspect metric relabeling/exporter.

### 33.5. Verification

Do not stop at "the CR object exists." Verify **from ServiceMonitor selector to Service/Pod Endpoint → active target → `up` → metric family → recording rule/dashboard**.

## 34. Controlled Rollback Drill

A staging rollback drill should include:

1. Baseline known-good commit A.
2. Commit B altering a rule/dashboard with an observable difference.
3. Record SHAs of A/B and the objective.
4. Deploy B through the environment's actual pipeline.
5. Verify actual state B.
6. Revert commit B in Git and sync revision C.
7. Verify runtime received content equivalent to A.
8. Confirm alerts/dashboards/targets suffer no data loss or coverage gaps.
9. Record time to detect, time to roll back, and lagging dependencies.

### 34.1. Rollback Does Not Scrub Metric History

If B emitted new labels/metrics for 15 minutes, historical samples remain in TSDB after reverting. Dashboards may show two labelset segments over long ranges. Use annotations/intentional historical queries rather than deleting WAL to "make graphs look clean."

### 34.2. Rollbacks Need Stop Conditions

Example: "5 minutes after apply, if target count drops >10% vs. baseline or rule evaluation errors >0 persist, halt rollout and roll back." This is an **illustrative** policy; tune to actual SLAs/scrape intervals/workloads rather than applying universally.

### 34.3. When the API Is Unreachable

If Prometheus A is unreachable, you cannot use A itself to prove rollback succeeded. Use Prometheus B/meta-monitor, blackbox probes, and controller/Pod status in another failure domain.

## 35. Change Checklist: From Issue to Change Closure

### 35.1. Design

- [ ] Goal and rationale described in one testable sentence.
- [ ] Service owner, monitoring owner, and on-call reviewer assigned.
- [ ] Source of truth identified: plain Prometheus YAML, Operator CRDs, Grafana provisioning/API, or Alertmanager.
- [ ] Consumers of touched metrics/rules/dashboards inventoried.
- [ ] Before/after labels/metric names/units/histogram schemas known.
- [ ] Baseline target count, active head series, ingestion rate, and alert volume captured.
- [ ] Blast radius (namespace/cluster/tenant/replica) documented.
- [ ] Impact on availability, latency, SLO/error budget, and cardinality estimated.
- [ ] Secret-bearing resources use references/managed secret stores only.

### 35.2. Git and Review

- [ ] All modified config/rules/dashboard files are under version control.
- [ ] PR has a small diff without unrelated edits.
- [ ] No bearer tokens, API keys, SMTP passwords, or webhook secrets committed.
- [ ] CODEOWNERS/required approvals are enforced by the Git host.
- [ ] PR includes goal, risks, validation evidence, rollout, and rollback.
- [ ] Alert severity/routing approved by on-call.
- [ ] Recording rule renames have a consumer migration plan.
- [ ] Dashboard UID is stable and non-colliding.
- [ ] Datasource UID declared and present in target environments.
- [ ] Git tags/commit SHA and artifact digest are traceable.

### 35.3. Validation

- [ ] `promtool check config --syntax-only` PASSES in CI where external paths are unmounted.
- [ ] `promtool check rules` PASSES.
- [ ] `promtool test rules` PASSES with expected values/labels and alert timings.
- [ ] Full `promtool check config` PASSES on the rendered/release filesystem with real referenced paths.
- [ ] Grafana JSON parse/schema/provider syntax checked.
- [ ] Dashboard query semantics and datasources smoke-tested in staging.
- [ ] Alertmanager `amtool check-config` PASSES if routing changed.
- [ ] Kubernetes manifests rendered/diffed with the exact kustomize/Helm version.
- [ ] Target discovery/relabeling tested in staging with real metadata.
- [ ] Negative cases tested: absent metrics, counter reset, low traffic, label mismatches.
- [ ] Prometheus/`promtool`, Grafana, and Operator versions pinned/verified for support.
- [ ] At least one runtime state check exists independent of the Git diff.

### 35.4. Rollout

- [ ] Staging has owners/channels isolated from production.
- [ ] Canary scope is small and avoids double-writing into the same logical backend.
- [ ] CD/GitOps synced the exact commit/revision.
- [ ] If config files changed, reload ran and succeeded.
- [ ] If startup flags changed, rolling restart/HA plan approved.
- [ ] If using Operator, CR is selected and generated config/rules appeared.
- [ ] Alertmanager routing does not silently send test alerts to production on-call.
- [ ] Grafana provisioning path is correct and dashboard UID unchanged.
- [ ] No unintended resource deletions from `prune` or `disableDeletion=false`.
- [ ] Observed long enough relative to `scrape_interval`/`evaluation_interval`/`for` and provision polling.

### 35.5. Verification / Rollback

- [ ] Runtime config API reflects the new intent.
- [ ] `prometheus_config_last_reload_successful=1` on the latest reload.
- [ ] Target count, down count, and service discovery match expected inventory.
- [ ] TSDB head series/append rate show no regression.
- [ ] Recording/alerting rule health and actual query values are correct.
- [ ] Grafana variables/panels display recent data accurately.
- [ ] Alertmanager routing/delivery confirmed and Watchdog active if applicable.
- [ ] Rollout stop conditions and known-good rollback artifact are ready.
- [ ] On rollback, desired Git is also updated/reconciled, not just the live object.
- [ ] Impact on historical TSDB noted without manually deleting data.
- [ ] Change log records SHA, deploy time, owner, tests, incident links, and outcome.

## 36. Review Exercises — With Answers

### Exercise 1. Does "Git merged" equal "Prometheus reloaded"?

*Answer:* No. Git is the desired state; files must be deployed and loaded via reload or Operator reconciliation. Verify via config API, rules API, and reload metrics.

### Exercise 2. Which settings does Prometheus read from startup flags instead of YAML?

*Answer:* Examples include TSDB path/retention and web listen flags. These changes usually require a rollout/restart, not just reloading `prometheus.yml`.

### Exercise 3. What is Prometheus's HTTP reload command?

*Answer:* `POST /-/reload` when `--web.enable-lifecycle` is enabled and the endpoint is secured; `SIGHUP` can also be sent to the process.

### Exercise 4. What happens if a reload uses invalid new YAML?

*Answer:* The change is not applied; the server may continue running the old configuration. Check logs, runtime config, and `prometheus_config_last_reload_successful`.

### Exercise 5. Does `promtool check config` prove Kubernetes targets appeared?

*Answer:* No. It validates configuration, not Kubernetes RBAC/selectors/endpoints. Check discovery/Targets and `up`.

### Exercise 6. What do you use when CI does not mount `/etc/prometheus/rules`?

*Answer:* You can run `promtool check config --syntax-only` for structure followed by `check rules`/`test rules` in the repository, and run full config validation on the rendered release filesystem with exact paths.

### Exercise 7. Does `promtool test rules` verify notifications to PagerDuty?

*Answer:* No. It tests PromQL/alerts on synthetic data; notification delivery must be tested with Alertmanager/staging receivers.

### Exercise 8. What order should a Counter-based ratio rule use?

*Answer:* `rate(counter)` per source before aggregation; for a service ratio, divide total error rates by total all rates.

### Exercise 9. Calculate the cost of changing `scrape_interval` from 30s → 15s for 100,000 series.

*Answer:* Approx samples/s increases from 3,333 to 6,667—nearly double if series count stays constant and scrapes succeed, excluding other overhead.

### Exercise 10. A recording rule is renamed with the same expression; is it a breaking change?

*Answer:* Yes, if dashboards/alerts reference the old metric name. A migration plan is needed, possibly dual-emitting old/new names temporarily.

### Exercise 11. Is changing `severity=critical` to `warning` just a UI change?

*Answer:* No. It can alter routing/receivers/on-call escalation and requires owner approval.

### Exercise 12. Why is `CODEOWNERS` in a repo not enough by itself?

*Answer:* The Git host also needs branch protection/required approvals; teams must exist and owners must understand metric semantics.

### Exercise 13. How does Grafana dashboard `uid` differ from `id`?

*Answer:* UID is a stable identifier used in URLs/provisioning. Numeric `id` is DB-specific and should not be hardcoded across environments.

### Exercise 14. What does `allowUiUpdates: false` mean?

*Answer:* Users cannot directly save edits on provisioned dashboards via the UI; changes must go through provisioning source/Git.

### Exercise 15. Does `allowUiUpdates: true` automatically write UI edits back to Git?

*Answer:* No. UI saves update the DB; file provisioning can later overwrite the DB copy when the source changes.

### Exercise 16. Does a higher `version` in dashboard JSON block provisioning overwrites?

*Answer:* No, per Grafana file provisioning behavior; provisioning can overwrite regardless of lower/higher JSON version.

### Exercise 17. What risk does `disableDeletion: false` carry?

*Answer:* Deleting a dashboard file from the provisioning source can cause Grafana to delete the corresponding dashboard from the DB.

### Exercise 18. How does `updateIntervalSeconds=5` differ from `30`?

*Answer:* ≤10s may rely on filesystem watch events, while >10s uses polling. On mounts that do not emit watch events, 30s polling can be more reliable.

### Exercise 19. A Grafana dashboard still has panels, but shows No Data right after deploy. What to check?

*Answer:* Datasource UID/URL/permissions, recording rule name/labels, query selectors, target/rule health, and data freshness.

### Exercise 20. ServiceMonitor CR exists but generates no targets. What does GitOps Synced mean?

*Answer:* The resource was applied/synced, not that Prometheus CR selectors, Service labels/ports, EndpointSlices, and runtime discovery are correct.

### Exercise 21. What does `ServiceMonitor.endpoints.port` point to?

*Answer:* The Service port name (`Service.spec.ports[].name`), not a numeric port string.

### Exercise 22. A PrometheusRule in `payments` has `team=checkout` metadata but is not picked up. What to check?

*Answer:* Prometheus CR `ruleNamespaceSelector` and `ruleSelector`, Operator-generated rules, then runtime `/api/v1/rules`.

### Exercise 23. Does Argo CD Synced guarantee Prometheus reload success?

*Answer:* No. Controller-level sync and process-level load are two distinct layers.

### Exercise 24. How do Argo CD `prune` and Grafana `disableDeletion` relate to a Git PR deleting a file?

*Answer:* Deleting from desired state can delete runtime Kubernetes resources/dashboards. Review deletions as functional changes, not mere "file cleanup."

### Exercise 25. Canary and primary Prometheus both `remote_write` identical metrics to one tenant. What is the risk?

*Answer:* Duplicate samples/double counting or backend HA dedup conflicts without proper label contracts, ownership, and tenant isolation.

### Exercise 26. Does reverting a Git commit restore TSDB blocks deleted by retention?

*Answer:* No. Rolling back config does not restore deleted historical data; separate backup/restore is required.

### Exercise 27. Does `prometheus_config_last_reload_successful=1` guarantee Git HEAD is running?

*Answer:* No. 1 only indicates the most recent reload succeeded. Compare runtime config, deploy SHA, and reload timestamp.

### Exercise 28. If an external secret was revoked, will reverting to old config referencing that token work?

*Answer:* Not necessarily. Credentials require their own lifecycle/rollback plan; do not reuse revoked secrets.

### Exercise 29. Should a PR validator receive a cluster-admin token to test `kubectl apply`?

*Answer:* No. PR CI should be read-only; production applies belong to a CD controller/approval flow with least privilege.

### Exercise 30. A "last 24h" panel still draws a line 10 minutes after metrics stopped generating; does that prove a healthy rollout?

*Answer:* No. Historical data remains; check recent-window queries, sample timestamp freshness, and external health probes.

### Exercise 31. A new rule alert is Firing, but on-call received nothing. What path to check?

*Answer:* Prometheus → Alertmanager → routing/receiver/contact point/network/inhibition/silences. Firing does not equal delivery.

### Exercise 32. Why can't `absent(...)` replace target inventory?

*Answer:* `absent(up{job="checkout"})` only detects when the entire job has zero series; losing one target among several does not empty the vector.

### Exercise 33. During an incident, can you edit Prometheus config directly?

*Answer:* Yes, if break-glass policy permits, provided it is logged and reconciled back to Git afterward to avoid GitOps overwrites/audit loss.

### Exercise 34. What is the risk of a PR changing a relabel regex from `prod` to `.*prod.*`?

*Answer:* It may match `nonprod/preprod` depending on metadata, scraping out-of-scope targets and increasing cardinality, cost, and data risk.

### Exercise 35. Why test missing/zero traffic alongside the happy path?

*Answer:* PromQL empty vectors, NaN/zero denominators, and alert traffic gates behave differently from full-sample cases and can mask outages.

### Exercise 36. A dashboard change generates a new UID on every deploy—what are the symptoms?

*Answer:* Duplicate dashboards, broken URLs/runbook links, and provisioning updates failing to target the right resource. Keep UIDs stable.

## 37. Interview Questions and Suggested Answers

**1.** What is GitOps in a monitoring stack, and where is the boundary with runtime verification?

*Hint:* Git desired state, controller reconciliation, process reload, and post-deploy query/alert checks.

**2.** Why are `promtool check config`, `check rules`, and `test rules` each needed separately?

*Hint:* Schema, PromQL parsing, semantic expected values/alert timing. None replaces HTTP integration.

**3.** How do you build a dependency graph when changing a `job` label?

*Hint:* Scrape → TSDB → recording rules → alerts → Alertmanager; in parallel, dashboards/datasources and remote write.

**4.** When must a rule and a dashboard be rolled back together?

*Hint:* When a recording metric is renamed or query labels change; consumer and producer must stay compatible.

**5.** With Grafana provisioning, why do UI edits sometimes vanish?

*Hint:* File is source of truth; `allowUiUpdates` may save to DB, but file updates overwrite it regardless of a lower JSON version.

**6.** Why is dashboard UID operationally critical?

*Hint:* Stable URLs, cross-links, provisioning identity, avoiding duplicates.

**7.** Compare ServiceMonitor selectors, Service labels, EndpointSlices, and Prometheus CR selectors.

*Hint:* Four separate selection/ownership layers; sync success does not prove active targets.

**8.** How do you classify a failed Prometheus reload?

*Hint:* Syntax/schema, missing referenced file, mount path, reloader not triggered, generated config, runtime readback.

**9.** Why can adding a canary Prometheus distort SLOs?

*Hint:* Two scrape paths remote-writing to one logical TSDB can double-count; isolation/dedup is required.

**10.** How do you protect PRs from leaking secrets?

*Hint:* Secret refs, scanners, least privilege, rotation upon leak, no plaintext CI logs.

**11.** How does rollback under Argo CD auto-sync differ from manual `kubectl apply`?

*Hint:* Desired Git revision and reconciliation; manual live state can be overwritten.

**12.** If CI is green but a Grafana panel is broken, what additional tests are needed?

*Hint:* Datasource UID availability, query smoke tests, rendered dashboard schema, staging Grafana, recent samples, and user-facing visual review.

## 38. Real-World Decision Scenarios

### 38.1. Case A — A PR Changes Scrape Interval and Memory Spikes

The observability team shortens `scrape_interval` from 30s to 10s for finer granularity without adjusting capacity.

**Signals:** `prometheus_tsdb_head_samples_appended_total` rate nearly triples, WAL/remote queue bandwidth rises, CPU rises. Head series count may stay flat even as sample throughput climbs.

**Resolution:** Compare against baseline, recalculate samples/s and storage/remote-write budgets; consider applying the shorter interval only to jobs that truly need it. If over budget, revert config in Git and reload; do not delete TSDB.

### 38.2. Case B — Rule Rename Causes Dashboard No Data

A PR renames `service:http_requests:rate5m` to `service:http_requests:rate2m` and deletes the old metric immediately. Prometheus rules are healthy, yet many Grafana panels show No Data.

**Resolution:** Inventory consumers, temporarily restore the old name or migrate dashboards/alerts synchronously, verify per-panel; establish a compatibility window before removing the old metric.

### 38.3. Case C — PrometheusRule CR Applied, but Alert Never Appears

Argo CD shows Synced for checkout `PrometheusRule`, but the Prometheus CR `ruleSelector` does not match metadata label `team=checkout`, or `ruleNamespaceSelector` omits the `payments` namespace.

**Resolution:** Check CR selectors, generated rule files, and `/api/v1/rules`. Do not fake visibility by adding a constant `vector(1)` query or altering the Grafana dashboard.

### 38.4. Case D — Alertmanager Route Change Drops Paging

New config has matcher `team="checkouts"`, while Prometheus alerts carry `team="checkout"`. Alerts keep firing in Prometheus, but on-call receives nothing.

**Resolution:** Test routes/matchers against real labels, check silences/receivers/notification delivery, roll back critical routes if needed, and add negative routing tests in staging plus CODEOWNERS.

### 38.5. Case E — Dashboards Vanish After "Cleaning Up" JSON

A PR deletes `grafana/dashboards/checkout-overview.json`, assuming everyone switched to a new dashboard. The provider uses `disableDeletion: false`.

**Resolution:** Restore the file/UID from Git via an approved PR, sync, and verify the dashboard; afterward establish a deprecation policy, soft-delete review, and runbook link inventory.

### 38.6. Case F — GitOps Keeps Overwriting an Emergency Fix

During an incident, an engineer runs `kubectl edit` on a `ServiceMonitor` to fix an endpoint; the target goes UP for a few seconds and then drops DOWN again.

**Resolution:** Inspect Argo CD/Flux desired state and auto-reconciliation; open an emergency PR/revert, or use a time-bounded break-glass suspend flow. Upon incident closure, reconcile Git and audit the manual edit.

## 39. Summary and References

### 39.1. Core Principles

1. **Git declares desired state; runtime determines actual state.** Merging a PR does not mean Prometheus/Grafana loaded the change.
2. Manage **configs**, **recording/alerting rules**, **Alertmanager routing**, and **Grafana dashboards** using apply/verify mechanisms suited to each resource.
3. Keep repository layout, owners, metric names, datasources, and dashboard UIDs stable for auditability and rollback.
4. Prometheus YAML changes typically require **reload**; startup flags/TSDB retention typically require rollout/restart.
5. `promtool check config`/`check rules`/`test rules` address distinct layers; they **do not** prove scraping or notification delivery.
6. When CI lacks production paths mounted, `--syntax-only` validates config structure, but **releases require full validation** on the actual rendered filesystem.
7. Recording rules should have hand-calculated synthetic unit tests; alert `for`, traffic gates, and missing-data cases need dedicated tests.
8. Dashboard JSON should use a stable `uid`; file provisioning can overwrite UI edits regardless of JSON `version`.
9. `allowUiUpdates=false` enforces Git as source of truth; `updateIntervalSeconds>10` uses polling when filesystem watches are unreliable.
10. Deleting Grafana/CR files under delete/prune policies can **delete runtime resources**; review deletions as functional changes.
11. Prometheus Operator has multi-layer selectors; successful CR apply/sync does not prove targets/rules were selected.
12. GitOps auto-sync/self-heal/prune have specific semantics; rollbacks must update the **desired Git revision**, not only live objects.
13. Credentials belong in secret stores, Git holds safe references only, and CI/CD runs with least privilege.
14. Canary/staging must be isolated to avoid double scraping/writing that corrupts data.
15. Post-deploy must verify targets, TSDB samples/series, rule errors, remote freshness, Grafana panels, and notification paths.
16. Config rollback does not fix bad historical data already ingested or deleted by retention; maintain separate annotation/restore plans.
17. Every change needs an owner, PR review, tests, release SHA, drift detection, and a runbook with stop conditions.
18. This document only completes **authoring STEP 4 NEW content**; running actual lab/CI commands and STEP 6 technical Content QA are separate steps.

### 39.2. Official and In-Depth References

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `rule_files`, `remote_write`, runtime reload, and flags.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/healthy`, `/-/ready`, `POST /-/reload`, and `--web.enable-lifecycle`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/config`, `/api/v1/rules`, `/api/v1/targets`.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config --syntax-only`, `check rules`, `test rules`, `check service-discovery`.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): synthetic `input_series`, `promql_expr_test`, and `alert_rule_test`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): `rule_files`, rule group evaluation, and syntax validation.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, labels/annotations, and alert state.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, and histogram functions.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): counter/gauge/histogram semantics.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): queue/backpressure and ingestion cost.
- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/): routing, receivers, repeat/group intervals, and matchers.
- [Grafana — Provision Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/): datasources, dashboards as files, `allowUiUpdates`, `disableDeletion`, `updateIntervalSeconds`.
- [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/): UID, ID, panels, and model structure.
- [Grafana — Dashboard management best practices](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/): dashboard maintainability and consistent queries.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `PrometheusRule`, `ServiceMonitor`, `PodMonitor`, Prometheus/Alertmanager CRs.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): label/selector reconciliation, generated config, and discovery.
- [Argo CD — Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/): auto-sync, prune, self-heal, rollback interactions.
- [Kubernetes — Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/): base/overlays and manifest rendering.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret objects, RBAC, and protecting credentials.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): roles, bindings, and least privilege.
- [OpenGitOps Principles](https://opengitops.dev/): declarative desired state, versioning, agents, and continuous reconciliation.
