# Instant Queries via /api/v1/query with Evaluation Timestamps

The **Prometheus HTTP API** lets you evaluate a PromQL expression at a specific point in time using the **/api/v1/query** endpoint. It may look like just sending an HTTP request, but an accurate result also depends on **evaluation time, when samples were actually scraped, lookback, staleness, JSON result type**, and data availability in TSDB.

For example, the question “At 07:00 AM, did checkout have scrape errors?” must clarify the timezone; a value of **up=0** differs from a target disappearing from discovery; and at 07:00:00, the sample used by the query might have been scraped at 06:59:45. If an automation system does not distinguish these situations, it can easily emit false alerts or miss incidents.

This lesson belongs to the **HTTP API** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, in the context of managing scrapes, service discovery, relabeling, PromQL queries, recording/alerting rules, TSDB, and Grafana integration.

**Learning objectives**

1. Send GET/POST requests to **/api/v1/query** with the parameters **query, time, timeout, limit, lookback_delta**.
2. Use RFC3339 or Unix seconds to reproduce results at a fixed point in time.
3. Distinguish **evaluation timestamp** from raw sample timestamp and data ingestion time.
4. Correctly read JSON fields **status, resultType, result, value/histogram, warnings, infos**.
5. Understand **default lookback, stale markers, no data, up=0**, and the relationship between **time**, **offset**, **@**, and **rate([5m])**.
6. Distinguish **/api/v1/query** from **/api/v1/query_range** and avoid performance and security mistakes.
7. Practice timestamped queries, check API errors, and solve exercises with sample data.

## 1. What does an instant query mean?

### 1.1. One expression evaluated at one point in time

Supported Prometheus endpoints:

~~~text
GET  /api/v1/query
POST /api/v1/query
~~~

Prometheus evaluates **one PromQL expression at one timestamp T**. If **time** is omitted, the query engine uses **the current server time**.

~~~promql
up{job="checkout"}
~~~

This is an **instant-vector selector**. At T, it returns samples from visible `up` series, e.g., one sample per instance. **up=1** generally indicates the latest scrape succeeded; **up=0** means the latest scrape failed for a target still under management. A target removed from discovery may **no longer have an `up` series in the result**, which differs from `up=0`.

~~~promql
sum by (job) (up)
~~~

This is also an instant query: the expression selects multiple samples at T, then aggregates by `job`. It is not a report on the total number of successful scrapes across the entire day.

### 1.2. Evaluation time does not have to match scrape timestamp

Suppose Prometheus scrapes every 15 seconds:

~~~text
11:59:45Z    12:00:00Z        12:00:07Z       12:00:15Z
   |------------|----------------|----------------|
  prev sample   latest sample    query's T        next scrape
~~~

A normal instant-vector selector at **T=12:00:07Z** can pick the latest sample at **12:00:00Z**, provided that sample is still within **lookback** and not marked stale. It **does not interpolate** between 12:00:00 and the future sample at 12:00:15.

However:

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

is still **an instant query** even though **rate()** uses multiple raw Counter samples in the five-minute window preceding T. The word “instant” describes **the number of evaluation timestamps for the expression**, not a restriction that the expression reads only a single sample.

### 1.3. Four time concepts easily confused

| Concept | Example | Role |
|---|---|---|
| **Client request time** | When curl sends HTTP | Only the request transmission time |
| **Evaluation time T** | API `time` parameter | Timestamp at which PromQL is evaluated |
| **Raw sample timestamp** | Scrape time or exporter-provided timestamp | Timestamp of the observation in TSDB |
| **Data availability time** | When Prometheus/backend ingested the sample | Determines whether the query can see the sample yet |

With local Prometheus, ingestion is usually close to scrape time. With federation, remote write, or centralized query backends, data may arrive late. Querying a past T **does not automatically guarantee all samples for that timestamp have arrived completely**.

### 1.4. Instant query does not mean resultType is always vector

~~~promql
up
~~~

returns an **instant vector** (API resultType **vector**).

~~~promql
time()
~~~

returns a **scalar**.

~~~promql
up[5m]
~~~

is a **range vector** expression. When evaluated at a single T via **/api/v1/query**, the API can return resultType **matrix** containing multiple raw samples per series.

Thus the **endpoint** determines the execution timestamp(s), while **resultType** is the value type produced by PromQL. Section 4's JSON examples distinguish these types.

## 2. Parameters of /api/v1/query

### 2.1. Parameter table

| Parameter | Required | Example | Meaning |
|---|---|---|---|
| **query** | Yes | up{job="checkout"} | PromQL expression |
| **time** | No | 2025-01-01T00:00:00Z | Timestamp T; defaults to current server time |
| **timeout** | No | 10s | Query execution time limit, capped by server ceiling |
| **limit** | No | 100 | Max series returned for vector/matrix; **0** means no limit via this param |
| **lookback_delta** | No | 2m or 120 | Overrides lookback for this query |
| **stats** | Version-dependent | true or all | Adds execution statistics if supported by version |

**query** is PromQL, not SQL. Expressions containing spaces, parentheses, quotes, **=**, **+**, and regexes must be **URL-encoded/form-encoded**.

**time** accepts **RFC3339** or **Unix timestamps in seconds**, optionally with fractional decimals for sub-second precision.

**timeout** must be a valid positive duration. Client-requested timeouts can be capped by Prometheus configuration; do not use it to exceed the server's maximum timeout.

**limit** only caps **the number of series in the output** for vector/matrix. It **does not** stop the query engine from scanning raw data after 100 series and is not a way to find an ordered top N. For scalar/string, `limit` has no effect. To rank results, use **topk()** or an appropriate sorting operator.

**lookback_delta** controls the sample search window for instant selectors; it does not extend retention or revive stale series. Accepted formats are durations or seconds depending on version documentation.

### 2.2. GET and POST

GET:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up'
~~~

POST sending URL-encoded form:

~~~bash
curl -sS -X POST 'http://localhost:9090/api/v1/query' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=up'
~~~

**POST to this endpoint is still a read query**, and does not write metrics into TSDB. POST is useful when expressions are too long for URL limits; however, proxies and observability layers may still log POST body contents. Do not place credentials or sensitive data in metric labels/queries.

### 2.3. Defaults and reproducibility

Two calls to:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up'
~~~

can return different values because the default T changes and targets were just scraped at different times.

If you need reproducibility in a report or incident debugging, **specify T explicitly**, and record the PromQL, server/datasource, Prometheus version, timezone, query timeout, and retention/ingestion conditions.

### 2.4. Evaluation point vs. time range

For **/api/v1/query**, the key parameter is **time**. The endpoint does not take **start/end/step** to run across multiple timestamps. **/api/v1/query_range** is the choice for evaluations spanning a time interval, compared in Section 8.

## 3. Sending real requests

The commands below are **read-only** against a hypothetical Prometheus at localhost:9090. No edits to rule files, retention, or TSDB data are needed.

### 3.1. GET with default evaluation time

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}'
~~~

If the `prometheus` job is present in the system, `result` may contain one or more samples. If absent, the API can still return **status=success** with **result=[]**.

### 3.2. GET with RFC3339

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=2025-01-01T00:00:00Z'
~~~

This is a fixed historical timestamp **2025-01-01T00:00:00 UTC**, not the present. If retention no longer holds that data, an empty output is expected and does not prove `checkout` never existed.

### 3.3. GET with Unix seconds

Equivalent timestamp:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=1735689600'
~~~

**1735689600** is the Unix seconds for **2025-01-01T00:00:00Z**. Avoid confusing **seconds** with **milliseconds** in JavaScript: **1735689600000** is not a valid seconds parameter for this time.

### 3.4. Fractional seconds

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up' \
  --data-urlencode 'time=1735689600.500'
~~~

This is **2025-01-01T00:00:00.500Z**, not 500 seconds later.

### 3.5. POST with a complex query

~~~bash
curl -sS -X POST 'http://localhost:9090/api/v1/query' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=sum by (job) (rate(http_requests_total{environment="production"}[5m]))' \
  --data-urlencode 'time=1735689600' \
  --data-urlencode 'timeout=10s' \
  --data-urlencode 'limit=100'
~~~

`rate` uses raw samples in the 5-minute interval preceding T; `sum` groups by `job`; `result` is only **a single evaluation at T**. **limit=100** only limits the output and does not make the raw selector ignore the 101st sample when computing the aggregate.

### 3.6. PowerShell on Windows

In Windows PowerShell 5.1, **curl** can be an alias for **Invoke-WebRequest**, not the `curl.exe` executable. You can call the API using:

~~~powershell
$params = @{
  Method = 'Post'
  Uri = 'http://localhost:9090/api/v1/query'
  ContentType = 'application/x-www-form-urlencoded'
  Body = @{
    query = 'sum by (job) (up)'
    time = '2025-01-01T00:00:00Z'
    timeout = '10s'
  }
}

$response = Invoke-RestMethod @params
$response.status
$response.data.resultType
$response.data.result
~~~

If you want Bash-style `curl` on Windows, use **curl.exe** with the quoting rules of your current shell. The historical timestamp above must be within the retention of the tested Prometheus to have samples.

### 3.7. Read-only requests can still generate load

A broad query like **sum(rate(metric[30d]))** over millions of series can consume significant CPU/RAM/IO even without modifying data. Therefore, production environments need query concurrency limits, timeouts, access through reverse proxy/TLS/auth, and should avoid testing overly broad queries on shared Prometheus instances.

Do not expose URLs with tokens, queries containing sensitive label info, or internal responses in public reports.

## 4. Reading JSON responses: vector, scalar, matrix, and native histogram

### 4.1. General JSON structure

A successful API response looks like:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
~~~

Top-level **status** is the API processing status, not a `status` metric label in PromQL and not the target's `up` value.

**data.resultType** indicates the PromQL result type. **data.result** is the payload to read according to that type. Do not use a rule like “every successful response has `result[0].value`” because scalar, matrix, and native histograms have different structures.

### 4.2. An instant vector with float results

Suppose querying at T=**1735689600**:

~~~promql
up{job="checkout"}
~~~

And assume data availability at T has two targets. Illustrative JSON:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "checkout-a:9090"
        },
        "value": [1735689600, "1"]
      },
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "checkout-b:9090"
        },
        "value": [1735689600, "0"]
      }
    ]
  }
}
~~~

The **value** arrays have the form:

~~~text
[evaluation_timestamp_unix_seconds, "float_sample_value"]
~~~

**"1"** and **"0"** are JSON strings, not native JSON numbers. When used in code, parse them with validation.

**Important point:** the timestamp in the `value` pair is usually the **evaluation time** of the result, not necessarily the raw sample timestamp. For example, `checkout-a`'s result has **value[0]=1735689600**, but the actual selected sample may have been scraped **15 seconds earlier**.

### 4.3. A scalar without metric labels

Query:

~~~promql
time()
~~~

is a scalar expression returning the evaluation time in Unix seconds. With T=1735689600, illustrative JSON:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "scalar",
    "result": [1735689600, "1735689600"]
  }
}
~~~

**data.result** is a `[timestamp, "value"]` array, not a list of metric objects. A client that loops **for each result[] as metric** for every `resultType` will misread scalars.

To convert a scalar to an instant vector in PromQL so it works with certain vector operations, you can use:

~~~promql
vector(time())
~~~

The result is a vector with one label-less sample whose value equals T.

### 4.4. Range vector at one T can return a matrix

Query:

~~~promql
up{job="checkout",instance="checkout-a:9090"}[1m]
~~~

with the **/api/v1/query** endpoint can return:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "checkout-a:9090"
        },
        "values": [
          [1735689555, "1"],
          [1735689570, "1"],
          [1735689585, "1"],
          [1735689600, "1"]
        ]
      }
    ]
  }
}
~~~

The timestamps in **values** are raw samples within the window, not step-generated timestamps from `query_range`. The endpoint is still **query**, but because the expression returns a range vector, **resultType=matrix**.

In PromQL, a **[1m]** range is **half-open (open at the start, closed at the end)** for samples in the window: a sample exactly at `T-1m` is excluded, while a sample exactly at `T` is included. If those sample timestamps do not actually exist, do not expect this sample JSON to appear.

### 4.5. Native histogram in an instant vector

When a sample is a native histogram instead of a float, a vector element may use the **histogram** key instead of **value**:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "request_duration_seconds",
          "service": "checkout"
        },
        "histogram": [
          1735689600,
          {
            "count": "100",
            "sum": "21.5",
            "buckets": [
              [0, "0.0", "0.1", "30"],
              [0, "0.1", "0.5", "70"]
            ]
          }
        ]
      }
    ]
  }
}
~~~

This JSON is **structurally illustrative**, not a real latency distribution benchmark. Bucket boundaries and open/closed rules must be decoded according to the native histogram schema.

For matrices containing native histograms, the key is typically **histograms** (plural), analogous to **values** for float series. A client supporting modern metrics must check for **value** or **histogram** (or `values`/`histograms` for matrix), rather than assuming every sample is a float.

### 4.6. When result is empty, do not force it to 0

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
~~~

Many reasons can lead to an empty vector:

- Metric/labelset never existed.
- Time T is outside retention.
- Latest sample exceeded lookback, or has a stale marker.
- Regex/labels in selector do not match.
- Comparison left no elements satisfying the condition.
- Vector-to-vector division found no matching pairs.
- `rate` lacked enough samples in the window.
- Rules had not been successfully evaluated at that time.

**result=[]** differs from:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"__name__": "up", "instance": "checkout-a:9090"},
        "value": [1735689600, "0"]
      }
    ]
  }
}
~~~

The second case has a sample **actually equal to 0**. In runbooks, investigate these differently: scrape failure of a managed target vs. missing series/data.

### 4.7. Warnings and infos can accompany success

Illustrative structure example:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  },
  "warnings": [
    "A query warning returned by the engine"
  ],
  "infos": [
    "An informational annotation returned by the engine"
  ]
}
~~~

These two strings only illustrate field placement, **not exact Prometheus error messages**. Annotations may appear when an operation encounters incompatible data, a group of samples is skipped, or the engine detects another issue that does not block the entire query.

Production clients should log/aggregate warnings/infos without leaking sensitive labels. **Do not treat a warning as HTTP 5xx**, and do not treat HTTP 200 success as proof that every sample was processed cleanly.

### 4.8. Result order is not guaranteed

For instant vectors, elements are **not guaranteed to be in a fixed order** if the query does not use an appropriate sorting function. Do not assume **result[0]** is always the highest-value instance, or a specific service.

To find an element by `job`/`instance`, filter using **metric labels**. For top N by value, write PromQL **topk(N, ...)** rather than taking the first N elements of an unsorted query.

## 5. Choosing accurate timestamps: UTC, RFC3339, and Unix seconds

### 5.1. One timestamp can be written in multiple ways

Picking a standard point in time:

~~~text
UTC:        2025-01-01T00:00:00Z
Unix:       1735689600 seconds
UTC+07:00:  2025-01-01T07:00:00+07:00
~~~

All three representations point to **the same instant T**, not three different scrapes. When sending RFC3339 with a **+** in the offset, use **--data-urlencode** or an equivalent encoder so **+** is not interpreted as a space in form URL encoding.

### 5.2. Common timezone conversion mistake

Suppose an incident occurred at **07:00 Vietnam time**, i.e., UTC+07:00. If you enter:

~~~text
time=2025-01-01T07:00:00Z
~~~

you are querying **07:00 UTC**, which corresponds to **14:00 in Vietnam**, shifted by 7 hours from the event.

Correct for the same event:

~~~text
time=2025-01-01T07:00:00+07:00
~~~

or:

~~~text
time=2025-01-01T00:00:00Z
~~~

Whenever possible, store UTC timestamps or epoch seconds in automated systems, and convert timezones **only in the presentation UI**.

### 5.3. Unix milliseconds in JavaScript

One way to convert epoch milliseconds to seconds in JavaScript:

~~~javascript
const when = new Date("2025-01-01T00:00:00Z");
const unixSeconds = when.getTime() / 1000; // 1735689600
~~~

**Date.getTime()** returns milliseconds. Passing that result directly to Prometheus `time` without dividing by 1000 is a unit conversion bug.

### 5.4. time() is the expression's clock

~~~promql
time()
~~~

returns Unix seconds corresponding to evaluation time T. You can use it to verify a query request at a fixed timestamp:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=1735689600'
~~~

The expected scalar result has value **1735689600**, assuming the API/engine runs properly. This verifies that Prometheus understands the `time` parameter as the intended timestamp; it **does not verify that metric samples exist at that timestamp**.

### 5.5. timestamp(metric) is not the same as time()

If the latest sample of **up{instance="checkout-a:9090"}** was scraped at **T-15s**, querying:

~~~promql
timestamp(up{instance="checkout-a:9090"})
~~~

can return a sample value equal to the raw sample timestamp:

~~~text
1735689585
~~~

At the same evaluation time T=1735689600, the timestamp in JSON output **value[0]** can still be T, while the value part **value[1]** is **"1735689585"**.

That separates:

- **time()** → when the engine evaluates.
- **timestamp(metric)** → timestamp of the actual sample chosen by the selector.
- **API response `value[0]`** → timestamp attached to the query result sample.

### 5.6. What does the difference between T and the raw sample mean?

A reference expression:

~~~promql
time() - timestamp(up{job="checkout"})
~~~

gives the age of the selected **up** sample in seconds, at evaluation time. For example, **15** means the latest sample is about 15 seconds older than T.

However, if a target disappears from the instant vector due to staleness/lookback, it **does not produce an infinite-age sample**; that element is simply absent. Monitoring missing targets requires separate inventory and alerts, not just calculating age on still-present series.

### 5.7. Querying future times or outside retention

If you send a `time` far in the future, an instant selector may find no samples within lookback, even though **time()** still returns the T you requested. If T is too far in the past, TSDB may have already deleted blocks per retention.

Do not use an empty query to conclude a workload was down at that timestamp without verifying **retention, ingested data, lookback, staleness**, and system time.

## 6. Lookback and staleness: why does T have no data?

### 6.1. Rule for selecting the nearest sample

In standard instant selector usage, the engine finds the **latest sample at or before T** within a lookback interval. Default lookback is typically **5 minutes** and can be adjusted via configuration or the query's **lookback_delta** parameter.

If the sample is too old, the series is not returned. If a **stale marker** is newer than the valid sample, the engine also stops treating that series as present after the stale timestamp.

**Do not think of lookback as a mechanism extending application lifetime**: it is simply a PromQL rule for selecting already-observed data.

### 6.2. Scenario table at a fixed T

Suppose:

~~~text
T = 2025-01-01T00:00:00Z = 1735689600
Lookback = 5 minutes
~~~

| Series | Last sample | Value | Status at T |
|---|---|---:|---|
| checkout-a | 23:59:45Z (T-15s) | 1 | Selectable, within lookback |
| checkout-b | 23:56:00Z (T-4m) | 0 | Selectable if no stale marker |
| checkout-c | 23:54:00Z (T-6m) | 1 | Beyond lookback, absent |
| checkout-d | 23:59:30Z (T-30s) | 1 | Has stale marker at 23:59:55Z, so absent |

This table is constructed for reasoning about PromQL mechanics, **not a snapshot of a real system**.

`checkout-b` can appear with `up=0` that is four minutes old if no newer sample or marker exists. Do not infer that `checkout-b` just failed at T solely from this `0` value.

### 6.3. Adjusting lookback_delta

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=1735689600' \
  --data-urlencode 'lookback_delta=1m'
~~~

With the table above, `checkout-b` has its last sample at T-4m, so it is **no longer selected** when `lookback=1m`. `checkout-a` can still be selected. `checkout-d` remains absent due to the stale marker. `checkout-c` is also absent.

This changes the **display rule for old data**, not a fix for failed scrapes or a way to regenerate samples.

### 6.4. Stale marker vs. 0 sample

When a target is still scraped but the scrape fails, Prometheus can record **up=0**, while application metrics receive no new samples and may be marked stale depending on scrape behavior.

When a target is removed from discovery, series associated with that target can be marked stale and disappear from instant queries. A query:

~~~promql
sum by (job) (up{job="checkout"})
~~~

only sums **present `up` series**; it does not automatically know how many targets ought to be in inventory. A job that loses all targets can return an **empty vector** instead of a 0 sample.

### 6.5. Rate window is not instant selector lookback

~~~promql
up{job="checkout"}
~~~

picks the sample at or before T per lookback/staleness.

~~~promql
count_over_time(up{job="checkout"}[5m])
~~~

counts the samples within the five-minute window for each series, **not the number of targets or how many times the application worked well**. Range selectors examine multiple samples in the window and handle stale markers differently from instant selectors.

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

requires enough Counter samples in the window to calculate a rate. A series absent from an instant selector may still have historical samples in a range vector; do not use the existence of a rate value over a window as proof that the target **is up at T**.

### 6.6. Common mistakes when “fixing” missing data

- Changing lookback from 5 minutes to 1 hour so charts are not blank: can display stale data as current state.
- Adding **or vector(0)** to every query: can mask scrape failures as 0.
- Using only **avg(up)** to measure uptime: the denominator is the number of **still-present** target series, not expected targets.
- Querying at T without checking ingest delay: a query run before samples arrive may differ from one re-run later.

Monitor scrape health, discovery inventory, and data freshness separately from application metric semantics.

## 7. Writing correct PromQL at a single timestamp T: rate, offset, and @

### 7.1. Checking scrape status

~~~promql
up{job="checkout"}
~~~

returns all `up` samples valid within lookback at T.

~~~promql
up{job="checkout"} == 0
~~~

keeps only targets that still have an **up** series with value **0**. A comparison without **bool** filters out non-matching elements; it does not turn `up=1` series into 0.

~~~promql
count by (job) (up{job="checkout"})
~~~

counts the number of present `up` series per job.

~~~promql
sum by (job) (up{job="checkout"})
~~~

counts successfully scraped targets **among the present `up` series**, since each `up` series holds 0 or 1. This sum does not know about targets already removed from service discovery.

### 7.2. Querying scrape success ratio of present targets

~~~promql
avg by (job) (up{job="checkout"})
~~~

At a point T, **avg(up)** can equal 0.75 if out of four targets with `up` series, three have `up=1` and one has `up=0`. This is **not a 30-day availability SLA**, and does not automatically detect a fifth target that vanished completely from discovery.

For a reliable availability SLA, you need expected targets, sample history, and an explicit policy for missing/stale handling.

### 7.3. Throughput query is still an instant query

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

At T, Prometheus uses Counter samples in the window **(T-5m, T]**, estimates the per-series rate (handling resets), and sums rates by `service`. It returns **one value at T per service**, not a 5-minute series of points from the API.

**Rate before sum** is a critical order for Counters with per-instance resets. Summing raw Counters before taking `rate` can misinterpret single-instance restarts or produce fake spikes.

### 7.4. Checking error/throughput ratio at the same T

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production",
    status_class="5xx"
  }[5m])
)
/
on(service)
sum by (service) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

Numerator and denominator are evaluated at **the same T and same 5-minute window**, with compatible grouping labels. If multiple clusters or tenants share the same `service` name, preserve the source-distinguishing labels in **by** and **on**.

If the numerator does not exist because there is no 5xx Counter series, the result can be empty even when the denominator has traffic. Do not default empty = 0% error without checking instrumentation and telemetry availability.

### 7.5. Histogram calculation at an instant

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

Even though the query uses buckets and a `[5m]` window, this is still an **instant query** computing an estimated p95 at T per service.

Note that classic histograms must retain the **le** label before calling **histogram_quantile()**. The p95 value is in **seconds** if `duration_seconds` uses seconds, not a percentage.

### 7.6. offset shifts the selector's data lookup point

~~~promql
up{job="checkout"} offset 5m
~~~

When the API evaluates at T, the selector fetches data corresponding to **T-5 minutes**, not T. Similarly:

~~~promql
rate(http_requests_total{job="checkout"}[5m] offset 1h)
~~~

evaluates `rate` over a five-minute window **one hour before T**.

**offset** attaches immediately after a selector or range selector. Valid example:

~~~promql
sum(up{job="checkout"} offset 5m)
~~~

Do not write:

~~~promql
sum(up{job="checkout"}) offset 5m
~~~

because `offset` does not apply in that position to an aggregation expression.

### 7.7. API `time` parameter and `offset` are not identical

Consider the query:

~~~promql
up{job="checkout"} offset 5m
~~~

evaluated at **time=T**. For that selector alone, data is fetched similarly to querying **up{job="checkout"}** at **T-5m**, ignoring contextual differences.

However, with the expression:

~~~promql
time() - timestamp(up{job="checkout"} offset 5m)
~~~

**time() still returns T**, while the selector reads samples around **T-5m**. If you change **the whole API time=T-5m**, `time()` changes as well. Thus the two approaches are not equivalent for expressions containing evaluation-time-dependent functions or multiple selectors with different offsets.

### 7.8. @ pins a selector's evaluation time

PromQL supports the **@** modifier on selectors:

~~~promql
up{job="checkout"} @ 1735689600
~~~

It fixes the timestamp at which the selector views data to **2025-01-01T00:00:00Z**. When calling the API without `time`, the selector is anchored by `@`, while other parts like **time()** still depend on the outer evaluation time.

For example:

~~~promql
sum(up{job="checkout"} @ 1735689600)
~~~

is valid; whereas:

~~~promql
sum(up{job="checkout"}) @ 1735689600
~~~

is invalid because `@` does not attach to `sum`.

Range selectors can use:

~~~promql
rate(http_requests_total[5m] @ 1735689600)
~~~

and combine with `offset` when needed:

~~~promql
rate(http_requests_total[5m] @ 1735689600 offset 1h)
~~~

In the last example, the range window is anchored **one hour before the `@` timestamp**, not one hour before the HTTP request was sent.

### 7.9. @ start() and @ end() in instant queries

~~~promql
up @ start()
~~~

~~~promql
up @ end()
~~~

For **instant queries**, **start()** and **end()** both resolve to evaluation time T, rather than producing “start and end of a day.” For **range queries**, they correspond to the start/end timestamps of the requested range and stay constant across steps.

### 7.10. A rule for preserving reproducibility

When debugging a dashboard or alert, record:

~~~text
Verbatim PromQL expression
API endpoint
Evaluation timestamp T
Prometheus/backend and version
Range selector windows
offset/@ modifiers
Label selectors
Datasource, HA dedup, and ingestion delay
~~~

If you only note “query at 07:00” without timezone, expression, and backend, it is hard to prove why a re-run returns a different result.

## 8. How do /api/v1/query and /api/v1/query_range differ?

### 8.1. Two endpoints with distinct responsibilities

| Criterion | /api/v1/query | /api/v1/query_range |
|---|---|---|
| Number of evaluation instants | Single T | Multiple T from start to end by step |
| Time parameters | **time** (optional) | **start, end, step** |
| Common use cases | Health snapshot, single-point lookup, automation | Charting, trend analysis |
| Result data | vector/scalar/matrix/string depending on expression | Usually matrix across evaluation steps |
| Queries using rate([5m])? | Yes | Yes |
| Computes at an arbitrary second? | Yes | One of multiple steps |
| Risk when step is too small | No step, though expression can still be heavy | Very high evaluations and output points |

### 8.2. Same expression, different evaluation behavior

Instant:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(http_requests_total[5m]))' \
  --data-urlencode 'time=1735689600'
~~~

Range:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum(rate(http_requests_total[5m]))' \
  --data-urlencode 'start=2024-12-31T23:50:00Z' \
  --data-urlencode 'end=2025-01-01T00:00:00Z' \
  --data-urlencode 'step=1m'
~~~

A range query evaluates the expression at multiple timestamps from `start` to `end` (including endpoints aligned to the step). It **does not mean** `rate([5m])` is calculated once and repeated across points; each evaluation step has its own preceding window.

### 8.3. Example count of evaluation timestamps

If:

~~~text
start = 2025-01-01T00:00:00Z
end   = 2025-01-01T00:10:00Z
step  = 1m
~~~

there will be **11 evaluation timestamps** when both ends are included and the interval divides evenly: 00:00, 00:01, …, 00:10.

Meanwhile:

~~~text
/api/v1/query?query=up&time=2025-01-01T00:10:00Z
~~~

evaluates **only the single timestamp 00:10**. Do not use `query_range` to ask “which target is down right now?” if you do not need the entire time series.

### 8.4. Instant query with a range selector vs. range query

Three expressions/requests:

1. **query=up** → vector of values present at T.
2. **query=up[5m]** → matrix of raw samples in the five minutes preceding T.
3. **query_range=up**, start/end/step → matrix of **instant values re-evaluated at multiple T**.

They can return similar-looking JSON `resultType` values while **selecting timestamps differently**. When inspecting raw samples for missed scrapes, approach 2 reveals which timestamps actually exist; approach 3 serves step-based charting.

### 8.5. Historical queries may differ from results run at the time

If you query a past timestamp T after late data has arrived, relabeling configuration has changed, or a remote backend has finished ingesting, today's result at T may differ from what a client saw **at actual time T**. Therefore, reproducibility must note backend data state, not just the timestamp.

Do not assume **query at T** is an immutable snapshot saved at exact time T unless your architecture specifically guarantees that.

## 9. HTTP status, Prometheus status, and error categories

### 9.1. Three status layers to read

A client must separate:

1. **HTTP status code** of the request (200, 400, 422, 503…).
2. **JSON status** returned by the API: **success** or **error**.
3. **Metric sample values**: `up=0`, error ratio, `NaN`, `Inf`, or `result=[]`.

**HTTP 200 does not mean up=1.** A query can succeed and return metrics showing the application is down. Conversely, an API HTTP 503 means the query timed out/aborted, not directly proving checkout failed.

### 9.2. Common status codes per Prometheus docs

| HTTP code | Common meaning | Example causes |
|---|---|---|
| **2xx** | API handled the request successfully | Has result or result=[] |
| **400 Bad Request** | Missing or invalid parameter | Missing query, unparseable timestamp |
| **422 Unprocessable Entity** | Expression cannot be executed | PromQL expression or matching/type evaluation error |
| **503 Service Unavailable** | Query timed out or aborted | Expression too expensive, timeout/cancel |

Errors occurring **before the request reaches the API handler** (proxy, authentication, routing) can return other codes like 401, 403, 404, 429, 502 depending on architecture. Do not expect every error to be wrapped in standard Prometheus JSON when a reverse proxy sits in front.

### 9.3. Envelope when API reports error

~~~json
{
  "status": "error",
  "errorType": "execution",
  "error": "A representative query execution failure"
}
~~~

This is **structurally illustrative JSON**, not a verbatim Prometheus error string. On error, **errorType** and **error** explain the type and detail. Some cases may include partial `data` depending on version/behavior; do not treat partial data as a fully validated result when `status=error`.

### 9.4. Examples of error categories to distinguish

**Invalid time parameter:**

~~~bash
curl -i -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up' \
  --data-urlencode 'time=khong-phai-timestamp'
~~~

Expect a parameter parsing error, typically in the **400** class.

**Invalid PromQL:**

~~~bash
curl -i -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) ('
~~~

Expect an expression error; the HTTP code depends on the specific error/API version, typically represented via `errorType` and JSON `status=error`. Do not assume one single HTTP code for all syntax and runtime errors.

**Overloaded or timed-out query:**

~~~bash
curl -i -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up' \
  --data-urlencode 'timeout=1ms'
~~~

A short timeout example may be insufficient for a query to finish, though **you cannot claim a simple `up` query is guaranteed to time out**. Server config and load determine the outcome; do not run load-inducing test queries on production.

### 9.5. API errors differ from having no data

A successful response:

~~~json
{
  "status": "success",
  "data": {"resultType": "vector", "result": []}
}
~~~

**is not an exception**. When a service's metric is missing, the client should report **NO_DATA** or **MISSING_SERIES** per its contract, not turn it into a connection error.

In an availability-checking dashboard, three independent states may be needed:

~~~text
API_ERROR     = API request failed to execute
NO_DATA       = API succeeded but no matching series
SAMPLE_ZERO   = valid sample present with value 0
~~~

For metric **up**, `SAMPLE_ZERO` suggests scrape failed; for other metrics, 0 may be completely healthy (like 0 errors). The meaning of 0 depends on metric semantics.

### 9.6. Warnings/infos must be read alongside data

Responses may contain **warnings** and **infos** even when **status=success**, especially in operations involving native histograms or incompatible sample groups. If a client only parses **data.result** and discards annotations completely, cases of dropped data can silently alter dashboards.

When using results for alerting or cost reporting, capture warnings/infos appropriately without exposing sensitive label values in uncontrolled logs.

## 10. limit, timeout, and the cost of an instant query

### 10.1. Instant queries can still be very expensive

A query like:

~~~promql
sum(
  rate(http_requests_total{environment="production"}[30d])
)
~~~

has only one evaluation timestamp, yet it may have to read **30 days of Counter samples from a huge number of series** if backend retention covers it. **One instant does not mean a cheap query**.

Hypothetical scale example:

~~~text
100,000 Counter series
Scrape interval 15s
Range window [5m] ≈ 20 raw sample slots/series
~2,000,000 raw sample slots before accounting for missing samples
~~~

This is a rough estimate of potential data volume to process, not the exact number of samples the engine reads or CPU spent. The query engine uses indexes, caches, chunk processing, and other optimizations.

### 10.2. limit caps result size, not comprehensive CPU protection

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up' \
  --data-urlencode 'limit=10'
~~~

may return at most **10 series** in the result, yet Prometheus still has to execute the expression to compute the result. **Do not use limit=10 to check “ten worst failing targets”**; element order is not guaranteed.

If you truly want top 10 CPU usage by instance:

~~~promql
topk(
  10,
  sum by (instance) (
    rate(process_cpu_seconds_total[5m])
  )
)
~~~

This formula is illustrative. The process CPU seconds Counter may have multiple series across different labels; defining “top instance” requires matching the right source set and labels.

### 10.3. timeout and client-side deadline differ

~~~bash
curl --max-time 12 -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(http_requests_total[5m]))' \
  --data-urlencode 'timeout=10s'
~~~

- **timeout=10s**: server-side query timeout parameter, capped by Prometheus ceiling.
- **--max-time 12**: curl's total client-side time limit, including connection/data transfer.

A client can time out while the server is still processing/canceling the query depending on architecture. If a timeout occurs in a proxy, the HTTP code and body may differ from standard Prometheus errors. Do not aggressively retry a very heavy query without addressing the root cause.

### 10.4. stats if supported

Some Prometheus versions provide **stats=true** or **stats=all** to inspect execution details such as timings or sample counts. Check the documentation for your running version because response format and granularity can change.

**stats does not make queries cheaper**; it is purely a cost-observability tool. Stats data may be unavailable on PromQL-compatible remote APIs or stripped by proxies.

### 10.5. Cardinality and broad selector queries

~~~promql
{__name__=~".+"}
~~~

is a broad selector that can match a massive number of series. Using it to explore production without infrastructure guardrails can create heavy load; to browse metric names or label values, use the appropriate metadata endpoints and adhere to system access policies.

When you know the job/service, select specifically:

~~~promql
up{job="checkout"}
~~~

and for Counters:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout",environment="production"}[5m])
)
~~~

Avoid “match everything” regexes just because the API accepts an instant query. Both correctness and performance improve when scope is clearly defined.

### 10.6. Query cache and recording rules

If the same complex query is called continuously by Grafana, consider **recording rules** to precompute it or query frontend caching on supporting backends. Recording rules create additional time series, incurring CPU evaluation and storage costs; rules do not automatically make repeated queries free.

A very light instant lookup like **up{job="checkout"}** rarely needs a recording rule just to read a single sample. For `rate`+`sum` over hundreds of thousands of Counter series shared across dashboards, precomputing can make sense after measuring query cost, label grouping, and new series count.

Do not create recording rules to hide high-cardinality source metrics caused by unbounded labels like `request_id`/raw URL; raw TSDB still has to ingest all those series.

## 11. Applying instant queries in Grafana, alerts, and multi-Prometheus setups

### 11.1. A status dashboard at timestamp T

Set of queries used on a checkout status page:

~~~promql
up{job="checkout"}
~~~

~~~promql
sum by (service) (
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
~~~

~~~promql
sum by (service) (
  rate(http_requests_total{
    job="checkout",
    environment="production",
    status_class="5xx"
  }[5m])
)
~~~

Each expression evaluates at T; the two `rate` expressions use past samples within `[5m]`. If a dashboard invokes panels sequentially at slightly different “now” times, discrepancies can occur as scrapes/rule evaluations happen between calls. To build a strictly comparable snapshot, queries must use **the same T** and **the same datasource**.

### 11.2. Querying when an alert fires

An illustrative alerting rule:

~~~yaml
groups:
  - name: checkout-availability
    rules:
      - alert: CheckoutTargetDown
        expr: |
          up{job="checkout",environment="production"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Scrape failed: {{ $labels.instance }}"
~~~

When an alert fires, an engineer can query the same expression via **/api/v1/query** at an evaluation timestamp near the alert time to see output labels.

However, **for: 2m** tracks pending/firing state across **multiple rule evaluations**, so a single instant query at T cannot by itself reproduce the entire “for” duration history. Debugging how long an alert held continuously requires inspecting multiple evaluation timestamps, alert state, and metrics/rules history.

### 11.3. Recording rules and sample recording time

Suppose a rule:

~~~yaml
groups:
  - name: checkout-rate
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{
              job="checkout",
              environment="production"
            }[5m])
          )
~~~

If querying **service:http_requests:rate5m** at a T falling between two evaluations, the engine may pick the latest valid recorded sample. It does not re-execute `rate`+`sum` right at T.

Conversely, querying directly:

~~~promql
sum by (service) (
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
~~~

evaluates the fresh expression at T. The two values can differ due to cadence, lookback, or data delay; do not assume a recording rule is wrong simply because its sample is one evaluation interval older than T.

### 11.4. Grafana Instant vs. Range

A **Stat** panel wanting only the current value typically suits an instant query. A **Time series** panel usually needs **query_range** to plot multiple points. However, Grafana UI lets you select the query type; to confirm which endpoint is actually used, check **Query inspector**.

Grafana variables:

~~~promql
sum(rate(http_requests_total[$__rate_interval]))
~~~

are substituted by Grafana before sending to Prometheus. If copying straight into curl to call **/api/v1/query** directly, Prometheus does not know the **$__rate_interval** variable. Replace it with a concrete duration, such as **[5m]**.

### 11.5. Labels, discovery, and external_labels

**job** and **instance** labels can originate from scrape target/relabeling; **environment** or **cluster** may come from another pipeline. **external_labels** in Prometheus config mainly apply to external communication (like remote write/federation), and do not automatically appear on all raw series in local PromQL.

For example:

~~~promql
up{cluster="vn-a"}
~~~

may be empty on local Prometheus if `cluster` only exists in `external_labels`, yet return values on a remote backend after ingestion. When debugging differences, compare **actual labels** in each datasource rather than inferring from config names.

### 11.6. Multi-cluster and HA

If two clusters share **service="checkout"**, the query:

~~~promql
sum by (service) (rate(http_requests_total[5m]))
~~~

can sum both sources if queried together. In systems requiring cluster isolation, use proper selectors and grouping:

~~~promql
sum by (cluster, environment, service) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

These labels must actually exist in the queried data. In HA, the backend may deduplicate two replicas; **dropping the `replica` label inside a `sum` is not deduplication**, and can double-count.

Moreover, remote backends may ingest with delay, causing query results at the same T to differ between local and remote until data arrives completely.

### 11.7. Access security and sensitive data

Even though **/api/v1/query** is a read endpoint, it can still expose labels, host identifiers, service/tenant names, and internal metadata; meanwhile, overly broad queries can create resource pressure. In production:

- Restrict access via internal networks, reverse proxies, TLS, and proper authentication/authorization.
- Use least-privilege identities for automation, isolating tenants where architecture supports it.
- Apply timeouts, concurrency/rate limits, and monitor query load.
- Do not place secrets, tokens, or PII into labels/queries, URL logs, or public responses.
- Do not treat POST bodies as safe from logging; do not substitute POST for TLS.
- Do not let public dashboards run arbitrary PromQL against production backends without controls.

Receiving HTTP 200 from the API does not prove the caller is authorized to view all tenants' data; permissions must be enforced at the system's access control layer.

## 12. Reading the API robustly in code

An automation app should not simply extract **data.result[0].value[1]** and draw conclusions. It must distinguish HTTP errors, JSON errors, `resultType`, empty vectors, histogram samples, non-finite numbers, and stale data.

### 12.1. Python requests: safe parsing example

~~~python
import math
import requests

base_url = "http://localhost:9090"
query_params = {
    "query": 'up{job="checkout"}',
    "time": "2025-01-01T00:00:00Z",
    "timeout": "10s",
    "limit": "100",
}

response = requests.get(
    base_url + "/api/v1/query",
    params=query_params,
    timeout=12,
)
response.raise_for_status()

payload = response.json()
if payload.get("status") != "success":
    raise RuntimeError(payload.get("error", "Prometheus query failed"))

for warning in payload.get("warnings", []):
    print("PROMQL WARNING:", warning)

for info in payload.get("infos", []):
    print("PROMQL INFO:", info)

data = payload.get("data", {})
if data.get("resultType") != "vector":
    raise TypeError("Expected an instant vector")

rows = data.get("result", [])
if not rows:
    print("NO_DATA: no matching series at evaluation time")
else:
    for row in rows:
        labels = row.get("metric", {})

        if "histogram" in row:
            print("native histogram:", labels)
            continue

        pair = row.get("value")
        if not pair:
            continue

        evaluated_at = float(pair[0])
        sample_value = float(pair[1])

        if not math.isfinite(sample_value):
            print("Non-finite float sample:", labels, pair[1])
        else:
            print(labels, evaluated_at, sample_value)
~~~

This is **illustrative code in documentation**, not a program executed in the workspace. The example omits production credentials/TLS, request pooling, retries, timeout budgets, and structured logging; add them per organizational standards.

The 2025 timestamp only illustrates syntax. In an environment where retention no longer holds that timestamp, **NO_DATA is the predictable outcome**.

### 12.2. Layered parsing workflow

A production client can check:

1. Did the **connection** succeed; were there TCP, TLS, DNS, or proxy errors?
2. Is the **HTTP status code** 2xx?
3. Does the **body** parse as JSON, or did a proxy return HTML/text errors?
4. Is Prometheus's **status** field `success` or `error`?
5. Does **data.resultType** match the expected expression type?
6. Do **warnings/infos** need logging or lower confidence?
7. Is **data.result** empty or populated with series?
8. Is each sample a float **value** or a native **histogram**?
9. Is the float value `NaN`/`Inf`?
10. Do the labels match the intended `job/instance/service/cluster`?

When encountering HTTP 503 from a proxy, the body may not match Prometheus's JSON schema. Do not write clients assuming every error contains **payload.errorType**.

### 12.3. JavaScript: form encoding with URLSearchParams

~~~javascript
const endpoint = "http://localhost:9090/api/v1/query";

const body = new URLSearchParams({
  query: 'up{job="checkout"}',
  time: "2025-01-01T00:00:00Z",
  timeout: "10s"
});

async function getInstant() {
  const response = await fetch(endpoint, {
    method: "POST",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded"
    },
    body: body.toString()
  });

  if (!response.ok) {
    throw new Error("HTTP status " + response.status);
  }

  const payload = await response.json();
  if (payload.status !== "success") {
    throw new Error(payload.error || "query failed");
  }
  if (payload.data?.resultType !== "vector") {
    throw new Error("unexpected resultType");
  }
  return payload.data.result;
}
~~~

**URLSearchParams** handles URL encoding for the query and RFC3339 offsets containing `+`. In real applications, add timeouts/cancellation and bound concurrency.

### 12.4. The `value` array holds two distinct pieces of information

A float instant vector element:

~~~json
{
  "metric": {
    "__name__": "up",
    "job": "checkout",
    "instance": "checkout-a"
  },
  "value": [1735689600, "1"]
}
~~~

**value[0]** is the timestamp of the **query result sample** at T; **value[1]** is the expression value. To find out when the raw sample was scraped, use **timestamp(metric)** instead of assuming `value[0]` equals the scrape timestamp.

If `resultType=scalar`, `data.result` is directly the `[timestamp,"value"]` pair, not an array of metric objects. If the series contains a native histogram, the timestamp and histogram object pair sits in the **histogram** field, not **value**.

### 12.5. Retries, circuit breakers, and no-data handling

| Status | Retry exact request immediately? | Handling direction |
|---|---|---|
| HTTP 400 | Usually no | Fix parameters/encoding |
| HTTP 422 | Usually no | Fix PromQL or matching/type |
| HTTP 503 | Bounded retries possible | Backoff, concurrency cap, check engine load |
| Client timeout | Possible, bounded | Verify proxy/server, do not amplify load |
| HTTP 200, result=[] | Not by default | Check lookback, staleness, scope, and retention |
| HTTP 200, sample=0 | Not an API error | Interpret per metric semantics |
| HTTP 200, warnings/infos | Must record | Check annotation and impact level |

Do not use infinite retry loops on a query that continually times out due to high cost; it only increases load. Automation should have at least three states—**API_ERROR**, **NO_DATA**, **SAMPLE_PRESENT**—and then apply business semantics to `SAMPLE_PRESENT`.

## 13. Runbook: investigating wrong-time, empty, or unexpected query results

### 13.1. Symptom and cause table

| Symptom | Common cause | Check direction |
|---|---|---|
| Current query has data, historical T is empty | T outside retention or old labelset changed | Check timestamp and historical data |
| Queried 07:00 but saw 14:00 event | Confused `Z` with UTC+07 | Specify T in RFC3339 with offset or Unix seconds |
| `value[0]` matches T but data is old | Lookback picked latest sample before T | Query `timestamp(metric)` |
| A target missing from `up`, yet `avg(up)=1` | Target removed from discovery | Compare target inventory and stale markers |
| API 200 returns `result=[]` | No match, lookback, staleness, `rate` lacks samples | Run raw selectors and `count_over_time` |
| API 400 | Invalid/missing param or malformed `time` | Use `--data-urlencode`, validate RFC3339 |
| API 422 | PromQL cannot execute | Read `errorType/error` |
| API 503 | Timeout/abort | Narrow query, inspect engine load |
| `limit=10` not returning top 10 | `limit` only slices output series | Use `topk` and proper grouping |
| POST fails while GET works | Different body encoding/Content-Type | Use `x-www-form-urlencoded` |
| Scalar parsed as vector | Did not check `resultType` | Branch on `resultType` |
| Native histogram treated as missing value | Parser only supports float | Handle `histogram` field |
| Grafana differs from curl | Different mode, variables, datasource, T | Inspect Query inspector |
| Result at same T changes after minutes | Late backend data or config changed | Check ingestion lag, backend |
| API has warnings despite success | Query engine returned annotation | Read `warnings/infos` |

### 13.2. Step 1 — Pin T, timezone, and datasource

Record:

~~~text
HTTP method: GET or POST
Endpoint: http://localhost:9090/api/v1/query
Expression: up{job="checkout"}
T (UTC): 2025-01-01T00:00:00Z
T (Unix seconds): 1735689600
Datasource/cluster: Selected Prometheus
~~~

This is an illustrative timestamp. For real incidents, take T from alerts/logs and convert accurately to UTC. Never pick “7 o'clock” arbitrarily without recording the timezone.

### 13.3. Step 2 — Use time() to confirm parameter parsing

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=1735689600'
~~~

If the scalar value is exactly **1735689600**, the engine understood the evaluation timestamp. This does not prove Prometheus holds raw metrics at that timestamp.

### 13.4. Step 3 — Check selectors and labels

~~~promql
up
~~~

~~~promql
up{job="checkout"}
~~~

~~~promql
count by (job) (up)
~~~

If the `job` label differs from expectations after relabeling, the selector may be empty. If a target was removed from discovery, no `up` series exists for it even though it existed previously.

### 13.5. Step 4 — Inspect sample age and staleness

~~~promql
timestamp(up{job="checkout"})
~~~

~~~promql
time() - timestamp(up{job="checkout"})
~~~

When a sample is present in the instant vector, the second expression returns the raw sample's age at T (in seconds). If it is stale, the series is completely absent from this expression; check history via a range vector or `query_range` and inventory.

### 13.6. Step 5 — Inspect data in a window

~~~promql
up{job="checkout"}[5m]
~~~

~~~promql
count_over_time(up{job="checkout"}[5m])
~~~

`count_over_time` returns **the count of raw samples in the window**, not an uptime ratio or request count. If you need multiple timestamps, use **/api/v1/query_range** with an appropriate step and narrow range.

### 13.7. Step 6 — Troubleshoot empty rate

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

If there is no output, try:

~~~promql
count_over_time(http_requests_total{job="checkout"}[5m])
~~~

~~~promql
resets(http_requests_total{job="checkout"}[1h])
~~~

Counter `rate` normally needs at least two valid samples in the window. A newly created series, missed scrapes, or changed labels can lack enough samples. **resets()** detects observed Counter decreases, and cannot recover restarts if no scrape data exists.

### 13.8. Step 7 — Read full JSON and HTTP status

Record the fields:

~~~text
HTTP code
JSON status
errorType / error
data.resultType
number of series in data.result
warnings / infos if present
~~~

Do not leak sensitive response info into public logs. If `status=success` and `result=[]`, handle it as `NO_DATA` rather than turning it into `API_ERROR`.

### 13.9. Step 8 — Compare Grafana, local Prometheus, and remote backend

Check:

1. Is Grafana running Instant or Range, and using the same T?
2. Have Grafana variables in the query been interpolated?
3. Does the backend have enough retention to query historical T?
4. Do local metrics have a real `cluster` label or only `external_labels`?
5. Does remote write have lag or HA dedup differing from local?
6. How often do recording rules evaluate, and is there a sample at T?
7. Does the expression preserve the labels needed to isolate tenants/environments?

Only after verifying these points can you conclude differences reflect the actual workload rather than API/scope/time mismatches.

### 13.10. Runbook exit criteria

An investigation reaches a conclusion once you have recorded **expression, T, timezone, datasource, result type, HTTP status**, confirmed the raw sample timestamp or reason for missing series, and separated query errors from scrape failures or delayed data. If the system needs fixing, fix the right layer (instrumentation, discovery/relabeling, query, backend, or dashboard) rather than zero-filling or stretching lookback far out to mask incidents.

## 14. Hands-on lab: reproduce a snapshot at T

### 14.1. Goal and conditions

This lab has two parts:

- **Part A:** reason over the given sample dataset, requiring no live Prometheus.
- **Part B:** call an authorized Prometheus and pick a T **within that environment's retention**.

Within the lesson-authoring workflow, all code snippets are **illustrative documentation only**—do not run tests on production, create extra files, or modify TSDB.

### 14.2. Simulated data at a point in time

Conventions:

~~~text
Evaluation time T = 2025-01-01T00:00:00Z
                  = 1735689600 Unix seconds
Default lookback  = 5 minutes
Metric            = up{job="checkout",instance="..."}
~~~

Assume TSDB holds the following:

| Instance | Last valid sample before T | Value | Additional notes |
|---|---|---:|---|
| checkout-a | T-15s = 23:59:45Z | 1 | No stale marker |
| checkout-b | T-240s = 23:56:00Z | 0 | No stale marker |
| checkout-c | T-360s = 23:54:00Z | 1 | No stale marker |
| checkout-d | T-30s = 23:59:30Z | 1 | Stale marker at T-5s |

This is **hypothetical lesson data**, not the live state of any real Prometheus.

### 14.3. Evaluate instant selector with 5-minute lookback

~~~promql
up{job="checkout"}
~~~

At T, the hypothetical result includes:

~~~text
{job="checkout",instance="checkout-a"} 1
{job="checkout",instance="checkout-b"} 0
~~~

Explanation:

- `checkout-a` has a sample at T-15s, within lookback.
- `checkout-b` has a sample at T-4m, still within lookback without a stale marker.
- `checkout-c` has a sample at T-6m, beyond lookback.
- `checkout-d` has a stale marker newer than its raw sample, so it is no longer present.

**Output series count = 2, not 4**. Do not synthesize 0 values for `checkout-c`/`d`.

### 14.4. JSON response for A/B

In the simulated example, the instant query response corresponds to:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "checkout-a"
        },
        "value": [1735689600, "1"]
      },
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "checkout-b"
        },
        "value": [1735689600, "0"]
      }
    ]
  }
}
~~~

**Both result samples carry the evaluation timestamp T** even though raw samples occurred at T-15s and T-240s. Results do not necessarily appear in A/B order in a real API call.

### 14.5. Compute aggregations at T

~~~promql
count(up{job="checkout"})
~~~

Expect a scalar-like instant-vector output with **value 2** (a single label-less vector element), because two series are present. Do not confuse **count()** (aggregation returning a vector) with reading a two-element **data.result** array in the API.

~~~promql
sum(up{job="checkout"})
~~~

Expect **1**, because 1+0=1.

~~~promql
avg(up{job="checkout"})
~~~

Expect **0.5**, because (1+0)/2=0.5. This is the successful-scrape ratio **across the two targets present in the hypothetical dataset**, not the ratio across all four expected targets.

~~~promql
up{job="checkout"} == 0
~~~

Keeps only `checkout-b` (with sample value 0), because comparison without `bool` filters out `checkout-a` and does not generate elements for `checkout-c`/`d`.

### 14.6. Compute raw sample age

~~~promql
timestamp(up{job="checkout"})
~~~

Expected:

~~~text
checkout-a: 1735689585
checkout-b: 1735689360
~~~

And:

~~~promql
time() - timestamp(up{job="checkout"})
~~~

returns:

~~~text
checkout-a: 15 seconds
checkout-b: 240 seconds
~~~

Now you can see `checkout-b`'s sample is already four minutes old, so its appearance with `up=0` does not mean Prometheus just failed to scrape it right at T.

### 14.7. Change lookback_delta to one minute

Query:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=1735689600' \
  --data-urlencode 'lookback_delta=1m'
~~~

With the simulated data:

~~~text
checkout-a: still has T-15s sample
checkout-b: absent because T-240s sample is older than 1 minute
checkout-c: absent because too old
checkout-d: absent because of stale marker
~~~

Only `checkout-a` remains with value 1. Consequently:

~~~promql
avg(up{job="checkout"})
~~~

at T with 1m lookback will have value **1**, even though **there is no evidence all checkout instances got healthier**. Only the input set changed. This is why `avg(up)` over present targets should not be used as the sole proxy for overall system availability.

### 14.8. Test time() with two representations of timestamp T

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=2025-01-01T00:00:00Z'
~~~

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=1735689600'
~~~

Both reflect the same T. You can also try:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=2025-01-01T07:00:00+07:00'
~~~

**--data-urlencode** ensures the `+` character in the timezone offset is handled properly.

### 14.9. Practice on a real authorized Prometheus

Steps to run on a lab Prometheus or an instance with valid read access:

1. Check the **/api/v1/query** endpoint using **time()** without passing `time`.
2. Pick a T close to present that is past at least a few scrapes, e.g., a recent timestamp within retention.
3. Record T in both RFC3339 UTC and Unix seconds.
4. Query **up** at T, read `resultType` and element count.
5. Query **timestamp(up)** at T to inspect raw sample timestamps.
6. Compare the result timestamp against the raw sample timestamp.
7. Run **count by(job)(up)** and **sum by(job)(up)**.
8. Try **lookback_delta=1m** and compare series counts—do not assume fewer series means Prometheus fixed an error.
9. Run **rate(http_requests_total[5m])** if the metric exists; otherwise, use a real Counter present in the lab.
10. Run **up[5m]** via the instant API and observe `resultType` matrix.
11. Call **/api/v1/query_range** with the same expression over a short window; observe how timestamps differ.
12. Read `warnings/infos` and check why/when a query returns `result=[]`.
13. Document results in a report without exposing tokens, PII, or sensitive labels.

If the lab lacks **http_requests_total**, substitute a real Counter with verified metric name/labels. Do not fabricate measurement results or request production changes just to match examples in this lesson.

### 14.10. Testing POST form in the lab

~~~bash
curl -sS -X POST 'http://localhost:9090/api/v1/query' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=count by(job)(up)' \
  --data-urlencode 'time=1735689600'
~~~

The result depends on actual historical data. If the API returns empty because retention no longer covers 2025, that is not a POST error; replace T with a recent timestamp in your lab and retry.

### 14.11. Lab completion criteria

The learner completes the lab when able to:

- Express T in both UTC and Unix seconds without confusing milliseconds.
- Send proper GET/POST with URL/form encoding.
- Read `resultType`/vector/matrix/scalar and distinguish empty results from sample 0.
- Explain why an older raw sample is still selected at T.
- Correctly compute **count=2**, **sum=1**, **avg=0.5** from the hypothetical table.
- Predict that a 1m lookback keeps only `checkout-a` without implying the whole system is healthy.
- Use `timestamp()` and `time()` to inspect sample age.
- Know when to use `query_range` for trends vs. `query` for a snapshot.

## 15. Evaluation timestamp exercises with answers

Use the A/B/C/D dataset from Section 14 when an exercise does not specify its own data. For all exercises, treat **T=2025-01-01T00:00:00Z**, corresponding to **1735689600 Unix seconds**, and default lookback as 5 minutes.

### 15.1. Exercise 1 — RFC3339 and Unix seconds

**Prompt:** Are the following two `time` values equivalent?

~~~text
2025-01-01T00:00:00Z
1735689600
~~~

**Answer:** Yes. They represent the same UTC instant. However, **1735689600000** is a millisecond value commonly found in JavaScript and is not equivalent to Unix seconds for this timestamp.

### 15.2. Exercise 2 — Timezone conversion

**Prompt:** An event occurred at **07:00 AM Vietnam time** on 01/01/2025. Write two valid `time` values.

**Answer:**

~~~text
2025-01-01T07:00:00+07:00
2025-01-01T00:00:00Z
~~~

Send the first value using URL/form encoding so `+` is not turned into a space.

### 15.3. Exercise 3 — Response timestamp vs. scrape timestamp

**Prompt:** The API returns:

~~~json
{
  "metric": {"__name__": "up", "instance": "checkout-a"},
  "value": [1735689600, "1"]
}
~~~

Can you assert the sample was scraped exactly at T?

**Answer:** No. This is the **evaluation result** timestamp. The raw sample could be at **T-15s**, picked via lookback. Query **timestamp(up{instance="checkout-a"})** to get the selected raw sample's timestamp.

### 15.4. Exercise 4 — Calculating data age

**Prompt:** Raw sample timestamp is **1735689585**, T is **1735689600**. What is the raw sample's age?

**Answer:** **15 seconds**. The expression:

~~~promql
time() - timestamp(up{instance="checkout-a"})
~~~

yields 15 when the sample is valid at T.

### 15.5. Exercise 5 — Lookback exceeded

**Prompt:** `checkout-c` has its last sample at T-6 minutes, with no stale marker. Does it appear in the instant vector under the default 5-minute lookback?

**Answer:** No. It is older than lookback. Do not convert the absent element into a 0 sample.

### 15.6. Exercise 6 — Stale marker

**Prompt:** `checkout-d` has a raw sample `up=1` at T-30s and a stale marker at T-5s. Does querying `up` at T return value 1?

**Answer:** No. A stale marker newer than the raw sample makes the series absent at timestamp T.

### 15.7. Exercise 7 — count, sum, and avg at T

**Prompt:** Only `checkout-a=1` and `checkout-b=0` remain in the instant vector. Calculate:

~~~promql
count(up{job="checkout"})
~~~

~~~promql
sum(up{job="checkout"})
~~~

~~~promql
avg(up{job="checkout"})
~~~

**Answer:** **count=2**, **sum=1**, **avg=0.5**. This is not a conclusion about all four targets in inventory, since c/d have no series in the result.

### 15.8. Exercise 8 — lookback_delta=1m

**Prompt:** `checkout-a` has a sample at T-15s, `checkout-b` at T-4m. Changing lookback to 1m, what are `count` and `avg`?

**Answer:** Only `a` remains present, so **count=1** and **avg=1**. Rising from 0.5 to 1 **does not prove the system was fixed**; an element was simply excluded from the input vector.

### 15.9. Exercise 9 — Distinguishing API success from up=0

**Prompt:** HTTP status 200, JSON `status=success`, result has one sample `up=0`. Is this an API error?

**Answer:** No. The API worked and returned a result. For the `up` metric, 0 indicates a scrape failure on a monitored target. Application availability and target inventory must be assessed separately.

### 15.10. Exercise 10 — Empty response

**Prompt:** HTTP 200, JSON `status=success`, `data.result=[]`. Can we say all checkout instances are down?

**Answer:** No. Possible causes include wrong label matchers, stale metrics, targets removed from discovery, T outside retention, or uningested data. Having no sample differs from `up=0`.

### 15.11. Exercise 11 — rate in an instant query

**Prompt:** Do we have to use `query_range` for this query because it has a `[5m]` range selector?

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

**Answer:** No. The expression returns an instant vector at T, reading raw Counter samples from the preceding window to compute the rate at T.

### 15.12. Exercise 12 — query returning matrix at one T

**Prompt:** Calling `/api/v1/query` with **up[5m]** can return what `resultType`?

**Answer:** **matrix**, because the expression returns a range vector. It is not the same operation as `query_range=up`, where Prometheus runs multiple instant evaluations over `start/end/step`.

### 15.13. Exercise 13 — limit is not topk

**Prompt:** Calling `query=container_memory_usage_bytes` and `limit=5` guarantees these are the 5 containers using the most RAM?

**Answer:** No. `limit` caps the number of returned series; it does not rank by value. If you want top N, write appropriate PromQL:

~~~promql
topk(5, container_memory_usage_bytes)
~~~

On real metrics, you may need to filter empty container/label names and aggregate before ranking.

### 15.14. Exercise 14 — time and offset

**Prompt:** Is querying **up offset 5m** at API `time=T` completely equivalent to querying **up** at `time=T-5m` in all expressions?

**Answer:** For the `up` selector alone, both look at data around T-5m. However, in:

~~~promql
time() - timestamp(up offset 5m)
~~~

**time() still returns T** when API `time=T`, whereas changing the entire API `time` to T-5m also changes `time()`. Do not treat the two as equivalent for arbitrary compound expressions.

### 15.15. Exercise 15 — @ pins the selector timestamp

**Prompt:** Query:

~~~promql
up @ 1735689600
~~~

called with API `time=1735776000`. At what timestamp does the `up` selector look for data?

**Answer:** **1735689600**, because `@` overrides the selector's timestamp. However, an outer **time()** still reflects the API `evaluation time=1735776000`.

### 15.16. Exercise 16 — HTTP errors and business errors

**Prompt:** Classify three responses:

~~~text
A: HTTP 503, query timeout
B: HTTP 200, status=success, result=[]
C: HTTP 200, status=success, result has up=0
~~~

**Answer:** A is **API_ERROR**; B is **NO_DATA**; C is **SAMPLE_PRESENT** with `up=0`, meaning scrape failure per metric semantics. Do not collapse all three into a single `false` value.

### 15.17. Exercise 17 — Parsing native histograms

**Prompt:** The client only reads `row.value`, but a vector element has `row.histogram` and no `row.value`. Is this a Prometheus data bug?

**Answer:** Not necessarily. Native histogram samples are returned via **histogram**, distinct from float **value**. Clients must check sample type. Do not treat a sample without `value` as missing data.

### 15.18. Exercise 18 — Calculating steps in query_range

**Prompt:** `start=00:00`, `end=00:10`, and `step=1m`; how many timestamps are evaluated?

**Answer:** **11** timestamps (00:00, 00:01, …, 00:10), if the interval divides evenly and includes both endpoints. An instant query `time=00:10` has only one evaluation instant.

### 15.19. Exercise 19 — Same T but backend returns differently

**Prompt:** Why can querying at the same T with the same PromQL against a remote backend return different results a few minutes later?

**Answer:** Data may arrive late via remote write or HA dedup, meaning the backend initially lacked all samples. A fixed query T does not make data availability immutable; monitor ingestion lag, TSDB retention, replica labels, and backend config.

### 15.20. Exercise 20 — Do POST and limit protect resources?

**Prompt:** A script POSTs a very heavy query every second and adds **limit=10**. Is Prometheus guaranteed not to overload?

**Answer:** No. POST only changes parameter transport; `limit` typically only caps the number of output series. The query can still read huge numbers of raw samples. Reduce scope/window, cap concurrency/rate, use timeouts, and use caching/recording rules when justified.

### 15.21. Exercise completion criteria

The learner must be able to explain **T, sample timestamp, and lookback**, accurately predict outputs from the sample dataset, read full JSON and status codes, choose `query_range` when trends are needed, place `offset/@` correctly, and write code that does not conflate empty results, sample 0, and `API_ERROR`.

## 16. Implementation checklist, summary, and references

### 16.1. Checklist before integrating /api/v1/query

**Time and scope**

- [ ] Is **evaluation time T** specified when event reproducibility is needed?
- [ ] Is time passed as RFC3339 with explicit timezone or Unix **seconds**, not milliseconds?
- [ ] If `time` is omitted, is it understood that results depend on **current server time**?
- [ ] Is T within the retention of the Prometheus/backend being queried?
- [ ] Have datasource, tenant, environment, cluster, and label selectors been verified?
- [ ] For remote data, are ingestion delay/HA dedup accounted for?
- [ ] Are **result timestamp** and **raw sample scrape timestamp** distinguished?
- [ ] Is sample age checked with **time()-timestamp(metric)** when freshness matters?
- [ ] Are stale markers and target inventory monitored when an instance is missing from output?

**Syntax and query type**

- [ ] Using **/api/v1/query** when a single evaluation instant is needed?
- [ ] Using **/api/v1/query_range** when a trend across `start/end/step` is needed?
- [ ] Aware that **rate(metric[5m])** can still run on the instant endpoint?
- [ ] Distinguished range vector `resultType=matrix` from `query_range` output?
- [ ] Using **offset** and **@** on the proper selector/range selector, not attached to `sum`?
- [ ] For Counters, applying **rate before sum** to preserve reset detection?
- [ ] For vector matching/aggregations, retaining enough labels to isolate data?
- [ ] Before calling the API, have Grafana variables been interpolated into valid PromQL?

**HTTP and JSON**

- [ ] URL/form encoded both `query` and `time`, especially `+` in timezone offsets?
- [ ] Using **Content-Type: application/x-www-form-urlencoded** properly for POST?
- [ ] Separated **HTTP code**, **JSON status**, and **metric sample value**?
- [ ] Handled **400/422/503** as well as proxy/network errors without standard JSON?
- [ ] Checked **data.resultType** before parsing?
- [ ] Handled **vector**, **matrix**, **scalar**, and **native histogram** as required by client scope?
- [ ] Distinguished **result=[]**, **sample value=0**, and **NaN/Inf**?
- [ ] Read **warnings/infos** instead of checking only `status=success`?
- [ ] Avoided relying on unguaranteed ordering of instant-vector results?
- [ ] Verified that **limit** only slices output series, not `topk` or a scan budget?

**Operations, cost, and security**

- [ ] Configured query server and client timeouts, as well as concurrency/retry budgets?
- [ ] Scoped queries to the right job/service/environment and window, avoiding broad TSDB scans?
- [ ] Checked retained raw samples/rule evaluation cadence when comparing against recording rules?
- [ ] Monitored missing data independently from a simple `up=0` check?
- [ ] Verified TLS/auth/authorization and restricted public API exposure?
- [ ] Avoided logging credentials, PII, and sensitive labels in URLs/logs?
- [ ] If used in alerts/automation, included fallback paths for `API_ERROR` or `NO_DATA`?
- [ ] Tested in an authorized environment instead of generating heavy load on production?

### 16.2. Quick reference table

| Topic | Key takeaway |
|---|---|
| **Endpoint** | GET/POST **/api/v1/query** evaluates PromQL at **one T** |
| **query** | Required PromQL expression, must be encoded over HTTP |
| **time** | Optional; RFC3339 or Unix seconds, defaults to server time |
| **timestamp in `result.value[0]`** | Timestamp attached to the result, usually T itself |
| **timestamp(metric)** | Returns the raw sample timestamp selected by the selector |
| **time()** | Returns evaluation time T as Unix seconds |
| **lookback** | Lets instant selectors use the latest valid sample at or before T; typically 5 minutes by default |
| **stale** | Stale series do not automatically turn into value 0 |
| **rate(metric[5m])** | Reads range samples in the 5 minutes before T while still usable in an instant query |
| **offset** | Shifts the selector's lookup time relative to T or `@` |
| **@** | Pins the lookup timestamp for a selector/range selector |
| **query_range** | Multiple evaluations across `start/end/step` |
| **vector value** | `[evaluation timestamp, "float as string"]` |
| **native histogram** | Vector element may use `histogram` instead of `value` |
| **result=[]** | Query succeeded with no matching elements |
| **up=0** | Failed scrape sample present; not synonymous with API error |
| **timeout** | Execution limit, still capped by the server |
| **limit** | Caps output series, not `topk` or raw data scan limit |
| **HTTP 400/422/503** | Bad parameters / unexecutable expression / timeout or abort |
| **warnings/infos** | Annotations that can appear alongside JSON `status=success` |

### 16.3. Official references

1. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query` endpoint, GET/POST, `time/timeout/limit/lookback_delta` params, response envelope, result formats, `warnings/infos`, and error codes.
2. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, evaluation timestamps, lookback, staleness, `offset`, and `@` modifier.
3. [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation, vector matching, comparison, and sample operations.
4. [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `time()`, `timestamp()`, `rate()`, `count_over_time()`, `resets()`, `histogram_quantile()`, and data processing functions.
5. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): sample timestamps, metric names, labels, and time series identity.
6. [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `job/instance`, `up`, and scrape metrics.
7. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `evaluation_interval`, scrape configs, and `external_labels`.
8. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): cadence and how recording rules produce samples at evaluation timestamps.
9. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, labels, and how the alerting engine evaluates conditions over time.
10. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, retention, WAL, and historical data impact on queries.
11. [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): format and semantics of histogram samples.
12. [Prometheus — TLS and basic authentication](https://prometheus.io/docs/guides/basic-auth/): methods for securing Prometheus HTTP endpoints; implementation choices depend on system policy.
13. [Prometheus — Best practices for instrumentation](https://prometheus.io/docs/practices/instrumentation/): metric design, completeness, and observability data semantics.
14. [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): datasource configuration, PromQL expressions, and dashboard integration.
15. [Grafana — Query inspector](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/inspect-query/): cross-checking HTTP queries/datasource calls when inspecting dashboards.

**Version note:** Tables and examples are based on current Prometheus HTTP API documentation. PromQL-compatible backends or older Prometheus versions may differ on options such as **stats**, native histogram data, annotations, or extra parameters. Always verify capabilities against the running version; do not assume all new features exist on every backend.

**Conclusion:** For reliable instant queries, **pin the evaluation timestamp T**, send syntactically valid PromQL via GET/POST, parse results according to **resultType**, and recognize that the selected sample may be older than T due to lookback or absent due to staleness. When a query is empty, do not fill in 0; when the API errors, do not treat it as an application error; when `up=0`, do not confuse it with the API's HTTP status. Good practice combines **time(), timestamp(metric), target inventory checks, raw data, and HTTP errors** before promoting an instant query into production dashboards, alerting, or automation.
