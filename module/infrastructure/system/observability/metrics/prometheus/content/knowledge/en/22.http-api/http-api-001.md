# HTTP API v1 Contract and Success or Error Response Structure

## 1. Why understand the API contract before automating Prometheus?

In the **OBSERVABILITY_METRICS_PROMETHEUS** system, Prometheus scrapes time-series metrics from applications/exporters, stores them in TSDB, executes PromQL, evaluates recording/alerting rules, and commonly serves as a data source for Grafana. The **HTTP API v1** interface allows external programs to query and inspect system state over the HTTP protocol.

Typical operational scenarios:

- Dashboards issue instant or range queries to display CPU, memory, request rate, and error ratio.
- Automation tools verify after deployment that targets still exist, are `up=1`, and metrics are being collected.
- Checking the series count of a metric to investigate cardinality.
- SLO systems calculate error budget burn from Counters.
- On-call engineers inspect rules, alerts, targets, and annotations when an incident occurs.
- Internal clients handle query errors, timeouts, empty results, or warnings **without conflating** those situations.

The goal of this **HTTP API** lesson is to understand the **request/response contract**. In particular, you need to read the **HTTP status code**, **JSON envelope**, **`data` types**, and **result semantics** before deciding whether to proceed or report an error.

### After this lesson, the reader can

1. Explain the meaning of the `/api/v1` prefix, supported GET/POST methods, and URL encoding rules.
2. Read `status`, `data`, `errorType`, `error`, `warnings`, and `infos` in JSON responses.
3. Distinguish **HTTP 2xx**, **`status="success"`**, **empty results**, and **data quality**.
4. Handle `vector`, `matrix`, `scalar`, and `string` results, including native histograms.
5. Recognize `400`, `422`, `503`, and errors that can happen **before a request reaches the API handler**.
6. Write clients with query bounds, timeouts, schema validation, warning handling, and reasonable retries.
7. Practice with `curl`, `jq`, PromQL, and JSON examples without modifying production.

## 2. Four layers of an API call

Separate each layer when reading a result:

```mermaid
flowchart TD
    U["Client: curl / Grafana / service"] --> H["HTTP transport<br/>URL, method, status code, headers"]
    H --> E["JSON envelope<br/>status, data, errorType, error, warnings, infos"]
    E --> R["Endpoint-specific data<br/>resultType/result or targets/labels/..."]
    R --> S["Metrics semantics<br/>are samples fresh? labels right? complete?"]
    H -. "Proxy/TLS/gateway fail" .-> X["May not have Prometheus JSON"]
    E -. "status=error" .-> Y["Must not be treated as success"]
    S --> Z["Decision: display / alert / investigate"]
```

| Layer | What must be checked | What must not be inferred |
| --- | --- | --- |
| HTTP transport | Connectivity, TLS/HTTP working, what status code | HTTP 200 = target service is healthy |
| JSON envelope | `status` success/error, whether warnings exist | `status="success"` = fresh data exists |
| Endpoint-specific `data` | `resultType`, list of series/targets, value shape | Every `data` contains `result` |
| TSDB/PromQL semantics | Labelset, timestamp, sample count, staleness, scope | Empty vector = zero or no errors |

A good client works from **the outside in**. Do not parse `body.data.result[0].value` right away before knowing whether you received valid JSON, whether the request succeeded, and whether `resultType` matches what you expect.

## 3. The stable `/api/v1` namespace and version boundaries

According to the official Prometheus documentation, the stable HTTP API is served under the prefix:

```text
http://<prometheus-host>:9090/api/v1
```

Examples of commonly used endpoints:

| Endpoint | Purpose | Typical `data` shape |
| --- | --- | --- |
| `GET/POST /api/v1/query` | Evaluate PromQL at **one point in time** | `{resultType, result}` |
| `GET/POST /api/v1/query_range` | Evaluate PromQL across multiple points in time | `{resultType:"matrix",result:[...]}` |
| `GET/POST /api/v1/series` | Find series labelsets | Array of label objects |
| `GET/POST /api/v1/labels` | List label names | Array of strings |
| `GET /api/v1/label/<name>/values` | List values of a label | Array of strings |
| `GET /api/v1/targets` | Targets/discovery/scrape information | Object of target groups |
| `GET /api/v1/alerts` | Current alert instances | Object with alerts list |
| `GET /api/v1/rules` | Recording/alerting rule groups | Object with groups list |
| `GET /api/v1/status/buildinfo` | Server build/version | Build information object |
| `GET /api/v1/status/tsdb` | TSDB index/cardinality statistics | Statistics object |

**Not every endpoint supports both GET and POST**, and each endpoint has different parameters/schemas. A valid `GET` request on `/query` does not prove that the `/targets` endpoint also accepts the same `query` parameter.

### OpenAPI specification in newer releases

Prometheus now provides machine-readable documentation at:

```text
GET /api/v1/openapi.yaml
GET /api/v1/openapi.yaml?openapi_version=3.2
```

By default, the API specification may return OpenAPI 3.1; the `3.2` option provides additional descriptions in supported versions. **This is a server-version-dependent feature**; do not claim that every Prometheus 2.x/3.x provides the exact same endpoints or new parameters as the `latest` documentation page.

### The `v1` prefix does not mean the body never extends

The contract allows **backward-compatible additions** under `/api/v1`. Clients should:

- Accept unknown **new JSON fields**, rather than failing when encountering extra fields.
- Branch on `status`, `resultType`, and the fields actually needed.
- Not assume JSON objects have a fixed key order.
- Check the version when using experimental endpoints, query flags, or new features.

## 4. Success envelope: `status` and `data`

For standard JSON APIs, the general structure is:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

This example is **success with an empty vector result**. It **does not mean the server errored**, nor **does it mean the metric must have the value 0**.

### Basic fields

| Field | Common type | Meaning |
| --- | --- | --- |
| `status` | String | `"success"` or `"error"` |
| `data` | Endpoint-dependent | Returned data payload; query endpoints have `resultType` and `result` |
| `errorType` | String (on error) | Error category to aid classification |
| `error` | String (on error) | Detailed message, useful for debugging |
| `warnings` | Array of strings (optional) | There were issues, but the request **still returned data** |
| `infos` | Array of strings (optional) | Informational annotations about potential query issues |

**The absence of `warnings`/`infos` should not be interpreted as a “guaranteed empty array”.** These two fields are **optional** and may be completely absent. Clients should read them like `response.warnings ?? []` rather than assuming they are always present.

### JSON objects are not Prometheus exposition text

An exporter's `/metrics` endpoint uses exposition text/OpenMetrics/protobuf format depending on negotiation, and **does not** follow the JSON envelope of `/api/v1/query`. Likewise, the health endpoints `/-/healthy` and `/-/ready` are not `/api/v1` endpoints and **should not be parsed as query JSON**.

## 5. Error envelope: `status="error"`, `errorType`, `error`

When a request reaches the API handler but the input is invalid or the query cannot be executed, Prometheus returns a JSON error response:

```json
{
  "status": "error",
  "errorType": "bad_data",
  "error": "Illustrative example: invalid query parameter"
}
```

**This is a structurally illustrative payload**, not a fixed verbatim Prometheus error message. The exact `errorType`/`error` values depend on the endpoint, server version, and root cause.

### `data` may still be present when `status="error"`

The API documentation notes that `data` may contain additional information **even in an error response**. Therefore, you cannot use the logic:

```text
If data exists => request succeeded.
```

Replace it with:

```text
If status == "success" => evaluate data + warnings + infos.
If status == "error"   => handle error by errorType/error,
                          data (if present) is supplemental info only.
If status is other     => contract / version / proxy error.
```

**Do not treat an error response containing `data` as a complete result** for updating SLOs/alerts. Some error types may include diagnostic information, but systems should not “salvage” an unvalidated result and record it as good metrics.

## 6. HTTP status codes differ from `status` in JSON

The HTTP codes described in the Prometheus API documentation:

| HTTP code | API meaning | How the client should react |
| --- | --- | --- |
| **2xx** | Request reached the API successfully | Parse JSON and verify `status="success"` |
| **400 Bad Request** | Missing/invalid parameter | Fix query params, URL encoding, or value types |
| **422 Unprocessable Entity** | Expression cannot be executed | Fix PromQL/vector matching/execution limits depending on the error |
| **503 Service Unavailable** | Query timed out or was canceled | Check server load/timeout; retry with bounds when appropriate |
| **Non-2xx other** | May have failed before reaching API handler | Do not assume the body is Prometheus JSON |

An example of a `503` returned by the API handler:

```json
{
  "status": "error",
  "errorType": "timeout",
  "error": "Illustrative example: query exceeded time limit"
}
```

**Do not assume every HTTP 503 has `errorType="timeout"`.** A proxy, gateway, load balancer, or server may return an HTML/text body when the request never reached the handler.

### Trap: checking only HTTP 200 is not enough

Two verification steps are needed:

1. **Transport/protocol:** Is the HTTP code 2xx? Are Content-Type and body in the expected JSON API format?
2. **Application contract:** Is `status` `"success"`? Does `data` match the endpoint? What do `warnings`/`infos` say?

Clients should report structured errors including `HTTP status`, `errorType`, a sanitized `error` message, and an internal request identifier if available. **Do not log Authorization headers, cookies, queries containing secrets, or sensitive content**.

## 7. `warnings` and `infos`: data may still be returned, but warnings must be read

Illustrative payload example:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"job": "api", "instance": "api-1"},
        "value": [1704067200, "0.27"]
      }
    ]
  },
  "warnings": [
    "Illustrative example: part of the data could not be used"
  ],
  "infos": [
    "Illustrative example: some samples require checking how the query is written"
  ]
}
```

**These two warning strings are examples only**, not verbatim quotes from Prometheus. Real cases may involve native histogram sample types, remote data, aggregations, or interpolation notes.

### Why does “success + warnings” need its own policy?

- `status="success"`: the request finished processing and may have results.
- `warnings`: some issues **did not prevent overall execution**; `data` still contains the collected results.
- `infos`: informational notes about risks/potential confusion, possibly including false positives.

Do not equate `warnings` with `error`. However, for audit/SLO reporting, you may need a rule stating that **a warning about missing critical samples disqualifies the result from being conclusive**.

| Context | When warnings are present |
| --- | --- |
| Grafana investigation dashboard | Display the value **and** a warning indicator |
| Post-deploy automation | Can record `degraded` and require cross-checking if the warning is relevant |
| Official SLO/budget calculation | Do not ignore when incomplete data is possible |
| Experimental native histogram queries | Check sample type, schema, and dropped series |

**Do not automatically treat every info annotation as a production incident**. Classify by content, endpoint, impact level, and version.

## 8. Instant query: `GET /api/v1/query`

Endpoint:

```http
GET /api/v1/query?query=up
```

Common parameters:

| Param | Meaning | Example |
| --- | --- | --- |
| `query` | PromQL expression to evaluate | `up{job="api"}` |
| `time` | Evaluation timestamp, optional | `2024-01-01T00:00:00Z` or `1704067200` |
| `timeout` | Positive timeout, capped by server config | `10s` |
| `limit` | Maximum number of returned series for vector/matrix | `1000` |
| `lookback_delta` | Override lookback for **this request** | `5m` |
| `stats` | Can request query statistics | `true` or `all` |

Advanced parameters such as `cost`, `max_series`, and `max_samples_read` only apply on versions/configurations with the `query-cost` feature enabled. Do not hardcode them into code meant for all Prometheus servers without checking the server version.

### Stable example using an expression that needs no TSDB metrics

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(1)' \
  --data-urlencode 'time=2024-01-01T00:00:00Z'
```

The JSON result has a structure similar to:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {"metric": {}, "value": [1704067200, "1"]}
    ]
  }
}
```

`vector(1)` creates a **label-less** element; it does not read a metric from TSDB. Because it uses a fixed evaluation time, the example can be easily tested on any Prometheus supporting standard PromQL.

**Key distinction:** if you call `query=up` and see no series, it can be the vector `[]`. A successful HTTP request does not make a non-existent target appear.

## 9. Range query: `GET /api/v1/query_range`

This endpoint evaluates **the same instant-vector expression** over a sequence of evaluation times:

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=vector(1)' \
  --data-urlencode 'start=2024-01-01T00:00:00Z' \
  --data-urlencode 'end=2024-01-01T00:00:30Z' \
  --data-urlencode 'step=15s'
```

Result format:

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {},
        "values": [
          [1704067200, "1"],
          [1704067215, "1"],
          [1704067230, "1"]
        ]
      }
    ]
  }
}
```

### Three key parameters

- `start`: starting evaluation timestamp, **inclusive**.
- `end`: ending evaluation timestamp, **inclusive** if aligned with the step grid.
- `step`: resolution **of the query**, as a duration like `15s` or float seconds.

`step=15s` **does not require Prometheus to scrape every 15 seconds**. Prometheus evaluates at the query timestamps, using source samples selected according to lookback/range selector and staleness.

### Query window differs from `rate` window

```promql
sum by (job) (
  rate(http_requests_total[5m])
)
```

When calling `query_range` on this expression:

- `step=30s` determines that one point is generated on the graph every **30 seconds**.
- `[5m]` determines that each point uses **5 minutes of source Counter data** to compute the rate.

Do not take the number of points in the matrix response as the **number of collected scrapes**, and certainly do not take it as the **number of requests**.

## 10. `data.resultType`: determines what type the parser must read

For the two query endpoints, `data` is typically:

```json
{
  "resultType": "vector",
  "result": []
}
```

`resultType` has one of four PromQL types:

| `resultType` | Semantics | `result` |
| --- | --- | --- |
| `vector` | Instant vector, multiple time series at one evaluation time | Array of `{metric,value}` or `{metric,histogram}` elements |
| `matrix` | Series with sequences of samples over multiple timestamps | Array of `{metric,values}` and/or `{metric,histograms}` |
| `scalar` | A single numeric value at one timestamp | Pair `[timestamp,"value"]` |
| `string` | A string value at one timestamp | Pair `[timestamp,"string"]` |

For example, `time()` returns **scalar**; `vector(time())` returns **vector**. An instant query does not always return a vector, so you cannot hard-code `result[0].metric` for every `/api/v1/query`.

With `query_range`, the expression output is represented as a `matrix` across evaluation steps. Clients should check **both the endpoint and `resultType`** before plotting charts.

## 11. `vector`: each element has `metric` and `value`

Hypothetical response example for `up{job="api"}`:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "api",
          "instance": "api-1:8080"
        },
        "value": [1704067200, "1"]
      },
      {
        "metric": {
          "__name__": "up",
          "job": "api",
          "instance": "api-2:8080"
        },
        "value": [1704067200, "0"]
      }
    ]
  }
}
```

**This is an illustrative JSON example**, not a claim that a system had these targets on 2024-01-01.

Breaking down one element:

- `metric`: object containing **the metric name if preserved under `__name__`** and regular labels.
- `value[0]`: Unix timestamp of the result sample, **in seconds**.
- `value[1]`: sample value sent as a **string**.

A vector may contain multiple series by `job`, `instance`, `cluster`, or other labels. **Do not rely on vector element ordering**, because the API does not guarantee a fixed order unless the PromQL expression uses appropriate sorting.

### `__name__` can be dropped while the result is completely valid

```promql
up{job="api"} * 100
```

The result may contain:

```json
{
  "metric": {"job":"api","instance":"api-1:8080"},
  "value": [1704067200, "100"]
}
```

The metric name is dropped due to the arithmetic operation, **not because the API lost data**. If you want a stable display label in Grafana, use `job/instance` or create a recording rule for the new quantity.

## 12. `matrix`: an element has multiple `values` over time

`matrix` usually comes from `query_range`:

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {"__name__":"up","job":"api","instance":"api-1:8080"},
        "values": [
          [1704067200, "1"],
          [1704067215, "1"],
          [1704067230, "0"]
        ]
      },
      {
        "metric": {"__name__":"up","job":"api","instance":"api-2:8080"},
        "values": [
          [1704067200, "1"],
          [1704067215, "1"],
          [1704067230, "1"]
        ]
      }
    ]
  }
}
```

### Distinguishing the schema from `vector`

| Vector | Matrix |
| --- | --- |
| One `value` pair per series at evaluation time | Array `values` of multiple pairs per series |
| `resultType="vector"` | `resultType="matrix"` |
| Common for instant queries | Common for range queries |
| Does not need `start/end/step` | `query_range` requires `start/end/step` |

### Do not assume all series have the same number of points

A series may be created later, lose data, become stale, or fail to match the expression at every step. Therefore, in a matrix:

- Series A may have three points.
- Series B may have only one point.
- Series C may **not appear** in the result.

Clients should not take `result[0].values.length` as the common point count for all series. Align by **timestamp** and represent missing data according to policy, without inserting 0s on your own.

## 13. `scalar` and `string`: no `metric` object

### Scalar

Query:

```promql
time()
```

If evaluated at 2024-01-01 00:00:00 UTC, the response has the form:

```json
{
  "status": "success",
  "data": {
    "resultType": "scalar",
    "result": [1704067200, "1704067200"]
  }
}
```

The first number is the timestamp of the returned point; the second stringified number is the **expression value**. With `time()`, both numbers match in this example **because the expression returns the evaluation time**, not because every scalar has a value equal to its timestamp.

### String

According to the result format contract, `string` has the form:

```json
{
  "status": "success",
  "data": {
    "resultType": "string",
    "result": [1704067200, "example"]
  }
}
```

This is a **schema example**, not a claim that a normal numeric PromQL query will return a string. A general-purpose client should have a branch handling `string` when an endpoint returns this type, though most real-world metrics queries are vector, matrix, or scalar.

**Do not write a parser that always accesses `response.data.result[0].metric`**: for scalar/string, `result[0]` is a **timestamp**, not a time series object.

## 14. Native histograms: `histogram` and `histograms` differ from `value`

Prometheus supports native histogram samples. In HTTP query responses:

- For an **instant vector**, an element may use `histogram: [timestamp, histogram_object]` instead of `value`.
- For a **matrix**, an element may use `histograms: [[timestamp, histogram_object], ...]` instead of or alongside `values` at different timestamps.
- **At a single timestamp on the same series**, there is only one sample type: float **or** histogram.

JSON example **illustrating the schema**, not an actual Prometheus result from a client library:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"__name__":"http_request_duration_seconds","job":"api"},
        "histogram": [
          1704067200,
          {
            "count": "3",
            "sum": "0.7",
            "buckets": [
              [0, "0.1", "0.2", "2"],
              [0, "0.2", "0.4", "1"]
            ]
          }
        ]
      }
    ]
  }
}
```

The `histogram_object` contract includes `count`, `sum`, and `buckets`. Each bucket entry describes the boundary rule, left boundary, right boundary, and bucket count.

| Bucket rule | Left boundary | Right boundary |
| --- | --- | --- |
| `0` | Open (exclusive) | Closed (inclusive) |
| `1` | Closed | Open |
| `2` | Open | Open |
| `3` | Closed | Closed |

### Pitfall when upgrading clients

A parser that only knows `metric.value[1]` will fail on or skip native histograms. When reading histograms:

1. Check `resultType`.
2. Check whether `value` or `histogram` is present for vector.
3. Check whether `values` or `histograms` is present for matrix.
4. Verify library/Grafana/remote backend support for sample types.
5. Do not apply `Number(sample.histogram)` as if it were a float.

For p95 goals, you do not necessarily need to parse buckets yourself: you can ask Prometheus to compute a **float** via `histogram_quantile()`, if the query is properly designed.

## 15. Timestamp and sample value: number or string?

Prometheus documentation defines:

- **Input timestamp**: RFC3339 or Unix timestamp **in seconds**, optionally with a fractional part.
- **Output timestamp**: Unix timestamp **in seconds** as a JSON number.
- **Float sample value**: JSON **string**, to support special values that JSON cannot represent as numbers (`NaN`, `Inf`, `-Inf`).

Example:

```json
{
  "metric": {"job":"api","instance":"api-1"},
  "value": [1704067200.125, "12.5"]
}
```

Where:

- `1704067200.125` is **seconds since Unix epoch** with millisecond precision.
- `"12.5"` is a **string**, interpreted numerically by the client.

### Do not pass Unix seconds directly to JavaScript `Date`

JS `Date` expects **milliseconds**:

```javascript
const tsSeconds = 1704067200.125;
const iso = new Date(tsSeconds * 1000).toISOString();
// 2024-01-01T00:00:00.125Z
```

If you forget to multiply by 1000, the date will be near 1970 and can easily be mistaken for Prometheus clock skew.

### Special values and NaN

```text
If sample.value[1] is "NaN":
  Must not be rendered as 0.
If sample.value[1] is "Inf" or "-Inf":
  Must not re-run JSON.parse on that field as a JSON number.
If sample is absent:
  Must not synthesize a fake sample with value=0.
```

Ideally, the client preserves the raw string for debugging and uses an explicit parser when calculations are needed; check `Number.isFinite`/special types before charting. **Do not coerce “non-finite = 0”** because it hides SLO/telemetry errors.

## 16. HTTP API `data` does not always contain `resultType`

Examples:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/labels'

curl -fsS 'http://127.0.0.1:9090/api/v1/label/job/values'

curl -fsSG 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=up'
```

A `/labels` result might be:

```json
{
  "status": "success",
  "data": ["__name__", "instance", "job"]
}
```

A `/label/job/values` result might be:

```json
{
  "status": "success",
  "data": ["api", "node", "prometheus"]
}
```

A `/series` result might be:

```json
{
  "status": "success",
  "data": [
    {"__name__":"up","job":"api","instance":"api-1:8080"},
    {"__name__":"up","job":"api","instance":"api-2:8080"}
  ]
}
```

**These are examples with hypothetical data**: all three successful endpoints have `status/data`, but `data` is an **array**, without `resultType`. `/targets`, `/rules`, `/alerts`, and `/status/buildinfo` return **different objects** altogether.

### The series list does not guarantee a current sample

`/series` and metadata endpoints may return labelsets **of series that have no samples in the selected time range**, or metadata from series whose samples were deleted. The scope of additional metadata can vary by implementation. Do not use “appeared in `/series`” as proof that “the target is live and scraping successfully.”

To check target health, use the proper `/targets` source and query `up` at evaluation time, alongside the expected service discovery/target inventory.

## 17. Repeated query params and URL encoding

Parameter names that can be repeated are marked with `[]` in the API docs, for example `match[]`.

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="api"}' \
  --data-urlencode 'match[]=process_start_time_seconds{job="prometheus"}' \
  --data-urlencode 'start=2024-01-01T00:00:00Z' \
  --data-urlencode 'end=2024-01-02T00:00:00Z'
```

Two `match[]` parameters are interpreted as **two selectors**. If constructing the query string manually:

```text
match%5B%5D=up%7Bjob%3D%22api%22%7D
```

that is how special characters `[]{}="` are URL-encoded. **Do not make users encode manually** if an HTTP library or `curl --data-urlencode` already handles it.

### Why is proper encoding necessary?

PromQL often contains `{ } [ ] ( ) = ~ + / &` and spaces. In a URL, `&` separates parameters, `+` can be decoded as a space in form encoding, and `#` starts a URL fragment. A truncated or altered query may return **HTTP 400** or an unintended result.

**Do not concatenate URL strings** from unencoded PromQL expressions, especially when expressions are constructed from user input parameters.

## 18. Using POST with form encoding for long queries

Prometheus supports POST for query endpoints, sending params in the body with:

```http
Content-Type: application/x-www-form-urlencoded
```

Example:

```bash
curl -fsS -X POST 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) (rate(http_requests_total[5m]))' \
  --data-urlencode 'time=2024-01-01T00:00:00Z' \
  --data-urlencode 'timeout=10s'
```

POST is advantageous when a query is very long, avoiding client/proxy URL length limits. **Do not switch on your own to a JSON body** like:

```json
{
  "query": "up",
  "time": "2024-01-01T00:00:00Z"
}
```

because the `/query` endpoint is specified to accept **URL-encoded form parameters**, not this JSON POST body contract.

### A POST query does not mean “writing to TSDB”

`POST /api/v1/query` uses POST to **transport query parameters**; it is still inherently a read query. Other management/write endpoints carry their own permissions and risks—do not infer that “every POST in Prometheus is read-only.”

## 19. `query_range` is not a raw sample export endpoint

Range query:

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(http_requests_total{job="api"}[5m])' \
  --data-urlencode 'start=2024-01-01T00:00:00Z' \
  --data-urlencode 'end=2024-01-01T01:00:00Z' \
  --data-urlencode 'step=30s'
```

Returns **PromQL results at each evaluation step**, not all raw samples held by TSDB. A metric scraped every 15 seconds but queried over a range with a 30-second step will have **fewer evaluation points**.

If you want to inspect raw samples within a window at the query level, you can use a **range selector** like `metric[5m]` in an instant query and receive a matrix result; however, do not confuse that with a “full TSDB export” API guaranteeing paging/continuation. Querying many series and wide windows can hit query limits and retention.

### Evaluation time and sample timestamp

In an instant query:

```promql
time() - timestamp(up{job="api"})
```

the value indicates **the age of the selected sample** relative to the evaluation time. A successful API call can return an empty vector if the target is stale or outside the lookback window, even though historical data still exists in TSDB.

## 20. `limit`, `timeout`, `lookback_delta`, and query statistics

### `limit` does not reduce samples read

`limit=100` caps **the number of returned series** for vector/matrix, not the number of samples per series, and **does not guarantee the query engine saves all computation work**. If results are truncated, dashboards might mistakenly assume only 100 targets exist.

### `timeout` does not raise server limits

`timeout=30s` is only a request; the server enforces an effective timeout limit, and the client/network have their own timeouts. If the server has a lower limit, a larger parameter **cannot force** the query to run longer. Similarly, the client may abort the connection before Prometheus finishes.

### `lookback_delta` has semantic impact

`lookback_delta` changes the lookback **for that request**. Increasing lookback may cause an old sample to appear in an instant query when there is no stale marker, but **does not make the exporter scrape fresh data** and does not recover samples that failed ingestion. Do not use it to mask telemetry incidents.

### `stats` and cost profiling

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up' \
  --data-urlencode 'stats=all'
```

Supported versions may return `data.stats` containing query timing statistics, samples read/touched, and per-step info. **This is an optional extra field**; standard parsers should continue reading `data.resultType`/`data.result` normally.

Features like `query_cost`, `query_range_cost`, `cost=true`, and `max_series`/`max_samples_read` limits may require the `query-cost` flag and differ by version. Do not treat them as mandatory HTTP API v1 requirements across all servers.

## 21. Exception: not every modern endpoint uses a single JSON object

The **standard JSON endpoints** of `/api/v1` use the `{status,data,...}` envelope. However, newer versions may have **experimental streaming endpoints** with their own format.

For example, the **experimental search API** group, when `--enable-feature=search-api` is enabled, may return:

```text
Content-Type: application/x-ndjson

{"results":[{"name":"http_requests_total","type":"counter","help":"Total HTTP requests."}]}
{"status":"success","has_more":false}
```

That is **newline-delimited JSON (NDJSON)**, not a single envelope object. A mid-stream error may appear on the last line; an error before the stream starts may be a regular JSON error envelope.

**Architecture takeaway:** The contract is always tied to **endpoint + content type + version**. Do not assert that every URL starting with `/api/v1` must have `body.data` just like `/query`.

When building a generic client, apply the envelope parser to endpoints known to use the JSON envelope and apply a **dedicated stream parser** to experimental endpoints that you actually enable.

## 22. Proxy, authentication, TLS, and network errors: JSON is not guaranteed

A reverse proxy or ingress placed in front of Prometheus may return:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html

<html><body>Bad Gateway</body></html>
```

Or:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"message":"Unauthorized"}
```

**These two examples are not JSON responses generated by the Prometheus API handler.** A client that blindly writes `response.json().errorType` will get `undefined` or crash.

### Common causes

| Error layer | Symptoms | Diagnostic direction |
| --- | --- | --- |
| DNS/TCP | Connection refused, timeout | Host, port, service discovery/network policy |
| TLS | Certificate validation failed | CA/trust store, hostname, expiry |
| AuthN/AuthZ | 401/403 | Credentials, reverse proxy, RBAC |
| Proxy/ingress | 502/504, HTML body | Upstream routing, server load/timeout |
| API input | 400 and error JSON | Missing/invalid query/start/end/step |
| Query execution | 422 and error JSON | PromQL, vector matching, query-cost limits |
| Server query timeout | 503 and error JSON (if reaching handler) | Query complexity, timeout, and server health |

### Do not disable TLS verification as a “fix”

Do not use `curl -k` or `verify=False` as a default workaround. In production, connections must verify certificates against the appropriate CA/hostname and manage credentials securely. Never put bearer tokens in documentation, logs, query parameters, or screenshots.

## 23. Robust client algorithm: check HTTP, parse body, and classify errors

An automation client should follow this processing flow:

```mermaid
flowchart TD
    A["Send HTTP request<br/>timeout + URL/form encoding"] --> B{"HTTP response received?"}
    B -->|No| N["TransportError<br/>DNS / TLS / timeout / canceled"]
    B -->|Yes| C{"Content type / body<br/>parseable as JSON?"}
    C -->|No| P["NonPrometheusResponse<br/>proxy/HTML/text"]
    C -->|Yes| D{"Envelope.status"}
    D -->|error| E["APIError<br/>HTTP code + errorType + error"]
    D -->|success| F{"HTTP status 2xx<br/>and endpoint schema valid?"}
    D -->|other| Q["Protocol/SchemaError"]
    F -->|No| Q
    F -->|Yes| G["Read warnings/infos"]
    G --> H["Read data by endpoint/resultType"]
    H --> I["Success / Empty / Degraded<br/>by policy"]
```

**Pseudocode**, library-agnostic:

```text
request = build_request(method, endpoint, encoded_parameters)
response = send_with_transport_timeout(request)
if network_error:
    return TransportError(cause)

if endpoint_expects_ndjson:
    return parse_ndjson_contract(response)  # only for known endpoints

parsed = parse_json_if_possible(response.body)
if parsed is not an object:
    return HttpOrProxyError(response.status, safe_body_excerpt)

if parsed.status == "error":
    return ApiError(
        http_status=response.status,
        type=parsed.errorType,
        message=parsed.error,
        extra=parsed.data if present
    )

if response.status is not 2xx or parsed.status != "success":
    return ProtocolError(response.status, parsed.status)

assert_schema_for_endpoint(parsed.data)
warnings = parsed.warnings or []
infos = parsed.infos or []
return Success(data=parsed.data, warnings=warnings, infos=infos)
```

### Classifying success into three internal states

A dashboard system can define internal states:

| Internal state | When? | Example |
| --- | --- | --- |
| `SUCCESS_WITH_DATA` | `status=success`, result has samples and no blocking warnings | `up` has two targets |
| `SUCCESS_EMPTY` | `status=success` but result is empty | Metric not yet instrumented or stale |
| `SUCCESS_DEGRADED` | `status=success`, significant warning present | Some series were dropped |
| `API_ERROR` | `status=error` | bad_data/execution/timeout |
| `TRANSPORT_ERROR` | No valid API JSON | TLS, proxy 502, DNS |

These names are **illustrative internal definitions**, not official Prometheus `status` values. Only `"success"` and `"error"` are `status` values specified by the API docs.

## 24. JavaScript parser example: basic envelope handling

This is a **Node.js example with `fetch`**, running in a trusted client environment already authorized to call Prometheus; it is not code meant to be executed inside the lesson.

```javascript
async function queryInstant(baseUrl, expression, evalTime) {
  const url = new URL('/api/v1/query', baseUrl);
  url.searchParams.set('query', expression);
  if (evalTime !== undefined) {
    url.searchParams.set('time', String(evalTime));
  }

  let response;
  try {
    response = await fetch(url, {
      signal: AbortSignal.timeout(10000),
      headers: { Accept: 'application/json' }
    });
  } catch (cause) {
    throw new Error('TRANSPORT_ERROR', { cause });
  }

  let body;
  try {
    body = await response.json();
  } catch (cause) {
    throw new Error(
      'NON_JSON_RESPONSE: HTTP ' + response.status,
      { cause }
    );
  }

  if (!body || typeof body !== 'object') {
    throw new Error('INVALID_API_ENVELOPE');
  }

  if (body.status === 'error') {
    const kind = String(body.errorType || 'unknown');
    throw new Error(
      'PROMETHEUS_API_ERROR: HTTP ' + response.status + ' / ' + kind
    );
  }

  if (!response.ok || body.status !== 'success') {
    throw new Error('UNEXPECTED_API_STATUS: ' + response.status);
  }

  if (!body.data || typeof body.data !== 'object') {
    throw new Error('INVALID_QUERY_DATA');
  }

  if (!['vector', 'matrix', 'scalar', 'string']
       .includes(body.data.resultType)) {
    throw new Error('UNKNOWN_RESULT_TYPE');
  }

  return {
    resultType: body.data.resultType,
    result: body.data.result,
    warnings: Array.isArray(body.warnings) ? body.warnings : [],
    infos: Array.isArray(body.infos) ? body.infos : []
  };
}
```

### Strengths and gaps of the example

**Strengths:** encodes query params with `URLSearchParams`, checks transport, parses JSON, distinguishes API error from success, preserves `warnings`/`infos`.

**Incomplete for direct production use:** does not validate `result` shape per type; does not log/sanitize request context; does not implement retry/backoff; does not handle authentication, proxy, or timezone normalization; `AbortSignal.timeout` requires Node/runtime support.

For production clients, use a suitable HTTP/Prometheus API library with **schema tests**. Do not pass user-supplied Prometheus URLs into a server-side client without an allowlist to prevent SSRF.

## 25. Retry, timeout, error budget, and query load

### Controlled retries

- `400` due to invalid parameters: **do not retry the exact same request**; fix the input.
- `422` due to unexecutable query: usually requires fixing PromQL/reducing complexity, not infinite retries.
- `503` or transient network errors: **may** retry a bounded number of times with exponential backoff + jitter if endpoint/idempotency permits.
- `429` from proxy/rate limit: follow proxy policy, honoring `Retry-After` if present.

### Timeout at three layers

1. **Client transport timeout**: e.g. 10 seconds for fast dashboards.
2. **HTTP API `timeout`**: requests query timeout, cannot override server configuration.
3. **Server/proxy limits**: query timeout, concurrency, URL/body limits, rate limit.

If the client timeout is 5s while Prometheus allows 30s, the client may cancel before the server returns a result. A query taking 30s on the server does not mean “Prometheus is down”—it may simply touch too many series or span too wide a range.

### Avoid turning observability into an outage cause

A dashboard polling 30-day range queries with `step=1s` can create massive load. Instead:

- Choose `step` suited to the actual resolution needed.
- Use recording rules for repeatedly queried expressions whose semantics have been QA'd.
- Bound series count, window length, and concurrent queries.
- Monitor query timings/stats, memory/CPU, and TSDB health.
- Configure rate limiting at the proxy if needed.

**Do not use unbounded retries** on 503 queries: it can amplify the overload causing the timeouts.

## 26. Common misconceptions about API result meaning

| Observation | Correct interpretation | Incorrect interpretation |
| --- | --- | --- |
| HTTP 200, `status=success`, `result=[]` | Valid query, no series selected | “All targets are up and there are 0 errors” |
| HTTP 200, `status=success`, non-empty `warnings` | Data returned, but there are issues to read | “Since it's 200, data must be complete” |
| `up=0` present in vector | Target still monitored, scrape failed | Target metric does not exist at all |
| No `up` series for job | Empty selector/stale target/dropped from discovery | Definitely has `up=0` |
| `/series` has labelset | Metadata/index indicates identity existed | Series is definitely live right now |
| `value[1]="NaN"` | Non-finite sample | Number 0 |
| `resultType="scalar"` | Single timestamp/value pair | Array of `{metric,value}` |
| `resultType="matrix"` | Evaluated samples across steps | Complete set of raw scrapes |
| Native sample has `histogram` | Composite histogram, not a float | Can access `value[1]` |
| HTTP 502 HTML | Proxy/upstream error | `errorType` error from API handler |
| Query has `limit=100` | Result may be truncated | Exactly 100 series exist in TSDB |
| Query returns success quickly | Engine returned a response | Business/SLO data is complete |

The last point is especially important operationally: **HTTP contract correctness is not sufficient to prove telemetry completeness**. Valid PromQL can read the wrong metric source, lack a `region` label, miss timed-out clients, or measure only one replica.

## 27. Checking API info in Prometheus UI, Grafana, and alerting

### Prometheus expression browser

Run `up` in Table view and compare labels/timestamps against the `/api/v1/query` JSON response. With Graph view, note that the browser calls `query_range` with a `step` different from the scrape interval.

### Grafana

Grafana's Prometheus data source uses the appropriate query endpoints. If a panel reports “No data”:

1. Check whether the query actually returns `result=[]`.
2. Check the time range/step and data source URL.
3. Check `warnings`/`infos` in the query inspector if displayed.
4. Distinguish HTTP errors from PromQL selecting no series.
5. Check scrape, lookback, staleness, labels, and retention.

### Alerting rules

An alerting `expr` uses PromQL vector semantics: **every surviving vector element can become an alert instance**, even with value 0 if `bool` was accidentally used. A successful HTTP `/query` with `result=[]` does not fire an alert; this also happens when a metric disappears.

To diagnose alerts:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
```

Do not apply `.data.resultType` to `/alerts` or `/rules`: they have their own data schemas. Alertmanager also has its own API, separate from Prometheus `/api/v1/query`.

## 28. Lab: verify success, empty, error, and warnings

**Prerequisites:** a lab Prometheus at `http://127.0.0.1:9090` (or an authorized endpoint) and `curl`. `jq` is **optional**; if `jq` is not installed, read the raw JSON or use a trusted JSON viewer. No production restarts or new metrics are needed.

### Step 1 — Success response, single-element vector

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(1)' \
  --data-urlencode 'time=1704067200'
```

**Expected:** HTTP 2xx, `status="success"`, `resultType="vector"`, `result` has one label-less element, `value[1]="1"`.

### Step 2 — Scalar vs. vector

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=1704067200'
```

**Expected:** `resultType="scalar"`, `result=[1704067200,"1704067200"]`.

### Step 3 — Matrix across three timestamps

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=vector(1)' \
  --data-urlencode 'start=1704067200' \
  --data-urlencode 'end=1704067230' \
  --data-urlencode 'step=15s'
```

**Expected:** `resultType="matrix"`; `result[0].values` has three points at 1704067200, 1704067215, and 1704067230.

### Step 4 — Empty vector while API still returns success

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="__job_not_expected_in_lab__"}'
```

**Expected if job does not exist:** `status="success"` and `result=[]`. If your environment actually has a job with that name, pick a different labelset confirmed not to exist. Do not conclude the API errored just because the array is empty.

### Step 5 — HTTP parameter error

**Use only on an authorized lab/endpoint**:

```bash
# Missing query=, illustrating how to inspect HTTP 400 and the error envelope.
curl -sS -i 'http://127.0.0.1:9090/api/v1/query'
```

Depending on version, the response from the API handler is typically **400** with `status="error"` and `errorType/error` info. For error examples, **do not use `curl -f`** if you want to read the response body right in the terminal: `-f` treats HTTP 4xx/5xx as failures and may suppress the body.

### Step 6 — Check encoding and `match[]`

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="prometheus"}' \
  --data-urlencode 'match[]=up{job="node"}'
```

**Expected:** `status=success` and `data` is an array of labelsets, not `{resultType,result}`. The array may be empty if no matching series exist in TSDB.

### Step 7 — Use `jq` if available

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(1)' \
  | jq '{status, resultType: .data.resultType, result: .data.result, warnings: (.warnings // []), infos: (.infos // [])}'
```

This command **only works on JSON success responses**; if investigating an HTTP error, drop `-f`, use `-i`, and read the status/body before piping to `jq`.

## 29. Contract test matrix for an API client

| Test | Simulated input | Expected behavior |
| --- | --- | --- |
| 1 | HTTP 200, `status=success`, single-element vector | Parses successfully |
| 2 | HTTP 200, `status=success`, vector `[]` | `SUCCESS_EMPTY`, does not coerce to 0 |
| 3 | HTTP 200, `status=success`, with `warnings` | Logs/displays warnings |
| 4 | HTTP 200, has `infos` but no warnings | Does not crash on missing optional field |
| 5 | HTTP 400, `status=error`, `errorType=bad_data` | `API_ERROR`, does not retry identical query |
| 6 | HTTP 422, `status=error` | Surfaces execution error, preserves context |
| 7 | HTTP 503, `status=error`/timeout | May retry with bounds |
| 8 | HTTP 502, HTML body | Classifies as proxy/transport error |
| 9 | TLS error with no HTTP response | `TRANSPORT_ERROR` |
| 10 | `resultType=scalar` | Parses timestamp/value pair |
| 11 | `resultType=matrix` | Parses multiple `values`, aligns by timestamp |
| 12 | Native histogram in `histogram` | Does not access `value[1]` |
| 13 | Float value is `"NaN"` | Preserves non-finite, does not replace with 0 |
| 14 | JSON has unknown new field | Tolerant parse, reads required fields |
| 15 | `/labels` returns `data:[]` | Parses endpoint-specific array |
| 16 | `/series` has labels but `up` query is empty | Does not treat series metadata as health |
| 17 | `limit=10` and more series exist | Warns of potential truncation |
| 18 | NDJSON from experimental search | Switches parser by content type/endpoint |

### Testing with fixtures instead of depending on production

When writing an API library, store **test JSON fixtures in the client application's own repository** following your development workflow. In this lesson, **no extra files are created**; only scenarios are described for learners to implement in their test environment.

A compliant client must distinguish **no data**, **data with warnings**, **API error**, and **proxy/network error** without collapsing them all into a single null/0 value.

## 30. Runbook: when a client reports “Prometheus API returns no data”

Follow the order from transport to semantics:

1. **Verify the exact URL:** host, port, path, reverse-proxy prefix, and `/api/v1/...` endpoint.
2. **Check connectivity:** DNS/TCP, firewall, TLS certificate, auth/proxy status.
3. **Record HTTP status + Content-Type:** distinguish 200 JSON from 502 HTML or 401 auth.
4. **Parse `status` first:** if `error`, inspect `errorType`/`error` and do not treat accompanying `data` as success.
5. **Read `warnings`/`infos`:** there may be partial results or histogram annotations.
6. **Confirm endpoint schema:** `/query` returns `resultType`; `/labels` returns an array; `/targets` returns an object.
7. **Confirm time params:** UTC/RFC3339, Unix seconds, `start<=end`, appropriate `step`.
8. **Test PromQL independently in the UI:** same expression and evaluation timestamp.
9. **Check labelsets/metrics:** are `job/instance` correct, is the series stale or dropped from discovery?
10. **Check data coverage:** retention, scrape samples, source instrumentation, remote-write lag.
11. **Check query load:** `timeout`, `limit`, `stats`, and self-metrics when needed.
12. **If only Grafana fails:** check data source, proxy settings, query step, and dashboard variables.
13. **If alerting fails:** check alerting rule evaluation, `ALERTS`, Alertmanager routing, and notification pipeline.
14. **After fixing:** add tests so empty JSON, API errors, and transport errors are accurately distinguished next time.

### Conclusions you must never jump to prematurely

- HTTP 200 does not prove backend applications are healthy.
- `result=[]` is not synonymous with a 0 error rate.
- `/series` having metadata does not prove the series has fresh samples.
- `up=1` does not prove business logic has no errors.
- `limit` does not guarantee input data scanned was small.
- A partial query returning with `warnings` is not automatically safe for official SLO figures.

## 31. Exercises with answers

### Exercise 1 — Two status layers

**Prompt:** HTTP 200 and JSON `status="success"`. Can you assert the query returned samples?

**Answer:** No. You need to read `data.resultType` and `data.result`. `result=[]` is a successful request with an empty vector.

### Exercise 2 — HTTP 400

**Prompt:** The client forgot the `query` param and received JSON `status="error"`.

**Answer:** This is a request error from the API handler; fix the parameters, do not retry the same request infinitely. Read `errorType/error` and HTTP status.

### Exercise 3 — HTTP 422

**Prompt:** The expression cannot be executed.

**Answer:** The API handler may return **422 Unprocessable Entity** with an error envelope. Inspect the PromQL and root cause; do not treat the presence of `data` as success.

### Exercise 4 — HTTP 503 and 502 differ

**Prompt:** API handler returns 503 JSON, proxy returns 502 HTML.

**Answer:** With 503 JSON, you can read `status/errorType/error`; with 502 HTML, classify it as a proxy/upstream error and do not force-parse Prometheus JSON.

### Exercise 5 — How many timestamp/value pairs in a `vector`?

**Answer:** Each float element in an instant vector has one `value: [timestamp,"value"]`. A vector can contain **multiple elements/labelsets**.

### Exercise 6 — Is `matrix` the same as `vector`?

**Answer:** No. A matrix element contains `values`, an array of timestamp/value pairs, or `histograms` for native histograms; the point count can differ across series.

### Exercise 7 — `time()` at a fixed timestamp

**Prompt:** Query `time()` with `time=1704067200`.

**Answer:** `resultType="scalar"`, `result=[1704067200,"1704067200"]`. Field `result[1]` is a string.

### Exercise 8 — Milliseconds and seconds

**Prompt:** JSON `value[0]=1704067200.5`, and you want to create a JavaScript Date.

**Answer:** `new Date(1704067200.5*1000)`, because Prometheus returns Unix seconds while JavaScript Date takes milliseconds.

### Exercise 9 — `NaN` value

**Prompt:** `value[1]="NaN"`.

**Answer:** Do not convert it to 0 or null unchecked. This is a non-finite sample; preserve semantics and display/investigate according to policy.

### Exercise 10 — `warnings` alongside `status=success`

**Answer:** Data may still be present; warnings describe issues that did not block the whole request. Do not ignore warnings, especially when using numbers for SLOs or native histograms.

### Exercise 11 — Metadata endpoint

**Prompt:** `GET /api/v1/labels` succeeds, `data` is an array of strings. Client reports “missing resultType”.

**Answer:** The client has the wrong schema. `resultType` belongs to **expression query responses**, not a mandatory envelope for every v1 endpoint.

### Exercise 12 — URL encoding

**Prompt:** Query contains `{job="api",status=~"5.."}`, to be sent over HTTP.

**Answer:** Use `curl -G --data-urlencode 'query=...'` or URLSearchParams; do not concatenate raw URL strings with special characters.

### Exercise 13 — POST body

**Prompt:** POST `/api/v1/query` with `{"query":"up"}` JSON body.

**Answer:** Not the documented POST contract. Send `Content-Type: application/x-www-form-urlencoded` with encoded `query=up`.

### Exercise 14 — `query_range` with three steps

**Prompt:** `start=1704067200`, `end=1704067230`, `step=15s`, expression `vector(1)`.

**Answer:** Matrix has three points at 1704067200, 1704067215, and 1704067230, assuming evaluation succeeds.

### Exercise 15 — `limit=100`

**Prompt:** Query returns exactly 100 series and the client asserts TSDB only has 100 series.

**Answer:** Insufficient evidence. `limit` caps the number of returned series; results may be truncated. To measure cardinality, measure it separately and avoid running unbounded huge queries.

### Exercise 16 — Native histogram

**Prompt:** A vector element has `histogram` without `value`.

**Answer:** This is a native histogram sample, not a missing `value` bug. The parser must handle `count`, `sum`, `buckets` or pre-query via `histogram_quantile` to receive a float.

### Exercise 17 — Search API stream

**Prompt:** Experimental search endpoint returns multiple JSON lines and a trailer.

**Answer:** That is NDJSON, requiring a dedicated parser per endpoint/content type rather than reading `body.data` of the entire response like `/query`.

### Exercise 18 — `/series` and health

**Prompt:** `/series` returns labelset `up{job="api"}` but instant `up{job="api"}` is empty.

**Answer:** Metadata can exist even if no valid sample is currently present. Check `/targets`, staleness, time range, service discovery, and scrape status.

## 32. Checklist before integrating Prometheus HTTP API v1

1. Is the endpoint being used **Prometheus HTTP API**, not confused with Alertmanager/Thanos/VictoriaMetrics or exporter `/metrics`?
2. Have **version/server capabilities** been verified instead of relying blindly on `latest` docs?
3. Does the URL have the right `/api/v1` prefix and endpoint path?
4. Is the GET/POST method supported on that endpoint?
5. If using POST query, is the body **form URL-encoded**, not arbitrary JSON?
6. Are `query`, `match[]`, `start`, `end`, `step` params properly encoded?
7. Are input timestamps in RFC3339 or **Unix seconds**, not confused with millis?
8. Does the client have a timeout/network retry policy and TLS verification?
9. Are **HTTP status** checked and proxy/network errors without JSON distinguished?
10. Is the envelope `status` parsed before reading `data`?
11. When `status=error`, are `errorType/error` logged without treating accompanying `data` as success?
12. Are optional `warnings`/`infos` handled without ignoring completeness-related warnings?
13. Are per-endpoint schemas/parsers used instead of assuming all `data` has `resultType`?
14. For queries, are `vector`, `matrix`, `scalar`, and `string` distinguished?
15. For vectors, are `metric`, `value`, and **optional** `__name__` label read properly?
16. For matrices, are values aligned by timestamp and varying point counts per series accepted?
17. For native histograms, are `histogram`/`histograms` supported without forcing float?
18. For float samples, are **string values** and non-finite values parsed appropriately?
19. Are **success empty** and data with value 0 distinguished?
20. Is it understood that metadata in `/series`/`/labels` can be broader than live samples?
21. Is reliance on **vector result ordering** avoided when processing data?
22. Is it understood that `limit` caps returned series and does not guarantee low resource usage?
23. Are `query_range.step` and PromQL range `[5m]` kept distinct?
24. Are lookback/staleness checked when metrics disappear at evaluation time?
25. Are queries bounded by time range/series cardinality to avoid overloading TSDB?
26. Are auth/proxy/HTTP/API errors and query latency monitored separately?
27. Does the client ignore unknown JSON fields while still validating required fields?
28. When warnings/partial data occur, do SLO/alert systems have a clear degraded policy?
29. Are credentials protected, with no PII/secrets logged in URLs, errors, or metric labels?
30. Is SSRF prevented via allowlist/fixed base URL when targets can be user-supplied?
31. Are there fixtures/tests for 200 empty, 400, 422, 503, 502 HTML, scalar, matrix, and histogram?
32. Is there a runbook distinguishing **transport problem**, **API error**, and **telemetry missing**?

**Summary:** The Prometheus HTTP API v1 contract has **two layers to verify**: HTTP transport and JSON envelope. A successful request normally returns `2xx` with `{"status":"success","data":...}`; an erroneous request reaching the handler can return `400`, `422`, or `503` with `errorType/error`, whereas proxy/TLS/network issues might not return JSON matching this schema. For queries, `data.resultType` determines how to read `vector`, `matrix`, `scalar`, or `string`; timestamps are Unix seconds, float values are sent as strings, and native histograms have a different shape. **Success does not mean samples exist, samples do not mean telemetry is complete, and No data is not zero.** To automate safely, parse each endpoint's contract accurately, read warnings/infos, and verify TSDB/PromQL semantics before making operational decisions.

### Official references

- [Prometheus – HTTP API: format overview, HTTP codes, query, query_range, and data formats](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus – Querying basics: instant/range vectors, staleness, and lookback](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – PromQL functions: time, timestamp, rate, histogram](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – PromQL operators: arithmetic, aggregation, matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – API stability and version compatibility](https://prometheus.io/docs/prometheus/latest/stability/)
- [Prometheus – Security model](https://prometheus.io/docs/operating/security/)
- [Prometheus – HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/)
- [Prometheus – Management API: lifecycle vs. query API](https://prometheus.io/docs/prometheus/latest/management_api/)
- [Prometheus – Native histograms specification](https://prometheus.io/docs/specs/native_histograms/)
