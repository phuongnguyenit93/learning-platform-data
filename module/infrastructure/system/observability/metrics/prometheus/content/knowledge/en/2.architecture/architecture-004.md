# Collection via Application Libraries vs. Collection via Exporters

In the Prometheus architecture, a **scrape** is the operation where Prometheus actively retrieves metrics data from an HTTP endpoint, typically at the **/metrics** path. There are two common ways to provide that endpoint:

- **Instrumentation with an application library (client library):** developers embed measurement code directly inside the application. The application exposes metrics on internal behavior, business requests, and processing time.
- **Collection via an exporter:** an external process or intermediary component gathers metrics from an operating system, database, network device, legacy service, or probed endpoint, and translates the data into a format Prometheus can scrape.

Both serve Prometheus's **pull** model, yet differ in where metrics originate, how deeply they see into internal behavior, and how incidents are diagnosed. This lesson belongs to the **Architecture** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, placing both collection methods across the entire pipeline from instrumentation, discovery, and relabeling to PromQL, label management, alerting, and TSDB.

## 1. Where Client Libraries and Exporters Sit in the Prometheus Architecture

~~~mermaid
flowchart LR
    A["Business application"] -->|"Record events"| L["Client library"]
    L --> M["Application HTTP /metrics"]
    DB[("Database / device / external service")] <-->|"Query API, SQL, other protocols"| E["Exporter"]
    E --> X["Exporter HTTP /metrics"]
    P["Prometheus server"] -->|"Scheduled GET /metrics"| M
    P -->|"Scheduled GET /metrics"| X
    P -->|"Write time-series samples"| T[("TSDB")]
    T --> Q["PromQL / Recording rules / Alerts"]
    Q --> G["Grafana or Alertmanager"]
~~~

A scrape target is an endpoint Prometheus calls over HTTP to collect samples. After static target configuration or service discovery locates the endpoint, Prometheus applies target relabeling, performs the scrape, parses the samples, applies metric relabeling if configured, and stores the time series in the TSDB.

The fundamental identifier of a time series consists of the **metric name** together with the entire **label** set. Each new label combination creates a distinct series. For example:

~~~text
orders_processed_total{job="checkout",instance="checkout-1:8000",result="success"} 1024
orders_processed_total{job="checkout",instance="checkout-1:8000",result="error"} 12
~~~

The two lines above are two distinct time series because the **result** label value differs. Prometheus attaches the scrape timestamp to a sample if the endpoint does not supply one; in most cases, applications and exporters should let Prometheus assign timestamps.

**Key takeaway:** Prometheus normally scrapes an endpoint directly; it does not inherently know whether that endpoint computes metrics inside application code or translates them from another system. The differences appear in metric design, required access permissions, and how health signals are interpreted.

## 2. Collection via Application Libraries (Direct Instrumentation)

### 2.1. How It Works

A client library provides metric types, update functions, and an HTTP handler to expose data. Equivalent libraries exist across ecosystems such as Go, Python, Java, and .NET. Inside application code, developers can measure behavior that CPU, RAM, or an external exporter cannot see:

- Number of orders created successfully, rejected, or failed.
- Number of in-flight tasks and internal queue lengths.
- API processing time by normalized route.
- Cache hit/miss counts or retries calling downstream services.
- Latency of business operations and active connections in a pool.

Prometheus provides four basic metric types:

| Type | Meaning | Example and Usage |
|---|---|---|
| **Counter** | Cumulative increasing value, can reset when the process restarts | **orders_processed_total**; use **rate()** or **increase()** to inspect growth rate |
| **Gauge** | Value that can go up or down | **orders_in_progress**, queue size, or open connection count |
| **Histogram** | Counts observations into buckets; usually also exposes sum and count | **order_processing_duration_seconds_bucket**, **_sum**, **_count**; use **histogram_quantile()** |
| **Summary** | Aggregates observations, optionally exposing client-side quantiles depending on library and config | Fits some local use cases; client-side quantiles generally cannot be aggregated accurately across instances |

Metric choice reflects the question you want to answer. For example, to calculate **error rate across multiple replicas**, use a Counter with an outcome label. For **cluster-wide p95 latency**, typically choose a Histogram with consistent buckets to aggregate across replicas rather than averaging individual p95 values.

### 2.2. Python Example: Application Self-Exposing Metrics

The example below is a standalone program. Its loop simulates one checkout request every 0.5 seconds; in real integration, place metric updates in the actual request-handling path.

~~~python
import time
from prometheus_client import Counter, Gauge, Histogram, start_http_server

CHECKOUTS = Counter(
    "shop_checkouts_total",
    "Number of processed checkout requests",
    ["result"],
)
IN_PROGRESS = Gauge(
    "shop_checkouts_in_progress",
    "Number of checkouts currently being processed",
)
DURATION = Histogram(
    "shop_checkout_duration_seconds",
    "Checkout processing duration in seconds",
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5),
)

def checkout():
    IN_PROGRESS.inc()
    try:
        with DURATION.time():
            # Replace with actual checkout logic.
            time.sleep(0.08)
        CHECKOUTS.labels(result="success").inc()
    except Exception:
        CHECKOUTS.labels(result="error").inc()
        raise
    finally:
        IN_PROGRESS.dec()

if __name__ == "__main__":
    # The metrics port should only be reachable from the monitoring network.
    start_http_server(8000)
    while True:
        checkout()
        time.sleep(0.5)
~~~

Install the client library with **pip install prometheus-client**, run the program, and call **curl http://localhost:8000/metrics**. The response will include lines similar to:

~~~text
# HELP shop_checkouts_total Number of processed checkout requests
# TYPE shop_checkouts_total counter
shop_checkouts_total{result="success"} 23.0
# HELP shop_checkout_duration_seconds Checkout processing duration in seconds
# TYPE shop_checkout_duration_seconds histogram
shop_checkout_duration_seconds_bucket{le="0.1"} 23.0
shop_checkout_duration_seconds_bucket{le="+Inf"} 23.0
shop_checkout_duration_seconds_count 23.0
~~~

The numbers above are illustrative and change over time. The histogram library also emits the remaining buckets and total observed duration (**_sum**). Buckets are cumulative counters: the value of bucket **le="0.5"** includes every observation with a duration of at most 0.5 seconds.

In a real HTTP application, you typically attach the Prometheus handler to an existing **/metrics** route. Running a separate metrics HTTP server may fit when you want to isolate monitoring traffic. When an application runs multiple processes (such as multiple Python workers in one deployment), aggregating internal metrics requires configuring the library's multiprocess mode; do not assume each worker writing independently to a shared endpoint is sufficient.

### 2.3. Instrumentation Design Rules

**Measure at business boundaries.** A Counter should increment once per genuinely succeeded or failed event. For in-flight tasks, a Gauge must increment before processing and decrement in a **finally** block to avoid getting stuck when an exception occurs.

**Use clear units and names.** Use the **_total** suffix for Counters, **_seconds** for durations, and **_bytes** for sizes. Metric names should not vary per user or per request.

**Avoid labels with unbounded values.** Labels like **user_id**, **order_id**, **trace_id**, emails, Internet client IPs, or URLs containing IDs create massive numbers of time series. For HTTP, use templated routes such as **/orders/{id}** instead of raw paths **/orders/928374**. Use traces/logs to locate a specific request, not metric labels as a per-request datastore.

**Limit instrumentation overhead.** Instrumentation running on the request path should avoid heavy I/O, long locks, and expensive computation. If a metric must query a database whenever Prometheus scrapes, consider caching or a separate design since scraping itself can become an extra load source.

**Do not hardcode infrastructure labels everywhere.** Labels such as **job**, **instance**, **cluster**, or **environment** are usually added consistently in scrape configuration or via service discovery. This reduces inconsistency across multiple applications.

## 3. Collection via Exporters

### 3.1. What Does an Exporter Do?

An exporter is a process that exposes a metrics endpoint by reading data from another system and converting it into Prometheus-compatible samples. It is especially useful when **you cannot or should not modify the source code** of the system being observed.

Examples:

| Exporter | Typical Data Source | Types of Questions Answered |
|---|---|---|
| **node_exporter** | Linux host: CPU, RAM, filesystem, network | Does the server still have resources; is a disk filling up? |
| **postgres_exporter** | PostgreSQL via connection and statistics queries | Connection counts, database state, operational statistics |
| **blackbox_exporter** | HTTP, TCP, ICMP, DNS depending on module | Can users or the monitoring network reach the endpoint? |
| **Custom application exporter** | Devices, APIs, or internal systems lacking built-in integration | Translates available values into scrapeable metrics |

For instance, node_exporter reads operating system counters and exposes metrics like **node_cpu_seconds_total** or **node_memory_MemAvailable_bytes**. An exporter does not know that "a user's checkout failed due to an invalid cart"; that business signal belongs inside application instrumentation.

For exporters that query services via SQL or APIs, every Prometheus scrape can trigger new queries from the exporter. If the data source is slow, increase the scrape interval, optimize queries, set reasonable timeouts, or use caching per the exporter's capabilities; avoid running heavy analytical queries just to produce a single metric.

### 3.2. Single-Target and Multi-Target Models

There are two common patterns:

1. **Exporter bound to one source:** one node_exporter per host, or one exporter serving one database. The endpoint is typically **host:port/metrics**.
2. **Exporter accepting targets via parameters:** a single blackbox_exporter can probe many URLs; Prometheus passes the target URL via HTTP query parameters, such as **/probe?module=http_2xx&target=https://example.org/health**.

The second pattern requires special attention to the **instance** label. Left at defaults, `instance` would be the exporter's address rather than the probed target. Use relabeling so Prometheus stores results under the actual target endpoint.

### 3.3. Example: blackbox_exporter Checking HTTP

Suppose blackbox_exporter listens on **blackbox-exporter:9115**, and the service to monitor is **https://example.org/health**. The following job sends scrape requests to the exporter while preserving the target URL in the `instance` label:

~~~yaml
scrape_configs:
  - job_name: blackbox_http
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://example.org/health
    relabel_configs:
      # Pass the original target URL as the "target" parameter to the exporter.
      - source_labels: [__address__]
        target_label: __param_target
      # Set instance to the monitored target URL.
      - source_labels: [__param_target]
        target_label: instance
      # The actual scrape address is blackbox_exporter.
      - target_label: __address__
        replacement: blackbox-exporter:9115
~~~

After a successful scrape, Prometheus can store:

~~~text
probe_success{job="blackbox_http",instance="https://example.org/health"} 1
probe_duration_seconds{job="blackbox_http",instance="https://example.org/health"} 0.142
~~~

**probe_success = 1** means the probe succeeded according to the module; **probe_success = 0** reports that the probe failed. Meanwhile, **up = 1** indicates Prometheus successfully scraped the **/probe** endpoint of blackbox_exporter. Thus it is completely possible to see **up = 1** while **probe_success = 0** when the HTTP target is broken. The **probe_duration_seconds** value in the example is illustrative only.

If an exporter connects to a database or internal API, the same rule holds: Prometheus's **up** reflects scrape status of the exporter, whereas an exporter-specific metric (if provided, such as a source connection gauge) reflects access to the backend source. Never treat **up = 1** as proof that the underlying database or backend service is healthy.

## 4. Scrape Configuration Combining Both Approaches

Prometheus does not need to know which kind an endpoint is to scrape it. The example below illustrates a static configuration in a system with the checkout app, node_exporter, and a database exporter:

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 15s

scrape_configs:
  - job_name: checkout_app
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-1:8000
          - checkout-2:8000
        labels:
          service: checkout
          environment: production

  - job_name: linux_nodes
    static_configs:
      - targets:
          - node-a:9100
          - node-b:9100
        labels:
          environment: production

  - job_name: postgres_stats
    static_configs:
      - targets:
          - postgres-exporter:9187
        labels:
          service: orders-db
          environment: production
~~~

These are illustrative addresses; hostnames must resolve and ports must be reachable from Prometheus. The config assumes each exporter is installed, running, and authorized to read its required data source. **scrape_timeout** must be less than or equal to **scrape_interval**.

In practice, targets change during autoscaling or rolling deployments. **Service discovery** (such as Kubernetes or file-based discovery) is used to find endpoints dynamically. **relabel_configs** processes target labels before scraping: filtering unnecessary targets, setting the **service** label, extracting pod metadata, or rewriting endpoints as in the blackbox example. **metric_relabel_configs** runs on scraped samples before ingestion to drop or adjust specific metrics and labels; this can save stored series counts but **does not** reduce the cost of the exporter generating and sending data over the network.

To validate configuration before applying, you can run **promtool check config prometheus.yml**. Once Prometheus loads the configuration, check **Status → Targets** to inspect each endpoint, last scrape time, scrape duration, and any errors. Never conclude a configuration is healthy solely because YAML parses cleanly; exporters can still return HTTP errors, timeouts, or invalid metrics payloads.

## 5. Comparison: Which Collection Method Should You Choose?

| Criterion | Client Library in Application | Exporter |
|---|---|---|
| Clear visibility into | Requests, transactions, logic latency, business flows | Hosts, databases, devices, external services, connectivity and probes |
| Requires modifying application code? | Usually yes | Usually no source code changes to the target system |
| Endpoint scraped by Prometheus | The application itself or its metrics port | The exporter process endpoint |
| Where measurement load occurs | Inside the application process | Exporter and potentially the API/DB queried by the exporter |
| When the source system fails | Application process may lose its metrics endpoint too | Exporter may still return metrics reporting the broken source |
| Granularity into business root causes | High if instrumented at the right places | Limited to what the source system exposes |
| Lifecycle management | Follows application releases and versions | Follows exporter configuration, releases, and access permissions |

In practice, teams usually **combine both** rather than picking exclusively one. For instance, a payment service needs Counters for transaction outcomes and Histograms for latency from a client library; node_exporter tracks host CPU/RAM; a database exporter tracks connection counts; blackbox_exporter measures external HTTP reachability. Each layer answers a different question.

Do not build an exporter just to work around instrumenting business behavior that already lives in code. If information exists only inside the request path, trying to infer it from CPU or logs is often inaccurate and increases monitoring latency. Conversely, embedding code to measure every host filesystem or network interface inside each application duplicates responsibilities better suited for a dedicated exporter.

## 6. PromQL Queries by Metric Source

Assuming the Python example in Section 2 is deployed, the following expressions demonstrate using data after Prometheus scrapes it:

**Successful checkout rate, in requests/second, averaged over 5 minutes:**

~~~promql
sum(rate(shop_checkouts_total{result="success"}[5m]))
~~~

**Failed checkout ratio out of total checkouts, over a 5-minute window:**

~~~promql
sum(rate(shop_checkouts_total{result="error"}[5m]))
/
sum(rate(shop_checkouts_total[5m]))
~~~

If there have been no requests in the query window, the denominator may be 0; dashboards or recording rules should explicitly handle zero-traffic cases rather than assuming the error ratio is 0.

**P95 checkout duration across all instances, in seconds:**

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (rate(shop_checkout_duration_seconds_bucket[5m]))
)
~~~

Buckets must be consistent across replicas to aggregate this way. The query above applies to **classic histograms** with **_bucket** series and the **le** label; native histograms have a different query syntax when enabled and supported. The p95 value is an approximation based on bucket boundaries, not an exact quantile from individual requests.

**Host CPU utilization percentage (illustrated with node_exporter):**

~~~promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
~~~

Here **rate** processes the CPU time Counter; **avg by (instance)** averages the idle fraction across CPUs on each host. When reading the values, understand node_exporter and the host workload context, especially in containerized environments.

**Check failed HTTP probe endpoints:**

~~~promql
probe_success{job="blackbox_http"} == 0
~~~

**Check targets Prometheus cannot scrape:**

~~~promql
up{job=~"checkout_app|linux_nodes|postgres_stats|blackbox_http"} == 0
~~~

The last two queries have different meanings: **up == 0** is a scrape path failure; **probe_success == 0** is a probe result failure, even when scraping the exporter succeeds. When a target disappears completely from service discovery, **up == 0** may have no matching series left; alerting rules should also account for "missing data" or expected target counts.

## 7. Labels, Cardinality, and Operational Cost

Good metric design answers operational questions **without exploding time series counts**. Suppose an application has 100 replicas, 6 routes, and 5 outcome types:

- With a Counter split by route and outcome, it can create up to **100 × 6 × 5 = 3,000** series when including the `instance` label.
- If a Histogram also splits by those two labels and each combination produces 12 bucket series (including `+Inf`), plus **_sum** and **_count**, it can create roughly **100 × 6 × 5 × 14 = 42,000** series for a single histogram family, excluding extra series emitted by the library.

This example is a design calculation, not measured production numbers. It shows how adding a high-cardinality label or more buckets multiplies storage and query cost. The more targets exposing the same metric, the larger the series count grows.

Before adding a label, ask: "Will we filter, group, or alert on this dimension?", "Is the value set bounded?", "Does the label change per request?". If you need to track individual **order_id** or **request_id** values, use traces/logs carrying a correlation ID; metrics should only hold dimensions with small, stable value sets.

You can monitor scrape health using Prometheus self-generated metrics such as **scrape_duration_seconds**, **scrape_samples_scraped**, and **scrape_samples_post_metric_relabeling**. Monitor the number of series in the TSDB head via **prometheus_tsdb_head_series**. When it spikes unexpectedly, investigate metric families, new labels, target counts, and scrape frequency before scaling up machine capacity.

## 8. Common Errors and How to Diagnose Them

| Symptom | Check First | Remediation Direction |
|---|---|---|
| Application target has **up = 0** | HTTP `/metrics`, DNS, port, network policy, app logs, response latency | Restore endpoint or connectivity, review timeout and path |
| Exporter has **up = 1** but source data is broken | Source connectivity metric (if any), exporter logs, SQL/API permissions, credential expiration | Fix connectivity/credentials/source; don't just restart Prometheus |
| **up = 1** but **probe_success = 0** | Target URL, DNS/TLS, HTTP status, blackbox module config | Fix target or probe criteria; keep exporter distinct from probed object |
| Metrics exist but business values are missing | Counter increment code, actual labels, event timing, PromQL filters | Place instrumentation on the right branch and query the exact label set |
| Unusual series growth | Labels with dynamic IDs/URLs, Histogram bucket counts, replica count | Normalize routes, drop high-cardinality labels, tune buckets |
| Scrapes timing out or running slow | **scrape_duration_seconds**, exporter logs, DB query/API latency | Optimize source, cache appropriately, reduce frequency, or adjust timeout within limits |
| Counter value drops abruptly | Application/exporter restart times, process uptime | Use **rate()**/**increase()** instead of manual Counter subtraction |
| Target missing from Targets page | Discovery files, relabel drop rules, job selector, service discovery permissions | Inspect targets before and after relabeling, update selectors |

A sound verification flow is: **(1)** confirm the target is discovered, **(2)** confirm Prometheus can reach the endpoint, **(3)** read the metrics response and source status if it is an exporter, **(4)** inspect actual labels on the series, **(5)** test PromQL in a short expression before concluding the dashboard is wrong. Do not jump straight to blaming Grafana when Prometheus does not yet hold valid samples.

## 9. Security and Long-Term Operations

Metrics endpoints can reveal service names, route structures, system state, and infrastructure details. Only allow Prometheus and authorized monitoring components to access them; restrict network access and consider TLS or appropriate authentication. Never put passwords, tokens, personal information, or secret IDs into metric labels or values. Exporters querying databases/APIs should use least-privilege accounts sufficient only to read needed statistics, and manage credentials via a secret manager or equivalent mechanism.

Metrics must remain stable across deployments: renaming metrics or changing label sets breaks the data contract for dashboards, recording rules, and alerting rules. When migration is needed, maintain compatibility for an appropriate transition period and audit dependent queries and alerts. For exporters, match dashboards and alerts to the exporter version, since exposed metric sets can change between releases.

Choose **scrape_interval** based on change velocity and incident detection needs. Shorter intervals increase sample volume and traffic; longer intervals reduce granularity. **scrape_timeout** must allow the endpoint time to respond while remaining no greater than the scrape interval. **rate()** queries need windows long enough to hold multiple samples and tolerate occasional delayed scrapes; for instance, a 5-minute window with a 15-second scrape is merely a starting point.

## 10. Lab Exercise: Observing One Service from Three Perspectives

**Context:** there are two replicas of the checkout service, each running a client library and dedicated metrics port; the service runs on a Linux host monitored by node_exporter; blackbox_exporter checks the public **/health** endpoint.

Perform sequentially:

1. Add **shop_checkouts_total{result="success"|"error"}** and **shop_checkout_duration_seconds** to the checkout flow, ensuring the Counter increments once per outcome.
2. Configure the **checkout_app** job with two targets; use a static **service=checkout** label to aggregate both replicas. Confirm both targets show **up = 1**.
3. Add a node_exporter job to read host CPU and RAM metrics. Observe the difference between host resources and checkout outcomes.
4. Add a blackbox job following Section 3.3; confirm the `instance` label carries the probed URL and read **probe_success**.
5. Build three charts: successful checkout rate, p95 checkout latency, and probe success rate; display **up** status separately for each target.
6. Simulate losing connectivity to an app endpoint and inspect **up**; then restore it and simulate a failing **/health** response to observe **up = 1** while **probe_success = 0**.
7. Audit route/result labels: confirm no labels vary per order ID or user; observe **prometheus_tsdb_head_series** when increasing replica count.

**Completion criteria:** explain which metrics are generated in code versus translated by exporters; Prometheus scrapes the right endpoints; distinguish exporter status from source system status; write PromQL aggregating multiple replicas; identify cardinality risks before adding labels.

## Takeaways

- **Client libraries** suit business data and internal behavior that application developers must explicitly measure.
- **Exporters** suit existing data from hosts, databases, devices, APIs, and external probes.
- Both typically expose HTTP endpoints for **Prometheus to periodically pull**, storing samples in TSDB and querying with PromQL.
- **up** reflects target scrapeability; to know whether the system behind an exporter is healthy, inspect dedicated metrics like **probe_success** or source health signals.
- Choose metrics, labels, and Histogram buckets deliberately to maintain observability accuracy while controlling cardinality, scrape load, and storage cost.
