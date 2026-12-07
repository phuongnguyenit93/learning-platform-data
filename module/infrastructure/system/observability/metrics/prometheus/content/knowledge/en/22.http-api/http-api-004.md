# Reading Labels, Label Values, and Series Metadata

## 1. Why read metadata via the Prometheus HTTP API?

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects time-series metrics via scraping, service discovery, and relabeling, stores them in TSDB, and then supports PromQL queries, recording/alerting rules, and Grafana dashboards. Before writing a reliable query, operators need to know **which metrics actually exist in Prometheus, which labels they carry, what values those labels have, and what each metric means**.

For instance, an HTTP error dashboard needs to filter `job="checkout"`, `code=~"5.."`. But if the actual exporter uses the `status` label instead of `code`, or the job was renamed to `checkout-api` by relabeling, the query may return an empty vector. Inspecting labels via the HTTP API helps distinguish **wrong filters** from **missing data** and avoids guessing from config filenames.

This lesson belongs to the **HTTP API** chapter and focuses on five endpoints:

```text
GET/POST /api/v1/labels
GET      /api/v1/label/<label_name>/values
GET/POST /api/v1/series
GET      /api/v1/metadata
GET      /api/v1/targets/metadata
```

A complementary query endpoint is `GET/POST /api/v1/query`, used when you need to inspect **samples near an evaluation time** rather than just series identities.

### Learning objectives

After this lesson, you can:

1. Distinguish **label names**, **label values**, **series label sets**, and **metric metadata** (`type`, `help`, `unit`).
2. Call the right endpoint using `match[]`, `start`, `end`, `metric`, `match_target`, and safe URL encoding.
3. Read JSON responses, checking `status`, `data`, `errorType`, `warnings`/`infos` before acting on them in scripts.
4. Explain why results from `/series` or `/labels` **do not prove a series currently has fresh samples**.
5. Use the API to debug service discovery, relabeling, cardinality, Grafana variables, and inconsistent metadata across exporters.
6. Design read-only queries and scripts with bounded scope that do not expose sensitive label data.

> All service, job, instance, URL, and JSON data in this lesson are **simulated examples**. The `curl` commands only run when Prometheus is deployed at the corresponding address and the user has access permission.

## 2. Four layers of information to distinguish

Suppose an exporter exposes a sample:

```text
http_requests_total{job="checkout",instance="checkout-a:8080",method="GET",code="200"} 12540
```

In Prometheus, this sample has **value** `12540` at a **timestamp**. The other components are:

| Component | Example | Question answered |
| --- | --- | --- |
| **Metric name** | `http_requests_total` | What quantity is being measured? |
| **Label names** | `job`, `instance`, `method`, `code` | What dimensions exist? |
| **Label values** | `checkout`, `GET`, `200` | What values does a dimension take? |
| **Series label set** | Metric name plus `job/instance/method/code` labels | Which specific time series is it? |
| **Metric metadata** | `type=counter`, `help=...`, `unit=...` | What type and interpretation does the quantity have? |
| **Sample** | `[timestamp, "12540"]` | What value does the metric have at query time? |

A **series** is identified by a metric name and a set of labels. In API data, the metric name is normally represented via the special label `__name__`:

```json
{
  "__name__": "http_requests_total",
  "job": "checkout",
  "instance": "checkout-a:8080",
  "method": "GET",
  "code": "200"
}
```

This object is the **series label set**, containing no timestamp or sample value yet. To read actual samples, use `/api/v1/query` or `/api/v1/query_range`; to learn a metric's type/HELP/UNIT, use `/api/v1/metadata` or `/api/v1/targets/metadata`.

### 2.1. Metadata layers diagram

```mermaid
flowchart TD
    A["Exporter exposition<br/>HELP / TYPE / UNIT, samples"] --> B["Prometheus scrape"]
    B --> C["Target relabel + metric relabel"]
    C --> D["TSDB: series label sets + samples"]
    B --> M["Metadata from target<br/>type, help, unit"]
    D --> E["/api/v1/labels<br/>List of label names"]
    D --> F["/api/v1/label/.../values<br/>Values of a label"]
    D --> G["/api/v1/series<br/>Label set of each series"]
    D --> H["/api/v1/query<br/>Sample values / query result"]
    M --> I["/api/v1/metadata<br/>Metadata by metric"]
    M --> J["/api/v1/targets/metadata<br/>Metadata with target"]
```

**Note:** the diagram shows conceptual relationships, not a claim that these endpoints always query the exact same store or use the same time window. For example, `HELP/TYPE/UNIT` metadata depends on exporter info collected by Prometheus, whereas series lists relate to the TSDB index.

### 2.2. Service discovery labels are not necessarily TSDB labels

When using Kubernetes service discovery, Prometheus may see internal labels such as `__meta_kubernetes_pod_name` during discovery. Such `__meta_*` labels exist for relabeling and **are usually not stored in the final time series**. If you want to query by Pod, you must map the desired metadata into a normal label (e.g., `pod`) following an appropriate cardinality policy.

Therefore `/api/v1/labels` returns labels in stored data, **not the complete list of target discovery metadata**. To debug labels before/after target relabeling, check the Service Discovery page or `/api/v1/targets` with each target's `discoveredLabels` and `labels`.

## 3. HTTP API map: which endpoint for which question?

| Operational question | Endpoint | Returned data |
| --- | --- | --- |
| Which **label names** does Prometheus know? | `/api/v1/labels` | Array of label name strings |
| Which **values** does the `job` label have? | `/api/v1/label/job/values` | Array of string values |
| Which series match `up{job="node"}`? | `/api/v1/series` | Array of label set objects |
| What TYPE/HELP/UNIT does `http_requests_total` have? | `/api/v1/metadata` | Object keyed by metric, each with metadata entries |
| Which target exposes metadata for that metric? | `/api/v1/targets/metadata` | Array of metadata entries with target labels |
| Is an instance `up=1` right now? | `/api/v1/query` | PromQL result, including metric and sample |
| Which targets are being scraped or dropped? | `/api/v1/targets` | Target status info, not pure series metadata |

**Do not use a single endpoint for every purpose.** A list of `instance` values may include old instances; it does not prove an endpoint is UP. Metadata saying `type=counter` does not provide request rate. And `/series` lists series identities without returning sample values.

## 4. Preparing API calls: base URL, encoding, and JSON

Prometheus's stable HTTP API resides under the base path:

```text
http://localhost:9090/api/v1
```

When calling a remote server, substitute the authorized internal/HTTPS proxy address. Do not assume a production Prometheus is publicly reachable from a laptop.

### 4.1. Successful response structure

```json
{
  "status": "success",
  "data": [
    "job",
    "instance",
    "__name__"
  ]
}
```

This is a **JSON shape illustration**, not a complete label list or fixed order. When the server has warnings/notes, responses may also contain `warnings` and `infos`.

### 4.2. Error response structure

```json
{
  "status": "error",
  "errorType": "bad_data",
  "error": "example of an invalid request",
  "data": null
}
```

This is a **simulated example**, not a verbatim Prometheus error message. The API uses appropriate HTTP status codes for input errors, execution errors, internal errors, or timeouts. A script should not merely check “body contains the word data” or “curl finished”: it must check both **HTTP status code** and the `status` field.

### 4.3. Using `curl -G --data-urlencode` to avoid character issues

PromQL selectors contain curly braces, double quotes, and special characters. Prefer using:

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="node"}'
```

`-G` places data parameters into the **URL query string** of a GET request; `--data-urlencode` properly encodes parameter names and values. With `curl -fsS`, HTTP 4xx/5xx generally yields a non-zero exit code instead of letting scripts silently treat error bodies as success.

To inspect the structure more easily if `jq` is installed:

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="node"}' \
  | jq .
```

Avoid hand-crafting URLs full of `{`, `}`, `[`, `]` because shells, HTTP tools, or reverse proxies may handle them differently. Specifically, the parameter name `match[]` is a literal name containing brackets, **not** shell array syntax.

### 4.4. Time bounds and limits

Many discovery endpoints support `start` and `end` in **RFC3339** or **Unix timestamp in seconds**, e.g.:

```text
2026-12-06T02:00:00Z
2026-12-06T03:00:00Z
```

Time parameters help **narrow the scope**, but should not be treated as a per-sample exact filtering guarantee for series metadata APIs. Some endpoints accept `limit`; capping results protects UIs/scripts but does not replace tightening selectors, and the exact syntax/meaning of `limit` varies by endpoint and version.

## 5. Listing label names with `/api/v1/labels`

**Endpoint:**

```http
GET /api/v1/labels
POST /api/v1/labels
```

The goal is to see which **label names**—such as `job`, `instance`, `code`, `method`, `namespace`, `pod`, or `le`—exist in discoverable data. The result is **not** a list of values for each label.

### 5.1. Example fetching all label names

```bash
curl -fsS 'http://localhost:9090/api/v1/labels' | jq .
```

A simulated response:

```json
{
  "status": "success",
  "data": [
    "__name__",
    "code",
    "instance",
    "job",
    "le",
    "method",
    "service"
  ]
}
```

This indicates Prometheus knows a label named `code`, **not that every metric carries `code`**. An HTTP query using `code` still needs the right metric and series set.

### 5.2. Scoping label names with a selector

To learn only the labels **related to the checkout job**, rather than pulling the whole TSDB:

```bash
curl -fsS -G 'http://localhost:9090/api/v1/labels' \
  --data-urlencode 'match[]={job="checkout"}' \
  | jq -r '.data[]'
```

**How to read:** `match[]={job="checkout"}` is a PromQL selector finding series with `job="checkout"`; the API returns the label names found in that scope.

Do not confuse `match[]` with `query=...`. `/labels` accepts **series selectors**, not arbitrary aggregate expressions like `sum(rate(...))`. When you need computed results, use `/api/v1/query`.

### 5.3. Adding a time range

```bash
curl -fsS -G 'http://localhost:9090/api/v1/labels' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  --data-urlencode 'start=2026-12-06T02:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:00:00Z' \
  | jq -r '.data[]'
```

This API supports `start`, `end`, and `match[]` to reduce scope, though due to TSDB index optimizations, it **may return label names from series that did not actually have samples in the specified interval**. Keep this detail in mind when debugging an instance that stopped earlier.

### 5.4. Two selectors with repeated `match[]`

```bash
curl -fsS -G 'http://localhost:9090/api/v1/labels' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  | jq .
```

Repeated `match[]` parameters select the **union** of series matching at least one selector; the returned set of label names may be broader than either selector alone. It is not an intersection “belonging to both `up` and `http_requests_total`.”

### 5.5. When label results miss what you expect

Suppose an app has Pod metadata in Kubernetes, yet the API does not show the `pod` label. Possibilities:

- Prometheus discovery sees `__meta_kubernetes_pod_name` but **has no rule retaining it as label `pod`**.
- The target is scraped by a different config than expected (different job, namespace, cluster).
- The label was dropped in `target relabeling` or `metric_relabel_configs`.
- The `match[]` selector, time range, or metric name did not match.
- The exporter does not actually expose the label assumed by the dashboard.

Check `/api/v1/targets`, exporter output, relabeling rules, and `/api/v1/series`. **Do not rush to change dashboards to `.*` regexes for every label**; doing so hides scope bugs and increases query cost.

## 6. Listing values of a label with `/api/v1/label/<name>/values`

**Endpoint:**

```http
GET /api/v1/label/<label_name>/values
```

This discovers **values of a specific label**. If Section 5 answers “is there a `job` label?”, this answers “does `job` have values like `checkout`, `node`, or `prometheus`?”

### 6.1. `job` label values

```bash
curl -fsS 'http://localhost:9090/api/v1/label/job/values' | jq .
```

Example:

```json
{
  "status": "success",
  "data": [
    "checkout",
    "node",
    "prometheus"
  ]
}
```

These values can populate a **job selector dropdown** in an operations tool, though dashboards or scripts must recognize this comes from TSDB and **does not guarantee all jobs are currently running healthily**.

### 6.2. `instance` values within a specific job

```bash
curl -fsS -G 'http://localhost:9090/api/v1/label/instance/values' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  | jq -r '.data[]'
```

Example output:

```text
checkout-a:8080
checkout-b:8080
checkout-old:8080
```

`checkout-old:8080` may be an old instance whose trace remains in TSDB; do not conclude a target is actively scraped merely because it appears here. Cross-check with:

```promql
up{job="checkout"}
```

or `/api/v1/targets?state=active` to distinguish historical series from currently managed targets.

### 6.3. `code` label values for HTTP metrics

```bash
curl -fsS -G 'http://localhost:9090/api/v1/label/code/values' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  | jq -r '.data[]'
```

Example result:

```text
200
404
500
503
```

To check if the system uses `status` instead of `code`, inspect the label list (Section 5), then query `/api/v1/label/status/values`. **Scoping to a specific metric via `match[]` is crucial**, because gRPC `code` values do not carry the same semantics as HTTP status codes.

### 6.4. Special `__name__` values to list metric names

Metric names are also stored as a special label in series data. You can fetch them via:

```bash
curl -fsS 'http://localhost:9090/api/v1/label/__name__/values' \
  | jq -r '.data[]'
```

This list can be huge on a Prometheus scraping many exporters. Fetching all metric names on every keystroke is inefficient in high-cardinality systems. Cache sensibly, narrow selectors whenever possible, or use appropriate search APIs **if supported by your version and feature flags**.

### 6.5. `le` values in classic histograms

```bash
curl -fsS -G 'http://localhost:9090/api/v1/label/le/values' \
  --data-urlencode 'match[]=http_request_duration_seconds_bucket{job="checkout"}' \
  | jq -r '.data[]'
```

Example:

```text
+Inf
0.1
0.3
0.5
1
```

Results are **string values**. Do not assume the returned order matches numerical bucket boundary order; applications must sort numerically if presenting ascending buckets, handling `+Inf` separately. When using `histogram_quantile()` on **classic histograms**, the `le` label is a structural part of the distribution and must not be stripped carelessly to cut cardinality.

### 6.6. Label names with special characters

For metric label names containing characters awkward in URL paths (especially `/`), current Prometheus docs describe **Values Escaping** for the `/api/v1/label/<label_name>/values` path. For instance, a label named `http.status_code` can be represented in the path as:

```text
/api/v1/label/U__http_2e_status_code/values
```

Common label names like `job`, `instance`, `pod` do not need this special encoding. Avoid building paths by concatenating untrusted input label names; follow version-accurate escaping rules to prevent errors or path injection.

## 7. Listing series label sets with `/api/v1/series`

**Endpoint:**

```http
GET /api/v1/series
POST /api/v1/series
```

Important parameters:

- **`match[]`:** at least one series selector is required, repeatable.
- **`start` / `end`:** narrows the discovery time window; the metadata index may still return series lacking samples strictly inside the window.
- **`limit`:** caps the number of returned series when supported by endpoint/version.

### 7.1. Listing `up` series of the checkout job

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  | jq .
```

Example:

```json
{
  "status": "success",
  "data": [
    {
      "__name__": "up",
      "job": "checkout",
      "instance": "checkout-a:8080"
    },
    {
      "__name__": "up",
      "job": "checkout",
      "instance": "checkout-b:8080"
    }
  ]
}
```

These two objects represent **two distinct series identities**, without indicating whether `up` is 1 or 0. Read values via `/api/v1/query?query=up{job="checkout"}` (with proper URL encoding).

### 7.2. Filtering by time and labels

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total{job="checkout",code=~"5.."}' \
  --data-urlencode 'start=2026-12-06T02:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:00:00Z' \
  --data-urlencode 'limit=1000' \
  | jq .
```

The selector finds series whose `code` matches the 5xx regex. Results are label sets like `{__name__,job,instance,code,method}`, not error totals or hourly counter increases. To calculate actual errors over a window, run a PromQL query with `increase()` or `rate()`.

### 7.3. Multiple selectors form a union of series

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  --data-urlencode 'match[]=process_start_time_seconds{job="checkout"}' \
  | jq '.data'
```

The output contains **series matching selector A or selector B**, not a JOIN between two metrics on `instance`. To combine labels/values across metrics, use PromQL vector matching or semantically explicit client-side processing.

### 7.4. When URLs get too long: use POST form

With many selectors or long filters, HTTP URLs can exceed reverse proxy limits:

```bash
curl -fsS -X POST 'http://localhost:9090/api/v1/series' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  --data-urlencode 'match[]=process_start_time_seconds{job="checkout"}'
```

`/series` supports form-urlencoded POST; do not send an arbitrary JSON body. Note that `/api/v1/label/<name>/values` is documented as **GET** in the standard API, so do not assume every endpoint accepts POST.

### 7.5. Difference between `/series` and `/targets`

An old series may linger in TSDB even after its target was removed from service discovery. `/api/v1/series` may still list that label set; conversely, `/api/v1/targets` describes **the status of targets currently managed by Prometheus and retained info on dropped targets**.

Therefore, when investigating a service:

1. Use `/series` to inspect **series identities and labels** present/previously present in data.
2. Use `/targets` or Status → Targets to inspect **active scrape targets** and their UP/DOWN health.
3. Use `/query` to check **sample values available at evaluation time**.

Do not conflate these three sources into one concept of “every live instance.”

## 8. Reading TYPE, HELP, and UNIT via `/api/v1/metadata`

A series label set only tells you **which dimensions a series has**. To learn whether a metric is a counter, gauge, or histogram and how it is documented, read **metric metadata**.

**Endpoint:**

```http
GET /api/v1/metadata
```

Common parameters:

| Parameter | Purpose |
| --- | --- |
| `metric=<name>` | Retrieve metadata only for the specified metric; omit to inspect many metrics |
| `limit=<number>` | Limit the number of metric names returned |
| `limit_per_metric=<number>` | Limit the number of metadata entries per metric name |

### 8.1. Fetching metadata for a counter

```bash
curl -fsS -G 'http://localhost:9090/api/v1/metadata' \
  --data-urlencode 'metric=http_requests_total' \
  | jq .
```

Simulated response simplified to one metric:

```json
{
  "status": "success",
  "data": {
    "http_requests_total": [
      {
        "type": "counter",
        "help": "Total number of HTTP requests processed.",
        "unit": ""
      }
    ]
  }
}
```

How to interpret:

- **`type="counter"`**: cumulative counter semantics; typically use `rate()`/`increase()` for rates/increases.
- **`help`**: descriptive text from instrumentation/exporter; useful for distinguishing requests, errors, queue size, or CPU time.
- **`unit`**: unit metadata supplied by the exporter, possibly an empty string. **Do not treat an empty string as “metric is unitless”**; many exporters omit UNIT even when metric names end in `_seconds` or `_bytes`.

### 8.2. A metric can have multiple metadata entries

In multi-exporter systems, the same metric name may be exposed by different targets with different HELP strings:

```json
{
  "status": "success",
  "data": {
    "http_requests_total": [
      {
        "type": "counter",
        "help": "All HTTP requests.",
        "unit": ""
      },
      {
        "type": "counter",
        "help": "Requests handled by the web server.",
        "unit": ""
      }
    ]
  }
}
```

The API returns a **list of unique metadata objects** for that metric name across relevant targets—not a single metadata record guaranteed accurate for every instance. If `type` or `help` differs across exporters, investigate instrumentation, library versions, or colliding metric names with distinct meanings.

**Do not resolve this by blindly picking the first entry.** Mismatched metadata can cause dashboards and alerts to sum metrics that do not mean the same thing, especially when aggregating with `sum by(job)` or combining replicas running different versions.

### 8.3. Why `/metadata` is not “every metric series currently stored”

This endpoint reflects **metadata from metrics currently scraped directly from targets by Prometheus**; it is not an inventory of all series sitting in TSDB. Historical metrics may still show up in `/series` or `/label/__name__/values` while metadata is no longer available.

Conversely, metadata can exist when a metric is known via target scraping yet **does not prove useful samples exist at query time**. To confirm current data, run `/api/v1/query`.

Specifically, metadata for metrics pushed into Prometheus via **remote write** or **OTLP push** does not necessarily appear in metadata endpoints derived from directly scraped targets. Do not interpret empty metadata as “Prometheus has never had this metric.”

## 9. Reading target-scoped metadata via `/api/v1/targets/metadata`

When two exporters expose the same metric name with differing `HELP/TYPE/UNIT`, you need to know **which target provides which metadata**.

**Endpoint:**

```http
GET /api/v1/targets/metadata
```

Parameters:

- **`metric`:** filters to one metric name; if omitted, lists metadata for multiple metrics.
- **`match_target`:** label selector matching targets, e.g., `{job="checkout"}`.
- **`limit`:** caps the number of **targets** inspected, not metric series or samples.

### 9.1. Inspecting metadata of a metric from a job

```bash
curl -fsS -G 'http://localhost:9090/api/v1/targets/metadata' \
  --data-urlencode 'metric=http_requests_total' \
  --data-urlencode 'match_target={job="checkout"}' \
  --data-urlencode 'limit=10' \
  | jq .
```

Example response:

```json
{
  "status": "success",
  "data": [
    {
      "target": {
        "job": "checkout",
        "instance": "checkout-a:8080"
      },
      "type": "counter",
      "help": "All HTTP requests.",
      "unit": ""
    },
    {
      "target": {
        "job": "checkout",
        "instance": "checkout-b:8080"
      },
      "type": "counter",
      "help": "Requests handled by the web server.",
      "unit": ""
    }
  ]
}
```

These are two metadata objects with **two different target label sets**. This lets operators identify which instances use differing descriptions to check client library versions, deployments, and actual exposition data.

### 9.2. Without filtering `metric`

```bash
curl -fsS -G 'http://localhost:9090/api/v1/targets/metadata' \
  --data-urlencode 'match_target={job="checkout",instance="checkout-a:8080"}' \
  | jq '.data'
```

When requesting metadata for multiple metrics of a target, each entry can include an extra `metric` field identifying the metric name to which the metadata belongs.

**Distinguishing `match_target` from `match[]`:**

| Endpoint | Selector parameter | Selects |
| --- | --- | --- |
| `/api/v1/series` | `match[]=http_requests_total{job="checkout"}` | Time series by metric name + labels |
| `/api/v1/labels` | `match[]=up{job="checkout"}` | Series used for label discovery |
| `/api/v1/targets/metadata` | `match_target={job="checkout"}` | **Scrape targets** by target labels |

Do not replace `match_target` with `match[]` in target metadata requests; the server may ignore unsupported parameters or raise an error depending on version.

### 9.3. Limitations and stability

Per Prometheus docs, these metadata endpoints **are marked experimental** and may change in future versions. They only return metadata from matching targets directly scraped by Prometheus, **not** all data ingested via remote-write or OTLP.

For long-term integrations, pin compatible versions, test the API contract, and handle missing or changing metadata shapes gracefully. Do not make metadata a hard dependency for an application to function when all it does is populate a dashboard tooltip.

## 10. When sample values are needed, use `/api/v1/query`

The preceding endpoints solve **name and label-set discovery**. To verify whether an instance is still scraping successfully or check counter values at an evaluation time, use **instant queries**:

```http
GET /api/v1/query
POST /api/v1/query
```

### 10.1. Reading current `up` values

```bash
curl -fsS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  | jq .
```

Example:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "checkout-a:8080"
        },
        "value": [1796522400, "1"]
      },
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "checkout-b:8080"
        },
        "value": [1796522400, "0"]
      }
    ]
  }
}
```

This is **simulated JSON illustrating the shape** of an instant vector. The `value` field is a `[Unix timestamp seconds, stringified sample value]` pair. JSON uses strings for sample values because it may need to represent special values like `NaN`, `+Inf`, and `-Inf` that have no corresponding JSON primitive number type.

**Distinction:** `instance=checkout-b:8080` appearing in `/series` does not say it is DOWN; `value="0"` in an instant query of `up` shows that **recent scraping failed** at that evaluation time.

### 10.2. Comparing current data with a historical timestamp

```bash
curl -fsS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=2026-12-06T02:30:00Z' \
  | jq .
```

`time` is the query evaluation timestamp, **not** a request to list all series with samples during that day. Instant vector selectors follow **lookback** and **staleness** rules; if no valid sample remains, the series may not appear.

### 10.3. When you want a series of values over time

```bash
curl -fsS -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'start=2026-12-06T02:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:00:00Z' \
  --data-urlencode 'step=60s' \
  | jq '.data'
```

Normal results have `resultType="matrix"` with `values` arrays. `step=60s` means Prometheus **evaluates the expression at steps 60 seconds apart**, not a requirement that samples were scraped strictly once per minute.

To count how many real samples a metric had in a window, use PromQL:

```promql
count_over_time(up{job="checkout"}[5m])
```

Do not treat the element count from `/api/v1/series` as the scrape count or sample count; it is **the count of series label sets**, not observations over time.

### 10.4. Native histogram JSON differs from float samples

For an instant vector with **native histogram samples**, query responses may include a `histogram` field instead of `value`, and range queries may include `histograms` instead of or alongside `values`. A client that only reads `result[].value[1]` cannot handle all sample types.

Label and series discovery APIs **do not change fundamentally** for native histograms: they still operate on metric names and label sets, whereas reading bucket/count/sample contents requires a query API suited to the sample type.

## 11. Choosing the right API for real operational needs

| Need | Right approach | Avoid |
| --- | --- | --- |
| Build a job dropdown in a dashboard | `/label/job/values`, scoped when needed | Fetching all series and iterating `job` labels manually |
| Build an instance dropdown for a job | `/label/instance/values?match[]=up{job="..."}` | Assuming all values are active targets |
| Find actual labels of HTTP error metrics | `/series?match[]=http_requests_total{...}` | Guessing `status`/`code` by framework |
| Check if a metric is counter or gauge | `/metadata?metric=...` | Inferring type purely from name, ignoring exporter |
| Find target with differing HELP | `/targets/metadata?metric=...&match_target=...` | Blindly picking the first metadata entry |
| Find targets failing scrapes | `/query?query=up{job="..."}` and `/targets` | Concluding from `/series` |
| Count requests in 5 minutes | PromQL `increase(counter[5m])` via `/query` | Using series count from `/series` |
| Display p95 latency | `histogram_quantile(...)` on bucket rate via `/query` | Interpreting `/metadata` as percentiles |
| Check cardinality by label | `count by(label)(metric)` and TSDB stats if needed | Dumping all label values into production logs |

## 12. Explaining empty results, historical series, and staleness

One of the biggest mistakes when reading series metadata is assuming **present in discovery API = currently has live data**.

Suppose a checkout instance was removed from service discovery at 10:00:

```text
Before 10:00:
  up{job="checkout",instance="checkout-old:8080"} had samples.

After 10:00:
  Prometheus no longer scrapes this instance.
  Historical samples may still remain in TSDB.
```

Depending on retention, data, index structure, and query time:

- `/api/v1/series` **may** still return the label set of `checkout-old:8080`.
- `/api/v1/label/instance/values` **may** still return `checkout-old:8080`.
- `/api/v1/query?query=up{job="checkout"}` at the current time **may not return** that instance due to staleness/lookback rules.
- `/api/v1/targets?state=active` will not list a target that is no longer active, even though old data remains.

Prometheus API documentation notes that label/series discovery endpoints may return data for series **without samples in the selected range**, or even series whose samples were marked deleted via the deletion API. This degree of precision is an **implementation detail**, not an absolute guarantee.

### 12.1. Time bounds are not perfect sample filters

`start=...` and `end=...` on `/labels`, `/label/.../values`, and `/series` are **metadata lookup filters**. They do not promise returning the exact list of series having at least one sample in that interval.

To verify **a series truly has samples in 10 minutes**, use PromQL:

```promql
count_over_time(up{job="checkout",instance="checkout-a:8080"}[10m])
```

To ask whether there are **completely no samples** for a specific selector in 10 minutes:

```promql
absent_over_time(up{job="checkout",instance="checkout-a:8080"}[10m])
```

For a job-wide selector, `absent_over_time(up{job="checkout"}[10m])` only reflects the case where **no series at all exist** for the job; it does not detect one lost replica while other replicas still send samples.

### 12.2. Missing metric metadata does not mean missing metric

Two symmetrical phenomena:

1. `/series` returns `http_requests_total` while `/metadata?metric=http_requests_total` is empty: the historical metric may still reside in TSDB while targets no longer expose metadata, or data arrived via remote write/OTLP.
2. `/metadata` has metadata while instant query has no samples: the target exposed metric definitions, yet no valid sample exists at query time or the selector did not match.

When debugging, inspect **series identity, target status, and current samples**, rather than looking at just one API.

### 12.3. Example cross-checking three sources

```bash
# 1) Series label sets that existed/match TSDB scope:
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  | jq '.data'

# 2) Targets currently managed by Prometheus:
curl -fsS -G 'http://localhost:9090/api/v1/targets' \
  --data-urlencode 'state=active' \
  | jq '.data.activeTargets[] | select(.labels.job == "checkout") | {health: .health, labels: .labels}'

# 3) Current samples:
curl -fsS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  | jq '.data.result[] | {metric: .metric, value: .value}'
```

In this example, `/targets` may list many active targets from other jobs; the `jq` filter selects only `checkout`. If results are empty, check both `status`/HTTP code and returned data before concluding.

## 13. Practical investigation workflows using label metadata

### 13.1. Case A — HTTP error dashboard shows no data

Grafana uses:

```promql
sum(rate(http_requests_total{job="checkout",status=~"5.."}[5m]))
```

Yet the panel is blank. Do not rush to add `or vector(0)` to turn “no data” into “zero errors.” Proceed step by step:

**Step 1 — Is the metric in the metric name list?**

```bash
curl -fsS 'http://localhost:9090/api/v1/label/__name__/values' \
  | jq -r '.data[] | select(. == "http_requests_total")'
```

**Step 2 — Which labels does this metric have?**

```bash
curl -fsS -G 'http://localhost:9090/api/v1/labels' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  | jq -r '.data[]'
```

**Step 3 — Read full label sets:**

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  | jq '.data[:5]'
```

Suppose returned series have `code="500"` and **no `status` label**. The filter `status=~"5.."` does not match series lacking `status`. The right query for this instrumentation is:

```promql
sum(rate(http_requests_total{job="checkout",code=~"5.."}[5m]))
```

**Step 4 — Check samples and scrape counts:**

```promql
count_over_time(http_requests_total{job="checkout",code="500"}[5m])
```

If the selector is correct yet `rate` is still empty, the series may have just appeared or lacks enough samples in the range; also check `up` and target health.

**Lesson:** label APIs find the **right label name**; PromQL/target status checks **current values and scrape continuity**.

### 13.2. Case B — Kubernetes Pod missing from label values

Suppose a dashboard tries to list Pods:

```bash
curl -fsS 'http://localhost:9090/api/v1/label/pod/values'
```

but the expected Pod is missing.

Check:

1. Was the target discovered by service discovery?
2. Was the target dropped by `relabel_configs` before scraping?
3. Was internal label `__meta_kubernetes_pod_name` mapped to `pod`?
4. Do ingested samples carry `pod`, or does the exporter use another label?
5. Was `/label/pod/values` scoped with the right `match[]`/time bounds?

Example of an **illustrative** relabeling rule:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
```

This rule only makes sense inside a **scrape job using Kubernetes pod discovery** where that internal label exists. Do not add a `pod` label to every metric arbitrarily if doing so explodes cardinality or violates your naming policy.

### 13.3. Case C — Same metric name interpreted differently by dashboards

Two teams deploy `http_requests_total` with different metadata:

```text
Exporter A: TYPE counter, HELP "All HTTP requests."
Exporter B: TYPE counter, HELP "Requests served after retry."
```

Both have the same type yet measure **two different populations**. If you sum them across jobs, total requests may be double-counted or semantically wrong. Run:

```bash
curl -fsS -G 'http://localhost:9090/api/v1/targets/metadata' \
  --data-urlencode 'metric=http_requests_total' \
  --data-urlencode 'match_target={job=~"checkout|gateway"}' \
  | jq '.data'
```

Then compare exporter, instrumentation, and labels. **Type/HELP/UNIT are signals to inspect, not a guarantee that series can be summed together**.

### 13.4. Case D — Label values growing abnormally

A dashboard filters on `route`. The number of `route` values jumps from ~20 to tens of thousands after a release. `/label/route/values` reveals many values, though fetching the entire list can consume resources and risk logging customer URLs.

Prefer scoping to the specific metric and job:

```bash
curl -fsS -G 'http://localhost:9090/api/v1/label/route/values' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  | jq '.data | length'
```

The count of values from the discovery API is an **exploratory signal**, not an exact active cardinality count over time. To check how many `route` values currently exist in the metric's instant vector:

```promql
count(count by (route) (http_requests_total{job="checkout"}))
```

And to see series counts per route:

```promql
count by (route) (http_requests_total{job="checkout"})
```

A common cause is using raw URLs like `/orders/12345` instead of route templates like `/orders/{id}`. Dynamic labels bloat not only API responses, but also RAM, TSDB, remote write, and PromQL costs.

## 14. Integrating with Grafana, scripts, and internal tools

### 14.1. Using labels to build dashboard dropdowns

A dashboard may have dependent `job` and `instance` variables. Conceptually:

```text
job choices:
    /api/v1/label/job/values

instance choices for selected job:
    /api/v1/label/instance/values
    match[]=up{job="<job chosen>"}
```

This is a **conceptual illustration**, not verbatim Grafana variable configuration. Grafana has its own variable query syntax depending on version/datasource. If a script calls the API directly, encode selector values and constrain them against a sensible allowlist to avoid overly broad queries.

Do not assume instance choices from label values are currently healthy instances. If a UI needs only active instances, derive the list from `/api/v1/targets` or instant query results with `up` samples, then filter/sort per product policy.

### 14.2. Reading labels in scripts with `jq`

Example printing job names one per line:

```bash
curl -fsS 'http://localhost:9090/api/v1/label/job/values' \
  | jq -er '.data[]'
```

**Note:** if there are no `job` values, `jq -e` has exit-code behavior that differs from handling an expected empty array. In important automation, **check `.status=="success"` first**, then consume data, with a dedicated branch for empty lists.

A simple contract check:

```bash
curl -fsS 'http://localhost:9090/api/v1/label/job/values' \
  | jq -e 'if .status == "success" and (.data | type) == "array" then .data else error("Unexpected Prometheus API response") end'
```

Here, `jq -e` exits non-zero when the structure is unexpected; it still does not handle a proxy returning HTML unless the HTTP layer checks Content-Type. Production scripts should include timeouts, appropriate retry/backoff, and error logs **without exposing sensitive details**.

### 14.3. A proper health check separates three questions

If building a checker for the `checkout` job:

1. **Does the job label exist in data?** `/api/v1/label/job/values`.
2. **Does the job have `up` series and which instances?** `/api/v1/series?match[]=up{job="checkout"}`.
3. **Which instances are UP right now?** `/api/v1/query?query=up{job="checkout"}`, or active target status.

If a step fails, clearly report “missing label,” “no series,” or “no current samples,” rather than collapsing everything into “service down.”

## 15. Security, performance, and API compatibility

The endpoints in this lesson are primarily **read-only APIs**, yet they still reveal system names, jobs, hostnames, namespaces, and sometimes label values containing business data. Protect them like an infrastructure management surface.

### 15.1. Never expose the Prometheus API publicly

- Expose only via trusted management networks, VPN, or policy-enforced reverse proxies.
- Configure TLS and authentication per deployment architecture; if using a proxy, verify auth paths from Grafana/clients as well.
- Scope authorization by application group: a user-facing dashboard rarely needs permission to discover **every label across the entire TSDB**.
- Never pass bearer tokens in URL query strings, as they can leak into browser history/proxy logs.
- Avoid logging verbatim series labels if they contain internal IPs, emails, user IDs, or trace IDs.
- Check and disable unnecessary **admin/write APIs**; having read-only endpoints does not make the whole HTTP server safe when exposed publicly.

**There is no need to enable the admin API** to perform the metadata/label queries in this lesson. Operators must manage the entire attack surface, not just endpoint names.

### 15.2. Cost of listing metadata

A large Prometheus can hold millions of active series. These calls need caution:

```text
GET /api/v1/series?match[]=...
GET /api/v1/label/__name__/values
GET /api/v1/label/route/values
GET /api/v1/labels
```

Some endpoints can scan large TSDB indexes, generate huge JSON responses, and stress CPU/RAM/bandwidth. **`limit` parameters do not replace proper source narrowing**; if results are capped, clients must not treat the response as complete.

Prefer:

1. Specifying a **concrete metric** or `job` before calling `/series`.
2. Using `match[]` and time ranges tight enough for the task, knowing metadata time bounds can be approximate.
3. Setting sensible client limits: timeout, response size, concurrency, and requests per second.
4. Caching relatively stable option lists instead of reloading on every keystroke.
5. Avoiding large metadata API calls on every dashboard refresh when PromQL queries/variable queries suffice.
6. Monitoring Prometheus CPU, query latency, and errors when rolling out new discovery tools.

### 15.3. Do not treat `limit` as pagination

For traditional APIs, `limit=1000` may truncate results when more than 1000 entries exist. It **does not provide a cursor or offset** for the client to fetch the next page. If you need completeness, **narrow selectors and partition queries by job/service/time**, then handle duplicates and completeness explicitly; do not assume a `page=2` parameter exists.

Experimental search APIs in some versions use different mechanics. When building integrations, prioritize **documentation for your exact Prometheus server version**, rather than inferring from other APIs or old blog posts.

### 15.4. Version stability

The core endpoints `/api/v1/labels`, `/api/v1/label/.../values`, and `/api/v1/series` are widely used parts of the HTTP API. Metadata endpoints carry stability notes and caveats in the official documentation. Additionally, some newer versions offer metric/label search endpoints enabled via `--enable-feature=search-api`; **do not assume every server enables this feature**.

For integration code:

- Check actual Prometheus version/feature flags before calling uncommon endpoints.
- Accept **optional** JSON fields like `warnings` and `infos`.
- Ignore unfamiliar new fields instead of crashing on non-breaking API extensions.
- Do not hardcode array ordering unless guaranteed by the docs.
- Test against float metrics, classic histograms, and native histograms when inspecting samples.

### 15.5. When to use HTTP GET vs. POST?

`/api/v1/labels` and `/api/v1/series` can support both GET and form POST. GET is handy for terminal testing, while with many `match[]` selectors, URLs can grow too long so form-urlencoded POST is safer.

`/api/v1/label/<label_name>/values`, `/api/v1/metadata`, and `/api/v1/targets/metadata` are documented as GET in standard docs. **Do not assume every endpoint accepts POST**, even under `/api/v1`.

## 16. Runbook: API returns wrong, missing, or oversized data

```mermaid
flowchart TD
    A["Expected label / metadata missing"] --> B{"HTTP status and JSON status=success?"}
    B -->|No| C["Check URL, auth, proxy, method,<br/>encoding, and error details"]
    B -->|Yes| D{"Right endpoint for the question?"}
    D -->|No| E["labels vs values vs series<br/>vs metadata vs query"]
    D -->|Yes| F{"Selector / time range correct?"}
    F -->|No| G["Check match[], start/end,<br/>metric, match_target"]
    F -->|Yes| H{"Data ingested properly?"}
    H -->|No| I["Check exporter, Targets,<br/>relabeling, remote-write, staleness"]
    H -->|Yes| J{"Could results be historical/other-source metadata?"}
    J -->|Yes| K["Cross-check current /query,<br/>target health, and source metadata"]
    J -->|No| L["Check limit, warnings/infos,<br/>version, and query cost"]
```

### 16.1. Basic checks in order

**Step 1: is the endpoint reachable?**

```bash
curl -fsS 'http://localhost:9090/api/v1/labels' | jq '.status'
```

If it returns 401/403, check authentication and proxy permissions; if it returns HTML instead of JSON, check base URL and reverse proxy path. Do not treat connection errors as an empty label list.

**Step 2: does the selector have the wrong metric/label name?**

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  | jq '.data[:3]'
```

**Step 3: does the exporter provide TYPE/HELP/UNIT?**

```bash
curl -fsS -G 'http://localhost:9090/api/v1/metadata' \
  --data-urlencode 'metric=http_requests_total' \
  | jq '.data'
```

**Step 4: which target supplies the metadata?**

```bash
curl -fsS -G 'http://localhost:9090/api/v1/targets/metadata' \
  --data-urlencode 'metric=http_requests_total' \
  --data-urlencode 'match_target={job="checkout"}' \
  | jq '.data'
```

**Step 5: are current samples present?**

```bash
curl -fsS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  | jq '.data.result'
```

**Step 6: if both series and metadata are missing, check the source:** target status, exporter `/metrics` body, target/metric relabeling configs, ingestion errors, and remote write/OTLP policies.

### 16.2. Quick error matrix

| Symptom | Possible cause | Action |
| --- | --- | --- |
| `/labels` returns `status=error` | Bad param, auth/route/API error | Check HTTP status, `errorType`/`error` |
| `/label/code/values` is empty | Metric does not use `code` or wrong selector | Check `/series` and `status` label |
| `/series` still lists deleted instance | TSDB index retains historical metadata | Compare `/query` and active targets |
| `/metadata` empty while metric query has data | No target metadata, remote write/OTLP, exporter omits it | Check metric source and metadata exposition |
| `/metadata` returns multiple HELPs for one metric | Exporters have inconsistent instrumentation | Check `/targets/metadata` by job/instance |
| `/targets/metadata` misses target | Wrong `match_target`, vanished target, or metadata absent | Check `/targets` and exporter |
| `/series` missing `pod` label | Discovery label `__meta_*` not kept or dropped by relabel | Check Service Discovery/target labels |
| `/query` empty while `/series` non-empty | No recent sample, staleness/lookback, or wrong selector | Check timestamp, `count_over_time`, and Targets |
| API takes seconds or times out | Overly broad selector, high series/label volume | Narrow `match[]`, time range, lower concurrency |
| HTTP 200 yet data invalid for client | Rigid shape/sample-type assumptions | Check `status`, `data`, JSON types, and warnings |
| Label values contain dynamic URLs/user IDs | High-cardinality instrumentation | Fix labels at exporter, normalize route templates |
| Results truncated missing entries | `limit` capped output | Narrow query; do not assume paging |
| Same metric name with different types | Name collision/inconsistent exporter versions | Compare target metadata and redefine semantics |

## 17. Lab: tracing a metric from label names to live samples

**Goal:** on a test Prometheus with a `checkout` job, trace a metric's label structure, list label values, read exporter metadata, and confirm live samples via query. This lab issues **read-only** requests; it does not edit TSDB or delete metrics.

### Prerequisites

- An authorized Prometheus HTTP API endpoint, assumed `http://localhost:9090`.
- A `checkout` job actively scraping metrics; if absent, substitute an actual job in your lab environment.
- `curl` and optionally `jq` in your terminal; if `jq` is unavailable, read raw JSON.
- Never run discovery queries matching all series of a production system just to complete an exercise.
- The example name `http_requests_total` may not exist by default; substitute a real metric exposed by your lab exporter.

### Step 1 — Verify HTTP API works

```bash
curl -fsS 'http://localhost:9090/api/v1/labels' | jq '.status'
```

**Expected:** string `"success"`. If it fails, check URL, proxy, TLS, permissions, and Prometheus process health.

### Step 2 — List job names

```bash
curl -fsS 'http://localhost:9090/api/v1/label/job/values' \
  | jq -r '.data[]'
```

**Observe:** locate the job you will use for the lab. If `checkout` is missing, do not blindly tweak selectors; check actual job names and target configs.

### Step 3 — Identify labels within the job

```bash
curl -fsS -G 'http://localhost:9090/api/v1/labels' \
  --data-urlencode 'match[]={job="checkout"}' \
  | jq -r '.data[]'
```

**Observe:** `instance`, `job`, `__name__`; if HTTP metrics are ingested, possibly `method`, `code`, or `status`.

### Step 4 — List instances associated with `up`

```bash
curl -fsS -G 'http://localhost:9090/api/v1/label/instance/values' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  | jq -r '.data[]'
```

**Observe:** `instance` values may show host/port or relabeled target identifiers. **Do not conclude active/healthy yet** at this step.

### Step 5 — View full label sets

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="checkout"}' \
  --data-urlencode 'limit=100' \
  | jq '.data'
```

**Observe:** each object is a series label set with `__name__="up"`. Having 2 objects means **two matching series identities**, not “two scrapes” and not yet knowing how many targets are UP.

### Step 6 — Compare with target status

```bash
curl -fsS -G 'http://localhost:9090/api/v1/targets' \
  --data-urlencode 'state=active' \
  | jq '.data.activeTargets[] | select(.labels.job=="checkout") | {labels: .labels, health: .health}'
```

**Observe:** active targets carry `health` and target labels. An old series may appear in Step 5 yet no longer be in active targets in Step 6.

### Step 7 — Read live samples

```bash
curl -fsS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  | jq '.data.result[] | {instance: .metric.instance, value: .value[1]}'
```

**Observe:** `"1"` is scrape success, `"0"` is scrape failure. Zero elements means no current sample matching the selector, **not automatically** a `0` sample.

### Step 8 — Inspect labels of a business metric

```bash
curl -fsS -G 'http://localhost:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total{job="checkout"}' \
  --data-urlencode 'limit=20' \
  | jq '.data'
```

**Observe:** identify whether the metric uses `code` or `status`, and whether `method`/`route` exist. If `http_requests_total` is missing, substitute a real exporter metric without fabricating fake metrics in Prometheus.

### Step 9 — Read TYPE/HELP/UNIT and source targets

```bash
curl -fsS -G 'http://localhost:9090/api/v1/metadata' \
  --data-urlencode 'metric=http_requests_total' \
  | jq '.data'

curl -fsS -G 'http://localhost:9090/api/v1/targets/metadata' \
  --data-urlencode 'metric=http_requests_total' \
  --data-urlencode 'match_target={job="checkout"}' \
  | jq '.data'
```

**Observe:** if two exporters publish different HELP text, pinpoint the exact instances. If metadata is absent, do not conclude the metric never existed before checking raw series/samples and ingestion paths.

### Step 10 — Verify historical metadata limitations

In an authorized and isolated lab, stop scraping one target **only in the test environment** or pick a historical instance already gone from discovery. Compare:

```text
/api/v1/series           -> label set may still remain
/api/v1/label/.../values -> label value may still remain
/api/v1/targets          -> target is no longer active
/api/v1/query            -> current sample may be absent
```

There is no need to disrupt any real service to complete this step; simply read a stale series in the lab or describe the expected results accurately.

### Lab completion criteria

The learner must be able to explain:

1. Differences between **label names**, **label values**, **series label sets**, and **metric metadata**.
2. How to select and URL-encode `match[]`, `metric`, `match_target`.
3. Why old series can still appear in discovery APIs even after targets leave active scraping.
4. How to verify metric `type/HELP/UNIT` and locate targets with differing exposition versions.
5. How to read `up` samples via `/query` without equating an `empty vector` with `up=0`.

## 18. Applied exercises with answers

### Exercise 1 — Label name or label value?

**Question:** You want to know whether Prometheus has a `namespace` label and list all namespaces. Use one or two endpoints?

**Answer:** Two different questions. Fetch **label names** via `/api/v1/labels`; fetch **values of `namespace`** via `/api/v1/label/namespace/values`, adding `match[]` to scope by metrics/jobs. A label name existing does not mean every metric carries it.

### Exercise 2 — Listing metric names via the special series label

**Question:** How do you list metric names Prometheus knows about?

**Answer:** Use `GET /api/v1/label/__name__/values`. Because a large TSDB can have huge numbers of metric names, consider scoping queries, caching, and response size. The list does not prove all metrics have fresh samples.

### Exercise 3 — Finding the right HTTP status label

**Question:** A query filtering `status=~"5.."` returns empty. `/series` for `http_requests_total` shows `code="503"` and no `status`. What do you fix?

**Answer:** Update the selector for that metric to `code=~"5.."` after verifying instrumentation, e.g.:

```promql
sum(rate(http_requests_total{job="checkout",code=~"5.."}[5m]))
```

Do not “fix” it with `status=~".*"` pretending to catch 5xx, because that regex matches series **lacking the `status` label** and yields wrong measurements.

### Exercise 4 — Multiple HELPs for one metric

**Question:** `/api/v1/metadata?metric=http_requests_total` returns two metadata objects with different HELPs. Is the API broken?

**Answer:** Not necessarily. Two targets can expose the same metric name with differing metadata. Call `/api/v1/targets/metadata` with `metric=http_requests_total` and `match_target` to identify the sources. Check instrumentation/versions; do not pick the first entry arbitrarily and treat it as universal truth.

### Exercise 5 — Old series still appears by name

**Question:** `/api/v1/series` lists `instance="checkout-old:8080"`, yet instant query `up{job="checkout"}` omits it. Is that a contradiction?

**Answer:** **No**. Series metadata may stay in TSDB/indexes even after a target leaves discovery or lacks fresh samples. Verify with active targets and `/query` staleness/lookback rules.

### Exercise 6 — Multiple `match[]` selectors

**Question:** A `/series` request includes `match[]=up` and `match[]=process_start_time_seconds`. Does it perform a JOIN of the two metrics?

**Answer:** **No**. It takes the **union** of series matching any selector. To correlate values across two metrics, use PromQL with matching keys or controlled client-side logic.

### Exercise 7 — Selecting target metadata by job

**Question:** Which endpoint checks the HELP of `go_goroutines` on targets with `job="prometheus"`?

**Answer:**

```bash
curl -fsS -G 'http://localhost:9090/api/v1/targets/metadata' \
  --data-urlencode 'metric=go_goroutines' \
  --data-urlencode 'match_target={job="prometheus"}'
```

Here `match_target` filters **target labels**; do not use the series API's `match[]`.

### Exercise 8 — No sample vs. sample equal to 0

**Question:** `/query` returns an element `up=0` in one case and an empty vector in another. Are these two situations identical?

**Answer:** **No**. `up=0` is a sample indicating Prometheus currently sees a failed scrape for the target. An empty vector means **no matching elements at query time**—possibly due to a dropped target, wrong selector, or staleness. Track expected targets to detect missing replicas.

### Exercise 9 — Route value explosion

**Question:** After deployment, the `route` label grows by 50,000 new values like `/orders/1234`. Should you cache all values for the dashboard and blame an API bug?

**Answer:** No. This signals **high-cardinality instrumentation**. Inspect the exporter source, replace raw URLs with route templates like `/orders/{id}`, and measure active series count and TSDB impact. Caching does not fix the root cause; loading the full list will bog down the UI.

### Exercise 10 — TYPE vs. live data

**Question:** `/metadata` for `process_cpu_seconds_total` returns `type=counter`. Can you immediately compute CPU% from the metadata value?

**Answer:** **No**. Metadata only describes the metric. You must query **samples** and compute `rate(process_cpu_seconds_total[5m])` (CPU-seconds/second); for percentage of capacity, normalize by actual CPU units. TYPE guides function choice, not sample values.

### Exercise 11 — GET compared to POST

**Question:** A `/series` query has hundreds of selectors and its URL exceeds proxy limits. Should you send an arbitrary JSON body or switch to a form POST?

**Answer:** For endpoints supporting POST, use `application/x-www-form-urlencoded` with repeated `match[]` fields:

```bash
curl -fsS -X POST 'http://localhost:9090/api/v1/series' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'match[]=up{job="checkout"}'
```

Also evaluate whether you can **reduce selector count or narrow scope** instead of sending massive requests. Do not assume `/metadata` also accepts POST.

### Exercise 12 — Safe response parsing

**Question:** A script only checks if JSON contains key `data`, then reads `.data[]` without checking `status`. What is the risk?

**Answer:** Error responses can contain unexpected or null `data`; data shapes vary across endpoints. Check HTTP status, `status=="success"`, and the endpoint-specific `data` type; handle `warnings`/`infos`, empty responses, and JSON parse failures before consuming data.

## 19. Production API usage checklist

| Check | Pass criterion |
| --- | --- |
| Right question? | Clearly separate label names, label values, label sets, metric metadata, and samples |
| Right endpoint? | `/labels`, `/label/.../values`, `/series`, `/metadata`, `/targets/metadata`, or `/query` |
| Valid selector? | `match[]` is a series selector; `match_target` filters target labels; `metric` selects metric metadata |
| URL encoded? | No raw selector string concatenation; use client URL encoding |
| Scope narrow enough? | Filter by job, metric, service, and appropriate time window |
| JSON validated? | Check HTTP status, `status`, `data`, `errorType`, `warnings`/`infos` if present |
| TSDB history understood? | Surviving series/label values do not imply live samples or active targets |
| Time window understood? | Metadata `start`/`end` not treated as exact proof of sample presence |
| `type/HELP/UNIT` verified? | Compare metadata, especially when metric names span exporters |
| Target metadata checked? | Identify source targets when client versions disagree |
| Remote write/OTLP recognized? | Do not treat missing target metadata as absent TSDB samples |
| Native histograms handled? | Client does not assume every instant vector element has float `value` |
| Current samples verified? | Use `/query` and `/targets` instead of `/series` alone |
| Zero/no-data handled? | Distinguish empty vector, sample 0, API error, and wrong selector |
| Resource limits enforced? | Timeout, response size, concurrency, selectors, and `limit` accounted for |
| Dynamic labels avoided? | No raw URLs/user IDs in labels causing high cardinality |
| Security policy applied? | TLS, auth, network isolation, secret hygiene, and API read permissions |
| Tested against exact version? | Client safely handles experimental/feature-flagged endpoints and new fields |
| Error handling ready? | Log HTTP code, endpoint, and error type without leaking sensitive details |

## 20. Summary and mental model

**Reading “series metadata” actually spans multiple information layers:**

```text
What label names exist?
    /api/v1/labels

What values does this label have?
    /api/v1/label/<label_name>/values

Which series carry a given label set?
    /api/v1/series

What type/HELP/UNIT does a metric have?
    /api/v1/metadata

Which target exposes that metadata?
    /api/v1/targets/metadata

What sample does the metric have right now?
    /api/v1/query

Which targets is Prometheus actually scraping?
    /api/v1/targets
```

**Three core principles:**

1. **Do not confuse discovery with live observation.** Label names, label values, and series label sets explore the TSDB index; a series appearing does not guarantee valid current samples or an active target.
2. **Do not confuse label metadata with metric metadata.** Series-identifying labels differ from metric TYPE/HELP/UNIT. When metadata diverges across targets, check per exporter rather than picking an entry at random.
3. **Use proper scope and safety policies.** Read-only GET/POST requests can still be heavy and leak infrastructure details. Bound selectors, validate JSON types, check server versions, and secure the API.

Combined with PromQL, service discovery, relabeling, Grafana, and recording/alerting rules, understanding these endpoints helps verify **what data actually exists in Prometheus and whether operational queries interpret that data accurately**.

### Official references

- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): standard reference for `/labels`, `/label/.../values`, `/series`, `/metadata`, `/targets/metadata`, and `/query`.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time series, metric names, labels, and series identity.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, selectors, lookback, staleness, and sample types.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `job`, `instance` labels, and `up` metric.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): service discovery, target relabeling, metric relabeling, and scrape configuration.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, retention, and series count impact.
- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/): HELP/TYPE and semantics of exporter-published metrics.
