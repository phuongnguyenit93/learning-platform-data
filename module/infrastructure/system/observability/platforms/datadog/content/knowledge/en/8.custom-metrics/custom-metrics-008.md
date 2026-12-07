# Scraping Application OpenMetrics Endpoints

An application can expose metrics over HTTP so a collector periodically pulls them. In this model, the application does not push individual metrics to the Agent. The Datadog Agent uses the OpenMetrics integration to scrape the endpoint, parse metric families, and forward data to Datadog.

This lesson sets up a small endpoint, explicitly selects which metrics to collect, and verifies the end-to-end collection pipeline. The focus is on distinguishing an endpoint that responds from data that parses accurately, while keeping gauge, counter, and label semantics intact.

Configuration examples use the integration path with `openmetrics_endpoint`. Schemas, output naming, and options can vary by version; confirm your Agent and integration versions before applying to real systems.

## 1. Learning Objectives

After this lesson, you will be able to:

- Describe the pull model from Agent to application.
- Read `HELP`, `TYPE`, sample, and label elements in exposition output.
- Build a lab endpoint using Python's standard library.
- Configure an OpenMetrics instance with a namespace and an explicit metric list.
- Distinguish a cumulative endpoint counter from how metrics are represented in Datadog.
- Verify connectivity from the Agent environment, parsing, and new data.
- Identify risks from wildcards, dynamic labels, and duplicate scraping.

Prepare an isolated lab environment with Docker Compose, a designated organization and site, a provisioned API key, and permissions to view metrics. The lab may incur usage depending on product and organization scope.

You do not need Python installed on the host if running the application in a container as shown in the example.

## 2. How the Pull Model Differs from DogStatsD Submission

```mermaid
flowchart LR
    A[Application: /metrics endpoint] -->|Returns exposition when scraped| B[OpenMetrics check in Agent]
    B --> C[Parse family, type, and labels]
    C --> D[Agent metrics pipeline]
    D --> E[Datadog site and organization]
```

The Agent must be able to reach the application endpoint. The Datadog API key is given to the Agent for forwarding and does not belong in the application's exposition payload.

Two questions to verify separately:

```text
Can the Agent scrape the endpoint and generate metrics?

Does the Agent forward data to the right organization?
```

A successful HTTP request from your laptop does not prove an Agent in a container or on another node can reach the same endpoint.

## 3. What Does the Endpoint Expose?

Sample lab exposition output:

```text
# HELP app_queue_depth Current number of queued lab items.
# TYPE app_queue_depth gauge
app_queue_depth 8
# HELP app_http_requests Total requests handled by the lab work endpoint.
# TYPE app_http_requests counter
app_http_requests_total{method="GET",route="/work",status_class="2xx"} 0
# EOF
```

### Exposition Components

| Component | Meaning |
| --- | --- |
| `HELP` | Describes the metric family |
| `TYPE` | Source data type, such as gauge or counter |
| Sample name | Published value name per type and format rules |
| Labels | Dimensions of the sample |
| Numeric value | Measured quantity or source counter |
| End marker | Part of the OpenMetrics format in the example |

A counter family name and sample name can differ by a suffix such as `_total`. When configuring selectors, follow how your version's parser and integration identify families.

### OpenMetrics vs. Prometheus Exposition

The two ecosystems share much compatibility, yet you must check content type, format version, and source metadata. Do not treat any plain-text page containing numbers as a valid metrics endpoint.

An HTTP 200 returning an HTML login page or error message does not prove the integration can parse metrics.

## 4. Pick a Small Metric Set for the First Run

The lab exposes only:

- `app_queue_depth`: gauge of items currently waiting in the app's model.
- `app_http_requests`: counter of requests handled on route `/work`.

Queue depth starts at 8. Each call to `/work` increments the counter by one and decreases queue depth down to a floor of 0. Agent scrapes of `/metrics` do not increment this business request counter.

That definition separates scrape traffic from the behavior being observed. A healthy metrics endpoint does not mean the business route works properly in all scenarios.

## 5. Lab Directory Structure

```text
openmetrics-learning/
├─ .env
├─ .gitignore
├─ compose.yaml
├─ app.py
└─ agent-conf/
   └─ openmetrics.d/
      └─ conf.yaml
```

All paths in this lesson are relative to the lab directory. Use a dedicated directory and project name to avoid touching unrelated workloads.

`.gitignore`:

```gitignore
.env
.env.*
```

Sample `.env`:

```dotenv
DD_API_KEY=<api-key-cua-organization-lab>
DD_SITE=datadoghq.eu
LAB_HOSTNAME=openmetrics-learning-lab-01
DATADOG_AGENT_IMAGE=datadog/agent:7
PYTHON_IMAGE=python:3.12-slim
```

The EU site is an example. Replace with the right value for your organization if different. `DD_SITE` takes the site name, not the web UI URL.

Image tags are examples for setting up the lab; record verified versions or digests when reproducibility is needed. Provision the API key via an appropriate secret manager, protect local files, and never commit or share secrets in Git or output.

## 6. Write the Application Exposing OpenMetrics

Create `app.py`:

```python
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

STATE_LOCK = threading.Lock()
REQUESTS_TOTAL = 0
QUEUE_DEPTH = 8


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def write_body(self, status, content_type, body):
        encoded = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self):
        global REQUESTS_TOTAL, QUEUE_DEPTH
        path = urlsplit(self.path).path

        if path == "/work":
            with STATE_LOCK:
                REQUESTS_TOTAL += 1
                QUEUE_DEPTH = max(0, QUEUE_DEPTH - 1)
                snapshot = {
                    "requests_total": REQUESTS_TOTAL,
                    "queue_depth": QUEUE_DEPTH,
                }
            self.write_body(200, "application/json", json.dumps(snapshot))
            return

        if path == "/metrics":
            with STATE_LOCK:
                requests_total = REQUESTS_TOTAL
                queue_depth = QUEUE_DEPTH
            lines = [
                "# HELP app_queue_depth Current number of queued lab items.",
                "# TYPE app_queue_depth gauge",
                f"app_queue_depth {queue_depth}",
                "# HELP app_http_requests Total requests handled by the lab work endpoint.",
                "# TYPE app_http_requests counter",
                'app_http_requests_total{method="GET",route="/work",status_class="2xx"} '
                    + str(requests_total),
                "# EOF",
                "",
            ]
            self.write_body(
                200,
                "application/openmetrics-text; version=1.0.0; charset=utf-8",
                "\n".join(lines),
            )
            return

        self.write_body(404, "text/plain; charset=utf-8", "not found\n")


if __name__ == "__main__":
    print("OpenMetrics lab listening on port 9000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 9000), Handler).serve_forever()
```

Hand-building exposition text here is solely to clarify the data path in the lab. In larger applications, use an appropriate client or exporter to handle types, label escaping, concurrency, and complex families.

Labels in the example have small value sets. Do not place query strings, user IDs, request IDs, or credentials into labels.

## 7. Configure the OpenMetrics Integration

Create `agent-conf/openmetrics.d/conf.yaml`:

```yaml
init_config: {}

instances:
  - openmetrics_endpoint: http://app:9000/metrics
    namespace: lab.openmetrics
    metrics:
      - app_queue_depth
      - app_http_requests
    tags:
      - env:lab
      - service:openmetrics-lab
      - project:openmetrics-learning
```

### Role of Each Field

| Field | Role |
| --- | --- |
| `openmetrics_endpoint` | URL scraped by the check from the Agent's environment |
| `namespace` | Prefix used to identify metrics per integration config |
| `metrics` | Selection list of families or metrics to collect per schema |
| `tags` | Common context for the instance |

`app` is the service name on the lab's Compose network. It is not a valid hostname on machines outside the project.

### Counter Family and the _total Suffix

In the example OpenMetrics endpoint, the family is declared as `app_http_requests`, while the counter sample is `app_http_requests_total`. The config selects the family matching the integration path illustrated.

A Prometheus source or another integration version may require attention to selection rules and output suffixes. If the counter is missing, check the actual family and your version's parser behavior; do not convert a counter into a gauge just to silence errors.

### Select Explicitly Instead of Starting with Wildcards

An application may expose many default runtime and library metrics. Collecting everything with a broad pattern can multiply series, labels, and usage.

Start with a small list tied to operational questions. Expand only after checking actual metric counts and generated tags.

## 8. Compose Definition

Create `compose.yaml`:

```yaml
services:
  app:
    image: '${PYTHON_IMAGE:?Can_chon_Python_image}'
    command: ["python", "-u", "/app/app.py"]
    volumes:
      - ./app.py:/app/app.py:ro
    ports:
      - "127.0.0.1:18082:9000"

  agent:
    image: '${DATADOG_AGENT_IMAGE:?Can_chon_Agent_image}'
    environment:
      DD_API_KEY: '${DD_API_KEY:?Can_cung_cap_API_key}'
      DD_SITE: '${DD_SITE:?Can_xac_nhan_site}'
      DD_HOSTNAME: '${LAB_HOSTNAME:?Can_dat_hostname_lab}'
      DD_ENV: lab
      DD_TAGS: "project:openmetrics-learning purpose:training"
      DD_APM_ENABLED: "false"
      DD_LOGS_ENABLED: "false"
    volumes:
      - ./agent-conf/openmetrics.d:/etc/datadog-agent/conf.d/openmetrics.d:ro
    depends_on:
      - app
```

Compose creates a project network so the Agent can reach `http://app:9000/metrics`. Port 18082 is solely for inspecting from host loopback; the Agent does not route through that host port.

`depends_on` sets basic startup ordering and does not wait for the endpoint to become ready. Any early error while the app initializes should be compared against subsequent scrape cycles.

No published DogStatsD receiver port is required for this pull path. Nor are Docker socket mounts or special privileges needed for the Agent to read an HTTP endpoint on the lab network.

## 9. Start Up and Inspect Exposition Directly

Run from the lab directory:

```powershell
docker compose -p openmetrics-learning config --quiet
docker compose -p openmetrics-learning up -d
docker compose -p openmetrics-learning ps
```

Use `--quiet` during config validation to avoid printing the interpolated API key.

Inspect the endpoint from the host:

```powershell
(Invoke-WebRequest 'http://127.0.0.1:18082/metrics').Content
```

The output should contain two families, with the gauge initially at 8 and the counter initially at 0 if `/work` has not been called.

HTTP 200 is only the first check. Inspect body content, `TYPE`, labels, and values. If the response is HTML or causes parse errors, fix the exposition or connection path first.

Check app logs when needed:

```powershell
docker compose -p openmetrics-learning logs --tail=30 app
```

Commands from the host do not prove the Agent's network path. Therefore, continue checking the integration instance in the next step.

## 10. Confirm the Agent Loads the Config and Scrapes Successfully

```powershell
docker compose -p openmetrics-learning exec agent agent configcheck
docker compose -p openmetrics-learning exec agent agent status
```

Look for the OpenMetrics integration and exact instance URL in the config output. Then inspect execution status: runs, successes, errors or warnings, and emitted metrics according to your version's output.

If an authorized diagnostic check run is needed:

```powershell
docker compose -p openmetrics-learning exec agent agent check openmetrics
```

The `check` command executes an endpoint scrape rather than merely reading local status. In a small lab, a single run helps confirm parsing and metric names; avoid unnecessary continuous polling.

Review output before sharing because configuration or logs may contain internal details. Do not print the Agent's full environment.

### Things to Keep Separate

```text
Config recognized
≠ endpoint reachable
≠ exposition parses cleanly
≠ all selected metrics match
≠ data reached Datadog.
```

Keep separate evidence for each step so fixes target the right hop.

## 11. Generate Changes After Establishing a Baseline

Wait to confirm at least one successful scrape, then send a few requests:

```powershell
Get-Date -Format o
1..3 | ForEach-Object {
    Invoke-RestMethod 'http://127.0.0.1:18082/work'
}
Get-Date -Format o

(Invoke-WebRequest 'http://127.0.0.1:18082/metrics').Content
```

If the source has not restarted and received no prior requests, the endpoint will report a counter of 3 and queue depth of 5.

The source counter is a cumulative total since application startup. Datadog may display data converted by the integration into increments or rates depending on your version's mechanism.

Establishing a baseline first helps you understand deltas between scrapes. Never assume the very first counter value a collector sees represents new events during a known window.

If the application restarts, the source counter resets per the lab code. The integration must handle resets via its supported mechanism; do not manually sum cumulative snapshots to compute event totals.

## 12. Locate Data in Datadog

Open the right site, organization, and time range. Search metrics by namespace:

```text
lab.openmetrics
```

For the gauge in the example, look for a corresponding name such as:

```text
lab.openmetrics.app_queue_depth
```

The actual counter name and output suffix should be confirmed from your integration version's emitted data. Verify the metric produced from the `app_http_requests` family rather than guessing purely from the `_total` sample name at the endpoint.

Filter with tags:

```text
env:lab
service:openmetrics-lab
project:openmetrics-learning
```

Verify that useful counter labels, such as route and status class, were mapped into the expected context per config. Do not assume every label keeps its exact name or automatically appears on every metric type.

### Criteria for Accurate Data

- The gauge reflects the updated queue state in the matching window.
- The counter is read under pipeline increment or rate semantics, not forced into a cumulative gauge.
- Tags and units match the source.
- Fresh samples from the exact instance are present, not stale prior points on the chart.

Collection intervals, forwarding, and rollups mean data may not appear immediately after a request. Record timestamps, wait per the configured cadence, and check for errors if expectations are exceeded.

## 13. Labels and Cardinality

Source labels can typically become metric dimensions depending on the integration mechanism. Therefore, they directly affect combination counts.

Labels with finite values such as `method`, `route` template, or status class are far easier to control than full URLs, request IDs, or user IDs.

Examples to avoid:

```text
route="/orders/123456"
request_id="request-unique-001"
```

A workable representation:

```text
route="/orders/{order_id}"
```

Route template syntax merely illustrates normalization. The application or exporter must expose normalized values; the Agent cannot automatically infer which path segments are IDs.

Do not collect every label just because the endpoint exposes it. Check which dimensions are needed, how your version supports dropping or renaming labels, and the impact on queries.

A namespace organizes names; it does not reduce the cardinality of label sets.

## 14. Histograms and Summaries Must Be Read Under the Source Model

When expanding beyond gauges and counters, an endpoint may expose histograms or summaries.

A histogram may include buckets, sum, and count. Buckets have specific semantics and boundaries; do not arbitrarily sum buckets as disjoint groups if they represent cumulative counts under thresholds.

A summary may expose local quantiles. Averaging quantiles across multiple instances does not produce a service-wide quantile.

Integrations have conversion or aggregation options depending on config and version. Before collecting these families, check:

- Which model does the source expose?
- Do buckets or quantiles share the same structure across sources?
- Which metric types and names does Datadog create?
- Do service-wide queries work with that data?
- How do metric counts and usage grow?

Do not coerce every histogram component into gauges just to make them show up. Preserve proper semantics so latency and threshold ratios remain analyzable.

## 15. Duplicate Scraping, Scrape Load, and Endpoint Protection

### Duplicate Scraping

If the same global endpoint is declared across multiple Agents, scrape load increases and data can be duplicated in the pipeline. If each endpoint represents an individual app instance, scraping each source may be required.

Identify what is being measured and who is assigned to scrape it. Check both static configs and service discovery to prevent overlapping declarations.

### Scrape Load

An endpoint may compute substantial data on each scrape. Short intervals combined with multiple collectors can add load to the app. Choose scrape intervals, timeouts, and metric scope according to freshness needs and source capacity.

### Access and Data Exposure

An endpoint may expose sensitive infrastructure or application details. In the lab, bind only to host loopback and use the project network. In real systems, design authentication, TLS, and network policies supported by the integration.

Do not put secrets into labels or disable TLS verification to bypass an unexplained error.

## 16. Troubleshooting Table

| Symptom | Check next |
| --- | --- |
| Reachable from host, unreachable from Agent | DNS and networking of the Agent container itself, instance hostname |
| HTTP 200 yet check fails to parse | Content type, exposition format, `TYPE`, syntax, and whether body is actually metrics |
| Gauge appears but counter is missing | Family, `_total`, selector, and how your version's parser handles it |
| Config file looks right but instance does not appear | Mounts, config source, schema, and which file the Agent actually reads |
| Output counter differs from source cumulative value | Monotonic conversion, delta/rate, resets, and window |
| Endpoint updates yet Datadog is empty | Forwarding, site, API key, organization, time range, and tags |
| Metric count grows unexpectedly | Wildcards, runtime metrics, dynamic labels, and derived metrics |
| Totals look multiplied | Multiple collectors scraping the same target or queries summing overlapping sources |

Do not change multiple config layers at once. Note the last hop with confirmed evidence and inspect the next hop.

## 17. Completion and Lab Cleanup

Complete when you have evidence that:

- The endpoint returns exposition matching lab state.
- The Agent recognizes the exact instance and scrapes cleanly.
- Both gauge and counter are collected with verified semantics.
- New data appears in the target organization with lab tags.
- You can explain the difference between the source counter and output representation.

Record image versions, time range, actual metric names, and queries; do not record the API key.

Stop the project from the lab directory:

```powershell
docker compose -p openmetrics-learning down
```

Local source files and secrets still require proper management. Data already sent to Datadog remains under the organization's retention policy. Rotate or revoke lab keys per procedure when no longer needed.

## 18. Self-Check

1. How does pulling OpenMetrics differ from pushing metrics via DogStatsD?
2. Why does reading the endpoint from the host not prove the Agent can read it?
3. What roles do `HELP`, `TYPE`, samples, and labels serve?
4. How does a counter family differ from the `_total` sample in the example?
5. Why is a baseline needed before using a cumulative counter to verify new events?
6. Does a namespace solve high-cardinality labels?
7. Why is HTTP 200 insufficient to confirm successful parsing?
8. What must be noted when aggregating histogram buckets and summary quantiles across sources?
9. How can duplicate scraping affect load and results?

Answer in terms of exposed source, scraping instance, interpreted type, and fresh data in Datadog. This approach turns an OpenMetrics endpoint into a verifiable, sustainably operable data contract.