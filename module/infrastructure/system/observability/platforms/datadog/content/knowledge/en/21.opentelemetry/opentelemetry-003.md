# Datadog Distribution of OpenTelemetry Collector and DDOT

When an application already emits OpenTelemetry, the operations team must choose a path to receive, process, and send telemetry to Datadog. Because the Collector sits between the application and the backend, this decision affects pipeline configuration, metadata, reliability, upgradability, and support scope.

This lesson belongs to the **OpenTelemetry** chapter of the Datadog module, focusing on the DDOT Collector and how to position it within an observability architecture. You will distinguish the distribution from the protocol/SDK, read traces–metrics–logs pipelines, and verify data from the application to Datadog.

Product documentation evolves over time. As of **29/11/2026**, Datadog uses DDOT for the OpenTelemetry component suite built/supported by Datadog, while distinguishing the DDOT Collector from the Collector running alongside the Datadog Agent.

## 1. What is DDOT in the context of OpenTelemetry?

Datadog OpenTelemetry, abbreviated as DDOT, is the set of OpenTelemetry components built and supported by Datadog. SDK and Collector choices can be made independently; choosing the DDOT Collector does not force applications to switch to the DDOT SDK at the same time. [Source: OpenTelemetry in Datadog](https://docs.datadoghq.com/opentelemetry/).

In guides referring to "Datadog Distribution of OpenTelemetry Collector," the focus is on the **Collector distribution**: a binary/image packaging a curated set of components and integrations.

Distinguish the concepts:

| Concept | Role |
| --- | --- |
| OpenTelemetry API/SDK | Generates and processes telemetry inside the application |
| OTLP | Protocol for transmitting telemetry |
| OpenTelemetry Collector | Process that receives, processes, and exports data |
| Collector distribution | Packaged Collector build with a specific set of components |
| DDOT Collector | Collector distribution built and maintained by Datadog |
| Datadog Exporter | Component that sends telemetry to Datadog |
| Datadog Connector | Component that computes trace metrics from spans |

Do not use OTLP and DDOT as synonyms. An upstream SDK can send OTLP to the DDOT Collector; a DDOT SDK can also send to an upstream Collector in supported combinations.

## 2. Distinguishing DDOT Collector from Agent's Collector

Current documentation describes different deployment paths:

| Path | Characteristics |
| --- | --- |
| DDOT Collector | Collector deployed with OpenTelemetry tooling on Kubernetes; currently in Preview |
| Agent's Collector | OpenTelemetry Collector running alongside the Datadog Agent as a separate process |
| Agent OTLP endpoint | Agent ingesting OTLP directly, not a Collector pipeline configured by you |
| Upstream Collector | Upstream distribution or another build maintained by the team |
| Direct OTLP ingest | Sending to the appropriate OTLP intake without an intermediate Collector |

Datadog describes Agent's Collector as a separate process running alongside the Agent, whereas the Agent OTLP endpoint is the Agent's built-in OTLP ingestion capability. [Source: Send OpenTelemetry Data Through the Datadog Agent](https://docs.datadoghq.com/opentelemetry/setup/agent/).

The DDOT Collector in current guidance is built/supported by Datadog and is in Preview status; the documented deployment path is Kubernetes. [Source: DDOT Collector](https://docs.datadoghq.com/opentelemetry/setup/ddot_collector/).

Therefore, when reading an older guide or an active manifest, record clearly:

```text
Image/binary name:
Version:
Standalone or alongside Agent:
Management tool:
Configuration source:
OTLP path from application:
Target exporter:
```

Do not simply note "using DDOT" and assume every deployment shares the same ports, chart values, or features.

## 3. Where to place the Collector in the architecture?

A simple application architecture:

```text
Instrumented application
  - traces
  - metrics
  - logs if SDK/logs path configured
         |
         | OTLP
         v
DDOT Collector
  receiver -> processors -> exporter
         |
         v
Datadog
```

The Datadog Agent can run on the same infrastructure to provide other capabilities such as integrations or Agent-dependent features. Recommending running the Agent does not mean sending the same application telemetry through both the Agent and the Collector. [Source: DDOT architecture and Agent](https://docs.datadoghq.com/opentelemetry/setup/ddot_collector/).

A model that needs clearer separation in Kubernetes deployments:

```text
Application pod
     |
     v
Collector per chosen topology
     |
     +--> Datadog Exporter --> Datadog

Datadog Agent
     +--> separately assigned integrations/features
```

If a node-level Collector and a gateway coexist, define what each tier does. Do not add a tier merely because a chart is available; each tier adds configuration surface, a resource budget, and a diagnostic path.

## 4. Distribution determines which components can be used

Mentioning a processor in configuration does not mean the running binary contains that processor.

DDOT has a packaged list of receivers, processors, exporters, connectors, and extensions per release. Datadog defines different support scopes for supported, community, and custom components. [Source: Included components](https://docs.datadoghq.com/opentelemetry/setup/ddot_collector/#included-components), [Support levels](https://docs.datadoghq.com/opentelemetry/compatibility/#support-levels).

Before moving an upstream config to DDOT, inventory:

| Group | Example function types |
| --- | --- |
| Receiver | OTLP, Prometheus, file logs, host/kubelet data |
| Processor | Batch, memory control, resource attributes, transform/filter |
| Exporter | Datadog, OTLP to another backend |
| Connector | Trace metrics or routing between pipelines |
| Extension | Health, storage, or build-specific support functions |

Check against the **chosen release**, not only the latest list on the website. DDOT image versions and upstream component versions do not share the same numbering scheme; inspect the release manifest rather than inferring from matching numbers.

If a component is missing, options include redesigning, using an appropriate distribution, or building an extended distribution per guidelines. Adding custom components also requires re-evaluating support scope and upgrade procedures.

## 5. Reading standard pipeline structure

The Collector has distinct configuration blocks and only uses a component when referenced in a corresponding service pipeline. Processor ordering in a pipeline is part of processing behavior. [Source: OpenTelemetry Collector Configuration](https://opentelemetry.io/docs/collector/configuration/).

Model:

```text
receivers:
  declare how data is received

processors:
  declare processing steps

connectors:
  link/transfer data between pipelines

exporters:
  declare export destinations

service.pipelines:
  assemble components into actual paths
```

An OTLP receiver can accept multiple signals, yet each signal still needs its own pipeline. Seeing traces in Datadog does not prove metrics or logs have connected delivery paths.

Similarly, declaring an exporter without wiring it into a pipeline creates no export path. When investigating, trace from receiver through each step to exporter for **each signal**.

## 6. Datadog Exporter and Connector do two different things

The Datadog Exporter sends traces, metrics, and logs to Datadog. The Datadog Connector computes trace metrics from spans and forwards the output into the metrics pipeline. [Source: Configure the Datadog Exporter and Connector](https://docs.datadoghq.com/opentelemetry/setup/collector_exporter/datadog_exporter/).

Visualized as:

```text
OTLP traces
    |
    v
Traces pipeline
    +--> Datadog Exporter: spans
    |
    +--> Datadog Connector
              |
              v
         Trace metrics
              |
              v
         Metrics pipeline
              |
              v
         Datadog Exporter
```

The Connector does not send a copy of traces to Datadog as a second trace exporter. In this branch, it produces metric data from spans.

If sampling is added before the Connector, the spans the Connector sees can change. You must design where metrics are calculated according to goals rather than placing sampling in every pipeline and expecting requests/errors/latency numbers to stay intact.

A service with traces but missing or inaccurate trace metrics requires checking the Connector, input spans, semantic attributes, and the metrics pipeline—not just the API key.

## 7. Illustrative configuration for three signals

The example below describes the **application OTLP ingestion pipeline**. It does not replace full DDOT deployment manifests, hostname/infrastructure configuration, or Kubernetes RBAC.

Batch/memory values are lab parameters for reading configuration, not standard sizing for every workload:

```yaml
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
    limit_mib: 256
    spike_limit_mib: 64

  batch:
    timeout: 5s
    send_batch_size: 100
    send_batch_max_size: 200

connectors:
  datadog/connector:
    traces:
      compute_top_level_by_span_kind: true
      peer_tags_aggregation: true
      compute_stats_by_span_kind: true

exporters:
  datadog:
    api:
      key: ${env:DD_API_KEY}
      site: ${env:DD_SITE}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [datadog, datadog/connector]

    metrics:
      receivers: [otlp, datadog/connector]
      processors: [memory_limiter, batch]
      exporters: [datadog]

    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [datadog]
```

DDOT Kubernetes guides use the Connector in traces/metrics pipelines along with appropriate stats calculation options. [Source: DDOT Kubernetes pipelines](https://docs.datadoghq.com/opentelemetry/setup/ddot_collector/kubernetes/).

Reading the configuration section by section:

- `otlp` receives HTTP or gRPC on the selected ports.
- `memory_limiter` sets processing thresholds inside the Collector; it is not a guarantee the process will never exceed a certain RAM level.
- `batch` groups data before sending.
- `datadog/connector` receives spans from traces and feeds trace metrics into metrics.
- `datadog` sends to the site using an API key supplied via the environment.
- The logs pipeline only receives **OTLP logs**; it does not yet tail stdout/files.

Endpoint `0.0.0.0` listens on the Collector's interfaces. When deploying, restrict network paths to the intended topology; this is not a requirement to expose OTLP publicly to the Internet.

Do not hard-code API keys directly in shared config files. Deployments must provide `DD_API_KEY`, `DD_SITE`, and required metadata according to the chosen guide.

## 8. SDK configuration: protocol and endpoint must match

For SDKs supporting the corresponding standard variables, a reference configuration:

```text
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=lab,service.version=otel-lab-v1
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://<COLLECTOR_HOST>:4318
```

Replace the Collector host according to the actual connection path: node-local endpoint, Service, or gateway of the chosen topology.

OTLP exporters have a general endpoint and per-signal endpoints; for HTTP, rules for appending signal paths differ between variable types. For example, a traces-specific endpoint must account for the `/v1/traces` path per SDK configuration. [Source: OTLP Exporter Configuration](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/).

Common mistakes:

| Mismatch | Consequence to check |
| --- | --- |
| HTTP/protobuf sent to gRPC port | Protocol/connection error |
| Path appended twice to endpoint | Sending to wrong URL |
| SDK only enables traces | Metrics/logs pipelines have no input |
| Wrong host inside container | Application sends to its own loopback |
| Missing flush on process exit | Final batch never reaches Collector |
| Wrong service/env/version | Data arrives but is hard to find or split into wrong groups |

Configuring a logs receiver does not automatically make existing loggers emit OTLP logs. You must select an appropriate SDK logging pipeline or file/container log receiver, then avoid sending the same event through two paths.

## 9. Kubernetes deployment requires more than pipeline content

Per current guidance, the DDOT Collector can be deployed using the OpenTelemetry Operator or the OpenTelemetry Collector Helm chart. Node-level examples include OTLP ports, metadata, and required permissions for the enabled collection components. [Source: Install the DDOT Collector on Kubernetes](https://docs.datadoghq.com/opentelemetry/setup/ddot_collector/kubernetes/).

Before deploying, record:

```text
Collector image and version:
Operator/chart version:
Topology:
Namespace:
OTLP exposure:
ServiceAccount/RBAC:
Secret providing API key/site:
Hostname/node identity:
Enabled infrastructure receivers:
Resource requests/limits:
Config source and update mechanism:
```

For images, pick a verified tag; do not use `latest` as reproducible evidence.

Changing the image in a resource does not automatically configure Secrets, hostname, ports, or log mounts. If adding file/container log collection or host metrics, also check read permissions and metadata for those parts specifically.

An application-only OTLP pipeline configuration can be used to learn the data path, but does not verify that host/container dashboards will be complete.

## 10. Metadata determines whether data can be correlated

Important resource attributes:

| OpenTelemetry attribute | Meaning |
| --- | --- |
| `service.name` | Service generating telemetry |
| `deployment.environment.name` | Deployment environment |
| `service.version` | Application version |
| Host/container/Kubernetes attributes | Linkage to corresponding infrastructure |

Datadog maps service/environment/version attributes per semantic conventions to unified service tags. [Source: OpenTelemetry metadata in Datadog](https://docs.datadoghq.com/opentelemetry/).

Do not upsert the same `service.name` onto all telemetry in a Collector receiving data from multiple services. That can overwrite valid source identities.

Hostname must also stay consistent across the Collector, Agent, and node/gateway tiers. Do not assign a gateway's hostname as the application host just because the gateway is the final export hop. [Source: Hostname and Tagging](https://docs.datadoghq.com/opentelemetry/config/hostname_tagging/).

When verifying, pick one trace, metric, and log from the same lab service and compare their tags. Having all three signals across three separate screens does not prove they share the right identity for cross-signal investigation.

## 11. DDOT does not automatically make every Datadog feature equivalent

Feature availability depends on the combination of SDK, Collector/Agent route, runtime, and related components.

Datadog maintains compatibility matrices by SDK and destination; some features require an Agent running alongside. OTLP data reaching the backend does not mean every Datadog SDK feature appears automatically. [Source: Datadog and OpenTelemetry Compatibility](https://docs.datadoghq.com/opentelemetry/compatibility/).

A team requirements table could look like:

| Need | Evidence to confirm |
| --- | --- |
| Distributed traces | Accurate parent–child and service chain |
| Trace metrics | Requests/errors/latency within expected range |
| Logs correlation | Accurate context IDs and identity |
| Host/container correlation | Proper metadata and infrastructure source |
| Profiling/debugging/DB features | SDK/Agent/Collector combination is in the support matrix |
| Export to another backend | Corresponding exporter and pipeline tested |

Do not select a Collector based solely on it having an OTLP receiver. Look at the features the team actually uses and the operational responsibility at each layer.

Similarly, a community component present in the binary does not automatically carry the same support scope as a Datadog-supported component.

## 12. Migrating from upstream Collector to DDOT

A technically safe path:

1. Save current image/config and dependent consumers.
2. List every component in pipelines/extensions.
3. Cross-check them against the target DDOT release.
4. Add environment/Secret/hostname per DDOT guidance.
5. Validate configuration using the chosen binary/image.
6. Run a lab or canary scope with controlled data.
7. Compare signals, metadata, and Collector health.
8. Expand or roll back to the prior image/config based on results.

Current migration guidance describes switching the image while keeping pipeline config when components match; exporters may stay the same. It also notes requirements for providing API key and hostname to the Collector, even in some pipeline configs not using the Datadog Exporter. [Source: Migrate to the DDOT Collector](https://docs.datadoghq.com/opentelemetry/migrate/upstream_to_ddot_collector/).

"Just swap the image" thus describes the distribution change part, not skipping pre-migration checks.

Do not simultaneously change SDK, sampling, naming conventions, and Collector distribution if the initial goal is evaluating DDOT. When multiple layers change together, it is hard to explain the root cause of missing data or changed metrics.

## 13. Monitoring the Collector itself as a collection service

A healthy Collector does not merely mean the pod is in Running state.

Observe:

| Boundary | Evidence |
| --- | --- |
| Receiver | Data accepted or refused |
| Processors | Filter/drop, memory pressure, or processing errors |
| Exporter | Success, send errors, queue, and retries if supported/configured |
| Process | CPU, memory, restarts/OOM |
| Target data | Traces/metrics/logs with accurate identity in Datadog |

The OpenTelemetry Collector provides internal telemetry for observing its own behavior. Specific metric names and configuration must be checked against the release. [Source: Collector Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/).

When intake fails, do not simply increase batch size. Oversized payloads, full queues, wrong API/site, or network errors need to be isolated separately.

The Collector also does not guarantee exactly-once delivery. Retry, queue, and persistence behavior depend on the exporter/configuration. Evaluate data loss or duplicate delivery by workload rather than assuming adding a Collector automatically provides full durability.

## 14. Avoiding duplicate collection and sending when Agent coexists

Some common duplication paths:

```text
App OTLP logs -> DDOT -> Datadog
App stdout -> Agent tail -> Datadog
```

If that is the same log event, you can end up with two unintended copies of the data.

Other cases:

- Collector and Agent simultaneously collecting an equivalent set of host/container metrics.
- SDK sending traces through two exporters to the same Datadog organization.
- Two Collector instances scraping the same target without HA/deduplication design.
- Tail sampling/filtering placed across multiple layers making datasets hard to explain.

Create a responsibility table:

| Signal | Measurement source | Primary delivery path | Unused or dedicated-purpose path |
| --- | --- | --- | --- |
| App traces | Chosen SDK | DDOT Collector | Specify clearly |
| App metrics | Chosen SDK | DDOT Collector | Specify clearly |
| App logs | OTLP or file/container | Single chosen path | Specify clearly |
| Host/container metrics | Agent or appropriate receiver | Per design | Specify clearly |

Looking only at total log counts or metric graphs is insufficient to prove there are no duplicates. Use tagged lab data with a known emission count and inspect the entire collection path.

## 15. Hands-on exercise: validating a DDOT path

Prepare a Kubernetes lab environment meeting current DDOT guidance. This exercise does not require enabling every infrastructure receiver; focus first on application OTLP.

### Step 1 — Lock down the deployment

Record image/version, Operator/chart, config, and required environment variables. Match pipeline components against the distribution.

Use the validation mechanism of the selected image/binary or deployment tooling. A parseable config does not substitute for an end-to-end test.

### Step 2 — Generate controlled telemetry

Use an instrumented lab application to emit:

- One trace with a child span.
- One metric with a known value/unit.
- One log carrying trace context, if the logs path is configured.

Attach service `orders-api`, env `lab`, version `otel-lab-v1`, and a run ID on appropriate signals. Do not use Trace ID or random run IDs as metric tags.

### Step 3 — Trace data flowing through the Collector

Confirm the receiver accepts the right protocol. Check processor/exporter errors and Collector identity. If there is no incoming data, check the SDK/network before changing the exporter.

### Step 4 — Verify in Datadog

| Signal | What to confirm |
| --- | --- |
| Trace | Resource, service chain, parent–child, and time range |
| Metric | Name after mapping, type, unit, tags, and expected value |
| Log | Message, service/env/version, and correlation context |
| Trace metrics | Connector working and metrics pipeline has data |
| Infrastructure | Accurate metadata if included in lab scope |

Do not mark PASS for logs just because traces appeared. Nor should you expect the Collector to create logs from a logger with no connected collection path.

### Step 5 — Test a bounded failure

In the lab config, induce one failure such as an endpoint/protocol mismatch or a component absent from the image, then observe the diagnostic symptoms.

Restore before testing the next scenario. You do not need to put an invalid real API key in logs or expose secrets in output to test the exporter.

### Step 6 — Record results and final state

```text
SDK and version:
Collector distribution/image/version:
Topology:
OTLP endpoint/protocol:
Components:
Verified signals:
Metadata:
Collector health:
Consumers/dashboards to monitor:
Remaining limitations:
Final configuration:
```

## 16. Quick diagnostics and self-assessment

| Symptom | Priority check |
| --- | --- |
| Collector fails to start | Missing component, config schema, or missing required env var |
| App reports OTLP errors | Endpoint, protocol, DNS, and network |
| Traces exist but trace metrics missing | Connector and metrics pipeline |
| Metrics exist but tags wrong | Resource attributes and mapping |
| Traces exist but logs missing | Logger/logs exporter or file/container receiver |
| Host identity hard to match | Node/gateway metadata and Agent topology |
| Volume jumped after adding Agent | Duplicate collection/sending paths |
| Swapped image and dashboards shifted | Component/mapping/version and dependent consumers |
| Pod Running but data stopped | Receiver/exporter/internal telemetry |
| Advanced feature missing | Compatibility of SDK + Collector + Agent |

Explain: how the DDOT Collector differs from the Agent's OTLP receiver; why SDK and Collector are two separate choices; what the Datadog Connector produces; and what conditions must be checked before switching distributions.

You have met the objective when you can diagram the path of each signal, specify Collector/Agent responsibilities, and prove accurate data reaches Datadog. At that point, DDOT becomes a deployable option that can be evaluated and operated, rather than just a new image in a manifest.