# Setting a Series Budget and Evaluating Cost Before Adding Metrics

In Prometheus, adding a metric is never just adding a single line of code. **Every distinct combination of metric name and label values creates a time series**, carrying memory, CPU, disk, network, remote-write, and query-latency costs. A seemingly small metric can expand into tens of thousands of series when multiplied by instances, routes, HTTP methods, outcomes, and histogram buckets.

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, this knowledge is foundational to operating scraping, service discovery, relabeling, PromQL, recording/alerting rules, TSDB, and Grafana dashboards without creating runaway load. This lesson belongs to the **Metric Design** chapter and answers a practical question: **before merging a pull request that adds a metric, how do you forecast the new series count, long-term cost, and scaling risks upfront?**

After this lesson, you will be able to:

1. Distinguish **current cardinality**, **newly created series**, **sample rate**, and **churn**.
2. Estimate the impact of metric type, labels, histogram buckets, scrape interval, and replica counts.
3. Establish a **series budget** with numbers, owners, alert thresholds, and an approval process.
4. Read TSDB statistics and write PromQL to reconcile forecasts against reality.
5. Decide whether to accept, revise, or reject a metric rather than waiting until the TSDB overloads.

## 1. The Unit to Budget: What Is a Time Series?

Prometheus identifies a time series by its **metric name + label set**. For example:

~~~text
http_requests_total{job="checkout",instance="api-1",method="GET",route="/cart",code_class="2xx"} 1200
http_requests_total{job="checkout",instance="api-1",method="POST",route="/cart",code_class="2xx"} 700
http_requests_total{job="checkout",instance="api-2",method="GET",route="/cart",code_class="2xx"} 1400
~~~

These three lines represent **three time series**, even with the same metric name. Each scrape appends a new sample over time to each active series rather than creating a brand-new series.

~~~mermaid
flowchart LR
  A["Metric name + label set"] --> B["One time series"]
  B --> C["Scrape t=0: sample"]
  B --> D["Scrape t=15s: sample"]
  B --> E["Scrape t=30s: sample"]
  F["New label value"] --> G["Different time series"]
~~~

Crucially: **sample count differs from series count**. Having 10,000 series scraped every 15 seconds ideally equals roughly **667 samples/second**; after one day that is **57.6 million samples**, even if the series count never changes.

### 1.1. Four Metrics That Must Be Kept Separate

| Concept | Definition | Primary Risk |
|---|---|---|
| **Active/Head series** | Series currently managed by the TSDB in the head; does not necessarily equal series returned by a single instant query | RAM, index, series management overhead |
| **Cardinality of a metric** | Number of distinct label combinations for that metric name | A single metric name generating too many series |
| **Ingestion rate** | Samples actually received per second | Ingestion CPU, WAL, disk, remote write, storage growth rate |
| **Series churn** | Rate of series creation and removal as labels/targets change | RAM, index, WAL, compaction pressure even when active series stay modest |

A series can drop out of instant PromQL results due to staleness while **not yet being freed from the head**. Therefore do not treat an instant **`count()`** expression as a perfect substitute for TSDB head statistics.

**High churn** differs from **high yet stable cardinality**: only 5,000 series might be "visible" at any instant, yet if a **session_id** label changes continuously, hundreds of thousands of distinct series can pass through in a single day.

### 1.2. Cost Drivers

~~~mermaid
flowchart TB
  L["Label combinations"] --> S["Time series count"]
  T["Targets and replicas"] --> S
  K["Metric type: Counter/Gauge/Histogram/Summary"] --> S
  S --> RAM["RAM / index / TSDB head"]
  S --> SR["Samples/second rate"]
  I["Scrape interval"] --> SR
  SR --> DISK["WAL + blocks + retention"]
  SR --> RW["Remote write / network"]
  S --> Q["PromQL fan-out / recording rules"]
  CH["Series churn"] --> RAM
  CH --> DISK
~~~

A series has no "fixed price." Cost depends on sample type (float vs. native histogram), label count and value lengths, sample count, scrape frequency, lifespan, compression, query patterns, and storage architecture.

## 2. Cardinality Forecasting Formula Before Writing Code

For a Counter/Gauge metric with **finite labels**, estimate maximum series on **one Prometheus server**:

~~~text
series_per_metric
  ≈ targets × product(cardinality of each distinguishing label per target)
~~~

When certain label combinations never occur in practice, multiplying those counts yields an **upper-bound estimate** assuming all combinations appear. Identify which labels are independent and which correlate.

Example Checkout service:

| Dimension | Expected Values | Notes |
|---|---:|---|
| **instance** | 12 | 12 scraped application replicas |
| **route** | 8 | Fixed route templates, never raw URLs |
| **method** | 3 | GET, POST, DELETE |
| **code_class** | 3 | 2xx, 4xx, 5xx |
| **job** | 1 | checkout-api; does not increase the product |
| **environment** | 1 | production; does not increase the product in this scope |

Maximum:

~~~text
12 instances × 8 routes × 3 methods × 3 code classes
= 864 series for one Counter/Gauge
~~~

Adding a new label like **tenant_id** with 500 values makes the ceiling jump to **864 × 500 = 432,000 series**. If tenant counts are unbounded and continue growing over time, 432,000 is merely a temporary milestone, not a safe ceiling.

### 2.1. Why Estimate by Design Maximum Rather Than Only Using a Snapshot?

A staging test with 2 instances, 3 routes, and almost zero 5xx errors might show very few series. Production has 12 instances, 8 routes, traffic hitting all status classes, and 3 availability zones. Your forecast should cover at least:

- **Steady-state baseline:** combinations active in production today.
- **Reasonable peak:** scale-out, traffic bursts, a feature adding new routes/statuses.
- **Contract upper bound:** values reachable if the product grows 3x or 10x.
- **Churn:** do any labels mint brand-new values per deploy, Pod, request, user, or session?

Do not mechanically multiply **current series × 2** if a label is inherently unbounded. Using route templates like **/orders/:id** holds at 1 value; emitting **/orders/12345** as a label scales series with order count.

### 2.2. Good Labels vs. Dangerous Labels

| Label | Usually Safe to Use? | How to Control |
|---|---|---|
| **method** | Yes | Values from a fixed enum |
| **status_class** | Yes | 2xx/4xx/5xx instead of exception messages |
| **route** | Conditionally | Fixed route templates; audit route count |
| **service**, **team**, **environment** | Yes | Standardized catalog |
| **instance**, **pod** | Necessary depending on layer | Budget for scale-out and rollout churn |
| **customer_tier** | Conditionally | Small category set, never customer ID |
| **user_id**, **session_id**, **request_id** | No | Keep in logs/traces instead of metric labels |
| **email**, user IP, URL with ID | No | Cardinality and sensitive-data risks |
| **error_message**, stack trace | No | Unbounded strings; use an `error_class` enum |
| **build_sha** | Conditionally | Multiplies series per deploy; prefer lifecycle-managed info metrics or deployment metadata |

Replacing **user_id** with a hash still yields nearly unique values and **does not solve cardinality**. Furthermore, labels must not store personal data or transaction details.

## 3. One Histogram Metric Can Cost Many Times More Than a Counter

### 3.1. Counters/Gauges Typically Create One Series per Label Set

With the 864-combination example, adding:

~~~text
checkout_requests_total{route,method,code_class,instance}
~~~

creates at most around **864 time series** (excluding any other system-added dynamic labels).

### 3.2. Classic Histograms Create Multiple Series per Label Set

Suppose we add **checkout_request_duration_seconds** as a classic histogram with **10 bucket boundaries (including +Inf)**. For each label set, the exporter normally emits:

- 10 **checkout_request_duration_seconds_bucket{le="..."}** series.
- 1 **checkout_request_duration_seconds_sum** series.
- 1 **checkout_request_duration_seconds_count** series.

Therefore:

~~~text
864 label combinations × (10 buckets + 2 sum/count series)
= 10,368 time series
~~~

If this duration histogram is a new metric **alongside** the existing requests Counter, the combined theoretical series footprint of both metrics is **10,368 + 864 = 11,232 series**.

**The `+Inf` bucket is still a bucket**—never forget it in your count. Verify exact boundaries in your client library; exporters may also emit auxiliary series like **_created**. Adding many buckets to a classic histogram for higher p95 accuracy directly increases series count.

Short example:

~~~text
checkout_request_duration_seconds_bucket{route="/checkout",le="0.1"} 240
checkout_request_duration_seconds_bucket{route="/checkout",le="0.3"} 510
checkout_request_duration_seconds_bucket{route="/checkout",le="1"} 650
checkout_request_duration_seconds_bucket{route="/checkout",le="+Inf"} 700
checkout_request_duration_seconds_sum{route="/checkout"} 90.0
checkout_request_duration_seconds_count{route="/checkout"} 700
~~~

These are **6 float series** for one route label set using 4 buckets, not 1 series with 6 samples. Classic histogram buckets are cumulative over **le**.

### 3.3. Native Histograms Do Not Multiply Series by Buckets, Yet Have Per-Sample Cost

Native histograms normally store **count, sum, and buckets inside a single histogram sample**, rather than one float series per bucket. So for 864 label sets, there can be roughly **864 time series** instead of 10,368 classic histogram series. However, each histogram sample can be **substantially larger than a float sample**, with cost depending on bucket schema, resolution, real data, and remote-storage/query-backend support.

Never infer:

~~~text
Native histogram uses 1/12 as many series
=> guaranteed to use 1/12 the RAM, disk, and remote-write bytes
~~~

That reasoning is flawed because **series count** and **bytes/sample** are separate factors. Before adopting native histograms, benchmark client/Prometheus versions, sample sizes, throughput, and downstream compatibility.

### 3.4. Summaries Must Also Be Budgeted by Quantiles

A Summary typically has **_sum**, **_count**, and depending on client **Q** series with **{quantile="..."}** per label set. If the client exports 3 quantiles, the basic ceiling is:

~~~text
864 label sets × (3 quantiles + 2 counters)
= 4,320 time series
~~~

However, **client-calculated Summary quantiles cannot be aggregated across instances to produce a fleet-wide quantile**. Never choose Summary merely for fewer series than a classic histogram when you need a service-wide p95 SLO. Some clients, like Python's `prometheus_client`, do not emit quantiles for Summaries at all; verify actual behavior instead of assuming Q=3.

### 3.5. Initial Decision Matrix

| Metric Type | Series in 864-Labelset Example | Aggregatable Across Replicas? | Cost Factors to Check |
|---|---:|---|---|
| Counter/Gauge | 864 | Not applicable | Samples/s, label count |
| Classic histogram: 10 buckets + sum/count | 10,368 | Yes, via `rate(bucket)` and `histogram_quantile` | Bucket count, resolution, label count |
| Summary: 3 quantiles + sum/count | 4,320 | No, quantiles cannot be aggregated | Client CPU, Q, labels |
| Native histogram | ~864 | Yes, if schemas are compatible | Bytes/sample, schema, backend support |

Numbers illustrate upper bounds, not measurements from a live system. During migrations, an app might emit both classic and native histograms concurrently—when so, **count both footprints** rather than counting only one type.

## 4. From Series Count to Samples/Second, Retention, and Capacity

Ingestion upper bound for a stable series set emitting one sample per scrape:

~~~text
samples_per_second
  ≈ active_series / scrape_interval_seconds

samples_per_day
  ≈ samples_per_second × 86,400
~~~

If 10,368 Histogram series are scraped every 15 seconds:

~~~text
10,368 / 15           = 691.2 samples/second
691.2 × 86,400        = 59,719,680 samples/day
59,719,680 × 15 days  = 895,795,200 samples
~~~

Assuming a very rough **1.5 bytes/sample** compressed size for stable float series:

~~~text
895,795,200 × 1.5 ≈ 1,343,692,800 bytes
                  ≈ 1.25 GiB compressed sample data
~~~

This is **only the compressed sample estimate**, **not** total disk space to provision. Actual disk also holds the index, label symbols, head, WAL, m-mapped chunks, temporary compaction space, metadata, churn, and headroom. Prometheus storage docs mention roughly **1–2 bytes/sample** as a rule of thumb, yet that is a coarse estimate and must not be applied blindly to native histograms, sparse samples, or heavily churning labels.

There is no universal formula converting series count into RAM. Label count, label value length, newly created series rate, head chunks, recording rules, and query concurrency all affect usage. **Canary benchmarking under production-like load is mandatory if a metric will consume a sizable share of budget.**

### 4.1. What Does Changing `scrape_interval` Alter?

Increasing the scrape interval from 15 seconds to 30 seconds while holding everything else constant:

- **Series count stays nearly unchanged** (10,368 if all label sets remain active).
- **Ingestion rate drops roughly in half** from 691.2 to 345.6 samples/second.
- **Sample count** and time-dependent sample costs typically decline.
- **Time resolution degrades**; PromQL range windows and short-incident detection must be re-evaluated.

Widening the interval **never cures cardinality bugs** from unbounded labels. Nor does it automatically halve RAM, since the head still tracks active series and samples over a window.

### 4.2. Two HA Prometheus Replicas Double Collection Work

In an HA setup where Prometheus A and B both scrape the same targets, **A holds ~10,368 series** and **B holds ~10,368 series** under this assumption. Each server needs its own RAM/disk budget. Total local scraping and storage work doubles, while final remote storage volume depends on whether the receiving backend performs **HA deduplication**.

Never report **20,736 active series on a single Prometheus** if 10,368 series are actually duplicated across two independent TSDBs. Conversely, never forget both outbound streams when sizing remote-write bandwidth.

### 4.3. Recording Rules Create New Series Too

A recording rule such as:

~~~yaml
groups:
  - name: checkout-aggregates
    interval: 30s
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(checkout_requests_total[5m])
          )
~~~

creates series with the **remaining output labels** at the rule's evaluation interval. They **do not replace input series** unless you actively stop ingesting the raw data. Account for series generated by recording rules and internal alerting/observability metrics in your remaining budget.

In large systems, heavy queries over high-cardinality metrics also spike **CPU and transient query-engine RAM** even when disk has plenty of free space. Never equate "disk has space" with "PromQL is safe."

## 5. Treating a Series Budget as an Operational Guardrail

A **series budget** is the capacity quota allocated to a service team within a TSDB or storage backend, paired with monitoring, growth headroom, and escalation procedures when breached. It must be **grounded in real capacity**, not an arbitrary constant copied across every organization.

A practical policy usually spans multiple tiers:

| Budget Tier | Scope | Accountable Owner |
|---|---|---|
| **Prometheus instance/shard** | Total head series, sample rate, resource headroom per scraper | Observability/SRE |
| **Service/job** | Series produced by a service group or exporter | Service owner |
| **Metric family** | Per-metric ceiling for a large Counter/Histogram/Summary | Metric author |
| **Label dimensions** | Approved label list and maximum value counts | Developer + reviewer |
| **Churn budget** | New series per minute/hour from rollouts or label changes | SRE + platform |
| **Remote storage/tenant** | Ingestion, retention, and external backend quotas if applicable | Platform/storage owner |

**Never rely on series count alone in place of other limits:** a native histogram has fewer series yet larger samples; a complex PromQL query can burn heavy CPU even at moderate cardinality; an exporter with few series scraped very frequently still generates significant load.

### 5.1. Illustrative Budget Example

Suppose a production Prometheus has been capacity-tested in its current configuration, and operations sets these targets:

| Component | Example Value | Meaning |
|---|---:|---|
| Global Prometheus head series target | 200,000 | Internal planning cap, **not a default Prometheus limit** |
| Safety headroom for growth and incidents | 40,000 | 20% reserved for scale-out, new exporters, churn |
| Total budget allocated across teams | 160,000 | Avoid allocating 100% of nominal capacity |
| Checkout service budget | 12,000 | Series quota for this service |
| Observed checkout baseline series | 4,000 | Measured baseline, including existing metrics and related rules |
| Remaining headroom for checkout | 8,000 | Available capacity for additions |

A proposal to add a **10,368-series** classic histogram pushes checkout from **4,000 to 14,368**, exceeding its **12,000** budget. Reviewers have clear grounds to request a redesign before merge.

Dropping the **method** label from the duration histogram while keeping `method` on the request-rate Counter reduces the histogram's upper bound to:

~~~text
12 instances × 8 routes × 3 code_classes × (10 buckets + 2)
= 3,456 series

4,000 baseline + 3,456 new = 7,456 series
~~~

The revised design **fits inside the assigned quota** assuming accurate numbers and bounded labels. Reviewers must still check sample rate, churn, actual queries, and SLO impact. If the system genuinely requires per-method latency, a different metric design may be needed instead of blindly dropping the dimension.

### 5.2. Setting Thresholds

An illustrative policy might define:

- **Under 70% of budget:** normal; new metrics still state their upper bound and purpose.
- **70% to under 85%:** early warning; require explicit justification for each new dimension.
- **85% to 100%:** require owner/SRE sign-off with a load-reduction or capacity-expansion plan.
- **100% and above:** freeze new metrics unless an approved, time-bound exception with a remediation plan is granted.

These percentages are **sample policy tiers**, not Prometheus standards or defaults. Tune them using RAM/CPU/disk benchmarks, scraper replica counts, remote backends, and organizational growth rates.

**Budgets need review dates.** A quota sized for 12 replicas will not fit once autoscaling hits 80 replicas or retention extends from 15 to 90 days. The goal is blocking disproportionately costly metrics, not obstructing legitimate observability needs.

### 5.3. Should Budgets Track "Head Series" or "PromQL-Visible Series"?

An organization can track **Prometheus-level head series** alongside **service-level queryable series**, yet must never add or subtract those two numbers as if they were interchangeable:

- **prometheus_tsdb_head_series** measures TSDB head series per internal metric semantics.
- **count({job="checkout-api"})** counts series with samples at the instant-query timestamp, potentially omitting stale series.
- **Series churn** can keep recently stopped series lingering in the head.
- **Recording rules** spawn new metrics lacking **`job="checkout-api"`**, yet still consume resources.

Always specify the **exact metric definition and measurement source** in budget documents. Never quote a single "total series" number without stating whether it means head series, instant vectors, or series over a time range.

## 6. Measuring Cardinality and Cost Before and After Rollout

### 6.1. TSDB Status API

Prometheus exposes the endpoint:

~~~bash
curl -s 'http://localhost:9090/api/v1/status/tsdb?limit=20'
~~~

Typical statistics include:

- **headStats.numSeries:** total series in the TSDB head.
- **seriesCountByMetricName:** metric names consuming the most series.
- **labelValueCountByLabelName:** distinct value counts per label key.
- **seriesCountByLabelValuePair:** label/value pairs appearing in the most series.
- **memoryInBytesByLabelName:** byte size of label value strings as computed by the API, **not total process RAM for that label**.

Returned fields may vary slightly across Prometheus versions. Labels with huge value counts deserve scrutiny, though **isolated per-label value counts do not reveal exact label combinations**. For example, **route=8** and **method=3** do not guarantee all 24 combinations actually exist.

The API is an investigative tool, not the sole input for capacity forecasting. It can expose label data requiring access controls; on multi-million-series servers, exercise caution when calling heavy stats or large series-listing endpoints.

### 6.2. PromQL Queries for Measuring Present Series

**Count current series for the checkout job at query time:**

~~~promql
count({job="checkout-api"})
~~~

**Top metric names by series count within a job:**

~~~promql
topk(
  10,
  count by (__name__) (
    {job="checkout-api"}
  )
)
~~~

**Count only the checkout classic histogram sub-series:**

~~~promql
count(
  {job="checkout-api",
   __name__=~"checkout_request_duration_seconds_(bucket|sum|count)"}
)
~~~

**Count distinct `route` values with data on the checkout Counter:**

~~~promql
count(
  count by (route) (
    checkout_requests_total{job="checkout-api"}
  )
)
~~~

These **`count()`** queries reflect the instant vector visible to PromQL; they are not a complete inventory of every series created across retention. On large systems, **`count by (__name__)`** may scan many series: scope to a specific job/metric and watch query latency and timeouts.

### 6.3. TSDB Self-Monitoring Metrics

**Total head series:**

~~~promql
prometheus_tsdb_head_series
~~~

**5-minute new series creation rate:**

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

**Rate of series removed from the head:**

~~~promql
rate(prometheus_tsdb_head_series_removed_total[5m])
~~~

**Rate of samples appended to the head:**

~~~promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

**Example head series cap alert, with an illustrative threshold:**

~~~promql
prometheus_tsdb_head_series > 170000
~~~

When running multiple Prometheus replicas, filter by instance or group explicitly; never sum head series across HA replicas and compare against a **single-server** budget.

A spike in **series_created_total** while head series barely climbs still points to **high churn**. Hunt down which label is generating fresh values (Pod UID, request ID, dynamic path, error message...) rather than simply throwing more RAM at Prometheus.

### 6.4. Monitoring Per-Target Sample Volume

Prometheus emits scrape self-metrics such as:

~~~promql
scrape_samples_scraped{job="checkout-api"}
~~~

and:

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

**scrape_samples_scraped** is the sample count scraped before metric relabeling drops anything; **scrape_samples_post_metric_relabeling** shows samples remaining afterward. These are **per-target, per-scrape Gauges**, not samples/second Counters. You can sum samples across actively scraped targets in one scrape round:

~~~promql
sum(scrape_samples_post_metric_relabeling{job="checkout-api"})
~~~

Then divide by the scrape interval (when uniform across targets) to estimate samples/second. When intervals vary, targets fluctuate, or scrapes fail, cross-check directly against **rate(prometheus_tsdb_head_samples_appended_total[5m])** and ingestion metrics.

### 6.5. Observing Churn with Changing Label Patterns

Suppose a metric carries a **pod_name** label; each deploy deletes 20 old Pods and creates 20 new Pods. Head series does not automatically drop the moment old Pods vanish. If each Pod emits 200 metric series, one rollout can add roughly **4,000 new series** in the head before older series age out.

Measure:

1. **New head series rate** via the `created_total` Counter.
2. **Removal rate** and head series trajectory over time.
3. **Churning labels** via TSDB status stats and service discovery data.
4. **Rollout/autoscale timings** to correlate series spikes with system activity.
5. **RAM/WAL/compaction** if rollouts happen frequently.

Never rely solely on **`count by (pod)`** to claim zero churn, since it only shows series still returning samples at query time.

## 7. Designing Metrics That Keep Value While Cutting Cost

### 7.1. Trim Labels at Instrumentation Source

**Wrong:** emitting every raw URL as a label.

~~~text
http_request_duration_seconds{path="/orders/10001"} ...
http_request_duration_seconds{path="/orders/10002"} ...
http_request_duration_seconds{path="/orders/10003"} ...
~~~

**Better:** capture the route template from the routing framework:

~~~text
http_request_duration_seconds{route="/orders/{id}"} ...
~~~

Renaming **path** to **route** helps nothing if the value still holds IDs. Normalize **values**, restrict to an allowlisted route set, and assign a fallback like **"other"**.

Python example for a lower-cost Counter with bounded labels:

~~~python
from prometheus_client import Counter

REQUESTS = Counter(
    "checkout_requests_total",
    "Total HTTP requests handled by checkout",
    ["route", "method", "status_class"],
)

KNOWN_ROUTES = {"/checkout", "/cart", "/orders/{id}"}
KNOWN_METHODS = {"GET", "POST", "DELETE"}

def record_request(route_template: str, method: str, status_code: int) -> None:
    route = route_template if route_template in KNOWN_ROUTES else "other"
    normalized_method = method if method in KNOWN_METHODS else "other"
    status_class = f"{status_code // 100}xx"
    if status_class not in {"2xx", "4xx", "5xx"}:
        status_class = "other"

    REQUESTS.labels(
        route=route,
        method=normalized_method,
        status_class=status_class,
    ).inc()
~~~

Pass a **framework-verified `route_template`**, not a raw path rewritten with fragile string substitutions. When single-request debugging is needed, use structured logs/tracing with trace IDs; never put trace IDs in Prometheus labels.

### 7.2. Trim Dimensions by Operational Question

Before keeping any label, ask: "**Which alert, query, or operational decision needs this dimension?**"

Suppose checkout p95 duration needs breakdown by **route** and **code_class** but not by **method** because each route primarily uses one method. You can emit:

- Counter **checkout_requests_total** by route/method/code_class for traffic reporting.
- Histogram **checkout_request_duration_seconds** by route/code_class only for latency SLOs.

In the Section 5 example, dropping `method` from the histogram lowers its ceiling from **10,368 down to 3,456 series**, while the Counter retains method for traffic queries. That is an intentional design trade-off, not random label deletion.

### 7.3. Pick Just Enough Buckets for Your SLOs

Classic histograms only need buckets serving operational questions. If an SLO states **95% of requests under 300 ms**, include a **`le="0.3"`** bucket plus sensible neighboring boundaries to compute latency/SLO attainment. Never pile on dozens of extra buckets "just in case" if they blow the budget without adding insight.

Never remove the **`+Inf`** bucket: classic histograms use it to track total observations, and **`histogram_quantile()`** requires valid bucket structure. When trimming buckets, evaluate quantile interpolation error and alerting thresholds.

Native histograms can reduce classic bucket series, yet adopt them only after confirming **clients, scrapers, PromQL, remote write/storage, Grafana, and recording rules** all support them. Benchmark bytes/sample and query cost instead of counting series alone.

### 7.4. Avoid Metrics Scaling with Business Entities

Teams sometimes want a metric per customer, product, order, or file. Whenever entity counts scale with business activity, series counts scale right alongside them.

Lower-risk options:

- Aggregate by **customer_tier** or **region** if those groups are finite.
- Log detailed events or send to analytics stores instead of creating per-order series.
- Use tracing to inspect latency of individual transactions.
- When per-tenant SLOs are truly mandatory, design **dedicated tenant isolation, quotas, retention, and queries** in a suitable backend; never casually attach `tenant_id` to every metric on a small Prometheus.

Keeping a high-cardinality dimension **merely for a rarely opened dashboard** is almost always a poor trade against long-term cost.

## 8. Guardrails and Rollout Stop Conditions

### 8.1. Metric Relabeling Is Only a Post-Scrape Guardrail

You can drop an entire unwanted metric before TSDB ingestion:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ["checkout-1:8000"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_experimental_.*'
        action: drop
~~~

Metric relabeling shrinks samples **written to TSDB**, yet **does not eliminate metric generation cost in the app or scrape payload transfer**. The lasting fix is removing or fixing unneeded instrumentation at the source.

**Never blindly fix a `request_id` label with `labeldrop` after scraping.** Distinct series can collapse onto the **same name/labels**, causing duplicate samples or corrupted data. The right fix is **never emitting unbounded labels from the start**.

### 8.2. `sample_limit` Is a Circuit Breaker, Not an Optimization

Illustrative config:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    sample_limit: 20000
    static_configs:
      - targets: ["checkout-1:8000"]
~~~

**sample_limit** caps accepted samples **after metric relabeling for one scrape of one target** under that scrape config. Exceeding it fails the entire scrape; it **does not trim a few thousand excess series while keeping a partial dataset**. The 20,000 value here is not a universal recommendation.

Before enabling it, measure **scrape_samples_post_metric_relabeling**, verify variance across deploys/traffic, and alert before approaching the cap. Setting it too low forces **`up=0`** and drops all telemetry for the target.

### 8.3. Rollback Procedures Must Be Explicit

If a rollout pushes head series or sample rates past thresholds:

1. Identify the **new metric family** and label dimension driving growth via TSDB status API/PromQL.
2. Stop or roll back the offending instrumentation code, or disable the metric via feature flag if available.
3. In an emergency, intentionally drop the entire metric family via metric relabeling, knowing the source still builds payloads and dependent queries will go blank.
4. Check **`series_created_total`**, **`head_series`**, sample rate, and remote-write backlog post-rollback.
5. Expect **`head_series` not to drop immediately** even after samples stop arriving. Wait for head/compaction lifecycles; never wipe WAL or TSDB files just to "shrink it faster" without a recovery plan.
6. Update budgets and add CI/review checks to prevent recurrence.

Never delete TSDB data directly as a routine cardinality fix; doing so loses historical data and breaks monitoring while the series source remains active.

## 9. Review Process for a New Metric Before Merging a Pull Request

A healthy process makes **observability cost part of feature design**, just like reviewing APIs, database queries, or cache memory. Never wait until a metric hits production to ask how many series it produces.

~~~mermaid
flowchart TD
  N["New metric proposal"] --> U{"Clear operational use case?"}
  U -->|"No"| REJ["Skip metric / use logs or traces"]
  U -->|"Yes"| SPEC["Select type, labels, cardinality ceiling"]
  SPEC --> COST["Compute series, samples/s, retention, HA"]
  COST --> B{"Within budget?"}
  B -->|"No"| OPT["Trim dimensions/buckets or request capacity"]
  OPT --> SPEC
  B -->|"Yes"| CAN["Test on staging/canary"]
  CAN --> OBS{"Observed metrics match forecast?"}
  OBS -->|"No"| FIX["Roll back and revise design"]
  OBS -->|"Yes"| ROLL["Monitored rollout + owner"]
~~~

### 9.1. PR Metric Proposal Template

Before merge, a proposal should answer at minimum:

| Required Field | Checkout Example | What Reviewer Confirms |
|---|---|---|
| **Metric family** | `checkout_request_duration_seconds` | Consistent name and unit; does not duplicate existing metrics |
| **Purpose** | p95 latency by route and `code_class` | Tied to an actual dashboard, SLO, or incident workflow |
| **Type** | Classic histogram | Are buckets/quantiles truly needed, or is a Counter enough? |
| **Labels** | `route`, `code_class` | Bounded value domains and zero PII |
| **Max target instances** | 12 current; 36 projected peak | Accounts for scale-out and HA |
| **Bucket schema** | 10 buckets including `+Inf` | Aligned with SLO latency thresholds |
| **Series estimate** | 3,456 current, 10,368 at 36 instances | Fits budget even at peak? |
| **Scrape interval** | 15 seconds | How much does samples/s increase? |
| **Retention and remote write** | 15 days local, forwarded remotely | Byte cost and duplicate streams assessed? |
| **Churn** | Fixed `route` enum, `instance` turns over on rollout | Risk of frequent label turnover? |
| **Owner and rollback** | Checkout team, feature flag | Who responds if head series spikes? |
| **Measured evidence** | Staging/canary before vs. after | Real TSDB/scrape numbers provided? |

**Important:** 3,456 series across 12 instances climbs to **10,368 series at 36 instances** with all other dimensions fixed. A metric barely fitting today's budget may blow past it at peak. If budgets apply per Prometheus shard, state explicitly whether all 36 instances land on one shard or split across scrapers.

### 9.2. Review Outcome Categories

- **ACCEPT:** valuable use case, finite labels, peak forecast fits budget, canary confirms cost within bounds.
- **REVISE:** valuable metric, yet excessive labels/buckets, or math omits replicas and churn.
- **REJECT:** metric exists mainly to inspect individual users/requests, answers a question already handled by logs/traces, or uses unbounded labels with no fix.
- **EXCEPTION:** mandatory business requirement demanding high cardinality; requires formal approval, capacity increase or isolated retention/sharding, an expiration date, and dedicated monitoring.

A **documented exception** is far better than silently bypassing policy. On tested infrastructure budgeted for millions of series, a 5,000-series metric may be minor; on a small 30,000-series Prometheus, it is a major share. **Every threshold must reflect the specific system.**

### 9.3. CI and Quantitative Checks

You can automate checks for new metrics:

1. Build the app and capture a **/metrics** snapshot in a test environment across known label combinations.
2. List metric families, label names, and series counts produced by the test suite.
3. Check label keys against an allowlist/policy, rejecting labels like **`request_id`**, **`user_id`**, **`raw_url`**.
4. Multiply by projected **targets, routes, methods, statuses, buckets/quantiles** to derive the peak ceiling.
5. Compare against service and Prometheus shard budgets.
6. Verify the metric appears in dashboards/rules or links to an approved use case.
7. Attach the math as a PR artifact for review sign-off.

A startup snapshot **will not catch** series that appear only on rare errors, new routes, or data-dependent labels. Always **test worst-case bounds** and follow up with a production canary.

### 9.4. What Does a Canary Measure?

Capture a pre-rollout baseline under comparable load:

- **Head series:** `prometheus_tsdb_head_series`.
- **Series creation/removal rate:** `rate(prometheus_tsdb_head_series_created_total[5m])` and `rate(prometheus_tsdb_head_series_removed_total[5m])`.
- **New metric series:** `count` with metric selector or TSDB status API.
- **Samples per scrape:** `scrape_samples_post_metric_relabeling` per target.
- **Ingested samples/sec:** `rate(prometheus_tsdb_head_samples_appended_total[5m])`.
- **Prometheus CPU, RAM, and disk**; head/WAL/compaction metrics if exposed.
- **Remote write:** queue backlog, errors/retries, sender/receiver throughput.
- **PromQL:** query latency and dashboards/alerts consuming the new metric.

Roll out to a small target subset first, watching across at least several scrape intervals plus a deploy/scale event if rollouts drive churn. Never declare budget compliance solely because **`count(metric)`** on one staging target equals 10: production label combinations may not have appeared yet.

### 9.5. Recording Every Decision

A concise PR record can be stored like this (**review documentation example, not Prometheus YAML config**):

~~~yaml
metric_proposal:
  owner: checkout-team
  name: checkout_request_duration_seconds
  type: classic_histogram
  reason: "SLO latency by route and status class"
  labels:
    route: 8
    code_class: 3
  instances_current: 12
  instances_peak: 36
  bucket_series_per_labelset: 10
  additional_sum_count_series: 2
  series_current_estimate: 3456
  series_peak_estimate: 10368
  scrape_interval_seconds: 15
  service_budget_current: 12000
  rollback: "disable checkout latency instrumentation via feature flag"
  approvers:
    - service-owner
    - observability-owner
~~~

Here, the peak estimate exceeds the **entire service's** budget even if existing metrics stay flat. Thus this proposal **does not yet qualify for acceptance at peak**, even if the current estimate looks plausible. Reviewers should require fewer dimensions, scrape sharding, or proven allocated capacity.

## 10. Case Study: Which Option to Pick for Checkout Latency?

The Checkout team currently uses **4,000 series** out of a **12,000** budget on one Prometheus. Operational requirements:

- View request rate by method and status.
- Compute p95 latency by route and status class across all instances.
- Scale from 12 to 36 instances when needed.
- Avoid emitting extra series beyond what dashboards actually use.

Three options are under review:

| Option | Design | Estimate at 12 Instances | Risk |
|---|---|---:|---|
| **A** | Classic histogram: `route × method × code_class`, 10 buckets + sum/count | 10,368 series | Exceeds remaining 8,000-series headroom immediately |
| **B** | Classic histogram: `route × code_class`, 10 buckets + sum/count | 3,456 series | At 36 instances, this metric alone hits 10,368 series |
| **C** | Native histogram: `route × code_class` | ~288 series | Bytes/sample and backend support must be tested/benchmarked |

### 10.1. Decision Under Current Budget

Option A blows the budget:

~~~text
4,000 baseline + 10,368 = 14,368 series
14,368 - 12,000 = 2,368 series over budget
~~~

Option B trims labels, leaving:

~~~text
12 instances × 8 routes × 3 code_classes = 288 labelsets
288 × 12 series/labelset = 3,456 series
4,000 + 3,456 = 7,456 projected series
~~~

At a 15-second interval:

~~~text
3,456 / 15 ≈ 230.4 samples/second
230.4 × 86,400 = 19,906,560 samples/day
~~~

Compared to A, Option B saves **6,912 series** and roughly **460.8 samples/second** assuming all series scrape every 15 seconds. Dropping **`method`** from the latency metric leaves the existing per-method request-rate Counter intact.

**At the 36-instance peak**, however, Option B reaches **10,368 series** for the histogram alone, pushing total series with the 4,000 baseline to **14,368** even if other metrics do not grow. That still breaks the budget, requiring further action: approved capacity/sharding, trimming dimensions further, or trialing native histograms.

### 10.2. Is a Native Histogram Always the Best Choice?

Option C yields roughly:

~~~text
12 × 8 × 3 = 288 logical time series
36 × 8 × 3 = 864 logical time series at peak
~~~

It can drastically cut **time series count** compared to classic histograms, yet never assume proportional savings in written bytes. To pick C, verify:

1. The client library actually supports emitting native histograms.
2. The running Prometheus server supports ingesting and querying native histograms.
3. Remote write and external backends accept, store, and query them.
4. Recording rules, Grafana dashboards, and SLO alerts are written for **histogram samples**.
5. Real bucket counts, bytes/sample, query CPU, and accuracy near SLO thresholds are benchmarked.

A practical choice may be **Option B now + a roadmap toward C** if the current stack lacks full native-histogram support. Never pick Summary quantiles just to avoid bucket series when you need **fleet-wide p95**; per-client quantiles cannot be averaged validly across replicas.

### 10.3. Impact of Two HA Replicas and Remote Write

If Prometheus A and B both scrape all 12 instances:

- A holds ~**3,456 series** for Option B; B holds the same.
- Each TSDB ingests ~**230.4 samples/second** from this histogram.
- Local scraping and ingestion work doubles across the two Prometheus servers.
- The remote backend may receive **two data streams**; stored volume and billing depend on HA deduplication policies and the backend product.

If budgets are set per **single Prometheus**, assess each replica separately. If budgeted at the **remote backend**, include duplicate streams and actual ingest/dedup behavior.

## 11. Practice Exercise: Calculating a Budget and Reviewing a Metric

**Scenario:** an API service has 14 instances, 6 routes, 3 methods, and 4 status classes. A team proposes a classic duration histogram with **12 buckets (including +Inf)** plus **`_sum`/`_count`**. Expected scrape interval is **30 seconds**. The newly allocated quota for this metric is **8,000 series per Prometheus**.

### 11.1. Questions

1. Calculate label combinations if the histogram keeps `route`, `method`, and `status_class`.
2. Calculate the classic histogram series count; does it fit the 8,000-series budget?
3. Calculate upper-bound samples/second and samples/day at a 30-second scrape interval.
4. If **`status_class`** is dropped from the Histogram, what is the new series count? Does it fit the budget?
5. With native histograms and full backend support, what is the upper-bound **logical time series** count while keeping all three labels?
6. If **`request_id`** with ~250,000 distinct values per day is added, how big could series grow, and what is the alternative?
7. Suppose two HA Prometheus servers scrape the same targets. How many series must each server allocate for the chosen option? Should you add both servers' series together when comparing against the **single-server** 8,000 budget?

### 11.2. Answers and Explanations

**Question 1:**

~~~text
14 × 6 × 3 × 4 = 1,008 label combinations
~~~

**Question 2:** With 12 buckets plus 2 sum/count series:

~~~text
1,008 × (12 + 2) = 14,112 series
~~~

Exceeds the **8,000** budget by **6,112 series**. Reviewers must require a redesign or an approved exception/capacity increase.

**Question 3:** Assuming 14,112 series scraped every 30 seconds:

~~~text
14,112 / 30 = 470.4 samples/second
470.4 × 86,400 = 40,642,560 samples/day
~~~

This covers only the new histogram, excluding other metrics and recording rules. Actual ingestion is lower if not all label combinations appear.

**Question 4:** Removing **`status_class`** (4 values):

~~~text
14 × 6 × 3 = 252 label combinations
252 × 14 = 3,528 series
3,528 / 30 = 117.6 samples/second
~~~

This fits within the 8,000 budget at current scale, though verify whether SLOs still require breakdown by `status_class`. You can retain `status_class` on a separate requests Counter, or pick whichever label directly serves operational questions.

**Question 5:** With native histograms, assuming one series per label set:

~~~text
14 × 6 × 3 × 4 = 1,008 logical time series
~~~

Do not assume native disk usage is 1,008/14,112 of classic disk usage, because each histogram sample carries richer internal bucket data.

**Question 6:** **`request_id`** is nearly unique per request and spawns new series continuously. 250,000 values/day does not even include multiplication by other dimensions; combined with multi-bucket histograms, the footprint explodes. **Never add `request_id` to metric labels.** Use traces/logs for individual requests and keep metrics aggregated.

**Question 7:** Under the trimmed histogram option, each HA Prometheus scraping the same targets holds **3,528 series**. Both replicas combined hold 7,056 local series across two machines, yet each server still budgets only 3,528 series for this metric. Remote write may transmit two streams, so check the external backend's budget separately.

### 11.3. Hands-On Observation Exercise on Prometheus

When a lab or staging Prometheus is available:

1. Measure baseline **`prometheus_tsdb_head_series`** and post-relabeling samples by job.
2. Instrument an API Counter with finite labels and confirm it appears on **`/metrics`**.
3. Add a histogram with chosen buckets and generate requests in the lab covering the label combinations.
4. Use **`/api/v1/status/tsdb`** or **`count by (__name__)`** to observe **`_bucket`**, **`_sum`**, and **`_count`** series.
5. Record actual series counts and compare against your calculated upper bound; explain why actuals may be lower.
6. Run a scale-out or Pod label change and observe **`rate(prometheus_tsdb_head_series_created_total[5m])`**.
7. Test a scoped rollout on a few targets and compare CPU/RAM/disk, ingest rate, and queries before vs. after.
8. If projected cost exceeds budget, roll back instrumentation and verify ingestion rate drops; **never delete TSDB/WAL files manually**.

### 11.4. Completion Criteria

You have mastered this lesson when you can explain and calculate:

- One **labelset = one time series**; separate series count from sample count.
- Classic Histograms create **B+2 series per label set** when B is bucket count including `+Inf`; native histograms do not multiply series across buckets the same way.
- `scrape_interval` changes **samples/second**, not directly series count.
- **Head series** and **churn** differ from instant **`count()`** query results.
- Two HA replicas each need **separate local budgets**, while external storage accounts for HA deduplication.
- A new metric should be accepted only when **use case, labels, peak forecast, budget, canary, and rollback** are all clear.

## 12. Quick Reviewer Checklist

Before approving a metric, check:

- [ ] Does the metric answer a concrete operational question without duplicating existing telemetry?
- [ ] Are the name, unit, type, and labels clearly documented?
- [ ] Are `user_id`, `request_id`, raw URLs, emails, and free-form error strings absent from labels?
- [ ] Was the upper bound computed across all label dimensions and peak instance counts?
- [ ] Were classic histogram/summary sub-series multiplied accurately if used?
- [ ] Were samples/second calculated from scrape interval, retention, and HA replica counts?
- [ ] Were deployment/autoscale churn and recording-rule series factored in?
- [ ] Do existing series plus the new metric fit the TSDB scope's budget?
- [ ] Are canary/test evidence and rollback triggers documented?
- [ ] Do dashboards, PromQL, and alerting rules consume the new data properly?
- [ ] Has the owner committed to maintaining the metric and updating budgets as targets/labels grow?

If any of these are missing, request revisions on the PR rather than assuming a metric is "just a couple lines of instrumentation."

## Key Takeaways

1. **Every metric name + label set combination is a time series**; series count scales with the product of dimensions, whereas sample count scales with scrape frequency.
2. **Budget before adding metrics**: calculate baseline, peak, headroom, churn, and TSDB/remote-storage resources—never rely solely on a staging snapshot.
3. **Classic histograms multiply series by buckets**; native histograms reduce bucket series counts, yet still require benchmarking bytes/sample and checking ecosystem compatibility.
4. **Scrape interval and retention shape time-based cost** without fixing unbounded labels. Cutting cardinality inside instrumentation is usually most effective.
5. **Use the TSDB status API, PromQL, and scrape metrics** to verify forecasts; remember that head series, instant vectors, and churn measure different concepts.
6. **`sample_limit` and metric relabeling are guardrails**, not substitutes for sound metric design. Exceeding `sample_limit` fails the entire scrape.
7. **Every metric needs an owner, use case, cost forecast, canary, and rollback path.** That is the long-term operational contract of your monitoring system.

## References

- [Prometheus – Instrumentation: Do not overuse labels](https://prometheus.io/docs/practices/instrumentation/): guidance on avoiding unnecessary labels and cardinality risks.
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): designing names, labels, units, and avoiding unbounded labels.
- [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB, per-sample size rules of thumb, WAL, retention, headroom.
- [Prometheus – HTTP API, TSDB status](https://prometheus.io/docs/prometheus/latest/querying/api/): `headStats` and series/label stats by name.
- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `metric_relabel_configs`, `sample_limit`, and scrape limits.
- [Prometheus – Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): metrics generated by Prometheus after each scrape.
- [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/): trade-offs between histograms/summaries, quantile aggregation, and buckets.
- [Prometheus – Remote write tuning](https://prometheus.io/docs/practices/remote_write/): throughput and backlogs when shipping samples to external storage.
