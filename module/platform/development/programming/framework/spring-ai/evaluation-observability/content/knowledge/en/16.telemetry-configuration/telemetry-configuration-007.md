# Verifying a Sample Request Produces Required Metrics and Traces

## 1. Goal: Tracing a Request End-to-End to Telemetry Storage

A Spring AI application can answer questions via RAG, invoke a chat model, run advisors, and execute tools. When testing a sample request, the development team needs to confirm that:

- The HTTP request is recorded at the application layer.
- Actually executed Spring AI operations are measured by Micrometer.
- The trace contains the spans needed to follow the execution flow.
- The trace is exported, ingested, and queryable in the backend.
- Token usage appears when the model provider supplies usage metadata.
- RAG/tool steps are only expected to appear when the request actually exercises those steps.

In the `SPRING_AI_EVALUATION_OBSERVABILITY` module, the ultimate goal is to use this data to explain changes in relevance, factual correctness, retrieval/tool accuracy, cost, and latency across prompt, model, and pipeline versions.

**An endpoint returning HTTP 200 does not prove observability works.** You must verify every layer from instrumentation → registry/exporter → receiver → backend → query. Nor should you expect a request that skips the vector store to emit vector-store metrics, or a request that skips tools to emit a tool span.

### Learning Outcomes

After this lesson, learners will be able to:

1. Identify expected metrics and spans for a given Spring AI flow.
2. Construct a reproducible test request with a known trace ID.
3. Compare measurements before and after the request to confirm counters/timers increment.
4. Verify HTTP, ChatClient, ChatModel, token usage, and VectorStore metrics.
5. Locate the trace in the backend and inspect parent/child links and any missing steps.
6. Distinguish instrumentation, sampling, export, receiver, storage, and query failures.
7. Build smoke tests with sound assertions without assuming model call counts always equal one.
8. Link traces with evaluation results without placing sensitive data into metric labels.

## 2. Test Architecture and Observation Points

The following diagram illustrates a RAG request that may invoke a tool. This is a reference flow; a real application may skip some steps or call the model multiple times.

~~~mermaid
sequenceDiagram
    participant C as Client / smoke test
    participant A as Spring Boot API
    participant CC as ChatClient / Advisor
    participant VS as VectorStore
    participant M as ChatModel
    participant T as Tool
    participant P as Prometheus
    participant O as OTel Collector
    participant B as Trace backend
    C->>A: POST /api/answers + traceparent
    A->>CC: call()
    CC->>VS: similarity query (if RAG is enabled)
    VS-->>CC: retrieved documents
    CC->>M: model request
    M-->>CC: tool call or answer
    opt Model requests tool
        CC->>T: execute tool
        T-->>CC: tool result
        CC->>M: follow-up model call
        M-->>CC: final answer
    end
    CC-->>A: answer
    A-->>C: HTTP response
    P->>A: scrape /actuator/prometheus
    A->>O: OTLP spans (independent export path)
    O->>B: export traces
    C->>B: search trace by trace ID
~~~

Metrics and traces travel separate data paths:

| Path | Components | What to Verify |
|---|---|---|
| Metrics | Micrometer Observation → MeterRegistry → Prometheus registry/Actuator | Counters/timers increment after the request |
| Traces | Observation/Tracing bridge → exporter → Collector → trace backend | Trace is stored and contains expected spans |
| Evaluation | Runner → application → evaluator/result store | PASS/FAIL based on references, rubrics, and tool events |

**Prometheus scraping does not generate traces.** Trace sampling also does not reduce metric counters proportionally. Evaluation results must persist independently of trace sampling.

## 3. Signals Spring AI Can Produce

Spring AI builds observability atop Micrometer/Spring. Core instrumented components include `ChatClient`, advisors, `ChatModel`, `EmbeddingModel`, and `VectorStore`. Tool calling also produces observations when tools execute.

| Component | Common Metric/Observation | Expected Span/Trace |
|---|---|---|
| Spring MVC/WebFlux | `http.server.requests` | HTTP server span or matching observation |
| ChatClient | `gen_ai.chat.client.operation` | ChatClient operation |
| Advisor | `spring.ai.advisor` | Advisor span; may include nested advisor duration |
| ChatModel | `gen_ai.client.operation` | Model operation with provider/model attributes |
| Token usage | `gen_ai.client.token.usage` | Token attributes on model observation if provider returns usage |
| VectorStore | `db.vector.client.operation` | Vector query/add/upsert/delete operation |
| Tool calling | `spring.ai.tool` observation | Tool execution span when a tool actually runs |
| HTTP client | `http.client.requests` or provider-specific observation | HTTP span to AI gateway/provider when client is instrumented |

The metric names below are common Prometheus exposition names in Spring AI stable 1.x documentation. Spring AI versions, Micrometer naming conventions, and registries can alter names or tag sets; some snapshot docs already show different `ChatClient` naming. Verify directly on your app's `/actuator/prometheus` endpoint and follow docs for your pinned release.

| Prometheus Metric | Type | Used to Verify |
|---|---|---|
| `http_server_requests_seconds_count` | Counter from Timer | Completed HTTP requests |
| `gen_ai_chat_client_operation_seconds_count` | Counter from Timer | Completed ChatClient calls/streams |
| `gen_ai_client_operation_seconds_count` | Counter from Timer | ChatModel/EmbeddingModel operations |
| `gen_ai_client_token_usage_total` | Counter | Token usage, broken down by token type |
| `db_vector_client_operation_seconds_count` | Counter from Timer | Completed VectorStore operations |

A Timer typically exports as `_seconds_count`, `_seconds_sum`, `_seconds_max`, and possibly `_active_count`. Usage counters may carry a `_total` suffix. Never infer p95 from `_seconds_max`; computing histogram quantiles requires bucket series and matching histogram configuration.

### Metrics and Spans Do Not Have a One-to-One Relationship

- One HTTP request can trigger multiple model calls via advisors, retries, or tool loops.
- One `ChatClient` call can encompass multiple advisors and multiple model calls.
- One vector query can precede one or more model calls.
- Token usage appears only when the provider/client supplies usage metadata.
- A trace can be dropped by sampling while metrics still increment.
- An incrementing metric count does not guarantee the trace was exported successfully.

Therefore, smoke tests should assert **the right signal types and directional increases**, without hardcoding that every counter increments by exactly one.

## 4. Preparing Dependencies and Configuration for Local Development

The example below uses Spring Boot 3.5, Actuator, the Prometheus registry, and the Micrometer Tracing OpenTelemetry bridge. Use the Spring Boot BOM to manage compatible versions. For Spring AI lines, pair Spring Boot 3.5 with Spring AI 1.1.x; Spring AI 2.x pairs with Spring Boot 4.x. Never mix dependencies just because APIs look similar.

Gradle:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
    implementation 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
~~~

Example `application-local.yml`:

~~~yaml
spring:
  application:
    name: spring-ai-quality-service
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
    tools:
      observations:
        include-content: false
    vectorstore:
      observations:
        log-query-response: false

management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
  metrics:
    tags:
      application: spring-ai-quality-service
      environment: local
~~~

A sampling probability of `1.0` makes local trace verification straightforward. Never use this default in production without calculating span volume, sensitive data exposure, and cost. Properties for logging prompt/completion/tool/vector content must be verified against your running Spring AI version; keep them disabled by default when testing with potentially sensitive data.

If using Spring Boot 4.x, starter dependencies and OpenTelemetry property namespaces differ from Boot 3.5. Do not copy the config above verbatim to Boot 4.x; use the exact property metadata of your deployed version. This lesson focuses on the verification workflow rather than replacing version-specific configuration guides from earlier lessons.

## 5. Identify Which Components the Request Will Traverse Beforehand

Before running, write a brief expected path. For example:

~~~text
POST /api/answers
  -> ChatClient.call()
  -> QuestionAnswerAdvisor (RAG)
  -> VectorStore.query()
  -> ChatModel.call()
  -> optional Tool execution
  -> optional follow-up ChatModel.call()
  -> HTTP response
~~~

If the endpoint does not use `QuestionAnswerAdvisor`, do not expect a `VectorStore` query. If the model chooses not to call a tool, do not expect a tool execution span. If the provider omits token usage, a missing token counter may reflect a usage-metadata limitation rather than a broken trace exporter.

Record the test conditions:

| Condition | Example |
|---|---|
| Endpoint | `POST /api/answers` |
| Operation | `ChatClient` `call()` |
| RAG | Yes/no; which vector store |
| Tool | Yes/no; which tools permitted |
| Model provider | Provider name and model config |
| Streaming | `false` for the initial request to reduce variables |
| Sampling | 100% locally |
| Trace backend | Collector receiving OTLP, Tempo/Jaeger storing traces |
| Dataset/fixture | One synthetic case with expected evidence |

Start with a non-streaming, non-retrying, tool-free request if your initial goal is verifying `ChatClient`/`ChatModel`. Once the baseline passes, add RAG and then tool calling so each step introduces only one new observation group at a time.

## 6. Sample Endpoint to Trigger a ChatClient Operation

If the app lacks a test endpoint, the minimal snippet below illustrates exposing a `ChatClient` call. It triggers only a model operation; to test RAG or tools, invoke an existing endpoint configured with the corresponding advisor/tools.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api")
class AnswerController {

    private final ChatClient chatClient;

    AnswerController(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @PostMapping("/answers")
    AnswerResponse answer(@RequestBody AskRequest request) {
        String content = chatClient.prompt()
                .user(request.question())
                .call()
                .content();
        return new AnswerResponse(content);
    }

    record AskRequest(String question) {}
    record AnswerResponse(String answer) {}
}
~~~

Spring AI automatically instruments `ChatClient` and `ChatModel` in versions with observability support. Do not create duplicate meters under the same names to force metrics to appear. If you need to track a custom business step not instrumented by the framework, create a custom `Observation` with app-managed names and low-cardinality tags.

## 7. Enabling RAG and Tools in a Verifiable Way

To verify the vector store, the request must actually travel through an instrumented RAG configuration. A typical RAG flow:

1. Endpoint receives the question.
2. Advisor or retrieval service constructs a search query.
3. `VectorStore` executes the query.
4. Context is injected into the model prompt.
5. `ChatModel` generates an answer grounded in that context.

To verify tool calling:

1. Request/fixture gives the model reason to invoke the declared tool.
2. Model returns a tool call.
3. Spring AI executes the tool.
4. Tool returns a result.
5. Model may be invoked again to produce the final response.

**Never invoke write tools or mutate real data in smoke tests.** Use mock services, sandboxes, or read-only fixtures. To verify a tool span, confirm the tool actually executed rather than merely being registered in the tool list.

If vector store or tool spans are missing:

- Check whether the request actually entered the advisor/tool path.
- Check whether your component/provider version supports observability.
- Check whether observation/tracing registries are wired.
- Check trace sampling and exporter settings.
- If it is a custom business step, add an appropriate custom `Observation` rather than fabricating metrics.

## 8. Generating a Trace ID That Can Be Looked Up

When the app uses W3C Trace Context, a client can send `traceparent` to produce a known trace ID in local tests. Example:

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

In this header:

- `00` is the Trace Context version.
- The 32-hex-character string is the trace ID.
- The 16-hex-character string is the parent span ID.
- `01` sets the sampled flag.

Trace IDs are strictly for correlation and lookup—**not credentials or proof of authorization**. Use fixed values only in local tests; production clients must generate valid trace context via their standard instrumentation.

If the system uses another propagation format or a gateway strips the header, a new trace ID may be generated. In that case, search by service name and time window, then confirm the request's root span.

## 9. Sending a Sample Request

Use a synthetic question matching the fixture knowledge base. Never include real customer names, real order IDs, or personal data in test requests.

PowerShell example:

~~~powershell
$headers = @{
  traceparent = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
}
$body = @{
  question = "Summarize the return conditions for unused products."
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://localhost:8080/api/answers" -Headers $headers -ContentType "application/json" -Body $body
~~~

curl example:

~~~bash
curl -i -X POST http://localhost:8080/api/answers \
  -H 'Content-Type: application/json' \
  -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  --data '{"question":"Summarize the return conditions for unused products."}'
~~~

Record the timestamp, HTTP status, sent trace ID, and response. The response body does not need to be copied into metrics or span attributes. If output must be saved for evaluation scoring, store it in a permissioned result store.

## 10. Checking Actuator Before and After the Request

Before the request, capture a baseline. After the request, wait at least one Prometheus scrape interval and take a second snapshot.

Local endpoints:

~~~text
GET http://localhost:8080/actuator/health
GET http://localhost:8080/actuator/metrics
GET http://localhost:8080/actuator/prometheus
~~~

PowerShell:

~~~powershell
(Invoke-WebRequest "http://localhost:8080/actuator/prometheus").Content |
  Select-String "http_server_requests|gen_ai_|db_vector"
~~~

Linux/macOS:

~~~bash
curl -s http://localhost:8080/actuator/prometheus \
  | grep -E 'http_server_requests|gen_ai_|db_vector'
~~~

If `/actuator/prometheus` returns 404, check the Prometheus registry dependency and exposure config. If it returns 401/403, authenticate with the identity provisioned for smoke tests. Never open all of Actuator just to pass this step.

### Before/After Snapshots Matter More Than Absolute Values

If the application has already processed prior traffic, absolute counter values cannot tell whether your latest request recorded meters. Compare:

`delta = counter_after - counter_before`

For a normal `ChatClient` call, expect `gen_ai_chat_client_operation_seconds_count` to increase. `ChatModel` operation count typically increases by at least one; if tool loops/retries issue multiple model calls, the increase can exceed one.

## 11. Metrics Expected After the Request

The names below represent common Prometheus exposition forms from Spring AI/Spring Boot. Verify exact names on your running version before writing alerts or automated tests.

| Metric | Expected After Request | Condition |
|---|---|---|
| `http_server_requests_seconds_count` | Increases | Endpoint is instrumented by Spring MVC/WebFlux |
| `gen_ai_chat_client_operation_seconds_count` | Increases | `ChatClient` `call()`/`stream()` actually executed |
| `gen_ai_client_operation_seconds_count` | Increases | `ChatModel` operation actually executed |
| `gen_ai_client_token_usage_total` | May increase | Provider/client returns usage metadata |
| `db_vector_client_operation_seconds_count` | Increases | Request executed a `VectorStore` operation |
| JVM/process meters | Already present and updating with runtime | Actuator/Micrometer auto-configuration |

Token usage counters typically carry a `gen_ai_token_type` label distinguishing `input`, `output`, and `total`. Vector store operations typically carry tags such as `db_operation_name`, `db_system`, and `spring_ai_kind`.

### Do Not Hardcode Exact Model Call Counts

| Scenario | ChatClient Count | ChatModel Count |
|---|---:|---:|
| Simple single call | Usually +1 | Usually +1 |
| Advisor makes extra model calls | Usually +1 | May be >1 |
| Tool calling and follow-up model call | May be +1 | May be ≥2 |
| Retries | Depends where retry sits | Can scale with retry attempts |
| Streaming | One operation per stream | One operation upon stream completion |

Timer `_seconds_count` reflects completed operations. `_active_count` gauges may return to `0` by the time a scrape runs after the request ends; do not require `_active_count > 0` in post-request smoke assertions.

## 12. Checking Metrics with PromQL

First confirm Prometheus scraped the target:

~~~promql
up{job="spring-ai"}
~~~

A value of `1` confirms a successful scrape at that point. Next query the counters:

~~~promql
gen_ai_chat_client_operation_seconds_count
~~~

~~~promql
gen_ai_client_operation_seconds_count
~~~

~~~promql
gen_ai_client_token_usage_total
~~~

~~~promql
db_vector_client_operation_seconds_count
~~~

To observe changes over time once enough samples exist:

~~~promql
increase(gen_ai_chat_client_operation_seconds_count[10m])
~~~

~~~promql
increase(gen_ai_client_operation_seconds_count[10m])
~~~

`increase()` needs sufficient samples inside the time window. Right after the first scrape or with only one sample, results can be empty or unstable. For single-request smoke tests, before/after Actuator snapshots are often easier to verify.

### p95 Is Not a Default Smoke-Test Assertion

Timer `_seconds_sum` and `_seconds_count` allow computing average duration:

~~~promql
sum(rate(gen_ai_client_operation_seconds_sum[5m]))
/
sum(rate(gen_ai_client_operation_seconds_count[5m]))
~~~

Computing p95 requires exported histogram buckets. Example query if `_bucket` exists:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(gen_ai_client_operation_seconds_bucket[5m])
  )
)
~~~

If `_bucket` is absent, never assume histograms are active merely because `_seconds_sum` and `_seconds_count` appear. Enable histogram settings on the target meter, check cardinality, and verify `_bucket` series before putting p95 on dashboards.

## 13. Verifying Traces in the Collector and Backend

After the request completes, verify each hop:

1. The app has a compatible tracing bridge and exporter.
2. The sampler keeps the trace (local tests can use probability `1.0`).
3. The exporter sends OTLP over the right protocol, endpoint, and path.
4. The Collector receiver ingests the spans.
5. The Collector traces pipeline has active processors/exporters.
6. The trace backend receives and stores the trace.
7. The query API finds the trace by trace ID or service/time.

If using the Collector debug exporter locally, Collector logs can show the receiver ingested spans. However, that does not prove Tempo/Jaeger persisted the trace. The final step must still query the backend.

### Reference Trace Tree

For a `ChatClient` request with RAG and a tool, a trace might look like:

~~~text
HTTP POST /api/answers
  └── spring.ai.chat.client
      ├── spring.ai.advisor (RAG advisor)
      │   └── db.vector.client.operation (query)
      ├── gen_ai.client.operation (ChatModel)
      ├── spring.ai.tool (if the model calls a tool)
      └── gen_ai.client.operation (follow-up model, if any)
~~~

Displayed span names may vary by version/provider. Verify semantics and parent/child relationships rather than brittle exact-string matches.

### Matching the Trace ID

If W3C `traceparent` was sent and propagation is enabled, look up the known trace ID in Tempo/Jaeger. If the backend does not support direct trace ID lookup or if a new ID was generated, search for service `spring-ai-quality-service` around the request timestamp and open the matching trace.

Inside the trace, verify:

- Root span represents the HTTP request.
- `ChatClient` operation exists.
- Model operation includes duration and appropriate model/provider metadata.
- `VectorStore` query exists when RAG ran.
- Tool span exists when a tool actually executed.
- Spans share the same trace ID with sensible parent/child nesting.
- Span status/error attributes reflect actual errors.

Do not expect every span to have equal duration. Parent spans encompass child spans; never sum nested span durations to infer end-to-end latency.

## 14. Verifying Token Usage and Cost

Token usage is not always present. Its data source is typically usage metadata returned by the model provider. To verify:

1. Run a request with a provider/model supporting usage reporting.
2. Check model spans for `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, or `gen_ai.usage.total_tokens` when provided.
3. Check `gen_ai_client_token_usage_total` and the `gen_ai_token_type` label.
4. Cross-check token usage against provider response metadata if available.
5. Compute cost using a rate card matching the exact model, timestamp, and token categories.

If usage is missing:

- Check whether the provider returns usage in its response.
- Check whether streaming mode requires explicitly enabling usage reporting.
- Check whether the adapter/version maps usage metadata into Spring AI.
- Record `null`/`unavailable` in test results; never estimate tokens from character counts and pass that off as measured usage.

**Cost does not appear automatically just because traces exist.** Traces may carry usage attributes; calculating money requires a valid pricing source and rules for input/output/cached tokens.

## 15. Verifying RAG: VectorStore Metrics and Spans

A request is only verified for RAG when evidence shows it actually queried `VectorStore` and injected context into processing.

| Evidence | Where to Check |
|---|---|
| `VectorStore` query counter incremented | Actuator/Prometheus |
| Query operation and DB/provider tags | Metric labels |
| `VectorStore` span present in trace | Tempo/Jaeger |
| Valid chunk count and source IDs | Evaluation runner/result store or filtered trace metadata |
| Answer grounded in sources | Evaluator comparing against references/rubric |

Never enable exporting full query text or retrieved document payloads just to prove retrieval ran. Spring AI disables exporting vector query response content by default because it may be sensitive; preserve safe defaults and verify via minimal metadata.

### A Rising Metric Does Not Prove Good Relevance

A successful `VectorStore` query only proves the operation ran. Evaluate relevance/recall/grounding with a labeled dataset or evidence references. If the metric rises while factual correctness drops, the retriever may fetch wrong documents, the prompt may ignore context, or the model may extrapolate beyond evidence.

## 16. Verifying Tool Calling

Tool observations are recorded when tools execute during interaction with a chat model. To verify:

1. Create a fixture that gives the model reason to invoke the target tool.
2. Confirm the tool was called and returned a result.
3. Verify the trace contains a tool span.
4. If the flow triggers a follow-up model call, verify the additional model operation.
5. Compare tool arguments/results against fixtures in the evaluator without exporting raw payloads to telemetry.

Tool arguments and outputs can contain sensitive information; Spring AI does not export that content by default. Never enable `spring.ai.tools.observations.include-content` for smoke tests in environments with real data.

**A missing tool span is not necessarily a bug** if the model chose to answer directly. Conversely, seeing a tool span does not prove the tool returned accurate data or that the action was authorized; verify tool events/state and hard gates.

## 17. Automated Smoke Tests: Conditional Assertions

A good smoke test asserts mandatory invariants without assuming every provider always executes the exact same number of model calls.

### Assertion Matrix

| Assertion | Mandatory? | Notes |
|---|---|---|
| Valid HTTP response | Yes | Verify status and schema |
| HTTP server metric count increased | Yes, if HTTP instrumentation enabled | Compare baseline vs. after |
| `ChatClient` operation count increased | Yes, when endpoint uses `ChatClient` | `call()`/`stream()` completed |
| `ChatModel` operation count increased | Yes, when model is invoked | May exceed 1 |
| Trace queryable in backend | Yes, if tracing/export/backend configured | Sampling must retain trace |
| `VectorStore` query metric/span | Only when request goes through RAG | Not applicable to direct model calls |
| Tool span | Only when a tool actually runs | Do not force tool calls in every test |
| Token usage metric | Conditional | Depends on provider usage metadata |
| p95 histogram | Conditional | Only if histogram buckets are enabled |

### Test Pseudocode

~~~java
// Pseudocode: replace endpoint, DTO, and meter names to match the actual application.
long httpBefore = readCounter("http.server.requests");
long chatClientBefore = readCounter("gen_ai.chat.client.operation");
long modelBefore = readCounter("gen_ai.client.operation");

Response response = postAnswerWithTraceparent(testQuestion, knownTraceparent);
assertThat(response.status()).isEqualTo(200);

awaitMetricsScrape();

long httpAfter = readCounter("http.server.requests");
long chatClientAfter = readCounter("gen_ai.chat.client.operation");
long modelAfter = readCounter("gen_ai.client.operation");

assertThat(httpAfter).isGreaterThan(httpBefore);
assertThat(chatClientAfter).isGreaterThan(chatClientBefore);
assertThat(modelAfter).isGreaterThan(modelBefore);
assertTraceExists(knownTraceId);
~~~

This is illustrative pseudocode, not a compilable test class as written. `readCounter` can read via the Actuator Metrics API, Prometheus exposition, or backend queries. When using Prometheus scraping, wait long enough for a scrape interval before asserting.

### Do Not Test Counters via `rate()` Immediately After One Request

`rate()` and `increase()` require enough samples within the time window. A test running right after startup may lack two samples to compute a rate. For single-request smoke tests, use before/after meter snapshots or query raw counters after scraping.

## 18. Negative Controls: Proving Each Pipeline Is Independent

Beyond the happy path, include a few negative controls in local/staging:

| Experiment | Expected Result |
|---|---|
| Disable trace sampling for one isolated test | Metrics still increment; trace may not be stored |
| Temporarily stop Collector | App keeps serving as designed; exporter logs errors/drops/queueing |
| Misconfigure OTLP endpoint | Metrics remain intact; traces do not reach backend |
| Prometheus scrape target DOWN | Trace pipeline can still keep working |
| Request without RAG | Expect no vector query meters/spans |
| Request without tool call | Expect no tool span |
| Provider omits usage | Token metric may be absent |

When testing parent-based sampling, note that an incoming `traceparent` with the sampled flag set can influence child sampling decisions. To test root probability, send requests without parent context or configure flags to match your test objective.

Negative controls confirm that metrics and traces are independent pipelines and prevent teams from misreading an empty dashboard as "the model isn't running."

## 19. Reasons Why Metrics or Traces Fail to Appear

| Symptom | Common Cause | Next Check |
|---|---|---|
| Actuator shows `jvm.*` but no HTTP metrics | No requests run yet or web instrumentation disabled | Call endpoint; check Spring MVC/WebFlux and meter registry |
| HTTP metrics exist, `ChatClient` metric does not increment | Endpoint skips `ChatClient` or call did not finish | Verify code path and operation |
| `ChatClient` metric exists, `ChatModel` metric missing | `ChatClient` bypassed model, mock/stub bypassed instrumentation, or early error | Inspect actual model call |
| Model metric exists, token usage missing | Provider omits usage or adapter doesn't map it | Inspect response usage metadata |
| No vector metrics | Request skipped `VectorStore` or version lacks instrumentation | Check advisor/retriever path |
| No tool span | Model didn't invoke tool or tool instrumentation disabled | Inspect tool events |
| Metrics exist, traces missing | Missing tracing bridge/exporter, dropped by sampling, or export failure | Check sampler → exporter → Collector |
| Collector receives spans, backend finds none | Exporter/pipeline/storage/query error | Check collector exporter and trace backend |
| Trace has root span, missing child spans | Instrumentation gaps or broken context propagation | Check advisors/clients/async propagation |
| Trace ID differs from test ID | Gateway stripped `traceparent` or propagation format mismatch | Inspect headers and propagators |
| Prometheus target DOWN | Wrong host/port/path/auth/TLS | Test from Prometheus's network |
| Counter does not increment immediately | Scrape hasn't run yet or timer not finished | Wait for scrape; take snapshot after response |
| p95 query returns empty | Missing histogram buckets or too few samples | Check `_bucket` series and histogram config |

## 20. Reading a Request Trace and Pinpointing Slow Steps

Once you locate the trace:

1. Start at the root HTTP server span to see total request duration.
2. Locate the `ChatClient` span to inspect orchestration time.
3. Inspect advisor/RAG and `VectorStore` query spans.
4. Inspect model operation spans and downstream provider HTTP client spans if present.
5. Inspect tool spans and external service call durations if a tool executed.
6. Compare start/end timestamps and parent/child nesting to identify what consumed the bulk of time.

Example:

| Operation | Hypothetical Duration | Hypothesis to Verify |
|---|---:|---|
| HTTP request | 2.8 s | Total user wait time |
| RAG advisor | 0.35 s | Includes retrieval and internal advisor work |
| `VectorStore` query | 0.22 s | Likely main portion of retrieval |
| `ChatModel` call 1 | 1.1 s | Model generates tool call or intermediate reply |
| Tool call | 0.65 s | Calls business service |
| `ChatModel` call 2 | 0.55 s | Model synthesizes tool result |

These figures are illustrative only. Nested spans overlap in time; never sum durations across every row to compute total request duration. Use the waterfall view and parent-child relationships for analysis.

### Provider and Streaming Nuances

Whether a provider HTTP span nests under the model span can depend on the SDK and streaming implementation. Current Spring AI documentation notes differences in OpenAI streaming compared with synchronous calls and Anthropic streaming. If a trace lacks parent/child nesting on a specific provider path, check SDK/version limitations before concluding all instrumentation is broken.

## 21. Linking Traces with Evaluation Results

Technical smoke tests confirm telemetry is produced. Quality assessment still belongs to the evaluator.

Example result record:

~~~yaml
evaluationResult:
  runId: telemetry-smoke-local-001
  caseId: rag-policy-return-001
  attemptId: 1
  datasetVersion: "1.0.0"
  rubricVersion: "rubric-v1"
  candidate:
    promptVersion: prompt-smoke
    modelConfigVersion: model-local
    retrievalIndexVersion: policy-fixture-v1
  quality:
    relevance: 1.0
    factualCorrectness: 1.0
    passed: true
  observability:
    traceId: "4bf92f3577b34da6a3ce929d0e0e4736"
    httpStatus: 200
    latencyMs: 2800
    inputTokens: null
    outputTokens: null
    estimatedCost: null
~~~

This is an illustrative schema, not a default Spring AI output. Token/cost fields are `null` because usage and pricing sources were not specified. Never use unique per-request trace IDs, run IDs, or case IDs as Prometheus labels; store that relationship in an access-controlled result store.

When a trace is dropped by sampling, the result record must still persist. When the trace is stored, `traceId` lets the evaluator or operator open the exact request to inspect retrieval/model/tool paths.

## 22. Protecting Data During Telemetry Verification

A smoke-test request can inadvertently generate traces containing prompts, completions, vector queries, retrieved documents, tool arguments, or results. These payloads are often large and may contain PII or internal information.

Principles:

- Use synthetic fixtures and mock data.
- Keep prompt/completion logging off by default.
- Never enable tool content or vector response export merely to verify span existence.
- Never record `Authorization`, `Cookie`, API keys, or secrets in spans/logs.
- Retain only model/provider, operation, duration, and low-sensitivity diagnostic metadata.
- Use low-cardinality tags for metrics; never raw questions, user IDs, or unique case IDs.
- Restrict trace backend access and enforce retention.
- Purge test data per environment policy if raw content is captured unexpectedly.

**Having traces does not grant permission to store full request contents.** Verifying metrics/traces should rely on span existence and structure rather than exporting full payloads.

## 23. Practical Exercise: Verifying a RAG Flow with a Tool

An application answers return-policy questions using RAG and has a read-only order-status tool. Execute:

1. Pin the Spring Boot/Spring AI versions; document provider, model, vector store, and tool fixtures.
2. Enable Actuator metrics, Prometheus registry, and the matching tracing exporter.
3. Set sampling to 100% locally with a queryable Collector and trace backend.
4. Capture baseline snapshots for `http.server.requests`, `gen_ai.chat.client.operation`, `gen_ai.client.operation`, and `db.vector.client.operation`.
5. Send a request with a known `traceparent` and a fixture containing valid evidence.
6. Capture post-request metrics; confirm HTTP, `ChatClient`, `ChatModel`, and `VectorStore` counters increased.
7. Look up the trace by trace ID; verify root, advisor, vector query, and model spans.
8. Send a second case requiring a read-only tool call; verify the tool span and tool event.
9. Compare token usage in metrics/spans against provider usage metadata if available.
10. Score the answer using relevance/factual correctness and references; never use trace presence as a quality score.
11. Disable tracing in an isolated test and confirm metrics/evaluation still record.
12. Stop the Collector or misconfigure its endpoint locally; verify the exporter reports errors without hanging the app indefinitely.
13. Confirm traces contain no raw prompts, retrieved documents, tool payloads, or unauthorized credentials.
14. Save a report capturing versions, config, expected path, metric deltas, trace ID, quality scores, and unmeasured signals.

### Self-Check Questions

**Question 1:** A `ChatClient` request invokes a tool twice and the model three times. Must the model operation metric increment by exactly one?

**No.** Each completed model operation can record a timer observation; total increments depend on tool loops, advisors, and retries.

**Question 2:** `gen_ai_client_operation_seconds_count` exists, yet `gen_ai_client_token_usage_total` is missing. Can we conclude tracing is broken?

**No.** Operation timers and token usage are separate signals; the provider may not emit usage metadata.

**Question 3:** The Prometheus target is `UP`, yet the trace backend is empty. Where should you look?

**The separate tracing pipeline:** sampler, bridge, exporter, Collector receiver/exporter, and trace storage/query.

**Question 4:** A request does not use `VectorStore`, and `db_vector_client_operation_seconds_count` is absent. Is that an error?

**No.** Without a vector operation, no vector metric should increment.

**Question 5:** A trace shows a model span, yet factual correctness is scored 0. What does that tell us?

The trace proves the model operation ran; the evaluator separately determines whether the output aligns with evidence/references.

## 24. Acceptance Checklist for a Sample Request

- [ ] Documented the expected request path: HTTP → `ChatClient` → model, plus RAG/tool steps if used.
- [ ] Actuator, Prometheus registry, and tracing bridge/exporter dependencies match the project versions.
- [ ] Actuator exposes only required metrics endpoints and enforces access control.
- [ ] Trace sampling is sufficient for local smoke tests.
- [ ] OTLP exporter targets the right Collector receiver, protocol, path, and port.
- [ ] Collector traces pipeline is enabled and exports to the backend.
- [ ] Prometheus scrape target is `UP` and `/actuator/prometheus` is readable.
- [ ] HTTP server metric increments after the request.
- [ ] `ChatClient` metric increments when `call()`/`stream()` finishes.
- [ ] `ChatModel` metric increments; call count is not hardcoded to equal one.
- [ ] Token usage comes from provider metadata; if absent, marked unavailable.
- [ ] `VectorStore` metrics/spans are expected only when the request actually queries the vector store.
- [ ] Tool spans are expected only when a tool actually runs.
- [ ] Trace is findable by trace ID or service/time with sensible span relationships.
- [ ] `rate()`/`increase()` are not relied on before enough scrape samples exist.
- [ ] `_seconds_max` is not mistaken for p95, nor are histogram buckets assumed present automatically.
- [ ] Evaluation results persist independently of trace sampling.
- [ ] PII, prompts, completions, raw retrieval/tool contents, and secrets are excluded from telemetry beyond approved scope.
- [ ] Negative controls executed for sampling/export/scrape with documented results.
- [ ] Report records versions, config, metric deltas, trace ID, and quality scores.

### Official Documentation

- Spring AI Observability: https://docs.spring.io/spring-ai/reference/observability/
- Spring AI version compatibility: https://github.com/spring-projects/spring-ai#readme
- Spring Boot 3.5 Metrics: https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html
- Spring Boot 3.5 Tracing: https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html
- Spring Boot 4.0 Metrics: https://docs.spring.io/spring-boot/4.0/reference/actuator/metrics.html
- Spring Framework Observability: https://docs.spring.io/spring-framework/reference/integration/observability.html

**Conclusion:** Verifying a sample request requires proving that both metrics and traces traversed their respective pipelines. Metric counters/timers confirm operations ran and measure duration; traces expose linked execution steps within a request; the evaluator determines whether answers and tool behavior are right or wrong. By checking baseline/delta measurements, execution conditions, and lookable trace IDs, teams catch instrumentation, sampling, or export gaps before relying on telemetry to diagnose Spring AI regressions.
