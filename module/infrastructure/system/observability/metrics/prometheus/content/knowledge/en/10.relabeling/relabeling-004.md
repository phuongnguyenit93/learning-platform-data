# Keeping or Dropping Targets with keep and drop

A Prometheus instance using service discovery can discover hundreds of addresses, yet not every address should be scraped. Some targets belong to test environments, some do not expose metrics, and some are already monitored by another collector. Scraping everything easily increases network traffic, TSDB series count, cardinality, remote write costs, and false alerts. **Target relabeling** lets you decide whether to **keep** or **drop** a target before sending an HTTP request using the two actions `keep` and `drop`.

This lesson belongs to the **Relabeling** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. Along the Prometheus operational path from discovery, scraping, label design, and PromQL to recording/alerting rules and Grafana, this decision sits **before ingestion**: if a target is dropped at this step, Prometheus **does not scrape that target**, so there are no new samples from it to store in the TSDB or send via remote write.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain accurately how `keep` and `drop` decide whether a target survives or is discarded.
2. Write `relabel_configs` to filter by static configuration labels, Kubernetes discovery labels, and the internal `__address__` label.
3. Understand `source_labels`, `separator`, doubly anchored RE2 regexes, empty values for missing labels, and rule execution order.
4. Distinguish **target-level** `keep`/`drop` from **sample-level** filtering in `metric_relabel_configs` and `write_relabel_configs`, as well as `labelkeep`/`labeldrop`.
5. Verify kept/dropped targets via the Service Discovery UI, Targets UI, HTTP API, and `up`; understand why a dropped target **does not equate to `up=0`**.
6. Apply configurations safely, avoiding accidentally dropping all targets or breaking dashboards, SLOs, and alerts.

## 2. Where do keep and drop sit in the pipeline?

```mermaid
flowchart LR
    SD["Service discovery<br/>or static_configs"] --> L["Target label set<br/>__meta_*, __address__, job"]
    L --> R{"relabel_configs<br/>keep / drop"}
    R -->|"Keep"| S["HTTP scrape /metrics"]
    R -->|"Drop"| X["Do not scrape target"]
    S --> MR["metric_relabel_configs"]
    MR --> T["TSDB / PromQL / Rules"]
    T --> RW["remote_write<br/>write_relabel_configs"]
```

`relabel_configs` is applied after Prometheus discovers a target and **before starting the scrape**. Rules are evaluated sequentially in declared order:

- `action: keep`: **keeps** the object only if the string built from `source_labels` **matches** `regex`; otherwise **drops** it.
- `action: drop`: **drops** the object if that string **matches** `regex`; otherwise **keeps it for further processing**.
- Once a rule drops a target, subsequent rules **cannot rescue that target**.
- For surviving targets, Prometheus completes the remaining relabel steps, normalizes internal labels, and schedules scraping.

| Source string vs `regex` | `action: keep` | `action: drop` |
|---|---|---|
| Matches | Keep, proceed to next rule | **Drop** target |
| Does not match | **Drop** target | Keep, proceed to next rule |

These two actions do not modify label values. If you need to change `__address__`, `job`, or an environment label, use `replace` (or an appropriate transformation action) in a separate relabel step.

## 3. Rule structure and how conditions are evaluated

A typical configuration:

```yaml
relabel_configs:
  - action: keep
    source_labels: [environment]
    regex: "production"
```

How Prometheus processes it:

1. Fetches the value of `environment` in the **target's label set currently being processed**.
2. If absent, uses the empty string `""` as that label's value.
3. Matches the resulting string against the RE2 expression in `regex`.
4. The `keep` rule retains the target if it **matches**, and drops it if it **does not match**.

Example:

| Target | `environment` | Matches `production`? | Result |
|---|---|---|---|
| `api-prod-1:9100` | `production` | Yes | Keep |
| `api-prod-2:9100` | `production` | Yes | Keep |
| `api-stg:9100` | `staging` | No | Drop |
| `api-unknown:9100` | Label missing | No, source string is `""` | Drop |

With `action: drop` and the same `production` regex, the result is **inverted**: the two production targets are dropped; staging and the missing-label target are kept.

### 3.1. Relevant configuration fields

| Field | Effect | Default / note |
|---|---|---|
| `action` | Operation type, e.g., `keep` or `drop` | Defaults to `replace`, so **always specify `action`** when filtering |
| `source_labels` | List of input labels, in exact order | Non-existent labels take empty string values |
| `separator` | Character joining multiple `source_labels` values | Defaults to `;` |
| `regex` | RE2 pattern matched against the joined string | Defaults to `(.*)`; for keep/drop **you must set a meaningful regex** |
| `target_label` | Destination label to write for `replace`, `hashmod`, etc. | **Not needed** for `keep`/`drop` |
| `replacement` | Replacement value for label-writing actions | Has no effect on keep/drop decisions |

In YAML files, use `regex: "true"` or `regex: 'production|staging'`. Single/double quotes here are YAML syntax, not part of the regex content. If the regex contains backslashes, mind YAML escaping: single quotes are usually more convenient when expressions contain backslashes.

### 3.2. Regexes are anchored at both ends

Prometheus uses RE2 and **automatically anchors regexes at the start and end of the string**. For example with `source_labels: [environment]`:

| Regex | `production` | `production-east` | `preproduction` |
|---|---|---|---|
| `production` | Match | No | No |
| `production.*` | Match | Match | No |
| `.*production.*` | Match | Match | Match |
| `production|staging` | Match | No | No |

If you want values **containing** a substring, use `.*production.*`. However, in environment filters, partial matching can **accidentally keep** `preproduction`. Prefer **exact-match** regexes for standardized labels, such as `production` or `production|staging`.

Not all PCRE syntax exists in RE2: do not use PCRE-style lookarounds or backreferences expecting Prometheus to understand them. Use simple, clear regexes and test against real target data.

### 3.3. Missing labels and regexes matching empty strings

Suppose discovery does not provide a `prometheus_scrape` label for a target:

```yaml
# Wrong relative to intent if the goal is to scrape only targets with the label:
relabel_configs:
  - action: keep
    source_labels: [prometheus_scrape]
    regex: ".*"
```

Because `.*` matches **the empty string too**, targets **missing the label** are still kept. If the goal is to scrape only targets that explicitly opt in, use:

```yaml
relabel_configs:
  - action: keep
    source_labels: [prometheus_scrape]
    regex: "true"
```

Then only the exact value `true` is kept; `false`, missing label, `True`, or `yes` are dropped. You can use `.+` to check for a **non-empty** label, though it **does not validate** whether the value itself is valid.

## 4. Practice with static_configs: keeping only the production environment

A **standalone** `prometheus.yml` file that can be validated with `promtool`:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-prod-1:9100", "checkout-prod-2:9100"]
        labels:
          environment: production
          team: payments

      - targets: ["checkout-stg:9100"]
        labels:
          environment: staging
          team: payments

      - targets: ["checkout-dev:9100"]
        labels:
          environment: development
          team: payments

    relabel_configs:
      - action: keep
        source_labels: [environment]
        regex: "production"
```

Result after target relabeling:

| Target | Label | Keep/drop |
|---|---|---|
| `checkout-prod-1:9100` | `environment=production` | **Kept**, Prometheus scrapes |
| `checkout-prod-2:9100` | `environment=production` | **Kept**, Prometheus scrapes |
| `checkout-stg:9100` | `environment=staging` | **Dropped**, not scraped |
| `checkout-dev:9100` | `environment=development` | **Dropped**, not scraped |

If DNS, networking, or the exporter does not exist in the lab, production targets **are kept** but may appear `DOWN` because scraping fails. **Keeping a target ≠ guaranteeing a successful scrape.**

You do not have to delete staging/development from `static_configs` to filter: you can declare them together and use `keep`. However, if a static list is very small, splitting jobs or declaring only needed targets is sometimes simpler. Filtering in target relabeling is particularly valuable when the list comes from **dynamic service discovery**.

## 5. Using drop to exclude unwanted targets

When most targets are allowed to be scraped and only a few should be excluded, `drop` expresses the rule more concisely than a complex `keep` list.

Example: **drop targets under maintenance**, while still keeping targets without a maintenance label:

```yaml
scrape_configs:
  - job_name: node
    static_configs:
      - targets: ["node-1:9100"]
        labels:
          maintenance: "false"
      - targets: ["node-2:9100"]
        labels:
          maintenance: "true"
      - targets: ["node-3:9100"]

    relabel_configs:
      - action: drop
        source_labels: [maintenance]
        regex: "true"
```

`node-2` is dropped; `node-1` and `node-3` are still scraped if reachable. However, this is **an example following a defined operational policy**. Do not automatically drop all nodes under maintenance in production if on-call teams still need monitoring: sometimes monitoring is most critical during system changes.

An example dropping **two test environments**:

```yaml
relabel_configs:
  - action: drop
    source_labels: [environment]
    regex: "sandbox|development"
```

Because the regex is anchored at both ends, `development-eu` does not match this pattern. If naming conventions truly include regional suffixes, expand the regex intentionally like `development(-[a-z0-9]+)?|sandbox(-[a-z0-9]+)?`, then test whether it keeps/drops the exact values in use.

## 6. Combining keep and drop: multiple ordered conditions

A filter often needs to **keep the production environment**, then **drop targets of an excluded group**, and then **drop targets under maintenance**.

```yaml
relabel_configs:
  - action: keep
    source_labels: [environment]
    regex: "production"

  - action: keep
    source_labels: [team]
    regex: "payments|checkout"

  - action: drop
    source_labels: [maintenance]
    regex: "true"
```

Read in order:

1. Non-production targets are dropped immediately.
2. Among remaining targets, keep only teams `payments` or `checkout`.
3. Among remaining targets, drop targets with `maintenance=true`.

| Target | `environment` | `team` | `maintenance` | Result |
|---|---|---|---|---|
| A | production | payments | false | Keep |
| B | production | checkout | true | Dropped at rule 3 |
| C | staging | payments | false | Dropped at rule 1 |
| D | production | search | false | Dropped at rule 2 |
| E | production | payments | missing | Keep |

Here consecutive `keep` rules act like an **AND** condition: targets must pass **all** keep filters. `drop` rules act as **exclusion conditions**: matching a single drop rule removes the target. Placing a `replace` rule before `keep` can change the data seen by `keep`; always determine the label string **at the exact position of the rule**.

### 6.1. Combining multiple labels with separator

You can require **a specific combination**:

```yaml
relabel_configs:
  - action: keep
    source_labels: [environment, service]
    separator: ";"
    regex: "production;checkout"
```

Prometheus takes the values in order `[environment, service]` and joins them into `production;checkout`. Reversing `source_labels` yields `checkout;production` and will not match the old regex.

| `environment` | `service` | Joined string | Result |
|---|---|---|---|
| production | checkout | `production;checkout` | Keep |
| production | catalog | `production;catalog` | Drop |
| staging | checkout | `staging;checkout` | Drop |
| *Missing* | checkout | `;checkout` | Drop |
| production | *Missing* | `production;` | Drop |

If you need **multiple valid combinations**, group the regex clearly:

```yaml
relabel_configs:
  - action: keep
    source_labels: [environment, service]
    separator: ";"
    regex: "(production;checkout|staging;checkout)"
```

Avoid expressions like `production|checkout` on the joined string: because the regex is anchored at both ends, that expression matches only **the entire string** being `production` or `checkout`, not the combination `production;checkout`.

## 7. Filtering targets discovered from Kubernetes

Kubernetes service discovery can generate many targets from Pods, Services, or Endpoints/EndpointSlices. Internal `__meta_kubernetes_*` labels provide metadata to decide **which targets get scraped**.

Suppose Pods use the annotation `prometheus.io/scrape: "true"` and containers have a port named `metrics`. You can use:

```yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      - action: keep
        source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"

      - action: keep
        source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: "metrics"

      - action: drop
        source_labels: [__meta_kubernetes_namespace]
        regex: "sandbox|load-test"

      - action: replace
        source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
```

**Step-by-step explanation:**

1. The first rule allows only targets from Pods with the annotation per the example's policy.
2. The second rule keeps only ports named `metrics` to avoid accidentally scraping application or healthcheck ports.
3. The third rule excludes two namespaces per the assumed policy.
4. The final rule copies the namespace into the **regular `namespace` label** on scraped samples.

**Deployment note:** this is not a default policy of Kubernetes or Prometheus. The annotation name `prometheus.io/scrape` must **actually be used by the organization**, and Kubernetes RBAC/service account permissions must allow Prometheus to discover Pods. If an application does not declare a port named `metrics`, the second rule will drop it; adjust to match your actual topology rather than keeping rules out of habit.

`__meta_kubernetes_*` labels are provided **during the target relabeling stage** and do not appear as-is on time series after scraping. To use them in Grafana/PromQL, copy their values to regular labels before they are stripped. Do not use `__meta_kubernetes_pod_annotation_...` labels in `metric_relabel_configs` expecting Prometheus to still retain discovery values.

### 7.1. Why prefer filtering by intentional metadata?

Avoid relying on `__address__` by hostname/IP to distinguish environments when service discovery already provides `__meta_kubernetes_namespace`, `__meta_kubernetes_pod_label_app`, or other stable metadata. Pod addresses/IPs can change on reschedule; filtering by managed service/namespace/annotation names makes policy governance easier.

If an annotation is absent on all Pods, `keep regex: "true"` will **drop non-opted-in Pods by default**. This is a safe choice when you only want to scrape approved workloads, though it can miss important metrics if deployment teams forget to add the annotation. Documentation and testing workflows are required.

## 8. Filtering based on __address__ or port

`__address__` is an internal label describing the target address in `host:port` format; use it when no suitable metadata exists:

```yaml
relabel_configs:
  - action: keep
    source_labels: [__address__]
    regex: ".*:9100"
```

This rule keeps only addresses ending in `:9100`. Because the regex is anchored at both ends, `node-1:9100` matches while `node-1:9101` does not. However, the rule **does not prove** that endpoint is truly a Node Exporter; it only filters by port. If finer port/configuration differentiation is required, use discovery metadata instead of relying solely on address strings.

If an earlier `replace` changed `__address__` from the target address to a Blackbox Exporter address, a subsequent `keep` will inspect **the rewritten exporter address**, no longer the original target address. With multi-target exporters, to filter by **target probe URL**, use `__param_target` or a temporary label holding the URL before rewriting.

Do not confuse `instance` with `__address__`: by default, `instance` is populated from `__address__` after target relabeling if not already defined. If you modify `__address__` to route through a proxy/exporter, explicitly set `instance` to the observed resource before rewriting.

## 9. Comparing target keep/drop with other filters

`keep` and `drop` actions can appear in multiple places, but **the objects dropped differ**.

| Configuration location | Object evaluated | Effect of keep/drop |
|---|---|---|
| `scrape_configs[].relabel_configs` | **Target after discovery, before scrape** | Target is not scraped; no new samples from target |
| `scrape_configs[].metric_relabel_configs` | **Scraped and parsed sample** | Drops/keeps samples only before ingestion; **HTTP scrape still occurs** |
| `remote_write[].write_relabel_configs` | **Series sent to remote storage** | Drops/keeps only the remote outbound stream; **local TSDB may still store** the series |
| `alert_relabel_configs` | **Alerts prepared to be sent to Alertmanager** | Decides which alerts are sent; **does not decide target scrapes** |
| `relabel_configs` in Alertmanager discovery | **Discovered Alertmanager target** | Keeps/drops Alertmanager addresses; **unrelated to exporter targets** |

Two similar-looking configurations with different impacts:

```yaml
# Config A: completely skips scraping targets with environment=development.
relabel_configs:
  - action: drop
    source_labels: [environment]
    regex: "development"
```

```yaml
# Config B: still scrapes, but drops samples with environment=development
# at the step before ingestion.
metric_relabel_configs:
  - action: drop
    source_labels: [environment]
    regex: "development"
```

Config B still consumes network, CPU, and HTTP response processing for the scraped target. It also differs from Config C:

```yaml
# Config C: under a specific remote_write destination.
write_relabel_configs:
  - action: drop
    source_labels: [environment]
    regex: "development"
```

Config C **does not reduce series count in the local TSDB** of the Prometheus Server. Where to filter depends on the goal: to **avoid contacting targets**, use target relabel; to **store only certain metrics** from targets, use metric relabel; to **send only a subset of metrics** to a backend, use write relabel.

### keep/drop are not labelkeep/labeldrop

`keep` and `drop` decide whether to **retain or discard the entire object** (target, sample, or alert depending on placement). Meanwhile:

- `labelkeep` only **retains label names matching the regex**, removing other labels from the object.
- `labeldrop` **removes labels whose names match the regex**, without deleting the target itself.

For example, `labeldrop regex: "pod"` is not equivalent to `drop source_labels: [pod] regex: ".*"`. The first rule deletes the `pod` label; the second drops the entire target whenever the `pod` value matches `.*`, even when empty. Removing identifying labels can make multiple targets/series indistinguishable, causing collisions or incorrect aggregations.

`keepequal` and `dropequal` are also different actions: they compare the source string against **the value of `target_label`**, rather than an arbitrary regex. This lesson focuses on regex-based `keep` and `drop`.

## 10. Impact on up, staleness, TSDB, and alerts

A `drop` rule in `relabel_configs` can cause **a target to vanish from the scraped target set**, rather than turning its `up` to 0.

| Situation | In Targets / Service Discovery | In PromQL |
|---|---|---|
| Target **kept**, scrape succeeds | Active target, health **UP** | `up{job="...",instance="..."} = 1` |
| Target **kept**, HTTP scrape fails | Active target, health **DOWN**, has lastError | `up{...} = 0` |
| Target **dropped** before scrape | May appear in Dropped Targets/Service Discovery depending on config | **No new `up` series** for this target |
| Target was previously scraped, then dropped | Active → dropped, depending on discovery/reload cycle | Old samples may remain in historical data; instant queries stop seeing the series after staleness/lookback handling |

**Do not equate "no `up`" with "`up=0`".** An alert such as:

```promql
up{job="checkout"} == 0
```

only detects targets that **are still being scraped but failing their scrape**. It **does not automatically detect** a target filtered out, missing from discovery, or an entire job accidentally left with 0 targets.

To detect when **an entire job has no `up` series left**, you may consider:

```promql
absent(up{job="checkout"})
```

However, `absent(...)` returns a result only when **the entire selector has no series**, and does not detect a single missing replica in a job that still has other replicas. To detect loss of a specific target, you need a source of truth for **expected target count**, replica counts from Kubernetes/kube-state-metrics, or stable service-based identification rules.

When a target is dropped, **old** data in the TSDB is not immediately erased; it is kept according to the retention policy. Range queries can still display history from before the drop, whereas instant queries depend on staleness markers and lookback. Do not use deletion APIs to "clean up" dropped targets unless you have a very clear requirement and plan.

## 11. Where to check dropped targets?

### 11.1. Verify configuration and reload

```bash
promtool check config prometheus.yml
```

After updating the configuration and reloading Prometheus per your deployment mechanism (e.g., `SIGHUP` or `systemctl reload prometheus` when supported by the unit), check:

```promql
prometheus_config_last_reload_successful
```

`promtool check config` validates **syntax and configuration validity**, but cannot know whether you accidentally wrote an overly broad regex that drops all targets. `prometheus_config_last_reload_successful = 1` only confirms Prometheus reloaded successfully, not that the filter matches business intent.

### 11.2. Inspect Service Discovery and Targets

In the Prometheus UI, open **Service Discovery** and **Targets**. Depending on the version, these pages typically reside at `/service-discovery` and `/targets`. Pay attention to two groups:

- **Active targets:** targets kept after relabeling, scheduled for scraping.
- **Dropped targets:** targets discarded by relabeling; information about them may be capped by `keep_dropped_targets` and large target counts.

Before drawing conclusions, compare labels **before relabeling** with labels **after relabeling**. A missing target may be due to a non-matching `keep` caused by a missing label or a downstream `drop`, not necessarily an exporter failure.

### 11.3. Use the HTTP API to inspect

```bash
# Retrieve list of active and dropped targets (as supported by version).
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any'
```

The JSON usually includes two arrays: `activeTargets` and `droppedTargets`. `discoveredLabels` fields show labels from discovery **before** relabeling, while `labels` on active targets show regular labels **after** relabeling. `scrapeUrl`, `health`, and `lastError` help investigate active targets whose scrapes fail.

To narrow down to a job:

```bash
curl -fsSG \
  --data-urlencode 'scrapePool=checkout' \
  'http://127.0.0.1:9090/api/v1/targets'
```

`keep_dropped_targets` in `scrape_configs` limits the number of dropped targets **retained in memory for inspection**; `0` means **no limit set** per current configuration documentation. With discovery producing very large numbers of dropped targets, balance debugging needs against memory usage. The API does not guarantee retaining full historical dropped target lists over time.

Some versions provide an experimental `/api/v1/targets/relabel_steps` API to inspect each rule and its output. This endpoint is explicitly documented as **experimental** and may change or be removed; do not depend on it as a stable production integration interface.

## 12. Common pitfalls

| Symptom | Possible cause | How to investigate |
|---|---|---|
| No targets left after reload | Overly strict `keep`, missing labels, wrong regex, multiple AND rules | Compare `discoveredLabels` against each rule; test one target with known labels |
| `drop` appears to have no effect | Regex does not match exactly, wrong `source_labels` name, target already relabeled earlier | Check label value at the exact relabel step; remember dual-anchored regexes |
| Target missing annotation is still scraped | `keep regex: ".*"` matches empty string | Use `regex: "true"` or an expression matching only specific values |
| Production job accidentally scrapes staging | `regex: ".*production.*"` matched `preproduction` or rule checked wrong label | Standardize labels and use exact regexes |
| Target simply vanishes from PromQL, does not show DOWN | Target dropped by relabel/discovery rather than failing scrape | Check active/dropped targets; distinguish missing `up` from `up=0` |
| `up=1` yet expected metric is missing | Target exists but metric was filtered in `metric_relabel_configs` or exporter does not emit it | Inspect exporter, metric relabeling, and query selector |
| Target wrongly dropped after rewriting `__address__` | `keep/drop` rule is reading the **already rewritten** address | Reorder rules or save pre-rewrite value in `__tmp_*`/appropriate label |
| Double scraping the same endpoint | Two jobs/collectors both keep the target | Check `job`/`instance` labels, SD sources, and scrape ownership |
| Dropped targets grow very large | Discovery generates too many unnecessary objects | Filter earlier, cap `keep_dropped_targets` when needed, monitor resources |
| Dashboard shows traffic drop after filtering | Excluded part of the replicas/targets meant to be monitored | Compare expected vs actual targets and SLOs; roll back if filter is wrong |

### Rule order and temporary labels

When labels must be transformed first and then filtered, you can use `__tmp_` to hold temporary values:

```yaml
relabel_configs:
  - action: replace
    source_labels: [environment]
    target_label: __tmp_environment
    regex: "(.*)"

  - action: keep
    source_labels: [__tmp_environment]
    regex: "production"
```

This illustrates a later rule using a value created by an earlier rule. Since we only want to filter on `environment`, in practice this intermediate step is **unnecessary**; a simple `keep source_labels: [environment]` is cleaner. `__tmp_` labels are helpful when a value goes through multiple transformation steps before filtering, and are reserved by Prometheus for relabeling.

If you need to retain the value as a final label on series, use a regular label name such as `environment`; do not expect `__tmp_` labels to appear in PromQL.

## 13. Deployment safety and post-filter observability

Target filtering rules affect the entire system:

- **Scrape load:** reduces HTTP requests, exporter CPU, samples entering TSDB, and remote write bandwidth.
- **Cardinality:** dropping unnecessary targets decreases ingested series over time, though historical data remains until retention expires.
- **SLOs and dashboards:** traffic/latency from dropped targets **no longer participates** in aggregations, so charts may look "cleaner" even though coverage decreased.
- **Alerting:** alerts relying solely on `up == 0` may stay **silent** when targets are dropped. Expected target count checks are needed.
- **Discovery:** metadata can change during deployments/rollouts; filters on annotations, namespaces, or port names must be managed as part of the deployment contract.
- **High availability:** if two Prometheus servers run in HA, target filtering policies must be consistent and backend deduplication properly understood. Do not use differing filter rules without assessing observability gaps.

### Controlled change procedure

1. **Define the goal:** reduce scrape cost, exclude test environments, collect only opt-in services, or shard load across collectors?
2. **Measure baseline:** record active target lists, UP/DOWN counts, samples/scrape, `up` ratios, and key dashboards/SLOs.
3. **Write small, clear filters:** use stable labels with exact regexes; prefer `keep` allowlists for opt-in and `drop` for small exceptions.
4. **Verify labels:** confirm actual names in `discoveredLabels` of target objects before writing regexes.
5. **Validate before reload:** `promtool check config`; prepare YAML rollback plan.
6. **Reload and verify:** `prometheus_config_last_reload_successful`, active/dropped targets, and `up` over at least a few scrape intervals.
7. **Check impact:** compare expected target count against active count, series counts and traffic, verify SLOs, rules, Grafana, and remote storage.
8. **Monitor subsequent rollouts:** newly discovered targets must carry matching labels/annotations so a convention change does not suddenly drop entire workloads.

Do not treat Prometheus accepting the YAML as sufficient to ship a filter to production. **Correctness means coverage of the targets that must be monitored**, not just lower CPU or cardinality.

## 14. Hands-on lab: filtering four targets and verifying via API

**Prerequisites:** a Prometheus Server capable of running PromQL, matching `promtool` version, access to `/targets` and `/service-discovery`. Run this exercise only in a lab. You may use test exporters; hostnames below are illustrative, not publicly available endpoints.

### Part A — Defining the list

Create `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout_lab
    static_configs:
      - targets: ["prod-a:9100"]
        labels: {environment: production, team: payments, maintenance: "false"}
      - targets: ["prod-b:9100"]
        labels: {environment: production, team: payments, maintenance: "true"}
      - targets: ["stg-a:9100"]
        labels: {environment: staging, team: payments, maintenance: "false"}
      - targets: ["prod-c:9100"]
        labels: {environment: production, team: search, maintenance: "false"}

    relabel_configs:
      - action: keep
        source_labels: [environment]
        regex: "production"
      - action: keep
        source_labels: [team]
        regex: "payments"
      - action: drop
        source_labels: [maintenance]
        regex: "true"
```

**Predict before running:** only `prod-a:9100` is kept. `prod-b` is dropped by the maintenance rule, `stg-a` by the environment rule, and `prod-c` by the team rule.

### Part B — Inspecting and observing

1. Run `promtool check config prometheus.yml`. Fix any YAML or invalid action errors before reloading.
2. Reload Prometheus via your operational mechanism and check `prometheus_config_last_reload_successful`.
3. Open `/service-discovery` and `/targets`: **one active target**, three dropped targets (subject to display limits).
4. Call `/api/v1/targets?state=any` to inspect `activeTargets` and `droppedTargets`; verify targets against your prediction table.
5. If `prod-a` is not running a real exporter, it may show **DOWN**, yet it is still an **active target**. A relabel exercise does not require `up=1` to confirm a target was kept.

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any'
```

### Part C — Changing policy and verifying differences

1. Remove the `drop maintenance=true` rule: expect both `prod-a` and `prod-b` to be kept.
2. Change the environment rule to `regex: "production|staging"`: expect `stg-a` to be kept as well, while `prod-c` is still dropped by the team rule.
3. Add a production target **missing the `team` label**: expect it to be dropped by the `keep team=payments` rule.
4. Change the team rule to `regex: ".*"`: the target missing the `team` label may **be kept**, demonstrating the risk of empty-string-matching regexes.
5. Restore the original policy and verify the active target count returns to exactly one. Note the impact on `up` and dashboards at each step.

### Part D — Self-assessment questions

1. **What will `keep` with `regex: "payments"` do when seeing `team=search`?** Drop the target.
2. **What will `drop` with `regex: "production"` do when seeing `environment=staging`?** Keep the target for subsequent rules.
3. **Do two consecutive `keep` rules form an OR condition?** No; targets must pass both, equivalent to AND when only filtering rules are present.
4. **Does `regex: "prod"` match `production`?** No; regexes are anchored at both ends unless a pattern with `.*` is used appropriately.
5. **Will a missing label be kept with `keep regex: ".*"`?** Yes; `.*` matches the empty string.
6. **Does a dropped target have `up=0`?** Not from the drop action; it is not scraped and later has no active `up` series for that target.
7. **Does using `metric_relabel_configs` with `drop` prevent HTTP scrapes?** No; it only filters samples after scraping.
8. **Is `labeldrop` the same as `drop`?** No; `labeldrop` removes labels by **label name**, whereas `drop` discards the entire object when the source value matches the regex.

## 15. Pre-production checklist

| Check | Passes when |
|---|---|
| Scope | `relabel_configs` is applied only to jobs with clear target-filtering policies |
| Source labels | Label names actually exist at the target relabeling step; Kubernetes metadata is verified from SD |
| Regex | Valid RE2, dual-anchored; not overly permissive with `.*` when opt-in is required |
| Missing labels | Tested a target lacking source labels |
| Rule ordering | `replace`/`keep`/`drop` steps do not cause unexpected semantic shifts |
| Coverage | Active target count matches the count of targets that **should** be scraped as planned |
| Observability | Inspected Service Discovery, Targets/API, and `up` over multiple cycles |
| Alerting | Detects loss of entire jobs or replicas, not just `up == 0` |
| Dashboards/SLOs | No critical data dropped that leaves aggregations incomplete |
| Rollback | Previous configuration version saved, reload and verification procedures clear |

## 16. References

- [Prometheus — Configuration / Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): definitions of `keep`, `drop`, `source_labels`, `separator`, dual-anchored regexes, and target relabeling configuration.
- [Prometheus — HTTP API / Targets](https://prometheus.io/docs/prometheus/latest/querying/api/#targets): `activeTargets`, `droppedTargets`, `discoveredLabels`, and `scrapePool`.
- [Prometheus — HTTP API / Relabel steps](https://prometheus.io/docs/prometheus/latest/querying/api/#relabel-steps): experimental debug endpoint for relabel steps.
- [Prometheus — Kubernetes discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config): Pod, namespace, and container port metadata labels.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): meaning of `job`, `instance`, and the auto-generated `up` metric.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `absent()` to detect selectors returning no series.
- [PromLabs — Keeping and dropping objects](https://training.promlabs.com/training/relabeling/writing-relabeling-rules/keeping-and-dropping-objects/): examples illustrating keep/drop across multiple relabeling stages.

**Remember:** **`keep` = keep only matching targets**, **`drop` = drop matching targets**. In `scrape_configs[].relabel_configs`, they run **before HTTP scrapes**, deciding whether a target is monitored at all. To apply them accurately, always verify source labels, empty values, dual-anchored regexes, rule order, and **active/dropped targets** after reload; do not rely solely on `up` charts to confirm coverage.
