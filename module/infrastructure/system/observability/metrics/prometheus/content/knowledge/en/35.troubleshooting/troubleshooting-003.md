# Metric Missing Due to Never Being Emitted, Wrong Name, or Filtered After Scrape

## 1. Scenario: Dashboard Reports "No data" While Both the App and Prometheus Are Green

A payment application has a working exporter at `/metrics`. The Prometheus Target UI shows `UP`. Yet the Grafana dashboard cannot find the counter `payment_attempts_total`:

~~~promql
sum(rate(payment_attempts_total{service="checkout"}[5m]))
~~~

The on-call operations team proposes three very different hypotheses:

1. **Never emitted:** the application has not processed any payments since startup, so the instrumentation library has not created the corresponding time series yet.
2. **Wrong name or selector:** the exporter emits `checkout_payment_attempts_total`, whereas the dashboard queries `payment_attempts_total`, or the actual label is `job="checkout-api"` rather than `service="checkout"`.
3. **Filtered after scrape:** Prometheus fetched a payload containing the metric, yet `metric_relabel_configs` dropped the series before it could be stored in TSDB and queried.

Looking only at `up==1`, all three cases can look identical. Yet **the nature of the fault and the fix differ**. This lesson presents how to build a **chain of evidence** from instrumentation code, HTTP payload, scrape target, relabeling, TSDB, and PromQL to recording rules/Grafana, instead of guessing or disabling filters en masse.

This lesson belongs to the **Troubleshooting** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. Module scope includes time-series data, scraping, service discovery, relabeling, PromQL, labels, recording/alerting rules, TSDB, Grafana, performance, and cardinality. This topic focuses on the three causes stated in the title while distinguishing adjacent failures to avoid misdiagnosis.

### 1.1. What Will You Be Able to Do After This Lesson?

1. Distinguish a **metric family with metadata but no samples**, a sample equal to **0**, and a **non-existent time series**.
2. Recognize event-driven instrumentation that creates series lazily, especially labeled counters/histograms.
3. Look up exact metric names, namespace/subsystem prefixes, exporter-exposed names, histogram/summary suffixes, and client library API changes.
4. Investigate label matchers causing PromQL to return an empty vector even though the series exists.
5. Compare the **pre-ingestion payload** against **samples stored after metric relabeling**.
6. Correctly distinguish target `relabel_configs`, `metric_relabel_configs`, and `write_relabel_configs`.
7. Distinguish an unemitted metric from stale metrics, insufficient samples for `rate()`, wrong query time ranges, or unevaluated recording rules.
8. Use `/api/v1/targets`, `/api/v1/query`, `/api/v1/series`, `/metrics`, and `scrape_samples_*` self-metrics to isolate the stage.
9. Complete an isolated lab creating **three deliberate faults** and proving each cause with evidence.
10. Propose proper instrumentation/config fixes without masking No data with misleading zeros or causing a cardinality explosion.

### 1.2. Safety Conventions

`curl` and PromQL commands in this lesson use sandbox endpoints and illustrative URLs. **Never send secrets/tokens, customer IDs, or metric payloads containing PII to chat or public tickets.** Never alter production `metric_relabel_configs`, delete TSDB data, restart production collectors, or trigger real transactions just to "make a metric appear." The lab uses synthetic figures and binds host ports only to `127.0.0.1`. Configurations shown must be verified against the exact Prometheus, exporter, and client library versions in operation.

## 2. Mental Model: Which Layers Must a Metric Pass Before It Is Queryable?

### 2.1. Data Path from Code to Chart

~~~mermaid
flowchart LR
    EVENT["Code / application event"] --> REG["Registry / Collector"]
    REG --> ENDPOINT["Exporter HTTP /metrics"]
    ENDPOINT --> SD["Discovery + target relabel"]
    SD --> SCRAPE["Prometheus scrape + parse"]
    SCRAPE --> MREL["metric_relabel_configs"]
    MREL --> TSDB["Local TSDB / Head + blocks"]
    TSDB --> QUERY["PromQL / recording rules"]
    QUERY --> GRAF["Grafana dashboard"]
    SCRAPE --> UP["up + scrape self-metrics"]
~~~

If a metric is missing from a chart, identify **the first layer where the metric ceases to exist**. Reason in sequence:

| Step | What is needed? | Closest source of evidence |
| --- | --- | --- |
| 1. Instrumentation | Collector/metric registered and sample created | Code, library registry tests, exporter unit tests |
| 2. HTTP exposition | `/metrics` response contains name/labels/sample | `curl` exact endpoint from scrape network |
| 3. Target selection | Target is in active scrape pool | `/targets`, `/service-discovery`, SD/relabel configs |
| 4. HTTP scrape/parser | Endpoint returns 2xx, valid format, scrape succeeds | `up`, target `lastError`, scrape duration |
| 5. Metric relabeling | Sample not dropped or label-rewritten away | `scrape_samples_scraped` vs `scrape_samples_post_metric_relabeling`, effective config |
| 6. Local TSDB | Sample has series identity/timestamp at query time | Bare metric PromQL, time-scoped `/series`/`/labels` |
| 7. Query/rule | Right name, matchers, functions, time range | Expression browser, API, `/rules` |
| 8. Grafana | Right datasource, range/step/variables | Explore, Query Inspector, panel datasource |

### 2.2. What Does `up=1` Prove?

Prometheus generates the `up` series for a **target scrape**:

~~~promql
up{job="checkout-api",instance="checkout:8080"}
~~~

Normally:

- `1`: the most recent scrape of the target **succeeded**.
- `0`: the target is known, yet the scrape failed.
- **No series:** the target was never selected, disappeared from discovery, has different labels/Prometheus instance, or went stale.

**`up=1` does not prove the metric you want is exposed.** An exporter can legitimately return HTTP 200 with `process_start_time_seconds` and no `payment_attempts_total`. `up` is generated by Prometheus at the scrape stage, **is not provided by the exporter**, and is not filtered out by `metric_relabel_configs` like exporter samples are.

### 2.3. Absent Now Does Not Mean Absent Historically

~~~text
T0  app starts; event-driven counter not yet exposed
T1  transaction occurs; exporter creates series; Prometheus scrapes successfully
T2  app restarts; counter resets to zero or hasn't recreated child series
T3  exporter dropped from discovery; old series goes stale
T4  someone queries 5m or 24h later
~~~

An instant query at T4 can return empty even while a range query covering T1 returns samples. Conversely, a metric being present now does not prove **the full historical range** is intact. Always record the **evaluation timestamp**, query range, step, and last scrape time when diagnosing.

### 2.4. Distinguish "No Metric" from "Query Returns No Data"

A PromQL selector can return an empty vector because:

- The metric was **never exposed**.
- The metric was exposed yet **not scraped yet**.
- The entire target scrape failed.
- The metric was **dropped after scrape**, or samples were rejected due to limits/format errors.
- The metric existed earlier yet went **stale/outside lookback**.
- Label matchers are wrong, e.g., `service="checkout"` does not exist.
- Query hits a **Prometheus instance/tenant** that does not hold that series.
- Function/aggregation needs sufficient history; e.g., `rate(counter[5m])` normally needs at least two samples.
- Recording rule has not run yet, rule name mismatches, or evaluation failed.
- Grafana uses a different datasource/range/variables than the Expression browser.

Determining **"did it appear in `/metrics`?"** and **"did it enter local TSDB?"** is the most important branching pair.

## 3. Step 0 — Isolate with Four Queries and One HTTP Request

### 3.1. Use Only the Right Prometheus and Exact Timestamp

During an incident, record:

~~~text
Prometheus URL/query backend:
Datasource/tenant/cluster:
Metric name requested by user:
Expected job/instance/namespace/service:
Incident start time (UTC):
Query timestamp:
Time range:
Exporter / scrape config owner:
~~~

With Prometheus HA/shards, each instance may hold a different set of series; querying one shard must not be generalized to the whole system. With remote storage, federation, and recording rules, know which data store the query engine actually reads.

### 3.2. Look Up the Metric **Without Matchers** First

~~~promql
payment_attempts_total
~~~

If series return, **the metric exists in query scope at that time**; move on to inspecting labels. If nothing returns, **you cannot yet conclude the exporter didn't emit it**; check the payload and scrape/relabel path.

### 3.3. Check Target Health

~~~promql
up{job="checkout-api"}
~~~

Compare `job/instance` on `/targets` so a same-named metric from another target does not mislead you. `up=1` confirms current scraping only; `up=0` sends you to target/network/parser layers; absent `up` requires checking discovery or label selectors.

### 3.4. Search Similar Names in the Registry API

Prometheus HTTP API:

~~~bash
curl --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/label/__name__/values'
~~~

This endpoint can return **a huge list of names** in production. Bound by time and filter **client-side** once an appropriate response arrives; on large systems, use an authorized UI metrics explorer or metadata API. Some endpoints accept `start`/`end` and `match[]` depending on version/endpoint; do not assume every version supports the same filters.

Check plausible variants:

~~~text
payment_attempts_total
checkout_payment_attempts_total
payments_attempts_total
payment_attempts
payment_duration_seconds_count
payment_duration_seconds_sum
payment_duration_seconds_bucket
~~~

Do not rename a production metric just because an old query is empty. Confirm the name in **the exporter payload**, **client library implementation**, and **metric contract**.

### 3.5. Read the Raw Payload from the Right Network Namespace

Example from an authorized environment:

~~~bash
curl --fail --silent --show-error \
  'http://checkout:8080/metrics'
~~~

Check status, exact port/path, TLS/auth, and text exposition. Do not rely on a laptop browser hitting a different endpoint than the Prometheus scrape target: service meshes, ingress, auth proxies, canary deployments, and Pod replicas can serve different payloads.

**Rule:** if the exporter **lacks the sample**, prioritize instrumentation/emission conditions; if the exporter **has the sample** yet Prometheus does not see it, prioritize scraping/relabeling/ingestion/query scope.

## 4. Cause A — Metric Only Created When the First Event Occurs

### 4.1. Registering a Metric Family Differs from Creating a Time Series

Many client libraries allow registering a `CounterVec`/`HistogramVec` without **initializing child series for each label tuple**. For example, a server handles requests yet only increments after an error occurs:

~~~text
Metric family: checkout_payment_failures_total
Labels: method, payment_provider
Event: increment on payment failure
~~~

If no error has occurred for `{method="POST",payment_provider="sandbox"}`, the series for that tuple may **not exist yet**, rather than having value 0. For an unlabeled Counter, the library may initialize a sample at 0 upon registration; exact behavior depends on language/client library and collector type.

### 4.2. Illustrative Python Client Code

~~~python
from prometheus_client import Counter, generate_latest

failed_payments = Counter(
    "checkout_payment_failures",
    "Total payment failures by method and provider.",
    ["method", "provider"],
)

# Before calling labels(...): usually no child series is exported.
# When a specific error is recorded:
failed_payments.labels(method="POST", provider="sandbox").inc()

# Exposition then includes checkout_payment_failures_total{...} 1.
print(generate_latest().decode("utf-8"))
~~~

The standard Prometheus Python client appends `_total` to Counters in exposition; metadata/help output may also include `_created` depending on version/settings. **Inspect the actual output** rather than inferring names solely from Python variables.

### 4.3. Three Semantic States

| State | PromQL selector | Meaning |
| --- | --- | --- |
| Counter child not created | Empty vector | No time series for this tuple |
| Counter child initialized at 0 | Sample value 0 | Series exists; no increments since init |
| Counter child incremented and scraped | Positive sample value (or back to 0 after restart) | Samples over time exist |

For business data, **never arbitrarily replace "unknown/missing metric" with 0**. Sometimes 0 truly means "no events"; other times the source failed and no observation exists.

### 4.4. Pre-Initialize Finite Label Tuples When Meaningful

For a bounded set of label values, you can initialize children to 0 at startup:

~~~python
METHODS = ("GET", "POST")
PROVIDERS = ("sandbox", "internal")

for method in METHODS:
    for provider in PROVIDERS:
        failed_payments.labels(method=method, provider=provider)
~~~

Before doing so:

- Identify **all genuinely meaningful tuples**; do not assume every combination is valid.
- Avoid enumerating customer/user/request IDs or unbounded labels; pre-creating all combinations can **explode cardinality**.
- Ensure a zero metric matches the business contract; do not mask an unready collector state.
- Check whether the client library creates a 0 sample upon accessing `labels(...)` and supports removing/resetting children.

For histograms, pre-initializing children similarly emits multiple bucket series per tuple; evaluate footprint before doing so.

### 4.5. Instrumentation Is Often "Lazy" Along Code Paths

A metric may only be emitted in an exception/timeout branch, an unrun scheduled job, a disabled feature flag, or an uninvoked code path. Examples:

~~~text
retry_attempts_total       → emitted only on first retry
cache_evictions_total      → emitted only upon eviction
batch_job_runs_total       → emitted only when job finishes
http_requests_total{route="/new"} → route has received no requests
queue_processing_seconds_bucket{queue="X"} → collector never observed
~~~

**Do not infer "total requests equal 0" from the absence of a labeled child** if the SDK hasn't created the child. You can expose a separate **readiness/initialization metric** or inspect process build/version to distinguish "no events yet" from "instrumentation code never executed."

### 4.6. Do Not Trigger Real Transactions to "Force a Metric to Appear"

When debugging production:

- Inspect code/exporter/test environments to find where samples are created.
- Use an **authorized synthetic request** in sandbox or an opt-in canary endpoint.
- If needed, use anonymized test data per procedure; never execute real payments or cancellations just to test a metric.
- Verify the counter increments and Prometheus scrapes the right exporter replica.
- Add unit tests covering both unemitted and emitted states.

When a metric is a **required SLI** (e.g., an error counter), a well-initialized family with stable labels reduces confusion; however, you must still monitor coverage and prevent drops/missing data at later stages.

## 5. Cause B — Query Metric Name or Labels Do Not Match the Sample

### 5.1. Name in Code, Exposition Name, and Stored Name Must All Be Checked

Suppose the app team writes:

~~~python
requests = Counter(
    "checkout_payment_attempts",
    "Payment attempts.",
    ["result"],
)
~~~

Under common Prometheus Python client Counter naming, the exporter exposes:

~~~text
# HELP checkout_payment_attempts_total Payment attempts.
# TYPE checkout_payment_attempts_total counter
checkout_payment_attempts_total{result="ok"} 12
~~~

When querying:

~~~promql
# Correct per the exposition above:
checkout_payment_attempts_total

# Wrong if exposed under the name above:
payment_attempts_total
~~~

**Do not guess metric prefixes from code variable names.** Namespace, subsystem, exporter naming conventions, OpenMetrics compatibility, and SDK version all affect the exposed name. Read **the sample line**, not just HELP/TYPE, and verify against `__name__` in TSDB.

### 5.2. Classic Histograms Do Not Store a Single Series

Traditional histogram:

~~~text
http_request_duration_seconds_bucket{le="0.1"} 12
http_request_duration_seconds_bucket{le="0.5"} 41
http_request_duration_seconds_bucket{le="+Inf"} 50
http_request_duration_seconds_sum 8.6
http_request_duration_seconds_count 50
~~~

Corresponding queries:

~~~promql
# Observations/s:
rate(http_request_duration_seconds_count[5m])

# Total observed duration/s:
rate(http_request_duration_seconds_sum[5m])

# p95 estimate with classic histogram:
histogram_quantile(
  0.95,
  sum by (le, job) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

**Common mistake:** querying bare `http_request_duration_seconds` on a classic histogram and concluding the metric is missing. With **native histograms**, samples can live under the **base metric name** per native histogram semantics, without the same per-bucket `_bucket` series model. Check exposition format, feature/SDK version, and sample type; do not assume every histogram must have `_bucket`.

### 5.3. Summaries, Gauges, Counters, and Naming Suffixes

| Metric type/exposition style | Names you may see | Common misreading |
| --- | --- | --- |
| Counter | `foo_total` | Querying `foo` or adding `_total_total` |
| Gauge | `queue_depth` | Adding `_total` even though it is not a Counter |
| Classic histogram | `latency_seconds_bucket`, `_sum`, `_count` | Querying bare family name in PromQL |
| Summary | `latency_seconds{quantile="0.95"}` when client emits quantiles, plus `_sum`/`_count` | Treating client-side quantiles as histogram buckets |
| Native histogram | Base metric name with histogram-typed samples | Looking for non-existent `_bucket` |

Metric names and suffixes for native histograms/counters in text exposition have OpenMetrics/Prometheus compatibility details that vary by version. **The source of truth is the actual series at the exporter and in the running TSDB version.**

### 5.4. Label Matchers Can Be the Culprit Even When the Metric Name Is Right

Suppose exporter/TSDB has:

~~~text
checkout_payment_attempts_total{
  job="checkout-payments",
  instance="checkout-2:8080",
  route="/payments/{id}",
  result="ok"
} 12
~~~

Yet the dashboard queries:

~~~promql
checkout_payment_attempts_total{
  job="payments",
  route="/payments/123",
  status="200"
}
~~~

Empty vector because:

- Actual `job` is `checkout-payments`.
- `route` holds a **route template**, not a path with a concrete ID.
- There is no `status` label; it uses `result`.

**Non-destructive verification:**

~~~promql
# Step 1: drop all label matchers.
checkout_payment_attempts_total

# Step 2: add back observed matchers one by one.
checkout_payment_attempts_total{job="checkout-payments"}

# Step 3: narrow results for investigation.
checkout_payment_attempts_total{
  job="checkout-payments",
  result="ok"
}
~~~

When removing matchers on a large TSDB, use a **short time range** and bound queries/results to avoid loading huge numbers of series. A matcherless query can exceed query budgets; prefer checking `/metrics` or `/series` with narrow label matchers if the job is known.

### 5.5. PromQL Regex Matchers and Wrong Label Names

Prometheus matchers:

~~~promql
http_requests_total{status=~"5.."}

http_requests_total{status!="200"}

http_requests_total{route!~"/health|/ready"}
~~~

Notes:

- Regex matchers are **anchored** to the full label value in PromQL semantics; `"foo"` does not match `"foobar"`.
- `=~` uses regex, `=` matches exactly.
- Negative matchers against an absent label can match more broadly than intended (empty label value interaction). Avoid careless use for data isolation or absence diagnosis.
- In a selector referencing a non-existent label, `label=""` can match series lacking that label per PromQL matching semantics, depending on matcher; do not infer it proves the label exists.

For example, if the exporter lacks `http_status` and the dashboard uses `status`, changing regexes will not help — inspect actual label keys.

### 5.6. Renaming a Metric Breaks Time-Series Continuity

A deployment changes:

~~~text
old: app_requests_total
new: http_server_requests_total
~~~

Old dashboards/rules still query the old metric and get an empty vector once old series go stale. New metrics **do not automatically stitch onto old history**, because `__name__` is part of series identity. You need to:

1. Version the metric contract and notify consumers.
2. Dual-emit/record both names during transition if feasible, while controlling cardinality and avoiding double counting.
3. Migrate queries/rules/dashboards via canary.
4. Measure parity, time gaps, and rollback readiness.
5. Check retention: old data may remain in historical ranges.

Do not call `label_replace`/renaming at the dashboard level an instrumentation fix; it only transforms query output without fixing stored data.

### 5.7. Labels Can Be Altered by Relabeling

A metric exists, yet scrape config modifies labels:

~~~yaml
metric_relabel_configs:
  - source_labels: [endpoint]
    target_label: route
    action: replace
~~~

If the source emits `endpoint="/health"`, TSDB may additionally receive `route="/health"`; if config uses `labeldrop`, `labelkeep`, or `replace` with the wrong source label, dashboard matchers may fail. Some relabel rules only act if the source label exists; output also depends on action, regex, and missing labels.

To diagnose, compare **labels in the exporter response** against **labels in a raw PromQL selector**, especially `job`, `instance`, `namespace`, and `environment` set by target relabeling.

## 6. Cause C — Metric Filtered After Scrape by `metric_relabel_configs`

### 6.1. Relabeling Layer Order Determines Meaning

~~~text
Kubernetes/file/static SD target labels
       ↓
relabel_configs (target relabeling: select/modify target labels)
       ↓
HTTP request /metrics + parse samples
       ↓
metric_relabel_configs (filter/modify sample labels before local ingestion)
       ↓
Local TSDB
       ↓
recording rules / PromQL
       ↓
remote_write queue
       ↓
write_relabel_configs (filter/modify samples for remote destination)
       ↓
Remote storage
~~~

**Consequences:**

- `relabel_configs` can **drop a target before scraping**: the target never becomes active or is dropped at service discovery.
- `metric_relabel_configs` can **drop individual scraped samples**: target remains `up=1`, yet the metric never enters local TSDB.
- `write_relabel_configs` **only affects samples sent via remote write**, without deleting locally stored samples. If local Prometheus can query it yet the remote backend cannot, check here.

When `metric_relabel_configs` drops all exporter series, auto-generated `up`/scrape metrics still appear. That is an important diagnostic signature.

### 6.2. Dropping by Name

~~~yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ["checkout:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'checkout_payment_attempts_total'
        action: drop
~~~

After scraping, samples named `checkout_payment_attempts_total` match the regex and are **dropped before ingestion**. Dashboards see no series even though:

~~~bash
curl --fail --silent --show-error 'http://checkout:8080/metrics'
~~~

contains that sample. Relabel regexes are anchored to **the entire string** by default, so `regex: 'checkout_payment_attempts'` does not automatically match `checkout_payment_attempts_total`.

### 6.3. `keep` Can Accidentally Drop a New Metric

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'up|process_.*|http_.*'
    action: keep
~~~

This rule keeps exporter sample names matching the regex and drops others such as `checkout_payment_attempts_total`. Auto-generated `up` is created after the metric relabel stage; putting `up` in an allowlist does not select exporter `up` (if any) in the way users commonly assume. **Do not treat this keep-list example as a standard production filter**; it only illustrates a failure mode.

### 6.4. `labeldrop`/`labelkeep` Can Alter Series Identity

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: 'pod|container'
~~~

Removing labels that distinguish series can collapse two distinct series into **the same labelset**, causing duplicate sample/ingestion errors at the same scrape timestamp. Do not assume `labeldrop` safely "reduces cardinality"; design real aggregation (recording rules/collector) to sum values rather than stripping distinguishing labels without combining samples.

### 6.5. Regexes Can Mismatch Due to Concatenating Multiple Source Labels

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__, job]
    separator: ';'
    regex: 'demo_.*;sandbox'
    action: drop
~~~

`source_labels` are joined with `separator` before regex evaluation. Someone changing `separator`, the `job` label, or `job` source can cause the filter to match more or fewer series than expected. Record effective target labels and run relabel simulation/tests in staging for complex filters.

### 6.6. Evidence from Sample Counts Before/After Filtering

Prometheus generates per-target metrics such as:

~~~promql
# Samples read in the most recent scrape (from payload).
scrape_samples_scraped{job="checkout-api"}

# Samples remaining after metric relabeling in the most recent scrape.
scrape_samples_post_metric_relabeling{job="checkout-api"}

# Difference, not necessarily attributable to one specific rule.
scrape_samples_scraped{job="checkout-api"}
-
scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

If the difference is positive: **samples were dropped during metric relabeling** (in typical deployments). However, do not conclude "the metric I'm looking for was definitely dropped" from the total difference alone; another rule might drop a different metric. Cross-check **name + effective config + exporter payload**.

Do not use `rate(scrape_samples_scraped[5m])` to measure samples/s: this is normally a Gauge representing **samples per scrape**, not a cumulative Counter. For ingestion rate, use counter self-metrics appropriate to your running version, such as `prometheus_tsdb_head_samples_appended_total` or a verified backend ingestion counter, not `rate()` on a scrape Gauge.

### 6.7. If `scrape_samples_scraped` Equals 0 Yet `up=1`

The exporter may return HTTP 200 with **no exposition samples** at all, or only HELP/TYPE metadata without sample lines. That is **not necessarily a metric relabel drop**. Read the raw payload first.

If `scrape_samples_scraped` is positive and `scrape_samples_post_metric_relabeling` = 0, allow/drop filters **very likely** dropped all exporter samples. Inspect sample families, effective `metric_relabel_configs`, and target labels.

### 6.8. Safe Remediation

1. Identify which filter matches the missing `__name__` and labels.
2. Check who or which GitOps/Helm values change applied the filter.
3. Estimate cardinality/samples/s if the metric is allowed back in.
4. Make the **minimal** rule edit for the exact job/namespace; never remove all metric relabeling in production.
5. Validate with `promtool check config` and canary in staging.
6. After reload/rollout, compare `scrape_samples_*` and query the bare metric on **new scrapes**.
7. Verify recording/alerting rules see new data, noting that past filtered history **does not backfill automatically**.
8. Add a post-incident check so required metrics are not dropped in future filter edits.

Never use the Prometheus admin API to delete data because a metric is missing; deleting TSDB data **does not recreate dropped samples**.

## 7. Not Every Missing-Metric Incident Stems from the Three Main Causes

### 7.1. Target Dropped Before Scrape

Example:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: 'production'
    action: keep
~~~

If the target is in `staging`, it will **not be scraped**. Under `/service-discovery` it may appear in `Dropped Targets`, and `up` does not exist for a dropped target. Distinguish this from `metric_relabel_configs`, where the target stays active/`up=1`.

### 7.2. Wrong Endpoint, Permission Error, or Invalid Payload

If the exporter has the metric yet Prometheus cannot fetch it:

- Wrong `scheme`/`metrics_path`/port or DNS.
- Invalid TLS CA/SAN, expired credentials, HTTP 401/403/404/5xx.
- Timeout, response body too large, gzip/parser error.
- Invalid text exposition, duplicate metric families, invalid names/labels, or timestamp handling.
- Scrape sample/label/body limits exceeded.

When scraping **fails**, `up=0` and `/targets` usually show a helpful `lastError`. A target with `up=0` **does not prove a metric was dropped by metric relabeling**. Fix scrape connectivity/format first.

### 7.3. `sample_limit`/`label_limit` Differs from Dropping One Metric

Example:

~~~yaml
scrape_configs:
  - job_name: heavy-exporter
    static_configs:
      - targets: ["heavy:8080"]
    sample_limit: 20000
    label_limit: 30
~~~

`sample_limit` caps samples per scrape after metric relabeling; if exceeded, **the entire scrape can fail**, rather than merely trimming the last samples in order. Label limits can also fail the scrape. Inspect `up`, target `lastError`, and scrape metrics/version; do not conclude an individual name was filtered when the entire scrape was rejected.

### 7.4. Native Histograms and Parser/Feature Compatibility Errors

An exporter using native histograms or newer OpenMetrics exposition may not be fully understood by an older parser, or HTTP content negotiation may show different sample types to two consumers. Check:

- Actual Prometheus and client library versions.
- Returned Content-Type and exposition format.
- Metric type/sample encoding of the metric in question.
- Feature flags/ingestion settings if still required by that runtime.
- `up`, `lastError`, and health of rule/query consumers.

Do not "fix" by arbitrarily changing metric name suffixes when the issue is **data type or format**.

### 7.5. Prometheus Operator Selectors

In Kubernetes, when using ServiceMonitor/PodMonitor:

- Prometheus `serviceMonitorSelector`/`podMonitorSelector` selects CRs by metadata labels.
- `serviceMonitorNamespaceSelector`/`podMonitorNamespaceSelector` selects namespaces holding CRs.
- Inside ServiceMonitor, `spec.selector` and `spec.namespaceSelector` select **Services**.
- `endpoints[].metricRelabelings` (or equivalent config) creates sample-level relabeling.

Thus a metric may be missing because:

1. **CR was not selected by Prometheus.**
2. **CR was selected yet found no Service/Pod/endpoint.**
3. **Target was scraped yet `metricRelabelings` dropped the metric.**

These three steps are easily lumped together as "broken ServiceMonitor," yet evidence from `/targets`, `/service-discovery`, and `scrape_samples_*` separates them.

## 8. Metric Entered TSDB, Yet Queries Still Return "No data"

### 8.1. Minimal PromQL Test Sequence

Once you know the exact metric name, compare:

~~~promql
# 1. Raw instant vector (sample near query time?).
checkout_payment_attempts_total

# 2. Metric with exact job seen on target.
checkout_payment_attempts_total{job="checkout-api"}

# 3. Window sample count (does not require two samples).
count_over_time(
  checkout_payment_attempts_total{job="checkout-api"}[10m]
)

# 4. Counter increase rate (requires >=2 valid samples).
rate(
  checkout_payment_attempts_total{job="checkout-api"}[5m]
)
~~~

These expressions are **not equivalent**. The bare metric returns the latest sample within lookback; `count_over_time` returns the sample count in the range for series with samples; `rate` needs multiple counter samples. A single sample in 5 minutes can populate a raw instant vector yet is **insufficient** to compute `rate()`.

### 8.2. `rate()` Window Mismatches Scrape Interval

Suppose:

~~~text
scrape_interval = 60s
range window    = 30s
~~~

`rate(counter[30s])` usually lacks two samples. Widen the range to match measured cadence, e.g., `[5m]`, without applying one universal threshold regardless of sensitivity/history needs. Too wide a range slows change detection and blends pre/post-deploy states.

### 8.3. Why Does a Raw Instant Metric Disappear After Restart?

A normal Prometheus instant query fetches the **nearest sample at or before evaluation time** within the lookback window; when a series stops receiving samples, it can become **stale**. Prometheus uses stale markers and lookback semantics so old values are not held indefinitely as current.

Example:

~~~text
12:00 exporter reports checkout_payment_attempts_total 10
12:01 process restarts, event-driven counter hasn't created child yet
12:02 scrape still UP; payload only has build_info
12:10 old instant query returns empty vector
~~~

Never infer the counter "dropped to 0"; Prometheus simply **has no new time series** for that metric. A range query across 12:00 may still see old samples.

### 8.4. Do Not Turn Every No Data Into 0

The expression:

~~~promql
sum(rate(checkout_payment_attempts_total[5m])) or vector(0)
~~~

can help when it is **confirmed** that metric absence means zero total events and data collection is healthy. However, if the metric was dropped by metric relabeling, the target is DOWN, or labels changed, substituting 0 **masks a telemetry outage**.

Separate at least two states:

~~~promql
# Exporter/target readiness.
up{job="checkout-api"}

# Metric presence over 10 minutes.
absent_over_time(
  checkout_payment_attempts_total{job="checkout-api"}[10m]
)
~~~

`absent_over_time` only emits a synthetic series when **zero samples** match the selector in the window; with multiple targets, a single target still emitting the metric suppresses absence alerts for other missing targets. To guarantee per-target coverage, cross-check against an authoritative target inventory/expected identities.

### 8.5. Caution with `or` When Supplying 0

~~~promql
rate(counter_a_total[5m]) or vector(0)
~~~

`or vector(0)` only injects an unlabeled zero vector when the entire left-hand side has no matching element. It **does not generate zeros for every `{job, instance, route}` combination** that ever existed; using it on per-route dashboards can hide missing data and yield a different label set than expected.

If business logic requires displaying zero across **a finite set of targets**, use a reliable inventory series for joining/matching, verify cardinality, and fill zero only after confirming the data path is healthy. Do not create dynamic labels en masse just to "populate data."

### 8.6. Comparing Instantaneous and Historical Queries

~~~bash
# An instant query on lab Prometheus.
curl --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=checkout_payment_attempts_total'

# Range query needs valid start/end/step; times are Unix timestamps.
curl --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=checkout_payment_attempts_total' \
  --data-urlencode 'start=1735689600' \
  --data-urlencode 'end=1735693200' \
  --data-urlencode 'step=30'
~~~

The Unix timestamps above are **historical examples**, not the learner's current time. Do not copy them verbatim and ask "why is today empty?" Use the actual UTC window of the incident and check retention. Never run long `query_range` queries with tiny steps on high-cardinality production TSDBs.

### 8.7. PromQL Types and Aggregations Can Mislead

~~~promql
# Does metric series currently exist?
checkout_payment_attempts_total

# Sum of current counters; if vector is empty, do not assume sum is 0.
sum(checkout_payment_attempts_total)

# Rate needs samples and Counter semantics.
sum by (job) (rate(checkout_payment_attempts_total[5m]))
~~~

An expression mixing native histogram/float samples or binary vector matching may drop/fail to match results; the query engine may return warnings/annotations. Test the bare selector and check API `warnings`/`infos` when available. Do not diagnose a missing exporter metric merely because a joined expression returns empty.

### 8.8. Recording Rule Has Not Generated Output

Suppose Grafana queries:

~~~promql
job:checkout_payment_attempts:rate5m
~~~

while raw data has:

~~~promql
checkout_payment_attempts_total
~~~

Possible reasons for the recording rule:

- Not loaded/selected into the right Prometheus.
- Evaluation has not run yet since creation.
- Expression returns empty due to missing samples or labels.
- Rule evaluation reports ERROR.
- Output is named differently under `record:`.
- New rules only record samples from creation onward, **never backfilling prior history**.

Inspect `/api/v1/rules`, rule group health, and query the raw expression directly. If the raw metric has samples while recording output is empty, look at the **rule stage**, not the exporter.

### 8.9. Grafana "No data" Can Be a Datasource or Time Range Issue

In Grafana, record:

~~~text
Panel datasource UID / tenant:
Dashboard time range / timezone:
Query instant vs range:
Variables: $job, $cluster, $namespace, $service:
Min step / interval / $__rate_interval:
Final expanded query:
Query inspector response (any warnings/errors?):
~~~

A panel using `$job` stuck on an old value after a job rename returns empty, while Explore on another datasource still sees the metric. Compare identical **expression/time/step/datasource**, not two screens with different settings.

## 9. Decision-Tree Workflow — First 12 Minutes of an Incident

### 9.1. Branching Tree

~~~mermaid
flowchart TD
    A["Metric missing on dashboard"] --> B{"Bare metric query has series?"}
    B -->|"Yes"| Q["Check matchers/time/rate/recording/Grafana"]
    B -->|"No"| C{"Raw /metrics contains sample?"}
    C -->|"No"| I["Instrumentation: never emitted / different name / registry"]
    C -->|"Yes"| D{"Target active and up=1?"}
    D -->|"No"| T["SD/target relabel, network, auth, parse/limits"]
    D -->|"Yes"| E{"Post-metric-relabeling lower than scraped?"}
    E -->|"Yes"| M["Check filters by __name__/labels"]
    E -->|"No"| S["TSDB/query scope, target labels, staleness, sample validity"]
    Q --> FIX["Fix the right layer, re-verify"]
    I --> FIX
    T --> FIX
    M --> FIX
    S --> FIX
~~~

**Limitation:** a difference between total scraped and post-relabeled counts **is only a general filtering signal**, insufficient to pinpoint the exact dropped series. Inspect effective config and raw samples.

### 9.2. Seven Questions Before Changing Configuration

1. Is the metric **correctly named** in a recent exporter response?
2. Does the response come from the **exact Pod/instance/port/path** Prometheus scrapes?
3. Is the target **active** and was the last scrape `up=1`?
4. Do any `metric_relabel_configs` or Operator `metricRelabelings` match that sample?
5. If not dropped, does TSDB on the **right server/shard/tenant** hold the raw series?
6. If raw exists, where do labels/window/function/recording rule/Grafana eliminate it?
7. Did sufficient **business events** occur for instrumentation to create the child series?

### 9.3. Three Main Causes Matrix

| Signal | Never emitted | Wrong name/query | Dropped by metric relabel |
| --- | --- | --- | --- |
| Exporter `/metrics` sample with exact name? | No | May exist under a **different** name | **Yes** |
| Target `up` | Usually 1 | Usually 1 | Usually 1 |
| Bare query of actual real name | Empty | Has samples if real name used | Empty on filtered job |
| Samples scraped | May be fewer before event | Not decisive | Includes metric before filtering |
| Post-metric-relabel samples | Usually equals scraped if unfiltered | Usually equals scraped | **Lower** when sample is dropped |
| Fix | Initialize/emit test event properly | Fix naming contract, labels, consumers | Fix filter rule on job, assess cardinality |
| Historical data | Never had samples | May exist under old name | Dropped portion never auto-backfills |

### 9.4. Handling Two Causes Simultaneously

It is possible for instrumentation not to have created the sample yet **and** for `metric_relabel_configs` to have a drop rule. Without an event, the filter has nothing to drop; removing only the filter still leaves the metric absent. Therefore:

- Prove **each layer** using a synthetic event in sandbox.
- Confirm the sample exists at `/metrics` before evaluating filters.
- After fixing, check the bare metric in TSDB, then the full query.
- Do not conflate "No data fixed" with "root cause explained": document all independent faults found.

## 10. Standardized Evidence Collection Template

### 10.1. Evidence Sheet

~~~text
Incident ID:
Time first observed (UTC):
Prometheus instance / tenant / shard:
Datasource / Grafana panel:
Expected metric name:
Actual raw exposition sample name:
Actual raw labels:
Target URL / job / instance:
Target state / up / last scrape / last error:
scrape_samples_scraped:
scrape_samples_post_metric_relabeling:
Relevant metric_relabel_configs or metricRelabelings:
Bare PromQL result:
PromQL with matchers:
Function query window / query timestamp:
Recording rule status:
Confirmed root cause:
Remediation / change review:
Post-change readback evidence:
Owner and preventive test:
~~~

Do not copy full `/api/v1/status/config`, raw exporter payloads, or bearer tokens into tickets because they may expose sensitive operational details. Only include relevant checked/classified config and labels.

### 10.2. Responsible Conclusions

**Insufficient evidence:**

> "Metric disappeared because Prometheus stopped scraping; restarting fixes it."

**Evidence-backed:**

> "At 10:15 UTC, exporter `checkout:8080/metrics` returned `checkout_payment_attempts_total{result="ok"} 12`; target `checkout-api` has `up=1`; `scrape_samples_scraped=312` and `scrape_samples_post_metric_relabeling=311`. Effective `metric_relabel_configs` contains a regex dropping this exact name. Local TSDB has no matching series. After fixing the filter in staging and a new scrape, the raw series appeared. History prior to the fix is not automatically restored."

A good report states **measurements, scope, timestamps, and fix steps**, rather than vague claims like "Prometheus is broken."

## 11. Docker Compose Lab — Reproducing All Three Faults with One Exporter

### 11.1. Objectives and Verification Criteria

The lab must prove:

1. **Never emitted:** before triggering a synthetic event, `demo_http_requests_total` is absent from the exporter payload.
2. **Wrong name:** after the event occurs, the exact name `demo_http_requests_total` has a sample, whereas querying `demo_http_request_total` (missing **s**) remains empty.
3. **Filtered after scrape:** two jobs scrape **the exact same endpoint**; job `demo-raw` stores the metric, while job `demo-filtered` has `metric_relabel_configs` dropping the metric; both targets stay `up=1`.

The lab also inspects the `method` label, the difference between one sample and `rate()`, and verifies that after fixing the filter **only samples from subsequent scrapes** are stored.

~~~mermaid
flowchart TD
    APP["Synthetic Python exporter"] -->|"/metrics: ready + optional request counter"| RAW["job=demo-raw"]
    APP -->|"/metrics: same payload"| FLT["job=demo-filtered"]
    RAW --> RAWTSDB["TSDB: keeps demo_http_requests_total"]
    FLT --> DROP{"metric_relabel_configs drop by __name__"}
    DROP -->|sample dropped| NODATA["TSDB: no counter for filtered job"]
    DROP -->|up still generated| UP["up{job=demo-filtered}=1"]
    RAWTSDB --> PROMQL["Query raw metric / rate / labels"]
~~~

**Safety:** uses synthetic values only, connects to no external apps, enables no admin/lifecycle APIs, and sends no metrics to remote storage. Host ports bind to `127.0.0.1`. Do not run this test on production Prometheus. Scripts are examples for learners to run in a sandbox; the worker does not execute Docker/Python.

### 11.2. Lab File Structure

~~~text
missing-metric-lab/
  compose.yaml
  prometheus.yml
  exporter.py
~~~

Docker Compose uses a dedicated named volume for local Prometheus TSDB; it shares no storage with any real Prometheus.

### 11.3. `exporter.py` — Counter Only Emitted After First Event

~~~python
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

LOCK = threading.Lock()
STATE = {"requests": 0}
PORT = int(os.environ.get("PORT", "8080"))


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, body, content_type):
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        route = urlsplit(self.path).path
        if route == "/healthz":
            return self.respond(
                200, '{"healthy":true}', "application/json"
            )
        if route == "/metrics":
            with LOCK:
                n = STATE["requests"]
            lines = [
                "# HELP demo_exporter_ready Synthetic exporter readiness.",
                "# TYPE demo_exporter_ready gauge",
                "demo_exporter_ready 1",
                "# HELP demo_http_requests_total Synthetic events handled.",
                "# TYPE demo_http_requests_total counter",
            ]
            # Important: DO NOT emit a child series for the counter when n == 0.
            if n > 0:
                lines.append(
                    'demo_http_requests_total{method="POST",route="/lab"} '
                    + str(n)
                )
            return self.respond(
                200, "\n".join(lines) + "\n", "text/plain; version=0.0.4"
            )
        return self.respond(404, '{"error":"not found"}', "application/json")

    def do_POST(self):
        if urlsplit(self.path).path == "/emit":
            with LOCK:
                STATE["requests"] += 1
                n = STATE["requests"]
            return self.respond(
                200, json.dumps({"requests": n}), "application/json"
            )
        return self.respond(404, '{"error":"not found"}', "application/json")


if __name__ == "__main__":
    print("Starting synthetic metric exporter", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
~~~

**Demo limitations:** This is a synthetic server without AuthN/TLS, does not persist Counters across restarts, uses `POST /emit` to simulate an event, and is only exposed on host loopback. It deliberately **does not expose a child series when `n=0`**, mimicking lazy instrumentation (without using a real Prometheus client SDK, to keep emission explicit). The Counter returns to having no sample upon container restart.

In production exporters, use official client SDKs and follow registry/Counter semantics; this example is purely diagnostic, not a production metrics library.

### 11.4. `prometheus.yml` — Two Jobs, One Target

~~~yaml
global:
  scrape_interval: 5s
  scrape_timeout: 3s
  evaluation_interval: 5s

scrape_configs:
  - job_name: demo-raw
    static_configs:
      - targets: ["exporter:8080"]

  - job_name: demo-filtered
    static_configs:
      - targets: ["exporter:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_http_requests_total'
        action: drop
~~~

Both jobs target `instance="exporter:8080"`, yet have different `job` labels, so their series identities are distinct. `demo-filtered` fetches **the exact same raw payload** and drops the counter sample. Auto-generated `up` remains for both jobs. There is no `remote_write`, `write_relabel_configs`, or dashboard to obscure observations.

### 11.5. `compose.yaml`

~~~yaml
services:
  exporter:
    image: python:3.12-alpine
    command: ["python", "/app/exporter.py"]
    environment:
      PORT: "8080"
    volumes:
      - ./exporter.py:/app/exporter.py:ro
    ports:
      - "127.0.0.1:18080:8080"

  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-missing-metric-lab:/prometheus
    ports:
      - "127.0.0.1:19090:9090"
    depends_on:
      - exporter

volumes:
  prometheus-missing-metric-lab: {}
~~~

Note that `depends_on` only controls startup order, not exporter readiness. On Docker Desktop, loopback bindings should be verified against your networking setup. `latest` is used strictly for presenting the lab; production must pin verified releases/digests.

### 11.6. Validate Config and Start

~~~bash
docker compose config

# Use promtool inside the appropriate Prometheus image.
docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
docker compose logs --tail=60 prometheus
docker compose logs --tail=60 exporter
~~~

Expected HTTP endpoints:

~~~text
Exporter:   http://127.0.0.1:18080/metrics
Prometheus: http://127.0.0.1:19090/
~~~

If exporter/Prometheus fails to start, check file paths/port mappings/permissions first. Never edit production Prometheus files or enable the lifecycle API to get the lab running.

### 11.7. Step A — No Event Yet, Exporter Has No Counter Sample

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:18080/metrics'
~~~

Illustrative output:

~~~text
# HELP demo_exporter_ready Synthetic exporter readiness.
# TYPE demo_exporter_ready gauge
demo_exporter_ready 1
# HELP demo_http_requests_total Synthetic events handled.
# TYPE demo_http_requests_total counter
~~~

**Observation:** metric family metadata `HELP/TYPE` appears, yet **no sample line** starting with `demo_http_requests_total{...}` exists. This represents instrumentation that has not created a child time series.

Prometheus:

~~~promql
up{job=~"demo-raw|demo-filtered"}

demo_exporter_ready{job="demo-raw"}

demo_http_requests_total{job="demo-raw"}
~~~

Expected: both `up=1`, exporter ready = 1 on `demo-raw`, yet the counter selector returns an empty vector. Do not blame relabel filters on `demo-raw` because **the exporter never emitted the sample in the first place**.

### 11.8. Step B — Emit Exactly One Synthetic Event

~~~bash
curl --fail --silent --show-error \
  --request POST \
  'http://127.0.0.1:18080/emit'
~~~

Expected:

~~~json
{"requests": 1}
~~~

Then:

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:18080/metrics'
~~~

Now includes:

~~~text
demo_http_requests_total{method="POST",route="/lab"} 1
~~~

At this point, **the never-emitted hypothesis is eliminated**. Wait at least one scrape cycle (5 seconds in the lab) before the new sample is queryable in Prometheus. If querying immediately after POST returns empty, check the scrape timestamp before concluding the pipeline is broken.

### 11.9. Step C — Prove the Metric Appears in `demo-raw`

~~~promql
demo_http_requests_total{job="demo-raw"}

demo_exporter_ready{job="demo-raw"}
~~~

Expected: counter value **1**, with labels `method="POST"`, `route="/lab"`, `job="demo-raw"`, and `instance="exporter:8080"`; exporter ready = 1.

On `job="demo-filtered"`:

~~~promql
demo_http_requests_total{job="demo-filtered"}
~~~

Expected **empty vector**, even though both jobs scrape the same exporter and the payload now contains the counter. Thus **lack of emission** can no longer explain the difference between raw and filtered.

### 11.10. Step D — Reproduce the Wrong-Name Mistake

On the same Prometheus:

~~~promql
# Wrong: missing 's' in requests.
demo_http_request_total{job="demo-raw"}

# Correct:
demo_http_requests_total{job="demo-raw"}
~~~

Expected: first expression empty, second has a series. A `/api/v1/label/__name__/values` query or exporter response reveals the right name. The fault lies in the **query contract**, not filtering or scraping.

### 11.11. Step E — Reproduce a Wrong Label Matcher

~~~promql
# Wrong: exporter only emits method="POST".
demo_http_requests_total{job="demo-raw",method="GET"}

# Correct:
demo_http_requests_total{job="demo-raw",method="POST"}
~~~

Expected: empty vector and counter value **1**, respectively. This proves you must separate **wrong metric name** from **wrong label matcher**, even though both yield "No data."

### 11.12. Step F — Prove Filtering with `scrape_samples_*`

~~~promql
up{job=~"demo-raw|demo-filtered"}

scrape_samples_scraped{job=~"demo-raw|demo-filtered"}

scrape_samples_post_metric_relabeling{
  job=~"demo-raw|demo-filtered"
}
~~~

Once the exporter has one request counter and one ready Gauge, the ideal expected table (assuming no other metrics or scrape errors) is:

| Job | `up` | `scrape_samples_scraped` | `scrape_samples_post_metric_relabeling` | `demo_http_requests_total` |
| --- | ---: | ---: | ---: | --- |
| `demo-raw` | 1 | 2 | 2 | Present |
| `demo-filtered` | 1 | 2 | 1 | **Absent** |

**Conclusive evidence:** payload has counter, filtered target `up=1`, post-metric-relabel count drops by one, and effective filter drops `__name__=demo_http_requests_total`. Do not use count difference alone to pinpoint the exact metric when an exporter emits multiple metric families.

### 11.13. Step G — Observe That `rate()` Needs Historical Samples

Right after the first counter sample:

~~~promql
demo_http_requests_total{job="demo-raw"}

rate(demo_http_requests_total{job="demo-raw"}[1m])
~~~

Bare selector shows value 1 after scrape; `rate()` can be **empty** until two samples exist in the window. After two scrapes with no new increment, `rate()` becomes **0** — which differs from "metric missing."

Send another event:

~~~bash
curl --fail --silent --show-error --request POST \
  'http://127.0.0.1:18080/emit'
~~~

Once `[1m]` holds samples before and after the increment, `rate()` on `demo-raw` returns a positive rate. Exact value depends on scrape phase and extrapolation, **not guaranteed to equal exactly 1/5 per second**. `demo-filtered` still has no series even as raw increments.

### 11.14. Step H — Fix the Filter in the **Lab** Without Deleting History

In **the sandbox's `prometheus.yml`**, temporarily remove the block:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'demo_http_requests_total'
    action: drop
~~~

from **job `demo-filtered`**, keeping both jobs and static targets. Re-validate config, then recreate **only the lab Prometheus** (without enabling `--web.enable-lifecycle`):

~~~bash
docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d --force-recreate --no-deps prometheus
~~~

While the exporter continues exposing the counter, new scrapes yield:

~~~promql
demo_http_requests_total{job="demo-filtered"}
~~~

**Series present.** This confirms the filter was the cause. However, timestamps from while the filter was active **are not backfilled** into `job="demo-filtered"`. Looking back at that historical range still shows a gap.

Do not recommend "removing all filters" in production: that is a **lab-only test** on tiny data. In production, review cardinality and roll out via canary with owner approval.

### 11.15. Step I — Restart Exporter to See Lazy Initialization Recur

In the lab:

~~~bash
docker compose restart exporter
~~~

The in-memory Counter resets to **no child series**; `/metrics` again lacks the `demo_http_requests_total` sample while `demo_exporter_ready=1`. After scrape/staleness, instant counter queries turn empty even while `up=1`. Calling `POST /emit` again starts the counter from 1 and creates a new series; due to the Counter reset, consider `rate()`/reset semantics when analyzing history.

This is why event-driven metrics often "vanish after deployment" even though the app is healthy. Do not blame random TSDB glitches.

### 11.16. Step J — Stop and Clean Up the Lab Safely

~~~bash
docker compose down
~~~

By default the named TSDB volume is preserved; do not delete volumes/shared storage without verifying the exact Compose project. On a second lab run, historical samples may remain in the TSDB volume. To test a **truly brand-new zero-sample state**, use a fresh disposable Compose project/volume per learner workflow; never run direct deletions against production Prometheus WAL or blocks.

### 11.17. Lab Verification Sheet

| Checkpoint | Expected | Cause isolated |
| --- | --- | --- |
| Before `POST /emit`, exporter response | HELP/TYPE present, no counter sample | Metric never emitted |
| Before event, `up` | Both jobs equal 1 | Scrape success ≠ metric exists |
| After event, raw exporter response | Counter sample = 1 | Code path created series |
| Wrong name on raw job | Empty vector | Query wrong name |
| Wrong `method="GET"` | Empty vector | Query wrong matcher |
| Right name on raw job | Series present | Raw data entered TSDB |
| Right name on filtered job | Empty | Sample dropped by metric relabel |
| Scraped vs post metric relabel | Raw 2/2; filtered 2/1 | Evidence of samples dropped during filtering |
| After fixing filter in lab | Filtered receives new samples | Root cause confirmed |
| Historical range before fix | Dropped samples do not reappear | No automatic backfill |
| Restart exporter | Counter child absent until next event | Lazy init/reset |

**Lab takeaway:** "No data" is not a root cause. Three scenarios produce the same empty chart, yet inspecting **exporter sample lines, metric name + labels, and pre/post-metric-relabeling counts** identifies the right layer without arbitrary changes.

## 12. Case Studies: 12 Misdiagnosed "Missing Metric" Scenarios

### 12.1. Case A — Error Counter Disappears After a Deployment

**Symptom:** Two hours before deploy, `checkout_payment_failures_total` had series. After the app restarted, `up=1` yet the counter is empty.

**Investigation:** The client library creates child `{provider="sandbox"}` on the first error; after restart no errors occurred, so the registry has not initialized the child. Raw `/metrics` shows HELP/TYPE with no sample, and `scrape_samples_post_metric_relabeling` is not lower than expected from other metrics.

**Remediation:** For bounded label sets and an error counter that must always be observable, pre-initialize children to 0 at startup and test in staging. Without initialization, adjust dashboards/runbooks to distinguish **no errors** from **unobserved** via exporter health/coverage. Never trigger real payment failures just to populate the counter.

### 12.2. Case B — Metric Names in Old Docs Do Not Match New SDK

**Symptom:** `http_server_requests_total` disappeared after upgrading a library, while the exporter now exposes `http_server_request_duration_seconds_count`.

**Investigation:** Instrumentation library/metric contract changed, not Prometheus scraping. Read raw exposition and relevant changelog/release notes; confirm whether the metric shifted from a request counter to a duration histogram.

**Remediation:** Update dashboards/rules to the new semantics and test RPS/error-rate queries. Do not rename suffixes back to the old name if the underlying data type changed.

### 12.3. Case C — Metric Exists Yet Grafana Variable Holds Old Job

**Symptom:** Expression browser shows `app_requests_total{job="orders-v2"}`; Grafana panel uses `{job="$job"}` with `$job=orders-v1` and shows No data.

**Investigation:** Compare the expanded query and datasource UID, not just the query template.

**Remediation:** Update Grafana variables/filters and the job-rename migration contract, verifying both dashboards and alerts. Do not modify the exporter.

### 12.4. Case D — Allowlist Regex Keeps Only `http_` Metrics

**Symptom:** `checkout_queue_depth` exists on the exporter, target `up=1`, local TSDB is empty.

**Configuration:**

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'http_.*|process_.*'
    action: keep
~~~

**Explanation:** `keep` drops non-matching names even when properly exposed by the app. **Minimal fix:** add only the needed SLI metric/family and review cardinality impact; never switch `keep` to "keep everything" without understanding why the filter exists.

### 12.5. Case E — Target Dropped Before Scraping

**Symptom:** User assumes `metric_relabel_configs` dropped the metric, yet `up{job="new-service"}` is also absent and the target sits in Dropped Targets.

**Cause:** Target `relabel_configs` `keep` selected the wrong namespace, or the Operator did not select the `ServiceMonitor`.

**Remediation:** Inspect `/service-discovery`, `/targets`, and target selectors; do not edit metric filters before an active scrape target exists.

### 12.6. Case F — Exposition Has Metric Yet Scrape Fails Due to Sample Limit

**Symptom:** Raw payload has all metrics, yet `up=0` after the exporter added labels/series; target `lastError` reports sample limit exceeded.

**Explanation:** Exceeding `sample_limit` fails the entire scrape, unlike dropping a single metric. Enabling a poorly designed high-cardinality metric can make many metrics appear missing.

**Remediation:** Reduce dynamic labels/collector output, set sensible limits, and do not simply raise `sample_limit` without bounds in production. Check CPU/RAM/Head/WAL and scrape budgets.

### 12.7. Case G — Exporter Emits Classic Histogram, Dashboard Queries Native Histogram Name

**Symptom:** `request_duration_seconds_bucket`/`_sum`/`_count` exist, yet the dashboard queries `request_duration_seconds` and reports missing.

**Explanation:** Classic histograms emit multiple float series with suffixes; native histograms use a different representation.

**Remediation:** Use PromQL matching the actual metric type, e.g., `histogram_quantile` over `rate(_bucket[5m])` with `le`; review native histogram support/feature flags if needed. Do not conclude "metric filtered" just because bare base name is empty.

### 12.8. Case H — `rate()` Empty When Scraping Is Sparse

**Symptom:** Bare counter has samples, `rate(counter[30s])` is empty, `scrape_interval=1m`.

**Explanation:** Fewer than two samples exist in the range to compute a rate.

**Remediation:** Pick a window matching scrape cadence and problem needs; check sample counts with `count_over_time`. Do not blame a missing source when TSDB already holds the data.

### 12.9. Case I — Metric Only Remains in History After Deployment

**Symptom:** Series appears on last week's chart, yet instant query is now empty while `up=1`.

**Explanation:** Sample went stale after a metric rename or lazy instrumentation; range queries over earlier times still see data.

**Remediation:** Compare timestamps in raw source vs `query_range`; check semantic diffs across deployments. Do not mistake historical data for current state.

### 12.10. Case J — Local Prometheus Has Metric, Remote Backend Does Not

**Symptom:** Local Expression browser returns series, while Grafana querying a long-term backend returns empty.

**Possibilities:** `write_relabel_configs` dropped the metric on remote write, wrong tenant identity, `remote_write` queue/rejections, or compactor/downstream query scope.

**Remediation:** Compare local vs remote at the same timestamp/labelset; inspect outbound filters, queue/backpressure, and receiver permissions. Do not modify `metric_relabel_configs` when local already has the sample and only remote visibility is lacking.

### 12.11. Case K — One Shard Has the Metric, Another Shard Query Does Not

**Symptom:** Querying Prometheus shard 0 directly shows `job="api-x"`, while shard 1 returns empty.

**Explanation:** Target sharding splits series across servers; querying one shard does not represent the entire cluster. HA replicas normally hold the same target subset, though lifecycle and assignment still need checking.

**Remediation:** Query through an authorized HA-aware/global query layer or the right shard/tenant; inspect target discovery sources. Never fake `job` labels across shards to duplicate data.

### 12.12. Case L — Recording Rule Output Missing Despite Raw Metric Presence

**Symptom:** `http_requests_total` exists, yet `job:http_requests:rate5m` is empty.

**Investigation:** Rule not loaded due to wrong Operator `ruleSelector`, PromQL expression references missing labels, rule group failing, or insufficient history since creation.

**Remediation:** Check `/api/v1/rules` health/evaluation, run the raw expression on the same instance/time; rule output **does not backfill** prior to the first evaluation. For critical SLIs, write tests verifying both source presence and rule output with synthetic data.

## 13. Emergency Runbooks by Symptom Type

### 13.1. When Exporter Has the Metric Yet Prometheus Does Not

1. Record the exact scraped exporter URL and latest sample timestamp.
2. Check `/targets`, `up`, and `lastError`; if scraping fails, prioritize network/TLS/parser/limits.
3. Read effective `scrape_configs` and `metric_relabel_configs` for the **exact job** (guarding secrets in config).
4. Compare `__name__`/labels from payload against regex/drop/keep/replace rules.
5. Compare `scrape_samples_scraped` and `scrape_samples_post_metric_relabeling` on the same job/instance.
6. If counts differ consistently, run a synthetic sample test or regex trace to pinpoint the exact rule.
7. Scope the impact: one target, one job, a namespace, or the whole cluster?
8. Prepare a change/rollback plan, estimating cardinality and new series count.
9. Validate config and canary in staging; then apply the minimal single rule/selector edit.
10. Verify the local metric appears **after a fresh scrape**, noting no automatic backfill occurs.

### 13.2. When Raw Payload Lacks the Metric

1. Identify the binary/version/exporter instance and contracted metric name.
2. Check metric registration code paths, registration errors, or feature flags.
3. Determine whether the metric is **event-driven** or initialized at startup.
4. Check if zero values before any event are required.
5. Use unit tests or a synthetic sandbox event to trigger child tuple creation.
6. Verify HELP/TYPE and actual sample lines; do not check only whether the family name appears.
7. Inspect exporter runtime/registry collection errors and exposition format.
8. If renamed, plan contract/dashboard/rule updates cleanly.
9. If pre-initializing, initialize only finite label tuples and measure series cardinality.
10. Add regression tests for **zero events after restart**.

### 13.3. When Prometheus Has Raw Metrics Yet Grafana Does Not

1. Check Prometheus datasource UID/tenant, URL, and cluster/shard queried by Grafana.
2. Extract the **expanded query** from Grafana Query Inspector.
3. Run the bare metric selector (narrowly scoped) on the same backend and timestamp.
4. Add label matchers one by one; inspect dashboard variables.
5. Compare instant/range semantics, step, `$__rate_interval`, and timezone.
6. Check recording rule output vs raw metric.
7. If using a remote datasource, inspect outbound relabeling/remote store/query auth.
8. Update dashboards/rules without arbitrarily dropping stored metrics.
9. Test additional dependent panels/alerts so you do not fix just one spot.
10. Document name/label/schema contracts for future rollouts.

### 13.4. When Exporter Has the Metric Yet `up=0`

Do not start by editing `metric_relabel_configs`. Follow:

~~~text
Target discovery / job / URL
→ HTTP status / TLS / auth / timeout
→ response body / parser / sample limits
→ scrape duration / lastError
→ return to metric relabeling only after up returns to 1
~~~

If Pod restarts/Service targets are stale, check endpoint mapping and target labels in the current scrape pool rather than just pinging an old Pod IP.

### 13.5. When Metric Goes Stale After Restart

1. Compare process startup timestamp against last received event time.
2. Query the bare metric from the **exact instance** before and after restart.
3. Check a fresh exporter response; is the sample emitted yet?
4. If unemitted and lazy semantics are expected, wait for an approved synthetic test or add initialization.
5. If emitted, confirm a fresh scrape happened and check active relabeling.
6. Verify Counter resets/`rate` are not miscomputed across old/new processes.
7. Ensure telemetry-absence alerts remain separate from business alerts.

### 13.6. What Not to Do in Production

- Do not disable all `metric_relabel_configs` just to "find a metric."
- Do not raise `sample_limit` indefinitely when scrapes fail due to cardinality.
- Do not use `or vector(0)` to hide every missing series.
- Do not execute real financially or privacy-risky transactions just to emit an event.
- Do not post bearer tokens or `/metrics` payloads containing PII in public tickets.
- Do not use TSDB admin delete as a fix for a missing metric.
- Do not put dynamic customer IDs into metric names, labels, or annotations.
- Do not edit production PrometheusRule/routing without layer-specific evidence.
- Do not run overly broad URLs/queries that overload production just to check existence.
- Do not claim "history is restored" when only new scrapes have arrived.

## 14. Designing Missing-Metric Detection Without Confusing Absence with Zero

### 14.1. Defining the "Required Metric Must Appear" Contract

Before writing an `absent` alert, ask:

| Question | If the answer is "no" | Appropriate approach |
| --- | --- | --- |
| Must the metric exist immediately after startup? | Child created only after an event | Do not page on bare absence |
| Does every target emit at least one series? | Only certain targets/roles expose it | Segment by target type |
| Are `job/instance` labels stable? | Frequent SD/renaming | Maintain expected inventory and relabel ownership |
| Has at least one scrape occurred in the range? | Newly deployed target | Grace period |
| Must missing metrics alert independently? | Rule runs on the failing Prometheus itself | External checker / monitoring-of-monitoring |
| Is there cardinality budget to pre-initialize? | Labels have dynamic tenant/user IDs | Redesign metric with bounded labels |

A metric that "only appears on error" **should not** be required on every target unless pre-initialized or explicitly instrumented to do so.

### 14.2. Alerting When a Required Metric Is Missing Across an **Entire Job**

Use only for a **metric guaranteed to always exist**:

~~~yaml
groups:
  - name: telemetry.contract
    interval: 30s
    rules:
      - alert: CheckoutRequiredMetricMissing
        expr: |
          absent_over_time(
            checkout_payment_attempts_total{job="checkout-api"}[10m]
          )
        for: 5m
        labels:
          severity: warning
          owner: checkout
        annotations:
          summary: "Required checkout metric missing in job for 10m"
          description: "Check source /metrics, scrape, relabel, and query contract"
~~~

Limitation: `absent_over_time` fires only when **zero samples** exist for the job across the window. With 10 targets, if even 1 target keeps emitting, the expression will not report the other 9 missing. It also cannot distinguish unemitted events from filter drops. This is a **telemetry contract alert**, not a business error-rate alert.

### 14.3. Comparing UP Targets Against Sample Presence by `job,instance`

For a metric required to emit **at least one sample per target**, inside a TSDB with consistent `job,instance`:

~~~promql
(
  up{job="checkout-api"} == 1
)
unless on (job, instance)
(
  checkout_payment_attempts_total{job="checkout-api"}
)
~~~

The result lists targets that are `UP` yet **have no matching metric series** at evaluation time. `unless` performs set subtraction on `job` and `instance`; it can back an alert with appropriate `for` and suppression controls.

**Mandatory checks before using:**

- If the metric only creates children after an event, this triggers false positives for targets with zero events.
- If the metric has multiple label tuples, any single tuple satisfies presence; it will not catch one missing tuple.
- If metric relabeling alters `job/instance`, matching can break.
- An `up=0` target is excluded from the left side; keep a separate scrape-failure alert.
- Across shards/remote backends, both `up` and the metric must share the same dataset/query scope.

Do not deploy this rule to production before proving the contract and target label semantics.

### 14.4. Distinguishing "0 Events" from "Broken Telemetry"

A service can handle zero traffic for 5 minutes while telemetry remains completely healthy. Track:

~~~promql
# 1. Is the exporter still reachable?
up{job="checkout-api"}

# 2. Is a readiness/source-presence metric emitted?
checkout_exporter_initialized{job="checkout-api"}

# 3. Were there events in the window?
sum(rate(checkout_payment_attempts_total{job="checkout-api"}[5m]))
~~~

`checkout_exporter_initialized` is a **hypothetical name defined by the instrumentation team**, not auto-generated by Prometheus. If the first equals 1, the second exists with value 1, and request rate is 0, there is likely **no traffic**; if the second is also empty, investigate the collector path. Do not force every service to invent a new metric if another reliable verification signal exists.

### 14.5. Checking Filters in CI/Config Review

A sound workflow:

1. Maintain a list of **required metric families** per scrape job.
2. Inspect static generated config after Helm/Operator reconciliation, not just values files.
3. Cross-check required names against `metric_relabel_configs` drop/keep rules.
4. Smoke-test in staging with a synthetic exporter **emitting the protected metric names**.
5. Observe `scrape_samples_*` and query raw series post-scrape.
6. Verify metric family names and labels after client library upgrades.
7. Record results and owner sign-off in the PR.

`promtool check config` verifies syntax, **not** whether a keep/drop regex satisfies the data contract. Use tests grounded in real/synthetic samples and effective config.

### 14.6. Sample Exporter Metric-Contract Test

A unit/integration test specification:

~~~text
Given: newly started exporter, zero requests so far
Expect: demo_exporter_ready sample == 1
Expect: demo_http_requests_total child absent (if contract is lazy)

When: synthetic POST /emit called once
Expect: demo_http_requests_total{method="POST",route="/lab"} == 1

When: Prometheus raw job scrape completes
Expect: raw series appears

When: Prometheus filtered job scrape completes
Expect: filtered series does not exist due to intentional drop
Expect: up{job="demo-filtered"} == 1
~~~

Similarly, if a required metric **must initialize to 0**, adjust the Given step to assert a zero sample exists immediately. Never combine conflicting requirements in the same metric contract.

## 15. Operational Signals for Early Fault Detection

### 15.1. Target-Layer Metrics

~~~promql
up{job="checkout-api"}

scrape_duration_seconds{job="checkout-api"}

scrape_samples_scraped{job="checkout-api"}

scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

When exporter code changes:

- `scrape_samples_scraped` drops sharply while `up` stays 1 → exporter may have stopped emitting metrics.
- `scrape_samples_scraped` stays steady yet `post_metric_relabeling` drops → filter or target labels affected metric relabeling.
- Both drop while `up=1` → both exporter schema and filtering/payload changed.
- `up=0` → investigate scrape failure before comparing counts.
- A target disappears completely → use expected target inventory, not `up==0` alone.

### 15.2. Do Not Treat a Gauge as a Counter

For instance, `scrape_samples_scraped` holds the sample count of the latest scrape. Do not apply:

~~~promql
rate(scrape_samples_scraped[5m])
~~~

to compute samples/s because a Gauge is not a cumulative count. To estimate samples/s in a **steady state**, use samples per scrape divided by scrape interval, or use version-appropriate Prometheus ingestion counters/self-metrics while accounting for dropped samples, auto-generated metrics, and HA replicas.

### 15.3. Checking Freshness and Coverage

Checks:

~~~promql
# Latest sample of metric in range, returning sample timestamp.
timestamp(checkout_payment_attempts_total{job="checkout-api"})

# Sample count in 10 minutes per series having data in range.
count_over_time(checkout_payment_attempts_total{job="checkout-api"}[10m])

# Zero samples for required metric across entire job.
absent_over_time(checkout_payment_attempts_total{job="checkout-api"}[10m])
~~~

`timestamp(metric)` returns the timestamp of the sample picked by the instant query, **not when the exporter emitted it** if Prometheus assigns scrape timestamps. For recording rules, timestamp depends on evaluation time. Never use a single sample timestamp to infer full pipeline latency.

### 15.4. "Healthy Self-Metrics" Does Not Prove the Right Metric Exists

| Observation | What it proves | What it does NOT prove |
| --- | --- | --- |
| Process Ready | Prometheus web endpoint is ready | Exporter is exposing the desired metric |
| `up=1` | Target HTTP scrape succeeded | A specific metric family/child was created |
| `scrape_samples_scraped>0` | Payload contains at least one sample | Desired metric name is present |
| `post_metric_relabeling < scraped` | Samples were dropped in relabel stage | The investigated metric was the one dropped |
| Local bare metric exists | Current query scope/time has samples | Grafana/rule/query is right |
| Grafana panel has data points | Query returned results | Full source coverage / accurate SLO |

This is why you must combine **upstream + downstream evidence** instead of trusting one green/red indicator.

### 15.5. Alerting on Filter Drift

Suppose operations expects a filter to drop only debug metrics. After an exporter upgrade, the drop ratio jumps:

~~~promql
(
  scrape_samples_scraped{job="checkout-api"}
  -
  scrape_samples_post_metric_relabeling{job="checkout-api"}
)
/
clamp_min(scrape_samples_scraped{job="checkout-api"}, 1)
~~~

This represents the **fraction of samples dropped in one scrape** within job/instance scope (when labels match for PromQL subtraction). It cannot tell whether a drop was right or wrong, and normal ratios depend on config. Use it as a **drift signal** against a baseline, not with a `>0` threshold since filters may be intentional.

### 15.6. Evaluate Cardinality Before Re-Admitting a Metric

If a filter was dropping `http_requests_total{user_id="..."}` with millions of values, relaxing the filter to re-ingest it can trigger:

- Higher active series and Head memory.
- Higher WAL/disk write throughput and compaction load.
- Expensive label enumeration/metadata scans during queries.
- Higher remote write samples/s and network traffic.
- Data-leak risks from labels.

The right path may be **fixing instrumentation to remove `user_id`** or replacing labels with bounded route/status classes rather than simply opening the filter. Evaluate `prometheus_tsdb_head_series`, churn, and query cost against capacity before rollout.

## 16. Post-Remediation Acceptance Checklist

### 16.1. Data Evidence

- [ ] Verified metric name at the exporter **sample line**, not just HELP/TYPE.
- [ ] Confirmed whether the metric uses lazy initialization or initializes at 0 from startup.
- [ ] Gathered evidence if unemitted: code path/registry/client library semantics.
- [ ] Confirmed exporter URL, port, path, HTTP status, and version match the target.
- [ ] Checked target `up` and active/dropped service discovery.
- [ ] If `up=0`, resolved `lastError` before inspecting metric relabeling.
- [ ] Compared `scrape_samples_scraped` and `scrape_samples_post_metric_relabeling` for the same job/instance.
- [ ] Pinpointed the exact regex/labels causing drops rather than relying solely on total counts.
- [ ] Checked both `metric_relabel_configs` and Operator `metricRelabelings` if applicable.
- [ ] If using a remote backend, checked `write_relabel_configs` separately.

### 16.2. Accurate Queries

- [ ] Queried bare metric with the exact `__name__`.
- [ ] Tested label matchers step-by-step against actual `job/instance` values.
- [ ] Used the proper metric type/representation, especially classic vs native histograms.
- [ ] Compared instant query against historical range at the incident time.
- [ ] Verified scrape interval and sufficient samples for `rate()`.
- [ ] Avoided using `or vector(0)` to hide telemetry failures contrary to business semantics.
- [ ] If using recording rules, verified rule health, expression, and evaluation.
- [ ] Verified Grafana datasource/variables/time range/step/tenant.
- [ ] Avoided generalizing a single-shard query to the entire cluster.
- [ ] Reviewed query API `warnings`/`infos` if expressions handle histograms or mixed samples.

### 16.3. Change Safety and Post-Check

- [ ] Fixed at the right layer, reviewing filters/cardinality/PII before enabling ingestion.
- [ ] Validated config/tests or ran a synthetic canary in sandbox/staging.
- [ ] Prepared a rollback plan and obtained owner approval.
- [ ] Confirmed the metric appears **on subsequent scrapes**, without confusing with history backfill.
- [ ] Checked downstream SLI/recording/alerting consumers relying on the metric.
- [ ] Ensured no duplicate series created by `labeldrop`/rewrites.
- [ ] Avoided triggering real transactions or unauthorized high load to force emission.
- [ ] Kept tokens/PII out of screenshots/logs in tickets.
- [ ] Added regression tests for zero events, renamed metrics, and metric filters.
- [ ] Documented incident report with root cause, evidence, scope, and owner.

### 16.4. When to Hold Go-Live

Do not roll out a change if:

- You haven't proven the exporter actually emits (or is defined to emit) the target sample.
- Removing a filter would ingest unapproved high-cardinality or PII labels.
- The true metric name after a client library upgrade is unknown.
- It is unclear whether the metric is missing locally due to scrape failure, sample limit, or filter.
- Recording/alerting rules still query the old name and risk silent No data.
- Zero vs absent semantics for error-rate/availability SLIs remain unverified.
- No rollback exists if new relabeling config drops data for an entire job.
- Dashboards show 0 via fallback while telemetry health remains unconfirmed.

## 17. Self-Check Questions and Exercises

### 17.1. Seventy Diagnostic Questions by Cause

1. What are the three main causes of a missing metric listed in the lesson title?
2. Why does `up=1` not prove a specific metric was scraped/ingested?
3. Distinguish metric family metadata, a sample with value 0, and a non-existent time series.
4. For a labeled `CounterVec` where `labels(...)` has never been called, must a series exist?
5. Why can an error-only counter vanish after a restart even when the service is healthy?
6. When displaying 0 before any event occurs is required, how do you safely initialize counter labels?
7. Why should you never pre-initialize label values containing per-request/customer IDs?
8. What does an exporter returning `HELP/TYPE` for a Counter with no sample line prove?
9. What checks are needed before concluding a code path never executed?
10. Why shouldn't you trigger real production transactions to "force a metric to appear"?
11. In the Prometheus Python client, what name does a Counter named `foo` typically export as?
12. Which series suffixes does a classic histogram metric family `latency_seconds` emit?
13. Does `http_request_duration_seconds_bucket` always exist with native histograms?
14. Should Counters, Gauges, and histograms all use `rate()` in the exact same way?
15. How do you discover the real metric name when a dashboard uses an outdated name?
16. If the metric name is right yet the `job` matcher is wrong, what does the query return?
17. In what order should you remove/re-add matchers?
18. Why might `route="/orders/123"` fail if the exporter uses route templates?
19. Is the PromQL regex matcher `=~"foo"` anchored to the full string by default?
20. Can `status!="200"` match series that lack the `status` label?
21. When a metric is renamed after a deployment, does historical data stitch together automatically?
22. Why does renaming a metric change series identity?
23. Distinguish `relabel_configs` from `metric_relabel_configs`.
24. Where does `write_relabel_configs` apply relative to local TSDB?
25. Why can a target stay `up=1` while a single sample is lost after scraping?
26. What does `metric_relabel_configs` with `action: drop` and `source_labels: [__name__]` do?
27. How can an `action: keep` rule cause a new metric to go missing?
28. How are relabel regexes anchored?
29. How do multiple `source_labels` and `separator` affect regex matching?
30. Why can `labeldrop` cause two series to collide?
31. Which two points in time do `scrape_samples_scraped` and `scrape_samples_post_metric_relabeling` reflect?
32. Does a difference between those two gauges prove the exact metric under investigation was dropped?
33. What can explain `scrape_samples_scraped=0` with `up=1`?
34. Where should you investigate when `post_metric_relabeling=0` while `scraped>0`?
35. Should you use `rate(scrape_samples_scraped[5m])` to compute ingested samples/s?
36. If a target appears in Dropped Targets, which relabel config should you inspect?
37. If scraping fails with HTTP 401, should you edit metric relabel filters first?
38. What happens when `sample_limit` is exceeded?
39. Can `label_limit` and format parse errors cause `up=0`?
40. Which selectors does Prometheus Operator use to pick up ServiceMonitors?
41. Which objects does `ServiceMonitor.spec.namespaceSelector` select?
42. At which layer does `metricRelabelings` in a ServiceMonitor act?
43. Why is `rate()[30s]` empty when scraping every 1 minute even though a raw query shows samples?
44. How many samples in range does `rate()` normally require at minimum?
45. After an event occurs before the next scrape, how do the exporter and TSDB differ?
46. Why can a previously present metric vanish from instant queries after a restart?
47. What does `count_over_time(metric[10m])` prove?
48. Which timestamp does `timestamp(metric)` return?
49. Does `absent_over_time(metric{job="x"}[10m])` detect an individual missing instance in a multi-target job?
50. Why shouldn't you use `or vector(0)` on every No data query?
51. If the raw metric exists yet recording rule output is empty, where should you check?
52. Does a new recording rule backfill older samples automatically?
53. Which details in Grafana Query Inspector matter for comparisons?
54. Why can two Grafana panels with the same metric name show different results?
55. If local Prometheus has a metric yet the remote backend does not, list three possible causes.
56. If one shard has the metric, can you conclude the whole cluster has it?
57. In the lab, what is the exact counter name?
58. In the lab, which metric remains present before the first event?
59. In the lab, what are the names of the two scrape jobs?
60. Before `POST /emit`, does the counter have a sample line in `/metrics`?
61. After one `POST /emit`, what is the exporter counter value?
62. Why does querying `demo_http_request_total` return empty?
63. Why does querying `demo_http_requests_total{method="GET"}` return empty?
64. After the event, why does the raw job have the counter while the filtered job does not?
65. What is `up{job="demo-filtered"}` expected to remain equal to?
66. After the event, what are the expected `scrape_samples_scraped` and `post_metric_relabeling` values for each job in the lab?
67. After removing the filter in the lab, do samples dropped in the past reappear?
68. Why can `rate()` be empty right after initial exposure even when the bare counter has a sample?
69. What state does restarting the lab exporter put the counter in before the next event?
70. Name five evidence criteria required before concluding "metric filtered after scrape."

### 17.2. Guided Answers

- **1–5.** (1) Never emitted due to code/events, wrong metric name/selector, dropped by metric relabeling. (2) `up` is a scrape-target self-metric and does not check individual metric families. (3) HELP/TYPE is metadata only; sample 0 means the series exists; absence means no child/series exists. (4) No, depends on SDK. (5) Registry/labeled child is recreated only on the first event.
- **6–10.** (6) Initialize finite child label tuples when 0 is semantically valid. (7) Causes cardinality explosion/PII exposure. (8) The metric family is described, yet has no samples yet. (9) Read raw `/metrics`, code paths, and synthetic sandbox unit tests. (10) Financial, security, and real business-state risks.
- **11–15.** (11) Usually `foo_total`; verify against SDK/version. (12) `_bucket`, `_sum`, `_count`. (13) No, native histogram representation differs. (14) `rate` is for Counters; classic histograms use `rate` on bucket/count/sum as appropriate; Gauges are not treated like Counters. (15) Read raw exposition, `__name__` values/API, and contracts.
- **16–20.** (16) Empty vector. (17) Start from raw name, then add verified label matchers one by one. (18) Exporter uses `/orders/{id}` instead of raw IDs. (19) Yes, regex matches the entire label value. (20) Yes, due to missing-label matching semantics; check selectors.
- **21–25.** (21) No. (22) `__name__` is part of series identity. (23) Pre-scrape targets vs post-scrape samples before local TSDB. (24) On the remote-write pipeline; does not remove local series. (25) Dropping/keeping samples in metric relabeling even though the target scrape succeeded.
- **26–30.** (26) Drops samples whose metric name matches the regex. (27) The new metric name is not in the allowlist. (28) Anchored to the full string. (29) Label values are joined by `separator` before regex evaluation. (30) Stripping distinguishing labels can create duplicate labelsets/timestamps.
- **31–35.** (31) Payload sample count vs post-metric-relabeling count for one scrape. (32) No, it only proves some samples were dropped. (33) Exporter emitted no samples or only HELP/TYPE. (34) Effective keep/drop filters. (35) No; they are normally Gauges.
- **36–40.** (36) Target `relabel_configs`/Operator target selection. (37) No, fix auth/network/scrape first. (38) The entire scrape can fail if post-metric-relabeling exceeds the limit. (39) Yes. (40) `serviceMonitorSelector` and `serviceMonitorNamespaceSelector`.
- **41–45.** (41) Namespaces containing Services selected by the ServiceMonitor. (42) Sample metric relabeling before ingestion. (43) Window too short, insufficient samples. (44) At least two. (45) Exporter already has the sample, while TSDB won't receive it until the next scrape.
- **46–50.** (46) Child not recreated yet, or sample went stale/beyond lookback. (47) Sample count in the window, not Counter events. (48) Timestamp of the sample picked by instant query, usually scrape timestamp. (49) No while other instances remain in the job; use inventory/per-target checks. (50) It masks collection failures and can inject an unlabeled zero with a different identity.
- **51–55.** (51) `/rules` health, rule expression, evaluation, output record name, and source samples. (52) No. (53) Expanded query, datasource UID, tenant, time range, step, variables, errors/warnings. (54) Different datasource, labels, time/range/variables/step. (55) `write_relabel_configs` drop; queue/rejections; tenant/query scope/retention.
- **56–60.** (56) No, sharding/HA/query tiers differ. (57) `demo_http_requests_total`. (58) `demo_exporter_ready`. (59) `demo-raw` and `demo-filtered`. (60) No, only HELP/TYPE.
- **61–65.** (61) 1. (62) Wrong name, missing **s** in `requests`. (63) Child only has `method="POST"`. (64) `metric_relabel_configs` drops by `__name__` on `demo-filtered`. (65) 1, because target scraping still succeeds.
- **66–70.** (66) With two exporter samples: raw scraped/post = **2/2**; filtered **2/1**. (67) No automatic backfill; only new scrapes are stored. (68) Fewer than 2 samples so far. (69) In-memory counter child/sample not yet created. (70) Raw exporter sample has exact name; target `up=1`; effective sample filter matches name/labels; pre/post counts drop; raw-vs-filtered or canary proves local TSDB ingests samples after fixing.

### 17.3. Exercise 1 — Diagnosing Two Concurrent Faults

A new service has no traffic, and `checkout_payment_failures_total` is only initialized after the first error. Simultaneously, Prometheus has a `metric_relabel_configs: keep` rule retaining only `http_.*`. Both the exporter and Prometheus are `UP`.

Explain:

1. With no events yet, what do you see in raw `/metrics`?
2. Why might removing the keep filter still not make the metric appear?
3. What synthetic test should you run in sandbox to produce a sample?
4. Once a sample exists, how does the filter act?
5. If you eventually fix both instrumentation and the filter, how do you prove both root causes are resolved?

**Pass criteria:** do not conclude the filter is the sole cause before a sample exists; provide separate evidence at each layer without creating real payment failures.

### 17.4. Exercise 2 — Designing a Metric Contract and Presence Alert

An API has 10 instances. `http_requests_total{route="...",status="..."}` only creates a child on the first request. Operators want an alert if **any individual instance** loses this metric.

Decide:

- Is it reasonable to require a child always, or should you add an `exporter_initialized`/request collector health metric?
- If pre-initializing, which route/status combinations are allowed?
- Write the per-target check using `up==1 unless on(job,instance) ...` and explain false positives.
- Design an additional alert for DOWN targets or targets missing from discovery.
- Define handling for restarts and fresh-data acceptance windows.

**Pass criteria:** forbid per-request/customer-ID metrics/labels, avoid masking missing data as 0, and separate exporter down from required metric missing.

### 17.5. Exercise 3 — Failure After Upgrading a Helm Chart

After a chart upgrade, `ServiceMonitor` still exists yet Grafana shows No data. `/metrics` has the counter; some Prometheus shards report `up=1` while others see no target. The new chart also added a `metricRelabelings` rule with `action: drop`.

Write:

1. A layer diagram to inspect from Prometheus CR selectors to target labels/metric samples.
2. Read-only commands/APIs to inspect active/dropped targets and effective config.
3. Evidence separating unselected targets from filtered samples.
4. A canary rollback strategy if relaxing the filter increases cardinality.
5. Regression tests for the new chart version.

**Pass criteria:** do not remove all filters, do not widen namespace selectors indefinitely, and do not conclude global metric loss from a single shard.

## 18. Official References and Summary

### 18.1. Official Documentation by Layer

Verify the following documents against the **exact versions of Prometheus, exporter, SDK, Prometheus Operator, and Grafana** you run. Specific metric names, native histogram formats, and relabel/parser capabilities vary by version:

- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/) — `__name__`/labels as series identity, samples, and timestamps.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/) — Counter, Gauge, classic/native histogram, and Summary; exposition suffixes.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/) — what to instrument, representing operations, and avoiding dynamic labels.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/) — metric naming contracts, units, and bounded-cardinality labels.
- [Prometheus — Writing exporters](https://prometheus.io/docs/instrumenting/writing_exporters/) — exporter structure, collectors, and error handling.
- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/) — HELP/TYPE metadata, sample lines, and formats.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `scrape_configs`, `relabel_configs`, `metric_relabel_configs`, `write_relabel_configs`, `sample_limit`, `label_limit`.
- [Prometheus — Service discovery and relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config) — regex/`source_labels`/`__name__`/drop/keep/labeldrop.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range selectors, lookback, stale data, matchers.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `count_over_time`, `absent_over_time`, `timestamp`.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — vector matching, `or`/`unless`, aggregation, histogram mixing.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `/api/v1/query`, `/query_range`, `/series`, `/labels`, `/targets`, `/status/config`, and warnings.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — `record:`, group evaluation, and rule health.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — `for` and semantics of empty vectors.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/) — `promtool test rules` with input series/synthetic evaluations.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/) — `promtool check config` and corresponding validation tools.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — local TSDB, retention, and historical gaps.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/) — remote queues, write semantics, and data egress impact.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/) — ServiceMonitor/PodMonitor selectors, endpoints/metricRelabelings, Prometheus resource.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/) — when CRs/targets/rules are not selected.
- [Prometheus Python client — Counter](https://prometheus.github.io/client_python/instrumenting/counter/) — Python Counter labels, increment, and exposition examples.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/) — query editor, instant/range, variables, and debugging.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/) — HTTP query permissions and guarding metric labels with sensitive data.

### 18.2. One-Minute On-Call Cheat Sheet

| Initial observation | Next action |
| --- | --- |
| `up=1` yet raw metric empty | Read exact exporter `/metrics` for **sample lines vs HELP/TYPE only** |
| `/metrics` has no sample | Check code path/events, lazy child, actual metric name, and exporter instance |
| `/metrics` has sample, `up=0` | Check HTTP/TLS/auth/parser/limits/`lastError` |
| `/metrics` has sample, `up=1`, local metric empty | Check metric relabeling, target labels, and query scope |
| `scraped > post_metric_relabeling` | Samples dropped; locate rule by `__name__`/labels |
| Bare metric exists, matcher query empty | Fix selector/label values; do not touch filters |
| Bare metric exists, `rate()` empty | Check sample count/range/scrape interval |
| Raw metric exists, recording output empty | Check `/rules`/group errors/record name |
| Local raw exists, remote missing | Check write relabeling/remote receiver/tenant/queue |
| Grafana No data, Expression browser works | Compare datasource/time/step/expanded query |
| Old metric missing after deploy | Check rename/child initialization/staleness |
| Metric appears after filter fix | Do not claim historical data was backfilled |

### 18.3. Answering the Three Opening Scenarios

**Scenario 1 — Never emitted:** Exporter returns HTTP 200 and `up=1`, yet no sample line exists because no event occurred or the labeled counter child was not initialized. Verify instrumentation/registry/contract; if initial zeros are needed, initialize semantically valid finite labels.

**Scenario 2 — Wrong name:** Exporter/TSDB holds the series under a different name (or different label values) while the dashboard uses an old name. Fix the metric contract/query consumers and transition history; do not modify scrape filters because the data already exists.

**Scenario 3 — Filtered after scrape:** Raw exporter has the sample with the right name and target `up=1`, yet `metric_relabel_configs` drop/keep prevented it from entering local TSDB. Use `scrape_samples_scraped` vs `scrape_samples_post_metric_relabeling` and the effective filter to prove it, apply minimal authorized fixes, and assess cardinality before rollout; skipped scrapes have no self-healing history.

**Conclusion:** When a metric does not appear, do not rush to restart Prometheus, rename labels carelessly, or default to zero. Follow the **chronological chain of evidence**: **did code create the child sample → does raw `/metrics` contain the sample with right name/labels → was the target selected and scraped successfully → did `metric_relabel_configs` drop the metric before TSDB → does local TSDB have samples at the right time → do PromQL/recording/Grafana use the right name, matchers, and window**. An unemitted metric, a misqueried metric name, and a post-scrape filtered metric can all produce the same "No data" chart, yet only **layer-accurate checks** yield safe fixes that preserve data accuracy without triggering a cardinality explosion.
