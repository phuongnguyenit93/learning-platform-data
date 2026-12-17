# Finding Traces by Attributes and TraceQL with Tempo

When a user reports slow checkout, metrics dashboards may show p95 latency rising without indicating which requests are affected. Logs may show timeouts, yet you still need to know which span experienced the timeout, which service called which dependency, and where time was spent. A **distributed trace** connects the spans of a request across multiple services. With **Grafana Tempo**, operators can search for traces using **attributes** such as service, operation, HTTP status, environment, database system, duration, or span status; when visual filters are not expressive enough, **TraceQL** lets you write structured queries to locate the exact set of traces to investigate.

This lesson belongs to the **Trace Visualization** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches how to design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. This lesson focuses on **finding traces by attributes and TraceQL with Tempo**, understanding the difference between resource attributes, span attributes, and trace intrinsics, and reading search results in Grafana.

> **Principle:** TraceQL finds traces containing spans that satisfy the conditions; a trace typically comprises multiple spans across multiple services. **Attributes used for filtering must actually be recorded in the trace**, in the right scope and under the exact name. Empty search results do not by themselves prove a request never occurred: sampling, retention, ingestion delay, time range, tenant, or attribute mismatches can all prevent traces from appearing.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the structure of **trace, span, parent/child, resource attributes, span attributes, and intrinsic fields**.
2. Distinguish searching with the **Search form**, looking up by **Trace ID**, and querying with **TraceQL** in Grafana/Tempo.
3. Find traces by **service, operation, span name, HTTP status, status error, duration, environment, region, and custom attributes**.
4. Write TraceQL selectors with string, numeric, duration, boolean, and regex conditions matching real data.
5. Combine multiple conditions with AND/OR and understand how conditions apply to spansets.
6. Use **structural expressions** to find traces with relationships between frontend spans and backend spans.
7. Distinguish spans matching a condition from the complete trace opened in the trace viewer.
8. Use time range, query limits, and selective attributes to search traces efficiently.
9. Investigate missing traces caused by sampling, retention, tenant, attribute naming, or ingestion.
10. Link traces with logs and metrics via trace IDs, data links, and derived fields in Grafana.
11. Protect trace data and avoid putting sensitive information into attributes.
12. Verify queries using Explore, trace details, query inspector, and lab exercises.

## 2. Traces, Spans, and Distributed Structure

### 2.1. A Trace Is One Execution Across Multiple Components

A checkout request may pass through:

~~~text
Browser
  └── API Gateway
        └── checkout-service
              ├── inventory-service
              │     └── inventory database
              └── payment-service
                    └── payment provider
~~~

A **trace** groups spans belonging to the same processing journey. A trace has one **Trace ID** used to identify the entire trace. Each **span** has its own Span ID, start/end timestamps, operation name, status, kind, attributes, and relationship to its parent span.

### 2.2. Traces and Spans Differ

| Component | Meaning | Example |
|---|---|---|
| **Trace** | Entire journey of a distributed request/operation | Creating a checkout order |
| **Span** | One unit of work within a trace | HTTP POST /orders |
| **Parent span** | Span that calls or wraps another span | checkout calling inventory |
| **Child span** | Sub-work created within the parent's context | inventory querying database |
| **Trace ID** | Trace identifier | A unique ID string |
| **Span ID** | Span identifier | A distinct ID within the trace |
| **Resource** | Information about the entity emitting telemetry | service.name=checkout |
| **Span attributes** | Attributes of a specific operation | http.response.status_code=503 |

A trace may contain spans from multiple services. Filtering by service typically finds traces having **at least one matching span**; the trace viewer then lets you inspect the other related spans in the trace, depending on how the UI presents results.

### 2.3. Parent/Child and Timing

~~~text
Trace: checkout request
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736

checkout POST /orders       1.20s  [root]
  ├── inventory GET /stock  0.15s
  │     └── inventory DB   0.04s
  └── payment POST /charge 0.90s  [ERROR]
        └── payment DB     0.70s
~~~

If the root span lasts 1.20 seconds and the payment span lasts 0.90 seconds, most of the time may lie in the payment branch. However, you must inspect **span start/end, overlap, queueing, and concurrency**; do not sum the durations of all child spans to infer total latency because spans can run in parallel or be nested.

## 3. Attributes and Intrinsic Fields

TraceQL can filter on attributes stored in traces. Before writing a query, you need to know whether an attribute belongs to **resource**, **span**, or the **intrinsic** group provided by the tracing backend.

### 3.1. Resource Attributes

Resource attributes describe the entity emitting spans and are usually shared across spans from the same resource:

| Illustrative Attribute | Meaning |
|---|---|
| `resource.service.name` | Service name |
| `resource.service.namespace` | Logical namespace of the service |
| `resource.deployment.environment.name` | Deployment environment per matching schema |
| `resource.host.name` | Host emitting the span |
| `resource.k8s.namespace.name` | Kubernetes namespace |
| `resource.cloud.region` | Cloud region if instrumented |

Exact names depend on OpenTelemetry semantic conventions and the telemetry pipeline. Older systems may use different environment or deployment names. Inspect actual attributes in trace details before copying queries.

### 3.2. Span Attributes

Span attributes describe a specific operation:

| Illustrative Attribute | Meaning |
|---|---|
| `span.http.request.method` | HTTP method |
| `span.http.route` | Route template |
| `span.http.response.status_code` | HTTP response status |
| `span.db.system.name` | Database type per newer schema |
| `span.db.operation.name` | DB operation name if instrumented |
| `span.messaging.system` | Messaging system |
| `span.net.peer.name` | Target peer or endpoint |
| `span.error.type` | Error type if recorded by instrumentation |

Some legacy systems may use `http.method`, `http.status_code`, `db.system`, or custom names. TraceQL does not guess aliases; use the **exact key present in the trace**.

### 3.3. Intrinsic Fields

Tempo/TraceQL provides several intrinsic fields with general semantics without requiring applications to record them as custom attributes. Common fields include:

| Intrinsic | Meaning |
|---|---|
| `name` | Span name |
| `duration` | Span duration |
| `status` | Span status |
| `kind` | Span kind: server, client, internal, producer, consumer... |
| `trace:id` | Trace ID |
| `span:id` | Span ID |
| `parent:id` | Parent Span ID |
| `rootName` | Root span name |
| `rootServiceName` | Service of the root span |

Supported intrinsic names and sets may vary by Tempo version. Consult the corresponding TraceQL documentation and the query editor of your deployed instance.

### 3.4. Resource and Span Scopes Are Not Arbitrarily Interchangeable

A trace may contain spans from **checkout**, **inventory**, and **payment**. The resource attribute `service.name` answers which service emitted a span. The span attribute `http.response.status_code` answers what status that operation returned.

~~~traceql
{ resource.service.name = "checkout" }
~~~

Finds traces containing a span belonging to the checkout resource.

~~~traceql
{ span.http.response.status_code >= 500 }
~~~

Finds traces containing a span with an HTTP response status of 500 or higher, if this key exists in the data.

Do not use resource service name to assume every span in the trace ran on that service.

## 4. Three Ways to Find Traces in Grafana Tempo

| Search Method | When to Use | Characteristics |
|---|---|---|
| **Search form / Search builder** | Need quick filtering by service, operation, status, duration, tags | Select conditions via UI; good for beginners |
| **TraceQL editor** | Need AND/OR, regex, numeric conditions, or structural relationships | Expressive, precise, and savable in queries/panels |
| **Trace ID lookup** | Already have a Trace ID from logs, tickets, or request context | Opens the specific trace directly if still stored and authorized |

The Search form typically generates queries equivalent or close to TraceQL conditions. TraceQL is helpful when conditions are more complex than the fields provided by the Search builder.

### 4.1. Search Builder

1. Open **Explore** in Grafana.
2. Select the **Tempo** data source.
3. Choose **Search** mode or the corresponding search interface.
4. Choose service, span name/operation, duration, status, or attributes.
5. Select an appropriate time range.
6. Run the query.
7. Review the list of matching traces and open the trace to investigate.

Control names may vary across Grafana and Tempo data source plugin versions. Some versions show Search form and TraceQL in separate tabs; others arrange the query editor differently.

### 4.2. TraceQL Editor

The TraceQL editor lets you write queries directly:

~~~traceql
{ resource.service.name = "checkout" && status = error }
~~~

This condition finds traces having spans belonging to checkout with span status error, according to the version's TraceQL semantics.

### 4.3. Looking Up by Trace ID

When logs contain a trace ID, operators can use the **Trace ID** field or the corresponding trace lookup feature in Grafana/Tempo. Trace ID is an identifier key, not an attribute query.

If a trace has expired past retention, was dropped by sampling, is not yet ingested, or resides in a different tenant, an ID lookup may still return no results.

## 5. Basic TraceQL: Selectors and Conditions

A TraceQL query typically uses a **spanset selector** enclosed in curly braces:

~~~traceql
{ resource.service.name = "checkout" }
~~~

The selector describes the spans to find. Tempo returns traces with matching results so users can open and inspect them.

### 5.1. Finding by Service

~~~traceql
{ resource.service.name = "checkout" }
~~~

Use when you know which service is experiencing an issue.

### 5.2. Finding by Span Name

~~~traceql
{ name = "POST /orders" }
~~~

Span names depend on instrumentation. If a span name contains dynamic routes or a different name, the query must match real data.

### 5.3. Finding by Status

~~~traceql
{ status = error }
~~~

Finds spans with error status. This is the span status recorded by instrumentation; not every HTTP 4xx/5xx is mapped identically across all frameworks. Inspect actual span status.

### 5.4. Finding by Duration

~~~traceql
{ duration > 500ms }
~~~

Finds spans with duration greater than 500 milliseconds.

Use appropriate time units such as ms, s, m per your version's syntax. Do not enter a bare number assuming it means milliseconds; state the unit explicitly.

### 5.5. Finding by HTTP Status

~~~traceql
{ span.http.response.status_code >= 500 }
~~~

If the data uses older semantic conventions, the key might be `span.http.status_code`. Check trace details to choose the right name.

## 6. String, Numeric, and Regex Comparisons

TraceQL supports attribute comparisons according to data type. Attribute types matter: a status stored as a string may require a different comparison than a numeric status.

### 6.1. String Equality/Inequality

~~~traceql
{ resource.service.name = "payment" }
~~~

~~~traceql
{ span.http.request.method != "GET" }
~~~

Use when the attribute has a string type and the exact value is known.

### 6.2. Numeric Comparisons

~~~traceql
{ span.http.response.status_code >= 500 }
~~~

~~~traceql
{ span.retry.count > 2 }
~~~

The second example is only valid if instrumentation records `retry.count` as a numeric span attribute.

### 6.3. Regex

~~~traceql
{ name =~ "GET.*orders" }
~~~

Regex is helpful when operation names have multiple variants. Avoid overly broad regexes over large time ranges because the query may need to inspect many spans.

### 6.4. Missing Values and Data Types

An attribute might not be recorded on every span. Comparing against an absent attribute is not equivalent to an attribute with an empty string or zero value. If you need spans with/without an attribute, use the presence/absence operators supported by your TraceQL version and verify with sample data.

Do not assume every field in JSON logs automatically appears in span attributes. Only fields recorded into traces by instrumentation/exporters can be queried with TraceQL.

## 7. Combining Conditions with AND and OR

### 7.1. AND: Narrowing the Same Set of Spans

Example finding checkout spans with errors lasting longer than 500 ms:

~~~traceql
{
  resource.service.name = "checkout"
  && status = error
  && duration > 500ms
}
~~~

All conditions must be satisfied within the spanset filtered by the expression. This reduces results and focuses on traces with specific signals.

### 7.2. OR: Matching Multiple Cases

~~~traceql
{
  resource.service.name = "checkout"
  && (
    status = error
    || span.http.response.status_code >= 500
  )
}
~~~

The query finds checkout spans that have status error or HTTP response status 500 or higher.

### 7.3. Negation and Exclusion Conditions

~~~traceql
{
  resource.service.name = "checkout"
  && span.http.request.method != "GET"
}
~~~

Use exclusion conditions to drop unwanted groups. However, missing attributes can affect how negation conditions evaluate; verify missing-attribute semantics for your version and instrumentation before using in formal reports.

### 7.4. Writing Queries from Narrow to Broad

When results are too numerous:

1. Add `resource.service.name`.
2. Add status or operation.
3. Add a duration threshold.
4. Add environment/region/version if available.
5. Narrow the time range.
6. Open a sample trace and confirm each condition.

Do not start with an overly broad query across full trace retention without reason.

## 8. Finding Traces by Service, Environment, and Deployment

### 8.1. Service as a Starting Point

~~~traceql
{ resource.service.name = "checkout" }
~~~

Then you can expand with environment:

~~~traceql
{
  resource.service.name = "checkout"
  && resource.deployment.environment.name = "prod"
}
~~~

The environment attribute name depends on instrumentation. Some systems may use `deployment.environment` or another custom attribute. Check the span's resource attributes before using.

### 8.2. Finding by Version

~~~traceql
{
  resource.service.name = "checkout"
  && resource.service.version = "2026.12.08"
}
~~~

This is useful when a new deployment causes latency or errors to spike. Version must be recorded consistently on the spans' resource.

### 8.3. Finding by Region or Cluster

~~~traceql
{
  resource.service.name = "checkout"
  && resource.cloud.region = "ap-southeast-1"
}
~~~

You can substitute Kubernetes cluster/namespace or an instrumented custom region attribute.

### 8.4. One Trace Contains Multiple Services

When searching `resource.service.name = "checkout"`, results may include traces whose root span is at the gateway and child span is in checkout. Open the trace view to see the **entire span tree**, not only the span matching the selector. This is very useful for seeing upstream callers and downstream dependencies.

## 9. Finding by HTTP Operation and Response

### 9.1. HTTP 5xx

~~~traceql
{
  resource.service.name = "checkout"
  && span.http.response.status_code >= 500
}
~~~

Use when looking for traces containing an HTTP span returning 5xx.

### 9.2. Slow POST Requests

~~~traceql
{
  resource.service.name = "checkout"
  && span.http.request.method = "POST"
  && duration > 1s
}
~~~

### 9.3. A Specific Route

~~~traceql
{
  resource.service.name = "checkout"
  && span.http.route = "/orders"
  && span.http.request.method = "POST"
}
~~~

A stable route template is usually better than a raw URL containing order IDs or user IDs. If instrumentation only records span names instead of a route attribute, use the actual key present in the trace.

### 9.4. HTTP Status and Span Status Are Not Identical

- **HTTP response status code** is the HTTP protocol outcome.
- **Span status** is the telemetry status of the span.
- A framework might not mark every HTTP 4xx as a span error.
- A span may fail due to timeout/network without an HTTP response status.

During investigation, combine status code, span status, exception events, and duration rather than assuming one field covers every failure.

## 10. Finding by Database, Messaging, and Dependency

### 10.1. Database Spans

~~~traceql
{
  span.db.system.name = "postgresql"
  && duration > 200ms
}
~~~

Finds slow database operation spans, provided the attribute is instrumented and the field name is right.

You can add the service calling the DB:

~~~traceql
{
  resource.service.name = "checkout"
  && span.db.system.name = "postgresql"
  && duration > 200ms
}
~~~

### 10.2. Messaging Spans

~~~traceql
{
  span.messaging.system = "kafka"
  && duration > 500ms
}
~~~

Finds messaging-related spans. Attribute conventions can change across OpenTelemetry versions; inspect actual names before using.

### 10.3. Downstream Dependency

A trace may show checkout waiting on payment or inventory. Find client spans with the corresponding peer/target if recorded by instrumentation:

~~~traceql
{
  resource.service.name = "checkout"
  && span.net.peer.name = "payment"
  && duration > 300ms
}
~~~

If the dependency's service name is stored on the child span's resource instead of a peer attribute, use a structural expression to find the relationship between the two spans.

### 10.4. Protecting Sensitive Data

Do not search or display raw SQL statements, authorization headers, session tokens, emails, or payloads containing PII without appropriate purpose and authorization. Attributes should be designed under the principle of least data; trace search is not a reason to put secrets into telemetry.

## 11. Structural TraceQL: Finding Relationships Between Spans

One of TraceQL's strengths is querying trace structure, not just filtering individual attributes independently.

### 11.1. Finding Traces Where Frontend Calls Backend

~~~traceql
{ resource.service.name = "frontend" }
>>
{ resource.service.name = "backend" }
~~~

The structural operator `>>` indicates that the matching span on the right is a **descendant** of the matching span on the left within the same trace. It finds traces where a frontend branch leads to backend.

### 11.2. Finding Checkout Calling Payment with Errors

~~~traceql
{ resource.service.name = "checkout" }
>>
{
  resource.service.name = "payment"
  && status = error
}
~~~

This query finds traces where a checkout span is an ancestor of a failed payment span, according to the structural relationship recorded in the trace.

### 11.3. Finding a Slow Backend Under Gateway

~~~traceql
{ resource.service.name = "api-gateway" }
>>
{
  resource.service.name = "inventory"
  && duration > 500ms
}
~~~

Use to find traces where a slow inventory span sits underneath a gateway span. This helps when gateway latency spikes and it is not yet clear which dependency causes the slowdown.

### 11.4. Distinguishing Descendant from Direct Child

`>>` expresses a **descendant** relationship, not necessarily a direct child. A branch may traverse several intermediate spans. If the problem requires a direct parent/child relationship, use the appropriate structural operator supported by your TraceQL version and verify with a sample trace; do not read `>>` as "immediate child."

### 11.5. Traces Do Not Always Have Complete Relationships

If context propagation is broken, spans may not connect into a complete tree. A structural query returning no relationship might be caused by instrumentation, sampling, or propagation rather than services not calling each other.

## 12. Root Span and Root Service

Root attributes help find traces by the first operation or the service initiating the journey.

### 12.1. Finding Traces Starting at Frontend

~~~traceql
{ rootServiceName = "frontend" }
~~~

### 12.2. Finding Root Operation

~~~traceql
{ rootName = "POST /checkout" }
~~~

Root intrinsic names and support depend on the Tempo version. When the corresponding root intrinsic is unavailable in the query editor, filter by span name/resource attributes and verify in the trace viewer.

### 12.3. Root Service Differs from the Service with the Error Span

A trace may start at the API gateway, then checkout calls payment and payment fails. The `rootServiceName` intrinsic may be gateway while the error span belongs to payment. To investigate dependencies, filter by the failing span's service/attributes or use a structural query.

## 13. Finding a Trace by Trace ID

### 13.1. When Is Trace ID the Best Choice?

- A support ticket already recorded the trace ID.
- A log entry contains the trace ID.
- A metric exemplar links to the trace.
- A user reported a specific failed request.
- You need to open the exact trace instead of searching hundreds of similar traces.

### 13.2. Lookup Workflow

1. Copy the full Trace ID from logs or tickets.
2. Open Grafana **Explore** and select Tempo.
3. Use the **Trace ID** field or the data source/UI's look-up-by-ID feature.
4. Select the appropriate tenant and time range if prompted by the UI.
5. Open the trace and inspect the root span, child spans, status, duration, and attributes.
6. If not found, verify the ID was not truncated/altered, the trace is within retention, and your account has permission to read the tenant.

### 13.3. A Trace ID Is Not a Secret or Access Credential

Knowing a Trace ID only provides an identifier. Tempo/Grafana must still enforce authentication, tenant isolation, and authorization. Do not use Trace IDs as credentials, and do not share them publicly if traces carry sensitive metadata.

### 13.4. Without a Trace ID, Search by Attributes

When only the service, status, and timestamp are known, use the Search builder or TraceQL. Narrow the time range and attributes to reduce results, then open a matching trace to confirm the request/operation.

## 14. Finding Traces Step by Step in Grafana Explore

Menu names may vary by version, but the general workflow is as follows.

### 14.1. Select the Tempo Data Source

1. Open **Explore**.
2. Select the **Tempo** data source.
3. Choose query mode **Search** or **TraceQL**.
4. Choose a time range covering the incident time.
5. Ensure the organization/tenant context is right.

### 14.2. Using the Search Form

1. Select service `checkout`.
2. Select span name or operation if known.
3. Add status `error` or HTTP status >= 500 if that field is exposed in the UI.
4. Set a duration threshold if you only want slow spans.
5. Add attributes like environment/version/region if available.
6. Run the query and review results.
7. Open a trace to verify the conditions match your intent.

### 14.3. Switching to TraceQL

When structural queries or combined conditions are needed, open the TraceQL editor and enter:

~~~traceql
{
  resource.service.name = "checkout"
  && status = error
  && duration > 500ms
}
~~~

Run the query, review results, and open a trace. If a syntax error occurs, check attribute names, data types, braces, operators, and version support.

### 14.4. Reading Trace Details

When opening a trace:

- **Waterfall/timeline:** order and time intervals of spans.
- **Span list/tree:** parent/child relationships.
- **Attributes:** resource and span attributes.
- **Events:** exceptions or events attached to the span if instrumented.
- **Status:** span status.
- **Links:** relationships to other traces/spans if present.
- **Trace ID:** identifier for internal sharing or linking from logs.

Do not look only at the longest span; check which spans are on the critical path and whether they overlap with other spans.

## 15. Time Range, Sampling, and Retention

### 15.1. Time Range Bounds the Search Scope

A valid TraceQL query can still return no results if the dashboard is set to **Last 15 minutes** while the incident occurred 2 hours ago. Start with a reasonably wide window and narrow down by log/alert timestamps.

### 15.2. Ingestion Delay

A brand-new trace may not be immediately searchable due to ingestion, batching, block creation, or the backend query path. If the request just happened, retry after a delay appropriate for your system and check the telemetry pipeline.

### 15.3. Sampling

Head sampling or tail sampling may keep only a subset of traces. Depending on policy, successful traces and error traces may have different retention probabilities.

- Finding no trace does not prove a request never occurred.
- The proportion of traces with status error is not automatically the request error ratio.
- For accurate SLIs across all traffic, prefer fully instrumented metrics.
- Verify the sampling policy and sampling decision when analyzing missing traces.

### 15.4. Retention and Compaction

A trace past retention may no longer be found even though logs/metrics still exist. Tempo's retention may differ from Loki and Prometheus. When investigating older incidents, check each backend's retention period.

### 15.5. Timestamps and Clock Skew

Span timestamps come from different hosts/services. Clock skew can make the waterfall show unexpected ordering or timing. Check time synchronization and context propagation whenever a child span appears to start before its parent.

## 16. Optimizing TraceQL Queries

### 16.1. Start with Selective Attributes

A broad query:

~~~traceql
{ duration > 1ms }
~~~

can match huge numbers of spans. Add service and an appropriate time range:

~~~traceql
{
  resource.service.name = "checkout"
  && duration > 500ms
}
~~~

### 16.2. Prefer Resource/Service and Search-Friendly Attributes

Attributes configured by the backend for search/indexing or supported in the search path may perform better. Do not assume every custom attribute has the same cost or indexability. Check Tempo configuration and version documentation.

### 16.3. Avoid Overly Broad Regexes

~~~traceql
{ name =~ ".*" }
~~~

A regex matching nearly every span does not narrow the result set. Use regex when multiple specific operations are needed; if the exact value is known, use equality.

### 16.4. Narrow Time Range and Limit Results

- Set time range by alert/log timestamps.
- Add service/status/duration.
- Use appropriate UI/query result limits.
- Open sample traces to verify before expanding the search.
- Check query duration and backend resources if queries are slow.

### 16.5. Cardinality and Attribute Design

Do not turn every ID into an attribute used across every dashboard query. Trace ID and Span ID have high uniqueness, useful for specific lookups but unsuitable for grouping into thousands of series. Attributes should reflect service, operation, environment, version, and dependency with investigative value.

## 17. Linking Metrics, Logs, and Traces in Grafana

A trace is usually most useful when opened from a signal that already detected an anomaly.

~~~mermaid
flowchart TD
    P["Prometheus panel<br/>error ratio or p95 spike"] --> L["Loki Explore<br/>filter service/env/time"]
    L --> T["Tempo trace<br/>open by trace_id"]
    P --> E["Exemplar / data link<br/>if configured"]
    E --> T
    T --> D["Inspect span tree, duration,<br/>status, and attributes"]
    D --> R["Identify dependency or<br/>operation causing error/slowdown"]
~~~

### 17.1. From Logs to Traces via Trace ID

A JSON log may contain:

~~~json
{
  "service": "checkout",
  "level": "error",
  "message": "payment timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

The Grafana Loki data source can configure **derived fields/data links** to turn the trace ID into a link that opens Tempo. The configuration must match the instance's field name, data source UID, and URL/trace link.

### 17.2. From Metrics to Traces via Exemplars

Prometheus histograms can store exemplars tagged with a trace ID if instrumentation, exporters, and pipelines support it. When Grafana displays exemplar markers, users can open the linked trace to investigate a specific latency sample.

Exemplars are only sample links; not every observation has an exemplar and not every trace is retained.

### 17.3. From Traces Back to Logs

Some Grafana/Tempo configurations allow querying related logs based on trace ID or resource attributes. Trace-to-logs requires configuring the right data source, labels, and query mapping. Do not assume this works automatically if Loki and Tempo have not been linked.

### 17.4. Preserving Context

When switching between panels/Explore:
- Keep an appropriate time range.
- Pass service/environment/region if available.
- Use real trace IDs rather than fabricated ones.
- Confirm the right data source/tenant.
- Never pass secrets or PII in URLs.

## 18. Finding by Business Attributes and Custom Attributes

Not every incident is described by HTTP status. Instrumentation can record custom attributes for business events.

~~~traceql
{
  resource.service.name = "payment"
  && span.payment.provider = "bank-a"
  && span.payment.result = "declined"
}
~~~

Or find order-processing operations with a high retry count:

~~~traceql
{
  resource.service.name = "checkout"
  && span.retry.count >= 3
}
~~~

These keys are examples only. Verify:
- Is the field actually recorded?
- Does the value match the string/numeric/boolean type?
- Is the field on resource or span?
- Is it preserved across sampling/exporters?
- Is it sensitive or containing personal data?

### 18.1. Do Not Put Full Business Payloads into Attributes

Trace attributes should contain just enough data for analysis, not full copies of requests/responses. Avoid:
- Passwords, tokens, API keys.
- Authorization/Cookie headers.
- Emails, phone numbers, addresses, or unnecessary PII.
- Raw SQL containing user data.
- Sensitive request body content.

Use classification codes, general statuses, or pseudonymized identifiers when correlation is needed, in accordance with organizational data policy.

## 19. Multi-Tenancy and Trace Access Control

### 19.1. Trace IDs Do Not Cross Tenant Boundaries

In multi-tenant Tempo environments, tenant context must be set by a gateway/proxy or trusted authentication mechanism. Users must not be able to change a tenant ID in a dashboard variable to open traces belonging to another tenant.

### 19.2. Grafana and Tempo Permissions Are Related Layers

- Dashboard/folder permissions decide who can open dashboard content.
- Data source query permissions decide who can query the source per Grafana configuration.
- Tenant/backend policies decide which traces are returned.
- Explore and trace links must still respect permissions at request time.

Hiding a TraceQL panel or concealing trace IDs does not replace authorization.

### 19.3. Do Not Leak Unauthorized Metadata

Searching by service, environment, tenant, or custom attributes can expose service names and system activity if metadata endpoints are unrestricted. Check both search results and attribute viewing permissions, not only permission to open trace details.

## 20. No Data: Diagnose Before Concluding

| Symptom | Possible Cause | Check |
|---|---|---|
| No traces for service | Wrong service name or resource attribute | Open sample trace, inspect resource attributes |
| HTTP status filter has no results | Wrong old/new key or data type | Check span attributes and schema |
| Duration query does not match | Wrong unit or span duration differs from expectation | Inspect sample span duration |
| Trace ID lookup not found | Truncated ID, expired retention, sampling, or wrong tenant | Compare original ID, tenant, and timestamp |
| Search form has results but TraceQL does not | Query syntax, scope, or key mismatch | Compare generated query and attribute names |
| TraceQL returns too many results | Broad query, missing time range/filter | Add service, status, duration |
| Structural query finds nothing | Broken context propagation or wrong relationship | Open sample trace, inspect parent IDs |
| Trace missing spans | Sampling, instrumentation, or exporter | Check sampling and pipeline |
| Span status is unset | Instrumentation did not set status | Use appropriate status code/exception attributes |
| Recent traces missing | Ingestion/search delay | Check pipeline and retry |
| Old traces gone | Retention/compaction | Check retention policy |
| Cannot open link from Loki | Wrong derived field/trace data source UID | Check mapping and data source |
| Query rejected | RBAC/tenant/backend policy | Check granted permissions |
| Trace search slow | Wide time range or low-selectivity attributes | Narrow time and filters |

### 20.1. No Data Investigation Workflow

1. Verify the selected Tempo data source is right.
2. Verify tenant/organization context.
3. Widen the time range within retention limits.
4. Try the exact service name from a known trace.
5. Remove TraceQL conditions one by one to find which condition empties results.
6. Check resource/span attribute keys and data types.
7. Check ingestion, sampling, retention, and query errors.
8. If you have a trace ID from logs, use direct lookup.
9. Record the final query and verified cause.

Do not alter permissions or tenants to try reading data outside your authorized scope.

## 21. Lab Exercise A — Finding Checkout Traces with Errors

**Objective:** Find traces containing checkout spans with status error or HTTP status 5xx.

### 21.1. Preparation

1. Open Grafana Explore.
2. Select the lab's Tempo data source.
3. Pick a time range containing data.
4. Open a sample checkout trace and note resource service name, span status, and HTTP status attribute.

### 21.2. Query with TraceQL

~~~traceql
{
  resource.service.name = "checkout"
  && status = error
}
~~~

If span status is not recorded but HTTP status has data:

~~~traceql
{
  resource.service.name = "checkout"
  && span.http.response.status_code >= 500
}
~~~

If the lab schema uses `span.http.status_code`, adjust the key to match the recorded attribute.

### 21.3. Verify Results

- Open a trace.
- Locate the span matching the condition.
- Confirm service, operation, status, timestamp, and duration.
- Inspect parent/child spans to find related dependencies.
- Cross-check logs with the same trace ID if available.

**Pass criterion:** Explain why the trace was returned and point out the exact span satisfying the condition.

## 22. Lab Exercise B — Finding Traces with a Slow Dependency

**Objective:** Find traces where checkout calls payment and the payment span lasts longer than 500 ms.

~~~traceql
{ resource.service.name = "checkout" }
>>
{
  resource.service.name = "payment"
  && duration > 500ms
}
~~~

Steps:

1. Select a time range with lab traffic.
2. Run the query.
3. Open a resulting trace.
4. Verify the checkout span is an ancestor of the payment span.
5. Read the timeline and inspect child spans underneath payment.
6. Inspect span status, exception events, and database/network attributes.
7. Cross-check payment logs and metrics around the same time.

**Pass criterion:** Distinguish descendant from direct child and avoid mechanically summing overlapping span durations.

## 23. Lab Exercise C — Finding Traces from Logs and Checking Attribute Naming

### 23.1. Finding a Trace ID from Loki

~~~logql
{env="prod", service="checkout"} |= "payment timeout"
~~~

Open a log entry containing a trace ID. Copy the full ID.

### 23.2. Opening the Trace in Tempo

1. Return to Explore.
2. Select Tempo.
3. Use Trace ID lookup if supported by the data source UI.
4. Open the trace and inspect spans.
5. Record the actual names of service, HTTP status, environment, and duration attributes.

### 23.3. Building TraceQL from Real Attributes

Example after confirming keys:

~~~traceql
{
  resource.service.name = "checkout"
  && span.http.response.status_code >= 500
  && duration > 500ms
}
~~~

If the query returns no results, try removing conditions one at a time and check field types. Do not rename attributes based on guesses.

**Pass criterion:** Find the right trace from logs, confirm attribute keys, and run TraceQL against actual lab data.

## 24. Alerting and Metric Queries from Traces

TraceQL Search is useful for investigation and finding spans. When time-series metrics are needed, some Tempo versions support **TraceQL metrics** with aggregations over spansets. Exact capabilities depend on version, data source plugin, and backend configuration.

Illustrative example of a TraceQL metrics query:

~~~traceql
{
  resource.service.name = "checkout"
  && status = error
}
| rate()
~~~

This example must be verified in the TraceQL metrics editor of your deployed version. It represents the rate of spans matching the condition, which is not automatically the request error ratio if a single request has multiple spans.

### 24.1. Trace Search and Alerting Are Different

- Search queries find specific traces for investigation.
- TraceQL metrics can aggregate spans into metrics when supported.
- Alert rules have separate evaluation intervals, pending periods, No Data/Error policies, and notifications.
- A trace search panel does not automatically fire alerts just because an error trace appears.

For SLIs/SLOs across all traffic, prefer fully instrumented metrics. Traces may be sampled, so exercise caution when treating trace counts as total request counts.

### 24.2. Do Not Confuse Span Count with Request Count

One trace can contain dozens of spans. If a query counts spans with status error, a single request may contribute more than one span. Only use that metric as a request error ratio if a proper conversion is defined and proven.

## 25. Checklist Before Saving Queries/Dashboards

- [ ] I identified the right service, environment, and tenant.
- [ ] I distinguish trace, span, parent, and child.
- [ ] I know whether an attribute is in resource or span scope.
- [ ] I verified actual attribute names in trace details.
- [ ] I distinguish intrinsic fields from custom attributes.
- [ ] I used proper string/numeric/boolean data types and duration units.
- [ ] I chose the right tool among Search form, TraceQL editor, or Trace ID lookup.
- [ ] I narrowed the time range before running broad queries.
- [ ] I understand AND/OR and spanset conditions.
- [ ] I understand `>>` means descendant, not necessarily direct child.
- [ ] I verified matching spans in the trace viewer.
- [ ] I checked that status code and span status are not identical.
- [ ] I accounted for sampling, retention, and ingestion delay.
- [ ] I do not treat No data as proof a request never happened.
- [ ] I avoided overly broad regexes and high-cardinality queries.
- [ ] I did not put secrets, tokens, or PII into attributes.
- [ ] I verified trace ID links from Loki/Prometheus exemplars.
- [ ] I checked data source UID, tenant, and access permissions.
- [ ] I do not treat span count as request count.
- [ ] I verified TraceQL metrics/alerting for my version before using them.
- [ ] I saved the dashboard and reopened it to check queries, time range, and links.

## 26. Self-Check Questions

**Question 1.** How do traces and spans differ?

**Question 2.** How does `resource.service.name` differ from `span.http.response.status_code`?

**Question 3.** Does `{ resource.service.name = "checkout" }` mean every span in the trace belongs to checkout?

**Question 4.** When should you use Search form, TraceQL editor, and Trace ID lookup?

**Question 5.** Does `duration > 500ms` filter trace duration or span duration?

**Question 6.** Why can't `status = error` replace all HTTP 5xx filters?

**Question 7.** What relationship does the `>>` operator express?

**Question 8.** TraceQL finds no traces. Can you conclude the request never occurred?

**Question 9.** Does knowing a Trace ID automatically grant permission to read the trace?

**Question 10.** Why shouldn't trace count be used as request error ratio without verifying sampling and spans per request?

**Question 11.** If Search form returns results but TraceQL does not, what should you check first?

**Question 12.** Why must you inspect resource/span attribute names instead of assuming OTel keys are always identical?

### Suggested Answers

1. A trace is the entire distributed journey; a span is one operation within the trace.
2. Resource attributes describe the entity emitting telemetry; span attributes describe a specific operation.
3. No. It finds traces having a span belonging to the checkout resource; a trace can contain spans from multiple services.
4. Search form for visual filtering; TraceQL for complex/structural conditions; Trace ID lookup when you already have the ID.
5. Duration of spans in the queried spanset, not total duration of the entire trace by default.
6. Span status and HTTP status are separate concepts; frameworks map them differently and some errors have no response code.
7. Descendant relationship within the same trace.
8. No. Sampling, retention, ingestion, time range, tenant, and attributes can affect results.
9. No. Authentication/authorization and tenant policies still apply.
10. One trace has multiple spans and traces can be sampled; count does not represent all requests.
11. Attribute key/scope, data type, syntax, time range, and query builder semantics.
12. Semantic conventions and instrumentation can differ across versions; verify against real data.

## 27. Key Takeaways

Finding traces effectively in Grafana Tempo starts with understanding **trace structure and attribute scope**. Use resource attributes to identify service/environment/deployment, span attributes to filter HTTP/database/messaging operations, and intrinsic fields like name, duration, status, or kind to locate the right operations. **Search form** is convenient for basic filters; **TraceQL** expresses combined conditions and descendant relationships; **Trace ID lookup** opens a trace directly when you have its identifier.

When a query returns no results, check time range, tenant, attribute names/types, sampling, retention, and ingestion before concluding. When opening a trace, read the span tree, timeline, status, events, and attributes to pinpoint which dependency actually caused errors/slowness. Connecting Tempo with Loki and Prometheus lets you pivot from aggregate signals to specific requests, yet **a Trace ID does not grant access permissions and trace count is not automatically request count**. Use structured data, proper access controls, and queries verified on your actual version to keep investigations evidence-based.
