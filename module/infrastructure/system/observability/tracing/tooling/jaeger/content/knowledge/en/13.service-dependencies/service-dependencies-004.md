# Why Two Edges A–B and B–C Do Not Prove an A–B–C Flow

In the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module, this lesson explains how to interpret service dependency graphs and verify an end-to-end path using traces. Jaeger v2 ingests traces via OpenTelemetry/OTLP, processes data in the Collector pipeline, stores it, and provides querying capabilities. Service graphs help identify pairs of services that exchange data, but a path consisting of multiple edges does not automatically prove that all those edges appear in the same request or the same business journey.

Suppose the graph shows A calls B and B calls C. We have two observations: communication has occurred between A and B; communication has occurred between B and C. To conclude there is a flow A → B → C, we need evidence that within the same trace, the operation B receives from A has a causal relationship with the operation where B calls C. Two edges in an aggregated graph typically only describe relationships observed in the selected dataset and time window. They do not necessarily retain whether the two relationships belong to the same trace, the same request, or the same execution branch.

## 1. Service Graphs and Trace Paths Are Two Types of Evidence

A service dependency graph represents services and the communication relationships observed between them. A directed edge A → B usually means telemetry shows A as the calling or sending side and B as the receiving side, as determined by the graph-building pipeline. Edges may include aggregated request counts, errors, or latency.

A trace represents a single specific execution. A trace consists of spans sharing a Trace ID and having parent-child relationships or span links. When viewing a trace, operators can inspect which operations a specific request passed through, which span called which span, and whether branches ran in parallel.

| Evidence | Question Answered | What It Does Not Automatically Prove |
|---|---|---|
| Edge A → B on the service graph | Communication from A to B was observed in the dataset | A specific request from A continued to C |
| Edge B → C on the service graph | Communication from B to C was observed in the dataset | The exact request B received from A was the one that called C |
| Two edges A → B and B → C | The graph has a structural path through B | The two edges belong to the same Trace ID, same operation, or same branch |
| Trace containing spans of A, B, and C | The spans are present in the same trace | Parent-child relationships necessarily form an A → B → C chain |
| Span tree showing A calls B and B's span calls C | There is causal relationship instrumented along that chain | Every request of A goes through B then C |

The core point is distinguishing **graph adjacency** from **causal relationship in a single execution**. An aggregated graph answers which services interact with which services in the observation set. A trace answers how a specific request unfolded.

## 2. Why Two Edges Can Come from Different Requests

Service graphs are typically aggregated from multiple spans or multiple traces over a period of time. Consequently, edge A → B may be generated from one group of requests, while edge B → C comes from a different group of requests.

For example, within the same 10-minute window:

- A request from A calls B to look up order status. B finishes processing and returns the result without calling C.
- A background task initiated by B calls C to synchronize data. This task did not originate from A's request.
- Another request from a service D also calls B, after which B calls C to handle separate business logic.

The aggregated graph still has both edges A → B and B → C. However, there is no evidence that the first request from A went through C.

~~~text
Trace T-101                         Trace T-202

A                                  B (scheduled-job)
└── A calls B                      └── B calls C
    └── B handles request              └── C handles sync

Aggregated graph in the same window:
A ─────> B ─────> C
~~~

The path A → B → C in the final figure is a path on the aggregated dependency graph. It is not a trace stitched together from two separate traces. If you use the graph to conclude A directly depends on C in all requests, you may design deployment order incorrectly, misjudge blast radius, or misdiagnose the root cause of latency.

## 3. Even Sharing a Trace ID Is Not Enough to Conclude an A–B–C Chain

Finding spans of A, B, and C under the same Trace ID is stronger evidence than two aggregated edges, yet you still need to read the relationships between the spans.

A trace can contain multiple parallel branches. For instance, A calls B while simultaneously launching another branch; a task involving B or C might be linked to the trace via a span link or context propagated in an asynchronous model. Spans sharing a Trace ID do not necessarily form a parent-child chain A → B → C.

To verify a typical synchronous chain, you need to see the corresponding relationship:

~~~text
Trace ID: T-303

A
└── A.client → B
    └── B.server
        └── B.client → C
            └── C.server
~~~

In this pattern:

1. A's client span represents the call from A to B.
2. B's server span receives the call and links to A's client span.
3. While processing that request, B creates a client span for the call to C.
4. C's server span receives the call from B's client span.

The shared Trace ID identifies the same trace. The Parent Span ID indicates direct parent relationships. To confirm the path, check that client/server spans are properly paired and the span tree nests according to the expected chain.

If A and B appear together in a trace but B's span calling C is an independent branch, it should not be described as B handling A's request and then calling C. It might be a different task linked to the trace or a parallel branch. When relationships are represented by span links, a link indicates contextual relatedness but does not mean the linked span is a direct child or part of a synchronous call chain.

## 4. How to Check Causal Relationships in a Trace

When you need to prove an A → B → C flow, open the specific trace in Jaeger and inspect from the root span down each level.

| Field to Check | What to Confirm |
|---|---|
| Trace ID | Spans belonging to the same trace share the same Trace ID |
| Span ID | Each span has its own identifier for cross-referencing |
| Parent Span ID | The receiving or calling span has the expected parent relationship |
| Service name | Resource attribute correctly identifies A, B, and C |
| Span kind | Distinguish `CLIENT`, `SERVER`, `PRODUCER`, `CONSUMER`, or `INTERNAL` sides |
| Operation name | Identify the actual operation at each service |
| Start time / End time | Determine order and overlap intervals of operations |
| Span links | Recognize asynchronous or multi-source links without mistaking them for parent-child |

For HTTP or RPC, a common check is matching the CLIENT span on the calling side with the SERVER span on the receiving side. Context is propagated via W3C Trace Context, usually with the `traceparent` header. If propagation is configured properly, the receiving span can continue the trace and have the appropriate parent relationship to the calling span.

For messaging, producer and consumer may be linked via message context. Depending on the processing model, the consumer span may continue the trace or be connected via a span link. Do not impose synchronous parent-child relationships on all queue systems, especially when consumers process batches or multiple messages from multiple traces.

If a trace lacks sufficient spans or Parent Span IDs do not match, inspect sampling, context propagation, instrumentation, and export pipelines. Do not infer relationships solely from service names or from two services appearing together in one trace.

## 5. Example: Two Edges Exist Without an A–B–C Request

An e-commerce system has three services:

- A is `checkout-api`.
- B is `order-service`.
- C is `notification-service`.

Over a time window, the graph shows A → B and B → C.

Trace inspection reveals two situations:

**First trace — checkout request**

~~~text
Trace ID: T-410

checkout-api (A)
└── POST /orders (CLIENT)
    └── order-service (B)
        └── POST /orders (SERVER)
            └── validate-order (INTERNAL)
~~~

Order service validates the order and returns a response. The trace has no span calling `notification-service`.

**Second trace — order event processing**

~~~text
Trace ID: T-987

order-service (B)
└── order.created (PRODUCER)
    └── message broker
        └── notification-service (C)
            └── order.created (CONSUMER)
~~~

The second trace demonstrates a message publish and consume flow. Edge B → C is observed from messaging activity. This is a different trace, with a different Trace ID from the checkout request.

The aggregated graph may display:

~~~text
checkout-api (A) ─────> order-service (B) ─────> notification-service (C)
~~~

Correct reading:

- A called B in the checkout request.
- B emitted an event that C received and processed.
- Both relationships were observed within the same time window.
- There is no evidence yet that request A called B and waited for C to process within the same synchronous journey.

In practice, an event published after saving an order may be part of the overall business process. However, if you want to prove a relationship between the checkout request and notification processing, you need to inspect context propagation mechanisms, Trace IDs, span links, or a properly managed business correlation identifier. A two-edge graph does not supply that evidence by itself.

## 6. Reading Edges Correctly in a Service Graph

An edge on a service graph depends on how the graph-building pipeline works and which span types are supported. For request/response communication, edges are usually inferred from caller and receiver spans. For messaging, edges may represent producer/consumer or relationships supported by the connector. Therefore, before interpreting an edge, know what kind of telemetry created it.

Factors to inspect:

**Edge Direction**

A → B generally describes A calling or sending to B. Do not reverse it to B calls A just because B has a server span or because B's operation name appears in the trace. Check the legend, labels, and conventions of the interface being used.

**Communication Type**

HTTP/RPC, database, messaging, and internal spans do not have the same dependency meaning. An edge to a database may represent a relationship between a service and a storage system, whereas a messaging edge represents asynchronous sending/receiving. Do not treat every edge as a synchronous call that can lie on the request's critical path.

**Time Window**

Edge A → B observed in 10:00–10:05 and edge B → C in 10:05–10:10 may reflect two different periods. If the graph merges both intervals into one picture, the connecting path does not prove both edges coexisted at one point in time or within the same request.

**Service Identity**

Nodes are usually grouped by a resource attribute such as `service.name`. If multiple environments use the same service name, the graph may merge different instances or environments. Conversely, inconsistent service names can split one service into multiple nodes. Check environment, namespace, cluster, and other resource attributes if the pipeline emits them.

**Sampling and Missing Data**

The graph only reflects telemetry data that has been collected and processed. Head sampling may drop traces at the SDK; Collector processors may filter data; export failures or missing instrumentation may prevent certain edges or spans from appearing. Not seeing an edge does not prove a dependency does not exist; seeing an edge does not prove every request passes through it.

## 7. Service Graphs in Jaeger v2 and Data Sources

Jaeger v2 relies on the OpenTelemetry Collector to ingest and process telemetry. Rendering a service graph depends on how the deployment generates and supplies graph data. Some architectures use a service graph connector or a span-processing component to generate metrics about inter-service relationships, then send metrics to a backend and visualization UI. Detailed traces remain the source to open when verifying a specific request.

Therefore, distinguish between:

- **Trace storage/query:** stores and queries trace spans for analyzing an individual execution.
- **Service graph data:** aggregated data on relationships between services, typically used for observing traffic, errors, and latency across edges.
- **Metrics:** time-window aggregated figures that may not retain Trace IDs or Parent Span IDs of individual requests.

A relationship chart may pull data from metrics while a trace pulls from trace storage. These two sources may share the same telemetry input but differ in granularity, retention, and sampling. Do not assume clicking an edge can always uniquely recover a representative trace unless the deployment has an explicit linking mechanism.

If the service graph connector needs to pair client/server or producer/consumer spans, spans must contain sufficient service identity information and required context. Missing one side, missing resource `service.name`, or unpropagated context can result in incomplete edges or classification as unknown. Check connector configuration, metrics and trace pipelines, and the backend queried by the service graph UI.

## 8. Workflow to Prove or Disprove an A–B–C Flow

When a diagram shows A → B → C and you need to know whether it is an actual business flow, follow these steps:

1. **Lock the observation scope.** Record the time range, cluster, namespace, environment, and data source of the service graph.
2. **Confirm each edge.** Open details for edges A → B and B → C if the UI supports it; note communication type, request count, errors, and latency.
3. **Select a concrete request.** Use a Trace ID from logs, trace links, or matching search criteria. If no Trace ID is available, search by service, operation, time, and instrumented attributes.
4. **Open the trace in Jaeger.** Check whether the trace contains spans from A, B, and C.
5. **Inspect the span tree.** Confirm whether B's span receiving from A is related to B's span calling C. Check Parent Span ID, span kind, and `service.name`.
6. **Check parallel branches and span links.** If B calls C in an independent branch or via messaging, describe the relationship type accurately rather than concluding a synchronous chain.
7. **Compare multiple traces.** Determine whether the A–B–C flow repeats, occurs only for one operation, or only appears in certain environments.
8. **State the level of evidence clearly.** Separate aggregated edges observed, concrete traces verified, and hypotheses about business relationships.

You can use the following verification table to record findings:

| Question | Evidence Needed | Conclusion When Evidence Is Missing |
|---|---|---|
| Does A call B? | CLIENT span of A paired with SERVER span of B or equivalent communication telemetry | Only note edge A → B on the graph |
| Does B call C? | CLIENT span of B paired with SERVER span of C or equivalent communication telemetry | Only note edge B → C on the graph |
| Are both in the same trace? | Shared Trace ID and corresponding spans appearing together | The two edges may come from two different traces |
| Does B call C while handling A's request? | Parent Span ID and span tree show B's span calling C is nested under B's span receiving A's request | Causal relationship not yet proven |
| Is this a common flow? | Multiple representative traces of the same operation and conditions yield consistent results | Only draw conclusions for the inspected trace |

## 9. Distinguishing Synchronous Paths, Asynchronous Paths, and Business Relationships

An A → B → C flow can take several forms:

**Synchronous Path**

A calls B via HTTP/RPC; B processes the request and calls C before returning a result. In traces, B's span calling C is usually a descendant of B's span receiving the request. This is appropriate evidence to state that request A went through B and called C.

**Asynchronous Path**

A calls B; B writes data and publishes a message; C receives the message later. The business journey may be related, but request A may have already completed before C runs. Trace context may be passed via the message or span links may be used to connect the work. Do not describe this as a synchronous call chain or assume C's duration adds to A's response time.

**Business Relationship Without Direct Calls**

A and C may participate in a single process via events, schedulers, or workflow engines. A service graph may have a path through B in the dataset, yet the business relationship must be verified via traces, event context, or appropriate correlation. A path on a graph does not replace a workflow model.

Proper classification prevents misjudging dependencies and blast radius. If C only processes asynchronously after B emits an event, an incident in C may delay notifications without necessarily causing request A to time out. If B calls C synchronously on the critical path, errors in C can directly impact A's latency or availability.

## 10. Common Premature Conclusions

| Premature Conclusion | Why It Lacks Sufficient Basis | Accurate Interpretation |
|---|---|---|
| Since A → B and B → C exist, A always depends on C | The two edges may come from different requests or traces | Both relationships were observed; check concrete traces |
| A, B, and C appear in one trace, so it must be a chain | They could be in parallel branches or connected via span links | Check Parent Span ID and span tree |
| B has an edge to C, so every operation of B calls C | Dependency may only occur for a specific operation or condition | Analyze by operation and request group |
| No A → C edge visible, so A cannot relate to C | A may call indirectly via B or telemetry may be missing | Inspect traces and instrumentation completeness |
| C does not appear in the trace, so C did not process the request | Sampling, propagation, or export may cause missing spans | Check telemetry layers and correlated logs |
| Edge with high latency proves B slows down A | Aggregated edges do not show impact on individual requests | Open traces and determine whether the edge lies on the critical path |
| The service graph is a business flow diagram | The graph typically describes observed communication relationships | Use traces or workflow telemetry to prove business flows |

When reporting, use language that reflects the exact evidence. For example: "Within a 15-minute window, telemetry recorded edges A → B and B → C" is a graph-based statement. Only after inspecting traces and confirming span relationships should you write: "Trace T shows a request from A passing through B and B calling C."

## 11. Checklist for Verifying a Service Path

- [ ] Recorded the time range, cluster, namespace, and environment of the graph.
- [ ] Identified whether edges are synchronous communication, messaging, or another relationship type.
- [ ] Did not infer a single A–B–C request solely from aggregated edges A–B and B–C.
- [ ] Selected concrete traces for verification.
- [ ] Cross-referenced Trace IDs of the spans under inspection.
- [ ] Parent Span IDs demonstrate causal relationships along the expected chain.
- [ ] Span kind and `service.name` are read accurately on both calling and receiving sides.
- [ ] Span links and parallel branches are not mistaken for parent-child relationships.
- [ ] Sampling, propagation, and export pipelines are considered when traces miss spans.
- [ ] Distinguished synchronous flows from asynchronous processing.
- [ ] Compared multiple traces before generalizing into a common dependency.
- [ ] Report separates what was observed, what was verified, and remaining hypotheses.

Two edges A → B and B → C prove that the graph recorded two service relationships in its dataset. They do not yet prove both relationships belong to the same request or the same causal chain. To affirm an A → B → C flow, open concrete traces and check Trace ID, Parent Span ID, span kind, and execution branches; for messaging or asynchronous workflows, properly identify span links and time boundaries. This approach makes the service graph an investigative roadmap, while traces provide evidence for each actual journey.
