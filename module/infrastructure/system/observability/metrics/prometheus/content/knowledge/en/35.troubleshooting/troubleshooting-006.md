# Empty Queries Due to Time Windows, Lookback, or Mismatched Labels

A Grafana dashboard for the <code>checkout</code> service suddenly shows **No data**. Prometheus Targets still reports the exporter as <code>UP</code>, and removing the <code>namespace="production"</code> filter brings the data back. Another panel has clear Counter samples, yet <code>rate(...[1m])</code> outputs no series after the scrape interval was changed to 60 seconds. Someone else works around it with <code>or vector(0)</code>, making the system display 0% errors when in fact no metrics remain to evaluate.

These three symptoms look alike yet lie at **three distinct boundaries**: *no samples inside the required time window*, *instant selector finding no valid sample within lookback/staleness*, or *label matchers/vector matching dropping every series*. Without locating the actual boundary, altering retention, bumping timeouts, or changing every label filter can silence critical alerts.

This lesson belongs to the **Troubleshooting** chapter of module **OBSERVABILITY_METRICS_PROMETHEUS**, building on the time-series model, scrape/discovery/relabeling, PromQL, recording/alerting rules, TSDB, and Grafana. The focus is **queries returning an empty vector or zero rows**, distinct from syntax errors, timeouts, value 0, or NaN. All hostnames, labels, and numbers illustrated are fixtures; operational commands are **read-only on authorized systems**.

> **Troubleshooting rule:** Never patch queries to force a 0, never widen lookback indefinitely, never delete TSDB data, and never alter production scrape configurations simply because a panel shows No data. First verify *where and when samples exist*, then inspect labels/selectors and the semantics of each operator.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish an **empty vector**, a sample with value <code>0</code>, <code>NaN</code>, a PromQL error, and an HTTP API error.
2. Understand instant query evaluation timestamps, the default ~**5-minute** lookback, and staleness markers.
3. Distinguish <code>metric[5m]</code>, <code>query_range</code> with <code>step</code>, subqueries <code>[5m:1m]</code>, and Grafana resolution.
4. Choose a <code>rate</code> window suited to the scrape interval, scrape gaps, and the minimum two-sample requirement.
5. Use <code>timestamp()</code>, <code>time()</code>, <code>count_over_time()</code>, <code>last_over_time()</code>, and <code>present_over_time()</code> to locate data.
6. Distinguish instant selector lookback from explicit range selectors and understand the effects of stale markers.
7. Inspect actual label keys/values, matchers <code>=</code>, <code>!=</code>, <code>=~</code>, <code>!~</code>, missing labels, and regex anchors.
8. Trace target labels across relabeling, metric relabeling, <code>honor_labels</code>, and recorded metric labels.
9. Diagnose vector matching <code>on()</code>/<code>ignoring()</code>/<code>group_left()</code> when both sides have data yet output is empty.
10. Understand how <code>up=0</code>, targets removed from discovery, unexported metrics, and wrong query labels differ.
11. Use Prometheus UI/HTTP API and Grafana Explore to compare the exact same datasource, timestamp, timezone, and query.
12. Write runbooks, test fixtures, checklists, and independent missing-data alerts considering HA/remote read and cardinality.

## 2. Matrix of Conditions Commonly Lumped Together as "No Data"

| Phenomenon | Example | Cause/meaning |
|---|---|---|
| **Empty instant vector** | <code>http_requests_total{service="ghost"}</code> → <code>[]</code> | Selector matches no valid sample at evaluation timestamp |
| **Sample equal to 0** | <code>up{job="api",instance="b"} = 0</code> | Target is known and that scrape failed |
| **NaN** | <code>0 / 0</code> | Syntactically valid math with no finite numeric value |
| **Query parse error** | Missing parenthesis | Engine rejects query, not an empty vector |
| **Many-to-many error** | Join RHS has duplicate keys | Invalid vector matching; engine errors out |
| **Query timeout/limit** | Query too expensive | HTTP API returns error/partial depending on system; not missing samples |
| **Rows lost after operator** | <code>A / B</code> with unmatched labels | Inputs exist; output filtered by matching |
| **Historical data exists** | Yesterday has data, now is empty | Series expired past lookback/staleness or exporter stopped emitting |
| **Grafana No data** | Wrong datasource or differing time picker | Unclear yet whether fault is TSDB or visualization layer |

**Initial rule:** A panel showing No data **does not** prove Prometheus deleted history. First ask: "Does PromQL return samples at a specific timestamp?"

## 3. Quick Diagnostic Flow: Gradually Relax Constraints

~~~mermaid
flowchart TD
  START["Dashboard/query returns empty"] --> API{"Raw metric instant query has data?"}
  API -->|No| TIME["Check UTC eval time, scrape, lookback, staleness"]
  API -->|Yes| LABEL["Relax label filters step by step"]
  TIME --> TARGET{"Target in Targets API?"}
  TARGET -->|No| DISC["Discovery/target relabel/removed"]
  TARGET -->|Yes, down| SCR["Scrape failure, target health, lastError"]
  TARGET -->|Yes, up| EXP["Metric in /metrics? metric relabel?"]
  LABEL --> OPER{"Both operator sides have series?"}
  OPER -->|No| MATCH["Wrong label selector/denominator/recording rule"]
  OPER -->|Yes| JOIN["Check vector matching and filters"]
  JOIN --> RESULT["Verify labels, values, timestamp, cardinality"]
  EXP --> RESULT
  SCR --> RESULT
  DISC --> RESULT
~~~

This ordering preserves one rule: **raw query first, operators second**. If the raw metric has samples while <code>sum</code>, <code>/</code>, or <code>and</code> turns empty, do not touch the exporter when matching is at fault.

## 4. Which Sample Does an Instant Selector Pick?

When sending:

~~~promql
http_requests_total{job="api",instance="a"}
~~~

Prometheus evaluates at timestamp <code>t</code>. For an instant vector selector, the engine looks up the **most recent sample at or before t**, within the **lookback** limit and provided no staleness marker ended the series. Default lookback in Prometheus Server is typically **5 minutes**, configurable via server flag <code>--query.lookback-delta</code> or HTTP API parameter <code>lookback_delta</code> (where supported by version/API).

Timeline example:

~~~text
10:00:00 sample = 120
10:01:00 sample = 125
10:02:00 sample = 130
10:03:00 scrape missed (no further samples)
10:07:30 instant query of metric at t=10:07:30
~~~

With **no stale marker** and lookback=5m, the last sample at 10:02:00 is 5m30s old, so the instant query returns an **empty vector**. Just after 10:02, the selector still picks the 10:02 sample inside the window, even though that Counter value is old. If a stale marker exists at 10:03, the series vanishes earlier; never treat 5m as a "mandatory grace delay" for every series.

## 5. Staleness Marker: Not a Sample with Value 0

Prometheus marks a series stale when a target or rule evaluation previously emitted the metric and stops doing so, or when a target disappears from discovery (exact timing depends on ingest path/version). After a stale marker, an instant query **does not fall back to earlier samples before the marker**. If fresh samples later resume for the series, instant queries see it again.

~~~text
t=0m    metric{pod="a"} 17
t=1m    metric{pod="a"} 19
t=2m    stale marker for metric{pod="a"}
t=3m    instant query => empty (not 0)
t=4m    metric{pod="a"} 23 resumes
t=4m    instant query => 23
~~~

Exporters attaching explicit timestamps can behave differently depending on configuration/`track-timestamps-staleness`; Prometheus docs note that series with their own timestamps follow distinct lookback behavior. Whenever behavior surprises you, inspect exposition timestamps, scrape metadata, and server flags instead of assuming every exporter shares identical semantics.

## 6. Explicit Range Selector Differs from Instant Lookback

These two expressions:

~~~promql
http_requests_total{job="api"}
http_requests_total{job="api"}[30m]
~~~

differ in result type and window:

| Expression | Type | How to read it |
|---|---|---|
| <code>metric</code> | Instant vector | Latest sample near t within lookback, honoring staleness |
| <code>metric[30m]</code> | Range vector | Samples within window (t−30m, t] |
| <code>last_over_time(metric[30m])</code> | Instant vector | Latest sample inside the range, potentially historical |
| <code>count_over_time(metric[30m])</code> | Instant vector | Number of samples inside the range (if any) |

A metric absent from instant queries **can still** hold non-stale samples inside a longer explicit range. <code>last_over_time(metric[30m])</code> can surface **an old value**, so use it for **diagnostics** rather than silently substituting history for current state and assuming the service is healthy.

## 7. Range Selector Boundaries in Prometheus v3

Prometheus v3 docs specify a **left-open, right-closed** interval:

~~~text
metric[5m] at 10:05:00
→ includes samples with timestamp > 10:00:00 and <= 10:05:00
→ sample exactly at 10:00:00 is excluded
~~~

The migration guide confirms v3 changed from v2's left-closed/right-closed behavior to left-open/right-closed for lookback and range selectors. This affects **tests placing samples right on boundaries**, especially when scrape interval equals window length and only a few samples exist.

Do not bump lookback or alter data because of one exact-boundary evaluation; check <code>t+1s</code>, inspect sample timestamps, and pin the Prometheus version when comparing tests.

## 8. <code>query_range</code> Is Not <code>[5m]</code>

Two parameters frequently confused:

~~~text
PromQL: rate(http_requests_total[5m])
API:    /api/v1/query_range?start=...&end=...&step=60s
~~~

- <code>[5m]</code> is the **data window for each `rate` evaluation**.
- <code>step=60s</code> is the **interval between successive engine evaluations of the same expression**.
- <code>start</code> and <code>end</code> define the **beginning/end of evaluation timestamps**.
- Range queries return a matrix where some timestamps hold samples and others do not; Grafana displays gaps if all evaluated points miss data.

For example, viewing the past 3 days with `step=1h` and `rate(...[1m])` can miss intervals with enough samples at the evaluation timestamps. Do not fix this by blindly shrinking `step` to minimum at high resource cost; align the `rate` window and panel resolution with scrape cadence.

## 9. `rate` Needs Enough Samples in Range

`rate(counter[W])` requires **at least two usable samples** inside the window for a series to compute a rate. With a **60s** scrape interval and **`1m`** window:

~~~text
Scrapes at 10:00, 10:01, 10:02...
Evaluate rate(counter[1m]) at 10:02
Range in v3: (10:01, 10:02]
→ includes sample at 10:02, excludes sample right at 10:01
→ only 1 sample → rate returns no series
~~~

This is an **empty vector**, not a Counter increasing by 0. With scrape jitter or one failed scrape, overly short windows fail to gather two samples even more often.

An operational rule of thumb sets the rate window to **at least roughly 4 × scrape_interval** (Grafana `$__rate_interval` models this depending on resolution settings), weighed against alerting goals: overly long windows delay signals and smooth out spikes.

## 10. Grafana <code>$__interval</code> and <code>$__rate_interval</code>

In Grafana's Prometheus datasource, two macros serve distinct purposes:

| Macro | Purpose | Usually depends on |
|---|---|---|
| <code>$__interval</code> | Query/aggregation resolution per dashboard width/time range | Panel resolution and time picker |
| <code>$__rate_interval</code> | Sensible window for calling <code>rate()</code>/<code>increase()</code> | Scrape interval and <code>$__interval</code> |

Panel example:

~~~promql
sum by(service) (
  rate(http_requests_total{service="checkout"}[$__rate_interval])
)
~~~

Macros are **substituted by Grafana before sending queries**, not standard PromQL syntax to paste straight into Prometheus's expression browser. When a panel goes blank, open Query Inspector to inspect the **post-interpolation PromQL, start/end/step, and datasource**. Pasting raw <code>$__rate_interval</code> into Prometheus UI returns a parse error rather than an empty vector.

## 11. First Test: Are Samples Present Right Now?

For a suspect metric:

~~~promql
http_requests_total

# Relax filters step by step in a controlled way.
http_requests_total{job="api"}
http_requests_total{job="api",service="checkout"}
http_requests_total{job="api",service="checkout",namespace="prod"}
~~~

If the first line returns many samples while the last returns empty, **a label filter is wrong**. If even the first line is empty, do not jump to concluding the metric never existed; check historical ranges, exact metric names, scrape status, and timestamps.

Run this in Prometheus expression browser **Table/Instant** view at the exact same timestamp `t`. In Grafana, record datasource UID and macro-interpolated query for direct comparison.

## 12. Measure "Sample Age" with <code>timestamp()</code>

~~~promql
# Age in seconds of currently present instant-vector samples.
time() - timestamp(http_requests_total{job="api"})

# Samples older than 90 seconds, while still inside lookback.
(time() - timestamp(http_requests_total{job="api"})) > 90
~~~

`time()` reflects the query evaluation timestamp; <code>timestamp(metric)</code> returns the timestamp of the selected sample. Use this subtraction to spot sources that stopped updating **while the series remains visible to instant selectors**.

**Critical limitation:** once a series goes stale or passes lookback, <code>timestamp(metric)</code> turns empty too, emitting no "huge age" row. Hence this is **not** a complete missing-target alert. Monitoring missing targets requires an expected inventory or independent monitoring.

## 13. Check History with <code>count_over_time</code> and <code>last_over_time</code>

~~~promql
# How many samples in the past 30 minutes per series?
count_over_time(http_requests_total{job="api"}[30m])

# Does a series have at least one sample in the past 30 minutes?
present_over_time(http_requests_total{job="api"}[30m])

# Latest sample within the window, for historical diagnostics.
last_over_time(http_requests_total{job="api"}[30m])
~~~

Interpretation:

| Instant selector | 30m range | Likelihood |
|---|---|---|
| Yes | Yes | Series still active or very recent sample; check timestamp |
| No | Yes | Series went stale/beyond instant lookback, history remains |
| No | No | Zero samples in 30m, or wrong metric name/labels |
| Yes | No | Anomalous if same source/time/window and sample is recent; check datasource/query timestamp, data types, boundary/version |

**Do not substitute <code>last_over_time</code> for live metrics in production unannotated:** it can cling to a value tens of minutes old and keep a dashboard falsely "green." It is great for confirming prior existence; proving an active workload still requires freshness/scrape signals.

## 14. Separate Current from Past Queries with <code>offset</code>

~~~promql
# One hour ago:
http_requests_total{job="api"} offset 1h

# Request rate as of one hour ago:
rate(http_requests_total{job="api"}[5m] offset 1h)
~~~

`offset` shifts the **selector's read timestamp**, not the dashboard time range. It must sit immediately after the vector/range selector; <code>sum(metric) offset 1h</code> is invalid syntax, whereas <code>sum(metric offset 1h)</code> is valid.

If <code>metric offset 1h</code> returns data while current time returns empty, possible causes include:

1. Job/target removed since then.
2. Exporter renamed metrics or labels.
3. Target went down/stale.
4. New data stopped ingesting due to metric relabeling/rule error.
5. Datasource queries historical storage differently (remote read/layer/cache).

**Never** use `offset` to silently replace live SLO data when the application requires fresh telemetry.

## 15. The <code>@</code> Modifier: Pin a Reference Timestamp

In PromQL supporting <code>@</code>:

~~~promql
# Evaluate at an illustrative Unix timestamp.
up{job="api"} @ 1735689600

# Also fixes evaluation point for a range selector.
rate(http_requests_total{job="api"}[5m] @ 1735689600)
~~~

When comparing **exact data at one instant** across Prometheus UI, HTTP API, and Grafana, pin an absolute timestamp or pass <code>time=...</code> to the instant API. This avoids a classic trap: two engineers running "now" queries 5 minutes apart and comparing results as if taken at the same moment.

Do not confuse <code>@</code> with <code>offset</code>: <code>@</code> pins an absolute instant while <code>offset</code> shifts relatively. Newer versions also add <code>start()</code>/<code>end()</code> for range query contexts; in runbooks meant to span multiple releases, prefer explicit fixed timestamps.

## 16. Use the HTTP API to Pin Query and Timestamp

On an authorized Prometheus without auth in a sandbox environment:

~~~bash
# Instant query at a specific RFC3339 UTC timestamp, independent of dashboard clocks.
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="api"}' \
  --data-urlencode 'time=2026-12-06T04:00:00Z'

# Range query over an illustrative 30m window, 1m step.
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(http_requests_total{job="api"}[5m])' \
  --data-urlencode 'start=2026-12-06T03:30:00Z' \
  --data-urlencode 'end=2026-12-06T04:00:00Z' \
  --data-urlencode 'step=60s'
~~~

Fields to check in HTTP API output:

- <code>status="success"</code> vs <code>"error"</code>.
- <code>data.resultType</code> as <code>vector</code>, <code>matrix</code>, or another type.
- Whether <code>data.result</code> is an **empty** array or holds a series with value <code>"0"</code>.
- Any <code>warnings</code>/<code>infos</code> returned: modern versions warn when mixed histogram/float samples are skipped.
- Actual timestamp of each sample and its labels.

**Security:** plain HTTP URLs here are for localhost sandboxes only. Production may require HTTPS, TLS, and auth; never expose config/targets APIs or Bearer tokens just to debug.

## 17. Controlled Widening with <code>lookback_delta</code>

Current APIs support a per-query parameter:

~~~bash
# DIAGNOSTIC ONLY to check whether an older sample sits within a wider window.
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="api"}' \
  --data-urlencode 'time=2026-12-06T04:00:00Z' \
  --data-urlencode 'lookback_delta=15m'
~~~

If the default query returns empty while raising `lookback_delta` surfaces a sample, there is likely an **aging sample** between those thresholds. However, once a stale marker is recorded, increasing `lookback_delta` **cannot cross** the staleness marker to resurrect old samples.

**Never configure multi-hour global lookback to hide scrape failures:** doing so makes stopped metrics look alive. Only increase it for legitimate sparse-sampling use cases with documented freshness policies and separate missing-data alerts.

## 18. Targets API: Missing Metrics Can Mean a Missing Target

~~~bash
# Read-only GET on an authorized Prometheus.
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

A target record exposes:

~~~text
scrapePool, scrapeUrl, labels, discoveredLabels
health, lastError, lastScrape, scrapeInterval, scrapeTimeout
~~~

Scenarios:

| Targets | <code>up</code> | Application metric query | Where to look |
|---|---|---|---|
| Target present, health up | 1 | Has data | Source healthy (check labels/time) |
| Target present, health up | 1 | Empty | Exporter stopped emitting metric; metric relabel/drop; wrong name |
| Target present, health down | 0 | Stale/empty | Scrape failed; read `lastError` (TLS, timeout, HTTP, parsing...) |
| Target gone via relabel/drop | May be empty | History may remain | Service discovery/target relabel |
| Target gone because resource deleted | Old `up` series goes stale | History may remain | Pod/service lifecycle; expected inventory |

**Important:** a target dropped from discovery does not necessarily get a final <code>up=0</code> sample; it simply vanishes after staleness. Therefore <code>up == 0</code> **is not guaranteed** to catch every "target disappeared" event.

## 19. Metadata API Can Still Show Labels of Old Series

Prometheus HTTP API supports:

~~~bash
# List labelsets matching within a time window (read-only).
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total' \
  --data-urlencode 'start=2026-12-06T03:00:00Z' \
  --data-urlencode 'end=2026-12-06T04:00:00Z'

# Label values currently in metadata:
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/label/job/values'
~~~

**Key pitfall explicitly stated in API docs:** <code>/api/v1/series</code> can return metadata for series holding **zero samples in the requested range** or marked deleted, depending on implementation. Thus "Series API lists the name" **does not prove an instant query at t has valid samples**.

Use the API to **discover actual label names/values**, then verify via instant selectors or <code>count_over_time(metric[W])</code> at specific timestamps. On large TSDBs, use narrow selectors rather than dumping all metadata, as the endpoint can be very expensive.

## 20. Label Matchers: Equality Differs from Regex

| Matcher | Meaning | Common mistake |
|---|---|---|
| <code>service="checkout"</code> | Exact string `checkout` | Production value is actually `checkout-api` |
| <code>service!="checkout"</code> | Not equal to `checkout` | Matches series **missing** the `service` label |
| <code>service=~"checkout\|billing"</code> | Full-value regex match | Expecting unanchored substring match |
| <code>service!~"checkout.*"</code> | Does not match regex | Retains series missing `service` |
| <code>namespace=""</code> | Empty or missing label | Not a test that `namespace` exists |
| <code>namespace=~".+"</code> | Non-empty value (>=1 char) | Excludes missing/empty labels |

Regex matchers in PromQL are **fully anchored to the whole label value**. Thus <code>service=~"api"</code> does not match <code>"checkout-api"</code>; write explicit patterns (e.g., <code>.*api.*</code>), preferring exact matchers whenever values are known.

Relax filters step by step and inspect **complete labelsets**. Overly broad matchers can return millions of series and strain RAM; keep ad-hoc lookups narrow and seek approval before heavy scans.

## 21. Missing Labels Differ from Empty Label Values

Suppose TSDB holds:

~~~text
http_requests_total{job="api",service="checkout"} 100
http_requests_total{job="api",service="checkout",namespace=""} 200
http_requests_total{job="api",service="checkout",namespace="prod"} 300
~~~

Selectors:

~~~promql
# Matches both series lacking namespace and namespace="".
http_requests_total{namespace=""}

# Matches series with non-empty namespace.
http_requests_total{namespace=~".+"}

# DOES NOT prove namespace label exists:
http_requests_total{namespace!="prod"}
~~~

PromQL treats any matcher **able to match an empty string** as matching series **that omit that label**. Hence filtering <code>namespace!="prod"</code> to find non-prod namespaces unexpectedly includes series missing `namespace` entirely. When debugging empty queries, test <code>namespace=~".+"</code> to confirm whether a label actually carries non-empty values.

## 22. Watch Regex Rules and Case Sensitivity

PromQL regex matchers are not case-insensitive by default. Two labels:

~~~text
environment="Production"
environment="production"
~~~

do not both match <code>environment="production"</code>. To check both variants diagnostically:

~~~promql
http_requests_total{environment=~"Production|production"}
~~~

Do not deploy uncontrolled <code>.*</code> regexes to paper over discrepancies. Usually the underlying problem is an **inconsistent label contract across teams**; the lasting fix is standardizing producer/relabel rules with owners while using targeted regexes during investigation.

In Prometheus v3, the <code>.</code> regex metacharacter matches newlines differently from v2; upgrading can broaden existing patterns. Never assume regex behavior stays completely unchanged across engine upgrades.

## 23. Wrong or Renamed Metric Names Also Cause Empty Results

Example:

~~~promql
# Legacy metric queried by old dashboard:
http_request_duration_seconds_bucket

# New instrumentation may emit another name:
http_server_request_duration_seconds_bucket
~~~

An exporter may switch from classic histograms to native histograms, rename a metric family, or a framework middleware may rename label <code>status</code> to <code>code</code>. When a selector returns empty, inspect **endpoint exposition** and real metric names before raising lookback.

To discover similar names in TSDB:

~~~promql
# Keep regex narrow to avoid materializing too many series.
{__name__=~"http_.*duration.*"}
~~~

When metric/label names contain Unicode or dots under OpenMetrics/new schemes, selector syntax varies by PromQL version. Consult matching release docs rather than forcing production metric renames when only the consumer contract needs updating.

## 24. Target Relabeling: Discovered Labels Do Not Automatically Persist

Kubernetes service discovery provides metadata like:

~~~text
__meta_kubernetes_namespace="prod"
__meta_kubernetes_pod_name="checkout-a"
__meta_kubernetes_pod_label_app="checkout"
~~~

<code>__meta_*</code> labels exist only during **discovery/relabeling** and are not stored on time series automatically. To persist `namespace`/`app`, explicit relabel rules are required:

~~~yaml
scrape_configs:
  - job_name: api-pods
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: app
~~~

This is an **illustrative config snippet**, not a complete production Kubernetes scrape config. If <code>__meta_kubernetes_pod_label_app</code> does not exist or its name was sanitized differently, output `app` will be missing.

When <code>http_requests_total{namespace="prod"}</code> returns empty, check target labelsets **post-relabeling**, not just Pod labels via <code>kubectl</code>.

## 25. <code>metric_relabel_configs</code>: Target UP While Metric Is Dropped

Two distinct phases:

~~~text
Discovery -> target relabel -> HTTP scrape -> metric relabel -> TSDB append
~~~

Example drop policy:

~~~yaml
scrape_configs:
  - job_name: api
    static_configs:
      - targets: ["api-metrics.example.internal:9100"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'http_debug_.*'
        action: drop
~~~

While the exporter emits <code>http_debug_requests_total</code>, Prometheus scrapes cleanly (`up{job="api"}=1`) yet omits storing that metric because post-scrape relabeling drops it.

**Critical:** <code>metric_relabel_configs</code> does not apply to Prometheus-generated series like <code>up</code>. Therefore <code>up=1</code> **does not prove** every exported application metric was ingested.

Check the gap between <code>scrape_samples_scraped</code> and <code>scrape_samples_post_metric_relabeling</code>, keeping in mind other sample types/mechanisms affect these counts depending on version; confirming a specific dropped metric requires checking active config and the raw endpoint.

## 26. <code>honor_labels</code> Can Rename Expected Labels

Suppose an exporter emits:

~~~text
requests_total{job="application",instance="app-01"} 50
~~~

while Prometheus scrapes the target with <code>job="scraper"</code>, <code>instance="10.1.2.3:9100"</code> and default <code>honor_labels: false</code>. On conflict, exporter-provided labels become:

~~~text
requests_total{
  job="scraper",
  instance="10.1.2.3:9100",
  exported_job="application",
  exported_instance="app-01"
}
~~~

With <code>honor_labels: true</code>, exporter labels override conflicting target labels per config. Dashboards filtering <code>job="scraper"</code> then return empty even though samples live under <code>job="application"</code>.

Never toggle <code>honor_labels</code> merely to rescue one dashboard, as it changes label ownership and collision risk job-wide. Inspect real labelsets and coordinate config/query changes with owners.

## 27. <code>external_labels</code> May Be Invisible in Local PromQL

Configuration:

~~~yaml
global:
  external_labels:
    cluster: cluster-a
    replica: prometheus-0
~~~

<code>external_labels</code> primarily attach when **Prometheus sends data externally** via remote write, federation, or alerts, where series do not already carry those labels. They **do not automatically attach to local TSDB series**.

Thus:

~~~promql
http_requests_total{cluster="cluster-a"}
~~~

can return empty in the **local Prometheus UI**, while matching via a remote query layer carrying external cluster labels. This is a classic reason why "Grafana datasource A shows data while local Prometheus datasource B is empty."

**Avoid adding <code>cluster</code> to local queries unless local samples or recorded metrics genuinely carry it.** Inspect each datasource and where external labels attach.

## 28. <code>sum by</code> and <code>sum without</code> Alter Output Labels

Suppose:

~~~text
http_requests_total{service="checkout",method="GET",instance="a",region="vn"}
http_requests_total{service="checkout",method="GET",instance="b",region="sg"}
~~~

~~~promql
sum by(service, method) (rate(http_requests_total[5m]))
~~~

intentionally retains only <code>service</code> and <code>method</code>. Meanwhile:

~~~promql
sum without(instance) (rate(http_requests_total[5m]))
~~~

preserves <code>region</code>, yielding **two series** instead of one. If a downstream query filters `region="global"`, output goes completely empty.

Compare explicitly:

~~~promql
sum by(service,method) (rate(http_requests_total[5m]))

sum by(service,method,region) (rate(http_requests_total[5m]))
~~~

to establish an **explicit label contract**. Never treat `without` as interchangeable with `by`.

## 29. Vector Arithmetic: Both Sides Having Data Can Still Return Empty

Suppose:

~~~text
# Left-hand side:
http_errors:rate5m{service="checkout",job="api"} 1

# Right-hand side:
http_requests:rate5m{service="checkout",job="frontend"} 4
~~~

Query:

~~~promql
http_errors:rate5m / http_requests:rate5m
~~~

**Returns empty**, because default vector-to-vector arithmetic pairs series having identical **labelsets (excluding metric name)**. Differing `job` values prevent matching even though both inputs exist.

If the contract permits matching solely on `service`:

~~~promql
http_errors:rate5m
  / on(service)
http_requests:rate5m
~~~

When each service has **one series per side**, expected output is <code>{service="checkout"} 0.25</code>. If one side holds multiple series per service, the engine raises a matching cardinality error; never treat <code>on(service)</code> as auto-aggregation.

## 30. How <code>on()</code>, <code>ignoring()</code>, and <code>group_left()</code> Differ

| Modifier | When to use | Pitfall |
|---|---|---|
| No modifier | Both sides share identical label keys and values | Any mismatched label like `job`/`instance` drops the pair |
| <code>on(service)</code> | Match strictly on `service` | Multiple RHS series per `service` → error |
| <code>ignoring(job)</code> | Ignore `job` when comparing matching keys | All remaining labels must still match |
| <code>group_left(label_team)</code> | Many LHS series match one unique RHS series | RHS must be unique per `on`/`ignoring` key |
| <code>group_right</code> | One unique LHS matches many RHS | LHS must be unique per key |

When diagnosing empty output, inspect each side:

~~~promql
count by(service,job) (http_errors:rate5m)
count by(service,job) (http_requests:rate5m)
~~~

Then compare meaningful labels. If both sides share `service` yet RHS lacks the expected join label, verify whether inputs or the join contract drifted. **Never abuse `group_left` to dodge duplicate keys:** duplicate RHS series per key usually causes an **error**, distinct from an empty vector.

## 31. Set Operators <code>and</code>, <code>or</code>, <code>unless</code> Match Presence

Example:

~~~text
LHS: container_cpu_cores{namespace="prod",pod="a"} = 0.8
RHS: kube_pod_status_ready{namespace="prod",pod="a"} = 0
~~~

Expression:

~~~promql
container_cpu_cores
  and on(namespace,pod)
kube_pod_status_ready
~~~

**Still retains** container CPU for Pod `a`, because set operator <code>and</code> evaluates **presence of a matching key**, not whether RHS value equals 0. To require Ready Pods:

~~~promql
container_cpu_cores
  and on(namespace,pod)
(kube_pod_status_ready == 1)
~~~

Now RHS value 0 is **filtered out first**, removing the corresponding LHS row. That empty result reflects a business filter, not missing raw metrics.

Similarly, <code>unless</code> drops LHS series present in RHS, and <code>or</code> unions series by matching labels. During debugging, evaluate RHS after each filter to spot where rows drop out.

## 32. Standard Comparison vs <code>bool</code> Modifier

Given:

~~~text
up{job="api",instance="a"} 1
up{job="api",instance="b"} 0
~~~

~~~promql
# Filter: retains only instance a.
up{job="api"} == 1

# Bool: returns a=1, b=0 (both existing series).
up{job="api"} == bool 1
~~~

With <code>bool</code>, **only existing/matching series** get 0 or 1; it never invents samples for vanished targets. Passing <code>== bool 1</code> straight into <code>count()</code> counts the 0 rows too. Count UP targets cleanly via:

~~~promql
count by(job) (up{job="api"} == 1)
~~~

**Caveat:** when zero targets are UP, <code>count by(job)(...)</code> returns no row for that job rather than 0. If a dashboard must display 0 for an expected job, design an explicit baseline/inventory and safe fallback.

## 33. <code>absent()</code> and <code>absent_over_time()</code> Have Specific Scope

~~~promql
# Are zero up series currently present for job api?
absent(up{job="api"})

# Were zero samples recorded for job api over 10 minutes?
absent_over_time(up{job="api"}[10m])
~~~

When no data matches, these return a sample with value=1 carrying labels extracted from equality matchers. When at least one matching series exists, they return an **empty vector**. Consequently:

- <code>absent(up{job="api"})</code> will not detect missing <code>instance="b"</code> as long as instance `a` emits a series.
- If a target exists and fails (`up=0`), <code>absent(up...)</code> stays silent because samples still exist.
- If an entire job disappears from discovery, `absent()` helps, yet an **expected job inventory** is still needed to tell deliberate scale-to-zero apart from outages.
- <code>absent_over_time</code> checks an explicit range; it stays silent while any sample exists inside the past 10 minutes.

Alerting on "one missing replica" requires knowing which replicas **ought to exist** via inventory/metadata/external checks, not merely counting surviving series.

## 34. Why <code>or vector(0)</code> Does Not Cure Every "No Data"

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
  or vector(0)
~~~

When the left side goes empty, this returns an **unlabeled** sample of value 0. That works for a scalar stat panel **only when domain semantics permit**. Yet:

1. If the exporter crashes, 0 looks indistinguishable from zero traffic.
2. When the left side carries **labels**, <code>vector(0)</code> has an empty labelset, producing **an unlabeled series** rather than backfilling missing `service`/`instance` dimensions.
3. Unlabeled fallback lacks `service` for proper Alertmanager/Grafana routing.
4. When input is `NaN`, <code>or</code> evaluates **series presence**, so it does not turn `NaN` into 0.

Therefore, **distinguish missing data from value=0 first** in your runbook before deciding presentation. If an SLI needs 0 during genuine zero traffic, derive it from a live source metric with clear baselines; alert separately on scrape unavailability.

## 35. Does Division Return Empty, 0, or <code>NaN</code>?

Given:

~~~text
errors{service="checkout"} = 0
all{service="checkout"} = 0
~~~

~~~promql
errors / on(service) all
~~~

The result is a **series with `NaN`** from 0/0, distinct from an **empty vector** caused by a missing denominator or mismatched labels.

| LHS | RHS | Result |
|---|---|---|
| value 0, service checkout | value 4, service checkout | value 0 |
| value 0, service checkout | value 0, service checkout | `NaN` |
| value 1, service checkout | no series | empty |
| value 1, job api | value 4, job proxy, no modifier | empty |
| value 1, job api | value 4, job proxy, <code>on(service)</code> sharing service | 0.25 if matching is unique |

Do not wrap denominators in <code>clamp_min(...,1)</code> if doing so alters ratio definitions. Agree on zero-traffic and missing-telemetry policies with the SLO owner first.

## 36. Recording Rules Can Lag or Have Never Emitted Series

Suppose a dashboard queries:

~~~promql
service:http_requests:rate5m{service="checkout"}
~~~

while raw data still returns results:

~~~promql
sum by(service) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Possible causes:

- Rule file was not loaded or reload failed.
- Rule group interval is long and evaluation had not run yet at the queried instant.
- Rule expression evaluates empty due to insufficient input samples or missing labels.
- Rule definition writes a different metric name than the dashboard queries.
- Rule group suffers evaluation failures/timeouts or is disabled in config.
- Output labels changed (e.g., `service` dropped), breaking selector matches.
- Historical query spans a window **before the recording rule was created**; Prometheus does not backfill historical recorded series automatically.

Read-only diagnostic commands:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=record'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
~~~

The config API can contain sensitive topology details; handle output inside authorized environments. Inspect `prometheus_rule_evaluation_failures_total` and rule group duration/missed-iteration metrics **if exposed by your release**; never assume a rule never ran solely because a metric varies across versions.

## 37. Rule Eval Interval Differs from Scrape Interval and Query Time

~~~text
Exporter scrape interval:    60s
Recording rule interval:     2m
Dashboard query_range step:  30s
Raw rate window:             5m
~~~

Recorded series are written **periodically**, so an instant query between evaluations retrieves the latest recorded sample within lookback. If the rule interval approaches or exceeds lookback, or evaluations consistently skip/fail, recorded selectors turn empty—**even though raw exporter metrics remain healthy**.

Querying timestamps before the rule was deployed legitimately finds zero recorded samples. Prometheus does not auto-backfill history when adding new rule files. Historical backfills require an approved TSDB/remote-storage backfill workflow rather than manual TSDB edits.

## 38. Histograms: Wrong Metric Family or Dropped <code>le</code> Label

Classic histogram:

~~~promql
# Raw bucket series:
http_request_duration_seconds_bucket{le="+Inf"}

# Valid per-service p95:
histogram_quantile(
  0.95,
  sum by(service,le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Why queries yield unusable/empty output:

1. Exporter switched to **native histograms** without emitting classic `_bucket` series.
2. Selector <code>le="0.5"</code> mismatches actual bucket boundaries like `0.4`/`0.6`.
3. Aggregation **omits the <code>le</code> label**, stripping classic histogram buckets.
4. `rate(...[1m])` lacks two samples, producing empty bucket rates.
5. Mixed float/native histogram samples cause functions to drop samples with warnings/info.

First query the raw bucket metric directly to check `le`, sample counts, and sample types. Remember `histogram_quantile` returning **`NaN`** (missing buckets or zero observations) differs from an **empty vector** (zero input series); inspect API responses before diagnosing.

## 39. Sparse Event Metrics: Counters Not Exported Continuously

An exporter may initialize a series lazily only upon first event:

~~~text
event_failures_total{type="timeout"}  # zero timeouts yet: series does not exist
~~~

Before any event occurs, an empty selector is not value 0 even though the app is healthy. Pre-initializing Counters at **0** across finite bounded labelsets helps distinguish "0 events" from "metric missing"; never pre-initialize unbounded labelsets like `request_id`/`user_id`.

If an exporter emits a Counter only briefly during an event and stops on subsequent scrapes, `rate()` frequently lacks two samples in its window. Better instrumentation **continuously exposes bounded Counters** alongside independent availability signals—avoiding turning every missing Counter into 0 on dashboards.

## 40. Retention and Remote Storage: History May Live Elsewhere

When queries weeks back return empty:

~~~promql
http_requests_total offset 4w
~~~

check:

- Do local `--storage.tsdb.retention.time` and `--storage.tsdb.retention.size` still cover that period?
- Does Grafana query **local Prometheus**, Thanos Query, Mimir, VictoriaMetrics, or another query frontend?
- Is the long-term remote read/storage backend healthy and retaining that metric?
- Does downsampling reduce sample density below `rate[W]`'s two-sample requirement?
- Did the recording rule exist back then or only get deployed later?
- Were raw samples dropped by metric/write relabeling at ingest time?

Empty inside local retention **does not prove** remote backends lost data. Conversely, presence in remote backends does not guarantee **local Prometheus** can query it directly. Document datasource and retention bounds to isolate the right failure domain.

## 41. Timezones, Grafana Time Picker, and Panel Overrides

Prometheus UI operates in UTC while operators view Grafana in local timezones, sometimes with "Last 15 minutes" plus a panel-level override. Identical expressions evaluated over **different start/end boundaries** produce different results.

Checklist:

1. Convert all incident timestamps to exact RFC3339 UTC.
2. Check Grafana dashboard time picker and panel relative time / time shift overrides.
3. Verify Explore and Dashboard target the **identical datasource UID**.
4. Open Query Inspector for post-interpolation query, start, end, step, interval, and Min step/Min interval.
5. Re-run the exact query via `/api/v1/query` pinning explicit timestamps.
6. Only compare results when datasource, metric labels, query text, and timestamps genuinely match.

Note: panel transformations or field filters dropping rows after API responses arrive can still render No data despite non-empty Prometheus responses. That fault sits in **visualization processing**, not lookback.

## 42. Sizing <code>rate</code> Windows to Scrape Cadence and Detection Needs

| Scrape interval | Prone-to-empty window | Practical starting point |
|---|---|---|
| 15s | <code>[15s]</code>, or <code>[30s]</code> on scrape gap | <code>[1m]</code> or tailored window |
| 30s | <code>[30s]</code> | <code>[2m]</code> |
| 60s | <code>[1m]</code> | <code>[4m]</code> to <code>[5m]</code> |
| 2m | <code>[2m]</code> | <code>[8m]</code> or longer |
| 5m | <code>[5m]</code> | <code>[20m]</code> or longer |

The **4 × scrape_interval** figure is a practical heuristic ensuring multiple samples and surviving a single missed scrape; it carries **no absolute guarantee** during extended target outages or heavy lag. Wider windows smooth graphs while masking spikes, delaying alerts, and blunting short-outage SLO accuracy.

When `rate` remains empty, measure:

~~~promql
count_over_time(http_requests_total{job="api"}[5m])

# Filter for series containing >=2 samples in range.
count_over_time(http_requests_total{job="api"}[5m]) >= 2
~~~

Remember `>= 2` defaults to a **filter** dropping series with fewer samples; that does not imply the Counter equals 0.

## 43. Distinguish True Data Loss from Pod Label Churn

Kubernetes had Pod <code>checkout-7dd8a</code>, which rotated during rollout to <code>checkout-9f55b</code>. Query:

~~~promql
container_cpu_usage_seconds_total{
  namespace="prod",
  pod="checkout-7dd8a"
}
~~~

goes empty once the old Pod goes stale, even though the deployment keeps running under the new Pod. Instead of hardcoding ephemeral Pod names:

~~~promql
sum by(namespace) (
  rate(container_cpu_usage_seconds_total{
    namespace="prod",
    container!="",
    container!="POD"
  }[5m])
)
~~~

This is merely an illustrative CPU sum; always filter to an authoritative scrape job to prevent **double-counting** when both `/metrics/cadvisor` and `/metrics/resource` exist. Querying per workload requires joining proper Pod→Deployment/owner labels rather than fragile Pod-name regexes in shared namespaces.

**Diagnostic signal:** namespace-wide queries succeed while single-Pod selectors go blank indicates lifecycle label churn, not TSDB loss.

## 44. Case Study A — Scrape Interval Changed from 15s to 60s, Rate Panel Goes Blank

**Before change:**

~~~text
scrape_interval = 15s
Panel expression = rate(http_requests_total[1m])
Expected samples/window ~4
~~~

**After change:**

~~~text
scrape_interval = 60s
Panel still uses rate(...[1m])
Expected usable samples/window ~1 (depending on phase/step)
Prometheus raw metric still contains samples.
~~~

### Investigation

1. Targets API confirms `scrapeInterval=1m`, health `up`.
2. Instant query `http_requests_total` returns fresh samples.
3. `count_over_time(http_requests_total[1m])` evaluates to 1 (excluding boundary-aligned older points).
4. Sandbox check with `rate(http_requests_total[5m])` at identical timestamp matches expected series/labels.
5. Check whether Grafana interpolates `$__rate_interval` or hardcodes `[1m]`.

**Proper fix:** adjust the rate window to tolerate the new scrape cadence and outage profile, update rules/panels via change review, and verify alert latency impact. Never raise instant query lookback hoping to "compensate" for a single-sample `rate`: range selectors still require two samples of their own.

**Conclusion:** source telemetry exists; query went empty mathematically from insufficient observations in range.

## 45. Case Study B — One <code>namespace</code> Filter Makes the Whole Query Disappear

A Kubernetes Pod runs in namespace `payments`; its metrics endpoint exposes:

~~~text
http_requests_total{job="api",service="checkout",code="200"} 9012
~~~

yet Grafana runs:

~~~promql
sum(rate(http_requests_total{
  namespace="payments",
  service="checkout"
}[5m]))
~~~

and gets empty because **no `namespace` label exists on the ingested series**. Operators wrongly assumed Kubernetes metadata automatically becomes PromQL labels.

### Investigation

1. Drop the namespace matcher: `http_requests_total{service="checkout"}`.
2. Inspect raw labels via `/api/v1/query` against target labels in Targets API.
3. Check discovery `__meta_kubernetes_namespace` and whether target relabel rules copy it to `namespace`.
4. Check whether a remote query layer attaches labels absent on local TSDB.
5. Add `namespace` via reviewed relabel rules (or align the consumer contract) rather than injecting synthetic labels at query time.

**Conclusion:** Kubernetes metadata and TSDB series labels are separate layers; matching Kubernetes namespaces externally does not satisfy missing PromQL labels.

## 46. Case Study C — Both Sides Hold Samples, Error Ratio Still Empty

Fixtures:

~~~text
errors:rate5m{service="checkout",job="api"} 1
requests:rate5m{service="checkout",job="ingress"} 4
~~~

Query:

~~~promql
errors:rate5m / requests:rate5m
~~~

returns empty because default matching expects identical `job` labels. Teams often misdiagnose this as "denominator = 0" and wrap with `clamp_min`, though the RHS is clearly non-zero.

### Investigation and Fix

~~~promql
# Inspect both sides individually.
errors:rate5m
requests:rate5m

# Verify uniqueness per service.
count by(service) (errors:rate5m)
count by(service) (requests:rate5m)

# When each service has exactly 1 series per side:
errors:rate5m / on(service) requests:rate5m
~~~

Expected result: `{service="checkout"} 0.25`. If either side carries multiple series per service, aggregate or deduplicate meaningfully before joining rather than misusing `group_left`.

**Conclusion:** empty vectors frequently originate at the **vector matching layer** even when all input telemetry exists.

## 47. Case Study D — Pod Renamed After Rollout; `up=1`, Yet Old-Pod Query Empty

Deployment rollout:

~~~text
Before: pod="checkout-5d8c1"  (terminated)
After:  pod="checkout-8a6d3"  (Running)
~~~

Grafana hardcodes `pod="checkout-5d8c1"`. Once stale, the panel turns empty despite kubelet/cAdvisor showing `up=1` and fresh metrics for the new Pod.

### Steps

1. Inspect targets/jobs in Prometheus; `up=1` confirms kubelet scraping succeeded, not that the old Pod still exists.
2. Query by `namespace`/cluster **without** pinning the old Pod name to confirm active labels.
3. Cross-check Pod inventory and OwnerReferences/Deployment status (e.g., via KSM if present).
4. Update Grafana template variables to query active Pods dynamically or aggregate by stable workload/owner labels.
5. Preserve historical Pod data per retention without deleting staleness markers or tampering with TSDB.

**Conclusion:** metrics keyed by Pod UID/name follow Pod lifecycles; pinned selectors for deleted Pods **ought** to turn empty after staleness.

## 48. Case Study E — Grafana Graph Vanishes While Prometheus API Returns Data

A dashboard opens "Last 30d" against Thanos Query with `step=1h`. Panel query:

~~~promql
rate(http_requests_total{service="checkout"}[1m])
~~~

Meanwhile local Prometheus still scrapes every 15s and recent `rate(...[5m])` queries return normal lines.

Hypotheses to separate cleanly:

1. Does the remote datasource hold raw un-downsampled samples at those historical points?
2. Is Thanos/backend returning downsampled points spaced wider than 1m?
3. Do `step=1h` evaluations miss having **two samples inside `[1m]`**?
4. Do Grafana Min step/resolution or panel time shifts alter evaluation timestamps?
5. Are Grafana transformations dropping series after the API response returns?

**Controlled test:** on the exact same datasource and start/end bounds, inspect raw metrics and `count_over_time(metric[1h])`; widen the rate window to fit resolution/downsampling if SLI semantics allow. Compare against local datasources only after noting retention and resolution differences.

**Conclusion:** Grafana No data can stem from **evaluation resolution/downsampling/backend behavior**, not a stopped exporter.

## 49. Lab A — Instant Lookback vs Historical Range

**Goal:** predict outputs by hand before checking in a Prometheus sandbox. Hypothetical data:

~~~text
metric: queue_depth{job="worker"}
10:00:00  value 4
10:01:00  value 5
10:02:00  value 6
No further samples after 10:02, assuming NO stale marker
Lookback=5m
~~~

### Questions

1. What does an instant query at **10:04:00** return?
2. What does an instant query at **10:08:00** return?
3. What does <code>last_over_time(queue_depth[10m])</code> at 10:08 return?
4. What does <code>count_over_time(queue_depth[10m])</code> at 10:08 return?
5. If a stale marker appeared at 10:03:00, what would the instant query at 10:04 return?

### Answers and Explanations

| Question | Result |
|---|---|
| 1 | value **6** from 10:02, still inside lookback |
| 2 | **Empty vector**, last sample is 6 minutes old |
| 3 | **value 6** from the 10m historical range containing samples |
| 4 | **3 samples** at 10:00, 10:01, 10:02 |
| 5 | **Empty vector** because the stale marker stops retaining earlier samples |

**Lab A PASS:** never mistake `last_over_time` returning 6 for live metric freshness; cleanly distinguish range-visible old samples from instant staleness.

## 50. Lab B — Why Is `rate[1m]` Empty at a 1m Scrape Interval?

Hypothetical Counter:

~~~text
t=10:00  http_requests_total{job="api"} 0
t=10:01  http_requests_total{job="api"} 60
t=10:02  http_requests_total{job="api"} 120
t=10:03  http_requests_total{job="api"} 180
~~~

Under Prometheus v3 range semantics at **10:03**:

~~~promql
rate(http_requests_total[1m])
rate(http_requests_total[4m])
count_over_time(http_requests_total[1m])
count_over_time(http_requests_total[4m])
~~~

### Expected Outcomes

| Query | Expected |
|---|---|
| <code>count_over_time(metric[1m])</code> | 1 (only 10:03 inside (10:02, 10:03]) |
| <code>rate(metric[1m])</code> | Empty vector, lacking two samples |
| <code>count_over_time(metric[4m])</code> | 4 |
| <code>rate(metric[4m])</code> | ~1 request/s for monotonically rising Counter without resets |

**Lab B PASS:** accurately explain left-open boundaries, sample counts, and why `rate` requires two samples. Never confuse empty rate with zero traffic.

## 51. Lab C — Pinpoint the Missing Label on a Real Series

**Prerequisite:** read-only Prometheus query access (no need to modify scrape config).

### Step 1 — Start with a Narrow Selector

~~~promql
http_requests_total{job="api"}
~~~

In Table view, record the **exact existing labels**, including `job`, `instance`, `service`, `namespace`, `code`.

### Step 2 — Add Matchers One by One

~~~promql
http_requests_total{job="api",service="checkout"}
http_requests_total{job="api",service="checkout",namespace="prod"}
http_requests_total{job="api",service="checkout",namespace=""}
http_requests_total{job="api",service="checkout",namespace=~".+"}
~~~

### Step 3 — Compare Against Post-Relabel Labels

Inspect target labels via Targets API and, where permitted, active config. Never assume `__meta_kubernetes_namespace` in `discoveredLabels` becomes an ingested series label on its own.

**Lab C PASS:** pinpoint the **exact matcher dropping all series**, separate missing from empty labels, and propose owner-approved target/metric relabeling or query adjustments.

## 52. Lab D — Both Sides Have Data Yet Join Returns Empty

Fixtures:

~~~text
left_errors{service="checkout",job="api"} 1
right_total{service="checkout",job="ingress"} 4
~~~

### Step 1 — Query Each Side Alone

~~~promql
left_errors
right_total
~~~

Both return one series.

### Step 2 — Diagnose Matching

~~~promql
left_errors / right_total

left_errors / on(service) right_total
~~~

Expected:

~~~text
Without modifier:  EMPTY (differing job labels).
on(service):       {service="checkout"} 0.25, when each side is unique.
~~~

### Step 3 — Predict Duplicate RHS Failure

Adding `right_total{service="checkout",job="proxy"} 4` breaks one-to-one uniqueness under `/ on(service)`; output turns into a **matching cardinality error**, not an empty vector. Aggregate RHS meaningfully or pick one authoritative source.

**Lab D PASS:** separate **no match**, **many-to-many errors**, and valid division without arbitrarily dropping raw metric labels.

## 53. Lab E — Three States: Target DOWN, Target Missing, Metric Equals 0

Fixtures:

~~~text
Scenario A: up{job="api",instance="a"} = 0
Scenario B: zero up{job="api"} series present
Scenario C: up{job="api",instance="a"} = 1
            http_error_count{job="api"} = 0
~~~

Evaluate:

~~~promql
up{job="api"} == 0
absent(up{job="api"})
absent_over_time(up{job="api"}[10m])
http_error_count{job="api"} == 0
~~~

| Scenario | Meaning | Appropriate signal |
|---|---|---|
| A | Target present, scrape failed | `up == 0` sample exists |
| B | Zero target samples now, likely removed | `absent(up)` if whole job absent; inventory tracks expected |
| C | Target scraped cleanly and recorded 0 errors | Explicit numeric 0, not No data |

In B, `absent_over_time` stays quiet if a sample existed within the preceding 10m—do not confuse it with immediate `absent`.

**Lab E PASS:** design **two independent alerts** for target-down and target-missing, explaining why zero error counts never imply zero targets.

## 54. Lab F — Comparing Grafana vs HTTP API at Identical UTC Time

### Step 1 — Capture Grafana Evidence

~~~text
Datasource UID: ...
Dashboard timezone: ...
Panel time override: ...
Time picker UTC start/end: ...
Query after macro interpolation: ...
Actual step: ...
Min interval / scrape interval: ...
~~~

### Step 2 — Query the Same Datasource via API

~~~bash
# Sandbox example: reuse exact query/time from Query Inspector.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(http_requests_total{job="api"}[5m])' \
  --data-urlencode 'start=2026-12-06T03:00:00Z' \
  --data-urlencode 'end=2026-12-06T04:00:00Z' \
  --data-urlencode 'step=60s'
~~~

### Step 3 — Compare

1. API has series, Grafana hides them → inspect panel transformations, field filters, legends, axes.
2. API returns empty at evaluated instants while raw metrics exist → inspect rate window/step/lookback.
3. Local API has data, remote datasource lacks it → inspect retention, query frontend/downsampling.
4. Query Inspector output differs from editor text due to macros/template vars → work strictly from the **interpolated expression**.

**Lab F PASS:** isolate the fault to datasource/time selection/query engine or visualization layer using read-only checks without leaking tokens/headers.

## 55. 10-Minute Runbook: From No Data to Proven Root Cause

This runbook lays out a **structured investigation sequence**, not a promise every complex datasource incident finishes in 10 minutes. Take longer when pipelines are intricate; never edit production before classifying the fault.

### 1. Pin Timestamp and Source

~~~text
Verbatim query:
Datasource/Prometheus version:
UTC eval time:
Grafana start/end/step:
Scrape interval / rule evaluation interval:
Expected metric + labelset:
Expected recent data vs historical data:
~~~

### 2. Separate API Errors from Empty Vectors

Run an instant query at a fixed timestamp. Inspect `status`, `resultType`, `result`, and `warnings`. If the API reports parse/matching/timeout errors, this is **not** an ordinary empty result.

### 3. Query the Raw Metric and Relax Filters

~~~promql
http_requests_total
http_requests_total{job="api"}
http_requests_total{job="api",service="checkout"}
~~~

Identify the exact matcher causing series to vanish. Avoid broad full-TSDB scans on large clusters; start from a known job/metric.

### 4. Inspect Timestamps and Sample Counts

~~~promql
time() - timestamp(http_requests_total{job="api"})
count_over_time(http_requests_total{job="api"}[30m])
last_over_time(http_requests_total{job="api"}[30m])
~~~

If instant is empty while range has data, inspect lookback/staleness/timestamp boundaries; if `rate` is empty, verify **two samples** exist inside the window alongside actual scrape interval.

### 5. Inspect Scrape/Discovery State

Targets API: `health`, `lastError`, `scrapeUrl`, `labels`/`discoveredLabels`. Separate targets **DOWN** from targets **absent from discovery**. When a target is UP yet metrics are missing, inspect raw exposition and metric relabeling.

### 6. Inspect Ingested Labels

Observe real labelsets in Table/API. Watch for missing vs empty labels, regex anchors, case sensitivity, relabeling, `honor_labels`, and remote `external_labels` differences from local TSDB.

### 7. Split Complex Queries Into Sub-Expressions

~~~promql
# Numerator and denominator:
sum by(service)(rate(http_requests_total{code=~"5.."}[5m]))
sum by(service)(rate(http_requests_total[5m]))
~~~

If both produce data, inspect matching keys, `on`/`ignoring`, cardinality, and filtering operators (`and`/`==`/`bool`).

### 8. For Recording Rules or Alerts, Check Lifecycle

Read `/api/v1/rules`, rule group intervals, failed evaluations, and input selectors. Never expect recorded series for intervals **predating rule creation**.

### 9. Fix Only the Proven Layer and Canary

- Rate window too narrow → pick a window guaranteeing >=2 samples with sound latency.
- Label mismatch → align producer/relabel/query contract with owner.
- Matching mismatch → aggregate/join on sound unique keys.
- Missing source → repair scraping/targets/permissions without forcing No data to 0.
- Grafana step/datasource → adjust panel/datasource config without touching TSDB.

### 10. Validate with Three Signals

**PASS** requires (1) data returns at evaluation time or absence is validly explained, (2) expected labels/units/cardinality match contracts, and (3) separate scrape-failure/missing-target alerts stay unmasked. Record root cause, timestamps, and SLO/rule impacts.

## 56. Self-Assessment Questions with Answers

**1. How does an empty instant vector differ from a sample valued at 0?**

**Answer:** an empty vector contains zero matching series/samples at the evaluation timestamp. Value 0 is an **existing sample** carrying explicit labels and a timestamp.

**2. How long is Prometheus instant selector default lookback typically?**

**Answer:** around **5 minutes**, configurable via `--query.lookback-delta` or per-query `lookback_delta`.

**3. Does 5m lookback mean waiting 5m after a failed scrape before a series vanishes?**

**Answer:** no. A stale marker can end the series sooner, and exporters sending explicit timestamps behave differently.

**4. A metric is empty right now while `last_over_time(metric[30m])` has a value: what does that prove?**

**Answer:** at least one sample existed within the past 30m; it does not prove the source is still emitting or scraping is healthy.

**5. Is `metric[5m]` a `/query_range` API call?**

**Answer:** no. It is a PromQL range selector at one evaluation timestamp; `/query_range` runs repeated evaluations spaced by `step`.

**6. Do `step=60s` and `[5m]` mean the same thing?**

**Answer:** no. `step` sets spacing between evaluation timestamps, while `5m` sets the sample window for each calculation.

**7. Why can `rate(counter[1m])` return empty on a 60s scrape interval?**

**Answer:** a 1m range may hold only **one sample**, whereas `rate` needs at least two usable samples.

**8. How do you size an initial rate window from scrape cadence?**

**Answer:** commonly via the ~**4 × scrape_interval** heuristic so multiple samples exist and one missed scrape is tolerated, then tuned against SLO/signal latency and tested live.

**9. How does Prometheus v3 bound the `[5m]` range interval?**

**Answer:** **left-open, right-closed**: samples with timestamps in `(t−5m, t]`, excluding samples right on the left boundary.

**10. Why check Prometheus versions when comparing queries near time boundaries?**

**Answer:** v3 changed range/lookback boundaries from v2; identical samples near boundaries can produce different outputs.

**11. How does `timestamp(metric)` aid debugging?**

**Answer:** it extracts the timestamp of the instant-selected sample so `time() - timestamp(metric)` measures the age of active samples.

**12. Why cannot `time() - timestamp(metric)` catch every missing metric?**

**Answer:** once a selector goes stale/empty, `timestamp()` also returns empty rather than emitting "infinite age."

**13. What does `count_over_time(metric[30m])` return?**

**Answer:** sample count within 30m for each matching series (if any), not target counts or request rates.

**14. Does `present_over_time(metric[30m])` prove the latest sample is fresh?**

**Answer:** no. It only confirms at least one sample fell inside the window, possibly an old one.

**15. What does `offset 1h` mean?**

**Answer:** shifts selector evaluation backward by one hour relative to evaluation time, aiding current-vs-past comparison.

**16. How does `@ 1735689600` differ from `offset 1h`?**

**Answer:** `@` pins an absolute instant (Unix timestamp), while `offset` shifts relatively.

**17. If `up{job="api"}` is empty and Targets API lacks `api`, where do you investigate?**

**Answer:** target discovery, selectors, target relabeling, removed jobs, or namespaces/scopes—do not assume HTTP 500 immediately.

**18. What does `up{job="api"}=0` mean?**

**Answer:** the target was discovered and known, yet scraping failed; check `lastError` for TLS, HTTP, timeout, or exposition parse failures.

**19. If `up=1` yet application metrics return empty, what could cause it?**

**Answer:** exporter stopped emitting the metric, renamed metric/labels, `metric_relabel_configs` dropped it, or wrong query timestamps/filters.

**20. Does `/api/v1/series` returning a labelset prove an instant query now has samples?**

**Answer:** no. The metadata API can list series holding zero samples in the range or marked deleted; verify actual samples.

**21. Does PromQL regex `service=~"api"` match `"checkout-api"`?**

**Answer:** no. Regex matchers anchor to the whole string; use exact matchers or intentional `.*api.*` if substring matching is needed.

**22. Does `namespace=""` match series lacking a `namespace` label?**

**Answer:** yes. Matchers matching the empty string also match series omitting that label.

**23. How do you match series actually having a non-empty `namespace`?**

**Answer:** `namespace=~".+"` is a clean check because it rejects both missing and empty labels.

**24. Does `namespace!="prod"` match only series carrying non-`prod` namespaces?**

**Answer:** no. It also matches series missing `namespace`, because absent labels behave as empty for matching checks.

**25. Is `__meta_kubernetes_namespace` automatically saved into TSDB?**

**Answer:** no. It is a discovery metadata label requiring relabeling into a normal label like `namespace`.

**26. Does `metric_relabel_configs` apply to auto-generated `up`?**

**Answer:** no. Hence `up=1` never guarantees exported business metrics survived relabeling.

**27. Can `honor_labels` change results for `job` filters?**

**Answer:** yes. On target/exporter conflicts, target labels may win with `exported_job`, or exporter labels win depending on config.

**28. Are `external_labels.cluster` always visible in local PromQL?**

**Answer:** no. External labels mainly attach on outbound channels (remote write, federation, alerts), not automatically on local TSDB series.

**29. Why can `sum by(service)` and `sum without(instance)` yield different results?**

**Answer:** `by` retains only listed labels, whereas `without` merely drops named ones and retains extra labels such as `region`.

**30. Both sides of division hold samples yet output is empty: top suspect?**

**Answer:** label mismatches under vector matching rules; inspect label keys, values, and cardinality before altering math.

**31. Does `on(service)` automatically merge multiple series sharing a service?**

**Answer:** no. Duplicate keys fail matching cardinality checks; aggregate or normalize by business rules first.

**32. Does `group_left` allow multiple RHS series per join key?**

**Answer:** no. The "one" side must be unique per key; duplicate RHS keys trigger matching errors.

**33. Does `and on(service)` treat an RHS value of 0 as false?**

**Answer:** no. Set operator `and` checks series presence by key; apply `RHS == 1` beforehand if value filtering is required.

**34. Does `up == bool 1` create a 0 sample for targets that never existed?**

**Answer:** no. It only maps existing input series to 0 or 1.

**35. Can `absent(up{job="api"})` detect one missing replica?**

**Answer:** no. While any `up` series remains for the job, `absent` stays empty; per-replica detection needs expected inventory.

**36. Is `or vector(0)` always right for fixing No data?**

**Answer:** no. It can mask broken telemetry, introduce unlabeled series, and fail to populate missing dimension labels.

**37. What does `0/0` yield in matched vector division?**

**Answer:** normally a **`NaN`** sample rather than an empty vector; verify API responses/warnings and zero-traffic policy.

**38. Why can a recording rule selector return empty while raw PromQL succeeds?**

**Answer:** rule unloaded, not yet evaluated, failed, mismatched metric name/labels, interval lag, or queried prior to rule deployment.

**39. Which label must remain after bucket aggregation for classic `histogram_quantile`?**

**Answer:** retain `le` inside `sum by(..., le)`; `histogram_quantile` computes quantiles and strips `le` from output.

**40. Before declaring "data loss," which three proofs are required?**

**Answer:** (1) datasource/UTC evaluation timestamp and actual API result; (2) real raw samples/scrape health/labelsets; (3) exact step where rows dropped: time range/lookback, selector labels, or vector matching/filters.

## 57. Quick Diagnostic Table: Symptoms, First Checks, and Root Causes

| Symptom | First check | Cause category |
|---|---|---|
| Current metric empty, 10m ago had data | `metric offset 10m`, target health | Lookback/staleness/target lifecycle |
| Instant empty, `last_over_time[30m]` has data | Sample timestamp + staleness | Series no longer fresh |
| `rate[1m]` empty, raw Counter exists | `count_over_time[1m]` | Fewer than two samples in range |
| Long-range dashboard blank, short-range works | Query Inspector `step` + backend resolution | Query range/downsampling |
| Vanishes only after adding `namespace` matcher | Query real labelsets, relax filters | Missing label or wrong value |
| `job` label differs from expected | Target labels, `honor_labels` | Exported vs target conflict |
| Local query misses `cluster` | External labels vs local TSDB | Wrong datasource/label scope |
| `up=1`, application metric empty | Raw endpoint + metric relabeling | Unexported or dropped metric |
| `up=0` | Targets API `lastError` | Scrape failure |
| Even `up` is gone | Targets list/discovery/inventory | Target dropped or stale |
| Both division sides have data, division empty | Compare raw labelsets, `on`/`ignoring` | Vector matching mismatch |
| Join reports many-to-many | `count by(keys)` on both sides | Cardinality error, not empty |
| `and` keeps more rows than wanted | Filter RHS value before set op | Presence-based matching |
| `==` returns fewer rows | Compare with `== bool` | Comparison filter |
| Error ratio shows `NaN` | Inspect denominator, `0/0` | Zero traffic, not No data |
| `absent` silent when replica dies | Expected per-instance inventory | Scope of absence check |
| Recorded metric gone while raw rate works | Rules API, eval failures/intervals | Rule failed to write samples |
| Histogram p95 empty/`NaN` | Metric family, `le`, buckets/rate window | Classic/native mismatch |
| Pod panel blank after rollout | Query namespace and active Pod names | Label churn |
| `/series` has metric, instant empty | Query actual samples/timestamps | Metadata does not prove live data |
| Grafana No data while API returns values | Query Inspector, transformations | Visualization layer |

Change **one hypothesis at a time** while keeping the original query intact. Modifying selector, window, datasource, and rules simultaneously may restore a chart without ever revealing the root cause, risking recurrence.

## 58. Empty-Query Troubleshooting Acceptance Checklist

| Group | Acceptance criteria |
|---|---|
| **Time** | Recorded UTC evaluation timestamp, datasource UID, and Prometheus version? |
| Time | Verified time picker, panel overrides, and `query_range` start/end/step? |
| Time | Distinguished explicit range selector from default instant lookback? |
| Time | Checked stale markers and whether exporter attaches own timestamps? |
| Time | Accounted for Prometheus v2/v3 range-boundary semantics? |
| **Samples** | Verified whether raw metrics contain samples at the exact timestamp? |
| Samples | Ran `count_over_time` over the suspect window? |
| Samples | Confirmed `rate` receives at least two samples for the target series? |
| Samples | Distinguished empty vector, zero, `NaN`, and API errors? |
| Samples | Checked Counter/Gauge/histogram semantics? |
| **Scrape** | Confirmed target still exists in discovery with healthy status? |
| Scrape | Read `lastError`, scrape URL, interval, and timeout? |
| Scrape | Checked whether exporter actually emits the expected metric? |
| Scrape | Audited target/metric relabeling for renamed or dropped labels? |
| Scrape | Recognized `up=1` does not prove application metrics landed in TSDB? |
| **Labels** | Read metric names/labels from actual samples rather than guessing Pod metadata? |
| Labels | Distinguished missing labels, empty labels, and matchers? |
| Labels | Verified regex anchoring and case sensitivity? |
| Labels | Checked `honor_labels` and `exported_job`/`exported_instance` where relevant? |
| Labels | Separated remote external labels from local TSDB series? |
| Labels | Verified `by`/`without` aggregations retain required business labels? |
| **Matching** | Tested both vector operator sides independently and verified data? |
| Matching | Checked `on`/`ignoring` join keys are meaningful and unique? |
| Matching | Separated matching cardinality errors from empty vectors? |
| Matching | Verified `and`/`unless` and `== bool` semantics? |
| **Absence** | Maintained expected target/instance inventory to catch vanished targets? |
| Absence | Split `up==0` and `absent(up)` alerts cleanly? |
| Absence | Avoided hiding source-down/No data behind `or vector(0)`? |
| **Rules** | Checked rule metric existence, loaded group, interval, and eval failures? |
| Rules | Avoided expecting recorded history prior to rule deployment? |
| **Backend** | Verified retention/remote read/downsampling suit historical queries? |
| Backend | Confirmed query frontend/datasource resolution leaves enough samples for `rate`? |
| **Grafana** | Reconciled post-interpolation query and `resultType` directly with HTTP API? |
| Grafana | Checked transformations/field filters do not discard valid output? |
| **Release** | Tested read-only canary and checked labels, values, and cardinality at pinned timestamps? |
| Release | Documented root cause, impact on dashboards/rules/alerts/SLOs, and owner? |

**Final PASS:** operator provides concrete evidence pinning empty query results to **time/sample**, **label/selector**, **binary operator**, or **visualization/backend**; applies the matching layer fix; and preserves alert visibility whenever real telemetry disappears.

## 59. Official References

Consult documentation matching your **running Prometheus/Grafana versions**:

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range selectors, lookback delta, staleness, label matching, `offset`/`@`, and subquery syntax.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `by`/`without`, arithmetic matching, `on`/`ignoring`, `group_left`/`right`, `bool` comparisons, set operators, and no-match behavior.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `timestamp`, `rate`, `count_over_time`, `last_over_time`, `present_over_time`, `absent`, `absent_over_time`, and histograms.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/query_range`, `/targets`, `/series`, `/label/.../values`, `/rules`, and vector/matrix payloads.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape interval/timeout, `relabel_configs`, `metric_relabel_configs`, `honor_labels`, `external_labels`, target metadata, and recording rule files.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): periodic evaluation, metric names/labels, and rule group loading.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): target identity, `up`, scrape-generated series, and `job`/`instance` separation.
- [Prometheus — v3 Migration guide](https://prometheus.io/docs/prometheus/latest/migration/): left-open range/lookback boundaries and newline regex matching changes.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): retention time/size, historical data, and local TSDB lifecycle.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): mock samples, `eval_time`, stale marker fixtures, and validating expected PromQL output.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): datasource configuration, query editor, and scrape/rate interval settings.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): `$__interval`, `$__rate_interval`, Query Inspector, and Query type.
- [Grafana — Troubleshoot panels](https://grafana.com/docs/grafana/latest/panels-visualizations/panel-troubleshooting/): inspecting panels, data, transformations, and visualization errors.

URLs like `http://127.0.0.1:9090`, labels like `api`/`checkout`/`prod`, timestamps, sample values, and target names are **illustrative**. Curl examples are GET/read-only; production setups may require HTTPS/auth/RBAC, and no live credentials or runtime modifications appear in this document.

## 60. Conclusion

An **empty** PromQL query does not automatically mean telemetry vanished. Usually it signals **no valid sample at evaluation time**, selectors **matching zero labelsets**, or **downstream operators/filters discarding series**. To triage swiftly, pin the UTC timestamp and datasource, inspect raw metrics, check `timestamp`/`count_over_time`/`last_over_time`, check scrape health, and relax matchers and operators step by step.

Regarding **time**, separate the 5m default instant lookback from explicit ranges, stale markers from old samples, `query_range step` from `[W]` windows, and remember `rate` needs at least two samples. Regarding **labels**, never confuse Kubernetes `__meta_*` with stored TSDB labels, never expect external labels locally, never equate `namespace=""` with an actual namespace, and audit `by`/`without`, `honor_labels`, and post-ingestion relabeling. Regarding **operators**, two healthy inputs can still fail vector matching; `and` checks key presence, `bool` only outputs 0/1 for existing series, and `absent` checks selectors rather than knowing expected replicas.

Finally, **No data ≠ 0 ≠ NaN ≠ query error**. Never bury exporter/recording-rule failures under `or vector(0)`; maintain explicit target-down and missing-target alerts. Across Grafana and remote backends, align datasources, UTC timestamps, steps, and resolutions before concluding. A diagnosis succeeds when you prove **which layer dropped the series**, restore or explain the expected output contract (labels, values, freshness), and preserve alerting whenever real telemetry stops.
