# Exporting Data from an Upstream Collector to Datadog

## 1. Learning objectives

An OpenTelemetry Collector can receive telemetry from applications, process it through pipelines, and export it to Datadog using the appropriate component. In this architecture, the application keeps an OpenTelemetry export path while the Collector handles ingestion, transformation, and delivery as configured.

A common pitfall is assuming "running the Collector" means the binary includes the Datadog exporter, every signal has a pipeline, or data carries the right identity. Each hop from the application to results in Datadog must be verified.

After this lesson, you will be able to:

- Select a Collector distribution or build containing the required components.
- Read receiver, processor, exporter, and pipeline configurations per signal.
- Use environment variables for the API key and site rather than hard-coding secrets in configs.
- Choose endpoints matching the topology and OTLP transport.
- Verify service, env, version, metric types, and log-trace correlation after export.
- Troubleshoot receive/send errors, memory limits, and behavior during connection interruptions.

Configurations must be verified against the exact distribution and Datadog exporter version in use. Do not treat a lab example as production configuration for every load, runtime, or Datadog feature.

## 2. Architecture and responsibilities

```mermaid
flowchart LR
    A[Application generates telemetry] --> B[Application OTLP exporter]
    B --> C[OTLP receiver in Collector]
    C --> D[Per-signal processors]
    D --> E[Datadog exporter]
    E --> F[Datadog intake and related products]
```

At each hop:

| Component | Responsibility |
|---|---|
| App instrumentation/SDK | Generates data, context, resources, and selects data per config |
| OTLP exporter | Sends signals to the Collector endpoint |
| Receiver | Accepts the enabled protocol/transport |
| Processors | Processes data in configured order |
| Datadog exporter | Maps and exports data per component capabilities |
| Datadog | Ingests, analyzes, stores, and powers features per product prerequisites |

The Datadog exporter is not just an arbitrary OTLP destination name. You must use the config schema and delivery mechanism of that exporter itself. The endpoint applications use to send OTLP into the Collector differs from the site or intake the exporter uses to send outbound.

Nor does the Collector instrument applications on its own. If the source creates no spans or sends no logs, a valid pipeline will not synthesize them.

## 3. Upstream core, contrib, and distributions

The OpenTelemetry Collector has multiple distributions and build variants. The set of components built into the binary determines which receivers, processors, and exporters can be used.

Before configuring, record:

```text
Distribution and binary name:
Actual version:
Is OTLP receiver included:
Are memory limiter and batch processors included:
Is Datadog exporter included:
Which components are supported per signal:
```

Do not assume the upstream core binary contains every component in the ecosystem. A distribution including contrib components or a custom build may be used when the Datadog exporter and required components are present. Check the component inventory of the exact artifact.

Seeing exporter source code in a repository does not prove the running binary includes it. If startup reports unknown exporter type or unknown component, check the distribution before troubleshooting API keys or networking.

When upgrading versions, review schema and component behavior changes. Do not just bump an image tag while keeping all mapping or limit assumptions unchanged.

## 4. Prerequisites

Prepare:

- Applications with instrumentation/SDK and clarity on which signals are actually emitted.
- A Collector with the needed components and appropriate lab resources.
- Network path from applications to the receiver.
- A Datadog API key suitable for sending organizational data.
- The right Datadog site for the organization.
- Access permissions to verify ingested data.
- Agreed service, environment, and version identifiers.

Do not confuse an API key used for intake with an application key used for other API operations. Do not place keys into source code, diagnostic logs, or shared config screenshots.

In this architecture, the Collector holds the credentials for sending to Datadog. Applications sending to the receiver do not need that same Datadog API key just because they use OpenTelemetry. If the receiver has its own authentication, that is a separate config layer designed for the topology.

## 5. Same-machine lab configuration

The following example illustrates a Collector receiving OTLP gRPC and HTTP on loopback, applying memory limiter then batch processing, and using the Datadog exporter for all three signals.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
      http:
        endpoint: 127.0.0.1:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
    spike_limit_mib: 128
  batch:
    timeout: 5s
    send_batch_size: 512

exporters:
  datadog:
    api:
      site: ${env:DD_SITE}
      key: ${env:DD_API_KEY}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [datadog]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [datadog]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [datadog]
```

Memory, batch, and timeout values are for lab illustration only. Verify schema and signal support for your exact version and tune to process/container limits. Do not treat `limit_mib` as an absolute guarantee that total RSS will never exceed that number.

This example omits receiver authentication/TLS because it only illustrates a same-machine loopback connection. When applications reside on other hosts, pods, or networks, design listeners and connection security accordingly; do not simply copy a broad bind address and call it done.

If not yet using a signal, start with only the needed pipeline in the lab and add parts as sources become available. Declaring a logs pipeline does not automatically turn stdout into OTLP log records.

## 6. Why declaring a component is not enough

In the Collector configuration model, declaring a component and referencing it in a pipeline are two distinct things. An exporter declared under `exporters` but unused by any pipeline receives no data.

Checks to verify:

```text
Does traces have a pipeline using the OTLP receiver?
Does that pipeline reference the Datadog exporter?
Do metrics and logs have their own corresponding pipelines?
Do component instance names match exactly between declarations and references?
```

Processor order also matters. Memory limiter is placed early to participate in backpressure control per component design; batch is placed later in the example to group data before export. Adding filtering or resource-modifying processors requires understanding their effect on data prior to sending.

Do not use a successful traces test to mark metrics/logs as working. These pipelines run in the same process but have distinct data, errors, and semantics.

## 7. API key and site via environment variables

The example config uses `${env:DD_SITE}` and `${env:DD_API_KEY}` to reference values supplied by the Collector's runtime environment. Confirm the variable substitution syntax supported by the version in use.

The configuration contract can be documented as:

```text
DD_SITE: organization's site, in the format required by the exporter.
DD_API_KEY: secret supplied via the environment's secret management mechanism.
```

A site like `datadoghq.com` is an example of site format, not the default choice for every organization. Do not prepend schemes or intake paths if the config field expects a site string per schema.

Ensure the variables exist inside the Collector process itself. Setting variables in this terminal does not prove a service manager, container, or process launched elsewhere receives them.

When diagnosing, confirm secret presence and source through permitted methods without printing the value. Never put real keys into example commands, issues, or log output. Rotate keys through secret management if needed, while knowing whether the deployment requires a process reload/restart.

## 8. Applications must target the right receiver and transport

For an SDK supporting the corresponding config variables, a logical HTTP lab example could be:

```text
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.version=checkout-42,deployment.environment.name=staging
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318
```

This is an example for an application on the same machine as the lab listener. Verify which variables the runtime/SDK reads, how signals are configured individually, and current exporter environment mappings. Do not treat this snippet as enabling all instrumentation or collecting logs automatically in every language.

If the application uses gRPC, select a transport and endpoint compatible with the gRPC receiver. Do not merely change the port while the exporter still uses a different protocol.

Per-signal endpoints may follow different path rules from the general endpoint depending on the SDK. Inspect effective config to avoid sending to the wrong path. A successful HTTP health check also does not prove the receiver accepted a valid OTLP payload.

## 9. Topology determines the meaning of localhost

| Layout | What to remember |
|---|---|
| App and Collector on same host/network namespace | Loopback can fit this layout |
| Two containers on separate networks | App's localhost is not automatically the Collector |
| Collector sidecar | Must verify how networking is actually shared |
| Remote Collector gateway | Use routable address, design TLS/auth, and restrict access |

If binding the receiver outside loopback, choose the address per architecture and network policy. `0.0.0.0` listens on the corresponding interfaces, not as a destination address for applications to use in place of the Collector hostname.

Check both hops:

```text
Application → Collector receiver.
Collector exporter → appropriate Datadog site/intake.
```

One hop working does not prove the other hop works. Proxies or firewalls on Collector egress may differ completely from the internal path applications use for ingress.

## 10. Identity after mapping

The goal is for profiles, traces, metrics, and logs to correlate by workload, even if not all signals pass through the same Collector.

With OpenTelemetry data, check the actual resource:

| Meaning | Example source to inspect | Result to confirm |
|---|---|---|
| Logical service | `service.name` | Service appears under desired name |
| Software version | `service.version` | Deployed artifacts can be distinguished |
| Environment | Attribute per semantic convention/version in use | Env in Datadog maps accurately |
| Instance/host/container | Appropriate resource metadata | No unintended merging or misidentification of resources |

Environment attribute names can vary across semantic conventions or support rules. Do not assume all aliases are handled identically by the exporter. Verify data after mapping.

Setting `service.name` as a span attribute is not equivalent to setting the resource service. A processor broadly overwriting resources can force every application to share one name.

Do not use pod ID as service name or request ID as version. Those values serve different roles and can cause high cardinality or broken aggregations.

## 11. Host metadata and infrastructure are not automatically complete

A Collector receiving application OTLP does not automatically collect all host metrics, container metrics, or system integrations. If those sources are needed, design appropriate receivers/integrations and clarify which component owns collection.

Resource detection or metadata enrichment via supported components may be needed. However, target the right entity: a Collector gateway host may differ from the application host.

Attaching the gateway's hostname to all received data can misattribute telemetry from multiple applications to the wrong resource. If another Agent already collects the same infrastructure data, avoid duplicate collection and reconcile naming.

Therefore, do not add a host-detection processor by habit without understanding topology. Verify metadata on one record from each workload group before scaling out.

## 12. Verify traces

Trigger a lab request with a known path: HTTP entry, one dependency, and one controlled exception case.

Verify in Datadog:

- Accurate service/env/version.
- Relationship between entry and dependency follows expected semantics.
- Meaningful operation/resource or route without unnecessary dynamic values.
- Duration and errors match application milestones.
- Stack/error attributes preserved per source and mapping.
- Context across services or key async boundaries is neither split nor mislinked.

The Collector cannot fix context already lost before data reaches it. If two parts become separate traces, inspect instrumentation and propagators in the application, not just the exporter.

Do not mark total coverage as passing just because one request produced a trace. JDBC, messaging, async, and custom spans need separate test cases if they are system requirements.

## 13. Verify metrics

Pick a counter and a distribution measurement with known values in the lab. Verify not only that data points appear, but also their meaning:

```text
Metric name after mapping:
Unit:
Source type and temporality:
Dimensions/resource:
Reset behavior on restart:
Aggregation/histogram:
Query used for viewing:
```

A milliseconds value read as seconds or a cumulative counter mishandled can produce a plausible-looking chart with wrong conclusions.

Runtime metrics from OpenTelemetry may differ from a previously used source. Do not assume legacy dashboards remain accurate without updating queries or data sources.

Control high-cardinality attributes such as raw URLs, user IDs, or request IDs. If adding processors to modify/filter dimensions, determine what information is lost and how aggregations are affected before applying broadly.

## 14. Verify logs and correlation

A logs pipeline only receives data when a source actually sends OTLP logs to the receiver. Stdout logs may be collected via another path, which is a separate configuration.

Inspect a lab record:

- Are message, level, and timestamp accurate?
- Do service/env/version match traces?
- Are exception/stack fields truncated or left inside unparsed strings?
- Are trace/span identifiers injected into the record via a supported mechanism?
- Do mapping and pipeline preserve linkage accurately?

Do not manually truncate or reformat IDs with string manipulation to force correlation. Generate multiple requests and an async case to verify context does not bleed across executions.

A trace may no longer be searchable due to collection/retention policy even while the log still exists. Document that limit instead of blaming every missing link on exporter errors.

## 15. Batch, memory limiter, and load pressure

Batching groups data per processor mechanism and configuration, which can reduce send operations. In return, it adds wait latency and memory usage in the pipeline. `timeout` is not a guarantee data always appears within that deadline; network, exporter, and backend also factor in.

Memory limiter participates in memory pressure control via the Collector's mechanism. It does not create infinite processing capacity, replace container limits, or guarantee all data is kept under overload.

Monitor:

| Group | What to watch |
|---|---|
| Ingress | Signals and incoming data rate |
| Process | CPU, memory, and resource limits |
| Pipeline | Processed, refused/dropped, or errored data via internal telemetry |
| Export | Delivery outcomes, latency, errors, and backpressure |
| Application | Whether the SDK exporter errors or affects processing |

Do not increase batch size or memory limit solely to make errors temporarily vanish. Understand bottlenecks, process/container limits, and data requirements first.

## 16. Queue and retry must follow exporter schema

Do not copy queue/retry fields from another exporter into the Datadog exporter and assume they are supported. Each component/version has its own schema and mechanisms.

Before relying on durability, confirm:

```text
Where is buffering/queuing located?
Are limits measured by records, requests, bytes, or another unit?
Which errors trigger retries and for how long?
Is state persisted across restarts, and if so, where is it configured?
When full or expired, how is data handled?
```

A pipeline with retries does not equal exactly-once delivery. Retries, restarts, or ambiguous responses can cause lost or duplicated data depending on the scenario. Do not treat observed record counts as absolute proof for every execution.

Test a controlled brief interruption in the lab if reliability is a requirement. Observe state, memory, recovery time, and data counts; do not test by causing broad network outages on shared systems.

## 17. Sampling and filtering

Data can be selected in the SDK, Collector, or backend. Document all layers:

- Sampling in the application.
- Filtering or sampling-decision processors if used.
- Data lost due to overload or export errors.
- Product ingestion and retention policies.

The Collector cannot recover spans never sent by the application. A tail-sampling pipeline also requires trace data to be routed together per a suitable architecture, with sufficient time and memory for decisions.

Do not strip error attributes or stacks just because they enlarge payloads without evaluating impact on investigations. Nor should you keep every sensitive attribute just to avoid losing context. Select data deliberately and verify post-processing output.

Queryable trace counts do not automatically equal total requests. Use metrics or an appropriate counting source to evaluate throughput and error rates.

## 18. Validate configuration and startup

Use the binary/version's configuration validation mechanism if available before deploying to runtime. When starting via command line, point explicitly to the config file and confirm the process runs the intended artifact.

Inspect startup logs for:

```text
Are there unrecognized components?
Are there invalid schema fields?
Are required environment variables resolved?
Did listeners bind successfully?
Which pipelines are actually enabled?
Are there authentication/connection errors on export?
```

Do not print the entire interpolated configuration if it contains keys. Diagnostics may include payloads or metadata; only raise verbosity within appropriate scope and clean up once evidence is gathered.

Collector internal telemetry helps distinguish receiving from sending. Specific metric names, endpoints, and internal collection config depend on version; do not assume one name or port fits every distribution.

## 19. Hop-by-hop diagnostic table

| Symptom | First check |
|---|---|
| Unknown component/exporter | Distribution/build has component and exact instance name matches |
| Receiver fails to bind | Address, port already in use, permissions, and network namespace |
| App reports send failure | Endpoint, transport, path, TLS, and reachability |
| Receiver gets data but exporter does not send | Pipeline wiring, processors, processing errors, and exporter config |
| Auth/destination error | API key, site, send permissions, proxy, and effective config |
| Traces present but metrics/logs absent | Whether source emits/sends signals and corresponding pipelines exist |
| Wrong service/version | Source resource, overwriting processors, and mapping |
| Some data disappears | Sampling/filtering, memory pressure, send errors, and retention |
| Metrics present but values confusing | Unit, temporality, aggregation, and query |
| Logs do not link to traces | Source context, ID fields, parsing, and mapping |
| Collector CPU/memory rising | Ingress rate, payloads, processors, batching, and export rate |

Verify the last confirmed hop and move forward from there. If OTLP has not arrived, changing the Datadog API key usually will not fix the app-to-receiver hop. If the receiver already ingested data, do not only tweak the SDK while ignoring the exporter.

## 20. Per-signal hands-on exercise

Use synthetic data and small workloads. Run one signal first to narrow scope, then add the remaining signals if targeted.

Sequence:

1. Record distribution and component versions, choose the right site, and supply the secret via the environment mechanism.
2. Validate the lab config and start the Collector.
3. Send a traced request from an application on the same machine.
4. Confirm receiver, pipeline, and data in Datadog by service/env/version.
5. Add a known counter/histogram, verifying mapping and units.
6. Add an OTLP log or designed logs path, verifying correlation.
7. Test one exception and one required async boundary.
8. If needed, test a brief interruption in lab scope and record recovery behavior.
9. Record overhead, data volume, and unmet prerequisites before scaling out.

Do not mark "Collector integration complete" just because the process did not crash. The result must be semantically accurate data where needed.

## 21. Feature scope after integration

The upstream Collector-to-Datadog path handles transport and processing for configured signals. It does not automatically guarantee all specialized application features.

For instance, profiling, Dynamic Instrumentation, or other runtime capabilities may require separate components, configurations, and control paths. Check the version combination and product prerequisites rather than inferring from receiving traces.

Similarly, service maps, Error Tracking, or dashboards require data with proper relationships and attributes. A transport-valid payload can still lack details needed for end features to be useful.

Maintain an evidence-backed compatibility table for key use cases. When changing SDK, Collector, exporter, or semantic conventions, revisit the affected cells rather than only checking connectivity.

## 22. Deployment record template

```text
App service / env / version:
Instrumentation/SDK and signals:
Collector distribution / version:
Component versions or build:
Topology app → Collector → Datadog:

Receiver:
Transport / endpoint / bind:
TLS/auth and network path:

Per-signal pipeline:
Receivers:
Processors and order:
Exporter:
Site and secret source (do not record secret value):

Data:
Resource and service/env/version mapping:
Metrics types/units/temporality:
Logs and correlation:
Sampling/filtering/cardinality:

Operations:
CPU / memory limits:
Batch / buffer / retry per confirmed semantics:
Internal telemetry and diagnostic method:
Per-signal lab results:
Reliability and remaining feature limits:
```

This template lets operators see the exact binary, path, and assumptions producing the data.

## 23. Self-check questions

1. Why does running upstream Collector core not prove the Datadog exporter is present?
2. How does declaring an exporter differ from using it in a pipeline?
3. Does a logs pipeline automatically collect stdout?
4. Which component should hold the Datadog API key in the architecture studied?
5. Why might an application container's localhost fail to reach the Collector?
6. How does the OTLP receiver endpoint differ from the Datadog site?
7. What must you check to know whether service/env/version mapped accurately?
8. Why should a Collector gateway not arbitrarily assign its own host to every application?
9. Does memory limiter guarantee zero data loss and that RSS never exceeds the limit?
10. Why should you not copy queue/retry settings from another exporter without checking the schema?
11. If traces arrive but metrics do not, which layers will you inspect?
12. Does successful data ingest sufficiently prove profiling or dynamic debugging works?

Verify each hop and each signal: the source emits accurate data, the receiver accepts the right transport, the pipeline preserves semantics, the exporter sends to the right organization, and Datadog represents the workload accurately. When that evidence is clear, the upstream Collector becomes an operable and diagnosable integration component.