# Handling Warnings, Infos, Sample Limits, and Query Timeouts

A client calls the Prometheus HTTP API and receives **HTTP 200**, `status="success"`, and a few time series. Yet the dashboard may still be missing some series. Why? Sometimes an expression skips incompatible native histogram samples and returns **`warnings` or `infos`** alongside the computed data. Other times the caller set `limit=10`, so the API returns at most ten series while the query still processes huge amounts of data. In another case, the backend returns **503 timeout**, yet the UI simply displays “No data,” misleading operators into thinking all values are zero.

This lesson belongs to the **HTTP API** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, focusing on designing and operating PromQL queries over HTTP API when encountering **non-fatal warnings**, **informational notes**, **sample budgets**, and **multi-layer timeouts**. These concepts link scraping, service discovery, relabeling, TSDB, native histograms, recording/alerting rules, Grafana, and cardinality with how applications actually consume Prometheus data.

**Core principle:** HTTP 200 does not guarantee results are semantically complete; `limit` is not a query resource-protection tool; and an HTTP timeout is not a metric value. Correct handling requires reading **HTTP status, the JSON envelope, `warnings`, `infos`, data types, and query scope info**.

## 1. Learning objectives

After this lesson, you can:

1. Read the Prometheus HTTP API JSON envelope, distinguishing `status`, `data`, `errorType`/`error`, `warnings`, and `infos`.
2. Understand why a `success` result can still include **warn-level or info-level annotations**, especially with native histograms.
3. Call `/api/v1/query` (instant) and `/api/v1/query_range` (range) properly via GET or form-encoded POST.
4. Distinguish `limit=<n>` (capping **returned series**) from **in-memory execution sample limits** and **samples-read limits**, when enabled.
5. Explain how `start`, `end`, `step`, `timeout`, `stats`, and `lookback_delta` affect results, performance, and diagnostics.
6. Distinguish timeouts in the **Prometheus engine**, request/client, reverse proxy, and Grafana—never treating timeouts as empty vectors.
7. Build clients that validate errors and preserve `warnings/infos`, instead of ignoring annotations on HTTP 200.
8. Optimize queries via cardinality, range, resolution, labels, subqueries, and recording rules before raising server limits.
9. Test real scenarios: `NaN/Inf`, no data, mixed native histogram samples, truncated output, expensive queries, and expired deadlines.
10. Design a checklist for running API consumers and dashboards safely.

## 2. HTTP API overview: the two most important PromQL endpoints

Prometheus Server provides its stable HTTP API under the `/api/v1` prefix. For PromQL expressions, the two central endpoints are:

| Endpoint | Meaning | Core parameters | Typical result data types |
|---|---|---|---|
| `GET/POST /api/v1/query` | Evaluate expression **at one point in time** | `query`, `time` (optional), `timeout`, `limit` | `vector`, `scalar`, sometimes `matrix`/`string` depending on expression |
| `GET/POST /api/v1/query_range` | Evaluate expression repeatedly across time steps | `query`, `start`, `end`, `step`, `timeout`, `limit` | Usually `matrix` containing series with multiple points |

Understanding the data:

- **Instant query** with `query=up` reads one value near evaluation time for **every matching series**. It does not default to “returning only one series.”
- **Range query** with `query=up` evaluates the expression at **many timestamps from `start` to `end`**, returning points per series.
- **Range selectors inside PromQL** like `rate(http_requests_total[5m])` are not synonymous with the `query_range` endpoint; they operate at **two different time levels**.
- Both endpoints accept `timeout` and `limit`, though `limit` is not the total sample point count across the entire response.

### 2.1. Flow of a query

```mermaid
flowchart TD
    A["Client / Grafana / script"] --> B["HTTP API /api/v1/query(_range)"]
    B --> P["Validate parameters and deadline"]
    P --> Q["PromQL engine: select series / read TSDB / compute"]
    Q --> R{"Did query finish?"}
    R -->|"Error or timeout"| E["HTTP non-2xx + status=error"]
    R -->|"Success"| S["HTTP 2xx + status=success + data"]
    S --> N{"Any annotations?"}
    N -->|"Yes"| W["warnings / infos alongside results"]
    N -->|"No"| D["Normal results"]
    W --> C["Client logs and evaluates reliability"]
    D --> C
```

**There is no guarantee that “query success ⇒ zero data loss.”** An operation may drop invalid elements while the remaining results remain valid; that condition surfaces in annotations rather than a hard error.

## 3. JSON envelope: read all fields, not just `data.result`

A conceptual successful HTTP response looks like:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"__name__": "up", "job": "api", "instance": "api-1"},
        "value": [1760000000.0, "1"]
      }
    ]
  },
  "warnings": ["Illustrative example: part of the input data had issues"],
  "infos": ["Illustrative example: some histogram samples were skipped"]
}
```

This is a **structurally illustrative payload**; the placeholder warning strings are only explanatory. Real Prometheus returns annotation messages generated by the PromQL engine and version, usually in English. `warnings`/`infos` **appear only when annotations are emitted**, rather than always appearing as empty arrays.

| Field | Present when? | How to handle |
|---|---|---|
| `status` | Standard API JSON envelope | Accept `success` or branch on `error`; **cross-check HTTP status too** |
| `data` | Success; sometimes supplemental info on error | For queries, read `resultType` and `result`; don't coerce every result to vector |
| `warnings` | When warn-level annotations occur | Log with query/timestamp; decide **whether to reject results** per business rules |
| `infos` | When info-level annotations occur | Don't treat automatically as hard errors, yet **don't ignore** when explaining omitted series |
| `errorType` | When `status="error"` | Classify error, e.g., bad parameter data, timeout, or unexecutable |
| `error` | When `status="error"` | Detailed message for debugging/logs; never leak sensitive secrets |

**Two separate status layers:** HTTP status code belongs to the transport protocol; `status` in JSON is the API outcome. A safe client checks **both**. A reverse proxy may return HTML `502`/`504` instead of JSON, so never assume every HTTP failure parses as Prometheus JSON.

### 3.1. JSON template without annotations

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"job": "api"},
        "value": [1760000000, "42"]
      }
    ]
  }
}
```

Here `warnings` and `infos` are absent. Clients must not fail just because those two keys are missing; default to `[]` when absent.

### 3.2. Query error JSON

```json
{
  "status": "error",
  "errorType": "timeout",
  "error": "Illustrative example: query timed out"
}
```

Normally a Prometheus engine timeout produces HTTP **503** with an error envelope. However, names, `error` strings, and status codes from proxies can vary; **never base error handling strictly on matching an exact error string**.

## 4. HTTP status differs from “whether data exists”

Prometheus documents common codes for requests reaching the API handler:

| HTTP status | Common meaning | Examples |
|---|---|---|
| `2xx` | Request completed execution | Has `data`, may include `warnings` and `infos` |
| `400 Bad Request` | Missing/invalid parameter | Missing `query`, invalid `step`, malformed `timeout` |
| `422 Unprocessable Entity` | Expression cannot be executed | Evaluation/type error or execution limit depending on case |
| `503 Service Unavailable` | Query timed out or aborted | Exceeded evaluation deadline or query canceled |
| `401/403` | Rejected by auth/reverse proxy layer | Missing token, wrong permissions |
| `429` / `502/504` | Usually from gateway/proxy/adapter ahead of backend | Rate limiting, upstream unavailable, gateway timeout |

**`429`, `502`, or `504` are not guarantees from the Prometheus query handler itself**, though they occur along the path to it. Debugging must identify **which layer** returned the response.

### 4.1. Empty vector on HTTP 200

```json
{
  "status": "success",
  "data": {"resultType": "vector", "result": []}
}
```

This is a **successful query with an empty result**, different from `503 timeout` and different from a zero-valued sample:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {"metric": {"job": "api"}, "value": [1760000000, "0"]}
    ]
  }
}
```

Sample values in Prometheus responses are **strings** (`"0"`, `"1"`, `"NaN"`, `"+Inf"`, `"-Inf"`...), not guaranteed-finite JSON numbers. Clients must parse carefully before doing arithmetic; JSON numbers cannot natively express non-finite values.

## 5. Two quick curl patterns: GET and POST

In a lab with Prometheus at `http://127.0.0.1:9090`, try an instant query:

```bash
curl --fail-with-body --silent --show-error \
  --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) (up)' \
  --data-urlencode 'timeout=15s' \
  --data-urlencode 'limit=100'
```

`curl --fail-with-body` requires a relatively recent curl version; on older curl, use `--fail` and handle reading error bodies separately. On Windows PowerShell, invoke `curl.exe` if `curl` is aliased to a different command.

For long PromQL expressions, use **form-encoded POST** to avoid URL length limits:

```bash
curl --silent --show-error \
  --request POST \
  'http://127.0.0.1:9090/api/v1/query' \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=sum by (job) (rate(http_requests_total[5m]))' \
  --data-urlencode 'timeout=15s' \
  --data-urlencode 'limit=100'
```

**Do not send a JSON body** like `{"query": "..."}` assuming Prometheus understands it on these two query endpoints. Use URL query parameters or an `application/x-www-form-urlencoded` POST body as documented. PromQL containing `{ }`, `+`, spaces, and regexes must be properly URL-encoded, so `--data-urlencode` is far safer than hand-concatenating URLs.

### 5.1. Range query with fixed timestamps

```bash
curl --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T01:00:00Z' \
  --data-urlencode 'step=60s' \
  --data-urlencode 'timeout=15s' \
  --data-urlencode 'limit=100'
```

`start` and `end` are **inclusive** endpoints; `step` is the spacing between evaluations. The API accepts RFC3339 or Unix timestamps (seconds)—do not confuse seconds with milliseconds. A 1-hour span with a 60-second step yields roughly **61 evaluation points** per series if data exists at every step.

A range query returns `matrix` with `values` containing multiple timestamp/value pairs, not a single `value` like an instant vector.

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {"job": "prometheus", "instance": "prometheus:9090"},
        "values": [[1796083200, "1"], [1796083260, "1"]]
      }
    ]
  }
}
```

The payload above is abbreviated to **two illustrative points**, not the full output of a one-hour request. Timestamps are Unix seconds, and actual samples can be fewer than evaluation steps when series are missing/stale or the expression yields no output at certain steps.

## 6. Warn-level annotations: success yet must read warnings

`warnings` typically signal conditions where PromQL could still produce **partial results**, while certain calculations or elements could not be processed normally. They can appear when:

- A **native histogram** operation encounters an invalid mix of floats and histograms, causing **one or more output elements to be dropped**.
- Histogram bucket layouts are incompatible, causing a group to be omitted from aggregation.
- A function expects Counter histograms yet receives gauge histograms (or vice versa), emitting a flavor warning; exact behavior varies by operator/version.
- A backend or secondary API feature has partial/incomplete results while still returning usable data.

**Do not assert all `warnings` have equal severity**, yet never ignore them simply because `status="success"`. Crucially, a warning can indicate **elements were dropped from the vector**, skewing ratios or SLOs.

### 6.1. Example: native histograms mixed with floats

Suppose `http_request_duration_seconds` previously emitted float samples on an older app version and switched to native histograms after a rollout. Over a range vector spanning the rollout window:

```promql
rate(http_request_duration_seconds{job="api"}[30m])
```

If **the same series** contains both float and histogram samples within the window, `rate` can **drop that series's result** and emit a **warn-level annotation**. Other unaffected series still appear.

**Trap:** the p95 dashboard:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[30m])
  )
)
```

can miss observations from certain replicas during the rollout window. If the client discards `warnings`, operators may believe p95 covers all requests even though part of the distribution was dropped.

**Remediation:** inspect actual sample types present, rollout timing, and schema compatibility; shorten the window temporarily if business logic permits, or deploy a new metric name/identifier to avoid mixing types. Never coerce warnings to zero to “fix” charts.

## 7. Info-level annotations: diagnostic signals, not hard errors

`infos` report unusual situations that a user may have **created intentionally**, or cases where the engine adjusted/ignored some data per function semantics. For example:

- `histogram_quantile` on a classic histogram with **non-monotonic** buckets; the engine may adjust values to interpolate and attach an **info-level annotation**.
- An aggregation operator like `stddev` or `stdvar` encounters native histogram samples while only operating on float samples, **ignoring** the histograms with an info annotation.
- Certain `_over_time` functions encountering mixed float/histogram samples in one series may skip histograms or drop the series depending on the function, emitting an info/warn accordingly.

Example expression producing info when actual input is malformed:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

If classic bucket counts fail to remain cumulative across `le`, Prometheus may adjust values to enforce monotonicity and attach an info message like `input to histogram_quantile needed to be fixed for monotonicity`. This signals a reason to investigate **histogram data quality**, rather than blindly trusting the numeric p95 output.

### 7.1. `infos` differs from `*_info` metrics or the `info()` function

`infos` in the JSON envelope is **an annotations array from API execution**. It is neither a Prometheus metric ending in `_info` (like `target_info`) nor the experimental `info()` PromQL function.

Three “info” concepts that are completely distinct:

| Name | Layer | Role |
|---|---|---|
| `infos[]` | HTTP API response | Annotations about expression execution |
| `target_info` / `build_info` | TSDB metric | Series carrying metadata labels |
| `info()` | PromQL function (feature/version-dependent) | Joins metadata labels |

When parsing warnings/infos, read strictly from **top-level JSON envelope fields**, never looking for `info` metrics inside `data.result`.

## 8. Handling annotations by impact, not HTTP 200

A production client can apply a classification policy:

| Situation | HTTP/JSON | Handling recommendation |
|---|---|---|
| Success, no warnings/infos | `2xx` + `success` | Process results normally |
| `infos` not affecting critical answer | `2xx` + `success` | Display/log info; evaluate impact if used for SLOs |
| `warnings` on exploratory query | `2xx` + `success` | Return data with clear warning; user decides |
| `warnings` dropping input series for SLO/billing | `2xx` + `success` | **Do not publish as complete numbers**; require coverage checks/fail-closed policy |
| `status="error"` or HTTP error | Usually non-2xx | Do not interpret `data` as success; log error/correlation ID |
| `success` yet `result=[]` | `2xx` + `success` | Treat as **no match/no data** per query semantics, never coerce metric = 0 |

A UI can flag results as “**with warnings**” rather than throwing exceptions for every `infos` entry. For SLO dashboards or service quality reporting, stricter rules apply: if annotations state series were dropped, mark data **potentially incomplete** and verify against expected inventory.

### 8.1. Do not assume annotations list every data problem

`warnings`/`infos` reflect issues **recognized and annotated by the engine/backend**. They **do not** catch all business problems, such as:

- A target removed from service discovery, making `up` and related metrics vanish completely.
- Instrumentation never emitting HTTP 5xx series, leaving a rate division empty.
- A changed `environment` label causing production and staging to be summed improperly.
- Client-side p95 summary values averaged with `avg` across instances—mathematically valid yet semantically wrong.
- A query truncated by `limit` without the client knowing total series count unless checked externally.

Hence “`warnings=[]`” is **not a completeness guarantee** either. Always validate selectors, labels, expected targets, and SLI/SLO correctness.

## 9. Distinguishing `warnings` from `errorType` and `resultType`

When writing JSON parsers, bugs frequently arise from confusing similarly named fields:

| Field | Common values | Question answered |
|---|---|---|
| `status` | `success`, `error` | Did the call execute per the API contract? |
| `data.resultType` | `vector`, `matrix`, `scalar`, `string` | How should `result` be parsed? |
| `errorType` | `bad_data`, `execution`, `timeout`, etc. | Why did the call fail? |
| `warnings[]` | Warn-level strings | Were there non-blocking abnormal conditions? |
| `infos[]` | Info-level strings | Did the engine emit notable execution notes? |

**`status="success"` does not imply `data.resultType="scalar"`**, nor vice versa. There is also no `resultType="warning"`: warnings/infos reside **outside** `data.result`.

### 9.1. Do not assume data is always float

An instant vector can hold native histogram samples, where JSON uses the histogram representation (`histogram`) rather than `value`. Matrices similarly use `histograms` alongside `values` depending on sample type. Clients reading only `sample["value"]` will skip histograms or fail.

If your dashboard needs float lines, use PromQL to **convert histograms into meaningful float quantities**, e.g.:

```promql
# Requests/s from a native histogram counter, assuming source metric is indeed native.
histogram_count(
  rate(http_request_duration_seconds{job="api"}[5m])
)
```

Do not treat a histogram object as an arbitrary number, and do not use `histogram_count` to infer p95 latency: `histogram_count` returns observation count (or rate of observations depending on input), not quantiles.

## 10. Query API `limit`: caps returned **series**

The parameter:

```text
limit=10
```

on `/api/v1/query` and `/api/v1/query_range` caps **the number of series in the result**. Per the HTTP API docs:

- For `vector`/`matrix`: truncates the returned series list to at most `limit` elements.
- For `scalar`/`string` on instant queries: `limit` **has no effect** on series count.
- `limit=0` means **this truncation limit is disabled**.
- `limit=10` on a range query **does not** mean the entire response holds only ten sample points. It can contain **ten series, each with thousands of points**.

**Example:**

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up' \
  --data-urlencode 'limit=2'
```

If the system has 100 targets, the API returns at most two `up` time series. However, you **have no idea what state the other 98 targets are in** from this response.

### 10.1. `limit` is not `topk`

`limit=5` caps **how many series appear in the response**, without promising to pick the five “highest,” “worst,” or meaningfully sorted series. To get top 5 CPU usage:

```promql
topk(
  5,
  rate(process_cpu_seconds_total{job="api"}[5m])
)
```

Use `limit` strictly as a payload-size safety cap if needed. To detect **all** down targets, never use `limit=5` and conclude only five targets are down.

### 10.2. Not a standard pagination mechanism

On `/api/v1/query` and `query_range`, `limit` **truncates results**, without any stable `offset`/cursor pagination like some REST APIs. Never assume calling `limit=10` then `offset=10` fetches the next ten series.

To read large sets safely, **partition selectors by labels** (e.g., per authorized environment/namespace/job) or use standardized recording rules, rather than randomly “paginating” after the engine has already processed every series.

### 10.3. `limit` does not protect the engine from expensive queries

Query example:

```promql
sum by (job) (
  rate(http_requests_total{job=~".+"}[7d])
)
```

may scan enormous numbers of samples only to return **one series per job**. Even setting `limit=1`, the volume of input data processed remains huge. `limit` shrinks response payload/network/JSON decoding, **without eliminating reading and computation costs in earlier stages**.

## 11. `--query.max-samples`: engine-level sample budget

Prometheus Server provides the flag:

```text
--query.max-samples=<number>
```

It sets **the maximum sample units a single query may load into memory during execution**, not the element count in `data.result`. Exceeding it causes the query **to fail**, rather than returning the first `limit` series.

Per current Prometheus CLI docs, the default is typically **50,000,000** sample units, though you should check `prometheus --help` or `/api/v1/status/flags` on your running server rather than assuming it is constant across all releases/managed Prometheus services.

| Mechanism | Configuration | What it limits |
|---|---|---|
| API `limit` | Per request `limit=100` | Number of **returned series** for vector/matrix |
| Engine `max-samples` | Server `--query.max-samples` | **Peak samples in memory** for one query |
| Range `step` | Per request `step=60s` | Density of **outer evaluation timestamps** |
| Selector `[5m]`, `[1h]` | In PromQL | Input samples read per range window |
| Query `timeout` | Request or server | Maximum execution duration |
| `--query.max-concurrency` | Server | Number of queries allowed concurrently |

**The engine limit is not a final output quota.** An expression returning a single scalar can still require loading millions of input samples and hit `max-samples`.

### 11.1. When hitting sample limits, don't just raise the flag

If you encounter an error like “too many samples”:

1. Confirm the **Prometheus engine** returned the error, not a proxy blocking response size.
2. Inspect `query`: is the selector too broad, `[7d]` range too long, `step` too small, or are nested subqueries unnecessary?
3. Narrow by `job`, `environment`, `namespace`, or `route` if aligned with business intent.
4. Compute Counter `rate` over sensible windows; avoid scanning all history when a 5-minute signal suffices.
5. Add recording rules for repeated expensive calculations, keeping in mind they create series and storage costs.
6. Check `stats`/query-cost estimates if supported by the server.
7. **Only consider raising the limit** after budgeting RAM, concurrency, and benchmarking workload; blindly raising `max-samples` risks OOMs or starving other queries.

## 12. Data actually processed is far larger than visible output

Suppose a dashboard displays request rate over 24 hours with `step=15s`:

```text
Duration = 24 hours = 86,400 seconds
Step = 15 seconds
Evaluation points per series if full data exists = 86,400/15 + 1 = 5,761
Hypothetical result series = 200
Theoretical max output points = 5,761 × 200 = 1,152,200
```

That is merely the **output point count** before considering input reading cost for:

```promql
rate(http_requests_total{job="api"}[5m])
```

Each `rate` evaluation reads multiple samples in a 5-minute window, with overlapping windows across steps. The engine applies optimizations/data sharing, so **do not** simply multiply output points by samples-per-window to calculate exact peak memory. Still, a 24-hour query at 15s step is dramatically heavier than 1-minute or 5-minute steps when dashboards don't need sub-minute resolution.

### 12.1. Increasing `step` cuts cost yet alters meaning

Changing `step=15s` to `step=1m`:

- Outer evaluation timestamps drop from **5,761** to **1,441** over 24 hours.
- Response payload shrinks noticeably.
- **Loses visibility into short spikes** between evaluation timestamps.
- For `rate(counter[5m])`, **the rate window remains 5 minutes**; only output sampling gets sparser.

**Do not confuse:** `step=1m` does not turn `rate(...[5m])` into `rate(...[1m])`. Changing the smoothing window requires editing the PromQL expression and re-verifying stability against scrape intervals.

### 12.2. Point limits vary by version and intermediaries

Range queries may enforce max point caps based on `step`/time span depending on Prometheus version or upstream layers. If a request errors with “too many points” or “maximum resolution,” the first remedy is usually **increasing `step` or splitting the range**, not raising sample caps.

Do not hardcode a fixed “max points” constant in your app assuming it holds across all Prometheus/Thanos/Mimir/Cortex/Grafana data sources. Read error JSON and service-specific docs.

## 13. `timeout`: query execution deadline

Both query endpoints accept:

```text
timeout=15s
```

This is a **requested server-side execution time budget**. If omitted, Prometheus uses its server default deadline. If the client requests a larger timeout than the server ceiling, Prometheus **caps it** at the server ceiling.

Prometheus Server has the flag:

```text
--query.timeout=2m
```

**2m** is the default per current CLI docs, varying by version/config. In releases enabling experimental `query-cost` and configuring `query_max_duration`, the effective ceiling may be governed by `query-cost` settings; see Section 17.

Example:

```bash
curl --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(http_requests_total[5m]))' \
  --data-urlencode 'timeout=10s'
```

**Interpretation:** the query may run up to the server-permitted time within the request; `timeout=10s` does not guarantee wall-clock cutoff at exactly 10,000 milliseconds due to HTTP handling, scheduling, and network overhead. Nor does it make the query “faster”; on expiry, it returns an error instead of complete data.

### 13.1. Multiple deadline layers

```mermaid
flowchart LR
    C["Client: curl/SDK timeout"] --> G["Gateway / proxy timeout"]
    G --> P["Prometheus API request timeout"]
    P --> E["PromQL engine query timeout"]
    E --> TS["TSDB / remote read"]
```

| Layer | Config example | On expiration |
|---|---|---|
| Client/SDK | `curl --max-time 20` or HTTP client timeout | Client aborts, may never read JSON |
| Grafana data source | Configured HTTP request timeout to Prometheus | Panel shows timeout/data source error |
| Proxy/load balancer | Gateway upstream/read timeout | May return `504`/`502` or reset connection |
| Prometheus API/engine | Request `timeout=10s`, server `--query.timeout` | Usually `503` + JSON `status=error`, `errorType=timeout` |
| Remote read/backend | Separate timeout/connection/read constraints | May return errors/warnings per source, not identical to engine |

**The effective external deadline is usually whichever expires first.** If the client timeout is 5 seconds while the server permits 30 seconds, the client cancels before Prometheus responds; to the user it looks like a “timeout,” even though the Prometheus API didn't emit HTTP 503.

### 13.2. `--web.read-timeout` is not `--query.timeout`

The `--web.read-timeout` flag governs HTTP request reading/idle connections at the web server layer; it is **not** the PromQL execution deadline governed by `--query.timeout`. Do not bump `--web.read-timeout` expecting `sum(rate(...[30d]))` to be granted more execution time.

## 14. Timeouts vs. cancellation, missing data, and sample limits

| Observation | What happened | Action |
|---|---|---|
| HTTP 200, `result: []` | Expression produced no output at evaluation time | Check selector, staleness, scrape, vector matching |
| HTTP 200, has `warnings` | Query computed results with problem notes | Read annotations, check input types/coverage |
| HTTP 200, has `infos` | Query emitted informational notes | Assess impact; don't treat as network error |
| HTTP 200, exactly `limit` series | Output may be truncated | Narrow query or remove limit when completeness needed |
| HTTP 422, execution error | Query cannot run/finish as requested | Check `errorType`/`error` and query cost |
| HTTP 503, `timeout` | Budget exceeded/aborted | Optimize query/range/step, inspect server |
| Client receives `504` from proxy | Gateway timed out waiting for upstream | Check both proxy and backend deadlines |
| Client timeout with no response body | Connection dropped or client deadline expired | Inspect client/proxy/backend logs; don't guess values |

**Do not fall back to 0 on timeout or too-many-samples errors.** `0` is a **real observation**, completely different from an error lacking results. On SLA/SLO dashboards, display **Error/Unknown** instead of reporting “0 errors” when backend queries fail.

## 15. Writing an HTTP client handling both errors and annotations

An application consuming the Prometheus HTTP API needs a clear contract:

1. **Set a client-side deadline** so it never hangs forever if network/proxy breaks.
2. **Set server-side query timeout** less than or equal to the app endpoint's budget.
3. **Separate transport/HTTP errors from API errors**; parse error JSON when available without assuming all responses are JSON.
4. **Verify `status` before reading `data.result`**.
5. **Log `warnings`/`infos`** along with query/timestamp context; optionally reject results if warnings impact completeness.
6. **Preserve result types**, never forcing native histograms or matrices into a single scalar number.
7. **Avoid infinite retries** if a query hits `max-samples` or syntax/logic bugs; on timeout, retry with bounds only after narrowing workload and verifying impact.

### 15.1. Python standard library client example

The following uses Python's standard library to minimize dependencies, though the same principles transfer to Java, Go, or JavaScript. **This is lab sample code**, omitting full auth/TLS/metrics/structured logging required of a production SDK.

```python
import json
import logging
from urllib import error, parse, request

LOG = logging.getLogger(__name__)
MAX_BODY_BYTES = 2_000_000


class PrometheusQueryError(RuntimeError):
    pass


def instant_query(base_url, expression, *, query_timeout="5s",
                  client_timeout=12, limit=100, strict_warnings=False):
    body = parse.urlencode({
        "query": expression,
        "timeout": query_timeout,
        "limit": str(limit),
        "stats": "true",
    }).encode("utf-8")

    req = request.Request(
        base_url.rstrip("/") + "/api/v1/query",
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=client_timeout) as response:
            http_status = response.status
            raw = response.read(MAX_BODY_BYTES + 1)
    except error.HTTPError as exc:
        http_status = exc.code
        raw = exc.read(MAX_BODY_BYTES + 1)
    except (error.URLError, TimeoutError, OSError) as exc:
        raise PrometheusQueryError(
            "Transport/client timeout: " + str(exc)
        ) from exc

    if len(raw) > MAX_BODY_BYTES:
        raise PrometheusQueryError("Response body exceeds client budget")

    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PrometheusQueryError(
            f"HTTP {http_status}: non-JSON or invalid JSON response"
        ) from exc

    if not isinstance(payload, dict):
        raise PrometheusQueryError("Unexpected response envelope")

    if not (200 <= http_status < 300) or payload.get("status") != "success":
        raise PrometheusQueryError(
            f"HTTP {http_status}; errorType={payload.get('errorType')}; "
            f"error={payload.get('error')}"
        )

    warnings = payload.get("warnings") or []
    infos = payload.get("infos") or []
    for message in warnings:
        LOG.warning("Prometheus query warning: %s", message)
    for message in infos:
        LOG.info("Prometheus query info: %s", message)

    if strict_warnings and warnings:
        raise PrometheusQueryError(
            "Query produced warnings; result requires review"
        )

    data = payload.get("data")
    if not isinstance(data, dict) or "resultType" not in data:
        raise PrometheusQueryError("Missing query result type")

    return {
        "result_type": data["resultType"],
        "result": data.get("result"),
        "warnings": warnings,
        "infos": infos,
        "stats": data.get("stats"),
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    output = instant_query(
        "http://127.0.0.1:9090",
        'sum by (job) (up)',
        query_timeout="5s",
        client_timeout=12,
        limit=100,
    )
    print(json.dumps(output, indent=2, ensure_ascii=False))
```

**What the sample gets right:**

- Uses `POST application/x-www-form-urlencoded` for PromQL instead of manual URL concatenation.
- Reads HTTP error bodies and logs `errorType`/`error` when Prometheus sends JSON.
- Catches client network/timeout errors separately from backend `status=error`.
- Tolerates absent `warnings`/`infos`; logs them when present.
- Supports `strict_warnings` for completeness-critical contexts without making every `info` fatal.
- Enforces a response body cap so clients don't exhaust RAM on huge series payloads.

**Sample limitations:** lacks retry with backoff, TLS/mTLS, bearer token/secret manager integration, latency metrics, tracing, domain-specific partitioning, or expected-job completeness checks. Add those for production. Never log raw URLs/tokens; PromQL and labels can also hold sensitive data.

### 15.2. Why avoid coercing sample types right during decoding?

Prometheus returns float samples as `[timestamp, "value-as-string"]`. Values can be `"NaN"`/`"+Inf"`, and native histogram samples have a distinct structure. The sample client preserves the original shape so business logic knows cleanly:

- `resultType="vector"`: list of elements, normally with `metric` and `value` or histogram representation.
- `resultType="matrix"`: list of series, normally with `values` or `histograms`.
- `resultType="scalar"`: single timestamp/value pair.
- `resultType="string"`: uncommon expression type.

When business logic needs a finite float, verify `resultType` and check `math.isfinite` after parsing. Never feed `NaN` into an SLO formula and silently treat it as 0%.

## 16. `stats=true` and `stats=all`: measure cost instead of guessing

Prometheus query endpoints support:

```text
stats=true
stats=all
```

When enabled, `data` can include `stats` showing execution timings, sample counts, and resource consumption. Exact field names vary by version; `stats=all` adds per-step stats **when supported/enabled on the backend**.

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (rate(http_requests_total[5m]))' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T01:00:00Z' \
  --data-urlencode 'step=60s' \
  --data-urlencode 'stats=all'
```

**Observations to extract:**

| Metric group | Question |
|---|---|
| Timings | Is time mostly spent in evaluation, storage, or serialization? |
| Samples read | How many input samples did the query engine consume? |
| Series touched | Were far more series accessed than returned? |
| Peak samples | Is the query approaching the memory budget? |
| Per-step stats (if present) | Which steps consume the most samples or time? |

**Do not conflate these numbers:** `samplesRead` measures **consumed input samples**, `peakSamples` approximates samples **held concurrently in memory**, while `data.result` is merely the output. A query can read millions of samples just to output one float.

### 16.1. Enabling per-step stats requires verifying feature support

Depending on Prometheus release, detailed per-step stats may require a feature flag such as `promql-per-step-stats`. If `stats=all` lacks expected fields:

1. Check Prometheus Server version and corresponding docs.
2. Check whether an appropriate feature flag exists and is authorized in that environment.
3. Compare `stats=true` vs. `stats=all` for the same query and time span.
4. If the query timed out/failed, error responses may **omit complete stats**; check server logs/metrics as well.

**Never enable experimental flags in production solely to complete a lab.** Investigate with available metrics first, then weigh cost/stability before changing flags.

## 17. Input limits of the `query-cost` feature (when enabled)

In current Prometheus docs, the experimental `--enable-feature=query-cost` flag adds several capabilities:

- Cost estimation via `/api/v1/query_cost` and `/api/v1/query_range_cost`.
- Adding `cost=true` to regular queries to compare **estimated** vs. **actual** cost in the response.
- Optional parameters `max_series`, `max_samples_read`, and `max_query_duration` allowing callers to **lower per-query ceilings** relative to operator-configured limits.

**Prerequisites:** the feature must be enabled and operator limits active. These parameters **are not synonyms** for normal `limit`; if the feature flag is off, current docs note they may be ignored. When enabled, requesting a ceiling higher than the operator allows may be rejected with HTTP `400 bad_data` instead of raising the limit.

### 17.1. Estimating cost without executing the query

```bash
# Use only on Prometheus with query-cost enabled.
curl -sS --get 'http://127.0.0.1:9090/api/v1/query_range_cost' \
  --data-urlencode 'query=sum by (job) (rate(http_requests_total[5m]))' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T01:00:00Z' \
  --data-urlencode 'step=60s'
```

The estimation API can return figures such as `seriesTouched` and `samplesRead`. **Estimates are not hard guarantees** and must not be used to skip runtime resource safeguards; the server still enforces limits during evaluation.

### 17.2. Lowering ceilings for an individual query (only when supported)

```bash
# Illustrative example: only works when backend enables query-cost and
# operator-configured ceilings allow these values.
curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(http_requests_total[5m]))' \
  --data-urlencode 'max_series=10000' \
  --data-urlencode 'max_samples_read=100000' \
  --data-urlencode 'max_query_duration=5s' \
  --data-urlencode 'cost=true'
```

These new parameters **constrain input/execution cost** when supported, unlike `limit=100` which only caps returned series. However, **do not assume they are stable APIs across all Prometheus-compatible systems** (Grafana Mimir, Thanos, Cortex, remote proxies) or older releases. Before using:

1. Check server version and feature flags.
2. Read errors if parameters are rejected.
3. Verify resource accounting model: series read by the engine can differ from output series; native histograms are weighted by in-memory size.
4. Document operator ceilings and why per-client ceilings are lowered.

**Do not treat `max_series` as an alias for `limit`.** `max_series` belongs to the budget of series processed/read when the experimental feature is enabled, whereas `limit` only slices **returned series**.

## 18. Real optimization: tighten selectors and aggregation patterns

Suppose a dashboard only needs **request rate by job for production**. Two queries:

```promql
# Broad: may read all environments, routes, methods,
# and statuses across every job.
sum by (job) (
  rate(http_requests_total[5m])
)
```

```promql
# Targeted: reads only workloads needed for the dashboard.
sum by (job) (
  rate(
    http_requests_total{
      environment="production",
      job=~"checkout|catalog"
    }[5m]
  )
)
```

The second query shrinks input series when selectors actually narrow the dataset. Even more importantly, it **avoids accidentally mixing staging** into production numbers. Adding `limit=2` to the broad query accomplishes neither.

### 18.1. Aggregation shrinks output without removing input cost

```promql
sum by (job) (
  rate(http_requests_total{environment="production"}[5m])
)
```

The output may have only a few jobs, yet the engine still reads every per-instance/per-route/per-status Counter series on input. If label dimensions are excessive, fix the root cause:

- Never put `user_id`, `request_id`, raw URLs, or session IDs into metric labels.
- Normalize `route` into route templates like `/users/{id}`.
- Apply `metric_relabel_configs` carefully if unneeded series must be dropped, without using it to hide instrumentation bugs.
- Use recording rules with clean naming conventions and scope when multiple dashboards repeat expensive expressions.
- Review retention, remote write, native histograms/bucket counts, and TSDB resources.

**Recording rules also carry cost:** they run periodically and generate new series. Never add a rule reflexively for every slow query; weigh ingest + evaluation + retention cost against savings across dashboards.

### 18.2. Do not pull entire high-cardinality metric families to debug

```promql
# Broad, resource-risky query.
{__name__=~".*"}
```

Especially inside long `query_range` calls. Replace with an explicit selector:

```promql
up{job="prometheus"}
```

or the specific metric matching your question. If you only want series/label counts in TSDB, `/api/v1/status/tsdb` provides tailored cardinality stats rather than materializing a massive matrix.

## 19. Ways to reduce range query load while preserving meaning

| Action | Benefit | Risk / trade-off |
|---|---|---|
| Increase `step` from 15s → 1m | Reduces evaluations and output points | Loses short-spike detail |
| Shrink `end-start` from 30d → 6h | Reduces historical scan span | No long-term trend view |
| Filter `job/namespace/environment` | Cuts input series, ensures right scope | Wrong selector drops valid data |
| Avoid broad regex matchers | Cuts cardinality scanned when possible | Requires managing dynamic service names |
| Use proper `rate(counter[5m])` window | Handles resets and smooths properly | Too short lacks samples; too long blurs spikes |
| Create recording rules for repeated expressions | Saves query CPU across dashboards | Costs evaluation + TSDB series |
| Split range into time chunks | Can lower peak memory per request | Must stitch timestamps cleanly without gaps |
| Use `limit` to cap payload | Shrinks response size | Can hide needed series; doesn't cut engine cost |
| Enable `stats` and measure queries | Reveals actual resource usage | Available metrics depend on version |

### 19.1. Splitting a range into chunks: preserve step and timestamp alignment

When a 30-day `query_range` is too heavy, a client can evaluate across smaller intervals. However, do not split arbitrarily:

```text
Chunk 1: [start, mid]
Chunk 2: [mid, end]
```

Both endpoints are inclusive, so reusing `mid` verbatim yields a **duplicate point** at the seam. If shifting Chunk 2's start to `mid+step`, make sure it aligns to the exact `start + n*step` grid. For subqueries or range functions, Prometheus still reads samples **before each chunk's start** per range selectors, so you cannot slice TSDB strictly at chunk boundaries and expect identical boundary `rate` values.

**Splitting requests ≠ altering the PromQL expression.** Keep query, step, lookback, and windows identical; merge by exact metric labelset + timestamp, deduplicating seam points with deterministic rules.

### 19.2. Adding `limit` does not make range queries “stream by page”

There is no standard `query_range` cursor allowing a caller to fetch page two of truncated series. If a response was truncated, achieving completeness requires partitioning scope (e.g., per namespace) or removing `limit` when resources allow. Never run two `limit=10` queries with the same selector expecting 20 distinct series.

## 20. Grafana: timeout, max data points, and warnings

Grafana typically chooses `start`, `end`, and `step` from dashboard time range, panel width, query interval/min interval, and max data points. When a dashboard is slow, inspect **the actual HTTP request sent**, not just the query text in the editor.

Workflow:

1. Open the panel's **Query Inspector**, check the HTTP endpoint, `query`, `start`/`end`/`step`, response, and duration.
2. Verify whether the backend is **direct Prometheus** or a compatible layer/query frontend.
3. Compare errors in Query Inspector with `warnings`/`infos` in the JSON. UIs display warnings differently by plugin/version; do not assume every annotation renders visibly on the chart.
4. If the panel is blank, check HTTP/`status` before calling it “No data.”
5. If the panel times out, test **at a single timestamp** with a tight scope first, then expand range and step within budget.
6. With >100K series/samples, review instrumentation cardinality, recording rules, and datasource limits.
7. With proxies/query frontends, inspect **all layers**; raising Grafana's timeout does nothing if a proxy expires earlier.

### 20.1. Max data points is not `--query.max-samples`

Grafana's `Max data points` primarily governs display resolution and step selection; it does not override server-side Prometheus `--query.max-samples`. If an expression still reads huge numbers of input series/range samples, the engine can hit limits even when the chart plots very few points.

### 20.2. Separating timeouts from missing samples

A dashboard has two distinct states to distinguish:

- **No data:** HTTP 200, query success, `data.result=[]`. Investigate selectors, staleness, and scrape coverage.
- **Query error:** HTTP 503/422/timeout/too many samples. Backend error—**never conclude the metric equals 0**.

If using `or vector(0)` in a query to fill missing values, that fallback only runs when **the query executes successfully**. It will not save a timed-out query, and can inject a **label-less** zero masking target failures.

## 21. Observability of the query API itself

To operate Prometheus as a service, monitor:

- **HTTP request latency** and error rate on query endpoints (when your server version's metrics carry appropriate labels).
- **Concurrent queries**, queued/waiting queries, and timeouts/aborts.
- **PromQL engine sample consumption**, peak samples, touched series, and evaluation duration.
- **Prometheus Server CPU, RAM, I/O**, and TSDB cardinality.
- **Remote read latency/failures** if queries hit remote storage.
- **Rate of queries returning `warnings/infos`** on the client/gateway side (collected by apps), especially after instrumentation or native histogram changes.

Server metric names can vary by Prometheus version. Examples published across versions:

```promql
# Evaluate engine sample consumption per version docs.
rate(prometheus_engine_query_samples_total[5m])
```

```promql
# Samples read when corresponding metric exists.
rate(prometheus_engine_query_samples_read_total[5m])
```

```promql
# Current series count in TSDB head block.
prometheus_tsdb_head_series
```

**Do not assume** every version exposes these exact metric names. Inspect `/metrics` on your own Prometheus Server, verify HELP/TYPE/labels, and use actual metrics present. When queries drive critical SLOs, monitor **failure and warning rates**, not just response time.

## 22. Security and reliability when building API consumers

The Prometheus HTTP API can reveal metadata/labels, system names, instance addresses, or business metrics. In production:

1. Restrict access with auth/TLS or reverse proxies; enforce service identities and least privilege.
2. **Never put bearer tokens in URL query strings**; use secure headers over TLS.
3. Never log full query parameters if PromQL holds sensitive labels; log fingerprints/hashes and request IDs instead.
4. Enforce client timeouts and response-size budgets; add client-side concurrency caps/rate limiting so clients cannot overload Prometheus.
5. Distinguish **retryable transport/transient errors** from syntax errors or overly expensive queries; retry with bounded attempts + backoff/jitter.
6. **Never retry heavy range queries unboundedly**, as that spreads overload across the backend.
7. Use connection pooling/HTTP keep-alive and caching with clear freshness policies under high request volume.
8. With multiple Prometheus replicas/Thanos query frontends, understand backend semantics and read consistency; never compare values across sources without noting the datasource.
9. If API responses include warnings, propagate them through gateways/SDKs instead of silently dropping them.

**A proxy converting all errors into HTTP 200 and JSON `result=[]` is an anti-pattern**: it destroys the distinction between a successful query with no series and a failed query. If adding a gateway layer, preserve error codes/semantics or expose an equally explicit error envelope.

## 23. Runbook: query timeout or sample limit exceeded

### Scenario A: `503 timeout`

1. Record datasource, endpoint, HTTP status, `errorType`, query ID (if any), time range, step, and request timeout.
2. Check if client/proxy timeouts are **shorter** than the server's; if so, separate gateway 504 from Prometheus 503.
3. Run an instant query at a single timestamp instead of a 30-day `query_range`, using **specific label selectors** to confirm the expression can evaluate.
4. Expand from 5 minutes → 1 hour → 6 hours as needed; raise `step` appropriately.
5. Use `stats` to measure input/peak memory once the query succeeds on a small scope.
6. Check subqueries, broad regexes, histogram buckets, and series counts by route/user ID.
7. If the query is core to dashboards/alerts, consider recording rules or instrumentation tuning.
8. If increasing timeout is still warranted, verify CPU/RAM/concurrency and proxy/client configs first; never raise deadlines blindly everywhere.

### Scenario B: `too many samples` error

1. Distinguish `--query.max-samples` from response `limit`.
2. Check `stats`/query logs if available; early-failing queries may omit detailed stats.
3. Estimate input series × sample density across the range; check native histogram sample costs.
4. Reduce label cardinality and range selectors, and eliminate memory-heavy nested subqueries.
5. Increase `step` or split the time range for long `query_range` calls.
6. Consider pre-aggregation/recording rules for repeated queries with well-defined grouping labels.
7. Raise the sample cap only after analyzing memory headroom and concurrent query impact across clients.

### Scenario C: HTTP 200 with warnings/infos

1. Preserve the full JSON response along with exact query and timestamp.
2. Identify which **function/operator** emitted the annotation: `rate`, `sum`, `histogram_quantile`, `stddev`, etc.
3. Run **lower-level** expressions to inspect raw inputs; e.g., drop from p95 down to per-instance `rate(native_histogram[5m])`.
4. Compare input/output series counts against expected inventory, checking labelsets and sample types.
5. Check recent rollouts/exporter formats/native histogram schemas; look for series with mixed float + histogram samples.
6. For classic histograms, check bucket boundaries and `le` monotonicity.
7. If numbers feed SLOs, confirm no critical observations were dropped before declaring results “fully measured.”
8. Close the incident only once the annotation is explained and either resolved or accepted with documented risk.

## 24. HTTP API troubleshooting table

| Symptom | Likely cause | Fix |
|---|---|---|
| HTTP 200, `data.result=[]` | Empty selector, missing target, vector matching missed pairs | Inspect `up`, timestamp, labels, staleness |
| HTTP 200, `warnings` populated | Partial results dropped/unreliable per annotation | Read warning details and inspect functions/sample types |
| HTTP 200, `infos` populated | Engine noted unusual handling | Inspect histograms/buckets or mentioned operator |
| HTTP 200 yet missing many targets | Query `limit`, wrong selector, or vanished targets | Compare against unlimited query and expected inventory |
| `limit=10` yet thousands of points returned | That's 10 **series**, each with many timestamps | Increase `step`/shrink range to reduce points |
| `limit=1` yet still times out | Engine still reads/computes input data | Narrow selector, window, resolution |
| HTTP `400 bad_data` | Missing/invalid `query`/`start`/`step`/`timeout` | Fix request syntax and encoding |
| HTTP `422` | Expression unexecutable or exceeds limit | Read `errorType`/`error`, inspect query cost |
| HTTP `503` and `timeout` | Execution deadline expired | Reduce query load, align client/proxy/server deadlines |
| HTTP `504` HTML | Gateway timed out before upstream | Check proxy/backend timeouts; don't blindly parse JSON |
| Client timeout with no HTTP status | Network/SDK deadline | Check client logs/network; never record metric as 0 |
| `stats` absent | `stats` not passed or backend/version differs | Pass `stats=true`, check server docs |
| `stats=all` missing per-step | Feature flag/config unsupported | Check version and enable properly if allowed |
| `cost=true` ignored | `query-cost` not enabled | Check feature flag/endpoint support |
| `max_samples_read` gets HTTP 400 | Requested ceiling exceeds operator config or invalid type | Lower ceiling per contract; cannot raise via API |
| Native histogram series dropped from query | Mixed float/hist samples or incompatible schema | Inspect `warnings`, pick matching functions/types |
| Classic histogram p95 shows monotonicity info | Bucket counts non-monotonic after aggregation | Inspect exporter/buckets, floating-point noise |
| Grafana shows only “No data” on backend error | Error mapping in datasource/gateway | Check Query Inspector, preserve HTTP/errors |
| Returns `NaN`/`+Inf` | Zero denominator or non-finite math | Don't treat as no data; inspect numerator/denominator |
| Concurrent queries slow entire instance | Concurrency/TSDB I/O/CPU/RAM pressure | Apply rate limiting, query budgets, workload priority |

## 25. Lab 1 — Distinguishing `limit` from sample limits

### Part A: synthesize three series without an exporter

You can construct a synthetic instant vector of three series carrying distinct `node` labels:

```promql
label_replace(vector(1), "node", "a", "__name__", ".*")
or
label_replace(vector(2), "node", "b", "__name__", ".*")
or
label_replace(vector(3), "node", "c", "__name__", ".*")
```

`vector(n)` creates a label-less float sample; `label_replace` with regex `".*"` matches the empty source string and adds label `node`. Three `or` branches with distinct labelsets produce a three-element vector.

### Part B: call the API with different `limit` values

1. Call `/api/v1/query` with the expression above and `limit=0`. Count `data.result` elements: expect **3**.
2. Call **the exact same query and evaluation time** with `limit=2`. Expect at most **2 series**, with no guarantee which nodes appear.
3. Call `limit=1`; output has at most **1 series**.
4. Call `query=scalar(vector(1))` with `limit=1`. Result is scalar; `limit` has no series-truncation effect.
5. Explain why capping at 1 series does not imply only one node is active.

### Part C: verify output points of query_range

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=vector(1)' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T01:00:00Z' \
  --data-urlencode 'step=60s' \
  --data-urlencode 'limit=1'
```

**Expected:** output has at most one series, yet that series holds roughly **61 points** because `vector(1)` exists at every evaluation timestamp. Clearly articulate the difference between **1 series** and **61 sample points**.

### Summary answer

`limit` caps the returned series list, not the number of points per series, and does not guarantee lower expression evaluation cost. If you change the query to an expression scanning millions of samples before outputting one scalar, `limit=1` still won't solve the cost problem.

## 26. Lab 2 — Reading JSON with accurate status classification

Classify four simulated responses:

### A. A zero-valued sample

```json
{"status":"success","data":{"resultType":"vector","result":[{"metric":{"job":"api"},"value":[1760000000,"0"]}]}}
```

### B. Success with no elements

```json
{"status":"success","data":{"resultType":"vector","result":[]}}
```

### C. Success with warning

```json
{"status":"success","data":{"resultType":"vector","result":[]},"warnings":["Example message: an invalid input element was dropped"]}
```

### D. Timeout error

```json
{"status":"error","errorType":"timeout","error":"Example message: deadline exceeded"}
```

**Questions:**

1. Which case permits displaying “0 requests/s” immediately? **A**, assuming metric/labels are right and the real observed value is zero.
2. Which case should report only **No data** without asserting zero? **B**.
3. Why is **C** riskier than B on an SLO dashboard? It warns that part of the data was skipped, requiring scope/missing-series checks.
4. Is **D** an empty vector? **No**: the query did not finish; handle the error and investigate timeout causes.
5. Should you parse `errorType` from D if a proxy returns HTTP 504 HTML? **You cannot assume JSON**; check Content-Type/body and branch to a transport/gateway error handler.

## 27. Lab 3 — Investigating timeouts and sample budgets

**Run only in a lab or authorized read-only server**, never deliberately crafting ultra-heavy queries to overload production.

1. Pick a query with real data, e.g., `sum by(job)(rate(http_requests_total[5m]))`.
2. Run `/api/v1/query` at a fixed timestamp with `timeout=5s` and `stats=true`; record HTTP status, `status`, `resultType`, and `stats` if returned.
3. Run `query_range` with the same expression over **1 hour, step=1m**; note output series, points, and duration.
4. Keep the time range, switch to `step=15s`; compare output points and stats. Do not assume linear scaling due to caching/engine optimizations.
5. Keep step, expand range to **6 hours** within safe bounds; compare input volume and latency.
6. Add explicit `job="..."`/`environment="..."` selectors; verify reduced input series and whether business answers changed.
7. Run `limit=1` on a broad query; observe it cuts output series yet **does not necessarily** cut engine sample consumption.
8. If supported by your backend, call `query_range_cost` to view estimated series/samples. Note explicitly that this is an estimate.
9. Build a table separating **client timeout**, **HTTP 503 engine timeout**, and **HTTP 422/resource limit** using real errors if encountered naturally, without forcing overload.

**Pass criterion:** you can explain how `limit`, `step`, selectors, and `timeout` affect different parts of a query. Record actual results alongside backend/version assumptions.

## 28. Lab 4 — Investigating `warnings` and `infos`

If the environment has native histograms:

1. Query individual native histogram series directly to confirm sample types.
2. Query `rate(native_histogram_counter[5m])` over a stable window; note `warnings`/`infos`.
3. If a rollout created **mixed float/histogram samples** in the same series, compare a window spanning the rollout date against one strictly post-rollout.
4. Run `sum by(job)(rate(...))` followed by `histogram_quantile` per the histogram type.
5. Compare expected series count against output series count; identify when a series is dropped and annotations appear.
6. Never force-cast sample types or inject bad test data into production TSDB just to trigger warnings.

If only classic histograms exist:

1. Check `_bucket{le="..."}` has ascending boundaries and valid cumulative counts.
2. Run `histogram_quantile(0.95, sum by(job,le)(rate(..._bucket[5m])))`.
3. When the API returns a monotonicity-fix info note, inspect the exporter and preceding aggregations; **never patch inputs with arbitrary constants**.

If no histograms exist in your environment, use the **simulated JSON payloads** in Section 26 to practice parsing, warning policies, and UI display. You don't need live warnings to test envelope handling.

## 29. Self-check questions

1. **Do `status="success"` and HTTP 200 guarantee every input series was used?** No; `warnings/infos` may be present or series dropped per semantics.
2. **Is `infos` the same as the `target_info` metric?** No; `infos` are API execution annotations.
3. **Does `limit=10` on `query_range` limit ten sample points or ten series?** Ten series, each potentially holding many points.
4. **Does `limit=0` let the query engine use unlimited RAM?** No; it only disables the API's **output series** cap, while engine resource limits still apply.
5. **What does `--query.max-samples` limit?** The sample units a single query may load into memory during execution.
6. **Does `stats.samplesRead` equal `len(data.result)`?** No; the former reflects consumed input samples, while the latter is output series count.
7. **Can `timeout=1h` override a `--query.timeout=2m` ceiling?** No; request timeout is capped by the effective server limit.
8. **If a proxy times out at 15s while Prometheus allows 60s, will the client definitely receive JSON 503?** No; the proxy may return 504 or drop the connection first.
9. **Does HTTP 200 with `result=[]` mean the metric value is zero?** No.
10. **What annotation level can occur when a native histogram series is dropped due to mixed float/hist samples?** Typically a warn-level annotation depending on the function/semantics.
11. **Does `max_samples_read` work on every Prometheus instance?** No; it belongs to the `query-cost` feature when enabled and configured.
12. **Should you infinitely retry a query exceeding `max-samples` hoping it succeeds next time?** No; optimize the query or adjust budgets under control.
13. **Can `limit` provide stable pagination over `query_range`?** There is no standard cursor/offset mechanism for that.
14. **If `stats=all` omits per-step stats, is the query broken?** No; the server may not have support enabled or may be a different version.
15. **To get the top 5 series with highest CPU, can `limit=5` replace `topk(5,...)`?** No.

## 30. Production checklist for deploying an HTTP API consumer

| Item | Pass criterion |
|---|---|
| Endpoint | Proper `/api/v1/query` or `/api/v1/query_range` per use case |
| Encoding | Uses URL-encoded params, or form-encoded POST for long queries |
| Time range | `time`/`start`/`end` in proper timezone, Unix seconds, inclusive bounds |
| Resolution | `step` and query window fit SLO/resolution needs |
| HTTP status | Distinguishes 2xx/400/422/503 from proxy/network errors |
| JSON envelope | Checks `status`, `data`, and `errorType/error` |
| Warnings/infos | Parses, logs, and classifies; never ignored in SLO decisions |
| Result type | Supports vector/matrix/scalar and native histograms where needed |
| Empty/no data | Never turns empty results or timeout errors into sample 0 |
| Non-finite values | Handles `NaN`/`Inf` per domain policy |
| Output limit | Understands `limit` is an output-series cap, not a sample budget |
| Engine budget | Enforces sensible `max-samples`/concurrency/timeout caps |
| Experimental limits | Uses `query-cost` only after confirming version and feature flags |
| Client deadline | Tight enough to protect caller without clashing unexpectedly with backend |
| Proxy deadline | Timeout/routing/gateway configs aligned and monitored |
| Performance | Measured `stats`, input series, output points, and peak memory when needed |
| Cardinality | Scoped label selectors, never querying arbitrary raw IDs |
| Time slicing | Splits ranges aligned to step grid without losing or duplicating points |
| Security | TLS/auth, no secrets in URLs/logs, restricted access |
| Retry | Bounded backoff/budget, never infinitely retrying deterministic failures |
| Observability | Monitors API errors/latency, engine resources, and client-observed warnings |
| Regression | Tests cover success + infos/warnings + empty + timeout + 422 |
| User experience | Distinctly renders Error, Partial/Warning, No data, and Zero |

## 31. Official references

- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): response envelope, `warnings`/`infos`, `/api/v1/query`, `query_range`, `limit`, `timeout`, `stats`, experimental query-cost.
- [Prometheus — Command-line options](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--query.timeout`, `--query.max-samples`, `--query.max-concurrency`, `--query.lookback-delta`, server-side ceilings.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, timestamps, lookback, staleness, and native histogram types.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `histogram_quantile`, `_over_time`, and annotations on incompatible float/histogram data.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): vector matching, aggregation, and histogram sample handling.
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): causes of warn/info annotations, mixed sample types, and bucket schemas.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): experimental `query-cost` and `promql-per-step-stats` depending on version.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): reducing cost of repeated expressions while managing output cardinality.
- [Prometheus — Query log](https://prometheus.io/docs/guides/query-log/): capturing logs for query diagnostics; security and overhead considerations.
- [Prometheus — API stability](https://prometheus.io/docs/prometheus/latest/stability/): API compatibility principles and version verification.

**Remember:** **`warnings`/`infos` are critical signals even on HTTP 200**; `limit` only caps **output series**, while `--query.max-samples`/query-cost limits protect execution resources. Request `timeout` cannot exceed the server ceiling and may be cut short earlier by client/proxy deadlines. A proper client must distinguish **zero**, **empty vector**, **annotated results**, and **query errors**; when numbers feed SLOs, never declare completeness if the engine warned that samples were dropped. Optimize selectors, time range, step, and data model, and measure via `stats` before expanding resource budgets.
