# Signal Limits and Stability Levels of Contrib Components

The OpenTelemetry Collector processes three primary signals: traces, metrics, and logs. Every receiver, processor, exporter, or connector supports only a specific set of signals. Beyond signal support, each component also has its own stability level. Both pieces of information must be evaluated together when designing a pipeline: a component present in the binary may not handle the required signal, and a component supporting the signal may not yet be stable enough for production.

This is especially important for components in `opentelemetry-collector-contrib`. Contrib is a collection of community-contributed integrations; it does not represent a single uniform maturity level. Some Contrib components are stable, while others are alpha or under active development. Stability levels can even differ across traces, metrics, and logs within the same component, and change across Collector versions.

## 1. Distinguishing signal support from stability level

Two questions must be checked independently:

1. **Signal support:** does the component receive, process, or export this signal?
2. **Stability:** what development maturity level does support for that signal have in this specific version?

For example, a processor might support traces and logs but not metrics. Another component might support all three signals, with metrics still at alpha while traces are stable. You cannot infer the answer to the first question from the second.

| Concept | Answers the question | Example |
|---|---|---|
| Signal support | Which data types does the component handle? | Receiver only accepts logs; connector receives traces and produces metrics |
| Stability level | How mature is that support? | Logs stable, metrics beta |
| Binary availability | Is the component compiled into the executable? | `filelog` is included in the running Contrib binary |
| Pipeline enablement | Is the component declared and wired into a pipeline? | `filelog/app` is referenced in `logs/application` |

A configuration is valid only when all required conditions hold: the component exists in the binary, supports the pipeline's signal, has a compatible configuration, and is wired properly in `service.pipelines`.

## 2. The Collector's three signals

The Collector organizes pipelines by signal:

| Signal | Primary data | Sample pipeline IDs | Common sources |
|---|---|---|---|
| Traces | Spans, span events, parent/child, and trace context | `traces` or `traces/ingress` | OTLP, tracing system receivers |
| Metrics | Aggregated metric instruments and data points | `metrics` or `metrics/platform` | OTLP, host metrics, Prometheus scrape |
| Logs | Log records, severity, body, attributes, and timestamps | `logs` or `logs/application` | OTLP, filelog, syslog |

In YAML, the prefix of a pipeline ID denotes the signal. For example, `traces/edge` is still a traces pipeline; `logs/audit` is a logs pipeline. The suffix after `/` only distinguishes pipelines and does not expand a component's signal support.

## 3. Signal support by component type

Each component category plays a different role in a pipeline:

| Component type | Role | What to verify |
|---|---|---|
| Receiver | Ingests data from a source into a pipeline | Does the receiver accept the declared signal? |
| Processor | Transforms or throttles data inside a pipeline | Does the processor implement support for that signal? |
| Exporter | Sends data to a destination | Can the exporter export that signal to the backend? |
| Connector | Bridges pipelines, potentially converting signals or generating new data | Which signal does it consume and which signal does it emit? |
| Extension | Auxiliary functionality for the Collector | Extensions sit outside signal chains like processors/exporters; check activation via `service.extensions` |

Not every component supports every signal. A logs-only receiver cannot be referenced in a `traces` pipeline. A traces-only processor cannot be added to a `metrics` pipeline. An exporter that does not support logs cannot export log records simply because it is declared at the top level.

Connectors must be examined on both ends. For instance, a connector can act as an exporter in a traces pipeline and a receiver in a metrics pipeline to turn span data into metrics. Verify both input and output signals along with their respective maturity levels.

## 4. Example components and typical signal coverage

The table below illustrates typical coverage across the Collector ecosystem. This is not a guarantee for every release; your deployed component version and distribution remain the authoritative source.

| Component | Type | Typically supported signals | Notes |
|---|---|---|---|
| `otlp` receiver | Receiver | Traces, metrics, logs | Receives OTLP via gRPC/HTTP when built and enabled for the protocol |
| `filelog` receiver | Receiver | Logs | Reads logs from files; not a traces or metrics receiver |
| `hostmetrics` receiver | Receiver | Metrics | Collects host metrics via configured scrapers |
| `batch` processor | Processor | Traces, metrics, logs | Batches data per signal before export |
| `attributes` processor | Processor | Traces, metrics, logs | Processes attributes in contexts supported by the version |
| `otlp` exporter | Exporter | Traces, metrics, logs | Exports OTLP for signals supported in the binary |
| `spanmetrics` connector | Connector | Consumes traces, emits metrics | Converts span data into metric data; requires wiring both pipelines in the proper roles |

For example, `filelog` cannot replace the `otlp` receiver in a traces pipeline. `hostmetrics` generates host metrics and does not read log files. `spanmetrics` has two different signals on its input and output sides and should not be treated simply as an ordinary traces processor.

## 5. Component stability levels

The OpenTelemetry Collector publishes component maturity/stability levels. Exact naming and presentation may depend on release documentation, but common levels include:

| Level | Practical meaning | Considerations |
|---|---|---|
| Development | Under active development; behavior and config may change significantly | Suitable for experiments or development; avoid critical production dependencies |
| Alpha | Early feature; breaking changes may occur | Use only if frequent upgrades and testing are acceptable |
| Beta | More mature, though still subject to change before stable | Can be piloted in bounded environments with a clear upgrade plan |
| Stable | Meets stability guarantees under the project's compatibility policy | Better suited for production; still review release notes |
| Deprecated | No longer recommended; may be removed in a future release | Plan migration to a replacement component |

Do not interpret these levels as absolute guarantees of bug-free quality. Stable does not eliminate the need for testing; Alpha does not mean a component is necessarily unusable. Stability describes maturity expectations and change likelihood, not a substitute for evaluating functionality, performance, security, and workload fit.

## 6. Stability can vary by signal

A single component can hold different statuses for each signal. Illustrative example:

| Hypothetical component | Traces | Metrics | Logs |
|---|---|---|---|
| `exampleprocessor` | Stable | Beta | Alpha |

In this example, you cannot treat the entire `exampleprocessor` as stable and drop it into all three production pipelines without review. Using it for traces may meet stability expectations; using it for metrics or logs carries higher risk or warrants alternatives.

A component may not support a given signal at all; in that case, the corresponding cell has no maturity level because no implementation exists for that signal. "Unsupported" differs from "alpha": the former means no capability at all, while the latter means capability exists at an early stage.

## 7. Contrib is not a stability level

`opentelemetry-collector-contrib` aggregates numerous integrations with external systems and products. This diversity results in uneven support levels, maintainer counts, release cadences, and maturity.

Principles to keep in mind:

- A Contrib component can still be Stable for one or more signals.
- A Core component is not automatically right for every workload or every signal.
- A Contrib component may be Alpha for one signal and Stable for another.
- A distribution may exclude a component from its binary even if it exists in the repository.
- A vendor distribution may package different versions or patches than upstream.

Therefore, never choose a component based solely on a Core/Contrib label. Consult component documentation, per-signal stability, release notes, and the binary inventory of your exact environment.

## 8. Configuring multiple signals with components in the right roles

The example below uses the OTLP receiver for all three signals, the filelog receiver for logs, and the hostmetrics receiver for metrics. `batch` and the `otlp` exporter are used in their respective pipelines:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

  filelog/application:
    include:
      - /var/log/application/*.log

  hostmetrics:
    collection_interval: 30s
    scrapers:
      cpu:
      memory:

processors:
  batch:

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]

    metrics:
      receivers: [otlp, hostmetrics]
      processors: [batch]
      exporters: [otlp]

    logs:
      receivers: [otlp, filelog/application]
      processors: [batch]
      exporters: [otlp]
```

This example illustrates signal routing; configuration fields must be verified against your Collector version and component distribution. `tls.insecure: true` is for test/controlled-network environments only; production requires proper TLS and authentication. The binary must include `filelog` and `hostmetrics` to use those two receivers.

Points to note:

- The `otlp` receiver ingests traces, metrics, and logs.
- `filelog/application` is wired only into the logs pipeline.
- `hostmetrics` is wired only into the metrics pipeline.
- `batch` is used for the signals the component supports.
- The `otlp` exporter must support and be configured for each signal pipeline.

If a component type is present in the binary but does not support the referenced signal, the configuration will be invalid or the pipeline will fail to initialize as expected. Verify error messages with the exact binary and release.

## 9. Connectors can convert between signals

Connectors are special because they can consume data from a source pipeline and provide data to a destination pipeline. For example, `spanmetrics` consumes spans from a traces pipeline and generates metrics for a metrics pipeline.

```mermaid
flowchart LR
    A[OTLP receiver] --> B[Traces pipeline]
    B --> C[spanmetrics connector]
    C --> D[Metrics pipeline]
    D --> E[OTLP exporter]
```

When using a connector, check:

1. Input signal the connector consumes.
2. Output signal the connector provides.
3. How the connector is referenced as an exporter in the source pipeline.
4. How the connector is referenced as a receiver in the destination pipeline.
5. Stability levels of both input and output sides if published separately in documentation.

Not every connector converts signals. Some connectors link or aggregate data for specific purposes. Read the component documentation instead of guessing from its name or category.

## 10. How stability levels influence production decisions

Choosing components for production should balance functional requirements against tolerance for change:

| Situation | How to choose |
|---|---|
| Core pipeline directly affecting observability data | Prefer components marked stable for the target signal |
| Specialized data source integration only available in Contrib | Evaluate component by signal, maturity, maintainers, and release cadence |
| Alpha component is the only way to obtain needed data | Pilot in bounded scope, pin version, and prepare a fallback plan |
| Beta component serving critical workloads | Run integration/load tests and maintain a rollback plan |
| Deprecated component | Plan migration; avoid creating new dependencies on it |
| Component does not support the required signal | Pick another component or redesign the pipeline architecture |

For Alpha/Beta components, clarify who tracks release notes, who owns configuration updates, and the timeline for handling breaking changes. Do not upgrade Collector versions in production solely for a desired feature in a new component without testing compatibility.

## 11. Verifying signal support and maturity by version

Before writing YAML, pinpoint the exact Collector distribution and version being deployed. Then inspect the component documentation for that corresponding release:

1. Look up the component by its type name, not just an instance name `type/name`.
2. Confirm which section the component belongs to: receiver, processor, exporter, connector, or extension.
3. Confirm supported signals.
4. Record the stability level for each signal your pipeline needs.
5. Check configuration fields, defaults, and breaking changes for the version.
6. Verify the component actually exists in the binary.

Common commands to inspect a binary:

```bash
otelcol --version
otelcol components
```

If using Contrib or a vendor executable, substitute the actual binary name, e.g., `otelcol-contrib`. The component list indicates what is compiled into the binary; it does not always replace per-signal stability documentation. If binary output does not show full maturity details, cross-reference release documentation or the module's metadata.

## 12. Validating configuration does not replace stability evaluation

The validate command can verify YAML structure, component types, and certain configuration errors:

```bash
otelcol validate --config=/etc/otelcol/config.yaml
```

Subcommands may vary by version/distribution; check `--help` for your executable. A configuration passing validation shows that the binary can parse and initialize the config within the command's checks. It does not prove:

- Components are Stable.
- All signals are handled accurately for business needs.
- Components can sustain production load.
- No data loss or memory pressure occurs.
- Backends receive the right schema and semantics.

Therefore, validation must be paired with integration tests, appropriate load tests, and monitoring of Collector runtime metrics and logs.

## 13. Workflow for upgrading the Collector and Contrib components

When upgrading Collector versions, do not merely verify that the executable starts. Evaluate changes for every component in use:

1. Record the current Collector version, distribution, and component list.
2. Review release notes for the Collector and relevant components.
3. Check whether signal support changed.
4. Check whether stability levels rose, dropped, or shifted to Deprecated.
5. Check configuration changes, defaults, semantic conventions, and renamed fields.
6. Build or obtain the exact candidate distribution; verify binary inventory.
7. Validate the config using the candidate binary.
8. Run tests for every signal, connector, and pipeline branch.
9. Run trials under representative load, watching memory, queues, export errors, and dropped data.
10. Roll out incrementally across environments while retaining rollback capability.

Do not arbitrarily bump a single Contrib module version if it is incompatible with your Collector release line. For custom distributions, pin module versions via the manifest and rebuild the entire binary reproducibly.

## 14. Maintaining a component matrix for your system

An inventory table helps operations teams know why each component is included in the binary and which pipelines depend on it.

| Component ID | Type | Required signals | Stability per signal | Pipeline | Owner |
|---|---|---|---|---|---|
| `otlp` | Receiver | Traces, metrics, logs | Record from verified release | All OTLP pipelines | Platform |
| `filelog/application` | Receiver | Logs | Record from verified release | `logs/application` | Runtime |
| `hostmetrics` | Receiver | Metrics | Record from verified release | `metrics/platform` | Platform |
| `batch` | Processor | Matching pipeline signal | Record from verified release | Traces/metrics/logs | Platform |
| `otlp` | Exporter | Destination signals | Record from verified release | All outbound pipelines | Observability |

Stability cells in operational tables should be populated from the running release rather than copied statically from old documentation. You can add version, verification date, release notes link, and risk acceptance decisions.

## 15. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Component exists in binary, yet pipeline reports signal unsupported | Component has no implementation for that signal | Check signal support for the exact version |
| Config works for traces, yet fails when adding metrics | Different maturity or signal support | Check separate status and config schema for metrics |
| Assuming all Contrib components are Alpha | Confusing repository with stability level | Check maturity per component and per signal |
| Assuming a component Stable for one signal is Stable for all | Stability can differ across signals | Record a separate matrix per signal |
| `otelcol components` lists component, yet config fails | Wrong component ID, signal, or config fields | Check `type/name`, pipeline, and version docs |
| Connector does not pass data to destination pipeline | Input/output roles or signals wired incorrectly | Check both pipelines and connector semantics |
| Version upgrade breaks old config | Breaking changes or deprecations | Read release notes, validate, and test before rollout |
| Pipeline validates cleanly, yet production drops data | Validation does not test runtime load behavior | Load-test and monitor dropped items/export errors |

## Component selection checklist

- [ ] Identify signals to receive, process, and export.
- [ ] Confirm component types exist in the deployed binary.
- [ ] Check component signal support for the exact version.
- [ ] Check stability level individually for each required signal.
- [ ] Do not treat Core/Contrib as a stability level.
- [ ] Verify receivers, processors, exporters, and connectors in their proper roles.
- [ ] For connectors, confirm both input and output signals.
- [ ] Prefer Stable for critical production pipelines; document risks if using Alpha/Beta.
- [ ] Maintain migration plans for Deprecated or unmaintained components.
- [ ] Validate with the target binary and test every signal pipeline.
- [ ] Record version, maturity, component owner, and release notes in an operational matrix.

Signal support tells you which telemetry types a component can handle; stability level tells you how mature that implementation is in a specific version. With Contrib, both properties can differ across traces, metrics, and logs within the same component. Review the matrix per release, verify binary inclusion, wire the proper signal pipelines, and test before deployment. Evaluating per signal prevents misusing components, reduces breaking-change risks, and keeps Collector pipelines stable during upgrades.
