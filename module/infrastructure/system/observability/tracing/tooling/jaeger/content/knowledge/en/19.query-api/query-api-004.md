# Retrieving Traces by ID and Searching Traces by Criteria

Jaeger Query provides two common ways to access trace data. When a **trace ID** is already known, we fetch the entire trace directly to inspect the span tree, timing, attributes, events, and relationships between services. When the trace ID is unknown, we search for traces by service, operation, time range, duration, or span attributes.

These two operations serve different stages of an investigation: searching narrows down noteworthy requests; retrieving by ID inspects a specific request in detail. The Jaeger UI performs both, while applications and operational tools can call the Query API to automate lookups.

In Jaeger v2, the recommended API for programmatic integration is **QueryService API v3**. The stable HTTP JSON API runs on default port **16686** under `/api/v3/*`; the stable gRPC Protobuf API runs on port **16685**. Some legacy `/api/*` endpoints are still used internally by the UI, but they are not a stable API contract for external clients.

## 1. Distinguishing Retrieval by ID from Search by Criteria

| Operation | Primary Input | Output |
| --- | --- | --- |
| Get trace by ID | A known trace ID | Spans belonging to that trace |
| Search traces | Service, operation, time, duration, and attributes | Traces containing spans matching the criteria |
| List services | No criteria needed | Names of services with data in storage |
| List operations | Service name, optionally with span kind | Recorded operations of the service |

Examples:

- An application log records `trace_id=4bf92f3577b34da6a3ce929d0e0e4736`. We use this ID to open that exact trace.
- An alert reports that `checkout` had elevated HTTP 500 responses over 15 minutes. We search by service, operation, time, and status code attribute to find relevant traces.
- A dashboard needs the list of operations for `checkout` to populate filters. We call the services/operations endpoints before searching traces.

Searching by criteria is not full-text search across all span contents. A backend may index only certain fields or support a fixed set of filter predicates. Therefore, queries should start with service, operation, and a narrow time range, then add attributes confirmed to be searchable.

## 2. Role of Jaeger Query in the Data Read Path

Jaeger Query is the read layer between the Jaeger UI/clients and the storage backend. It receives queries, translates them into operations for the storage extension, reads traces or search results, and returns data over HTTP JSON or gRPC.

~~~text
Jaeger UI / CLI / investigation app
              |
              | HTTP JSON :16686 or gRPC :16685
              v
          jaeger_query
              |
              v
       Storage extension
              |
       +------+------+
       |             |
       v             v
 Elasticsearch   OpenSearch
       |             |
       +------+------+
              |
              v
        Trace / span data
~~~

Clients should query through Jaeger Query rather than calling Elasticsearch or OpenSearch directly. The Query service handles data formatting, backend selection, and post-processing steps Jaeger uses when returning traces. Querying storage directly forces clients to depend on internal index mappings, which can change across versions.

For a Jaeger v2 deployment, identify the right Query service endpoint and ensure it points to the same storage backend where the Collector/Ingester wrote data. If the Collector writes to `primary` while `jaeger_query.storage.traces` points to another backend, traces may be ingested yet never appear in searches.

## 3. Extracting Trace IDs from Logs or Applications

A Trace ID is the identifier of a distributed trace. The OpenTelemetry SDK generates a trace ID when starting a trace and propagates trace context across service boundaries. Applications can include the trace ID in logs so operators can pivot from logs to Jaeger.

Structured log example:

~~~json
{
  "timestamp": "2026-12-08T08:30:12.456Z",
  "level": "ERROR",
  "service": "checkout",
  "message": "inventory reservation failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

The Trace ID in the example is a 32-character hexadecimal string representing a 128-bit ID. Query API v3 also accepts 64-bit trace IDs encoded as 16 hexadecimal characters to support legacy Jaeger data. Pass the ID as pure hexadecimal without a `0x` prefix, hyphens, or whitespace.

A Span ID identifies one span inside a trace, whereas the Trace ID identifies the entire trace. If a log only has a span ID without a trace ID, you cannot use the get-trace-by-ID endpoint directly. Log both fields when correlation from logs is needed.

## 4. Fetching a Single Trace via Query API v3

Stable endpoint to fetch one trace:

`GET /api/v3/traces/{traceId}`

Example:

~~~bash
curl --fail --silent --show-error \
  'http://localhost:16686/api/v3/traces/4bf92f3577b34da6a3ce929d0e0e4736'
~~~

Replace `localhost` with the Query service hostname in your deployment environment. The default port is 16686, though it can be changed via configuration.

The path accepts 64-bit or 128-bit trace IDs in hexadecimal form. The HTTP JSON response is wrapped in a `result` envelope, for example:

~~~json
{
  "result": {
    "resourceSpans": [
      {
        "resource": {
          "attributes": [
            {
              "key": "service.name",
              "value": {
                "stringValue": "checkout"
              }
            }
          ]
        },
        "scopeSpans": []
      }
    ]
  }
}
~~~

The `resourceSpans` section is the OTLP trace data structure. A trace can contain multiple Resources, Scopes, and Spans; do not assume a trace has only one service or one span. When writing a client, unwrap the `result` envelope and process the OTLP data inside.

## 5. Optional Parameters When Retrieving a Trace by ID

The GetTrace endpoint supports optional query parameters:

| Parameter | Meaning |
| --- | --- |
| `startTime` | Lower bound timestamp when searching for the trace ID |
| `endTime` | Upper bound timestamp when searching for the trace ID |
| `rawTraces=true` | Return trace as stored, skipping enrichment steps like clock skew adjustment |

Example fetching a trace within a time range:

~~~bash
curl --get 'http://localhost:16686/api/v3/traces/4bf92f3577b34da6a3ce929d0e0e4736' \
  --data-urlencode 'startTime=2026-12-08T08:00:00Z' \
  --data-urlencode 'endTime=2026-12-08T09:00:00Z'
~~~

Normally only the trace ID is needed. Time bounds are useful when the backend needs to narrow its read range or when data policies make trace ID lookups time-bounded.

`rawTraces=true` is used for inspecting raw stored data. By default, the Query service may apply enrichment such as clock skew adjustment to make timelines easier to read. When comparing stored data with displayed data, note whether raw mode was enabled; the two results can differ in timestamp presentation despite being the same trace.

## 6. Searching Traces by Service and Operation

Searching traces uses the endpoint:

`GET /api/v3/traces`

Basic criteria include:

- `query.serviceName`: name of the service producing spans.
- `query.operationName`: operation/span name.
- `query.startTimeMin`: start of the time window, inclusive.
- `query.startTimeMax`: end of the time window, exclusive.
- `query.durationMin` and `query.durationMax`: span duration bounds.
- `query.searchDepth`: limit on search depth/result count subject to storage capabilities.
- `query.attributes`: URL-encoded JSON map of key/value attributes.

Example finding checkout requests taking at least 500 ms with HTTP status 500:

~~~bash
curl --get 'http://localhost:16686/api/v3/traces' \
  --data-urlencode 'query.serviceName=checkout' \
  --data-urlencode 'query.operationName=POST /checkout' \
  --data-urlencode 'query.startTimeMin=2026-12-08T08:00:00Z' \
  --data-urlencode 'query.startTimeMax=2026-12-08T09:00:00Z' \
  --data-urlencode 'query.durationMin=500ms' \
  --data-urlencode 'query.searchDepth=100' \
  --data-urlencode 'query.attributes={"http.response.status_code":"500"}'
~~~

The GET parameters are prefixed with `query.` because they belong to the API v3 query object. Use `--data-urlencode` so shell/curl properly encodes spaces, braces, quotes, and special characters in JSON.

Searching returns traces that contain a span matching the criteria. The result is full trace data, not solely the matching span. Consequently, after opening a result, an investigator can still inspect all other spans in the same trace to trace the full request path.

## 7. Time Ranges and Duration Units

`startTimeMin` and `startTimeMax` use RFC-3339 format with nanosecond precision, for example:

- `2026-12-08T08:00:00Z`
- `2026-12-08T08:00:00.123456789Z`
- `2026-12-08T15:00:00+07:00`

`startTimeMin` is inclusive: spans starting exactly at this timestamp can be returned. `startTimeMax` is exclusive: spans starting exactly at the end timestamp fall outside the search window.

Durations use Go duration syntax:

| Value | Meaning |
| --- | --- |
| `100ms` | 100 milliseconds |
| `500ms` | Half a second |
| `2s` | Two seconds |
| `1m30s` | One minute thirty seconds |

Example:

~~~bash
curl --get 'http://localhost:16686/api/v3/traces' \
  --data-urlencode 'query.serviceName=payment' \
  --data-urlencode 'query.startTimeMin=2026-12-08T08:00:00Z' \
  --data-urlencode 'query.startTimeMax=2026-12-08T08:15:00Z' \
  --data-urlencode 'query.durationMin=2s' \
  --data-urlencode 'query.durationMax=10s' \
  --data-urlencode 'query.searchDepth=50'
~~~

The duration filter applies to span duration inside the trace. When searching for a slow request, pick an appropriate operation so a long-running background span does not inadvertently match the trace while the main request was fast.

Do not confuse UI `lookback` or legacy internal APIs with Query API v3's `startTimeMin`/`startTimeMax` fields. With API v3, pass explicit absolute time bounds so queries remain reproducible and verifiable.

## 8. Searching by Attributes or Tags

The Jaeger UI commonly calls key/value pairs on spans "tags". In OpenTelemetry, that data resides in Span attributes or Resource attributes. Query API v3 refers to simple key/value criteria as `attributes`.

Useful example attributes:

| Attribute | Purpose |
| --- | --- |
| `http.response.status_code` | Find HTTP requests by response status code |
| `http.request.method` | Filter by HTTP method |
| `error.type` | Find spans with a specific error type |
| `db.system.name` | Find operations against a database type |
| `messaging.destination.name` | Find operations involving a topic/queue |
| `deployment.environment.name` | Separate data by environment |

`query.attributes` accepts a JSON object where keys are attribute names and values are string representations. Attributes are matched against Span attributes and Resource attributes. At least one span must match all specified attributes.

Example finding traces containing a span with both status 500 and environment production:

~~~bash
curl --get 'http://localhost:16686/api/v3/traces' \
  --data-urlencode 'query.serviceName=checkout' \
  --data-urlencode 'query.startTimeMin=2026-12-08T08:00:00Z' \
  --data-urlencode 'query.startTimeMax=2026-12-08T09:00:00Z' \
  --data-urlencode 'query.attributes={"http.response.status_code":"500","deployment.environment.name":"production"}' \
  --data-urlencode 'query.searchDepth=100'
~~~

Use the exact attribute names emitted by your instrumentation. `http.status_code`, `http.response.status_code`, and a custom key like `status` are not automatically equivalent. If a key does not exist, has the wrong type, or is not indexed by the backend, results may be empty even though the trace is stored.

Do not use request ID, user ID, or very high-cardinality data as general search criteria unless the backend supports indexing it accordingly. Do not put tokens, cookies, passwords, or personal data into attributes merely to enable search.

## 9. POST Search for Complex Criteria

Query API v3 supports POST to the same `/api/v3/traces` endpoint with a JSON request body. This is cleaner when clients build dynamic queries or need to send many conditions:

~~~bash
curl --request POST \
  'http://localhost:16686/api/v3/traces' \
  --header 'Content-Type: application/json' \
  --data '{
    "query": {
      "serviceName": "checkout",
      "operationName": "POST /checkout",
      "startTimeMin": "2026-12-08T08:00:00Z",
      "startTimeMax": "2026-12-08T09:00:00Z",
      "durationMin": "500ms",
      "attributes": {
        "http.response.status_code": "500"
      },
      "searchDepth": 100
    }
  }'
~~~

POST avoids embedding JSON into URLs and reduces encoding bugs when queries carry multiple attributes. In applications, construct a strongly typed object and serialize it with a JSON library; never concatenate user input into strings manually.

The API returns an error if the query is invalid, such as missing a required time range or supplying a malformed duration. Do not interpret every response returning zero traces as "no data"; distinguish HTTP/gRPC errors from valid empty search results.

## 10. Structured Filters for Advanced Criteria

Beyond simple compatibility fields like service, operation, duration, and attributes, Query API v3 can accept `query.filter`: a structured JSON expression. Example matching spans where `http.status_code` equals `500`:

~~~json
{
  "op": "eq",
  "args": [
    {
      "attr": {
        "key": "http.status_code"
      }
    },
    {
      "scalar": {
        "value": "500"
      }
    }
  ]
}
~~~

When using HTTP GET, the JSON filter must be URL-encoded:

~~~bash
curl --get 'http://localhost:16686/api/v3/traces' \
  --data-urlencode 'query.startTimeMin=2026-12-08T08:00:00Z' \
  --data-urlencode 'query.startTimeMax=2026-12-08T09:00:00Z' \
  --data-urlencode 'query.filter={"op":"eq","args":[{"attr":{"key":"http.status_code"}},{"scalar":{"value":"500"}}]}' \
  --data-urlencode 'query.searchDepth=100'
~~~

Structured filters can express comparisons and logical combinations such as `eq`, `ne`, `gt`, `lt`, `gte`, `lte`, `and`, `or`, `not`, `exists`, `in`, or `regex`, depending on storage capabilities. Not every backend supports every level and operator.

`query.filter` is mutually exclusive with legacy predicate fields such as `serviceName`, `operationName`, `durationMin`, `durationMax`, and `attributes`. Time range and search depth can be combined with a structured filter, but do not mix `filter` with legacy predicates in the same request.

Before using advanced filters, call `/api/v3/capabilities` and read its search/filter capability section. The backend advertises which levels and operators it accepts; that is an initial gate check and does not guarantee every specific field is supported. The query service may still reject a filter if storage cannot evaluate the condition.

## 11. Checking Services and Operations Before Searching

If unsure of service or operation names, use the lookup endpoints:

- `GET /api/v3/services`: returns the list of service names.
- `GET /api/v3/operations?service=checkout`: returns operations for a service.
- `GET /api/v3/capabilities`: returns query capabilities supported by the deployment.

Examples:

~~~bash
curl --fail --silent --show-error \
  'http://localhost:16686/api/v3/services'

curl --get 'http://localhost:16686/api/v3/operations' \
  --data-urlencode 'service=checkout'

curl --fail --silent --show-error \
  'http://localhost:16686/api/v3/capabilities'
~~~

Service names typically come from Resource attribute `service.name`. Operation names typically come from span names. For HTTP, use route templates such as `GET /orders/{orderId}` rather than raw URLs containing dynamic IDs. Unstable names make operation selection difficult and fragment performance data across too many buckets.

`spanKind` is an optional parameter on the operations endpoint. When distinguishing `SERVER` operations from `CLIENT` calls, pass the corresponding span kind accepted by the API.

## 12. Backend Limitations and Search Capabilities

The Query API unifies the calling interface, yet search capabilities ultimately depend on the storage backend. Elasticsearch/OpenSearch generally support searching by service, operation, time, and tags better than key-value backends. Another backend may support retrieving traces by ID while having limits on tag queries or advanced filtering.

The `/api/v3/capabilities` endpoint tells clients several traits of the deployment:

- Whether searching without a service name is allowed.
- Which levels structured filters support: span, resource, scope, event, or link.
- Which operators are supported.
- Whether pagination is supported.
- Whether AND conditions are guaranteed to match on the same span.

In particular, `sameSpanConjunction` indicates whether the backend guarantees multiple conditions in a conjunction match on the same span. If this capability is false, the backend might satisfy different conditions using different spans within the same trace. When results rely on two attributes appearing on the same span, check this capability rather than assuming all backends share identical semantics.

If the backend does not support structured filters, the query service may accept only basic search fields and reject unrepresentable predicates. Never ignore a filter error and treat an empty result as valid; doing so can cause investigations to miss traces.

## 13. Distinguishing Trace Search from Span Search

Trace search returns the whole trace if any span matches the criteria. Span search has a different goal: returning only spans that satisfy the criteria. Query API v3 includes the `/api/v3/spans` endpoint for the FindSpans operation, though this capability depends on the backend and may return `UNIMPLEMENTED` if storage does not support it.

Choose the right operation:

| Need | Appropriate API |
| --- | --- |
| View an entire distributed request given an ID | `GET /api/v3/traces/{traceId}` |
| Find requests with at least one span matching criteria | `GET` or `POST /api/v3/traces` |
| Find individual spans matching a predicate | `/api/v3/spans`, if capabilities allow |

When investigating cross-service failures, trace search is usually more useful because it returns related spans to reconstruct the request path. Span search suits span-level data analytics or filtering a specific set of spans.

## 14. Pagination and Result Limits

Broad queries can return many traces and put heavy load on the Query service/storage. Follow these practices:

1. Always set the narrowest feasible time range.
2. Start with a specific service and operation.
3. Add duration or attributes to trim the result set.
4. Set an appropriate `searchDepth` instead of requesting an unbounded set.
5. Check capabilities before relying on pagination or advanced filters.

`searchDepth` is a maximum search limit; backend enforcement varies and does not always equal an exact SQL LIMIT. Never use huge values as a substitute for a well-scoped query.

Query API v3 also includes operations returning lighter trace summaries for building result pages. With backends supporting pagination, clients can pass `pageSize` and return the `pageToken` provided by the server. Tokens are opaque: pass back the exact value returned by the server without decoding or modifying it. Check `paginated` in capabilities before relying on this behavior.

## 15. Legacy Internal APIs and Why to Use API v3

Jaeger UI v2.23 still communicates with the Query service via several internal JSON endpoints under `/api/*`. For instance, the UI may fetch a trace via:

`GET /api/traces/{trace-id}`

These endpoints are marked **internal** and Jaeger documentation explicitly states they are not stable public APIs and may change. External applications should not be built depending on their JSON structures or parameters.

For programmatic integration, prefer:

- HTTP JSON Query API v3 on port 16686, path `/api/v3/*`.
- gRPC `jaeger.api_v3.QueryService` on port 16685 when clients use Protobuf.

API v3 uses OTLP data for traces and provides OpenAPI/IDL for generating clients. This reduces coupling to Jaeger UI internals and helps clients track a clear API contract.

## 16. Error Handling and Empty Results

A query can fail or return empty results for several reasons:

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| HTTP 400 / InvalidArgument | Missing time range, malformed ID, or invalid query | Check parameters, RFC-3339, and duration format |
| HTTP 404 on trace ID lookup | Trace no longer in storage or wrong ID | Confirm trace ID, retention, and backend Query reads from |
| HTTP 501 / Unimplemented on span search | Backend does not support FindSpans | Use trace search or check capabilities |
| HTTP 5xx | Query service or storage encountered an error | Check Query logs, storage connectivity, and cluster health |
| Empty results | Wrong service/operation, time range, tag, or trace not stored | Relax criteria one by one and check ingest pipeline |
| Search misses some traces | Sampling, retention, or incomplete indexing | Check sampling policy, storage, and indexes |
| Structured filter rejected | Backend lacks support for level/operator or field | Read `/api/v3/capabilities` and returned error |
| Query too slow | Broad time range, high cardinality, or overloaded storage | Narrow criteria, check indexes, and backend load |

HTTP API v3 may return gateway-structured errors containing `grpcCode`, `httpCode`, `message`, and `httpStatus`. Clients should check both HTTP status and error body. Do not parse every response as a successful trace envelope.

If retrieving by ID succeeds while searching by attributes returns nothing, the trace exists; the issue likely lies in indexability or attribute name/type. If both ID lookup and search fail, check retention, storage backend, trace ID, and the ingest path first.

## 17. Security and Performance of the Query API

The Query API can expose attributes, events, and internal request details. Protect endpoints according to your organization's telemetry access policy:

- Expose Query ports only to required networks or clients.
- Use TLS at the ingress/reverse proxy and authenticate callers per deployment architecture.
- Do not write trace IDs or queries containing sensitive data to public logs.
- Enforce bounded time ranges and search depths in automated clients.
- Prevent dashboards from issuing continuous broad queries.
- Apply appropriate retention and access controls to trace data.

A Trace ID is not an authentication credential. Knowing a trace ID must not be treated as proof that the caller is authorized to read the trace. Access control must be enforced at the network, gateway, or authentication layer appropriate for the environment.

## 18. Practical Investigation Workflow

A repeatable workflow when receiving an incident report:

1. Grab the trace ID from application logs or correlation metadata.
2. Call GetTrace to check whether the trace exists.
3. If no ID is available, list services and operations.
4. Search by service, operation, and a short time range.
5. Add duration or attributes to isolate failures.
6. Open a matching trace and inspect error spans and relevant dependencies.
7. If automation is needed, use API v3 HTTP or gRPC instead of internal UI endpoints.
8. Record the query, query timestamps, and trace IDs so others can reproduce the search.

Example: an alert indicates payment P95 spiked between 08:00–08:15. Start by searching service `payment` in that window, select the payment processing operation, add `durationMin=1s`, and then filter for error status or `error.type`. Once you have a trace ID, fetch the full trace and see which service produced the slowest span.

## 19. Hands-On Exercise

Deploy Jaeger v2 with a demo application consisting of two services: `checkout` and `inventory`. Send OTLP traces and log trace IDs in application logs.

Perform the following steps:

1. Call `/api/v3/services` and confirm both services appear.
2. Call `/api/v3/operations?service=checkout` to retrieve operation names.
3. Fetch one trace with `GET /api/v3/traces/{traceId}` and inspect the `result.resourceSpans` structure.
4. Search traces by service, operation, and time range.
5. Add `durationMin=500ms` to retrieve only slow requests.
6. Add attribute `http.response.status_code=500` to find failed requests.
7. Try a POST JSON body instead of a GET query string.
8. Call `/api/v3/capabilities` and record the filter/storage capabilities.
9. Try a structured filter if supported by the backend; confirm the server returns a clear error when using an unsupported operator.
10. Compare default GetTrace with `rawTraces=true` to observe the impact of enrichment.

You have completed the exercise when you can distinguish retrieval by trace ID from search by criteria, call Query API v3, use proper time/duration formats, filter attributes, inspect storage capabilities, and diagnose cases where a trace exists yet fails to appear in search results.

## 20. References

- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): Query ports, stable API v3, internal HTTP APIs, and trace retrieval.
- [Jaeger v2.23 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): Roles of Query service, Collector, Ingester, and storage.
- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): Running Jaeger and accessing the UI/API.
- [Jaeger v2.23 – Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/): Search page, lookback, max result limit, and trace UI.
- [Jaeger QueryService API v3 – OpenAPI](https://github.com/jaegertracing/jaeger-idl/blob/main/swagger/api_v3/query_service.openapi.yaml): HTTP API schema, trace retrieval, query fields, and capabilities.
- [OpenTelemetry – Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): Trace ID, span ID, span context, and trace model.