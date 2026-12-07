# Choosing an Integration Path Based on the Feature Compatibility Matrix

## 1. Learning objectives

An application successfully sending OTLP to a destination does not mean every Datadog feature you need will work. Transport path, telemetry generation, data mapping, and product features are separate layers. Selecting an integration must be based on concrete observability requirements and actual version combinations.

For example, the application team wants to keep OpenTelemetry instrumentation, while the operations team needs APM, runtime metrics, profiling, and certain dynamic debugging capabilities. A table with generic "supports OpenTelemetry" checkmarks is not enough to decide. You need to know where each feature is generated, which path it travels, and which prerequisites are missing.

After this lesson, you will be able to:

- Distinguish instrumentation, SDK, the OTLP protocol, Collector, Datadog Agent, and backend.
- Compare common integration paths by architecture and required features.
- Build a matrix with versions, conditions, and evidence instead of generic checkmarks.
- Separate mandatory requirements from preferred criteria to choose the right path.
- Verify traces, metrics, logs, identity, and additional capabilities in a small lab.
- Avoid data loss, duplicate instrumentation, and false conclusions about features after switching.

The tables in this lesson serve as a selection and verification framework. They do not replace the current support matrix for the exact versions of the SDK, tracer, Collector distribution, exporter, Agent, and products in use.

## 2. "OpenTelemetry support" has multiple meanings

A component may support the API, accept OTLP, or forward data to a backend. These are not the same capability.

| Layer | Role | Questions to verify |
|---|---|---|
| Instrumentation | Creates spans, measurements, or log records | Which frameworks and operations are observed? |
| API | Interface called by code to record telemetry | Which implementation actually handles the calls? |
| SDK | Manages data, sampling, processors, and export | Which configuration is effective in the application? |
| OTLP | Protocol and data transmission model | Are signal, transport, and endpoint compatible? |
| Collector | Receives, processes, and forwards telemetry | Does the distribution include the required components and pipelines? |
| Datadog Agent | Collects and forwards data per deployment capabilities | Are the required receivers or integrations enabled? |
| Backend/features | Stores, analyzes, correlates, and displays data | Does received data contain sufficient semantics for features to work? |

An API does not send data on its own. A receiver does not create missing spans. Nor does an exporter add runtime state that the application never collected.

Therefore, the matrix must describe the entire path from source to end feature, not just evaluate a single component in the middle.

## 3. Start from observability requirements

Before choosing tools, write requirements in terms of desired outcomes:

```text
Track HTTP request latency and errors.
See required JDBC/HTTP or messaging calls.
Preserve context across services and key async boundaries.
Correlate logs with traces.
Observe JVM/runtime along with infrastructure resources.
Have profiling or dynamic debugging if it is a mandatory requirement.
Apply data processing or export to multiple backends if needed.
```

Then classify them:

- **Mandatory:** if missing, that path does not meet the goal.
- **Preferred:** useful, but can be traded off against cost and operational overhead.
- **Not yet needed:** should not be used to justify extra complexity right now.

Do not turn every feature in a product catalog into an application requirement. Nor should you overlook a critical requirement just because the first traces appeared.

## 4. Three architectural paths to compare

### Path A: Datadog instrumentation/tracer and Agent

```mermaid
flowchart LR
    A[Application with Datadog instrumentation] --> B[Supported delivery path]
    B --> C[Datadog Agent or deployment component]
    C --> D[Datadog]
```

This path places Datadog's instrumentation mechanism in the application. Some runtimes can support the OpenTelemetry API via a compatibility mechanism, but you must verify the specific API scope and configuration; that does not automatically mean the application uses the full OpenTelemetry SDK.

Traces, runtime metrics, logs, and profiling do not necessarily use the same pipeline. You must verify collection and delivery components separately for each data type.

### Path B: OpenTelemetry SDK/instrumentation sending OTLP to Agent

```mermaid
flowchart LR
    A[Application with OpenTelemetry] --> B[OTLP]
    B --> C[Agent OTLP receiver if supported and enabled]
    C --> D[Datadog]
```

The application generates telemetry using OpenTelemetry. The Agent receives the signals and transports supported by its version and configuration, then processes them along that integration path. You must verify traces, metrics, and logs independently; do not infer from receiving one signal that all signals are received.

### Path C: OpenTelemetry SDK through a Collector with a Datadog export path

```mermaid
flowchart LR
    A[Application with OpenTelemetry] --> B[OTLP receiver in Collector]
    B --> C[Configured processors]
    C --> D[Datadog exporter or supported export path]
    D --> E[Datadog]
    C -. if needed and configured .-> F[Other backend]
```

A Collector allows configuring processing steps and multiple destinations according to distributed components. You must confirm the distribution includes the desired receiver, processors, and exporter at compatible versions.

A distribution or integrated deployment may bundle components together. Record the exact implementation in use rather than just writing "Collector." If adding another direct intake path to the options, verify its signal support, authentication, site, and features independently rather than inferring from these three diagrams.

## 5. Architecture table vs. feature matrix

The following table covers architectural responsibilities, not guarantees for every product feature:

| Criterion | Path A | Path B | Path C |
|---|---|---|---|
| Primary instrumentation source | Datadog per runtime | OpenTelemetry | OpenTelemetry |
| Ingestion point near app | Per Agent/deployment architecture | Agent OTLP receiver | Collector OTLP receiver |
| Intermediate processing location | Configured Datadog components | Agent and related mapping logic | Collector pipeline and export path |
| Need for separate Collector config | Not a required component in diagram A | Not a required component in diagram B | Responsible for managing Collector pipelines |
| Multi-backend export | Must be designed per component capability | Not automatically included by enabling receiver | Can design fan-out with appropriate exporters |
| End-feature evidence | Tracer/runtime and backend | Instrumentation, receiver, mapping, and backend | Instrumentation, pipeline, exporter, and backend |

"Can design" does not mean free or out-of-the-box. Fan-out requires independently monitoring export errors, queues, data volume, and per-destination policies. A Collector does not automatically guarantee exactly-once delivery or zero data loss under every failure.

## 6. Use evidence-backed compatibility statuses

Replace generic checkmarks with meaningful statuses:

| Status | Meaning |
|---|---|
| Support requirements confirmed | Exact version combination and prerequisites cross-checked |
| Verified | Lab or representative environment result confirms the requirement |
| Conditional | Requires specific components, configuration, or limits |
| Unknown | Insufficient evidence; must not be treated as passing |
| Does not meet requirement | The evaluated path fails the stated condition |

Each cell should include rationale, versions, and evidence. For example:

```text
HTTP traces: verified on the recorded runtime/framework.
Log correlation: conditional, still need to configure logs path and context injection.
Profiling: unknown, collector component and association not yet confirmed.
```

"Unknown" is different from "unsupported." However, a mandatory requirement in an unknown state is not sufficient to finalize an architecture.

## 7. Feature matrix framework

| Requirement | Must verify in A | Must verify in B | Must verify in C |
|---|---|---|---|
| HTTP/framework traces | Tracer integrations and span semantics | OTel instrumentation, OTLP receiver, and mapping | OTel instrumentation, pipeline/exporter, and mapping |
| JDBC/HTTP client/messaging | Coverage per tracer/runtime | Source instrumentation coverage | Source coverage plus data preservation through pipeline |
| Async/context propagation | Supported libraries and propagators | OTel context and communication path | Same as B; Collector cannot fix context missing in the app |
| Application metrics | Collection source and required pipeline | SDK metrics, data types, and receiver | SDK metrics, processors/exporter, and data types |
| Logs | Logger/collector and logs pipeline | Appropriate logs path; not just traces path | Logs pipeline and supported exporter |
| Log-trace correlation | Injection, format, and ingestion | Trace context in logs and ID mapping | Like B, plus verify processors do not break links |
| Service/env/version | Consistent tracer and other source config | Resource mapping to Datadog identity | Resource mapping and transformation steps |
| Profiling | Runtime profiling component and delivery path | Supported additional component, not inferred from OTLP traces | Additional component and appropriate delivery/association |
| Dynamic Instrumentation | Runtime, capability, permissions, and remote config | Must verify separate mechanism; OTLP does not create capability | Collector does not automatically inject probes into apps |
| Error Tracking | Error data and product prerequisites | Error data/stack and source mapping | Preserved error data and eligible product path |

This table asks questions; it does not claim A always has features and B/C always lack them. A feature may require components outside the traces path across all three options.

The key point is never using "has traces" as a proxy for every cell. Each cell must have its own criteria.

## 8. Check coverage right at the source

If instrumentation does not create a span for the Kafka consumer under investigation, the Collector cannot deduce internal business logic to synthesize an equivalent span. Similarly, an HTTP span might exist without a normalized route or needed error details.

List actual operations:

```text
HTTP entry and route.
Downstream HTTP client calls.
Database client.
Messaging producer/consumer.
Executor, CompletableFuture, or reactive boundary.
Important manual business spans.
```

For each operation, inspect the operation name, parent-child or link relationships per appropriate semantics, duration, errors, and key attributes. Do not merely count how many spans exist.

Even a library listed as supported needs the right version and usage pattern. Custom wrappers, custom transports, or non-standard scheduling can cause execution paths to differ from standard integrations.

## 9. Compatible OTLP transport is not enough

OTLP has specific transports and endpoint configurations. The application's exporter must match the receiver:

- Which signal is being sent?
- Is the transport gRPC or HTTP per supported configuration?
- Are endpoint, port, path, and TLS correct?
- Is the receiver bound to an address the application can actually reach?
- Are proxy, routing, and request limits appropriate?
- Which component holds backend authentication credentials?

Inside containers, `localhost` only resolves within the respective network namespace and does not automatically point to a Collector in another pod or host. A traces endpoint also does not automatically configure metrics/logs paths for every SDK.

Do not change ports by guessing when exporter and receiver use different transports. Use send/receive status, logged errors, and a small test payload to verify each segment.

A successful connection only proves part of transport. You must continue verifying that data in Datadog has the right identity and semantics.

## 10. Resource attributes and service identity

OpenTelemetry distinguishes the resource of the entity producing data from the attributes of each span or record. Values such as `service.name` and `service.version` must be configured and mapped properly for correlation in Datadog.

For deployment environment, semantic convention attribute names and mapping rules can depend on version. Do not assume all old/new names are interpreted identically. Record the actual emitted attribute and the resulting identity after mapping.

Example desired contract:

```text
Logical application: checkout-api
Environment: staging
Artifact/version: checkout-42
Instance/process: distinct resource identity if needed
```

Verify the same contract across traces, metrics, and logs. Setting a span attribute with a service-like name does not prove the resource service changed properly.

Processors can modify resources or attributes. An overly broad rule resetting service can merge multiple applications together. A version derived from a pod ID can make release comparisons meaningless.

## 11. Metrics require checking both data type and meaning

Metrics are not just names and values. Check:

| Dimension | Question |
|---|---|
| Measurement type | Counter, gauge, histogram, or another type? |
| Temporality | Do values represent delta or cumulative along the path in use? |
| Aggregation | How are histograms and distributions handled? |
| Unit | Seconds, milliseconds, bytes, or which unit? |
| Dimensions | Which attributes become aggregation dimensions/tags? |
| Reset | How do restarts or instance replacements affect the series? |
| Mapping | Do names and semantics after conversion still match the goal? |

A chart showing data points does not prove a counter rate or P95 is accurate. Use a known workload to verify counts, units, and distributions.

Runtime metrics from an SDK or integration may have different names, datasets, and semantics from a previous Datadog source. Do not assume old dashboards keep working intact after changing paths.

Also check cardinality: attributes varying per request, user, or raw URL can create numerous series. A Collector can transform data as configured, but you need to understand what information is lost and how aggregations are affected.

## 12. Logs and correlation are a separate verification path

Having traces from OpenTelemetry does not mean application stdout is automatically routed into the same pipeline. You must identify which logger, SDK, or collector generates and forwards logs.

For log-trace correlation to be useful, you need:

1. Valid context where the log is emitted.
2. Trace/span identifiers injected into the record via a supported mechanism.
3. Formatting and parsers that preserve the required fields.
4. A delivery path that maps identifiers as required by the receiver.
5. Related traces still accessible within the investigation window.

Do not manually truncate or reformat IDs with string manipulation. Nor should you hard-code an ID to make a single test look right. With async or reactive code, test across multiple requests and reused workers to avoid attaching the wrong context.

A separate logs pipeline can still correlate with traces alongside a Collector. What matters is a verified data contract and linking result, not forcing every signal through a single process.

## 13. Additional features do not emerge automatically from OTLP traces

Profiling, runtime-specific debugging, or application protection features require information and components beyond a normal set of spans. An OTLP intake path does not automatically attach a profiler or probe to a process.

For each mandatory feature, ask:

```text
Which component in the application generates the data?
Which runtimes/versions are supported?
Are separate configurations, permissions, or control paths needed?
Which path delivers the data?
What level of association exists with service/version/trace?
Has the output been verified in the target product?
```

Do not conclude an OpenTelemetry path cannot combine additional components just because the initial diagram omitted them. But equally, do not mark a feature as met before designing and verifying the additional components.

A good matrix records both the components that must be added and their operational costs. That bases the decision on the full architecture rather than a technology label.

## 14. Sampling, filtering, and counts

Data can be selected in the application, Collector, or backend. Document each step to understand which traces are kept, which metrics are computed, and which errors remain observable.

Example layers to inspect:

- Head sampling in the SDK.
- Filtering or tail-sampling processors if used.
- Export failures, queue limits, or drops under overload.
- Ingestion/retention policies at the destination.

Do not assume stacking multiple sampling layers still preserves a representative error rate or every slow trace. Nor can the Collector recover spans never sent from the application.

If using tail sampling, you need an architecture that routes data from the same trace to a place able to make the decision, along with memory limits and wait windows. Merely adding a processor to a config file does not prove complete decisions under distributed load.

Cross-check request and error counts against a reliable metric source. The number of traces found after filtering/retention does not automatically equal actual total requests.

## 15. Avoid duplicate instrumentation

During migration, an application might accidentally run multiple mechanisms instrumenting HTTP, JDBC, or other libraries simultaneously. This can produce duplicate spans, confusing context, and extra overhead.

Before enabling another component, document:

```text
Which auto instrumentation is currently running?
Which implementation handles API manual spans?
Are both an OpenTelemetry SDK and another tracer owning pipelines?
How does the runtime support compatibility/bridge mechanisms?
Which integrations need to be disabled or configured to prevent overlap?
```

Do not solve this by dropping duplicate spans at the backend before understanding the source. Generated spans still carry overhead and can corrupt context.

If the goal is keeping the OpenTelemetry API in code while using a different implementation, verify the supported API surface, attributes, and lifecycle. API compatibility does not mean every SDK extension or external exporter runs unmodified.

## 16. Operational responsibilities of Agent and Collector

Path C can help centralize data processing or fan-out, but adds responsibilities:

- Managing distribution versions and built-in components.
- Configuring pipelines per signal.
- Monitoring receivers, processors, exporters, queues, and send errors.
- Memory limits, batching, retries, and storage if used.
- Designing availability, scaling, and configuration updates.
- Verifying sensitive data handling before crossing controlled network boundaries.

Path B reduces some standalone diagram components but still requires managing the Agent, receiver, networking, and mapping. Path A also carries runtime/tracer, integration, and data pipeline responsibilities.

No path is "zero-operations." The right choice depends on which parts the team can clearly own and whether requirements actually demand those capabilities.

Fan-out also increases egress and usage across multiple destinations. Two backends receiving the same source are not guaranteed to render identical charts if mapping, sampling, or semantics differ.

## 17. Decide based on mandatory requirements first

A path-selection workflow:

1. List use cases along with mandatory signals and features.
2. Record candidate runtime/framework/version combinations.
3. Fill the matrix with evidence, leaving unknown cells explicit.
4. Eliminate or augment architectures for paths failing mandatory requirements.
5. Run a lab to confirm critical cells.
6. Compare operational cost, performance, flexibility, and data volume.
7. Select a rollout scope along with rollback criteria if targets are missed.

After mandatory conditions, preferred criteria can be scored according to organizational weights. Do not use a high total score to overlook a missing mandatory requirement.

For example, if dynamic debugging in a runtime is mandatory, verify an actual supported mechanism in the chosen path. If multi-backend export and centralized processing are mandatory, design components with that capability. A trace-only option does not fully answer either requirement.

## 18. Selection scenario: the team wants to keep the OpenTelemetry API

A team already has manual instrumentation using the OpenTelemetry API and wants to keep that code. At the same time, they use Datadog to investigate latency and logs, while profiling is under consideration.

Decision questions:

- Do you need to keep both the API and the current SDK/exporter, or only the API in code?
- Does the runtime offer an API compatibility mechanism with the candidate tracer?
- Which option's auto instrumentation covers the required frameworks?
- Which attributes needed for APM does OTLP via Agent or Collector preserve?
- What components does profiling need and at what level does it correlate?
- Which team manages the Collector if one is added?

Do not pick a path merely from the phrase "we want OpenTelemetry." The intent could be API portability, protocol standardization, data model, or fan-out. Each goal carries different consequences.

The outcome is a verified architecture and matrix, not a single label. Document what stays the same, what changes implementation, and what must be added.

## 19. Selection scenario: data arrives but dashboards differ

After migrating metrics through a new OTLP path, a service still has traces, but latency or throughput dashboards differ from before. Operations suspects the backend is miscalculating.

Check first:

1. Which metrics come from traces, and which come from the SDK or runtime?
2. Did names, units, or temporality change?
3. How are histograms and aggregations mapped?
4. Do service/env/version and dimensions cause series to merge or split?
5. Did sampling/filtering alter the underlying dataset?
6. Are dashboards still querying the right source and semantics?

Receiving data does not guarantee old dashboards keep their original meaning. Measurements, mappings, and queries must be confirmed. Only once those layers are clear can you evaluate whether the feature meets requirements.

## 20. Small verification suite for the matrix

Use a lab application with synthetic data and known operations:

| Verification check | Evidence to inspect |
|---|---|
| Successful request | Entry span, identity, and reasonable duration |
| Dependency call | Span relationship and required attributes |
| Exception | Error data, stack trace, and final outcome |
| Async boundary | Correct context across worker/callback, no bleed from other requests |
| Known counter | Count and unit after export/mapping |
| Known-value histogram | Distribution/aggregation and query with right semantics |
| Log inside request | Log-trace linkage through the real pipeline |
| Two versions | Filtering and comparing the right artifacts |
| Controlled brief disconnect | Queue/retry/drop behavior per configuration |
| Mandatory additional feature | Actual output in the corresponding product |

Large load is not needed for initial verification. For capacity and overhead, use a representative workload in a subsequent verification round.

Record failures and limitations too. A "verified" cell must declare its scope; testing one HTTP request does not validate messaging or every async library.

## 21. Maintainable decision matrix template

```text
Application / service / env:
Evaluation date:
Owner:
Runtime and framework:

Candidate path:
Instrumentation / API implementation:
SDK or tracer version:
Collector distribution and component versions:
Agent version and receiver:
Transport / endpoint / signal:
Datadog site and required products:

Per requirement:
Use case name:
Mandatory or preferred:
Data-generating component:
Data path:
Confirmed support conditions:
Mapping/limitations:
Status (unknown / conditional / verified / does not meet):
Lab evidence and scope:

Operations:
Sampling / filtering:
Cardinality and sensitive data:
Queue/retry/drop:
CPU / memory / egress / telemetry volume:
Owning team and diagnostic method:

Decision:
Chosen path and rationale:
Incomplete cells:
Rollout scope:
Acceptance criteria and rollback plan:
```

The matrix must be reviewed whenever runtime, SDK/tracer, Collector distribution, exporter, Agent, or product requirements change. "Passed last year" does not represent a new combination.

## 22. Self-check questions

1. How do the OpenTelemetry API, SDK, and OTLP differ?
2. Does receiving OTLP traces guarantee receiving metrics/logs with the same config?
3. Why cannot the Collector fix context lost inside the application?
4. Does a profiler automatically appear once the backend receives spans?
5. When keeping the OpenTelemetry API, why must you still choose an implementation and pipeline?
6. Which dimensions of a histogram or counter must be checked after switching paths?
7. How do resource attributes differ from span attributes in identifying a service?
8. Why does the number of traces found not automatically equal actual request counts?
9. What consequences can arise from two auto-instrumentation suites running simultaneously?
10. What operational responsibilities does multi-backend fan-out add?
11. Is a mandatory requirement in an "unknown" state sufficient to finalize a path?
12. What evidence upgrades a cell from "conditional" to "verified"?

Select an integration path using a matrix grounded in use cases, versions, prerequisites, and evidence. When you cleanly separate data generation, transport path, and end features, you can use OpenTelemetry with Datadog in an architecture that meets real needs and makes remaining limitations explicit.