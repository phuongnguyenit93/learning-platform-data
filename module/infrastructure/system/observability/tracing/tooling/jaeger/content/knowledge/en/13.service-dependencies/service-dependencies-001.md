# System Architecture Diagram and the Meaning of One-Hop Dependency Edges

In Jaeger v2, a trace shows which spans a request passed through, while a service architecture diagram helps show direct calling relationships between services across multiple traces. When viewing the diagram, each node typically represents a service or a component identified in the tracing data; each directed edge represents a direct dependency relationship from the caller to the callee. A one-hop dependency edge answers the question: "Which services does Service A directly depend on?" It does not mean A directly depends on every component reachable through multiple hops.

This diagram is useful for understanding the impact scope when a service encounters an incident, identifying dependencies to check, and guiding trace investigation. However, the dependency diagram is inferred from telemetry collected over a period of time. It is not a complete blueprint of every network connection, every code path, or every business relationship. If a service has not been instrumented, spans are sampled out, or metadata is inconsistent, an edge may not appear even though the dependency still exists.

## 1. Two Types of Diagrams Often Confused

When referring to System Architecture, it is necessary to distinguish between a Jaeger component deployment diagram and a dependency diagram among observed services.

**The Jaeger architecture diagram** describes the components of the tracing system and the path of telemetry:

~~~text
Instrumented application
          |
          | OTLP
          v
Jaeger v2 / Collector pipeline
          |
          v
Storage backend
          |
          v
Jaeger Query API
          |
          v
Jaeger UI
~~~

This diagram answers how trace data flows through receivers, processors, exporters, storage, and query.

**The service dependency diagram** describes how services in the application system call one another:

~~~text
web-frontend
     |
     v
checkout-api -------> inventory-api
     |
     v
payment-api --------> payment-database
~~~

This diagram answers which service calls which service in the observed data. The two diagrams serve different purposes: the Jaeger diagram helps operate the tracing platform; the dependency diagram helps understand the runtime architecture of the application.

A screen or report may combine both types of information, but a collector or storage node should not be interpreted as a business service if the data does not state so.

## 2. Nodes and Edges in a Dependency Diagram

### Node

A node typically represents a service identified via a resource attribute such as `service.name`. For example:

- web-frontend
- checkout-api
- inventory-api
- payment-api
- pricing-service

Service names should be stable by logical deployment unit. Pod names, container IDs, hostnames, or process IDs should not be used as `service.name`, because each rollout may create new nodes and fragment the diagram.

If `service.name` is missing or inconsistent, a single service may appear as multiple different nodes. For example, for the same payment service, some places may send `payment`, others `payments-api`, and others `payment-service`. Before analyzing topology, normalize resource attributes and verify data from application versions.

### Directed Edge

An edge A → B represents a relationship in which service A calls or sends work to service B according to the collected telemetry. The edge direction goes from caller/source to callee/target. For example:

~~~text
checkout-api  ------>  inventory-api
     A                    B
   caller               callee
~~~

This does not mean `inventory-api` calls back `checkout-api`. If both A → B and B → A exist, they are two separate directed relationships and each call flow must be examined individually.

In synchronous traces, the relationship is typically represented by a CLIENT span on the calling side and a SERVER span on the receiving side sharing the same trace context. Parent-child spans, remote service attributes, and peer information can help identify the services at both ends. How dependency records are generated depends on the configured analysis mechanism and storage.

Not every parent-child relationship is an edge between two services. An internal child span within the same service may only represent a code operation or database instrumentation; service identities at both ends must be determined before interpreting it as a dependency between services.

## 3. What Does a One-Hop Dependency Edge Mean?

A one-hop dependency is a direct relationship from a node to its adjacent node. If A calls B, A has a one-hop dependency on B. If B calls C, A may indirectly depend on C through B, but A does not have a one-hop edge to C merely because the path A → B → C exists.

~~~text
        one hop             one hop
A ----------------> B ----------------> C

A directly depends on B.
A indirectly depends on C through B.
Do not infer edge A ----------------> C.
~~~

This distinction is important when analyzing blast radius:

- An incident in B can directly affect A if A is calling B.
- An incident in C can affect B, and then propagate to A if B cannot handle the error or has no fallback.
- A does not necessarily have a direct network connection to C.
- An API change in C may impact A through B, but that is a multi-hop relationship.

A one-hop edge represents a directly observed relationship in traces, not the entire transitive dependency path. When needing to examine multi-tier impact, follow consecutive edges rather than creating a shortcut edge yourself.

## 4. Reading the Diagram by Call Direction

When opening a dependency diagram, read following the direction of the arrows:

1. Select the service node under investigation.
2. Identify outgoing edges: services that this node calls directly.
3. Identify incoming edges: which services are calling this node.
4. Open a representative trace to confirm the call direction and corresponding spans.
5. Follow edges further from direct dependencies if multi-hop impact needs to be examined.

For example:

~~~text
             web-frontend
                  |
                  v
              checkout
              /      \
             v        v
        inventory   payment
                       |
                       v
                    database
~~~

From the diagram:

- checkout has two one-hop dependencies: inventory and payment.
- payment has a one-hop dependency to database.
- checkout has an indirect dependency relationship to database through payment.
- web-frontend calls checkout directly.

If database is slow, payment may experience increased latency and prolong checkout. If checkout has a timeout or fallback, the impact observed at web-frontend may differ from the case where checkout waits on payment indefinitely. The diagram shows the call path; traces and application logic show how requests handle errors.

## 5. What Do Edges Show and What Can They Not Show?

Depending on how dependency data is built and the UI version, edges may be annotated with aggregated information such as call count, latency, or errors. Check the labels and legend of the interface in use before interpreting them.

| Information on Edge | How to Understand | Limitations |
|---|---|---|
| Call count | Number of calls observed in the data window | May be affected by sampling, retries, and collection timing |
| Error count/rate | Number or rate of calls with errors as defined by the data source | Not all application errors are marked with status ERROR |
| Latency | Aggregated duration for the call relationship | May be client duration or another aggregation method; source must be verified |
| Direction | Caller to callee | Does not represent a separate response path if telemetry does not create that edge |
| Service labels | Service identity at both ends | Depends on the quality of `service.name` and resource metadata |

A thick edge or one with a large count usually indicates a more frequently observed relationship according to the UI's visualization method. Do not infer exact throughput, p95, or error rate solely from line thickness if the interface does not clearly define it.

A dependency diagram does not directly show:

- The number of running replicas or pods.
- All open TCP connections.
- Internal data flows within a service.
- API contracts or data ownership relationships.
- Dependencies that have not yet appeared in collected traces.
- Indirect relationships if no call path is observed.

## 6. From Spans to Dependency Edges

To understand an edge, open a trace containing the corresponding call. In a synchronous HTTP call, you can usually find:

- A CLIENT span on the calling service.
- A SERVER span on the receiving service.
- A shared Trace ID propagated through the request.
- A Parent span ID and context relationship.
- `service.name` in the resource of each span.
- Attributes describing peer, HTTP method, route, or RPC method.
- Status and events recording errors if any.

For example:

~~~text
Trace ID: T

checkout-api
  Span: POST /checkout
    CLIENT span: POST /inventory/reserve
       |
       | trace context propagated
       v
inventory-api
  SERVER span: POST /inventory/reserve
~~~

This is clearer evidence for the edge `checkout-api → inventory-api` than merely seeing the two services appear in the same trace. Having the same Trace ID does not automatically prove service A directly calls service B: two services may appear in the same asynchronous flow, through a message broker, or through an intermediate component.

With RPC, message queues, or event-driven architecture, relationships may be represented by producer/consumer spans and span links rather than a simple CLIENT/SERVER pair. Check span kind, messaging attributes, and links before interpreting an edge as a synchronous request.

## 7. Direct Dependencies via HTTP, RPC, and Message Broker

### Synchronous HTTP or RPC

The calling service sends a request to the receiving service. The edge is usually read in the direction caller → callee. Client-side latency may include network time, queueing, server processing, and waiting for the response. Compare the CLIENT span with the corresponding SERVER span to analyze the difference.

### Message Broker

A producer sends a message to a broker; a consumer receives and processes it later. The diagram may represent producer → consumer or render the broker as a separate node, depending on the data and how dependencies are calculated. This is not necessarily a synchronous call: the producer may finish before the consumer starts.

### Database or External Dependency

A database span can show a service calling a database. The diagram may show the database as a node or only record a dependency attribute depending on the data source. Do not treat a database as a microservice just because it appears in the topology. Distinguish services, databases, caches, brokers, and external APIs by metadata and span kind.

## 8. Time Window and Data Building the Diagram

A dependency diagram is a statistical snapshot of a time period. When changing the time range, nodes and edges may appear or disappear:

- Dependencies only called during peak hours may not appear in a quiet window.
- A newly deployed service may not yet have enough traces to create an edge.
- Sampling may cause the observed call count to be lower than actual requests.
- Retention or indexing may make older data unavailable.
- Changing `service.name` may cause an old edge to split into two new edges.

When comparing two diagrams, use the same window length, the same timezone, and environmental conditions. For example, comparing 30 minutes before and after a deployment can be useful, but record exact UTC timestamps and verify that both windows have comparable traffic.

A diagram only reflects telemetry that the system has retained. If SDK head sampling drops most traces, an infrequently appearing edge does not necessarily mean the dependency is rarely called. If tail sampling only retains error traces, the diagram may be biased toward call paths that generate errors.

## 9. Service Name and Metadata Determine Topology Quality

A diagram is meaningful when node identities are consistent. Set `service.name` to the logical service name and keep that value across pods/replicas. Use additional resource attributes to distinguish environment, namespace, and instance:

~~~text
service.name = checkout-api
deployment.environment.name = production
service.namespace = commerce
service.instance.id = checkout-api-7d9f8c6b5f-k2m4p
~~~

`service.name` is used to group instances into a logical service; `service.instance.id` is used to distinguish instances. Do not append the instance ID into `service.name` if the goal is to view topology at the service level.

If the same service is deployed across multiple environments, filter by environment or tenant when analyzing. If production and staging are merged, the diagram may create edges that do not exist within the same actual environment.

Peer attributes such as `peer.service` or `server.address` can assist in identifying dependencies, but names and semantics depend on the instrumentation and semantic conventions in use. Do not treat an arbitrary attribute as a reliable service identity if it has not been standardized.

## 10. Distinguishing Direct Edges from Transitive Relationships

Suppose the topology is:

~~~text
frontend -> checkout -> payment -> payment-db
                    \
                     -> inventory -> inventory-db
~~~

The one-hop dependencies are:

- frontend → checkout
- checkout → payment
- checkout → inventory
- payment → payment-db
- inventory → inventory-db

The indirect relationships are:

- frontend to payment via checkout.
- frontend to inventory via checkout.
- checkout to payment-db via payment.
- checkout to inventory-db via inventory.

If a report states "frontend depends on payment-db", it must clarify that this is an indirect dependency via checkout and payment. If it states "frontend has an edge to payment-db", that implies a direct call which must be proven by traces.

The graph may contain cycles, for example A → B and B → A. Cycles may originate from callbacks, reverse calls, orchestration, or bidirectional dependency design. This does not automatically prove a bug; you must open traces and inspect actual call flows, frequency, and the potential for infinite loops.

## 11. Using One-Hop Dependencies to Assess Blast Radius

When a service encounters errors, one-hop edges help list the services to check first.

For example, `payment-api` is experiencing increased latency:

1. Check incoming edges to `payment-api` to identify direct callers such as `checkout-api`.
2. Check outgoing edges from `payment-api` to identify direct dependencies such as `payment-db` or `fraud-check`.
3. Open traces from `checkout-api` to identify which span the caller is waiting on `payment-api`.
4. Open traces on the `payment-api` side to find slow or failing spans in downstream dependencies.
5. Follow edges further when multi-hop impact needs to be determined.

Do not conclude that all upstream nodes are affected equally. One caller may use a short timeout, another may have retries, and another may have a cache or fallback. The diagram identifies potential connectivity; traces and application configuration show the actual degree of impact.

## 12. Finding New Dependencies or Unusual Edges

A newly appearing edge may reflect:

- A new feature starting to call another service.
- A changed endpoint or service discovery configuration.
- New instrumentation revealing a previously unobserved dependency.
- `service.name` being changed or standardized.
- A retry or callback flow creating a new relationship.
- An unexpected dependency added to a code path.

When seeing an unusual edge:

1. Record both nodes, the edge direction, and the time range.
2. Open a representative trace to confirm caller/callee.
3. Inspect operation, span kind, resource attributes, and peer metadata.
4. Compare with application versions or deployment timestamps.
5. Determine whether the edge appears in production, staging, or multiple environments.
6. Check whether sampling and trace volume are sufficient to draw conclusions.

Do not delete an edge from the diagram just because a node name looks unfamiliar. First determine whether it is a real service, database, broker, external API, or a node created due to inconsistent metadata.

## 13. Jaeger v2 and Data Serving Dependency Diagrams

Jaeger v2 focuses on ingesting, processing, storing, and querying traces through configured components. The ability to display System Architecture or a service dependency graph depends on the UI version, Query service, storage backend, and how dependency data is generated/provided in the deployment.

In some architectures, dependency data is generated from stored spans by a separate job or pipeline; in other architectures, an analytics component may generate dependency records while processing traces. Therefore:

- Confirm whether the current deployment supports dependency graph APIs or views.
- Confirm whether the backend stores or provides dependency data as required by queries.
- Confirm that the job/pipeline generating dependency data has run and is up to date for the time range.
- Verify components and schemas match the exact Jaeger v2 release.
- If the UI has trace search but no graph, do not infer that trace ingestion failed; dependency data generation may not be set up or configured yet.

Do not assume a minimal Jaeger v2 configuration always automatically generates a service dependency graph. Check the deployed architecture and release-specific documentation before promising the feature to users.

## 14. Workflow for Analyzing an Edge in Jaeger

When selecting an edge A → B:

1. Record source service A and target service B.
2. Record the time range, environment, and diagram filters.
3. View aggregated information on the edge if provided by the UI, such as call count, latency, or errors.
4. Find a representative trace containing a span from A calling B.
5. Confirm the CLIENT span in A and SERVER span in B if present.
6. Cross-reference Trace ID, parent span ID, operation, and resource attributes.
7. Check errors and latency on the calling span, receiving span, and downstream dependencies.
8. Determine whether this is one-hop or just part of a multi-hop dependency path.
9. Compare with the time period before/after system changes.
10. Document the conclusion along with specific trace evidence.

If an edge has no representative trace, check the dependency data source, sampling, retention, and time range. Do not infer a relationship solely because two nodes appear together in a diagram or in the same trace.

## 15. Common Interpretation Mistakes

| Misinterpretation | Why It Is Wrong | Correct Interpretation |
|---|---|---|
| A → B means B calls A | Reading edge direction backward | Arrow goes from caller A to callee B |
| A → B → C means A directly calls C | The second edge is the relationship B → C | A indirectly depends on C through B |
| No edge appears means no dependency exists | Instrumentation, sampling, or dependency data may be missing | Check traces and collection configuration |
| Two services in the same trace must directly call each other | The trace may contain messages/events or async relationships | Inspect span kind, context, links, and operation |
| Edge thickness is exact throughput | It may only be an aggregated figure or visualization | Read the UI's legend and metric source |
| A node is a pod | Nodes are usually grouped by service identity | Distinguish `service.name` and `service.instance.id` |
| The diagram is a complete network map | It only reflects relationships inferred from telemetry | Combine service graph with network/service discovery |
| Every indirect dependency is a direct edge | Transitive relationships are not one-hop calls | Follow each edge and explicitly note hop count |

## 16. System Architecture Reading Checklist

Before using the diagram to make decisions:

- Determine whether you are viewing the Jaeger architecture diagram or the application dependency diagram.
- Read the caller → callee edge direction correctly.
- Distinguish one-hop dependencies from indirect dependencies.
- Check `service.name` and environment of both nodes.
- Confirm the edge has representative traces and appropriate span kinds.
- Read the legend to understand call count, latency, and error metrics if present.
- Check time range, timezone, sampling, and retention.
- Consider synchronous HTTP/RPC and asynchronous message-driven flows differently.
- Do not treat the diagram as a complete network map or dependency inventory.
- Record Trace IDs and evidence before concluding blast radius.

## 17. Conclusion

The System Architecture diagram and the service dependency diagram provide visibility into the system at two different levels. The Jaeger diagram describes the path of telemetry through receivers, pipelines, storage, and query; the dependency diagram describes how services call one another according to collected traces. In the dependency diagram, an edge A → B is a one-hop relationship from caller A to callee B. A path A → B → C indicates that A indirectly depends on C via B, not that A calls C directly.

Use the diagram to guide investigation, then open traces to confirm spans, trace context, service identity, and call direction. Combine time range, sampling, metadata, and dependency data to assess topology reliability. Reading hop by hop helps identify direct dependencies, trace multi-tier impacts, and avoid confusing an observed diagram with a complete blueprint of the system.
