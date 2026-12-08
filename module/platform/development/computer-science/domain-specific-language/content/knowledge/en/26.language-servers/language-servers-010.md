# Instrumentation and Telemetry

## Role of telemetry in a Language Server

A Language Server is a service that delivers language intelligence to an editor via the Language Server Protocol (LSP) or a similar protocol. It can parse syntax, resolve names, provide diagnostics, code completion, go to declaration, type information, refactoring support, and update results as documents change.

These features are invoked from diverse editors and run across workspaces of varying sizes, configurations, and environments. A language server may perform smoothly on small files yet slow down on large workspaces; return accurate diagnostics while consuming excessive memory; or crash only when a user cancels a request mid-parse.

**Instrumentation and telemetry** give engineering teams visibility into how the language server behaves in real usage. The goal is to understand what the system is doing, how fast it responds, how resources are consumed, where errors occur, and whether changes in a new release actually improve the experience.

Telemetry in a language server typically comprises:

- **Metrics:** aggregated measurements such as request durations, diagnostic counts, error rates, and memory usage.
- **Logs:** structured records of significant events, errors, and states.
- **Traces:** execution paths showing which components a request traversed and how long each step took.
- **Events:** operationally meaningful occurrences, such as workspace indexing completion or cache invalidation.
- **Profiling:** detailed CPU, memory allocation, garbage collection, lock contention, or call stack data for deep investigations.

This data helps answer practical questions:

- Why does completion take over a second in large workspaces?
- Which requests are most frequently cancelled before finishing?
- Is parsing or semantic analysis dominating execution time?
- Did a grammar change increase internal error rates?
- Are caches actually lowering response times?
- Is the language server leaking memory over time without releasing it?
- Did a new release increase timeouts or crashes?
- Which editors, protocol versions, or project types are experiencing issues?

Telemetry is not the DSL content users write. It is data about service operation and interaction quality. Design telemetry to provide actionable insight without collecting source code, project names, private paths, or business data unnecessarily.

## Why does a language server need observability?

A language server typically runs in the background, launched automatically by the editor. Users may notice only that the editor feels sluggish, suggestions disappear, or diagnostics update late without knowing whether the root cause sits in the client, protocol, parser, indexer, or an external service.

With only a final error message, engineering teams struggle to pinpoint the bottleneck. Observability combines metrics, logs, and traces to illuminate system behavior from multiple angles.

### Tracking latency and responsiveness

Features like completion, hover, and signature help are invoked continuously while typing. Their latency directly shapes user experience.

A 40 ms completion request goes unnoticed. If it frequently takes 700 ms, the editor shows stale popups or stalls the user. Simple averages hide problems when most requests are fast while a small tail is extremely slow. Inspect distributions and percentiles such as p50, p95, and p99.

### Catching regressions before users report them

Metrics can reveal rising request error rates right after a release. Logs pinpoint exceptions or abnormal states. Traces reveal which pipeline step failed.

With telemetry, teams catch regressions in the parser or resolver before they snowball into support tickets.

### Understanding workspace behavior

Processing cost depends on file counts, token counts, symbol counts, dependency graphs, imported modules, and cache states. Aggregated telemetry separates issues specific to large projects from issues affecting all projects.

You do not need to collect file contents to understand these operational characteristics. Recording file counts, size buckets, node counts, or indexing durations by size tier is sufficient.

### Managing resources

A language server can stay running for hours across an editor session. Memory leaks, unbounded caches, lingering tasks, or saturated thread pools may surface only after extended uptime.

Tracking heap, resident memory, active tasks, queue depth, cache sizes, and worker counts exposes abnormal trends early.

### Evaluating release quality

When changing the parser, incremental analysis, completion engine, or protocol layer, teams need to verify whether the change genuinely improved real-world experience. Pre- and post-release metrics validate impact beyond microbenchmarks.

## Metrics, logs, traces, events, and profiling

Observability signals complement each other. Do not try to cram every detail into a single signal type.

| Data type | Question answered | Example |
|---|---|---|
| Metrics | What is happening in aggregate? | p95 completion latency, request error rate |
| Logs | What specific event or error occurred? | Parser failed at a specific stage |
| Traces | Which steps did a request traverse? | completion, document lookup, analysis, filtering |
| Events | Did a notable state transition happen? | Workspace indexing completed |
| Profiling | Where specifically are CPU or memory spent? | Hot methods, allocation hotspots |

### Metrics

Metrics are numerical measurements aggregated over time. They suit dashboards, alerts, and trend analysis.

~~~text
language_server_requests_total{
  method="textDocument/completion",
  outcome="success"
}

language_server_request_duration_seconds{
  method="textDocument/completion"
}

language_server_active_documents
language_server_workspace_index_duration_seconds
language_server_memory_bytes
~~~

A metric typically has a name, type, value, timestamp, and a bounded set of labels.

### Logs

Logs record contextual events. A structured log entry can contain timestamp, severity, component, method, error code, and request correlation ID.

~~~json
{
  "timestamp": "2026-11-15T03:40:00Z",
  "level": "WARN",
  "component": "semantic-analysis",
  "event": "analysis-deferred",
  "reason": "document-version-changed",
  "requestId": "req-82"
}
~~~

Logs should describe operational events, never dumping full source text or sensitive content by default.

### Traces

A trace represents an operation flowing across components. A completion request can produce spans for protocol dispatch, document snapshot lookup, parsing, name resolution, completion provider, and response serialization.

~~~text
textDocument/completion
  |
  +-- validate request
  |
  +-- obtain document snapshot
  |
  +-- resolve cursor context
  |
  +-- semantic analysis
  |
  +-- collect completion candidates
  |
  +-- rank and filter
  |
  +-- serialize response
~~~

Traces show how long each step takes and how operations relate. They are especially valuable when overall latency spikes and the guilty stage is unclear.

### Events

Events capture significant milestones, such as:

- Workspace initialization completed.
- Background index refresh completed.
- Cache invalidated.
- Configuration reloaded.
- Language server entered degraded mode.
- A project module failed to load.

Events should not replace metrics. If you need hourly cache invalidation counts, use a counter; if investigating a specific invalidation, emit an event with context.

### Profiling

Profiling gathers deep details on CPU, memory allocations, garbage collection, lock contention, or call stacks. It is typically an investigative tool once metrics and traces narrow down the suspect area.

Avoid running heavy continuous profiling on every user session if overhead hurts responsiveness or generates excessive data. Use sampling or enable on demand in debug environments.

## Telemetry architecture for a language server

Telemetry typically spans multiple layers: client, protocol transport, language server, instrumentation library, and telemetry backend.

~~~text
Editor / LSP Client
        |
        | LSP requests and notifications
        v
Language Server Protocol Layer
        |
        v
Request Dispatcher
        |
        +-------------------------------+
        |                               |
        v                               v
Language Services                 Telemetry Instrumentation
  - Parser                            - Metrics
  - Indexer                           - Logs
  - Resolver                          - Traces
  - Completion                        - Events
  - Diagnostics                       |
        |                              v
        +----------------------> Telemetry SDK / Collector
                                       |
                                       v
                                Observability Backend
                                  - Dashboards
                                  - Alerts
                                  - Trace search
                                  - Log search
~~~

Instrumentation should sit at proper boundaries to capture both total request latency and per-stage durations. Measuring only inside the parser hides queue wait or response serialization time. Measuring only the whole request hides whether parsing or resolution is the bottleneck.

### Client-side vs. server-side telemetry

The client measures from when the user triggers an action until the UI receives and renders results. The server measures request handling and internal stages.

The two numbers can differ:

- Client latency includes sending the request, transport, server wait, receiving the response, and UI rendering.
- Server duration covers only the interval the server tracks the request as active.
- End-to-end interaction latency may also include client debouncing before dispatch and UI rendering time.

Document the exact definition of each metric. Comparing client and server metrics without agreeing on start/end boundaries leads to wrong conclusions about bottlenecks.

### Local telemetry vs. exported telemetry

A language server can write metrics/logs locally for debugging. Exporting telemetry externally is a separate decision governed by user consent, privacy, retention, and product policy.

Multiple modes can be supported:

- Disabled: no telemetry exported from users.
- Local diagnostics: stored strictly locally per configuration.
- Anonymous operational telemetry: exports aggregate metrics stripped of content and direct identifiers.
- Debug mode: collects richer diagnostics via explicit opt-in for a bounded duration.

Never treat enabling local debug logs as permission to export data to external services.

## Instrumenting request and notification lifecycles

LSP defines requests and notifications. Requests expect responses; notifications do not. Both need appropriate instrumentation.

### Request lifecycle

A request typically transitions through:

~~~text
Received
   |
   v
Validated
   |
   v
Queued
   |
   v
Running
   |
   +----> Completed
   |
   +----> Failed
   |
   +----> Cancelled
   |
   +----> Timed out
~~~

Core metrics:

- Requests received.
- Requests completed.
- Requests failed.
- Requests cancelled.
- Requests timed out.
- Queue wait duration.
- Execution duration.
- Total duration from receipt to response.
- In-flight and queued request counts.

Cancellation should not be counted as an error by default. Users regularly type ahead, rendering older completion requests obsolete. Clean cancellation is expected normal behavior.

### Notification lifecycle

Notifications such as `didOpen`, `didChange`, `didClose`, or workspace configuration updates can trigger background work. Since they have no direct response, measure:

- Notification counts by method.
- Dispatch duration.
- Background tasks spawned.
- Tasks superseded or cancelled.
- Document update handling duration.
- Delay until fresh diagnostics are published.

For example, `didChange` may quickly update a text snapshot while parsing and indexing proceed in the background. Distinguish notification handling time from completion time of triggered background work.

### Method and outcome

Categorize by LSP method and outcome:

| Group | Example methods |
|---|---|
| Lifecycle | `initialize`, `initialized`, `shutdown`, `exit` |
| Document sync | `didOpen`, `didChange`, `didClose` |
| Completion | `textDocument/completion` |
| Navigation | `definition`, `references`, `implementation` |
| Information | `hover`, `signatureHelp`, `documentSymbol` |
| Diagnostics | `publishDiagnostics`, `documentDiagnostic` |
| Editing | `codeAction`, `rename`, `formatting` |
| Workspace | `workspace/symbol`, `executeCommand` |

Method names should be bounded label values. Never put request IDs, URIs, symbol names, or arbitrary client strings into metric labels, as that explodes cardinality uncontrollably.

## Core metric set

A language server does not need hundreds of metrics from day one. Start with a core set capturing latency, throughput, reliability, and resource usage.

### Request count and throughput

Counter tracking total requests by method and outcome:

~~~text
language_server_requests_total
~~~

From this counter, request rate over a time window can be derived. Distinguish requests received from requests completed; counting only successful responses misses queued or cancelled requests.

### Request duration

Histogram measuring request durations:

~~~text
language_server_request_duration_seconds
~~~

Analyze p50, p90, p95, and p99. For interactive actions, upper percentiles matter more than averages because occasional slow requests cause visible editor stutter.

Track separate metrics for queue wait and execution time when using a scheduler or worker pool:

~~~text
language_server_queue_wait_seconds
language_server_execution_duration_seconds
~~~

### Error rate

Error counters should group into stable categories:

- Internal exception.
- Invalid request.
- Unsupported method.
- Dependency unavailable.
- Resource limit exceeded.
- Serialization failure.
- Background task failure.

Never put raw error messages into labels. Stable error codes or categories support aggregation and alerting.

### Cancellation and timeouts

~~~text
language_server_requests_cancelled_total
language_server_requests_timed_out_total
~~~

High cancellation rates can reflect fast typing, insufficient debouncing, slow server execution, or duplicate client requests. Combine with method and duration to diagnose root causes.

### Concurrency and queues

~~~text
language_server_requests_in_flight
language_server_worker_queue_depth
language_server_background_tasks
~~~

Growing queue depth alongside flat throughput signals worker pool saturation. Active request counts must use gauges, not counters.

### Workspaces and documents

Useful metrics:

~~~text
language_server_workspace_files
language_server_workspace_symbols
language_server_open_documents
language_server_document_bytes
language_server_index_duration_seconds
language_server_parse_duration_seconds
~~~

Document sizes can use buckets or histograms. Avoid paths as labels. If grouping is needed, use size buckets like `small`, `medium`, `large` rather than specific URIs.

### Diagnostics

~~~text
language_server_diagnostics_published_total
language_server_diagnostics_per_document
language_server_diagnostic_compute_duration_seconds
language_server_diagnostic_publish_delay_seconds
~~~

Rising diagnostic counts can stem from source edits, schema changes, or bugs producing duplicate errors. Interpret in context rather than treating high diagnostic counts as inherently bad server quality.

### Caching

~~~text
language_server_cache_hits_total
language_server_cache_misses_total
language_server_cache_evictions_total
language_server_cache_entries
language_server_cache_memory_bytes
~~~

Hit ratios measure cache effectiveness. However, a high hit ratio does not guarantee low latency if cache lookups are expensive or cached entries are oversized.

### Resource usage

Depending on runtime, measure:

- Heap used and committed.
- Resident memory.
- CPU utilization or CPU time.
- Garbage collection count and pause duration.
- Thread/worker counts.
- File descriptor or handle counts.
- Network requests and bytes if calling external dependencies.
- Disk cache size.

Not all runtimes expose every metric. Pick clearly defined metrics and avoid drawing conclusions from non-equivalent indicators.

## Measuring latency per language server feature

A completion request and a workspace symbol request have very different workloads. Never lump all requests into one metric to declare the server fast or slow.

### Completion

Completion is invoked repeatedly during typing. Measurable stages include:

1. Receiving the request and validating position.
2. Acquiring the document snapshot at the right version.
3. Determining syntax context at the cursor.
4. Reading scope and symbol indexes.
5. Generating candidates.
6. Computing relevance or ranking.
7. Filtering by context and client capabilities.
8. Serializing `CompletionList`.

Feature-specific metrics can track candidate counts, semantic lookup time, ranking time, cache hits, and cancelled requests.

A fast server response returning thousands of candidates can still stall the client. When measuring response sizes, log item count or byte size buckets rather than arbitrary string labels.

### Hover and signature help

Hover resolves symbols and fetches documentation. Signature help identifies function calls, argument indices, and matching overloads.

Measurable aspects:

- Symbol resolution time.
- Overloads evaluated.
- Documentation retrieval time.
- Symbol-not-found counts.
- Empty response counts.
- Response serialization time.

Never log documentation contents or hovered expressions into default telemetry.

### Go to definition and references

Definition looks up the symbol index and maps to source locations. References may scan indexes or multiple modules.

Metrics can include:

- Symbol lookup counts.
- Files searched.
- References returned.
- Index lookup duration.
- Fallback full-scan counts.
- Results capped by policy.

If references are slow, traces reveal whether the index was unready, queries lacked caching, or fallback full scans ran.

### Diagnostics

Diagnostics are computed after document changes, saves, or workspace updates. Measure parsing, semantic analysis, validation, diagnostic aggregation, and publishing durations.

Also track publish delay: elapsed time from receiving a new document version until corresponding diagnostics are sent. This reflects user-perceived responsiveness far better than standalone validator duration.

### Rename and code actions

Rename and code actions inspect references, construct workspace edits, and verify absence of conflicts.

Useful metrics:

- Affected file counts.
- Generated edit counts.
- Reference lookup duration.
- `WorkspaceEdit` construction duration.
- Requests rejected due to ambiguity or validation.
- Client edit application failures if observable feedback exists.

Never send symbol names or edit contents to telemetry. Record counts and operation types instead.

## Tracing requests across internal components

Traces show which stage dominates latency and which requests trigger background work.

A completion trace might look like:

~~~text
Span: lsp.request completion
  Span: request validation
  Span: document snapshot lookup
  Span: syntax context lookup
  Span: semantic resolution
    Span: symbol index query
  Span: candidate generation
  Span: ranking
  Span: response serialization
~~~

Each span records start time, duration, status, and bounded attributes.

### Correlation IDs

Protocol request IDs match requests to responses on a single connection, yet must never serve as metric labels. In logs and traces, correlation IDs or trace IDs link events belonging to one request.

For background work triggered by `didChange`, attach the document version and an internal operation ID. When a request is superseded by a newer one, traces should reflect parent/child links or cancellation causes.

### Context propagation

As a request invokes the parser, resolver, and completion provider, trace context must flow across components. If each component creates disconnected traces, assembling the full picture becomes difficult.

OpenTelemetry or an internal abstraction can manage spans and context propagation. Avoid creating spans per AST node when overhead is high; instrument by stage or use sampling.

### Tracing asynchronous work

Language servers rely heavily on background workers. A request may finish before an indexing task completes, or one task may serve multiple requests.

Model the relationships cleanly:

- Request triggers task.
- Task is queued.
- Task is cancelled or superseded.
- Task updates index.
- Subsequent requests consume the index result.

Not every background task is a synchronous child span of the originating request. Use trace links or separate operation contexts to express relationships without inflating request span durations artificially.

## Structured logs for a language server

Logs help investigate specific events or rare bugs. Logs should follow a stable schema for automated filtering and analysis.

A log record might look like:

~~~json
{
  "timestamp": "2026-11-15T03:40:00Z",
  "severity": "INFO",
  "service": "dsl-language-server",
  "component": "workspace-indexer",
  "event": "index-refresh-completed",
  "durationMs": 184,
  "fileCountBucket": "100-500",
  "result": "success",
  "traceId": "trace-abc"
}
~~~

### Severity

Standard levels include:

- `TRACE`: ultra-detailed diagnostics, typically enabled only while debugging.
- `DEBUG`: details aiding development and investigation.
- `INFO`: normal operationally significant state transitions.
- `WARN`: abnormal situation where the service keeps running.
- `ERROR`: failed operation or feature unable to complete.
- `FATAL`: error preventing the process from continuing.

Exact level names depend on the logging framework; consistency matters most. Never log every high-frequency completion request at `INFO`, as it generates large log volume with minimal value.

### Log events instead of arbitrary prose

Structured logs should carry stable event names and typed fields. For instance, event `analysis-deferred` with reason `document-version-changed` aggregates cleanly across releases, unlike freeform prose that changes wording over time.

Human-readable messages can still be included, while analytics rely on typed fields.

### Avoid excessive logging

A language server can receive dozens of requests per second. Logging every minor step inflates I/O, log size, and CPU overhead.

You can:

- Use `DEBUG` for fine-grained events.
- Log summaries for slow requests.
- Sample success logs.
- Always retain errors and key warnings.
- Bound field sizes.
- Rate-limit repetitive errors.
- Aggregate similar background events over time windows.

### Do not treat logs as a database

Logs can be rotated, sampled, or expired. Use metrics for accurate aggregate numbers. Use gauges or controlled status endpoints for live state such as active worker counts.

## Instrumenting parser, indexer, and semantic engine

Language servers depend on core language-processing engines. Request-level metrics alone cannot reveal internal causes.

### Parser

Measurable metrics:

- Parse duration.
- Token count.
- AST node count.
- Parse error count.
- Partial parse count.
- Incremental parse reuse ratio.
- Full reparse count.
- Parse depth or nesting bucket.
- Parser recovery count.

If full reparse counts spike after a change, the incremental parser might be miscalculating edit ranges or a grammar change might be invalidating too broadly.

Never log token text or AST contents in telemetry. Aggregate counts are sufficient to understand workload and performance.

### Workspace indexer

The indexer can track:

- File discovery duration.
- Files scanned.
- Files skipped.
- Parse jobs queued/completed.
- Symbol count.
- Index build duration.
- Index update duration.
- Failed file count.
- Index memory size.
- Dependency graph size.

Distinguish initial cold indexing from incremental updates after editing a file. Both workloads have distinct cost profiles and require separate observation.

### Name resolver and type checker

Useful metrics:

- Symbol lookup duration.
- Unresolved reference count.
- Type check duration.
- Constraints evaluated.
- Dependency traversal count.
- Resolution cache hit/miss.
- Ambiguous reference count.

A slow resolver can point to deep scope chains, large import graphs, cache misses, or inefficient index queries. Stage traces and counters help differentiate these cases.

### Diagnostics engine

Measure durations per validator group or diagnostic category, emitted diagnostic counts, diagnostics dropped due to stale document versions, and publish counts. Avoid putting messages or specific source ranges into metric labels.

## Telemetry for document synchronization and incremental analysis

A language server receives continuous document changes. Each edit can affect parse trees, symbol tables, diagnostics, and completion contexts.

### Edit-to-result latency

A valuable metric is elapsed time from receiving a new document version until corresponding analysis outputs are published.

~~~text
didChange received
       |
       v
Text snapshot updated
       |
       v
Incremental parse
       |
       v
Semantic analysis
       |
       v
Diagnostics published
~~~

Measuring only parse time overlooks queueing, semantic analysis, or worker contention.

### Superseded work

Rapid typing produces successive versions. Tasks for older versions get cancelled as newer versions arrive.

Measure:

- Tasks superseded.
- Tasks cancelled.
- Time spent before cancellation.
- Tasks completed whose results were already stale.
- Full recomputations triggered by edit patterns.

Cancellation is normal, yet if tasks consistently burn significant CPU before cancellation, debouncing, scheduling, or incremental algorithms need tuning.

### Document version correctness

Diagnostics and completions must align with exact document snapshots. Telemetry can track discarded stale results and version mismatches.

Never record URIs or source content in metrics. Document types or size buckets work well if well-bounded and non-identifying.

## Measuring resource usage and process health

Language servers typically run alongside the editor on the user's machine. Memory leaks or CPU spikes degrade the entire desktop experience.

### Memory

Trackable indicators:

- Heap used.
- Heap committed.
- Resident set size.
- Allocation rate.
- Garbage collection count.
- GC pause duration.
- Cache memory.
- Retained object or node counts if exposed by runtime.

A single snapshot never proves a leak. Observe trends over time or across open/close cycles of workspaces and documents.

### CPU and scheduling

Track CPU time, worker utilization, queue depth, task duration, and thread counts. Saturated worker pools paired with growing queues indicate server overload.

### File and network resources

If the language server touches the filesystem or external services, measure:

- File read/write counts.
- File watch event rates.
- File descriptor usage.
- Network request durations.
- Retry counts.
- Dependency failure counts.

Never log private paths or endpoints into default telemetry. Record resource kinds and outcomes instead.

### Health state

Health states can distinguish:

- Starting.
- Initializing.
- Ready.
- Indexing.
- Degraded.
- Shutting down.
- Failed.

Health states aid logs and status commands. Avoid spamming notifications on minor transitions; log events when entering degraded state or completing recovery.

## Metric design: counters, gauges, histograms, and summaries

Choosing the right metric type ensures measurements remain meaningful.

### Counter

Counters only increase or reset on process restart. Use for total requests, errors, cancellations, cache hits, and event counts.

Example:

~~~text
requests_total{method="hover", outcome="success"} 12450
~~~

Rates can be derived over time windows. Never use counters for instantaneous values like currently running requests.

### Gauge

Gauges can move up or down. Use for open documents, active workers, queue depth, current memory, or cache entries.

~~~text
active_documents 8
worker_queue_depth 3
~~~

### Histogram

Histograms bucket observations, commonly used for latencies, payload sizes, or candidate counts. They support percentiles and distributions.

~~~text
request_duration_seconds_bucket{
  method="completion",
  le="0.1"
} 820
~~~

Pick bucket boundaries suited to the use case. If completion targets under 100 ms, buckets at 1, 5, and 30 seconds lack sufficient resolution.

### Summary

Some systems offer summaries computing quantiles client-side or in-process. Summaries carry trade-offs when aggregating across instances. To aggregate percentiles across multiple language server processes, histograms are generally preferable in centralized metrics backends.

### Units and naming

Metric names should specify clear units, typically `seconds` for time and `bytes` for size. Avoid ambiguous names like `duration` without units or `size` that could mean bytes, tokens, or node counts.

## Cardinality and label design

Metric labels enable slicing, yet every unique label combination spawns a time series. Unbounded label values cause cardinality explosions.

Values to avoid as labels:

- File URIs or absolute paths.
- Project names.
- User IDs or machine IDs.
- Request IDs or trace IDs.
- Symbol names.
- Error message strings.
- Arbitrary configuration values.
- User-defined module names.

Bounded, safer labels include:

- LSP method from a supported allowlist.
- Outcome: `success`, `error`, `cancelled`, `timeout`.
- Component: `parser`, `resolver`, `indexer`.
- Severity: `error`, `warning`, `info`.
- Document size bucket.
- Runtime version or server release.
- Transport type if drawn from a controlled set.

To inspect a specific file, use local logs or policy-governed traces rather than spawning metric series per URI.

## Integrating OpenTelemetry and collection pipelines

OpenTelemetry provides APIs and SDKs for instrumenting traces, metrics, and logs under a unified model. A language server can use the OpenTelemetry SDK or an equivalent abstraction to export to a collector.

Example architecture:

~~~text
Language Server
   |
   v
Instrumentation API
   |
   v
OpenTelemetry SDK
   |
   v
OTLP Exporter
   |
   v
Collector
   |
   +--> Metrics backend
   +--> Trace backend
   +--> Log backend
~~~

The collector handles batching, filtering, sampling, attribute processing, and routing before forwarding to backends.

### Resource attributes

Resource attributes describe the emitting service, such as:

- `service.name`.
- `service.version`.
- `deployment.environment`.
- `telemetry.sdk.name`.
- `runtime.name`.
- Operating system family.

Avoid putting usernames, home directories, workspace paths, or machine identifiers into resource attributes without clear justification and consent.

### Span attributes

Span attributes should capture useful metadata such as LSP method, component, outcome, document size bucket, cache result, and server version.

Avoid recording source text, completion candidates, symbol names, or URIs. Scrutinize any attribute that could contain user data before exporting.

### Non-blocking export

Exporters must never force completion requests to block on network telemetry. Use batched or asynchronous export with bounded queues and timeouts.

If the telemetry backend is unreachable, the language server must keep serving the editor. Drop telemetry when queues fill, increment a local dropped-telemetry counter, and keep handling requests.

### Flushing on shutdown

During shutdown, flush pending telemetry within a bounded timeout. Never stall shutdown indefinitely just to transmit telemetry. Handle cancellation and exporter errors explicitly.

## Integrating with LSP and editor clients

LSP defines the protocol between client and server without prescribing a complete observability stack for every implementation. Servers can leverage log or telemetry notifications supported by the client alongside dedicated exporters for metrics and traces.

### Logging through the client

A language server can send log messages to the client when supported. This helps surface operational notices or debug info directly in the editor.

Do not send every request as a user-visible log message. Client-facing logs must use appropriate severity, bounded frequency, and non-sensitive contents.

### Telemetry events

Some clients support receiving telemetry events from the server. Support and storage behavior vary by client. Check capabilities or integration docs rather than assuming all editors consume and store events identically.

### Client telemetry vs. server telemetry

The client knows when a UI action started and when results rendered. The server knows internal request timings. If end-to-end latency tracking is needed, both sides can exchange correlation context via a secure, specified mechanism.

Never depend on client telemetry for core language server correctness. Telemetry is observational data, not an essential control plane.

## Privacy and data protection

Language servers process proprietary source code, project names, user paths, internal schemas, and business data. Telemetry must follow data minimization principles.

### Never collect source code by default

Sensitive items include:

- DSL content.
- Identifiers or symbol names.
- Comments and documentation.
- Absolute file paths.
- Workspace URIs.
- Literals containing tokens, secrets, or customer data.
- Completion text and diagnostic messages quoting source.
- Environment variables or full command lines.

To measure performance, method, duration, outcome, size buckets, and components are usually sufficient.

### Data minimization

Every telemetry field must have a clear purpose. If a field does not directly support a metric, debug workflow, or product decision, omit it.

### Consent and configuration

Users and organizations must know what telemetry is collected, where it goes, and how to disable it. In enterprise settings, organizational policies may govern settings centrally.

Disabling telemetry must genuinely stop the corresponding exports. Never bypass opt-outs by emitting data under another event name.

### Retention and access control

Telemetry data needs clear retention limits and restricted access. Because logs and traces can hold richer context than metrics, enforce stricter policies on them.

### Pseudonymization is not anonymization

Hashing a workspace path or user identifier still allows linking sessions and re-identifying subjects when value domains are small. Do not treat hashing as sufficient to eliminate privacy risks.

### Redaction

Filter or redact sensitive fields before logging or exporting. Test redaction paths thoroughly to verify no alternate code path leaks raw data inadvertently.

## Sampling, rate limiting, and telemetry cost

Telemetry can generate substantial data volume, particularly during rapid typing. Decide which data to retain always and which to sample.

### Trace sampling

Head sampling decides at request start; tail sampling decides after observing whether a trace was slow or failed.

A practical strategy:

- Keep all error traces.
- Keep traces exceeding latency thresholds.
- Sample a small percentage of normal successful traces.
- Keep traces for key operations.
- Cap maximum spans per trace.

Sampling must be consistent so linked traces stay intact. Define clear policies for linking requests to background tasks.

### Log sampling

Routine success logs can be sampled or aggregated. Important error logs should be retained while rate-limiting identical errors firing thousands of times.

### Metric aggregation

Metrics are usually aggregated in-process or at the collector. Use histograms and counters to avoid emitting an event per successful request.

### Bounded queues

Telemetry exporters must use bounded queues. When full, drop data per policy and increment a dropped-telemetry metric. Unbounded queues must never bloat memory or degrade the language server.

## Dashboards and operational indicators

Dashboards should answer specific questions rather than dumping every available metric.

An overview dashboard might organize:

| Group | Metrics |
|---|---|
| Responsiveness | p50/p95/p99 latency by LSP method |
| Reliability | Error rate, timeout rate, crash count |
| Cancellation | Cancellation rate by method |
| Throughput | Request rate and completion rate |
| Queues | Active requests, queue depth |
| Workspace | Files indexed, index duration |
| Analysis | Parse and semantic analysis durations |
| Diagnostics | Publish delay, diagnostic counts |
| Cache | Hit ratio, eviction rate, memory |
| Resources | CPU, memory, GC pauses, worker counts |
| Telemetry health | Export failures, dropped spans/events |

### Reasonable grouping

Slice by server version, runtime version, OS family, LSP method, and document size bucket when values are tightly controlled.

Avoid dashboards grouped by project name or file path; those carry high cardinality and privacy risks.

### Baselines

Establish baselines per workload tier. Completion on tiny files and workspaces with thousands of modules cannot be compared directly without stratification.

Use internal benchmarks and aggregated telemetry to establish normal distributions. Across releases, compare matching methods, size buckets, and environments.

## SLOs and alerting

Service Level Objectives (SLOs) define service quality targets over a window. For language servers, targets focus on responsiveness and reliability of interactive operations.

Illustrative targets:

- 95% of completion requests finish within the chosen latency threshold.
- 99% of hover requests complete without internal errors.
- Diagnostics for document changes publish within a target window for workspaces in a defined size bucket.
- Crash rate stays below a threshold across active sessions.

Actual thresholds must reflect workloads, editors, runtimes, and product expectations. Never copy arbitrary numbers blindly across different language servers.

### Symptom-based alerts

Good alerts track user-visible symptoms:

- Sustained rise in p95 completion latency.
- Request error rate crossing threshold.
- Worker queue growing while throughput lags.
- Continuous memory growth across workspace cycles.
- Rising diagnostics publish delay.
- Abnormal server crashes or restarts.

A single metric rarely tells the full story. High yet stable memory is not necessarily a leak; steadily climbing memory alongside cache entries and stable open document counts warrants investigation.

### Burn rate

For request-ratio SLOs, error budget burn rate signals how rapidly the error budget is being consumed. A sustained latency regression justifies earlier alerting than a brief spike.

### Avoiding alert noise

Use time windows, sustained thresholds, and combined conditions to filter out transient spikes. Pair alerts with runbooks or investigation guides so responders know where to start.

## Analyzing telemetry to locate bottlenecks

Telemetry proves its worth when it drives clear hypotheses and concrete fixes.

### Example: slow completion

Observations:

- p95 completion latency rises.
- Queue wait stays low.
- Parse duration looks normal.
- Semantic resolution duration climbs.
- Cache hit ratio drops.

Hypothesis: the symbol index is invalidating too often or the resolver fails to reuse cached results. Slow-request traces and cache metrics test this hypothesis.

### Example: delayed diagnostics

Observations:

- `didChange` rate increases.
- Many analysis tasks are superseded.
- Old parse tasks burn CPU before cancelling.
- Publish delay rises.

Actionable areas: tune scheduling, add cancellation checkpoints, or improve incremental analysis. Simply adding worker threads may worsen CPU contention.

### Example: memory climbing over time

Observations:

- Heap used grows over hours.
- Open document count stays steady.
- Cache entries climb continuously.
- Eviction count remains low.

Likely cause: unbounded caches or broken invalidation. Heap profiling identifies retained objects, guiding cache policy fixes and re-verification.

### Example: post-release error spike

Observations sliced by server version:

- A new batch of requests fails frequently.
- Errors cluster on documents using a new construct.
- Parser recovery count spikes.
- Semantic analysis encounters an unsupported AST node.

Likely cause: a release updated the grammar while one provider lagged behind. Slicing by version and component narrows down the culprit quickly.

## Instrumentation in code

Implement instrumentation behind an abstraction so business logic does not couple directly to a telemetry backend.

Example interface:

~~~text
Telemetry
  incrementCounter(name, attributes)
  recordHistogram(name, value, attributes)
  setGauge(name, value, attributes)
  startSpan(name, context, attributes)
  recordEvent(name, attributes)
~~~

Components receive the telemetry interface via dependency injection. In tests, inject a no-op implementation or in-memory recorder.

### Instrumenting requests via middleware

Place instrumentation at the request dispatcher:

~~~text
handleRequest(request):
    start = clock.monotonicNow()
    method = classifyMethod(request.method)

    metrics.requestsReceived.increment(method)

    try:
        result = dispatch(request)
        metrics.requestsCompleted.increment(method, "success")
        return result

    catch Cancelled:
        metrics.requestsCancelled.increment(method)
        throw

    catch error:
        metrics.requestsFailed.increment(method, classify(error))
        logs.error("request-failed", method, errorCode(error))
        throw

    finally:
        duration = clock.monotonicNow() - start
        metrics.requestDuration.record(duration, method)
~~~

Use a monotonic clock for durations since wall clocks can jump. Classify cancellations separately and avoid double-counting errors already handled in lower layers.

### Instrumenting stages

A stage can wrap work in a span or record a histogram:

~~~text
with span("semantic-analysis"):
    result = semanticAnalyzer.analyze(snapshot)
~~~

Avoid spawning spans for every AST node if overhead is noticeable. Measure coarse stages and add fine spans only for expensive operations.

### Instrumentation must never alter semantics

If the telemetry exporter throws or fails, language requests must keep working per policy. Instrumentation must never alter parser, completion, or diagnostic results.

Telemetry APIs should be safe when unconfigured—defaulting to no-op providers and never throwing export errors back to callers.

### Decoupling clock and exporter

Injecting a clock lets tests verify durations deterministically without real-time waits. Decoupling exporters lets you swap backends without editing language services.

## Testing telemetry

Telemetry code must be tested to ensure accurate figures and zero request interference.

### Metric unit tests

Verify:

- Successful requests increment the counter exactly once.
- Errors increment the right category.
- Cancellations do not count as internal errors.
- Durations record even when exceptions occur.
- Gauges increment and decrement properly.
- Labels accept only allowlisted values.

### Tracing tests

Verify:

- Requests create root spans.
- Stage spans carry proper parents or links.
- Error statuses are recorded accurately.
- Cancellations record a dedicated status per policy.
- Context propagates across workers.
- Spans close upon task completion or cancellation.

### Privacy tests

Feed mock project names, paths, and identifiers, then assert none appear in exported attributes, logs, or metrics.

Prefer allowlist field assertions over scanning for a few forbidden strings. Cover error paths, as exception messages occasionally embed source snippets or paths.

### Exporter failure tests

Simulate:

- Unresponsive collector.
- Full queue.
- Export timeout.
- Exporter throwing exceptions.
- Shutdown while batches remain unsent.

The language server must keep serving requests normally, and dropped telemetry must be accounted for per policy.

### Instrumentation overhead tests

Compare CPU, allocations, and latency with telemetry off vs. on under equivalent workloads. Instrumentation must not cause heavy allocations or lock contention on the completion hot path.

### Integration tests

Run the language server against an LSP test harness sending `initialize`, `didOpen`, `completion`, `didChange`, and `shutdown`. Confirm metrics and traces match the lifecycle while protocol responses remain valid.

## Operating telemetry in user environments

Language servers run on developer laptops, in containers, on remote development hosts, or inside enterprise networks. Telemetry settings must adapt to each environment.

### Local development

In development environments, enable `DEBUG` logs, high trace sampling, and profilers during investigation. Keep data local or route to staging backends.

### Production desktop

On desktops, mind CPU, memory, battery, and network. Exports must not block UI or requests. Users need visibility into telemetry status and a straightforward opt-out per policy.

### Remote development

The language server may run remotely while the editor runs locally. Client and server latencies can diverge noticeably due to network hops. Tracing should separate transport delay from server processing time when both sides can measure.

### Enterprise deployments

Organizations may require telemetry to be disabled, routed to an internal collector, or restricted to an attribute subset. Support centralized configuration without letting user-level settings override organizational policy.

### Versions and rollouts

Telemetry should record server version and protocol/runtime versions to compare releases. During staged rollouts, monitor latency, error rates, and crash rates before expanding.

## Common telemetry design mistakes

### Measuring only total duration

A single aggregate number hides whether parsing, resolution, queueing, or serialization caused slowness. Measure both request boundaries and key stages.

### Looking only at averages

Averages mask tail latency. Inspect histograms and percentiles per method.

### Using unbounded values as metric labels

URIs, symbol names, or request IDs cause cardinality explosions and leak data. Stick to small, stable label sets.

### Logging source code

Source code and literals can hold sensitive secrets. Prefer aggregate metadata; collect source snippets only with explicit consent inside a dedicated debug workflow.

### Counting cancellations as errors

Obsolete completions cancelling as users type are expected. Track cancellations separately and watch rates by method.

### Synchronous exports on the request path

Slow network telemetry stalls the language server. Use bounded queues and asynchronous exporters.

### Ignoring instrumentation overhead

Overly granular instrumentation creates its own bottleneck. Benchmark overhead and apply sampling on hot paths.

### Omitting version tags

Without server versions, pinpointing which release introduced a regression is difficult. Record stable versions and needed runtime metadata.

### Undefined metric contracts

Metrics lacking units or clear semantics mislead dashboards. Every metric needs a description, unit, type, and label contract.

### Missing privacy policies

Adding telemetry before defining what is collected, who has access, and retention windows introduces unnecessary risk.

## Workflow for implementing telemetry in a language server

A practical implementation plan:

1. **Define operational questions:** identify which latencies, errors, resources, indexing metrics, or feature qualities matter.
2. **Select measurement points:** request dispatcher, document sync, parser, resolver, indexer, diagnostics, and backends.
3. **Define metric contracts:** names, types, units, labels, buckets, and interpretation.
4. **Design log schemas:** event names, severities, components, error codes, and correlation context.
5. **Design tracing:** root spans, stage spans, context propagation, and async task links.
6. **Establish privacy policy:** field allowlists, consent, redaction, retention, and export destinations.
7. **Pick SDK and collector:** OpenTelemetry or suitable abstraction, batching, and bounded queues.
8. **Decouple instrumentation from business logic:** interfaces, no-op providers, and dependency injection.
9. **Build dashboards:** latency percentiles, error rates, queues, workspaces, caches, and resource usage.
10. **Set SLOs and alerts:** focus on user-visible symptoms, avoiding alert noise.
11. **Test:** counters, histograms, trace context, privacy, exporter failures, and overhead.
12. **Roll out safely:** monitor versions, compare baselines, and tune sampling.
13. **Maintain documentation:** document every metric, log event, span attribute, and data policy.

Start with a small core set of metrics covering request latency, errors, cancellations, queues, indexing, and memory. Once dashboards highlight suspect areas, add targeted traces or profiling to the relevant stage. This keeps instrumentation cost manageable and ensures telemetry directly answers concrete questions.

## Conclusion

Instrumentation and telemetry give engineering teams visibility into the performance, reliability, and operational behavior of a language server in real environments. Metrics reveal macro trends; logs capture specific events; traces expose request paths and stage timings; profiling supports deep-dive investigations.

An effective telemetry system measures both requests and background work, distinguishes success, error, cancellation, and timeout, tracks latency by method and stage, observes the parser/indexer/semantic engine, and monitors resources, caches, and document synchronization. Metrics need explicit types, units, and label contracts; tracing must propagate context across both synchronous and asynchronous boundaries.

Telemetry must be engineered with privacy and performance from the outset. Never collect source code or sensitive identifiers by default, prevent high-cardinality labels, use bounded asynchronous exporters, and ensure telemetry failures never disrupt language server functionality. Combined with dashboards, SLOs, alerts, and thorough instrumentation tests, teams can detect regressions early, pinpoint bottlenecks, and improve the editor experience based on operational evidence.
