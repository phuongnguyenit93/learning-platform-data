# Trace, Span, Parent Span, Service, Resource, and Operation

A checkout request may pass through a web server, check inventory, call payment, and write to a database. A latency chart shows how slow the request is, but does not by itself indicate which step took the time. Tracing represents operations along with the relationships between them to help answer that question.

In Datadog APM, the concepts of trace, span, parent span, service, resource, and operation form the model for reading execution paths. They are related but not interchangeable: service identifies the application component, operation describes the type of operation, and resource distinguishes specific work within that type.

This lesson uses a synthetic checkout system to explain the concepts and the limits of tracing evidence. The operation names, resources, and fields in the examples are illustrative; actual values depend on the library, framework, and how instrumentation is configured.

## 1. Overview of the Six Concepts

| Concept | Core Meaning | Illustrative Example |
| --- | --- | --- |
| Trace | The set of spans related to one tracked unit of work | A checkout execution passing through multiple services |
| Span | An operation with a start time, duration, and context | Request handling, payment call, database query |
| Parent span | A span that has a parent relationship to the span under inspection | The checkout handling span is the parent of the cart validation operation |
| Service | Application or component identity according to the instrumentation model | `checkout-api`, `inventory-api` |
| Operation | The type of operation a span represents | HTTP handling, HTTP client call, SQL query |
| Resource | Specific work identity within the context of an operation | `POST /checkout`, a normalized query |

You can read a span with the sentence:

> Which service performed which type of operation, for which resource, for how long, and in the context of which unit of work?

This is a model for reading data, not a rule forcing every framework to emit the same field names or the same value conventions.

## 2. Trace: A Unit of Work Tracked Across Operations

A trace groups spans connected by tracing context. It may stay within a single process or span multiple services.

```mermaid
flowchart LR
    F[Frontend handles request] --> C[Checkout API]
    C --> I[Inventory API]
    C --> P[Payment dependency]
    C --> D[Database]
```

The diagram depicts the connection paths; it does not fully represent timing or every actual span.

### 2.1. A trace does not have to be a single user action

Tracing can track an HTTP request, a background job, message processing, or a separately instrumented unit of work. A single user button click can generate multiple requests and multiple traces, depending on the observability model.

Do not assume a single trace represents an entire user journey or contains every piece of work triggered by that journey. You need to know where instrumentation starts and ends.

### 2.2. Trace ID identifies the trace

Spans connected within a trace use the context that identifies that trace. A trace ID is different from a transaction identifier or an application-generated request ID, unless the system is explicitly designed to correlate them.

An order ID is useful for business logic, but it does not automatically become a trace ID. Do not copy arbitrary IDs into tracing fields just to fabricate an apparently valid link.

### 2.3. A displayed trace may be incomplete

Spans may be missing because:

- A library or business logic segment is not instrumented.
- Context was not propagated across a boundary.
- Data was sampled, dropped, or not retained according to policy.
- A collection pipeline encountered an error.
- The user lacks permissions or is filtering the wrong scope.

What is visible is observable evidence, not automatically a complete record of all system activity.

## 3. Span: The Unit of Operation in a Trace

A span typically has:

```text
Trace identity
Span identity
Parent relationship when present
Start time and duration
Service, operation, and resource per the source model
Attributes, error status, and additional context
```

This is a conceptual structure, not a Datadog API payload to send verbatim.

### 3.1. A span may include wait time

A 500 ms HTTP call span does not mean the CPU worked for 500 ms. The time may include waiting for a connection, waiting for a response, reading data, or other steps depending on instrumentation scope.

Similarly, an outer request-handling span may include the duration of child spans. Duration is wall-clock time elapsed within the measured boundary, not automatically CPU resource consumption.

### 3.2. Level of detail depends on instrumentation

A `process_checkout` span lasting two seconds can be useful, yet not tell you whether the time inside was spent on CPU, locks, queueing, or I/O. Child spans or other signals may be needed to distinguish them.

Do not create a span for every line of code just to increase span count. Choose meaningful boundaries such as business operations, dependency calls, or processing sections needed for diagnostics.

### 3.3. A span is not a log

A span describes an operation in terms of timing and relationships. A log records an event or detailed message at a point in time. They can be linked via trace/span context when configured appropriately.

A long span may have no logs; a log may exist outside any trace. Do not use log line count as span count or vice versa.

## 4. Parent Span and the Relationship Tree

Consider the illustrative tree:

```text
Frontend: handle checkout
└─ Frontend: call checkout-api
   └─ Checkout API: receive request
      ├─ Validate cart
      ├─ Call inventory-api
      │  └─ Inventory API: receive request
      │     └─ Read inventory from database
      ├─ Call payment dependency
      └─ Save order
```

Each level represents an execution relationship recorded by instrumentation. A parent is a span, not a service name.

### 4.1. Parent span ID is different from trace ID

A span has its own span ID and may have a parent span ID pointing to its parent span. Spans in the same trace share a trace identity, not a single shared span ID.

Assigning every child span the same ID as its parent breaks the model. Let the tracer generate and propagate identifiers through supported mechanisms.

### 4.2. Root span of the entire trace

The root span is the span without a parent in the corresponding trace model. In the example, the starting point may be the request at the frontend.

However, the trace being viewed may be missing part of its source data or have display limits. A span that appears at the top of the available data does not necessarily prove it is the starting point of the entire actual work.

### 4.3. Local root within a service/process

The checkout request-receiving span may be the starting point observed at checkout, while still having a parent from the frontend call.

Distinguishing the local root from the global trace root helps avoid miscounting. If you want to measure incoming requests to checkout, selecting only the global root may miss them because the global root belongs to the frontend.

### 4.4. Parent does not mean same service

Relationships can cross services or processes. A parent span in the frontend can lead to a span in checkout via context propagation.

Conversely, many spans share the same service while belonging to different traces or units of work. Having the same service name does not automatically create a parent-child relationship.

## 5. Context Propagation Across Boundaries

To connect a distributed trace, the caller and receiver must exchange tracing context according to a supported protocol/library.

```text
Caller span
  → inject context into transport medium
  → send request/message
  → receiver extracts context
  → create span with appropriate relationship
```

HTTP headers, RPC metadata, or message attributes are media that may participate depending on the system. Do not invent header names or ID formats by intuition.

### 5.1. Lost context creates disconnected traces

If checkout receives a request but fails to extract context, it may start a different trace according to the tracer mechanism. Both services still have spans, but the link is lost.

Renaming them to the same service name does not fix the relationship. You must inspect propagation, gateways/proxies, libraries, and receiver-side mechanisms.

### 5.2. Context in asynchronous processing

Thread pools, coroutines, or background tasks may require an appropriate context-passing mechanism. A global variable holding the trace ID of the most recent request is not a safe way to correlate concurrent work.

If context is reused improperly, logs/spans can be associated with a different request. Therefore, seeing an ID present is not enough; check whether the operation and timing make sense.

### 5.3. Messages and long-lived tasks

A message may be processed after the sending request has already finished. Timing relationships do not necessarily nest neatly like a synchronous call tree.

Parenting or span links can be used depending on semantics and instrumentation support. Do not assume every asynchronous relationship must stretch the root span until all downstream work completes.

## 6. Service: Application Identity in Tracing Data

Service should reflect operationally meaningful application/component boundaries, such as:

```text
frontend
checkout-api
inventory-api
```

A service can have multiple instances, hosts, Pods, and versions. Replacing instances should not cause the service name to change continuously.

### 6.1. Service is different from hostname or container ID

Hosts and containers identify where execution happened at a point in time. Service identifies the application logic that operators want to track across deployments.

A span can have service `checkout-api` and separate container metadata. There is no need to put the container ID into the service name to distinguish two instances.

### 6.2. Service, env, and version complement each other

For example:

```text
service:checkout-api
env:lab
version:lab-v1
```

Datadog uses these dimensions in Unified Service Tagging to support correlation. How they are supplied depends on the library and deployment.

Keep service names consistent where meaningful; use `env` to distinguish lab/prod and `version` to identify the release. Do not merge every service in a trace into one name just to make the path look uniform.

### 6.3. Dependency-side service names must be read according to instrumentation

Calls to a database or external service may be assigned a service name and peer/dependency attributes according to how the library, schema, and configuration support them.

Do not infer that a database host has an Agent or tracer installed solely because a client span recorded a call to it. A client span can be generated entirely inside the calling process.

## 7. Operation: The Span's Operation Type

Operation helps group spans of the same kind of work. Some Datadog views use span name/operation name to represent this dimension according to the instrumentation model.

Conceptual examples:

```text
HTTP server request
HTTP client request
Database query
Background task execution
```

Specific values may be names generated by the library/framework. Not every tracer is required to use the exact illustrative strings above.

### 7.1. Operation should be stable by type of work

If the operation changes per user ID or full URL, the data will have a huge number of operation names and become hard to compare.

Per-execution details belong in appropriate attributes according to data policy, rather than creating a new operation identity for every request.

### 7.2. Operation is not always an HTTP method

An HTTP operation may encompass multiple methods or resources depending on instrumentation. A custom operation may also be non-HTTP work.

Read the operation together with service and resource to understand what it represents, rather than treating a single label as a complete description.

## 8. Resource: Specific Work Within an Operation Type

Resource helps distinguish targets or execution paths within the same operation. For HTTP, resource typically relates to the method and normalized route according to the supported library.

Examples:

```text
Operation: framework HTTP handler type
Resource: POST /checkout

Operation: same HTTP handler type
Resource: GET /orders/{order_id}
```

These are two logical operation resources, not cloud resources such as a VM or bucket.

### 8.1. Route normalization

URLs such as:

```text
GET /orders/1001
GET /orders/1002
GET /orders/1003
```

usually need a route group like `GET /orders/{order_id}` if the goal is to compare endpoint behavior. Keeping every individual ID in the resource can increase cardinality and obscure per-route statistics.

A normalized route should be recognized from the framework or an appropriate configuration. Do not replace all URL segments with broad regexes that merge semantically different endpoints without verification.

### 8.2. Database resources

Database client spans may represent resources using queries or a normalized form depending on instrumentation. You need to understand what is collected and the source's obfuscation/normalization capabilities.

Do not include passwords, tokens, or personal data in resource names. Queries containing literals may require separate controls per data policy and library capabilities.

### 8.3. Resource is not by itself a complete business unit

`POST /checkout` can produce multiple business outcomes or multiple asynchronous steps. Resource identifies the operation; it does not by itself define "order paid successfully."

If business outcomes are needed, use attributes or signals with an appropriate contract and understand where the data is emitted.

## 9. Reading Service–Operation–Resource Together

A conceptual table:

| Service | Illustrative Operation | Illustrative Resource | Meaning |
| --- | --- | --- | --- |
| `checkout-api` | HTTP handling | `POST /checkout` | Receive and handle checkout endpoint |
| `checkout-api` | Business operation | `validate_cart` | Validate cart inside the service |
| `checkout-api` | HTTP client call | Call to payment endpoint | Checkout side makes a dependency call |
| `inventory-api` | HTTP handling | `GET /inventory/{sku}` | Inventory side handles incoming request |

The actual service column for dependency spans may differ depending on how the library is configured; the table only illustrates how to read the dimensions semantically.

Two spans can share the same resource across different services. Two spans with the same service and operation can have different resources. These dimensions help with grouping, but do not replace trace/span IDs for linking individual executions.

## 10. Timeline and Not Summing Every Span

Suppose an outer checkout span lasts 600 ms. Child operations:

| Span | Relative Start | End | Duration | Relationship |
| --- | --- | --- | --- | --- |
| Checkout request | 0 ms | 600 ms | 600 ms | Outer span |
| Validate cart | 0 ms | 30 ms | 30 ms | Child of checkout |
| Inventory call | 30 ms | 210 ms | 180 ms | Runs in parallel with payment |
| Payment call | 30 ms | 430 ms | 400 ms | Runs in parallel with inventory |
| Save order | 440 ms | 560 ms | 120 ms | Child of checkout |

Summing all durations:

```text
600 + 30 + 180 + 400 + 120 = 1330 ms
```

1330 ms is not the request latency. It double-counts the parent span duration that already includes child spans as well as the durations of two parallel operations.

### 10.1. Critical path to completion

In the example, the parallel section must wait 400 ms for payment if the results of both calls are required. Inventory finishing earlier does not make the total wait time of that section 580 ms.

The concept of the execution path affecting completion time helps choose where to optimize. A very time-consuming child span may not always be the only operation blocking the result.

### 10.2. Gaps are not automatically CPU

Intervals from 430 to 440 or 560 to 600 ms are not described by the child spans above. They may be uninstrumented processing, scheduling, waiting, or other work.

Do not treat the entire portion outside child spans as CPU time. Custom spans, profiles, or runtime data may be needed to understand it.

### 10.3. Self duration and duration including children

Some analysis views may provide statistics on a span's own time or child operations depending on supported capabilities. Read the definitions, especially when overlap and async exist.

Do not simply subtract the sum of all children from the parent duration in a parallel trace and treat a negative or remaining number as a meaningful result.

## 11. Error Spans, Error Traces, and User Impact

A span can record an error or exception depending on instrumentation. This indicates that the operation encountered a condition classified as an error, but the result must be read in context.

Example:

```text
Checkout request
├─ Payment attempt 1: timeout
├─ Payment attempt 2: succeeded
└─ Request result: succeeded
```

There was an attempt error, yet the user may receive a successful final result with increased latency. Conversely, a business error may be returned in a way where the application does not attach an error flag if the instrumentation contract does not treat it as a technical error.

Cross-check:

- Which span errored and at what point.
- Whether there was a retry or recovery handling.
- What the final request/result span represents.
- What additional information logs and business status provide.

Do not count every error span as a failed request. One request can have multiple error spans, and layers may record the same error.

## 12. Using Traces to Investigate Alongside Other Signals

A typical investigation flow is:

1. Metrics show in which scope latency/errors/traffic changed.
2. Select traces for the appropriate service/env/resource and time range.
3. Read parent–child relationships along with the timeline to identify operations worth inspecting.
4. Use correlated logs to understand specific messages, retries, and conditions.
5. Check resources or profiles when the question still lies inside the process.
6. Cross-check versions and change events before drawing conclusions.

The slowest single trace does not automatically represent all requests. The set of traces ingested or retained for search may be subject to selection mechanisms different from aggregate metrics.

Use traces to understand the mechanism of observed cases; use statistical sources with an appropriate contract to measure prevalence.

## 13. Verification with a Synthetic Operation

Choose a lab service that already has appropriate instrumentation, and generate a finite number of requests with known behavior.

### Normal case

Identify the service entry span, a child operation, and a dependency call. Record the service, operation, resource, trace ID, and parent relationship according to actual data.

### Slow case

Introduce a controlled wait in a test dependency. Check which span gets longer and how the parent span changes. Do not expect CPU to increase when the change only introduces waiting.

### Retry case

If the lab has retry behavior, confirm the number of attempts and the final outcome. Distinguish an error span of a single attempt from a failed request.

### Service boundary

Verify whether spans on both sides belong to the same trace by design. If the link is broken, check propagation rather than changing the service name.

### Observation criteria

| Item | What to Record |
| --- | --- |
| Scope | Organization, service/env/version, and time |
| Trace | Identifier and tracked unit of work |
| Span | A specific operation, start time, and duration |
| Parent | Relationship shown and whether it crosses services |
| Operation/resource | Actual values and meaning, not inferred from generic names |
| Limitations | Missing spans, sampling, unretained data, or permissions |

Do not record real IDs in every shared document. Keep only permitted data, queries, and evidence needed for reproduction.

## 14. Common Conceptual Misconceptions

| Misconception | Appropriate Understanding |
| --- | --- |
| One trace always equals one user button click | Instrumentation has its own work boundaries |
| A long span means the CPU worked the entire time | A span can include many types of waiting |
| Parent is the upstream service name | Parent is a specific span |
| A local root in a service is always the global trace root | It may have a parent from another service |
| Same service automatically connects into a trace | Valid tracing context is required |
| Resource is a machine or cloud resource | In a span, it distinguishes work according to the APM model |
| Operation should contain the specific URL/request ID | A stable operation-type name is needed |
| Summing all spans gives total latency | Nesting and parallel execution exist |
| No child spans means no work inside | Instrumentation may not observe that segment |
| A child error span means the final request failed | Retries or recovery handling can change the outcome |
| Having a trace ID in logs means the trace is guaranteed to be searchable | Collection, retention, formatting, and permissions also affect availability |

## 15. Practice Exercise: Analyzing the Trace Model

In a lab trace or assigned model:

1. Write down the unit of work the trace represents and any unobserved boundaries.
2. Pick three spans and describe the service, operation, and resource of each.
3. Draw the parent–child relationships, pointing out one cross-service relationship if present.
4. Distinguish the global trace root from a service's local starting point.
5. Use the timeline to point out nesting or parallelism.
6. Explain why the sum of all durations is not the request latency.
7. Identify an unexplained time gap and the signal needed to supplement it.
8. Inspect an error span in the context of the final outcome.
9. Describe how to normalize the resource so a unique value is not created for every request.
10. Document the limitations of the retained trace and avoid using it to extrapolate full traffic volume beyond the evidence.

This lesson is complete when you can read who performed what operation, which unit of work the operation relates to, and what the timing means. The trace–span model along with service, operation, and resource helps you use Datadog APM to narrow investigations using actual execution paths, while keeping clear the limits of instrumentation and the available dataset.
