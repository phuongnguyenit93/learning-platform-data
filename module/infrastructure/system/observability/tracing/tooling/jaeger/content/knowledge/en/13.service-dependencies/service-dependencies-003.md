# Choosing the Focal Service and Granularity by Service or Operation

## Objectives

When analyzing a system with many microservices, a service relationship diagram can display dozens of nodes and edges. Starting from the entire system makes it easy for operators to get distracted by dependencies unrelated to the incident. An effective approach is to choose a **focal service** based on the request or symptom under investigation, and then choose the appropriate level of granularity: looking at aggregated relationships between services or drilling down into specific operations and spans.

In Jaeger v2, traces are ingested via OpenTelemetry/OTLP, stored in a storage backend, and queried via Jaeger Query. Span data helps determine which service calls which service, which operation triggers the call, and where time is spent. The service-level view helps understand architecture and impact scope; the operation-level view helps pinpoint specific calls, errors, and latency within a trace.

After this lesson, you will be able to:

- Choose a focal service based on request entry point, symptoms, or SLOs.
- Read a dependency graph by caller and callee direction.
- Distinguish service-level aggregated analysis from detailed operation/span-level analysis.
- Narrow down data using time range, service, operation, tags, and duration.
- Drill down from a dependency edge to corresponding traces and spans.
- Avoid mistaking aggregated relationships for the path of every request.
- Diagnose when a service or dependency does not appear in Jaeger views.

## What Is a Focal Service?

A focal service is the service chosen as the starting point for an investigation session. It is usually the service receiving user requests or the service whose dashboard/SLO is reporting anomalies. Choosing a focal service helps frame specific questions: who does this service depend on, who calls it, and which operation is affecting processing time?

Example of an ordering request passing through services:

```mermaid
flowchart LR
    U[Client] --> G[api-gateway]
    G --> C[checkout-service]
    C --> I[inventory-service]
    C --> P[payment-service]
    C --> N[notification-service]
    I --> DB[(inventory-db)]
    P --> PG[(payment-db)]
```

If users report checkout slowness, select `checkout-service` as the focus. Then the first questions are which dependencies checkout calls and which branch has a long duration. If errors occur at the API gateway before requests reach checkout, shift the focus to `api-gateway`. If payment metrics show increasing errors, select `payment-service` to inspect both upstream callers and downstream dependencies.

The focal service is not necessarily the service with the most requests or positioned in the center of the diagram. It is the service best suited to the current investigation question. A system may require multiple analysis passes with different focal services to fully understand a request's path.

## Choosing the Focal Service by Symptom

Use observed signals to pick a starting point:

| Symptom | Initial Focal Service to Choose | Question to Answer |
|---|---|---|
| Users experience slow checkout page | `checkout-service` or main request-handling service | Which dependency is extending the critical path? |
| API gateway sees increased 5xx errors | `api-gateway` | Are errors originating at the gateway or returned from upstream? |
| Payment timeouts increase | `payment-service` | Is payment waiting on a database, provider, or internal service? |
| Inventory lacks data or returns errors | `inventory-service` | Are calls to the database/cache abnormal? |
| A downstream service is overloaded | That downstream service | Which upstream callers are generating load? |
| System-wide latency increases | Entry point service of critical workflow | Which branch on the common path has changed? |

Do not choose a service based solely on node names on the dependency graph. Cross-reference the service with `service.name` in span resources, workload names in the deployment environment, and metrics/dashboards. If instrumentation sets `service.name` incorrectly or inconsistently, the graph may split one workload into multiple nodes or merge different workloads.

### Distinguishing Upstream and Downstream

When reading service relationships, maintain consistent directionality:

- **Upstream/caller:** the service that calls the focal service.
- **Downstream/callee:** the service called by the focal service.

In the example diagram, `api-gateway` is upstream of `checkout-service`; `inventory-service`, `payment-service`, and `notification-service` are downstream of checkout. A dependency edge usually represents a call from caller to callee. Confirm the edge direction via the UI legend or dependency data rather than relying solely on node placement.

A service can be downstream in one request and upstream in another. Therefore, when changing the focal service, the perspective of relationships changes accordingly.

## Two Levels of Granularity: Service-Level and Operation-Level

### Service-Level: Understanding Architecture and Impact Scope

At the service level, nodes represent `service.name`; edges show observed calling relationships between services in the collected trace set. This view helps answer:

- Which service calls which service?
- How many direct dependencies does a service have?
- Which dependencies are used by multiple services?
- Which callers or callees could a change in a service affect?
- Did a dependency appear during the incident time period?

Service-level is suitable when starting an investigation, reviewing architecture, determining blast radius, or finding services to drill down into. It usually aggregates data over a period of time rather than detailing every individual request.

### Operation-Level: Finding Specific Calls

At the operation level, analysis focuses on operation/span names, span kinds, statuses, attributes, and durations. For example, `checkout-service` may have multiple operations such as `POST /orders`, `GET /cart`, and `reserveInventory`. Only one operation may call `inventory-service`, while other operations do not call that service.

Operation-level helps answer:

- Which operation generates the dependency edge?
- Which specific call is slow or failing?
- Which HTTP method, route, RPC method, or database operation is involved?
- Does the error appear on the client span or server span?
- Which span lies on the trace's critical path?

In Jaeger, use service and operation in Search to filter traces, then open trace details and inspect spans. A service-level dependency graph does not necessarily provide a direct operation filter on each edge; when operation details are needed, drill down using trace search and span details.

| Criterion | Service-Level | Operation-Level |
|---|---|---|
| Unit of observation | Service (`service.name`) | Operation/span name and span attributes |
| Goal | Understand topology and dependencies | Find specific calls, errors, and latency |
| Data scope | Aggregated across many traces | One or a filtered group of traces |
| Typical question | Which services does checkout depend on? | How long does `POST /orders` take to call payment? |
| Next step | Pick a notable service or edge | Open spans, view timeline, attributes, and events |

## Workflow for Choosing Granularity in Jaeger

### Step 1: Restrict the Time Range

Select a time range matching when symptoms emerged. If investigating a recent incident, start with a short range sufficient to contain requests and expand if data is insufficient. Too wide a range can mix multiple application versions, topology changes, or peak-hour traffic.

Dependency graphs and trace search only reflect data present in storage and the queried time period. If a service was just deployed or has not had requests in the time range, it may not appear.

### Step 2: Choose the Focal Service

In Jaeger's dependency/service graph view, identify the service tied to the request or symptom. If the UI version in use has a service selector, choose that service as the focus. If the graph only provides overall topology, use the service as a Search criterion in the next drill-down step.

Verify the actual service name in Jaeger. `service.name` may differ from the Deployment name, Kubernetes Service, or container image. Use the value appearing in traces/resources to avoid selecting the wrong node.

### Step 3: Read Dependencies at the Service Level

Observe incoming and outgoing edges of the focal service. Record callers, callees, and the data time period. Look for dependencies related to the symptom, such as payment timeout or database latency. Do not assume every displayed edge is used in every request.

If the graph shows metrics or weights on edges, check the legend to see whether they represent request counts, rates, or another aggregation type. Do not interpret edge thickness or color if the UI has not provided clear semantics.

### Step 4: Switch to Operation-Level

Select the relevant service and open Search. Filter by service, operation, time range, duration, or tags. If the operation is unknown yet, start with all operations of the service and then narrow down based on sample traces.

Open traces exhibiting the symptom, find the client/server spans corresponding to the dependency edge, and check:

- Operation name and span kind.
- Start time and duration.
- Status and error events.
- HTTP/RPC/database attributes.
- Parent Span ID and relationship with the parent span.
- Child spans or related links.

### Step 5: Verify on Concrete Traces

A dependency edge is aggregated evidence that a calling relationship appeared in the data. Concrete traces help verify which request produced that edge, which operation performed the call, and which branch affected latency. Inspect multiple representative traces to avoid concluding based on a single outlier request.

## Example: Choosing Checkout as the Focus

Suppose the dependency graph over a 15-minute window shows:

```text
api-gateway
    |
    v
checkout-service
   |       |        |
   v       v        v
inventory payment notification
```

The dashboard reports `checkout-service` has increased P95 latency. Analysis approach:

1. Choose `checkout-service` as the focus because it is the service tied to the breached SLO.
2. At the service level, note the three downstream dependencies and upstream caller `api-gateway`.
3. Choose the time range with elevated P95 and search for checkout traces.
4. Compare fast traces and slow traces of the same operation.
5. Open client spans calling `inventory-service` and `payment-service`.
6. Check duration, status, retries, and server spans at the receiving services.
7. Determine which dependency lies on the critical path and has evidence matching the symptom.

Suppose a slow trace shows `payment-service` taking 1.4 seconds while inventory completes in 80 ms. This is evidence directing the investigation toward payment. Continue opening traces in payment to distinguish internal processing time, waiting on a provider, or database work. Do not conclude based solely on a graph edge or a single long parent span.

### Shifting the Focal Service to Payment

If payment is the suspect point, switch the focal service to `payment-service`. Then inspect other upstream callers besides checkout and downstream dependencies of payment. You may discover payment is also called by `refund-service` or `subscription-service`, meaning a payment incident affects multiple workflows.

Changing the focal service expands the investigation scope in a different direction. It does not alter traces or topology; it only changes the question and how you focus on the data.

## Finding Operations Properly

Operation names should reflect the type of work and be stable. For HTTP, a route template like `POST /orders/{orderId}` is usually more useful than a concrete URL with an ID. For RPC, use service/method names; for databases, use operations or statements normalized by instrumentation.

A service can have multiple operations calling the same dependency. For example:

| Service | Operation | Dependencies That May Be Called |
|---|---|---|
| `checkout-service` | `POST /orders` | inventory, payment |
| `checkout-service` | `GET /cart` | cart database, pricing |
| `checkout-service` | `POST /orders/{id}/cancel` | payment, inventory |

A service-level aggregated dependency graph may show the edge checkout → payment, but does not necessarily tell you which operation created the edge. Use operation filters and trace details to determine this.

If an operation does not appear in the list, check whether instrumentation creates spans for that operation, whether the service sends sampled traces, and whether the search time range contains requests.

## Combining Service, Operation, and Duration in Search

An effective query starts with the service, then adds conditions step by step:

1. Select the focal service.
2. Select the time range.
3. Select the operation if known.
4. Add Min Duration to find slow traces or Max Duration to bound the comparison set.
5. Add tags such as HTTP status, error, or environment if recorded by instrumentation.
6. Open multiple representative traces and inspect relevant spans.

Example finding slow order-creation requests:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'operation=POST /orders' \
  --data-urlencode 'minDuration=800ms' \
  --data-urlencode 'limit=20'
```

The API path and operation name must match the Query API configuration and actual data. If the operation name contains special characters, use URL encoding such as `--data-urlencode`. In Kubernetes, replace `localhost:16686` with the Query Service DNS or an authorized gateway.

Do not add too many conditions upfront. If results are empty, remove conditions one by one to determine which filter is excluding results. This helps distinguish wrong service/operation names from sampling or ingestion issues.

## Service Relationships Are Aggregated Data, Not an Architectural Contract

The dependency graph is built from relationships observed in available trace sets. It can change with time range, sampling, filters, instrumentation, and how dependency data is generated/stored. An edge does not prove every request traverses that dependency; missing edges also do not necessarily prove services have no relationship.

Some limitations to remember:

- **Sampling:** traces not sampled at the SDK do not contribute to dependency data.
- **Filter:** spans dropped prior to storage can prevent caller/callee relationships from being observed.
- **Instrumentation:** if one side does not create spans or context propagation breaks, the graph may omit or split relationships.
- **Time range:** edges only appear when matching data exists in the query timeframe.
- **Dependency aggregation:** dependency data may need to be generated or stored by a separate mechanism depending on storage/deployment; do not assume every Jaeger setup automatically has a complete graph.
- **Asynchronous messaging:** producers and consumers may be linked by span links rather than parent-child; service-to-service dependency graphs do not necessarily capture full causal relationships across queues.

Use the graph for orientation, then verify with traces and spans. When the graph has no data, inspect the pipeline and dependency data generation mechanism of the deployed Jaeger build.

## Diagnosing When a Service or Dependency Does Not Appear

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Focal service not visible | Wrong `service.name`, empty time range, or no traces stored | Search for the service in Search and check resource attributes |
| Service has traces but no dependency edges | Missing dependency data, insufficient span kinds, or broken context | Check dependency storage/jobs and client/server spans |
| Edge exists but specific operation not found | Graph aggregates by service or operation is not instrumented | Use Search by service and view actual operation list |
| Caller/callee appears reversed | Reading edge direction backward or confusing client/server roles | Check span kind and service name at both ends |
| Dependency only appears in one time window | Traffic or topology changed, different sampling/filters | Compare time ranges and telemetry configuration |
| One service is split into multiple nodes | `service.name` unstable across replicas/versions | Check resource attributes and SDK configuration |
| No downstream spans in trace | Export error, broken propagation, or uninstrumented service | Check OTLP export, `traceparent`, and server instrumentation |
| Dependency graph lacks async relationships | Producer/consumer use links or separate traces | Check messaging spans and link references |

Isolation workflow:

1. Confirm the service name from span resources.
2. Search for traces directly by service and time range.
3. Open a trace to verify whether client/server spans form a call relationship.
4. Check Trace ID, Parent Span ID, and links if the workflow is asynchronous.
5. Confirm dependency data is generated and stored according to the active Jaeger architecture.
6. Check sampling, filter processors, and exporter/storage errors.
7. Try a broader time window and compare multiple representative traces.

## Guided Practice

### Exercise 1: Choosing a Focal Service from Symptoms

1. Open the dependency graph or available service relationship view in Jaeger.
2. Choose a workflow with a clear entry-point service.
3. Record upstream callers and downstream dependencies.
4. Select a service with abnormal latency or errors as the focal point.
5. Explain why that service aligns with the symptom.

### Exercise 2: Transitioning from Service-Level to Operation-Level

1. Select `checkout-service` as the focal service.
2. List the operations recorded during the test window.
3. Pick an operation with abnormal duration or errors.
4. Open a trace and identify the client span calling the dependency.
5. Cross-reference the server span of the receiving service.
6. Record the Trace ID, Span ID, Parent Span ID, and durations of the relevant spans.

### Exercise 3: Switching the Focal Service to Find Blast Radius

1. Start from `checkout-service` and record downstream dependencies.
2. Switch to `payment-service`.
3. Find other upstream callers besides checkout.
4. Open a representative trace from another caller.
5. Assess which workflows a payment incident could affect.

### Exercise 4: Comparing the Graph with Actual Traces

1. Select a service dependency edge.
2. Find a trace containing the corresponding client span and server span.
3. Verify call direction, operation, and timing.
4. Find another trace to confirm the relationship does not only appear in an outlier request.
5. State the limitations of conclusions drawn from an aggregated graph.

**Expected outcome:** able to choose a focal service matching the investigation question, transition at the right moment from service-level to operation-level, and verify relationships using concrete traces.

## Review Checklist

- [ ] Focal service matches the request, SLO, or symptom under investigation.
- [ ] `service.name` is confirmed from resource attributes.
- [ ] Time range covers the analysis period.
- [ ] Upstream callers and downstream callees are distinguished.
- [ ] Service-level is used to understand topology and impact scope.
- [ ] Operation-level is used to find specific calls, errors, and latency.
- [ ] Service, operation, duration, and tags are appropriately combined.
- [ ] Dependency edges are verified with client/server spans in traces.
- [ ] Not assuming every request traverses every edge in the graph.
- [ ] Sampling, filters, instrumentation, and dependency data availability have been considered.
- [ ] Span links have been checked if relationships pass through messaging or asynchronous workflows.
- [ ] Conclusions include Trace IDs, Span IDs, and concrete evidence.

## Key Takeaways

Choose the focal service based on the symptom or workflow under investigation. Use the service level to understand callers, callees, and impact scope; switch to the operation level to pinpoint specific calls and analyze spans. A dependency graph is aggregated data from observed traces, not a complete map for every request. Verify edges with actual traces, and check `service.name`, sampling, propagation, and time range before drawing conclusions.

## References

- [Jaeger v2 Documentation](https://www.jaegertracing.io/docs/2.23/) — Jaeger v2 architecture, Query, and trace analysis views.
- [Jaeger Query Service API](https://www.jaegertracing.io/docs/2.23/apis/) — finding services, operations, and traces via Query API.
- [Jaeger Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — relationship between ingest, storage, and query.
- [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) — service resources, spans, parent context, and links.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — attribute conventions for HTTP, RPC, databases, and messaging.
