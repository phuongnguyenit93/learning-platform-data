# Timeouts, HTTP Errors, Malformed Data, and Failed Scrapes

A service may continue handling requests normally while Prometheus's **Status → Targets** page shows **DOWN**. In another case, testing with <code>curl</code> returns HTTP 200 and a page with content, yet Prometheus still reports an error. Or a target does not appear in the list at all, and querying <code>up</code> returns **no data** instead of 0. Those three symptoms can stem from very different root causes: timeouts, unsuitable HTTP status codes, unparseable metrics payloads, or targets dropped from service discovery.

In the **Scraping** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson focuses on the **scrape** pipeline from target selection, sending the HTTP request, and reading/decoding data to writing samples into the TSDB. Accurate error classification helps build reliable labels and alerting rules, prevents Grafana dashboards from dropping data, protects cardinality, and avoids confusing exporter failures with application failures.

After this lesson, you will be able to:

- Distinguish <code>scrape_interval</code> and <code>scrape_timeout</code>; understand that timeout measures **the budget for a single scrape**, not a PromQL query timeout.
- Recognize DNS/TCP/TLS errors, HTTP 4xx/5xx, redirects, wrong <code>metrics_path</code>, <code>Content-Type</code> errors, format errors, and ingestion limit errors.
- Properly read <code>up</code>, <code>scrape_duration_seconds</code>, sample counts, <code>Last Error</code>, and the <code>/api/v1/targets</code> API.
- Distinguish **scrape failures** (<code>up=0</code>) from **targets absent** from the scrape set (missing corresponding <code>up</code> series).
- Practice reproducing four failure types, follow a structured diagnostic workflow, and design alerts that do not mask missing data.

## 1. What Steps Does a Scrape Pass Through?

Prometheus actively fetches data from exporters/applications using the **pull** model. During a scrape, Prometheus must have a valid target, connect to the endpoint, receive an appropriate HTTP response, detect the protocol, parse samples, handle labels, and store data.

~~~mermaid
flowchart TD
    A["Service discovery / static target"] --> B["Target relabeling"]
    B --> C{"Is target kept?"}
    C -->|"No"| X["Not scraped; up series may be absent"]
    C -->|"Yes"| D["HTTP request within scrape_timeout"]
    D --> E{"Valid DNS/TCP/TLS + HTTP + body?"}
    E -->|"No"| F["Scrape failed: up = 0<br/>Check Last Error"]
    E -->|"Yes"| G["Parse protocol and validate samples"]
    G --> H{"Valid data/limits?"}
    H -->|"No"| F
    H -->|"Yes"| I["Metric relabeling + ingest TSDB<br/>up = 1"]
    I --> J["PromQL / Rules / Grafana"]
~~~

The diagram simplifies several internal steps. The key point to remember is that **fetching a URL is not enough to call a scrape successful**: the response must match a metrics format supported by Prometheus, satisfy limits, and be processed cleanly.

### Where Do Different Failure Types Happen?

| Stage | Typical symptoms | Observable evidence |
|---|---|---|
| Discovery and target relabeling | Target not visible | Service Discovery, Targets, <code>relabel_configs</code> config |
| Name resolution and connection | <code>no such host</code>, <code>connection refused</code> | Last Error, DNS, listener, firewall |
| Timeouts | <code>context deadline exceeded</code> | Last Error, <code>scrape_duration_seconds</code>, <code>scrape_timeout</code> |
| HTTP response | 404, 401/403, 500, redirect to login page | Last Error, response status/headers |
| Protocol and body | Missing <code>Content-Type</code>, wrong data type, invalid exposition line | Last Error, <code>curl -i</code>, <code>promtool check metrics</code> |
| Limit checks | Exceeded <code>sample_limit</code>, <code>body_size_limit</code>, <code>label_limit</code> | Last Error, sample counts, limit config |
| Post-scrape | <code>up=1</code> yet expected metric is missing | Exporter output, <code>metric_relabel_configs</code>, query labels |

Do not fix a parse error by opening a firewall; do not fix a timeout by renaming a metric. Identify **the first failing step in the pipeline**.

## 2. Scrape Interval and Scrape Timeout: Two Different Parameters

<code>scrape_interval</code> is how often Prometheus **schedules collection** for a target. <code>scrape_timeout</code> is the time limit allocated to **a single scrape**. Example:

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s
  evaluation_interval: 30s

scrape_configs:
  - job_name: api
    metrics_path: /metrics
    scheme: http
    static_configs:
      - targets: ["api:8080"]

  - job_name: slow-exporter
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets: ["slow-exporter:9100"]
~~~

In job <code>api</code>, Prometheus intends to sample every **15 seconds**; each attempt has at most **5 seconds**. Job <code>slow-exporter</code> overrides this to a **30-second** interval and **10-second** timeout. Global settings act as defaults when a job does not override them.

**Configuration constraint:** <code>scrape_timeout</code> **must not be greater than** <code>scrape_interval</code>. For instance, <code>scrape_interval: 5s</code> with <code>scrape_timeout: 10s</code> is an invalid configuration caught by <code>promtool check config</code> before reload.

### Illustrating a 15-Second Cycle

~~~text
Scheduled scrape time:       t=0s       t=15s      t=30s      t=45s
Scrape finished in:          0.12s      0.25s       5s!       0.14s
Status (if timeout=5s):       UP         UP        DOWN        UP
~~~

If an exporter blocks on a database for 8 seconds before returning metrics, Prometheus times out after roughly 5 seconds on that scrape. Bumping timeout to 10 seconds may reduce failures **yet does not fix a slow exporter**, while holding connections and scrape workers busy longer.

<code>evaluation_interval</code> controls the evaluation cadence of recording/alerting rules, **not** scrape timeouts. Similarly, Prometheus's <code>query.timeout</code> governs PromQL queries; it is not a fix for HTTP scrape timeouts.

### How Large Should Timeout Be?

There is no single value suited for every system. A practical workflow:

1. Observe normal and peak-load scrape durations via <code>scrape_duration_seconds</code>.
2. Determine collection latency SLOs and exporter criticality; for exporters purely reading in-memory counters, latency should normally stay low.
3. Leave sensible buffer for network/CPU jitter while ensuring <code>scrape_timeout</code> never exceeds <code>scrape_interval</code>.
4. Optimize slow exporters, trim metric volume, and avoid heavy I/O or synchronous database queries on the <code>/metrics</code> path.
5. After changes, check the <code>up</code> ratio, scrape duration distribution, and Prometheus's own resources.

**Raising timeout is a reliability and resource trade-off, not an "error-fix toggle."** For an exporter hanging indefinitely, a longer timeout only delays failure detection.

## 3. How Do Failed Scrapes Appear in <code>up</code>?

Prometheus automatically generates several per-target series:

~~~promql
up{job="api"}
scrape_duration_seconds{job="api"}
scrape_samples_scraped{job="api"}
scrape_samples_post_metric_relabeling{job="api"}
scrape_series_added{job="api"}
~~~

Core meanings:

| Metric | Description | Caution when reading |
|---|---|---|
| <code>up</code> | <code>1</code> if the latest scrape succeeded; <code>0</code> if it failed | Not synonymous with application business healthchecks |
| <code>scrape_duration_seconds</code> | Duration of a single scrape in seconds | Read alongside timeout; a fast scrape can still fail parsing |
| <code>scrape_samples_scraped</code> | Samples fetched from target before metric relabeling | Not the service's request count |
| <code>scrape_samples_post_metric_relabeling</code> | Samples remaining after metric relabeling | Can be much smaller due to filters |
| <code>scrape_series_added</code> | Approximate new series added in a scrape | Useful for watching churn, not total system series |

Example:

~~~text
up{job="api",instance="api-1:8080"} 1
up{job="api",instance="api-2:8080"} 0
~~~

This only states that Prometheus scraped API instance 1 cleanly and failed on instance 2 in the latest run. Instance 2 **might still serve application requests** on another path or port; conversely, instance 1 can have <code>up=1</code> while its business API returns 5xx errors.

### <code>up=0</code> Differs from Missing <code>up</code>

| Symptom | Common interpretation |
|---|---|
| <code>up{job="api",instance="api-2:8080"} == 0</code> | Target is currently configured, latest scrape failed |
| Empty query result for target | Target absent from active set, dropped by relabeling, given different labels, newly added and not scraped yet, or series went stale |
| A business metric disappears from instant query | Exporter stopped emitting it, scrape failure made old samples stale, or query matches wrong labels |
| Range query still shows old samples | Time window still contains historical samples before the outage; **does not prove scrapes are currently succeeding** |

Prometheus applies staleness to time series when a series stops appearing or a scrape fails. Hence, after a scrape failure you can observe **<code>up=0</code> while business metrics vanish from instant queries**; in range charts, earlier points remain within the window. Never interpret missing data as a real value of 0.

When a target is **dropped in target relabeling**, Prometheus does not scrape it; there will be no active <code>up=0</code> series representing that dropped target. To diagnose it, inspect **Service Discovery** and relabeling rules, not only <code>up</code>.

## 4. Diagnostic Starting Point: Targets Page and HTTP API

In Prometheus, open **Status → Targets** (or <code>/targets</code> depending on UI version). For each target, inspect:

- **Endpoint / Scrape URL:** Which address, port, scheme, and path is Prometheus hitting?
- **State / Health:** Is the target currently UP or DOWN?
- **Last Scrape:** When did the latest scrape occur?
- **Last Scrape Duration:** How long did the scrape take?
- **Last Error:** Where exactly did the error occur?
- **Labels:** Post-relabeling label set; verify `job`, `environment`, and `instance` are right.

For machine-readable output, use the API:

~~~bash
curl -fsS 'http://localhost:9090/api/v1/targets?state=active'
~~~

The response contains <code>data.activeTargets</code>; each entry includes fields such as <code>labels</code>, <code>discoveredLabels</code>, <code>scrapeUrl</code>, <code>lastError</code>, <code>lastScrape</code>, <code>lastScrapeDuration</code>, <code>health</code>, and interval/timeout details if supported by the server. This shows **what Prometheus observes**, not what the operator's workstation observes.

Example with <code>jq</code> when available:

~~~bash
curl -fsS 'http://localhost:9090/api/v1/targets?state=active' |
  jq '.data.activeTargets[] | {
    job: .labels.job,
    instance: .labels.instance,
    health,
    scrapeUrl,
    lastError,
    lastScrapeDuration
  }'
~~~

If the API shows <code>http://localhost:9100/metrics</code> while Prometheus runs in a separate container from the exporter, check network namespaces and use a valid DNS service name or address reachable by **the Prometheus container**. Opening the URL on a laptop does not verify connectivity from inside a container.

**Trust Last Error over guesswork.** A target DOWN from DNS, HTTP 404, and parse failure all show <code>up=0</code>, yet their causes and fixes are completely different.

## 5. Error Group A — Timeouts

Typical error:

~~~text
Get "http://api:8080/metrics": context deadline exceeded
~~~

This message indicates the deadline for the scrape expired, potentially spanning DNS resolution, TCP connect, TLS handshake, waiting for headers, or reading the response body. Never automatically conclude "slow network" just from <code>deadline exceeded</code>; the exporter could also be slow computing metrics, CPU-starved, lock-contended, or returning a massive response.

### Causes to Distinguish

| Cause group | Example | How to verify |
|---|---|---|
| Slow exporter | <code>/metrics</code> waits on SQL queries, third-party APIs, or locks | Measure handler duration in exporter, profiler/logs, correlate timestamps |
| Unresponsive network | Traffic stalls at proxy, firewall, or gateway | Test TCP/HTTP from the same network namespace as Prometheus |
| Overload | Exporter/host CPU or RAM saturated, many concurrent scrapes | System metrics, CPU throttling, queues, target count |
| Oversized payload | Hundreds of thousands of series, exploding histograms/cardinality | Body size, <code>scrape_samples_scraped</code>, label counts |
| Too tight timeout | Normal scrapes sit near threshold during peak hours | Compare duration vs. timeout, inspect p95/p99 over long windows |

**Do not** set <code>scrape_timeout</code> to 30 seconds while <code>scrape_interval</code> remains 15 seconds; the config is invalid. Never bump timeout before checking which phase of the scrape is slow and how a longer timeout affects load.

### PromQL to Spot Near-Timeout Scrapes

With an illustrative <code>scrape_timeout: 5s</code>:

~~~promql
# Latest scrape duration for targets in job api.
scrape_duration_seconds{job="api"}

# Targets whose latest scrape duration exceeded 4 seconds
# (this value can also include failed scrapes).
scrape_duration_seconds{job="api"} > 4
~~~

If <code>extra_scrape_metrics: true</code> is enabled on supporting versions, Prometheus can also expose <code>scrape_timeout_seconds</code> to calculate a ratio:

~~~promql
# Meaningful only when scrape_timeout_seconds exists and is > 0.
scrape_duration_seconds{job="api"}
/
scrape_timeout_seconds{job="api"}
~~~

A ratio of 0.9 means the scrape is consuming ~90% of its budget. Still, duration near timeout is only a **clue**; <code>up</code> and `Last Error` tell you whether the scrape failed. Extended scrape metrics and how they are enabled can vary by version; verify against your running Prometheus config.

## 6. Error Group B — Unsuitable HTTP Status Codes

A target may complete a TCP connection cleanly yet fail because the HTTP response is not an acceptable metrics response.

| HTTP status / symptom | Common reason | Remediation |
|---|---|---|
| <code>404 Not Found</code> | Wrong <code>metrics_path</code>; app does not expose metrics | Check actual path, port, and ingress |
| <code>401 Unauthorized</code> | Missing or invalid credentials | Configure authentication securely |
| <code>403 Forbidden</code> | Valid identity lacking permissions, blocked by policy | Check authorization, mTLS, allowlists |
| <code>500 Internal Server Error</code> | Exporter/app crashed while generating payload | Read app logs, fix handler or dependencies |
| <code>502/503/504</code> | Reverse proxy/ingress/upstream unhealthy or timing out | Check upstream, proxy timeout, DNS, routing |
| <code>301/302</code> leading to HTML | Redirect to login page, homepage, or misconfigured HTTPS | Check <code>Location</code>, redirects, auth, and protocol |
| <code>200 OK</code> returning HTML | Endpoint serves a web page instead of exposition | Inspect response headers/body; fix path/proxy |

**Default configuration** sets <code>metrics_path: /metrics</code> and <code>scheme: http</code> unless overridden. Example where the exporter actually serves <code>/internal/prometheus</code>:

~~~yaml
scrape_configs:
  - job_name: app-metrics
    scheme: https
    metrics_path: /internal/prometheus
    scrape_interval: 15s
    scrape_timeout: 5s
    static_configs:
      - targets: ["api.internal.example:8443"]
~~~

This uses an illustrative internal domain, not a live endpoint. For HTTPS, configure TLS with a trusted certificate, and if authentication is required, add <code>authorization</code>/<code>basic_auth</code> or matching client settings. Do not disable certificate verification indiscriminately to silence scrape errors.

### Distinguishing Connection Errors from HTTP Status Codes

- <code>connection refused</code>: failed to establish a TCP connection to a listening port.
- <code>no such host</code>: DNS lookup failed from where Prometheus runs.
- <code>server returned HTTP status 404</code>: the HTTP server **did respond**; the issue is usually path/routing.
- <code>context deadline exceeded</code>: the overall scrape exceeded its timeout; exact layer is not yet isolated.

Proper classification prevents mistakes like "opening the entire firewall" for a 404 or "changing ports" when a bearer token is missing.

## 7. Error Group C — Invalid `Content-Type` and Exposition Format

An endpoint does not become an exporter merely by returning **HTTP 200**. Prometheus needs data in one of its supported **exposition protocols** with matching headers. For text payloads, syntax and types must also be valid.

### 7.1. Valid Prometheus Text Format Example

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; version=0.0.4

# HELP demo_jobs_total Total completed jobs.
# TYPE demo_jobs_total counter
demo_jobs_total{result="success"} 10
demo_jobs_total{result="failure"} 2
~~~

This is an **illustrative response**, not a full wire trace. Real text exposition places each sample on its own line with a trailing newline, usually paired with <code># HELP</code> and <code># TYPE</code>. The example contains two distinct series differentiated by the <code>result</code> label.

If an exporter emits this body while the web server sends <code>Content-Type: text/html</code>, Prometheus can reject the format even if the body looks like metrics to the naked eye.

### 7.2. Common Body Mistakes

~~~text
# ERROR: non-numeric value.
demo_jobs_total ten

# ERROR: label value lacks valid double quotes.
demo_jobs_total{result=success} 10

# ERROR: two samples with the exact same name and labels in one exposition.
demo_jobs_total{result="success"} 10
demo_jobs_total{result="success"} 11
~~~

These lines are **isolated examples for analysis**, never to be combined into a production exporter. Parsers and validators report syntax errors, duplicate series, or format violations. Histogram and Summary types must also preserve valid bucket/count/sum structure. Prefer official client libraries over hand-rolled string concatenation unless there is a specific need.

Some bugs are hard to spot just by glancing at the body: missing trailing newline at the end of the payload, invalid text encoding, out-of-order `HELP`/`TYPE`, duplicate labels, bad timestamps, or OpenMetrics text missing the <code># EOF</code> marker. Verify using standard client libraries and format checkers rather than skimming the first few lines.

### 7.3. Critical Change Starting in Prometheus 3.0

Per the official migration guide, starting in **Prometheus 3.0**, scrape targets must return a valid <code>Content-Type</code> header for the metrics format. Some Prometheus 2.x versions fell back to Prometheus text format by default when the header was missing or unrecognized; Prometheus 3.x **fails scrapes by default** in that case. Consequently, after upgrading Prometheus, custom exporters or reverse proxies stripping headers can suddenly flip to DOWN despite returning HTTP 200.

Preferred fixes:

1. Inspect actual response headers **along Prometheus's request path**.
2. Fix the exporter or reverse proxy to emit the right <code>Content-Type</code>, e.g., <code>text/plain; version=0.0.4</code> when the body is genuinely Prometheus text 0.0.4.
3. If an old exporter cannot be updated immediately, on supporting versions configure <code>fallback_scrape_protocol</code> **deliberately** for that job after verifying the body actually conforms to that format.
4. Re-check <code>up</code>, `Last Error`, and sample counts after rollout.

Compatibility example **strictly for a legacy exporter whose body is verified as text 0.0.4**:

~~~yaml
scrape_configs:
  - job_name: legacy-exporter
    scrape_interval: 30s
    scrape_timeout: 5s
    fallback_scrape_protocol: PrometheusText0.0.4
    static_configs:
      - targets: ["legacy-exporter:9100"]
~~~

<code>fallback_scrape_protocol</code> only handles missing/invalid/unrecognized <code>Content-Type</code> when selecting a parser; **it does not turn HTML, non-numeric values, or broken samples into valid metrics**. If the server returns a valid <code>Content-Type</code> yet the body violates that protocol, the bug remains in the exporter or proxy.

Prometheus and client libraries can negotiate between Prometheus text, OpenMetrics text, and protobuf depending on versions, features, and <code>scrape_protocols</code> config. Do not force an arbitrary protocol or attach a header claiming one format while returning another.

## 8. Error Group D — Exceeding Ingestion Guardrails

Beyond timeouts and parsers, Prometheus enforces **per-scrape limits** to protect the TSDB and cardinality. Configuration can include:

~~~yaml
scrape_configs:
  - job_name: api-limited
    scrape_interval: 30s
    scrape_timeout: 10s
    sample_limit: 20000
    body_size_limit: 10MB
    label_limit: 30
    static_configs:
      - targets: ["api:8080"]
~~~

Parameters:

| Limit | General meaning | When exceeded |
|---|---|---|
| <code>sample_limit</code> | Max samples accepted after metric relabeling | Entire scrape marked failed |
| <code>body_size_limit</code> | Max response body size **after decompression** | Scrape marked failed |
| <code>label_limit</code> | Max labels per sample after metric relabeling | Scrape marked failed |
| <code>label_name_length_limit</code> | Max label name length in bytes | Scrape marked failed on violation |
| <code>label_value_length_limit</code> | Max label value length in bytes | Scrape marked failed on violation |

By default, many of these limits are <code>0</code> (unlimited), though exact defaults depend on configuration and version. Limits are not tools to "clean up bad data"; when breached, <code>up</code> drops to 0 and dashboards lose data instead of trimming a few samples.

If an exporter suddenly emits dynamic labels like <code>request_id</code>, fix the instrumentation and bound cardinality at the source. Blindly raising <code>sample_limit</code> will not relieve memory, TSDB, or scrape-time pressure.

### Why Can <code>up=0</code> Occur Even With a Valid Response?

An HTTP 200 response with syntactically valid text metrics can still contain **too many samples** or labels breaching configured limits. Inspect `Last Error` and limit settings rather than checking HTTP status alone. If <code>scrape_samples_scraped</code> or <code>scrape_samples_post_metric_relabeling</code> shows unusual values, correlate against exporter releases and label changes.

## 9. Hands-On: Creating an Exporter Simulating Four Scrape Failure Modes

This lab runs only in a test environment; **never point production Prometheus at faulty test endpoints**. Assume Python 3.7+ runs on the same host as Prometheus and TCP port 8000 is free. If Prometheus runs in Docker, <code>localhost:8000</code> inside the container **is not** the host Python server: update `targets` to a reachable host DNS/IP and verify binding/firewalls.

### 9.1. Create a Simulated HTTP Server

Save the example below as <code>demo_exporter.py</code> **in your own lab directory**. Do not create this file inside the lesson module; it is purely a hands-on example for learners.

~~~python
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class DemoHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/slow":
            # Longer than scrape_timeout: 2s in Prometheus.
            time.sleep(4)
            payload = b"demo_requests_total 3\n"
            status = 200
            content_type = "text/plain; version=0.0.4"
        elif self.path == "/http500":
            payload = b"simulated exporter error\n"
            status = 500
            content_type = "text/plain; charset=utf-8"
        elif self.path == "/invalid":
            payload = b"demo_requests_total not_a_number\n"
            status = 200
            content_type = "text/plain; version=0.0.4"
        elif self.path == "/no-content-type":
            payload = b"demo_requests_total 3\n"
            status = 200
            content_type = None
        elif self.path == "/metrics":
            payload = (
                b"# HELP demo_requests_total Simulated total requests.\n"
                b"# TYPE demo_requests_total counter\n"
                b"demo_requests_total 3\n"
            )
            status = 200
            content_type = "text/plain; version=0.0.4"
        else:
            payload = b"not found\n"
            status = 404
            content_type = "text/plain; charset=utf-8"

        try:
            self.send_response(status)
            if content_type is not None:
                self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            # Prometheus may close the connection after timeout expires.
            pass


if __name__ == "__main__":
    # Bind only to loopback to avoid exposing the lab to external networks.
    ThreadingHTTPServer(("127.0.0.1", 8000), DemoHandler).serve_forever()
~~~

Run it:

~~~bash
python3 demo_exporter.py
~~~

On systems where Python is invoked as <code>python</code> instead of <code>python3</code>, use that command. The process runs continuously; stop it with Ctrl+C after the exercise. Since the server binds only to <code>127.0.0.1</code>, Prometheus in a **separate bridge container** cannot reach it solely via host gateway names; adjust networking appropriately for container labs instead of casually opening host interfaces.

Meaning of each path:

| Path | Illustrative response | Expected scrape result |
|---|---|---|
| <code>/metrics</code> | HTTP 200, valid text format | <code>up=1</code> |
| <code>/slow</code> | Responds after 4s, exceeding 2s timeout | <code>up=0</code>, timeout |
| <code>/http500</code> | HTTP 500 | <code>up=0</code>, HTTP status error |
| <code>/invalid</code> | HTTP 200, unparseable non-numeric text value | <code>up=0</code>, parse error |
| <code>/no-content-type</code> | HTTP 200, valid body but missing header | Prometheus 3.x fails by default unless fallback configured |
| <code>/missing</code> | HTTP 404 | <code>up=0</code>, path not found |

### 9.2. Configure Prometheus to Scrape Multiple Paths

To show each scenario as a separate job, the lab configuration can be:

~~~yaml
global:
  scrape_interval: 10s
  scrape_timeout: 2s

scrape_configs:
  - job_name: demo-ok
    metrics_path: /metrics
    static_configs:
      - targets: ["127.0.0.1:8000"]

  - job_name: demo-timeout
    metrics_path: /slow
    static_configs:
      - targets: ["127.0.0.1:8000"]

  - job_name: demo-http500
    metrics_path: /http500
    static_configs:
      - targets: ["127.0.0.1:8000"]

  - job_name: demo-invalid
    metrics_path: /invalid
    static_configs:
      - targets: ["127.0.0.1:8000"]

  - job_name: demo-content-type
    metrics_path: /no-content-type
    static_configs:
      - targets: ["127.0.0.1:8000"]

  - job_name: demo-http404
    metrics_path: /missing
    static_configs:
      - targets: ["127.0.0.1:8000"]
~~~

In the lab, these jobs share the same instance address yet have **distinct <code>job</code> labels**, so their series identities do not collide. Do not cram all faulty paths into one job expecting separate scrape statuses per path; each <code>scrape_config</code> has one default <code>metrics_path</code> for its targets (unless deliberately altered by relabeling).

Before reloading:

~~~bash
promtool check config prometheus.yml
~~~

Then reload using your environment's allowed mechanism, such as sending SIGHUP to the process or POSTing to <code>/-/reload</code> **only when** <code>--web.enable-lifecycle</code> is enabled. Do not expose this admin endpoint publicly just to run the lab.

### 9.3. Observe Results via PromQL and Targets

~~~promql
up{job=~"demo-.+"}
scrape_duration_seconds{job=~"demo-.+"}
scrape_samples_scraped{job=~"demo-.+"}
~~~

On Prometheus 3.x with defaults, expected results once scrapes execute:

~~~text
demo-ok            -> up = 1
demo-timeout       -> up = 0
demo-http500       -> up = 0
demo-invalid       -> up = 0
demo-content-type  -> up = 0 (without fallback configured)
demo-http404       -> up = 0
~~~

Compare **Last Error per job** to confirm why each failed. For <code>/slow</code>, measured duration sits near the 2-second limit. For <code>/invalid</code>, HTTP 200 still yields <code>up=0</code>. For <code>/no-content-type</code>, behavior depends on Prometheus version and fallback settings—exactly what must be verified during upgrades.

**Never run this lab on a Prometheus monitoring production**: intentionally creating failing targets generates alert noise and wastes scrape resources.

## 10. Testing Exporters with `curl` and `promtool`

### 10.1. Reading Status, Headers, and Payload

On the host running the lab Python server:

~~~bash
# Show HTTP status/headers and response body.
curl -i http://127.0.0.1:8000/metrics

# Observe status 500.
curl -i http://127.0.0.1:8000/http500

# Status 200 yet unparseable metrics payload.
curl -i http://127.0.0.1:8000/invalid

# Status 200 yet missing Content-Type.
curl -i http://127.0.0.1:8000/no-content-type

# Abort request after 2 seconds to simulate client-side timeout.
curl -v --max-time 2 http://127.0.0.1:8000/slow
~~~

**Note:** <code>curl</code> on a laptop tests from the laptop's perspective. If Prometheus runs in a container or Kubernetes, test from **the same network and DNS context as Prometheus**; scrape failures often stem from network namespaces, TLS, or policies invisible when running curl on the host.

On Windows PowerShell, <code>curl</code> may be aliased to another cmdlet; use <code>curl.exe</code> to invoke the actual curl binary.

### 10.2. Linting Prometheus Exposition

~~~bash
# Lint properly formatted metrics text.
curl -fsS http://127.0.0.1:8000/metrics | promtool check metrics

# Intentionally broken sample to compare parser/linter errors.
curl -fsS http://127.0.0.1:8000/invalid | promtool check metrics
~~~

<code>promtool check metrics</code> reads text exposition from **stdin** and validates/lints it. In many cases it catches syntax mistakes or warns on naming conventions. However, it **does not replace checking HTTP status, TLS, `Content-Type`, access permissions, and the negotiated protocol version**, because the pipe above strips HTTP headers. Passing on your machine does not guarantee Prometheus will scrape cleanly over production networks.

Exporters built with standard client libraries normally set body, `HELP`/`TYPE`, and `Content-Type` accurately; this is why client libraries are preferred over manual string assembly.

## 11. Ordered Diagnostics: A 10-Step Runbook

When an alert reports a target DOWN, proceed in order to avoid fixing the wrong layer:

1. **Identify the right Prometheus and job.** Query <code>up{job="..."}</code>; locate the exact <code>instance</code> and environment. Environments may have multiple Prometheus replicas or Grafana datasources.
2. **Does the target exist?** If absent from Targets, check loaded config, discovery, and <code>relabel_configs</code>. Never call it a timeout if the target is not even being scraped.
3. **Read Last Error, Last Scrape, Scrape URL, and duration.** Classify into DNS/TCP/TLS, timeout, HTTP, parse, or ingestion limits.
4. **Check network from Prometheus's side.** Service DNS, listener, port, proxy/ingress hop, firewall, network policy; distinguish host vs. container <code>localhost</code>.
5. **Verify the actual HTTP request.** Check scheme, path, status, redirects, auth, TLS, and `Content-Type` using a tool with equivalent access.
6. **If timing out:** measure exporter response latency, CPU, I/O, body size; compare <code>scrape_duration_seconds</code> with timeout and correlate slowness with deploys.
7. **If parse/protocol error:** check body, `HELP`/`TYPE`, text/OpenMetrics/protobuf, headers, format negotiation, exporter library; check Prometheus 2.x/3.x compatibility.
8. **If limit exceeded:** inspect sample/label/body limits and cardinality changes; fix the data source instead of raising quotas indefinitely.
9. **Verify config application:** run <code>promtool check config</code>; verify reload status, <code>/api/v1/status/config</code>, and post-relabeling targets/labels.
10. **Confirm recovery:** stable <code>up=1</code> across multiple scrapes, duration has headroom, business metrics appear with expected labels, alerts clear, and dashboards show fresh data.

Condensed checklist:

| Observation | Investigate first | Do not do immediately |
|---|---|---|
| <code>up=0</code> with deadline exceeded | Exporter/network latency and timeout | Raise timeout indefinitely |
| HTTP 404 | <code>metrics_path</code>, port, routing | Open firewalls |
| HTTP 401/403 | Credentials, authorization, identity | Disable authentication |
| HTTP 200 with parse error | `Content-Type`, body, exposition protocol | Edit only PromQL queries |
| Too many samples/labels/body | Cardinality and ingestion limits | Raise limits without investigation |
| Missing <code>up</code> for target | Discovery, relabeling, wrong label/job | Blame HTTP on an unscraped target |
| <code>up=1</code> yet metric missing | Exporter, metric relabeling, query labels | Report scrape failure |

## 12. Distinguishing Scrape Failures from Post-Scrape Filtered Metrics

Two types of relabeling are frequently confused:

| Stage | Config | Effect |
|---|---|---|
| **Before scrape** | <code>relabel_configs</code> | Keeps/drops targets or alters target address/labels; dropped targets generate no active <code>up</code> series |
| **After fetching samples, before ingestion** | <code>metric_relabel_configs</code> | Filters or modifies labels on exporter metrics; cannot fix DNS/HTTP scrapes and does not apply to self-generated scrape series like <code>up</code> |

Example:

~~~yaml
scrape_configs:
  - job_name: api
    static_configs:
      - targets: ["api:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*"
        action: drop
~~~

Here <code>up{job="api"}=1</code> while <code>debug_*</code> metrics are dropped before TSDB write; **that is not a scrape failure**. Check <code>scrape_samples_scraped</code> and <code>scrape_samples_post_metric_relabeling</code> to observe filtered samples.

Conversely, if target relabeling uses <code>action: drop</code> and removes every target in the job, there may be no <code>up</code> series for the job; inspect **Status → Service Discovery** and target rules.

## 13. Designing Alerts for Scrape Failures

Alerts should catch **sustained scrape failures** while avoiding noise from transient single glitches. Example:

~~~yaml
groups:
  - name: prometheus-scrapes
    rules:
      - alert: TargetScrapeFailed
        expr: up{job="api",environment="prod"} == 0
        for: 3m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus cannot scrape {{ $labels.instance }}"
          description: "Job {{ $labels.job }} in {{ $labels.environment }} has been DOWN continuously."

      - alert: ApiJobMissing
        expr: absent(up{job="api",environment="prod"})
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "No active targets for job api/prod"
~~~

Notice the two distinct alerts:

- <code>TargetScrapeFailed</code> triggers only when <code>up=0</code> exists; if the target vanishes completely, this alert will not catch it.
- <code>ApiJobMissing</code> checks that **no `up` series exists** matching the filter. It does not replace per-instance checks: if 1 out of 10 replicas vanishes while 9 remain, <code>absent()</code> will not fire. Compare against expected replica counts from inventory/discovery to catch partial loss.

When Prometheus monitors itself, **if Prometheus crashes completely**, its own alerting rules stop evaluating. Production deployments should therefore have an independent monitoring layer watching Prometheus availability and alert delivery.

### Reading Success Rate Over a Window

~~~promql
# Average scrape success ratio per target over 5 minutes
# (across existing up samples, approximate when scrape cadence is regular).
avg_over_time(up{job="api"}[5m])

# At least one failed scrape within 5 minutes (on series with data).
min_over_time(up{job="api"}[5m]) == 0
~~~

If <code>avg_over_time(up[5m])</code> returns <code>0.9</code>, roughly 90% of **recorded `up` samples** succeeded—not a guarantee of 90% application uptime. When a target drops out of discovery, missing series must be tracked separately rather than equating "no samples" with "100% healthy."

### Complementary Metrics to Watch

- <code>scrape_duration_seconds</code> shows how long scrapes take.
- <code>scrape_samples_scraped</code> and <code>scrape_samples_post_metric_relabeling</code> show sample volume changes.
- <code>scrape_series_added</code> can signal growing churn/cardinality.
- <code>prometheus_config_last_reload_successful</code> separates failed config reloads from newly broken scrape targets.
- Service alerts such as HTTP 5xx or latency must come from application metrics; <code>up</code> **never replaces** those SLIs.

## 14. Common Mistakes When Troubleshooting

1. **Seeing a target DOWN and editing PromQL:** PromQL cannot make an exporter returning HTTP 500 suddenly scrape cleanly. Fix the HTTP/exporter layer.
2. **Thinking HTTP 200 is enough:** Prometheus also validates `Content-Type`, protocol, syntax, and ingestion limits.
3. **Only testing <code>curl localhost</code> on the host:** if Prometheus runs in a container, <code>localhost</code> means something different.
4. **Treating timeout as the wait until the next scrape:** it is the deadline for **one** collection attempt, not the scrape interval.
5. **Setting timeout greater than interval:** Prometheus rejects the invalid configuration.
6. **Assuming <code>up=0</code> means the app is totally dead:** the app may be fine while the metrics endpoint is broken, or vice versa.
7. **Treating missing series as 0:** missing data must be recognized explicitly, especially after target drops or staleness.
8. **Masking `Content-Type` errors with a global fallback:** use fallback deliberately only when you know an old exporter genuinely emits valid bodies.
9. **Raising `sample_limit` without bounds:** weakens protection against cardinality and sample explosions.
10. **Editing the config file without verifying reload succeeded:** the live server may still be running the previous config.

## 15. Self-Assessment Exercises with Suggested Answers

**Exercise 1 — Timeout or HTTP Error?** A target has <code>scrape_interval=15s</code>, <code>scrape_timeout=5s</code>, and <code>Last Error: context deadline exceeded</code>. In an independent check, the endpoint took 8 seconds to return HTTP 200. *Answer:* the scrape timed out before reading finished. Prioritize investigating exporter/network latency and payload size; raise timeout only if justified, and keep timeout ≤ interval.

**Exercise 2 — HTTP 200 Yet Scrape DOWN?** Endpoint returns <code>200 OK</code>, <code>Content-Type: text/plain; version=0.0.4</code>, and body <code>jobs_total broken</code>. *Answer:* HTTP succeeded but the sample value is non-numeric, so parsing failed; fix the exporter and check with <code>promtool check metrics</code>.

**Exercise 3 — Why Did <code>up</code> Vanish?** A <code>relabel_configs</code> rule uses <code>action: drop</code> for all targets in a job. *Answer:* Prometheus does not scrape dropped targets, so there is no <code>up=0</code> for them; check discovery and use <code>absent()</code> or target inventory checks as needed.

**Exercise 4 — Old Exporter DOWN After 3.x Upgrade.** <code>curl -i</code> shows HTTP 200 and valid metrics text, yet no `Content-Type`. *Answer:* Prometheus 3.x requires valid `Content-Type` by default; fix the exporter/proxy, or apply controlled `fallback_scrape_protocol` if immediate exporter changes aren't possible.

**Exercise 5 — `up=1` Yet Debug Metrics Missing.** Configuration uses <code>metric_relabel_configs</code> to drop <code>debug_.*</code>. *Answer:* the scrape succeeded, yet samples were filtered before TSDB ingestion; compare pre/post metric relabeling sample counts and adjust queries.

**Exercise 6 — Difference Between 404 and Connection Refused.** Wrong exporter path returns 404; wrong port with no listener reports connection refused. *Answer:* 404 means an HTTP server was reached but the resource was not found; connection refused means no TCP connection could be established at the destination.

**Exercise 7 — Alerting on One Missing Instance.** A job has 3 targets; one is removed from discovery while 2 remain <code>up=1</code>. Does <code>absent(up{job="api"})</code> fire? *Answer:* no, because <code>up</code> series still exist for the remaining 2 targets. Compare actual target counts against expected inventory or replica tracking.

## 16. Official References

- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): <code>scrape_interval</code>, <code>scrape_timeout</code>, <code>metrics_path</code>, <code>scrape_protocols</code>, <code>fallback_scrape_protocol</code>, sample/body/label limits, and relabeling.
- [Prometheus – Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): meaning of <code>up</code>, <code>scrape_duration_seconds</code>, and other scrape metrics.
- [Prometheus – HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/targets</code>, <code>lastError</code>, <code>scrapeUrl</code>, and target metadata.
- [Prometheus – Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/): Prometheus text/OpenMetrics structure, HELP/TYPE, `Content-Type`, and sample syntax.
- [Prometheus – 3.0 migration guide](https://prometheus.io/docs/prometheus/3.14/migration/): stricter `Content-Type` requirement in Prometheus 3.0 and fallback options.
- [Prometheus – promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): <code>check config</code>, <code>check metrics</code>, and exporter linting.
- [Prometheus – Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range queries, lookback, and staleness.

**Conclusion:** a DOWN target is a **symptom**, not a root cause. Start with target state and <code>Last Error</code>, then distinguish timeouts, connectivity, HTTP status, protocol/`Content-Type`, parse errors, and ingestion limits. Use <code>up</code> to see whether scrapes succeed or fail; use discovery checks and <code>absent()</code> when targets or series disappear altogether. Only when the exporter, network, format, and label sets are verified can TSDB data, PromQL, alerting rules, and Grafana be trusted in operations.
