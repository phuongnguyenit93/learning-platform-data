# Tracing a Request Across Model Calls and Tool Executions

A single request to an assistant can trigger multiple activities before the user sees an answer. The application sends a question to the model, the model requests order and shipping lookups, `ToolCallingManager` executes two `ToolCallback`s, and then the model receives the results to synthesize an answer. If the answer is slow or wrong, looking only at the HTTP endpoint's processing time will not reveal which part caused the issue.

Spring AI 2.x integrates with **Micrometer Observation** in the Spring ecosystem to record metrics, traces, and correlate logs with traces. In **SPRING_AI_TOOL_CALLING**, the model only generates tool calls; the application is responsible for executing callbacks, checking permissions, handling errors, and orchestrating subsequent turns. For full observability, you need to measure the **overall request**, **each model call**, **each tool execution**, and **the business steps inside the callback**.

This lesson uses the Spring AI **2.1.0** API as a baseline. We will trace a request from entering `ChatClient` to the final result, distinguish trace/span/metric/log, propagate correlation IDs across layers, configure Micrometer/OpenTelemetry, observe the `ToolCallingAdvisor` loop, handle streaming, measure tokens, and protect sensitive information in telemetry.

After this lesson, you will be able to:

- Map out the path of a request through `ChatClient`, advisors, `ChatModel`, `ToolCallingManager`, and callbacks.
- Distinguish `traceId`, `spanId`, `requestId`, `conversationId`, and `toolCallId`.
- Read the `spring.ai.chat.client`, `spring.ai.advisor`, `gen_ai.client.operation`, and `spring.ai.tool` observations.
- Create workflow-level spans and pass correlation info into `ToolContext`.
- Observe individual iterations while preserving the automatic loop of `ToolCallingAdvisor`.
- Track latency, token usage, errors, retries, tool call counts, and business outcomes.
- Handle correlation in streaming, asynchronous tasks, and pause/resume flows.
- Test telemetry without calling a real model provider or exporting sensitive data.

## 1. A Single Request Can Contain Multiple Model Turns

The user asks: "Where is order ORD-104 in transit and has it been paid?". The application has two tools: `orders_get_status` and `payments_get_status`.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant H as HTTP / Application Service
    participant C as ChatClient + Advisors
    participant M as ChatModel
    participant TM as ToolCallingManager
    participant O as Order Tool
    participant P as Payment Tool

    U->>H: Question
    H->>C: prompt().call()
    C->>M: Model turn 1 + tool definitions
    M-->>C: ToolCall order-1 and payment-2
    C->>TM: executeToolCalls(...)
    TM->>O: orders_get_status
    O-->>TM: In transit
    TM->>P: payments_get_status
    P-->>TM: Paid
    TM-->>C: Tool responses with matching IDs
    C->>M: Model turn 2 + tool responses
    M-->>C: Final answer
    C-->>H: Final ChatResponse
    H-->>U: Display result
```

Logically, this is **one application request**, **two model calls**, and **two tool executions**. A single `ChatClient.call()` invocation does not mean only one request to the model provider. If a callback also calls additional HTTP services or databases, those accesses also affect total latency.

Spring AI's `DefaultToolCallingManager` processes tool calls within a batch sequentially; the model returning two calls in a single response does not automatically make callbacks run in parallel. When reading a timeline, examine sequential, nested, and parallel intervals according to actual execution rather than mechanically summing all span durations.

## 2. What Problems Do Trace, Span, Metric, and Log Solve?

| Component | Question Answered | Example |
|---|---|---|
| **Trace** | Which steps did a request go through? | Request → model 1 → tool A → tool B → model 2 |
| **Span** | How long did a step take and how does it relate to other steps? | `gen_ai.client.operation` or `spring.ai.tool` |
| **Metric** | How is the system performing across many requests? | P95 latency, total tokens, tool error count by name |
| **Log** | What detailed event occurred? | Tool A returned `NOT_FOUND`, proposal rejected |
| **Business event** | Which business action was allowed, executed, or denied? | `REFUND_APPROVED`, `PERMISSION_DENIED` |

Traces are suited for investigating **one** specific request. Metrics are suited for trends and alerting across **thousands** of requests. Logs contain explanatory context; business audits contain events requiring traceability for business compliance. Do not treat traces or DEBUG logs as a durable, tamper-evident audit system.

## 3. Distinguishing Correlation Identifiers

Different IDs have different scopes:

| ID | Scope | Created By | Where Should It Be Used? |
|---|---|---|---|
| `traceId` | One distributed execution path | Tracing system | Trace backend, log correlation |
| `spanId` | One step within a trace | Tracing instrumentation | Spans and parent/child relationships |
| `requestId` | One user request submission | Application or API gateway | Logs, request status, user support |
| `conversationId` | Multiple turns within the same conversation | Application/session memory | History lookup, linking multiple requests over time |
| `workflowId` | A process that can pause/resume or span multiple steps | Business application | Checkpoints, audit, cross-request orchestration |
| `toolCallId` | One tool request emitted by the model | Model/provider | Pairing `AssistantMessage.ToolCall` and tool response |

A single `conversationId` can contain many `requestId`s and **many traces**. A tool call may belong to a specific iteration, but `toolCallId` is not a `traceId`. Never use a model-generated ID as a substitute for caller identity or proof of access permission.

For sensitive tools, correlation IDs should be opaque server-generated IDs or gateway-validated identifiers. Avoid recording raw user IDs, emails, question contents, or raw tenant IDs as metric names or high-cardinality labels.

## 4. Illustrative Span Tree for a Request

When the tracing system and components are properly configured, the trace UI may display a structure like this:

```text
HTTP POST /assistant/ask                     traceId=T
└── app.ai.request                          workflow=order_status
    └── spring.ai.chat.client               single ChatClient invocation
        └── spring.ai.advisor               ToolCallingAdvisor
            ├── gen_ai.client.operation     model turn 1
            ├── spring.ai.tool              orders_get_status, id=order-1
            │   └── HTTP / DB               order service access
            ├── spring.ai.tool              payments_get_status, id=payment-2
            │   └── HTTP / DB               payment service access
            └── gen_ai.client.operation     model turn 2
```

This is a **conceptual diagram**, not a guarantee of the exact span count or parent ordering for every adapter. Advisors create nested spans, a tool may call other services, and streaming/SDKs may switch threads, altering the trace structure. Verify the actual structure using your application's tracing backend.

A 3-second request cannot be explained by adding up all span durations: parent spans usually include the duration of their child spans. To pinpoint bottlenecks, look at the timeline/waterfall and each operation's self-time.

## 5. Standard Spring AI 2.1.0 Observations

Spring AI provides the following core observations:

| Observation | When | Information to Inspect |
|---|---|---|
| `spring.ai.chat.client` | Every `ChatClient.call()` or `stream()` call | Total duration of the client and advisor chain |
| `spring.ai.advisor` | When each advisor runs | Advisor name/order, duration including inner advisors |
| `gen_ai.client.operation` | Every `ChatModel.call()` or `stream()` call | Provider, model, usage, finish reason, and latency |
| `spring.ai.tool` | When a callback executes during tool calling | Tool name, tool call ID, duration, and trace context |

Some specific attributes from the default conventions:

| Span/Metric | Key | Meaning |
|---|---|---|
| ChatClient | `spring.ai.chat.client.stream` | Whether streaming is used |
| ChatClient | `spring.ai.chat.client.conversation.id` | Conversation ID if memory is used and provided |
| ChatClient | `spring.ai.chat.client.tool.names` | Names of tools provided to the client |
| Advisor | `spring.ai.advisor.name` | Advisor name |
| ChatModel | `gen_ai.system` | Model provider |
| ChatModel | `gen_ai.request.model` | Requested model |
| ChatModel | `gen_ai.response.finish_reasons` | Reason the model finished each generation |
| ChatModel | `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` | Tokens of the model exchange |
| Tool | `spring.ai.tool.definition.name` | Callback name |
| Tool | `spring.ai.tool.call.id` | Tool call ID returned by the model |

By convention, **low-cardinality** attributes can appear in metrics and traces; **high-cardinality** attributes are reserved for traces. `spring.ai.tool.call.id`, `conversationId`, `requestId`, raw arguments, or individual resource identifiers should not become tags on a time series with an unbounded number of combinations.

## 6. Configuring Micrometer, Actuator, and Tracing

Spring AI uses Spring's observability infrastructure. You need Actuator, a registry or exporter, a tracing bridge, and a backend to actually view the data. With Spring Boot **4.x**, Gradle can use the corresponding dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springframework.boot:spring-boot-starter-opentelemetry'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

This is an example for a Spring Boot 4.x environment; if the application uses a different Boot version, choose the starter/bridge matching that version. You must configure an OTLP endpoint/backend such as Tempo, Jaeger, or OpenTelemetry Collector. Having the dependencies alone does not guarantee traces are successfully exported.

Example `application.yml` in a demo environment:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0  # 100% for testing environments only
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus

spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
        include-error-logging: false
    tools:
      observations:
        include-content: false
```

In production, reduce sampling according to traffic volume and investigation needs. Only expose Actuator endpoints to appropriate networks/identities and configure exporters according to infrastructure policies. Spring Boot supports `management.tracing.sampling.probability`; a trace may not appear in the backend when sampling is below 100%, but metrics should still be used to evaluate overall trends.

## 7. Telemetry Keys That Should Not Contain Sensitive Content

Spring AI **does not export prompts/completions and tool arguments/results by default** because the content may contain personal data or secrets. These settings default to `false`:

| Property | What Does Enabling It Do? |
|---|---|
| `spring.ai.chat.client.observations.log-prompt` | Logs the ChatClient prompt |
| `spring.ai.chat.client.observations.log-completion` | Logs the ChatClient completion |
| `spring.ai.chat.observations.log-prompt` | Logs the ChatModel prompt |
| `spring.ai.chat.observations.log-completion` | Logs the ChatModel completion |
| `spring.ai.chat.observations.include-error-logging` | Includes model error log content |
| `spring.ai.tools.observations.include-content` | Includes tool arguments and results in observations |

Do not enable these flags broadly in production for quick debugging. If you must diagnose an authorized case, use an isolated environment, synthetic data or source-level redaction, limited sampling, and short retention. Never log raw `ToolContext`, `Authorization` headers, cookies, RAG content, payment details, or user questions by default.

## 8. Creating a Business Span Around `ChatClient`

An application span helps answer which workflow a request belongs to and what the total processing time is (including logic outside Spring AI). Use Micrometer's `ObservationRegistry`:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class OrderAssistant {

    private final ChatClient chatClient;
    private final OrderReadTools orderReadTools;
    private final ObservationRegistry observationRegistry;

    public OrderAssistant(
            ChatClient.Builder builder,
            OrderReadTools orderReadTools,
            ObservationRegistry observationRegistry) {
        this.chatClient = builder.build();
        this.orderReadTools = orderReadTools;
        this.observationRegistry = observationRegistry;
    }

    public String answer(String question, CallerContext caller) {
        String requestKey = UUID.randomUUID().toString();

        return Observation.createNotStarted("app.ai.request", observationRegistry)
            .lowCardinalityKeyValue("workflow", "order_lookup")
            .observe(() -> chatClient.prompt()
                .user(question)
                .tools(orderReadTools)
                .toolContext(Map.of(
                    "requestKey", requestKey,
                    "caller", caller
                ))
                .call()
                .content());
    }
}
```

`app.ai.request` is a custom observation name; `workflow=order_lookup` is a low-cardinality label. `requestKey` is an application-specific ID passed down to callbacks via `ToolContext` to correlate logs/audits, **not** used as a metric label. When a request arrives over HTTP instrumented by Spring Boot, the application observation can join the active HTTP trace.

The example above uses blocking `.call()`. With `.stream()`, do not wrap a lazy `Flux` inside `Observation.observe(() -> flux)` and assume the span measures the full duration: the method may return before subscription runs. You must bind the observation lifecycle to the Flux's **subscription, completion, error, and cancellation**.

## 9. Passing Correlation IDs to Callbacks via `ToolContext`

`ToolContext` is application data passed to callbacks without being exposed to the model as tool arguments. It is suitable for passing `requestKey`, the authenticated principal, and audit metadata:

```java
@Component
public class OrderReadTools {

    private static final Logger log =
        LoggerFactory.getLogger(OrderReadTools.class);

    private final OrderService orderService;

    public OrderReadTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(
        name = "orders_get_status",
        description = "Look up order status within the scope the caller is authorized to view"
    )
    public OrderStatusView getStatus(
            @ToolParam(description = "Order ID") String orderId,
            ToolContext context) {

        String requestKey = (String) context.getContext().get("requestKey");
        CallerContext caller = (CallerContext) context.getContext().get("caller");

        // The service always re-verifies permission on the order, never trusting model arguments.
        OrderStatusView result = orderService.getVisibleStatus(orderId, caller);
        log.info("tool=orders_get_status requestKey={} outcome=SUCCESS", requestKey);
        return result;
    }
}
```

Do not let the model pass `traceId`, `tenantId`, `role`, or `requestKey` in the input schema for authorization purposes. Tracing IDs can be emitted by Micrometer Tracing; the application's `requestKey` is only an auxiliary ID for finding logs and linking to a workflow store. Read operations must still check permissions even when validly proposed by the model.

## 10. Retrieving the Trace ID for Investigation

If Micrometer Tracing is configured, you can retrieve the current trace to include in a structured log event:

```java
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;

public String currentTraceId(Tracer tracer) {
    Span span = tracer.currentSpan();
    return span == null ? "untraced" : span.context().traceId();
}
```

`currentSpan()` can be `null`, for example when there is no active trace, propagation was lost, or tests do not enable a tracer. Do not generate a fake `traceId` value and attach it to the context as if it were a valid trace. Spring Boot can automatically include trace/span IDs in log correlation when tracing is configured; check your actual log format before writing custom middleware.

A searchable ID in logs helps link steps together, but **it does not automatically create parent-child spans**. To get a real distributed trace, observation/tracing context must be properly propagated across threads and over HTTP.

## 11. Tracking Each Iteration in the Automatic Loop

`ToolCallingAdvisor` is a recursive advisor. It automatically sends tool definitions to the model, receives tool calls, invokes `ToolCallingManager`, updates conversation history, and calls the model again. Its default order is `Ordered.HIGHEST_PRECEDENCE + 300`.

Advisors placed **before** `ToolCallingAdvisor` run around the entire loop; advisors placed **after** it (with a higher order value) are invoked again on each iteration. Place an observability advisor at order `Ordered.HIGHEST_PRECEDENCE + 400` to measure each model round without disabling the automatic loop.

`spring.ai.advisor` already measures advisor duration. Add custom metrics only when you need to represent each round's outcome (`tool_calls`, `final`, `empty`, `error`) or track specialized business metrics.

## 12. Example `CallAdvisor` Measuring Each Turn

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.core.Ordered;

public final class RoundMetricsAdvisor implements CallAdvisor {

    private final MeterRegistry meters;

    public RoundMetricsAdvisor(MeterRegistry meters) {
        this.meters = meters;
    }

    @Override
    public String getName() {
        return "RoundMetricsAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        Timer.Sample sample = Timer.start(meters);
        String outcome = "error";

        try {
            ChatClientResponse response = chain.nextCall(request);
            outcome = response.chatResponse() == null
                ? "empty"
                : response.chatResponse().hasToolCalls() ? "tool_calls" : "final";
            return response;
        }
        finally {
            sample.stop(meters.timer("app.ai.round.duration", "outcome", outcome));
            meters.counter("app.ai.round.count", "outcome", outcome).increment();
        }
    }
}
```

Registration:

```java
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(new RoundMetricsAdvisor(meterRegistry))
    .build();
```

In this position, `RoundMetricsAdvisor` observes the inner chain on **each model round**. The `app.ai.round.duration` metric includes downstream advisors/models that it wraps, rather than being an isolated measurement of just the model HTTP call. To view pure model time per instrumentation, inspect the `gen_ai.client.operation` span.

The example only implements `CallAdvisor` for blocking mode. If the application uses `.stream()`, you must also implement `StreamAdvisor`; the round counter must record when an iteration **completes**, rather than incrementing once per streaming chunk.

## 13. Tracking Tool Calls Separately from Model Turns

The `spring.ai.tool` span measures tool execution. In traces, useful keys include `spring.ai.tool.definition.name` and `spring.ai.tool.call.id`; you can inspect duration and exceptions if the callback fails.

Do not use `spring.ai.tool.call.id` as a low-cardinality metric label because every turn usually generates a new ID. Use the tool name and outcome categories such as `success`, `business_rejected`, `timeout`, `permission_denied` in a bounded application metric.

For example, a callback returning `NOT_FOUND` is **a technically successful execution**, yet the business outcome is not found. If you rely solely on exceptions or HTTP status, dashboards may classify it as `success`. Measure both dimensions:

| Result | Technical Status | Business Outcome |
|---|---|---|
| Order found | `success` | `found` |
| Order does not exist | `success` | `not_found` |
| Caller lacks permission | `denied` or exception | `permission_denied` |
| External service timeout | `error` | `temporarily_unavailable` |
| User declined tool approval | Tool did not run | `approval_denied` |

When `ToolExecutionExceptionProcessor` converts a callback error into a string returned to the model, the request may still finish with a normal answer. Therefore, checking only HTTP 200 responses or `ChatClient` exceptions will miss some tool errors. Emit outcome events in the service/adapter or wherever results are processed, rather than inferring everything from the final answer.

## 14. Measuring Tokens Across Multiple Model Calls

Each model call can consume input/output tokens. Spring AI 2.1.0 uses the metric:

```text
gen_ai.client.token.usage
```

This metric measures tokens **per `ChatModel` call**. In traces, keys can include `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.total_tokens`; cached input token details may appear if provided by the provider.

For a loop with two model calls, total conversation cost cannot be inferred from the final turn. `ToolCallingAdvisor` in Spring AI 2.1.0 **accumulates token usage** across turns so the final `ChatResponse` reflects the total for the loop rather than only the last turn. Custom recursive advisors also need to accumulate usage; Spring AI provides `UsageAccumulator` for this purpose.

If orchestrating manually with `ChatModel` and `ToolCallingManager`, the application must aggregate usage across calls itself. When a provider does not return usage or streaming ends abnormally, mark the data as missing or record a clearly labeled separate estimate; never treat missing token counts as 0.

**Monetary cost** also depends on the model, time-varying pricing tables, cached input, output, and provider policies. Store the model identifier and pricing timestamp in the billing/reporting layer. Do not store raw prompts just to calculate costs if provider usage is already available.

## 15. Reading Spans by Timeline, Avoiding Double Counting

Illustrative timeline for a 3.8-second request:

| Interval | Activity | Duration |
|---|---|---:|
| 0–1.1 s | Model round 1 | 1.1 s |
| 1.1–1.5 s | `orders_get_status` | 0.4 s |
| 1.5–2.3 s | `payments_get_status` | 0.8 s |
| 2.3–3.6 s | Model round 2 | 1.3 s |
| 3.6–3.8 s | Preparing and returning HTTP response | 0.2 s |

These numbers are hypothetical for practicing waterfall reading. `spring.ai.chat.client` may enclose many of these steps, with `spring.ai.advisor` nested inside it. Do not add their durations into the total a second time.

If p95 latency increases, check:

1. Has the number of model rounds per request increased?
2. Did model round time increase, or are callbacks/backends slow?
3. Are there more retries, timeouts, or call limit hits?
4. Are tool responses too large, inflating model input tokens on the next turn?
5. Is a thread pool or HTTP connection pool saturated?

Traces only show correlation and timing; to prove root cause, cross-reference metrics, logs, and downstream indicators.

## 16. Streaming: Count Completions, Not Chunks as Requests

With `ChatClient.stream()`, a single request can emit hundreds of chunks. They are parts of the same model exchange, not hundreds of model calls.

Useful milestones for streaming:

- `request_received`: the application starts processing.
- `model_round_started`: a round begins.
- `first_token`: first text chunk received (time to first token, TTFT).
- `tool_call_complete`: the model has emitted a complete tool call.
- `tool_execution_started` and `tool_execution_finished`.
- `stream_completed`, `stream_error`, or `stream_cancelled`.

Some providers emit tool-call arguments across multiple partial `ToolCallPart`s. Only record a `tool_call_complete` event once the model adapter has assembled the full call; do not parse fragments as complete JSON or count each fragment as a tool call.

The duration of a reactive stream must be tied to subscription. Use operators such as `doOnSubscribe`, `doOnNext`, `doOnError`, and `doFinally` for the corresponding events, while keeping state scoped to a single subscription so two clients never share counters. If you need to work with the aggregated response, Spring AI provides `ChatClientMessageAggregator` to assemble chunks before inspecting tool calls or final usage.

If the user closes the SSE connection, cancellation may stop the stream. It does not prove an in-progress blocking callback was aborted or that side effects were rolled back. Record a separate `cancelled` status and let the service inspect cancellation tokens if business logic requires it.

## 17. Propagating Traces Over HTTP and Async Tasks

When callbacks call downstream services using `RestClient` or `WebClient`, use the Spring Boot auto-configured builder so trace context is propagated via the appropriate header, typically `traceparent` per W3C Trace Context.

```java
@Bean
RestClient orderServiceClient(RestClient.Builder builder) {
    return builder.baseUrl("https://orders.internal.example").build();
}
```

If you construct `RestClient`/`WebClient` directly and bypass the auto-configured builder, tracing context may not propagate automatically. For Kafka, executors, `CompletableFuture`, or Reactor, check the context propagation mechanism for your runtime, such as Micrometer Context Propagation, Reactor context, and an appropriate executor/task decorator.

Do not copy the entire MDC or `ToolContext` to another thread without inspection: you could accidentally leak an identity or token from one request into another. A callback spanning multiple systems should pass correlation and caller security context through supported mechanisms, while the receiving system must still authenticate and authorize independently.

Note in Spring AI 2.1.0: the observability documentation notes a specific limitation with OpenAI streaming — the HTTP-layer span is created but may not sit under the chat-model span because the SDK switches to `ForkJoinPool.commonPool()`. If the trace waterfall lacks parent linkage on this path, check instrumentation/SDK limitations before concluding the request did not go over HTTP.

## 18. Pause, Confirmation, and Resume Create Multiple Traces

A tool with `requiresConfirmation = true` can cause `ToolCallingAdvisor` to pause so the application can ask the user. The user may approve minutes later, hours later, or in a different request.

Do not hold a span or HTTP connection open while waiting for the user. Create separate traces instead:

```text
Trace A: proposal creation request
  app.ai.request → model → tool confirmation required → PAUSED

   (approval wait time: measured via business timestamps)

Trace B: user approval request
  approval endpoint → reauthorize → execute tool → resume model → COMPLETED
```

Store `workflowId`, `proposalId`, request IDs, and trace IDs in the workflow store/audit with proper authorization. Upon resume, you can create a span link to the previous trace if your tracing stack supports it, but do not assume Spring AI automatically links two traces across the wait interval. Also record an `approval_wait_duration` metric computed from pause and approval timestamps, rather than counting it as model latency.

The application verifies the approver and restores the paused response from the server. Good correlation aids investigation; it does not replace anti-replay, idempotency, or execution authorization.

## 19. Structured Logs for a Tool Call

A good log entry helps connect traces and business outcomes without containing verbatim arguments:

```json
{
  "event": "tool.execution.finished",
  "requestKey": "req-7e6d",
  "toolName": "orders_get_status",
  "outcome": "not_found",
  "durationMs": 143,
  "retryCount": 0,
  "errorCode": null
}
```

`requestKey` in this example is shortened for illustration; in practice use a server-generated opaque ID. If the log backend already attaches `traceId` and `spanId`, you do not need to log those two IDs manually in every message. `toolCallId` may be recorded in traces or controlled audits, but should not be used as a metric tag.

Suggested standardized business events:

| Event | When Emitted | Safe Fields to Retain |
|---|---|---|
| `ai.request.started` | Request received | requestKey, workflow type, timestamp |
| `ai.model.round.finished` | A round completes | model, iteration index, finish reason, usage if available |
| `tool.execution.finished` | Callback completes | tool name, outcome code, duration |
| `tool.execution.rejected` | Authorization denied | tool name, reason code, policy version |
| `ai.request.paused` | Waiting for confirmation | workflowId reference in audit store, reason |
| `ai.request.finished` | Result or error returned | duration, outcome, round count, total usage |

Ensure logs and metrics do not disclose questions, profile data, secrets, or tool outputs. Audit events may require storing more fields than operational logs, but must have separate access control and retention.

## 20. Which Metrics Should a Dashboard Start With?

A tool-calling dashboard can use the following groups:

| Goal | Suggested Metric | Reasonable Grouping |
|---|---|---|
| User experience | Request P50/P95/P99 latency | Workflow type, environment |
| Loop efficiency | Model rounds/request | Workflow type, outcome |
| Cost | Input/output/cache tokens | Provider, model |
| Tool selection efficiency | Tool calls/request and no-tool rate | Workflow type, tool name |
| Execution quality | Tool success/error/rejected rate | Tool name, outcome code |
| Reliability | Timeout/retry/limit-exceeded | Tool category, error class |
| Approver | Pause rate, approval wait duration, deny rate | Action category |
| Streaming | TTFT, completion/cancel/error rate | Model, workflow type |

Do not create a separate metric per conversation, user, order, prompt, or tool-call ID. Keep unique IDs in controlled traces/logs and use bounded value sets in metric tags.

When measuring rates, clearly define the denominator. For example, `tool_error_rate` over **number of tool executions** differs from `request_failure_rate` over **number of user requests**. A request with three callbacks where one fails may still return a partially successful answer; these two metrics are not identical.

## 21. Alerts and Incident Investigation

Suggested troubleshooting scenarios:

| Symptom | Check First |
|---|---|
| Request p95 increases | Trace waterfall: which of model, tool, downstream, or advisor is slow |
| Token cost increases | Round count and input tokens per round; whether tool results/history grew |
| Tool error rate increases | Tool name, service error codes, timeouts, and access permissions |
| HTTP 200 but assistant replies "unable to look up" | Whether a tool error was converted into a result by the exception processor |
| Stream terminates early | Client disconnect, provider error, timeout, cancellation |
| Missing tool spans | Whether the tool actually ran, instrumentation, sampling, or context propagation |
| Missing model HTTP span under chat span | SDK/streaming thread hop, propagation, and backend trace links |
| Same action executed twice | Tool call IDs, retries, idempotency, and workflow ledger |

To investigate a specific request, look up `requestKey` or trace ID in logs first, open the trace, and inspect each `gen_ai.client.operation` and `spring.ai.tool`. Cross-check tool results against service audits; do not rely solely on the model's final answer.

## 22. Testing Telemetry with Fake Models and Callbacks

Observability tests should assert **meaningful events**, not merely check that code called `log.info`.

| Scenario | Outcome to Assert |
|---|---|
| Model returns final answer immediately | One model round, no tool execution |
| Model returns two tool calls then final answer | Two model rounds and two tool executions |
| Tool returns `NOT_FOUND` | Technical success, but business outcome is `not_found` |
| Callback throws RuntimeException and error goes back to model | Tool failure is recorded even though outer request may return 200 |
| Callback timeout | Error span/metric recorded with a consistent timeout code |
| Provider omits token usage | Total usage is not falsely recorded as a definite 0 |
| `.stream()` has 200 chunks | Does not record 200 model rounds |
| User cancels stream | `cancelled` status recorded, no false completion reported |
| Confirmation pause/resume | Two requests/traces with proper workflow correlation |
| No permission to access order | Sensitive content not logged, business outcome `denied` recorded |
| Tracing is sampled | Metrics still exist and tests do not assume every trace is exported |

Example unit test for a custom advisor using `SimpleMeterRegistry` and a fake `CallAdvisorChain`:

```java
@Test
void recordsOneRoundForFinalResponse() {
    SimpleMeterRegistry meters = new SimpleMeterRegistry();
    RoundMetricsAdvisor advisor = new RoundMetricsAdvisor(meters);

    // Test fixture: nextCall returns a ChatClientResponse with a final answer and no tool calls.
    CallAdvisorChain chain = fakeChainReturning(finalChatClientResponse());
    advisor.adviseCall(testRequest(), chain);

    assertThat(meters.get("app.ai.round.count")
        .tag("outcome", "final").counter().count()).isEqualTo(1.0);
}
```

`fakeChainReturning`, `finalChatClientResponse`, and `testRequest` are test fixtures built by the application. For integration tests, use a fake `ChatModel` that returns a tool call on the first invocation and a final response on the next; a fake callback records execution count. Verify the exact relationship between rounds, tool calls, token usage, and observations, while confirming no raw arguments appear in spans when `include-content=false`.

You can use Micrometer's `TestObservationRegistry` to capture observations in-memory, `SimpleMeterRegistry` to assert metrics, and a test tracer/exporter in an isolated environment to verify parent/child relationships. You do not need to call a real model provider to test the event sequence.

## 23. Common Observability Pitfalls

| Pitfall | Why Is It Misleading? | How to Fix It |
|---|---|---|
| Counting `.call()` as model requests | A tool loop can call the model multiple times | Use `gen_ai.client.operation` and a per-round counter |
| Summing parent and child span durations | Time gets double-counted | Read timelines, exclusive duration, or critical path |
| Logging prompts and arguments verbatim | Leaks personal data/secrets | Keep content logging flags off, redact selectively |
| Using request ID as a metric tag | Cardinality grows unbounded | Use workflow type/tool name/outcome; keep IDs in traces/logs |
| Missing traces in production | Sampling, exporter, or propagation | Verify config and metrics; don't conclude requests are missing |
| Counting each streaming chunk as a turn | Inflates model call counts | Count aggregated iterations or terminal signals |
| Checking exceptions only at outer HTTP | Tool errors can become tool responses | Record outcomes in callbacks/services |
| Recording only final token usage of a manual loop | Misses earlier rounds | Sum usage across every `ChatModel` call |
| Keeping the same span open while awaiting approval | Long-lived traces that hold resources | Split pause/resume and link via workflow ID |
| Losing trace across thread switches | Context is not propagated | Use builders/instrumentation and reactive/task context properly |

## 24. Implementation Checklist

- Have Actuator, an observation registry, and suitable metrics/tracing backends in place.
- Verify that `spring.ai.chat.client`, `spring.ai.advisor`, `gen_ai.client.operation`, and `spring.ai.tool` observations appear as expected.
- Wrap workflow-level observations around actual request execution, not around lazy Flux creation.
- Log an opaque `requestKey` and use tracing `traceId`/`spanId`; do not generate fake `traceId`s.
- Distinguish request, conversation, workflow, and tool-call IDs.
- Reserve `ToolContext` for correlation and server-authenticated principals.
- Restrict metric tags to low-cardinality values; keep unique IDs in controlled traces/logs.
- Disable prompt/completion/arguments/results logging by default.
- Measure both technical results and business outcomes of callbacks.
- When per-round events are needed, place the observability advisor after `ToolCallingAdvisor` in the advisor chain.
- Do not sum nested span durations; do not count streaming chunks as model requests.
- Measure tokens per model call and sum across rounds; handle providers missing usage data.
- Propagate trace context across HTTP/async boundaries with compatible instrumentation.
- For pause/resume, link multiple requests via a workflow store instead of keeping a span open while waiting.
- Test single-round, multi-round, partial success, timeout, stream cancel, and confirmation flows.

## 25. Key Takeaways

- A single `ChatClient.call()` can involve multiple `ChatModel` calls and multiple `ToolCallback` executions.
- `spring.ai.chat.client` looks at the client level; `gen_ai.client.operation` looks at each model call; `spring.ai.tool` looks at each tool execution.
- `ToolCallingAdvisor` is a recursive advisor; an advisor inside the loop can observe each round.
- Spring AI 2.1.0 accumulates token usage across rounds of the automatic tool-calling loop.
- `traceId`, `requestId`, `conversationId`, and `toolCallId` are not interchangeable; use each within its proper scope.
- Tool errors can be converted into tool responses while the outer HTTP request still succeeds; business outcome metrics are essential.
- Streaming, async, and pause/resume require explicit observation lifecycle management and context propagation.
- Prompt content and tool arguments/results are not exported by default; keep this policy unless performing controlled testing.

When investigating a tool-calling request, start from the request's trace, inspect model rounds, callback executions, and downstream calls in order, then cross-reference metrics and business logs. An effective observability model tells you **what was called, when, how long it took, what happened, and how many resources it consumed**, while keeping sensitive content out of default telemetry.

## References

- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — Recursive Advisors](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html)
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
