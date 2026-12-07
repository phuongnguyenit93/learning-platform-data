# Integrating an OpenTelemetry Service and Reconciling Data

## Lab objective

This lab brings a Java Spring Boot service instrumented with OpenTelemetry into Datadog, then verifies the data using a test load with known expected outcomes. Success requires three things: data follows the right path, service identity stays consistent across signals, and Datadog figures can be explained by application behavior.

A screen showing traces alone does not prove a complete integration. Metrics might miss an environment tag, logs might lack trace context, or one signal might be emitted twice. Accordingly, this lab places reconciliation checkpoints at the application, the Collector, and Datadog.

Upon completion, learners can:

- Choose an OTLP path for a service, identify where to store the API key, and know where to apply configuration.
- Inspect resource attributes, metric types, temporality, and log context.
- Reconcile live requests against a custom counter, business span, and completion log.
- Isolate discrepancies caused by collection, transport, mapping, querying, or retention.
- Document verified feature scope along with cost and completeness limits.

The examples below belong to an isolated lab. Learners execute them in their own environment; this text does not install software or send data into a Datadog account on its own.

## 1. Choosing the architecture and defining scope

Run one application and one OpenTelemetry Collector Contrib on the same machine or inside the same network namespace:

~~~text
HTTP client
    |
    v
otel-checkout :8080
    |
    | OpenTelemetry Java agent
    | traces + metrics + logs, OTLP HTTP/protobuf
    v
Collector 127.0.0.1:4318
    |
    | OTLP HTTP, HTTPS + API key
    v
Datadog OTLP intake for the right site
    |
    +-- Traces: verify structure and latency
    +-- Metrics: verify counter totals and tags
    +-- Logs: verify events and context
~~~

The Collector path currently recommended by Datadog for new setups uses the `otlp_http` exporter. Official docs at the time of writing use Collector Contrib `0.161.0` and require at least `0.154.0`. This lab uses `0.161.0` as the reference for component names below; when changing versions, verify configs against that exact distribution. [Datadog Collector Setup Guide](https://docs.datadoghq.com/opentelemetry/setup/collector_exporter/)

Each application process should have only one SDK handling instrumentation and one transport path per signal to the backend. Never attach a Datadog Java tracer, an OTel Java agent, and a manually initialized SDK to the same process simultaneously. Datadog likewise emphasizes one SDK per process to avoid duplicate instrumentation. [Instrumenting with OpenTelemetry](https://docs.datadoghq.com/opentelemetry/instrument/)

Minimum scope for this lab:

| Component | Included in lab | Not inferred from lab |
|---|---|---|
| HTTP server and business span | Auto HTTP instrumentation plus one span in code | That every framework or async call is instrumented |
| Custom metric | Counter of completed executions | Complete APM RED metrics configured |
| Application logs | Logback bridged into OTel log records | That every stdout line is collected |
| Collector | Receives OTLP, batches, exports to one target | Durable queues, HA, or production scale capacity |
| Infrastructure and other products | Observe only signals actually sent | That Host Monitoring, Kubernetes, Profiling, or DSM appear automatically |

Do not add host receivers, profilers, or extra pipelines just to fill UI pages. If later goals need them, expand the architecture in a separate change and re-verify every signal.

## 2. Preparing before modifying the application

You need a runnable Spring Boot app using SLF4J/Logback, a compatible JDK, a pinned OpenTelemetry Java agent, the right Collector Contrib version, and permissions to view traces, metrics, and logs in a Datadog organization.

Record in your lab logbook:

| Item | Information to record |
|---|---|
| Datadog organization and site | Actual site, e.g., `datadoghq.com` if org is on US1 |
| Java agent | Version, download source, checksum or artifact details |
| Collector | Distribution, version, and execution method |
| Application | Commit or build version |
| Sample data | Synthetic data only, zero personal info |
| Time | Timezone used when reading, UTC timestamps of the run |
| Identity | `service=otel-checkout`, `env=lab`, `version=0.1.0` |
| Limits | Single instance, low load, short duration |

The API key lives in the Collector's runtime environment or a secret granted to the Collector. The application knows only the Collector's address. Never put keys into repositories, startup logs, screenshots, or HTTP load commands.

Examples use Linux shell syntax for env vars and commands. On Windows or under a process supervisor, set equivalent variables in that exact process's environment. Variables exported in a different terminal window do not carry over to an already-running process.

If the app and Collector run in separate containers, `127.0.0.1` inside the app refers to the app container itself. In that case, use the Collector's DNS name on a private network, adjust the receiver address, and restrict access. Loopback examples below assume both processes share a network stack.

## 3. Declaring identity before generating data

Configure the application resource:

~~~bash
export OTEL_SERVICE_NAME=otel-checkout
export OTEL_RESOURCE_ATTRIBUTES='deployment.environment.name=lab,service.version=0.1.0,service.instance.id=otel-checkout-lab-1'
~~~

One lab instance uses one `service.instance.id` value. If running multiple replicas, each replica needs its own unique identifier stable for its lifetime. Never share one sample string across replicas.

Key attribute mappings:

| OpenTelemetry resource | Identity expected in Datadog |
|---|---|
| `service.name` | `service:otel-checkout` |
| `deployment.environment.name` | `env:lab` |
| `service.version` | `version:0.1.0` |

Datadog provides semantic mapping for these three attributes. `deployment.environment.name` replaces the deprecated `deployment.environment`; with different collection versions, check what your component versions support. [OpenTelemetry to Datadog Semantic Mapping](https://docs.datadoghq.com/opentelemetry/mapping/semantic_mapping/)

Resources describe the emitting entity. Attributes on a span or metric point describe specific operations. This lab uses `lab.mode` on spans (`normal`, `slow`, `error`) and `outcome` on metrics (`success`, `error`).

Never put raw URLs, request IDs, user IDs, tokens, or request payloads into counter tags. A request ID helps when investigating logs, not as a grouping dimension on this request counter. Keep resource attributes tightly controlled before enabling resource-to-tag mapping.

## 4. Configuring the Java agent and OTLP

Set export configuration for the application process:

~~~bash
export OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_TRACES_EXPORTER=otlp
export OTEL_METRICS_EXPORTER=otlp
export OTEL_LOGS_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta
export OTEL_METRIC_EXPORT_INTERVAL=5000
export OTEL_TRACES_SAMPLER=parentbased_always_on

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

The JAR path reflects where the learner installed it, not a mandatory filename. Pin a compatible agent version and verify the agent attached to the right Java process.

`OTEL_EXPORTER_OTLP_ENDPOINT` is a base URL. With `http/protobuf`, the SDK appends signal paths `/v1/traces`, `/v1/metrics`, and `/v1/logs`. If using per-signal endpoint variables instead, provide the full signal URL without duplicating paths. Port and protocol must match the open receiver. [OTLP Exporter Configuration](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/)

A 5-second metric export interval speeds up lab feedback and is not a production requirement. `parentbased_always_on` retains root traces created by direct load calls while respecting parent decisions—so lab requests must not carry an unsampled remote parent header. Always read SDK, exporter, and sampler properties for your exact Java version. [Java SDK Configuration](https://opentelemetry.io/docs/languages/java/configuration/)

Datadog's OTLP metrics intake requires `delta` temporality. For the counter in this lab, verify a monotonic sum with `DELTA` aggregation temporality leaving the SDK or Collector; setting an env var does not prove data changed on its own. Setting Java temporality preference to delta does not make every instrument type delta, so do not assume extra JVM metrics or `UpDownCounter`s work on this path automatically. If you hit cumulative errors, identify the offending metric and either convert it via a supported processor or disable that extra stream in the lab. [OTLP Metrics Intake Requirements](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/metrics/)

Specifically, `OTEL_LOGS_EXPORTER=otlp` only selects where OTel log records are exported. It does not magically turn arbitrary console `println`s into log records. You need a working Logback bridge/instrumentation matching your Java agent version. Emit a test log inside an active span and verify the Collector receives a log record before running the full load.

Options that capture all MDC or structured Logback attributes carry their own scope and can leak sensitive data. This lab keeps full-MDC capture disabled. [Logback Appender Instrumentation](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/logback/logback-appender-1.0/javaagent/README.md)

## 5. Creating an operation with reconcilable outcomes

Add the lab endpoint to an existing application. The code below illustrates a complete controller for the test behavior; place it in your app's package structure and add `io.opentelemetry:opentelemetry-api` managed at your project's compatible version.

Use only the API to obtain the agent-provided meter/tracer. Never initialize a second `SdkTracerProvider`, `SdkMeterProvider`, or `OpenTelemetrySdk`.

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OtelLabController {
    private static final Logger LOG =
            LoggerFactory.getLogger(OtelLabController.class);
    private static final AttributeKey<String> OUTCOME =
            AttributeKey.stringKey("outcome");

    private final Tracer tracer =
            GlobalOpenTelemetry.getTracer("lab.checkout");
    private final LongCounter completed =
            GlobalOpenTelemetry.getMeter("lab.checkout")
                    .counterBuilder("lab.otel.requests")
                    .setDescription("Completed valid lab work requests")
                    .setUnit("{request}")
                    .build();

    @GetMapping("/lab/work")
    public ResponseEntity<String> work(
            @RequestParam(defaultValue = "normal") String mode) {
        if (!mode.equals("normal")
                && !mode.equals("slow")
                && !mode.equals("error")) {
            return ResponseEntity.badRequest().body("invalid lab mode");
        }

        Span span = tracer.spanBuilder("lab.work").startSpan();
        span.setAttribute("lab.mode", mode);
        String outcome = "success";

        try (Scope scope = span.makeCurrent()) {
            try {
                if (mode.equals("slow")) {
                    Thread.sleep(250);
                }

                if (mode.equals("error")) {
                    outcome = "error";
                    span.setStatus(StatusCode.ERROR, "controlled lab failure");
                    span.setAttribute("lab.outcome", outcome);
                    LOG.error("lab.work completed outcome=error");
                    return ResponseEntity.status(503).body("lab failure");
                }

                span.setAttribute("lab.outcome", outcome);
                LOG.info("lab.work completed outcome=success");
                return ResponseEntity.ok("lab success");
            } catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
                outcome = "error";
                span.recordException(exception);
                span.setStatus(StatusCode.ERROR, "interrupted");
                span.setAttribute("lab.outcome", outcome);
                LOG.error("lab.work completed outcome=error");
                return ResponseEntity.status(503).body("lab interrupted");
            } finally {
                completed.add(1, Attributes.of(OUTCOME, outcome));
            }
        } finally {
            span.end();
        }
    }
}
~~~

During normal lab runs, the app is not interrupted and only the three valid modes are used. Each valid request creates one `lab.work` span, one counter increment, and one controller completion log. Auto-instrumentation creates HTTP server spans separately, so total spans across all operations will not equal request count.

The code logs inside the business span's active scope. When the Logback bridge works, the log record carries that span's context. Having `outcome=success` in the message body is just searchable text; it does not guarantee Datadog parses an `outcome` facet automatically.

This code performs no real transactions, payment calls, or database slowdowns. It is a bounded evidence mechanism. Never deploy an intentional error endpoint onto a service handling live traffic.

If another framework instrumentation emits extra spans around the controller, stick to the same rule: count only `lab.work` spans emitted by this code. Record any extra spans rather than trying to suppress them just to force total spans to match requests.

## 6. Setting up a minimal Collector for the lab

Supply two variables to the Collector process:

~~~bash
export DD_SITE=datadoghq.com
# DD_API_KEY is supplied from the Collector runtime's secret store.
# DD_SITE must match your organization's actual site.
~~~

Do not leave an example site if your organization lives on another site. Check the valid endpoint for your site per docs before sending.

Lab configuration:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  batch: {}

exporters:
  otlp_http/datadog:
    endpoint: https://otlp.${env:DD_SITE}
    headers:
      dd-api-key: ${env:DD_API_KEY}
      dd-otel-metric-config: >-
        {"resource_attributes_as_tags": true}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp_http/datadog]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp_http/datadog]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp_http/datadog]
~~~

This is a stripped-down lab config, not a full production configuration. Exporter syntax, endpoint, and headers follow Datadog's OTLP HTTP exporter guide. [Collector Setup and OTLP HTTP Exporter](https://docs.datadoghq.com/opentelemetry/setup/collector_exporter/)

Save the file in a learner-managed path and run the exact distribution binary, for example:

~~~bash
otelcol-contrib --config ./collector-lab.yaml
~~~

Check startup logs to confirm all three pipelines initialized without unknown components, missing env vars, or auth errors. If your binary rejects these component names, verify its version and distribution rather than renaming components by guesswork from stale examples.

A loopback receiver avoids exposing OTLP to the internet. Across multi-host private networks, design TLS, authentication, and source allowlists properly. Keep HTTPS certificate verification intact from Collector to Datadog; never disable TLS to bypass config issues.

`resource_attributes_as_tags` maps resource attributes onto metric tags for this flow. Therefore, adding per-request values to resources will multiply time series and costs. Control resources at the source rather than letting a shared pipeline pass arbitrary attributes.

This config omits a `cumulativetodelta` processor because it expects delta counters from the source. When adding cumulative sums or histograms from other sources, design the conversion deliberately and test with that exact metric. Converting cumulative to delta is stateful per series; restarting or changing which Collector handles a series affects initial points. [Delta Temporality in OpenTelemetry](https://docs.datadoghq.com/opentelemetry/guide/otlp_delta_temporality/)

### Limits regarding trace metrics

A custom counter named `lab.otel.requests` does not replace APM RED metrics. Nor does this minimal config include a connector computing RED metrics before sampling.

If you need aggregate metrics powering APM service pages, extend using Datadog's `span_metrics` connector guide, place calculation *before* Collector sampling, and inspect what the Collector actually receives. Never enable two parallel mechanisms computing the same trace metrics. [Trace Metrics from OpenTelemetry](https://docs.datadoghq.com/opentelemetry/integrations/trace_metrics/)

In this lab, trace verification relies on finding sample traces and business spans with accurate context. Do not treat an empty aggregate summary page as proof that the Collector sent zero spans.

## 7. Checking each hop before the main load run

Start the Collector before the application. Send one `normal`, one `slow`, and one `error` request to warm up. Record the warm-up window and exclude those calls from the main test count.

Verify in order:

1. Client receives expected HTTP statuses.
2. App emits one completion log per test request.
3. Collector receives data for service `otel-checkout` on every signal.
4. Collector shows no continuous export errors or unbounded queue growth.
5. Datadog surfaces at least one matching datapoint in the right site, service, env, and time range.

You can temporarily add a `debug` exporter to inspect a tiny batch of synthetic data locally. It is a local diagnostic branch, never a second shipping path to Datadog. Never leave verbose debug logging running long or printing real payloads.

When inspecting records at the Collector, record:

| Signal | Fields to verify |
|---|---|
| Trace | `service.name`, `deployment.environment.name`, `service.version`, trace ID, span ID, parent span ID, name `lab.work`, `lab.mode` |
| Metric | Name `lab.otel.requests`, unit, monotonic sum, `DELTA`, `outcome`, resource, point timestamps |
| Log | Completion text, severity, timestamp, resource, non-empty `TraceId` and `SpanId` |

You do not need to copy full payloads. One sanitized sample alongside config versions suffices to illustrate structure.

The Collector exposes internal telemetry for receiver errors, pipeline throughput, export errors, queues, and process resources. By default, it exposes an internal Prometheus endpoint on port `8888`; exact metric names and configuration vary across versions, so check your binary's live metrics instead of copying names from old dashboards. [Collector Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)

`"accepted spans"` counts spans, not requests; `"accepted metric points"` counts points, not counter increments; `"sent log records"` may cover multiple loggers. Compare only matching units.

## 8. Running a test load with known expected outcomes

Stop any other traffic to the lab endpoint. After warm-up, wait for prior batches to flush and record a start mark `T0`. Send 35 sequential requests:

| Mode | Request count | Expected HTTP | Counter outcome | Completion logs |
|---|---:|---|---|---:|
| normal | 20 | 200 | `success` +20 | 20 |
| slow | 10 | 200 | `success` +10 | 10 |
| error | 5 | 503 | `error` +5 | 5 |
| Total | 35 | 30 successes, 5 intentional errors | `success=30`; `error=5` | 35 |

Example load commands:

~~~bash
for i in $(seq 1 20); do
  curl -sS -o /dev/null -w '%{http_code}\n'     'http://127.0.0.1:8080/lab/work?mode=normal'
done

for i in $(seq 1 10); do
  curl -sS -o /dev/null -w '%{http_code}\n'     'http://127.0.0.1:8080/lab/work?mode=slow'
done

for i in $(seq 1 5); do
  curl -sS -o /dev/null -w '%{http_code}\n'     'http://127.0.0.1:8080/lab/work?mode=error'
done
~~~

Disable client retries. Any retry hitting the handler executes again and increments the counter. Do not pass `curl --fail` in a way that aborts the loop on intentional 503 errors before sending all iterations.

Record end time `T1`, then wait longer than one metric export cycle, batch delay, and observed ingestion lag. Keep the application running during this wait; killing the process right when `curl` finishes can discard buffered telemetry.

Select a query window capturing all delta intervals of the run plus late arrivals while excluding warm-up. With a single instance, leave a quiet gap between warm-up and `T0`, then inspect delta point timestamps at the Collector. If the first bucket still contains warm-up calls, you cannot expect an exact total of 35.

To prevent mixing prior runs, record clear UTC intervals or assign a fresh `version` per controlled run. Never create unbounded `run_id` metric tags just for filtering convenience.

## 9. Reconciling metrics in Datadog

Locate the metric by its actual ingested name, then open metadata to check type, unit, and tags. If the name was normalized, document both the source name and the backend name.

Filters must isolate `service:otel-checkout`, `env:lab`, the test `version`, and the measured instance if multiple exist. Sum across matching series and over time to total all requests inside the window.

An illustrative query once verified that the backend represents it as a count with preserved name:

~~~text
sum:lab.otel.requests{service:otel-checkout,env:lab,version:0.1.0} by {outcome}.as_count()
~~~

This query yields per-bucket counts over time; sum the buckets over the window to check the run total. The highest single spike on a chart is not the run total. If the UI displays another type, inspect mapping and temporality first rather than applying math modifiers to force expected numbers.

Results to explain:

~~~text
completed_success = 30
completed_error   = 5
completed_total   = 35
error_fraction    = 5 / 35 ≈ 14.29%
~~~

This is the error ratio of a synthetic run, not a production SLO. If a query plots requests/second, integrate over the matching interval or switch to count display. Never sum rate values directly and call it request count.

Delta counters report increments per export interval. Never subtract one delta point from the previous one. With cumulative sources, computing deltas requires handling counter resets; never mix those two models.

If the metric exceeds 35, check in order:

- Window includes warm-up or stray traffic.
- Handler ran extra times due to retries.
- Two instances received load simultaneously.
- Duplicate SDKs or pipeline branches double-sent data.
- Query sums both business metrics and auto HTTP metrics accidentally.

If the metric falls below 35, check late-arriving data, export errors, rejected cumulative points, overly narrow filters, window boundaries clipping delta buckets, or process shutdown before the final flush.

Do not assume "duplicate sending always doubles numbers." Backend behavior depends on series identity and timestamps. Prove submission paths and inspect point contents rather than guessing solely from a dashboard ratio.

## 10. Reconciling traces and latency

In the appropriately padded `T0–T1` window, filter to the lab `service`/`env` and open traces for all three modes. For each sample, check:

1. Server span exists for the HTTP request when framework instrumentation is supported.
2. `lab.work` span sits under that request's context.
3. `lab.mode` matches the invoked mode.
4. Error requests mark errors on the business span; HTTP server span reflects status 503.
5. `slow` spans run longer than `normal`, showing the ~250 ms test sleep.
6. Timestamps and `version` match the run.

HTTP latency includes time outside the business span, such as framework handling and response writing. Do not require the server span duration to equal 250 ms down to the millisecond. With only 35 requests, percentiles are illustrative; performance conclusions require larger, steadier runs.

If all 35 requests produced one `lab.work` span at the Collector, those 35 spans serve as your collection-checkpoint reference. Total spans across all operations will be higher because each request has a server span and potential child spans.

At the backend, retrieving every span depends on sampling, ingestion, indexing, retention, and query mode. State clearly which dataset you are viewing. Never use span counts from a sampled view to claim the source counter is wrong.

If head sampling runs upstream of the Collector, downstream connectors only see spans the Collector received. If adding tail sampling, mark its position in the diagram and reconcile before/after separately. Never call the surviving sampled error ratio the system's true error rate.

For context, matching trace IDs alone is insufficient. `parent_span_id` must point to the actual parent span with coherent timing. A business span detached from its server span usually signals lost scope/context or a second SDK emitting separately.

## 11. Reconciling logs and linking to traces

Filter logs by `service`/`env`/`version` over the same timeframe, then count *only* `"lab.work completed"` messages. Exclude Spring Boot startup logs, access logs, agent logs, or Collector logs.

The sample code targets 35 completion logs: 30 `success` and 5 `error`. Datadog reaches 35 only when the log bridge, pipelines, filters, and retention keep the entire small lab batch.

Inspect one `success` log and one `error` log:

- Content and timestamp align with the request.
- Resource produces accurate `service`/`env`/`version`.
- Trace ID and span ID populate the context fields used by OTLP.
- Jumping from log to trace opens the right trace, business span, or matching context.
- From the trace, related-log filters surface the matching request's event where supported and retained.

A trace ID string inside a message body does not prove correlation works. When linking fails, compare the OTLP record at the Collector against fields received at the backend. Never cast IDs to floats or truncate characters to make displays look similar.

If completion logs appear twice while the custom counter stays at 35, check whether the app sends OTLP logs *and* an Agent tails stdout/files simultaneously. Duplicates often show different tags or pipelines. Keep only one collection path for this log stream.

If logs lack `TraceId`/`SpanId` at the Collector, fix log creation or the bridge/context first. A backend remapper cannot invent context that was never recorded.

If the Collector saw 35 logs while queries return 30, check severity filters, exclusions, indexing, retention, timezones, and permissions. Counting indexed logs does not represent all logs accepted at intake.

## 12. Building a three-point evidence table

Fill the table from actual measured numbers—never write `"PASS"` based on intended configs:

| What to prove | Application/client | Collector | Datadog |
|---|---|---|---|
| Requests ran | 30 HTTP 200; 5 HTTP 503 | Do not infer requests from total spans | Sample traces reflect all modes |
| Completion counter | Code increments once per valid call | Delta sums `success=30`, `error=5` | Totals match in the right window and series |
| Completion logs | 35 logger calls in handler | 35 matching records if un-filtered by bridge | Log count and query scope explained |
| Identity | Three configured resource attributes | All three attributes in payloads | Matching `service`/`env`/`version` |
| Context | Logs emitted inside `lab.work` scope | Accurate `TraceId`/`SpanId` and parents | Correlation links open properly |
| Pipeline | One SDK, one OTLP target | One Datadog export branch per signal | No duplicates from parallel collectors |
| Latency | `slow` has intentional wait | Matching duration | `normal` distinguishable from `slow` |

For any mismatch, add three columns: measured value, hypothesis, and confirming/disconfirming evidence. "Logs missing due to sampling" is too vague; name the exact sampling step, inputs, and counts on both sides.

State conclusions strictly within evidenced bounds. Valid example: "The single instance's custom counter reconciled all 35 requests in the test run; one error log linked cleanly to its `lab.work` span; full long-term trace retention was not verified." That is far more useful than an unconditional "OpenTelemetry works."

## 13. Testing one controlled mismatch and recovering

Pick one scenario in the lab. Change one factor at a time, record the prior state, run a small batch, revert to the good config, and re-run.

| Scenario | Expected symptom | Where to isolate root cause |
|---|---|---|
| App points to wrong port/protocol | One or more signals never reach Collector | App exporter errors; receiver shows zero data |
| One source `env` != `lab` | Data arrives yet scoped queries miss it | Resource at Collector differs from backend filters |
| Logback bridge inactive | Console shows logs; Collector gets zero OTel log records | Not a Datadog indexing issue |
| Source metric stays cumulative | Traces/logs work; metrics fail | Temporality and metrics export error responses |
| Filtering wrong `version` | Data lands under another version | Broaden query safely and compare resources |
| Two pipelines collecting same logs | Logs outnumber counter and traffic | Trace origins of OTLP stream vs. file tailing |

Do not break network-wide routing or swap real API keys to drill. You can test hypotheses first by inspecting configs and sample payloads; edit a lab endpoint only when a rollback path is ready.

After recovery, verify fresh data from the new run—not stale data still sitting in a wide window. Record new timestamps and confirm pipeline error logs stopped.

## 14. When comparing against an existing Datadog integration

You may want to compare upstream OTel results against a Datadog SDK setup. Run them sequentially on the same stable host, or use two isolated processes with distinct versions/instances. Never run both SDKs inside one process to "compare side by side."

Hold controlled variables constant:

- Identical business-logic commit and identical 35 requests.
- Identical compute resources, warm-up state, and dependency conditions.
- Identical definitions of success/error and latency boundaries.
- Identical complete observation window after draining buffers.
- Separate documentation of sampling, pipeline, retention, and log policies.

Compare semantics first: were all 35 completions counted, were errors attached to the right operations, and did context propagate across tracked calls? Only then compare operation names, resource names, metric names, child span counts, and log fields.

Two SDKs can produce different span trees or metadata. Reconciliation tables must separate "different instrumentation model" from "missing data." Never expect byte-for-byte identical metric names, span counts, and attributes.

For product capabilities like profiling, runtime security, or specialized analytics, mark them supported only after checking that specific feature's collection path and documentation. Sending three OTLP signals does not automatically prove those features work.

## 15. Recording costs and wrapping up the lab

After the run, record at least:

| Group | What to observe |
|---|---|
| Application | CPU, memory, latency, and errors with agent attached |
| Collector | CPU/RSS, queues, export errors, and throughput |
| Metrics | Emitted metric count and actual tag combinations |
| Logs | Record count and volume; which loggers emit most |
| Traces | Spans per request and sampling decisions |
| Diagnostics | Debug exporter disabled; sample payloads sanitized |

Never estimate costs from request count alone. One request can generate many spans and logs; one new resource attribute can multiply series across many metrics. This lab uses small counts so learners see those multipliers before scaling up.

Stop load drivers, wait for final data flushes, remove the debug exporter, and shut down lab processes cleanly. Remove error endpoints or restrict them to lab profiles. Revoke temporary secrets per environment policy; do not delete data or configs belonging to other services.

Final lab records should include artifact versions, pipeline diagram, secret-scrubbed configs, run timestamps, three-point reconciliation results, and unverified limits. That lets others reproduce the reconciliation without needing passwords or reading raw logs.

## 16. Lab acceptance criteria

The lab passes when learners present evidence for:

1. One application process runs one SDK and one export path per signal to Datadog.
2. Collector receives all three signals for the service; any export errors are explained.
3. `service`, `env`, and `version` match across source payloads and backend data.
4. Valid counter uses proper temporality and reconciles `success=30`, `error=5` over a complete window.
5. Traces exist for `normal`, `slow`, and `error` with `lab.work` spans, coherent parent links, and explained latency.
6. Logs emit inside active spans, reach the Collector with context, and at least one log–trace link verifies in the backend.
7. Gaps caused by sampling, queries, indexing, or delayed arrival are distinguished from source data loss.
8. One controlled mismatch was localized and recovered.
9. Limits regarding APM RED metrics, infrastructure, extra features, and costs are clearly stated.
10. No debug exporters or error endpoints remain exposed outside lab scope.

If an item fails, keep the honest measured figures and list next steps. Never alter counts, stretch windows arbitrarily, or omit a signal just to make results look clean. The value of this lab lies in explaining every signal's journey and proving outcomes with data.
