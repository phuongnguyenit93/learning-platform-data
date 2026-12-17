# Searching by Attributes or Tags and Checking Backend Indexability

Jaeger lets you search for traces by service, operation, time range, duration, and attributes attached to spans. When using OpenTelemetry, Resource attributes and span attributes are displayed in trace details; in Jaeger's search model, they are commonly referred to by the historical term **tags**. However, an attribute appearing when you open a trace does not mean the backend has necessarily indexed that attribute for searching.

The ability to search by tag depends on the storage backend, schema or mapping, index configuration, and how Jaeger Query translates filters into storage queries. Therefore, when a trace is not found using an attribute, you need to distinguish three situations: the trace was not collected or stored, the trace was stored but the attribute is not indexed, or the query used the wrong attribute name/value.

## 1. What criteria can you search traces by?

In the Jaeger UI, queries typically begin by selecting a service, operation, and time range. You can narrow results using duration and tags:

| Filter | Purpose | Example |
| --- | --- | --- |
| Service | Select the service emitting spans | **checkout** |
| Operation | Select the action within the service | **POST /checkout** |
| Lookback / time range | Restrict the search time window | Last 15 minutes |
| Min duration | Find only traces with duration at or above the threshold | **500ms** |
| Max duration | Exclude traces longer than the threshold | **5s** |
| Tags / attributes | Filter by key-value pairs | **http.response.status_code=500** |

Service and operation help narrow down the trace set before applying tag filters. For example, to investigate payment errors, select service **checkout**, operation **POST /checkout**, the incident time window, and tag **error.type** or HTTP status code if instrumentation recorded those attributes.

Tag filters generally use key-and-value matching. Do not assume the tag search box behaves like full-text search or supports wildcards/substrings. Use the exact stored attribute name and value; if the backend or UI supports advanced operators, check the documentation for your running version.

## 2. Distinguishing Resource attributes and span attributes

OpenTelemetry attaches metadata at different scopes:

- **Resource attributes** describe the service or instance emitting telemetry, for example **service.name**, **service.namespace**, **service.version**, and **deployment.environment.name**.
- **Span attributes** describe a specific operation, for example **http.request.method**, **http.response.status_code**, **db.system.name**, or **messaging.destination.name**.
- **Events** record timestamps inside a span. Event attributes are not necessarily queried the same way as span tags.

Jaeger displays Resource and span attributes in span details. The traditional Jaeger data model calls these key/value pairs tags; when transitioning from Jaeger v1 to Jaeger v2, you may encounter both terms across the UI, APIs, and documentation.

Example trace from the checkout service:

~~~text
Resource:
  service.name = checkout
  service.namespace = commerce
  service.version = 2.4.1
  deployment.environment.name = production

Span: POST /checkout
  http.request.method = POST
  http.response.status_code = 500
  error.type = InventoryTimeout

Event: exception
  exception.type = TimeoutError
  exception.message = inventory request timed out
~~~

**service.name** selects the service; **http.response.status_code** and **error.type** describe the span's outcome. **exception.message** belongs to an event and may contain variable or sensitive content, so you should not index it by default or rely on it as a search criterion.

## 3. Creating attributes useful for searching

An attribute useful for searching needs a stable name, consistent data type, and operationally meaningful values. Prefer OpenTelemetry semantic conventions instead of inventing multiple different names for the same concept.

Examples:

| Investigation goal | Recommended attribute | Example value |
| --- | --- | --- |
| Find failed HTTP requests | **http.response.status_code** | **500** |
| Find operations with errors | **error.type** | **TimeoutError** |
| Distinguish HTTP methods | **http.request.method** | **POST** |
| Find database operations | **db.system.name** | **postgresql** |
| Find messages by topic/queue | **messaging.destination.name** | **orders** |
| Separate environments | **deployment.environment.name** | **production** |
| Separate service versions | **service.version** | **2.4.1** |

Do not create a new key for each value, such as **http_500**, **http_404**, or **db_postgresql**. Keep a stably named key and assign different values per span. This keeps queries consistent and reduces the number of fields the backend must manage.

Data types must also be consistent. If one service sends **http.response.status_code** as an integer while another sends the string **500**, the backend may normalize or index them differently depending on the schema. Use the right type per semantic conventions and inspect the actually exported data.

## 4. Displayed tags are not guaranteed to be searchable

This is the most important point when checking indexability. A stored span can hold many attributes, and Jaeger can display them when retrieving the trace by ID. However, searching by tag usually requires the backend to maintain a separate index structure to map key/value pairs to matching trace IDs.

Overview of the flow:

~~~text
Application creates spans and attributes
             |
             v
         OTLP receiver
             |
             v
     Jaeger v2 pipeline
             |
             v
       Storage exporter
             |
             v
     Backend stores trace
        |          |
        |          +--> Stores span content and attributes
        |
        +--> Creates/updates index for searching
                         |
                         v
                 Jaeger Query API
                         |
                         v
                      Jaeger UI
~~~

Storing trace content and indexing for search are related but non-identical tasks. A backend may store the full span yet index only certain fields. It is also possible that the backend has an index, but the index was not created with the right schema, has not refreshed yet, or the query service points to a different storage backend.

Distinguish between:

- **Trace retrieval:** fetching a trace given a known **trace_id**. This is typically a direct read path by trace identifier.
- **Trace search:** finding traces matching service, operation, time, duration, or tag criteria. This path depends on indexes and backend querying capabilities.
- **Span detail:** viewing attributes and events of a span after the trace is loaded. Being able to read details does not prove a tag filter can find that trace.

If looking up by trace ID succeeds while searching by tag yields no results, inspect indexability, key names, value types, and search configuration before concluding the trace was lost.

## 5. Role of the storage backend

Jaeger v2 uses storage extensions and storage exporters to decouple the pipeline from the trace storage backend. The query extension reads data from the configured backend. Specific search capabilities and indexing behavior depend on the backend implementation and deployed version.

When evaluating a backend, determine:

1. Does the backend support searching traces by tag, or only retrieval by trace ID and basic fields?
2. Which tag groups are indexed: span tags, process/resource tags, or both?
3. Are indexes created automatically, or is a separate schema/index setup step required?
4. Is there a configuration to selectively choose which tags are indexed?
5. Are matching rules exact, type-sensitive, or do they support other operators?
6. Do retention and index deletion affect searching over specific time ranges?

Elasticsearch and OpenSearch commonly use indexes/mappings to serve queries by service, operation, and tag. Inspect index templates, active mappings, aliases, and the Jaeger account's read/write permissions. A field appearing in a document is not sufficient proof that tag queries use the right mapping.

Other backends may use tables or custom index structures. Do not apply Elasticsearch mapping checks to Cassandra or a different storage plugin. Read the running storage configuration and documentation for your exact backend/version before changing schemas.

Kafka can act as a transport or buffering layer for spans between collectors and ingesters, but a Kafka topic itself does not replace a queryable trace storage backend. Jaeger Query still requires a storage backend capable of reading traces and executing the queries the UI requests.

## 6. Checking indexability with Elasticsearch or OpenSearch

For Elasticsearch/OpenSearch-based backends, verify from the Jaeger configuration down to the actual index:

1. Identify the storage extension used by collector/ingester and query. Confirm they point to the same backend cluster and index naming convention.
2. Identify the index or alias holding traces for the target environment and time range.
3. Inspect the index template and mapping to see how tag fields are stored—whether they are searchable or display-only.
4. Confirm indexes were created using a schema compatible with the current Jaeger version.
5. Check the Jaeger account's permissions: writing spans, creating/updating indexes if needed, and reading data during queries.
6. Send a test span with a stable tag key, wait for the exporter to finish writing, then query by that exact key/value pair.

Index names and mapping structures may vary by Jaeger version, backend setup, and upgrade path. Do not manually create fields or alter production mappings based on outdated examples. Use the index templates and schema guides for your exact Jaeger/backend version, and test in staging first.

If the backend uses dynamic mapping, writing the same key with incompatible data types can cause mapping conflicts or inconsistent query behavior. Keep key names and data types consistent across services. When modifying schemas, plan for old indexes, new indexes, and historical data.

## 7. Checking indexability with other backends

There is no single universal check command for every storage system. For table-based backends or storage plugins, inspect the corresponding components:

- Schema storing spans and tags.
- Tables/indexes mapping tag keys/values to trace IDs.
- Service and operation indexes.
- Mechanism updating indexes when spans are written.
- TTL or retention for both trace data and indexes.
- Access permissions required by the query service.

Some backends require schemas to be created or upgraded before Jaeger writes data. If tag index tables are missing, outdated, or uninitialized, traces may exist while tag search fails. Avoid running migrations or schema changes directly in production without verifying compatibility and having a rollback plan.

If using a custom storage plugin, inspect the trace-finding implementation and the query contract invoked by Jaeger Query. A plugin supporting trace write/read does not automatically prove it supports every tag filter. Verify actual capabilities with a test case having known expected results.

## 8. Testing a tag under controlled conditions

A small test helps isolate instrumentation bugs from indexing bugs:

1. Pick a test service and a short time window.
2. Create a span with **service.name=trace-search-lab**.
3. Attach an attribute with a fixed value, e.g., **search.test.case=jaeger-index-check**.
4. Export the span over OTLP and confirm the exporter/receiver accepted the data.
5. Grab the trace ID from test logs or the application response.
6. Look up directly by trace ID to verify the trace was stored.
7. Open the span and verify **search.test.case** displays the expected value.
8. Use the Jaeger UI to search by tag **search.test.case=jaeger-index-check**.
9. Compare results and record the backend, index/schema, write timestamp, and search timestamp.

Results can be interpreted as follows:

| Trace ID lookup | Tag filter | Initial interpretation |
| --- | --- | --- |
| Succeeds | Succeeds | Data and tag search path work for the test case |
| Succeeds | No results | Check indexes, tag name/type, and backend tag query support |
| Fails | No results | Check exporter, receiver, storage, retention, and trace ID |
| Succeeds | Returns result but misses other traces | Check inconsistent tags, sampling, filters, and time range |

A newly written trace may not appear in search results immediately due to write latency or index refresh delays. Wait according to the backend's characteristics and retry. Do not poll too rapidly or add load to storage while the backend is recovering.

## 9. Cardinality, index size, and sensitive data

Indexing every attribute can substantially increase storage size and query cost. High-cardinality values that change nearly per request are usually unsuitable for broad indexing.

Examples:

| Attribute | Characteristic | Recommendation |
| --- | --- | --- |
| **service.name** | Low and stable number of values | Suitable for searching |
| **deployment.environment.name** | Small set of values | Suitable for searching |
| **http.response.status_code** | Finite set of values | Often useful for investigations |
| **db.system.name** | Low number of values | Useful for categorizing dependencies |
| **user.id** | May have millions of values | Index only with clear requirements and data controls |
| **request.id** or **order.id** | Nearly unique per request | Consider querying via log correlation or trace ID; avoid broad indexing unless necessary |
| **exception.message** | Long and variable | Do not use as a general search tag |

Keep attributes needed for diagnostics even if the backend does not index them; analysts can still read them after finding a trace by service, time, or trace ID. If the backend supports selective tag indexing configuration, enable indexing only for keys with real query demand.

Do not index secrets, tokens, session cookies, email addresses, or personal data. Trace data may be retained long-term and accessed by many operations teams. Filter or mask sensitive data before exporting telemetry rather than relying on omitting indexes as a substitute for access control.

## 10. Using tag filters in Jaeger UI and Query API

In the Jaeger UI:

1. Select the right service.
2. Select an operation if you need to narrow the action.
3. Set lookback or a time range matching when the incident occurred.
4. Enter tag key/value pairs using the format shown in the interface.
5. Add duration criteria if searching for slow traces.
6. Open a result and inspect span attributes to confirm search criteria match expected data.

The Jaeger Query API can be used to test independently of the UI. The example below demonstrates querying traces by service and a tag on the Query API:

~~~bash
curl --get \
  --data-urlencode 'service=checkout' \
  --data-urlencode 'tags={"http.response.status_code":"500"}' \
  --data-urlencode 'lookback=1h' \
  --data-urlencode 'limit=20' \
  'http://localhost:16686/api/traces'
~~~

The API accepts tag filters as a URL-encoded JSON object. The example above searches service **checkout** with tag **http.response.status_code** equal to the string value **500** over a 1-hour lookback. Endpoints, parameters, and value interpretation should be checked against the Query API of your running Jaeger version; do not assume every UI or backend version supports the exact same filter set.

If the UI and Query API return different results, confirm both access the same query service, time range, and storage configuration. The Query API is useful for separating UI issues from backend query issues.

## 11. Troubleshooting when tag search yields no results

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Can open trace by ID, but tag search misses it | Tag not indexed or backend does not support that filter | Check schema/index and backend tag query support |
| Service search works, but operation search fails | Operation name differs from selected value or operation index issue | Open a span, verify operation name and corresponding index |
| Tag key exists in span, yet filter does not match | Typo, legacy/different semantic convention name, or type mismatch | Copy exact key/value from span details and verify data type |
| Only some services are found | Services emit attributes with inconsistent names or types | Standardize instrumentation and semantic conventions |
| New trace is not found yet | Index not updated yet or pipeline still buffering | Check batch/exporter, wait for backend refresh delay, and retry |
| Old trace cannot be found | Data or index expired past retention | Check TTL, lifecycle policies, and query time range |
| Query API returns backend error | Query service cannot reach storage or lacks permissions | Check storage endpoint, credentials, TLS, and query logs |
| Search is slow when adding tags | Oversized index, high cardinality, or query not using proper index | Inspect mappings/query plans, cardinality, and storage load |
| Some tags disappear after Collector | Processor strips or modifies attributes before export | Inspect pipeline processors and post-processed data |
| Error traces missing despite instrumentation setting ERROR | Head sampling dropped traces or pipeline filter removed them | Check sampler, sampled flag, and filter processor |

When diagnosing, proceed in order from source to query destination:

1. Confirm the application creates spans and attaches the right attributes.
2. Confirm the sampler did not drop the trace and the exporter sent OTLP successfully.
3. Check whether receivers and processors accepted or dropped spans/tags.
4. Confirm the storage exporter wrote to the expected backend.
5. Use the trace ID to verify the trace was stored.
6. Inspect the index and execute a tag search.
7. Verify the Query API and UI use the same backend, time range, and filters.

This sequence pinpoints the boundary causing the failure instead of changing mappings or sampling without evidence.

## 12. Hands-on exercise

Create a checkout application emitting traces with these attributes:

- Resource: **service.name=checkout**, **deployment.environment.name=staging**.
- Span: **http.request.method=POST**, **http.response.status_code=500**, **error.type=InventoryTimeout**.
- Another span: **db.system.name=postgresql**.

Send traces via OTLP to Jaeger v2. Search by service and time, then test each tag filter individually. Open a trace by ID and note which attributes appear in span details. Compare with tag search results to identify which attributes are actually indexed by the backend.

Next, add a test attribute with a fixed value such as **search.test.case=jaeger-index-check**. Test both trace ID lookup and tag query. If using Elasticsearch/OpenSearch, inspect the index template and mapping of the index holding the trace. If using another backend, locate the corresponding schema or tag index. Retry after index refresh and record the delay.

Finally, add a high-cardinality attribute like **request.id** in a test environment. Compare size and performance when indexed versus merely storing the attribute inside spans. Do not include personal data or secrets in the test.

Learners complete the exercise when they can explain the difference between trace retrieval and trace search, distinguish Resource/span attributes from tags in the Jaeger model, verify whether a backend indexes a given key, and isolate failures when tag filters return no results.

## 13. References

- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): sending OTLP traces and using the Jaeger UI.
- [Jaeger v2.23 – Storage](https://www.jaegertracing.io/docs/2.23/storage/): storage backend configuration and querying capabilities.
- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): Query API and how to search traces.
- [OpenTelemetry – Resource semantic conventions](https://opentelemetry.io/docs/specs/semconv/resource/): Resource attributes for identifying services and environments.
- [OpenTelemetry – General attributes](https://opentelemetry.io/docs/specs/semconv/general/attributes/): general attribute conventions.
- [OpenTelemetry – Recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/): attributes and conventions for recording errors on spans.
