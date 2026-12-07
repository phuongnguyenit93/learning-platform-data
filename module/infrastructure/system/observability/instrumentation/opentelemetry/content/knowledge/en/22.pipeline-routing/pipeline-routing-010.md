# Avoiding Processing Loops, Duplicate Sends, and Orphan Branches

The OpenTelemetry Collector organizes data into pipelines by signal. Each pipeline receives telemetry from receivers, processes it through processors, and forwards it to exporters. When sharing data across multiple backends or converting from one signal to another, configurations can form a graph of multiple pipelines and connectors. Without careful control over this graph, the same record can be sent multiple times, data can loop back into a previously visited branch, or a connector can emit an output branch with no receiving pipeline.

For Java/Spring Boot applications, a single OTLP receiver can ingest spans, metrics, and logs and route each signal into its corresponding pipeline. From there, traces can go to a tracing backend while also passing through the spanmetrics connector to produce metrics; logs can branch to different destinations after applying data-protection policies. Every branch must have an explicit purpose, processors, and consumer.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Data Linking and Routing chapter. It explains how to read a pipeline graph, fan-out/fan-in, connectors, how to detect loops, duplicate sends, and orphan branches, and a topology verification workflow before deployment.

## 1. The data flow model through the Collector

A pipeline processes one signal type: traces, metrics, or logs. Basic structure:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch: {}

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

Data flows in order:

1. Receivers ingest data from applications or other sources.
2. Processors perform transformation, filtering, sampling, or batching.
3. Exporters send data to a backend or a connector.
4. If an exporter is a connector, the connector can pass data to another pipeline via its receiver side.

~~~mermaid
flowchart LR
    A["Source"] --> B["Receiver"]
    B --> C["Pipeline: signal"]
    C --> D["Processors"]
    D --> E["Exporters"]
    E --> F["Backend"]
~~~

Each component has an ID. Pipelines reference IDs declared in their respective sections. Simply declaring a receiver or exporter in YAML is not enough for it to participate in the data flow; a pipeline must use that component.

## 2. Reading pipelines as a directed graph

A Collector configuration can be modeled as a graph:

- Source nodes: applications, agents, Prometheus targets, or files.
- Receiver nodes: entry points bringing data into the Collector.
- Pipeline nodes: processing chains for a signal.
- Connector nodes: bridges between pipelines.
- Exporter/backend nodes: final receiving endpoints.

Each edge represents data direction. A normal pipeline flows from receivers through processors to exporters. A connector creates an edge from a source pipeline to a destination pipeline.

~~~mermaid
flowchart TD
    A["OTLP receiver"] --> B["Traces pipeline"]
    B --> C["Batch processor"]
    C --> D["OTLP traces exporter"]
    C --> E["Spanmetrics connector"]
    E --> F["Metrics pipeline"]
    F --> G["Batch processor"]
    G --> H["Metrics backend"]
~~~

A graph is maintainable when every branch answers three questions:

1. Which receiver does data start from?
2. Which processors act on data along this branch?
3. Which exporter/backend does data terminate at, or which pipeline does a connector hand it off to?

If any of those three cannot be determined, inspect the configuration for unwired components or branches without consumers.

## 3. Fan-out: one source splitting data into multiple branches

Fan-out occurs when the same data is sent to multiple pipelines or exporters. This is valid when intentional—such as sending traces to a primary backend while simultaneously generating aggregated metrics.

### 3.1 One pipeline with multiple exporters

A pipeline can reference multiple exporters. Each exporter receives the data of that pipeline:

~~~yaml
exporters:
  otlp/primary:
    endpoint: traces-backend:4317
  otlp/archive:
    endpoint: archive-gateway:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/primary, otlp/archive]
~~~

This configuration sends the same set of traces to two destinations. This is intentional multi-destination delivery, not load balancing. Each exporter needs its own capacity, timeout, retry, and security policy evaluation.

If two differently named exporters point to the same backend/tenant, the backend may receive duplicate records. Verify endpoints, tenants, routing headers, and ingestion paths before assuming two exporters are harmless.

### 3.2 One receiver used by multiple pipelines

The same receiver can be referenced in multiple pipelines of the same signal. Received data is then forwarded into each pipeline, creating fan-out:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  attributes/privacy:
    actions:
      - key: user.email
        action: delete
  batch:

exporters:
  otlp/secure:
    endpoint: secure-backend:4317
  otlp/archive:
    endpoint: archive-backend:4317

service:
  pipelines:
    traces/secure:
      receivers: [otlp]
      processors: [attributes/privacy, batch]
      exporters: [otlp/secure]
    traces/archive:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/archive]
~~~

This example illustrates two branches receiving the same traces with different processors. In production, the archive branch must also satisfy data-protection policies; never assume raw data can be stored at any destination. If both branches must mask data, enforce the policy in both or apply shared processors before branching.

### 3.3 Processors in separate pipelines are isolated

When a receiver feeds multiple pipelines, each pipeline has its own processor chain. Do not assume a processor in pipeline A automatically runs before data reaches pipeline B. Each branch must declare all mandatory steps explicitly.

Therefore, when reviewing fan-out, inspect each branch independently:
- Does it receive the right signal?
- Does it sanitize/filter/sample per policy?
- Does it have appropriate batching and resource limits?
- Does it end at a valid exporter?

## 4. Fan-in: multiple sources into one pipeline

Fan-in occurs when one pipeline receives data from multiple receivers of the same signal. For example, a metrics pipeline can ingest metrics from both OTLP push and Prometheus pull:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
  prometheus:
    config:
      scrape_configs:
        - job_name: legacy-service
          static_configs:
            - targets: [legacy-service:9464]

processors:
  batch: {}

exporters:
  otlp/metrics:
    endpoint: metrics-backend:4317

service:
  pipelines:
    metrics:
      receivers: [otlp, prometheus]
      processors: [batch]
      exporters: [otlp/metrics]
~~~

Both sources enter the same metrics pipeline. This does not automatically merge series with identical names into a single value. If metric names, Resources, and attributes overlap, the backend may treat them as the same series or hit conflicts depending on temporality and timestamps. Define source identity clearly and avoid duplicate ingestion.

Fan-in also does not allow wiring traces directly into a metrics pipeline. Converting between signals requires a connector supporting that transformation, such as spanmetrics consuming spans from a traces pipeline and emitting metric data points to a metrics pipeline.

## 5. Connectors linking pipelines

A connector serves as an exporter in a source pipeline and a receiver in a destination pipeline. It is a semantic junction that can convert or aggregate data across pipelines.

Example `spanmetrics` consuming spans and producing metrics:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

connectors:
  spanmetrics: {}

processors:
  batch:

exporters:
  otlp/traces:
    endpoint: traces-backend:4317
  otlp/metrics:
    endpoint: metrics-backend:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/traces, spanmetrics]
    metrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [otlp/metrics]
~~~

In this example:
- `spanmetrics` is declared in the `connectors` section.
- The traces pipeline references the connector as an exporter.
- The metrics pipeline references the same connector as a receiver.
- The connector converts spans into metrics; trace data can still be sent to the traces backend via a separate exporter.

Exact connector configuration details may vary by Collector distribution/version. Verify component availability and schema for your running binary.

### 5.1 Both ends of a connector must be wired properly

When reviewing a connector, verify:
- The component ID is declared in `connectors`.
- The source pipeline lists the connector in its exporters.
- The destination pipeline lists the same ID in its receivers.
- The destination pipeline has processors/exporters to handle the data further.
- The connector's output signal matches the destination pipeline type.

Declaring a connector without referencing it in the source pipeline leaves the connector starved of data. Referencing a connector as an exporter without a receiving destination pipeline leaves an incomplete branch or unused output. Validate and start up with your exact distribution to catch unwired configurations.

## 6. Processing loops and how to avoid them

Loops can occur when a connector or routing path feeds output back into the pipeline that produced its input, directly or through intermediate pipelines.

Example of a flawed graph design:

~~~text
traces pipeline
  -> connector A
  -> metrics pipeline
  -> connector B
  -> traces pipeline
  -> connector A
  -> ...
~~~

Data can circle back to an earlier processing stage, causing repetition, amplified load, or an invalid topology. Never design pipelines as a feedback loop. Treat pipelines and connectors as a directed acyclic graph (DAG).

### 6.1 How to detect cycles

List an edge for every connector:
- From the pipeline listing the connector in exporters.
- To the pipeline listing the same connector in receivers.

Then trace edges outward from each pipeline. If any path returns to a previously visited node, the graph contains a cycle.

Example:

~~~mermaid
flowchart LR
    A["Traces pipeline"] --> B["Connector X"]
    B --> C["Metrics pipeline"]
    C --> D["Connector Y"]
    D --> A
~~~

The graph above contains a cycle: Traces → Connector X → Metrics → Connector Y → Traces. A proper design removes the return edge or splits it into an independent flow with a clear termination point.

### 6.2 Do not confuse fan-out with a loop

Fan-out is a node with multiple outgoing edges. It is not a loop as long as branches terminate at backends or continue onward without returning to a previously visited node.

Valid example:

~~~mermaid
flowchart TD
    A["Traces pipeline"] --> B["OTLP backend"]
    A --> C["Spanmetrics connector"]
    C --> D["Metrics pipeline"]
    D --> E["Metrics backend"]
~~~

Traces go to the backend and simultaneously convert into metrics. No edge feeds metrics back into the traces pipeline.

## 7. Duplicate sends: distinguishing duplicates from intentional fan-out

A record appearing in multiple places is not necessarily an error—it may be intentional fan-out. Unintended duplication occurs when the same data is ingested multiple times into the same destination or logical dataset.

Common causes:

1. One receiver referenced by multiple same-signal pipelines whose branches all forward to the same backend.
2. One pipeline listing multiple exporters pointing to the same endpoint or tenant.
3. Application configuring two independent exporters sending the same telemetry to the same Collector/backend.
4. Multiple Collector replicas scraping the same Prometheus target.
5. Two instrumentation paths creating spans for the same operation, such as Java agent plus manual instrumentation.
6. One connector output wired to multiple destination pipelines that all export to the same place.
7. Mishandled retries or replays at the transport/backend layer causing records to be ingested multiple times.

### 7.1 Signs of duplication

- Span/log record counts nearly double after enabling a new branch.
- The same Trace ID and Span ID appear multiple times in the same backend.
- Metrics show series with identical Resource/attributes and timestamps.
- Identical log events appear with matching timestamp/body/scope.
- A Prometheus target's scrape count scales with the number of Collector replicas.

Use appropriate keys to verify: Trace ID + Span ID for spans; timestamp, scope, and body/attributes for logs; Resource + metric name + attributes + temporality/time window for metrics.

### 7.2 How to prevent duplicates

- Draw the topology before adding pipelines/exporters.
- Document which pipelines feed each backend.
- Avoid two exporters sending the same dataset to the same tenant unless intentional.
- Partition scrape targets across Collector replicas.
- Do not instrument the same operation twice unless two semantically distinct spans are required.
- Track input and output record counts per branch.
- Rely on backend idempotency/deduplication only when supported and explicitly required; never treat it as a substitute for a clean topology.

## 8. Orphan branches

An orphan branch is a configuration fragment that leads to no useful processing or export destination. Examples include:

- A receiver declared but never referenced in any pipeline.
- A connector used as an exporter with no destination pipeline referencing it as a receiver.
- A destination pipeline receiving from a connector but having no exporter or next connector.
- An exporter declared but unused by any pipeline.
- A pipeline with receivers but no valid export destination.
- Misspelled component IDs leaving edges disconnected in the graph.

Example of a connector with no destination pipeline:

~~~yaml
connectors:
  spanmetrics:

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/traces, spanmetrics]
~~~

In this example, `spanmetrics` is used on the exporter side of the traces pipeline, yet is not referenced as a receiver in a metrics pipeline. Nothing consumes the connector's output metrics.

A complete configuration needs the destination pipeline:

~~~yaml
service:
  pipelines:
    metrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [otlp/metrics]
~~~

The metrics pipeline needs a declared exporter and valid endpoint. Adding only a receiver without an export path still leaves the route incomplete.

### 8.1 Auditing unused components

Cross-check declarations:
- Every receiver must be referenced by at least one pipeline.
- Every processor must be referenced in an appropriate pipeline.
- Every exporter must be referenced by an appropriate pipeline or connector flow.
- Every connector must have source and destination sides wired per its signal contract.
- Every extension must be activated under `service.extensions`.

An unreferenced component may never be initialized; do not treat its presence in YAML as proof that it is processing data.

## 9. Conditional routing and branching data

Beyond sending identical data to multiple destinations, you may need to route subsets of telemetry to different targets. For instance, production service traces go to the primary backend while test telemetry goes to staging.

Routing requires explicit conditions, predictable rule ordering, and a defined default branch. Exact configuration depends on the routing processor/connector available in your distribution and version. Never choose a routing component by name alone; verify signal support and semantics.

Questions to answer:
- Are conditions evaluated on Resource, span attributes, log attributes, or metric attributes?
- Do rules overlap?
- Can a single record enter multiple branches or only the first matching branch?
- If no rule matches, is the record dropped or sent to a default branch?
- Which branches perform redaction before export?
- Do any branches route the same record back to the same backend?

### 9.1 Default branches and unmatched data

A routing configuration lacking default behavior can drop unmatched records or miss intended targets depending on the component. Prepare fixtures for:
- A record matching the first rule.
- A record matching a later rule.
- A record matching multiple rules.
- A record matching no rules.
- A record missing the attribute used in conditions.
- A record with an unexpected attribute data type.

Expected output must specify which branch each fixture enters and how many times it appears at each destination.

## 10. Processor ordering and fan-out

Processors live inside individual pipelines and run in declared order. With multiple branches, each branch can define its own processor chain. This creates the risk of one branch sanitizing data while another branch passes raw data through.

For example, one receiver feeds two pipelines:
- Pipeline A strips tokens before export.
- Pipeline B only batches and exports.
- Raw data can still leak through pipeline B.

Therefore, if a policy applies to all destinations, enforce it before branching or repeat the policy in every branch. Test every branch with input/output fixtures; do not verify only the primary backend.

### 10.1 Protecting every exporter

Map every exporter reachable from receivers. For each path, verify:
- Redaction/filtering/sampling policies.
- TLS and authentication.
- Destination backend/tenant.
- Retries/queues/timeouts.
- Data retention and access permissions.

Even a debug exporter in a test pipeline can expose sensitive data if placed before privacy processors or fed production data. Do not leave raw debug exporters enabled in production to inspect branches.

## 11. Fan-out can introduce load and partial failures

When a pipeline sends to multiple exporters, exporters differ in throughput, timeouts, and availability. One failing branch does not mean the other branches fail.

Consider:
- Does a slow backend inflate queues or processing time?
- Are retries independent per exporter?
- Does a full queue on one branch affect other branches?
- How is data handled when export succeeds at backend A yet fails at backend B?
- Is partial delivery acceptable?

Do not assume fan-out is an atomic transaction. The Collector does not guarantee every backend receives the same batch or roll back successful branches when another fails. Monitor each exporter's status and explicitly decide your tolerance for partial delivery.

## 12. Verifying topology with fixtures and telemetry

Before deploying, prepare a small, identifiable fixture:
- A trace with multiple spans.
- A metric data point with attributes.
- A log record with trace correlation.
- Attributes used for routing.
- A canary marker to confirm which branches data traverses.

Send the fixture into a test Collector and inspect outputs at each exporter/debug sink. For every record, document expected destinations and expected counts.

| Test | Input | Expected outcome |
|---|---|---|
| Single route | One trace belonging to service A | Received only by backend A |
| Fan-out | One trace targeting two destinations | Each backend receives one copy |
| Connector bridge | Trace through spanmetrics | Trace reaches trace backend; derived metric reaches metrics backend |
| Orphan connector | Connector with no receiver pipeline | Validation/graph review catches disconnected branch |
| Cycle attempt | Connector chain returning to source pipeline | Rejected during topology review/validation prior to deploy |
| Duplicate exporter | Two exporters targeting same backend/tenant | Test detects duplicate records |
| Missing route attribute | Record lacking routing key | Enters default branch or dropped per defined policy |
| Privacy branch | Data with canary secret | No branch exports canary secret |
| Partial backend failure | One exporter fails, one exporter succeeds | Verify status per branch and retry/drop behavior |

### 12.1 Checking with debug exporters

In test environments, you can use separate debug exporters per branch to distinguish outputs:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317

connectors:
  spanmetrics: {}

processors:
  batch:

exporters:
  debug/trace-branch:
    verbosity: detailed
  debug/metrics-branch:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug/trace-branch, spanmetrics]
    metrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [debug/metrics-branch]
~~~

Debug exporters only let you observe what the pipeline sends to that exporter. Use synthetic fixtures, limit test duration, and ensure output never exposes sensitive data.

### 12.2 Counting records per branch

Compare record counts:
- How many spans/logs/metrics the input receiver accepts.
- How many records the source pipeline emits to each exporter.
- How many outputs the connector generates.
- How many records the destination pipeline receives.
- How many records the backend confirms ingested.

Counts do not always match one-to-one because connectors may aggregate, filter, or sample. Whenever counts differ, expected transformations must account for the difference.

## 13. Validating and inspecting the graph before deployment

Use the exact Collector binary/distribution and version planned for deployment:

~~~bash
otelcol-contrib validate --config=./collector.yaml
~~~

Validation checks syntax, component availability, and certain wiring errors. It does not prove every branch carries live data or that backends ingest successfully. Combine it with:
1. Checking component IDs.
2. Listing pipeline sources/destinations.
3. Tracing connector edges and verifying there are no cycles.
4. Checking for orphan components and branches.
5. Running the Collector with fixtures.
6. Verifying every exporter/backend.
7. Observing errors and queues under load.

Never rely solely on a single validate pass to conclude a topology has no duplicates or orphans. Several issues appear only when comparing actual data flows.

## 14. Pipeline routing review workflow

Whenever adding a receiver, connector, or exporter:

1. State the goal of the new branch and relevant signals.
2. Identify the source receiver and existing pipelines.
3. Draw the graph from receivers through processors to exporters.
4. If using a connector, document both source and destination pipelines.
5. Verify the graph has no path returning to an earlier node.
6. Check whether receiver reuse creates unintended fan-out.
7. Check whether exporters point to the same backend/tenant.
8. Verify every branch has a final consumer/exporter.
9. Verify privacy, sampling, and transform processors on every branch.
10. Validate with the exact Collector distribution/version.
11. Run fixtures and compare counts/outputs on each branch.
12. Test partial failures, queues, retries, and backend ingestion.
13. Document the topology and owner for each backend/route.

## 15. Checklist to avoid loops, duplicates, and orphan branches

### Graph and connectors
- [ ] Every pipeline has a clear signal.
- [ ] Every connector is used in the proper exporter and receiver roles.
- [ ] Connector source/destination sides are fully wired.
- [ ] No cycles exist in the pipeline graph.
- [ ] No destination pipeline loops back to a source pipeline.

### Duplicate sends and fan-out
- [ ] Fan-out is intentional with an explicit list of destinations.
- [ ] No two unintended exporters send the same dataset to the same backend/tenant.
- [ ] Receiver reuse has been evaluated for duplicate impact.
- [ ] Prometheus scrape ownership is partitioned across Collector replicas.
- [ ] No operation is instrumented twice unintentionally.

### Branches and consumers
- [ ] Every receiver is referenced in a pipeline.
- [ ] Processors are attached to the right pipelines.
- [ ] Exporters have real backends/endpoints.
- [ ] Connector outputs have destination pipelines.
- [ ] Destination pipelines have exporters or downstream connectors.
- [ ] Default route for unmatched data is defined.

### Security and operations
- [ ] Every branch enforces appropriate privacy policies.
- [ ] Debug exporters use safe fixtures only.
- [ ] TLS/authentication is configured per backend.
- [ ] Queues, retries, and timeouts are monitored per exporter.
- [ ] Partial delivery has an explicit handling strategy.
- [ ] Fixtures confirm records reach the expected destination count without duplication.

Safe pipeline routing should be treated as a directed graph: fan-out and fan-in are intentional branches, connectors bridge pipelines by signal, and cycles or consumerless branches indicate configuration flaws that must be fixed. By checking every edge, identifying final receiving backends, counting records per branch, and verifying with fixtures, operations teams can prevent processing loops, duplicate sends, and data loss in OpenTelemetry Collector deployments.
