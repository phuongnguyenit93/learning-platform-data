# Standardizing Service, Environment, Region, and Owner Labels

When a system runs dozens of applications across multiple environments, regions, and server clusters, the question "which service is failing, where is it failing, and which team must handle it?" needs to be answered directly from metrics. If the same service is tagged `app="checkout"` in one place and `service="checkout-api"` in another, or if production is written variously as `prod`, `production`, and `PRD`, aggregated queries, charts, and alerts will miss or split data unintentionally.

In the **Metric Design** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson establishes a **shared label contract** for service, environment, region, and owner. The contract must hold from instrumentation, scraping, and service discovery/relabeling through PromQL, recording/alerting rules, TSDB, and Grafana. The design must also remain stable enough to control **cardinality** and prevent routing incidents to the wrong on-call team.

After this lesson, you will be able to:

- Choose label names, valid value sets, and authoritative data sources for `service`, `environment`, `region`, and `owner_team`.
- Attach labels at the right layer: **application**, **target discovery/relabeling**, or **external labels**.
- Write PromQL aggregating by service, region, and environment; preserve the labels needed by alerting rules and Alertmanager.
- Audit missing labels, conflicting labels, post-deployment label changes, and resulting series costs.
- Establish a workflow for renaming labels and transferring ownership while preserving observability.

## 1. Why Do We Need a Unified Label Contract?

A Prometheus time series is identified by its metric name and its complete set of label/value pairs. For example:

~~~text
http_requests_total{
  job="checkout-exporter",
  instance="10.20.1.15:8080",
  service="checkout",
  environment="prod",
  region="ap-southeast-1",
  owner_team="payments",
  method="POST",
  route="/orders",
  status="200"
} 12842
~~~

The sample above is wrapped onto multiple lines **solely for readability**. In actual Prometheus exposition format, each sample with its full label set and value is written on **a single line**.

`http_requests_total` is the measured quantity; `method`, `route`, and `status` are request dimensions; the four labels **service/environment/region/owner_team** provide operational context identifying the service, scope, and accountability.

**These are recommended conventions for the system in this lesson**, not four mandatory Prometheus labels. Prometheus does not inherently know that `service` means application name or `owner_team` means on-call team. Meaning comes from the organization's contract and how consistently every metric source enforces it.

| Standard Label | Question Answered | Examples | Authoritative Data Source |
|---|---|---|---|
| `service` | Which logical service is this? | `checkout`, `identity` | Service catalog or stable deployment metadata |
| `environment` | Which deployment lifecycle stage does this data belong to? | `dev`, `staging`, `prod` | Deployment infrastructure, cluster/namespace policy |
| `region` | In which infrastructure region does the workload run? | `ap-southeast-1`, `eu-west-1` | Infrastructure/cloud config or inventory |
| `owner_team` | Which team owns operations? | `payments`, `platform` | Service catalog and ownership registry |

Do not use personal email addresses or the name of the current on-shift engineer as `owner_team` values: on-call engineers rotate constantly, whereas team identity should remain relatively stable. Shift schedules and concrete receivers belong in the alert routing system.

### Three Criteria for a Good Operational Label

1. **Clear meaning:** `service` describes the logical service, not a Pod name in one place and a hostname in another; `region` describes where the workload runs, not a customer market.
2. **Manageable value set:** `environment` takes only prescribed values, never auto-generating `prod-2026-12-06` on every deployment.
3. **Sufficiently stable:** changing versions, Pods, or replicas **must not** change `service` and `owner_team` unless the actual service or owning team changed.

## 2. Defining Canonical Values Before Instrumenting

A shared label dictionary must specify both key names and **value semantics**. The names here use lowercase with underscores for keys and lowercase values; cloud region names may include hyphens.

| Key | Accepted Values in Examples | Do Not Mix With | Selection Rule |
|---|---|---|---|
| `service` | `checkout`, `identity`, `catalog` | `checkout-v2`, `checkout-pod-13` | One stable ID from the service catalog; version/replica should be separate dimensions if needed |
| `environment` | `dev`, `staging`, `prod` | `production`, `prd`, `PROD` | Use a shared enum; normalize other names at ingestion |
| `region` | `ap-southeast-1`, `eu-west-1` | `singapore` mixed with cloud region codes | Use region codes from inventory; for on-prem, establish a stable internal region convention |
| `owner_team` | `payments`, `platform`, `security` | Personal names, email aliases, single-shift names | Use team IDs from a catalog with an explicit handoff process |

If you need to distinguish multiple clusters within the same region, add a centrally managed `cluster` label such as `prod-sg-01`. If you need to distinguish Kubernetes namespaces, add `namespace`. **Do not concatenate cluster, namespace, region, and environment into one hard-to-parse string** like `prod-sg-cluster-a-namespace-payments` that forces dashboards to split strings with regexes.

Organizations sometimes add dimensions like `tenant`, `product`, or `business_unit`. Only add them for concrete query or access-control needs, keep cardinality bounded, and ensure no sensitive data leaks. The goal is **a sufficient label schema**, not stuffing your entire CMDB into every series.

### How Should Missing Values Be Handled?

Never default missing environments to `environment="prod"`: that can leak development metrics into production dashboards or alerts. Similarly, never guess `owner_team="payments"` just because a job name contains the word checkout.

Two valid governance approaches exist depending on requirements:

- **Strict:** targets missing mandatory metadata are excluded from standardized production scrape jobs; enforce via pre-deploy config/metadata validation or intentional `keep` rules.
- **Allow observability while fixing metadata:** assign an explicit value like `owner_team="unassigned"` under a published policy, route alerts to a shared triage team, and file a task to fix the catalog.

Do not mix conventions: if one team leaves the label **absent**, another sets an empty string, and a third uses `unknown`, dashboards and alerts will drop signals. Whichever approach you pick, detect and fix missing metadata at the source.

## 3. Label Sources: Application, Target, External Labels

Labels can be attached at several layers. Picking the right source clarifies ownership:

| Layer | Should Contain | Examples | Key Limitation |
|---|---|---|---|
| **Application instrumentation** | Business measurement dimensions: method, route template, status, operation | `http_requests_total{method="GET",route="/orders"}` | The app does not necessarily know its region/cluster or ownership |
| **Service discovery / target labels** | Operational metadata from infrastructure: service, environment, region, owner_team, cluster | `service="checkout"` from Pod label; `region` from cluster | Must ensure metadata stays accurate and stable when targets change |
| **Target `relabel_configs`** | Normalize discovery labels, keep/drop targets, set exposed labels | Map `__meta_*` to `service` | Runs **before scraping** and governs the target set and target labels |
| **`metric_relabel_configs`** | Filter or modify sample labels **before TSDB write** | Drop overly expensive series, strip unneeded labels | Incurs per-sample cost; does not apply to certain auto-generated series such as `up` |
| **`global.external_labels`** | Identify the Prometheus source when sending to external systems or emitting alerts | `cluster`, `prometheus_replica` | Must not be assumed to appear in local PromQL queries |

Target flow diagram:

~~~mermaid
flowchart LR
    SD["Service discovery<br/>targets and __meta_*"] --> REL["Target relabeling<br/>service/environment/region/owner_team"]
    REL --> SCR["Prometheus scrape<br/>GET /metrics"]
    APP["Application / exporter<br/>method/route/status"] --> SCR
    SCR --> MREL["Metric relabeling<br/>pre-ingestion"]
    MREL --> TSDB["TSDB<br/>series + labels"]
    TSDB --> PROMQL["PromQL / Recording rules<br/>Alerting rules"]
    PROMQL --> GRAF["Grafana dashboards"]
    PROMQL --> AM["Alertmanager<br/>route by owner_team"]
~~~

Labels starting with `__meta_` are temporary metadata produced by service discovery. After target relabeling, internal labels starting with `__` are stripped unless mapped to regular labels. Consequently, querying `up{__meta_kubernetes_namespace="payments"}` is not a reliable way to filter ingested results; map needed metadata to `namespace` or your standardized label.

### Conflict Resolution When Two Sources Emit the Same Key

By default, `honor_labels: false` prioritizes Prometheus-managed target labels if they collide with an identically named label sent by the exporter. The exporter's label may be renamed to `exported_<label_name>`. Setting `honor_labels: true` reverses precedence; that option is normally reserved for special cases such as federation or Pushgateway.

If a metric gets `service="checkout"` from target config while the exporter emits `service="payment"`, do not silence an alert and walk away. Identify the **source of truth** and fix the wrong metadata. Never toggle `honor_labels` casually to hide conflicts, as doing so can alter how `job`, `instance`, and other operational labels behave.

## 4. Basic Example: Adding Labels in Static Scrape Configs

For two instances of the checkout service, an illustrative `prometheus.yml` looks like:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: checkout-exporter
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          service: checkout
          environment: prod
          region: ap-southeast-1
          owner_team: payments
~~~

Prometheus scrapes each target, attaches `job` and `instance` (unless overridden by config), plus the four declared labels. Example:

~~~text
up{
  job="checkout-exporter",
  instance="checkout-1:8080",
  service="checkout",
  environment="prod",
  region="ap-southeast-1",
  owner_team="payments"
} 1
~~~

Hostnames here are illustrative; they must resolve and be reachable from the Prometheus process. Both targets here share **the same region and environment**. If you group targets from two different regions into one `static_configs` block sharing one `region`, you will mislabel part of your data; split groups by region or supply per-target metadata.

**`job` differs from `service`:** `job_name` identifies a scrape configuration group. You might have `job="checkout-app"` and `job="checkout-sidecar"` both belonging to `service="checkout"`, or one shared exporter serving multiple applications. Never treat `job` as the logical service name by default.

## 5. When Using Kubernetes Service Discovery

Kubernetes supplies Pod metadata that Prometheus can turn into labels. With `kubernetes_sd_configs` using `role: pod`, typical metadata labels look like:

| Temporary Discovery Label | Kubernetes Source | Recommended Target Label |
|---|---|---|
| `__meta_kubernetes_pod_label_app` | Pod label `app` | `service` |
| `__meta_kubernetes_pod_label_environment` | Pod label `environment` | `environment` |
| `__meta_kubernetes_pod_label_owner_team` | Pod label `owner_team` | `owner_team` |
| `__meta_kubernetes_namespace` | Pod's namespace | `namespace` |
| Cluster/inventory config | Region where this Prometheus/job runs | `region` |

Example **label mapping snippet** in a Kubernetes scrape configuration:

~~~yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      # Keep only Pods annotated for scraping.
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: "true"

      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: service
      - source_labels: [__meta_kubernetes_pod_label_environment]
        target_label: environment
      - source_labels: [__meta_kubernetes_pod_label_owner_team]
        target_label: owner_team
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      # Valid only when every target in this job runs in the same region.
      - target_label: region
        replacement: ap-southeast-1
~~~

This snippet assumes Pods carry `app`, `environment`, `owner_team` labels and the `prometheus.io/scrape: "true"` annotation. They **do not exist automatically** in every cluster; adapt them to your actual Kubernetes conventions. Dots and hyphens in Kubernetes label names are normalized to underscores in Prometheus `__meta_*` metadata names.

This is an **illustrative label-mapping example**, not a complete production scrape configuration: `role: pod` can discover multiple containers/ports per Pod. In real deployments, control ports, paths, annotations, TLS, Kubernetes RBAC permissions, and which labels are inherited. If an exporter serves `/metrics` only on a specific port, filter or rewrite `__address__` appropriately.

### Value Normalization and Mandatory Validation

A policy may require `environment` to be strictly `dev|staging|prod`. Target relabeling can **drop non-compliant targets** in a strictly enforced scrape job:

~~~yaml
# Add to relabel_configs after the environment label has been created.
- source_labels: [environment]
  action: keep
  regex: "dev|staging|prod"
~~~

The `keep` action **removes targets from scraping** whenever the value is missing or fails to match. Only enforce this when you have dashboards/checks catching dropped targets; otherwise a metadata typo can make an entire application vanish silently from monitoring.

If legacy values like `production` must map to `prod`, define the conversion rule explicitly in deployment manifests or target relabeling and verify the result under **Status → Service Discovery** and **Status → Targets**. Pick one place to apply the rule rather than letting each app transform names differently.

## 6. External Labels Do Not Replace Target Labels in Local PromQL

In multi-Prometheus architectures, you can identify the source server in the global block:

~~~yaml
global:
  external_labels:
    cluster: prod-sg-01
    prometheus_replica: prometheus-a
~~~

`external_labels` typically appear on data forwarded to external systems (e.g., via remote write or federation) and on outbound alerts **when the series/alert does not already carry that key**. They are helpful for distinguishing source Prometheus replicas and clusters downstream.

A common trap: setting `external_labels: {region: ap-southeast-1}` **does not guarantee** that local PromQL queries such as `up{region="ap-southeast-1"}` will find that label on series in the local TSDB. If you need to filter, aggregate, or write recording rules **on the local Prometheus** by `region`, attach `region` via **target labels** (or the appropriate ingestion stage) before storage.

With multiple Prometheus replicas, `prometheus_replica` can differ to trace provenance. When two replicas send identical alerts to Alertmanager, differing replica labels can affect grouping/deduplication; configure `alert_relabel_configs` and HA label schemes to match your alerting pipeline. Do not blindly strip every `replica` label from metrics, as you may need it to check individual server health.

## 7. PromQL: How Standardized Labels Support Queries

Suppose applications export `http_requests_total` with `status` plus target labels attached by Prometheus under the contract.

### 7.1. Request Rate by Service, Environment, and Region

~~~promql
sum by (service, environment, region) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Each result element reports requests/second for **one service in one production region**. If `region` is missing on a target, that data gets aggregated into a label-less bucket and becomes hard to compare with properly identified regions.

To drill down by route for one service:

~~~promql
sum by (region, route) (
  rate(http_requests_total{
    service="checkout",
    environment="prod"
  }[5m])
)
~~~

Summing by `route` only works properly if all instances emit **route templates** like `/orders/{id}` rather than per-request IDs.

### 7.2. 5xx Error Ratio Across Standard Scopes

~~~promql
sum by (service, environment, region) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (service, environment, region) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Numerator and denominator must share **the same label scope and time window**. If different services' histograms, counters, or metrics use inconsistent request-counting definitions, the aggregation will still run yet lose business meaning.

When no 5xx series exist in scope, the numerator can be empty and the result empty too; distinguish **"no error series"** from **"error rate is 0"**, and verify the denominator has traffic and targets are scraping cleanly. Never force every missing-data condition to `0` before understanding why it is missing.

### 7.3. Owner Label for Reporting

~~~promql
sum by (owner_team, service, environment) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

This query groups requests/second by accountable team. However, `owner_team` is only trustworthy when sourced from a controlled catalog or metadata pipeline; if its value changed daily with on-call rotations, every change would spawn new series, fracture graphs, and increase TSDB churn.

## 8. Using Labels in Alerting Rules and Alertmanager

Alerting rules in Prometheus decide **when an incident occurs**; Alertmanager decides **who gets notified**. To route by owning team, generated alerts must **preserve the `owner_team` label** or attach it from an authoritative source.

Example alert firing when a service's HTTP 5xx ratio exceeds 5% for at least 10 minutes while throughput exceeds 1 request/second:

~~~yaml
groups:
  - name: service-errors
    interval: 30s
    rules:
      - alert: ServiceHigh5xxRatio
        expr: |
          (
            sum by (service, environment, region, owner_team) (
              rate(http_requests_total{
                environment="prod",status=~"5.."
              }[5m])
            )
            /
            sum by (service, environment, region, owner_team) (
              rate(http_requests_total{environment="prod"}[5m])
            )
          ) > 0.05
          and on (service, environment, region, owner_team)
          sum by (service, environment, region, owner_team) (
            rate(http_requests_total{environment="prod"}[5m])
          ) > 1
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High HTTP 5xx ratio on {{ $labels.service }}"
          description: "Environment {{ $labels.environment }}, region {{ $labels.region }}."
~~~

Here, `sum by (..., owner_team)` preserves ownership in the **alert instance**. If changed to `sum by (service)`, `environment`, `region`, and `owner_team` vanish from the output; Alertmanager cannot reconstruct them once aggregated away.

For multi-replica services, **all replicas of the same service and scope should share the exact same `owner_team`**. If two replicas carry different values, `sum by (owner_team)` splits them into two alerts, risking misrouting or duplicate notifications.

Illustrative routing branch in `alertmanager.yml`:

~~~yaml
route:
  receiver: triage
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: payments-oncall
      matchers:
        - owner_team="payments"
        - environment="prod"
receivers:
  - name: triage
    webhook_configs:
      - url: https://notify.example.test/triage
  - name: payments-oncall
    webhook_configs:
      - url: https://notify.example.test/payments
~~~

The two `example.test` URLs are **illustrative only**, not usable receivers. In real deployments, replace them with securely managed endpoints and test credentials and connectivity from Alertmanager.

The default `triage` route catches alerts missing ownership or lacking a dedicated route; never drop alerts silently when `owner_team` is empty. Multi-team systems should structure their routing tree from the unified catalog while checking interactions with `group_by`, silences, and inhibitions.

## 9. Grafana: Dashboard Variables and Query Scoping

When all metrics share the same label schema, a dashboard can define **service**, **environment**, and **region** variables reused across latency, error, saturation, and availability panels.

Example query for a requests/second panel:

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    service=~"$service",
    environment=~"$environment",
    region=~"$region"
  }[5m])
)
~~~

The `$service`, `$environment`, and `$region` tokens are **Grafana-interpolated variables**, not standalone PromQL you can paste verbatim into Prometheus's expression browser. In Grafana, regex interpolation and "All"/multi-value selections must match the variable configuration. For single-value variables, `=` can be used instead of `=~`.

When building dashboards:

- Explicitly filter production so staging traffic is never accidentally summed into production.
- Ensure region dropdowns reflect ingested labels, not merely external labels from another layer.
- Keep `service` in `sum by` when panels need per-service breakdown; drop it only when a system-wide total is truly intended.
- Account for old and new label names during migrations to avoid "No data" panels when a user selects `environment="prod"` while a metric still carries `env="production"`.
- Enforce data permissions if a single data source holds multiple customer groups or sensitive environments: **Grafana variables are not access controls**; enforce authorization at the data source and infrastructure layers.

## 10. Cardinality: How Expensive Can a Shared Label Set Become?

Every combination of **metric name + label key/value pairs** creates a distinct series in the TSDB. For a counter `http_requests_total`, assuming all dimensions are independent and occur:

~~~text
8 services × 3 environments × 2 regions × 4 instances × 5 statuses
= 960 series (before adding route/method)
~~~

This is a **hypothetical upper bound**, not a guaranteed existing count. Real dimensions are rarely independent: one instance runs in only one region/environment, and one service normally has one owner at a time. Therefore **do not mechanically multiply by the number of `owner_team` values** when ownership maps one-to-one with service.

Still, the same label schema can attach to thousands of metrics and multi-bucket histograms. Even one histogram with 8 finite boundaries can produce **11 series per label combination** (`8 buckets`, `+Inf`, `_sum`, `_count`), multiplying costs quickly.

| Practice | Impact on Cost / Reliability |
|---|---|
| `service` is a stable ID from catalog | Value count matches service count, easily controlled |
| `environment` has only dev/staging/prod | Small set, easy to filter and aggregate |
| `region` is a stable infrastructure code | Useful for regional incident analysis |
| `owner_team` is a team ID | Changes rarely; supports routing |
| `owner_team` is the on-shift individual | Creates churn, privacy exposure, misrouting |
| `service` embeds version, Pod UID, or deploy hash | Series change constantly after rollouts, breaking historical continuity |
| `request_id` or `user_id` labels | Cardinality approaches request/user count; unsuitable for metrics |

**Do not drop a label simply because it increases series count.** `environment` or `region` may be essential to avoid mixing data and alerts. The goal is removing **unbounded or operationally useless dimensions**, while keeping the core dimensions specified by the contract.

## 11. Diagnosing Missing and Inconsistent Labels

### 11.1. Inspecting Which Labels a Target Currently Has

~~~promql
up{job="checkout-exporter"}
~~~

Check Prometheus's table view to verify `service`, `environment`, `region`, and `owner_team`. Check for missing or empty labels using an empty-string matcher:

~~~promql
# Targets in job checkout-exporter with missing or empty service label.
up{job="checkout-exporter",service=""}

# Targets in this job with missing or empty owner_team.
up{job="checkout-exporter",owner_team=""}
~~~

In PromQL, `label=""` also matches series **lacking that label**, because an absent label evaluates like an empty string during matching. Use these queries for targets still being scraped, even when `up=0`; however, targets **dropped completely** by `relabel_configs` will have no `up` series to inspect.

### 11.2. Spotting Inconsistent Environment Names

~~~promql
count by (environment) (
  up{job="checkout-exporter"}
)
~~~

If both `prod` and `production` appear, metadata or mappings are inconsistent. Counting targets by `service`, `region`, and `owner_team` checks distribution:

~~~promql
count by (service, region, owner_team) (
  up{job="checkout-exporter"}
)
~~~

This counts **active `up` series for existing targets**, including targets failing scrapes (`up=0`); it is not a request count or application version count. If a `job` scrapes multiple endpoints on one Pod, target count may also differ from Pod count.

### 11.3. Checking in the UI and Config

| Symptom | Where to Check | Remediation |
|---|---|---|
| `up` exists but `service` is missing | Target labels, service discovery source, and relabeling | Check Pod label key/source label and mapping rules |
| Both `environment="prod"` and `environment="production"` exist | Output of `count by (environment)(up)` | Standardize on one enum at the deployment source |
| `region` wrong after moving target to another cluster | Static config, cluster inventory, or region relabel rule | Do not hardcode one region across a multi-region job |
| `owner_team` differs across replicas | Service catalog, per-replica target labels | Unify ownership by service and scope |
| Local PromQL cannot filter by `region` | Check `external_labels` vs. target labels | Attach region at ingestion for local queries |
| Target vanishes entirely from Targets page | Service Discovery, `keep/drop` rules | Verify required metadata; avoid accidental drops |
| `exported_service` label appears | Label collision between exporter and target | Check `honor_labels` and authoritative source |
| Alerts route to default fallback receiver | Alert labels, rule `sum by`, Alertmanager routing | Preserve or attach ownership reliably |
| Series jump sharply after deploy | Instance/pod/version labels, combinations, histogram buckets | Strip dynamic labels, normalize metadata, monitor series churn |

In operations, compare a target in **Status → Service Discovery** (pre-relabel metadata) against **Status → Targets** (post-relabel labels), and then query via PromQL to verify what was actually ingested. Those are three distinct views and should not be conflated.

## 12. Migrating from Legacy Labels to Standardized Labels

Suppose a system currently has:

~~~text
api_requests_total{app="checkout",env="production",zone="sg-a",team="pay"}
~~~

Target schema:

~~~text
api_requests_total{
  service="checkout",
  environment="prod",
  region="ap-southeast-1",
  owner_team="payments"
}
~~~

Verify each step of the migration order:

1. **Inventory label usage.** Find old labels in PromQL, recording rules, alerting rules, Alertmanager matchers, Grafana variables, and remote-write consumers.
2. **Lock the mapping dictionary.** For example, `app → service`, `env=production → environment=prod`. Note that `zone="sg-a"` is an **availability zone** and must not be assumed to equal `region` without an official mapping table. `team="pay"` should also be verified against the catalog before becoming `owner_team="payments"`.
3. **Update sources and relabeling.** Prefer rolling out once at the metadata/infrastructure layer, keeping names uniform across replicas. Verify newly scraped series.
4. **Update consumers.** Migrate dashboards, rules, and routes to the standardized labels; compare series groupings and alert counts before/after. Take special care not to aggregate old and new labels as two independent groups.
5. **Close the transition window.** Old data remains in the TSDB until retention expires; check historical graphs and compatibility queries before removing all fallbacks.

If old and new labels must coexist briefly, time-box the transition, budget the extra cost, and **do not assume adding a key is free**: changing the label set alters series identity, creating parallel history during rollout. Never drop distinguishing labels post-ingestion if doing so merges two distinct series into one colliding identity.

## 13. Organizational Label Governance Workflow

To keep the contract intact long-term, divide responsibilities and audit regularly:

| Role | Responsibility |
|---|---|
| Application teams | Instrument meaningful metrics, keep business labels/cardinality reasonable, follow service IDs |
| Platform/observability team | Configure discovery, relabeling, region/cluster inventory, and validate standard labels |
| Service owners | Maintain `owner_team` in the service catalog; confirm alert recipients on handoff |
| SRE/on-call team | Ensure alerting rules preserve required labels and Alertmanager routes to the right team |
| Dashboard owners | Build variables and queries on standard labels, isolate prod/staging, avoid misleading charts |

Checks to include in deployment pipelines:

- `service` belongs to the registered service catalog.
- `environment` belongs to the approved enum; `region` belongs to actual region inventory.
- `owner_team` exists in the service catalog and has an active route or operational fallback.
- All replicas in the same scope share identical logical labels; differing `instance` or `pod` labels are normal.
- No request IDs, emails, user IDs, or unbounded custom strings exist in labels.
- Transfers of team ownership or region are reflected in discovery/relabeling and verified end-to-end from PromQL to Alertmanager.

**A note on staleness:** when a label value changes, Prometheus treats the new combination as a new series; the old series remains in history until retention expires. If a chart uses range vectors or differing aggregations, it may render the transition differently from an instant query. Avoid explaining a missing series after deploy as "zero requests" when the real cause is a label change.

## 14. End-to-End Verification Practice

Practice in a test environment with an exporter exposing `http_requests_total` and two targets for the checkout service.

**Step 1 — Attach target labels.** Use the static scrape configuration from Section 4; check **Status → Targets** to confirm both targets show `service="checkout"`, `environment="prod"`, `region="ap-southeast-1"`, and `owner_team="payments"`.

**Step 2 — Compare raw and aggregated queries.** In Prometheus, run:

~~~promql
up{service="checkout",environment="prod"}

sum by (service, environment, region) (
  rate(http_requests_total{service="checkout"}[5m])
)

count by (service, environment, region, owner_team) (
  up{service="checkout"}
)
~~~

The first query inspects individual target status; the second aggregates request rate; the third counts targets by operational labels. They answer **three different questions**.

**Step 3 — Simulate metadata drift.** In a test config copy, change `environment: prod` to `environment: production` on just one target. Watch `count by (environment)(up)` split into two groups. Restore the standard value and confirm queries unify after the next scrape.

**Step 4 — Test missing labels.** Remove `owner_team` from one test target; run `up{service="checkout",owner_team=""}` to detect it. Check alert labels if an alerting rule aggregates by owner.

**Step 5 — Test routing.** Trigger controlled HTTP 5xx events, inspect alert labels in Prometheus, and verify Alertmanager routes to `payments` when `environment="prod"`. When ownership is missing, confirm `triage` receives the alert rather than silently dropping it. Example URLs in the lesson must be replaced with working receivers in your test environment.

**Step 6 — Test dashboards.** Create Grafana variables backed by standard labels, select service checkout, environment prod, and region ap-southeast-1; compare panels against identical PromQL over the same window in Prometheus. Verify staging traffic is excluded from production.

To validate configuration and rule syntax where the binaries are installed:

~~~bash
promtool check config prometheus.yml
promtool check rules service-errors.yml
amtool check-config alertmanager.yml
~~~

These commands check **syntax**, not that live label data is accurate or notifications actually arrive; confirm those through targets, queries, alerts, and receivers.

### Self-Assessment Questions

1. **Why do we need both `job` and `service`?** `job` is a scrape configuration group; `service` is the logical application identity, which can span multiple jobs/exporters.
2. **Is `external_labels.region` enough for local queries like `up{region="..."}`?** No; local TSDB queries require the label to be attached to series before storage.
3. **Is setting `owner_team` to today's on-call engineer's name a good idea?** No; the label should represent a stable team, while shift schedules live in the notification system.
4. **Should missing `environment` automatically default to `prod`?** No; doing so misattributes scope and makes alerts unreliable.
5. **Why might an alert lose its owner label?** An aggregation like `sum by (service)` stripped that label from the result; preserve labels required for routing or attach them from an authoritative source.
6. **Are region and availability zone interchangeable?** No; zones are subdivisions of regions on many platforms, so maintain an inventory mapping table if needed.

## 15. Official References

- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): label conventions, consistency, and high-cardinality risks.
- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `relabel_configs`, `metric_relabel_configs`, `external_labels`, and Kubernetes service discovery.
- [Prometheus – Data model](https://prometheus.io/docs/concepts/data_model/): series identity by metric name and label set.
- [Prometheus – Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): how labels are preserved or dropped during aggregation, comparison, and vector matching.
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alerting rule labels and annotations.
- [Alertmanager – Configuration](https://prometheus.io/docs/alerting/latest/configuration/): routing trees, matchers, grouping, and receivers.

A solid operational label set must answer **which service, in which environment and region, owned by which team**, consistently across every target, recording rule, alert, and dashboard. Define a contract backed by trusted metadata sources, attach labels at the right layer, verify labels after ingestion, and treat label changes as data contract changes. Only then can PromQL, Grafana, and Alertmanager aggregate and route incidents reliably without uncontrolled cardinality growth.
