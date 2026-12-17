# Time Units, Identifiers, Result Limits, and Handling Large Datasets

## Objectives

The Jaeger Query API enables searching traces by service, operation, time range, duration, and tags, as well as retrieving a specific trace when the Trace ID is known. When calling the API, common mistakes lie not in query logic but in input formatting: passing timestamps in seconds instead of microseconds, supplying unitless durations, truncating Trace IDs, confusing Span IDs with Trace IDs, or requesting too many results in a single call.

In Jaeger v2, applications emit traces via OpenTelemetry/OTLP, Jaeger processes and stores spans in a storage backend, and the Query service reads stored data. The Query API is the HTTP interface for Search and trace details. Using the API safely and efficiently requires understanding time units, ID formats, the meaning of `limit`, and how to split queries for large datasets.

After this lesson, you will be able to:

- Pass `start` and `end` as Unix epoch microseconds.
- Use duration strings with units for `minDuration` and `maxDuration`.
- Distinguish Trace ID from Span ID and preserve IDs intact when calling the API.
- Search traces using service, operation, tags, time range, and duration.
- Fetch a specific trace through the Trace ID endpoint.
- Understand how `limit` bounds returned traces and how server/storage limits apply.
- Split large queries across time windows and filters to reduce load.
- Process large results incrementally, deduplicate them, and document data limits.

## Common Query API Endpoints

Jaeger Query exposes several common HTTP endpoints:

| Endpoint | Purpose |
|---|---|
| `GET /api/services` | List services with data in storage |
| `GET /api/operations?service=...` | List operations of a service |
| `GET /api/traces` | Search traces by Search criteria |
| `GET /api/traces/{traceID}` | Retrieve a trace by known Trace ID |
| `GET /api/dependencies` | Retrieve service dependency data if supported by backend/deployment |

The base address is typically the Query service, such as `http://localhost:16686`. In Kubernetes, access it via the Jaeger Query Service DNS name or an internal gateway. If a reverse proxy mounts Jaeger under a base path, prepend that prefix to endpoints. Do not assume identical ports or base paths across all deployments.

The Search API fits finding a set of traces. The Trace ID endpoint fits when you already have an ID from logs, alerts, tickets, or another trace. If you only have a Span ID, first identify the Trace ID containing that span; a Span ID alone cannot substitute for a Trace ID in the trace retrieval endpoint.

## Time Units in the Query API

### `start` and `end` Use Unix Epoch Microseconds

The `start` and `end` parameters of the Search API are Unix timestamps measured in **microseconds (µs)** since the UTC epoch `1970-01-01T00:00:00Z`.

Do not pass directly:

- Unix seconds (10 digits) like `1735689600`.
- Unix milliseconds (13 digits) like `1735689600000`.
- ISO 8601 datetime strings like `2025-01-01T00:00:00Z`.

For example, the window from `2025-01-01 00:00:00 UTC` to `2025-01-01 01:00:00 UTC`:

```text
start = 1735689600000000
end   = 1735693200000000
```

These are microseconds, equal to epoch seconds multiplied by 1,000,000. Passing milliseconds causes Query to interpret a timestamp far removed from what was intended, typically returning empty results.

### Converting Timestamps

When building a client, convert UTC times to epoch microseconds using your language's standard time library. Never slice datetime strings manually or multiply values of unverified units.

Example in Go:

```go
start := time.Date(2025, 1, 1, 0, 0, 0, 0, time.UTC)
end := start.Add(time.Hour)

startMicros := start.UnixMicro()
endMicros := end.UnixMicro()
```

Example in Java:

```java
Instant start = Instant.parse("2025-01-01T00:00:00Z");
Instant end = start.plus(Duration.ofHours(1));

long startMicros = start.getEpochSecond() * 1_000_000L
        + start.getNano() / 1_000;
long endMicros = end.getEpochSecond() * 1_000_000L
        + end.getNano() / 1_000;
```

Example using `curl`:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'start=1735689600000000' \
  --data-urlencode 'end=1735693200000000' \
  --data-urlencode 'limit=20'
```

### Timezones and Query Boundaries

A Unix timestamp carries no separate timezone; it represents an absolute point in time. Convert times from UIs, logs, or dashboards to UTC epoch microseconds before calling the API. If an operator enters local time, confirm the timezone and offset for that date, especially when investigating data across regions.

When splitting a large range into multiple windows, use consecutive intervals and record the exact start/end of each window. You can leave a slight overlap to avoid missing traces near boundaries due to timestamp precision or backend filter semantics. If windows overlap, deduplicate by Trace ID when merging results.

## Duration Strings and Units

Unlike `start` and `end`, `minDuration` and `maxDuration` take duration strings with explicit units. Examples:

| Value | Meaning |
|---|---|
| `250us` | 250 microseconds |
| `10ms` | 10 milliseconds |
| `500ms` | 500 milliseconds |
| `2s` | 2 seconds |
| `3m` | 3 minutes |
| `1h` | 1 hour |

Jaeger's duration format follows the duration syntax used by the API; common units include `ns`, `us`, `ms`, `s`, `m`, and `h`. Use the ASCII suffix `us` for microseconds to avoid encoding issues with `µ`. Never pass bare numbers like `500` because units cannot be inferred.

Example finding checkout traces lasting at least 500 ms and at most 3 seconds:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'minDuration=500ms' \
  --data-urlencode 'maxDuration=3s' \
  --data-urlencode 'limit=50'
```

Duration filters apply to trace duration in Search, not independently to every span. Trace duration is the span coverage interval of the trace; do not sum parent and child span durations because they may overlap.

When specifying both Min and Max, ensure Min does not exceed Max. If results are empty, remove one bound and verify service and time range before concluding no traces exist.

## Trace ID and Span ID

### Trace ID

A Trace ID identifies a distributed trace. In the modern OpenTelemetry model, a Trace ID is 16 bytes (128 bits), typically displayed as 32 hexadecimal characters. Jaeger can also encounter 64-bit trace IDs from legacy systems or data, which display as shorter strings. Always use the exact ID returned or displayed by Jaeger without padding or trimming characters to force length.

Endpoint to retrieve a trace by Trace ID:

```text
GET /api/traces/{traceID}
```

Example:

```bash
curl 'http://localhost:16686/api/traces/4bf92f3577b34da6a3ce929d0e0e4736'
```

Trace IDs are typically formatted as hexadecimal without hyphens. When copying from logs or URLs, strip whitespace or punctuation only when certain they are not part of the ID. Never truncate an ID to its last 16 characters; doing so may point to a different trace or return no data.

### Span ID

A Span ID identifies one span within a trace. In OpenTelemetry, a Span ID is 8 bytes (64 bits), typically displayed as 16 hexadecimal characters. Multiple spans within the same trace have distinct Span IDs while sharing one Trace ID.

The Jaeger Search API does not accept a Span ID in place of a Trace ID in `/api/traces/{traceID}`. If an application log contains only a Span ID, obtain the Trace ID from log context or inspect an already known trace. During trace detail analysis, use Span ID to pinpoint a specific operation and Trace ID to pull the full trace.

### Parent Span ID

Parent Span ID points to the direct parent span of a child span. Root spans typically have no parent. Span links reference external contexts and do not alter Parent Span ID. When investigating a specific span, record Trace ID, Span ID, and Parent Span ID to reconstruct relationships.

| Identifier | Identifies | Scope |
|---|---|---|
| Trace ID | Entire trace | Used to retrieve a trace via Query API |
| Span ID | One operation/span | Used to identify a span inside a trace |
| Parent Span ID | Direct parent span | Used to reconstruct the parent-child tree |

Never use Trace ID as a metric label because cardinality explodes rapidly. Log Trace IDs in logs or exemplars to link metrics to traces where supported by the backend.

## Searching Traces and Encoding Query Parameters

The Search API commonly accepts:

- `service`: service name recorded in `service.name`.
- `operation`: operation/span name being queried.
- `start`, `end`: time range in Unix epoch microseconds.
- `lookback`: relative time window if searching with lookback.
- `minDuration`, `maxDuration`: trace duration bounds.
- `tags`: JSON object of tags/attributes to filter on.
- `limit`: maximum number of traces desired.

Not all storage backends share the same ability to search every tag; performance and semantics depend on the storage implementation and indexed fields. Confirm exact service names, operations, and attributes from a sample trace before automating queries.

### Encoding Tags

`tags` is a JSON object passed in the query string. Use `--data-urlencode` to encode braces, quotes, spaces, and special characters:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=payment-service' \
  --data-urlencode 'tags={"error":"true"}' \
  --data-urlencode 'limit=20'
```

`error=true` is only an example. In real data, keys may be `error`, `http.status_code`, `http.response.status_code`, or another attribute depending on instrumentation and semantic conventions. Inspect span details before using tags. JSON value types must match stored data; string `"500"` can behave differently from numeric `500`.

### Combining Search Criteria

Example finding traces for `checkout-service`, operation `POST /orders`, over one hour, lasting at least 500 ms:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'operation=POST /orders' \
  --data-urlencode 'start=1735689600000000' \
  --data-urlencode 'end=1735693200000000' \
  --data-urlencode 'minDuration=500ms' \
  --data-urlencode 'limit=100'
```

Every extra filter narrows results yet can also exclude target traces if a value is slightly off. When a query returns empty, relax filters one at a time: drop tags, drop operation, lower Min Duration, then widen the time range. This identifies which filter excluded the results.

## Meaning and Limits of `limit`

`limit` is the maximum number of traces requested from the Search API. It is not:

- Maximum number of spans inside a single trace.
- Number of storage documents scanned.
- Maximum HTTP response size in bytes.
- A cursor or offset to fetch the next page.
- A guarantee that the query covered all matching data.

For instance, `limit=100` asks for at most 100 matching traces. A single trace may contain thousands of spans, so responses can still be large. The Query service or storage backend may also enforce its own caps; actual returned counts can be below `limit` due to data availability, query limits, or backend behavior.

Never raise `limit` indefinitely to fetch "every trace". Oversized responses cause:

- Elevated query latency and storage load.
- Memory pressure in both the Query service and client.
- Large HTTP payloads, timeouts, or proxy caps.
- High CPU and memory cost during JSON parsing.
- UI/browser sluggishness rendering excessive traces or spans.

Choose a small limit sufficient for your investigation question, then narrow the query or split into multiple time windows. When statistical analysis across all traffic is required, use metrics/histograms or an analytics pipeline instead of pulling every trace through one Search response.

## Handling Large Datasets When the Search API Lacks a Cursor

Jaeger's classic Search API uses time bounds and `limit`; do not assume an `offset` or page token exists to fetch the next page. If a response hits `limit`, additional matching traces may remain unreturned. To collect data across a broad range, split queries into small time windows and explicit filters.

### Splitting Time Windows

Suppose you need to inspect 24 hours. Rather than issuing one 24-hour query with a huge limit, split it into 24 one-hour windows or smaller slices based on traffic volume:

```text
Window 1: [00:00, 01:00)
Window 2: [01:00, 02:00)
Window 3: [02:00, 03:00)
...
Window 24: [23:00, 24:00)
```

Each window specifies `start` and `end` in epoch microseconds. If any window still hits `limit`, subdivide further, such as 15-minute slices. Track completed windows, trace counts received, and exact queries used.

### Narrowing by Service and Operation

If a system has multiple services, split queries by service or operation. Never send a broad unfiltered query expecting storage to return a neat subset. A query targeting a specific service, narrow time range, and sensible duration is far cheaper than a cluster-wide scan.

### Using Trace ID to Fetch Details

Once Search yields the Trace IDs needing analysis, use `/api/traces/{traceID}` to retrieve individual traces. Separating search from detail fetching lets clients load only traces investigators actually need to inspect. If traces are huge, detail responses can still be heavy; fetch sequentially and avoid opening hundreds of traces concurrently.

### Deduplicating Overlapping Windows

If time windows overlap to avoid missing boundary traces, a trace may appear in two adjacent windows. Merge by Trace ID while preserving query provenance metadata. Never use Span ID as a trace-level deduplication key because each trace has multiple spans.

### Do Not Treat `limit` as Pagination

If a window contains more than `limit` matching traces, the API offers no guarantee that repeating the same query will return remaining traces. Repeating identical queries typically yields the exact same result set. Subdivide time windows or add filters to shrink the slice; for full bulk exports at scale, consider backend-appropriate export mechanisms rather than relying on the Search API.

## Command-Line Result Processing Examples

### Saving Responses to a File

For moderate responses, write JSON to a file rather than dumping everything into the terminal:

```bash
curl --fail --silent --show-error --get \
  'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'start=1735689600000000' \
  --data-urlencode 'end=1735693200000000' \
  --data-urlencode 'limit=100' \
  --output traces.json
```

Then inspect response structure with `jq`:

```bash
jq '.data | length' traces.json
jq -r '.data[].traceID' traces.json
```

Response field names can differ depending on API version/representation; inspect a sample response before writing scripts tied to a schema. Never upload responses containing sensitive attributes to public services.

### Fetching a Trace by ID

```bash
trace_id='4bf92f3577b34da6a3ce929d0e0e4736'
curl --fail --silent --show-error \
  "http://localhost:16686/api/traces/${trace_id}" \
  --output "trace-${trace_id}.json"
```

Ensure the ID comes from Search output or trusted logs. If the API sits behind an authenticated proxy, attach the appropriate headers. Avoid writing tokens into command history or output files.

### Handling Large Responses

- Cap concurrent requests to avoid overloading Query/storage.
- Save each window to a separate file encoding start/end and filters in the filename or metadata.
- Parse sequentially or via streaming if supported by your tools.
- Retain only fields required for analysis when emitting aggregated outputs.
- Deduplicate by Trace ID if windows overlap.
- Purge temporary files per your organization's data retention policy once finished.

## Common Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Search returns empty even though traces exist | `start`/`end` passed in seconds or milliseconds instead of microseconds | Check timestamp magnitude and reconvert |
| Results fall outside expected time | Wrong timezone or epoch conversion | Convert times to UTC then compute epoch microseconds |
| Nothing found when using Min/Max Duration | Missing suffix or wrong unit | Use `250ms`, `1s`, `2m` instead of bare numbers |
| API reports invalid ID or not found | Trace ID truncated, contains hyphens, or Span ID used by mistake | Pass exact Trace ID from Jaeger/log context |
| Search returns fewer traces than `limit` | Fewer matching traces exist, storage caps, or filters too strict | Drop filters one by one and verify service/time range |
| Search always returns exactly `limit` traces | Result set may be truncated at the limit | Split time window or add service/operation filters |
| Increasing `limit` causes Query timeouts | Oversized response or expensive storage scan | Shrink time range, add filters, and cap concurrency |
| Trace detail too large | One trace has many spans/attributes/events | Fetch one by one, reduce concurrency, and review instrumentation |
| Tags filter yields no results | Key/value or data type mismatches spans | Open span detail and inspect actual attributes |
| Duplicate results across queries | Overlapping time windows or same trace matched multiple filters | Deduplicate by Trace ID |
| Query by operation misses traces | Operation name differs from expected route/method | Call `/api/operations` and inspect actual span names |
| Service missing from list | No spans stored in time range or `service.name` differs | Search wider and inspect resource attributes |

Isolation workflow:

1. Verify the Query service endpoint and base path.
2. Confirm service/operation via the API or UI.
3. Verify `start`/`end` are UTC epoch microseconds.
4. Remove duration and tag filters to confirm baseline data exists.
5. Verify the Trace ID is intact and in its returned format.
6. Reduce `limit`, time range, and concurrency if Query is overloaded.
7. Split into smaller windows if results hit `limit`.
8. Check storage health, retention, and sampling if data is still missing.

## Guided Practice

### Exercise 1: Search Traces Using Exact Timestamps

1. Choose a one-hour UTC window containing known traces.
2. Convert start/end into Unix epoch microseconds.
3. Call `/api/traces` with a service and small limit.
4. Compare results with the exact same window in the Jaeger UI.
5. Try passing millisecond timestamps in a test environment and observe the wrong result.

### Exercise 2: Using Trace ID and Span ID

1. Pick a Trace ID from Search results.
2. Call `/api/traces/{traceID}`.
3. Pick a span inside the trace and note its Span ID and Parent Span ID.
4. Confirm Span ID does not substitute for Trace ID in that endpoint.
5. Use the IDs to document the operation path.

### Exercise 3: Handling Results That Hit `limit`

1. Search traces by service over a wide window with a small limit.
2. Notice when results reach `limit`.
3. Split the time range into smaller windows.
4. Filter by operation or duration if needed.
5. Merge results and deduplicate by Trace ID.
6. Compare total traces across windows and document query bounds.

### Exercise 4: Testing Duration and Tags

1. Search traces with `minDuration=500ms`.
2. Add `maxDuration=3s`.
3. Open a sample trace to verify overall duration.
4. Inspect span attributes to pick a valid tag filter.
5. Re-run the API call with URL-encoded JSON tags.

**Expected outcome:** build queries with accurate units, fetch traces cleanly by ID, and handle large datasets via reproducible small windows.

## Pre-Scripting Checklist for the Query API

- [ ] Jaeger Query base URL and path match the deployment.
- [ ] `start` and `end` are Unix epoch microseconds, not seconds/milliseconds.
- [ ] Timestamps are computed from UTC or an explicitly defined timezone.
- [ ] `minDuration` and `maxDuration` include unit suffixes.
- [ ] Min Duration does not exceed Max Duration.
- [ ] Trace IDs are kept intact from source without trimming or reformatting.
- [ ] Span IDs are not mistakenly passed as Trace IDs.
- [ ] Service and operation match actual span data.
- [ ] Tags JSON is URL-encoded and keys/values are verified.
- [ ] `limit` is treated as max trace count, not a pagination token.
- [ ] Query time range and limit fit storage capacity.
- [ ] Large queries are broken down into explicit time windows and filters.
- [ ] Overlapping results are deduplicated by Trace ID.
- [ ] Clients bound concurrency, timeouts, and response size.
- [ ] Scripts record query criteria to keep investigations reproducible.

## Key Principles to Remember

The Jaeger Search API uses `start` and `end` in Unix epoch microseconds; `minDuration` and `maxDuration` use duration strings with units. Trace ID identifies the whole trace and is used in `/api/traces/{traceID}`; Span ID identifies one span inside the trace. `limit` caps returned traces, not spans or pagination cursors. When datasets are large, narrow service/operation/tags, split time ranges into small windows, fetch details by Trace ID, and deduplicate when needed. Always record units, filters, and query bounds so results stay reproducible.

## References

- [Jaeger Query Service APIs](https://www.jaegertracing.io/docs/2.23/apis/) — Search API, Trace ID lookup, and Query endpoints.
- [Jaeger v2 Query Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — Query service configuration and query limits.
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/) — Trace ID, Span ID, and span model.
- [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) — trace/span formatting and relationships.
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — propagating Trace Context across services.