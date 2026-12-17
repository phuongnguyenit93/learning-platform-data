# Result Limits and the Data Scope Results Represent

When searching for traces in Jaeger, two settings define the scope of returned results: the **query time range** and the **result limit**. The time range specifies which traces are eligible to be searched; service, operation, tag, and duration filters further narrow the dataset; `limit` caps the maximum number of traces returned for the query. These three factors directly affect how results should be interpreted.

A Search page showing 100 traces does not mean the system processed only 100 requests, nor does it mean those 100 traces form a random representative sample of all requests. They are simply the traces that were collected, stored, indexed, and matched the query criteria within the time range, up to the result limit. Sampling in the SDK or Collector, retention, export errors, backend limits, and clock skew can all prevent many other traces from appearing.

## 1. Distinguishing result limit, time range, and sampling

Three mechanisms are frequently confused:

| Mechanism | Effect | Does not mean |
|---|---|---|
| Time range / Lookback | Selects the time window evaluated in the query | Does not guarantee every trace generated in that window was stored |
| Result limit (`limit`) | Caps the maximum number of traces returned for one query | Is not a sampling rate and does not change application sampling |
| Sampling | Decides which traces are recorded or retained before search | Is not a display row limit in Search |
| Retention | Determines how long data remains stored and queryable in the backend | Is not the time range a user picks in the UI |

For example: the system receives 50,000 requests over 30 minutes, the SDK samples a fraction of traces, the backend retains data for its configured lifetime, and a Search query sets `limit=100`. The maximum of 100 returned traces represents only a slice of stored, filter-matching data; it does not directly represent all 50,000 requests.

## 2. `limit` caps the number of traces, not spans

Jaeger Search returns **traces** matching the query criteria. A single trace may contain one span or many spans across multiple services. Therefore:

- `limit=100` means at most 100 traces in the query response, not 100 spans.
- One trace in the list can contain dozens or thousands of spans depending on the system.
- Opening a trace displays all spans of that trace provided by the backend, not solely the spans that matched the filter criteria.
- Increasing `limit` can increase the number of traces Query must read, transmit, and render; cost depends on the backend, trace size, and filters.

Do not set a huge limit just to avoid running multiple queries. If traces contain many spans or large attributes, returning many traces at once can increase response latency, storage load, Query memory usage, and payload size sent to the browser.

## 3. Choosing a meaningful time range

Lookback in the Jaeger UI usually allows picking a relative interval, such as the last 15 minutes, 1 hour, or 24 hours. When reproducing an incident at a known timestamp, select a time range surrounding the event. With the Jaeger Query API, you can use `lookback` or a `start`/`end` interval in the timestamp unit required by the API.

Example:

```text
Incident reported at:     14:32
Initial search window:    14:20 - 14:45
Goal:                     include before, during, and after the incident
```

Avoid choosing an overly narrow window when clocks across services, Collectors, and backends might drift. A trace may begin before the user noticed an error, or arrive at Jaeger late due to batching, retries, and network delays. Synchronize system clocks and widen the search window methodically when results do not yet appear.

When passing `start` and `end` via the API, the Jaeger Query API represents timestamps in Unix epoch microseconds. Convert units accurately; passing milliseconds instead of microseconds creates a drastically skewed time window. When using `lookback`, values are typically durations such as `30m` or `1h`.

## 4. Filters determine the eligible trace set

Beyond time and limit, Search can combine additional criteria:

| Filter | How it narrows results | Interpretation notes |
|---|---|---|
| Service | Selects traces with spans from a specific service | Service name must be emitted consistently by instrumentation |
| Operation | Selects action types within a service | Operation names may change across frameworks or semantic conventions |
| Tags | Filters by attributes supported for querying by the backend | A tag visible inside a span is not guaranteed to be indexed or searchable |
| Min Duration / Max Duration | Selects traces whose duration falls in the specified band | This is trace duration as queried by the backend, not automatically individual child span duration |
| Trace ID | Opens a specific trace by known ID | Useful when a trace ID comes from logs or incident reports |

For example, to find slow order creation traces with error status codes, select service `checkout`, operation `POST /orders`, set Min Duration, and filter by the status code tag if the backend supports that key. Before concluding there are no errors, open an actual span to verify attribute names and data types. Different instrumentation versions may emit different semantic convention keys.

A trace found because one span matched a filter can still display the entire journey, including spans from other services. This helps analyze service relationships, though you must remember the filter selected traces containing matching data—not every span in the trace shares the same service, operation, or tag.

## 5. Interpreting a limited result set

Suppose Search has 2,400 matching traces in the time window, yet the query sets `limit=100`. The UI receives at most 100 traces. You cannot infer the error rate or duration distribution of all 2,400 traces merely by counting those 100 results, unless you know exactly how the backend selects results and apply proper statistical methodology.

In particular, do not treat the first 100 results as a uniform random sample. Backends may prioritize or return results by chronological order, index order, or backend-specific query behavior. Truncating results via `limit` can bias observations toward the most recent traces or whichever traces the backend finds first.

When you need representative statistics, prefer metrics aggregated across all instrumented traffic—such as request rate, error rate, and latency histograms. Traces excel at investigating individual journeys; a Search result list does not automatically constitute a complete statistical dataset.

## 6. Sampling alters the dataset before Search

Sampling happens before Search returns results. With head sampling, the SDK decides whether to record a trace right as the trace starts. Unsampled traces are normally not sent to Jaeger. With tail sampling, the Collector receives spans and decides whether to retain or drop a trace according to policies. Adaptive sampling can adjust probabilities per service and operation.

Therefore, searchable traces depend on:

- The sampling rate or probability configured at the SDK.
- The remote/adaptive sampling strategy the SDK held when creating the trace.
- Tail sampling policies and routing spans of the same trace to the same Collector.
- Filters or processors dropping spans before exporters write to storage.
- Network, exporter, queue, or backend errors preventing storage writes.

If a service samples at 10%, Search only sees the fraction of traces selected and stored successfully, not all requests handled by the service. If probabilities vary across services/operations, two result sets cannot be compared directly by raw trace counts without accounting for sampling policies.

Even when a trace is sampled, it may be incomplete if a downstream service lacks instrumentation, loses trace context, fails to export, or has spans filtered out. Seeing a trace ID in Search does not guarantee every span of the request journey exists.

## 7. Retention and backend limits also bound searchable data

The UI time range only selects the query scope. The backend can only return data that is still retained and queryable. If retention is seven days, a 30-day lookback query cannot recover traces deleted after seven days.

Beyond retention, backends may enforce limits on:

- Maximum number of traces returned per query.
- Query execution timeout or response payload size.
- Tag/attribute searchability and indexed fields.
- Supported pagination or sorting mechanisms.
- Storage resources, shards, indexes, tenants, and access permissions.

Limits can originate from Jaeger Query, a storage plugin, or the backend itself. Do not assume raising `limit` on the client overrides server-side limits. If a query returns fewer results than expected, inspect Query and backend logs, limit configurations, and index health instead of merely raising `limit`.

## 8. Setting explicit result limits with the Query API

Jaeger Query exposes a trace search endpoint, typically `GET /api/traces`. The example below searches up to 100 traces for service `checkout` over the last 30 minutes:

```bash
curl -G 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout' \
  --data-urlencode 'operation=POST /orders' \
  --data-urlencode 'lookback=30m' \
  --data-urlencode 'limit=100' \
  --data-urlencode 'minDuration=100ms'
```

Parameters in this example:

- `service` and `operation` specify the target service and action.
- `lookback=30m` restricts data to the last 30 minutes.
- `limit=100` requests at most 100 traces.
- `minDuration=100ms` retrieves only traces with duration at or above this threshold.

Parameter names, duration formats, and server limits must be checked against your running Jaeger Query version. If an absolute time range is needed, use `start` and `end` in Unix epoch microseconds instead of `lookback`. Avoid mixing multiple time range specification styles unless your API version supports them cleanly.

When querying tags, the API typically accepts a URL-encoded JSON key-value object. Example:

```bash
curl -G 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout' \
  --data-urlencode 'tags={"http.response.status_code":"500"}' \
  --data-urlencode 'lookback=1h' \
  --data-urlencode 'limit=50'
```

This example uses the string value `"500"`; verify the actual attribute type in spans and how the storage backend matches tags. A successful API response only confirms Query returned results matching the criteria; it does not tell you how many traces were dropped by sampling or expired past retention beforehand.

## 9. When you need more results than `limit`

If a query returns a trace count equal to `limit`, the result set may be truncated. First, increase `limit` within server-allowed bounds and assess Query/storage load. If you still need a larger dataset, split the time range into smaller windows, apply identical filters, and merge results by trace ID.

For example, instead of querying one hour with a limit of 1,000, run six 10-minute windows with smaller per-window limits. When splitting windows:

1. Record exact time boundaries and the timezone used for conversions.
2. Keep a slight overlap at boundaries if clock skew or boundary inclusion rules are uncertain.
3. Deduplicate entries by trace ID when merging.
4. Record the limit, filters, and time range for each query for reproducibility.
5. Check whether any sub-window hit the result limit; if so, split it further.

Not all Jaeger Query/storage backends offer stable offset/cursor pagination across every API. Therefore, do not assume you can increment a page number to fetch the next batch without duplicates or gaps. Splitting time windows is a more controllable approach when the API lacks suitable pagination.

## 10. Avoiding wrong conclusions from result counts

Commonly misleading interpretations:

| Observation | Conclusion to avoid | Appropriate interpretation |
|---|---|---|
| Search returns exactly 100 traces when limit is 100 | Only 100 traces occurred | The query likely hit the limit and more matching traces exist in the backend |
| Search returns 12 traces when limit is 100 | Only 12 requests happened in the window | Only 12 stored, matching traces were returned by Query |
| No error traces found | There were no failed requests | Sampling, filters, retention, or tag filter mismatch may hide traces |
| Two services have different trace counts | The service with fewer traces definitely had fewer requests | Compare sampling, traffic, filters, retention, and operation naming |
| Trace exists but lacks downstream spans | Downstream service was not called | Context loss, missing instrumentation, export failure, or dropped spans may be the cause |
| Increasing limit increases returned count | The system collected more traces | Query simply returned more existing data from the backend |

When measuring error rates or latency percentiles across total traffic, use metrics aggregated from appropriate sources. Trace Search provides detailed examples for root-cause analysis, not necessarily a complete statistical dataset.

## 11. Controlled search workflow

When investigating an incident, follow this sequence:

1. Identify the incident timeframe and relevant services; align timezones and check for clock skew.
2. Choose a Lookback or `start`/`end` wide enough to cover the incident.
3. Set a moderate initial result limit to avoid heavy queries.
4. Select service and operation verified from real telemetry data.
5. Add tags or duration filters after getting baseline results.
6. If results hit the limit, raise the limit within allowed bounds or split the time window.
7. Open representative traces for each scenario to inspect spans, statuses, attributes, and service relationships.
8. Cross-reference with metrics, logs, sampling policies, and retention before drawing system-wide conclusions.
9. Record the query, limit, time range, and trace IDs used as evidence.

Example: when `checkout` P95 spikes at 14:30, choose 14:15–14:45, service `checkout`, operation `POST /orders`, and an appropriate duration threshold. If `limit=100` fills up, divide the 30-minute range into smaller windows. Open slow traces from each window and check child spans calling `payment` or databases. Use full-traffic latency metrics to confirm how widespread the phenomenon is.

## 12. Hands-on exercise: determining the scope Search results represent

Perform in a test environment with stored traces:

1. Send a controlled batch of requests to service `checkout`, recording total requests and timestamps.
2. Verify the sampling policy active for the service and operation.
3. Pick a time range covering the requests and search with `limit=10`.
4. Note the returned trace count; if exactly 10, note that the query may have hit the limit.
5. Raise `limit` to 50 or the server-allowed max and rerun with identical filters and time range.
6. Compare returned counts without treating the difference as newly arrived requests.
7. Split the time range into smaller windows, rerun queries, and merge by trace ID.
8. Compare found traces against metric request counts/error rates to observe the gap between stored traces and total traffic.
9. If older data exists, query outside retention and note backend limits.

The exercise succeeds when you can explain that `limit` caps returned traces, time range defines query scope, sampling decides which data is sent/retained, and retention determines how long data remains queryable. Learners must be able to show why Search results are not inherently a random representative sample of all requests.

## 13. Checklist before reporting search results

- [ ] Recorded the query time range and timezone.
- [ ] Verified service, operation, and tags against actual telemetry.
- [ ] Recorded the result limit and checked whether results hit the limit.
- [ ] Distinguished trace count from span count and application request count.
- [ ] Checked sampling policies per service/operation.
- [ ] Checked backend retention and querying capabilities.
- [ ] Considered clock skew, batch/export delay, and search window boundaries.
- [ ] Split time windows when needing more results than `limit`.
- [ ] Deduplicated by trace ID when merging overlapping windows.
- [ ] Supplemented with metrics/logs when drawing conclusions about total traffic.
- [ ] Saved queries and trace IDs to reproduce results.

Result limits and time ranges keep Jaeger Search performant, yet they also bound the evidence an operator observes. Interpret results as the set of traces collected, stored, and matched within a bounded query. When drawing conclusions about total traffic, account for sampling, retention, and backend limits while cross-referencing traces with metrics and logs.

## References

- [Jaeger v2 - APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2 - Query Service](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2 - Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/)
- [Jaeger v2 - Storage](https://www.jaegertracing.io/docs/2.23/deployment/#storage-backends)
