# Sending Metrics via HTTP API and Understanding Aggregation Responsibilities

The HTTP API allows an application or collector to send metrics to Datadog using supported payloads. This path is useful when not using the Agent's DogStatsD receiver or when a centralized system already holds data that needs to be forwarded.

In exchange, the sender must manage many tasks that an Agent or library collection path may handle out of the box: timestamps, metric types, intervals, context, batching, retries, and buffer limits. Sending one successful request does not prove the measurement has the right semantics or avoids double counting.

This lesson sends an aggregated gauge via Metrics API v2, then examines aggregation and reliability responsibilities. Code snippets are guides for an authorized lab environment; use the endpoint matching your site and appropriately provisioned credentials.

## 1. Comparing Direct Submission and Submission Through the Agent

```mermaid
flowchart LR
    A[Application or collector] -->|HTTP API| D[Datadog intake]
    B[Application] -->|DogStatsD| G[Agent]
    G --> D
    D --> Q[Query metrics]
```

On the direct path, the sending component must know the destination and handle authentication. It does not automatically inherit all metadata that the Agent can enrich on a different path.

| Responsibility | What to define when sending directly |
| --- | --- |
| Measurement source | Where is the quantity accurately generated? |
| Type/unit | Gauge, count, rate, or the API for the matching data type |
| Time | Point timestamp and interval when required |
| Context | Service, environment, source, and tags matching the data |
| Aggregation | Which points are kept and by what rules are they merged? |
| Batching | How many points/series per request? |
| Reliability | Buffering, retries, duplicates, and dropped data |
| Verification | HTTP result and newly queryable data |

Do not choose the HTTP path merely to avoid understanding the metric model. A payload accepted by the API can still contain a cumulative total sent with the wrong semantics or a value in the wrong unit.

## 2. Choose the Right Endpoint and Authentication

### 2.1. The Endpoint Must Match the Site

Metrics API v2 uses the path:

```text
/api/v2/series
```

The API base URL must belong to the site of the organization receiving the data. For example, `https://api.datadoghq.com` is a base URL for one specific site; do not use that value for every organization out of habit.

Obtain the valid base URL from account settings and applicable documentation. Do not infer an ingest endpoint from a login hostname or switch sites just to bypass a connection error.

### 2.2. Authenticate the Submission

This metric submission path uses API key authentication appropriate for the organization. Credentials are passed via the header supported by the API, such as `DD-API-KEY` in the example.

Do not record key values in source code, metric payloads, tags, or diagnostic logs. Provision them through your environment's secret management system or an appropriate deployment mechanism.

Permission to submit metrics differs from permission to manage dashboards, monitors, or query data. Do not assume one key has every permission simply because one operation succeeded.

### 2.3. TLS and Networking Are Part of the Path

The sender must be able to reach the endpoint from its actual runtime environment. Proxies, DNS, CAs, and network policies may differ from the operator's laptop.

Keep TLS verification enabled. Certificate errors should be resolved via hostname, trust chain, system clock, and proxy settings, not by disabling verification by default.

## 3. Metrics API v2 Scalar Payload Shape

Example of a gauge series:

```json
{
  "series": [
    {
      "metric": "learning.queue.depth.http",
      "type": 3,
      "points": [
        {
          "timestamp": 0,
          "value": 7
        }
      ],
      "tags": [
        "env:lab",
        "service:learning-checkout-api",
        "queue:payment"
      ]
    }
  ]
}
```

`timestamp: 0` here is only a field placeholder, not the timestamp to send in the lab exercise. The PowerShell snippet later generates the current timestamp in Unix seconds.

| Field | Role |
| --- | --- |
| `series` | List of series in the request |
| `metric` | Metric name |
| `type` | Scalar intake type of the API |
| `points` | List of points consisting of timestamp and value |
| `tags` | Classification context of the series |

Source/resource fields may be supported by the API to represent appropriate context. Add them only according to the schema and actual meaning; do not invent a fake host just to have a grouping name.

### 3.1. Intake Type Must Be Chosen Explicitly

In the scalar v2 schema, type values include unspecified, count, rate, and gauge with their corresponding codes. Gauge uses code `3` in the example.

Count and rate have interval requirements per the schema. They are not three arbitrary display styles for the same value. Choose based on the source definition and how the API interprets the value.

Do not use unspecified to dodge deciding what the metric is. The data contract must be clear before sending.

### 3.2. The Series API Is Not for Arbitrarily Sending Every Distribution Form

A mean or p95 sent as a gauge retains only that summary number. It cannot reconstruct the original observations.

If you need a distribution, use the supported API or collection path with the proper schema. Do not invent a new type code in a scalar series to turn a single point into a distribution.

## 4. Send a Gauge Using PowerShell

The test uses:

```text
Metric: learning.queue.depth.http
Meaning: number of waiting jobs in an aggregated queue
Type: gauge
Business unit: job
Value: 7
Environment: lab
```

Provision the API key through your environment's secret mechanism so the process can read `DD_API_KEY`. In this lesson, `DD_METRICS_API_BASE_URL` is a variable coined by the example to denote the chosen base URL, not a claim that this is a standard config variable name across all Datadog products.

After setting both variables for the session, you can run:

```powershell
$metricsApiBaseUrl = $env:DD_METRICS_API_BASE_URL
$metricsApiKey = $env:DD_API_KEY

if ([string]::IsNullOrWhiteSpace($metricsApiBaseUrl)) {
    throw 'Missing approved metrics API base URL'
}
if ([string]::IsNullOrWhiteSpace($metricsApiKey)) {
    throw 'Missing Datadog API key'
}

$metricsUri = [System.Uri]::new(
    $metricsApiBaseUrl.TrimEnd('/') + '/api/v2/series'
)
if ($metricsUri.Scheme -ne 'https') {
    throw 'The approved API endpoint must use HTTPS'
}

$metricTimestamp = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
$metricPayload = @{
    series = @(
        @{
            metric = 'learning.queue.depth.http'
            type = 3
            points = @(
                @{
                    timestamp = $metricTimestamp
                    value = 7
                }
            )
            tags = @(
                'env:lab'
                'service:learning-checkout-api'
                'queue:payment'
            )
        }
    )
}

$metricJson = $metricPayload | ConvertTo-Json -Depth 8
$metricHeaders = @{ 'DD-API-KEY' = $metricsApiKey }

$metricsResponse = Invoke-WebRequest `
    -Method Post `
    -Uri $metricsUri `
    -Headers $metricHeaders `
    -ContentType 'application/json' `
    -Body $metricJson `
    -UseBasicParsing `
    -ErrorAction Stop

Write-Output ('HTTP_STATUS=' + $metricsResponse.StatusCode)
```

Do not print `$metricHeaders` or the key value. Before running, verify that the base URL is an authorized Datadog destination; checking HTTPS in the script does not by itself verify the organization/site is right.

### 4.1. What Does This Script Do and Not Do?

The script constructs one gauge point with the current timestamp and sends a single request. It does not implement a durable queue, retry/backoff, multi-source aggregation, or self-monitoring of the client.

Use it to verify payload and connectivity. When turning it into a long-running collector, design the operational components covered in the sections below.

### 4.2. Do Not Loop Infinitely to Find a Metric

If data does not appear yet, record the send timestamp, HTTP status, and inspect each hop. A few finite points are enough for this lesson; rapid repeated sends add noise without fixing a wrong site, tag, or timestamp.

## 5. HTTP Success and Queryable Data Are Two Separate Proofs

The API may return an accepted status, such as a 202 response depending on the endpoint. That indicates the request was accepted under the API's mechanism; it does not verify the business contract or query results.

Read both the status and the response body per the schema, including any error or warning details. Then search for new data in the right organization and time window.

Example query:

```text
avg:learning.queue.depth.http{env:lab,service:learning-checkout-api,queue:payment}
```

Expect a value around 7 given the window and aggregation viewed. If multiple sources send the same name/context, results may reflect multiple series or source interactions that must be understood.

Check name, type, tags, timestamp, and source context. An API key from another organization can leave you searching in a place that never received the data.

## 6. Timestamp and Interval Are Data Responsibilities

### 6.1. Timestamps Must Use the Right Unit

In the example payload, the timestamp is in Unix seconds. Do not send milliseconds to a field expecting seconds. Mixing up units shifts the timestamp wildly.

Source clocks must be sufficiently accurate. When replaying old data or sending late-arriving data, check the API's timestamp capabilities and limits rather than assuming unlimited backfill is allowed.

### 6.2. Measurement Time Differs from Send Time

If a queue is measured at 10:00 but the batch is sent at 10:02, decide which milestone the timestamp reflects under the contract. Stamping all historical data with send time can skew correlation with incidents and deployments.

For interval-aggregated data, define timestamp rules and interval boundaries per the schema in use. Keep them consistent across sources.

### 6.3. Interval Is Not a Tag

Count/rate types may require an interval indicating the corresponding time span per the API. It belongs to the value's semantics, not decorative metadata.

Distinguish:

```text
Cumulative total since startup
Increment within an interval
Rate normalized per time unit
```

The three numbers can be completely different. Do not divide or multiply by an interval without understanding the source value and how the endpoint interprets the chosen type.

A verification test should use a known event count in a known interval and reconcile both count/rate views in Datadog.

## 7. Batching Differs from Aggregation

### 7.1. Batching Holds Multiple Points in One Request

You can pack multiple series or points into one payload to reduce request count within supported API limits.

Conceptual example:

```text
Point A at t1
Point A at t2
Point B at t1
  → packed into an appropriate batch
```

Packing does not replace 3 points with a single average value. Batching reduces request overhead, but it does not reduce series cardinality.

### 7.2. Aggregation Transforms Data

Aggregation may sum counter increments, keep one gauge state, or build a supported distribution representation. It requires clear rules per type.

If an application updates a gauge 100 times in one second but sends only a mean, both peaks and final state are lost. Pick aggregation based on the question, not on minimizing payload size.

### 7.3. Multiple Points with the Same Timestamp Do Not Automatically Sum

Do not send multiple separate increments under the same identity and timestamp assuming intake will add them as intended. Duplicate handling depends on type and ingestion path.

If you need the total events in a window, build a windowed aggregator and use matching metric semantics. Accepting a list of points at the API does not substitute for an aggregation contract.

## 8. Collector Aggregation Responsibilities

A direct collector may need to manage groups keyed by:

```text
Metric name + type + source + tag set + time window
```

### 8.1. For Counters or Interval Counts

Design outline:

1. Define the event and counting unit.
2. Assign to a clear window, such as a half-open interval by convention.
3. Sum increments sharing the same context.
4. Emit the value with interval and timestamp matching the API.
5. Submit and manage batch state under a reliability policy.

Do not mix windows of different lengths into one rate without converting properly. Do not turn a cumulative total into an increment by ignoring source resets.

### 8.2. For Gauges

Decide whether to emit every sample, the last sample, or a specific statistic per the contract. A `queue_depth` of 0 is a valid measurement; an unreadable source must not be turned into 0.

If you keep only the end of each interval, mid-interval spikes may disappear. If peaks are needed, design a separate quantity or appropriate distribution mechanism with a clear name and unit.

### 8.3. For Latency and Percentiles

Keeping per-machine means and sending them as a gauge does not allow computing system-wide p95. Sending local p95s and averaging them does not solve it either.

If the question needs percentiles of merged observations, use distribution data with an API/collection path that supports it. Accept lossy summarization only as an intentional, properly named choice.

### 8.4. For Multiple Sources

Two processes emitting the exact same metric, tags, and source context can interact unintentionally. Determine whether each source is independent or redundantly measuring the same resource.

Do not append a random ID on every send to avoid collisions; that creates high cardinality. Choose stable source identities and meaningful aggregation scope.

## 9. Retries and the Risk of Duplicate Submission

### 9.1. Indeterminate Outcomes Can Happen

For example, Datadog may accept a batch while the response is lost on the return path. The client only sees a timeout and may resend.

Do not assume the Metrics API provides exactly-once guarantees for every payload or automatically honors a client-invented idempotency header. Use mechanisms actually supported by the endpoint and document the design's delivery guarantees.

### 9.2. Classify Errors Before Retrying

| Situation | How to handle |
| --- | --- |
| Invalid payload/schema | Fix the data; repeatedly resending the same payload rarely helps |
| Authentication or permission failure | Check key, organization/site, and config; avoid tight retries |
| Rate limited | Respect wait hints if returned; use bounded backoff |
| Transient service or network error | Retry per policy, weighing duplicates and latency |
| Payload too large | Split batch within limits while preserving point identity and semantics |
| Rejected timestamp | Check unit, clock, and historical data limits |

With backoff, bound total time/attempts, add jitter/coordination to prevent synchronized retry storms across clients if needed, and track data that ultimately goes unsent.

### 9.3. Buffer State Needs Management

Decide when a batch is considered complete, when it is held for retry, and what happens if the process restarts.

An in-RAM buffer can lose data on process exit. A persistent buffer adds cost, complexity, and stale-data handling needs. Do not choose a mechanism based only on the label "reliable"; tie it to actual observability requirements.

## 10. Monitor the Sender Itself

A collector should not silently drop data when output fails. Useful signals include:

- Request count by outcome.
- Auth errors, rate limits, and payload errors.
- Send duration and retry count.
- Queued batches/points.
- Data dropped per policy.
- Age of oldest pending data.
- Related CPU, RAM, and disk resources.

Avoid creating an unbounded error-telemetry feedback loop. If the submission path itself is down, health data traveling over that same path may not arrive either; maintain local inspection capabilities or complementary operational mechanisms.

Diagnostic logs should record error codes, error types, and intentional batch identifiers, while avoiding printing keys, headers, or sensitive payloads.

## 11. Tag Design and Usage Control

The HTTP API does not automatically block a tag design that creates many series. Keep stable dimensions such as `service`, `env`, `queue`, or accurate `region`.

Avoid putting these values on every metric:

```text
request_id
trace_id
email
full_url containing specific IDs
timestamp emitted as a tag
```

One large request carrying many series does not make those series count as a single metric for usage. Batching optimizes request count; controlling cardinality requires optimizing identity and dimensions.

Specific cost calculations must rely on actual account configuration and usage reports. Do not extrapolate from API call counts or individual metric names alone.

## 12. Verify a Direct Submission Path

Run a small test with clear expectations:

### Run 1: Single Gauge

Send the value 7 as in the example, verify HTTP status, inspect relevant response content, and locate the new point in Datadog.

### Run 2: Multiple Points on One Series

Generate a few samples at different real timestamps while keeping name/tags identical. Check the window and aggregation when reading the chart.

### Run 3: Two Finite Contexts

Use two aggregated queues with clear identities. Confirm grouping separates cleanly and explain when `sum`/`avg` makes sense.

### Run 4: Count/Rate per Contract

If a count type is needed, use a known event count in a known interval with the right schema and interval. Check results under both rate and count views rather than inspecting a single arbitrary point.

### Run 5: Controlled Lab Failure

Simulate a connection or payload error within authorized limits. Confirm the client does not retry infinitely, does not leak keys, and retains or drops data per documented policy.

Do not force a failure by putting bad secrets in a shared environment if you can test logic with mock responses in a development setup.

## 13. Common Mistakes

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Using another site's API base URL | Missing data or auth failure | Confirm the exact organization/site |
| Sending milliseconds in a seconds timestamp | Skewed or rejected timestamps | Generate timestamps in the right unit |
| Sending cumulative total as per-interval count | Vastly inflated count/rate | Understand source, resets, and interval |
| Calling batching "aggregation" | Wrong expectations about data | Separate packing from merging |
| Retrying all errors indefinitely | Extra load, backlog, and noise | Classify errors, apply bounded backoff |
| Treating timeout as "definitely not received" | Potential duplicate submissions | Design delivery guarantees and unknown-outcome handling |
| Sending mean/p95 gauge expecting merged distribution | Cannot compute true percentiles | Use distribution data and compatible API |
| Lacking clear source identity | Multiple sources interfere unintentionally | Use stable context and clear collection scope |
| Printing headers for debugging | Credential exposure | Log only curated diagnostic fields |
| Treating HTTP accepted as complete verification | Missed wrong names/tags/units/queries | Verify new data end-to-end |

## 14. Exercise and Deliverables

In an authorized environment:

1. Write the contract for one non-sensitive gauge.
2. Select the API base URL and properly scoped key provisioning.
3. Construct a scalar v2 payload with a current timestamp in the right unit.
4. Send one request and record the HTTP result without logging the key.
5. Locate the new metric by name/tags in Datadog.
6. Explain the difference between request acceptance and semantically accurate queryable data.
7. Describe how to extend to batching without altering point semantics.
8. Write an interval aggregation policy for a counter or gauge.
9. Define behavior on timeout after a send with an unknown outcome.
10. Propose how to observe client queues, retries, and dropped data.

Your report should include metric, type, unit, test timestamp, tag scope, API result, and the query showing new data. Once you can explain both the payload and pre-send processing, you understand the responsibilities of a direct HTTP metrics path and have the basis to turn it into a reliable operational component.