# `honor_labels` and Preserving Source Data Identity

## 1. The Problem: Metrics Still Arrive, but `job` and `instance` Were Renamed

A metrics platform has two Prometheus tiers:

- A **source** Prometheus in the application cluster scraping the checkout service.
- An **aggregation** Prometheus scraping the source's `/federate` endpoint to build a multi-cluster dashboard.

On the source, a time series has identity:

~~~text
checkout_requests_total{
  job="checkout-api",
  instance="api-a:8000",
  region="east",
  status="200"
} 5100
~~~

However, when querying the aggregation Prometheus, operators see:

~~~text
checkout_requests_total{
  job="federate-east",
  instance="source-east:9090",
  exported_job="checkout-api",
  exported_instance="api-a:8000",
  region="east",
  status="200"
} 5100
~~~

The Counter value still shows up, yet the `job` and `instance` labels no longer identify the checkout application: they point to the **source Prometheus target that the aggregator just scraped**. Existing queries:

~~~promql
sum by (job) (rate(checkout_requests_total{job="checkout-api"}[5m]))
~~~

can return an **empty vector** on the aggregator, even though the data did not disappear. A key configuration option for resolving label collisions in **federation** is:

~~~yaml
honor_labels: true
~~~

It protects label values provided by the source Prometheus when they collide with labels the aggregation Prometheus attempts to attach. Still, if misused, lacking source namespacing, or mixing replicas, the system can still suffer **double counting, series conflicts, mixed environments, or missing SLO data**.

This lesson belongs to the **Federation** chapter in the `OBSERVABILITY_METRICS_PROMETHEUS` module. Scope spans operating Prometheus from time series, scraping, discovery, and relabeling to PromQL, label design, recording/alerting rules, TSDB, Grafana, performance, and cardinality. The lesson centers on one recurring theme: **data identity when passing through a second collection tier**.

**Objectives:** After this lesson, you will be able to:

1. Explain how Prometheus federation uses `/federate` and `match[]`.
2. Distinguish series labels, **federation target** labels, and source `external_labels`.
3. Predict label collision outcomes when `honor_labels: true` or `false`.
4. Understand `exported_job`/`exported_instance` and avoid confusing them with another job.
5. Keep source identity consistent across multiple clusters for PromQL and alerts.
6. Distinguish `honor_labels` from `honor_timestamps`, `relabel_configs`, and `metric_relabel_configs`.
7. Recognize federation limits: no automatic HA replica deduplication, no history backfill, and no replacement for long-term storage.
8. Practice with a Docker Compose lab consisting of a source and two aggregators with different configs.
9. Write before/after label-verification queries and handle No data, duplicate series, and cardinality.
10. Design a controlled federation rollout checklist.

## 2. Recap: What Is the Identity of a Time Series?

Prometheus identifies a time series by its **metric name** and its **entire set of label pairs**. For example:

~~~text
checkout_requests_total{job="checkout-api",instance="api-a:8000",status="200"}
checkout_requests_total{job="checkout-api",instance="api-b:8000",status="200"}
checkout_requests_total{job="checkout-api",instance="api-a:8000",status="500"}
~~~

These are **three distinct series**. Samples inside each series are pairs:

\[
(t_i,\ v_i).
\]

Adding, removing, or changing a label can change the identity even when the metric name and sample values are unchanged. Therefore `job`, `instance`, `cluster`, and `region` are **semantic data**, not merely decorative strings on dashboards.

### 2.1. Where Do `job` and `instance` Normally Come From?

In a scrape config:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
        labels:
          environment: prod
~~~

When scraping, Prometheus typically attaches:

- `job="checkout-api"` from `job_name` unless modified by relabeling.
- `instance="api-a:8000"` or `"api-b:8000"` from the target address unless modified by relabeling.
- `environment="prod"` from target labels.

The metric name plus final processed labels determine the stored time series. If an exporter emits `job`, `instance`, or `environment` labels that collide with target labels, **conflict-resolution rules** apply. Those same rules apply when an aggregator scrapes `/federate`, except here the exporter is **another Prometheus**, so the impact can be much broader.

### 2.2. Three Sources of Labels in Federation

Distinguish among:

| Label source | Example | Where is it created? |
| --- | --- | --- |
| **Sample labels from source Prometheus** | `job="checkout-api"`, `instance="api-a:8000"`, `status="200"` | Original series already ingested on source Prometheus |
| **Source external labels** | `cluster="east-prod"`, `replica="source-a"` | `global.external_labels` on source Prometheus; attached when communicating with external systems, including federation |
| **Federation target labels** | `job="federate-east"`, `instance="source-east:9090"`, `site="central"` | Scrape config on the aggregation Prometheus |

**A collision occurs if a label name exists in both the returned sample and the aggregator's target labels.** Conversely, a label present on only one side is normally kept or added. `honor_labels` controls how **matching label names** are resolved; it does not make all target labels disappear entirely.

### 2.3. Identity Must Be Understood Relative to Where You Query

A Grafana panel connected to the source Prometheus may see `job="checkout-api"`. Switching that same panel's data source to the aggregation Prometheus can make that label disappear if federation uses the default `honor_labels: false`.

This is not just a display quirk: recording rules like `sum by(job)`, alert selectors `{job="checkout-api"}`, routing labels, and dashboard groupings all depend on the exact label names and values stored **where PromQL runs**.

## 3. How Does Federation Work?

### 3.1. The `/federate` Endpoint and `match[]`

Prometheus provides the federation endpoint:

~~~text
GET /federate?match[]={job="checkout-api"}
~~~

Normally you do not type raw URLs with braces in a shell; use URL encoding or `curl --get --data-urlencode`:

~~~bash
curl --get 'http://source:9090/federate' \
  --data-urlencode 'match[]={job="checkout-api"}'
~~~

`match[]` takes **instant vector selectors**; multiple parameters can be repeated to select a union of series:

~~~yaml
params:
  'match[]':
    - '{job="checkout-api"}'
    - '{__name__=~"service:.*"}'
~~~

The two selectors above mean: pull series matching **either selector**, not requiring a series to belong to both checkout and `service:*`. Do not put full expressions like `sum(rate(...))` into `match[]`; to aggregate like that, define a recording rule at the source and federate **the rule's output series**.

### 3.2. Actual Data Flow

~~~mermaid
flowchart LR
    EX["Exporters /metrics"] -->|"Scrape"| SRC["Source Prometheus"]
    SRC --> TSDB[("Source TSDB / Head / blocks")]
    TSDB --> FED["Source GET /federate + match[]"]
    FED -->|"Scrape"| AGG["Aggregator Prometheus"]
    AGG --> REL["Label conflict handling: honor_labels"]
    REL --> DST[("Aggregator TSDB")]
    DST --> Q["PromQL / recording rules / Grafana"]
~~~

**Federation is a scrape from one Prometheus to another**, not a TSDB block copy. The aggregator receives **current samples returned by the endpoint** on its scrape schedule and writes them as its own series in the aggregator TSDB.

### 3.3. Two Federation Models

**Hierarchical federation:** service- or cluster-level Prometheus servers scrape detailed metrics, while an upper tier pulls a small set of recording metrics or aggregated KPIs.

~~~text
Service A Prometheus ─┐
Service B Prometheus ─┼─> Global Prometheus ─> Grafana / global alerts
Service C Prometheus ─┘
~~~

**Cross-service federation:** an aggregation layer selects specific detailed metrics needed to aggregate or query across services; because more raw data may be pulled, series count and cost must be controlled.

In a large hierarchy, **do not** blindly federate `{__name__=~".+"}` from every source; that multiplies CPU, IO, network, and TSDB load, turning the aggregator into another heavy raw-ingestion tier. Prefer pulling datasets with clear consumers.

### 3.4. Federation Is Not Remote Write, Remote Read, or Snapshots

| Mechanism | Data path | Characteristics |
| --- | --- | --- |
| Federation | Aggregator **scrapes** source `/federate` via `match[]` | Pulls selected series into the aggregator's local TSDB |
| Remote write | Sender **pushes** samples to a receiver/backend | Asynchronous delivery via queue/protocol; no federation `match[]` |
| Remote read | PromQL engine/query process reads external data via integration | Does not perform normal federation scrape loops |
| Snapshot/backup | Preserves TSDB state per procedure | Does not create a federation scrape cycle |

Federation **does not** transfer days of prior history: the aggregator starts collecting when the configuration becomes active and may reduce resolution if its scrape interval is longer than the source's.

## 4. The `honor_labels` Rule: Who Wins When Labels Collide?

### 4.1. Default `honor_labels: false`

In a regular scrape config, `honor_labels` defaults to `false`. When a label name from exposition **collides** with a label the scraping Prometheus wants to attach from the target:

1. The label value from the **target** takes precedence.
2. The label value exported by the source is renamed with an **`exported_`** prefix.
3. If there is no collision, the sample label is kept as-is and non-conflicting target labels can still be added.

Example before collision:

~~~text
Source /federate returns:
  checkout_requests_total{
    job="checkout-api",
    instance="api-a:8000",
    region="east",
    status="200"
  }

Aggregator target labels:
  job="federate-east"
  instance="source-east:9090"
  region="central"
  site="global-scraper"
~~~

With `honor_labels: false`, the stored series can become:

~~~text
checkout_requests_total{
  job="federate-east",
  instance="source-east:9090",
  region="central",
  exported_job="checkout-api",
  exported_instance="api-a:8000",
  exported_region="east",
  site="global-scraper",
  status="200"
}
~~~

Here `exported_job` is **not** a job name in the aggregation Prometheus; it is the **`job` value returned by the source Prometheus, renamed due to collision**. The same applies to `exported_instance` and `exported_region`.

### 4.2. Enabling `honor_labels: true`

When setting:

~~~yaml
honor_labels: true
~~~

with the same colliding labels above, **the source-returned values are preserved**. Conflicting target labels do not replace sample labels; non-conflicting target labels are still appended:

~~~text
checkout_requests_total{
  job="checkout-api",
  instance="api-a:8000",
  region="east",
  status="200",
  site="global-scraper"
}
~~~

Consequently:

- `job="checkout-api"` keeps its meaning as the **original exporter/service job**.
- `instance="api-a:8000"` still points to the **original application instance**.
- `region="east"` remains the **region of the source data**.
- `site="global-scraper"` exists only on the aggregator side and can be added.

If the source Prometheus has an external label `cluster="east-prod"` and that label is emitted on `/federate`, it is likewise preserved when there is no collision or when `honor_labels: true`.

### 4.3. Before-and-After Comparison Table

| Label name | Source sample | Federation target | `honor_labels: false` | `honor_labels: true` |
| --- | --- | --- | --- | --- |
| `job` | `checkout-api` | `federate-east` | `job=federate-east`, `exported_job=checkout-api` | `job=checkout-api` |
| `instance` | `api-a:8000` | `source-east:9090` | `instance=source-east:9090`, `exported_instance=api-a:8000` | `instance=api-a:8000` |
| `region` | `east` | `central` | `region=central`, `exported_region=east` | `region=east` |
| `status` | `200` | Absent | `status=200` | `status=200` |
| `site` | Absent | `global-scraper` | `site=global-scraper` | `site=global-scraper` |

**Do not describe `honor_labels: true` as “dropping all aggregator labels.”** It only changes precedence **when names collide**.

### 4.4. Changing the Setting Creates New Series Identities

If the aggregator ingested for several days with `honor_labels: false` and is then switched to `true`:

- New series carry the source's `job/instance`, distinct from the old identities.
- Old series with `exported_job/exported_instance` remain in the TSDB until retention/lifecycle expires them.
- Grafana selectors and recording rules may **go empty temporarily**, or totals may jump/drop as old and new schemas overlap.
- There is no automatic “historical label rename” inside the TSDB.

Plan query migration/dual-run and document the config cutover timestamp. Never edit WAL/block files directly to rewrite old data labels.

## 5. `external_labels`: Attaching Cluster Identity Before Federation

### 5.1. Why `job` and `instance` Alone Are Not Enough

Two Kubernetes clusters in different regions can both have:

~~~text
job="checkout-api"
instance="10.2.0.7:8000"
~~~

because IP ranges are reused. On each source Prometheus, no conflict exists because they reside in **independent TSDBs**. When sent to an aggregator without a cluster-distinguishing label, series can collapse into the same identity or become ambiguous to attribute.

**Practical convention:** assign a stable `cluster` value unique within the global query domain, adding `region`/`environment` with clear semantics if needed. Never use ephemeral Pod names or temporary IPs as cluster identity.

### 5.2. Setting Source External Labels

On the east cluster Prometheus:

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: checkout-east-prod
    replica: prometheus-a

scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
        labels:
          region: east
          environment: prod
~~~

On the west cluster, values differ by contract:

~~~yaml
global:
  external_labels:
    cluster: checkout-west-prod
    replica: prometheus-a
~~~

**Meaning:** `cluster` identifies the **logical source cluster**; `replica` distinguishes Prometheus instances in an HA pair. A replica in another cluster can also be named `prometheus-a` because `cluster` already differentiates them.

### 5.3. `external_labels` Are Not Local Raw Series Labels by Default

On the source Prometheus, querying:

~~~promql
checkout_requests_total{job="checkout-api"}
~~~

may return raw series **without** `cluster` or `replica` in their local identity, if those exist only in `global.external_labels` and not in scrape labels. Those labels are appended when data leaves Prometheus via certain external communication paths, including federation.

On an aggregator with `honor_labels: true`, samples from `/federate` can carry `cluster="checkout-east-prod"` and `replica="prometheus-a"`. **Do not judge external labels as misconfigured solely from a local query.** Inspect `/federate` output or actual labels on the aggregator.

### 5.4. When the Source Already Has the Same Label Name

If a raw series at the source already carries:

~~~text
checkout_requests_total{cluster="customer-beta",...}
~~~

then `global.external_labels.cluster="checkout-east-prod"` **must not be assumed to overwrite that label**; external labels fill in missing labels in external contexts. The result may remain `cluster="customer-beta"`. This is a **namespace collision risk**, not something `honor_labels` on the aggregator solves completely.

When designing your schema:

- Reserve `cluster` for the **observability source cluster** system-wide.
- If applications need another business cluster concept, name it explicitly `customer_cluster` or `workload_cluster`.
- Verify federation output for **key series** before rollout.
- Do not allow untrusted exporters to arbitrarily emit labels used as data boundaries.

### 5.5. Why the `replica` Label Is Not a Deduplication Mechanism

Suppose HA Prometheus A and B scrape the same set of targets and federate out:

~~~text
checkout_requests_total{cluster="east",replica="a",instance="api-a:8000"} 1000
checkout_requests_total{cluster="east",replica="b",instance="api-a:8000"} 1000
~~~

These are **two series**, not one automatically merged series. Running:

~~~promql
sum without (replica) (
  rate(checkout_requests_total{cluster="east"}[5m])
)
~~~

will **add the rates of both replicas**, roughly **doubling real traffic**. `without(replica)` only **drops the label from the aggregation grouping key**; it **does not deduplicate** samples.

For an accurate HA view, use one of: federate only a single active source with clear health/failover, use a query/backend supporting **HA replica deduplication** by contract, or select one logical replica per series. Do not treat `sum without(replica)` or `avg without(replica)` as a universal deduplication solution, especially with gaps, resets, or timestamp skew.

## 6. Recommended Federation Config and Cases to Avoid

### 6.1. Aggregator Selecting Clearly Scoped Data

~~~yaml
global:
  scrape_interval: 30s

scrape_configs:
  - job_name: federate-east
    metrics_path: /federate
    scrape_interval: 30s
    scrape_timeout: 20s
    honor_labels: true
    params:
      'match[]':
        - '{__name__=~"service:.*"}'
        - '{__name__="up",job="checkout-api"}'
    static_configs:
      - targets: ["source-east:9090"]
        labels:
          site: central-observability
~~~

Choices:

- `metrics_path: /federate`: source federation endpoint, not source Prometheus `/metrics`.
- `params.'match[]'`: set of **vector selectors**, selecting recorded `service:*` series plus `up` for critical jobs.
- `honor_labels: true`: preserves source `job`/`instance` when aggregator target labels collide.
- `site`: an aggregator label that **does not collide** if absent at the source, so it can be added. Do not attach `site` if it alters series/alert semantics unexpectedly.

In production, `{__name__=~"service:.*"}` is appropriate only when naming conventions guarantee those are approved recording metrics; otherwise list more specific metric names.

### 6.2. Two `match[]` Parameters Form a Union

~~~yaml
params:
  'match[]':
    - '{job="checkout-api"}'
    - '{__name__=~"service:.*"}'
~~~

This returns both `up{job="checkout-api"}` and recorded metrics lacking `job` if they match. Do not misread it as “metrics must belong to checkout-api **and** match `service:*`.”

To take the **intersection** of two conditions, use a single selector:

~~~yaml
params:
  'match[]':
    - '{job="checkout-api",__name__=~"checkout_.*"}'
~~~

Computations such as:

~~~promql
sum by (service) (
  rate(checkout_requests_total[5m])
)
~~~

are not valid selectors for `match[]`; create a recording rule if you need to export **aggregated results**, then match the recorded metric.

### 6.3. Why `honor_labels: true` Is Usually the Right Choice for Federation

On an aggregation Prometheus, the scrape target is the **source Prometheus server**, not the application target. With `honor_labels: false`, `job`/`instance` on every source sample risk being replaced by `federate-east`/`source-east:9090`, leaving the original application labels under `exported_*`.

Setting `honor_labels: true` means “the source data knows its logical origin; keep those label values on conflict.” This is the configuration used in official Prometheus federation examples, **though it must be paired with trustworthy, unique source labels** rather than enabled blindly on arbitrary application scrapes.

### 6.4. `honor_labels` Applies to Every Sample in the Scrape Job

If configured:

~~~yaml
scrape_configs:
  - job_name: federate-east
    honor_labels: true
    metrics_path: /federate
    ...
~~~

the precedence rule applies to all samples scraped by this job, not just `checkout_requests_total`. When the source returns recorded metrics or `up` from other jobs, they follow the same rule.

If a source is compromised or an untrusted exporter can inject spoofed labels, `honor_labels: true` does not prevent source label spoofing. Security boundaries and validation at the **source** must be enforced.

### 6.5. Checklist of Issues `honor_labels` Alone Cannot Fix

| Issue | Can `honor_labels: true` fix it? | Proper remediation |
| --- | --- | --- |
| Aggregator overwrote original `job/instance` due to collision | **Yes**, preserves source labels | Enable for federation jobs and verify results |
| Multiple clusters share `job/instance` without `cluster` | **No** | Design unique source identity/`external_labels` |
| Two HA replicas emit identical data | **Does not deduplicate** | Single-source selection or query/backend HA dedup |
| `match[]` selects too many series | **No** | Narrow selectors, use recorded metrics, sample limits |
| Aggregator scrapes too infrequently | **No** | Tune scrape cadence and retention/requirements |
| TSDB already lost history | **Does not backfill** | Supported backup/remote storage or migration |
| Source has `up=0` | **Does not fix source scraping** | Investigate exporter/targets/service discovery |
| Source exposes PII/secrets in labels | **Does not sanitize data** | Fix instrumentation, controlled metric relabel/drop |
| Alert `sum without(replica)` double-counts | **No** | HA dedup or selecting one logical replica |
| Dashboard shows No data due to wrong selector labels | Helps **if** caused by collision | Inspect raw labels, query/filter/recorded contract |

## 7. `honor_timestamps`, Relabeling, and Label Processing Order

### 7.1. Do Not Confuse `honor_labels` with `honor_timestamps`

~~~yaml
scrape_configs:
  - job_name: federate-east
    metrics_path: /federate
    honor_labels: true
    honor_timestamps: true
~~~

These are two independent options:

| Setting | Decision | Impact |
| --- | --- | --- |
| `honor_labels` | When a sample label collides with a target label, which wins? | **Identity/labels** |
| `honor_timestamps` | When a sample has an explicit timestamp, keep it or stamp with scrape time? | **Sample timestamp** |

`honor_timestamps` normally defaults to `true` in scrape configs, and federation exposes source timestamps. Setting it to `false` causes the aggregator to use its federation scrape time **without altering** label collision rules. Do not attempt to fix a label issue by changing `honor_timestamps`, or vice versa.

### 7.2. Federation Does Not Transmit Every Sample in an Interval

If the source scrapes the application every 10s while the aggregator federates every 60s:

~~~text
Source samples: 10:00:00, 10:00:10, 10:00:20, ... 10:01:00
Federation:     10:00:00,                    10:01:00
~~~

The aggregator **does not** receive all seven samples simply because the source retains them. A federation scrape pulls instant samples at that moment (per selectors and lookback). Sparse federation cadences affect short-window `rate()`, Counter reset detection, and historical granularity.

**Do not lengthen federation cadence to 60s and expect `rate(counter[1m])` to always find at least two samples.** With boundary alignment, phase offset, or scrape gaps, the vector can be empty.

### 7.3. Target Relabeling Operates on the Aggregator's Target

~~~yaml
scrape_configs:
  - job_name: federate-east
    metrics_path: /federate
    relabel_configs:
      - target_label: scrape_layer
        replacement: global
~~~

`relabel_configs` runs pre-scrape on labels of the **source Prometheus target**. It is not a per-sample transformation on source series. To attach `scrape_layer` to samples without overwriting source labels, pick a non-colliding label name.

### 7.4. Metric Relabeling Operates on Returned Samples

~~~yaml
scrape_configs:
  - job_name: federate-east
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{job="checkout-api"}'
    static_configs:
      - targets: ["source-east:9090"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
~~~

`metric_relabel_configs` filters or modifies **samples after scraping**, before local ingestion on the aggregator; it does not reduce bytes returned by the source from `/federate`, because the response was already fetched and parsed. To cut bandwidth, narrow `match[]` at the source or use recorded metrics.

### 7.5. Illustrative Processing Order

~~~mermaid
flowchart TD
    T["Discover source Prometheus target"] --> TR["Target relabel_configs"]
    TR --> F["GET /federate?match[]=..."]
    F --> E["Parse samples + labels from source"]
    E --> HL["honor_labels: resolve label collisions with target"]
    HL --> HR["honor_timestamps: handle timestamps"]
    HR --> MR["metric_relabel_configs"]
    MR --> ING["Ingest into aggregator Head/WAL"]
~~~

This diagram illustrates **logical decisions**, not a rigid instruction-by-instruction order in every implementation. Across a batch of samples, parsing, label processing, timestamp handling, and appending can vary in detail by release. Key takeaways: target relabeling happens **before the HTTP scrape**, metric relabeling applies to **received samples prior to TSDB write**, and `honor_labels` governs **label precedence**.

### 7.6. Complex Label Collision Cases

If the source already carries a label `exported_job` and also collides on `job`, prefix-renaming rules can create situations requiring careful handling of duplicate names/values. Do not rely on simplified diagrams to deduce multi-step **collision rename chains**; test actual output with representative data and clean up schemas at the source. Avoid using `exported_*` as business label names where collision renaming may occur.

## 8. Differences Between Metadata-Like Labels

### 8.1. Application `job` vs. Federation Target `job`

| Information source | Meaning |
| --- | --- |
| `job="checkout-api"` in source sample | Application/exporter job |
| `job="federate-east"` in aggregator scrape config | Job used to scrape the source Prometheus |
| `exported_job="checkout-api"` with `honor_labels: false` | Source job renamed due to collision |
| `up{job="federate-east"}` generated by aggregator | Health of **scraping the federation endpoint** |
| `up{job="checkout-api"}` federated from source when selecting `up` | Health of **scraping the application at the source** |

The following two queries measure **two different layers** when `honor_labels: true` and `up` is federated:

~~~promql
# Did the aggregator successfully scrape the source's /federate?
up{job="federate-east"}

# Did the source Prometheus successfully scrape checkout-api?
up{job="checkout-api"}
~~~

A realistic situation: `up{job="federate-east"}=1` while `up{job="checkout-api"}=0`. This means the aggregator **can reach the source Prometheus**, yet the source **cannot scrape its exporter**.

Conversely, a DOWN federation target means no fresh samples arrive from the source; old `up{job="checkout-api"}` series can go stale. Do not interpret “missing telemetry” as “the exporter is completely healthy” just because an old query went silent.

### 8.2. `instance` Refers to Two Different Entities

~~~text
instance="api-a:8000"         -> original exporter
instance="source-east:9090"   -> source Prometheus scraped by aggregator
~~~

With `honor_labels: true`, `instance="api-a:8000"` is preserved on federated application metrics rather than adopting the source Prometheus address as the service identity. To observe **which federation source was scraped** at the aggregator tier, use `up{job="federate-east"}` or a dedicated label with clear meaning on the federation target.

### 8.3. `region`, `cluster`, and `environment` Must Follow a Contract

Suppose the source reports:

~~~text
region="east"
cluster="prod-east"
environment="prod"
~~~

Do not attach target labels on the aggregator with the same names to indicate **where the aggregator runs**:

~~~yaml
static_configs:
  - targets: ["source-east:9090"]
    labels:
      region: global-hub   # Ambiguous: source region or aggregator region?
~~~

With `honor_labels: true`, the source sample's `region="east"` wins, ignoring the target's `region` on that series. If you need to record where the scrape ran, use a distinct label:

~~~yaml
static_configs:
  - targets: ["source-east:9090"]
    labels:
      federation_site: central-1
~~~

This gives the two concepts distinct names and avoids turning metric labels into misleading routing/aggregation keys.

### 8.4. Alert Routing Labels Must Not Be Changed Unintentionally

If Alertmanager routes based on:

~~~yaml
route:
  receiver: default
  routes:
    - matchers:
        - team="payments"
      receiver: payments
~~~

the `team="payments"` label on alerts must have a clear source/owner. If an aggregator alert expression outputs changed labels after a federation migration, alerts can lose `team`, group wrongly, or fall back to the default receiver.

**Do not assume every metric label automatically becomes an alert label**: that depends on aggregation expressions, rule labels/annotations, and Alertmanager configuration. Verify **actual alert output labels** under `/rules` or `/alerts` before relying on routing.

## 9. Source Identity Across Two Federation Tiers

### 9.1. From Multiple Local Prometheus Servers to System-Wide Aggregation

Suppose three clusters:

~~~text
Source east  (cluster="east-prod") --┐
Source west  (cluster="west-prod") --+--> Global Aggregator
Source apac  (cluster="apac-prod") --┘
~~~

Set `honor_labels: true` on the global aggregator's scrape jobs. Key recorded series must carry `cluster` to avoid collisions when multiple sources share `job/instance`.

A query aggregating RPS by cluster:

~~~promql
sum by (cluster) (
  rate(checkout_requests_total{
    job="checkout-api",
    environment="prod"
  }[5m])
)
~~~

This assumes `checkout_requests_total` is federated completely without HA duplication and `environment` has consistent semantics. If sources only federate the recorded metric `service:checkout_requests:rate5m`, **do not wrap it in `rate(recorded_gauge[5m])`**; query the recorded rate directly.

### 9.2. Using Recording Rules at the Source to Reduce Cardinality

On the source, instead of federating raw Counters per instance/route/status, pre-record:

~~~yaml
groups:
  - name: checkout-rate
    interval: 30s
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(checkout_requests_total[5m])
          )
~~~

On the aggregator:

~~~yaml
scrape_configs:
  - job_name: federate-recordings
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{__name__="service:checkout_requests:rate5m"}'
    static_configs:
      - targets: ["source-east:9090", "source-west:9090"]
~~~

The source external label `cluster` keeps the two clusters' output series distinct. A dashboard:

~~~promql
service:checkout_requests:rate5m

sum by (cluster) (
  service:checkout_requests:rate5m
)
~~~

reads **recorded rate values** directly; do not apply `rate()` again to a recorded series that is already an RPS Gauge. Note that because the recorded metric is computed at a 30s interval at the source, an aggregator scraping every 30s may miss **some evaluations** when schedules drift or gaps occur.

### 9.3. Preserving SLI Numerators and Denominators

To compute the system-wide HTTP 5xx ratio, never take a simple average of per-cluster ratios when traffic differs:

~~~text
east:  10 errors / 100 requests  = 10%
west:   1 error  / 900 requests  ≈ 0.111%
Average of two ratios:           ≈ 5.056%   (WRONG when combining traffic)
Correct for all 1,000 requests:  11 / 1000 = 1.1%
~~~

If source recording rules record **both rates** with matching scopes:

~~~yaml
groups:
  - name: checkout-sli-inputs
    rules:
      - record: service:checkout_requests5xx:rate5m
        expr: |
          sum by (service, environment) (
            rate(checkout_requests_total{status=~"5.."}[5m])
          )
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(checkout_requests_total[5m])
          )
~~~

then the aggregator can compute:

~~~promql
sum by (service, environment) (
  service:checkout_requests5xx:rate5m
)
/
sum by (service, environment) (
  service:checkout_requests:rate5m
)
~~~

Condition: only **one logical copy per source target**, no missing clusters, and aligned populations/cadences for numerator and denominator. When denominator is 0 or one side lacks series, handle No data/NaN explicitly; **do not** substitute 0% errors for missing data.

### 9.4. Multi-Tier Federation Does Not Recover Missed Samples

~~~text
Application → Source Prometheus (10s)
            → Regional Aggregator (30s)
            → Global Aggregator (60s)
~~~

More tiers mean more latency, coarser sampling steps, network hops, and failure points. The global aggregator **cannot reconstruct samples missed by the regional aggregator** just because the source still has them in its TSDB. If accurate second-level historical queries across clusters are needed, evaluate remote storage or a query layer instead of stacking coarse federation tiers.

### 9.5. Mislabeled Source Data Remains Wrong Downstream

Suppose the east source ingests `environment="staging"` for a production target due to broken target relabeling. `honor_labels: true` **preserves that mistake** into the aggregator; it is not a label-certification tool. Data contract quality must be enforced at the scrape source via accurate service discovery, target labels, metric relabeling, and schema validation.

## 10. Common Mistakes Mixing HA, Relabeling, and Metric Naming

### 10.1. Double-Counting Two HA Replicas

Two HA source replicas expose the same raw Counter. If the aggregator scrapes both with identical `cluster` but different `replica`:

~~~text
checkout_requests_total{cluster="east",replica="a",job="checkout-api",instance="api-a:8000"} ...
checkout_requests_total{cluster="east",replica="b",job="checkout-api",instance="api-a:8000"} ...
~~~

These series **do not merge into one**. Querying:

~~~promql
sum by (cluster) (
  rate(checkout_requests_total{cluster="east"}[5m])
)
~~~

counts both replicas whenever both have data. Never treat `honor_labels: true` as proof of HA deduplication. The solution is a dedicated query/dedup layer or a policy scraping **one active source** with monitored failover.

### 10.2. Multiple Sources Sharing Identical Label Identities

If sources in different clusters **lack a `cluster` label**, two series with the same metric name, job, instance, and other labels share the **same identity** at the aggregator. The TSDB may experience timestamp conflicts/out-of-order rejections or values bouncing between sources. Running source A and B in different pods does not separate their series; **identity is determined strictly by sample labels at ingestion**.

To fix this, attach cluster identity **at the source before federation** or establish explicit contract-based relabeling, then verify query histories. Never revert to `honor_labels: false` just to “separate two targets,” as that breaks original service `job/instance` semantics and breaks existing queries.

### 10.3. What Signal Does `exported_job` Carry?

When querying:

~~~promql
count by (job, exported_job) (
  checkout_requests_total
)
~~~

and seeing `exported_job="checkout-api"`, investigate whether a label collision occurred due to `honor_labels: false` or whether an exporter explicitly emits `exported_job`. Never guess meaning from the label name alone while ignoring source/target relabel configs.

A safe remediation workflow:

1. Inspect series before/after on source and aggregator.
2. Identify why the label was renamed.
3. Audit query/alert consumers relying on `job`.
4. Canary `honor_labels: true` in a test environment.
5. Migrate dashboards and rules in a controlled rollout.

### 10.4. Same Metric Name, Different Type or Semantics

East source emits `checkout_latency_seconds` as a Gauge; west emits the same name as a Counter, or uses `status="500"` inconsistently. Federation still pulls both series into the aggregator, yet `rate()` and aggregations produce **invalid results**.

`honor_labels: true` preserves labels only; it **does not make identically named metrics share the same type or unit**. Metric names, units, and label meanings must be standardized cross-cluster before aggregating.

### 10.5. Classic Histograms and Native Histograms

A classic latency histogram has `_bucket{le="..."}`, `_sum`, and `_count` series. Federation can select them with `{__name__=~"checkout_latency_seconds_(bucket|sum|count)"}`, ensuring:

- No required buckets for SLIs—especially key thresholds—are dropped.
- Sources share compatible bucket boundaries.
- `cluster` and `service` labels preserve logical identity.
- `histogram_quantile` operates on bucket rates aggregated properly with `le`.

Native histograms are a **different sample type**; federation output depends on transport format and Prometheus version. Never assume a pipeline or version supports native histograms just because float samples work; test end-to-end and check API warnings/infos when querying histograms.

### 10.6. Distinguishing Target Labels from Security-Boundary Labels

Labels like `tenant`, `organization`, or `environment` inside metrics **are not authentication mechanisms**. An untrusted exporter can spoof labels, and `honor_labels: true` even prioritizes them on target label collision.

Enforce access control at the network, authentication/authorization, scrape source, or query backend layers—not merely inside PromQL selectors. If `cluster` acts as an authorization boundary, enforce/validate labels from a trusted source rather than trusting arbitrary raw sample labels.

## 11. Docker Compose Lab: Directly Observing `honor_labels` Across Two Aggregators

### 11.1. Lab Goal and Scope

Create four services:

1. `exporter`: Python script simulating a checkout Counter and Gauge.
2. `source`: Prometheus scraping the exporter, with `external_labels.cluster="edge-east"`.
3. `central-keep`: Prometheus federating from `source` with `honor_labels: true`.
4. `central-default`: Prometheus federating from the same `source` with `honor_labels: false`.

Each Prometheus uses its **own TSDB volume**; never let two processes write to the same directory. UIs bind to host loopback only; this lab **must not expose Prometheus to the Internet**, run high-cardinality stress tests, or alter production configs.

~~~mermaid
flowchart LR
    EX["Exporter /metrics"] -->|"10s scrape"| SRC["Source Prometheus"]
    SRC -->|"GET /federate"| K["Central KEEP honor_labels=true"]
    SRC -->|"GET /federate"| D["Central DEFAULT honor_labels=false"]
    K --> QK["PromQL: job=checkout-api"]
    D --> QD["PromQL: exported_job=checkout-api"]
~~~

Expected core differences:

| Where queried | `job` | `instance` | `region` | Other labels |
| --- | --- | --- | --- | --- |
| Source | `checkout-api` | `exporter:8000` | `east` | `status`, `environment` |
| Central KEEP | `checkout-api` | `exporter:8000` | `east` | `cluster=edge-east`, `replica=a`, `federation_site=central-lab` |
| Central DEFAULT | `federate-east` | `source:9090` | `central` | `exported_job=checkout-api`, `exported_instance=exporter:8000`, `exported_region=east` |

**These are business-sample label examples.** Prometheus self-metrics—especially the federation target's `up`—follow a different label schema; verify this specifically in step 11.10.

### 11.2. Expected Synthetic Numbers

The exporter increments Counters every 5 seconds:

| Outcome | Events per 5s tick | RPS |
| --- | ---: | ---: |
| `status="200"` | 44 | 8.8 |
| `status="500"` | 2 | 0.4 |
| **Total** | **46** | **9.2** |

Theoretical error ratio:

\[
\frac{2}{46}\approx4.3478\%.
\]

Do not expect 9.2 RPS to match down to the decimal every second: source scrapes every 10s, aggregators every 15s, and the exporter ticks every 5s, so timing, extrapolation, and Counter resets on restart introduce slight variance.

### 11.3. `app.py`

~~~python
import time
from prometheus_client import Counter, Gauge, start_http_server

requests = Counter(
    "demo_checkout_requests",
    "Synthetic checkout request counter, not real HTTP traffic.",
    ["status"],
)
inflight = Gauge(
    "demo_checkout_inflight",
    "Synthetic in-flight request gauge.",
    ["route"],
)

ok = requests.labels(status="200")
err = requests.labels(status="500")
queue = inflight.labels(route="/api/checkout")

start_http_server(8000, addr="0.0.0.0")
tick = 0
while True:
    tick += 1
    ok.inc(44)
    err.inc(2)
    queue.set(tick % 9)
    time.sleep(5)
~~~

The Python Prometheus client exports Counter `demo_checkout_requests` as `demo_checkout_requests_total`; Gauge `demo_checkout_inflight` keeps its name. Use bounded `status` and route templates—**never** raw URLs or request IDs that cause cardinality explosions.

### 11.4. `source.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: edge-east
    replica: a

scrape_configs:
  - job_name: source-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: checkout-api
    static_configs:
      - targets: ["exporter:8000"]
        labels:
          service: checkout
          region: east
          environment: lab
~~~

`source` runs two scrape jobs. Application samples carry `job="checkout-api"`, `instance="exporter:8000"`, `region="east"`, `environment="lab"`; external labels `cluster` and `replica` are attached in federation data when applicable.

### 11.5. `keep.yml` — Aggregator Preserving Source Labels

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: central-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: federate-east
    metrics_path: /federate
    honor_labels: true
    honor_timestamps: true
    scrape_interval: 15s
    scrape_timeout: 10s
    params:
      'match[]':
        - '{job="checkout-api",__name__=~"demo_checkout_.*"}'
        - '{job="checkout-api",__name__="up"}'
    static_configs:
      - targets: ["source:9090"]
        labels:
          region: central
          federation_site: central-lab
~~~

Here we deliberately induce **collisions on `job`, `instance`, and `region`** between source samples and the federation target. `honor_labels: true` preserves `job="checkout-api"`, `instance="exporter:8000"`, and `region="east"`; `federation_site` does not collide and is added.

`honor_timestamps: true` underscores that the lab preserves original timestamps from federation output when provided; this setting is **independent** of `honor_labels`.

### 11.6. `default.yml` — Aggregator Prioritizing Target Labels

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: central-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: federate-east
    metrics_path: /federate
    honor_labels: false
    honor_timestamps: true
    scrape_interval: 15s
    scrape_timeout: 10s
    params:
      'match[]':
        - '{job="checkout-api",__name__=~"demo_checkout_.*"}'
        - '{job="checkout-api",__name__="up"}'
    static_configs:
      - targets: ["source:9090"]
        labels:
          region: central
          federation_site: central-lab
~~~

This test config demonstrates **default behavior**: colliding source labels become `exported_*`, while target labels take over `job`, `instance`, and `region`. Do not leave `honor_labels: false` as a production federation default merely because scrapes succeed: data is ingested, but the semantic contract is broken.

### 11.7. `compose.yaml` — Four Containers, Three TSDB Volumes

~~~yaml
services:
  exporter:
    image: python:3.12-slim
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  source:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/source.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=12h
    volumes:
      - ./source.yml:/etc/prometheus/source.yml:ro
      - source-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - exporter

  central-keep:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/keep.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=12h
    volumes:
      - ./keep.yml:/etc/prometheus/keep.yml:ro
      - keep-data:/prometheus
    ports:
      - "127.0.0.1:19090:9090"
    depends_on:
      - source

  central-default:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/default.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=12h
    volumes:
      - ./default.yml:/etc/prometheus/default.yml:ro
      - default-data:/prometheus
    ports:
      - "127.0.0.1:29090:9090"
    depends_on:
      - source

volumes:
  source-data:
  keep-data:
  default-data:
~~~

UIs:

~~~text
Source Prometheus:         http://127.0.0.1:9090/
Central KEEP honor_labels: http://127.0.0.1:19090/
Central DEFAULT labels:    http://127.0.0.1:29090/
~~~

**Lab-only:** `latest` images and runtime `pip install` are not reproducible like pinned digests. In production, pin Prometheus/Python versions, protect HTTP APIs with auth/TLS/network policies, and configure appropriate retention/disk/backups. Bind UIs to host loopback only; this is **not** multi-tenant security isolation, and containers on the same Compose network can still reach one another.

### 11.8. Starting Up, Validating Configs, and Checking Targets

In a **dedicated lab directory** containing `app.py`, `source.yml`, `keep.yml`, `default.yml`, and `compose.yaml`:

~~~bash
docker compose up -d
docker compose ps

docker compose logs --tail=40 exporter
docker compose logs --tail=40 source
docker compose logs --tail=40 central-keep
docker compose logs --tail=40 central-default

docker compose exec source \
  promtool check config /etc/prometheus/source.yml

docker compose exec central-keep \
  promtool check config /etc/prometheus/keep.yml

docker compose exec central-default \
  promtool check config /etc/prometheus/default.yml
~~~

Open `/targets` on all three UIs. Expect:

- `source` shows `checkout-api` pointing to `exporter:8000` and `source-self` pointing to `localhost:9090`.
- Each aggregator shows `federate-east` pointing to `source:9090` and `central-self`.
- Once Python installs the package and `source` has scraped, key targets turn **UP**.

Docker `depends_on` only orders Compose startup; it **does not guarantee the exporter or source is ready to serve**. If `up=0` appears briefly at startup, inspect logs rather than tweaking `honor_labels` to debug startup timing.

### 11.9. Step A — Verify Metrics and Labels at the Source

On **Source** (port 9090):

~~~promql
up{job="checkout-api"}

demo_checkout_requests_total{job="checkout-api"}

demo_checkout_inflight{job="checkout-api"}

sum (
  rate(demo_checkout_requests_total{job="checkout-api"}[2m])
)
~~~

Expected raw series carry:

~~~text
demo_checkout_requests_total{
  job="checkout-api",
  instance="exporter:8000",
  region="east",
  environment="lab",
  service="checkout",
  status="200"
}
~~~

If `cluster` and `replica` **do not show up in local queries**, do not treat that as a bug: those two labels are configured in `global.external_labels`. To verify the federation path properly, inspect the endpoint directly:

~~~bash
curl --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]={job="checkout-api",__name__=~"demo_checkout_.*"}'
~~~

In the response text, you should see `cluster="edge-east"` and `replica="a"` added by the source via external labels. Do not alter local series or the exporter to inject them a second time. If version behavior differs from expectations, inspect external label config and actual output before interpreting downstream labels.

### 11.10. Step B — Same Counter on Central KEEP vs. Central DEFAULT

On **Central KEEP** (port 19090):

~~~promql
demo_checkout_requests_total{
  job="checkout-api",
  instance="exporter:8000",
  region="east",
  cluster="edge-east"
}
~~~

Expect one series per `status`, along with `replica="a"` and `federation_site="central-lab"`. `job` and `instance` still identify the source service/instance.

On **Central DEFAULT** (port 29090):

~~~promql
demo_checkout_requests_total{
  job="federate-east",
  instance="source:9090",
  region="central",
  exported_job="checkout-api",
  exported_instance="exporter:8000",
  exported_region="east"
}
~~~

Counter values are still present, but source labels were moved into `exported_*`. Running on Central DEFAULT:

~~~promql
demo_checkout_requests_total{job="checkout-api"}
~~~

will typically return an **empty vector**, while `demo_checkout_requests_total{exported_job="checkout-api"}` returns data.

**Lab takeaway from this step:** `honor_labels: false` does not necessarily drop samples; it **alters identity** and breaks queries/alerts written against original `job`/`instance` labels.

### 11.11. Step C — Inspecting Both Layers of `up`

On **Central KEEP**:

~~~promql
# Can the aggregator scrape the source Prometheus?
up{job="federate-east"}

# Can the source scrape the checkout exporter?
up{job="checkout-api"}
~~~

These two vectors represent **two different scrape relationships**. `up{job="federate-east"}=1` does not mean every service managed by the source is UP. Here, source `up{job="checkout-api"}` is selected by `match[]` and federated across, while the aggregator's own target-level `up` is generated separately.

On **Central DEFAULT**, try:

~~~promql
up{job="federate-east"}

up{exported_job="checkout-api"}
~~~

`up{job="federate-east"}` can mix both the **federation target health** and federated `up` series whose `job` was overwritten. Always inspect **all labels** on each returned series—especially `exported_job` and `exported_instance`—to separate them.

**Major trap:** `sum(up{job="federate-east"})` is not the count of healthy source exporters when that selector mixes `up` metrics from different layers.

### 11.12. Step D — Verify Counter Rate/SLI Semantics Remain Intact

On **Source** and **Central KEEP**:

~~~promql
sum by (status) (
  rate(demo_checkout_requests_total{job="checkout-api"}[2m])
)

sum (
  rate(demo_checkout_requests_total{job="checkout-api",status="500"}[2m])
)
/
sum (
  rate(demo_checkout_requests_total{job="checkout-api"}[2m])
)
~~~

On **Central DEFAULT**, you must change the selector to `exported_job` to query the source business Counter:

~~~promql
sum by (status) (
  rate(demo_checkout_requests_total{exported_job="checkout-api"}[2m])
)
~~~

Once enough samples accumulate, expect roughly **9.2 RPS** total and an error ratio near **4.35%**. Minor discrepancies come from 10s source scrapes, 15s federation scrapes, 5s ticks, and `rate()` extrapolation. Both central datasets hold **different label identities** for the same underlying Counter unless scrape gaps occur.

**Never call `sum(demo_checkout_requests_total)` “RPS”**: that is the cumulative Counter sum, not a per-second rate.

### 11.13. Step E — Distinguish Timestamp Handling from Label Precedence

Keep `honor_timestamps: true` on both aggregators; `honor_labels` is the variable under test. Compare:

~~~promql
# On Source:
timestamp(demo_checkout_requests_total{job="checkout-api"})

# On Central KEEP:
timestamp(demo_checkout_requests_total{job="checkout-api"})

# On Central DEFAULT:
timestamp(demo_checkout_requests_total{exported_job="checkout-api"})
~~~

Depending on scrape phase and freshness, Central timestamps reflect the federated source sample rather than when Grafana ran the query. **Do not** conclude that `honor_labels` had no effect just because timestamps look similar; `honor_labels` controls **labels**, not requesting fresh timestamps.

Do not flip `honor_timestamps` off in the lab while comparing rates as a single-variable test; that alters timestamping too and obscures the cause of rate differences.

### 11.14. Step F — Simulating Source Exporter Scrape Failure

In the **dedicated lab**, pause the exporter:

~~~bash
docker compose stop exporter
~~~

Observe:

~~~promql
# On Source:
up{job="checkout-api"}

# On Central KEEP:
up{job="federate-east"}
up{job="checkout-api"}
~~~

After a few scrape cycles:

- Source sees `up{job="checkout-api"}=0`.
- Central KEEP still sees `up{job="federate-east"}=1` **because it can still reach `source`**.
- Central KEEP receives `up{job="checkout-api"}=0` for the source exporter if that metric is selected/received.
- The exporter's business Counters stop getting new samples, become stale, or lack enough points for `rate` over the window.

Start it again:

~~~bash
docker compose start exporter
~~~

The Python Counter resets when the process restarts; that is application behavior, **not caused by `honor_labels` or federation deleting old data**. `rate()` handles Counter resets per PromQL semantics.

### 11.15. Step G — Stopping the Source Prometheus Temporarily

~~~bash
docker compose stop source
~~~

On both aggregators, `up{job="federate-east"}` transitions to 0. This indicates a **federation scrape failure**, not necessarily that the checkout app stopped. Source business series stop updating on the aggregators while `source` is DOWN.

~~~bash
docker compose start source
~~~

Once recovered, the aggregators resume federating current matching samples on subsequent scrapes. **No automatic backfill** occurs for federation scrapes missed while `source` was unavailable.

### 11.16. Step H — Record Label Comparisons as Evidence

Use this table to capture Table-view outputs from each instance:

| Check | Source | Central KEEP | Central DEFAULT |
| --- | --- | --- | --- |
| Counter `job` | `checkout-api` | `checkout-api` | `federate-east` |
| Counter `instance` | `exporter:8000` | `exporter:8000` | `source:9090` |
| Counter `region` | `east` | `east` | `central` |
| `exported_job` | Absent unless exporter emits it | Absent in simple case | `checkout-api` |
| `exported_instance` | Absent | Absent | `exporter:8000` |
| `cluster` from source external labels | May be absent on local raw series | `edge-east` | `edge-east` |
| `federation_site` | Absent | `central-lab` | `central-lab` |

If your actual table differs, **inspect raw labels and configs**. A metric relabel rule, target relabel rule, or unusual exporter can change results. Never manually alter data to force the table to match.

### 11.17. Ending the Lab

~~~bash
docker compose down
~~~

By default, **named volumes** `source-data`, `keep-data`, and `default-data` **are not deleted** by `docker compose down`. If you restart later and still see old-schema history, those samples came from the retained volumes. Only delete **confirmed disposable lab data**; never run volume-destructive commands against production.

## 12. Changing `honor_labels` Mid-Stream: Migration Plan

### 12.1. Historical Data Is Not Relabeled Automatically

Suppose on day 1 the aggregator ran `honor_labels: false` and stored:

~~~text
checkout_requests_total{job="federate-east",exported_job="checkout-api",...}
~~~

On day 2 it switches to `true`, recording from then on:

~~~text
checkout_requests_total{job="checkout-api",...}
~~~

Nothing automatically rewrites `job` in older blocks to `checkout-api`. A Grafana query over “Last 7 days” will see **two sets of series with different identities** across the two intervals, or overlapping boundaries depending on windows and staleness.

### 12.2. Controlled Configuration Cutover Stages

1. **Inventory:** locate every dashboard, alert, and recording rule referencing `job`/`instance` on federated data.
2. **Baseline:** capture current configs, sample labelsets, series counts, and key query outputs.
3. **Canary:** stand up an isolated test aggregator as in the lab with `honor_labels: true` and proper source external labels.
4. **Compare:** query Source vs. Canary for the same metrics, timestamps, rates/SLIs, and distinct clusters/replicas.
5. **Standardize:** update selectors/rules to the `job=checkout-api`, `cluster=...` semantic contract.
6. **Rollout:** switch consumers and watch for No data, alert state changes, and created series counts.
7. **Preserve history:** do not delete old blocks; if transitional queries are needed, craft explicit compatibility queries scoped by time/schema.
8. **Rollback:** prepare a plan to revert config and communicate time-series impact; rolling back **also** creates another identity switch.

### 12.3. Watch Aggregations During the Transition Window

An overly broad sum query:

~~~promql
sum(rate(checkout_requests_total[5m]))
~~~

during a window where both old and new series exist can inadvertently add **two logical copies** across the cutover boundary. This is even riskier if old and new federation scrape jobs run in parallel pulling the same source with different label behaviors.

Never run two jobs ingesting identical input datasets and `sum` them all for SLO reporting without explicit deduplication/selection. During canarying, use a **separate Prometheus or isolated label namespace**, rather than mixing into the production aggregator prematurely.

### 12.4. Documenting and Assigning Label Ownership

Build a contract table:

| Label | Owned by | Meaning | Stable across federation? |
| --- | --- | --- | --- |
| `job` | Source scrape config | Business target group | Yes, with `honor_labels: true` |
| `instance` | Source target/relabel config | Application target | Yes, with `honor_labels: true` |
| `cluster` | Source external labels/policy | Cluster owning metrics | Yes, with valid source data contract |
| `replica` | Source Prometheus HA policy | Replica identity | Yes, **but does not deduplicate automatically** |
| `region` | Source instrumentation/target policy | Workload region | Preserved from source on conflict when `honor_labels: true` |
| `federation_site` | Aggregator target metadata | Where aggregator scraped from | Yes, if source does not emit the same label name |
| `environment` | Trusted source/target policy | Dev/staging/prod | Yes, when all sources share semantics |

Across the entire observability module, this label contract must hold consistently from **exporter → scrape source → federation → PromQL → recording/alerting → Grafana**. One silent label change can break the entire chain even while target `up` stays 1.

## 13. Monitoring Federation Quality and Data Identity

### 13.1. Separating Aggregator Health from Source Exporter Health

Two PromQL queries measuring **two layers** on Central KEEP:

~~~promql
# Reachability of the source Prometheus via /federate.
up{job="federate-east"}

# Health of the source's own checkout-api scrape, if metric up was selected.
up{job="checkout-api"}
~~~

If you monitor only `up{job="federate-east"}`, you can **miss** cases where `source` is running but the checkout exporter is DOWN. If you monitor only `up{job="checkout-api"}` without checking the federation target, missing data from a federation outage can look like “no applications exist anymore.”

### 13.2. Tracking Series and Sample Counts per Federation Scrape

~~~promql
# How many samples did the federation scrape pull?
scrape_samples_scraped{job="federate-east"}

# How many remain after metric relabeling?
scrape_samples_post_metric_relabeling{job="federate-east"}

# How long did the federation scrape take?
scrape_duration_seconds{job="federate-east"}

# Active Head series on the aggregator (requires self-scrape enabled).
prometheus_tsdb_head_series
~~~

Do not call `scrape_samples_scraped` samples/s; it is a **Gauge of samples from the most recent scrape**. For expected throughput:

\[
\mathrm{samples/s}_{\mathrm{federation}}
\approx
\frac{\mathrm{samples/scrape}}{\mathrm{scrape\ interval\ seconds}}
\]

assuming scrapes succeed and sample counts are steady. Actual aggregator append rate also includes self-scraping, recording rules, and other scrape jobs; cross-check with TSDB self-metrics.

### 13.3. Alerting When a Federation Target Goes DOWN

~~~yaml
groups:
  - name: federation-health
    rules:
      - alert: PrometheusFederationTargetDown
        expr: up{job="federate-east"} == 0
        for: 3m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Cannot scrape Prometheus federation source"
          description: "Check /federate, source, network, and scrape logs"
~~~

`for: 3m` is illustrative only; acceptable lag depends on cadence, detection goals, and network stability. If a target disappears completely from service discovery, **the `up` series may vanish**, so an alert checking only `up == 0` can miss it. You need an expected source inventory, heartbeat, or independent target-discovery monitoring.

### 13.4. Detecting Disappearance of a Source Job

In a setup where the checkout API target must always exist:

~~~promql
# Did any checkout-api up series appear within a 5-minute window?
absent_over_time(up{job="checkout-api",cluster="edge-east"}[5m])
~~~

If the series is completely absent over the window, this returns a vector to alert on. However, **it does not replace `up == 0`**: if `up` still has `0` samples, `absent_over_time` will not fire. You need both signals plus a reliable inventory of expected targets/clusters.

Do not run `absent_over_time` cluster-wide without a label contract: if a target stops matching the selector after a rename to `exported_job`, the alert will cry “missing source” even though data is simply under a different label.

### 13.5. Auditing the Active Label Schema

~~~promql
# Business series count by original job on Central KEEP.
count by (job, cluster) (
  demo_checkout_requests_total
)

# Detect exported_job groups if Central DEFAULT is still in use.
count by (job, exported_job) (
  demo_checkout_requests_total
)

# Count by region and cluster to spot mismatches before/after migration.
count by (cluster, region) (
  demo_checkout_requests_total
)
~~~

PromQL aggregations over absent labels remain valid yet group differently; **do not** infer from an empty `exported_job` group that no series exist: inspect raw labels in Table view and series counts by `job`.

### 13.6. Source Coverage Cannot Be Judged Solely from Present Series

Suppose expected clusters = east, west, apac; one day west drops out of discovery completely. Querying:

~~~promql
sum(rate(checkout_requests_total[5m]))
~~~

still returns valid RPS for east+apac, making overall traffic appear lower. Error ratios can even look “better” because west's data disappeared from both numerator and denominator.

Therefore, maintain an **independent expected source inventory** and verify coverage per cluster/service before trusting cross-cluster totals for SLOs or business reporting. `honor_labels: true` preserves identities of **received series**; it cannot conjure series from a completely missing source.

## 14. Performance, Cardinality, and Retention in Federation

### 14.1. Federation Adds Another Scrape + Ingestion Cycle

With 5 source Prometheus servers each returning 20,000 series every 15s:

\[
5\times\frac{20,000}{15}
\approx6,667\ \text{samples/second}
\]

on the aggregator from federation input alone. Adding 5 more sources with the same selectors scales ingestion nearly linearly in samples/s while increasing **series identities** based on labels.

**This is a rough estimate**, not a capacity benchmark. Source Prometheus servers must also execute `/federate` queries, serialize exposition, and transmit responses; the aggregator must parse, process labels, and write Head/WAL/chunks.

### 14.2. Overly Broad `match[]` Creates Costs on Both Sides

~~~yaml
params:
  'match[]':
    - '{__name__=~".+"}'
~~~

Selecting vast numbers of series causes:

- Higher query/exposition CPU on the source.
- Large HTTP payloads and elevated network ingress/egress.
- Longer aggregator scrape durations, risking timeouts or sample/body-size limit failures.
- Larger aggregator Head series/cardinality, WAL/compaction load, and RAM usage.
- Dynamic source labels leaking onto the aggregator, doubling observability burden.

**Never federate all metrics by default.** Push pre-aggregated KPIs/recording metrics into hierarchies; keep raw series selective for global alerts or specialized diagnostics with adequate resources.

### 14.3. Sample Limit and Timeout

In the aggregator's scrape config, you can configure:

~~~yaml
scrape_configs:
  - job_name: federate-east
    metrics_path: /federate
    honor_labels: true
    scrape_interval: 30s
    scrape_timeout: 20s
    sample_limit: 20000
    params:
      'match[]':
        - '{__name__=~"service:.*"}'
    static_configs:
      - targets: ["source-east:9090"]
~~~

`sample_limit: 20000` is an **illustrative value**, not a universal capacity number. Exceeding the limit causes the entire scrape to fail, **not Prometheus keeping the first 20,000 samples and succeeding**. Check docs for your version to confirm exact behavior and `up`/scrape-failure metrics.

Do not set `scrape_timeout` longer than the interval hoping to “wait it out”: scheduling, network, source load, and query contention still apply. For large workloads, narrow `match[]` and compute source recording rules instead of merely raising timeouts/limits.

### 14.4. Federation Labels Are Not Free

Adding a stable `cluster` label is usually **essential** to distinguish sources. However, attaching:

~~~text
federation_run_id="random-uuid-per-scrape"
~~~

to every series changes every identity continuously. That causes **extreme series churn**, threatening Head, WAL, and compaction. Labels like `cluster`, `region`, `environment`, and `federation_site` must have bounded, stable values—never timestamps or request IDs.

### 14.5. Source Scrape Cadence and Federation Cadence Determine Resolution

Example:

| Tier | Interval | Meaning |
| --- | --- | --- |
| Synthetic exporter tick | 5s | Counter increments in the app |
| Source scrape | 10s | Raw Counter samples stored in source TSDB |
| Regional federation | 30s | Scheduled selection of current series |
| Global federation | 60s | Scheduled pull of regional data |
| Grafana query step | 1m | Evaluation points returned to the dashboard |

These are **not interchangeable**. Changing Grafana's step from 1m to 5s does not manufacture extra samples at regional or global. Changing `honor_labels` does not create extra timestamps. When writing `rate[W]`, size `W` to the **cadence of the TSDB being queried** and potential gaps, not the initial exporter scrape interval.

### 14.6. Aggregator Local Retention Is Independent of the Source

If the source retains 15 days while the aggregator retains 48 hours, querying 15 days on the aggregator will not fetch older source blocks automatically. Federation does not reach back into source history blocks when a user selects a 15-day window.

If 90-day multi-cluster queries or outage backfill are required, evaluate capable long-term remote storage or query layers. `honor_labels: true` preserves metadata of **ingested samples**; it does not alter TSDB retention policies.

## 15. Security and Data Governance

### 15.1. `/federate` Is a Sensitive Data-Reading Endpoint

A source Prometheus can hold metric labels containing internal IPs, service identifiers, tenant names, business counts, or (with poor instrumentation) PII/secrets. Anyone allowed to query `/federate` with broad selectors can read numerous series.

Therefore, enforce:

- Network access restrictions on sources: private networks, firewalls/NetworkPolicies, reverse proxies.
- HTTPS/TLS and appropriate authentication between aggregator and source.
- Access controls governing who can edit `match[]`, relabel configs, and external labels.
- Clear ownership and data classification for federated metric families.
- Removal of PII/secrets from labels **at instrumentation/source** before federation.
- Monitoring of source query/exposition load to stop unauthorized clients from overloading it.

### 15.2. Authenticated Source Example

When the federation endpoint sits behind a reverse proxy accepting Bearer tokens:

~~~yaml
scrape_configs:
  - job_name: federate-secure
    metrics_path: /federate
    honor_labels: true
    scheme: https
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/federation-token
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
    params:
      'match[]':
        - '{__name__=~"service:.*"}'
    static_configs:
      - targets: ["source.internal.example:443"]
~~~

**Never** commit tokens, certificate private keys, or passwords to Markdown or config repositories. Provision secret files via a secret manager with read-only mounts and rotation. Never use `insecure_skip_verify: true` to “fix” trust-chain errors in production.

Merely placing `authorization` on the aggregator **does not guarantee** the source or proxy enforces credentials. Token validation and authorization policies must be configured on the serving endpoint/proxy/backend.

### 15.3. `honor_labels: true` Is a Label Trust Decision

With `honor_labels: true`, the aggregator trusts labels asserted by the source on collision with target labels. If an untrusted source emits:

~~~text
cluster="production"
team="security"
environment="prod"
~~~

even though it is actually a test instance, spoofed labels enter the aggregation tier and corrupt dashboards and alerts. Never use self-declared metric labels as **authorization rules**. Authenticate sources and enforce ownership and validation/normalization at trust boundaries.

### 15.4. PII and Cardinality Are Often the Same Bug

A label such as `user_email` or `session_id` exposes private data while creating huge cardinality explosions when federated. Switch to bounded route templates or status classes, keeping trace/request IDs in properly controlled logs/traces. Do not put secrets or tokens in metric `HELP` text or annotations assuming only labels need protection.

### 15.5. Never Expose Federation Endpoints Directly to the Internet

The lab uses host loopback. In production, multiple Prometheus endpoints share the same web listener: Query API, targets, configuration info, and federation. Secure the entire web surface with appropriate TLS, authentication, and network boundaries. Never leave `/federate` public merely because it uses HTTP GET, and never treat `honor_labels` as a security feature.

## 16. Troubleshooting: 18 Data-Identity Symptoms

| Symptom | Possible cause | Proper check |
| --- | --- | --- |
| `{job="checkout-api"}` empty on aggregator | `honor_labels: false` overwrote `job` with federation job | Label table, `exported_job` |
| `exported_instance` present, original `instance` missing | Source `instance` collided with federation target `instance` | Scrape config, raw source labels |
| Source has `region=east`, aggregator shows `region=central` | Target `region` won because `honor_labels=false` | `exported_region`; canary switching to `true` |
| `honor_labels: true` yet `job` still wrong | Source ingested wrong label or relabeling changed it | Source raw series, target/metric relabeling |
| `cluster` missing | Source `external_labels` missing or collision | Source config, `/federate` response |
| Two near-identical series with `replica=a/b` | Two HA replicas federated | Deduplication/selection policy |
| Cluster-wide RPS doubled after HA | `sum` added both replicas | Query labels, HA topology, selection |
| Aggregator `up=1` but exporter `up=0` | Two different scrape layers | `up{job=federate}` vs. `up{job=checkout-api}` |
| `up{job=federate}` mixes multiple meanings | `honor_labels=false` overwrote upstream `up`'s `job` | Check `exported_job`; separate layers |
| Source UP, aggregator `up=0` | Cannot call `/federate` | URL, network/TLS, source logs, selectors |
| Aggregator No data right after enabling | Not enough federation scrapes yet for range selector | `count_over_time`, source `up` |
| `rate[1m]` empty when federating every 60s | Window lacks two samples | Widen `W`, check gaps |
| Scrape timeout after widening `match[]` | Large payload / heavy source query | Scrape duration, sample counts, scope |
| Aggregator Head series spiking unexpectedly | Overly broad selector, dynamic labels | Head series, source cardinality, metric inventory |
| Recorded metric lost history after migration | New identity/schema did not backfill | Cutover date, raw labels, retention |
| 5xx ratio looks abnormally “good” after losing a cluster | Missing denominator/coverage | Expected inventory, `up`, per-cluster numerator |
| Native histogram query missing series | Format/version/mixed sample types | Raw federation output, API warnings/infos |
| Alerts route to wrong team after federation change | Aggregation/rule labels changed | Alert output, Alertmanager matchers |

### 16.1. Investigation Order Before Blaming TSDB Corruption

If a metric vanishes on the aggregator while still present on the source:

1. Is the aggregator `/targets` page scraping `/federate` successfully?
2. Does `match[]` select the intended series?
3. What does `/federate` on the source actually return?
4. Did `honor_labels` move `job/instance` into `exported_*`?
5. Do `external_labels` add `cluster` and `replica` as expected?
6. Did aggregator `metric_relabel_configs` drop the series?
7. Do range/rate queries have enough samples across federation cycles?
8. Did a migration, restart, or retention boundary split old and new schemas?

**Do not** start by deleting the WAL or editing TSDB blocks. In most federation incidents, data is present—just with **different labels, selectors, timestamps, or collection paths**.

### 16.2. When a Rollback Is Necessary

If a canary switching to `honor_labels: true` breaks alerts:

- Capture alert output labels, source/aggregator raw series, and timestamps.
- Check whether alert rules select the old or new `job`.
- Temporarily point consumers to a data source with a stable contract, if permitted.
- Roll back the config safely, understanding that **rolling back also creates series identities under the old schema**.
- Never delete historical samples directly to “clean up” schemas.
- Schedule a proper migration with owners, cutover window, and coverage/double-count monitoring.

## 17. Runbook for Designing and Deploying a New Federation Tier

### 17.1. Pre-Rollout Steps

1. **Goals:** define required global/recorded KPIs, SLOs to preserve, and query consumers.
2. **Inventory:** list source Prometheus servers and expected source targets/clusters.
3. **Label contract:** standardize `job`, `instance`, `cluster`, `environment`, `region`, `replica`, `team`; separate source metadata from aggregator metadata.
4. **Unique identity:** assign unique `cluster` values per source; standardize HA `replica` conventions to avoid unintended identity collisions.
5. **Scope:** craft `match[]` for needed data only; prefer source-side recording rules for hierarchies.
6. **Cadence:** align intervals/timeouts with rate/rule/alert needs without assuming federation stores all raw samples.
7. **Label precedence:** enable `honor_labels: true` for verified federation jobs and canary outputs.
8. **Security:** lock down endpoints and credentials; keep sensitive data out of labels.
9. **Capacity:** benchmark response samples/bytes, scrape duration, Head cardinality, network, and disk.
10. **Rules/queries:** validate SLI numerators/denominators, eliminate HA double counting, verify alert routing owners.
11. **Failover:** test losing an exporter, a source Prometheus, and an aggregator; verify `up`/absence/freshness alerts.
12. **Rollback:** document the schema migration plan and when dual-run ends.

### 17.2. Post-Rollout Steps

1. Check aggregator `up{job="federate-..."}` and source exporter health separately.
2. Compare sample series between source and aggregator: metric name, labels, sample timestamps, Counter rates.
3. Verify `exported_job`/`exported_instance` are absent or present only where expected.
4. Check `cluster`/`replica` uniqueness across the entire dataset.
5. Measure scrape duration, sample count, Head series, and query/rule SLOs.
6. Run an end-to-end incident canary for critical alerts.
7. Verify data coverage handling when a source stops discovery or federation fails.
8. Document contracts and consumers in operational docs.

### 17.3. Stop / No-Go Criteria

Do not go live if:

- Source identity is ambiguous or multiple clusters share `cluster`.
- Service-wide alerts/rules double-count two HA replicas.
- `match[]` accidentally pulls all raw series, exceeding measured capacity.
- Critical dashboards/alerts lose data on label rename without a migration plan.
- Federation target `up` cannot be distinguished from source exporter `up`.
- `/federate` lacks access controls or sensitive data leaks into the aggregation tier.

## 18. Self-Check Questions and Exercises

1. Why can a Counter's `job` change to `federate-east` when passed through an aggregator?
2. In Prometheus, what components define a time series's identity?
3. Do `job="checkout-api"` on a source sample and `job="federate-east"` on a federation target describe the same entity?
4. What problem does `honor_labels` solve, and what is its typical default value?
5. When `honor_labels: false`, under what names are source `job`/`instance` stored when colliding with target labels?
6. With `honor_labels: true`, are non-colliding target labels dropped too?
7. If source `region=east` and federation target `region=central`, which `region` does the final series have when `honor_labels: true`?
8. With the same inputs as question 7 but `honor_labels: false`, what label names and values appear?
9. Is `exported_job` guaranteed to be the true exporter job in all situations?
10. Does setting `honor_labels: true` on an aggregator automatically guarantee all source labels are accurate?
11. What endpoint and HTTP method are normally used to scrape federation?
12. Is `match[]` configured on the source or in the aggregator's federation scrape job?
13. Do two `match[]` entries mean the intersection of two conditions or the union of result sets?
14. Can `sum(rate(metric[5m]))` be put directly into `match[]` as an instant vector selector?
15. To federate a pre-aggregated rate, what step should be done at the source?
16. How does federation differ from remote write regarding who initiates the connection?
17. Does federation automatically backfill all source TSDB history when first enabled?
18. Source scrapes every 10s, aggregator federates every 60s; does the aggregator receive every 10s raw sample from the source?
19. Which two dimensions of a sample do `honor_labels` and `honor_timestamps` govern?
20. How do `relabel_configs` and `metric_relabel_configs` differ in when they execute?
21. If `metric_relabel_configs` on the aggregator drops a metric, does the source send a smaller `/federate` network payload?
22. Why is cluster identity necessary when multiple clusters reuse IP ranges and `job`/`instance` names?
23. How does `global.external_labels` normally behave with local raw series?
24. If a source metric already carries `cluster`, should external label `cluster` be assumed to overwrite it?
25. Source replicas A/B have different `replica` labels; does `honor_labels: true` deduplicate them?
26. Why is `sum without(replica)` usually wrong when summing the same Counter across two HA replicas?
27. Distinguish sharding from HA replication when both involve multiple Prometheus servers.
28. How do `up{job="federate-east"}` and `up{job="checkout-api"}` differ on Central KEEP?
29. If federation `up=1` yet checkout exporter `up=0`, which layer has the issue?
30. If federation `up=0` while the source exporter is running, can the aggregator see new business samples?
31. Why can `up{job="federate-east"}` on Central DEFAULT mix two different kinds of `up`?
32. A source keeps 15 days while the aggregator keeps 48h; does a 7-day query on the aggregator fetch 7 days from the source?
33. What risks does a `match[]` selector `{__name__=~".+"}` pose for source and aggregator?
34. Is `scrape_samples_scraped` a samples/s Counter?
35. Why can switching `honor_labels: false` to `true` create new series identities and make a 7-day query discontinuous?
36. When both old and new label schemas exist during migration, in which direction can `sum(rate(metric[5m]))` err?
37. In the lab, which two `status` label values does `demo_checkout_requests_total` from the exporter have?
38. In the lab, how often does the source scrape the exporter, and how often do the aggregators federate?
39. Compute theoretical total RPS and error ratio when every 5s there are 44 status-200 requests and two status-500 requests.
40. Name three labels expected to stay unchanged on Central KEEP yet change roles on Central DEFAULT.
41. On Central DEFAULT, which query finds the Counter originating from job `checkout-api`?
42. Where are `cluster="edge-east"` and `replica="a"` configured in the lab?
43. Why is `federation_site="central-lab"` still attached even when `honor_labels: true`?
44. Why should you never use a per-scrape changing `federation_run_id` as a label?
45. To compute a cluster-wide 5xx ratio, should you average east=10% (on 100 req) and west≈0.111% (on 900 req)?
46. When a cluster disappears from discovery, does `sum(rate(...))` automatically report a coverage error?
47. What case can an alert `up{job="federate-east"} == 0` miss?
48. Why should self-declared metric labels like `tenant` not replace authentication?
49. If native histograms fail to pass through federation, which factors should you check?
50. Write five minimum steps to verify source and aggregator preserve source identity properly.

**Reference answers:**

- (1) Label collision: target `job` wins when `honor_labels=false`. (2) Metric name and full set of label pairs. (3) No; source job vs. job scraping the source Prometheus.
- (4) Controls precedence on label collision; defaults to `false`. (5) `exported_job` and `exported_instance`. (6) No, non-colliding target labels are still added.
- (7) `east`. (8) `region=central` and `exported_region=east`. (9) No; depends on collisions and label schema.
- (10) No, it only preserves source values without validating accuracy. (11) `GET /federate`. (12) In the aggregator's scrape config.
- (13) Union of selectors. (14) No; create a recording rule and select the recorded series. (15) Recording rule at the source and federate its output.
- (16) Federation is pulled/scraped by the aggregator; remote write is pushed by the sender. (17) No. (18) No; federation pulls instant samples at its own cadence.
- (19) Labels/identity vs. timestamps. (20) Target relabeling runs pre-scrape; metric relabeling runs post-scrape before ingestion.
- (21) No; the response body was already fetched and parsed before metric relabeling. (22) Prevents identical series identities colliding at the aggregation tier.
- (23) Added on external communication; not necessarily visible in local raw queries. (24) No; understand addition/non-overwriting rules and verify output.
- (25) No. (26) It adds both copies, roughly doubling RPS. (27) Sharding partitions target sets; HA replicas scrape the same dataset into separate TSDBs.
- (28) Federation scrape path vs. source scraping the checkout exporter. (29) The source cannot scrape the exporter even though the aggregator can reach the source.
- (30) No new samples arrive from the source during the outage; older samples may remain within query/lookback limits. (31) Upstream `up`'s `job` was overwritten with the federation target job.
- (32) No, the aggregator has only the retention/data it ingested. (33) Selects a huge dataset, spiking query/source/network/ingest/cardinality load.
- (34) No, it is a Gauge of samples in the latest scrape. (35) New label identities do not rewrite historical blocks.
- (36) It can double-count logical input while both schemas coexist. (37) `status=200` and `status=500`.
- (38) Source 10s, central 15s. (39) `46/5=9.2 RPS`, error ratio `2/46≈4.35%`.
- (40) `job`, `instance`, `region`. (41) `demo_checkout_requests_total{exported_job="checkout-api"}`.
- (42) `global.external_labels` in `source.yml`. (43) It does not collide with source labels.
- (44) Creates a new series every scrape, driving up churn/Head/WAL. (45) No; correct is `(10+1)/(100+900)=1.1%`.
- (46) No; it sums only remaining visible series. (47) Target vanishing from discovery completely so no `up` series exists.
- (48) Labels do not authenticate callers and can be spoofed. (49) Versions, negotiation/exposition format, sample types, and warnings/infos.
- (50) Inspect source raw labels; inspect source `/federate`; check external labels and `honor_labels`; compare Central KEEP/DEFAULT queries; verify source coverage, no-dedup, and alert semantics.

## 19. Operational Checklist Before Enabling Federation

### 19.1. Source and Label Design

- [ ] Confirmed which cluster/region/environment each source Prometheus belongs to.
- [ ] `global.external_labels` sets unique, stable `cluster`; `replica` identity follows a clear convention.
- [ ] Original `job`, `instance`, `service` labels and source ownership documented.
- [ ] No `cluster` collisions from exporters emitting conflicting namespace labels.
- [ ] No dynamic IDs, PII, or secrets in metric labels, metadata, or names.
- [ ] Standardized metric names, types, units, and histogram bucket schemas.

### 19.2. Federation Scrape Config

- [ ] `metrics_path: /federate` accurate and source reachable.
- [ ] `params.'match[]'` selects only needed data with clear owners/consumers.
- [ ] `honor_labels: true` set for trusted federation scrape jobs.
- [ ] Checked `job`/`instance`/`region` label collisions and `exported_*` creation.
- [ ] `honor_timestamps` chosen deliberately, not confused with `honor_labels`.
- [ ] `relabel_configs` handles targets; `metric_relabel_configs` filters samples intentionally.
- [ ] Scrape interval/timeout and sample/body size limits sized to data and latency.
- [ ] Aggregator target labels do not reuse names carrying different meanings at the source.

### 19.3. Queries, Rules, and Grafana

- [ ] `job="checkout-api"` and `instance` queries on the aggregator still point to the source app.
- [ ] Federation target `up` is distinguished from source exporter `up`.
- [ ] Recording rules and Grafana panels do not depend on unexpectedly rewritten labels.
- [ ] Service-wide SLOs aggregate numerator/denominator properly, never averaging raw ratios.
- [ ] HA replicas are not double-counted; tested deduplication/active-source policy in place.
- [ ] Missing clusters are detected via independent coverage checks, never treating No data as zero.
- [ ] Recorded rate metrics are not wrapped in `rate()` again as Counters.
- [ ] Label schema changes have a cutover plan without assuming automatic history rewrites.

### 19.4. Capacity and Security

- [ ] Measured samples per federation scrape, query time, Head series, and network payload.
- [ ] All raw metrics and high-cardinality series are not federated by default.
- [ ] Source and aggregator have sufficient disk/RAM/CPU for peak and failover.
- [ ] `/federate` is protected with appropriate network/TLS/auth controls.
- [ ] Credentials live in a secret manager; `insecure_skip_verify` is never used in production.
- [ ] Untrusted sources cannot spoof `cluster`/`tenant` labels used for authorization.
- [ ] Alerts configured for source availability, aggregator scrape availability, and data coverage.
- [ ] Config rollback capability verified alongside post-change query/alert checks.

## 20. Official References and Conclusion

The links below cover authoritative concepts and syntax; always verify against the **exact Prometheus version you run**, especially for native histogram formats, scrape validation, and relabeling:

- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/) — `/federate`, `match[]`, hierarchical/cross-service federation, and `honor_labels: true`.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `scrape_configs`, `metrics_path`, `params`, `honor_labels`, `honor_timestamps`, relabeling, and limits.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/) — metric names, label identity, timestamps.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/) — `job` and `instance` in the collection model.
- [Prometheus — Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config) — target relabeling, label names, and `exported_*`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — defining recorded metrics to federate aggregated data.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — conditions, alert labels, and `for`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — selectors, lookback, staleness, and query semantics.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — `sum by`, `sum without`, and vector matching.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `count_over_time`, `absent_over_time`.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — TSDB/retention limits when adding an aggregation tier.
- [Prometheus — Remote storage integrations](https://prometheus.io/docs/prometheus/latest/storage/#remote-storage-integrations) — distinguishing federation from remote write/read and long-term storage.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/) — trust boundaries for endpoints, queries, and scrapes.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/) — bounded labels, metric classification, and cardinality reduction.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — PromQL data source and switching queries/dashboards.

**Conclusion:** In Prometheus federation, `honor_labels: true` is essential for **preserving meaningful labels from the source Prometheus**, especially `job`, `instance`, and metadata colliding with aggregator target labels. With the default `false`, colliding source labels are typically renamed to `exported_job`, `exported_instance`, or `exported_region`, breaking PromQL queries, recording/alerting rules, and Grafana dashboards even though samples still arrive. Still, **`honor_labels` is not HA deduplication, does not guarantee valid external labels, does not backfill history, and does not replace security or long-term storage**. A well-operated federation requires **unique source identities, a `cluster`/`replica` contract, bounded `match[]` selectors, data coverage checks, valid SLO math, and a migration plan**. Preserving data identity is preserving the true meaning of multi-tier observability.
