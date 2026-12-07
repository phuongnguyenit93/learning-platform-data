# What Is Federation and What Data Types Are Pulled from the Source Prometheus Server?

## 1. The Problem: Multiple Independent Prometheus Instances Need a Unified View

A company operates three Kubernetes clusters: `prod-east`, `prod-west`, and `staging`. Each cluster has its own Prometheus server because scrape traffic, target counts, access permissions, and alerting requirements differ. The SRE team needs an overview dashboard showing error rates, requests per second, and CPU usage for the two production clusters **without** turning a central Prometheus server into a scraper for every exporter across the entire infrastructure.

One approach is **Prometheus Federation**:

- Prometheus in each cluster continues to scrape exporters, evaluate recording rules, and manage its local TSDB.
- An upper-tier aggregation Prometheus **scrapes the `/federate` endpoint** of each source Prometheus server.
- On each scrape, the aggregator only pulls the **current values of the time series selected by the `match[]` filter**.
- The aggregator stores those pulled samples as new samples in its own TSDB and can run PromQL queries, render Grafana dashboards, and evaluate additional rules.

**Core definition:** Federation allows one Prometheus server to **scrape time series that have already been collected/stored by another Prometheus server**, instead of directly re-scraping all exporters.

### Lesson Objectives

This lesson belongs to the **Federation** chapter, covering the topic **“What Is Federation and What Data Types Are Pulled from the Source Prometheus Server?”**, in the `OBSERVABILITY_METRICS_PROMETHEUS` module — operating Prometheus from time-series metrics collection, scraping, service discovery, relabeling, label design, PromQL, and recording/alerting rules to TSDB, Grafana, performance, and cardinality. The provided `SPECIAL_NOTE` is empty, so this lesson assumes no additional constraints.

After this lesson, you will be able to:

1. Explain Federation using the **source → `/federate` → downstream scraper** model.
2. Distinguish the type of data pulled: **current sample values of instant-vector-selected time series**, not TSDB history or arbitrary aggregated PromQL results.
3. Distinguish gauge, counter, classic histogram, summary, recording-rule samples, and native histograms in the Federation pipeline.
4. Write `match[]` using valid instant vector selector syntax and understand **union** semantics when multiple matchers are specified.
5. Configure `metrics_path: /federate`, `params.match[]`, `honor_labels: true`, and required labels.
6. Explain external labels, `job`/`instance` collisions, `exported_job`, and `exported_instance`.
7. Understand `honor_timestamps`, sample timestamps, and differences between source and downstream scrape cadences.
8. Choose between hierarchical federation and cross-service federation appropriately.
9. Design upstream recording rules to reduce cardinality and federation bandwidth.
10. Verify with a two-Prometheus lab on localhost and query `up` at both tiers.
11. Monitor `up`, scrape duration, sample count, series duplication, staleness, and network usage.
12. Identify security boundaries, native histogram Protobuf requirements, and common architectural mistakes.

## 2. Architecture Diagram: Federation Is Neither an Exporter Nor Database Replication

```mermaid
flowchart LR
    E1["Exporter /metrics<br/>node, app, kube-state-metrics"] -->|"scrape"| P1["Source Prometheus A<br/>TSDB + recording rules"]
    E2["Exporter /metrics<br/>service B"] -->|"scrape"| P2["Source Prometheus B<br/>TSDB + recording rules"]
    P1 -->|"/federate?match[]=..."| G["Aggregator Prometheus<br/>scrape + TSDB"]
    P2 -->|"/federate?match[]=..."| G
    G -->|"PromQL /api/v1/query"| GR["Grafana"]
```

**Clear separation of roles:**

| Component | What does it do? | What does it NOT do automatically? |
| --- | --- | --- |
| Exporter/application | Exposes metrics at `/metrics` | Does not know the Federation topology |
| Source Prometheus | Scrapes exporters, evaluates rules, stores TSDB | Does not automatically push its entire database to the upper tier |
| Endpoint `/federate` | Exposes current values of selected series | Is not `query_range` or a TSDB snapshot |
| Downstream Prometheus | Scrapes `/federate`, ingests samples, writes to its own TSDB | Does not automatically access the source's full history |
| Grafana | Sends PromQL to the selected data source | Does not understand configured `match[]` filters |
| Remote storage (if any) | Receives/reads data via its own protocol | Is not synonymous with Federation |

### 2.1. Why Is It Called “Scraping Another Prometheus”?

To the downstream server, a source Prometheus is simply a special **HTTP target** with a `/federate` endpoint. The downstream server uses the same periodic scrape mechanism as when scraping an exporter: target discovery, timeout, scrape interval, authentication/TLS, metric relabeling, TSDB ingestion, and target health.

However, the endpoint content differs from `/metrics`:

- Prometheus's `/metrics` normally exposes **metrics of the Prometheus process itself**, such as `prometheus_tsdb_head_series`.
- `/federate` exposes **a set of series held in the source's TSDB/querier**, such as `http_requests_total{job="checkout",...}`.
- `/api/v1/query` evaluates an entire PromQL expression and returns a JSON API result; it is **not** the endpoint a Federation `scrape_config` normally uses.

### 2.2. Federation Is Still Pull-Based

The downstream server initiates HTTP requests according to its `scrape_interval`. The source does not automatically push data downstream whenever a new sample arrives. This differs from Remote Write, which pushes samples from the WAL through a sender pipeline.

### 2.3. The Downstream TSDB Is Independent

Once ingested, federated samples become time series in the downstream TSDB. The downstream server has its own retention, rules, query API, and storage capacity.

This does **not** mean:

- Source block files were copied byte-for-byte.
- The source WAL was replicated.
- Every historical sample at the source is present downstream.
- Data missed while the downstream server was down will automatically backfill after a restart.

Federation is **point-in-time scraping of selected values**, not a database backup.

## 3. What Data Does `/federate` Return?

According to the official Prometheus documentation, the `/federate` endpoint allows reading the **current values of a selected set of time series**. At least one `match[]` URL parameter must be specified.

Suppose the source contains these series:

```text
up{job="node",instance="node-a:9100"} 1
up{job="node",instance="node-b:9100"} 1
up{job="api",instance="api-1:8080"} 1
http_requests_total{job="api",instance="api-1:8080",code="200"} 18342
node_memory_MemAvailable_bytes{job="node",instance="node-a:9100"} 7340032000
```

If the downstream server requests:

```text
/federate?match[]={job="node"}
```

then it selects from the **set of series with `job="node"`**, not the `job="api"` series.

The wire output might look like the following exposition format if server/content negotiation selects text:

```text
up{job="node",instance="node-a:9100"} 1 1796520000000
up{job="node",instance="node-b:9100"} 1 1796520000000
node_memory_MemAvailable_bytes{job="node",instance="node-a:9100"} 7340032000 1796520000000
```

**This is an illustrative sample**, not actual execution output. The millisecond timestamps and values are examples. An actual response may contain HELP/TYPE metadata and Protobuf encoding depending on version and protocol negotiation.

### 3.1. What Does a “Current” Sample Mean?

Prometheus queries the series at the current time using instant vector semantics: it takes the most recent eligible sample within lookback/staleness logic, **not** all samples of the series since ingestion began.

For example, suppose the source has 1,000 samples for `http_requests_total` over 4 hours. A typical `/federate` request provides the **applicable current value** of that series, rather than streaming 1,000 historical samples.

Under normal conditions with 1,000 matching series, a single Federation scrape retrieves roughly one current value point per selected series (along with associated metadata/encoding), **not** the entire history of those 1,000 series.

### 3.2. What If a Metric Previously Existed but Is No Longer Present?

If a series has become stale or has no sufficiently recent sample under instant-vector semantics, it may **not appear in `/federate`** even though the source TSDB still retains its historical samples.

Do not use `/federate` to query “all series that ever existed in the last 30 days” or “every metric of a service deleted yesterday.”

### 3.3. What If the Destination Needs Old Data from Yesterday?

Use PromQL/HTTP Query API with historical timestamps or an appropriate remote storage/query solution; do not ask `/federate` to “return yesterday” using a `match[]`.

To retain history on the downstream server, it must **scrape periodically beforehand** and store the received samples. Downstream history is built from the downstream server's own scrapes, not backfilled in full from the source TSDB when Federation is first enabled.

### 3.4. The Endpoint Does Not Accept Arbitrary PromQL Expressions

Valid:

```promql
up
{job="api"}
http_requests_total{service="checkout"}
{__name__=~"job:.*"}
```

Invalid when placed into `match[]` expecting the endpoint to precompute them:

```promql
sum(rate(http_requests_total[5m]))
histogram_quantile(0.95, rate(http_request_duration_seconds[5m]))
avg_over_time(node_cpu_seconds_total[1h])
```

The second group consists of PromQL computations, **not valid instant vector selectors** for Federation's `match[]` parameter.

## 4. `match[]`: Selecting Series, Not Evaluating Arbitrary PromQL

### 4.1. A Single Matcher

```bash
curl -G -fsS \
  "http://127.0.0.1:19090/federate" \
  --data-urlencode 'match[]={job="prometheus-source-lab"}'
```

`curl -G --data-urlencode` ensures braces, double quotes, spaces, and regex characters are properly URL-encoded.

### 4.2. Selector by Metric Name

```bash
curl -G -fsS \
  "http://127.0.0.1:19090/federate" \
  --data-urlencode 'match[]=up'
```

`match[]=up` selects series whose metric name is `up` at evaluation time.

### 4.3. Selector by Metric Name Regex

```bash
curl -G -fsS \
  "http://127.0.0.1:19090/federate" \
  --data-urlencode 'match[]={__name__=~"job:.*"}'
```

This pattern is typically useful when recording rules follow a naming convention like `job:http_requests:rate5m`. Test regexes against actual metric names to avoid accidentally selecting more series than intended.

### 4.4. Multiple `match[]` Parameters Form a Union

```bash
curl -G -fsS \
  "http://127.0.0.1:19090/federate" \
  --data-urlencode 'match[]={job="prometheus-source-lab"}' \
  --data-urlencode 'match[]={__name__=~"job:.*"}'
```

The result is the **union** of the two matching series sets, not the intersection. A series matching both filters is selected as a single series rather than intentionally duplicated.

If you want the **intersection** of conditions, write **one selector containing multiple label matchers**:

```promql
http_requests_total{job="api",environment="production"}
```

### 4.5. Matchers Must Not Be Overly Broad

Empty selectors or selectors that do not meaningfully constrain metrics may be rejected by the PromQL validator, or if a variant is valid, could select hundreds of thousands of series. Use a metric name or a sufficiently narrow label.

Overly broad example:

```yaml
params:
  'match[]':
    - '{__name__=~".*"}'
```

Even if a selector is syntactically valid under matcher semantics, it can easily produce an enormous Federation scrape. Moreover, label matchers that match an empty string in a selector with no bounded matcher can be rejected by the PromQL parser. It is best to select only the **needed series** rather than all metrics.

### 4.6. `match[]` Is Not a Free-Form Glob

`match[]` takes a **PromQL instant vector selector**; it does not accept `"http_*"` as a shell glob. The correct syntax to filter by metric name prefix is:

```promql
{__name__=~"http_.*"}
```

whereas a plain shell glob:

```text
http_*
```

is not an equivalent filter.

## 5. Configuring Federation on the Downstream Prometheus

A configuration close to the official documentation:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: federation-summary
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{job="api"}'
        - '{__name__=~"job:.*"}'
    static_configs:
      - targets:
          - 'prom-east.internal:9090'
          - 'prom-west.internal:9090'
```

**Important:** `prom-east.internal` and `prom-west.internal` are example DNS names, not automatically reachable targets. Production requires proper DNS, TLS/auth, and network routing.

### 5.1. Meaning of Configuration Fields

| Field | Effect | Keep in mind |
| --- | --- | --- |
| `job_name` | Names the downstream scrape job | Does not replace the source `job` if `honor_labels: true` |
| `metrics_path` | Uses `/federate` instead of the default `/metrics` | Required for Federation |
| `params['match[]']` | Selectors applied at the source | At least one selector; multiple selectors form a union |
| `honor_labels: true` | Preserves source-returned labels on scrape label collision | Officially recommended rule |
| `scrape_interval` | How often downstream calls the source | Affects samples/s and delay |
| `scrape_timeout` | Scrape timeout limit | Must not exceed scrape interval |
| `static_configs.targets` | List of source Prometheus servers | Can be replaced with appropriate service discovery |
| `scheme`/`tls_config` | HTTPS and certificate verification | Protects internal and public networks |
| `basic_auth`/`authorization` | Credentials for the source endpoint | Do not store inline tokens in Git |
| `honor_timestamps` | Whether to keep source-exposed timestamps | Defaults to true; understand duplicates/staleness |

### 5.2. Why Is `honor_labels: true` Important?

Suppose the source already stores labels such as:

```text
up{job="api",instance="api-1:8080"} 1
```

The downstream server scrapes the source at target `prom-east.internal:9090`. Without honoring labels, the downstream server can attach `job="federation-summary"` and `instance="prom-east.internal:9090"` to the sample, altering the meaning of the series.

Federation is intended to preserve the **original job and instance context**. That is why Prometheus documentation explicitly recommends setting `honor_labels: true`.

### 5.3. Checking Configuration for Your Version

```bash
promtool check config ./prometheus.yml
```

This command validates syntax/schema, but it does **not** guarantee that DNS/authorization works, that `match[]` selectors actually match any series, or that cardinality stays within budget.

### 5.4. Reloading When Permitted

Prometheus supports reloading via SIGHUP or HTTP POST `/-/reload` when the lifecycle flag is enabled. Do not expose the reload endpoint publicly just for operational convenience. In a lab, you can perform a controlled server restart instead of enabling an unprotected API.

## 6. Metric Types That Can Flow Through Federation

The topic directly asks **“what data types are pulled from the source Prometheus server?”** Two levels of “type” must be distinguished:

1. **Query level:** Federation retrieves **instant-vector-selected series**, each represented by its current value, not a range vector or full historical sequence.
2. **Sample level:** selected series may carry **float samples** (for counters, gauges, classic histogram components, summary quantiles, recording rules) or **native histogram samples** if both servers and the scrape protocol support them.

| What does the source have? | What can Federation expose? | What must NOT be assumed? |
| --- | --- | --- |
| Gauge | Current float value | Does not include full prior fluctuation history |
| Counter | Current cumulative counter value | Not a precomputed rate/increase |
| Classic histogram | Multiple `_bucket`, `_sum`, `_count` series at the current timestamp | Not a ready-made p95 or a single distribution sample |
| Summary | `quantile` gauge series along with `_sum`/`_count` | Cannot validly aggregate quantiles across instances using `avg` |
| Recording rule | Float/histogram value of the previously evaluated rule series | Does not send the rule expression or recompute history |
| Native histogram | Histogram sample if downstream scrape supports Protobuf/native histograms | Text exposition does not guarantee preserving the native type |
| `up`/scrape health | Instant value of the series generated by the source Prometheus | Downstream federation job's `up` is a separate series |
| Alerting state metric | Selectable if the metric exists and filters allow it | Does not restore Alertmanager silences/notifications |
| Exemplars | Do not assume the full exemplar store is federated | Not a full trace/exemplar transport pipeline |

### 6.1. Counter

Source example:

```text
http_requests_total{service="checkout",code="200"} 912433
```

Downstream receives the count value at federation scrape timestamps. It can compute:

```promql
sum by(service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

**However**, the accuracy of `rate` downstream depends on the new sampling interval, gaps, counter resets, timestamp handling, and sample count. It cannot recover short spikes or brief interruptions missed between two Federation scrapes.

### 6.2. Gauge

Example:

```text
node_memory_MemAvailable_bytes{instance="node-a:9100"} 7152144384
```

Downstream takes the current sample every 30 seconds and can then graph the gauge over time from its own scrapes. If 5-second historical detail from before Federation was enabled is needed, the upstream TSDB may have it, but downstream **does not** obtain it from current scraping.

### 6.3. Classic Histogram

Source contains:

```text
http_request_duration_seconds_bucket{service="checkout",le="0.1"} 1400
http_request_duration_seconds_bucket{service="checkout",le="0.5"} 1900
http_request_duration_seconds_bucket{service="checkout",le="+Inf"} 2000
http_request_duration_seconds_sum{service="checkout"} 451.7
http_request_duration_seconds_count{service="checkout"} 2000
```

Each classic histogram component line is a **separate float time series**. To federate a complete classic histogram, select the `_bucket`, `_sum`, and `_count` metric names with all required labels and `le`, or use a valid metric-name regex selector.

Downstream can compute `histogram_quantile` using the federated bucket counter series, provided all matching bucket series were received.

### 6.4. Summary

Source:

```text
rpc_duration_seconds{service="checkout",quantile="0.5"} 0.04
rpc_duration_seconds{service="checkout",quantile="0.99"} 0.32
rpc_duration_seconds_sum{service="checkout"} 25.7
rpc_duration_seconds_count{service="checkout"} 240
```

Quantile samples are gauge values pre-estimated at the source. **Do not** average per-instance p99 values and treat that as the overall p99. To aggregate latency across instances, prefer an appropriate histogram and select the proper buckets, or record an aggregated metric via an upstream recording rule.

### 6.5. Recording Rules

Suppose the source defines:

```yaml
groups:
  - name: service-rates
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by(job) (rate(http_requests_total[5m]))
```

The source produces the `job:http_requests:rate5m` series on each rule evaluation. Federation selects:

```promql
{__name__=~"job:.*"}
```

Downstream fetches the **values already written into the TSDB by the upstream recording rule**. This is how hierarchical federation is typically designed to cut costs compared to federating all raw request counters.

Note that `job:http_requests:rate5m` is a metric name following Prometheus recording rule conventions, where `:` is valid in traditional metric names; it is not a dynamic computation executed on `/federate`.

### 6.6. Native Histograms

Prometheus supports native histograms as a dedicated sample type. Current Federation documentation states that to scrape native histograms via Federation, **downstream needs `scrape_native_histograms: true`** along with **Protobuf scrape format**. Scraping via classic text does not support native histograms and may drop the native portion, leaving only classic components if exposed by the source.

When multiple sample types (float, counter histogram, or gauge histogram) exist under the same metric name, the Protobuf federation payload may contain multiple metric families with the same name but different types; this does not strictly follow standard Protobuf exposition rules, yet Prometheus has mechanisms to ingest them. Test on the exact version you operate.

Do not assume an old feature flag enables native histogram support; newer Prometheus versions use appropriate scrape/negotiation settings, and behavior varies by release.

## 7. Current Sample Value, Timestamps, and “No Full History”

### 7.1. Example: Source with 6 Samples

The source scraped `http_requests_total`:

| Time | Counter sample |
| --- | ---: |
| 10:00:00 | 100 |
| 10:00:15 | 140 |
| 10:00:30 | 200 |
| 10:00:45 | 270 |
| 10:01:00 | 310 |
| 10:01:15 | 380 |

Downstream calls `/federate` for the first time at 10:01:20. It may receive the series's current sample with value near **380** and the source timestamp depending on exposition/protocol, **not the list of six samples**.

If downstream scrapes every minute, it collects far fewer samples than upstream, affecting `rate` calculations and spike visibility.

### 7.2. Source Timestamps Are Normally Exposed

In Federation, the source normally exposes samples with their original TSDB timestamps. `honor_timestamps` in the downstream scrape config controls whether to preserve endpoint-provided timestamps or stamp them with the downstream scrape time.

```yaml
scrape_configs:
  - job_name: federate
    metrics_path: /federate
    honor_labels: true
    honor_timestamps: true
    params:
      'match[]':
        - 'up{job="api"}'
    static_configs:
      - targets: ["prom-east.internal:9090"]
```

`honor_timestamps: true` is the default in Prometheus, though writing it explicitly helps clarify the choice. If the source scrapes every 30s and downstream scrapes every 15s, you may observe **the same source sample timestamp across two downstream scrapes**. Duplicate timestamp/value samples add no useful time points; if samples with identical timestamps carry different values or multiple sources write the same series, ingestion duplicate/out-of-order errors can occur.

### 7.3. What Happens If `honor_timestamps=false`?

```yaml
honor_timestamps: false
```

Downstream discards source timestamps and uses its own scrape timestamp. This can reduce duplicate-timestamp issues in some scenarios, but it changes **point-in-time semantics**: an old source sample can be stamped with a fresh timestamp, making data look newer than it really is. Do not set it to false merely to mask timestamp errors without verifying correctness.

### 7.4. Staleness

Federation selects current values at a point in time. If a source exporter stops, the source Prometheus may mark the series stale; the series disappears from instant selection, so downstream scrapes may stop seeing it. Downstream also has its own staleness rules when targets or series vanish.

A Grafana panel showing “No data” is not always a Federation network failure; the metric may no longer be in the current instant vector, may lack samples within lookback, or may be filtered out by `match[]`/`metric_relabel_configs`.

## 8. How Federation Differs from Remote Write, Remote Read, and the PromQL Query API

| Characteristic | Federation | Remote Write | Remote Read | Query HTTP API |
| --- | --- | --- | --- | --- |
| Direction | Downstream **pulls** from source Prometheus | Sender **pushes** from WAL/queues | Querying Prometheus **pulls raw series/chunks** | Client sends **expression** |
| Common endpoint | `GET /federate` with `match[]` | `POST /api/v1/write` | `POST /api/v1/read` | `GET/POST /api/v1/query(_range)` |
| Data over the wire | Current values of selected time series | Stream of new samples, batches | Raw samples/chunks for time bounds | PromQL result vector/matrix/scalar |
| History | Downstream builds from its own scrapes | Can store long-term at receiver | Can fetch historical raw data | Backend/query engine computes for requested time |
| Where is PromQL evaluated? | Source can evaluate recording rules *beforehand*; downstream query engine uses ingested samples | Sender does not send expressions | Querying Prometheus evaluates expression | Called server evaluates expression |
| Use case | Aggregate/cross-service view, selective metrics | Streaming to remote storage | Querying historical datasets | Dashboard/API queries |
| Dependencies | `match[]`, scrape interval, labels | WAL/queue, receiver protocol | Remote read protocol | Backend query API |
| TSDB Backup? | No | Not guaranteed by itself | No | No |

### 8.1. Easy-to-Remember Summary

- **Federation:** “Every 30 seconds, give me the **latest value** of the series I care about.”
- **Remote Write:** “Push ingested samples to a remote receiving system.”
- **Remote Read:** “Give me samples/chunks in this time range so my query engine can evaluate.”
- **Query API:** “Evaluate this entire PromQL expression and return the result.”

### 8.2. Federation Is Not `query_range`

Someone might try to fetch 15 days of data by adding `start`/`end` parameters to `/federate`. That is **not the standard Federation interface**. To query history, use `/api/v1/query_range` or an appropriate remote-read backend for your architecture.

### 8.3. Do Not Treat Federation as HA Deduplication

Two source Prometheus servers scraping the same exporter generate two sets of similar samples. Federation does not automatically recognize two sources as replicas to deduplicate time series before or after ingestion. You need clear external labels, an HA query layer, or an explicit topology design.

## 9. Two Federation Patterns Documented by Prometheus

### 9.1. Hierarchical Federation — Lower Tier Keeps Detail, Upper Tier Keeps Aggregates

```mermaid
flowchart TD
    E["Exporters across thousands of nodes"] --> A["Prometheus DC-A<br/>raw metrics + rules"]
    F["Exporters across thousands of nodes"] --> B["Prometheus DC-B<br/>raw metrics + rules"]
    G["Exporters across thousands of nodes"] --> C["Prometheus DC-C<br/>raw metrics + rules"]
    A -->|"recording series"| TOP["Global Prometheus<br/>summary metrics"]
    B -->|"recording series"| TOP
    C -->|"recording series"| TOP
    TOP --> DASH["Global Grafana / SLO overview"]
```

The source in each data center keeps detailed raw series and local alerts. Source recording rules generate `job:requests:rate5m`, `job:errors:rate5m`, or `service:cpu_usage:rate5m`. The global tier only federates those aggregated series.

**Benefits:** the global TSDB holds fewer series, reducing bandwidth and cardinality and simplifying company-wide dashboards. When drilling down to a specific pod/instance, operators query the corresponding local Prometheus instead of trying to copy every sample to global.

### 9.2. Cross-Service Federation — Pulling Selected Metrics from Another System

A `checkout` service Prometheus already has request/latency metrics, while an infrastructure Prometheus holds CPU/memory metrics for the nodes running that service.

The downstream service Prometheus can federate selected CPU/memory metrics from the cluster Prometheus so request latency can be compared with resource pressure at a single query endpoint.

Example:

```yaml
scrape_configs:
  - job_name: cross-service-resource
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - 'node_memory_MemAvailable_bytes{cluster="prod-east"}'
        - 'node_cpu_seconds_total{cluster="prod-east",mode="idle"}'
    static_configs:
      - targets: ["cluster-prom.internal:9090"]
```

Condition: **the source must actually have the `cluster` label** on the series at the Federation endpoint; if the label only exists in external labels, the endpoint may append it under external communication rules. Verify the actual response and semantics before deploying.

### 9.3. When Does Each Pattern Fit?

| Criterion | Hierarchical | Cross-service |
| --- | --- | --- |
| Goal | Unified view across many clusters/DCs | Combine infrastructure and application metrics |
| Scale | Many sources | Typically a few related sources |
| Series to select | Pre-aggregated recording rules/SLIs | A narrow set of metrics by service/cluster |
| Primary queries | Global dashboards, business/service SLOs | Correlated troubleshooting |
| Risk | Global cardinality and loss of detail | Incompatible labels across domains |
| Key design focus | Clear tiering, avoiding duplicates | Specific scope, access control |

## 10. Does Federation Compute Aggregations Automatically?

**No.** `/federate` selects existing time series and returns their current values; it does not automatically turn `http_requests_total{instance=...}` into `sum by(job)`.

To federate aggregated series, create them via **recording rules on the source Prometheus**:

```yaml
groups:
  - name: federation-global-sli
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by(cluster, service) (
            rate(http_requests_total[5m])
          )

      - record: service:http_5xx:rate5m
        expr: |
          sum by(cluster, service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
```

Then downstream selects:

```yaml
params:
  'match[]':
    - '{__name__=~"service:http_.*:rate5m"}'
```

### 10.1. Why Place Recording Rules at the Source?

Suppose a source has 200,000 HTTP counter time series across many instances, routes, and status codes. If global only needs **100 service-level SLIs**, the number of federated series drops dramatically.

The source computes over full raw data while keeping local detail, and downstream receives only the recorded output. There is no need to ship every raw counter to global on every scrape.

### 10.2. Do Not Blindly Take a Rate of a Rate

The recorded series `service:http_requests:rate5m` already has units of requests/second. Downstream must not run:

```promql
rate(service:http_requests:rate5m[5m])
```

and call that requests/second — that is the “rate of a rate,” changing the unit's meaning. To get total RPS:

```promql
sum(service:http_requests:rate5m)
```

If the series already carry proper `cluster` and `service` labels, sum over the appropriate scope.

### 10.3. Which Labels Should Be Kept?

For a global view, keep `cluster`, `service`, `environment`, and possibly `region`; usually drop `pod_uid`, `request_id`, raw URLs, or high-cardinality labels. Do not keep `instance` if the goal is only service-level SLIs; if instance-level drill-down is needed, query those series at the source/local server.

### 10.4. Do Not Double-Aggregate Percentiles

Do not average pod-level p95 values to produce a service-wide p95. For histograms, compute quantiles at a tier that still has full bucket distributions, or record a p95 value computed from raw buckets of the same service **at the source** (noting scope limits). Depending on cross-cluster p95 needs, you may need to keep aggregated bucket rates rather than just numeric p95 values.

## 11. `honor_labels`: Preserving Source `job` and `instance`

Prometheus documentation considers `honor_labels: true` critical when scraping Federation because the source already holds the full labels of the original targets.

The source exposes:

```text
up{job="api",instance="api-1:8080",cluster="prod-east"} 1
```

Downstream configures:

```yaml
- job_name: federation-global
  metrics_path: /federate
  honor_labels: true
  static_configs:
    - targets: ["prom-east.internal:9090"]
  params:
    'match[]':
      - 'up{job="api"}'
```

The expected result preserves source labels such as `job="api"` and `instance="api-1:8080"`.

### 11.1. With `honor_labels=false` (Default for Normal Scrapes)

Conflicting labels between source samples and labels attached by downstream are renamed, for example:

```text
up{
  job="federation-global",
  instance="prom-east.internal:9090",
  exported_job="api",
  exported_instance="api-1:8080",
  cluster="prod-east"
}
```

This **illustrates conflict behavior**, not necessarily every label in all cases; Prometheus renames conflicting labels with an `exported_` prefix according to scrape config rules, then attaches server-side labels.

Consequence: querying `up{job="api"}` downstream can return empty, while `up{job="federation-global"}` mixes series whose semantics have changed.

### 11.2. `honor_labels` Does Not Change `external_labels`

Prometheus's `global.external_labels` are labels added when **communicating with external systems**, and are only added when a series does not already have a label with that name; they do not overwrite existing labels in the local TSDB. Prometheus docs explicitly state that `honor_labels` does not change this external labels rule.

If the source configures:

```yaml
global:
  external_labels:
    cluster: prod-east
    replica: prometheus-a
```

The Federation endpoint can attach these two labels to outgoing series when the raw series lacks the corresponding keys. This is very useful for distinguishing sources, but you must design `replica`/deduplication in the global view to avoid double counting.

### 11.3. Do Not Rely on `honor_labels` to Resolve Every Collision

If two sources expose **the same metric name and labelset**, keeping all labels does not make them distinct. You need a stable source label such as `cluster`/`replica`, or designate only one authoritative source for that series.

## 12. Target Labels, External Labels, and Source-Identifying Labels

### 12.1. Labels Commonly Seen in Federation

| Label | Possible origin | Usage |
| --- | --- | --- |
| `job` | Source scrape job | Classifies exporter/service |
| `instance` | Source target, usually `host:port` | Drill down to an instance |
| `cluster` | Upstream metric label or external label | Distinguishes clusters/DCs |
| `environment` | Upstream/SD/relabel/external | Prod/staging |
| `replica` | HA Prometheus external label | Distinguishes sending source |
| `prometheus` | External label by convention | Identifies deployment |
| `exported_job` | Produced when `honor_labels=false` on collision | Sign of possible misconfiguration |

### 12.2. When a Source Scrapes Multiple Clusters

A single `external_labels.cluster` describes the entire Prometheus server and is **not** suitable when one source Prometheus collects metrics from multiple clusters. In that case, attach labels per target/series—via service discovery or relabeling—so metrics do not get the wrong `cluster`.

### 12.3. Source and Destination Share the Same External Label Name

Suppose the source exposes `cluster="prod-east"` and the destination has `global.external_labels.cluster="global"`. When downstream scrapes, `honor_labels` governs conflicts with **target labels**; it does not turn all raw series into `cluster=global`.

If the global Prometheus later remote-writes or federates to another system, global's own external labels are only added when a series lacks that label. Do not use `cluster="global"` expecting it to overwrite all source clusters.

### 12.4. Dynamic Labels Cause Series Churn

Do not use:

```yaml
global:
  external_labels:
    backup_id: "run-2026-12-06-0315"
    request_id: "abc-123"
```

Values that change per request, backup, or restart create distinct series identities downstream. Use stable deployment-level labels; dynamic metadata belongs in logs, traces, or backup manifests.

## 13. Controlling Timestamps: `honor_timestamps` and Two-Tier Scrape Cadences

Federation normally exposes **source sample timestamps**. Downstream defaults to `honor_timestamps: true`, meaning if a target exposes timestamps, downstream attempts to ingest using those timestamps.

### 13.1. Simulation Table

Source scrapes the exporter every 30 seconds; downstream federation scrapes every 15 seconds:

| Wall clock | Latest sample at source | Federation response | Risk downstream |
| --- | --- | --- | --- |
| 10:00:00 | value 100, timestamp 10:00:00 | 100 @ 10:00:00 | First sample |
| 10:00:15 | no new source scrape yet | 100 @ 10:00:00 | Same timestamp/value |
| 10:00:30 | value 125, timestamp 10:00:30 | 125 @ 10:00:30 | New sample |
| 10:00:45 | no new source scrape yet | 125 @ 10:00:30 | Same timestamp/value |
| 10:01:00 | value 180, timestamp 10:01:00 | 180 @ 10:01:00 | New sample |

Ingestion may ignore a duplicate with the same timestamp and value, and errors if the same timestamp carries a different value. Do not assume useful sample rate increases just because downstream scrapes faster than the source.

### 13.2. Choosing a Reasonable Interval

If the source scrapes every 15s and federated recording rules evaluate every 30s, scraping downstream every 15s can read the same sample twice.

Usually appropriate choices:

- Upstream recording group: 30 seconds.
- Downstream scrape of recording series: 30 or 60 seconds depending on SLO.
- Do not set a faster downstream interval expecting more points than the source actually produces.
- Accept total latency across: source scrape + rule evaluation + downstream scrape + Grafana refresh.

### 13.3. If the Source Is Too Slow

Counter rates require at least two samples in the window. If downstream only receives one sample every 2 minutes and a query uses `rate(metric[1m])`, the result can be empty. Use a sufficiently large window and work with upstream recording rules if fast/stable RPS is needed.

### 13.4. Do Not Use `false` as a Blanket Fix

`honor_timestamps: false` stamps an old source sample with the downstream scrape timestamp, creating the illusion that data is always fresh. It can fit specific scenarios, but must be evaluated against semantics and real data rather than used as a Federation tutorial default.

### 13.5. Investigating Sample Drops Due to Timestamps

If the downstream Prometheus logs `out-of-order sample`, `duplicate sample for timestamp`, or target metrics increase:

- Check whether the source emits original timestamps.
- Check for clock skew between source and destination hosts.
- Check whether two sources are sending the **same metric+labels** into one TSDB.
- Verify whether `honor_timestamps` matches the design.
- Check whether relabeling/merging caused sample data collisions.
- Do not delete the WAL or data directory to “fix” labeling errors.

## 14. Practical Trade-Off: Federate Raw Counters or Recording Rules?

### 14.1. Two Approaches

**Approach A: federate raw counters.**

Source contains:

```text
http_requests_total{cluster="prod-east",service="checkout",pod="checkout-1",code="200"}
http_requests_total{cluster="prod-east",service="checkout",pod="checkout-1",code="500"}
http_requests_total{cluster="prod-east",service="checkout",pod="checkout-2",code="200"}
...
```

Downstream pulls all counters and computes rates/ratios itself.

**Approach B: federate recording series.**

Source computes:

```promql
sum by(cluster,service) (
  rate(http_requests_total[5m])
)
```

and:

```promql
sum by(cluster,service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
```

writing `service:http_requests:rate5m` and `service:http_5xx:rate5m`. Downstream only federates those two series groups.

### 14.2. Pros and Cons

| Factor | Raw counters | Aggregated recording series |
| --- | --- | --- |
| Detail by pod/code | Preserved | May be dropped |
| Downstream cardinality | High with many targets | Lower |
| Federation bandwidth | High | Low |
| Computing rate after downstream scrape | Possible, but at lower resolution | Already computed upstream |
| Overview query speed | Can be heavy | Usually light |
| Incident drill-down | Directly in global if federated | Go back to source Prometheus |
| Changing SLO definitions | Raw data available for other expressions | Depends on selected rule series |
| Best fit | Small subsets/cross-service | Global/hierarchical |

### 14.3. Notes on p95, Buckets, and Histograms

A numeric p95 computed upstream per service may work for displaying individual services, **but do not average p95 values across clusters to obtain a global p95**.

To compute global p95 from classic histograms, keep bucket data aggregated at the appropriate level—typically recording series such as histogram bucket rates by `cluster,service,le`. You can then sum bucket rates across clusters and compute `histogram_quantile`, provided `le` is preserved and semantics remain valid.

### 14.4. Aggregating Counter Rates in the Correct Order

Correct when counters can reset:

```promql
sum by(service) (
  rate(http_requests_total[5m])
)
```

Do not aggregate raw counters before taking the rate:

```promql
rate(
  sum by(service) (http_requests_total)[5m]
)
```

The example above is also syntactically invalid in PromQL without a subquery; even when written as a valid subquery, aggregating before handling counter resets can mask individual instance resets. **Rate first, sum second.**

## 15. Native Histograms and Protobuf in Federation

Current Prometheus Federation documentation states:

> A downstream Prometheus wanting to scrape native histograms via Federation must enable `scrape_native_histograms: true`, thereby using Protobuf exposition.

Example configuration (use only when the source actually has native histograms):

```yaml
scrape_configs:
  - job_name: federate-native-hist
    metrics_path: /federate
    honor_labels: true
    scrape_native_histograms: true
    params:
      'match[]':
        - 'http_request_duration_seconds{service="checkout"}'
    static_configs:
      - targets: ["prom-source.internal:9090"]
```

### 15.1. Why Is Protobuf Needed?

Native histograms store distribution/bucket information in a dedicated sample structure. Classic Prometheus text exposition does not represent native histograms natively, whereas Protobuf exposition supports transmitting histogram fields. Choose the appropriate protocol so the **native part is not silently dropped**.

### 15.2. Do You Need to Set `scrape_protocols`?

When `scrape_native_histograms: true` is set and not overridden, modern Prometheus prioritizes `PrometheusProto`. In setups with custom protocol negotiation, ensure `PrometheusProto` is actually included in the negotiated list and supported by the source. Do not force text-only and expect native histograms to pass through intact.

### 15.3. Mixed Float/Histogram Under the Same Metric Name

A source may hold both float samples and native histogram samples under the same metric name (for example, during instrumentation migration). Federation Protobuf can emit multiple metric families with the same name but different types; Prometheus handles ingesting them via specific implementation logic even though that representation does not strictly follow standard exposition rules.

Test with your actual source/destination versions and verify ingest warnings, buckets/schemas, and corresponding PromQL queries after Federation.

### 15.4. Native Histograms Differ from Classic Histograms

| Type | Samples at source | What downstream needs |
| --- | --- | --- |
| Classic | Float `_bucket`, `_sum`, `_count` series | Select all required names/labels |
| Native | A native histogram sample on a single time series | Native sample support, Protobuf |
| NHCB (native histogram with custom buckets) | Custom-bucket native histogram | Federation may render into classic float histograms in spec-defined cases |
| Summary | Float `quantile` + `_sum`/`_count` | Cannot aggregate quantiles like bucket distributions |

Do not claim native histograms always reduce cardinality in every pipeline, because classic/native conversions during scraping, dual exposition, and backend handling can make a significant difference.

### 15.5. How to Verify

1. Is the source actually ingesting native histograms?
2. Does `/federate` expose a Protobuf native response for that selector?
3. Does downstream have `scrape_native_histograms: true` on the Federation job?
4. Do the binary/config versions support the field and scrape protocol?
5. Do source and destination share consistent naming conventions and compatible sample types?
6. Do `histogram_count`, `histogram_sum`, or `histogram_quantile` queries work and produce sensible numbers?

## 16. Securing `/federate` and Limiting Data Scope

`/federate` reads from the source TSDB. Although it is not an Admin API, it can expose:

- Service and instance topology.
- Labels containing hostnames, namespaces, IPs, clusters, and environments.
- Operational metrics, capacity, and load.
- Labels that inadvertently hold sensitive data.
- Recording metrics covering services or business KPIs.
- Internal deployment metadata.

Anyone with access to the endpoint can send arbitrary `match[]` selectors; **the matchers configured by a legitimate downstream server are not a server-side security policy**.

### 16.1. Minimum Policy

- Do not expose `/federate` to the public Internet.
- Restrict access to required IPs/service accounts only.
- Use TLS with certificate verification and authentication in Prometheus web config or a reverse proxy.
- Enforce per-namespace/tenant authorization where applicable using a real gateway/backend policy.
- Apply rate limits, request/response size limits, and network egress controls.
- Review metrics/labels that must not leave the source.
- Never embed tokens in YAML committed to Git.
- Monitor request volume, scrape failures, and unexpected source CPU/RAM spikes.

### 16.2. Downstream HTTPS Basic Auth Example

```yaml
scrape_configs:
  - job_name: secure-federation
    scheme: https
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{__name__=~"service:.*"}'
    basic_auth:
      username: federation-reader
      password_file: /etc/prometheus/secrets/federation-password
    tls_config:
      ca_file: /etc/prometheus/pki/internal-ca.pem
      server_name: prom-source.internal
    static_configs:
      - targets: ["prom-source.internal:9090"]
```

**Assumption:** the source/gateway is already configured with compatible HTTPS and BasicAuth, valid CA and server SANs, and a user with read permissions. This configuration does not enable TLS/auth on the source; that is configured separately on the server/gateway.

### 16.3. Bearer Token

```yaml
scrape_configs:
  - job_name: secure-federation-token
    scheme: https
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - 'up{job="api"}'
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/federation-read-token
    static_configs:
      - targets: ["prom-source.internal:9090"]
```

The token must have **read-only permissions for the required source/scope**; do not use an admin token capable of deleting data. Do not configure mutually exclusive HTTP authentication methods on the same job.

### 16.4. Never Put Secrets in Query Parameters

`params.match[]` are selectors and can be written to access logs; they must never contain tokens, passwords, or PII. If a metric label already contains PII, the best fix is to **fix instrumentation and remove sensitive data at the source**; do not treat Federation filters as foolproof redaction.

## 17. Controlled Lab: Two Prometheus Servers on Localhost

Lab goal: run two Prometheus instances—one source scraping its own metrics, and one downstream scraping `/federate`. Learners verify via queries: the source has the original `up`; the downstream has both the **federated upstream `up` metric** and the **Federation job's own target-health `up`**.

All commands are **instructions to run in a Linux/WSL lab**, not actions currently executed by the assistant. Do not use a production data directory or public ports.

### 17.1. Diagram

```mermaid
flowchart TD
    A["Source Prometheus A<br/>127.0.0.1:19090"] -->|"scrapes itself /metrics"| ATS["TSDB A: up + self metrics"]
    B["Downstream Prometheus B<br/>127.0.0.1:19091"] -->|"GET /federate?match[]=..."| A
    A -->|"current series values"| B
    B --> BTS["TSDB B: federated metrics<br/>+ own scrape-health"]
    CURL["curl/Grafana"] -->|"PromQL HTTP API"| B
```

### 17.2. Lab Prerequisites

- Compatible `prometheus` and `promtool` binaries.
- `curl`; `jq` optional.
- Ports `127.0.0.1:19090` and `127.0.0.1:19091` are free.
- Permission to create a separate directory with enough disk space for two TSDBs.
- No production systems, remote write, or real alert routing involved.
- Both instances run in the **same network namespace**; if running in separate containers, `127.0.0.1` is not the other container's IP—use container network DNS instead.

### 17.3. Preparing a Fresh Directory

```bash
LAB="/tmp/prometheus-federation-lab"

test ! -e "$LAB" || {
  echo "Lab path exists; choose a fresh path" >&2
  exit 1
}

mkdir -p "$LAB/source-data" "$LAB/downstream-data"
```

Do not add `rm -rf` to wipe an existing directory: if the path is already in use, choose a new path.

### 17.4. Source Prometheus A Configuration

Create `$LAB/source.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: lab-east
    prometheus_replica: source-a

scrape_configs:
  - job_name: federation-source-self
    static_configs:
      - targets: ["127.0.0.1:19090"]
```

Meaning:

- The source scrapes its own `/metrics` every 15 seconds.
- Produces series `up{job="federation-source-self",instance="127.0.0.1:19090"}`.
- Adds external labels during external communication, including `/federate`, if raw series lack those labels.
- No real scrape targets/credentials or production alert receivers.

### 17.5. Validating and Starting the Source

```bash
promtool check config "$LAB/source.yml"

prometheus \
  --config.file="$LAB/source.yml" \
  --storage.tsdb.path="$LAB/source-data" \
  --web.listen-address=127.0.0.1:19090
```

Run the server in terminal A. If the port is busy, change the port **and** update the target and all URLs in the downstream config.

### 17.6. Verifying That the Source Has Data

In another terminal:

```bash
curl -fsS 'http://127.0.0.1:19090/-/ready'

curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="federation-source-self"}'
```

After a few scrapes, the query should return sample `1`. If `up=0`, the source cannot scrape itself; fix the target/port before testing Federation.

### 17.7. Calling `/federate` Directly on the Source

```bash
curl -G -fsS 'http://127.0.0.1:19090/federate' \
  --data-urlencode 'match[]=up{job="federation-source-self"}'
```

You should see exposition-format output:

```text
up{cluster="lab-east",instance="127.0.0.1:19090",job="federation-source-self",prometheus_replica="source-a"} 1 1796520000000
```

This is **illustrative output**; the actual timestamp will differ. Use `curl -G --data-urlencode` instead of placing unencoded braces/quotes directly in the URL.

### 17.8. Creating the Downstream B Configuration

File `$LAB/downstream.yml`:

```yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

scrape_configs:
  - job_name: federate-source
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - 'up{job="federation-source-self"}'
        - 'prometheus_tsdb_head_series{job="federation-source-self"}'
    static_configs:
      - targets: ["127.0.0.1:19090"]
```

The two selectors are unioned: `up` from the source self-scrape and the `prometheus_tsdb_head_series` gauge (if that source self-metric exists in your version). They are already ingested into the source TSDB before the source federation endpoint exposes them.

### 17.9. Validating and Starting Downstream

```bash
promtool check config "$LAB/downstream.yml"

prometheus \
  --config.file="$LAB/downstream.yml" \
  --storage.tsdb.path="$LAB/downstream-data" \
  --web.listen-address=127.0.0.1:19091
```

Run in terminal B. **Never use the same data directory for two Prometheus writers.** Bind only to loopback, and do not enable the Admin API unnecessarily.

### 17.10. Checking the Federation Target Itself

Downstream creates its own health series:

```promql
up{job="federate-source",instance="127.0.0.1:19090"}
```

Query:

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="federate-source"}'
```

Expect `1` when the **`/federate` scrape request succeeds**.

### 17.11. Checking the Series Pulled from the Source

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="federation-source-self",cluster="lab-east"}'
```

Expect a sample from the source self-scrape. Unlike `up{job="federate-source"}`, this is **a series generated by the source and scraped over by downstream**.

### 17.12. Comparing the Two `up` Series

| PromQL on downstream | What does it measure? |
| --- | --- |
| `up{job="federate-source"}` | Did downstream successfully scrape source `/federate`? |
| `up{job="federation-source-self"}` | Did the source successfully scrape itself? |
| `scrape_duration_seconds{job="federate-source"}` | How long downstream took to scrape the Federation endpoint |
| `scrape_samples_scraped{job="federate-source"}` | Number of samples received in the Federation response |
| `scrape_samples_post_metric_relabeling{job="federate-source"}` | Number of samples remaining after metric relabeling |

If the Federation scrape succeeds while a source exporter has `up=0`, downstream target `up=1` **does not mean all source exporters are healthy**. Both health tiers must be monitored separately.

### 17.13. Trying Histograms/Counters If Available on the Source

Source self-scraping exposes many self-metrics, potentially including counters like `prometheus_http_requests_total`. To federate it, add a selector (after confirming the actual metric name):

```yaml
params:
  'match[]':
    - 'up{job="federation-source-self"}'
    - 'prometheus_http_requests_total{job="federation-source-self"}'
```

After several scrapes, downstream can run `rate(prometheus_http_requests_total[5m])` if sample count and interval are sufficient and the target emits the metric. Do not assume a metric exists in every version; check the source first.

### 17.14. Stopping the Lab Safely

Stop each server in its respective terminal. Do not delete `$LAB` while the servers are still running. If you want to clean up the lab, verify the exact path and do not mistake a production TSDB; no automated delete command is provided in these instructions.

## 18. Advanced Lab: Proving the Union of Two `match[]` Parameters

The source holds:

```text
up{job="federation-source-self"}
prometheus_tsdb_head_series{job="federation-source-self"}
prometheus_http_requests_total{job="federation-source-self",handler="/api/v1/query"}
```

Call:

```bash
curl -G -fsS 'http://127.0.0.1:19090/federate' \
  --data-urlencode 'match[]=up{job="federation-source-self"}' \
  --data-urlencode 'match[]=prometheus_tsdb_head_series{job="federation-source-self"}'
```

Both sets of series are returned. If you pass the **same selector twice**:

```bash
curl -G -fsS 'http://127.0.0.1:19090/federate' \
  --data-urlencode 'match[]=up{job="federation-source-self"}' \
  --data-urlencode 'match[]=up{job="federation-source-self"}'
```

under union semantics, a series matching both matchers need not become two independent identities. However, for actual ingestion, check the received series count and logs for warnings; do not use duplicate selectors to try to multiply data.

### 18.1. Testing an Invalid Matcher

A request like:

```bash
curl -G -fsS 'http://127.0.0.1:19090/federate' \
  --data-urlencode 'match[]=sum(rate(up[5m]))'
```

is not a valid instant vector selector for Federation. Do not conclude that PromQL `sum(rate(...))` is invalid; it is simply the **wrong expression type for `match[]`**.

### 18.2. Testing an Empty Endpoint Request

```bash
curl -fsS 'http://127.0.0.1:19090/federate'
```

Omitting `match[]` is not a valid Federation request; the docs require **at least one `match[]`**.

## 19. Advanced Lab: `honor_labels` True vs. False

### 19.1. Baseline True

With `honor_labels: true`, a source metric:

```text
up{job="federation-source-self",instance="127.0.0.1:19090"}
```

keeps the source's `job` and `instance` when downstream ingests it.

### 19.2. Switching to False in a Test Environment

```yaml
honor_labels: false
```

After validating and restarting **lab server B**, querying:

```promql
up{job="federate-source"}
```

will return B's **target-health** and may also include federated data whose labels were renamed to `exported_job` and `exported_instance`.

To distinguish them:

```promql
up{exported_job="federation-source-self"}
```

This is a hands-on way to see why the docs recommend `honor_labels: true`.

### 19.3. Do Not Mix State Across Test Runs

After changing labels, time series identities change; the downstream TSDB may still retain old series within retention. When comparing, query at specific timestamps or use **a fresh lab data directory** so results from previous configurations do not cause confusion.

## 20. Monitoring Federation Performance and Cardinality

The Federation endpoint must scan selected series and encode the response; downstream must parse and ingest them. Overly broad selections burden both source and downstream.

### 20.1. Metrics to Monitor Downstream

| Common metric | Meaning | Action when abnormal |
| --- | --- | --- |
| `up{job="federate-source"}` | Did the Federation endpoint scrape succeed? | Check source, TLS, HTTP status code |
| `scrape_duration_seconds` | Scrape duration | Compare against `scrape_timeout` |
| `scrape_samples_scraped` | Raw samples received from target | Series explosion, overly broad selector? |
| `scrape_samples_post_metric_relabeling` | Samples after metric relabeling | Review drop/keep policy |
| `scrape_series_added` | New series from target during scrape | Check for label churn |
| `prometheus_tsdb_head_series` | Downstream head series | Sizing/cardinality |
| `prometheus_target_scrapes_exceeded_sample_limit_total` (if present) | Scrapes exceeding sample limit | Check version, limit, and request size |

Check the **actual metric names in `/metrics` for your running version**; the list can vary across releases.

### 20.2. Health Queries

Federation target up:

```promql
up{job="federation-source"}
```

Scrape duration relative to a 10-second timeout:

```promql
scrape_duration_seconds{job="federate-source"} / 10
```

If this ratio stays near 1, scrapes are approaching the limit. Do not immediately raise the timeout to a huge number; inspect cardinality, network, and response size first.

Sample count:

```promql
sum(
  scrape_samples_scraped{job="federate-source"}
)
```

### 20.3. `sample_limit` Guardrail

```yaml
scrape_configs:
  - job_name: federate-sli
    metrics_path: /federate
    honor_labels: true
    sample_limit: 20000
    params:
      'match[]':
        - '{__name__=~"service:.*"}'
    static_configs:
      - targets: ["prom-source.internal:9090"]
```

If a scrape receives **more samples than the limit after metric relabeling**, Prometheus treats the entire scrape as **failed**, rather than silently keeping the first 20,000 samples and dropping the rest. This protects capacity but can also drive the target to `up=0` if too many series are selected.

### 20.4. Rough Ingestion Estimate at the Upper Tier

Assume:

- 4 source Prometheus servers.
- Each source exposes 5,000 series after `match[]`.
- Federation scrapes every 30 seconds.
- No identity collisions, duplicate timestamps, or drops.

Theoretical rate:

\[
\frac{4\times 5000}{30} \approx 667\ \text{samples/second}
\]

Samples in one day:

\[
667\times 86400\approx 57.6\ \text{million samples}
\]

Samples in 30 days (simple estimate):

\[
57.6\ \text{million}\times 30\approx 1.728\ \text{billion samples}
\]

This is an **upper-level order-of-magnitude estimate**, excluding stale samples, duplicate timestamps, compression, chunk overhead, and series churn. TSDB disk sizing must use measured bytes/sample, WAL/head usage, and compaction headroom.

### 20.5. Cost Is Not Only Sample Count

- The source must evaluate current instant selectors against its TSDB.
- Network transfer and TLS compression/serialization.
- Downstream parsing/ingestion of series and WAL writes.
- Index cardinality from `cluster,job,instance,replica`.
- Global Grafana dashboard queries.
- Recording/alerting rules adding compute and storage.
- Out-of-order/duplicate processing when data sources collide.

### 20.6. Note on `sample_limit` vs. `metric_relabel_configs`

Using `metric_relabel_configs` can drop metrics before ingestion downstream. However, the source has already built the `match[]` payload and sent it over the network; to reduce source response size, **filter accurately in `match[]`** combined with upstream recording rules.

## 21. Cases Federation Does Not Solve Well

### 21.1. TSDB Historical Backups

Federation does not pull full historical samples and does not protect WAL/blocks like a snapshot. If the source TSDB is lost, downstream only retains the current values it previously scraped—often sparser and/or missing unselected series.

### 21.2. Full-Fidelity Long-Term Storage

If you need every sample with full timestamps retained for 90 days, consider remote write to a long-term backend or an appropriate storage federation/query solution. Calling `/federate` every 30 seconds does not copy raw samples from a 5-second source scrape cycle.

### 21.3. Accurate Global p95 Queries from Per-Cluster Percentiles

Do not federate per-cluster numeric p95 values and average them as a global p95. Proper distribution aggregation requires retaining meaningful bucket distributions/native histograms or designing upstream pre-aggregation.

### 21.4. Querying All Labels Across Millions of Targets

A single global Prometheus scraping all raw samples from 100 cluster sources merely moves the bottleneck from exporters to the global TSDB. Federation is better suited to **selected/aggregated** series and narrow cross-service needs.

### 21.5. HA Deduplication Without Metadata

Two HA Prometheus replicas can return identical series identities; do not simply add both source targets and assume global will deduplicate automatically. Choose one source or design clear `replica` labels and query deduplication.

### 21.6. Multi-Tenant Data Access Control

`match[]` consists only of selectors chosen by downstream, not an enforcement policy for other callers hitting the source. Multi-tenant setups need proper network and authorization policies at the source or gateway.

## 22. Two Health Layers: Federation Target vs. Original Exporter

This is a very common misinterpretation.

Source Prometheus A scrapes exporter target X:

```promql
up{job="node",instance="node-a:9100"} = 0
```

Downstream B successfully scrapes A's `/federate`:

```promql
up{job="federate-source",instance="prom-a:9090"} = 1
```

B can observe **both** facts:

- The HTTP path to Prometheus A is working.
- Exporter X is still down, because the `up` for X produced by A equals 0.

**Do not** use `up{job="federate-source"}` to claim all of A's exporters are healthy. It only measures connectivity to the source Federation endpoint.

### 22.1. What If `/federate` Returns 200 but the Matcher Selects No Series?

The target has `up=1` because the HTTP scrape succeeded, yet `scrape_samples_scraped` may be 0. Data is missing because the filter is wrong or matched nothing, not necessarily because the source is down.

### 22.2. What If the Scrape Target Goes Down?

The downstream job reports `up=0`, and remote sample values may temporarily go missing. Historical data already at the source remains in the source TSDB; however, downstream does not backfill the failed scrape intervals after connectivity recovers.

## 23. Troubleshooting by Symptom and Root Cause

| Downstream symptom | Priority cause | Verified remediation |
| --- | --- | --- |
| `up{job="federate-source"} = 0` | Source down, DNS/network, TLS/auth, or timeout | Check source `/-/ready`, `/federate` URL, logs, scrape duration |
| `up=1` but expected series missing | `match[]` does not match, source series stale, metric renamed | Query `/federate` with selector via `curl -G --data-urlencode` |
| HTTP 400 | Missing/invalid `match[]`; bad selector | Provide at least one instant vector selector; no aggregate expressions |
| HTTP 401 | Missing/wrong Basic/Bearer credentials | Check mounted secrets, expiry, user/token policy |
| HTTP 403 | Lack of read permission or gateway blocked | Check IAM, tenant scope, authz rules |
| HTTP 404 | Wrong `metrics_path`/reverse-proxy path | Set `metrics_path: /federate` |
| HTTP 5xx | Source query/TSDB error or gateway failure | Check server logs, CPU/RAM/TSDB health |
| Scrape timeout | Too many series, slow network, overloaded source | Narrow matchers, use upstream recording rules |
| `exported_job`, `exported_instance` appear | `honor_labels=false` or collision | Enable `honor_labels: true`, compare labels |
| Missing `cluster` label | Source lacks proper label, external label not applied as expected | Inspect raw series, external labels, and actual response |
| Wrong `cluster` value assigned | Series already had label so external label did not overwrite | Fix instrumentation/relabeling upstream |
| Duplicate series | HA replicas or `labeldrop`/target label collision | Design cluster/replica IDs, select source/dedup properly |
| Duplicate sample timestamps | Downstream scrapes faster than upstream / source keeps timestamps | Review intervals, `honor_timestamps`, logs |
| Out-of-order ingestion | Multiple sources sharing labelset or clock skew | Inspect sample timestamps and data identity |
| Grafana shows data but request rates are wrong | Rate over sparse samples / wrong aggregation order | Use upstream recording rates, query with proper units |
| Series count explosion | Overly broad `match[]`, label churn | Narrow regex, recording rules, sample limits |
| `sample_limit` exceeded | Post-relabel sample count exceeds limit | Reduce series at source, adjust budget based on measurements |
| Source `/metrics` has metric but `/federate` lacks it | Source has not scraped/ingested metric or matcher is wrong | Query source local TSDB and check `match[]` |
| Missing native histogram | Text scrape, incompatible native flag/proto/version | Set `scrape_native_histograms: true`, test Protobuf |
| Wrong global p95 | Averaging per-cluster p95s | Use buckets/native histograms with proper aggregation |
| History before enabling Federation missing | Federation does not backfill history | Use source Query API, remote read, or long-term backend |
| Global alert does not fire when source drops | Only alerting on app metrics, not Federation target health | Monitor both Federation scrapes and source health |
| Credentials leaked in logs | Token placed in URL/params | Use secret files/HTTPS/least privilege |

### 23.1. Investigation Order for “No Data”

1. **Does the source have the series?** Query the source `/api/v1/query` directly with the exact metric/labels at the current time.
2. **Is the selector correct?** Use `curl -G` against `/federate` with encoded `match[]`.
3. **Is downstream scraping successfully?** Query `up{job="federate-source"}` and `scrape_samples_scraped`.
4. **Are labels preserved?** Check `honor_labels`, `exported_job`, and source `external_labels`.
5. **Are sample timestamps valid?** Check for duplicate/out-of-order errors, lookback, and staleness.
6. **Is data filtered post-scrape?** Check `metric_relabel_configs` and `scrape_samples_post_metric_relabeling`.
7. **Are TSDB/queries reading the right time?** Query at the same timestamp and check retention.
8. **If the source has multiple replicas**, compare series identities, `cluster`/`replica`, and deduplication.

### 23.2. Do Not Fix Errors by Swapping Endpoints Randomly

If `/federate` returns 400 due to an invalid `match[]`, switching `metrics_path` to `/api/v1/query_range` is not a fix. The Query API returns JSON, not exposition data meant for Federation scraping.

### 23.3. Do Not Copy Prometheus Blocks to Fix Target Scrape Errors

Federation is an HTTP scrape; if metrics are missing due to matchers or labels, fix the config or data contract. Directly copying TSDB blocks between source and destination risks overlap/corruption and is not part of Federation.

## 24. Data Lifecycle, Retention, and Recovery Limits

### 24.1. Federation Does Not Recreate Original History

Suppose the source holds 30 days of data and downstream enables Federation today at 09:00. Once enabled, downstream collects samples scraped from 09:00 onward; it does not automatically acquire the source's 30 days of raw samples.

If the upstream TSDB is deleted tomorrow, downstream retains only the samples it already pulled, at the resolution and with the labels defined by the Federation configuration.

### 24.2. Source and Destination Retentions Are Independent

A source with 15-day retention and a downstream server with 90-day retention will not immediately produce 90 days of data. Downstream **can accumulate 90 days** from the samples it scrapes as long as it operates steadily and policy permits.

If downstream retention is shorter than source retention, older federated samples are deleted according to downstream's own policy.

### 24.3. Do Not Use Federation as a Backup

If full TSDB recovery—including raw historical samples and block structure—is required, use snapshots, backups, and restores. If full-fidelity long-term storage is needed, consider remote write to a supported backend and verify durability/retention. Federation provides no guarantee of recovering every sample scraped at the source.

### 24.4. Source Downtime Between Two Scrapes

If the source is down from 12:00 to 12:10, downstream cannot call `/federate` afterward to recover the 10 minutes of missed source samples. Even if the source TSDB held samples ingested before the outage, `/federate` only exposes current values at the time it is queried, not a historical stream.

## 25. Design Mistakes That Easily Skew PromQL Results

### 25.1. Counter Rate Over Sparse Samples

Source scrapes `http_requests_total` every 15s, but downstream Federation scrapes every 2 minutes. Querying downstream with:

```promql
rate(http_requests_total[1m])
```

frequently lacks at least two samples in the window and returns empty. For stable requests/second, the source can compute a recording rule `service:http_requests:rate5m` every 30s and downstream can federate that series.

### 25.2. Averaging Pre-Aggregated Per-Pod Rates

A `service:http_requests:rate5m` series is already the **total RPS** of the service at the source. If downstream runs:

```promql
avg by(service) (service:http_requests:rate5m)
```

across multiple clusters, that computes the **average RPS per cluster** (assuming non-overlapping datasets), not total RPS. For total RPS:

```promql
sum by(service) (service:http_requests:rate5m)
```

Ensure each cluster is represented **once**, with no HA replicas duplicating series.

### 25.3. Double-Counting Two HA Replicas

Prometheus A and B both scrape a service handling 1,000 RPS. If both send the recorded metric to global:

```text
service:http_requests:rate5m{cluster="prod-east",replica="a"} 1000
service:http_requests:rate5m{cluster="prod-east",replica="b"} 1000
```

A naive `sum` yields 2,000 RPS, which is wrong compared to the real service traffic. Select a single representative source or use an HA deduplication query layer with verified semantics and failure behavior. Do not divide by a fixed `/2`, because one replica might be missing data.

### 25.4. Wrong Cluster Due to External Labels

If the source sets `external_labels.cluster="prod-east"`, but a source recording rule runs:

```promql
sum by(cluster,service)(rate(http_requests_total[5m]))
```

and raw series **do not have `cluster` in the local TSDB**, grouping by `cluster` in the local engine does not inject the external label. Local output may have only `service`; when the output is federated, `cluster` is added according to external labels rules.

Therefore, on a source Prometheus scraping a single cluster, a clearer rule is:

```promql
sum by(service)(rate(http_requests_total[5m]))
```

relying on `external_labels.cluster` in the **Federation output**, **once verified**. If a source scrapes multiple clusters, you must store the `cluster` label per series upstream before grouping.

### 25.5. Computing p95 from Other p95s

```promql
avg by(service) (service:latency_p95_seconds)
```

is not the system-wide p95. For distributions using classic histogram buckets, keep enough bucket boundaries to sum bucket rates **before** computing `histogram_quantile`, or compute p95 at the source scoped to a single cluster/service and display them separately.

## 26. Deciding Between Federation, Remote Write, and Centralized Querying

A decision table before implementation:

| Goal | Preferred approach | Reason |
| --- | --- | --- |
| A global Prometheus only needs RPS/error rates from 20 clusters | **Hierarchical federation with upstream recording rules** | Fewer series, easy global queries |
| A service needs extra CPU/memory from infrastructure Prometheus | **Narrowly scoped cross-service federation** | Combines selected metrics |
| All raw metrics must be retained for 12 months | Remote write + durable long-term backend | Federation does not keep all historical samples |
| Complex queries over 100M series across regions | Appropriate query frontend / distributed query backend | Avoid a single global Prometheus scraping all raw series |
| TSDB backup against disk loss | Snapshot/backup/restore | Federation is not a snapshot |
| HA queries across two replicas | HA-aware dedup query layer or source policy | Federation does not deduplicate by default |
| Querying remote historical raw chunks | Remote Read or query API | `/federate` returns current values only |
| Evaluating PromQL expressions directly on a backend | Backend Prometheus-compatible Query API | Different protocol from Federation |
| Reducing global label cardinality | Source recording rules and narrow matchers | Do not rely solely on downstream metric relabeling |
| Low-latency raw per-instance alerts | Source/local Prometheus alerts | Federation adds hops and sampling delay |

### 26.1. Keep Critical Local Alerts Near the Source

Alerting rules based on container crashes, OOMs, node downs, or 30-second latency spikes should usually be evaluated close to the scrape source. Routing every alert to global via Federation adds delay and risks data loss during network outages. Global alerts should fit aggregated SLIs and overall system availability.

### 26.2. Recording Rules and Consistency

Downstream only sees snapshot-in-time samples of source recording series. If an upstream recording rule fails, the metric may stop updating or federating. Monitor `prometheus_rule_evaluation_failures_total`, rule group health, and sample age at the source, not just downstream `up=1`.

## 27. Operational Runbook: Global RPS Suddenly Drops by 50%

Scenario:

- Global Grafana previously showed 2,000 RPS.
- Now it shows only 1,000 RPS.
- Two production clusters carry roughly equal traffic.
- Downstream Federation still reports some targets up.

### Step 1 — Split RPS by Source

```promql
sum by(cluster) (
  service:http_requests:rate5m{
    environment="production"
  }
)
```

If one cluster disappeared, inspect the corresponding source.

### Step 2 — Check Federation Targets

```promql
up{job="federation-global"}
```

If a source target has `up=0`, check endpoint, TLS/auth, network, and `scrape_timeout`. If all targets have `up=1`, inspect selectors and data.

### Step 3 — Check Upstream Matchers and Recording Rules

Call `/federate` on the missing source with the exact selector; verify whether the source recording rule is generating `service:http_requests:rate5m` with the expected labels. If the global query filters on `cluster="prod-east"` while the source output changed to `cluster="east"`, that can cause No data.

### Step 4 — Check HA Source Duplicates

A topology change may have just removed or added a replica. If RPS dropped from 2,000 to 1,000 after proper deduplication, the earlier figure may have been double-counted. Verify raw series labelsets and an independent traffic baseline before declaring “half of traffic is lost.”

### Step 5 — Check Timestamps and Staleness

`timestamp(service:http_requests:rate5m)` helps assess the freshness of present samples. If a source metric stopped updating and became stale, downstream queries may not see it. Also check group interval, scrape interval, and query lookback.

### Step 6 — Check Sample Counts

```promql
scrape_samples_scraped{job="federation-global"}
```

A sharp drop in sample count while the target remains up points to filter changes or missing source metric series, not necessarily an HTTP error.

### Step 7 — Remediate and Verify

- Restore the correct source matcher or source recording rule.
- Ensure cluster/replica label identities do not change unexpectedly.
- Verify queries on source and downstream at matching timestamps and scopes.
- Monitor 5xx ratio/RPS and stable scrape health.
- Document gaps, since Federation does not backfill missed samples.

## 28. Pre- and Post-Federation Production Checklist

### 28.1. Pre-Design

- [ ] Clear whether goal is hierarchical or cross-service federation.
- [ ] Source servers and target list confirmed by owners.
- [ ] Distinguished `/metrics`, `/federate`, `/api/v1/query`, and `/api/v1/write`.
- [ ] Every `match[]` is a valid instant vector selector.
- [ ] Multiple `match[]` parameters use union, not confused with AND.
- [ ] Metric/series scope is narrow; upstream recording rules preferred for global.
- [ ] Source labels `job,instance,cluster,environment,replica` standardized.
- [ ] Two HA replicas do not cause double counting at global.
- [ ] Sensitive data in labels is not transmitted unchecked.
- [ ] Source-level alerts remain placed appropriately.
- [ ] Understood that downstream does not backfill history from the source.

### 28.2. Configuration and Security

- [ ] `metrics_path: /federate` on the right scrape job.
- [ ] `params['match[]']` has at least one valid selector.
- [ ] `honor_labels: true` enabled, with clear justification if not.
- [ ] `honor_timestamps` checked against upstream/downstream cadences.
- [ ] `scrape_interval` and `scrape_timeout` budgeted.
- [ ] `sample_limit`/`body_size_limit` sized to capacity.
- [ ] Native histograms have `scrape_native_histograms: true` and Protobuf if required.
- [ ] Basic/Bearer credentials via secret mounts, HTTPS/TLS certificate verification.
- [ ] Source endpoint not exposed publicly, protected by rate/access controls.
- [ ] `promtool check config` passes on the target binary.

### 28.3. Acceptance

- [ ] Source `/api/v1/query` has expected metrics.
- [ ] Source `/federate` with the same `match[]` exposes current values.
- [ ] Downstream `up{job="federation-job"}` equals 1 for each source target.
- [ ] Federated source `up` retains original `job` and `instance`.
- [ ] `scrape_samples_scraped` and post-metric-relabel counts within budget.
- [ ] External/source labels not unexpectedly rewritten to `exported_job`.
- [ ] Counter/gauge/recording-rule samples have correct units.
- [ ] Histogram components or native type pass through as expected.
- [ ] No duplicate/out-of-order warnings.
- [ ] Global aggregate queries do not double-count HA replicas.
- [ ] Metrics freshness, staleness, and scrape durations have dashboards/alerts.
- [ ] Rollback plan and owner defined when a source is unreachable.
- [ ] Separate DR/long-term storage architecture in place if full history is required.

## 29. Practice Exercises and Reasoning Questions

### Exercise 1 — Identifying the Data Type

A source has 100 samples for a counter over 25 minutes. What does a single `/federate` call return?

*Answer:* The current value of the series (a single eligible current sample value), not all 100 historical samples.

### Exercise 2 — Union or Intersection?

How do `match[]=up` and `match[]={job="node"}` relate?

*Answer:* **Union** of series matching at least one selector; it does not require a series to be both `up` and `job="node"`.

### Exercise 3 — Valid Selector?

Is `match[]=sum(rate(http_requests_total[5m]))` valid?

*Answer:* No. That is a PromQL computation expression, not an instant vector selector for `/federate`.

### Exercise 4 — Why Does `exported_job` Appear?

Downstream has `job="federation-global"` while the source exposes `job="api"`; after scraping, `exported_job="api"` appears.

*Answer:* `honor_labels` was likely not enabled; the label collision caused renaming. Federation configs normally enable `honor_labels: true`.

### Exercise 5 — Two Kinds of `up`

Downstream queries show `up{job="federation-global"}=1` and `up{job="api"}=0`. Is that contradictory?

*Answer:* No. Downstream successfully reached the source Prometheus, while the source's API exporter is down.

### Exercise 6 — 15-Second Source, 60-Second Federation

Question: Does downstream receive every source sample?

*Answer:* No; downstream only pulls the current value at its scrape times and does not copy the four 15s samples between two 60s scrapes.

### Exercise 7 — Counter Rate

Downstream only receives one sample every 2 minutes, so `rate(metric[1m])` often returns empty. Why?

*Answer:* The 1-minute window has too few samples. Use an upstream recording rate or choose an appropriate cadence/window.

### Exercise 8 — Historical Data Storage

The source keeps 15 days of history, and downstream enabled Federation today. Does downstream immediately have 15 days of data from the source?

*Answer:* No. It starts accumulating data from new scrapes onward.

### Exercise 9 — Classic Histogram

If you federate `http_request_duration_seconds_bucket` without preserving `le` properly, can you compute an accurate p95?

*Answer:* No; complete bucket series/labels are needed according to PromQL `histogram_quantile` semantics and rate calculations.

### Exercise 10 — Native Histogram

What is needed to pull native histograms through Federation?

*Answer:* Downstream `scrape_native_histograms: true`, Protobuf scrape negotiation, and support in both server versions.

### Exercise 11 — Two HA Replicas

Global receives `service:rate5m{replica="a"}=1000` and `{replica="b"}=1000`. Does `sum` give the right answer of 2,000?

*Answer:* Not necessarily; if both scrape the same workloads, that is double counting. HA deduplication or single-source selection is required.

### Exercise 12 — Purpose of Recording Rules

Why federate only `service:http_requests:rate5m` instead of all `http_requests_total`?

*Answer:* To reduce cardinality, network traffic, and downstream processing for global dashboards while keeping detail at the source.

### Exercise 13 — Conflicting External Label

A raw series already has `cluster="staging"`, and source `external_labels.cluster="prod"`. Which value does Federation emit?

*Answer:* The series's existing label is preserved; the external label does not overwrite it.

### Exercise 14 — Too Many Series

A Federation scrape with `match[]={__name__=~".+"}` produces 500,000 samples while `sample_limit` is 20,000. Does Prometheus keep the first 20,000?

*Answer:* No; when `sample_limit` is exceeded after relabeling, **the entire scrape fails** rather than keeping a random subset.

### Exercise 15 — Need 90 Days of Raw Metrics

Should you rely solely on a 1-minute Federation scrape?

*Answer:* No, if full raw samples are required. Use remote write, a long-term backend, or appropriate backups.

### Exercise 16 — Source Down Then Recovered

Federation is interrupted for 10 minutes. Upon recovery, does `/federate` automatically return all 10 minutes of missed history?

*Answer:* No. It returns current values of selected series at serving time.

### Exercise 17 — TSDB Snapshot

Can Federation replace backing up and restoring a source TSDB?

*Answer:* No. It provides neither blocks, WAL, nor equivalent historical fidelity.

### Exercise 18 — Security Concern

A company leaves `/federate` public because downstream only requests SLI metrics. Is that safe?

*Answer:* No. Someone else can send different `match[]` selectors to read any currently exposed data without network/authz controls.

### Exercise 19 — p95 Expression

Two clusters have p95=100ms and 500ms. Is the average (300ms) the company-wide p95?

*Answer:* No. Distribution data (histogram buckets/native histograms) and proper aggregation are required.

### Exercise 20 — Grafana Query API

Can `/federate` replace `/api/v1/query_range` for evaluating `sum(rate())` over 30 days?

*Answer:* No. `/federate` fetches selected current values; the Query API evaluates expressions and historical data.

## 30. Extended Interview Questions

**Q1:** “Is Federation pull or push?”

*Hint:* Downstream scrapes the source using `/federate`; remote write is the push mechanism from the WAL.

**Q2:** “When should you choose hierarchical Federation?”

*Hint:* Multiple DCs/clusters; global needs aggregated SLIs only, while local retains raw drill-down.

**Q3:** “What type does a source time series have when pulled via `/federate`?”

*Hint:* Current instant-series value; float sample for standard metrics, or native histogram if protocol-supported. Not a full range vector.

**Q4:** “What parameter is required at a minimum?”

*Hint:* At least one `match[]` instant vector selector.

**Q5:** “Why `honor_labels: true`?”

*Hint:* Preserves source-provided `job` and `instance`, avoiding `exported_job` and downstream label overwrites.

**Q6:** “How do you distinguish a Federation target failure from a down source exporter?”

*Hint:* Two `up` series with different `job` labels; plus sample counts and target scrape duration.

**Q7:** “Why doesn't Federation backfill history?”

*Hint:* The endpoint returns current values; downstream only accumulates data across its scrapes.

**Q8:** “Should you federate raw series from all exporters?”

*Hint:* Only if required and within capacity; global hierarchical setups typically choose aggregated recording rules.

**Q9:** “What do native histograms require?”

*Hint:* Protobuf exposition and `scrape_native_histograms: true`.

**Q10:** “Can you use an external label to overwrite an incorrect raw label?”

*Hint:* No; external labels are only added if the key is not already present on the series.

**Q11:** “Why can downstream `rate` lose accuracy?”

*Hint:* Resampling intervals, timestamps, counter resets, and missing intermediate samples.

**Q12:** “How do you reduce global query costs while keeping per-instance alerts?”

*Hint:* Upstream recording rules, local alerts, federating only service-level SLIs, and using local queries for drill-down.

## 31. Summary

1. Federation is **one Prometheus selectively scraping time series from another Prometheus** using the `/federate` endpoint.
2. The endpoint returns **current values** of series selected by **at least one `match[]` instant vector selector**; multiple `match[]` parameters form the **union of series sets**.
3. It **does not** return full TSDB history, execute arbitrary PromQL aggregate expressions directly, or replicate WAL/blocks.
4. Data can consist of **float samples** (gauges, counters, classic histograms, summaries, recording rules) and **native histogram samples** when using Protobuf and proper scrape settings.
5. Downstream must configure **`metrics_path: /federate`** and typically **`honor_labels: true`** to preserve original `job/instance` labels.
6. `honor_timestamps` and source/downstream scrape cadences affect freshness, duplicate timestamps, and sample resolution.
7. **Hierarchical Federation** suits global dashboards using source recording rules; **cross-service Federation** serves narrow cross-system metric combinations.
8. Federation does not deduplicate HA replicas or derive global p95 from local p95s; proper label design and metric math are required.
9. Constrain matchers, metric cardinality, and scrape budgets. Monitor Federation target `up`, `scrape_duration_seconds`, `scrape_samples_scraped`, and source health.
10. Protect `/federate` against unauthorized access; `match[]` is not an authorization layer.
11. When full raw history, backups, or distributed queries are needed, evaluate remote write, remote read, query frontends, or TSDB snapshots accordingly.
12. A two-Prometheus lab lets you observe **two distinct `up` series** and separate data-source health from the Federation job's HTTP scrape status.

### Official References

- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): definition, hierarchical/cross-service federation, `/federate`, `match[]`, `honor_labels`, native histograms.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `metrics_path`, `params`, `honor_labels`, `honor_timestamps`, sample limits, TLS/auth, and external labels.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric labels, time series identity, float/native histogram samples.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/): counter, gauge, histogram, summary.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vector selector, time range, staleness, and lookback.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): sum/avg, vector matching, and aggregation.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, `histogram_quantile`, and sample computations.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing aggregate metrics before Federation.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): data model, Protobuf exposition, and Federation scrape requirements.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): distinguishing `/api/v1/query` and `/api/v1/query_range` from `/federate`.
- [Prometheus — Remote Read API](https://prometheus.io/docs/prometheus/latest/querying/remote_read_api/): historical raw retrieval via a protocol separate from Federation.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB/WAL/retention, backups, and remote storage.
- [Prometheus — Security](https://prometheus.io/docs/operating/security/): securing server endpoints and metric data.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): validating configurations before deployment.
