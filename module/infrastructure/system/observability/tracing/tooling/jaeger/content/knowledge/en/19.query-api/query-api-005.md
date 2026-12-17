# Looking Up Services, Operations, and Dependency Information via Supported Interfaces

When investigating a request in Jaeger, the first step is usually identifying which service emitted the trace and which operation to search for. The Jaeger UI provides a Search page to filter traces by service, operation, time range, duration, and tags. From the search results, operators open a trace to view spans and call relationships across components. Some versions or UI configurations also provide a Dependencies/Service Graph page to inspect aggregated dependency relationships between services.

Service and operation lists in Jaeger are built from trace data that has been ingested and still resides in storage. They do not necessarily represent a complete catalog of every service in the entire system. A service that has not emitted traces, was dropped by sampling, has passed retention, or lacks matching spans may not appear in the list.

This lesson explains how to look up data through the UI, clarifies important filters, identifies the APIs used by the UI, and shows how to read dependency information. The goal is to move from a service or operation showing anomalies down to a specific trace, and then verify related dependencies.

## Services, Operations, and Dependencies in Jaeger

These three concepts answer different questions:

| Concept | Meaning | Example |
| --- | --- | --- |
| Service | Component emitting spans, typically identified by resource attribute `service.name` | `checkout-api`, `payment-service` |
| Operation | Operation name recorded in a span, usually an HTTP route, RPC method, or internal task | `POST /checkout`, `AuthorizePayment` |
| Dependency | Relationship between services when one service calls or depends on another | `checkout-api` calls `payment-service` |

The service name typically comes from the OpenTelemetry Resource. Set `service.name` stably and uniquely within the appropriate environment scope. If multiple applications share one name, search results mix their data together. If the name varies per Pod, host, or deployment version, one logical service can split into multiple entries.

The operation name is the span name. One service can have many operations, and one operation name can appear across multiple span kinds. When you need to separate incoming calls from outgoing calls, inspect Span Kind such as SERVER, CLIENT, PRODUCER, or CONSUMER if the UI/API of your running version supports that filter.

Dependencies describe relationships among services in tracing data. They can be derived from parent-child span relationships, service names, and spans representing cross-service calls. The dependency graph is an aggregated view; individual traces remain the place to verify which spans a request actually traversed.

## Starting from the Search Page in the Jaeger UI

Open the Jaeger UI and select the Search page. The interface typically lets you select:

- **Service**: the service to search.
- **Operation**: an operation belonging to the selected service.
- **Lookback/time range**: the time window to inspect.
- **Tags**: criteria based on span attributes/tags.
- **Min duration / Max duration**: span or trace duration bounds as supported by the UI.
- **Limit**: maximum number of traces returned.

Field names and layouts may vary across Jaeger UI versions. Read the labels in your deployed UI and use the API corresponding to that Query Service version.

### Selecting a Service

Open the Service dropdown and pick the service to investigate, such as `checkout-api`. This list is typically fetched by the Query Service from existing data in trace storage.

If a service is missing:

1. Check whether the application sends spans to the right Jaeger endpoint.
2. Check whether the `service.name` resource attribute is set.
3. Expand the time range to cover when requests occurred.
4. Check whether sampling, filters, or retention dropped data before querying.
5. Confirm Jaeger Query reads from the right backend and namespace/index.

The service list is not Kubernetes service discovery. The mere existence of a service in the cluster does not mean it will appear in Jaeger; the service must emit traces that are ingested and stored in the backend.

### Selecting an Operation

After choosing a service, open the Operation dropdown. Jaeger returns operations observed for that service in storage. Select a specific operation to narrow traces, such as `POST /checkout`.

Operation names should be stable and keep cardinality reasonable. For HTTP servers, use route templates such as `/orders/{orderId}` instead of paths containing live IDs. If every request generates a distinct operation name, the list becomes unusable and performance aggregations fragment.

If an operation does not appear:

- Confirm the right service is selected.
- Inspect the actual span name inside a sample trace.
- Check span kind if operations are filtered by CLIENT/SERVER.
- Confirm instrumentation creates spans for that route or method.
- Expand the time range if the operation only ran during a short interval.

### Selecting a Time Range

The time range controls which data is included in the search. Start with a window covering the alert or failed request timestamp, then narrow down once the service and operation are identified.

Keep in mind:

- Use a consistent timezone when correlating with logs and other dashboards.
- Account for backend ingest and refresh latency.
- Late-arriving spans may appear after the initial query.
- Retention may remove older traces from storage.
- Overly wide time ranges can slow queries or return too many noisy results.

If the UI offers presets such as Last 1 hour or Last 24 hours, confirm the preset covers the incident timeframe. For retrospective investigations, use a custom time range instead of relying solely on default presets.

## Filtering Traces with Tags and Duration

### Tags/Attributes

Tags in Jaeger are attributes recorded on spans. In OpenTelemetry, many attributes follow semantic conventions, such as HTTP method, response status, RPC method, or database operation.

Example criteria when supported by the UI:

| Goal | Example Attribute/Tag | Usage |
| --- | --- | --- |
| Find failed HTTP requests | `http.response.status_code` | Filter by status codes emitted by instrumentation |
| Find a route | `http.route` | Narrow down to a specific endpoint |
| Find an RPC method | `rpc.method` | Locate an RPC operation |
| Find an error class | `error.type` | Group spans by exception/error type |
| Find a database operation | `db.operation.name` | Focus on database operations |

Actual attribute names depend on semantic conventions versions and instrumentation libraries. Some UIs or storage backends index only a specific set of tags; an attribute visible in span details is not guaranteed to work in the search box. If a filter returns no results, open a sample trace and verify the exact key/value first.

Avoid putting trace IDs, request IDs, user IDs, or unique URLs into frequent aggregation criteria unless the backend is designed for that cardinality. When investigating a known single request, looking up directly by trace ID is usually more appropriate.

### Min Duration and Max Duration

Duration filters help isolate fast or slow traces according to your goal:

- Use min duration to focus on requests slower than a threshold.
- Use max duration to exclude overly long traces when inspecting normal requests.
- Combine duration with service, operation, and time range to avoid overly broad results.

Remember that duration in search results may represent trace/root-span duration per Query Service semantics, whereas a child span's duration is a separate value. When opening a trace, read the timeline to see which span actually dominates total completion time.

### Limiting Result Counts

Limit caps the number of traces returned and keeps the UI responsive. During an investigation, start with a moderate limit and adjust time range or tags if results are unrepresentative. A low limit does not prove only that many requests occurred; it only caps what is displayed/returned.

## Reading Results and Opening a Trace

After running a search, the result list typically shows service, operation, timestamp, duration, and prominent status/tag markers depending on the UI version.

When opening a trace:

1. Confirm the root span belongs to the expected service and operation.
2. Check total duration and error status.
3. Open the timeline to examine start times, durations, and nested relationships.
4. Open span details to read attributes, events, and status.
5. Identify CLIENT or SERVER spans representing the dependency under investigation.
6. Compare against a successful trace or a normal trace for the same operation.

If a trace contains parallel branches, do not add up the durations of every span to calculate total latency. Identify the branch on the critical path and check which service made the root span wait.

### Searching by Trace ID

If application logs record the trace ID, this is usually the fastest way to open the exact trace. Use the UI's trace ID lookup or the trace detail endpoint exposed by the Query Service. The trace ID must be preserved across context propagation; if a downstream service starts a new trace, the trace splits in two and will not appear under the same ID.

Do not confuse trace ID with span ID. Trace ID identifies the entire trace; span ID identifies a single operation inside the trace.

## Querying via the Query API Used by the UI

Jaeger Query Service provides APIs to retrieve services, operations, traces, and dependencies. The UI typically calls these endpoints rather than querying Elasticsearch/OpenSearch directly. Using the Query API lets scripts or internal tools perform UI-like lookups while preserving Jaeger's storage abstraction.

Common endpoints:

| Endpoint | Purpose |
| --- | --- |
| `GET /api/services` | List services present in trace data |
| `GET /api/operations?service=...` | List operations of a service |
| `GET /api/traces` | Search traces by service, operation, time range, tags, and limit |
| `GET /api/traces/{traceID}` | Retrieve a trace by ID |
| `GET /api/dependencies` | Retrieve aggregated dependencies within a time range |

These paths are Jaeger's common Query API endpoints. Check the API reference for the exact Jaeger v2 version you run because parameters, response schemas, and capabilities may change.

### Listing Services

~~~bash
curl --fail --silent \
  "http://jaeger-query:16686/api/services"
~~~

The response typically contains the list of service names in its data field. The list reflects traces still available from the backend to the Query Service, not every service registered in infrastructure.

### Listing Operations of a Service

~~~bash
curl --get --fail --silent \
  --data-urlencode "service=checkout-api" \
  "http://jaeger-query:16686/api/operations"
~~~

If your Query API version supports `spanKind`, you can filter operations by span kind:

~~~bash
curl --get --fail --silent \
  --data-urlencode "service=checkout-api" \
  --data-urlencode "spanKind=server" \
  "http://jaeger-query:16686/api/operations"
~~~

Verify the enum values accepted by your API version. Do not assume every version uses the same casing or the same set of span kinds.

### Searching Traces by Service and Operation

~~~bash
curl --get --fail --silent \
  --data-urlencode "service=checkout-api" \
  --data-urlencode "operation=POST /checkout" \
  --data-urlencode "lookback=1h" \
  --data-urlencode "limit=20" \
  "http://jaeger-query:16686/api/traces"
~~~

This example illustrates passing query parameters with `--data-urlencode` to prevent errors when operations contain spaces or special characters. Time parameters can vary by API version; for queries requiring absolute intervals, use exact `start` and `end` with the units documented by that Query API version.

### Searching Traces by Tags

Some Query API versions accept `tags` as URL-encoded JSON. Illustrative example:

~~~bash
curl --get --fail --silent \
  --data-urlencode "service=checkout-api" \
  --data-urlencode "tags={\"http.response.status_code\":\"500\"}" \
  "http://jaeger-query:16686/api/traces"
~~~

Tag values and data types must match stored spans and backend search capabilities. Not all attributes are indexed or queried identically. If the UI finds nothing, check span details and the API reference of the deployed version.

### Retrieving a Trace by ID

~~~bash
curl --fail --silent \
  "http://jaeger-query:16686/api/traces/<trace-id>"
~~~

Replace `<trace-id>` with the actual trace ID. This endpoint is useful when a trace ID is recorded in logs or passed from an incident system. If not found, check the trace ID, backend, retention, sampling, and when the data was written.

## Looking Up Service Dependencies

The dependency graph answers which services call which services across aggregated trace data. Example:

~~~mermaid
flowchart LR
    A["web-gateway"] --> B["checkout-api"]
    B --> C["order-service"]
    C --> D["inventory-service"]
    C --> E["payment-service"]
    E --> F["payment-provider"]
~~~

In this diagram, edges represent call relationships between services. Edge direction typically goes from caller to callee. Service names and call counts depend on trace data, instrumentation style, and the dependency aggregator.

### Dependencies View Has Prerequisites

Not every Jaeger deployment has a dependency graph ready out of the box. The UI can display it only when:

- The Jaeger UI version includes a Dependencies/Service Graph page or equivalent view.
- The relevant menu is enabled in UI config if required by the version.
- The backend holds dependency data for the selected time range.
- A pipeline/job generating dependency data is running and writing to compatible storage.
- The Query Service reads from the right backend and dependency data has not expired retention.

In traditional Jaeger deployments, dependency data was typically computed from traces by a separate job, such as a Spark dependency job, and written into dependency storage. With Jaeger v2, verify the mechanism supported in your version and backend; do not assume merely enabling the UI generates the graph automatically.

### Dependency Query API

Common Query APIs expose the endpoint:

~~~text
GET /api/dependencies?endTs=<timestamp>&lookback=<duration>
~~~

`endTs` specifies the end timestamp of the inspection window; `lookback` specifies how far back to scan. Exact timestamp units and types must be checked against the API reference for your deployed version.

Illustrative example:

~~~bash
curl --get --fail --silent \
  --data-urlencode "endTs=<end-timestamp>" \
  --data-urlencode "lookback=<lookback-value>" \
  "http://jaeger-query:16686/api/dependencies"
~~~

The response typically contains parent/child service pairs with call counts over the time window. Use the results to see which services have many dependencies, then open concrete traces to verify relationships and request paths.

### Reading the Dependency Graph Correctly

When viewing the graph:

1. Select the time range matching the investigation period.
2. Locate entry-point services or services showing elevated errors/latency.
3. Follow edge directions to identify downstream dependencies.
4. Pick a notable edge and open a representative trace if the UI supports linking.
5. Compare call counts and traces with service request rate metrics.
6. Verify service names, client/server spans, and context propagation.

An aggregated graph does not prove every request traverses the exact same dependencies. Optional branches, retries, fan-out, and asynchronous processing can make relationships more complex than the high-level diagram.

## Limitations of Lists and Dependency Data

Service/operation lists and dependency graphs are all shaped by tracing data:

- **Sampling**: if only a subset of traces is kept, lists and dependency counts reflect only that sample.
- **Retention**: older data purged from storage no longer contributes to queries.
- **Instrumentation**: missing client/server spans or inconsistent `service.name` values leave relationships missing or inaccurate.
- **Context propagation**: broken trace IDs sever parent-child links across services.
- **Late arrival**: spans arriving after a dependency job ran may not appear in aggregated results.
- **Cardinality**: constantly changing operation names or service names fragment the lists.
- **Async messaging**: producer/consumer pairs may be linked via span links instead of direct parent-child edges; graphs may render them differently depending on aggregation logic.

Do not treat the dependency graph as an authoritative architecture catalog or exact traffic counts if input data is sampled. For traffic and SLOs, check metrics; for a single request's path, use traces; for deployment topology, use a service catalog or infrastructure platform.

## Diagnosing Missing Services, Operations, or Dependencies

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Service missing from dropdown | No traces yet, missing/wrong `service.name`, sampling, or retention | Check OTLP ingest, resource attributes, time range, and storage |
| Operation list empty | Wrong service selected, no spans yet, or different span names | Open a sample trace and check span names |
| Operations duplicated or fragmented | Route names include dynamic IDs or inconsistent instrumentation | Standardize operation names to route templates |
| Search returns few traces | Narrow time range, low limit, sampling, or overly strict filters | Widen time range, check tags and sampling |
| Tag search returns nothing | Wrong key/value, type mismatch, or unindexed tag | Open span details and check backend query support |
| Trace opens but is missing spans | Downstream failed to export, broken context propagation, or sampling | Check trace ID, SDK exports, and client/server spans |
| Dependencies tab missing | Not in UI version or menu disabled | Check version and UI configuration |
| Dependencies tab empty | No dependency data generated or no data in time range | Check aggregator job/connector and dependency storage |
| Graph missing a service | Service lacks matching spans or data passed retention | Check resource attributes, sampling, and storage |
| Graph shows unexpected edges | Inconsistent service names or instrumentation set wrong span kind | Open a representative trace and inspect span relationships |

## Sample Investigation Workflow

Suppose metrics dashboards report elevated P95 latency for `checkout-api` and higher-than-normal error rates for `payment-service`.

1. Open Jaeger Search and select `checkout-api`.
2. Select operation `POST /checkout`.
3. Set the time range to match the anomaly shown on the dashboard.
4. Add an appropriate tag if needed, such as HTTP status or error type.
5. Open a slow trace and locate the CLIENT span calling `payment-service`.
6. Inspect the CLIENT span duration, status, and events.
7. If a corresponding server span exists in `payment-service`, compare timing on both sides.
8. Open the Dependencies view if the deployment has data; inspect the `checkout-api` → `payment-service` edge.
9. Compare with a successful trace and with metrics for the payment provider/database.
10. Record the trace ID, service, operation, time window, and offending span for the owning team.

This workflow moves from service/operation to traces and dependencies while avoiding conclusions drawn solely from aggregated graphs.

## Security and Access Control for Query UI/API

The Query API can reveal service names, operations, attributes, trace IDs, and business data recorded in spans. When exposing Jaeger UI/API:

- Place the Query Service behind proper authentication and authorization.
- Restrict network access to the UI/API and avoid exposing it directly to the Internet.
- Enforce TLS between users, gateways, and the Query Service.
- Control trace read permissions by environment/tenant if supported by the backend and gateway.
- Never record tokens, passwords, or sensitive payloads in span attributes.
- Audit access if tracing data contains sensitive information.
- Bound query ranges and results to prevent overly broad queries from impacting the backend.

Hiding a UI menu is not an API security control. If users lack permission to query a type of data, enforce access control at the gateway/backend rather than merely hiding buttons in the frontend.

## Best Practices

- Standardize `service.name` and operation names across all services.
- Search in the order service → operation → time range → tags/duration.
- Log trace IDs in application logs to jump straight to the right trace during investigations.
- Follow semantic conventions and verify actual tag keys/values in span details.
- Use `limit` to bound results rather than treating it as total request volume.
- Read timelines and span details before drawing conclusions from dependency graphs.
- Expect the Dependencies view to work only when both the UI version and dependency storage/job are configured.
- Cross-check dependency graphs with traces and metrics; sampling can make counts unrepresentative of real traffic.
- Normalize service names to keep one logical service from splitting into multiple nodes.
- Verify Query API time units per version; never mix timestamp formats across endpoints.
- Call the Query API rather than querying index backends directly for routine lookups.
- Protect UI/API with authentication, authorization, TLS, and query limits.

## References

- [Jaeger v2 – UI](https://www.jaegertracing.io/docs/2.23/frontend/)
- [Jaeger v2 – APIs](https://www.jaegertracing.io/docs/2.23/apis/)
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger – Query Service API](https://www.jaegertracing.io/docs/2.23/apis/#query-service-api)
- [OpenTelemetry – Resource](https://opentelemetry.io/docs/concepts/resources/)
- [OpenTelemetry – Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/)