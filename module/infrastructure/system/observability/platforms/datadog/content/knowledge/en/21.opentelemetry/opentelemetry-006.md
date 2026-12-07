# Sending Directly to OTLP Intake When Appropriate

Direct ingestion means the OpenTelemetry SDK or platform exporter sends telemetry over HTTPS directly to Datadog, without passing through a Datadog Agent or OpenTelemetry Collector that you operate. This option is useful when an extra collection process cannot run alongside the application, though responsibilities for configuration, data hygiene, and reliability move closer to the application.

This lesson focuses on the three signals—metrics, logs, and traces: choosing the right path, configuring exporters, verifying data for investigation, and recognizing when to move to a Collector.

## 1. Choose direct intake based on deployment constraints

Datadog recommends the Agent or Collector for production systems that can deploy those components. They provide a centralized place to enrich metadata, process signals, and control sampling. Direct intake fits environments that restrict auxiliary processes, such as short-lived functions or managed platforms. Check the managed platforms list before choosing per-signal endpoints. [Datadog OTLP intake](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/).

For example, the payments team runs a reconciliation job on a managed service. The platform allows declaring an OTLP exporter but prohibits running a sidecar. The team still needs to know which jobs failed, which release caused slowdowns, and how long the bank call took. Direct ingestion is an architectural option worth evaluating.

Another team manages an entire Kubernetes cluster with many services and needs to strip sensitive attributes under a unified policy. In that context, the operational cost of running a Collector may pay off through more convenient centralized data control.

| System question | Sign direct intake fits | Sign to consider a Collector |
|---|---|---|
| Can a separate collector process run? | Platform does not allow it | Can operate sidecar, daemon, or gateway |
| Where must metadata be enriched? | SDK or platform already supplies enough | Need resource detection and shared normalization |
| Do policies change frequently? | Few services, relatively stable config | Many teams need centrally enforced policy |
| Where are access keys held? | Trusted backend or platform secret store | Need to narrow secret distribution |
| During network outages, must data persist long? | Quantified data loss is acceptable | Need queues and appropriate persistence |
| Must whole traces be inspected before keeping? | SDK sampling meets requirements | Decisions require whole-trace information |

These are design questions. One favorable answer is not enough to dictate replacing an entire pipeline.

## 2. Draw a clear boundary between instrumentation and export

```mermaid
flowchart LR
    R[Request or job] --> I[Instrumentation]
    I --> S[OpenTelemetry SDK]
    S --> B[In-process batching and buffer]
    B --> E[OTLP HTTP exporter]
    E --> D[Datadog intake by site and signal]
    D --> Q[Query and investigation]
```

Instrumentation creates spans, records measurements, or emits log records. The SDK processes those records. The exporter encodes and sends them to the backend. Changing the endpoint only changes the destination; it does not add missing instrumentation.

For example:

- HTTP server instrumentation exists, but database client library instrumentation is missing: traces may lack query segments.
- Metric exporter exists, but the app has not registered a meter or periodic reader: no basis to expect custom metrics.
- Log exporter exists, but the logging framework is not bridged to OpenTelemetry: console lines will not automatically become OTLP log records.
- Exporter env vars are set, but a manually initialized SDK ignores them: deployment config is not affecting the running SDK.

Before troubleshooting networking, verify specifically which SDK is initialized, which providers are registered, and which instrumentation generates data.

## 3. Select endpoints by platform, site, and signal

The endpoint is part of routing configuration. Determine simultaneously:

1. Whether the platform has a dedicated endpoint published by Datadog.
2. Which Datadog site the organization uses.
3. Whether sending traces, metrics, or logs.
4. Which protocol the exporter actually uses.

Direct trace intake supports OTLP over HTTP with Protobuf or JSON; it does not support gRPC. This lesson uses `http/protobuf` for consistent examples. [Datadog OTLP traces intake](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/traces/).

Do not reuse hostnames copied from another organization just because the product name looks similar. Nor should you assume all three signals share the exact same hostname. Open the official configuration page for each, select the right site, and copy the full URL:

| Value to prepare | Configuration page | Signal path suffix |
|---|---|---|
| Traces URL | [OTLP traces](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/traces/) | `/v1/traces` |
| Metrics URL | [OTLP metrics](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/metrics/) | `/v1/metrics` |
| Logs URL | [OTLP logs](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/logs/) | `/v1/logs` |
| URL for managed platforms | [Managed platforms](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/managed_platforms/) | Per platform and signal guidance |

### Distinguish base endpoint from signal-specific endpoint

With OTLP/HTTP, the generic variable `OTEL_EXPORTER_OTLP_ENDPOINT` is a base URL from which the SDK constructs signal paths. Signal-specific variables like `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` hold the URL for traces, including the required path. Environment variable support also depends on the SDK. [OpenTelemetry OTLP exporter configuration](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/).

Example illustrating URL rules, not an actual Datadog address:

```text
Generic variable:
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-backend.example.invalid
HTTP SDK builds:
https://otel-backend.example.invalid/v1/traces

Signal-specific variable:
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://otel-backend.example.invalid/v1/traces
SDK uses the configured specific URL.
```

Addresses with `.invalid` are for explanation only. Do not deploy this example literally.

A common mistake is putting a URL that already includes `/v1/traces` into the base endpoint variable, causing the exporter to append the path a second time. When debugging, inspect the final target URL after the SDK applies configuration.

## 4. Example configuration for a trusted backend

The following example uses PowerShell, suited for an application that already has an OpenTelemetry SDK or compatible autoconfiguration. The three placeholders must be replaced with real HTTPS URLs from documentation for the right site. `DD_API_KEY` must already be supplied by a secret management system.

```powershell
if ([string]::IsNullOrWhiteSpace($env:DD_API_KEY)) {
    throw 'Missing Datadog API key in process environment'
}

$env:OTEL_SERVICE_NAME = 'reconciliation-worker'
$env:OTEL_RESOURCE_ATTRIBUTES = 'deployment.environment.name=staging,service.version=2026.11.29'

$env:OTEL_EXPORTER_OTLP_TRACES_PROTOCOL = 'http/protobuf'
$env:OTEL_EXPORTER_OTLP_TRACES_ENDPOINT = '<YOUR_OTLP_TRACES_ENDPOINT>'
$env:OTEL_EXPORTER_OTLP_TRACES_HEADERS = 'dd-api-key=' + $env:DD_API_KEY + ',compute_stats=true'

$env:OTEL_EXPORTER_OTLP_METRICS_PROTOCOL = 'http/protobuf'
$env:OTEL_EXPORTER_OTLP_METRICS_ENDPOINT = '<YOUR_OTLP_METRICS_ENDPOINT>'
$env:OTEL_EXPORTER_OTLP_METRICS_HEADERS = 'dd-api-key=' + $env:DD_API_KEY
$env:OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE = 'delta'

$env:OTEL_EXPORTER_OTLP_LOGS_PROTOCOL = 'http/protobuf'
$env:OTEL_EXPORTER_OTLP_LOGS_ENDPOINT = '<YOUR_OTLP_LOGS_ENDPOINT>'
$env:OTEL_EXPORTER_OTLP_LOGS_HEADERS = 'dd-api-key=' + $env:DD_API_KEY
```

Launch the application from the configured environment or declare the corresponding variables via the deployment platform's mechanism. Setting variables in a terminal window does not alter the environment of an already-running process.

This template should be trimmed to only the signals actually in use. If just rolling out traces, enable traces only and verify before expanding.

Key points when applying:

- `OTEL_SERVICE_NAME` sets a stable service name for search and grouping.
- Resource attributes describe the environment and version of the process.
- The `dd-api-key` header supplies the Datadog intake key.
- `compute_stats=true` requests trace metric computation on the direct trace intake path.
- Metric temporality must actually be enforced by the SDK; declaring the variable does not prove the SDK honored it.
- These variables do not install an SDK, register providers, or create log bridges.

If configuring the SDK in code, map each value to the API of your version. Some APIs accept a full URL; others separate host and URL path. Read method signatures rather than transferring strings verbatim across languages.

Never place API keys in source code, snippets sent to colleagues, config screenshots, or debug logs. When checking, log only whether the key is loaded, never print header contents.

## 5. Managed platforms and serverless need tailored configuration

### Managed platforms with dedicated endpoints

If the platform appears on the supported list, use its dedicated endpoint. Datadog specifies that this endpoint group does not use the `dd-otlp-source` header; remove that header when switching from generic configurations. Host metadata sent here does not automatically add hosts to the Infrastructure Host List. [OTLP intake for managed platforms](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/managed_platforms/).

In practice, two actors might export data:

| Exporting actor | Where endpoint and key are configured | What to confirm |
|---|---|---|
| Platform-managed exporter | Platform integration page or secrets | Which signals the platform exports and what metadata it attaches |
| In-app SDK | Application environment or init code | Whether the SDK is compatible with dedicated endpoint config |

Before enabling an in-app exporter, check whether the platform already sends the same data. A log might be exported by both the platform and the SDK simultaneously; two successful paths can still produce duplicate records.

### Serverless per corresponding cloud guide

Datadog's serverless guidance uses trace headers `dd-api-key`, `dd-otlp-source=serverless`, and `compute_stats=true`. The SDK must supply platform-specific resource attributes; use platform attributes to identify the workload. [OTLP intake for serverless](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/serverless/).

Example updating only the traces header line once the serverless branch is confirmed:

```powershell
$env:OTEL_EXPORTER_OTLP_TRACES_HEADERS = 'dd-api-key=' + $env:DD_API_KEY + ',dd-otlp-source=serverless,compute_stats=true'
```

Do not apply this line uniformly to every managed endpoint. An internal architectural label of "serverless" is insufficient to infer headers; follow the configuration published by Datadog for the actual platform.

For short-lived functions, also test very fast exits and timeouts. In-process buffers may not finish sending before the runtime stops or freezes. Lifecycle integration, flushing, and shutdown must follow the SDK and runtime in use, with explicit timeouts.

## 6. Metrics: temporality must be right before sending

Direct metrics intake requires delta for data with aggregation temporality; cumulative is rejected. If supported by the SDK, use `OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta`; otherwise configure via the SDK API. Per current documentation effective 01/09/2026, explicit and exponential histograms are stored natively; `histograms` and `summaries` fields in metric config headers are ignored. [Datadog OTLP metrics intake](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/metrics/).

### Understanding delta through a counting example

Suppose a job records a counter increment for each record processed. Three consecutive intervals process 8, 5, and 9 records:

| Observation interval | Records in interval | Total since startup |
|---|---:|---:|
| 0–10 seconds | 8 | 8 |
| 10–20 seconds | 5 | 13 |
| 20–30 seconds | 9 | 22 |

The delta sequence is 8, 5, 9 paired with the respective time windows. The cumulative sequence is 8, 13, 22 accumulating from the start point. Relabeling the cumulative sequence as delta without changing values would sum to 43 instead of 22.

Temporality applies to Sum, Histogram, and ExponentialHistogram models. A Gauge represents a sampled value at a point in time without that cumulative semantics. Therefore, do not subtract two temperature or active-connection readings just to "convert a gauge to delta." [OpenTelemetry metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/).

The arithmetic above illustrates the concept, not a requirement for the application to subtract counters manually. A compliant SDK manages aggregations and timestamps.

### Do not verify just by "seeing a line on a chart"

For a custom reconciliation metric, answer:

- Does the measurement represent records started, completed, or failed?
- Does a retry create a new measurement?
- Is the duration unit seconds or milliseconds?
- When the process restarts, how is the data series identified?
- Does the metric include record IDs or request IDs that cause series explosion?
- Is the same workload reporting through both a direct exporter and an older pipeline?

Define metric names and dimensions before building dashboards. For instance, using a bounded status `result=success|failure` is far easier to control than using full exception messages as a dimension.

When inspecting histogram percentiles, check metric type, unit, and bucket structure for the time range under analysis. A plausible-looking p99 does not prove the underlying data has adequate resolution near alert thresholds.

## 7. Traces and APM stats are two results to verify

Datadog does not calculate trace metrics by default for directly ingested traces. The `compute_stats=true` header enables this calculation; the recommended Collector path can compute APM trace metrics before sampling. [Configuring trace metrics for direct ingest](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/traces/).

Consider three observation points in an example:

```text
100 requests arrive at the application
    |
    +-- SDK decides to record/export 10 traces
              |
              +-- Direct intake receives the exported spans
                         |
                         +-- Stats computed from received intake data
```

This is a hypothetical scenario to highlight data limits. If the SDK drops information before the exporter, a header sent to the backend cannot reconstruct spans never exported. Do not assume enabling stats computation restores every request dropped by sampling.

Therefore, separate two acceptance criteria:

| Criterion | How to evaluate in a small test |
|---|---|
| Traces exist for investigation | Locate the test request, inspect spans and parent-child relationships |
| Suitable throughput, error, latency stats exist | Compare against known synthetic requests and errors, accounting for sampling and time windows |

A trace can include external API calls, database queries, and internal processing. When debugging, check span name, span kind, status, timing, and inter-service links. Sharing a service name does not prove context propagated across HTTP or queues.

If the goal is an SLO covering all requests, choose a measurement source preserving that meaning. You can use business metrics or HTTP metrics independent of trace retention, alongside traces for investigation.

## 8. Logs need an actual path producing OTLP log records

OTLP logs intake receives data via the HTTP exporter. Documentation also describes the `keep_raw_message` option: by default a JSON body may be parsed into attributes; enabling this option keeps the body as a `message` string. Only change it when there is a clear parsing need. [Datadog OTLP logs intake](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/logs/).

On the application side, distinguish:

```text
Logging framework
    -> OpenTelemetry bridge or appender
    -> LoggerProvider and processor
    -> OTLP log exporter
    -> Datadog logs intake
```

Writing JSON to stdout may belong to a separate pipeline depending on whether the platform collects console logs. Nor does an arbitrary HTTP POST containing JSON automatically constitute valid OTLP/HTTP JSON.

An example reconciliation log should express outcome and technical context:

```json
{
  "message": "Reconciliation batch completed",
  "batch.result": "success",
  "batch.records": 22,
  "dependency": "bank-gateway"
}
```

This is only an illustrative body, not an envelope to POST directly to the OTLP endpoint. The SDK constructs resource, scope, timestamp, and standard log record fields.

When logs are emitted within a span context, check whether the SDK/bridge injects trace ID and span ID into the appropriate fields. If work hops across threads or async tasks, context must travel with the work. Do not invent a new trace ID for a log and expect it to link to an existing trace.

During testing, induce a controlled error, grab the request's trace, and search for the related log. If linkage fails, inspect context and mapping before changing every log pipeline at once.

## 9. Metadata governs whether data can be found again

On the direct path, resource detection must happen in the SDK or platform prior to export. Datadog advises using platform resource attributes for serverless and managed workloads rather than setting an arbitrary `host.name`. [Hostname and tagging for direct OTLP intake](https://docs.datadoghq.com/opentelemetry/config/hostname_tagging/).

A minimal identification set in the example:

| Meaning | Illustrative value | Purpose |
|---|---|---|
| Service | `reconciliation-worker` | Locate workload |
| Environment | `staging` | Separate testing from operations |
| Version | `2026.11.29` | Compare releases |
| Platform | Attributes matching cloud/runtime | Attach telemetry to proper resource |
| Business outcome | Defined finite set | Analyze success rates |

Illustrative values do not replace required platform resource attribute lists. Use SDK-supported detectors or declare them per corresponding guidance.

Do not invent a fresh hostname on every function invocation just to make searching easier. If you need to distinguish an execution, choose an appropriate field and verify where it surfaces. An identifier useful for finding a trace should not necessarily become a dimension on every metric.

Also verify how data displays after ingestion. An attribute existing in a payload does not prove it is indexed or becomes a tag the way the team queries it.

## 10. Buffers, batching, and lifecycle are part of the design

Direct export consumes resources and network connections of the application process. When transport slows down, operations must know where data queues, how long it waits at most, and under what conditions it is dropped.

Suppose a workload generates an average of 120 spans per second. If the destination cannot ingest for 20 seconds, 2,400 spans back up waiting to send. At an assumed 1 KiB per span, payload data alone is roughly 2.34 MiB, excluding in-memory objects, metadata, and overhead. This is a sizing estimate for exercise purposes, not an SDK default.

From there, test:

- Finite queue size and behavior when full.
- Whether batch size and export interval suit throughput.
- Whether exporter timeouts hold resources on tasks too long.
- Whether shutdown flush is bounded by platform time limits.
- Whether exporter errors are observable without creating an infinite error-log loop.

Large batches reduce request counts but increase the amount of data in a single send. Small batches reduce wait time at low traffic but increase request counts. Tune using workload measurements, not solely peak-load throughput.

Do not call synchronous flush after every request just to feel sure it "was sent." If platform integration requires flushing at a lifecycle boundary, bound the timeout and measure actual latency impact.

### Intake payload limits

Per current documentation, uncompressed per-request limits are:

| Signal | Maximum size |
|---|---:|
| Metrics | 5.1 MiB |
| Logs | 5.1 MiB |
| Traces | 15 MiB |

HTTP 413 requires reducing batch size or adjusting flush frequency. Payload compression does not bypass limits calculated on uncompressed size. [Datadog OTLP intake limits](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/).

A single oversized exception log can break assumptions like "each batch only has a few records." Beyond record count limits, constrain attribute and body sizes at the source.

## 11. Distinguish protocol acceptance from usable data

OTLP/HTTP has a partial success response with HTTP 200 and a rejected item count in the body. Per specification, clients do not retry the whole request upon partial success. Thus counting HTTP successes alone is insufficient. [OTLP response specification](https://opentelemetry.io/docs/specs/otlp/).

Do not assume every SDK displays diagnostics in the same place. Locate the logger or internal telemetry of your version, then gather errors with keys and sensitive payloads redacted.

| Symptom | Check first | Remediation direction |
|---|---|---|
| No outbound connectivity | DNS, route, proxy, egress policy | Test from the exact runtime running the app |
| TLS error | Trust store, certificates, proxy | Fix appropriate trust configuration |
| HTTP 401 or 403 | Key, site, final endpoint | Verify config and permissions; do not print key |
| HTTP 404 | Hostname and URL path | Check how the SDK builds the endpoint |
| HTTP 400 | Encoding, envelope, data types | Inspect detailed error and exporter config |
| HTTP 413 | Uncompressed payload | Reduce batching and oversized records |
| HTTP 429 or transient error | Exporter diagnostics, limits, SDK retries | Adjust load, backoff, and queue per SDK capabilities |
| Traces exist but APM stats missing | Stats header and pre-intake sampling | Cross-check with known synthetic traffic |
| Metrics missing | Temporality and periodic reader | Confirm SDK actually exports data |
| Logs missing | Bridge, provider, and app lifecycle | Emit an identifiable synthetic log record |

This table is a suggested investigation order, not a claim that each status code has only one cause. Use response bodies and runtime context to narrow down.

When connectivity drops mid-send, the client may not know whether the server received the batch. Do not build workflows assuming exactly-once telemetry delivery. Potential data duplication is a constraint to account for when switching export paths or retrying. [OTLP confirmation and duplication limitations](https://opentelemetry.io/docs/specs/otlp/).

## 12. Manage secrets and data right at the source

The direct path puts the API key in the application or platform exporter. Use a secret manager, restrict where secrets are read, and rotate keys according to organizational procedures.

Never embed Datadog intake keys in browser-delivered JavaScript, client apps, or publicly downloadable configs. For client-side telemetry, choose product mechanisms suited to client environments rather than reusing this lesson's backend pattern.

Before exporting, decide which data is actually needed:

| Data | Choice for reconciliation example |
|---|---|
| Processing outcome | Bounded set success/failure |
| Dependency call timing | Duration value and clear unit |
| Tokens or passwords | Do not collect |
| Full transaction payloads | Do not log by default |
| URLs with customer identifiers | Normalize route or strip sensitive parts |
| Error messages from external systems | Bound and sanitize before recording |

Dropping the Collector does not drop data governance. Without a central processing point before egress, instrumentation libraries and application code must enforce the corresponding controls.

Datadog post-ingestion processing can help search and display, but does not replace preventing sensitive data from leaving the runtime in the first place.

## 13. Testing with baseline reference numbers

Design a small test in an isolated environment. Do not use fluctuating production numbers to prove a new configuration is right.

### Preparation

Record service, environment, version, SDK/exporter, per-signal endpoints, and test timestamps. Record only secret names or loaded status; never save key values in test notes.

Pick one delivery path per signal. Temporarily avoid running platform and SDK paths simultaneously if they collect from the same source.

### Generate known load

An illustrative scenario:

1. Send 20 successful requests.
2. Send 2 requests with intentional errors.
3. Each request records one "completed" metric.
4. One error emits a log with a safe identifying message.
5. One request makes a controlled slow dependency call.
6. Wait at least the configured export intervals, then shut down the application cleanly.

To match 22 traces in the test, configure test sampling accordingly and know which spans instrumentation generates. Do not compare total span count directly against request count.

### Verify results

| Signal or behavior | Expected evidence |
|---|---|
| Traces | Locate slow request and where time increased |
| Errors | Failed requests carry expected status and debugging details |
| Logs | Find test log, verify linked context |
| Business counter | Window sum matches 22 completions |
| Duration histogram | Accurate unit, reflects slow request |
| Identification | Accurate service, environment, and version |
| Exporter | No recurring errors, unhandled partial rejections, or full queues |
| Shutdown | Short-lived job does not lose final data beyond acceptable tolerance |

Also test blocking egress briefly, then restoring it. Observe memory, app latency, exporter errors, and lost or duplicated data. The goal is measuring configuration limits, not expecting durable storage from an in-RAM queue.

## 14. Evaluate cost using collected data

Direct intake removes one team-operated component, yet still incurs telemetry volume, network requests, SDK resources, and configuration maintenance.

In the reconciliation example, collect at least:

- Span, log record, and metric series counts by environment.
- Hourly and peak exported data volume.
- Export request count, error rate, and retry duration.
- Task CPU, memory, and latency before/after enabling telemetry.
- Which attributes create the most unique values while rarely aiding investigations.

Do not infer total billing solely from OTLP request counts. Product pricing, data types, and retention policies must be reviewed against your actual account. The goal here is creating solid inputs for collection decisions.

One adjustment might be dropping verbose success logs while keeping total metrics and needed traces. Another adjustment is normalizing routes before recording spans to prevent cardinality from paths containing transaction IDs. Every adjustment must preserve the operational questions the signal is meant to answer.

## 15. When to move off direct intake

Revisit the decision when needs such as these emerge:

- Multiple services repeat the same redaction and resource attribute policies.
- API keys must be distributed to too many runtimes.
- Centralized signal processing or sampling decisions are needed.
- In-app buffering cannot cover expected outage durations.
- The team needs additional infrastructure signals and unified metadata management.

When migrating to an Agent or Collector, map one owning export path per signal. Test on a small group of instances, compare under equal load and time, then retire the old direct path as planned. Do not rely on the backend automatically deduplicating data from two pipelines.

A brief decision record might include:

```text
Workload: reconciliation-worker
Reason for direct: runtime prohibits running a Collector
Signals: traces, business metrics, error logs
Endpoint source: documentation for exact platform and Datadog site
Secret: supplied via platform secret management
SDK: note exact language and tested version
Sampling: note policy and impact on measurements
Data loss: bounded and verified via interruption test
Owner: service operations team
Review trigger: adding services or needing centralized processing
```

## 16. Application exercise

You have a function that calls an external API and writes results to a data store. The function is short-lived, the platform offers an OTLP export option, and the app also contains an SDK.

Design the approach by answering:

1. Does the platform or the SDK own the current export path? Is any signal exported twice?
2. Is there a dedicated endpoint for the platform? Does the chosen URL match the right site?
3. How do the exporter's HTTP/Protobuf settings and per-signal paths work?
4. What temporality and unit do metrics have?
5. Where are trace metrics calculated, and from which spans?
6. When the function exits quickly, how is trailing data handled?
7. Which attributes are needed to locate the workload, and which should not become metric dimensions?
8. Using what evidence can a slow request be traced from trace to log?
9. If the network drops for 30 seconds, how much queued data and loss are acceptable?
10. What condition would require the team to move to a Collector?

A solid result includes a path diagram, a configuration filled with the right endpoints, a referenced secret inventory, a test scenario, and comparison results. Finding one trace is the starting point; an operational plan must explain data semantics, loss limits, and the cost of the entire delivery path.