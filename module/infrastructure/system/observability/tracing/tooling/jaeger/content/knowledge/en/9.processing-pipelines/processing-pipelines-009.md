# Splitting Data Across Multiple Pipelines and Export Destinations

An observability system may need to store traces in Jaeger for request investigation while also sending a copy to a central Collector, Kafka, or a long-term analytics store. Some environments must apply different policies per data group: transaction traces stay intact in Jaeger, analytics traces have sensitive attributes stripped, and error traces route to a priority pipeline. Because Jaeger v2 is built on the OpenTelemetry Collector, these flows can be structured using multiple exporters, multiple pipelines, and connectors.

When designing, distinguish three ways to split data:

1. **Multiple exporters in one pipeline:** every span exiting processors is sent to all declared exporters.
2. **Multiple pipelines sharing a receiver:** identical input data enters independent processor chains and can then route to different destinations.
3. **Connectors linking pipelines:** data passes from one pipeline to another; connectors can forward or conditionally route depending on the component.

Choosing the right model avoids accidental duplicate writes, keeps processing policies consistent, and isolates errors per destination. In Jaeger v2, component names and availability depend on the specific image/build; verify that receivers, processors, exporters, and connectors exist in the running distribution.

## 1. Distinguishing Fan-Out and Routing

**Fan-out** creates multiple outbound sends from one data stream. For example, a collector receives a trace, normalizes resources, batches, and sends that stream to both Jaeger storage and another OTLP gateway. Each destination receives the same post-processed set of spans.

**Routing** selects pipelines or destinations based on attributes, such as service name, environment, tenant, or span status. A trace can be sent to one specific branch or multiple branches if routing rules allow. Routing requires clear conditions and a default branch to handle unmatched data.

| Requirement | Appropriate Model | Behavior |
|---|---|---|
| Store all traces in Jaeger and send a copy to an OTLP gateway | Multiple exporters in one pipeline | Identical data sent to each exporter |
| Store traces in Jaeger while creating a sanitized copy for analytics storage | Multiple pipelines or connector | Each branch maintains its own processors and policies |
| Send traces of different service groups to different backends | Routing connector | Selects branches based on attributes |
| Send error traces to a priority pipeline while still storing full copies | Fan-out or multi-branch routing | Can send the same trace to both standard and priority branches |
| Pass data through an intermediate processing pipeline | Connector | Source pipeline exports via connector; target pipeline receives from connector |

Multiple exporters do not mean one exporter acts as a failover backup for another. If a pipeline lists two exporters, both are active data destinations. Failure in one exporter does not automatically fail over to the other; error handling, retries, and backpressure depend on the components and Collector version.

## 2. Fan-Out to Multiple Exporters in the Same Pipeline

This is the simplest approach when all destinations require the same dataset and the same processing policy. The pipeline receives OTLP, runs shared processors, and forwards the result to Jaeger storage and a second OTLP endpoint.

Illustrative example:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: primary

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256
  batch:
    send_batch_size: 1024
    timeout: 1s

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
  otlp/secondary:
    endpoint: otel-gateway.example:4317
    tls:
      insecure: false

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter, otlp/secondary]
~~~

In this example:

- The OTLP receiver ingests traces from applications.
- `memory_limiter` protects Collector memory.
- `batch` groups spans before sending.
- `jaeger_storage_exporter` writes to the backend used by Jaeger Query.
- `otlp/secondary` sends a copy to a second OTLP gateway.

This configuration illustrates structure. Memory storage is only suited for testing and loses data when the process stops. Both the OTLP exporter and Jaeger storage exporter components must exist in the image/build; production backends require durable storage, authentication, TLS, retention, and resource sizing. Destination endpoints must be replaced with addresses reachable from the collector.

In-pipeline fan-out fits when two destinations require identical processed data. If one destination must strip sensitive information while Jaeger keeps investigation data under a different policy, do not apply a data-deleting processor before fan-out and expect Jaeger to still receive the raw version. Split processing branches so each destination receives only permitted data.

## 3. Sharing One Receiver Across Multiple Pipelines

The OpenTelemetry Collector allows a single receiver to be referenced in multiple pipelines. When the receiver gets telemetry, data is delivered into each registered pipeline. Each pipeline can have its own processors and exporters.

For example, the same OTLP input is written to Jaeger storage and also forwarded to an analytics store after stripping disallowed attributes:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc: {}
      http: {}

processors:
  memory_limiter/jaeger:
    check_interval: 1s
    limit_mib: 1024
  batch/jaeger:
    send_batch_size: 1024
  attributes/archive:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete
  batch/archive:
    send_batch_size: 512

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
  otlp/archive:
    endpoint: archive-gateway.example:4317
    tls:
      insecure: false

service:
  pipelines:
    traces/jaeger:
      receivers: [otlp]
      processors: [memory_limiter/jaeger, batch/jaeger]
      exporters: [jaeger_storage_exporter]
    traces/archive:
      receivers: [otlp]
      processors: [attributes/archive, batch/archive]
      exporters: [otlp/archive]
~~~

This example merely illustrates splitting policies by pipeline. Declare and configure the storage extension for `primary`, the query extension if UI/API is needed, and confirm the attributes and OTLP exporter components exist in the image. Processor names and schemas may vary by component version.

In this model, the same receiver serves two pipelines while processors in each branch operate independently. The Jaeger branch preserves data per Jaeger policy; the archive branch strips the two listed attributes before export. Avoid reusing the exact same processor instance across multiple branches if its configuration or state should stay isolated; distinct instance names make pipelines clear for operators to read.

Note: deleting `user.email` or the authorization header is only an illustrative example. Inventory every place that can carry sensitive data, including resource attributes, span attributes, events, links, exception messages, and baggage. An attribute might be recorded under another name or repeated across multiple spans. Redaction policies must be tested on authorized realistic datasets.

## 4. When Is a Connector Needed?

A connector is a component that acts as an exporter in a source pipeline and a receiver in a destination pipeline. Thus, one pipeline can transfer data to another pipeline without sending over an external network endpoint.

Connectors are useful when:

- You want to split data conditionally instead of sending full copies to every destination.
- You need an intermediate pipeline to normalize or classify data.
- You need to convert one signal into another processing stream if supported by the connector.
- You want to decouple a shared ingest pipeline from specialized pipelines per service group or policy.

Conceptual example:

~~~text
OTLP receiver
     |
     v
Ingest pipeline
     |
     v
Routing connector
     |--------------------|
     v                    v
Payments pipeline     Default pipeline
     |                    |
     v                    v
Jaeger storage         OTLP archive
~~~

Connectors must be declared in the `connectors` block. The source pipeline references the connector in its `exporters` list; the destination pipeline references the same connector in its `receivers` list. A connector does not activate simply by being declared; both ends must be wired inside `service.pipelines`.

## 5. Routing by Attributes

A routing connector can forward spans to matching pipelines based on conditions. For example, the `payments` group goes to a dedicated pipeline while remaining data goes to a default pipeline. The structure below illustrates wiring a routing connector; statement syntax, OTTL contexts, and field names must be verified for the routing connector version in your image.

~~~yaml
connectors:
  routing:
    table:
      - statement: route() where resource.attributes["service.name"] == "payments"
        pipelines: [traces/payments]
    default_pipelines: [traces/default]

receivers:
  otlp:
    protocols:
      grpc: {}

processors:
  batch/payments:
    send_batch_size: 512
  batch/default:
    send_batch_size: 1024

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
  otlp/default:
    endpoint: archive-gateway.example:4317
    tls:
      insecure: false

service:
  pipelines:
    traces/ingest:
      receivers: [otlp]
      exporters: [routing]
    traces/payments:
      receivers: [routing]
      processors: [batch/payments]
      exporters: [jaeger_storage_exporter]
    traces/default:
      receivers: [routing]
      processors: [batch/default]
      exporters: [otlp/default]
~~~

In this example, the routing connector reads the resource attribute `service.name`. Resource attributes describe the service emitting spans; to route by span attribute, use the connector's proper context and expression. Never mechanically write `attributes["service.name"]` when `service.name` lives on the resource.

Routing by service name only works when that value is trustworthy and standardized. If applications send arbitrary service names, a tenant could spoof names to push data into another branch. In multi-tenant systems, authenticate the source identity and attach tenant/resource attributes at a trusted boundary rather than blindly trusting client-supplied metadata.

If a route needs to send the same data to multiple pipelines, verify whether your connector release supports listing multiple pipelines in a single route. Also define behavior when no route matches: use a default branch, reject, or log/metric. Never let unmatched data vanish silently.

## 6. Placing Processors Before or After the Branching Point?

Processor placement determines which policies apply to all data versus which apply only to a specific branch.

| Placement | Effect | Examples |
|---|---|---|
| Before fan-out/routing | Applies uniformly to all branches | Memory limiter, resource normalization, mandatory secret stripping |
| After splitting pipelines | Policy specific to each destination | Redaction for archive, different batch sizes, per-branch sampling |
| Before tail sampling | Normalizes attributes used in decisions | Tagging environment or fixing service metadata |
| After tail sampling | Processes selected data | Batching and exporting to storage |

Mandatory data-protection rules should sit at a trusted boundary before data reaches any destination barred from seeing raw data. If one branch is allowed to retain detailed fields while another requires redaction, enforce permissions and test both paths to prevent accidentally sending unsanitized copies.

`memory_limiter` is usually placed early in pipelines that carry distinct load. `batch` usually sits near exporters so each branch can tune its own batch size and timeout. Placing `batch` ahead of a split means downstream branches may receive already-formed batches; exact benefits and caveats depend on the connector/fan-out mechanism.

## 7. Sampling and Multiple Export Destinations

Sampling before the split affects every destination. For example, if the Collector drops 90% of traces ahead of fan-out, both Jaeger and the archive receive only the remaining 10%. If one destination needs full traces while the other needs sampled data, place dedicated sampling inside the post-split branch.

Head sampling in the SDK happens before the Collector. Traces dropped by the SDK will not appear in any downstream pipeline. You cannot recover those traces by adding exporters or pipelines.

Tail sampling requires sufficient spans of the same trace to decide. If routing by service name splits spans of a single trace into different pipelines, each branch may see only part of the trace. Where tail sampling is required, design Trace-ID routing and keep spans of the same trace within the same processing scope. Account for late spans, decision wait time, memory limits, replica counts, and rebalancing.

A valid policy could be:

- Jaeger stores all traces sent by SDKs, within resource limits and storage retention.
- Archive receives only traces sampled by rate or custom condition.
- Error branch receives copies of traces with status `ERROR` for priority investigation.

To implement this policy, establish where sampling decisions occur and how data fans out. To retain error traces in the priority branch while sampling the archive branch, place the logic after the branching point or use a connector capable of conditional routing/fan-out. Verify processor semantics so error traces are not dropped before reaching the priority branch.

## 8. Fan-Out and Duplicate Data Implications

When the same span goes to multiple exporters, each backend can store a copy. That is an intentional cross-system copy. However, retries, replays, or concurrent ingest paths can create duplicates inside the same backend.

Cases to distinguish:

- **Cross-destination copies:** one span intentionally stored in both Jaeger and archive.
- **Same-destination duplicates:** identical spans resent due to retries, replays, or two pipelines writing to the same storage.
- **Split traces:** spans of one trace sent to different pipelines; not duplicates, yet leaving incomplete traces in each backend.
- **Application-level duplicates:** instrumentation emitting two spans for the same operation when auto-instrumentation and manual instrumentation overlap.

If two pipelines write to the same Jaeger storage backend, define the exact intent. Sharing one receiver across two pipelines can cause each span to be written twice if both branches export to the same storage. Never treat two branches as an HA mechanism without verified deduplication semantics.

Record trace IDs and span IDs to compare. When a backend lacks deduplication by span ID, prevent duplicates at the source or design the architecture so only one branch writes to the primary backend.

## 9. Backpressure and Independent Failures Across Destinations

Multiple exporters increase connections, network traffic, and resource usage. Each exporter can maintain its own queue, retries, timeout, and sending rate. One slow destination can increase memory usage or affect the pipeline depending on the Collector version's fan-out mechanism and exporter configuration.

Never assume a failure in one exporter will leave another exporter unaffected. Verify:

- How the fan-out consumer handles errors from multiple downstreams.
- Whether exporter queues are isolated per component instance.
- Whether retries are bounded in time and attempts.
- Whether full queues block, drop, or return errors upstream.
- Whether `memory_limiter` sufficiently protects the process when one destination slows down.
- Whether backends can absorb the added fan-out traffic.

If strong fault isolation is required, decouple tiers using Kafka or a separate Collector gateway. The ingest Collector publishes once to the broker; separate consumers/pipelines read topics and write to each backend. This adds operational complexity, requiring management of partitions, consumer groups, retention, offsets, and replay duplicates. Add a broker only when buffering, isolation, or replay requirements justify the operational cost.

## 10. Security and Access Control per Destination

Each destination may have distinct access policies and retention periods. Jaeger for operational debugging might restrict access to SREs; archive might feed centralized analytics with longer retention; external gateways require TLS and authentication.

Minimum design practices:

- Use dedicated TLS and credentials per exporter where endpoints require them.
- Never store secrets in ConfigMaps or committed config files.
- Grant least-privilege read/write permissions at each backend.
- Redact sensitive data before forwarding to destinations not permitted to see it.
- Control who can modify routing tables and pipeline configurations.
- Restrict which tenants/services can select branches using metadata attached by trusted systems.
- Monitor authentication errors and rejected requests per exporter.

If a single pipeline ships traces across organizations or environments, verify data residency, retention, and access rules before enabling fan-out. Data copies can outlive the primary copy if the archive has longer retention; deletion policies and data-subject requests must cover every destination.

## 11. Observing Each Branch

Do not monitor span counts only at the receiver. Track metrics per pipeline and per exporter:

| Component | Metrics to Monitor | Question |
|---|---|---|
| Shared receiver | Accepted/refused spans, request errors | Is data entering the system? |
| Shared processing pipeline | Processor errors, dropped spans, memory usage | Is any shared step dropping data? |
| Jaeger pipeline | Export success/failure, storage write latency | Are traces being stored in Jaeger? |
| Archive pipeline | Export success/failure, queue size, retries | Are copies reaching the archive? |
| Routing connector | Records per route, default route, routing errors | Is data going to the right branch? |
| Query | Trace lookup and index latency | Is stored data queryable? |

Specific metric names depend on Collector version and components. Use internal telemetry exposed by the running distribution, adding pipeline/exporter labels where supported. Avoid high-cardinality labels by never tagging metrics with trace IDs or user IDs.

When a trace fails to appear at one destination:

1. Obtain the trace ID and confirm the receiver accepted the spans.
2. Identify which pipeline was selected or which pipelines share the receiver.
3. Check processors for filters, sampling, or transforms altering or dropping data.
4. Check whether the corresponding exporter succeeded, is retrying, or has a full queue.
5. Check the backend and query by trace ID.
6. Compare outcomes across destinations to isolate the failing branch.

## 12. Testing Fan-Out and Routing

Before promoting multi-pipeline configurations to production, prepare a test trace set with clear service names and classification attributes. Test each scenario:

| Scenario | Input Data | Expected Outcome |
|---|---|---|
| Basic fan-out | One trace from service A | Trace present in both Jaeger and second destination |
| Matching route | Trace with resource `service.name = payments` | Routes to payments pipeline |
| Default route | Trace matching no condition | Routes to default pipeline or defined fallback |
| Redaction | Span carrying attributes to delete | Archive branch lacks those attributes; other branch follows its policy |
| Per-branch sampling | Two branches with distinct sampling rates | Trace counts at each destination match policy |
| Failing exporter | One destination temporarily unavailable | Error recorded; remaining branch behaves per verified semantics |
| Retry/replay | Resend identical trace ID | No unexpected duplicates inside each backend |
| Multi-span trace | Parent and child spans across multiple services | Trace relationships preserved at destinations requiring completeness |

For each test run, log image digest, config hash, trace ID, service name, timestamp, span counts per destination, exporter status, and queue metrics. Do not check only whether one trace shows up in the UI; verify default routing branches and failure modes too.

### Incremental rollout procedure

1. Start with one OTLP-to-Jaeger-storage pipeline and confirm ingest/query.
2. Add the second exporter while keeping processors identical; verify both destinations get the same traces.
3. When distinct policies are required, create separate pipelines and test receiver sharing.
4. When conditional routing is needed, add the connector and default branch.
5. Add redaction, filtering, or sampling one step at a time; compare data before/after.
6. Simulate one unavailable exporter and observe the impact on the remaining branch.
7. Verify duplicates, trace completeness, resource usage, and storage costs.
8. Save the working configuration, roll out with controls, and keep rollback ready.

## 13. Common Configuration Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| One exporter receives no data | Exporter declared but unreferenced in pipeline | Check `service.pipelines` and component names |
| All destinations miss the same spans | Receiver, shared processor, or sampling ahead of split | Inspect source pipeline and shared processors |
| One branch misses attributes | Redaction/transform processor on that branch | Inspect processor order and transformed output |
| Route fails to match | Wrong OTTL context, wrong attribute name, or resource/span confusion | Check `resource.attributes` and span attributes |
| Unmatched data disappears | No default route or fallback configured | Define and test a default branch |
| Duplicate spans appear in Jaeger | Two pipelines writing to same storage or retry/replay | Designate a single write path and check dedup semantics |
| One slow exporter inflates queues | Backpressure or insufficient queue/retry capacity | Check exporter metrics, expand capacity carefully, or decouple tiers |
| Connector fails to start | Image lacks connector or invalid schema | Verify build and configuration against exact release |
| Traces missing spans after routing | Spans of the same trace routed to different branches | Route by trace ID whenever trace affinity is needed |
| Storage costs jump sharply | Fan-out to multiple backends or long retention | Review purpose, sampling, retention, and storage sizing |

## 14. Design Checklist

Before enabling multiple pipelines or export destinations, confirm:

- The goal is full fan-out, policy-based pipeline splitting, or conditional routing.
- Every receiver, processor, exporter, and connector exists in the pinned Jaeger v2 image/build.
- Source and destination pipelines are properly connected in `service.pipelines`.
- Multiple exporters in one pipeline are used only when every destination needs identical processed data.
- Redaction and data-protection processors run before any destination barred from seeing raw data.
- Resource attributes used for routing are standardized and come from trusted sources.
- A default branch handles unmatched data.
- Sampling/tail sampling does not drop traces meant to be retained and maintains proper trace affinity.
- No two pipelines unintentionally write to the same storage backend.
- Retries, queues, timeouts, backpressure, and behavior when one exporter fails have been tested.
- TLS, authentication, ACLs, secrets, and retention match each destination.
- Dashboards monitor receiver, processor, connector, exporter, and backend separately.
- A sample trace test suite validates fan-out, routing, redaction, fallback, duplicates, and rollback.

Splitting data across multiple pipelines and export destinations enables Jaeger v2 to serve diverse observability needs while preserving separate processing policies per stream. Use multiple exporters for identical copies; use separate pipelines for distinct processing; use connectors to link or route between pipelines. Verify components against your exact image, monitor each branch, and test failure scenarios to guarantee traces arrive where intended without unexpected drops, duplicates, or loss.
