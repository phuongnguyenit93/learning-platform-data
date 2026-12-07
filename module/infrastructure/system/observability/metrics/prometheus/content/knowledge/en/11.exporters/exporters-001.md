# What Is an Exporter and When Is It Needed Instead of Direct Application Instrumentation

## Lesson Objectives

In the **Exporter** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, we need to resolve a common design question: *to bring a system's telemetry into Prometheus, should we modify the application to emit metrics, or deploy an exporter alongside it?* The answer depends on source code modification rights, the type of data to be observed, operational cost, and business accuracy—not merely on whether a prebuilt exporter binary exists.

After this lesson, you will be able to:

1. Describe an exporter as a **telemetry data adapter/translator** between a source system and the format Prometheus can scrape.
2. Distinguish **direct instrumentation**, **exporter**, **collector inside an exporter**, **service discovery**, **Pushgateway**, and **Blackbox Exporter**.
3. Decide when to use a client library inside the application, when to use an existing exporter, when to write a custom exporter, and when to combine both.
4. Design collection to preserve proper semantics for Counter, Gauge, Histogram, labels, data freshness, and source state.
5. Configure Prometheus to scrape an exporter, inspect `up`, backend health metrics, collection errors, and impacts on PromQL, recording/alerting rules, TSDB, and Grafana.
6. Practice building a minimal exporter to read data from a legacy service's JSON API without modifying that service's source code.

## 1. What Is an Exporter?

A **Prometheus exporter** is a program or component that reads telemetry from a source system and **exposes it as metrics that Prometheus can collect**, typically over HTTP `/metrics`.

For example, a database management system may provide connection statistics via SQL or an administrative API without directly emitting Prometheus metrics. An exporter can connect to the database, query statistics, convert the resulting fields into appropriate metric names, labels, and measurements, and expose them for Prometheus to scrape.

```mermaid
flowchart LR
    A["Source System<br/>API / SQL / SNMP / OS"] -->|"Source protocol"| B["Exporter<br/>collector + conversion"]
    B -->|"HTTP /metrics<br/>Prometheus/OpenMetrics"| C["Prometheus scraper"]
    D["Service discovery<br/>target relabeling"] --> C
    C --> E[("TSDB")]
    E --> F["PromQL, recording rules,<br/>alerting rules, Grafana"]
```

An exporter performs two primary responsibilities:

- **Retrieving information from the monitored system:** API, SQL protocol, OS state, message broker, network device, or a custom HTTP endpoint.
- **Translating telemetry into the Prometheus contract:** metrics with clear names, appropriate HELP/TYPE, numeric values, stable labels, and a parseable HTTP response.

Example source telemetry:

```json
{
  "active_connections": 19,
  "queue_depth": 6,
  "completed_jobs": 2080
}
```

An exporter can produce:

```text
# HELP legacy_active_connections Current active connections.
# TYPE legacy_active_connections gauge
legacy_active_connections{service="checkout"} 19

# HELP legacy_queue_depth Jobs currently waiting.
# TYPE legacy_queue_depth gauge
legacy_queue_depth{service="checkout"} 6

# HELP legacy_completed_jobs_total Total completed jobs since source start.
# TYPE legacy_completed_jobs_total counter
legacy_completed_jobs_total{service="checkout"} 2080
```

Key point: **an exporter is not a Prometheus server**. It typically does not store full history like TSDB, does not govern retention lifecycles, and does not execute recording/alerting rules on its own. Prometheus is responsible for scraping, storing samples, and running PromQL. An exporter may maintain a cache for technical reasons, but that cache must not masquerade as fresh source data.

### Must an Exporter Be a Separate Process?

It does not always have to be a separate executable in deployment terms. An application can embed a collector or provide built-in metrics; a **standalone exporter** is the common model when the source cannot be modified. As an architectural choice, the real question is: **does the measurement code live inside the running application logic or in an external adapter?**

- **Direct instrumentation:** business code or libraries inside the process record events, durations, and state and expose metrics.
- **External exporter:** a separate process queries existing data from the source (or reads OS state), then converts it into Prometheus format.

Both can coexist in one system, serving different observability layers.

## 2. Direct Instrumentation: Measuring Directly in the Application

When you **own the source code and can modify it**, you should usually use a **Prometheus client library** to measure business events right where they occur.

```mermaid
flowchart LR
    U["Request / work"] --> A["Application"]
    A --> M["Client library<br/>Counter / Gauge / Histogram"]
    M --> X["Application HTTP /metrics"]
    X --> P["Prometheus"]
```

Python example using `prometheus-client`:

```python
from prometheus_client import Counter, Histogram, Gauge

REQUESTS = Counter(
    "checkout_http_requests_total",
    "Total completed checkout HTTP requests.",
    ["route", "code"],
)
DURATION = Histogram(
    "checkout_http_request_duration_seconds",
    "Duration of completed checkout requests in seconds.",
    ["route"],
)
INFLIGHT = Gauge(
    "checkout_inflight_requests",
    "Number of checkout requests currently being processed.",
)

def handle_checkout():
    INFLIGHT.inc()
    try:
        with DURATION.labels(route="/checkout").time():
            # Execute business logic here.
            ...
        REQUESTS.labels(route="/checkout", code="200").inc()
    except Exception:
        REQUESTS.labels(route="/checkout", code="500").inc()
        raise
    finally:
        INFLIGHT.dec()
```

This is an **instrumentation illustration snippet**, not a complete web server; the process must expose HTTP `/metrics` using the client library or an appropriate framework integration.

Because instrumentation runs where the event happens, it can observe details that are hard to see from the outside:

- When a request arrives, when it finishes, which normalized route it belongs to, and its outcome.
- Internal retries, business errors, and per-step pipeline latency.
- In-flight work or internal queues not exposed by an external API.
- Transaction boundaries, Counter resets, and meaningful event ordering.

For example, a requirement to "measure p95 checkout time from when the handler receives a request until it returns a response" should be instrumented directly inside the request path or middleware. An exporter that only reads aggregated stats from an admin API may lack the data needed to reconstruct a histogram of past requests.

### When Is Direct Instrumentation Most Advantageous?

When the team has code modification rights, owns the release lifecycle, and needs high-precision business metrics, direct instrumentation usually has advantages: no extra adapter process is required; measurements sit close to the logic; metric/label name changes can be code-reviewed together with the code; and there is no need to poll a separate admin API.

Even so, direct instrumentation **does not automatically guarantee correctness**. High-cardinality labels, improperly updated Counters, poorly chosen Histogram buckets, or an overly heavy `/metrics` endpoint still cause incidents. Measurement design quality still matters.

## 3. Cases Where an Exporter Should Be Used

| Context | Why an exporter fits | Examples |
| --- | --- | --- |
| **No source code ownership** | Cannot add a client library or embed direct measurement code | Network devices, commercial databases, appliances |
| **System already has a stats API** | Can translate existing metrics without intruding on business flows | SQL server status, Redis INFO, HAProxy stats |
| **OS or hardware observability** | Data lives in the kernel, filesystem, or sensors, not in a single application | Node Exporter on Linux, Windows Exporter |
| **Legacy app difficult to upgrade** | Limits risk of changing code or releasing a new version | Old service with only an HTTP JSON status endpoint |
| **Source protocol is not HTTP metrics** | Needs translation from SNMP, JMX, SQL, IPMI, etc. to Prometheus exposition | SNMP Exporter, JMX Exporter |
| **Need checks from outside the system** | Cannot rely solely on internal app metrics to measure availability from a user's viewpoint | Blackbox Exporter probing HTTP, TCP, DNS, ICMP |
| **Need a temporary bridge during migration** | Can begin monitoring before the application team adds official instrumentation | Custom exporter for an existing stats API |

**An exporter is not necessarily the better choice for every case.** If you need to measure the latency of an internal business transaction step that the source never exposes, an exporter cannot infer that event by polling `/health`. When direct measurement is possible, instrumentation should be added in the application; exporters can continue monitoring the OS, database, and network paths.

### Situations Where You Should Not Rush to Write a New Exporter

1. The application **already has** a standard `/metrics` endpoint: configure Prometheus to scrape it directly and avoid adding a redundant translation layer.
2. A suitable client library exists and the team owns the source code: prefer direct instrumentation for business metrics.
3. The system has a well-maintained community exporter: test and evaluate it before writing a new one.
4. Users only want dashboards: no exporter is needed if the metrics are already in Prometheus; use PromQL/Grafana.
5. The requirement is long-term history or shipping data elsewhere: that is a TSDB/remote write concern, not a reason to build an exporter.
6. The source is a batch job that finishes before the scrape interval: evaluate batch-oriented options such as Pushgateway in the right context; do not assume adding an exporter always solves short lifetimes.

## 4. Comparing Options by Design Criteria

| Criterion | Direct instrumentation | Exporter |
| --- | --- | --- |
| Code modification rights | Requires ability to modify the app/framework | May only need API/system read access |
| Data source | Events and state inside the process | Statistics already exposed by source, OS info, or probes |
| Business precision | Usually strong for requests, transactions, internal latency | Limited by source/API granularity |
| Deployment cost | Code changes, build, app release | Extra process/container, config, secrets, and scrape targets |
| Operational cost | Integrated into the app lifecycle | Must monitor both the exporter and backend source separately |
| Dependencies | Language/runtime-compatible client library | Source protocol, API version, credentials, and network |
| Common pitfalls | Wrong instrumentation, dynamic labels, heavy metrics endpoint | Upstream API failures, slow polling, stale cache, wrong conversion |
| Typical strengths | Business SLI/SLO, latency, error rate | OS, database, devices, legacy, blackbox |
| Scaling | Each app instance emits its own metrics | Typically one exporter per instance, or multi-target depending on source type |

Practical decision workflow:

```mermaid
flowchart TD
    A["What metric is needed?"] --> B{"Does the source already expose<br/>Prometheus /metrics?"}
    B -->|"Yes"| C["Scrape directly;<br/>verify metrics and labels"]
    B -->|"No"| D{"Do you have code access<br/>and need internal events?"}
    D -->|"Yes"| E["Use client library<br/>for direct instrumentation"]
    D -->|"No / not yet"| F{"Is there a suitable,<br/>well-maintained exporter?"}
    F -->|"Yes"| G["Deploy and validate the exporter"]
    F -->|"No"| H["Design custom exporter<br/>reading source API / protocol"]
    E --> I["Evaluate labels, latency,<br/>health, and security"]
    G --> I
    H --> I
    C --> I
```

**Combined scenario:** A checkout service can directly emit `checkout_http_requests_total` and latency histograms, use Node Exporter for host CPU/RAM, a database exporter for pool/replication, and Blackbox Exporter to check the endpoint over user-facing network paths. These layers complement one another; you should not force all telemetry into a single exporter.

## 5. Common Exporter Categories

### 5.1. Single-Instance Exporters: Host, Database, Proxy

- **Node Exporter**: OS/host statistics for *NIX systems, typically listening on port **9100**. It does not replace application metrics.
- **Windows Exporter**: provides Windows host metrics; requires selecting appropriate collectors.
- **Database exporter**: reads connection, query, storage, or replication statistics from a database via its protocol.
- **JMX Exporter**: converts JVM MBeans into metrics. Requires managing name/label mapping rules and the scope of collected MBeans.
- **Proxy, broker, queue exporters**: read status APIs of HAProxy, Redis, messaging systems, and products lacking a suitable `/metrics` endpoint.

Typically, this type of exporter is paired with **one specific source**. If there are 50 database instances, clearly determine cardinality, connection permissions, and exporter/target counts. The fact that one exporter *can* query multiple sources does not mean using a single process for everything is always a good design.

**Note on Node Exporter in Docker:** running it in a container without mounting the host filesystem and providing appropriate namespaces can cause metrics to reflect the container instead of the host. On Linux, official guidance covers `--path.rootfs`, mounting the host root, and network/PID options; on Windows, use the dedicated exporter. Do not blindly copy production privileged/mount flags just for quick trials.

### 5.2. Multi-Target Exporters: Blackbox, SNMP

Some exporters intentionally accept the **target via a request parameter**, rather than always representing a fixed instance. For example:

```text
Prometheus
  └─ GET http://blackbox-exporter:9115/probe?module=http_2xx&target=https://example.org
                 │
                 └─ Blackbox exporter checks https://example.org
                      └─ Returns probe_success, probe_duration_seconds, ...
```

Prometheus scrapes **Blackbox Exporter**, and the exporter actively checks the URL. This is the multi-target pattern: one exporter can probe many endpoints, with each scrape passing a parameter specifying the target to check. For SNMP, an exporter can query devices over SNMP.

The `probe_success`/`probe_duration_seconds` metrics represent connection probe results, completely distinct from business metrics counted by the application itself. Detailed relabeling configuration for this pattern is covered in the advanced practice section.

### 5.3. "Prebuilt" Exporter Does Not Mean Always Suitable

Before choosing an exporter, check:

- Is the project actively maintained, with clear releases and version documentation?
- Does it support the version/edition/API of the running source?
- Does it provide the metrics/labels needed for alerts, or only generic measurements?
- What permissions must be granted: read-only metrics access or overly broad admin accounts?
- Are caching, backend errors, timeouts, and startup behavior clearly documented?
- Do metric counts, heavy queries, and cardinality fit Prometheus resources?

The exporter list on the Prometheus website is a good starting point; many exporters are maintained by third parties and require vetting for suitability, access permissions, and quality before deployment.

## 6. How Exporter, Collector, Target, and Service Discovery Differ

Several terms are frequently misused interchangeably:

| Term | Actual function |
| --- | --- |
| **Exporter** | Runs the logic to read a source and expose Prometheus metrics |
| **Collector** | A component inside an exporter/client library that gathers and builds metric families; there may be multiple collectors for multiple subsystems |
| **Target** | An endpoint Prometheus scrapes, carrying labels such as `job` and `instance` |
| **Service discovery** | Finds targets to scrape, e.g., `file_sd_configs`, `http_sd_configs`, Kubernetes SD |
| **Target relabeling** | Selects, drops, or modifies target labels/addresses before scraping |
| **Metric relabeling** | Filters or modifies labels of scraped samples before storage |
| **Prometheus TSDB** | Stores time series and historical samples; exporters do not take over this role |
| **Recording rule** | Evaluates PromQL on a schedule and writes new aggregated series |
| **Alerting rule** | Evaluates conditions via PromQL and updates alert states |

Example with Node Exporter:

```yaml
scrape_configs:
  - job_name: linux-nodes
    scrape_interval: 15s
    static_configs:
      - targets:
          - "node-a.internal:9100"
          - "node-b.internal:9100"
```

In this example, each Node Exporter endpoint is a **scrape target**. `static_configs` is the discovery source. Prometheus does not run Node Exporter on those two hosts itself; you must install and operate the exporter separately.

In dynamic environments, `http_sd_configs` or Kubernetes SD can discover exporter targets; **service discovery returns addresses**, it does not create exporter processes. If an exporter is down, successful discovery can still result in `up=0` when the scrape fails.

## 7. Data Flow and the Two-Layer Health Problem

Consider an exporter reading data from a database:

```mermaid
flowchart LR
    DB[("Database")] -->|"SQL/API query"| EX["Database exporter<br/>/metrics"]
    EX -->|"HTTP scrape"| PR["Prometheus"]
    PR -->|"up{job=...}"| R["Monitoring"]
    EX -->|"exporter_source_up"| R
```

There are at least **two health paths**:

1. **Prometheus → Exporter:** `up{job="db-exporter",instance="..."}` reflects whether the HTTP scrape of the exporter succeeded according to Prometheus rules.
2. **Exporter → Database:** requires a source metric, such as `db_exporter_source_up` or `db_exporter_last_scrape_error` depending on the real exporter; metric names vary by project. It reflects whether the exporter could retrieve backend data.

Error-prone scenarios:

- The exporter HTTP server is running and returns a valid body, but the database is down. Prometheus may record `up=1` because it still scrapes the exporter successfully. If the exporter emits `db_exporter_source_up=0`, the database failure can be detected.
- The exporter process is down. Prometheus scrape fails and `up=0`; application metrics from the exporter stop updating.
- Discovery removes the exporter target. The corresponding `up` series may disappear/become stale rather than automatically turning into 0.
- The exporter caches stale values when the backend fails and continues emitting them as fresh measurements. Dashboards may appear falsely green; you need a `source_up` metric, last successful collection timestamp, and a policy against re-emitting stale data.

Therefore, **`up=1` does not prove the backend is healthy**. This is an essential principle when designing alerting and operating Prometheus.

### PromQL Examples Distinguishing Both Cases

Suppose the custom exporter in the lab exposes `demo_legacy_source_up`:

```promql
# Can Prometheus scrape the exporter's HTTP /metrics?
up{job="legacy-exporter"} == 0

# Does the exporter still return /metrics while failing to read the source API?
demo_legacy_source_up{job="legacy-exporter"} == 0

# Did the entire exporter job disappear from the target list?
absent(up{job="legacy-exporter"})
```

If there is no source metric yet, do not infer backend health from `up=1`. Add or locate a dedicated health metric from the exporter in use, and check backend logs as well.

## 8. Designing Sound Metrics in an Exporter

An exporter must translate **semantics**, not merely rename JSON fields. Subtle mistakes in units, counter resets, or measurement timing can yield syntactically valid PromQL with wrong meanings.

| Source data | Appropriate metric | Query/meaning |
| --- | --- | --- |
| Total requests since process start | Counter `*_total` | `rate(...[5m])` if truly monotonic with clear resets |
| Currently open connections | Gauge | Threshold comparison, `avg_over_time` |
| Current queue depth | Gauge | Can go up or down |
| Per-request duration with distribution | Histogram | `histogram_quantile` over buckets |
| Timestamp of last event | Gauge `*_timestamp_seconds` | `time() - metric` if source updates it properly |
| Whether source query succeeded | Gauge 0/1 | Checked separately from exporter `up` |

### 8.1. Do Not Turn Precomputed Numbers into a Counter If They Can Decrease

A value like "jobs processed in a 5-minute window" moves up and down; it is **not a cumulative Counter**. An API returning "total completed" that resets inconsistently or queries across multiple nodes can also cause phantom resets. Only declare type Counter if source semantics satisfy the rules; when uncertain, document the limitations and choose the appropriate measurement approach.

### 8.2. Normalize Units, Names, and Labels

- Use base units: seconds, bytes, ratios; do not mix milliseconds and seconds in the same metric.
- Names typically use `snake_case`, suffixes `_seconds`/`_bytes` when unitized, and `_total` for Counters; include the subsystem in the name, e.g., `legacy_queue_depth`.
- Write `HELP` text so operators know the **source quantity**, version, or conversion rules.
- Labels should be bounded, stable, and useful—such as `service`, `role`, or `pool`—avoiding user IDs, request IDs, session IDs, or unnormalized paths.
- For classic histograms, `_bucket{le="..."}` buckets must be consistent and include `+Inf`. Do not fabricate a histogram from an average value when distribution data is unavailable.

### 8.3. Collectors Should Build Measurements from the Current Snapshot

According to Prometheus exporter-writing guidelines, a custom collector should **create new metric families on each collect/scrape** rather than mutating a persistent set of labeled Gauges in memory across scrapes. Two reasons:

1. Concurrent scrapes can race if global state is updated without synchronization.
2. If a source object disappears while an old Gauge child remains in the registry, the exporter may continue emitting data for a nonexistent object.

Direct instrumentation in an application is different: Counters/Gauges are created once and updated right when business logic runs. In an exporter, each collect call should read the **current source snapshot** and generate the corresponding series. Internal metrics of the exporter itself (such as HTTP error counts of the exporter) can be directly instrumented.

### 8.4. Missing Data Is Not Equal to Zero

If the source API fails, do not automatically emit:

```text
legacy_queue_depth 0
```

because doing so turns "unknown queue depth" into "the queue is empty." Instead:

- Emit the source health metric as `0` when collection fails.
- Do not emit stale queue values as fresh data if they are no longer trustworthy, or expose staleness explicitly.
- When the backend recovers, emit only measurements observed in the successful fetch.

In Prometheus, a time series no longer emitted by an exporter becomes **stale**; historical samples remain until retention expires. Alerts must distinguish `up=0`, source failure, and missing entire series.

## 9. Lab: Building an Exporter Reading a Legacy Application's Stats API

This hands-on lab lets you see both the benefits and limitations of an exporter. We set up **two HTTP servers** running on a local machine:

- **Legacy service** on port `8181`, exposing only `GET /stats` returning JSON, without `/metrics`.
- **Exporter** on port `9181`, which calls the legacy service's `/stats` whenever Prometheus scrapes `/metrics` and converts measurements to Prometheus exposition format.

```mermaid
flowchart LR
    L["Legacy service<br/>127.0.0.1:8181/stats<br/>JSON"] -->|"GET on collect"| X["Custom exporter<br/>127.0.0.1:9181/metrics"]
    P["Prometheus<br/>scrape_interval: 10s"] -->|"GET /metrics"| X
    X -->|"HELP / TYPE / samples"| P
    P --> T[("TSDB")]
    T --> G["PromQL / Grafana"]
```

The lab uses **Python 3.9+** with the `prometheus-client` library. The servers listen on **`127.0.0.1`** for local testing. Do not expose the example source verbatim on a public network: `/stats` has no authentication.

### 9.1. Create the Source Service Without Prometheus Support

Create `legacy_app.py`:

```python
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

started = time.monotonic()


class LegacyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/stats":
            self.send_error(404, "Not found")
            return

        elapsed = int(time.monotonic() - started)
        # Simulate queue changing over time.
        queue_depth = (elapsed // 8) % 6

        body = json.dumps({
            "queue_depth": queue_depth,
            "processed_jobs_total": elapsed // 2,
        }).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8181), LegacyHandler)
    print("Legacy API: http://127.0.0.1:8181/stats")
    server.serve_forever()
```

Run it:

```bash
python legacy_app.py
```

In another terminal, verify:

```bash
curl -i http://127.0.0.1:8181/stats
```

The output has a body like:

```json
{
  "queue_depth": 2,
  "processed_jobs_total": 17
}
```

The values are illustrative and change over uptime. This service has no `GET /metrics`, so Prometheus cannot directly scrape it via the exposition protocol without modifying the source code or adding an adapter.

### 9.2. Create a Custom Exporter Using a Per-Scrape Collector

Install the Python client library:

```bash
python -m pip install prometheus-client
```

Create `legacy_exporter.py`:

```python
import json
import math
import time
from urllib.request import urlopen

from prometheus_client import REGISTRY, start_http_server
from prometheus_client.core import GaugeMetricFamily

SOURCE_URL = "http://127.0.0.1:8181/stats"
SERVICE = "legacy-checkout"


class LegacyCollector:
    def describe(self):
        # Declare the metric families that the exporter may emit.
        yield GaugeMetricFamily(
            "demo_legacy_source_up",
            "Whether the legacy stats API was readable (1 or 0).",
            labels=["service"],
        )
        yield GaugeMetricFamily(
            "demo_legacy_queue_depth",
            "Current jobs waiting in the legacy queue.",
            labels=["service"],
        )
        yield GaugeMetricFamily(
            "demo_legacy_fetch_duration_seconds",
            "Time spent fetching legacy stats during this scrape.",
            labels=["service"],
        )

    def collect(self):
        started = time.monotonic()
        source_ok = 0
        depth = None

        try:
            with urlopen(SOURCE_URL, timeout=2) as response:
                if response.status != 200:
                    raise ValueError("upstream HTTP status not 200")
                data = json.loads(response.read(65536).decode("utf-8"))

            value = data["queue_depth"]
            # Reject booleans, NaN, negative values, or strings.
            if type(value) not in (int, float):
                raise ValueError("queue_depth must be numeric")
            if not math.isfinite(value) or value < 0:
                raise ValueError("queue_depth invalid")

            depth = float(value)
            source_ok = 1
        except Exception as exc:
            # Lab: print errors to terminal; in production use a logger.
            print(f"Failed to read legacy API: {exc}", flush=True)

        source = GaugeMetricFamily(
            "demo_legacy_source_up",
            "Whether the legacy stats API was readable (1 or 0).",
            labels=["service"],
        )
        source.add_metric([SERVICE], source_ok)
        yield source

        elapsed = GaugeMetricFamily(
            "demo_legacy_fetch_duration_seconds",
            "Time spent fetching legacy stats during this scrape.",
            labels=["service"],
        )
        elapsed.add_metric([SERVICE], time.monotonic() - started)
        yield elapsed

        # Only emit queue_depth when valid data was just fetched.
        if source_ok:
            queue = GaugeMetricFamily(
                "demo_legacy_queue_depth",
                "Current jobs waiting in the legacy queue.",
                labels=["service"],
            )
            queue.add_metric([SERVICE], depth)
            yield queue


if __name__ == "__main__":
    REGISTRY.register(LegacyCollector())
    start_http_server(9181, addr="127.0.0.1")
    print("Exporter: http://127.0.0.1:9181/metrics")
    while True:
        time.sleep(60)
```

**Why does this example use `GaugeMetricFamily` inside `collect()`?**

1. The collector is invoked when the client library renders exposition for `/metrics`. On each collect, it reads the **current state** from the source API.
2. Fresh metric families are constructed per collect. It does not mutate a cached Gauge persisting across scrapes, so when the source no longer yields a valid value, the `demo_legacy_queue_depth` series is not re-emitted as fresh data.
3. A failed source response sets `demo_legacy_source_up=0` and **does not emit** queue depth; missing data is not turned into a queue depth of 0.
4. Duration is computed with `time.monotonic()` for that fetch call, reflecting exporter-side collection cost.
5. `describe()` declares metric families to the registry without making an upstream request when registering the collector.

This is a minimal example. Catching broad `Exception` lets the lab still return the health metric when the API fails; production code should classify network, authentication, parsing, and programming errors for specific logging and alerting. If the source returns multiple objects, generate metrics inside `collect()` for **only the objects currently present in the snapshot**, avoiding leftover label children that have disappeared.

**Note on Counter:** The JSON API also includes `processed_jobs_total` to illustrate a cumulative count. The lab intentionally exposes only queue depth and health Gauges, because before exposing a Counter you must verify that the source counter is truly monotonic over its lifecycle, how it resets after restarts, and which labels distinguish instances. Never rename an arbitrary statistic to `_total` without verifying its semantics.

### 9.3. Run the Exporter and Inspect Exposition

Open a second terminal to run the exporter (keeping the legacy service running):

```bash
python legacy_exporter.py
```

In a third terminal:

```bash
curl -i http://127.0.0.1:9181/metrics
```

In the response body, look for:

```text
# HELP demo_legacy_source_up Whether the legacy stats API was readable (1 or 0).
# TYPE demo_legacy_source_up gauge
demo_legacy_source_up{service="legacy-checkout"} 1.0

# HELP demo_legacy_queue_depth Current jobs waiting in the legacy queue.
# TYPE demo_legacy_queue_depth gauge
demo_legacy_queue_depth{service="legacy-checkout"} 2.0
```

Values and line ordering are illustrative; the client library also emits other internal metrics, such as process or GC metrics depending on version/configuration. A `/metrics` request causes the exporter to read `/stats`; if the source API fails, the source health metric must report 0.

If `promtool` is available in your lab environment:

```bash
curl -fsS http://127.0.0.1:9181/metrics | promtool check metrics
```

This checks formatting and several metric conventions. Even when the command passes, you must still verify business logic and actual source state.

## 10. Configuring Prometheus to Scrape the Custom Exporter

Suppose Prometheus runs on the **same host** as the two Python programs, using a minimal configuration:

```yaml
global:
  scrape_interval: 10s
  scrape_timeout: 5s
  evaluation_interval: 30s

scrape_configs:
  - job_name: legacy-exporter
    metrics_path: /metrics
    static_configs:
      - targets: ["127.0.0.1:9181"]
        labels:
          env: lab
```

If Prometheus already has `scrape_configs`, only append the new job to the existing list; do not redeclare the root key. After validating with `promtool check config prometheus.yml`, start or reload the configuration using your lab procedure.

If Prometheus runs **in Docker**, `127.0.0.1:9181` in the config is the **container's** loopback, not the host's loopback where the Python exporter is running. Choose an appropriate topology: place the services on the same container network, use service DNS or a supported host gateway, and update the target address. Do not expose an unauthenticated exporter on all host interfaces just to resolve a connection error.

### 10.1. Queries to Try

In the Prometheus UI or API:

```promql
# Can Prometheus get a /metrics response from the exporter?
up{job="legacy-exporter"}

# Can the exporter read the legacy API?
demo_legacy_source_up{job="legacy-exporter"}

# Current queue depth measured from the source?
demo_legacy_queue_depth{job="legacy-exporter"}

# How long did reading the source API take on the last collect?
demo_legacy_fetch_duration_seconds{job="legacy-exporter"}

# Average queue depth over 5 minutes from real samples.
avg_over_time(demo_legacy_queue_depth{job="legacy-exporter"}[5m])
```

Do not use `rate()` on `demo_legacy_queue_depth`, as it is a **Gauge that can go up or down**. If a valid source Counter is present, use `rate(counter[5m])` with a window containing enough samples.

### 10.2. Stop Only the Legacy Service to Observe "Exporter Alive, Source Dead"

Keep the exporter on port 9181 running, then stop `legacy_app.py` with `Ctrl+C`. Run GET again:

```bash
curl -i http://127.0.0.1:9181/metrics
```

The exporter still returns a valid HTTP response; the health metric reports:

```text
demo_legacy_source_up{service="legacy-checkout"} 0.0
```

The `demo_legacy_queue_depth` line is no longer emitted after the failed fetch. After subsequent scrapes, Prometheus reports:

| Query | Expected result | What it proves |
| --- | --- | --- |
| `up{job="legacy-exporter"}` | `1` | Prometheus still scrapes the exporter successfully |
| `demo_legacy_source_up` | `0` | Exporter cannot access source data |
| `demo_legacy_queue_depth` instant | No current series after staleness | No reliable fresh queue value |
| `avg_over_time(demo_legacy_queue_depth[5m])` | May still return historical values within the window | Old data still exists in TSDB |

**Do not replace missing queue depth samples with zero in Grafana**, as that hides source data failures.

Restart `legacy_app.py`; source health returns to 1 and queue depth reappears. Next, try stopping the exporter itself: Prometheus will fail to scrape `/metrics` and `up{job="legacy-exporter"}=0` while the target remains configured.

### 10.3. Illustrative Alerting Rules

You can declare:

```yaml
groups:
  - name: legacy-exporter-alerts
    interval: 30s
    rules:
      - alert: LegacyExporterUnavailable
        expr: up{job="legacy-exporter"} == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Cannot scrape legacy exporter"

      - alert: LegacySourceUnavailable
        expr: demo_legacy_source_up{job="legacy-exporter"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Exporter cannot read legacy source"

      - alert: LegacyExporterMissing
        expr: absent(up{job="legacy-exporter"})
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "No legacy exporter targets left in job"
```

This example separates three distinct failure modes: exporter cannot be scraped, exporter fails to read the backend, and the entire `up` series for the job disappears. `absent` is only appropriate if business requirements dictate that the job **must always have at least one target**. With multiple instances, an inventory mechanism is needed to check which target disappeared; `absent(up{job=...})` only detects loss of the entire job.

A valid rule does not mean notifications are already being delivered: actual delivery also requires configuring Alertmanager, receivers, and routing. `for` is evaluated on the rule schedule, so firing state does not occur at the exact instant a failure begins.

## 11. Multi-Target Pattern with Blackbox Exporter

The exporter in the lab above is tied to **a specific API source**. Blackbox Exporter uses a different model: Prometheus passes the URL to check as a parameter; the exporter runs an HTTP/TCP/DNS/ICMP probe and returns the result.

Illustrative configuration example for a Blackbox Exporter service already running and reachable at hostname `blackbox-exporter:9115`:

```yaml
scrape_configs:
  - job_name: blackbox-http
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://example.org/
          - https://status.example.org/health
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter:9115

  - job_name: blackbox-self
    metrics_path: /metrics
    static_configs:
      - targets: ["blackbox-exporter:9115"]
```

**Understanding the request path correctly:**

1. The `targets` in job `blackbox-http` are the **destination URLs to probe**.
2. The first rule copies this URL to `__param_target`, causing it to be sent as the query parameter `target=...`.
3. The next rule copies the URL to the `instance` label so graphs display the actual URL being checked.
4. The final rule rewrites `__address__` to the **actual Blackbox Exporter address**; Prometheus calls `/probe` on the exporter rather than calling the destination URL as a metrics scrape endpoint.
5. The `blackbox-self` job scrapes `/metrics` normally to monitor the health of **the exporter itself**.

A post-relabeling request looks like:

```text
GET http://blackbox-exporter:9115/probe?module=http_2xx&target=https%3A%2F%2Fexample.org%2F
```

This is an illustrative URL scheme with the target URL-encoded. Whether the `blackbox-exporter` hostname resolves depends on actual Docker/DNS networking, and probe modules must exist in the Blackbox Exporter configuration.

Queries:

```promql
# Can Prometheus scrape /probe on the exporter?
up{job="blackbox-http"}

# Did the HTTP probe to the target URL succeed?
probe_success{job="blackbox-http"}

# Probe duration for the target.
probe_duration_seconds{job="blackbox-http"}

# Self metrics of Blackbox Exporter.
up{job="blackbox-self"}
```

**Distinguishing `up` from `probe_success`:** `up=1` only indicates Prometheus received a valid metrics response from `/probe`. A target endpoint returning 503 or timing out can still produce `probe_success=0` **while `up=1`**. If Blackbox Exporter itself is unreachable, `up=0`.

Keep the probed URL list controlled; avoid letting users submit arbitrary URLs passed directly into `__param_target` when the exporter can reach sensitive networks.

## 12. Deployment, Networking, Access Control, and Lifecycle

### 12.1. Where to Run the Exporter

Generally, an exporter reading internal state from a database or host should run **close to the source system**, reducing network hops and avoiding a central exporter becoming a single point of failure. However, multi-target exporters like Blackbox/SNMP can run centrally when the primary goal is probing from a specific network vantage point.

| Placement pattern | Strengths | Limitations |
| --- | --- | --- |
| Exporter alongside each instance | Clear ownership, easy source correlation, low latency, limits remote permissions | Many processes/containers to operate |
| Sidecar exporter in Pod | Shares lifecycle and address with the application | Consumes Pod resources; requires careful permissions and liveness config |
| Central multi-target exporter | Fewer exporter instances; well-suited for blackbox/SNMP | Concentrates credentials, fan-out risk, load, and failure blast radius |
| Host-level exporter | Fits Node Exporter or OS metrics | Needs host read access and accurate authorization mechanisms |

On Kubernetes, a sidecar can sit in the same Pod, though it is not mandatory; an exporter can also be a DaemonSet (per host) or a Deployment (multi-target). Choose based on the measured target and least-privilege principles.

### 12.2. HTTP Security and Source Credentials

Exporters often hold credentials to access databases, JMX, SNMP, management APIs, or internal services. Security risks include:

- `/metrics` may expose database names, hostnames, internal labels, or sensitive business information.
- The exporter is given an admin account instead of read-only statistics permissions.
- The metrics endpoint is exposed to the public Internet without TLS/auth or network policy.
- A multi-target exporter accepts URLs controlled by untrusted users, potentially probing out-of-scope addresses.
- Tokens/DSNs appear in command-line arguments, logs, dashboards, or label values.
- Expensive source queries can overload the backend if scraped too frequently.

Appropriate safeguards: create read-only credentials, keep secrets out of Git, restrict network ingress to `/metrics` and egress from the exporter, use HTTPS/auth or a reverse proxy when needed, define target allowlists, and review labels before emission. **Never embed passwords or secret-bearing URIs in labels**: Prometheus may store and distribute series via APIs, federation, Grafana, or remote write.

### 12.3. Monitoring Resources and Collection Execution

Prometheus provides basic scrape metrics:

```promql
up{job="legacy-exporter"}
scrape_duration_seconds{job="legacy-exporter"}
scrape_samples_scraped{job="legacy-exporter"}
scrape_samples_post_metric_relabeling{job="legacy-exporter"}
```

Exporter-specific metrics may also exist, such as collector duration, collector success, or errors. Metric names vary across Node Exporter, database exporters, and custom exporters; inspect the `/metrics` body before designing alerts.

If `scrape_duration_seconds` approaches `scrape_timeout`, timeouts are at risk. For exporters reading upstream APIs on demand, set the source query timeout **lower than the total scrape timeout** and leave headroom for metric serialization and network transfer.

## 13. Performance, Scrape Cadence, and TSDB Cost

Each Prometheus scrape of an exporter can trigger multiple queries against the source system. Decreasing scrape interval from 30s to 10s can roughly triple API read frequency (when collectors query on every scrape) while increasing samples written to TSDB.

| Parameter | Primary impact |
| --- | --- |
| `scrape_interval` | HTTP scrape frequency; can equal backend read frequency for on-demand collectors |
| `scrape_timeout` | Upper bound for a single scrape |
| Enabled collectors | Number of sources, APIs, and queries executed per collect |
| Samples per scrape | Ingestion, WAL, TSDB head memory, query size |
| Labels / label value sets | Cardinality and stability of series identity |
| PromQL rule duration | Ability of recording/alerting rules to keep up with `evaluation_interval` |
| Dashboard refresh interval | Frequency of querying TSDB; does not make the exporter source update faster between scrapes |

For example, an exporter emitting 400 metric families with 50 label combinations each can produce up to **20,000 series**. If you add a `user_id` label with 100,000 values, series count can far exceed RAM/storage budgets even though the source API payload is tiny.

### 13.1. Do Not Emit Per-Request Varying Labels

An exporter reads JSON:

```json
{
  "request_id": "req-423a",
  "queue_depth": 5
}
```

Do not turn this into:

```text
legacy_queue_depth{request_id="req-423a"} 5
```

Every scrape could generate a new series. Emit measurements with stable labels (if needed) and keep request IDs in logs or tracing.

### 13.2. Avoid Overly Heavy Source Queries

If an exporter executes `SELECT COUNT(*)` on a multi-billion-row table every 5-second scrape, it can place more load on the database than the monitoring value justifies. Prefer stats APIs or existing counters, select collectors carefully, measure actual latency, and cap expensive queries.

If caching is truly needed, design it explicitly:

- On what schedule does the cache refresh, and how stale can it get?
- When refresh fails, are stale metrics retained or dropped?
- Is `last_success_timestamp_seconds`/source health emitted so PromQL knows the data is stale?
- When a source object disappears, do the metric family and corresponding labels stop being emitted?
- Can it handle concurrent scrapes without duplicating upstream queries?

Avoid the anti-pattern of "storing stale values indefinitely and re-emitting them on every scrape," which produces **fresh-looking timestamps with old data**.

## 14. How Exporters Differ from Pushgateway and OpenTelemetry Collector

### Exporter vs. Pushgateway

An **exporter** is typically scraped by Prometheus to retrieve live state from a running application or system; data is fetched from the running target or upstream API at scrape time.

**Pushgateway** is a component to which certain **short-lived batch jobs** push metrics for Prometheus to scrape later. It is not itself an exporter for a database or OS; pushed metrics **persist** after the job finishes and require proper lifecycle/cleanup management. Do not use Pushgateway as a default replacement for long-lived services, as you lose instance health semantics.

### Exporter vs. OpenTelemetry Collector

OpenTelemetry Collector is a telemetry pipeline that receives, processes, and exports signals, capable of ingesting metrics from many sources and supporting OpenTelemetry formats/exporters. It is not synonymous with a **Prometheus exporter dedicated to pulling stats from a system lacking native metrics**. In deployments using OpenTelemetry Collector, it can sometimes still convert or expose Prometheus metrics; inspect the actual receive/convert/export model and pipeline ownership.

### Exporter vs. Recording Rules

Exporters **produce input data** by querying a source; recording rules **compute over data already stored in TSDB** using PromQL. If a measurement is missing at the source, a recording rule cannot accurately reconstruct event history from unrelated aggregated values.

## 15. Troubleshooting Exporters by Symptom

| Symptom | Common causes | Checks/remediation |
| --- | --- | --- |
| `up=0` for exporter | Exporter down, wrong port, TLS/auth/network, invalid response, timeout | Targets page, `scrapeUrl`, `lastError`, curl `/metrics` from Prometheus network |
| `up=1` but application metrics missing | Backend API error, collector skipped metric, renamed metric/labels, or relabel drop | Check `/metrics`, inspect exporter logs, query raw metric |
| `up=1`, `source_up=0` | Exporter alive but cannot read backend | Check connection/credentials/API permissions, backend health |
| Value frozen for too long | Backend truly unchanged or exporter serving stale cache | Check freshness metric, sample/source timestamps, cache policy |
| Sudden Counter drop | Backend restart/reset, wrong aggregation, or label change | Check source uptime, series identity, `rate` behavior |
| `rate` returns empty | Counter has too few samples, metric never emitted, window too short | Compare scrape interval, `count_over_time`, metric name |
| Dashboard shows "No data" after exporter upgrade | Metric/label names changed, collector no longer supported | Diff old/new exposition, release notes, rules |
| Scrape times out after enabling new collector | Collector runs heavy API/SQL queries | Measure `scrape_duration_seconds`, exporter collector duration, disable heavy collector |
| TSDB series spike | Dynamic label added or collector emits too many objects | Check `prometheus_tsdb_head_series`, sample counts, label cardinality |
| All exporter targets disappear | Service discovery/relabeling dropped them, job removed from config | Check Service Discovery/Targets, inspect `absent(up{job="..."})` |
| Blackbox probe fails while `up=1` | Exporter alive, probe destination failing | Check `probe_success`, `probe_http_status_code`, logs, and module |
| Exporter works on host but Docker Prometheus cannot scrape it | Misused `127.0.0.1` across network namespaces | Check hostname/IP reachable from the Prometheus container |
| Node Exporter returns fewer metrics than expected | Collector disabled, insufficient host read permissions, or container namespace isolation | Check flags, host mounts, logs, and collector-specific metrics |

### Runbook Sequence

1. **Identify the right question:** exporter down, upstream down, or metric missing? These are distinct scenarios.
2. **Inspect the target in Prometheus:** job, instance, scrape URL, labels, and `lastError`. If the target is absent, check discovery/relabeling first.
3. **Access `/metrics` from Prometheus's network:** verify HTTP status, `Content-Type`, HELP/TYPE, samples, and actually emitted labels.
4. **Check the source:** is API/SQL/SNMP reachable from the exporter? Are there timeouts, auth, permissions, version differences, or JSON schema changes?
5. **Check collectors and cache:** disabled collectors, conversion errors, stale values, mismatched timeouts?
6. **Check metric conventions:** Counter/Gauge kind, units, histogram buckets, names, and label sets; run `promtool check metrics` where applicable.
7. **Check PromQL/Grafana:** query the raw metric name; then inspect recording rules, label matching, and `rate` windows.
8. **Check load:** scrape duration, sample counts, TSDB series, API latency, and rule evaluation runtime.

## 16. Case Study Exercises: Choosing the Right Measurement Approach

### Scenario A — New Checkout Service

The team owns the checkout service source code and wants to measure request count, `PAYMENT_DECLINED` business errors, and latency of each step calling the payment gateway.

**Choice:** direct instrumentation in handlers/middleware or business layers. Use Counters/Histograms with bounded labels such as `route`, `result`; measure timing directly at the point of occurrence. An exporter calling only `/health` cannot reconstruct individual request history.

### Scenario B — Database Whose Code Cannot Be Modified

The operations team wants to measure connections, replication lag, and database size from existing statistics.

**Choice:** a maintained exporter supporting the database version; grant read-only stats permissions, restrict heavy queries, verify metric types/units, and monitor backend health and exporter health separately.

### Scenario C — Checking an Endpoint from Outside

SRE needs to verify whether a public URL returns HTTP 2xx and measure connection timings.

**Choice:** Blackbox Exporter with an appropriate probe module. Combine with the service's direct instrumentation metrics to distinguish external network path failures from internal backend failures. `probe_success` describes the probe, not the application's internal HTTP error rate.

### Scenario D — Batch Job Running 20 Seconds Daily

The batch job cannot be scraped reliably during execution because it is shorter than the scrape interval and has no long-lived process.

**Choice:** evaluate Pushgateway using the batch-job pattern or job-status metrics at the scheduler; do not build an exporter polling an exited process expecting historical metrics. Monitor last run time, outcome, and cleanup.

### Scenario E — Legacy API Exposing Only Queue Depth

An older service exposes `/stats` without a metrics endpoint; the program cannot be changed in this release cycle.

**Choice:** custom exporter reading JSON, exposing a queue depth Gauge and a source health metric. That is the exact model of the lab above. When code changes become possible, consider direct instrumentation for latency/business Counters at the source.

### Self-Check Questions

1. How does an exporter differ in responsibility from the Prometheus server and TSDB?
2. If `up{job="db-exporter"}=1`, does that guarantee the database is always healthy?
3. To measure p95 latency of an internal function not exposed in the stats API, can an exporter reliably measure it?
4. Why should a custom collector create metric families on each `collect()` instead of updating old child labels?
5. In Blackbox Exporter, how do `up` and `probe_success` differ?
6. An API returns pending job count dropping from 7 to 2: should this be a Counter or a Gauge?
7. When the backend API fails, why should you not emit queue depth as 0?
8. If an exporter puts 10,000 customer IDs into labels, what is the consequence?
9. Changing `scrape_interval` from 30s to 10s can affect upstream source load in what way?
10. When a service already exposes a valid `/metrics` endpoint, is adding an intermediate exporter required?

**Guided answers:** (1) exporter converts source telemetry into exposition, Prometheus scrapes and stores history; (2) no, source health must be checked; (3) no, unless appropriate event data is available; (4) avoids races and avoids retaining disappeared series; (5) exporter scrape health vs. target probe outcome; (6) Gauge; (7) missing data is not 0; (8) cardinality explosion; (9) can roughly triple upstream query frequency; (10) no, scrape directly first.

## 17. Checklist for Deploying a Reliable Exporter

- [ ] Identified required metrics and code access; chose direct instrumentation if internal business events are required.
- [ ] For existing exporters, vetted version compatibility, maintenance, access permissions, and metric naming.
- [ ] Every metric has accurate Counter/Gauge/Histogram semantics, complete HELP/TYPE, and standard units.
- [ ] Source failures are not emitted as 0 or stale cached values without a freshness signal.
- [ ] Backend/source health metric exists independently of Prometheus scrape `up`.
- [ ] Collector is built around the current snapshot; does not retain label children for disappeared objects.
- [ ] No labels contain user IDs, request IDs, or unbounded dynamic fields causing high cardinality.
- [ ] `scrape_interval`, `scrape_timeout`, and upstream query timeout fit API cost.
- [ ] Network restrictions, authentication, TLS, and read-only accounts are in place; no secrets in labels.
- [ ] Verified `/metrics` endpoint, ran `promtool check metrics` where appropriate, checked Targets and PromQL.
- [ ] Recording/alerting rules separately handle exporter down, source down, and missing target.
- [ ] Checked ingest volume, TSDB series, scrape duration, and source load before/after deployment.
- [ ] For multi-target exporters, verified `__param_target`, `instance`, `__address__`, and probe destination restrictions.
- [ ] For containerized Node Exporter, verified metrics reflect the intended host/namespace.
- [ ] Grafana clearly renders **No data/Unknown** instead of silently filling zeros on source loss.

## References

- [Prometheus — Exporters and integrations](https://prometheus.io/docs/instrumenting/exporters/): exporters for third-party systems and software with native metrics endpoints.
- [Prometheus — Writing exporters](https://prometheus.io/docs/instrumenting/writing_exporters/): guidance on collector design, naming, labels, scrape health, and deployment.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/): metrics for HTTP, backends, batch jobs, and service types.
- [Prometheus — Client libraries](https://prometheus.io/docs/instrumenting/clientlibs/): language-specific libraries for direct instrumentation.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): metric names, units, and cardinality.
- [Prometheus — Understanding the multi-target exporter pattern](https://prometheus.io/docs/guides/multi-target-exporter/): Blackbox Exporter, `__param_target`, `__address__`, and relabeling.
- [Prometheus — Monitoring Linux host metrics with Node Exporter](https://prometheus.io/docs/guides/node-exporter/): deploying and using Node Exporter.
- [Node Exporter — README](https://github.com/prometheus/node_exporter): namespace limitations in containers and collectors.
- [Prometheus — When to use the Pushgateway](https://prometheus.io/docs/practices/pushing/): using Pushgateway for batch jobs and its limitations.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape configs, relabeling, authentication, and timeouts.