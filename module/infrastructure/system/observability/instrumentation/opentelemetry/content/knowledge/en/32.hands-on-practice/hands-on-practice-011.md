# Investigating Missing or Duplicate Telemetry Across Integration Layers

When integrating OpenTelemetry into Java/Spring Boot, telemetry passes through multiple layers: instrumentation creates spans, metrics, and log records; the SDK handles context and sampling; the exporter sends OTLP; the Collector receives and processes pipelines; and the backend ingests and stores data. Data can be lost at any point. Data can also appear multiple times if the same activity is instrumented or collected via multiple paths.

This hands-on lab builds a reproducible test flow, then walks through each checkpoint to locate where telemetry is lost or duplicated. The goal is to pinpoint the exact layer causing the issue before changing configuration.

## 1. Telemetry Path Model

A request passes through these layers:

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["Spring Boot + Java Agent"]
    B --> C["OpenTelemetry SDK"]
    C --> D["OTLP exporter"]
    D --> E["Collector receiver"]
    E --> F["Processors"]
    F --> G["Collector exporter"]
    G --> H["Backend ingest"]
    H --> I["Query / dashboard"]
~~~

Each layer has a verification question:

| Layer | Question |
|---|---|
| Instrumentation | Does it create spans, metrics, or log records? |
| SDK | Are records recorded, sampled, and passed to processors/readers? |
| Exporter | Does it serialize and send data successfully? |
| Network/OTLP | Do requests reach the right receiver with the right protocol? |
| Collector receiver | Does the Collector accept the data? |
| Collector processors | Does any processor filter, sample, transform, or drop records? |
| Collector exporter | Does it send successfully to the backend? |
| Backend | Is data ingested, indexed, and retained? |
| Query/dashboard | Does the query filter the wrong service, tenant, time range, or Resource? |

You cannot conclude "telemetry is lost" solely because data does not appear on a dashboard. Data might never have been created, never exported, dropped in a pipeline, rejected by the backend, or simply mis-queried.

## 2. Distinguishing Missing Data and Duplicate Data Symptoms

**Missing data** usually shows up as a lower record count at one checkpoint than at the preceding checkpoint or expected count. For example, the app creates spans yet the Collector receives none; or the Collector receives them yet the backend lacks them.

**Duplicate data** usually shows up as the same operation or event appearing multiple times. However, two spans sharing a Trace ID are not necessarily duplicates: they may be two legitimate operations within the same trace.

Compare the exact identity of each signal:

| Signal | Fields to Cross-Check |
|---|---|
| Traces | `trace_id`, `span_id`, `parent_span_id`, `name`, `kind`, start/end times, `Resource` |
| Metrics | metric name, `Resource`, scope, attributes, temporality, start time, timestamp |
| Logs | timestamp, body, severity, `trace_id`, `span_id`, `Resource`, source |
| Collector | receiver accepted/refused, processor dropped, exporter sent/failed |
| Backend | tenant, service, source, ingestion time, query filters |

Two spans with the same `trace_id` but different `span_id`s are usually two separate spans. Two records in the backend with identical `trace_id`, `span_id`, and contents likely indicate duplicate ingestion or replay; compare data at the Collector to identify the source.

## 3. Setting Up a Lab with One Standard Telemetry Source

The lab uses:

- A Spring Boot application running with the OpenTelemetry Java Agent.
- A Collector receiving OTLP gRPC.
- A `debug` exporter displaying data received by the Collector.
- An endpoint that creates one business span and increments one counter per call.
- A fixed marker to locate test requests.

Send one request at a time to reduce noise. In the lab, disable random sampling with `always_on` so missing traces are not confused with sampling.

Example application configuration:

~~~bash
JAVA_TOOL_OPTIONS=-javaagent:/otel/opentelemetry-javaagent.jar
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.version=1.0.0,deployment.environment.name=lab,lab.run=missing-duplicate
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_METRIC_EXPORT_INTERVAL=5000
OTEL_TRACES_SAMPLER=always_on
~~~

These values are for a local lab network. Never use plaintext endpoints or unauthenticated receivers when exposing connections over production networks.

## 4. Configuring the Collector as an Observation Point

Create a minimal Collector configuration to receive all three signals and print data to logs:

~~~yaml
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
    limit_mib: 512
    spike_limit_mib: 128
  batch:
    timeout: 5s
    send_batch_size: 512

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
~~~

In this configuration, the `debug` exporter is the observation point at the end of the pipeline. It shows which records passed through the receiver and processors to reach the debug exporter.

If the Collector uses multiple pipelines, explicitly record pipeline IDs and target exporters. Do not add filters, tail sampling, routing, or transforms in the baseline pass; start with a simple pipeline to see what raw data looks like.

Syntax and components can vary by Collector distribution/version. Verify components exist in the binary and run config validation for the exact Collector build before rollout.

## 5. Creating an Identifiable Request

In a Spring Boot controller, create a business span and a counter. The Java Agent automatically creates an HTTP `SERVER` span if servlet/Spring instrumentation is compatible.

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
@RequestMapping("/diagnostics")
public class DiagnosticsController {
    private final Tracer tracer =
        GlobalOpenTelemetry.get().getTracer("diagnostics");
    private final LongCounter requests =
        GlobalOpenTelemetry.get().getMeter("diagnostics")
            .counterBuilder("diagnostics.request")
            .setDescription("Diagnostic requests")
            .setUnit("{request}")
            .build();

    @GetMapping("/{caseId}")
    public Map<String, String> run(@PathVariable String caseId) {
        Span span = tracer.spanBuilder("diagnostics.run").startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("lab.case", caseId);
            span.setAttribute("lab.run", "missing-duplicate");
            requests.add(
                1,
                Attributes.of(
                    AttributeKey.stringKey("result"),
                    "success"
                )
            );

            return Map.of("caseId", caseId, "result", "ok");
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
~~~

This example uses the OpenTelemetry API with the global instance initialized by the Java Agent. If the application configures the SDK itself, inject `OpenTelemetry` from an application-managed bean/provider; do not create a new SDK/provider per request.

On each endpoint call, expect:

- One HTTP `SERVER` span created by the Java Agent.
- One `INTERNAL` span named `diagnostics.run`.
- One counter increment for `diagnostics.request`.
- Shared Resource `service.name=orders-api` and `lab.run=missing-duplicate`.
- `INTERNAL` span having the `SERVER` span as parent.
- One successful HTTP response.

Do not put dynamic `caseId` into metric attributes. In the lab, attach `caseId` only to the span to locate a request; the metric uses only `result` with a small value set.

## 6. Establishing a Baseline Before Investigating

Start the Collector and application, waiting for both processes to become ready. Send exactly one request:

~~~bash
curl -i http://localhost:8080/diagnostics/case-001
~~~

Record the timestamp and response. After one metric export interval and batch timeout, inspect Collector logs:

~~~bash
docker compose logs --since=2m otel-collector
~~~

Look for markers:

- `service.name=orders-api`
- `lab.run=missing-duplicate`
- `lab.case=case-001`
- `diagnostics.run`
- `diagnostics.request`

Create a baseline table:

| Checkpoint | Expected Result for One Request |
|---|---|
| HTTP response | 1 successful response |
| Java Agent | 1 HTTP `SERVER` span |
| Custom instrumentation | 1 `INTERNAL` span |
| SDK metric | Counter increments by 1 |
| Collector traces pipeline | Receives 2 spans |
| Collector metrics pipeline | Receives metric point after export interval |
| Collector logs pipeline | Contains records only if app/bridge actually sends OTel `LogRecord`s |

Do not assert that every request must produce a log record unless a log bridge is configured. Application logs printed to console do not automatically become OTLP logs signals.

## 7. Building a Hop-by-Hop Reconciliation Ledger

When an incident occurs, record counts at each layer rather than checking only backend results.

| Hop | Evidence to Collect |
|---|---|
| Application | Request count; spans/metrics/log records created |
| SDK | Sampler decisions, processor/reader activity, queues/drops |
| Exporter | Export attempts, successes/failures, retries/timeouts |
| OTLP receiver | Accepted/refused records per signal |
| Collector processor | Dropped records and reasons if any |
| Collector exporter | Sent/failed records, queues, and retries |
| Backend | Ingest counts, rejections, tenant, and storage |
| Query | Time range, service/resource filters, retention |

For the Collector, internal metrics are typically grouped by receiver, processor, and exporter—such as accepted/refused, dropped, and sent/failed metrics. Exact metric names and deprecation status change across versions. Inspect telemetry from the exact Collector build to find matching metrics; do not copy an outdated metric name into dashboards without verification.

Reconcile numbers over the same time window and same signal. Do not equate span counts with request counts when each request generates multiple spans.

## 8. Investigating Trace Loss at the Instrumentation Layer

Symptom: requests return HTTP 200, yet the Collector receives no spans.

Check in order:

1. Is the Java Agent loaded via `JAVA_TOOL_OPTIONS` or `-javaagent`?
2. Is the agent compatible with the JDK, Spring Boot, and servlet container?
3. Is HTTP server instrumentation enabled?
4. Do requests actually traverse a supported server/framework?
5. Does the sampler retain traces?
6. Does any code start spans without ending them?
7. Does a custom SDK/provider overwrite the agent's global provider?

Temporarily enable agent debug mode:

~~~bash
OTEL_JAVAAGENT_DEBUG=true
OTEL_JAVAAGENT_LOGGING=simple
~~~

Inspect container logs to confirm agent startup and instrumentation discovery. Agent debug logs are neither traces nor the logs signal.

If no spans exist at the instrumentation layer, fix agent loading or compatibility before investigating the Collector. The Collector cannot receive spans the application never created.

## 9. Investigating Trace Loss at the SDK and Sampling Layer

If instrumentation creates spans yet traces do not export, check:

- `ParentBased`/`TraceIdRatioBased` sampler and ratio.
- Whether parent context has the `sampled` flag.
- Whether spans are ended.
- Whether a span processor is initialized.
- Whether the `BatchSpanProcessor` queue is full.
- Whether the exporter is configured as `otlp`.
- Whether shutdown hooks flush telemetry.

In the lab, use `always_on` to eliminate sampling from the experiment. Once the baseline works, re-enable production samplers and document the sampled ratio.

With `BatchSpanProcessor`, spans may not appear immediately after the response. Wait for the batch schedule or call `forceFlush` in automated tests. If a process receives `kill -9` or a container is destroyed right after a request, buffered data may not be exported.

Do not use sampling to "fix" exporter errors. Sampling reduces selected traces; it does not resolve endpoint, TLS, authentication, or queue failures.

## 10. Investigating Data Loss at the OTLP Exporter and Network Layer

If the SDK holds spans yet the Collector receives nothing:

- Verify the container endpoint uses the Collector hostname, not `localhost`.
- Verify port and protocol match: gRPC 4317 or HTTP/protobuf 4318.
- Check DNS and connectivity from the application container.
- Check TLS trust chains, hostnames, client certificates, and tokens if security is enabled.
- Check timeouts, retries, and exporter send failures.
- Confirm the Collector receiver listens on the right interface.

In Docker Compose, `localhost` inside an application container resolves to the application container itself. Use the Compose service name, such as `otel-collector:4317`.

Do not conclude the OTLP receiver is broken just because `curl` GET against the gRPC port does not return a normal HTTP response. Use an SDK exporter or an appropriate OTLP/gRPC tool to test the protocol.

## 11. Investigating Drops at Collector Receivers and Processors

If the receiver accepts data yet the `debug` exporter sees fewer records, check the pipeline:

- Does the signal have a corresponding pipeline?
- Is the receiver declared in that pipeline?
- Does any processor have filter or drop rules?
- Does tail sampling retain the trace?
- Does a transform modify Resource/attributes or drop records?
- Does the memory limiter refuse data under high memory pressure?
- Does routing send records to a different exporter?

Compare `accepted`/`refused` at the receiver against processor `dropped` and exporter `sent`/`failed`. Do not compare cumulative counters since process startup against a short request window without computing deltas.

With tail sampling, the Collector must receive all required spans before deciding. If a trace is split across multiple Collector instances without trace-aware routing, spans of the same trace may not reach the same `tail_sampling` processor; results may miss spans or retain traces inconsistently.

## 12. Investigating Data Loss at Collector Exporters and Backends

If the `debug` exporter shows records yet the backend lacks them:

1. Check the exporter endpoint and protocol.
2. Check authentication, tenant headers, and ingest permissions.
3. Check TLS and hostname verification.
4. Check exporter queues, retries, timeouts, and send failures.
5. Check backend quotas, rate limits, and payload rejections.
6. Check backend ingestion delay and indexing delay.
7. Verify queries target the right tenant, service, time range, and retention.

A Collector exporter can send successfully to an endpoint while the backend still processes asynchronously before records become queryable. Distinguish receiver-accepted time, exporter-acknowledged time, backend-ingested time, and backend-searchable time.

If the backend rejects part of the data, capture the error message or status and identify which signal or payload was rejected. Do not rely solely on a Collector Pod being `Running` to conclude the pipeline is healthy.

## 13. Distinguishing Sampling from Data Loss

Sampling is an intentional policy decision to reduce recorded trace volume. Data loss occurs when a record was selected or accepted yet failed to reach its destination as expected.

| Indicator | Sampling | Data Loss |
|---|---|---|
| Sampler decision | Record dropped per policy | Record selected but failed at some layer |
| Collector receiver | May not receive head-sampled-out traces | May receive fewer records than created |
| Exporter failures | Not necessarily present | May increase |
| Dropped/refused metrics | Not necessarily elevated | May increase |
| Trace completeness | Follows sampling policy | May drop spans outside policy |
| Remediation | Adjust policy if needed | Fix the failing layer |

Head sampling can drop traces before the exporter sends them. Tail sampling drops traces in the Collector after the receiver accepts spans. During investigation, know where sampling happens and measure record counts at that exact boundary.

## 14. Identifying Duplicate Spans Within a Trace

Two spans sharing a Trace ID can be a valid parent-child relationship. To spot duplicates, compare:

- Span ID.
- Parent Span ID.
- Name and Span Kind.
- Start/end timestamps.
- Resource and instrumentation scope.
- Attributes/events.
- Source and ingestion time if exposed by the backend.

An HTTP `SERVER` span and a child `INTERNAL` span sharing a Trace ID is normal structure. Two nearly identical `SERVER` spans for one request may come from two instrumentation layers both creating server spans, though you must inspect Parent Span IDs and timestamps to confirm.

If two records share identical `trace_id`, `span_id`, payload, and timestamps yet appear twice in the backend, suspect duplicate export/ingestion or backend replay. Check whether two copies already exist in the Collector's `debug` exporter output.

Retries or timeouts alone do not prove duplication. A send attempt may have been processed by the receiver while the client missed the acknowledgement; match the exact span identity at the Collector and backend before concluding replay/duplication.

## 15. Duplication Caused by Instrumentation

Common causes:

- Two Java Agents or bytecode instrumentation agents instrumenting the same library.
- Auto-instrumentation and custom instrumentation both creating spans for the same operation.
- Spring/Micrometer Observation and OpenTelemetry instrumentation bridging or overlapping unintentionally.
- Two logging appenders/bridges both forwarding the same log event.
- Instrumentation enabled in both an application library and the agent.
- A client wrapper creating manual spans while the HTTP client is already instrumented by the agent.

Custom spans adding business operations are usually valid. Duplication happens when two spans represent the exact same operation at the same boundary with no distinct semantics.

To resolve:

1. List all agents loaded into the JVM.
2. List active automatic and custom instrumentations.
3. Choose one mechanism to own spans at each boundary.
4. Keep custom spans for genuinely distinct business logic.
5. Disable one overlapping instrumentation in a test environment.
6. Resend the same request and compare the span tree.

Do not delete custom spans merely because they share a Trace ID with auto spans. Trace IDs are designed to group multiple spans into a trace.

## 16. Duplication Caused by SDK and Exporters

An application might accidentally emit the same operation via two independent SDKs/providers or two exporters pushing to the same backend.

Check:

- Does the Java Agent already provide the SDK and global `OpenTelemetry`?
- Does the application create its own `SdkTracerProvider` or `OpenTelemetrySdk`?
- Are multiple OTLP exporters registered for the same signal?
- Is the same telemetry sent directly to the backend and also through the Collector before merging?
- Does a custom exporter or log appender emit each record twice?

If fanning out to multiple backends is intentional, configure fan-out purposefully and accept one copy per backend. If both streams later merge into a single dataset, avoid ingesting the same source twice or apply clear source identities.

Do not create new providers per request. Providers and exporters normally have application-level lifecycles and are initialized once.

## 17. Duplication in Collector Pipelines

The Collector can wire the same receiver into multiple pipelines for the same signal or fan out across multiple exporters. This is valid when sending data to distinct destinations, yet causes duplicates if those destinations later write to the same backend or dataset.

Example of two `traces` pipelines sharing one receiver:

~~~yaml
service:
  pipelines:
    traces/debug-copy:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    traces/backend-copy:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
~~~

Each pipeline receives the receiver's stream and exports to its own target. If the `debug` exporter and backend are separate targets, this is fan-out, not duplication inside one backend. If both targets ultimately write into the same dataset, records will appear twice.

Check pipeline IDs, exporter endpoints, and routing. Do not count raw debug exporter lines as span counts when multiple pipelines or exporters are intentionally active.

## 18. Log Duplication from Multiple Collection Paths

Logs frequently duplicate when the same application event traverses two mechanisms:

- A logging appender/bridge emits a `LogRecord` over OTLP.
- A `filelog` receiver or container log collector reads stdout/stderr of that same event.
- One appender writes to console and another writes OTLP while a node agent also tails console.
- Logback additivity sends events through both a child appender and the root appender.
- A sidecar and a DaemonSet collect the same file or container stream.

Pick one primary path for each log category. If keeping both intentionally, attach source identity to distinguish them and avoid merging both into one dataset without deduplication policies.

Do not mistake Java Agent internal logs for application logs. Internal logs may be captured from stderr, yet they are not automatically an OTel logs signal.

## 19. Metric Duplication

Duplicate metrics are harder to spot because backends may aggregate or split time series:

- Two meter providers instrument the same operation.
- The same metric is exported by two SDKs.
- The Collector receives the same telemetry via two paths.
- Prometheus scrapes the same endpoint from two targets.
- Differing Resource attributes or labels cause the backend to create separate series.
- A metric is bridged from Micrometer and also recorded via OpenTelemetry for the same measurement.

Compare metric name, unit, type, temporality, Resource, and attributes. Determine whether the backend sums, overwrites, or separates series sharing a name.

Do not assume identical metric names prove duplication. The same name with different Resources or dimensions can represent two valid series. Conversely, exporting the same measurement twice can double counter totals.

## 20. Using Source Identity to Trace Origins

In a lab or canary, low-cardinality Resource attributes can distinguish sources:

~~~text
service.name=orders-api
deployment.environment.name=lab
telemetry.source=java-agent
rollout.cohort=control
~~~

If another stream comes from a log collector or separate SDK, attach a corresponding source identity per internal schema. Use stable names and values, avoiding request IDs or timestamps in Resource.

Resource attributes can affect metric cardinality if the backend promotes them into dimensions. Add only necessary attributes and verify how the backend stores them.

## 21. Correlating Logs with Traces and Metrics

When a request goes missing or duplicates, use a shared marker at the appropriate level:

- Trace: `lab.case` or correlation ID in span attributes.
- Log: the same marker in a structured field.
- Metric: use only low-cardinality dimensions such as `result` or endpoint templates; never per-request IDs.
- Resource: `service.name`, environment, and cohort.

Logs emitted inside an active span can carry `trace_id`/`span_id` if supported by logging integration. If logs lack trace context, check Context propagation and bridges. Do not add `trace_id` as a metric label just to link metrics to traces; use exemplars where supported by the backend.

## 22. Checking Collector Internal Telemetry

The Collector can expose internal metrics covering receivers, processors, and exporters. These metrics help identify:

- Receiver accepted/refused records.
- Processor dropped records.
- Exporter sent/failed records.
- Queue size/capacity.
- Retries and send latency.
- Memory limiter refusals.
- Component health and restarts.

Metric names, labels, and telemetry endpoints depend on Collector version and distribution. Check your exact release's telemetry config and scrape the internal endpoint according to your deployment model. Never expose internal metrics endpoints to untrusted networks.

Compare counter deltas over the same time window. Cumulative counters do not reset on successful sends; take differences between two timestamps or use `rate`/`increase` in your metrics system.

## 23. Symptom and Quick-Diagnosis Table

| Symptom | First Suspect Layer | Evidence to Inspect |
|---|---|---|
| Request succeeds but no spans appear | Agent/instrumentation or sampling | Agent startup, sampler, span processor |
| Spans exist locally but Collector misses them | OTLP exporter/network | Export failures, endpoint, protocol, TLS |
| Receiver accepts but debug exporter misses records | Collector processors/pipeline | Dropped metrics, filters, tail sampling |
| Debug exporter shows data but backend lacks it | Collector exporter/backend | Queues, retries, auth, quotas, ingest delay |
| Trace shows two `SERVER` spans per request | Overlapping instrumentation | Agent list, span kind, parent IDs, timestamps |
| Identical span ID appears twice in backend | Duplicate ingestion/replay | Compare Collector output and backend ingest |
| Log event appears twice | Dual log collection/appenders | Source, appenders, `filelog` receiver |
| Counter doubles | Duplicate instrumentation/provider or ingest path | Meter provider, Resource, temporality, scrape targets |
| Trace misses downstream spans | Uninstrumented service or lost propagation | Instrumentation coverage, `traceparent` forwarding |
| Some records lost under high load | Queue/memory/backpressure | Queue utilization, memory limiter, exporter failures |

## 24. Controlled Investigation Workflow

Follow this sequence:

1. Pick one marked test request and record its timestamp.
2. Record the request count and HTTP outcome at the application.
3. Confirm spans/metrics/log records are created at instrumentation.
4. Confirm sampler decisions and SDK/exporter configuration.
5. Check exporter attempts/failures and the OTLP endpoint.
6. Check Collector receiver accepted/refused counts.
7. Check processor dropped counts and routing.
8. Check Collector exporter sent/failed counts, queues, and retries.
9. Check backend ingest, tenant, indexing, and queries.
10. For duplicates, compare identity and source at the Collector before inspecting the backend.
11. Change only one layer at a time and resend the exact same request.
12. Record before/after configurations alongside evidence.

When data disappears at one checkpoint, the immediately preceding checkpoint is the next place to inspect. When two copies appear in the backend, trace backward to determine whether two copies already existed at the Collector or arose after export/ingest.

## 25. Experiments Simulating Data Loss

Run only in the lab:

**Experiment A — Wrong Endpoint**

- Point the application's OTLP endpoint to a non-existent hostname.
- Send one request.
- Confirm the application still returns a response while the exporter logs connection errors.
- Confirm the Collector receives no corresponding span.
- Restore the right endpoint and verify data appears.

**Experiment B — Processor Filter**

- Add a `filter` processor solely to drop spans/attributes carrying the test marker.
- Send the same request.
- Confirm receiver `accepted` rises while processor `dropped` increases or debug output lacks that record.
- Remove the filter and re-run.

Filter syntax depends on component/version and conditions must match the active schema. Never apply experimental filters to production pipelines.

**Experiment C — Sampling**

- Configure a low ratio sampler in the lab environment.
- Send multiple requests.
- Observe selected versus dropped traces.
- Switch back to `always_on` to restore baseline.

Do not classify intentional policy-based drops by a sampler as data loss.

## 26. Experiments Simulating Duplicate Data

Run only in the lab:

**Experiment A — Creating Two Spans for One Operation**

- Keep HTTP auto-instrumentation active.
- Add a manual `SERVER` span representing the same request.
- Send one request.
- Compare both `SERVER` spans by name, kind, timestamps, and parent.
- Remove the semantically wrong manual span; keep an `INTERNAL` span if business operation tracking is needed.

**Experiment B — Collector Fan-Out**

- Create two `traces` pipelines receiving from the same OTLP receiver.
- Configure one pipeline with the `debug` exporter and the other exporting to a test backend.
- Confirm each target receives one copy.
- If both targets feed the same dataset, confirm queries show two copies.
- Remove the unnecessary fan-out pipeline.

**Experiment C — Dual Log Collection Paths**

- Send the same application event to both console and the OTLP logging appender.
- Configure a log collector to read console output.
- Observe two records with identical body/trace context yet different sources.
- Choose one path or standardize source/dedup policies.

## 27. What Not to Do During Investigation

- Do not enable debug across every service and Collector simultaneously unless necessary.
- Do not modify sampler, exporter, Collector config, and backend query at the same time.
- Do not enlarge queues endlessly to mask backpressure failures.
- Do not disable TLS/authentication in production to test connectivity.
- Do not delete queues or persistent storage before confirming no queued data needs recovery.
- Do not equate debug exporter line counts with exact span counts when fan-out exists.
- Do not treat every span sharing a Trace ID as a duplicate.
- Do not use `trace_id`/`request_id` as metric labels.
- Do not place tokens, authorization headers, or sensitive data into markers.
- Do not declare data loss merely because backend queries have not finished indexing.

## 28. Investigation Completion Checklist

- [ ] Defined test request marker and time window.
- [ ] Confirmed instrumentation creates records.
- [ ] Checked sampler and SDK processors.
- [ ] Checked OTLP exporter and network.
- [ ] Checked receiver accepted/refused.
- [ ] Checked processor dropped and pipeline routing.
- [ ] Checked exporter sent/failed, queues, and retries.
- [ ] Checked backend ingest, tenant, indexing, and query filters.
- [ ] Classified duplicates by span/log/metric identity.
- [ ] Checked agent/provider/appender/Collector fan-out.
- [ ] Checked for multiple log collection paths.
- [ ] Pinpointed the first checkpoint where data vanished or appeared twice.
- [ ] Changed one layer at a time and reproduced.
- [ ] Restored lab configurations after fault injection experiments.
- [ ] Documented root cause, evidence, and corrective action.

## 29. Conclusion

Investigating missing or duplicate telemetry requires following data across the entire path from instrumentation and SDK to exporters, OTLP, Collector pipelines, and backends. For missing data, locate the last checkpoint where records are visible and inspect the next layer. For duplicate data, compare span/log/metric identities and trace backward to distinguish two valid operations from two copies of the same record.

A request marker, a simple baseline, and a hop-by-hop ledger narrow down the scope faster than altering multiple configs at once. Once the source is identified, fix the responsible layer, re-run the same request, and confirm data appears exactly the expected number of times. Only then restore sampling, routing, security, and backend topology to match real operational configurations.
