# Optimizing Searches by Time Range, Filter Conditions, and Result Limits

Jaeger searches traces by service, operation, time, and span attributes. In systems with many services and heavy traffic, an overly broad query can force the storage backend to scan many indices or shards, raising latency, CPU, memory, and I/O load. Operators also easily receive a huge result set with little relevance to the incident under investigation.

An effective approach starts with the shortest viable time range, selects a specific service and operation, adds targeted filter conditions, and limits returned traces. If no results appear, widen conditions one step at a time and log tested scopes. Query optimization does not only make the UI faster—it also relieves backend pressure so other critical queries stay stable.

## 1. Understanding What a Trace Query Requests

A trace search typically combines several conditions:

- Service: the service emitting the target spans.
- Operation: the specific operation within that service.
- Time range: the window during which traces started or were recorded per query backend semantics.
- Duration: minimum or maximum trace/span duration per query functionality.
- Tags/attributes: filters over stored and searchable metadata.
- Status: success/error state if supported by the query interface and backend.
- Result limit: maximum number of traces returned in one search.

These conditions narrow candidate traces before an operator opens individual trace details. However, not every attribute stored in a span can serve as a search filter. Filterability depends on storage backend indexing and mapping, the query service, and the running Jaeger version.

Searching traces differs from fetching a trace by ID. When you already have a trace ID from logs, metric exemplars, or a ticket, querying directly by ID normally avoids scanning a large trace set.

## 2. Narrow the Time Range First

Time range usually has the single largest impact on how much data must be scanned. A search window of a few minutes around an error timestamp is far cheaper than querying a whole day or multiple weeks.

A practical workflow:

1. Grab the timestamp from an alert, log, or dashboard.
2. Start with a narrow window around that timestamp, such as 5–15 minutes.
3. If no traces appear, expand to 30 minutes or 1 hour.
4. Expand to multiple hours or days only with clear investigative justification.
5. Check timezones and clock skew across event-emitting systems, Collectors, and storage.

Standardize on UTC or one consistent timezone convention when comparing timestamps across logs, metrics, and traces. If a dashboard renders local time while the query API expects Unix timestamps, convert explicitly to avoid searching the wrong window.

An overly tight window can miss traces if node clocks drift or if timestamps were recorded on a different service than the alert timestamp. When no results return, widen the window gradually instead of immediately clearing all other filters.

## 3. Select Service Before Operation

Service is a vital filter to avoid scanning the entire platform. If an alert flags `checkout-api`, start with that service instead of leaving the service selector blank.

After picking a service, choose the operation matching the code path under investigation. For example, a service might expose operations like:

- `POST /orders`
- `GET /orders/{id}`
- `payment.authorize`
- `inventory.reserve`
- database queries or internal RPCs

Operation names depend on instrumentation and semantic conventions. Some services name routes by template; others use method or RPC names. Pick the exact operation listed by Jaeger under that service instead of guessing strings.

If the operation does not appear, search with service and time range alone first. Operation names can vary across application versions, span kinds, or instrumentation libraries.

## 4. Use Tags/Attributes Selectively

Tags and attributes filter traces by HTTP status, error type, deployment region, or business conditions. Helpful examples include:

| Group | Example attributes | Purpose |
|---|---|---|
| HTTP | `http.request.method`, `http.response.status_code`, `http.route` | Filter requests by method, status, or route |
| RPC | `rpc.system`, `rpc.service`, `rpc.method` | Identify RPC calls |
| Database | `db.system`, `db.operation.name` | Find traces with relevant database actions |
| Service/resource | `service.name`, `service.version`, `deployment.environment.name` | Distinguish services, releases, and environments |
| Errors | `error.type` or instrumentation-specific status/error fields | Narrow down failing traces |
| Infrastructure | `cloud.region`, `k8s.namespace.name` | Distinguish regions or namespaces if recorded |

Attribute names can vary across OpenTelemetry semantic convention versions and instrumentation libraries. Inspect actual span data before constructing filters.

Add only filters that help answer the investigative question. A query loaded with too many filters may return empty because one attribute does not exist, uses another data type, or is logged under a different key. When zero traces return, remove filters one by one to find which condition eliminated all matches.

## 5. Distinguishing Stored Attributes from Indexed Attributes

A span can carry many attributes, yet the storage backend does not necessarily index all of them for search. Three situations arise:

- Stored and indexed attribute: usable directly as a search filter if supported by the Query service.
- Stored but unindexed attribute: visible once you open a trace, but searching by it may be slow or unsupported.
- Unrecorded attribute: cannot be used as a filter because the data does not exist in storage.

In OpenSearch/Elasticsearch, searchability depends on mappings and index templates in the Jaeger storage schema. In other backends, indexing mechanisms and supported filters differ as well. Never assume every key/value shown in span details can be queried efficiently.

If a filter yields nothing, verify in order: does the span contain that attribute, is the key name exact, does the data type match, does the backend index that field, and does the Query API support that condition.

## 6. Using Duration Filters to Spot Anomalous Traces

Duration filters isolate slow or abnormally short traces. For example, if `checkout-api` normally finishes in 200 ms yet an alert reports p95 jumping to 2 seconds, search for traces with a minimum duration around 1 second during the incident window.

Duration may be specified in time units in the UI or API requests. Verify the exact units and semantics of your version: some features filter by total trace duration, while others apply to span or operation duration depending on the query model.

Do not set minimum duration too high solely to shrink the result list. Doing so can skip fast-failing traces or short downstream calls causing major impact. Combine duration with service, operation, status, and time range.

## 7. Limiting Result Counts

Result limit caps how many traces a single search returns. Sensible limits help:

- Shrink response payload size.
- Reduce memory usage in the Query service and client.
- Cut serialization and transfer time.
- Keep the UI responsive.
- Prevent queries from accidentally loading thousands of unneeded traces.

A small limit works well when inspecting a handful of representative traces for an incident. When the goal is distribution analysis or aggregate statistics, use metrics or dedicated analytics tools rather than loading every trace into the browser.

Limit does not necessarily mean pagination. Depending on the API, it may simply return at most N traces with no continuation token. If you need to scan all matches, check whether the API supports pagination; otherwise split the time range into smaller windows rather than assuming arbitrary offset increments page through results.

## 8. Understanding How Result Limits Affect Investigations

A result limit caps display/return size, not total matching population statistics. If a query returns the first 100 traces, you cannot conclude that only 100 traces matched the filter.

Consequences to keep in mind:

- Returned traces may be ordered by time or backend rules; verify ordering before concluding which trace is newest.
- Rare or error traces may fall outside the capped result set.
- Raising the limit increases payload size and processing cost.
- Lowering the limit speeds up the UI but reduces investigative coverage.
- UI, Query service, and storage backend limits can be distinct ceilings.

When hunting for a specific error trace, adding a status/error filter or an indexed tag usually helps more than blindly raising the limit. When sampling examples, pick representative traces across varied conditions and note that they represent an analytical sample.

## 9. Combining Filters in an Intentional Order

An efficient search sequence is typically:

1. Time range.
2. Service.
3. Operation.
4. Status or duration.
5. Indexed tags/attributes.
6. Result limit.

Example investigation when `checkout-api` latency spikes:

- Pick a 10-minute window around the alert timestamp.
- Select service `checkout-api`.
- Select operation `POST /orders`.
- Add minimum duration `1 s`.
- Add a status/error filter if supported by the query layer.
- Cap results just high enough to inspect representative traces.

If results are zero, widen the time range first, then verify operation name and attributes. Never drop all filters simultaneously, or it becomes unclear which filter caused empty results.

## 10. Step-by-Step Query Example

Suppose an alert triggers for elevated `payment-api` p95 between 14:05 and 14:15 UTC.

**Pass 1 – narrow scope**

- Time: 14:05–14:15 UTC.
- Service: `payment-api`.
- Operation: `POST /payments`.
- Duration: minimum 800 ms.
- Limit: 50 traces.

If matches return, open a few representative traces to see which spans dominate the critical path.

**Pass 2 – controlled expansion**

If no matches return:

- Widen time range to 14:00–14:20 UTC.
- Keep service.
- Drop operation if route naming might have shifted.
- Keep duration filter if the goal remains finding slow traces.

**Pass 3 – searching for fast failures**

If the incident might involve fast failures instead of latency:

- Remove minimum duration.
- Add an indexed status/error filter or error attribute.
- Keep time range and service.
- Use a small limit to inspect representative traces.

Relax only one or two conditions per step. Record which query found traces so others can reproduce it.

## 11. Querying by Trace ID When You Already Have an Identifier

If application logs include a trace ID, skip broad searches. Use the Query API's get-trace-by-ID operation for your Jaeger v2 release.

Convert the Trace ID into the exact format expected by the API. Check length, encoding, and environment so you do not mix up staging and production IDs. If the trace is missing, possible causes include:

- The trace was never ingested or export failed.
- Sampling dropped the trace.
- The trace has not yet been written or made searchable in the backend.
- Retention already deleted the trace.
- The Query service points to a different storage cluster or tenant.
- The Trace ID copied from logs was truncated or transformed.

Querying by ID lowers search cost, though it never bypasses authorization or tenant scoping in multi-tenant deployments.

## 12. Time Range, Retention, and Ingest Delay

Searches can return only data that is stored and still within retention. If a trace was just emitted, batching/exporting and refresh/index visibility may delay search appearance. Conversely, older traces may have been purged by storage lifecycle rules.

During investigations, distinguish three timestamps:

- Event time: when the span occurred.
- Ingest/write time: when Jaeger or the backend received and wrote the span.
- Search visibility time: when the document becomes queryable.

If a search misses a trace right after a request, inspect exporter queues, storage write errors, and refresh delays before concluding instrumentation failed to emit traces.

If querying older windows yields nothing, check storage backend retention policies and actual retained date ranges. Do not expand time ranges past retention expecting deleted data to show up.

## 13. Reducing Query Cost on the Storage Backend

The Query service translates search criteria into backend queries. Cost depends on how the backend stores and indexes traces:

- Wide time ranges can scan many indices or shards.
- Service/operation filters help when the backend maintains dedicated indices for them.
- Tag filters on unindexed fields can be expensive or unsupported.
- Result limits reduce response payloads, though not always full search cost if the backend still evaluates many documents.
- Sorting and aggregations can be costly depending on the query plan.
- High concurrent search load strains thread pools, heap, disk, and network.

For OpenSearch/Elasticsearch, monitor search latency, rejected requests, shard health, heap pressure, and query thread pools. For other backends, use matching metrics to spot read amplification, query queues, and storage latency.

Do not fix slow queries solely by raising timeouts. First narrow scope, inspect indices/mappings, cap concurrency, and verify whether storage is overloaded.

## 14. Avoiding High-Cardinality or Unstable Filter Values

Attributes whose values change per request—such as user ID, order ID, session ID, or full URL—can help inspect a single case, yet are not always indexed or suitable as general search dimensions.

Principles:

- Prefer `http.route` templates over URLs containing dynamic IDs wherever possible.
- Index only attributes with clear query use cases.
- Do not map every attribute into search indices because indexing and storage costs escalate.
- Avoid building filters around unnormalized values.
- Keep attribute data types consistent across services and versions.
- Keep personal data and secrets out of trace attributes.

If a specific filter is unsupported, search by service/time and open trace details to inspect the attribute—or locate the trace ID first via logs or metrics.

## 15. Concurrency Limits and Deadlines

The Query service can overload if multiple users run broad queries simultaneously. Enforce concurrency limits at gateways/clients and set sensible deadlines.

- Enforce per-user or per-tenant concurrent request limits if needed.
- Set timeouts appropriate for query scope.
- Cancel queries when clients no longer need results.
- Retry transient errors with backoff; never continuously retry heavy queries.
- Cap response size and returned trace count.
- Isolate frequent dashboard queries from deep ad-hoc investigation queries if workloads diverge.

If a query times out, try a shorter time range and fewer filters while retaining key constraints. Inspect Query service logs and storage metrics to distinguish client deadlines, server timeouts, and backend timeouts.

## 16. Repeatable Search Workflow

A concise runbook keeps multiple responders investigating the same incident consistently:

1. Record the incident ID and standardized UTC timestamp.
2. Pick the initial time range.
3. Select service and operation if known.
4. Select meaningful duration/status/tag filters.
5. Set a result limit small enough to review quickly.
6. Log search criteria and returned result count.
7. Open representative traces and save Trace IDs in the incident record.
8. If zero results appear, relax one condition at a time.
9. If a Trace ID is available, use get-by-ID instead of repeated searches.
10. Verify retention, sampling, and ingest health when expected results are missing.

Recording zero-result queries is also useful: it documents which time windows, services, and filters were already checked. Avoid pasting sensitive trace payloads into tickets; share Trace IDs with controlled access.

## 17. Diagnosing Slow Searches or Empty Results

| Symptom | Possible cause | Remediation |
|---|---|---|
| Search very slow over wide time range | Backend must scan many documents/indices | Narrow time window, pick service and operation |
| Tag filter returns zero results | Attribute unrecorded/unindexed or type mismatch | Open sample trace, inspect key/value and mapping |
| Search returns too many traces | Missing service/operation filter or limit too high | Add filters and lower result limit |
| Search returns 0 traces right after ingest | Export/batch/refresh incomplete | Check queues, storage writes, and refresh delay |
| Old traces cannot be found | Retention deleted data | Check lifecycle policies and actual retention window |
| Operation missing from selector | Wrong service or operation name differs in instrumentation | Search by service/time first and check span names |
| Results omit error traces | Result cap or unsuitable filter | Use supported error/status filters, split time range |
| Query timeouts under multi-user load | Concurrency or storage overload | Limit concurrency, inspect backend and deadlines |
| Results differ between UI and API | Different timezone, filters, default limit, or API version | Compare actual requests and release semantics |
| Get-by-ID returns no trace | Wrong ID, sampling, ingest failure, or wrong tenant/storage | Check logs, Trace ID, authorization, and ingest pipeline |

## 18. Best Practices

- Start with a narrow time range around the incident timestamp.
- Choose service first, then the relevant operation.
- Add duration, status, and tags only with a clear purpose.
- Confirm attributes exist and are indexed by the backend before relying on filters.
- Set result limits just large enough for representative traces; do not treat limits as pagination.
- Use get-by-trace-ID whenever an ID is available from logs or exemplars.
- Relax one filter at a time when results are empty.
- Standardize on UTC and account for clock skew, ingest delay, and refresh delay.
- Monitor storage search latency, rejected requests, and shard/heap health.
- Cap concurrency, response sizes, and query deadlines.
- Do not arbitrarily index every attribute or high-cardinality data.
- Enforce tenant scoping and authorization across all search/get operations.
- Record query criteria and Trace IDs so investigations are repeatable by others.
- Verify default limits, pagination, and filter semantics against your Jaeger v2 release and storage backend.

## 19. Summary

Effective trace search starts with a short time range, specific service, and specific operation, then adds duration, status, or searchable attributes. Result limits keep responses and Query service/client load bounded, though they do not guarantee pagination or reveal total matching trace counts. When you already have a Trace ID, fetching directly by ID is usually better than running a wide search.

Actual filterability and cost depend on the Query API, index/mapping schema, and storage backend. Distinguish event time, ingest time, and search visibility; inspect sampling, retention, queues, and refresh delays when traces are missing. Narrowing queries, capping concurrency, and indexing only valuable attributes help Jaeger v2 serve investigations quickly without putting needless load on trace storage.
