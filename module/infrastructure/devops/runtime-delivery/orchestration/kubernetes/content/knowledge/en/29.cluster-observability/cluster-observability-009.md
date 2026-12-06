# Limiting Cardinality, Retention, and Cost of Observability Data

> **Chapter:** Cluster Observability  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Scope:** Observing Kubernetes operations through metrics, logs, traces, and Events; managing time-series counts, ingestion rates, retention periods, and resource budgets; while still ensuring incident detection, workload diagnostics, and safe desired-state operations.

In Kubernetes, a Deployment may run dozens of replicas, an HPA continuously creates and tears down Pods, DaemonSets collect telemetry across every node, and controllers emit Events in real time. If you simply **collect every label, every log line, and every span and keep them indefinitely**, the observability system can become the primary bottleneck: Prometheus runs out of RAM, remote-write falls behind, log pipelines saturate disk/network, tracing backends blow through budgets, dashboards stall, and alerts arrive late.

Conversely, cutting data in the wrong places is equally dangerous: dropping SLO metrics silences alerts, aggressive trace sampling hides failing transactions, overly short log retention blocks incident postmortems, or deleting audit logs violates legal mandates. This lesson focuses on **balancing three objectives simultaneously**:

1. **Sufficient signal:** detect anomalies and answer operational questions in time.
2. **Bounded cost:** enforce budgets for ingestion, storage, queries, network, and data retention.
3. **Security and verifiability:** protect sensitive data; manage configs with clear owners, GitOps, tests, and rollback paths.

There is no single `kubectl` command that enforces a uniform "cardinality quota" across Prometheus, Loki, Tempo, Jaeger, and observability SaaS platforms. Kubernetes `ResourceQuota` manages only the resources it supports; **real telemetry caps** usually must be enforced at instrumentation, collectors, scrapers, gateways, or backends.

## Learning objectives

After this lesson, you can:

1. Explain the role and structure of **metrics, logs, traces, and Kubernetes Events**; distinguish operational telemetry from audit evidence.
2. Estimate **series cardinality** from metric names and label combinations; recognize exploding labels such as `user_id`, `request_id`, `pod_uid`, and raw URLs/paths.
3. Distinguish **active series**, **series churn**, **samples/second**, **label cardinality**, **native/classic histograms**, and **query cardinality**.
4. Choose bounded metric labels: HTTP route templates instead of raw URLs, finite status sets, and deliberate workload identities.
5. Understand Prometheus data-handling stages: instrumentation, service discovery, `relabel_configs`, `metric_relabel_configs`, sample/label limits, recording rules, and `write_relabel_configs`.
6. Design collectors and OpenTelemetry pipelines with suitable filtering/transforms/batching/sampling while protecting critical signals.
7. Select retention per need: hot/detailed data, long-term aggregated rollups, error traces, security audits, and compliance.
8. Model costs across ingest bytes, samples, active series, storage, indexing, queries, egress, and replication without confusing raw bytes for the actual invoice.
9. Apply budgets and attribution by cluster/namespace/service/team, with alerts before caps are breached.
10. Know how to debug Prometheus OOM, remote-write backlogs, log ingestion throttling, metric cardinality spikes, and overly heavy dashboard queries.
11. Complete a **zero-load** lab: compute series/samples/logs/traces from small fixtures, review sample configs, and draft a verifiable cardinality-reduction plan.
12. Use runbooks, case studies, exercises, and checklists to govern telemetry as a shared, version-controlled resource.

## 1. Observability data architecture in Kubernetes

### 1.1. Four signal types to distinguish

| Type | Primary structure | Answers | Cost drivers |
| --- | --- | --- | --- |
| **Metrics** | Time-stamped numeric values, metric name, and labels | "How are error rate, p99 latency, CPU, and queue depth changing?" | Active series, sample count, label index, and query cost |
| **Logs** | Text/JSON event records with timestamp/context | "What error did this request or Pod report?" | Ingest bytes, indexing, retention, full-text queries |
| **Traces** | Spans linked by trace ID, parent/child, attributes | "Which services did the request traverse, and where was it slow?" | Span count, attribute/event sizes, sampling, search/index |
| **Kubernetes Events** | API objects recording controller/component changes | "Why is a Pod Pending, FailedScheduling, or FailedMount?" | Control-plane object churn, short retention, API list/watch |

**Do not swap these types interchangeably.** Metrics excel at SLO alerting and trends, logs provide message-level detail, traces capture distributed paths, and Events support Kubernetes lifecycle analysis. Placing `trace_id` inside a metric label may look convenient for linking individual requests, yet typically causes **massive cardinality growth**; instead, use exemplars, trace links, or structured logs as designed.

### 1.2. A typical data pipeline

~~~mermaid
flowchart LR
    APPS["Pods / applications"] --> M["Metrics endpoints"]
    APPS --> L["stdout/stderr / structured logs"]
    APPS --> T["OpenTelemetry spans"]
    NODE["kubelet/cAdvisor/node exporters"] --> M
    KSM["kube-state-metrics"] --> M
    API["Kubernetes API/Events"] --> C["Event collector"]
    M --> P["Prometheus / metrics agent"]
    L --> LC["Log collector"]
    T --> OT["OTel Collector"]
    P --> MQ["Metrics TSDB / remote write"]
    LC --> LQ["Log backend"]
    OT --> TQ["Trace backend"]
    C --> EQ["Event/audit destination"]
    MQ --> D["Dashboards / alerts / SLO"]
    LQ --> D
    TQ --> D
    EQ --> D
~~~

Actual paths vary: Prometheus can store a local TSDB and/or remote-write; OTel Collector can handle metrics, logs, and traces; log backends may index labels per tenant; SaaS vendors bill by bytes, samples, or active series. **Confirm your actual architecture** before applying a cost formula.

### 1.3. Cost is not just disk space

A telemetry surge can drive up:

- **CPU:** parsing, transforming, compressing, indexing, querying, and alerting.
- **RAM:** active time series, labels, queues, caches, and high-cardinality aggregations.
- **Disk:** TSDB blocks/WAL, log files, trace storage, and local buffers.
- **Network:** scraping/exporting, remote-write, cross-region egress, log/trace shipping.
- **Backend:** ingest workers, indexes/shards, query replicas, retention, and replication.
- **Reliability:** data loss, dropped samples, query timeouts, missed paging alerts.
- **Security:** PII/tokens leaking into labels, log bodies, or trace attributes and persisting past policy.

A Pod granted only 100m CPU can still emit enough logs or metric series to force shared backends to scale. Pod CPU/RAM ResourceQuotas **do not automatically cap that Pod's telemetry output**.

### 1.4. Three questions before adding a signal

1. **Which operational decision** needs this data? SLO alerting, capacity planning, incident response, or auditing?
2. **What resolution is needed?** Per request, per Pod, per HTTP route, every 15 seconds, every minute, or daily summaries?
3. **Who pays the cost and holds access?** Owner, retention duration, PII presence, and query frequency?

If you do not know the use case, retention period, and owner, do not enable DEBUG logs or add an unbounded label in production.

## 2. Metric cardinality: definition and calculation

### 2.1. What is a time series in Prometheus?

A time series is uniquely identified by **metric name plus a set of label name/value pairs**. For example:

~~~text
http_server_requests_total{
  service="checkout",
  method="GET",
  route="/orders/{id}",
  status_code="200",
  cluster="staging-a"
}
~~~

That combination of values is **one series**. If `route` or `status_code` changes, it becomes a different series. Scraping new samples over time for the same series does not increase the **series count** as long as labels stay constant; it increases the **sample count**.

### 2.2. Cardinality of a label and its combinations

Suppose a metric has:

~~~text
service:       3 values
method:        4 values
route:        20 values
status_code:   6 values
cluster:       2 values
~~~

If every combination produces data, the theoretical upper bound is:

\[
N_{\text{series}} \le 3\times4\times20\times6\times2=2{,}880.
\]

This is the **Cartesian-product ceiling**, not a guaranteed real-world count. Some services will not serve every route/method/status code, so actual counts may be lower. Still, the math shows how adding a single label dimension multiplies series count many times over.

### 2.3. When `request_id` triggers an explosion

Add a `request_id` label with 100,000 values in the observation window. If each request attaches its own ID to the metric:

~~~text
Before: small fixed set of method/route/status combinations
After:  nearly every request creates a brand-new series
~~~

Do not treat `2,880 × 100,000` as the **exact real count** if request IDs correlate with specific routes/methods; nevertheless, the **risk of tens or hundreds of thousands of new series** is very real. Metrics are not designed to use `request_id` as a per-transaction lookup key.

Put IDs into trace spans or log records with proper retention and access controls; keep metric labels low-cardinality:

~~~text
service, route_template, method, status_class
~~~

### 2.4. Cardinality vs. series churn rate

Two distinct concepts:

| Term | Meaning | Example |
| --- | --- | --- |
| **Active series** | Series currently tracked by the TSDB/backend within a measurement window | 200,000 series currently receiving samples |
| **Series churn** | Rate at which series are created and then disappear | 5,000 new Pod UIDs every 10 minutes |
| **Samples/s** | Rate at which samples are written across series | 200,000 series × 15s scrape ≈ 13,333 samples/s |
| **Unique label values** | Count of distinct values for a single label | 50,000 `user_id` values |
| **Total series over time** | All combinations seen over the retention window | Often far larger than active series |

A system with only 30,000 active series that creates 200,000 short-lived series every hour can still suffer heavy **WAL/index churn, metadata, and compaction** overhead. Reporting only "active series are below threshold" can miss the problem.

### 2.5. Sample counts depend on scrape interval

With 100,000 steady series scraped every 15 seconds:

\[
\text{Samples/day}=100{,}000\times\frac{86{,}400}{15}
=576{,}000{,}000.
\]

If scraped every 60 seconds for the same active series:

\[
100{,}000\times\frac{86{,}400}{60}=144{,}000{,}000.
\]

Slowing scrape frequency from 15s to 60s cuts theoretical samples by 4x **assuming series count and scrape success stay constant**, yet **does not reduce active series proportionally**. It also lowers resolution, hides short peaks, and degrades alert responsiveness. Never lengthen intervals arbitrarily for critical SLO signals.

### 2.6. Classic histograms have a multiplier

A classic latency histogram emits series such as:

~~~text
http_request_duration_seconds_bucket{le="0.05",route="/orders"}
http_request_duration_seconds_bucket{le="0.10",route="/orders"}
...
http_request_duration_seconds_bucket{le="+Inf",route="/orders"}
http_request_duration_seconds_sum{route="/orders"}
http_request_duration_seconds_count{route="/orders"}
~~~

If configured with **10 exported bucket boundaries** (including `+Inf` as in the example), one label combination generates **10 `_bucket` series + 1 `_sum` + 1 `_count` = 12 series**. With 2,000 label combinations, this single histogram produces around **24,000 series**.

Note that **Prometheus native histograms** represent samples differently from classic histograms, so you cannot assume the same 12x multiplier applies. Verify client library support, native histogram compatibility across storage/remote-write, and actual billing/cost when switching formats.

### 2.7. Volatile Kubernetes labels

Labels/attributes that become dangerous if used indiscriminately:

| Label | Why risky | Alternative |
| --- | --- | --- |
| `pod_uid` | Every Pod replacement generates a new UID | Aggregate by workload/service; keep UID in logs/traces when needed |
| `pod_name` | Deployment/Job Pod names change continuously | Use for short-term Pod/node diagnostics; avoid on every SLO metric |
| `container_id` | Restarts create new IDs | Short-retention debugging only |
| `user_id`/`customer_id` | Huge value space, PII | Never use as metric label; keep in logs/traces with security controls |
| `request_id`/`trace_id` | Nearly unique per request | Exemplars/logs/traces instead of labels |
| `raw_url`/`path` | IDs/query strings produce unbounded values | Use route template `/orders/{id}` |
| `exception_message` | Free-form, variable strings | Use finite error codes/classes |
| `git_sha`/`image_digest` | Churns on every deploy | Intentional info metrics only; aggregate out in dashboards |
| `namespace`/`service` | Usually needed, but grows with tenant count | Govern with budgets, owners, and naming standards |

**Do not strip all Kubernetes labels reflexively.** Certain metrics need `pod`, `node`, or `container` to diagnose CPU, memory, OOMs, and scheduling. The right approach is **specifying label sets per metric type and matching retention horizons**.

## 3. Kubernetes-specific sources of cardinality

### 3.1. Workloads churn under schedulers and controllers

Kubernetes frequently replaces Pods during:

- Deployment rolling updates creating new ReplicaSets/Pods.
- HPA scaling replicas up and down.
- Pods getting OOMKilled, evicted, or losing their node.
- DaemonSets spinning up Pods on new nodes.
- Jobs/CronJobs launching one-off Pods.
- StatefulSets replacing Pods (logical name stays stable, UID changes).

If every metric attaches `pod_uid` or `container_id`, new series appear across every lifecycle transition. Result:

~~~text
Concurrent Pods:            200
Pod creations per day:    2,000
Metrics per Pod:            500

Rough active series:        200 × 500 = 100,000
New series identities/day: 2,000 × 500 = 1,000,000
~~~

This illustrative calculation assumes 500 distinct series per Pod with no overlap. **Series churn** can be huge even with only 200 concurrent Pods. Separate **container/Pod-level metrics for debugging** from **workload/service-level aggregates for SLOs**.

### 3.2. `kube-state-metrics` does not measure runtime CPU

`kube-state-metrics` (KSM) exposes metrics about **Kubernetes object states**, such as Deployment status, replica counts, resource requests, or configured labels. It is distinct from runtime metrics from kubelet/cAdvisor or node exporter.

Flags/options allow exporting Kubernetes object labels/annotations onto KSM metrics. Allowing all annotations—which often carry:

- Frequently changing commit hashes or image digests.
- Free-text owners or ticket IDs.
- Arbitrary labels on ephemeral Jobs.
- Sensitive metadata or PII mistakenly placed in annotations.

can drive sharp increases in cardinality and metadata exposure. **Allowlist only necessary Kubernetes labels/annotations**; exact flag/config names depend on your KSM version.

### 3.3. Target labels vs. application labels

Prometheus may attach target metadata to a scrape target:

~~~text
job="orders-api"
instance="10.1.2.3:8080"
namespace="orders"
pod="orders-api-7bb6..."
node="worker-2"
cluster="staging"
~~~

Meanwhile, the application exports:

~~~text
http_requests_total{route="/orders/{id}",method="GET",status="200"}
~~~

When combined, **each replica/target** multiplies the application label combinations. If one metric already has 120 series/target across 50 targets, observed series approach `120 × 50 = 6,000`, before even counting other labels.

Saying "the metric only has three labels" does not prove low cardinality; **job/instance/pod/cluster** from discovery also become part of the series identity.

### 3.4. Container metrics must keep appropriate granularity

Metrics like container CPU, working-set memory, OOMs/restarts, and node pressure require granular identifiers to pinpoint faults. Two useful tiers:

1. **Short-term raw diagnostics:** Pod/container/node labels sufficient to isolate incident causes.
2. **Long-term recording rules/rollups:** aggregated by namespace, workload, service, node pool, or cluster for trends and SLOs.

Dropping `container` from all CPU metrics makes it hard to tell which sidecar spiked load. Keeping `container_id` for months on every metric is expensive and offers little value after Pods are gone.

### 3.5. Cardinality of HTTP metrics

Avoid:

~~~text
http_requests_total{
  path="/users/123/orders/987?token=abc",
  request_id="req-001",
  user_id="123"
}
~~~

Prefer:

~~~text
http_requests_total{
  route="/users/{userId}/orders/{orderId}",
  method="GET",
  status_class="2xx"
}
~~~

This is a **label design change at instrumentation**, not merely dropping labels after emission. Never put API tokens or query strings into metrics, because metric labels appear in metadata APIs, query results, dashboards, alerts, and logs.

### 3.6. SLO metrics must remain stable across Pod replacements

Measuring request error ratio:

~~~promql
sum(rate(http_requests_total{service="checkout",status_class="5xx"}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

This formula assumes the application exposes the metric with `status_class="5xx"`. It returns the error ratio over instrumented traffic, requiring handling for **zero denominators** and health/probe endpoints to keep SLOs accurate.

Key point: **service-level** metrics should stay valid when Pods are replaced. When drilling into a single Pod, use short-retention Pod metrics alongside logs/traces rather than forcing `pod_uid` onto every SLO alert.

## 4. Label design conventions and budgets from instrumentation onward

### 4.1. Choose labels using operational questions

Before adding a label, answer:

1. Do we need to group or filter by this dimension in an alert or dashboard?
2. Does its value set have a **reasonable upper bound**?
3. Does the value change on every request, deploy, or restart?
4. Could it contain personal data or secrets?
5. If omitted, can logs or traces still provide detail during investigation?
6. When replicas/namespaces/clusters scale up, what is the expected maximum series count?

Example dimension budget for HTTP metrics:

| Label | Example values | Design budget | Notes |
| --- | --- | --- | --- |
| `service` | `checkout` | Per service catalog | Requires an owner |
| `route` | `/orders/{id}` | Reviewed route template set | Forbid raw URLs with query params |
| `method` | GET/POST/PUT/DELETE | Small and finite | Consistent uppercase |
| `status_class` | 2xx/3xx/4xx/5xx | Small and finite | Specific status code allowed per endpoint if justified |
| `cluster` | `staging-a` | Managed cluster inventory | No arbitrary ad-hoc names |
| `request_id` | Unique | **Never a metric label** | Use traces/logs |

**Budgets are owned agreements**, not just numbers written on a slide; CI, instrumentation tests, and ingestion limits should enforce them.

### 4.2. More labels are not necessarily more useful

A metric with six 2-value labels caps at 64 combinations. Adding a seventh label with 1,000 values jumps the cap to 64,000. Adding dimensions "just in case we need them later" is an expensive decision.

Do not go to the opposite extreme of banning all labels: stripping `route` from a latency histogram hides whether `/checkout` slowed down while static health routes stayed fast. Pick the **lowest resolution that still answers operational questions**.

### 4.3. Avoid labels populated from user-supplied input

Fields that must not become metric labels:

- Search terms, emails, phone numbers, full IP addresses when unnecessary.
- `user_id`, `tenant_user_id` with millions of values.
- Raw URLs containing order IDs, UUIDs, query strings.
- Raw SQL statements, raw exception messages, stack traces.
- Arbitrary values copied from request headers.

If the business needs per-customer analytics, build an **analytics pipeline or controlled logs/traces with proper permissions, querying, and retention**. Never force Prometheus to act as a per-customer transaction store.

### 4.4. Beware of metric labels being "dropped" post-emission

Dropping a label at a collector can collapse distinct series into **identical label sets**. For example:

~~~text
requests_total{route="/orders",user_id="A"} 10
requests_total{route="/orders",user_id="B"} 20

After dropping user_id:
requests_total{route="/orders"} 10
requests_total{route="/orders"} 20
~~~

This does not automatically add up to 30. For counters, colliding series can cause duplicate/out-of-order sample rejections or broken jumps. **The preferred fix is updating instrumentation so `user_id` is never emitted**, or using a pipeline stage that **aggregates with proper counter/metric semantics** before sending downstream.

If high-cardinality series are already ingested, a recording rule can aggregate properly across labels:

~~~promql
sum without (user_id) (rate(requests_total[5m]))
~~~

However, a recording rule **does not remove raw series from the TSDB**; reducing ingestion/retention requires changing collection or dropping/transforming upstream while testing that counter semantics stay intact.

### 4.5. Exemplars link metrics to traces

Some stacks attach **exemplars** to tie a histogram/counter observation to a trace ID without creating a `trace_id` label on **every metric time series**. When supported:

~~~text
p99 latency rises
  → histogram metric query
  → exemplar trace ID
  → open specific trace to diagnose
~~~

Availability depends on exporters, Prometheus/OpenTelemetry versions, TSDB/backends, and Grafana integration. **Do not assume exemplars exist everywhere**; and since exemplars carry identifiers, govern access to telemetry data consistently.

### 4.6. Metric names and backward-compatible changes

Renaming `http_requests_total` to `http_server_requests_total` can break dashboards and alerts. Safe migration workflow:

1. Inventory dashboards, recording rules, and alerts referencing the old metric.
2. Design the new metric with accurate labels/counters/histograms.
3. Run a **time-boxed** dual-emission or transition window if capacity allows.
4. Update queries/alerts and verify zero data gaps.
5. Remove the old metric in a subsequent release and confirm series/sample drops.

Indefinite dual emission **doubles the cost** of overlapping metrics; always assign an owner and migration deadline.

## 5. Limiting cardinality in Prometheus without breaking signals

### 5.1. Precedence of control points

~~~mermaid
flowchart LR
    SRC["App instrumentation / exporters"] --> SCR["Scrape target discovery"]
    SCR --> ING["Prometheus ingest + local TSDB"]
    ING --> REM["Remote write"]
    REM --> BACK["Remote backend"]
    ING --> QUERY["Recording rules / PromQL"]
    BACK --> QUERY
~~~

Typical priority order:

1. **Fix instrumentation/exporters:** stop generating unbounded series at the origin.
2. **Select needed targets/metrics:** scrape only operationally valuable metrics.
3. **Filter/transform at scrape time:** cut ingest before local TSDB where safe mechanisms exist.
4. **Filter remote-write:** avoid shipping unneeded data to costly remote backends.
5. **Recording rules/rollups:** pre-compute fast aggregates for dashboards and long-term retention.
6. **Retention/query budgets:** cap costs of data already stored in backends.

Do not rely solely on query limits to "cure" series explosions: query limits protect dashboards, while **ingest/WAL/index are still under full strain**.

### 5.2. `relabel_configs` vs. `metric_relabel_configs`

In Prometheus scrape configuration:

- `relabel_configs` runs on **target metadata before scraping**: selects targets and attaches/edits target labels.
- `metric_relabel_configs` runs on **samples after scraping, before ingestion**: can drop or rewrite series, though it does not undo exporter generation cost or HTTP scrape payload transfer.
- `write_relabel_configs` in `remote_write` runs on samples **during remote transmission**, without reducing what was ingested into the local Prometheus TSDB.

**Do not confuse these three stages** when projecting savings: dropping at `remote_write` lowers the remote backend bill without shrinking local head-block RAM.

### 5.3. Example config dropping a debug metric at scrape time

**Prometheus configuration snippet example**, not a complete Kubernetes manifest:

~~~yaml
scrape_configs:
  - job_name: app-demo
    scrape_interval: 30s
    static_configs:
      - targets:
          - app-metrics.monitoring.svc:8080
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_request_per_user_total'
        action: drop
~~~

If `debug_request_per_user_total` serves no alerts and carries a massive user ID label, dropping at scrape cuts local TSDB ingestion. Still:

- **Confirm no alert, dashboard, or recording rule depends on that metric.**
- `regex` must match the exact target name; never use `.*` carelessly.
- Previously ingested data stays in TSDB until retention/deletion cleans it up; dropping does not erase history immediately.
- The app/collector still pays the CPU/network cost of generating and serving the HTTP scrape payload.
- Actual syntax/topology varies under Prometheus Operator/Helm CRDs; `ServiceMonitor` uses its own fields—never paste this raw snippet as a Kubernetes object.

### 5.4. Why `labeldrop` is a double-edged sword

A rule like:

~~~yaml
metric_relabel_configs:
  - regex: 'request_id'
    action: labeldrop
~~~

can force series that previously differed by `request_id` to **collide on labels**, corrupting ingestion or counter totals. Never deploy it to production expecting counters to sum automatically. Instead:

- Remove `request_id` at the instrumentation source first.
- Or drop the **entire misdesigned metric** and replace it with a properly aggregated metric.
- If aggregation is required downstream, use an exporter/collector aggregation processor with proven semantics.
- Maintain regression tests verifying metric cardinality, counter monotonicity, and alerts.

### 5.5. `sample_limit` and label limits

Prometheus supports scrape safeguards such as `sample_limit`, `label_limit`, `label_name_length_limit`, and `label_value_length_limit` depending on version. These protect against runaway targets emitting too many samples or labels.

However, these are **circuit breakers**, not automatic aggregation policies. When exceeded, **the entire scrape can fail** per configuration semantics, dropping healthy signals alongside offending metrics. Example snippet:

~~~yaml
scrape_configs:
  - job_name: app-demo
    scrape_interval: 30s
    sample_limit: 10000
    label_limit: 40
    static_configs:
      - targets:
          - app-metrics.monitoring.svc:8080
~~~

These numbers illustrate a **pre-sized target**; never apply them blindly to node-exporter, KSM, or Prometheus itself, which have vastly different sample counts. Always monitor `up`, scrape failures, samples-scraped, and error logs, and test in a sandbox before enabling in production.

### 5.6. `write_relabel_configs` and remote backends

Example sending only a subset of metrics to a long-term backend:

~~~yaml
remote_write:
  - url: https://example.invalid/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_request_per_user_total'
        action: drop
~~~

This is a **conceptual example** with a non-existent URL, no credentials, and not to be applied. It reduces remote transmission volume while metrics remain in the local TSDB (unless also dropped at scrape). When moving long-term dashboards/alerts to a remote backend, verify where each rule executes before dropping metrics.

### 5.7. Recording rules are not automatic retention

~~~yaml
# Prometheus rule file example; not a complete Kubernetes resource.
groups:
  - name: checkout-rollups
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, route, method) (
            rate(http_requests_total{service="checkout"}[5m])
          )
~~~

The rule creates **new aggregated series** for faster queries or long-term reporting. Raw series remain intact if scrape/retention settings stay unchanged; thus adding recording rules initially **increases active series slightly**. Savings appear only when you pair raw vs. rollup retention and `remote_write` policies intentionally—`record` does not delete raw data on its own.

### 5.8. Querying cardinality in a sandbox

In a Prometheus instance with small data and a scoped job, you can run:

~~~promql
# Count series currently present in the instant vector for a job scope.
count({job="app-demo",__name__=~".+"})
~~~

~~~promql
# Top metric names by series count within a small job.
topk(10, count by (__name__) ({job="app-demo",__name__=~".+"}))
~~~

~~~promql
# Series count by route if this metric exists.
count by (route) (http_requests_total{job="app-demo"})
~~~

These queries are examples; remove comments when running in UIs/APIs and adjust the job name to your environment. **Never run full-cluster series scans on large production Prometheus instances without tight job/tenant/time filters**, as cardinality-exploration queries themselves can trigger query overload and OOMs. On large systems, prefer TSDB/backend cardinality inspection reports with clear owners and limits.

### 5.9. Current counts do not reveal 30-day series churn

Instant vectors reflect only series with recent samples per PromQL lookback semantics. They do not count **every labelset that ever existed during retention**. To investigate churn, inspect ingestion/TSDB head series created/removed metrics per Prometheus version, backend cardinality reports, and TSDB status tools within authorized scope.

Never run `promtool tsdb analyze` directly against live serving production data without a runbook and platform approval, because reading live blocks adds overhead; use a safe snapshot/copy for offline analysis.

## 6. OpenTelemetry Collector: limits, transforms, and protecting pipelines

### 6.1. The Collector is not a place to "dump everything"

OpenTelemetry Collector (OTel Collector) typically follows:

~~~text
Receivers → Processors → Exporters
                  ↓
       memory/batch/filter/sampling
~~~

One deployment can receive OTLP from services, enrich Kubernetes metadata, filter attributes, batch, and export to metrics/logs/traces backends. However, costs arise at **multiple stages**:

- SDK generates data/labels/spans.
- Receiver ingests payload over the network.
- Processor parses, maps, and buffers.
- Exporter compresses and ships remotely; retries grow queues.
- Backend ingests, indexes, stores, and queries.

Filtering at the Collector **does not eliminate instrumentation or network costs from SDK to Collector**. For unbounded labels/attributes, reducing at the source always takes priority.

### 6.2. Resource attributes and telemetry attributes can be misused

An OTel resource may carry:

~~~text
service.name = checkout
k8s.namespace.name = orders
k8s.pod.name = orders-api-123
k8s.pod.uid = <unique-uid>
deployment.environment.name = staging
~~~

If every resource attribute is automatically converted into **Prometheus labels on every metric**, high-cardinality attributes inflate series counts. Define explicit metadata mappings:

| Attribute | Metrics | Logs | Traces |
| --- | --- | --- | --- |
| `service.name` | Keep | Keep | Keep |
| `k8s.namespace.name` | Keep if isolating tenants | Keep | Keep |
| `k8s.pod.name` | Selective by metric | Usually helpful | Helpful for diagnostics |
| `k8s.pod.uid` | Avoid on all service metrics | Can keep short-term | When needed for correlation |
| `enduser.id` | Never convert to metric label | Only with legal/PII policy basis | Only when needed and protected |
| `request_id` | Never create metric series | Emit in structured logs | Use trace context |

OpenTelemetry Semantic Conventions can rename/evolve across versions; verify actual emitted attributes when upgrading SDKs/Collectors. Do not rely on an old table expecting every exporter's schema to stay identical.

### 6.3. Memory limiter and batching stabilize pipelines, not cardinality governance

An OTel Collector pipeline usually includes:

- **Memory limiter:** reduces Collector OOM risk during traffic bursts; may return errors/drop data depending on signal/pipeline behavior.
- **Batch:** cuts request overhead to backends and improves compression/throughput.
- **Queue/retry:** rides out temporary backend unavailability; needs max queue and retry budgets.
- **Filter/transform:** drops low-value or sensitive records by rule.
- **Sampling:** reduces exported trace volume using keep/drop decisions.
- **Kubernetes metadata enrichment:** great for querying, but must allowlist which attributes become labels.

Do not treat `memory_limiter` as a hard series quota or tenant budget. If it protects stability by refusing telemetry, **alert on dropped/refused telemetry**, especially signals needed for incident response.

### 6.4. Conceptual pipeline example and placement of limits

~~~yaml
# ARCHITECTURE TEMPLATE, not a runnable Collector configuration.
# Receivers/exporters, credentials, TLS, and processor schemas must be
# verified against your specific Collector distribution/version.
receivers:
  otlp:
    protocols:
      grpc: {}
      http: {}
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
    spike_limit_mib: 128
  batch:
    timeout: 5s
    send_batch_size: 512
exporters:
  # Target exporter config to be confirmed by platform owner.
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: []
~~~

**The snippet above has no valid exporter** and must not be applied. It illustrates common processor ordering only; distributions/versions may require different schemas and concrete exporters. Never discard telemetry in production with `exporters: []`.

### 6.5. Filter logs/traces by value, not cost alone

Decision order:

1. **Forbid at source:** passwords, bearer tokens, payment cards, full PII across all signals.
2. **Protect mandatory data:** error/critical audit events and approved SLO signals.
3. **Trim verbosity:** repetitive DEBUG logs, routine success traces, redundant attributes.
4. **Aggregate/summarize:** counters/histograms, exemplars, recording rules.
5. **Retain by tier:** short-term detail, long-term aggregates, compliance-driven security audits.

Naively dropping logs containing the word `error` can destroy investigative evidence; every telemetry type needs an owner defining "critical evidence" before drop rules are deployed.

### 6.6. Handling backend ingestion failures

When a backend returns 429/503, the Collector buffers and retries:

~~~text
Backend overloaded
  → exporter retry queue grows
  → Collector memory/disk queue fills
  → receiver pushes backpressure onto apps
  → app SDKs drop or spool telemetry
  → visibility into the incident itself is lost
~~~

Monitor the Collector independently: queue occupancy, rejected items, send failures, dropped data, export latency, CPU/memory, and disk buffers. Never collect internal Collector metrics with unbounded per-item labels.

### 6.7. Multi-tenant limits must sit at trusted boundaries

If a Collector is shared across namespaces, never trust an app-supplied `tenant_id` field to enforce budgets. Use identities from mTLS/verified tokens, Kubernetes metadata from trusted sources, or dedicated per-tenant endpoints/Collectors. Protect:

- Who can send to the receiver?
- Who can attach/set resource attributes?
- Who can modify pipeline/filter/exporter configurations?
- Who can read another tenant's logs/traces?
- Who gets billed for ingested data?

**A spoofed label can simultaneously shift costs onto another team and leak data into the wrong backend partition.**

## 7. Logs: byte caps, label cardinality, and retention

### 7.1. Logs and metrics have different cardinality concepts

For logs, distinguish:

- **Log rate:** records/s, bytes/s.
- **Record size:** stack traces, JSON payloads, request bodies.
- **Indexed labels/facets:** fields indexed for fast filtering.
- **Stream cardinality:** e.g., in Loki, label value combinations generating separate log streams.
- **Full-text/query cost:** shards/chunks/bytes scanned per search.
- **Retention:** how long records stay; indexes and chunks can follow distinct lifecycles.

Do not equate "100,000 log lines" with "100,000 Prometheus series". Logs are commonly billed/sized by **bytes and indexing**, though systems like Loki are also highly sensitive to stream counts driven by labels.

### 7.2. Never put request IDs into log stream labels

Example structured log:

~~~json
{
  "timestamp": "2026-11-29T09:00:00Z",
  "level": "ERROR",
  "service": "checkout",
  "namespace": "orders",
  "route": "/orders/{id}",
  "trace_id": "demo-trace-id",
  "request_id": "demo-request-id",
  "message": "database connection timeout"
}
~~~

In a Loki-style log backend:

- Labels/indexed streams can retain `service`, `namespace`, and `level` where appropriate.
- `request_id`/`trace_id` belong in **log bodies/structured metadata** supporting lookup, not as high-cardinality stream labels.
- PII fields must be redacted/truncated per policy before storage.

Structured metadata, indexing/search, and query syntax vary by backend and version; never apply Loki-specific rules blindly to Elasticsearch or SaaS platforms.

### 7.3. Calculating log bytes from emission rate

Suppose 300 Pods each write 200 lines/minute on average, averaging 500 bytes/line (uncompressed):

\[
300\times200\times500=30{,}000{,}000\text{ bytes/minute}.
\]

In one day:

\[
30{,}000{,}000\times1{,}440
=43{,}200{,}000{,}000\text{ bytes/day}
\approx43.2\text{ GB/day}.
\]

Over 30 days at a steady rate, estimated **raw log bytes** are `43.2 × 30 = 1,296 GB ≈ 1.30 TB` (decimal GB). This is **not a guaranteed billing total**: compression, indexes, replication, backlogs, metadata, and pricing tiers can change the bill significantly.

### 7.4. DEBUG logs escalate costs exponentially

Switching log level from WARN to DEBUG can increase:

- Records/s and average record size.
- Network egress and parsing CPU.
- False-positive alert queries if searches are unfiltered.
- Indexed fields/cardinality.
- Risk of exposing PII/tokens inside request bodies.

Enable DEBUG **only for a single service/replica or a short time-boxed window with a TTL**, record a change owner, and revert afterward. Never enable cluster-wide DEBUG without capacity and security approval.

### 7.5. Controlling log sources and backends

Layers:

| Point | What can be done | Limitations |
| --- | --- | --- |
| Application | Log level, sampling, structured fields, truncation | Requires code/config changes and testing |
| Container runtime/kubelet | Log rotation/max files | Caps local disk retention, **does not cap write throughput** |
| Log collector | Filtering, redaction, batching, dropping debug | Risk of dropping valuable records |
| Ingestion gateway | Per-tenant bytes/s, burst/429 | Backpressure can fill local buffers |
| Backend | Retention/index/query quotas | Ingested traffic may already incur charges |
| Object storage | Lifecycle/retention tiers | May not adjust indexes and linked metadata |

Measure controls by **bytes accepted, bytes dropped, queue lag, and time to find needed logs**, not just invoice reduction.

### 7.6. Kubernetes Events are not a long-term log store

Kubernetes Events capture transitions such as `FailedScheduling`, `BackOff`, and `FailedMount`. They typically have a **short lifecycle/TTL and may be aggregated/rotated** by the API server/controller. Never rely solely on `kubectl get events` days later to investigate past incidents.

To keep Events longer, ship them into a log/event backend with governed retention and access controls. However, **never substitute Events for Kubernetes API audit logs**: audit logs capture requests, actors, and API decisions per audit policy, whereas Events are component status notifications.

### 7.7. Choosing log retention by use case

Example design policy (not a default):

| Log class | Primary access | Illustrative retention | Rationale |
| --- | --- | --- | --- |
| Application DEBUG | Short-term troubleshooting | 1–3 days | Expensive, prone to verbose detail |
| Application INFO/WARN | Operational investigation | 7–14 days | Needed to reconstruct incident timelines |
| Application ERROR | Incident response and trends | 14–30 days | Retain errors longer; can aggregate |
| Infrastructure/platform logs | Cluster/node incidents | 14–30 days | Correlate rollouts and node events |
| Security audit | Compliance/legal/incident | Per organizational policy, often longer | Integrity, access control, and legal hold |

**These horizons are illustrative only.** Never cut security audits to 3 days or retain PII indefinitely. Actual policies must follow legal/contractual rules, data classification, incident investigation windows, and storage locations.

### 7.8. Sensitive data and log retention

Long retention increases:

- Exposure duration of leaked credentials.
- Volume of PII under data-protection obligations.
- Query/exfiltration surface area.
- Backup/replication/egress costs.

Best practices:

- Never log Secret values, tokens, or passwords at the source.
- Redact/mask at the collector as defense-in-depth, tested with regex/structured checks.
- Encrypt at rest and in transit per platform standards.
- Enforce per-tenant RBAC on log backends.
- Maintain verified TTL/lifecycle and legal-hold/deletion procedures.
- Audit who queries/exports logs; never let every developer read every namespace.

## 8. Traces: intentional sampling without losing critical transactions

### 8.1. One request can generate many spans

An HTTP request traversing:

~~~text
Ingress → frontend → orders-api → payment-api → database → message queue
           1 span      3 spans      2 spans       2 spans     2 spans
~~~

Suppose the system receives 500 requests/s, averaging 10 spans per trace and ~1 KB per serialized span (raw, uncompressed example):

\[
500\times10\times1{,}000=5{,}000{,}000\text{ bytes/s}.
\]

Over one day:

\[
5{,}000{,}000\times86{,}400=432\text{ GB/day}
\]

before compression, sampling, indexing, and replication. This is a **sizing estimate** only; real span sizes, attributes, error counts, and trace volumes vary.

### 8.2. Head-based sampling

**Head sampling** decides early—typically at the SDK—whether to keep or drop a trace using probabilistic/context rules:

~~~text
1000 requests
  → 10% sample
  → ~100 traces exported (on average)
~~~

Pros:

- Cuts SDK → Collector and downstream load early.
- Lower memory/queue footprint in sampling infrastructure.
- Predictable average budgets.

Limits:

- Can miss rare requests causing errors or high latency.
- Inconsistent propagation/sampling across services leaves incomplete traces.
- A 10% rate does not guarantee 10% **per endpoint, per minute, or per error class** in small samples.

Head sampling reduces baseline footprint well when needed, but is insufficient alone for catching rare critical failures.

### 8.3. Tail-based sampling

**Tail sampling** decides after observing more spans of a trace. It can prioritize:

- Traces with `ERROR` status.
- High-latency traces (requiring request duration visibility).
- Critical services/routes.
- A small baseline percentage of successful traces.

Pros: retains high-value incident traces. Limits:

- Collectors/processors must **receive and buffer spans before deciding**, so upstream network/ingest cost is not fully eliminated.
- Requires `decision_wait`, trace-cache memory capacity, and handling late-arriving spans.
- In distributed deployments, all spans of a trace must route to the **same decision-making Collector** or use a supporting architecture; misconfigured load balancing breaks traces.
- Keeping 100% of errors during a major outage can still overwhelm capacity; budgets and backpressure are mandatory.

**Tail sampling does not mean "every cost drops to the sampling percentage".** It primarily reduces downstream data after the decision point.

### 8.4. Example trace retention policy

~~~text
checkout production:
  100% of error traces (within budget)
  100% of severe-latency traces
  5–10% of success traces on critical routes
  lower rates for health checks / static endpoints
  max ingest bytes/s, queue limits, and alerts if sampling shifts
~~~

This is a **conceptual policy**, not deployable syntax. During an error storm, 100% error capture can saturate the backend; policies need tested **hard budgets or adaptive sampling** so observability does not collapse altogether.

### 8.5. Trace sampling differs from SLO metrics

Do not use low-rate sampled traces to compute exact **total requests and error rates** without valid weighting/methodology. Typically:

- Complete counters/histograms with bounded labels → primary SLOs and alerts.
- Sampled traces → request path and bottleneck diagnosis.
- Structured logs → error details and correlation.

If sampling drops traces for very rare failures, raise conditional sampling or add span/error rules while keeping **reliable, full-coverage metrics** for paging.

### 8.6. Tracing attributes carry cost and exposure risks too

A span with:

~~~text
http.route="/orders/{id}"
db.system="postgresql"
db.operation="SELECT"
service.name="orders-api"
~~~

is far safer and leaner than storing raw SQL with user literals or full HTTP request bodies. Attributes like:

~~~text
http.target="/orders/123?card=..."
db.statement="SELECT ... WHERE email='...'"
enduser.email="person@example.com"
~~~

can expose PII and inflate span sizes and index/search costs. Never justify recording credentials by saying "traces only stay 7 days": **strip at source and protect at the backend**.

### 8.7. Correlating metrics, logs, and traces

Recommended pattern:

~~~text
p99 latency SLO alert from histogram metric
  ↓
Grafana/dashboard scoped by service + route template
  ↓
Exemplar or trace search filtered by time/service
  ↓
Span reveals 600ms DB pool wait
  ↓
Structured log with trace_id shows error and redacted request context
~~~

No `trace_id` metric label is needed to achieve this workflow. Connect signals via trace context and UI integrations while **enforcing tenant boundaries on trace/log access**.

## 9. Retention: what data should stay, and for how long?

### 9.1. Three axes for retention decisions

Base retention on:

1. **Granularity:** Pod-level raw metrics, workload rollups, per-request logs/traces.
2. **Value over time:** recent minutes/hours for troubleshooting, weekly/monthly capacity trends, mandatory compliance periods.
3. **Data classification:** PII/Secrets, security records, legal-hold items, explicit delete/retain rules.

Never default to "30 days logs, 30 days metrics, 30 days traces" for everything. An aggregated SLO metric can stay useful for 13 months to spot seasonality, whereas Pod-UID raw metrics kept for 13 months cost money with little value.

### 9.2. Hot, warm, and long-term data tiers

~~~mermaid
flowchart TD
    RAW["High-resolution raw metrics/logs/traces"] --> HOT["Hot tier: recent investigation"]
    RAW --> ROLL["Rollups / downsampling / summaries"]
    ROLL --> WARM["Warm tier: trends, capacity"]
    WARM --> LONG["Long-term: selective aggregates/compliance"]
    HOT --> EXPIRE["TTL/retention deletion"]
    WARM --> EXPIRE
    LONG --> EXPIRE
~~~

**Downsampling** reduces data points if supported by the pipeline/backend; **aggregation** reduces label dimensions. They are not identical. Keeping naive downsampled averages of p99s produces invalid results; for histograms, roll up buckets/counts semantically before computing quantiles.

### 9.3. Illustrative policy table

| Data | Hot | Aggregate/long term | Purpose |
| --- | --- | --- | --- |
| Pod/container raw CPU/mem | 7–15 days | Workload/node-pool aggregates 90–180 days | Debug recent/lost Pods, trend planning |
| HTTP SLO counters/histograms | 15–30 days high-res | Service/route rollups 6–13 months | Error budgets, seasonality |
| DEBUG logs | 1–3 days | Typically not retained long-term | Short-lived debugging, high PII/cost |
| INFO/ERROR logs | 7–30 days | Aggregated error counts longer | Incident response |
| Sampled success traces | 3–7 days | Keep aggregated metrics longer | Latency pattern investigation |
| Error/high-latency traces | 7–30 days | Selective metadata/summaries | Major incident analysis |
| Kubernetes Events | Short cluster TTL | Selective event collector 7–30 days | Lifecycle investigation |
| Audit/security records | Per mandatory policy | Integrity-protected/legal-hold archive | Investigations and compliance |

Numbers are **design examples only**, not Kubernetes/SaaS defaults or legal advice. Owners must verify RPO/RTO, audit mandates, data residency, and investigation needs before finalizing.

### 9.4. Local Prometheus retention vs. remote backend retention

Prometheus local TSDB supports retention by time or size, e.g. common flags:

~~~text
--storage.tsdb.retention.time=15d
--storage.tsdb.retention.size=20GB
~~~

These are examples, not instructions to edit a live Prometheus instance. Verify version, deployment method (operator/Helm/Pod args), and disk headroom. Local retention:

- Does not automatically govern a **remote backend** receiving `remote_write`.
- Does not control log or trace retention.
- Does not create long-term rollups without a separate pipeline.
- Requires headroom for WAL/compaction/temp files; do not treat size retention as a hard instantaneous disk cap.

If local retention is 7 days while remote metrics stay 12 months, **long-term storage cost still lives** in the remote backend.

### 9.5. Retention does not mean instant deletion

Many TSDBs/log backends purge data via blocks, chunks, compaction, or lifecycle jobs, so cutting retention from 30 to 7 days means:

- Physical deletion can lag.
- Invoices may still include blocks/chunks/replicas awaiting lifecycle runs.
- Indexes/metadata may follow different lifecycles from raw payloads.
- Backups/snapshots/legal holds may retain copies.
- Some backends enforce minimum retention/billing windows.

**Never promise "cutting retention today cuts storage by exactly 77% tomorrow"** without checking backend architecture and cleanup schedules.

### 9.6. Aligning retention with query accuracy

If raw metric resolution drops after 7 days, a dashboard querying `rate(...[1m])` over 180 days can break or mislead. Ensure:

1. Semantically sound recording rules/rollups exist.
2. Dashboards adapt resolution to the selected time range if the datasource supports it.
3. Independent percentiles are never averaged to produce system-wide p99.
4. Dashboards and alerts are tested across both hot and long-term data tiers.
5. Lower-resolution charts are clearly labeled "estimated/aggregated".

**Trimming data without updating queries** produces "dashboards that still show numbers, except the math is wrong".

### 9.7. Separating admin rights for retention and audit evidence

App developers may adjust DEBUG logs during an incident, but must never delete mandatory audit records. Organizations typically need:

- Group/tenant-scoped access policies.
- Retention/immutable storage or WORM where compliance demands it.
- Formal legal-hold and regulated deletion workflows.
- Audit trails tracking who queried, exported, or deleted data.
- Encryption, backups, and data residency controls.
- Separation between monitoring admins and security audit owners where appropriate.

In practice exercises, **never delete production telemetry** to measure savings; use calculations or sandbox fixtures only.

## 10. Modeling observability costs: ingest, storage, query, and egress

### 10.1. Decomposing total cost before optimizing

A cost model:

\[
C_{\text{total}}
=C_{\text{collect}}
+C_{\text{ingest}}
+C_{\text{storage}}
+C_{\text{query}}
+C_{\text{egress}}
+C_{\text{operations}}.
\]

Where:

- `collect`: CPU/RAM/Pods/nodes/disk for agents, collectors, exporters, and scrapers.
- `ingest`: bytes/samples/series received and indexed by backends.
- `storage`: retained volume, replication, blocks/chunks/indexes.
- `query`: CPU/memory/concurrency/series scanned by dashboards, alerts, and ad-hoc queries.
- `egress`: cross-zone/region/provider transfer between collectors and backends or report downloads.
- `operations`: HA management, capacity, backups, auditing, incident response, staffing.

**Vendor bills vary widely:** active series, samples, pre/post-compression log bytes, ingested spans, storage GB-days, query compute, retention premiums, or per-seat fees. Always inspect **your actual contract billing units** rather than plugging assumed prices into real budgets.

### 10.2. Metrics: estimating samples from series

For `N` steady series, scrape interval `s` seconds, over duration `T` seconds:

\[
S_{\text{samples}}\approx N\times\frac{T}{s}.
\]

Example with 100,000 series at a 15-second interval:

| Horizon | Theoretical samples |
| --- | ---: |
| 1 minute | 400,000 |
| 1 hour | 24,000,000 |
| 1 day | 576,000,000 |
| 30 days | 17,280,000,000 |

Assumes constant series, 100% successful scrapes, and no extra samples from recording rules/restarts or differing native histogram semantics. Always verify series-created/churn, ingestion rates, and sample sizes via backend telemetry.

### 10.3. Series count and sample count may be billed separately

Two systems both emit 576 million samples/day:

~~~text
System A: 100,000 series, 15s scrape.
System B:  25,000 series, 3.75s scrape.
~~~

`3.75s` is a mathematical example, not a config recommendation. Both have equal samples/day, yet:

- A holds more active series/labels, consuming more head/index memory.
- B scrapes more frequently, increasing HTTP/request/collector overhead.
- Differing churn rates shift storage/index costs further.

**Optimizing series cardinality and optimizing scrape frequency are distinct levers.** Cost impact depends on backend pricing, not sample count alone.

### 10.4. Logs: raw bytes are not indexed storage bytes

From the `43.2 GB/day` example:

~~~text
Raw ingest:         43.2 GB/day
30 days raw:        1.296 TB
With 2 raw copies:  2.592 TB counting 2 replicas only
~~~

Real backends add compression, index/metadata overhead, caches, WAL, compaction, and object-storage lifecycles. Never estimate a bill simply by multiplying by two.

A 500-byte JSON log line indexing 20 dynamic fields creates far higher storage/query pressure than a 500-byte line with 5 controlled fields. **Bytes are one axis; indexed fields/stream cardinality are another.**

### 10.5. Traces: which cost stage does sampling cut?

Example with `432 GB/day` of raw spans at the app/receiver:

| Sampling point | Volume sent to Collector | Volume kept downstream at 10% | Notes |
| --- | --- | --- | --- |
| Head sampling before export | Averages ~10% | ~43.2 GB raw/day | Can drop rare errors |
| Tail sampling at Collector | Up to ~100% | ~43.2 GB raw/day | Collector still pays network/buffer/processing |
| Backend sampling post-ingest | Up to 100% | Depends on backend/storage behavior | Ingest/index charges may already apply |

Numbers assume uniform sampling and equal trace sizes. Tail sampling favors errors/latency, so **average retained trace size can differ** from 10% of bytes. Never equate 10% trace retention with 10% cost across every pipeline layer.

### 10.6. Query cost is often overlooked

A dashboard plotting 90 days for 5,000 series at a 15-second step touches:

\[
5{,}000\times\frac{90\times86{,}400}{15}
=2{,}592{,}000{,}000
\]

series×step points in theory. Not every query engine scans that exact sample count: PromQL range evaluation, downsampling, indexes, caches, and optimizations vary. Still, it shows how **long range + small step + high series count** produces massive queries.

Mitigations:

- Match step size to time range and required resolution.
- Use recording rules/rollups or backend downsampling for long ranges.
- Enforce per-query series, memory, timeout, and concurrency limits where supported.
- Avoid auto-refreshing dashboards every few seconds with dozens of cluster-wide panels.
- Measure query duration, bytes scanned, returned series, and errors/throttles.

**Never run heavy exploratory queries on production to see how much load the backend can take** without an approved capacity test.

### 10.7. Egress and replication

A Collector in region A shipping 200 GB/day of logs/traces to region B:

~~~text
Collector A → internet/private backbone → backend B
200 GB/day × 30 days = 6 TB/month data transfer (decimal)
~~~

Cost depends on cloud/network direction, regions, compression, replication, and contracts. Cross-zone/three-way replication or large report exports add further charges. Protections:

- Co-locate collectors/backends with data residency and traffic costs in mind.
- Compress, batch, and aggregate safely.
- Ship remotely only signals requiring long-term storage.
- Partition by region/tenant where sensible.
- Never disable encryption/TLS just to save bytes.

### 10.8. Example unit-based budget table

| Signal | Illustrative budget | Measurement unit | Enforcement point |
| --- | --- | --- | --- |
| Service metrics | 20,000 active series | series/service | Instrumentation + scraper/backend limits |
| Metrics ingest | 1 million samples/min | samples/min | Receiver/backend contract |
| Application logs | 10 GiB/day | bytes/day | App/collector/ingest gateway |
| Traces | 5% normal success, errors prioritized | sampled traces | SDK/Collector + backend limits |
| Queries | 10 concurrent queries | queries/service/tenant | Backend query frontend/scheduler |
| Raw metrics retention | 15 days | time/size | Prometheus/TSDB |
| Audit logs | Per legal mandate | policy-specific | Audit pipeline, immutable/controlled archive |

**All numbers are learning examples only.** One team may legitimately need 200,000 series/service while another needs 2,000. Real caps derive from baseline measurements, projected growth, SLOs, and approved budgets.

### 10.9. Savings must be measured post-deployment

Before claiming a "30% cost reduction", record:

~~~text
7-day baseline:
  active series, series churn, samples ingested
  log bytes accepted/dropped, trace spans exported
  local disk, remote storage, query CPU/latency
  cloud egress and billing units

Post-change:
  same metrics over a comparable window
  alert/SLO reliability and data-gap incidents
  impact on other tenants
~~~

Adjust comparisons for traffic shifts, deployments, and retention cleanup delays. **A bill dropping alongside a traffic dip does not prove policy effectiveness** without attribution.

## 11. Per-tenant telemetry budgets and governance

### 11.1. Tenant must be clearly defined

In shared clusters, a tenant may map to:

- A Kubernetes namespace.
- A service or group of services.
- A team/owner in a service catalog.
- A cluster/environment.
- An observability backend account/project.

One namespace does not always equal one team: a team might own 5 namespaces while a shared platform namespace serves everyone. Maintain a platform-governed **mapping from owner → namespaces/services → telemetry accounts**. Relying solely on a developer-editable `team` label invites quota/chargeback spoofing.

### 11.2. Multi-dimensional budgets

Example operational table:

| Tenant | Active series | Logs GB/day | Traces GB/day | Query concurrency | Raw retention | Owner |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| checkout | 50,000 | 15 | 5 | 5 | 14 days | Checkout team |
| analytics | 20,000 | 5 | 2 | 3 | 7 days | Data team |
| platform | 100,000 | 20 | 8 | 10 | 30 days | Platform |

This table is **synthetic**, not a real company budget or backend default. Treat a budget as a package specifying:

- Soft warning thresholds and hard caps if applicable.
- Who can approve limit increases.
- When breached, does the backend **drop, reject, throttle, or bill overages**?
- Which signals must always be protected (SLOs/security audits)?
- Attribution rules and handling of unowned telemetry.

### 11.3. Showback, chargeback, and ownership

**Showback:** reports usage costs to teams without cross-charging budgets. **Chargeback:** allocates costs directly to team budgets.

For fairness:

- Do not charge platform DaemonSet logs entirely to whichever namespace happens to run on that node if they serve shared infrastructure.
- Separate query costs of a platform-wide dashboard from per-tenant ingestion costs.
- Never mix test/staging/prod metrics under one service name without an `environment` label.
- Track data from deleted resources that remains within retention windows.
- Define rules when services change team ownership or rename.

**Inaccurate attribution encourages quota gaming** (changing labels to dodge bills) and creates friction across teams.

### 11.4. Budget increase exceptions must carry a TTL

Suppose on-call needs DEBUG logs on `checkout` for 2 hours. A request record should specify:

~~~text
Exception ID: OBS-EX-042
Service: checkout
Environment: production
Why: Investigating rare payment failure
Allowed change: enable DEBUG for 1 replica / sampled requests
Max duration: 2 hours (explicit UTC deadline)
Owner: checkout on-call
Approver: observability + security depending on sensitivity
Data sensitivity: PII/token redaction verified
Rollback: revert to WARN/INFO, verify log rate
Cost cap: bytes/min and alert when threshold approached
~~~

This is an **operational template**, not a Kubernetes CRD. Kubernetes does not enforce a custom `expiresAt` automatically. Automated expiry requires GitOps/controllers/automation or on-call runbook verification.

### 11.5. Never let quotas silently drop critical telemetry

If a log backend caps at `10GiB/day` and drops all subsequent records, a late-day incident can **lose 100% of ERROR logs**. Sound design requires:

1. Priority controls/reserved headroom for ERROR/SECURITY/AUDIT per policy.
2. Sampling/dropping primarily low-value DEBUG/INFO streams.
3. Reliable SLO metrics and alerting independent of logs.
4. Alerts whenever ingestion throttling or drops occur.
5. Time-bound, approved incident overrides.
6. Backpressure and bounded queues to prevent Collector OOMs.

**"Staying under budget" is not success if observability goes blind during critical failures.**

### 11.6. Budgeting along the real data path

A namespace may have a small CPU/memory ResourceQuota yet ship traces to a shared Collector and remote SaaS:

~~~text
Namespace quota:  CPU/memory within bounds
OTLP receiver:    no per-tenant limit
SaaS backend:     billed per ingested span
→ invoice climbs without ResourceQuota ever complaining.
~~~

Effective budgets map namespace/service identities to Collector/gateway/backend accounts, enforce bytes/samples/spans at a controlled choke point, and ensure traffic cannot bypass that point.

## 12. Dashboards, alerts, and queries need budgets too

### 12.1. Even pretty dashboards can cause incidents

A 30-panel dashboard querying cluster-wide data over 90 days on a 5-second auto-refresh can saturate query frontends. Even with capped ingestion, **query workload** can lock other teams out of dashboards right during an incident.

Design practices:

- Set sensible default time ranges (e.g., 1–6 hours for on-call).
- Cap max data points/step relative to time range and backend limits.
- Use recording rules for critical dashboards and repeated queries.
- Enforce per-tenant query concurrency, timeout, and memory limits.
- Avoid plotting cluster-wide per-Pod-UID series in default overview panels.
- Test dashboards in staging on representative data and within real user permissions.

### 12.2. Wrong percentile math leads to wrong decisions

Never compute system-wide p99 by:

~~~text
Pod A p99 = 100ms
Pod B p99 = 800ms
average(p99A, p99B) = 450ms
~~~

`450ms` **is not the p99 of combined requests**. With classic histograms, compute:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

This assumes properly instrumented classic histogram buckets; native histograms use different query syntax/semantics. Aggregation must operate on **bucket distributions**, not by averaging individual Pods' p99s. Re-verify SLO semantics whenever buckets or sampling change.

### 12.3. Never delete alerting signals while optimizing

Before dropping a metric:

~~~text
Metric X → recording rule Y → alert Z → on-call paging
                   └── capacity dashboard
~~~

If Metric X is filtered out without updating Y/Z, alerts may switch to `NoData` or silently stop firing. Sequence:

1. Map all dependent queries, recording rules, and alerts.
2. Build replacement metrics/rollups and regression tests.
3. Verify the platform's alert silence/`NoData` behavior.
4. Cut dashboards/alerts over before dropping raw metrics.
5. Compare old vs. new series during an overlap window.
6. Remove the raw metric after sign-off on coverage.

**`NoData` is not "OK" by default** for SLO or critical system alerts.

### 12.4. Error budgets and burn-rate alerts

An SLO alert may depend on 5-minute and 1-hour error ratios. Stretching scrape intervals to 10 minutes or keeping only hourly rollups can blind alerts to short outages.

- Align scrape intervals and rule evaluation to SLO windows.
- Keep raw/short-term aggregates long enough for on-call diagnostics.
- Keep long-term aggregates for monthly/quarterly error budgets.
- Alert on scrape failures, dropped samples, and remote-write lag.
- Never drop the `le` bucket label needed by classic histogram quantiles.

Reducing cardinality means **cutting unneeded dimensions**, not stripping the resolution required by committed SLOs.

### 12.5. Query isolation in multi-tenant environments

If one heavy ad-hoc query exhausts shared query-frontend RAM/CPU, other tenants suffer timeouts. Beyond query limits:

- Enable per-tenant query fairness/priority if supported by the backend.
- Separate long-range analytics from interactive on-call queries.
- Pre-compute frequently queried aggregates with caching/recording rules.
- Restrict broad regex matchers, input series counts, and wide time ranges.
- Track top query consumers/latency using trusted identities.
- Enforce data isolation so tenants cannot view each other's metrics, beyond compute limits alone.

**Query isolation is part of multi-tenancy**, not merely a UI toggle.

### 12.6. Data gaps: scraping, retention, or sampling?

An empty dashboard can result from:

~~~text
Pod/target down
→ Metrics endpoint unreachable

Prometheus scrape limit exceeded
→ Scrape failed; data lost

Metric relabel drop
→ Metric dropped intentionally or by mistake

Remote-write backlog
→ Local has data, remote delayed or lost

Retention expired
→ Historical query past raw sample lifetime

Wrong query label filter
→ Series exists, selector does not match
~~~

Thus **`NoData` is not a single failure mode**. Inspect both the ingestion path and the datasource queried by the dashboard.

## 13. Runbook for diagnosing cardinality, ingest, and cost spikes

### 13.1. Diagnostic flowchart

~~~mermaid
flowchart TD
    A["Observability OOM / lag / bill spike / slow queries"] --> B{"Which signal is affected?"}
    B --> M["Metrics: active series, churn, samples/s"]
    B --> L["Logs: bytes/s, streams, indexed fields"]
    B --> T["Traces: spans/s, sampling, collector queue"]
    B --> Q["Queries: range, step, returned series, concurrency"]
    M --> C["Isolate job/target/service/labels"]
    L --> C
    T --> C
    Q --> C
    C --> D["Confirm release/time window/tenant attribution"]
    D --> E{"Critical SLO/audit signal?"}
    E -->|Yes| F["Preserve signal, reduce labels/dimensions or scale capacity safely"]
    E -->|No| G["Filter/sample/adjust retention or optimize queries"]
    F --> V["Test positive + negative + dashboards/alerts"]
    G --> V
    V --> R["Canary, observe, GitOps reconcile, rollback if data lost"]
~~~

### 13.2. Step 1 — Establish timeframe and scope

Record:

~~~text
Incident timestamp:
Cluster/environment:
Signal: metrics / logs / traces / queries
Backend/data source:
Tenant/service/job:
Symptom: OOM / 429 / backlog / query timeout / cost alert
Last deployments/instrumentation changes:
Affected dashboards/alerts/SLOs:
Security/audit retention concerns:
~~~

Know the **pre-change baseline**. Normal traffic growth increases samples/logs proportionally while cardinality and bytes per request stay flat; by contrast, a `request_id` label bug drives series creation up disproportionately compared to request volume.

### 13.3. Step 2 — Read-only Kubernetes commands

Depending on your observability namespace and permissions:

~~~bash
kubectl config current-context
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get deploy,daemonset,statefulset
kubectl -n monitoring get events --sort-by=.metadata.creationTimestamp
kubectl -n monitoring top pods
~~~

`monitoring` is only an example namespace. `kubectl top` depends on metrics-server and permissions; it does **not** show Prometheus series counts or log ingest rates. You do not need Secrets or kubeconfig dumps to analyze cardinality.

If a metrics backend Pod restarts/OOMs, inspect `describe` and authorized logs, avoiding posting raw logs with credentials/PII into chats/tickets. Platform owners should query cluster-wide/backend billing when tenant permissions are insufficient.

### 13.4. Step 3 — Prometheus head series and churn

Signals to inspect in dashboards/TSDB status per version:

- Active/head series count.
- Series created/removed rates.
- Head memory, WAL growth, and compaction.
- Scraped samples per target and scrape errors.
- Remote-write pending samples, retries, and lag.
- Scrape duration and target counts.

Prometheus exposes internal metrics like `prometheus_tsdb_head_series` in some versions, but **verify names and semantics against your Prometheus version or remote backend**. Do not assume every metric exists in agent mode or managed metrics SaaS.

Key diagnostic questions:

~~~text
Did series count scale sensibly with Pod count?
Or is Pod count steady while series churn multiplied?
Did new labels come from app instrumentation or discovery relabeling?
Did histogram buckets jump from 10 to 40?
Did KSM enable an overly broad label/annotation allowlist?
Did new recording rules add extra series?
~~~

### 13.5. Step 4 — Isolate the job with growing cardinality

In an **approved sandbox or small job**, PromQL:

~~~promql
count({job="app-demo",__name__=~".+"})
~~~

~~~promql
topk(10, count by (__name__) ({job="app-demo",__name__=~".+"}))
~~~

Evaluate query cost before running against tenants with millions of series. Large backends typically provide TSDB/cardinality inspection UIs or reports that are much cheaper than broad PromQL selectors. If you only know the job name, narrow down with exact namespace/service/environment filters first.

### 13.6. Step 5 — Stop exploding series at the source

Upon finding `http_requests_total{request_id=...}`:

1. File a bug/change request with the service owner preserving histogram/counter semantics.
2. Fix instrumentation to remove `request_id`; turn paths into route templates and statuses into bounded codes/classes.
3. Add cardinality tests using small traffic fixtures.
4. Temporarily drop **non-critical debug metrics** at scrape time if needed, after review, without breaking SLO metrics.
5. Keep replacement aggregated metrics for SLOs/alerts.
6. Roll out to canary; monitor series-created, head series, samples, and alerts.
7. Let lifecycle/retention age out old series; never manually delete live TSDB blocks.

**Do not rely solely on `labeldrop` when it causes series collisions.** If the source emits separate counters per user, dropping the user label will not sum them cleanly.

### 13.7. Step 6 — Remote-write backlog

Symptoms:

~~~text
Local scrapes healthy
Remote-write pending queue growing
Remote backend returning 429/503 or network timeouts
Grafana reading remote shows delayed data
~~~

Investigate:

- Backend capacity/throttling and quotas?
- Network egress or cross-region issues?
- Series/sample cardinality spike?
- Agent queue/memory/retention sufficiency?
- Recent write relabel rule dropping data?
- Actual data gap or purely ingestion delay?

Mitigations:

- Cut non-critical high-cardinality metrics at the source.
- Tune remote-write batching/retries per vendor guidance.
- Adjust capacity/tenant quotas with approval.
- Partition/retain by appropriate tier.
- **Never expand queues infinitely**, as this risks OOMs and data loss; alert on backlog age and dropped samples.

### 13.8. Step 7 — Log ingestion and cardinality

Symptoms:

~~~text
Logs sent > logs accepted
Ingestion gateway returning 429
Log collector queues full
Search backend slow despite normal app Pod CPU
~~~

Investigate:

- Which service recently enabled DEBUG?
- Are log lines carrying abnormally long request bodies or stack traces?
- Do log stream labels contain `trace_id`/`request_id`/Pod UIDs?
- Do indexed JSON fields contain unbounded values?
- Are backend per-tenant ingestion/query caps engaging?
- Are ERROR/AUDIT logs being dropped, or does data contain PII?

**Never turn off all log collection** just to quiet alerts; lower log levels at the source, filter/redact accurately, and enforce per-tenant budgets.

### 13.9. Step 8 — Trace backend and tail sampler

When trace storage grows despite 10% sampling:

- Verify whether 10% applies at SDK/head, Collector tail, or backend.
- Are certain routes/errors retained at 100%?
- Do traces contain more spans or larger attributes than before?
- Is the Collector receiving full unsampled payloads?
- What is the incomplete trace / dropped span rate from load balancing, queues, or late arrivals?
- Are retry/export errors holding spans in queues longer?

Do not blindly slash sampling to 0.1% during a critical incident. Retain error/high-latency traces while trimming low-value success routes, protect capacity, and attach TTLs to temporary changes.

### 13.10. Step 9 — Dashboard suddenly turns slow

A query scanning 6 months of raw metrics at 15s step can:

- Exceed query timeouts.
- Evaluate millions or tens of millions of samples.
- Saturate frontend CPU/RAM, degrading other users.
- Return unreadable numbers of labels/series.

Actions:

1. Identify the panel, time range, step, and label matchers.
2. Inspect query plans/stats if supported by the backend.
3. Switch to semantically sound recording rules/rollups.
4. Narrow service/route/namespace filters and returned series count.
5. Enforce user/tenant query concurrency limits without blocking critical on-call dashboards.
6. Compare the dashboard across hot vs. long-term data.

Never replace system-wide p99 with the average of per-Pod p99s just to make queries faster.

### 13.11. Step 10 — Invoice stays high after reducing retention

Determine:

- Was retention changed locally or on the remote backend?
- When does backend lifecycle actually purge blocks/chunks?
- Are legal holds, backups, or replicas retaining data?
- Did ingestion grow enough to keep storage large despite shorter retention?
- Did query or egress charges rise?
- Is billing driven by active series rather than storage GB?
- Did compression/index changes raise overhead?

Optimize invoices using the provider's actual usage/cost reports, not YAML retention numbers alone.

### 13.12. Step 11 — Post-mitigation closure criteria

Close the incident only when:

- Active series, ingest, log bytes, and query latency return within approved thresholds.
- Critical dashboards, alerts, and SLO metrics report accurate data.
- Scrape, remote-write, and collector drop rates are not rising silently.
- Failing traces remain findable in controlled tests.
- Security/audit records were not improperly truncated.
- Other tenants are unaffected.
- Changes are committed to GitOps/source of truth with owner, expiry, and rollback.
- A postmortem captures root cause in instrumentation, collectors, or backends.

## 14. Safe lab: calculating cardinality, retention, and cost from small fixtures

### 14.1. Objectives and safety rules

This lab **deploys no workloads and generates no load**. You can complete it on paper, Markdown, or a personal terminal if permitted:

1. Count series from a tiny Prometheus exposition sample.
2. Recognize how `request_id` inflates series count without adding SLO value.
3. Calculate the series budget of an HTTP histogram across Pods/routes/methods/statuses.
4. Calculate sample counts by scrape interval.
5. Calculate raw log/trace bytes and estimated retention.
6. Choose cost reductions that preserve alerting and trace correlation.
7. Outline verification steps using PromQL/telemetry backends **in a small-data sandbox**, avoiding cluster-wide queries.

Never run load tests, generate 1 million series, emit log spam, or send test traffic into a production Collector. This lab is for **calculation and design verification**, not backend benchmarking.

### 14.2. Fixture A: metrics exposition

Suppose an application exposes:

~~~text
# TYPE http_requests_total counter
http_requests_total{service="checkout",route="/orders/{id}",method="GET",status_class="2xx"} 120
http_requests_total{service="checkout",route="/orders/{id}",method="GET",status_class="5xx"} 3
http_requests_total{service="checkout",route="/cart",method="POST",status_class="2xx"} 72
http_requests_total{service="checkout",route="/cart",method="POST",status_class="5xx"} 5
~~~

Questions: how many **time series**, what is the **total counter value** at snapshot time, and can the exact 5-minute error ratio be determined from this snapshot alone?

**Hints:**

- There are **4 series**, matching four unique label combinations.
- Total snapshot counter value = `120 + 3 + 72 + 5 = 200`. These are cumulative values since counters started or reset.
- You cannot derive the **5-minute error ratio** from a single counter snapshot. You need two timestamps or `rate()/increase()` over a range with reset handling.

Only over a window whose exact increases equal these numbers (a separate assumption) would error ratio = `(3 + 5)/200 = 4%`. Do not claim 4% is the live rate from one snapshot.

### 14.3. Fixture B: unique label causing cardinality explosion

Suppose the app changes design to attach a unique `request_id` per request:

~~~text
http_requests_total{service="checkout",route="/orders/{id}",method="GET",status_class="2xx",request_id="r1"} 1
http_requests_total{service="checkout",route="/orders/{id}",method="GET",status_class="2xx",request_id="r2"} 1
http_requests_total{service="checkout",route="/orders/{id}",method="GET",status_class="2xx",request_id="r3"} 1
...
~~~

If there are 200 requests and each unique request ID creates a new series, this simple example creates **200 series combinations instead of 4**, and tomorrow's new IDs create more series again. Putting request IDs into metric labels is **unnecessary for computing route error rates**.

Do not "fix" this with `labeldrop request_id` across 200 counters expecting Prometheus to sum them cleanly. Fix instrumentation to aggregate counters by `service/route/method/status_class`; keep request IDs in logs and traces.

### 14.4. Label policy selection table

| Field | Use as metric label? | Rationale |
| --- | --- | --- |
| `service=checkout` | Yes | Stable business service identifier |
| `route=/orders/{id}` | Yes if needed | Few route templates, serves SLOs |
| `method=GET` | Yes | Finite value set |
| `status_class=5xx` | Yes | Finite value set |
| `request_id=r42` | No | Unique per request |
| `user_email=...` | No | High cardinality + PII |
| `pod_uid=...` | Selective | Diagnostic value, causes churn |
| `cluster=prod-eu` | Yes if cross-cluster needed | Owned catalog of values |

**The criterion is not the count of labels in isolation**, but the product of combinations and label churn across targets.

### 14.5. Practical histogram calculation

A service runs 50 Pods with:

~~~text
20 route templates
4 HTTP methods
5 status classes
classic histogram with 10 buckets (including +Inf)
and 2 _sum/_count series per label set
~~~

Theoretical ceiling if every combination appears on every Pod:

\[
50\times20\times4\times5\times(10+2)
=240{,}000\text{ series}.
\]

If this service's budget allows only 100,000 active series, the worst-case design exceeds budget. **Do not immediately abandon critical latency measurement.** Instead:

1. Count actual occurring route/method/status combinations.
2. Check whether all 10 buckets are truly needed and whether native histograms are supported.
3. Keep per-Pod latency metrics short-term for diagnostics; emit service/route-level rollups.
4. Remove non-SLO labels like `pod_uid` from aggregated metrics.
5. Use backend-supported policies to optimize raw vs. long-term retention.
6. Measure real active series, churn, queries, and regression alerts after canary rollout.

Do not promise series will drop from 240,000 to under 100,000 just from dropping one label; real counts depend on traffic and configuration.

### 14.6. Sample calculation when changing interval

For 240,000 steady series:

| Scrape interval | Samples/day |
| --- | ---: |
| 15 seconds | 1,382,400,000 |
| 30 seconds | 691,200,000 |
| 60 seconds | 345,600,000 |

Calculated as `240,000 × 86,400 / interval`. Changing 15s → 30s halves theoretical samples, yet does not reduce the 240,000 active series. Before changing, assess alert windows, short CPU spikes, scrape durations, and on-call requirements.

### 14.7. Log calculation

Suppose 20 Pods emit 100 lines/minute each, averaging 250 bytes/line:

\[
20\times100\times250=500{,}000\text{ bytes/minute}.
\]

One day:

\[
500{,}000\times1{,}440=720{,}000{,}000
\text{ bytes}=0.72\text{ GB}.
\]

Retaining 30 days at steady rate: **21.6 GB raw**, before compression/indexing/replication. If DEBUG mode multiplies line counts by 5x, **raw ingest rises to nearly 3.6 GB/day**, holding other assumptions constant.

### 14.8. Trace calculation

100 requests/s × 5 spans/request × 800 bytes/span:

\[
100\times5\times800=400{,}000\text{ bytes/s}.
\]

Per day ≈ `34.56 GB raw`. With uniform 20% head sampling before export, exported bytes drop to roughly **6.912 GB/day** under uniform assumptions. With a tail sampler receiving 100% and keeping 20% downstream, the Collector still processes nearly **34.56 GB/day** before the decision point.

These calculations **do not prove every trace size or error policy drops by exactly 20%**.

### 14.9. Retention design worksheet

Fill out for the lab:

| Signal | Hot duration | Long-term aggregates | Goal |
| --- | --- | --- | --- |
| HTTP error ratio counters | 14 days high-resolution | 6 months rollups | SLOs and error budgets |
| Pod CPU/memory raw | 7 days | 3 months workload-level | Node/Pod troubleshooting |
| DEBUG logs | 1 day | None | Short-term incident debugging |
| ERROR logs | 14 days | Error counters 6 months | Root-cause + trends |
| Success traces | 3 days | None | Sample normal execution paths |
| Audit events | Per organization | Per policy | Compliance and forensics |

These are **sample answers**, not legal defaults or any company's exact policy. Adjust for incident frequency, RTO/RPO, data-protection laws, and contracts.

### 14.10. Optional: read-only inspection in a sandbox

If granted read access to a sandbox/monitoring stack:

~~~bash
kubectl config current-context
kubectl -n monitoring get pods
kubectl -n monitoring get services
kubectl -n monitoring get events --sort-by=.metadata.creationTimestamp
~~~

In an approved **small-job** Prometheus:

~~~promql
count({job="app-demo",__name__=~".+"})
~~~

~~~promql
topk(5, count by (__name__) ({job="app-demo",__name__=~".+"}))
~~~

Never query all series, dump auth tokens, edit live Prometheus configuration, or send real multi-tenant telemetry into exercises. Without a sandbox, the **offline lab is sufficient**.

### 14.11. Testing a change before production

Suppose you plan to remove `request_id` from instrumentation. A test checklist:

~~~text
Positive:
  GET /orders/{id} still emits http_requests_total
  counter increments as requests arrive
  5xx rate metric remains computable

Negative:
  metrics output contains no request_id/user_id/raw URL
  series count does not grow linearly with unique requests
  log/trace correlation retains permitted fields

Operational:
  SLO alerts do not go NoData
  remote-write backlog does not grow
  latency dashboards keep necessary route labels
  cost/series-created drops relative to traffic-normalized baseline
~~~

You do not need millions of requests to verify label policy; a small fixture of a few dozen requests with distinct IDs confirms that **metric labels do not depend on request IDs**.

## 15. Case study: adding a request ID label overloads an observability cluster

### 15.1. Initial context

Two teams `checkout` and `payments` share:

~~~text
Kubernetes:
  checkout: 40 replicas, HPA can scale up at peak
  payments: 20 replicas, strict p99 SLO

Shared observability:
  Prometheus 15s scrape
  remote-write to long-term TSDB
  log collector DaemonSet
  trace backend with tail sampling
  shared on-call dashboards
~~~

The checkout team wants to link metrics to specific requests. A release instruments latency histograms with `request_id` and `raw_path`, while also enabling DEBUG logs on all Pods for "easier debugging".

### 15.2. Metric before change

~~~text
http_request_duration_seconds_bucket{
  service="checkout",
  route="/orders/{id}",
  method="GET",
  status_class="2xx",
  le="0.25"
}
~~~

Assumed dimensions:

~~~text
40 Pods × 12 route templates × 4 methods × 5 status classes
× (10 bucket series + 2 sum/count series)
= 115,200 series (illustrative ceiling)
~~~

Not every combination occurs in practice, but this serves as a budget estimate for the classic histogram. `request_id` is absent because per-transaction correlation uses logs/traces.

### 15.3. Metric after change

~~~text
http_request_duration_seconds_bucket{
  service="checkout",
  route="/orders/7ad.../payment?coupon=ABCD",
  request_id="req-unique-43892",
  user_id="user-10998",
  method="GET",
  status_class="2xx",
  le="0.25"
}
~~~

Every request brings fresh IDs/URLs, and every histogram bucket repeats across those labels. In this hypothetical scenario, **active series jump from ~100,000 to 1.8 million** and series churn spikes post-deploy; these figures are simulated outcomes, not measurements from a live cluster.

### 15.4. Incident timeline

| Time | Hypothetical symptom | Layer |
| --- | --- | --- |
| 10:00 | Deploy new checkout instrumentation | Application |
| 10:03 | Series created/s and head series spike rapidly | Prometheus |
| 10:05 | Prometheus memory and WAL writes surge | Local TSDB |
| 10:07 | Remote-write pending queue climbs, backend throttles | Ingest/Network |
| 10:10 | Both checkout and payments SLO dashboards slow/NoData | Query/Alert |
| 10:12 | DEBUG log ingest jumps from 8 to 65 GB/day instantaneous rate | Log pipeline |
| 10:15 | Trace tail-sampler buffer grows under peak/errors | Collector |
| 10:20 | On-call identifies release and root-cause instrumentation | Incident response |

`65 GB/day` here is an **extrapolated rate from the observed minute/hour**, not proof that a full 65 GB was already billed that day. Distinguish rate from cumulative billing.

### 15.5. Why was the payments team impacted too?

Checkout and payments live in separate namespaces with valid CPU/memory quotas, yet they share:

- Prometheus memory, compaction, and remote-write.
- Dashboard/alert query frontends.
- Log collector network/CPU.
- Long-term telemetry backend tenant/account.

Thus one tenant causing a **cardinality/ingest shock** can blind another tenant during an emergency. This is a **noisy neighbor in observability**, not scheduler placement or Pod ResourceQuota.

### 15.6. Wrong responses

**Mistake 1 — Simply add RAM to Prometheus:**

Delays OOM briefly while new series keep pouring in and remote backend bills climb; ignores root cause.

**Mistake 2 — `labeldrop: request_id` in metric relabeling without testing:**

Collapses distinct series into identical labelsets; counters/histogram samples fail to aggregate cleanly, risking corrupted SLOs.

**Mistake 3 — Delete all latency histograms and error logs:**

Cuts ingest but blinds alerting and diagnostics for both payments and checkout.

**Mistake 4 — Cut retention from 30 days to 1 day expecting instant relief:**

Does nothing for current active head series, WAL growth, or short-range queries. Old data awaits lifecycle cleanup and may remain in remote storage.

**Mistake 5 — Disable audit logs to shed pipeline load:**

Destroys security evidence; unacceptable if it violates policy or compliance.

### 15.7. Layered remediation plan

1. **Incident triage:** protect critical SLO alerts, confirm affected clusters/datasources, ensure minimal dashboard access.
2. **Isolate:** compare series created/head series, targets, and checkout release timeline; verify `request_id/raw_path` are newly introduced labels.
3. **Application:** roll back instrumentation or ship a fix using **route templates and no `request_id`/`user_id` labels**.
4. **Prometheus:** if temporarily needed, drop **non-critical debug metrics** at scrape time without harming SLO metrics.
5. **Logs:** revert to INFO/WARN, restricting DEBUG with sampling/TTL on a single canary replica if truly required.
6. **Traces:** preserve reasonable error/slow requests, trim baseline success spans to budget, and prevent tail-collector OOMs.
7. **Remote:** watch backlogs, 429s, retries, and restore datasources/alerts.
8. **Queries:** rely on service-level recording rules; avoid dashboards scanning all raw series.
9. **Retention:** set short retention for Pod/debug data and longer retention for service rollups once stable.
10. **Security:** check whether raw URLs/`user_id` carried PII/tokens; if so, run a data-exposure review and purge/rotate per procedure.

**Never manually delete TSDB blocks/WAL on live production volumes.** Wait for compaction/retention or follow the backend/owner runbook.

### 15.8. Recovery verification criteria

~~~text
Functional:
  checkout/payments dashboards display consistent data
  SLO alerts are not NoData and still detect failures

Metrics:
  head series / series creation rate drops with canary deploy
  scrape success, WAL/remote-write queues stabilize

Logs:
  bytes/s drops, ERROR/security events not dropped
  no tokens/raw PII in new logs

Traces:
  error/slow traces remain accurately searchable
  Collector queues/dropped spans within budget

Economics:
  remote ingest, query cost, retention trends vs. baseline
  actual invoice reconciled after billing lag
~~~

Do not claim "exact 90% cost drop" from head series alone if the backend bills primarily on log bytes, query compute, or differently defined active series. **Verify against actual billing units and ingestion paths.**

### 15.9. Preventing recurrence

- Instrumentation review for every new metric label.
- CI cardinality budget tests using multi-request-ID fixtures.
- Ban raw URLs, `user_id`, and `request_id` in metric labels.
- Monitor active series, churn, sample counts, and remote-write backlogs.
- Enforce owner + TTL on DEBUG logging.
- Set per-tenant ingest/query budgets with alerts on throttling/drops.
- Test recording rules/SLOs to keep alerts intact across metric changes.
- Maintain a source of truth for retention tiers and security audit policies.
- Canary telemetry changes before cluster-wide instrumentation rollouts.

**Lesson:** telemetry is a shared production resource. Adding a label is not a harmless tweak; it can spike RAM, storage, query latency, and bills while disrupting another team's visibility.

## 16. Common misconceptions

**"Each metric is one time series."** False. One metric name with many label combinations can spawn huge numbers of series.

**"Adding one label adds only one series."** False. It can multiply combinations depending on value cardinality and correlation with other labels.

**"Series count always equals the product of all labels' cardinalities."** Not necessarily. The product is an upper bound assuming all combinations occur; actual counts depend on traffic and targets.

**"Series count and samples/s are the same quantity."** False. Changing scrape interval alters samples/s without necessarily changing series count.

**"Without new Pods, cardinality cannot grow."** False. App labels, user IDs, or URLs can mint new series inside existing Pods.

**"Low active series means low series churn."** False. Ephemeral Pods/Jobs can create and retire series rapidly.

**"A classic histogram creates just one series per route."** False. Every bucket, `_sum`, and `_count` is a distinct series.

**"Native histograms always use the same series count as classic histograms."** False. Representation, compatibility, and pricing can differ; verify with your backend.

**"`request_id` is a great metric label for debugging."** Usually false. Unique per-request IDs explode cardinality; use logs, traces, or exemplars.

**"Raw URLs and route templates have similar cardinality."** False. Raw URLs carry unbounded IDs and query strings.

**"kube-state-metrics should export all annotations so nothing is lost."** Bad practice. Allowlist selectively to avoid churn and PII exposure.

**"Dropping a label at the Collector means the app stops creating extra series."** False. Source and network export costs already occurred; fix instrumentation.

**"`labeldrop request_id` automatically sums counters accurately."** False. Series collisions corrupt sample values.

**"Recording rules automatically delete raw time series."** False. They create new series; raw data needs separate retention/filtering.

**"`write_relabel_configs` immediately lowers local TSDB RAM."** False. It filters remote-write, not local ingestion.

**"Exceeding `sample_limit` drops only the bad samples."** Not by default. The scrape can fail completely, losing valid signals; use canaries and alerts.

**"A longer scrape interval is always better."** False. It misses short peaks and breaks alert evaluation windows.

**"Running `count` across the whole Prometheus cluster adds no load."** False. Broad selectors on large TSDBs are very expensive.

**"Metric cardinality is identical to log/trace cardinality."** False. Logs also hinge on bytes/indexes/streams, and traces on spans/attributes/sampling/ingestion.

**"Loki stream labels can include `trace_id` for fast search."** Causes extreme stream cardinality; keep IDs in bodies or structured metadata.

**"Log rotation limits how fast an app writes logs."** False. Rotation manages file size/lifecycle, not write throughput.

**"Keeping logs 30 days means Kubernetes Events are kept 30 days too."** False. Kubernetes Events have short cluster TTLs; use a collector to archive them.

**"Kubernetes Events are equivalent to API audit logs."** False. Events report component status; audit logs record actors and API requests per policy.

**"10% tail sampling means the Collector receives only 10% of spans."** False. It typically receives and buffers spans before deciding.

**"10% sampled traces = exactly 10% of bytes and cost."** False. Span sizes, error policies, and per-layer billing vary.

**"Sampled traces are enough to compute exact SLO error ratios."** Not without sound statistical methodology; metric counters remain the primary source.

**"Keeping 100% of error traces is always cost-safe."** False. An error storm can saturate Collectors and backends; enforce budgets and alerts.

**"Long-term p99 equals the average of per-Pod p99s."** False. Use proper histogram/distribution aggregation.

**"Changing retention deletes data immediately."** Not guaranteed. Blocks, chunks, backups, and legal holds follow separate lifecycles.

**"Local Prometheus retention controls the remote-write backend."** False. Remote retention is configured independently at the remote backend.

**"Cutting retention from 30 days to 7 days immediately cuts the bill by 77%."** False. Bills also depend on ingest, indexing, pricing models, and physical deletion schedules.

**"Storage bytes are the only cost component."** False. Ingest, active series, queries, egress, replication, and ops also drive costs.

**"A Pod's CPU quota caps its log ingestion cost."** False. I/O-bound apps can still overwhelm downstream telemetry budgets.

**"One namespace maps to one independent billable tenant."** Not by default. Multiple namespaces may share one backend identity/account.

**"A developer-editable `team` label is reliable for chargeback."** Not without admission or identity controls.

**"Dropping all logs past budget doesn't hurt incident response."** False. It can discard critical ERROR and security records.

**"A `NoData` dashboard means everything is fine."** False. It can indicate scrape failures, drops, expired retention, or query mismatches.

**"Cardinality reduction is done once dashboards speed up—no need to test alerts."** False. Alerts may have lost their metrics and stopped paging.

**"Long-term RecordingRules cut costs automatically."** Not if raw data stays retained and rules add new series.

**"Per-query limits fix series churn at ingest."** False. They protect the query plane, not source/ingest paths.

**"Any developer can lower retention/security audits on their own."** False. Requires security/compliance approvals and governance.

**"Lower seasonal bills during low-traffic months prove label optimization worked."** False. You need traffic-normalized baselines and usage decomposition.

## 17. Self-check exercises and suggested answers

### Exercise 1 — Defining series

Metric `http_requests_total` has labels `route` (5 values), `method` (2 values), and `status_class` (3 values). What is the maximum number of series on one target if all combinations occur?

**Answer:** `5 × 2 × 3 = 30` series for that metric on that target. This is the ceiling before counting extra target/instance labels.

### Exercise 2 — Adding a high-cardinality dimension

The metric in Exercise 1 adds `user_id` with 10,000 distinct values. What does the theoretical ceiling become?

**Answer:** `30 × 10,000 = 300,000` series. In practice not every combination may appear, yet `user_id` must not be a metric label.

### Exercise 3 — Per-request labels

Why is `request_id` far more dangerous than `method`?

**Answer:** `method` has a small finite set; `request_id` is typically unique per request, accelerating series churn and minting series continuously.

### Exercise 4 — Route templates

An app measures routes `/users/123/orders/987` and `/users/456/orders/654`. How should the `path` label be changed?

**Answer:** Group under a route template such as `/users/{userId}/orders/{orderId}`; store specific IDs in traces/logs with appropriate access controls.

### Exercise 5 — Targets multiplying cardinality

One target emits 80 series; 25 replicas share the same schema, each with a distinct `instance`. Estimated total series?

**Answer:** `80 × 25 = 2,000` assuming no reductions/duplicates and distinct target labels. Target labels contribute to series identity too.

### Exercise 6 — Classic histogram

A histogram has 8 `_bucket` series plus 1 `_sum` and 1 `_count`. There are 600 distinct label sets. How many series?

**Answer:** `600 × (8 + 2) = 6,000` series, assuming 8 exported bucket boundaries.

### Exercise 7 — Native histogram

Can the 10x classic-histogram multiplier be applied to every native histogram?

**Answer:** No. Native histograms represent samples differently; verify client/exporter/backend versions and pricing/support.

### Exercise 8 — Active series vs. churn

Two systems both have 100,000 active series. System A creates 100 new series/hour; System B creates 100,000 new series/hour from rapid Pod turnover. Which faces higher index/WAL cost?

**Answer:** System B risks far higher metadata/churn cost despite equal active series; track created/removed rates.

### Exercise 9 — Scrape samples/day

50,000 steady series scraped every 30 seconds. How many samples/day?

**Answer:** `50,000 × 86,400 / 30 = 144,000,000` samples/day, assuming successful scrapes and no extra samples.

### Exercise 10 — Cutting interval vs. cutting cardinality

A job has 20,000 series scraped every 15s. Switching interval to 30s—is series count guaranteed to halve?

**Answer:** No. Theoretical samples/day halves, while active series can stay ~20,000.

### Exercise 11 — Pod churn

A CronJob launches 500 Pod UIDs/day; each Pod emits 100 series carrying `pod_uid`. How many new series identities per day under this assumption?

**Answer:** `500 × 100 = 50,000`, even if concurrent Pod count is low.

### Exercise 12 — KSM annotation allowlist

Why avoid exporting `build_timestamp` and `ticket_description` annotations on all kube-state-metrics series?

**Answer:** Rapidly changing or free-text values raise churn/cardinality and risk exposing PII or sensitive content. Allowlist only required labels/annotations.

### Exercise 13 — Metric relabel vs. write relabel

You drop a metric in `write_relabel_configs`. Does local Prometheus head series drop immediately?

**Answer:** No. Remote-write filters after local TSDB ingestion; reducing local series requires filtering at source or before local ingest properly.

### Exercise 14 — `labeldrop` and counters

Two series `requests_total{user="A"}=10` and `requests_total{user="B"}=20`. Does dropping `user` automatically produce a counter of 30?

**Answer:** No. It creates duplicate labelsets/inconsistent samples. Aggregate cleanly at the source or supporting engine, ideally fixing instrumentation.

### Exercise 15 — Recording rules

You add a `sum by(service)(rate(...))` recording rule while still scraping raw per-request-ID metrics. Do the raw series vanish?

**Answer:** No. Recording rules emit new series; raw sources must still be fixed/dropped alongside a retention strategy.

### Exercise 16 — Scrape sample limit

A target breaches `sample_limit` and Prometheus marks the scrape failed. Does that automatically aggregate excess samples?

**Answer:** No. It can drop healthy signals as well; it is a circuit breaker requiring failure monitoring and source fixes.

### Exercise 17 — Selecting useful labels

Given `service`, `status_class`, `route_template`, `request_id`, `email`, and `cluster`. Pick appropriate labels for an error-ratio SLO.

**Answer:** Typically `service`, `status_class`, `route_template`, and `cluster` if multi-cluster partitioning is needed. Never `request_id` or `email`.

### Exercise 18 — Log bytes

10 Pods × 150 lines/minute × 400 bytes/line. Raw bytes/day?

**Answer:** `10 × 150 × 400 × 1,440 = 864,000,000` bytes/day ≈ **0.864 GB** decimal, before compression/indexing.

### Exercise 19 — Log cardinality

A Loki-style backend uses `trace_id` as an indexed stream label. What happens when every request brings a new trace ID?

**Answer:** Stream/labelset counts explode; place IDs in log bodies/structured metadata if supported, keeping indexed labels to bounded dimensions.

### Exercise 20 — Log rotation

Does a 10MiB container log file cap stop an app from writing 100MiB/second?

**Answer:** No. Rotation manages file size/lifecycle, not runtime write throughput. Curb emission at the source and apply per-tenant ingest controls.

### Exercise 21 — Head sampling

200 requests/s produce 5 spans/request at 1KB/span. Uniform 10% head sampling before export. Roughly how many GB/day are exported?

**Answer:** Unsampled is `200 × 5 × 1,000 × 86,400 = 86.4 GB/day`. At 10% uniform head sampling, exports drop to roughly **8.64 GB/day**, assuming uniform span counts/sizes. Not exact for error traces.

### Exercise 22 — Tail sampling

Same load as Exercise 21, but 10% sampling happens at the Collector after receiving all spans. Does the Collector only receive 8.64 GB/day?

**Answer:** No. It may still receive/buffer nearly 86.4 GB/day before deciding; downstream volume drops depending on policies and error rates.

### Exercise 23 — Rare errors and sampling

An app hits a rare failure once every 100,000 requests. Does 1% head sampling guarantee capturing an error trace?

**Answer:** No. Probabilistic sampling can miss rare errors entirely; use error-focused tail sampling or complementary signals while bounding budgets.

### Exercise 24 — Trace attributes

A span carries raw `Authorization: Bearer ...` and SQL containing emails. Can we keep it because trace retention is only 3 days?

**Answer:** No. Credentials/PII must be stripped/redacted at source and protected by access/retention policies; short TTL does not make leaked secrets safe.

### Exercise 25 — Logs vs. Kubernetes Events

Someone wants to look up `FailedScheduling` 60 days later using only `kubectl get events`. Is that reliable?

**Answer:** No. Kubernetes Events have short TTLs and can aggregate/expire. Use an event collector/archive for long history, distinct from API audits.

### Exercise 26 — Audit retention

An app team wants to cut audit logs from 90 days to 3 days to save money. Who should decide?

**Answer:** Security/compliance/data governance owners under contractual/legal obligations and risk acceptance; app owners must not unilaterally shorten mandatory audit evidence.

### Exercise 27 — Local vs. remote retention

Local Prometheus retains 7 days while a remote backend retains 1 year. Will cutting local retention to 3 days reduce the remote 1-year storage bill?

**Answer:** No. Remote storage retention and billing are independent; changing local retention shrinks local disk only.

### Exercise 28 — Retention deletion lag

Retention was cut from 30 to 7 days, yet the bill did not drop the next day. Name three possible reasons.

**Answer:** Block/chunk compaction/lifecycle has not purged data physically yet; remote/backups/legal holds still retain copies; ingest/index/replication/query fees continue or minimum billing applies.

### Exercise 29 — Rollup p99

Pod A p99=100ms, Pod B p99=900ms. Is the average 500ms the service-wide p99?

**Answer:** No. Percentiles cannot be averaged arbitrarily; aggregate histogram distributions/buckets or use statistically valid aggregation.

### Exercise 30 — Query cost

A 90-day query at 15s step evaluates 5,000 series. Theoretical series×step points?

**Answer:** `5,000 × 90 × 86,400 / 15 = 2,592,000,000` points; actual scanned data varies with caching, downsampling, and engine optimization.

### Exercise 31 — Telemetry access permissions

App logs hold data for two tenants. Does `kubectl get pods` in one namespace grant permission to query all SaaS logs/traces?

**Answer:** No. Log/trace backends require separate authn/authz/tenancy; Kubernetes RBAC does not govern observability backend queries.

### Exercise 32 — Label-based chargeback

A backend allocates costs via a `team` label that developers can freely edit. Why can attribution fail?

**Answer:** Developers could assign another team's label, shifting bills or bypassing quotas. Enforce owner mapping, trusted identities, admission checks, or a controlled source of truth.

### Exercise 33 — Ingest quotas and security logs

A per-tenant log budget is exceeded and the Collector drops all records, including SECURITY/ERROR. Is operations successful just because the bill stayed under cap?

**Answer:** No. Prioritize critical evidence, alert on dropped logs, budget by log class/level, and provide controlled incident overrides.

### Exercise 34 — Dashboard NoData

Local Prometheus has data, yet Grafana querying remote storage shows recent NoData. Name two possibilities.

**Answer:** Remote-write backlog/backend throttling or write relabel filtering; also possible remote datasource, time range, or label-matcher mismatch. Do not assume app Pods died.

### Exercise 35 — KSM labels

After enabling export of all Pod annotations in kube-state-metrics, series count climbs even though HPA replicas stayed flat. What should be investigated?

**Answer:** Churning/new annotation values, generated label counts, label collisions, KSM metric cardinality, tightening the allowlist, and checking for PII exposure.

### Exercise 36 — Metrics and legal hold

Log retention policy is 7 days, yet an active incident places a legal hold on a set of audit records. Can normal TTL deletion proceed anyway?

**Answer:** No. Follow legal-hold/compliance workflows with strict permissions and exact data scoping; routine TTL must not override valid hold obligations.

### Exercise 37 — Pricing active series vs. samples

Two jobs emit 1 million samples/day each, one across 200,000 active series and the other across 10,000 series. Will their bills necessarily match?

**Answer:** No. Backends may price active series, series churn, index/memory, sample ingestion, and storage differently.

### Exercise 38 — Lengthening scrape intervals is not always right

An alert aims to detect outages within 1 minute. A team wants to change scrape interval from 15s to 5 minutes to save cost. What is the risk?

**Answer:** Missing short outages/peaks, lacking enough samples for alert windows, and breaching detection SLOs; evaluate carefully per signal.

### Exercise 39 — Comparing cost savings

After a logging change, raw bytes drop 20% while app traffic also dropped 30%. Can you conclude the logging policy improved efficiency by 20%?

**Answer:** Not yet. Normalize bytes/request, account for workload mix, log levels, and backend billing units, then compare against an adjusted baseline.

### Exercise 40 — Integrated scenario

After a release, `checkout` adds `user_id` to histograms, enables DEBUG logs, and increases spans/trace. Prometheus OOMs, remote-write lags, payments dashboards slow down, and audit logs risk being dropped. Outline the response sequence.

**Suggested answer:** Confirm timeline and identity, isolate offending telemetry sources; protect SLO/audit alerts first; fix or roll back instrumentation removing `user_id`/`raw_path`, lower DEBUG at the source, configure bounded sampling and budgets; avoid collision-inducing `labeldrop`; monitor Prometheus head series/churn, remote queues, dropped logs/spans, and query latency; verify SLO error/latency alerts are not NoData and no PII/tokens leaked; only afterward tune retention/rollups and reconcile bills over lifecycle; commit GitOps changes with owner, expiry, rollback, and negative regression tests.

## 18. Design, implementation, and operations checklists

### 18.1. Before instrumenting a metric

- [ ] Concrete use case exists: SLO, capacity, saturation, troubleshooting, or security.
- [ ] Metric name, type (counter/gauge/histogram), unit, and owner are documented.
- [ ] No `request_id`/`trace_id`/`user_id`/email/raw path in metric labels.
- [ ] HTTP metrics use controlled route templates, methods, and status dimensions.
- [ ] Label combinations multiplied across targets/Pods/clusters have a reasonable upper bound.
- [ ] Histogram buckets cover needed thresholds without excessive unneeded buckets.
- [ ] Checked whether Kubernetes target labels multiply cardinality unexpectedly.
- [ ] Pod-level metrics serve diagnostics with appropriately short retention.
- [ ] Service-SLO metrics keep labels stable across Pod replacements/HPA.
- [ ] Tests cover counter monotonicity, reset/rate, and histogram aggregation on instrumentation changes.
- [ ] Migration plan exists for alerts/dashboards before renaming metrics or labels.

### 18.2. Before changing scrape/relabel configurations

- [ ] Clear understanding of where `relabel_configs`, `metric_relabel_configs`, and `write_relabel_configs` execute.
- [ ] Never configure `labeldrop` without proving it will not cause duplicate/colliding series.
- [ ] Never drop SLO metrics, health signals, error counters, saturation, or critical security controls.
- [ ] Tests count samples/labels on small fixtures without flooding production.
- [ ] Aware that `sample_limit`/label limits can fail entire scrapes.
- [ ] Monitor target `up`, scrape errors, and sample counts after changes.
- [ ] Scrape intervals match alert evaluation windows and incident detection targets.
- [ ] Recording rules tested for semantics and bounded series growth.
- [ ] Remote-write filters do not discard data needed by long-term alerts/dashboards.
- [ ] Changes versioned via GitOps/Helm/Operator in the authoritative repo.

### 18.3. Before changing OTel Collector and trace sampling

- [ ] Spans/request, bytes/span, error rate, and peak RPS are known.
- [ ] Head/tail sampling chosen per requirements and actual per-hop costs.
- [ ] Sampling protects critical error/slow traces while capping error-storm impact.
- [ ] Spans of the same trace route consistently to the sampling decision point.
- [ ] Collector enforces memory limiter, batching, queue/retry budgets, and alerts on dropped spans.
- [ ] Backend/exporter versions and OTel schemas are verified.
- [ ] No bearer tokens, passwords, or raw SQL with PII inside span attributes.
- [ ] Not automatically converting all resource attributes into metric labels.
- [ ] Authorized correlation flows metric → trace → log work end-to-end.
- [ ] Not relying on low-rate sampled traces for SLO error ratios without valid calibration.

### 18.4. Before increasing logging

- [ ] Specific need and owner exist for DEBUG/TRACE logs.
- [ ] Scoped narrowly, time-boxed, with an automatic or enforced revert mechanism.
- [ ] Redaction/filtering covers passwords, tokens, API keys, and PII.
- [ ] `request_id`/`trace_id` are not indexed as high-cardinality stream labels.
- [ ] Log levels and structured fields follow an owned, stable schema.
- [ ] Peak bytes/s, GB/day, and retention costs are estimated.
- [ ] Runtime log rotation is configured, without mistaking it for a throughput cap.
- [ ] Collector ingestion queues and dropped records are monitored.
- [ ] ERROR/security audit paths hold priority and dedicated budgets per policy.
- [ ] No raw logs/trace payloads with sensitive data pushed to CI/public artifacts.

### 18.5. When designing retention

- [ ] Retention differs by data type and use case—not one flat number for all signals.
- [ ] Raw Pod/container metrics kept short-term; service/SLO rollups longer as needed.
- [ ] Success vs. error logs/traces follow differentiated retention by operational value.
- [ ] Kubernetes Events distinguished from API audit logs with separate retention.
- [ ] Local Prometheus retention separated from remote backend/backup/snapshot retention.
- [ ] Hot/warm/long-term tiers paired with matching query resolutions.
- [ ] Never average per-Pod p99s to produce an aggregate p99.
- [ ] Legal holds, data residency, encryption, and query/deletion rights enforced per policy.
- [ ] Aware of physical deletion/compaction/lifecycle lag in the backend.
- [ ] Dashboards and rules verified against downsampled/aged data.

### 18.6. When setting budgets and reporting costs

- [ ] Clear owners exist for services/tenants/clusters with trusted identity mappings.
- [ ] Active series, churn, and samples/s budgets tracked separately where supported.
- [ ] Logs measure bytes accepted/dropped and indexed fields/streams.
- [ ] Traces measure spans/bytes pre- and post-sampling, Collector cost, and backend ingest.
- [ ] Query duration, concurrency, and series scan have budgets and fairness controls.
- [ ] Egress, replication, cross-region transfer, and retention premiums tracked.
- [ ] Vendor billing units reconciled against technical telemetry metrics.
- [ ] Never infer savings from raw bytes when invoices charge active series or query CPU.
- [ ] Budget changes carry approval, owner, TTL, and rollback.
- [ ] Alerts fire on soft thresholds and hard-cap data drops.
- [ ] Never use self-declared tenant labels for chargeback or quota enforcement.
- [ ] Post-deployment comparisons adjusted for traffic/workload mix.

### 18.7. During an active observability incident

- [ ] Verify context, namespace, datasource, and scope before acting.
- [ ] Distinguish an application outage from a telemetry pipeline outage.
- [ ] Capture active series, series churn, samples/s, memory/WAL, and remote-write backlog.
- [ ] Inspect newly deployed services or newly introduced labels/annotations.
- [ ] Check log bytes, streams, Collector queues, and trace spans.
- [ ] Trace HTTP 429/503 origins across API server, collector, gateway, or vendor.
- [ ] Never run heavy cluster-wide series-count queries while the TSDB is saturated.
- [ ] Never delete TSDB data/volumes or disable audits just to free disk space.
- [ ] Prioritize fixing instrumentation, log levels, or sampling at the source.
- [ ] Keep SLO/ERROR/SECURITY alerts intact and verify no silent `NoData`.
- [ ] Involve both the load-generating service owner and platform/observability owners.
- [ ] Post-mitigation, verify other teams can view dashboards and query normally.

### 18.8. When promoting changes to production

- [ ] Tracked via Git commit/tag, changelog, test evidence, and owner review.
- [ ] Canaried by service/namespace/scrape job before cluster-wide rollout.
- [ ] Positive tests confirm essential metrics/logs/traces remain populated.
- [ ] Negative tests confirm high-cardinality labels are absent and out-of-scope debug data is not retained.
- [ ] Alert tests verify SLO burn rate, error metrics, infra saturation, and `NoData` behavior.
- [ ] Security checks validate PII/token redaction and query/export permissions.
- [ ] Approved rollback target exists—not tearing down the telemetry pipeline.
- [ ] Dropped samples/logs/spans and query errors monitored post-rollout.
- [ ] Before/after dashboards track cardinality, retention, and billing units.
- [ ] Service owners notified of any resolution/retention changes and diagnostic workflow updates.
- [ ] Plan accounts for maintaining policy across HPA, Pod churn, and cluster upgrades.

## 19. Summary: bounded telemetry that remains sufficient for safe operations

### 19.1. Quick reference by signal

| Signal | Primary budgeting unit | Optimize first | Must protect |
| --- | --- | --- | --- |
| **Metrics** | Series, churn, samples/s, query work | Source labels, targets, scrape/rollups | SLO counters/histograms, alerts |
| **Logs** | Bytes/s, stream/index cardinality, retention | Log levels, redaction, fields, sampling | ERROR/security/audit evidence |
| **Traces** | Spans/s, bytes, head/tail sampling, queues | Sampling/attributes, correlation | Actionable error/high-latency traces |
| **Events** | Object rate, backend archived bytes | Selective event collection/aggregation | Lifecycle/`FailedScheduling` evidence |
| **Queries** | Returned series, range, step, CPU/concurrency | Rollups, caching, limits, query scoping | On-call query responsiveness during incidents |

### 19.2. Five questions to govern any telemetry source

1. **Which decision does this signal support?** If unclear, reconsider collecting it.
2. **What granularity is enough?** Route templates or service-level metrics often suffice for SLOs; keep request IDs in traces/logs.
3. **At which hops do costs accrue?** SDK, Collector, scrape/local TSDB, remote backend, index/query, and egress.
4. **How long is it kept and who can read it?** Data classification, retention policy, audit/PII, and legal mandates.
5. **How do we verify optimization did not break observability?** Positive/negative tests, SLO alerts, dropped-data telemetry, and cost baselines.

### 19.3. A small label change can be a major infrastructure change

~~~mermaid
flowchart TD
    CH["Add new label to metric"] --> CALC["Estimate cardinality + churn"]
    CALC --> TEST["Fixture tests + source instrumentation review"]
    TEST --> CANARY["Canary scrape/collector"]
    CANARY --> SIGNAL["Measure active series, samples/s, logs/traces, queries"]
    SIGNAL --> DEC{"SLOs and budgets met?"}
    DEC -->|Yes| PROD["Wave rollout + GitOps"]
    DEC -->|No| FIX["Trim labels / fix source / rollback"]
    FIX --> TEST
    PROD --> RET["Retention + billing verification"]
    RET --> REVIEW["Periodic review + incident feedback"]
    REVIEW --> CALC
~~~

The same lifecycle applies to log levels, trace sampling, retention changes, and new recording rules. Governance must be part of the **application release lifecycle**, not solely the Prometheus administrator's burden.

### 19.4. Conclusion

Limiting **cardinality, retention, and observability data cost** does not mean collecting the bare minimum of everything. The goal is keeping **the right data, at the right resolution, for the right duration, under the right access controls** so operations teams can deploy, monitor, and troubleshoot Kubernetes workloads safely.

For metrics, control labels and series churn at the source, and understand classic vs. native histograms, scrape intervals, Prometheus relabel stages, and recording rules. For logs, manage bytes/stream/index cardinality, PII redaction, and retention by importance. For traces, understand how SDK/Collector/backend sampling affects costs and error retention differently. For Kubernetes Events and audits, never confuse short-lived Events with mandatory evidence retention.

Observability is a **shared cluster resource**: one tenant can stall another tenant's dashboards and alerts even while Pod CPU and RAM stay inside quotas. That demands clear owners, budgets, query fairness, admission/identity controls, retention policies, SLOs, and self-monitoring for collectors and backends. Every change needs a canary, tests, proof critical signals remain intact, a rollback plan, and reconciliation against real invoices.

In Kubernetes, where Pods continually turn over from Deployments, scheduling, HPA, and node events, observability data must be **stable enough to catch incidents, detailed enough to pinpoint root cause, and bounded enough to stay operationally and financially sustainable**. Only then do you have a trustworthy observability foundation aligned with desired-state principles and safe operations.
