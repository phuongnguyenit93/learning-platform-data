# Detecting Cyclic Calls, Unexpected Dependencies, and Blast Radius

## Objectives and Context

When a service encounters an incident, it is critical not only to know that the service is failing, but also to identify which services call it, which components it depends on, and how far a change can spread. In microservices architectures, calling relationships often change with application versions, feature flags, business flows, or runtime configurations. A newly appearing unexpected dependency can increase latency, widen data access scope, or introduce additional failure points.

Jaeger v2 receives traces via OTLP and provides span data to observe relationships between services. Jaeger UI includes topology views such as **System Architecture** and **Deep Dependency Graph**. These help detect direct call edges, transitive dependency paths, and services connected to a selected service. However, graphs aggregated from traces have limitations: they only reflect what instrumentation records, sampling retains, and storage keeps.

This lesson belongs to the **Service Dependencies** chapter of module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. The goal is to recognize cyclic calls, discover unexpected dependencies, distinguish direct relationships from transitive relationships, and assess blast radius when a service or dependency fails.

## Service Dependency Graph Model

A system can be modeled as a directed graph:

- **Node (vertex):** a service or, at finer granularity, an operation/endpoint.
- **Edge:** one service calling or sending work to another service.
- **Direction:** `caller → callee`, meaning the calling service is at the tail of the edge and the called service is at the head.
- **Weight:** call count, request ratio, or an aggregated indicator within the observation window.
- **Time window:** the time interval used to aggregate edges.

For example:

```mermaid
flowchart LR
    G[api-gateway] --> C[checkout-service]
    C --> I[inventory-service]
    C --> P[payment-service]
    P --> R[risk-service]
    I --> D[inventory-db]
    P --> B[payment-provider]
```

This graph describes observed direct calling relationships. If there is a path `checkout → payment → risk`, one can say checkout has a transitive dependency path to risk through payment. Yet merely seeing edge `A → B` in one group of traces and `B → C` in another group of traces does not confirm any request actually followed the sequence `A → B → C`.

### Caller and Callee

| Concept | Meaning | Operational Question |
|---|---|---|
| Caller / upstream caller | Service initiating a call to another service | If this service fails, who might be affected? |
| Callee / downstream dependency | Service receiving a call from another service | If this dependency fails, which callers might be affected? |
| Direct dependency | A direct call edge exists between two services | Does service A call service B in observed data? |
| Transitive dependency | A path exists through one or more intermediate services | Can A indirectly depend on C through B? |
| Shared dependency | Multiple services call the same dependency | How many branches could an incident in the shared component affect? |

Edge direction is crucial. When `checkout-service → payment-service`, payment is a dependency of checkout; checkout is a caller of payment. When payment fails, trace edges backward to find affected callers. When checkout fails, follow edges forward to see which dependencies may be the cause.

## Topology Views in Jaeger

### System Architecture

System Architecture is a direct dependency graph between services. Each node represents a service; edges indicate traces recorded calls between caller and callee within the aggregated dataset.

This is a one-hop view. For instance, a graph showing `A → B` and `B → C` indicates calls from A to B and calls from B to C in observed data. It does not prove both edges appeared in the same trace or the same request. Nor can one conclude A has a direct business flow to C solely from these two edges.

System Architecture is suitable for:

- Quickly grasping which services are communicating.
- Detecting new edges after a deployment.
- Finding shared dependencies.
- Comparing topology between two time periods.
- Identifying which services need deeper inspection using concrete traces.

### Deep Dependency Graph

Deep Dependency Graph (also called Transitive Dependency Graph) shows transitive dependency paths through a service chosen as the **focal service**. For example, selecting `checkout-service`, the graph can reveal paths like `checkout → payment → risk` or `checkout → inventory → inventory-db`.

This view is useful when wanting to know which components a service indirectly depends on. However, the graph is built from traces in search results and only displays paths passing through the focal service. It is not by default a complete map of the entire system. Selecting the gateway as the focal service may show many branches; selecting a lightly connected service only reflects the small region around that service.

### Choosing the Right View

| Question | Appropriate View |
|---|---|
| Which services are calling service X directly? | System Architecture, then verify with traces. |
| Which services is X calling directly? | System Architecture. |
| Which databases or providers does X depend on indirectly? | Deep Dependency Graph with X as the focal service. |
| Did any specific request follow A → B → C? | Open a concrete trace and inspect spans/relationships in the same trace. |
| Did an edge appear after a release? | Compare graphs across time windows before and after the release. |

## How Dependency Graph Data Is Generated

A graph can only be generated from trace data received by Jaeger or the dependency analysis system. Applications must instrument calls and propagate trace context properly so caller/callee can be linked.

In a Jaeger all-in-one environment using in-memory storage, the dependency graph can be computed directly from traces remaining in memory. With distributed storage such as Elasticsearch, OpenSearch, or Cassandra, scanning all traces in the database to build a graph can be expensive. Jaeger provides dependency analytics jobs, such as a scheduled Spark job; the Jaeger Analytics project has Flink streaming jobs in experimental status to aggregate over smaller time intervals.

Therefore, when the Dependencies page is empty or stale:

- Check whether Jaeger uses in-memory or distributed storage.
- Check whether the dependency aggregation job has run and written results to storage.
- Check whether the time range requested by the graph falls within retained trace data.
- Check whether sampling drops most traces containing that edge.
- Check whether client/server instrumentation and service naming are consistent.

An empty graph does not automatically prove services are not communicating. Dependency data may not have been aggregated yet, traces may not have been sampled, or spans may lack sufficient info to infer caller/callee.

## Reading Edges and Weights in the Graph

An edge `checkout-service → payment-service` with a large count indicates many calls were recorded in the observation window. Weights depend on how data is aggregated; do not assume it equals absolute production request counts if sampling, retries, batching, or aggregation jobs alter observed counts.

When inspecting an edge, ask:

1. Does the edge appear during normal time periods?
2. Did call counts increase or decrease relative to baseline?
3. From which service version or deployment did the edge appear?
4. Is there a specific operation generating that edge?
5. Is the call synchronous or asynchronous?
6. Are retries causing one request to produce multiple calls?
7. Was the edge inferred from client/server spans, messaging spans, or another instrumentation type?

Do not compare weights between two time windows of different lengths without normalizing. For example, 10,000 edge calls in 24 hours cannot be compared directly to 8,000 edge calls in 1 hour to conclude traffic decreased.

## Detecting Cyclic Calls

A cyclic dependency occurs when a call path returns to a service that appeared earlier. Example sequence:

```text
order-service
    → payment-service
        → risk-service
            → order-service
```

In a synchronous request, this call loop can increase latency, create dependencies that are hard to deploy independently, or cause unintended recursion. If services wait on each other via callbacks or retries, dependency cycles can also contribute to application-level deadlocks or load amplification.

### Detecting Cycles in the Graph

For a directed graph, strongly connected components (SCCs) can be found. An SCC with two or more nodes indicates those nodes have paths to one another in both directions. A self-loop `A → A` is also a cycle.

For example:

```mermaid
flowchart LR
    A[order-service] --> B[payment-service]
    B --> C[risk-service]
    C --> A
    B --> D[ledger-service]
```

In this graph, `order-service`, `payment-service`, and `risk-service` lie in the same SCC. `ledger-service` is only an outgoing dependency from payment; it is not in the cycle if there is no path returning to the SCC.

A detection workflow:

1. Retrieve the list of nodes and directed edges from the dependency graph.
2. Normalize service names to avoid splitting one service into multiple nodes due to naming differences.
3. Run an SCC algorithm such as Tarjan's or Kosaraju's.
4. Flag SCCs with multiple nodes or nodes with self-loops.
5. Inspect weights and appearance timestamps of edges inside the SCC.
6. Select several related traces to confirm the actual call order.

An aggregated graph can contain cycles because edges appeared across different traces. For instance, trace one has `A → B`, trace two has `B → A`; the graph will have cycle A ↔ B even though no single request necessarily went A → B → A. Only by inspecting concrete traces and seeing a call path loop back within the same trace do you have evidence of a cyclic call in that flow.

### Distinguishing True Cyclic Calls from Valid Bidirectional Relationships

Two services can call each other in both directions across different business flows without forming a cycle within a single request. For example:

- Service A calls B to fetch information.
- Another workflow starts at B and calls A to sync state.
- A consumer in B emits an event, and a consumer in A handles the event independently.

This is a bidirectional relationship in the graph, not necessarily a synchronous loop. Classify by trace, operation, messaging semantics, and timing. If two services synchronously call each other within the same request path, coupling and latency risks are higher.

### Checking Cyclic Calls in Concrete Traces

When opening a trace, check:

- Spans sharing the same `trace_id` and related parent-child relationships or links.
- `service.name` of each span in execution order.
- `span.kind` to distinguish client, server, producer, and consumer spans.
- Operation names, endpoints, and remote service attributes.
- Whether there is a chain returning to a service that appeared earlier.
- Whether the cyclic call lies on the critical path or is just an asynchronous branch.

Do not conclude solely from span names. A service may call another internal operation of itself; a self-call could be an HTTP loopback, callback, or valid implementation pattern. Check the endpoint and business purpose.

## Detecting Unexpected Dependencies

An unexpected dependency is an edge or communication type inconsistent with approved architecture, access permissions, or expected behavior. Examples:

- A business service begins calling another service's database directly.
- A public-facing service calls an internal provider directly instead of going through an integration management service.
- A new service appears in the graph after a release without existing in architecture diagrams.
- A workload begins calling a metadata service, admin endpoint, or unexpected external system.
- A service adds a call path bypassing an older service, increasing coupling.
- A service sends traffic to a different host/namespace after DNS or service discovery configuration changes.

### Comparing Topology Over Time

To detect new edges, establish a baseline from a normal period and compare against the post-change window.

| Data | Question |
|---|---|
| New node | Did a new service or unfamiliar service name appear? |
| New edge | Is there a caller/callee pair never seen before? |
| Missing edge | Did an old dependency stop being called or is telemetry missing? |
| Sharp weight spike | Is there fan-out, a retry storm, or a traffic shift? |
| New operation | Is a new endpoint or RPC creating a dependency? |
| Environment/version | Does the new edge only appear in one version, namespace, or region? |

Do not automatically treat every new edge as an incident. A release may intentionally add a service or split a dependency. Cross-reference deployment/change records, service owners, and concrete traces before opening an incident.

### Verifying with Span Attributes

A service-level graph may lack enough detail to show which operation created an edge. Open traces and inspect appropriate semantic attributes, such as:

- `service.name` to identify the service emitting the span.
- `span.kind` to distinguish client/server and producer/consumer.
- `server.address` or `server.port` when provided by instrumentation.
- `peer.service` in systems still using legacy compatibility attributes.
- `rpc.system`, `rpc.service`, `rpc.method` for RPC.
- `http.request.method`, `http.route`, `url.full`, or HTTP attributes per semantic convention version.
- `db.system`, `db.namespace`, `db.operation.name` for databases.
- Messaging destination/system attributes for brokers and queues.

Attribute names depend on instrumentation and semantic convention versions. Do not assume all are present; inspect raw span data and use fields actually emitted.

## Assessing Blast Radius

Blast radius is the scope of the system that may be impacted when a node or dependency experiences errors, overload, or behavioral changes. You can start from the failing service and trace in two directions.

### Tracing Backward to Find Affected Callers

If `payment-service` fails, find all direct and indirect callers with paths reaching payment:

```mermaid
flowchart RL
    storefront[storefront] --> checkout[checkout-service]
    mobile[mobile-api] --> checkout
    checkout --> payment[payment-service]
    subscription[subscription-service] --> payment
    payment --> provider[payment-provider]
```

`checkout-service` and `subscription-service` call payment directly. `storefront` and `mobile-api` may be affected indirectly via checkout. This is the potential dependency scope; actual impact still depends on endpoints, timeouts, fallbacks, caches, circuit breakers, and the proportion of requests traversing that path.

### Tracing Forward to Find Downstream Causes

If `checkout-service` is slow, trace forward from checkout to view dependencies:

```mermaid
flowchart LR
    checkout[checkout-service] --> inventory[inventory-service]
    checkout --> payment[payment-service]
    inventory --> invdb[inventory-db]
    payment --> risk[risk-service]
    payment --> provider[payment-provider]
```

These dependencies are investigation candidates. Open slow traces to determine which branch actually lies on the critical path, rather than assuming every dependency is causing the incident.

### Distinguishing Potential Blast Radius from Actual Impact

| Assessment Level | Evidence | Interpretation |
|---|---|---|
| Potential | Path exists in the dependency graph | May be affected if requests use that path. |
| Observed | Traces in the incident window have related spans | Actual requests are traversing that dependency. |
| User-impacting | Error/latency metrics, SLOs, and request volume | Evidence shows users or workflows are impacted. |
| Widespread scope | Multiple callers, regions, endpoints, or tenants affected simultaneously | Incident has broad impact. |

Blast radius cannot be estimated solely by node count in the graph. A dependency with few callers serving a critical payment flow may have higher severity than a service used by many callers for an optional feature.

## Prioritizing Dependencies by Risk Level

When there are many dependencies to investigate, combine topology with traffic and criticality.

| Factor | Question | High-Priority Signal |
|---|---|---|
| Fan-in | How many callers depend on this service? | Many critical services call one node. |
| Fan-out | How many dependencies does a service call? | Many synchronous dependencies on one request path. |
| Traffic | How much volume flows through the edge? | Edge volume spikes sharply or accounts for most requests. |
| Latency | How much time does the dependency take? | Span lies on the critical path and duration increases. |
| Error rate | How many calls fail? | Error spans or retries spike at the same time. |
| Criticality | Which functions depend on the service? | Payments, authentication, core data, or mandatory flows. |
| Isolation | Are there timeouts, circuit breakers, queues, or fallbacks? | Missing limits let errors cascade to callers. |
| Ownership | Are owner and runbook clear? | Dependency has no owner or is unapproved. |

A dependency with high fan-in is a candidate for large blast radius. A service with high fan-out has many points that can cause latency or errors. However, these metrics only assist ranking; combine them with SLOs, concrete traces, and business criticality.

## Workflow for Investigating Cyclic Calls or New Dependencies

1. **Define the incident window:** record start time, end time, environment, region, and deployment versions.
2. **Open System Architecture:** look for new nodes/edges, bidirectional edges, and high fan-in/fan-out nodes.
3. **Compare baseline:** determine whether the edge appeared before the change or only after a release.
4. **Select representative traces:** search for traces containing the suspect caller/callee pair.
5. **Verify within the same trace:** inspect span sequence, `trace_id`, `span_id`, `parent_span_id`, links, and operations.
6. **Classify communication:** synchronous HTTP/RPC, messaging, callback, retry, or batch.
7. **Evaluate critical path:** determine whether the edge increases request latency or errors.
8. **Walk backward and forward on the graph:** list affected callers and potential root-cause dependencies.
9. **Cross-reference other signals:** logs, metrics, deployment events, service mesh telemetry, and network policies.
10. **Document conclusions:** separate observed evidence from hypotheses; state owner, Trace ID, time window, and next actions.

## Example: Detecting a New Dependency After a Release

Before the release, `checkout-service` only called `inventory-service` and `payment-service`. After the release, the graph shows edge `checkout-service → customer-profile-db`.

Investigation workflow:

1. Check release diff and datasource configuration.
2. Find traces of `checkout-service` in the post-release time window.
3. Open client/database spans and check `db.system`, namespace, operation, or actual endpoint.
4. Determine whether the new dependency came from code calling the database directly, a new library, or instrumentation setting the wrong service name.
5. Check whether this is an approved design or an ownership boundary violation.
6. Evaluate access permissions, connection pools, latency, and impact if the database fails.
7. If unintended, roll back or fix the access path through the data-owning service; then monitor the graph to confirm the edge disappears.

The graph helps spot signals; traces and code identify the operation creating the edge. Do not alter architecture solely because the graph shows an unfamiliar edge without verifying its emitting source.

## Example: Assessing Blast Radius When `payment-provider` Is Slow

Suppose the graph shows `payment-service → payment-provider`, while `checkout-service` and `subscription-service` both call `payment-service`.

Two-way assessment:

- **Downstream cause:** open slow traces of `payment-service`, inspect client spans to the provider, retries, timeouts, and network spans if present.
- **Upstream impact:** find traces of checkout and subscription in the same time window to see which requests wait on payment and which endpoints have elevated errors/latency.
- **Isolation:** check circuit breakers, timeout budgets, and fallbacks of `payment-service`. If the provider is slow while payment holds connections open long, callers may exhaust thread/connection pools.
- **Business impact:** cross-reference checkout/payment success rates, subscription renewals, and SLOs. Not every request needs the provider; cached or non-payment flows may continue working.

Incident conclusions should clearly state: which dependency is slow, which spans prove it, which callers are impacted, and actual request percentages. The graph only provides a relationship map; it does not prove all callers are failing.

## Limitations and Biases When Reading Dependency Graphs

| Limitation | Impact | Mitigation |
|---|---|---|
| Sampling | Rare edges may not appear | Check sampling policy and compare with service mesh/metrics. |
| Missing instrumentation | No client/server spans to infer edges | Add instrumentation and context propagation. |
| Inconsistent service names | One service splits into multiple nodes or merges wrongly | Standardize resource `service.name` and deployment metadata. |
| Graph aggregates many traces | Cycles may combine from independent flows | Verify each edge within the same trace. |
| Time window too wide | Hides new dependencies or vanished dependencies | Select windows around releases/incidents and compare multiple ranges. |
| Distributed storage lacks dependency job | Graph empty or stale | Run/monitor aggregation jobs and confirm data is written. |
| Async/messaging | Relationships are not always direct parent-child chains | Inspect producer/consumer context and span links. |
| Retries | One request can generate multiple edges/calls | Distinguish request, attempt, and retry spans. |
| External dependencies | Nodes may show host/peer instead of internal services | Standardize peer names and cross-check DNS/endpoints. |

Notably, an OpenTelemetry trace can be a directed acyclic graph (DAG) due to span links, not just a parent-child tree. Do not force every asynchronous relationship into a simple tree. When investigating fan-in/fan-out workflows, check links and messaging context to understand how branches connect.

## Retrieving Dependency Data via API and Automation

Jaeger has an internal HTTP endpoint `/api/dependencies` accepting `endTs` (epoch milliseconds) and `lookback` (milliseconds), returning edges `(caller, callee, count)`. This endpoint is marked **internal** and subject to change; it is suitable for understanding UI behavior or version-specific manual investigation, but should not be used as a long-term integration contract for external systems.

For programmatic integration, prefer stable APIs documented by Jaeger, notably gRPC `jaeger.api_v3.QueryService` and corresponding schemas of the running version. When implementing custom storage via Remote Storage API, the backend must provide `DependencyReader` so Jaeger can read dependency graphs from storage.

When building an automated unexpected-dependency detection pipeline, save snapshots over time with metadata:

- Time window and environment.
- Caller/callee edges and weights.
- Related application versions or deployments.
- Data source and sampling rate if known.
- Service owner and dependency approval status.

Snapshots can be compared to raise alerts when new edges appear, edges vanish, or weights exceed baseline. Alerts should include sample traces or links to Jaeger UI for operators to verify, avoiding auto-creating incidents from a single unverified edge.

## Dependency and Blast Radius Assessment Checklist

- [ ] Identified the exact time window and environment of the graph.
- [ ] Understood the caller → callee direction of each edge.
- [ ] Distinguished one-hop System Architecture from transitive Deep Dependency Graph.
- [ ] Confirmed dependency aggregation data is available and sufficiently fresh.
- [ ] Compared nodes/edges against baseline prior to release or incident.
- [ ] Checked SCCs/self-loops to detect candidate cycles.
- [ ] Verified cyclic calls in concrete traces, not relying solely on aggregated graphs.
- [ ] Checked operations, span kinds, attributes, and links of suspect edges.
- [ ] Distinguished direct dependencies from transitive dependencies.
- [ ] Walked the graph backward to find potentially affected callers.
- [ ] Walked the graph forward to find dependencies potentially causing errors.
- [ ] Cross-referenced critical path, error rates, latency, and SLOs.
- [ ] Considered sampling, instrumentation, retries, and async propagation.
- [ ] Recorded sample traces, owners, evidence, and hypotheses separately.

## Key Points to Remember

A dependency graph represents caller → callee relationships inferred from traces. System Architecture shows direct edges; Deep Dependency Graph shows transitive dependency paths around a focal service. Cycles in an aggregated graph are signals to investigate, yet only concrete traces confirm a request actually traversed that call loop.

To assess blast radius, follow edges backward to find affected callers and forward to find potentially causative dependencies. Combine topology with traces, critical paths, logs, metrics, deployment history, and SLOs. Always account for sampling, missing instrumentation, time windows, and dependency aggregation that can leave a graph incomplete or stale.

## References

- [Jaeger v2.23 – Features: Topology Graphs](https://www.jaegertracing.io/docs/2.23/features/): System Architecture and Deep Dependency Graph, limitations of one-hop and transitive graphs.
- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): service dependency graph, internal `/api/dependencies` endpoint, and Remote Storage API.
- [Jaeger v2.23 – Frequently Asked Questions](https://www.jaegertracing.io/docs/2.23/faq/): causes of empty Dependencies page and building dependency data for distributed storage.
- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): service maps and aggregation jobs in production environments.
- [OpenTelemetry – Traces](https://opentelemetry.io/docs/concepts/signals/traces/): traces, spans, parent-child, and links in a directed acyclic graph.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): standard attributes for identifying HTTP, RPC, database, and messaging dependencies.
