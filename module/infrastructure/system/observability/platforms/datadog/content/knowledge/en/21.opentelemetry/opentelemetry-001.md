# Distinguishing OTel API, SDK, Collector, and Datadog SDK

OpenTelemetry is not a single process to install on a system. It consists of specifications, APIs, SDKs, instrumentation, protocols, and data collection/processing tools. Therefore, the statement "the application already uses OTel" does not tell you which API the code calls, which implementation is generating telemetry, where the data flows, or which features Datadog receives.

This lesson distinguishes the OTel API, OTel SDK, OTel Collector, and Datadog SDK by their responsibilities and runtime locations. The goal is to select and verify an explainable observability path without misapplying configuration from one component to another.

## 1. Comparison table of the four components

| Component | Where does it usually run? | Primary responsibility | What does it NOT handle on its own? |
| --- | --- | --- | --- |
| OTel API | Inside the application/library | Interfaces for recording telemetry and interacting with context | Does not configure the backend or guarantee data is sent |
| OTel SDK | Inside the application process according to the corresponding SDK/agent model | Implementation, processing, sampling/aggregation, and export per signal | Is not itself a Collector or a search store |
| OTel Collector | Separate process according to deployment topology | Receiving, processing, and routing telemetry between sources/destinations | Does not inherently possess locals or business context that has not been generated/collected |
| Datadog SDK | Inside the application process, optionally loaded via a language agent | Instrumentation and Datadog implementation/capabilities along with specific OTel support | Is not the Datadog Agent or OTel Collector |

OTel defines APIs, SDK requirements, data/protocols, and collection components. APIs and implementations need to be distinguished even though they belong to the same OpenTelemetry ecosystem. [OpenTelemetry Components documentation](https://opentelemetry.io/docs/concepts/components/).

To avoid ambiguity, in this lesson "upstream OTel SDK" refers to the SDK implementation from the OpenTelemetry project; "Datadog SDK" refers to the SDK provided by Datadog. Both can participate in an architecture using OTel APIs, but you should not stack them together without determining who owns the provider and instrumentation.

## 2. OTel API: the contract that code uses

The API provides interfaces for tasks such as:

- Obtaining a tracer and creating spans.
- Creating metric instruments to record measurements.
- Writing log telemetry or integrating logging via the appropriate API.
- Accessing and propagating context for correlation.

The Java example illustrates a business boundary, assuming `tracer` has been provided by the proper implementation and `calculateQuote()` is existing logic:

```java
Span span = tracer.spanBuilder("orders.quote").startSpan();
try (Scope ignored = span.makeCurrent()) {
    calculateQuote();
} finally {
    span.end();
}
```

This snippet expresses observability intent: there is a quote calculation operation with a duration and context. It does not specify who processes the span or which endpoint sends it to Datadog.

The API can fall back to a no-op implementation when no runtime implementation is properly installed. Therefore, an application compiling and running with the API does not prove telemetry is being generated or exported. [OpenTelemetry Java API documentation](https://opentelemetry.io/docs/languages/java/api/).

For shared libraries, depending on the API avoids forcing every application to use the same backend. However, the host application must still select and configure an appropriate implementation.

## 3. SDK: turning API calls into data with a lifecycle

The SDK/implementation handles the rest by signal and configuration:

| Task | Example |
| --- | --- |
| Providing providers and API objects | Corresponding TracerProvider, MeterProvider, or LoggerProvider |
| Managing resources | Identifying the service/version/environment of the emitter |
| Sampling traces | Deciding which data is recorded/exported per supported mechanism |
| Processing spans | Processors, batching, and lifecycle |
| Aggregating measurements | Aggregation, collection interval, and appropriate temporality for metrics |
| Exporting | Sending data to a receiver/backend via the configured exporter |
| Flush/shutdown | Handling pending data when the process exits per SDK mechanism |

Not every language packages or configures these parts the same way. A language agent may install the SDK/instrumentation at startup without application code explicitly creating a provider. Another application initializes the SDK in code or via autoconfiguration.

Questions to answer when inspecting runtime:

```text
Which implementation is registering the provider?
Who initializes it and at what point?
Which exporter is being used for each signal?
What is configured for queue/batch/sampling?
Where are export errors observed?
```

A single `OTEL_EXPORTER_OTLP_ENDPOINT` variable does not automatically make every application send OTLP. It only takes effect if the running implementation/autoconfiguration reads and supports that variable.

## 4. Instrumentation is where data is generated or collected

Instrumentation and SDK are related but are not the same concept:

| Instrumentation type | Example |
| --- | --- |
| Automatic/zero-code | Language agent instrumenting HTTP server, JDBC, or supported clients |
| Library | Integration calling the API when library operations occur |
| Manual | Application code creating business spans or metrics |
| Out-of-process collection | Receiver reading host metrics, log files, or scraping exposed endpoints |

The SDK is the implementation that processes signals from instrumentation. A Collector can receive data from out-of-process sources, but merely installing a Collector does not automatically create a span inside your application's quote-calculation method.

Similarly, enabling an exporter does not make uninstrumented code appear as traces. To see an operation, there must be a source generating or collecting the corresponding signal.

For example, a service already writes logs to stdout but has no spans. A Collector/file receiver can collect logs as configured, but that does not produce a full HTTP → service → SQL trace tree. Tracing requires appropriate instrumentation and context.

## 5. OTLP is a protocol, not an API or a Collector

OpenTelemetry Protocol, commonly written as OTLP, describes how telemetry data is transmitted between components. An SDK can export OTLP; a Collector or another receiver can ingest OTLP.

```text
API call in code
    ↓ implementation
Telemetry processed by SDK
    ↓ exporter/protocol
OTLP request
    ↓ receiver
Collector, Datadog Agent, or supported destination
```

Statements that are not equivalent:

| Statement | What does it actually say? |
| --- | --- |
| "Code uses OTel API" | The instrumentation surface |
| "SDK exports OTLP" | The implementation is using that export protocol |
| "There is a Collector" | There is a process receiving/processing/forwarding data |
| "Datadog receives OTel data" | There is a supported ingest path for that data |

OTLP gRPC and OTLP HTTP are different transports. Endpoint, protocol, TLS, and per-signal paths must match between exporter and receiver. Do not change only the port and assume the two protocols are compatible.

Ports 4317 for gRPC and 4318 for HTTP are common in OTLP configurations. They do not mean port 8126 of the Datadog tracer intake model has become an OTLP receiver.

## 6. Collector: a telemetry processing layer outside the application

A Collector can be deployed alongside a workload, on a host/node, or as a gateway. It helps centralize tasks such as batching, resource enrichment, filtering, routing, and processing based on built/configured components.

Core components:

| Component | Role |
| --- | --- |
| Receiver | Receives or collects telemetry from supported sources |
| Processor | Processes data within a pipeline, such as batching or transforming |
| Exporter | Sends telemetry to the next destination |
| Connector | Connects pipelines or transfers/routes data between pipelines by function |
| Extension | Additional operational capabilities; not a telemetry export path by default |

Components must be present in the distribution and wired into `service.pipelines` or the appropriate service section to participate in execution. Merely declaring a receiver/exporter at the top of the YAML does not make the pipeline use it. [Collector Configuration documentation](https://opentelemetry.io/docs/collector/configuration/).

A Collector can receive from multiple sources and send to multiple destinations when configured as supported, but each destination still requires its own credentials, mapping, and operations. A queue error, memory limit, or export failure in the Collector can delay or drop data even while the application SDK emits normally.

The Collector is not an observability backend with retention, Trace Explorer, dashboards, and monitors merely because it receives spans. Storage, search, and analysis still require a backend or downstream system.

## 7. Configuration example to see Collector boundaries

The following lab example only receives OTLP HTTP traces on loopback and writes basic Collector debug output. It does not send data to Datadog:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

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
```

This configuration assumes the binary/distribution in use includes the corresponding components. Loopback only accepts traffic from a compatible topology within the same network namespace; with containers/gateways, endpoints and access permissions must be designed for the actual deployment.

What the example helps distinguish:

```text
Application must emit OTLP HTTP traces to the receiver
Collector batches and forwards them to the debug exporter
There is no Datadog exporter or valid OTLP intake at the end
→ You cannot infer that data has appeared in Datadog
```

To send to a backend, replace the destination according to current guidance for the chosen pipeline. Do not turn verbose debug output into a long-term collection mechanism on real data unintentionally.

## 8. Datadog SDK: implementation and instrumentation inside the application

Datadog SDK has language-specific installation methods: Java agent, launcher/import, library, or corresponding injection mechanism. It can provide auto instrumentation, accept custom API calls, and deliver Datadog capabilities depending on runtime/version.

Datadog SDK and Datadog Agent are different:

| Component | Where it runs in a typical model |
| --- | --- |
| Datadog Java SDK via `dd-java-agent.jar` | Inside the application JVM |
| Datadog Agent | Separate process on the host/node or deployment environment |
| OTel Collector | Separate process running OTel pipelines |

"Java agent" is a mechanism for loading instrumentation into the JVM, not another name for a Collector agent deployment or the Datadog Agent.

Datadog provides OpenTelemetry API support by language and signal. With the appropriate API support path, code can call OTel interfaces while Datadog provides the implementation; there is no need to add a second upstream SDK/exporter into the same setup. [Datadog OpenTelemetry API Support documentation](https://docs.datadoghq.com/opentelemetry/instrument/ddot_sdks/api_support/).

API support, auto instrumentation, and backend feature support are three separate matrices to check independently. "Using the OTel API" does not automatically prove every upstream OTel instrumentation library runs unmodified on every Datadog SDK.

## 9. Distinguishing API support from Datadog's OTel/OTLP mode

A Datadog SDK can support OTel API calls while still using Datadog semantics/transport according to configuration. Conversely, Datadog describes DDOT SDKs as capable of emitting traces, metrics, and logs using OpenTelemetry Semantic Conventions over OTLP in supported combinations.

These are related choices at different levels:

```text
Which API does the code call?
Which implementation runs?
Which conventions govern semantics/resources/attributes?
Which protocol and destination does each signal export to?
```

DDOT is Datadog's term for its corresponding OTel SDKs/Collector distribution; release status and support must be checked in current version documentation. Some Datadog capabilities still require an accompanying Agent even when primary signals travel via OTLP through a Collector. [Using DDOT SDKs documentation](https://docs.datadoghq.com/opentelemetry/instrument/ddot_sdks/).

Do not simply change an endpoint and assume the entire stack has migrated. Metrics, logs, propagation, resource attributes, processors, and specialized features must be verified per signal.

## 10. Three common data paths into Datadog

### Path A: Datadog SDK via Datadog Agent

```text
Auto/custom instrumentation
        ↓
Datadog SDK in-process
        ↓ protocol per SDK configuration
Datadog Agent
        ↓
Datadog
```

In this path, OTel API custom instrumentation can be used if the SDK supports it and is configured accordingly. A separate Collector is not required just because code imports from the OTel API.

### Path B: SDK emitting OTLP via Collector

```text
Instrumentation → OTLP-capable SDK
                       ↓
                 OTel Collector
                 receive/process/export
                       ↓
                    Datadog
```

The SDK can be the upstream OTel SDK or a DDOT SDK depending on the chosen architecture. The Collector needs a pipeline sending to Datadog using a supported option, such as OTLP intake or Datadog components per current documentation. Do not assume every Collector distribution contains every Datadog component. [Collector configuration guide for Datadog](https://docs.datadoghq.com/opentelemetry/setup/collector_exporter/).

### Path C: Upstream OTel SDK to the Agent's OTLP endpoint

```text
OTel instrumentation + upstream SDK
                 ↓ OTLP
Datadog Agent with OTLP endpoint enabled
                 ↓
              Datadog
```

The Agent having OTLP ingest capability does not mean a separate Collector process exists. Documentation for this path specifies per-host deployment/support requirements along with feature limitations; verify these before using the Agent as a receiver for another topology. [Datadog Agent OTLP Endpoint documentation](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest_in_the_agent/).

This is not an exhaustive list of every possible architecture. It shows that "no separate Collector" and "using OTel" can both be true at the same time.

## 11. How does a request travel across layers?

Example where `orders-api` receives an HTTP request and calls `payments-api`:

```text
HTTP request enters orders
    ↓ server instrumentation
Entry span created by the corresponding API/implementation
    ↓ context propagated in-process
Business span and client span
    ↓ propagation on outbound request
payments receives context and creates related spans
    ↓ processing/export from each process
Collector or Agent per topology
    ↓ backend ingest
Trace searchable and viewable in Datadog
```

Failures that need to be attributed to the right layer:

| Symptom | Layer to check first |
| --- | --- |
| Missing business span | Instrumentation/API/implementation and code branch |
| Each service becomes a separate trace | Context propagation and boundary integration |
| SDK has spans but Collector does not receive them | Exporter, protocol, endpoint, and network |
| Collector receives them but Datadog does not have them | Export pipeline, credentials/site, and backend ingest |
| New traces appear but search history is missing | Sampling/retention/indexing and query scope |

The Collector cannot infer accurate parent/child relationships on its own if the application does not propagate context properly. Nor can it recover spans already dropped by the SDK before export merely by increasing retention downstream.

## 12. Resource attributes and semantic conventions

An OTel Resource describes the source emitting telemetry, such as service and version. Span attributes describe the specific operation. Do not attach every application detail to the same place without distinguishing meaning.

Resource concept example:

```text
service.name = orders-api
service.version = 2.7.1
deployment.environment.name = prod
```

Business span example:

```text
span name = orders.quote
orders.channel = web
orders.item_count = 3
```

The business keys in the example are application-defined. For HTTP/database/messaging, check semantic conventions and existing integrations before inventing a different set of keys with the same meaning.

Datadog requires proper mapping to identify `service`, `env`, `version`, operation/resource, and analytical capabilities. Do not assume a similarly named tag is mapped correctly across every ingest path version.

When switching pipelines, verify on the ingested telemetry: did the service name change, is environment missing, are metric units/temporality preserved, and do dashboard queries still match? Using the same protocol does not guarantee identical display conventions.

## 13. Sampling and metric generation must be placed in the right spot

Data selection decisions can happen in multiple places:

| Location | Example decision |
| --- | --- |
| In-process SDK | Head sampling or implementation-level limits |
| Collector | Filtering, probabilistic/tail sampling where component/topology supports it |
| Backend | Retention/indexing by product |

Data dropped before a layer does not reappear at a later layer. If only 10% of traces reach the Collector, a step generating metrics from spans in the Collector does not automatically have the denominator of 100% of traffic.

APM capabilities requiring RED metrics may need a dedicated statistics generation step, separate from exporting sampled spans. Collector documentation for Datadog specifies the components and pipeline ordering by approach; do not infer that having traces means every APM graph has complete data.

Also avoid unintentionally generating the same metric from two sources. For instance, an SDK, a connector, and another tool all emitting request counts with similar meanings but different tags can make dashboards hard to interpret or cause double counting.

Document the source of each metric:

```text
Where does request count come from?
Is it based on total traffic or sampled spans?
Which denominator does error rate use?
Does latency distribution cover the same scope?
```

## 14. Avoiding unintentional overlapping implementations

A common mistake is taking an application that already has the Datadog Java agent and adding the upstream OTel agent or manually registering an OTel SDK/provider/exporter just to make the API work.

Possible consequences:

- Duplicate auto instrumentation creating two spans for one operation.
- Two pipelines sending the same type of data to the backend.
- Context across providers failing to link as expected.
- Conflicting sampling/resource configs.
- Increased overhead and volume without additional useful evidence.

Choose an owner for each signal and integration:

| Part | Ownership question |
| --- | --- |
| Provider | Which SDK registers the implementation? |
| HTTP/JDBC instrumentation | Which agent/library creates spans? |
| Custom API | Which implementation do API calls bind to? |
| Export | Who sends and where? |
| Resource | Which configuration source is authoritative? |

An architecture with multiple SDKs or collection paths can be designed intentionally, but interoperability and scope separation must be proven. Do not treat installing extra libraries as random trial-and-error for missing telemetry.

## 15. Feature support is more than receiving OTLP

OTLP solves protocol-level data transmission; it does not automatically create runtime features such as profiling, live debugging, or integration-specific context.

When choosing between upstream SDK, Datadog SDK/DDOT, Collector, or Agent, check against:

| Requirement group | What to verify |
| --- | --- |
| Core data | Traces, metrics, logs for the right signal/protocol |
| Runtime instrumentation | Framework/library and language |
| Datadog features | Profiling, Live Debugger, DBM correlation, or other needed capabilities |
| Host/container | Receiver/Agent collecting infrastructure and tagging |
| Operations | Remote config, diagnostics, and supporting components |
| Mapping | Resource, metric types, semantics, and existing queries |

Datadog publishes compatibility matrices by SDK and ingest path; some features require an accompanying Agent or are unavailable on specific upstream paths. Use this matrix during design rather than inferring feature parity from a single trace appearing. [Datadog and OpenTelemetry Compatibility documentation](https://docs.datadoghq.com/opentelemetry/compatibility/).

API portability helps reduce changes in instrumentation code. It does not guarantee that switching backends preserves every dashboard, monitor, retention rule, metric name, and operational feature unchanged.

## 16. How to choose an architecture for a service

Start from the service's requirements and the existing observability system:

| Context | Consideration |
| --- | --- |
| Already using Datadog SDK, need custom spans with standard API | Check OTel API support of the current SDK |
| Already have upstream OTel instrumentation and Collector | Keep ownership clear, configure Datadog ingest/mapping via supported path |
| Need centralized telemetry processing/routing | Collector with appropriate pipeline and operations |
| Want to use existing Agent to receive OTLP | Verify OTLP endpoint, local topology, and feature limits |
| Need Datadog-specific runtime capabilities alongside OTel workflow | Check Datadog SDK/DDOT and Agent requirements by version |
| Library meant for use across multiple applications | Depend on the API, let the application owner choose the implementation |

You do not need to introduce a Collector just because code uses the OTel API. Nor should you drop a Collector just because an SDK has an exporter if the team needs centralized transforms, routing, or operational policies.

Each layer adds a responsibility and a point to observe. A sound decision identifies which layer solves a real requirement, who operates it, and what evidence proves the data path works.

## 17. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| Installing the API means telemetry is already being sent | Requires working implementation, instrumentation, and export |
| SDK and Collector are the same process | SDK usually runs in the app; Collector is a separate layer |
| Collector automatically sees all methods/locals | Requires corresponding instrumentation/collection sources |
| OTLP is the name of an SDK | OTLP is a protocol |
| Using the OTel API forces running a Collector | The data path depends on the implementation and receiver |
| Datadog SDK cannot use the OTel API | Supported depending on language/signal/version |
| OTel API support means automatic switch to OTLP | API, semantics, and transport are separate choices |
| Java agent is the Datadog Agent | One runs inside the JVM; the other is a separate collection process |
| Declaring an exporter in YAML means the pipeline uses it | Component must exist in the binary and be wired into a service pipeline |
| Every Datadog component exists in every Collector | Check the distribution/build |
| Receiving a trace means full feature parity | Check compatibility for the required capabilities |
| Increasing retention rescues spans dropped by the SDK | Downstream layers cannot recover data never received |

## 18. Hands-on exercise

Pick a test service and diagram its actual data path. You do not need to install all options simultaneously.

Steps:

1. Identify which instrumentation generates HTTP, dependency, and custom telemetry.
2. Determine which API the code calls and which implementation/provider is running.
3. Record the exporter/protocol/endpoint for each signal.
4. If a Collector is present, list the receivers, processors, exporters/connectors, and which pipelines actually use them.
5. If an Agent is present, note its role in receiving telemetry, collecting host data, or supporting runtime features/config.
6. Generate a test request and trace the evidence from the application to Datadog.
7. Check service/env/version, trace context, and span count to detect duplicates or breaks.
8. State where sampling occurs and the source of request/error/latency metrics.
9. Pick a missing-data scenario and identify which layer to inspect first.
10. Explain which parts allow swapping the implementation/backend with minimal changes and which still require separate migration.

The exercise succeeds when you can clearly describe who creates telemetry, who processes it in-process, who transports/processes it externally, and which path Datadog receives it through, along with the feature limits of that architecture.