# Deep Dependency Graph and Transitive Relationships in Selected Traces

A request may pass through many services before completing. Service A calls B, B calls C, and C may further call a database or an external service. If you only look at a direct call edge, you know A depends on B; however, to understand deeper dependencies, you must follow the entire path within traces. A Deep Dependency Graph represents those multi-tier relationships, while transitive relationships indicate that one service can affect another through one or more intermediate services.

In Jaeger v2, traces are ingested via OpenTelemetry/OTLP and stored as spans with a Trace ID, Span ID, Parent Span ID, service/resource attributes, span kind, and timestamps. From a selected set of traces, a service dependency graph can be inferred, expanding from direct edges to deep paths and analyzing which intermediate services lie along the journey. It is necessary to distinguish direct call edges observed in spans from transitive relationships inferred from paths; A having a path to C via B does not mean A directly calls C.

## 1. What Does a Dependency Graph Represent?

A service dependency graph can be modeled as a directed graph:

\[
G=(V,E)
\]

Where:

- \(V\) is the set of services appearing in the selected traces.
- \(E\) is the set of directed edges representing observed calls or dependency relationships.
- An edge \(A\rightarrow B\) means that in the observed data, an operation belonging to service A calls or depends on an operation belonging to service B.

The graph is directed because call direction is meaningful. If `checkout-service` calls `inventory-service`, the edge goes from checkout to inventory. The fact that inventory is called by checkout does not create a reverse edge from inventory back to checkout.

An edge may be annotated with aggregated metrics such as call count, number of traces containing that edge, error rate, latency, or last observed timestamp. These metrics help distinguish frequent dependencies from rare ones, while identifying which edges have significant operational impact.

## 2. Direct Edges and Transitive Relationships

Suppose a trace shows:

```text
web-frontend -> order-service -> inventory-service -> catalog-db
```

The directly observed edges are:

- `web-frontend -> order-service`
- `order-service -> inventory-service`
- `inventory-service -> catalog-db`

From this path, the following transitive relationships can be inferred:

- `web-frontend` has a dependency path to `inventory-service` via `order-service`.
- `web-frontend` has a dependency path to `catalog-db` via `order-service` and `inventory-service`.
- `order-service` has a dependency path to `catalog-db` via `inventory-service`.

Transitive relationships are the result of reachability inference, not new direct calls. You should not add a direct edge `web-frontend -> catalog-db` simply because there is a path through two intermediate services.

| Concept | Meaning | Example |
|---|---|---|
| Direct dependency | A service calls the next service in an observed operation | `order-service -> inventory-service` |
| Transitive dependency | A path exists through one or more intermediate services | `order-service -> catalog-db` via inventory |
| Path | A sequence of consecutive edges connecting two nodes | `frontend -> order -> inventory -> catalog-db` |
| Depth | Number of edges from the root node to the node under consideration | `catalog-db` at depth 3 from frontend |
| Reachability | At least one directed path exists from A to B | frontend can reach `catalog-db` |

## 3. Deep Dependency Graph from Selected Traces

A Deep Dependency Graph is not necessarily a global diagram available out of the box in every Jaeger build. It is a way of extending service relationship analysis from the spans present in the trace set under consideration. Depending on the Jaeger UI version, storage, and deployed service graph components, the interface may provide certain dependency views; if a corresponding deep view is unavailable, the graph can be inferred from trace data via queries/exports and an appropriate aggregation step.

The key point of the phrase "selected traces" is the input data scope. The graph only reflects the services and calls appearing in the filtered trace set. If you select traces of `checkout-service` over a short time period, the resulting graph describes the dependencies observed in that group, not the entire system topology.

A selected trace set may be based on:

- Root service or operation.
- An incident time range or a deployment version.
- Traces with error status, high duration, or a specific attribute.
- A group of requests belonging to a business flow.
- Known Trace IDs when investigating a specific request.

When changing filters, the graph may change. An edge not appearing may simply be because traces containing that edge are not in the selected set, were dropped by sampling, or lack instrumentation; there is insufficient basis to conclude the dependency does not exist.

## 4. Reading a Multi-Tier Graph

Example of an ordering flow:

```mermaid
flowchart TD
    A[web-frontend] --> B[order-service]
    B --> C[inventory-service]
    B --> D[payment-service]
    C --> E[catalog-db]
    D --> F[risk-service]
    F --> G[device-profile-service]
    D --> H[payment-db]
```

From this graph:

- `web-frontend` has one direct dependency, `order-service`.
- `order-service` has two direct dependencies, inventory and payment.
- `catalog-db` is a deep dependency of frontend via order and inventory.
- `device-profile-service` is a deep dependency via order, payment, and risk.
- `payment-service` is a node with multiple downstream dependencies in the payment branch.

To read a deep graph, start from the root service and expand level by level. At each level, identify new nodes, direct edges, and the paths leading to those nodes. If a service is called from multiple branches, the graph may have multiple paths to the same node; preserve path information rather than recording only a single transitive relationship.

## 5. Inferring Dependencies from Spans

To build a graph from traces, first determine each span's service and the relationships between spans. Commonly used fields:

| Field | Role When Building Graph |
|---|---|
| `service.name` in resource attributes | Identifies the service emitting the span |
| `span_id` | Identifies the current span |
| `parent_span_id` | Identifies the parent span in the same trace |
| `trace_id` | Groups spans belonging to the same trace |
| `span.kind` | Distinguishes `CLIENT`, `SERVER`, `PRODUCER`, `CONSUMER`, and `INTERNAL` |
| `peer.service`, server address, or equivalent attributes | Supplements peer identity when a span has no corresponding server span |
| `status` and timestamps | Computes error rate, duration, and observation order |

A common inference approach is to find a client span of service A and identify the corresponding server span of service B in the same trace. When a pair is matched, create an edge from A to B. If there is no corresponding server span, peer attributes or endpoint metadata can be used to identify the dependency, though it must be marked with lower confidence.

Not every parent-child relationship should be treated as a service dependency. An `INTERNAL` child span may only be an operation within the same service. Conversely, a client span may call an external system that has no instrumented server span. Combine span kind, service identity, and peer metadata to avoid creating false edges.

## 6. Normalizing Service Identity Before Aggregation

A graph is only meaningful if spans from the same service are grouped consistently. OpenTelemetry uses the `service.name` resource attribute as the primary identifier. If an application sometimes sends `orders` and other times sends `order-service`, the graph will create two nodes even though it is the same service.

Attributes that should be managed consistently:

- `service.name`: stable name of the service, not Pod ID or request ID.
- `service.namespace`: logical namespace if the organization groups services by domain.
- `service.version`: deployment version to compare topology before and after releases.
- `deployment.environment.name`: environment such as production, staging, or development.
- Kubernetes attributes such as namespace, workload, and Pod to trace back to instances when needed.

Do not merge two services merely because their names look similar. Define service identities according to organizational conventions and maintain an auditable mapping. For databases or external systems, choose a stable peer name such as `orders-db` or `payment-provider`, rather than dynamic hostnames containing IPs or Pod suffixes.

## 7. Transitive Relationships Do Not Prove Direct Calls

A common interpretation mistake is seeing a path A to B to C and concluding A calls C. A transitive relationship only states that C lies downstream of A in the observed path. A direct call A to C only exists if there is an edge A to C confirmed from corresponding spans or metadata.

For example:

```mermaid
flowchart LR
    A[api-gateway] --> B[customer-service]
    B --> C[profile-db]
```

From this graph, one can say API gateway indirectly depends on `profile-db` in the selected requests. One cannot say API gateway opens a direct database connection. This distinction matters when:

- Identifying owners who need to coordinate on fixes.
- Assessing blast radius when a database or intermediate service fails.
- Designing NetworkPolicy, firewalls, and access permissions.
- Determining which service must be instrumented or granted credentials.
- Analyzing topology changes after splitting or merging services.

## 8. Analyzing Depth, Fan-out, and Paths

A deep graph can help reveal characteristics that are hard to see when looking at a single trace:

**Depth:** number of edges from the root service to the deepest dependency. Deep paths can increase the number of layers to investigate and introduce more potential failure points.

**Fan-out:** number of direct downstream dependencies of a service. High fan-out can increase complexity and make requests depend on many systems.

**Shared dependency:** a service or database called by multiple branches. When a shared dependency slows down, multiple business flows can be impacted.

**Multiple paths:** having multiple paths from the root service to the same dependency. This can reflect independent call branches, retries, or multiple components using the same backend.

**Cycle:** a path returning to a service that appeared earlier. In synchronous systems, a cycle can be a sign of circular calls or a graph aggregated from multiple different traces/paths. Do not conclude a single request is recursive merely because the aggregated graph has a cycle.

When calculating depth, state the convention clearly: number of edges from the root, or number of downstream tiers excluding the root. When calculating fan-out, distinguish direct child nodes from nodes reachable at all depths.

## 9. Attaching Metrics to Dependency Edges

A topology-only graph shows which service contacts which service. To prioritize investigation, aggregated metrics can be attached to edges:

| Edge Metric | Meaning | Supporting Question |
|---|---|---|
| Call count | Number of observed calls | Which dependency is used most heavily? |
| Trace count | Number of selected traces containing that edge | In how many requests does the relationship appear? |
| Error count/rate | Number or rate of failing calls | Which edge has reliability issues? |
| Latency distribution | Duration distribution of calls | Which dependency has high p95/p99? |
| Last seen | Most recent observation timestamp | Is the edge still active within the data window? |
| Path frequency | Number of traces containing a specific path | Which deep path occurs frequently? |

Do not sum edge durations along a path to calculate total latency if spans overlap or run in parallel. Also distinguish client span latency from server span latency: they may describe two sides of the same call, and summing both could double-count time.

For aggregated latency, determine how client/server spans are paired, how retries are handled, and what trace sample is used. If only client spans are used, metrics reflect the caller's perspective; if server spans are used, metrics reflect processing time on the receiving side. Both values are useful but not synonymous.

## 10. How Selected Traces Affect the Graph

A Deep Dependency Graph is built from a bounded set of traces, so the result depends on how data is selected. For example:

- Selecting only error traces may make edges to failing services stand out more than normal.
- Selecting only slow traces may show dependencies on the critical path while omitting dependencies common in fast requests.
- Selecting only one root service will not show paths starting from other services.
- Selecting only a time period after a release may miss deprecated dependencies or ones not yet seen in new traffic.
- Rate-based or policy-based sampling may cause certain services/operations to be underrepresented.

Therefore, each graph should be accompanied by a scope description: time period, root service, filters, input trace count, sampling policy, and application version. When comparing two graphs, keep filter conditions equivalent or clearly explain the differences.

## 11. Building a Graph from Multiple Traces: Aggregation Workflow

A general workflow to build a Deep Dependency Graph from selected traces:

1. Query traces by service, operation, time range, or error/slow condition.
2. Retrieve all spans of each trace and related resource attributes.
3. Normalize service identities and peer identities.
4. Identify client/server spans or producer/consumer relationships; separate internal relationships within the same service.
5. Create directed edges from caller to callee, retaining Trace IDs to trace back evidence.
6. Merge duplicate edges across traces and calculate call count, trace count, error rate, and latency.
7. Compute reachability, depth, fan-out, and transitive paths from the root node.
8. Flag edges with missing information, unknown peers, or inferred from only one side.
9. Display the graph alongside filters and observation timeframe so analysts understand the scope.

Jaeger Query/UI can provide trace data and certain dependency functions depending on version, storage, and deployed components. If a deep graph with custom criteria is needed, trace data can be queried via supported APIs or exported to an external analysis step. Do not assume a specific Deep Dependency Graph endpoint or feature exists in every Jaeger v2 build; verify the capabilities of the running environment.

## 12. Asynchronous Relationships and Span Links

Not every dependency is a synchronous call with nested client and server spans. With message brokers:

- A producer sends a message and ends its span.
- A consumer may process the message later on another worker.
- Trace context may be propagated in message headers.
- A consumer may start a new span and use a span link to reference the producer's context.

Producer-consumer relationships should generally be categorized separately from synchronous dependencies. If forced into a synchronous call edge, the graph may mislead viewers into thinking the producer waits for the consumer to complete. With fan-out messaging, one producer can trigger multiple consumer paths; preserve link information and message semantics for accurate analysis.

## 13. Cycles, Retries, and Repeated Edges

An aggregated graph may contain a cycle A → B → C → A. There are several different causes:

- The system genuinely has circular calls between services.
- Multiple different traces are merged together forming a cycle, even though no individual trace has a cycle.
- Retries or callbacks create an additional path back to the initial service.
- Service identities are improperly normalized, causing two different nodes to be merged into one.

When seeing a cycle, open original traces to inspect each path and timestamps. If a cycle only appears after merging multiple traces, it is a property of the aggregated graph rather than necessarily a looping single request. Retries must also be distinguished from independent calls; attributes such as retry count or attempt number can help identify them if provided by instrumentation.

## 14. Common Mistakes When Reading Deep Dependencies

| Symptom | Conclusion Not to Jump To | What to Verify |
|---|---|---|
| A can reach C via B | A calls C directly | Look for edge A → C in span data |
| No edge A → B | A does not depend on B | Check trace selection, sampling, instrumentation, and peer attributes |
| Graph has a cycle | A single request definitely loops | Check if the cycle appears in a single trace or only after aggregation |
| A node has high fan-out | That node is always the bottleneck | Cross-check latency, error rate, and critical path |
| An edge has high latency | The target service processes slowly | Distinguish client wait, network, queue, and server duration |
| One service appears as two nodes | There are two different services | Check `service.name`, namespace, version, and mapping |
| Trace graph lacks downstream | Downstream was not called | Check sampling, span links, missing instrumentation, or dropped spans |
| Service graph has a rare edge | The dependency is unimportant | Check business impact and error severity |

## 15. Example: Investigating a Transitive Dependency

Suppose traces of `web-frontend` have the path:

```text
web-frontend
  -> order-service
      -> inventory-service
          -> catalog-db
      -> payment-service
          -> risk-service
              -> device-profile-service
```

Some requests start showing slowness at `web-frontend`. The deep graph shows `device-profile-service` at depth 4 in the payment branch. This suggests a deep dependency might affect requests, but does not yet prove it causes the slowdown.

Verification workflow:

1. Select slow traces of the same operation and confirm which traces built the graph.
2. Open the spans `payment-service -> risk-service` and `risk-service -> device-profile-service`.
3. Compare client duration, server duration, status, and events.
4. Check whether the inventory branch runs in parallel with payment.
5. Determine whether device-profile lies on the critical path of slow traces.
6. Compare with fast traces and metrics of that deep service.

If device-profile is slow but the payment branch does not lie on the final completion path due to parallel execution, it may not dictate total latency. If payment must wait on device-profile, that deep dependency may be part of the critical path. The graph helps find paths; the timeline and span details confirm latency impact.

## 16. Best Practices

- Clearly record which traces, root service, time range, filters, and sampling policy built the graph.
- Distinguish direct call edges from reachability/transitive relationships; do not create direct edges from inference.
- Use `service.name` and stable peer identities to normalize nodes.
- Combine span kind, parent-child, span links, and peer attributes when inferring edges.
- Keep Trace IDs and Span IDs as evidence to trace each edge back to source traces.
- Attach call count, trace count, error rate, and latency to edges; state calculation methods and data windows.
- Analyze depth, fan-out, shared dependencies, and multiple paths to identify impact areas.
- Verify cycles on individual traces before concluding circular calls.
- Separate message producer/consumer relationships from synchronous calls.
- Account for sampling bias and missing instrumentation when an edge does not appear.
- Use the graph to form hypotheses, then verify with timelines, span details, metrics, and logs.
- Check dependency visualization/API capabilities in the running Jaeger v2 version; do not assume every UI has identical features.

## 17. Summary

A Deep Dependency Graph extends dependency graphs from direct call edges to multi-tier paths within a selected set of traces. An edge A → B is an observed direct call; if there is a path A → B → C then A has a transitive relationship to C, but that does not prove A calls C directly. Deep graphs help locate downstream dependencies, depth, fan-out, shared dependencies, and paths that may affect requests.

In Jaeger v2, graphs can be inferred from stored OTLP spans using `service.name`, span kind, parent/peer metadata, and trace context. Results only reflect the selected trace scope and are influenced by sampling, instrumentation, and query timeframe. Retain Trace ID evidence for each edge, distinguish synchronous calls from asynchronous span links, and use timelines/span details to verify latency impact before concluding a deep dependency is the cause of an incident.
