# Distinguishing Uncreated Telemetry from Undelivered Telemetry

## 1. Asking the Right Question When a Dashboard Shows No Data

When a dashboard is empty or a trace for a just-executed request cannot be found, at least two distinct failure categories exist:

- **Telemetry was never created:** the operation did not run, the component lacked instrumentation, no `Observation` was emitted, no handler recorded a meter/span, or sampling/filtering dropped it right at the source.
- **Telemetry was created but never delivered or cannot be queried:** the meter/span exists inside the app, yet the scrape/export endpoint, network, authentication, Collector, backend, retention, or query has an issue.

You cannot diagnose these two categories merely by opening Grafana. You must trace the chain from the operation inside the application all the way to data storage.

In the `SPRING_AI_EVALUATION_OBSERVABILITY` module, distinguishing these two helps teams pinpoint root causes when RAG quality, tool calling, factual correctness, latency, or cost shifts across prompt/model/pipeline versions.

A practical diagnostic workflow is:

1. Confirm the operation actually executed.
2. Confirm instrumentation emitted an `Observation`.
3. Confirm handlers converted that `Observation` into a meter/span.
4. Confirm the meter/span survived sampling/filtering.
5. Confirm the application exposed or exported the data.
6. Confirm Prometheus/Collector received the data.
7. Confirm the backend stored the data and the query is accurate.

Each step has its own evidence. Skipping intermediate steps leads teams to fix the wrong layer—such as raising sampling when the request never hit `VectorStore`, or tweaking the Collector when the app never emitted a span.

## 2. The Telemetry Creation and Delivery Chain

~~~mermaid
flowchart TD
    A["Business operation executes"] --> B["Instrumentation / Observation"]
    B --> C{"Is Observation emitted?"}
    C -->|No| N1["Not created: check code path, instrumentation, and registry"]
    C -->|Yes| D{"Is a matching handler registered?"}
    D -->|No| N2["Observation exists, but no meter/span"]
    D -->|Yes| E["Meter and/or span recorded"]
    E --> F{"Sampling or filter applied?"}
    F -->|Dropped| N3["Observed, but dropped by sampling/filter"]
    F -->|Kept| G{"Signal path"}
    G --> H["Metrics: MeterRegistry / Actuator"]
    G --> I["Traces: Span processor / exporter"]
    H --> J["Prometheus scrape"]
    I --> K["OTLP / Collector"]
    J --> L["Metrics backend"]
    K --> M["Trace backend"]
    L --> Q["Dashboard / query"]
    M --> Q
    N1 --> Z["Evidence and next check"]
    N2 --> Z
    N3 --> Z
~~~

| Stage | Metrics | Traces |
|---|---|---|
| Operation | HTTP request, model call, vector query, tool execution | Same operation |
| Instrumentation | Micrometer meter/`Observation` | `Observation`/Tracing bridge |
| Recording | `MeterRegistry` records Counter/Timer/Gauge | `Tracer` creates Span |
| Dropped at source | `MeterFilter`/`Observation` predicate or unregistered meter | Sampler, span processor/filter |
| Leaving app | Exposed via Actuator for scraping; or exporter for push metrics | Span processor/exporter sends OTLP/Zipkin |
| Receiver | Prometheus scrape target or metrics receiver | Collector OTLP receiver |
| Storage | Prometheus/metrics backend | Tempo/Jaeger/trace backend |
| Querying | PromQL, Grafana | TraceQL/search, Jaeger query, Grafana |

**Metrics and traces travel different paths.** With Prometheus, the app exposes metrics and Prometheus actively scrapes them. With OTLP tracing, the app exports spans to the Collector. Hence, the Collector receiving no spans says nothing about Prometheus scraping; conversely, `up=1` does not prove the trace exporter works.

## 3. Distinguishing Three States: Never Created, Created Then Dropped, and Undelivered

Not every missing-data case falls neatly into just the two headline categories. There is an important middle state: telemetry was created, then dropped by sampling or filtering before dispatch.

| State | Symptom | Example |
|---|---|---|
| Never created | No `Observation`/meter/span at source | Request skipped `ChatModel`; client bypassed instrumented `ChatClient` |
| `Observation` exists, no signal recorded | `Observation` ran, yet meter/tracing handler missing | Registry holds only one handler type or is miswired |
| Created then dropped | Operation ran, yet sampler/filter dropped it | Head sampler dropped trace; `MeterFilter` denied meter |
| Created and buffered in app | Actuator shows meter or exporter queues span | Prometheus hasn't scraped yet; exporter hasn't succeeded yet |
| Left app, receiver missed it | Network/auth/protocol/endpoint failure | OTLP 401, TLS failure, connection refused |
| Receiver accepted, not stored | Collector pipeline/exporter/backend failure | Receiver accepted spans, yet exporter send failed |
| Stored, yet not found | Wrong query, time range, tenant, or retention | Trace exists in backend, yet Grafana queries wrong data source |

When reporting findings, describe the state using concrete evidence. Saying "no trace" is merely a symptom; "app never created a span," "head sampler dropped it," "Collector rejected it," and "backend query missed it" are distinct diagnoses.

## 4. First Evidence: Did the Operation Actually Execute?

Before inspecting telemetry pipelines, confirm the business operation occurred.

Example Spring AI request:

~~~text
POST /api/answers
  -> ChatClient.call()
  -> QuestionAnswerAdvisor
  -> VectorStore.query()
  -> ChatModel.call()
  -> Tool execution (only if the model requests it)
  -> HTTP response
~~~

Actual execution may differ. An endpoint might call `ChatModel` directly without `ChatClient`; RAG might be disabled; the model might answer without calling a tool; or retries/advisors might invoke the model multiple times.

Write down the expected path before running:

| Operation | Business Evidence |
|---|---|
| HTTP endpoint | HTTP status, sanitized access logs, request counter |
| `ChatClient` | Call/stream completed; response or test stub confirmed |
| `ChatModel` | Provider request actually sent and response received |
| `VectorStore` | Query actually executed; fixture/source IDs present |
| Tool | Tool event recorded by fixture or mock service |
| Evaluation | Runner stored result by run/case/attempt |

If a tool did not run because the model did not request it, a missing tool span is expected. If a request skipped RAG, a missing vector-store metric is expected. Never treat an uninvoked component as an export failure.

### Separating Business Operations from Model Calls

A request can be answered from cache, rules, or precomputed data without calling a model. HTTP metrics will increment while GenAI model metrics stay flat. That reflects the real code path, not necessarily broken instrumentation.

Similarly, if a unit test mocks `ChatModel`, the test may emit HTTP/`ChatClient` observations without making real provider calls or producing real token usage. Clearly note in results whether a test used a mock or a real model.

## 5. Checking Instrumentation of Each Component

Spring AI uses Micrometer `Observation` to measure `ChatClient`, `ChatModel`, advisor, `EmbeddingModel`, and `VectorStore` operations. Tool execution also emits observations when tools run. Spring MVC/WebFlux and HTTP clients have their own instrumentation.

| Component | Diagnostic Question | Prerequisite for Signal |
|---|---|---|
| HTTP server | Did request flow through Spring MVC/WebFlux? | Web instrumentation and registry active |
| `ChatClient` | Did code call an instrumented builder/client? | Use Spring-managed/instrumented client matching version |
| `ChatModel` | Was a model operation actually invoked? | Client/provider path has observation support |
| Advisor | Did the advisor execute in the `ChatClient` chain? | Advisor observation supported and enabled |
| `VectorStore` | Did query/add/delete execute? | `VectorStore` implementation is instrumented |
| Tool | Was the tool actually invoked? | Tool callback executes via Spring AI tool mechanism |
| HTTP client | Which client handled provider requests? | Client/SDK has Micrometer/OTel instrumentation |

If a custom implementation invokes an SDK or HTTP client directly, Spring AI instrumentation may not cover that operation. Verify the exact adapter and version; if needed, add an `Observation` at the application-owned business/service boundary.

### Versions Are Part of the Evidence

Record Spring Boot, Spring AI, Micrometer, OpenTelemetry SDK/exporter, Collector, and provider SDK versions. For example, Boot 3.5 pairs with Spring AI 1.1.x; Boot 4.x pairs with Spring AI 2.x. Always check the compatibility matrix of the running release before concluding a metric/span "must exist."

Meter names, span conventions, properties, and tags can change across versions. Consult release docs or dependency metadata locked in the application's build.

## 6. Was an `Observation` Emitted and Handled?

Micrometer `Observation` is an abstraction layer allowing one operation to feed multiple signals. An `Observation` does not automatically guarantee both meters and spans are produced; output depends on handlers registered in `ObservationRegistry`.

For example:

- `DefaultMeterObservationHandler` records metrics from an `Observation`.
- Tracing observation handlers create and finish spans.
- An `ObservationPredicate` can prevent an `Observation` from starting.
- An `ObservationFilter` can enrich or normalize context before handlers process it.

A registry with a meter handler but no tracing handler emits metrics without spans. A registry with a tracing handler but no meter handler emits spans without corresponding meters.

### Creating a Custom `Observation` to Test the Instrumentation Path

Illustrative example of a business operation:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
class AnswerWorkflow {

    private final ObservationRegistry observationRegistry;

    AnswerWorkflow(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    String execute() {
        Observation observation = Observation
                .createNotStarted("app.answer.workflow", observationRegistry)
                .lowCardinalityKeyValue("operation", "answer");

        observation.start();
        try (Observation.Scope scope = observation.openScope()) {
            return performAnswer();
        } catch (RuntimeException exception) {
            observation.error(exception);
            throw exception;
        } finally {
            observation.stop();
        }
    }

    private String performAnswer() {
        return "synthetic answer";
    }
}
~~~

This example explains the mechanism, not a requirement to create custom meters duplicating Spring AI meters. When a meter handler is registered, the `Observation` can produce a `Timer`; when a tracing handler is registered and the sampler keeps the trace, it can produce a span. Exact output depends on registry configuration.

### Using a Custom `Observation` to Isolate Issues

If `app.answer.workflow` emits a meter yet no span, the operation and meter path work—focus on the tracing handler, sampler, and exporter. If both meter and span are absent, check the code path, injected registry, predicates, and start/stop lifecycle.

If you do not want a custom `Observation` in production just for debugging, test in a local profile or inspect existing operations via Actuator.

## 7. NOOP Registries, Wrong Registries, and Missing Handlers

A frequent root cause of "no telemetry" is code referencing an inactive registry or a different registry from the one Spring Boot configured.

Check:

- Does the service receive `ObservationRegistry` from the Spring container, or construct a fresh instance manually?
- Was `ObservationRegistry.NOOP` passed into a client or custom component?
- Is the injected `MeterRegistry` the exact one Actuator exposes?
- Does the Spring AI client use the framework-configured `ObservationRegistry`?
- Are `ObservationHandler`s registered on the registry actually in use?
- Do multiple `ApplicationContext`s or multiple `MeterRegistry` beans split data across registries?

Avoid manually instantiating a `SimpleMeterRegistry` inside a production bean just to test and expecting `/actuator/prometheus` to show that meter. The registry Actuator exposes must be the context-managed registry wired to the endpoint.

### Inspecting Custom Code

If a service constructs clients manually via constructors or builders outside Spring management, those clients may miss the `ObservationRegistry` and configuration applied by auto-configuration. Compare actual beans and instantiation paths; confirm requests use the instrumented client.

## 8. Telemetry Dropped at Source: Predicates, Filters, and Sampling

Even when the operation runs and an `Observation` is created, meters or spans may not be recorded or retained.

| Mechanism | Applies To | Effect |
|---|---|---|
| `ObservationPredicate` | `Observation` | Can prevent an `Observation` from starting |
| `MeterFilter` | Meter registration/ID | Can deny, rename, or cap meters |
| Tracing sampler | Root/child trace | Can drop span/trace before export |
| Span processor/filter | Created span | Can drop or alter attributes before export |
| Collector filter/tail sampler | Data arriving at Collector | Can drop trace after ingestion |
| Prometheus metric relabeling | Scraped samples | Can drop/alter labels or series |
| Log filter/level | Logs | Can omit log events even while operation runs |

Locate where filtering happens. If the SDK's head sampler drops a trace, the Collector cannot recover it. If a trace reaches the Collector and gets dropped by a tail sampler, the receiver may still count accepted spans even though the backend holds no trace.

### Verifying Sampling

In local tests, set sampling high enough (often 100%) to verify the tracing path, then test lower rates. With a parent-based sampler, the sampled flag in an incoming `traceparent` can govern child decisions. A child request receiving an unsampled parent may emit no trace even when local probability is above `0`.

To test root sampling, send requests without a remote parent or configure trace context to match the test. Do not declare the sampler broken based on a single request carrying a dropped parent context.

### Metric and Trace Sampling Are Not the Same

Trace sampling does not proportionally shrink Prometheus counters or timers. Only a `MeterFilter` or metric relabeling affects metric series. Dataset evaluation sampling is also an independent choice unrelated to trace sampling.
## 9. Verifying Meters Were Created in the Application

With Spring Boot Actuator, two endpoints are especially useful:

- `GET /actuator/metrics`: lists meter names exposed by the registry.
- `GET /actuator/metrics/{name}`: reads measurements and available tags for a specific meter.

Examples:

~~~text
GET http://localhost:8080/actuator/metrics
GET http://localhost:8080/actuator/metrics/http.server.requests
GET http://localhost:8080/actuator/metrics/gen_ai.client.operation
GET http://localhost:8080/actuator/metrics/db.vector.client.operation
~~~

Verify example meter names against your actual Spring AI/Micrometer version. If `/actuator/metrics` does not list a meter, inspect instrumentation, registries, and filters before looking at Prometheus.

If a meter appears in `/actuator/metrics/{name}` yet is missing from `/actuator/prometheus`, inspect the Prometheus registry dependency, exporter endpoint, meter naming/filters, and exposure configuration.

Actuator endpoints may be protected by Spring Security. Use appropriately authorized credentials; 401/403 indicates an endpoint access failure, not proof that the meter was never created.

## 10. Verifying Whether Metrics Are Exposed

Prometheus typically uses a pull model: the application exposes an exposition endpoint, and Prometheus scrapes it on `scrape_interval`.

Local configuration example for Spring Boot 3.5:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  metrics:
    tags:
      application: spring-ai-quality-service
      environment: local
~~~

A BOM-compatible `micrometer-registry-prometheus` runtime dependency is required. Exposing the endpoint alone does not mean Prometheus has scraped it; those are two separate steps.

### Comparing Three Endpoints

| Endpoint | Question Answered |
|---|---|
| `/actuator/metrics` | Which meter names exist in the registry? |
| `/actuator/metrics/{name}` | Which measurements/tags does a specific meter have? |
| `/actuator/prometheus` | Does the registry render series in Prometheus exposition format? |

Verification commands:

~~~bash
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/metrics/gen_ai.client.operation
curl -s http://localhost:8080/actuator/prometheus | grep -E 'gen_ai|http_server|db_vector'
~~~

If `/actuator/metrics` has the meter while Prometheus exposition lacks it, check the registry/exporter and meter filters. If exposition has the series while Prometheus lacks it, move on to inspect the scrape target.

## 11. Distinguishing Uncreated Metrics from Unscraped Metrics

| Observation | Valid Conclusion | Next Step |
|---|---|---|
| Meter absent from Actuator metrics | No meter in the exposed registry | Check operation, instrumentation, registry, handlers, filters |
| Meter in Actuator metrics, absent from Prometheus exposition | Meter exists in registry, yet missing from Prometheus registry/render or filtered | Check Prometheus registry, naming, and filters |
| Series in `/actuator/prometheus`, `up=0` | App exposes series, yet Prometheus scrape fails | Check DNS, port, path, TLS, auth, network |
| Series in exposition, `up=1`, absent from query | Likely dropped/relabeled on scrape, or wrong job/labels/time range/query | Check target, metric relabeling, raw series, and time |
| Series in Prometheus, dashboard empty | Wrong query/dashboard/variable/tenant/time range | Run PromQL directly |

`up=1` only proves Prometheus scraped the target successfully. It does not prove every expected meter was created. Likewise, `up=0` shows the scrape failed—do not conclude the app failed to create metrics.

### Checking Targets and Scrape Samples

PromQL:

~~~promql
up{job="spring-ai"}
~~~

~~~promql
scrape_samples_scraped{job="spring-ai"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="spring-ai"}
~~~

If post-relabeling sample counts are substantially lower than scraped samples, inspect relabeling rules for dropped series. Internal metric and series names may vary by Prometheus version; verify against your running instance.

## 12. Distinguishing Uncreated Traces from Unexported Traces

For tracing, more checkpoints must be inspected because spans can be dropped before leaving the application.

| Evidence | Interpretation |
|---|---|
| No `Observation` for the operation | Instrumentation/code path did not emit an observation |
| `Observation` exists, no meter/span | Incomplete handler or registry wiring |
| Meter exists, no span | Metrics handler works; inspect tracing handler/sampler/config |
| Span created, then sampled out | Sampler decided not to retain trace |
| App exporter logs send failures | Span was likely created, yet failed to ship |
| Collector `accepted_spans` increments | Collector received data; does not prove backend stored it |
| Collector `exporter_send_failed` increments | Receiver ingested spans, yet downstream exporter failed |
| Backend holds trace, query misses it | Query, tenant, time range, or retention problem |

When the SDK offers diagnostic logging, exporter metrics, or an in-memory test exporter, use them to distinguish whether spans were created and whether the exporter attempted delivery. Never turn on payload/secret logging in production just to diagnose.

## 13. Checking the Tracing Sampler and Parent Context

Local Spring Boot 3.5 configuration example:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
~~~

This is a local test configuration. Probability `1.0` only prevents the ratio head sampler from dropping traces; the exporter can still fail, the Collector can still drop spans, and the backend can still fail to store them.

During diagnosis, check:

- Is there a remote parent?
- Does `traceparent` carry sampled flag `01` or `00`?
- Is the sampler parent-based, ratio, or always-on/off?
- Does another SDK-level sampler override the configuration?
- Is the trace dropped by a span processor or Collector filter?

Never confuse a span never being exported with a span never being created. With a head sampler, the drop usually happens before retention for export; with a tail sampler, data reaches the Collector before the keep/drop decision.

## 14. Verifying the OTLP Exporter Actually Sends Data

Once the app retains spans, the exporter must send using the right protocol, host, port, and path.

| Protocol | Common Port | Traces Endpoint |
|---|---:|---|
| OTLP/HTTP | 4318 | `http://collector:4318/v1/traces` |
| OTLP/gRPC | 4317 | `collector:4317` via gRPC exporter |

Do not put the HTTP `/v1/traces` path on a gRPC channel. Do not append the path twice if the framework appends signal paths onto a common endpoint. Exact endpoints depend on property semantics and SDK version.

With Spring Boot 3.5, for example:

~~~yaml
management:
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
      transport: http
      timeout: 10s
~~~

Check:

- DNS hostname resolves from inside the app's container/network namespace.
- Port is listening and a receiver for that protocol is enabled.
- Signal path is accurate.
- Timeout is finite.
- TLS trust, hostname, and mTLS are right when using HTTPS.
- Bearer tokens/headers are valid if required by the receiver.
- The exporter is not disabled or overridden by another setting.

HTTP 401/403 indicates auth/authorization issues. 404 usually suggests a wrong path or unrouted receiver. 415/400 can indicate protocol/content-type/payload mismatches. Connection refused or timeouts usually point to listeners, DNS, networking, or an overloaded backend.

## 15. Checking the Collector: Did It Receive and Forward?

The Collector comprises receivers, processors, and exporters. Check all three.

| Collector Stage | Evidence | Interpretation |
|---|---|---|
| Receiver | Accepted spans/metrics/logs | Data arrived at receiver |
| Receiver | Refused spans or auth failures | Receiver rejected or could not process data |
| Processor | Pipeline configured without abnormal errors/drops | Data flowed through processors |
| Exporter | Sent spans | Exporter forwarded successfully per internal metrics |
| Exporter | Send failures/retries | Downstream backend/network/auth failure |
| Queue | Queue size/capacity | Detects backpressure and drop risk |

Common internal Collector metric names include `otelcol_receiver_accepted_spans`, `otelcol_receiver_refused_spans`, `otelcol_exporter_sent_spans`, `otelcol_exporter_send_failed_spans`, and queue metrics. Exact names, labels, and deprecation status depend on Collector version/distribution; verify against your running binary's telemetry endpoint.

### Traces Pipeline Configuration Example

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch: {}

exporters:
  otlp_http/backend:
    endpoint: https://trace-backend.internal

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp_http/backend]
~~~

This is an illustrative skeleton. Backends may require specific paths, auth, TLS, tenant headers, or exporter types. Receivers should listen only on interfaces appropriate for your network topology; never open unauthenticated receivers to public networks.

### Accepted Does Not Mean Stored

If `otelcol_receiver_accepted_spans` rises while the backend has no traces, check the exporter pipeline, backend endpoint, auth, queue, retries, and storage. If `otelcol_exporter_send_failed_spans` rises, data reached the Collector yet downstream export is failing.

If receiver accepted spans do not increase, return to the app exporter: sampler, endpoint, protocol, network, TLS, and auth.

## 16. Stored in Backend, Yet Queries Find Nothing

Even when exporters succeed, traces/metrics can still be invisible in the UI due to:

- Querying the wrong data source or wrong query endpoint.
- Wrong tenant/project/namespace.
- Wrong service name or resource attributes.
- Selecting a time range that excludes the request.
- Clock skew across app, Collector, and backend.
- Retention already expired and purged the data.
- Dashboard variables or filters excluding all series.
- Backend indexing/compaction not yet finished.
- User lacking read permissions for traces/metrics.

For traces, search by trace ID first; if unavailable, search by exact service and time window. For metrics, run raw PromQL directly before inspecting dashboards. Never treat a Grafana dashboard as the sole authority on whether telemetry exists.
## 17. Distinguishing Unrecorded vs. Unexported Metrics with OTLP Metrics

Some stacks use OTLP push metrics rather than Prometheus scraping. You must check `MeterRegistry`/OTLP registry, export schedule, endpoint, and the Collector metrics receiver. The workflow mirrors tracing, targeting the metrics signal:

1. Confirm meters are created in the registry.
2. Confirm the registry has an appropriate OTLP exporter/reader.
3. Confirm the export interval has elapsed.
4. Inspect exporter errors and queues.
5. Check Collector metrics receiver accepted/refused counters.
6. Check the metrics pipeline/exporter and backend.
7. Query exact metric names and resource attributes.

Do not apply Prometheus scrape assumptions to OTLP push. An application can concurrently expose a Prometheus endpoint and push OTLP metrics; these are two independent pipelines that must each be verified separately.

## 18. Logs: Distinguishing Unemitted from Uncollected

Logs also split into two distinct failure modes:

- Log events were never emitted because the code path skipped logging, the log level exceeded the event level, or the logger was disabled.
- Log events were written to process stdout/files, yet the agent/collector failed to read, parse, enrich, or export them.

Check in order:

1. Does the log event appear in process console/files?
2. Do logger levels and appenders permit the event?
3. Does the container runtime retain stdout/stderr?
4. Does the agent/Collector read the right file/stream and parser?
5. Does the exporter ship to the log backend?
6. Does the backend query the right service, labels, tenant, and time range?

Never log raw prompts, completions, tool arguments, or secrets just to prove logging works. Log a concise synthetic event with a non-sensitive correlation ID and operation status.

## 19. Evidence-Based Quick Diagnostic Table

| First Missing Evidence | Priority Root-Cause Group | Next Check |
|---|---|---|
| Business event/request | Request never reached app or took another path | Client, ingress, routing, app logs |
| `Observation` | Instrumentation didn't run, predicate skipped, wrong registry | Client wiring, `ObservationRegistry`, version |
| Meter in Actuator | Meter handler/registry/filter | `/actuator/metrics`, `MeterFilter`, context |
| Span in SDK/test exporter | Tracing handler/sampler/SDK | Observation handlers, parent context, sampler |
| Series in Prometheus exposition | Prometheus registry/Actuator | Dependencies, endpoint, exposure |
| Series in Prometheus | Scrape config/network/relabeling | `up`, targets, samples, relabeling |
| Span at Collector receiver | App exporter/network/auth | OTLP endpoint, protocol, TLS, token |
| Span in trace backend | Collector pipeline/exporter/backend | Accepted/sent/failed, queue, auth |
| Data in backend query | Query/dashboard/time range/tenant/RBAC | Raw query, data source, retention |

## 20. Investigation Example 1: HTTP Metric Exists, Yet ChatModel Metric Is Missing

Suppose `http_server_requests_seconds_count` increments after a request, yet `gen_ai_client_operation_seconds_count` stays absent.

This proves the HTTP request was instrumented and recorded a meter. It does not prove `ChatModel` was called.

Check in order:

1. Did the endpoint respond from cache/rules or short-circuit before `ChatModel`?
2. Did the code invoke a real `ChatClient`/`ChatModel` or a mock?
3. Did an exception occur before the model call began?
4. Does the used client/provider path support instrumentation?
5. Did a custom `ObservationPredicate` or `MeterFilter` drop the meter?
6. Does Actuator expose the right `MeterRegistry`?

If no model call occurred, this is a code-path issue. If the model call ran yet Actuator lacks the meter, inspect instrumentation/handlers/registries. If Actuator has the meter yet Prometheus lacks it, inspect scraping/export.

## 21. Investigation Example 2: Metrics Exist, Yet Traces Are Missing

Suppose `ChatClient` and `ChatModel` metrics increment, yet the trace backend cannot find the request.

This establishes that the metrics path has at least one working handler. Inspect the tracing path separately:

1. Are a matching tracing bridge/SDK and tracing handler present?
2. Does the active `ObservationRegistry` hold a tracing handler?
3. Does the sampler retain root/child traces?
4. Did a remote parent in `traceparent` carry sampled flag `00`?
5. Are a span processor and exporter configured?
6. Does the app exporter target the right OTLP endpoint/protocol/path?
7. Did the Collector receiver accept spans?
8. Does the Collector exporter show `sent_spans` or `send_failed`?
9. Did the backend store the trace while the query used the wrong tenant/time range?

Never increase sampling before knowing where the trace is dropped. If the exporter endpoint is wrong, higher sampling only makes more spans fail.

## 22. Investigation Example 3: Collector Receives Spans, Yet Tempo Shows Nothing

Suppose the Collector receiver's accepted spans increment, yet Tempo queries find no traces.

You now have evidence that spans left the app and reached the Collector. Pivot to checking:

- Does the traces pipeline include an exporter to Tempo?
- Is the exporter endpoint Tempo's actual ingest endpoint?
- Are auth tokens, tenant headers, and TLS properly configured?
- Is `otelcol_exporter_send_failed_spans` increasing?
- Is the queue full or retrying excessively?
- Are Tempo's receiver/ingester accepting data?
- Does the query data source point to Tempo's query API?
- Are trace ID, service name, time range, and tenant accurate?

If exporter send failures rise, focus on Collector → backend. If `sent_spans` rises yet queries find nothing, inspect backend ingestion, tenants, and query parameters. `sent_spans` proves the exporter sent per its own definition; it does not replace verifying indexing and querying in the backend.

## 23. Designing Smoke Tests to Separate the Two Failure Categories

A smoke test should capture multi-layer evidence for a single request:

| Checkpoint | Data to Record |
|---|---|
| Before request | Meter baseline, app version, sampling config |
| Request | HTTP status, test trace ID, fixture/case ID |
| After request | Meter deltas, Actuator metric snapshot |
| Prometheus | Target `up`, raw series, scrape timestamp |
| Collector | Accepted/refused/sent/failed counters and queue |
| Trace backend | Trace lookup result and span count |
| Evaluation | Quality score, tool events, dataset/rubric version |

### Pseudocode

~~~java
// Pseudocode: replace helpers with the project's actual client/test harness.
long modelBefore = actuatorCounter("gen_ai.client.operation");
long vectorBefore = actuatorCounter("db.vector.client.operation");

String traceId = "4bf92f3577b34da6a3ce929d0e0e4736";
Response response = sendSyntheticRequest(traceId);

assertThat(response.status()).isEqualTo(200);

long modelAfter = actuatorCounter("gen_ai.client.operation");
long vectorAfter = actuatorCounter("db.vector.client.operation");

assertThat(modelAfter).isGreaterThan(modelBefore);
assertThat(vectorAfter).isGreaterThan(vectorBefore); // only when the request uses RAG

boolean traceFound = traceBackendContains(traceId);
boolean metricsScraped = prometheusHasExpectedSeries();

recordDiagnosticResult(
    traceId,
    modelAfter - modelBefore,
    vectorAfter - vectorBefore,
    traceFound,
    metricsScraped
);
~~~

This is pseudocode, not a compilable test class as written. If the request omits RAG, omit the `VectorStore` assertion. If the provider omits usage metadata, do not require token metrics to increment. Wait for the scrape interval and export schedule before asserting against backends.

### Four Sample Diagnostic Outcomes

| Actuator Meter | Prometheus | Collector/Backend Trace | Priority Diagnosis |
|---|---|---|---|
| Absent | Absent | Absent | Operation/instrumentation/registry did not emit |
| Present | Absent | Absent | Metrics scrape/export failed; tracing needs separate diagnosis |
| Present | Present | Absent | Metrics path healthy; tracing path uncreated, sampled out, or export failed |
| Present | Present | Present in Collector, absent in backend | Collector downstream/backend/query failure |

This table is a starting point. Gather intermediate evidence such as span processor diagnostics, exporter failures, and backend queries to narrow down the exact cause.

## 24. Common Diagnostic Mistakes

| Mistake | Why It Is Wrong | Right Approach |
|---|---|---|
| Empty Grafana means app produced no telemetry | Dashboards sit at the end of the pipeline | Check Actuator, exporter, receiver, and backend |
| `up=1` means all metrics were created | `up` reflects only scrape target reachability | Check specific series and meter registry |
| No trace means no span was created | Trace may have been sampled/filtered or failed export | Check sampler, SDK diagnostics, and Collector |
| Collector accepted means backend stored it | Accepted proves only receiver ingestion | Check exporter sent/failed and query backend |
| Raising sampling fixes every missing trace | Sampling cannot fix endpoints/auth/SDK | Locate the drop point first |
| Missing vector span means broken instrumentation | Request may not have run RAG | Verify expected execution path |
| Missing tool span means broken tool integration | Model may not have invoked a tool | Check tool events |
| Missing token metric means model didn't run | Provider may not return usage | Inspect response metadata |
| HTTP 401/403 means telemetry wasn't created | This is a receiver/endpoint access failure | Check identity/authorization |
| Meter visible in one registry means Actuator sees it | It may belong to a different registry | Confirm active application context/registry |

## 25. Practical Exercise: Classifying Missing Telemetry

Prepare a Spring AI service using synthetic data:

- Endpoint `POST /api/answers`.
- Instrumented `ChatClient` and `ChatModel`.
- RAG backed by a `VectorStore` fixture.
- Mock read-only status tool, invoked only when requested by the model.
- Actuator exposes metrics; Prometheus scrapes them.
- OTLP exporter sends traces to Collector; Collector exports to Tempo.

Execute these scenarios:

1. Send a baseline request and verify HTTP, `ChatClient`, and `ChatModel` meters.
2. Send a RAG request; verify `VectorStore` operation and span.
3. Send a request forcing the tool fixture; verify tool event/span.
4. Bypass `ChatModel` via cache/rule; confirm HTTP meters increment while model meters do not.
5. Swap in a mock `ChatModel`; note which provider/usage signals disappear.
6. Temporarily suppress `Observation` via a predicate in a test; confirm the operation runs while its meter/span are not created.
7. Deny one meter via `MeterFilter` in a test profile; observe the gap between observation and meter registry.
8. Set trace sampling to `0` in a test; confirm metrics still increment while no traces export.
9. Misconfigure the OTLP endpoint; confirm spans may be created yet exporter fails delivery.
10. Stop the Collector; observe export retries/failures and queueing.
11. Let the Collector receive spans while breaking its downstream exporter; confirm `accepted` increments while backend lacks traces.
12. Restore the pipeline and confirm traces are stored and queryable by trace ID.
13. Capture evidence at each layer, explicitly labeling each state as "uncreated," "dropped," or "undelivered."

### Self-Check Questions

**Question 1:** Actuator lacks `ChatModel` meters. Should you inspect Tempo first?

**No.** First verify operation execution, instrumentation, registry/handlers, and filters inside the application.

**Question 2:** Actuator has the meter, yet Prometheus lacks the series. Was the meter created?

**Yes—evidence shows** the meter exists in the registry exposed by Actuator. Inspect the Prometheus registry/exposition and scrape pipeline.

**Question 3:** Prometheus reports `up=1`, yet an expected meter does not appear. Does `up=1` prove the meter was created?

**No.** `up=1` only proves the scrape succeeded; verify the specific meter in Actuator and the specific series in Prometheus.

**Question 4:** Collector `accepted_spans` increments, yet Tempo queries return empty. Did spans leave the app?

**Yes—evidence shows** the Collector received spans. Continue checking Collector processors/exporters, backend ingestion, tenants, and queries.

**Question 5:** A trace has no tool span. Can you conclude tool instrumentation is broken?

**Not yet.** First verify via tool events/fixtures whether the tool was actually invoked.

## 26. Diagnostic Checklist Before Changing Configuration

- [ ] Documented the operation and expected request path.
- [ ] Confirmed HTTP/model/RAG/tool operations actually executed.
- [ ] Recorded Spring Boot, Spring AI, Micrometer, OTel SDK, Collector, and backend versions.
- [ ] Confirmed clients use the application context's `ObservationRegistry`/`MeterRegistry`.
- [ ] Checked `ObservationPredicate`, `ObservationHandler`, `MeterFilter`, and tracing handlers.
- [ ] Inspected the specific meter at `/actuator/metrics/{name}`.
- [ ] Checked rendered series at `/actuator/prometheus` when using the Prometheus registry.
- [ ] Distinguished Prometheus scraping from OTLP push metrics.
- [ ] Checked trace sampling, remote parents, and sampled flags.
- [ ] Verified exporter protocol, endpoint, path, TLS, and authentication.
- [ ] Checked Collector receiver accepted/refused counters and traces pipeline.
- [ ] Checked exporter sent/failed counters, retries, and queue pressure.
- [ ] Queried the backend directly by trace ID, service, tenant, and time range.
- [ ] Distinguished telemetry dropped by sampling/filtering from failed exports.
- [ ] Did not raise sampling or broaden endpoint exposure before isolating the failing layer.
- [ ] Did not enable raw prompt/completion/tool payload logging as a substitute for checking instrumentation.
- [ ] Saved layer-by-layer evidence and conclusions for future reproducibility.

### Official Documentation

- Spring AI Observability: https://docs.spring.io/spring-ai/reference/observability/
- Spring Boot 3.5 Metrics: https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html
- Spring Boot 3.5 Tracing: https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html
- Micrometer Observation: https://docs.micrometer.io/micrometer/reference/observation.html
- OpenTelemetry Collector troubleshooting: https://opentelemetry.io/docs/collector/troubleshooting/

**Conclusion:** Locate the last point with telemetry evidence and the first point where it is missing. If meters/spans do not exist at the source, fix operations, instrumentation, registries, handlers, or filters. If data exists at the source, trace through scraping/export, networking, Collector, backend, and queries. This layered approach addresses the real root cause and avoids increasing load, cost, or data risk by blindly changing sampling or telemetry configuration.
