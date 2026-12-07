# Multiple Pipelines of the Same Type and `type/name` Syntax

The OpenTelemetry Collector can run multiple pipelines ingesting the same signal type—such as traces, metrics, or logs. Each pipeline can use its own chain of receivers, processors, and exporters to serve a distinct goal: processing telemetry per environment, separating application and infrastructure data, sending an archive copy under a different policy, or deriving metrics from traces.

When configuring multiple pipelines, distinguish **component ID** from **pipeline ID**. Component IDs generally take the form `type` or `type/name`, such as `otlp`, `otlp/archive`, or `batch/traces`. Pipeline IDs take the form `signal` or `signal/name`, such as `traces`, `traces/archive`, or `metrics/platform`. Both IDs look syntactically similar, yet belong to two different areas of the configuration.

## 1. What Is a Pipeline in the Collector?

A pipeline is a processing flow for a single signal. A basic pipeline comprises three component groups:

- **Receiver:** ingests telemetry from OTLP, Jaeger, Prometheus, or other sources.
- **Processor:** manipulates data—batching, filtering, modifying attributes, memory limiting, or sampling.
- **Exporter:** sends telemetry to a backend or another destination.

~~~mermaid
flowchart LR
    A["Receiver"] --> B["Processor 1"]
    B --> C["Processor 2"]
    C --> D["Exporter"]
~~~

Pipelines are declared under `service.pipelines`. Simply declaring components in `receivers`, `processors`, `exporters`, or `connectors` does not run them; a pipeline under `service` must reference them.

Each pipeline handles exactly one signal: `traces`, `metrics`, or `logs`. Referenced components must support the signal required by that pipeline. For example, you cannot place a traces-only processor inside a metrics pipeline.

## 2. Component IDs Have the Form `type/name`

In the Collector, components are identified by component ID. General structure:

~~~text
<type>
<type>/<name>
~~~

Where:

- `type` is the component type, usually matching the factory/component name, such as `otlp`, `batch`, `memory_limiter`, `attributes`.
- `name` is an identifier chosen by the configurator to distinguish multiple instances of the same type.
- The `/name` suffix is optional when only one instance of that type is needed.

Examples:

| Component ID | Interpretation |
|---|---|
| `otlp` | An OTLP receiver or exporter instance in its respective section |
| `otlp/primary` | OTLP instance named `primary` |
| `otlp/archive` | OTLP instance named `archive` |
| `batch/traces` | Batch instance dedicated to the traces branch |
| `batch/metrics` | Batch instance dedicated to the metrics branch |
| `attributes/redact` | Attributes instance used for filtering/redaction policies |

Component names must match between declaration and reference. For instance, if you declare `otlp/archive` under `exporters`, the pipeline must reference `otlp/archive` verbatim, not `otlp` or `archive`.

Component sections act as role-based namespaces. An `otlp` receiver and an `otlp` exporter can coexist because one is declared under `receivers` and the other under `exporters`. They have independent configurations and roles despite sharing the type name.

## 3. Pipeline IDs Also Have the Form `signal/name`

Under `service.pipelines`, pipeline keys begin with the signal:

~~~text
traces
traces/<name>
metrics
metrics/<name>
logs
logs/<name>
~~~

Example:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/primary]

    traces/archive:
      receivers: [otlp]
      processors: [batch/archive]
      exporters: [otlp/archive]

    metrics/platform:
      receivers: [otlp]
      processors: [batch/metrics]
      exporters: [prometheus]
~~~

Here:

- `traces` and `traces/archive` are two distinct pipelines, both processing traces.
- `metrics/platform` is a metrics pipeline.
- `otlp`, `batch/archive`, and `otlp/archive` are component IDs referenced inside each pipeline.

The part after the slash in a pipeline ID is the pipeline name, not a component name. `traces/archive` does not reference a component named `archive`; it simply identifies a traces pipeline named `archive`.

Use descriptive names such as `traces/primary`, `traces/archive`, `metrics/platform`, `logs/security`. Short, consistent names make configurations, startup logs, and diagnostics easier to read.

## 4. Multiple Pipelines of the Same Type Can Have Distinct Processing Chains

A Collector can declare multiple traces pipelines. Each pipeline can use different processors and exporters.

Example: the primary pipeline sends traces to a fast-query backend; the archive pipeline strips certain attributes before sending to archive storage.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter/primary:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256

  memory_limiter/archive:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256

  batch/primary:
    timeout: 5s
    send_batch_size: 1024

  batch/archive:
    timeout: 10s
    send_batch_size: 512

  attributes/archive:
    actions:
      - key: user.email
        action: delete
      - key: request.body
        action: delete

exporters:
  otlp/primary:
    endpoint: telemetry-primary:4317
    tls:
      insecure: true

  otlp/archive:
    endpoint: telemetry-archive:4317
    tls:
      insecure: true

service:
  pipelines:
    traces/primary:
      receivers: [otlp]
      processors: [memory_limiter/primary, batch/primary]
      exporters: [otlp/primary]

    traces/archive:
      receivers: [otlp]
      processors:
        [memory_limiter/archive, attributes/archive, batch/archive]
      exporters: [otlp/archive]
~~~

This is an illustrative example. `insecure: true` is only suitable in test environments or controlled networks; production requires proper TLS and authentication. Verify components and options against the deployed Collector distribution/version.

Both pipelines reference the `otlp` receiver, so data ingested by that receiver enters both pipelines. This is intentional fan-out. The archive pipeline has its own processing chain, so deleting attributes in the archive branch does not alter data entering the primary branch.

## Multiple Exporters in One Pipeline vs. Multiple Pipelines

These two patterns solve different needs:

- One pipeline with multiple exporters: all exporters receive the exact same data after the same processor chain. This fits when sending identical telemetry to multiple destinations.
- Multiple pipelines of the same signal: each pipeline has its own processor chain and exporters. This fits when data copies need different processing, filtering, or routing policies.

Example of one pipeline fanning out to two backends:

~~~yaml
service:
  pipelines:
    traces/dual-export:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/primary, otlp/archive]
~~~

Both exporters receive data after `memory_limiter` and `batch`. If the archive backend requires stripping attributes or using a different policy, create a separate pipeline branch like `traces/archive` above.

A component ID referenced by multiple pipelines can be reused in configuration, though runtime semantics depend on the component type. A shared receiver can fan out data to every pipeline referencing it; processors and exporters are instantiated per pipeline to preserve isolated processing chains and state. Verify component/version-specific behavior when relying on queues, state, or lifecycle.

## 5. Same Receiver in Multiple Pipelines Does Not Load-Balance

This is the most common misconfiguration. If two pipelines of the same signal reference the same receiver ID, the receiver can send data to both pipelines. It does not automatically send half the requests to pipeline A and the other half to pipeline B.

Example:

~~~yaml
service:
  pipelines:
    traces/one:
      receivers: [otlp]
      processors: [batch/one]
      exporters: [otlp/one]

    traces/two:
      receivers: [otlp]
      processors: [batch/two]
      exporters: [otlp/two]
~~~

With this configuration, the same trace ingested by `otlp` passes through both pipelines. If both exporters point to the same backend, the backend may receive duplicate data. If the exporters send to two different backends, those are two intentional copies.

To split data into disjoint subsets, you need explicit routing/filtering mechanisms or separate sources/endpoints. Renaming pipelines alone creates no data-splitting condition.

## 6. Splitting Data with Separate Receivers and Endpoints

A straightforward way to partition sources is using two receiver instances on different endpoints. Producers send each group of data to the corresponding endpoint.

~~~yaml
receivers:
  otlp/primary:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

  otlp/archive:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4327

processors:
  batch/primary: {}
  batch/archive: {}

exporters:
  otlp/primary:
    endpoint: telemetry-primary:4317
    tls:
      insecure: true

  otlp/archive:
    endpoint: telemetry-archive:4317
    tls:
      insecure: true

service:
  pipelines:
    traces/primary:
      receivers: [otlp/primary]
      processors: [batch/primary]
      exporters: [otlp/primary]

    traces/archive:
      receivers: [otlp/archive]
      processors: [batch/archive]
      exporters: [otlp/archive]
~~~

Here two pipelines ingest data from two different OTLP ports. Producers must be configured to send the right data to the right endpoint. This partitions sources at the sender side and does not classify spans by attributes automatically.

If producers send the same trace to both receivers, that trace still appears in both pipelines. Clearly define which source sends to which endpoint.

## 7. Splitting Data by Attributes Using Routing or Filters

When a single input stream must be classified by attributes, use routing/filtering components supported by your Collector distribution and version.

Example goals:

- Traces with `deployment.environment.name=production` go to the production pipeline.
- Staging traces go to the staging pipeline.
- Audit logs go to a backend with separate retention.
- Certain sensitive attributes are removed from the archive branch.

Determine which component makes the decision and at which stage. Routing can be done via a connector or processor depending on component type, version, and signal requirements. Check the documentation for the corresponding component before choosing OTTL syntax or a routing table.

Do not wire the same receiver into two pipelines and expect the Collector to split by attributes on its own. If both pipelines receive all data, filtering must be done explicitly in each branch or in a routing component upstream of distribution.

For mutually exclusive branches, test conditions to ensure a record enters only its intended branch. For an archive branch needing a complete copy, intentionally fan out first and then apply branch-specific filters.

## 8. Where Are Component IDs Declared and Referenced?

The Collector has two primary configuration parts:

1. Root sections declaring components and their configurations.
2. `service` activating components by referencing IDs in pipelines.

Example:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc: {}

processors:
  batch/traces:
    timeout: 5s

exporters:
  debug/traces:
    verbosity: basic

service:
  pipelines:
    traces/diagnostic:
      receivers: [otlp]
      processors: [batch/traces]
      exporters: [debug/traces]
~~~

References must match declared IDs verbatim:

| Declaration | Correct reference |
|---|---|
| `receivers.otlp` | `receivers: [otlp]` |
| `processors.batch/traces` | `processors: [batch/traces]` |
| `exporters.debug/traces` | `exporters: [debug/traces]` |

If a pipeline references an undeclared ID, the Collector cannot build the pipeline. If a component is declared but unreferenced in `service.pipelines`, that component does not participate in running pipelines.

## 9. Can One Component Be Used in Multiple Pipelines?

One component ID can be referenced from multiple pipelines if the component supports the corresponding signals and usage. For example, an OTLP receiver can feed traces, metrics, and logs pipelines.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch/traces:
    timeout: 5s
  batch/metrics:
    timeout: 30s
  batch/logs:
    timeout: 5s

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch/traces]
      exporters: [otlp]

    metrics:
      receivers: [otlp]
      processors: [batch/metrics]
      exporters: [otlp]

    logs:
      receivers: [otlp]
      processors: [batch/logs]
      exporters: [otlp]
~~~

In this example, one OTLP receiver accepts three signals and each signal goes through its own pipeline. Processors have distinct names so batch intervals can be tuned per signal. The OTLP exporter is also referenced across all three pipelines.

Sharing capability depends on component role and signal support. Not every receiver, processor, or exporter supports all three signals. Verify component type, distribution, and version before referencing.

## 10. Processor Order in Each Pipeline

The processor list is declared in execution order. Order affects results.

Example:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256

  attributes/redact:
    actions:
      - key: user.email
        action: delete

  batch:
    timeout: 5s

service:
  pipelines:
    logs/security:
      receivers: [otlp]
      processors: [memory_limiter, attributes/redact, batch]
      exporters: [otlp/security]
~~~

In this pipeline, `memory_limiter` precedes other processing steps, the `attributes` processor strips selected fields, and `batch` groups data before export.

Do not swap processor order without examining semantics. For example, running sampling before vs. after a processor that edits attributes may expose different values to sampling policies. Filtering before batching can also alter batch sizes and exported volume.

## 11. Connectors and Linked Pipelines

A connector is a component that can act as an exporter in a source pipeline and a receiver in a destination pipeline. It links pipelines or generates derived signals.

Conceptual example:

~~~yaml
connectors:
  spanmetrics/checkout:
    # Connector config depends on version and installed component.

service:
  pipelines:
    traces/checkout:
      receivers: [otlp]
      processors: [batch/traces]
      exporters: [spanmetrics/checkout, otlp/traces]

    metrics/derived:
      receivers: [spanmetrics/checkout]
      processors: [batch/metrics]
      exporters: [otlp/metrics]
~~~

In this example, the `spanmetrics` connector receives traces from the traces pipeline and emits metrics to the metrics pipeline. The exact same connector ID appears in both roles: exporter of the source pipeline and receiver of the destination pipeline.

A connector is not a pipeline name. Connector IDs still follow component `type/name` syntax. Only use connectors included in your distribution and verify required configuration for the exact version.

## 12. Naming Conventions for Operational Clarity

Use consistent conventions so operators recognize signal, purpose, and role at a glance:

| ID type | Example | Meaning |
|---|---|---|
| Receiver | `otlp/edge` | OTLP receiver at the edge tier |
| Receiver | `otlp/archive-input` | Receiver for the archive stream |
| Processor | `batch/traces` | Batching for traces |
| Processor | `attributes/log-redact` | Log attribute filtering |
| Exporter | `otlp/primary` | Primary backend |
| Exporter | `otlp/archive` | Archive backend |
| Pipeline | `traces/primary` | Primary traces pipeline |
| Pipeline | `traces/archive` | Archive traces pipeline |
| Pipeline | `logs/security` | Security logs pipeline |

A few guidelines:

- Use lowercase and short, meaningful words.
- Avoid giving two instances of the same type similar names with unclear purposes.
- Use consistent suffixes for components belonging to a branch when it improves readability.
- Do not use a pipeline name as a component ID.
- Do not assume the `name` suffix has special meaning to the Collector; it is primarily an instance identifier label.
- Keep names stable so startup logs and alerts remain easy to correlate.

## 13. Common Configuration Errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Collector reports nonexistent component | Pipeline references wrong ID | Compare IDs in declaration section and pipeline |
| Both pipelines receive all data | Both reference the same receiver without routing/filtering | Check receiver ID and splitting conditions |
| Data sent twice | Two pipelines export to the same backend | Check exporter lists and ingest flow |
| Pipeline fails to start | Component does not support the pipeline's signal | Check receiver/processor/exporter compatibility |
| Component declared but inactive | Not referenced under `service` | Check `service.pipelines` |
| Archive branch changes alter primary branch data | Sharing one pipeline or mixing up processing flows | Separate processor chains per pipeline |
| Same component ID declared twice | Duplicate ID in the same component group | Rename instance and update references |
| Connector emits no destination signal | Missing connector link in source or destination pipeline | Check both exporter and receiver roles |
| New pipeline spikes CPU/memory | Fan-out duplicates data or adds processors/exporters | Measure throughput, queues, and resources per pipeline |

## 14. Validating Configuration Before Running

Before deploying, verify the configuration using the validate command of the exact Collector build, for example:

~~~bash
otelcol validate --config=collector.yaml
~~~

The executable name may vary by distribution, such as the contrib build or a custom package. Use the exact binary being deployed to avoid validating against a build with a different component list.

Once the config is valid:

1. Check startup logs to confirm which pipelines were initialized.
2. Send a test trace, metric, and log to each receiver.
3. Confirm each record reaches the right pipeline and exporter.
4. Check for unintended fan-out.
5. Verify filters/routing classify attributes accurately.
6. Monitor queues, export failures, memory, and CPU.
7. Test shutdown/restart to verify exporters flush per policy.

A syntactically valid YAML config can still be logically wrong—for instance, two pipelines both receiving all data while operators assume they split load. Test using sample data with identifiable sources and branches.

## 15. Multi-Pipeline Design Checklist

- [ ] Distinguished component ID `type/name` from pipeline ID `signal/name`.
- [ ] Every component is declared with a unique ID within its respective group.
- [ ] All IDs referenced in pipelines match declared IDs verbatim.
- [ ] Pipeline keys start with the right signal: `traces`, `metrics`, or `logs`.
- [ ] All components in a pipeline support the corresponding signal.
- [ ] Identified any receivers shared across multiple pipelines.
- [ ] Understood that a shared receiver can fan out data to every pipeline referencing it.
- [ ] Configured routing/filters if data needs to be partitioned into distinct sets.
- [ ] Processor chains and execution order are defined separately per pipeline.
- [ ] Branch exporters do not accidentally export duplicates to the same backend.
- [ ] Connectors are wired properly in exporter and receiver roles.
- [ ] Validated with the exact Collector distribution/version.
- [ ] Tested data flowing through each pipeline and measured load after adding branches.

## 16. Conclusion

The Collector uses component IDs to identify receivers, processors, exporters, and connectors; the syntax is typically `type` or `type/name`. Pipeline IDs sit under `service.pipelines` and start with the signal, optionally followed by a custom name such as `traces/archive` or `logs/security`.

Multiple pipelines of the same signal help isolate processing chains, exporters, and data policies. However, referencing the same receiver does not split load; it can deliver the same data into every connected pipeline. To partition data, configure routing/filters or separate receivers/endpoints. Clear component and pipeline naming, checking signal support, validating with the exact Collector version, and testing each branch keep configurations readable, prevent duplicate ingestion, and control resource load.
