# Discovery via HTTP and the Target List Data Contract

## Lesson Objectives

In the **Service Discovery** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, this lesson presents how Prometheus receives the list of targets to scrape via **HTTP Service Discovery (HTTP SD)**. It bridges inventory data, scraping, label design and relabeling, TSDB storage, PromQL queries, recording/alerting rules, and Grafana dashboards.

After studying this lesson, you can:

1. Distinguish HTTP requests to the **discovery API** from HTTP `/metrics` scrape requests to individual targets.
2. State the HTTP SD contract accurately: `GET`, `200`, `Content-Type: application/json`, UTF-8, a complete JSON list on every refresh, and `[]` when there are no targets.
3. Write `http_sd_configs`, understand how target groups produce targets, and use `__meta_*` and `relabel_configs` to filter and attach labels.
4. Diagnose the differences between a target removed from discovery, HTTP SD failure, and a target still in the list whose scrape fails.
5. Set up a lab with a discovery server and metrics endpoint, and manipulate the target list to observe Prometheus's behavior.
6. Choose refresh intervals, control cardinality, secure discovery sources, and build inventory freshness monitoring.

## 1. Where Does HTTP Service Discovery Fit in the Architecture?

Prometheus operates on a pull model: before scraping, it needs to know the **addresses** and **labels** of the targets to monitor. In environments where instances or exporters appear and disappear frequently, manually copying addresses into `static_configs` is hard to maintain. HTTP SD allows Prometheus to periodically query an API provided by your inventory system, CMDB, service catalog, or gateway.

```mermaid
flowchart LR
    I["Inventory / CMDB / service catalog"] --> S["HTTP SD API<br/>GET /targets"]
    S -->|"JSON target groups"| D["Prometheus<br/>http_sd_configs"]
    D --> R["Target relabeling"]
    R --> T["Active targets"]
    T -->|"GET /metrics"| E["Exporters / applications"]
    E -->|"Metrics exposition"| DB[("Prometheus TSDB")]
    DB --> Q["PromQL / recording rules<br/>alerting rules / Grafana"]
```

The two HTTP streams have **different purposes and payloads**:

| Attribute | HTTP SD | Metrics scrape |
| --- | --- | --- |
| URL | e.g., `http://inventory:8001/targets` | e.g., `http://10.0.1.5:9100/metrics` |
| Configuration | `http_sd_configs` | `scrape_configs` and scrape parameters |
| Content | JSON containing target groups | Samples in Prometheus/OpenMetrics exposition format |
| Schedule | `refresh_interval`, defaults to 60s | `scrape_interval`, usually configured per job |
| Failure | Target list does not update | Application data does not update, `up` may become 0 |
| Success | New targets added/removed per snapshot | Metric samples written to TSDB |

**Key point:** discovery creates/maintains the target list; it does **not** return metric values. Conversely, scraping returns metric values but **does not itself decide** all targets to monitor.

## 2. HTTP SD Contract: Request

Prometheus sends an HTTP `GET` to the URL declared in `http_sd_configs` at the `refresh_interval`. When not overridden, the default is **60 seconds**.

Example request:

```http
GET /targets HTTP/1.1
Host: inventory.internal:8001
X-Prometheus-Refresh-Interval-Seconds: 30
```

The `X-Prometheus-Refresh-Interval-Seconds` header carries the refresh interval Prometheus is using. The discovery API can use it for cache scheduling or operational visibility. This header **does not mean** targets are scraped every 30 seconds.

HTTP SD is a **polling** mechanism, not event push. If inventory changes right after a GET, Prometheus normally sees it only on the next refresh.

The discovery service can serve multiple Prometheus instances and can be deployed independently of exporters. It should itself have logging, health checks, timeouts, and its own metrics to avoid becoming a monitoring blind spot.

## 3. HTTP SD Contract: Successful Response

A successful response must return HTTP **200**, header **`Content-Type: application/json`**, and a **UTF-8 JSON** body. Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

[
  {
    "targets": ["10.0.10.2:9100", "10.0.10.3:9100"],
    "labels": {
      "env": "staging",
      "team": "platform",
      "__meta_role": "node",
      "__meta_zone": "zone-a"
    }
  },
  {
    "targets": ["10.0.20.5:8080"],
    "labels": {
      "env": "staging",
      "team": "checkout",
      "__meta_role": "app",
      "__meta_zone": "zone-b"
    }
  }
]
```

This is a **JSON array** of two **target groups**, not a single object. Each group consists of:

- `targets`: array of target address strings, typically `hostname:port` or `IP:port`. For IPv6 with port, the usual form is `[2001:db8::1]:9100`.
- `labels`: object mapping label name → **string** label value, applied to **every target in the group**.
- Multiple groups are used to separate target sets with different labels. The order of groups and targets **carries no priority meaning**.

**Every successful refresh must return the full current list of targets.** HTTP SD does not accept incremental diffs like "only add A" or "only remove B", nor does it support `304 Not Modified` in place of a full snapshot.

Example of one group containing two exporters with shared labels:

```json
[
  {
    "targets": ["node-a.internal:9100", "node-b.internal:9100"],
    "labels": {"env": "prod", "team": "observability"}
  }
]
```

If one target has `team="billing"` and the other belongs to `team="observability"`, they must be split into two groups or structured equivalently so labels are not misapplied.

### 3.1. When No Targets Remain

The contract requires returning **200 with an empty array**:

```http
HTTP/1.1 200 OK
Content-Type: application/json

[]
```

`[]` means **the inventory confirmed there are currently no targets**. It is not an error state. The following responses are not equivalent:

| Response | Valid? | Meaning |
| --- | --- | --- |
| `200` + array of target groups | Yes | Full snapshot |
| `200` + `[]` | Yes | Empty snapshot |
| `200` + `{}` | No | Invalid schema; top level must be an array |
| `200` + empty body | No | No valid JSON array |
| `204 No Content` | No | Contract requires 200 even when empty |
| `304 Not Modified` | No | HTTP SD does not use incremental/304 updates |
| `200` + login HTML page | No | Body is not JSON target groups |
| `200` + JSON with `Content-Type: text/plain` | No | Wrong media type |
| `503`, timeout, or TLS error | No | Refresh failed |

**Important operational rule:** if the inventory backend fails to read data, do not return `[]` to hide the failure. Prometheus will treat the empty list as a valid result and remove all corresponding targets. Respond with an appropriate error status code along with logging and alerting.

## 4. Target Addresses and Labels in Target Groups

### 4.1. Target Addresses Must Be Reachable from Prometheus

Example:

```json
[
  {
    "targets": ["10.10.1.7:9100", "metrics.checkout.svc.local:8080"],
    "labels": {"env": "prod"}
  }
]
```

`targets` contains **`host:port` addresses**; do not put a full URL like `https://host:port/metrics` in an element unless a dedicated conversion mechanism is designed. `scheme` and `metrics_path` are normally properties of the scrape job and can be adjusted using internal labels via relabeling.

`127.0.0.1:9100` or `localhost:9100` is the loopback address of **the network environment where the Prometheus process is running**. If Prometheus runs in a container, `localhost` does not automatically point to the host machine.

### 4.2. Label Values Must Be Strings

**Invalid** because of numeric and boolean values:

```json
[
  {
    "targets": ["10.10.1.7:9100"],
    "labels": {"replicas": 3, "healthy": true}
  }
]
```

**Valid in terms of data types**:

```json
[
  {
    "targets": ["10.10.1.7:9100"],
    "labels": {"replicas": "3", "healthy": "true"}
  }
]
```

Nevertheless, `healthy` should usually **not** be a label that changes per health check. When a target's label changes, scraped metrics receive a new label set and create new time series, disrupting dashboards, TSDB, and recording rules. Measuring health with `up` or a dedicated metric is much better.

Useful stable labels typically include: `env`, `team`, `service`, `region`, `zone`, `role`. Avoid `request_id`, `session_id`, or URLs with dynamic IDs.

### 4.3. Temporary Metadata `__meta_*`

HTTP SD can return special labels such as `__meta_role` and `__meta_zone`. These labels serve **target relabeling**. Additionally, Prometheus automatically generates `__meta_url` during relabeling, containing the URL of the HTTP SD source.

- Labels starting with `__meta_` are temporary metadata and are not stored as normal labels in TSDB as-is.
- If you want to use `zone` in PromQL, **copy** from `__meta_zone` to `zone` via `relabel_configs`.
- `__meta_url` is the discovery source URL, not the metrics scrape URL. Copy it to a regular label only if genuinely needed and its value is stable.
- `__meta_filepath` is a label specific to **file SD**, not HTTP SD.

## 5. Writing `http_sd_configs` in `prometheus.yml`

Example job using HTTP SD to discover Node Exporters:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: node-http-sd
    scheme: http
    metrics_path: /metrics
    http_sd_configs:
      - url: http://inventory.internal:8001/api/prometheus/targets
        refresh_interval: 30s
    relabel_configs:
      - source_labels: [__meta_role]
        regex: node
        action: keep
      - source_labels: [__meta_zone]
        target_label: zone
      - source_labels: [__meta_url]
        target_label: discovery_source
```

Meaning:

1. `http_sd_configs.url` is the API returning **JSON target lists**; it is not an exporter URL.
2. `refresh_interval: 30s` controls when the inventory is queried again.
3. `scrape_interval: 15s` controls when metrics are collected from each active target.
4. The `keep` rule retains only targets with `__meta_role="node"`.
5. `__meta_zone` is copied to the regular label `zone` so PromQL can query `{zone="zone-a"}`.
6. `__meta_url` is copied to `discovery_source` to identify the target's source. For production, consider omitting this label if the URL is sensitive, long, or changes often.

If `prometheus.yml` already has `scrape_configs`, simply add a new **job element**; do not declare two top-level `scrape_configs` keys.

### 5.1. HTTP SD Connection Parameters

| Parameter | Role |
| --- | --- |
| `url` | Discovery endpoint (required) |
| `refresh_interval` | Polling interval, defaults to 60s |
| `basic_auth` | HTTP Basic authentication |
| `authorization` | Authorization header, e.g., bearer token |
| `oauth2` | OAuth2 configuration if applicable |
| `tls_config` | CA, certificate, key, and TLS settings |
| `proxy_url` / proxy options | Route through an appropriate proxy |
| `http_headers` | Additional headers where supported |

These settings configure the **HTTP client for discovery requests**. They are distinct from auth/TLS configured at the `scrape_config` level to access exporters' `/metrics`.

## 6. Target Relabeling: From Discovered Target to Active Target

Having a target in JSON **does not guarantee** Prometheus will scrape it: every target goes through `relabel_configs`.

Suppose discovery returns:

```json
[
  {
    "targets": ["10.1.1.10:9100", "10.1.1.11:9100"],
    "labels": {"env": "staging", "__meta_role": "node", "__meta_zone": "a"}
  },
  {
    "targets": ["10.1.2.10:8080"],
    "labels": {"env": "staging", "__meta_role": "app", "__meta_zone": "b"}
  }
]
```

With the `keep role=node` rule above:

- The two port-9100 addresses are kept as targets of job `node-http-sd`.
- The port-8080 address is dropped before scraping.
- Metadata `__meta_zone="a"` can become the regular label `zone="a"`.
- Remaining internal `__meta_*` labels do not automatically become TSDB labels.

Example final labels for a kept target (before considering labels from the exporter):

```text
job="node-http-sd"
instance="10.1.1.10:9100"
env="staging"
zone="a"
discovery_source="http://inventory.internal:8001/api/prometheus/targets"
```

### 6.1. Target Relabeling vs. Metric Relabeling

| Step | Timing | Effect |
| --- | --- | --- |
| `relabel_configs` | After discovery, **before scraping** | Select/drop targets, rewrite addresses or target labels |
| `metric_relabel_configs` | After scraping, **before storing samples** | Filter/modify metric labels of samples from targets |
| Recording rules | After samples are stored in TSDB | Query and produce new series on a schedule |
| Grafana dashboard | When querying the API | Visualize existing data |

If `keep` drops 80 out of 100 targets, Prometheus scrapes only the remaining 20 targets. Check **Service Discovery**, **Targets**, and `/api/v1/targets?state=any` to distinguish discovered, active, and dropped targets.

### 6.2. Internal Routing Labels

`__address__` normally comes from addresses in `targets`. `__scheme__` and `__metrics_path__` define the scrape scheme/path; they can be modified via relabeling if your system has special needs. They are **different** from the HTTP SD URL.

Do not let an untrusted inventory freely control `__address__`, `__scheme__`, or routing labels: it could make Prometheus connect to unauthorized services.

## 7. Updates, Refresh Failures, and Data Consistency

### 7.1. Each Successful Refresh Is a Full Snapshot

```text
t=00s  GET -> 200 [A, B]      Active: A, B
t=30s  GET -> 200 [A, B, C]   Active: A, B, C
t=60s  GET -> 200 [B, C]      Active: B, C
t=90s  GET -> 200 []          Active: empty
```

If an inventory service updates from multiple sources and generates a response mid-update, it can accidentally omit still-live targets. An HTTP SD service should return a **consistent snapshot**, not a half-completed list.

### 7.2. Failed Refreshes Retain the Current Snapshot

Per official documentation, when failing to fetch a new version, Prometheus **continues using the current target list in memory**:

```text
t=00s  GET -> 200 [A, B]       Active: A, B
t=30s  GET -> 503              Active: A, B (old cache)
t=60s  GET -> invalid JSON     Active: A, B (old cache)
t=90s  GET -> 200 [B]          Active: B
```

Impact:

- If A is still running, Prometheus can continue scraping A normally even though the inventory source is failing.
- If A has disappeared, Prometheus keeps trying to scrape A; `up` may turn `0`.
- If C newly appears while inventory is failing, Prometheus has not discovered C yet; **there is no `up` series for C**.
- This cache **is not persisted across restarts**. Restarting Prometheus while HTTP SD is failing may leave it with no target list from that source.

### 7.3. Distinguishing States That Look Similar

| Situation | Consequence for `up` |
| --- | --- |
| Target still in inventory, `/metrics` endpoint fails | `up=0` for that active target |
| Target still in inventory, scrape succeeds | `up=1` |
| HTTP SD returns `200 []` and target is removed | Old `up` series may become stale/disappear, rather than turning 0 |
| HTTP SD GET fails, cache remains | `up` still reflects the **old** targets being scraped |
| HTTP SD fails right after restart | May have no targets from the source, and no `up` series |

An alert:

```promql
up{job="node-http-sd"} == 0
```

only detects targets that are **still known** yet fail scrapes. If a job must always have at least one target, you can add a presence check:

```promql
absent(up{job="node-http-sd"})
```

If a job **is allowed to have zero targets**, an `absent` alert should not be enabled unconditionally.

### 7.4. Latency from Inventory to Alert

Suppose refresh is 30s, scrape is 15s, evaluation is 30s, and `for: 2m`. A new instance may wait nearly one refresh interval to be noticed, wait for the first scrape, and then wait for the rule evaluation cycle. `for` then requires the condition to persist long enough before the alert transitions to firing.

Reducing the refresh interval helps discover targets sooner, but **does not increase sample frequency** for existing targets. That is the job of `scrape_interval`.

## 8. HTTP SD vs. Static Configs and File SD

| Aspect | `static_configs` | `file_sd_configs` | `http_sd_configs` |
| --- | --- | --- | --- |
| Target source | Declared in `prometheus.yml` | JSON/YAML files on Prometheus's filesystem | HTTP/HTTPS endpoint |
| Dynamic updates | Usually requires config reload | Watches files and re-reads periodically | Periodic GET every `refresh_interval` |
| Format | Configuration YAML | JSON or YAML target groups | JSON target groups |
| Best suited for | A small fixed set of targets | Tools writing files on the same host/volume | Centralized CMDB/inventory API |
| Security | Config file permissions | Filesystem permissions | TLS, Basic, bearer, OAuth2... |
| Re-check default | On config reload | File watch + fallback refresh | Defaults to 60 seconds |
| Operational complexity | Low | Moderate | Must operate and monitor the HTTP SD service |

**HTTP SD is not Prometheus's query API.** The URL in `http_sd_configs` is a data source you provide. The `http://prometheus:9090/api/v1/targets` API reports targets **Prometheus is currently using**, not an endpoint HTTP SD should call to pull inventory (unless via a specifically designed integration).

Choose HTTP SD when you already have a central inventory source and want an adapter standardizing data into target groups. There is no need to build an extra HTTP SD server solely for a few completely static exporter addresses.

## 9. Lab: Building an HTTP SD Server That Can Toggle Its Target List

This lab uses the **Python standard library**, running on a dev machine with Prometheus installed directly on the **same host**, without external frameworks. One small HTTP process provides:

- `GET /targets`: JSON array of target groups for HTTP SD.
- `GET /metrics`: a Prometheus text Counter to actually scrape.
- `POST /admin/state`: enables/disables listing the target from the API.

**For test environments only:** this control API has no authentication, so the server listens only on `127.0.0.1`. Do not deploy this prototype in production or expose it to the Internet.

### 9.1. Creating `http_sd_lab.py`

```python
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock

lock = Lock()
state = {"enabled": True, "metrics_requests": 0}


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, content_type, body):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def reply_json(self, code, data):
        body = (json.dumps(data) + "\n").encode("utf-8")
        self.reply(code, "application/json; charset=utf-8", body)

    def do_GET(self):
        if self.path == "/targets":
            with lock:
                enabled = state["enabled"]

            target_groups = (
                [
                    {
                        "targets": ["127.0.0.1:8001"],
                        "labels": {
                            "env": "lab",
                            "__meta_lab_role": "demo",
                            "__meta_lab_team": "observability",
                        },
                    }
                ]
                if enabled
                else []
            )
            self.reply_json(200, target_groups)
            return

        if self.path == "/metrics":
            with lock:
                state["metrics_requests"] += 1
                count = state["metrics_requests"]

            body = (
                "# HELP lab_metrics_requests_total Total requests to /metrics.\n"
                "# TYPE lab_metrics_requests_total counter\n"
                f'lab_metrics_requests_total{{service="http-sd-lab"}} {count}\n'
            ).encode("utf-8")
            self.reply(
                200,
                "text/plain; version=0.0.4; charset=utf-8",
                body,
            )
            return

        self.reply_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/admin/state":
            self.reply_json(404, {"error": "not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 256:
                raise ValueError("invalid payload length")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("invalid object")
            if type(data.get("enabled")) is not bool:
                raise ValueError("enabled must be boolean")
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            self.reply_json(400, {"error": "expected enabled boolean"})
            return

        with lock:
            state["enabled"] = data["enabled"]

        self.reply_json(200, {"enabled": data["enabled"]})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8001), Handler)
    print("Discovery API: http://127.0.0.1:8001/targets")
    print("Metrics API:   http://127.0.0.1:8001/metrics")
    server.serve_forever()
```

Run the program in one terminal:

```bash
python http_sd_lab.py
```

Explanation:

- The service runs on port `8001`, exposing two GET endpoints with **two different data formats**.
- When `enabled=true`, `/targets` returns a group containing `127.0.0.1:8001` itself; when false, it returns `[]`.
- `/metrics` returns the `lab_metrics_requests_total` counter and increments it on every request to this endpoint.
- `__meta_lab_role` and `__meta_lab_team` are metadata for the target relabeling example. They do not exist in the `/metrics` exposition unless you add metric labels yourself; in this lab, the `team` label is attached by Prometheus after relabeling.

**Lab limitation:** the Counter in this program is stored in memory only; when the process restarts, it starts back at 0. That is valid Counter reset behavior. The server has no state persistence, authentication, or real inventory source checks.

### 9.2. Verifying the Contract with curl

In another terminal:

```bash
curl -i http://127.0.0.1:8001/targets
curl -i http://127.0.0.1:8001/metrics
```

Expected results:

| Endpoint | Content-Type | Body |
| --- | --- | --- |
| `/targets` | `application/json; charset=utf-8` | JSON array containing one group when enabled |
| `/metrics` | `text/plain; version=0.0.4; charset=utf-8` | `HELP`, `TYPE`, and Counter sample lines |

Check whether the JSON parses cleanly:

```bash
curl -fsS http://127.0.0.1:8001/targets | python -m json.tool
```

**Note:** `python -m json.tool` reads from stdin. If run standalone without a pipe or input, it may wait for input; use the full command above during practice.

### 9.3. Adding the HTTP SD Job to `prometheus.yml`

Minimal complete file example:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 10s

scrape_configs:
  - job_name: lab-http-sd
    metrics_path: /metrics
    http_sd_configs:
      - url: http://127.0.0.1:8001/targets
        refresh_interval: 10s
    relabel_configs:
      - source_labels: [__meta_lab_role]
        regex: demo
        action: keep
      - source_labels: [__meta_lab_team]
        target_label: team
```

If adding to an existing Prometheus file, only append `- job_name: lab-http-sd` to the existing `scrape_configs` list. Do not declare a second `scrape_configs` key at the root.

Validate the configuration:

```bash
promtool check config prometheus.yml
```

Start/reload Prometheus following your lab procedure. Then open Status → **Service Discovery**, Status → **Targets**, or `/api/v1/targets?state=any` (UI layout may vary by version).

Expectations:

- HTTP SD GET `/targets` roughly every 10 seconds.
- Prometheus active target `127.0.0.1:8001` has labels `job="lab-http-sd"`, `env="lab"`, and `team="observability"`.
- HTTP scrape `/metrics` roughly every 5 seconds.
- `up{job="lab-http-sd"}` has value 1 after a successful scrape.

Test queries:

```promql
up{job="lab-http-sd"}
lab_metrics_requests_total{job="lab-http-sd"}
lab_metrics_requests_total{team="observability"}
rate(lab_metrics_requests_total{job="lab-http-sd"}[1m])
```

`rate(...[1m])` needs at least two samples in the window; right after startup it may not return a result yet.

**Container networking:** If Prometheus runs in Docker, `127.0.0.1` from the container is **that container's** loopback, so it cannot reach the Python server on the host. With Docker Desktop you can use an appropriate host gateway hostname, whereas Linux Docker Engine may need extra network configuration. If both services run on the same Compose network, use the real service name and address declared in the target list. Do not change the demo server to bind on all interfaces without proper access controls.

### 9.4. Intentionally Removing the Target from Discovery

Run in a shell supporting the example curl syntax (on PowerShell you can use `curl.exe`):

```bash
curl -X POST http://127.0.0.1:8001/admin/state \
  -H 'Content-Type: application/json' \
  -d '{"enabled":false}'
```

Read again:

```bash
curl -i http://127.0.0.1:8001/targets
```

The body must be `[]` with status 200. After the next refresh, Prometheus removes the target from the job's active discovery. Observe:

```promql
up{job="lab-http-sd"}
absent(up{job="lab-http-sd"})
```

`up` may **disappear** from instant queries when the series is marked stale, instead of taking value 0. Do not assume the transition happens at an exact second, since refresh, scrape schedule, staleness, and query time all play a role.

Re-enable the target:

```bash
curl -X POST http://127.0.0.1:8001/admin/state \
  -H 'Content-Type: application/json' \
  -d '{"enabled":true}'
```

Observe the target reappear after refresh and show `up=1` upon successful scrape.

### 9.5. Testing HTTP SD Failure vs. Returning `[]`

To see the difference, first set `enabled=true` and confirm Prometheus discovered the target. Then stop the Python server:

- HTTP SD GET fails: since a successful snapshot existed, Prometheus **keeps the old target** in memory.
- `/metrics` scrape also fails because the same process stopped: `up` may turn 0 for the old target.

This lab combines discovery and metrics in one process, so both fail together. In production, the inventory API and exporters are usually independent services; discovery can fail while metrics still scrape, or vice versa.

When the Python server starts again, Prometheus can refresh the list and resume scraping. To create a **no targets remaining** state while the API stays healthy, use `POST /admin/state` with `enabled=false` as shown earlier.

## 10. Inspecting Discovery Status and Internal Metrics

### 10.1. Prometheus Targets API

Once the job is running, call:

```bash
curl -fsS "http://127.0.0.1:9090/api/v1/targets?state=any"
```

Useful fields in the response include:

| Field | Meaning |
| --- | --- |
| `activeTargets` | Targets being scraped after relabeling |
| `droppedTargets` | Targets dropped by target relabeling (may be subject to display limits) |
| `discoveredLabels` | Labels present at discovery, including relevant temporary metadata |
| `labels` | Target labels after relabeling |
| `scrapeUrl` | `/metrics` URL Prometheus actually scrapes |
| `health`, `lastError` | Scrape status and most recent error |

If a target exists in the JSON endpoint yet does not appear in `activeTargets`, check labels and `keep/drop` in `relabel_configs`. If it is active yet `health="down"`, investigate scrape URL, networking, timeouts, auth, and exposition body.

### 10.2. Monitoring HTTP SD Refresh Errors

Prometheus typically exposes:

```promql
prometheus_sd_http_failures_total
increase(prometheus_sd_http_failures_total[10m])
```

Other documentation and versions may also mention general refresh metrics such as `prometheus_sd_refresh_failures_total` and `prometheus_sd_refresh_duration_seconds`. **Inspect `/metrics` of your running Prometheus** to confirm exact metric names before putting them into alerting rules; internal metrics and labels can vary across versions.

A useful dashboard should include:

- HTTP SD refresh failures and discovery serving latency.
- Active/dropped target counts per job.
- `up`, `scrape_duration_seconds`, and target scrape metrics.
- Active series count and ingestion rate to detect cardinality shifts after inventory updates.

If HTTP SD fails while the old target cache remains active, many `up` metrics stay 1. Therefore, **`up` is not sufficient to monitor discovery health**.

### 10.3. Practice Query Set

```promql
# Are known targets still scrapeable?
up{job="lab-http-sd"}

# Breakdown by relabeled labels.
count by (job, env, team) (up{job="lab-http-sd"})

# Mandatory job with no remaining up series.
absent(up{job="lab-http-sd"})

# HTTP discovery errors over 10 minutes.
increase(prometheus_sd_http_failures_total[10m])

# Total series in TSDB head.
prometheus_tsdb_head_series
```

With `count by(...)`, an empty vector produces **no series**, unlike a sample containing 0. Do not use `or vector(0)` indiscriminately in "health" alerts if it could mask pipeline data loss.

## 11. Designing an HTTP SD Contract for Production

A solid service discovery endpoint should follow a clear set of design criteria:

| Area | Design question | Recommended convention |
| --- | --- | --- |
| Address | Which IP and port does Prometheus actually connect to? | Normalize hostname/IP and port, test from Prometheus's network |
| Completeness | Does a new GET reflect all targets in scope? | Consistent snapshot; do not use deltas |
| Data source | What happens when the inventory backend fails? | Return errors and telemetry, never a fake `[]` |
| Grouping | Are targets sharing labels grouped together? | Group by stable label sets |
| Labels | Which labels should become series labels? | Keep only bounded, operationally useful labels |
| Refresh | How quickly must inventory changes reflect? | Define an SLA and choose `refresh_interval` |
| Auth/TLS | Who may read and edit inventory? | Authentication, authorization, HTTPS/mTLS as needed |
| Observability | How do we detect failing or stale discovery? | Logs, latency, refresh errors, snapshot age |
| Testing | Could a contract change make targets vanish? | JSON validation, contract tests, per-job rollout |

**Snapshot principle:** On each GET, produce a complete, point-in-time consistent list. If the inventory source joins multiple tables, do not assemble responses mid-update. Also emit telemetry **for the discovery service itself**, such as returned target count, latest snapshot timestamp, and backend errors.

### 11.1. Stable Labels and Cardinality Cost

Suppose HTTP SD provides 20 instances, each emitting a Counter with 4 methods, 5 status codes, and 50 normalized routes: maximum series by multiplying dimensions could reach `20 × 4 × 5 × 50 = 20,000` for one metric if every combination appears. Adding a unique `request_id` label per request causes series counts to grow unboundedly.

Distinguish between:

- **Adding targets:** increases scraped endpoints and exporter series.
- **Adding stable labels:** improves analytical slicing, sometimes increasing series if splitting new combinations.
- **Changing stored label values:** can create new series identities even when exporter addresses remain unchanged.
- **Changing `refresh_interval`:** changes discovery load, not directly the sample count of existing targets.

### 11.2. Cost Estimates Across Different Clocks

Suppose a Prometheus instance using HTTP SD has 1,200 targets:

- `refresh_interval=60s`: one GET of the full list per minute, around 1,200 entries.
- `scrape_interval=15s`: scheduled average of roughly **80 target scrapes per second**.
- If each target has 1,000 active series, illustrative maximum total is around **1.2 million active series**, depending on actual labels and metrics.

Lowering refresh from 60s to 5s increases scheduled inventory GETs by roughly **12×**, without increasing sample time resolution. Lowering `scrape_interval` from 15s to 5s increases scheduled collections/samples by roughly **3×** if target and metric counts remain constant.

## 12. Securing Discovery Sources and Restricting Scrape Scope

Prometheus supports authenticating to HTTP SD via HTTP client mechanisms such as TLS, Basic, Authorization, or OAuth2 where supported by the version.

Example with a bearer token stored in a separate file:

```yaml
scrape_configs:
  - job_name: private-http-sd
    http_sd_configs:
      - url: https://sd.internal.example/api/v1/targets
        refresh_interval: 1m
        authorization:
          type: Bearer
          credentials_file: /etc/prometheus/secrets/sd-token
        tls_config:
          ca_file: /etc/prometheus/certs/internal-ca.pem
    relabel_configs:
      - source_labels: [__meta_role]
        regex: node
        action: keep
```

This is an **illustrative configuration**; real use requires preparing certificates, mounting secrets, DNS, file permissions, and checking Prometheus version compatibility.

Key principles:

1. HTTP SD URLs **must not be treated as secrets**. Do not embed API tokens in URLs or query strings; use proper credential mechanisms and keep them out of Git.
2. Do not allow unauthorized actors to modify the target list response. A compromised source can make Prometheus scrape **out-of-scope addresses**, risking unintended connections to internal services.
3. Validate hostnames/IPs/ports in inventory; use allowlists or appropriate network restrictions for target scraping, especially in production.
4. Protect metadata that may reveal infrastructure details; do not copy temporary metadata containing sensitive info into TSDB labels.
5. If HTTP SD goes through a proxy, ensure the proxy is permitted to reach internal endpoints and does not leak response contents.
6. Credentials for HTTP SD **are separate from** exporter credentials; configure target scrape auth independently in `scrape_configs`.

## 13. HTTP SD Troubleshooting Table

| Symptom | Possible cause | Check and resolution |
| --- | --- | --- |
| No targets visible despite HTTP SD config | Wrong DNS/URL, timeout, auth, or firewall | Send GET from Prometheus network, check Service Discovery and logs |
| HTTP 200 yet refresh still fails | Invalid JSON schema or wrong Content-Type | `curl -i`, validate JSON, check string labels |
| Target in JSON yet not active | Wrong `keep/drop` regex or target relabeling | Compare `discoveredLabels` and `labels`, `droppedTargets` |
| Target active yet `up=0` | `/metrics` endpoint error, timeout, TLS, auth, or bad exposition | Check `scrapeUrl`, `lastError`, query metrics endpoint directly |
| HTTP SD returns `[]`, `up` vanishes | Snapshot confirmed zero targets | Check upstream inventory and mandatory target policy |
| HTTP SD returns 503, old targets still appear | Prometheus uses snapshot cache | Check refresh failure metrics, inspect discovery backend |
| No targets after Prometheus restart | HTTP SD cache does not survive restarts, endpoint failing | Restore discovery and wait for successful refresh |
| Target is `127.0.0.1:9100`, Prometheus in container | Loopback points inside the container | Fix address for real network, avoid uncontrolled changes |
| Grafana chart breaks after inventory label change | Target label change creates new series | Compare labels and remove dynamic labels |
| False `absent(up)` alerts | Job is allowed to have 0 targets | Enable presence alerts only for jobs with mandatory minimum inventory |
| Series count surges | High-cardinality labels or many targets added | Inspect labels, `prometheus_tsdb_head_series`, scrape samples |
| Inventory slow | Snapshot too large, refresh too frequent, or backend overloaded | Cache, slim payload, tune refresh interval |

### Quick Investigation Workflow

1. Call **the exact discovery URL** from the Prometheus environment; inspect HTTP status, Content-Type, and full body.
2. Confirm JSON is an array with valid `targets` and `labels`, and every success returns a full snapshot.
3. Inspect **Service Discovery** to see what Prometheus received, then **Targets** to see which targets are active, dropped, or failing scrapes.
4. Check `__meta_*`, `relabel_configs`, `job`, and `instance` labels. Verify `keep/drop` regexes.
5. For active targets with `up=0`, inspect `/metrics` URL, network connectivity, auth/TLS, timeouts, and format.
6. When HTTP SD refresh fails yet targets remain, check whether the cached snapshot is stale; use discovery telemetry for backend health.
7. When recording rules/Grafana queries are empty, check time-series presence, staleness, changed labels, and PromQL windows before editing dashboards.

## 14. Exercise: Selecting Targets Using Metadata

An HTTP SD service returns:

```json
[
  {
    "targets": ["10.1.1.10:9100", "10.1.1.11:9100"],
    "labels": {"env": "prod", "__meta_role": "node", "__meta_zone": "a"}
  },
  {
    "targets": ["10.1.2.10:9100"],
    "labels": {"env": "staging", "__meta_role": "node", "__meta_zone": "b"}
  },
  {
    "targets": ["10.1.3.10:8080"],
    "labels": {"env": "prod", "__meta_role": "app", "__meta_zone": "a"}
  }
]
```

**Task:** Job `node-prod` must scrape only Node Exporters in the `prod` environment, while retaining `zone` as a regular label.

A suitable configuration:

```yaml
scrape_configs:
  - job_name: node-prod
    http_sd_configs:
      - url: https://inventory.example.internal/targets
        refresh_interval: 1m
    relabel_configs:
      - source_labels: [__meta_role]
        regex: node
        action: keep
      - source_labels: [env]
        regex: prod
        action: keep
      - source_labels: [__meta_zone]
        target_label: zone
```

With the payload above, the two selected active targets are `10.1.1.10:9100` and `10.1.1.11:9100`. The staging target is dropped by `env` and the app target is dropped by role. Afterward, still verify `up` to ensure the metrics endpoints on both nodes are reachable.

### Self-Check Questions

1. Why does HTTP SD not accept `304 Not Modified` instead of `200` with a full snapshot?
2. When inventory genuinely has zero targets, what is a valid response?
3. Why is returning `[]` when the inventory database fails harmful?
4. Does `__meta_zone` automatically become the `zone` label in TSDB?
5. Does `refresh_interval=10s` force Prometheus to scrape metrics every 10 seconds?
6. When a target is removed from JSON, why might `up` disappear rather than turn 0?
7. Why does Prometheus keep scraping old targets when HTTP SD returns consecutive errors?
8. If `up=0` happens simultaneously with HTTP SD refresh errors, which two connection paths need investigation?
9. Why is permission to edit the HTTP SD target list sensitive?
10. At which stage should application targets be filtered out of a Node Exporter job?

**Guiding answers:** (1) the contract requires 200 with the full list; (2) 200 + `[]`; (3) it wipes the previous list and targets can go stale; (4) no, it must be relabeled to a regular name; (5) no, that is the discovery schedule; (6) because the target is gone, old `up` can go stale; (7) an in-memory snapshot cache exists; (8) discovery GET and metrics GET; (9) it can direct Prometheus to connect to unauthorized addresses; (10) `relabel_configs` with `keep` or explicit scope filtering at the inventory.

## 15. Deployment Checklist

- [ ] HTTP discovery returns GET `200` with `Content-Type: application/json` and UTF-8 JSON matching an array of target groups.
- [ ] Each successful response is a **full snapshot**; `[]` is used only when there truly are no targets.
- [ ] Source data errors respond with errors and telemetry, never fabricating an empty list.
- [ ] Every target address is reachable by Prometheus on the real network.
- [ ] Label values are strings, labels are meaningful and low cardinality; `__meta_*` is properly relabeled.
- [ ] `refresh_interval` and `scrape_interval` are chosen independently based on requirements and load budget.
- [ ] TLS/auth/secrets, inventory edit permissions, and scrape destination restrictions are controlled.
- [ ] Configuration verified with `promtool check config` and JSON contract verified with `curl`.
- [ ] Checked Service Discovery, Targets, and `/api/v1/targets?state=any`.
- [ ] Monitoring exists for refresh failures and inventory freshness, independent of `up`.
- [ ] Tested three states: snapshot with targets, `[]` snapshot, and refresh failure followed by recovery.
- [ ] Reviewed impact on PromQL, recording/alerting rules, TSDB, and Grafana when targets are added/removed or labels change.

## References

- [Prometheus — Writing HTTP service discovery](https://prometheus.io/docs/prometheus/latest/http_sd/): GET/200/JSON contract, refresh, full snapshots, caching, and security.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `http_sd_configs`, `scrape_configs`, `relabel_configs`, and HTTP client properties.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/targets` and target metadata.
- [Prometheus — Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): keep, drop, and replace operations with internal labels.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): labels, metric names, and cardinality.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): how expressions and `for` affect alerts.
