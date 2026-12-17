# Roles of jaeger_storage, jaeger_storage_exporter, and jaeger_query

## Objective

In Jaeger v2, trace ingestion, data writing, and query serving are distinct responsibilities within the OpenTelemetry Collector component model. Three commonly encountered components are `jaeger_storage`, `jaeger_storage_exporter`, and `jaeger_query`. Their names look similar, yet they operate at different points in the architecture:

- `jaeger_storage` initializes and manages configured storage backends.
- `jaeger_storage_exporter` receives spans from a traces pipeline and writes them to the selected backend.
- `jaeger_query` reads data from the backend to provide the Query API and Jaeger UI.

Understanding these boundaries helps write accurate configurations, identify which components to enable, and quickly isolate issues such as "Collector received spans, yet Jaeger UI finds no traces." This article focuses on the trace path; specific backends and detailed configuration fields should be verified against the deployed Jaeger v2 release.

## Where the three components sit in the architecture

A typical data path can be represented as follows:

```mermaid
flowchart LR
    A[OpenTelemetry Application] -->|OTLP| B[OTLP receiver]
    B --> C[Traces processors]
    C --> D[jaeger_storage_exporter]
    S[jaeger_storage extension] --> E[(Trace storage backend)]
    D -->|write spans| E
    E -->|read spans| Q[jaeger_query extension]
    Q --> H[HTTP API and Jaeger UI]
    Q --> G[gRPC Query API]
```

`jaeger_storage` provides and manages named backends. Both the exporter and query extension reference that backend by configuration name. The exporter handles the write path from the pipeline; the query extension handles the read path serving search and trace inspection. The OTLP receiver and processors sit ahead of the exporter, so they decide which data reaches the storage step.

| Component | Component Type in Jaeger v2 | Primary Responsibility | Not Responsible For |
|---|---|---|---|
| `jaeger_storage` | Extension | Declares, initializes, and manages storage backends | Does not receive OTLP directly; does not provide a search UI |
| `jaeger_storage_exporter` | Exporter | Transfers spans from pipeline into the specified trace storage backend | Does not expose Query APIs and does not generate traces from apps |
| `jaeger_query` | Extension | Reads storage, serves Query API and UI | Does not receive spans from the traces pipeline to write to storage |

A backend can be memory storage for testing or a durable backend supported by the distribution. `jaeger_storage` is the backend configuration and management layer; it does not equate to a single specific database.

## `jaeger_storage`: declaring and managing backends

`jaeger_storage` is the extension used to configure the backends that other Jaeger components will use. The `backends` map assigns names to individual storage configurations. These names serve as references: exporter and query do not repeat the full backend config, instead pointing to the declared backend.

Minimal local example using a memory backend:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        memory:
          max_traces: 100000
```

In this example, `primary` is the logical backend name; `memory` selects the backend type, and `max_traces` caps the number of traces retained in memory per component configuration. This is a learning configuration. Data in memory storage lacks durability across process lifecycles and can be lost when Jaeger restarts. Do not use it to store production traces that must be retained.

For real environments, replace the backend configuration with a storage type supported in the running Jaeger v2 binary or distribution. Verify available backend components, connection options, authentication, TLS, pool limits, timeouts, and retention policies. Do not infer that a backend present in another OpenTelemetry Collector distribution is also compiled into the Jaeger binary.

The extension must be declared and enabled in `service.extensions` to be initialized in the process. Writing the component config without listing the extension in the enabled list can prevent storage-dependent components from functioning as expected.

## `jaeger_storage_exporter`: the write path from the pipeline

`jaeger_storage_exporter` is the exporter dedicated to Jaeger. It receives trace spans that have passed through receivers and processors and writes them into the referenced storage backend. In this architecture, the exporter is the bridge between the Collector pipeline and Jaeger storage.

Example exporter configuration pointing to backend `primary`:

```yaml
exporters:
  jaeger_storage_exporter:
    trace_storage: primary
```

The name `primary` must match a backend declared in `jaeger_storage`. If the name is wrong or the backend is not initialized, the exporter cannot write to the intended target. The exporter is referenced in `service.pipelines.traces.exporters`; declaring it under `exporters` without adding it to a pipeline means no trace data path uses it.

Processors run before the exporter. Thus, sampling or filter processors can drop spans before they reach storage. The batch processor can group spans into batches prior to writing. When investigating missing span counts, determine whether data reached the exporter and whether processors dropped it beforehand.

The exporter is responsible for forwarding data to storage via the supported interface. It does not determine which services appear in the UI, nor does it expose a query API. If exporter logs show write failures, inspect the backend, access permissions, connectivity, timeouts, and storage health.

## `jaeger_query`: the read path and Query API

`jaeger_query` is the extension providing Jaeger's query capabilities. It reads trace data from the configured backend and serves queries such as service lists, operation lists, trace searches, and single-trace lookups. Jaeger UI consumes these APIs to render lists and timelines.

Example query extension configuration:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: primary
    http:
      endpoint: 0.0.0.0:16686
    grpc:
      endpoint: 0.0.0.0:16685
```

The `storage.traces` field selects the backend containing traces to read. In the example, query reads from `primary`. The HTTP endpoint is typically used for the UI and HTTP Query API; the gRPC endpoint serves compatible clients. Ports and bind interfaces can be changed in deployment configuration. When running in Kubernetes, control Services, NetworkPolicies, TLS, and access permissions per environment requirements.

`jaeger_query` must be declared and enabled in `service.extensions`. It does not write spans from pipelines. If the query extension runs normally yet points to an empty backend or a different backend than the exporter writes to, the UI may find no traces even though the receiver ingested data.

## Combining all three components in one configuration

The following example illustrates a Jaeger v2 process receiving OTLP, batching, writing to memory storage, and exposing the Query API. Memory backend configuration is suitable only for learning or short-term testing.

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: primary
    http:
      endpoint: 0.0.0.0:16686
    grpc:
      endpoint: 0.0.0.0:16685

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Read the configuration across three layers:

1. **Component declarations:** `extensions`, `receivers`, `processors`, and `exporters` define each component's settings.
2. **Enabling extensions and wiring pipelines:** `service.extensions` enables storage and query; `service.pipelines.traces` connects the OTLP receiver, processors, and storage exporter.
3. **Sharing the backend:** `jaeger_storage` creates a backend named `primary`; the exporter writes to `primary`; query reads traces from `primary`.

Component names in YAML must match components built and registered in Jaeger v2. When deploying, inspect sample configs and docs for the exact version because backend types, options, and available components can change across releases. Do not use this illustrative snippet as a complete production config: it omits TLS, authentication, resource limits, durable retention, backups, and operational policies.

## Backend wiring rules between write and read paths

A valid configuration must ensure exporter and query reference the same backend holding the traces to be queried. Multiple backends with different names can exist, but you must deliberately design where data is written and where query reads from.

| Configuration | Behavior | Outcome During Verification |
|---|---|---|
| Exporter writes `primary`, query reads `primary` | Write and read paths share a backend | Written traces can be found via Query API if pipeline and backend work |
| Exporter writes `primary`, query reads `archive` | Components use two different backends | UI does not see traces newly written to `primary` |
| Exporter references nonexistent backend name | Cannot initialize or write as intended | Inspect component config errors and startup/export logs |
| Query references nonexistent backend | Query cannot read expected trace source | Check query initialization errors and backend name |
| Both use memory backend | Data readable during process lifetime | Data can be lost after restart or upon hitting trace cap |

Do not check only the backend name. Even if exporter and query reference the same name, verify that configuration points to the exact same cluster, database, namespace, or tenant. Two configs with identical backend names across two environments or two independent processes do not automatically share data.

## Distinguishing ingest, write, and query errors

When traces do not appear in the UI, split investigation into three questions:

1. **Did spans reach the pipeline?** Check the application, SDK exporter, OTLP receiver, and receive metrics. If the receiver receives nothing, check endpoint, protocol, TLS, DNS, port, and network policy.
2. **Did the exporter write spans?** Check processors, sampling, filters, exporter error logs, backend status, and write metrics. If spans are dropped before the exporter, fixing storage will not solve the problem.
3. **Is Query reading the right data?** Check `jaeger_query.storage.traces`, backend name, query endpoint, time range, service filter, access permissions, and backend health.

The table below suggests starting points:

| Symptom | Component to Check First | Likely Causes |
|---|---|---|
| No incoming data received | OTLP receiver and SDK exporter | Wrong endpoint/protocol, blocked connection, SDK uninitialized, or source sampling |
| Receiver gets spans but storage does not grow | Processors and `jaeger_storage_exporter` | Filter/sampling drops spans, exporter points to wrong backend, write errors, or overloaded storage |
| Exporter writes successfully but UI is empty | `jaeger_query` | Query reads another backend, wrong tenant/time range, or query cannot connect to storage |
| UI has trace but misses some spans | Pipeline and backend | Sampling, processor filters, partial export errors, or expired retention |
| Traces vanish after restart | Backend type configured by `jaeger_storage` | Using memory or non-persistent storage |
| Query is slow while ingest is normal | `jaeger_query` and backend | Under-resourced backend, broad queries, suboptimal indexes, or connection limits |

Whenever possible, generate a test trace with a recognizable `service.name`, operation, and timestamp. Track that same trace across receiver, exporter, and query to locate the first hop where data disappears. This separates "failed to write" from "written but not queryable."

## Hands-on configuration verification

### Exercise 1: verify write and read paths

1. Run Jaeger v2 with a local config where `jaeger_storage`, `jaeger_storage_exporter`, and `jaeger_query` all point to backend `primary`.
2. Send a request from an instrumented application and confirm the OTLP receiver accepts data.
3. Open the Jaeger UI, choose the service, and search for the newly generated trace.
4. Open the trace and verify the Trace ID, spans, and sent attributes.
5. Restart the process to observe the difference between memory storage and a durable backend.

### Exercise 2: simulate backend mismatch

In a test environment, configure the exporter to write to `primary` while query reads from another declared backend. Send a new trace and observe query failing to find that trace. Restore query back to `primary`, re-run the search, and verify the trace appears. Do not run this experiment in production serving live users.

### Exercise 3: identify which component owns a failure

Test each failure individually locally: misconfigure the OTLP endpoint, misconfigure the exporter backend name, misconfigure the query backend, and restart with memory storage. For each case, record logs, metrics, and UI symptoms. Map each symptom to the right component and identify which signal proves the failure occurred at that hop.

## Configuration review checklist

- [ ] `jaeger_storage` declares clearly named backends with supported backend types.
- [ ] `jaeger_storage` and `jaeger_query` are enabled in `service.extensions`.
- [ ] `jaeger_storage_exporter` is declared and wired into the traces pipeline.
- [ ] Exporter's `trace_storage` references the exact backend name.
- [ ] `jaeger_query.storage.traces` references the backend holding traces to read.
- [ ] OTLP receiver, processors, and exporter reside in the right `traces` pipeline.
- [ ] Startup logs contain no component instantiation or storage connection errors.
- [ ] A test trace was sent and retrieved via the Query API or UI.
- [ ] Production backend has appropriate retention, backups, security, capacity, and alerting.
- [ ] Behavior after restart and during temporary storage unavailability has been verified.

## Key takeaway

`jaeger_storage` manages backends; `jaeger_storage_exporter` writes spans from the pipeline; `jaeger_query` reads the backend to serve the API and UI. The three components can reference the same named backend, yet they do not substitute for one another's responsibilities. When traces do not appear, check pipeline input, exporter write outcomes, and the backend query is reading in order.

## References

- [Jaeger v2 Documentation](https://www.jaegertracing.io/docs/2.23/) — Jaeger v2 architecture, configuration, and operations.
- [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — relationship between ingest, storage, and query.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — version-specific component and pipeline structure.
- [OpenTelemetry Collector Configuration](https://opentelemetry.io/docs/collector/configuration/) — declaring components, enabling extensions, and wiring pipelines.
