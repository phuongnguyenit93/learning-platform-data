# Linking Traces Across ChatClient, Tool Callbacks, and External Services

When a Spring AI application receives the question "Where is my order?", `ChatClient` may call the model, the model requests running `orders_lookup`, the callback queries the order service over HTTP, and then the model continues to produce an answer. If the order service is slow or returns an error, reading only `ChatClient` logs will not reveal whether time was spent in the model, callback, network, or backend.

**Distributed tracing** connects those steps with a **trace** made of multiple **spans**. Spring AI emits Micrometer Observations for AI operations; Spring Boot/Micrometer Tracing creates and exports spans; instrumented HTTP clients propagate trace context to external services. When implemented consistently, a single trace lets you follow an initial HTTP request through `ChatClient`, `ChatModel` calls, tool callbacks, and HTTP requests to business services.

Tracing helps investigate execution behavior; it does not replace transaction auditing, authorization, idempotency, or workflow state. In particular, a tool response may contain customer information and business secrets: the goal is to **observe timing, errors, and relationships between steps**, not to copy full prompts or tool arguments into the tracing backend.

## Understanding Trace, Span, Observation, and Correlation IDs

| Concept | Meaning | Example in Spring AI |
| --- | --- | --- |
| **Trace** | Collection of spans for a causally linked execution flow | HTTP request → model → tool → inventory service. |
| **Span** | Unit of work with start/end timestamps, status, attributes, and parent-child relationships | `spring.ai.tool` for a single tool execution. |
| **Trace ID** | Shared identifier for spans belonging to the same trace | A hex string propagated via `traceparent`. |
| **Span ID** | Identifier of a specific span within a trace | An HTTP client span has a different ID from the tool span. |
| **Observation** | Unified Micrometer API for timing, attaching metadata, and emitting metrics/traces | `Observation.createNotStarted("business.orders.lookup", registry)`. |
| **Correlation/request ID** | Business or request identifier managed by the application | `requestId`, `workflowId`, `orderWorkflowId`. |
| **Conversation/session ID** | Identifier for conversation history across multiple requests | `conversationId` or `sessionId`. |
| **Tool call ID** | Identifier for a tool invocation request in a model response | `spring.ai.tool.call.id` when provided by the provider. |

`traceId` follows the technical trace lifecycle; `conversationId` can span many HTTP requests; `workflowId` can survive for days across restarts. **Never use one of the three as a substitute for the other two.** A multi-turn conversation typically produces multiple traces. A background workflow running after an HTTP request ends may also create a new trace linked via `workflowId` and event metadata.

Spans form parent-child relationships when context is properly propagated across handoff points. If a request calls the model twice, those calls are distinct spans that may belong to the same trace. When callbacks run concurrently, child spans can overlap in time; do not infer tool invocation order solely from their layout in a trace viewer.

## Expected Trace of a Tool-Calling Turn

Example request `POST /assistant/orders` leading to a lookup on an external service:

```text
HTTP POST /assistant/orders                      [server span]
└── spring.ai.chat.client                        [ChatClient]
    └── spring.ai.advisor / ToolCallingAdvisor   [tool calling loop]
        ├── gen_ai.client.operation              [model iteration 1]
        ├── spring.ai.tool                       [execute_tool orders_lookup]
        │   └── business.orders.lookup           [custom observation]
        │       └── HTTP GET order-service       [client span]
        │           └── GET /orders/{id}         [order-service server span]
        └── gen_ai.client.operation              [model iteration 2]
```

This diagram is **illustrative**: exact display names and nesting relationships vary by Spring AI version, provider, sync/streaming mode, and whether advisors are instrumented. What you must verify is that related spans share the same trace ID when synchronous flows actually propagate context, tool spans are properly named, and HTTP client/server spans reflect network boundaries.

```mermaid
sequenceDiagram
    actor User as User
    participant API as Spring MVC API
    participant Client as ChatClient
    participant Model as ChatModel
    participant Tool as ToolCallback
    participant Gateway as OrderGateway
    participant Remote as order-service

    User->>API: POST /assistant/orders
    Note over API,Remote: Trace context starts from HTTP server
    API->>Client: prompt + tools + ToolContext
    Client->>Model: Model call 1
    Model-->>Client: Tool call orders_lookup
    Client->>Tool: Execute tool
    Tool->>Gateway: Authorized lookup
    Gateway->>Remote: GET /orders/{id} + traceparent
    Remote-->>Gateway: Order status
    Gateway-->>Tool: Filtered DTO
    Tool-->>Client: Tool result
    Client->>Model: Model call 2 + tool response
    Model-->>Client: Final answer
    Client-->>API: Answer
    API-->>User: HTTP response
```

## Out-of-the-Box Spring AI Observations

Spring AI instruments core components with Micrometer. In Spring AI 2.x, the key observations for a tool-calling chain include:

| Observation Name | Work Measured | Typical Attributes |
| --- | --- | --- |
| `spring.ai.chat.client` | Full `ChatClient.call()` or `stream()` operation | `spring.ai.kind=chat_client`, list of advisor/tool names. |
| `spring.ai.advisor` | One advisor execution pass | `spring.ai.advisor.name`, `spring.ai.advisor.order`. |
| `gen_ai.client.operation` | Calling `ChatModel` against the provider | `gen_ai.system`, `gen_ai.request.model`, `gen_ai.response.model`, usage tokens. |
| `spring.ai.tool` | Tool call execution duration | `gen_ai.operation.name=execute_tool`, `spring.ai.tool.definition.name`, `spring.ai.tool.call.id`. |
| HTTP client/server observation | Network service calls | HTTP method, URI template, status code, and network error. |

In tool observations, the tool name is the low-cardinality attribute `spring.ai.tool.definition.name`; the tool call ID is the high-cardinality attribute `spring.ai.tool.call.id`. Spring AI 2.x names tool spans as `execute_tool <tool-name>`; when upgrading from 1.x, note the older span name `tool_call <tool-name>` and changes to `gen_ai.operation.name`. Do not build dashboards/alerts on a single span name without checking the actual version.

The `gen_ai.client.token.usage` metric measures tokens for a single model call when the provider returns usage. Token metrics and tool durations serve different purposes: a slow tool does not necessarily increase tokens, and a model making many turns can yield high total latency even when each tool is very fast.

**Spring AI does not automatically instrument every method in your business services.** Built-in observations surface model/tool calls; to see authorization checks, database queries, partner API calls, or payload processing, the application can add observations at appropriate business boundaries.

## Choosing Spring Boot Version and Trace Export Path

Spring AI uses Micrometer Observation; turning an observation into a span and shipping it to a backend requires a tracer/exporter matching your Spring Boot version. The example below illustrates **Spring Boot 3.5.x + OpenTelemetry + OTLP**. Use dependency management from the Spring Boot BOM and a compatible Spring AI version, avoiding hardcoding individual Micrometer/OpenTelemetry library versions.

### Maven Dependencies for Spring Boot 3.5.x

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
```

The application still needs its own Spring AI/model provider starter and web starter; this example only lists the additions needed for tracing to work.

### application.yml for Boot 3.5.x

```yaml
spring:
  application:
    name: spring-ai-order-assistant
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

management:
  tracing:
    sampling:
      probability: 1.0  # Use 100% only for testing; reduce in production
  otlp:
    tracing:
      endpoint: ${OTLP_TRACES_ENDPOINT:http://localhost:4318/v1/traces}
```

The `spring.ai.*.observations` properties above belong to Spring AI's configuration group. By default, prompts/completions and tool arguments/results are not exported to reduce PII exposure risk. This lesson explicitly sets them to `false` to make the policy clear.

With **Spring Boot 4.x**, OTLP tracing dependencies and properties change: Boot 4.2 documentation lists `org.springframework.boot:spring-boot-starter-opentelemetry` and the `management.opentelemetry.tracing.export.otlp.*` properties. Do not copy Boot 3.5 OTLP configuration verbatim into Boot 4.2 without checking. The `ObservationRegistry` API and the concept of propagating context via HTTP clients remain the same.

When using backends such as Tempo, Jaeger, or an OpenTelemetry Collector, `OTLP_TRACES_ENDPOINT` must point to the trace ingestion endpoint; a metrics endpoint or HTTP UI typically will not accept trace payloads. Verify that the collector is running and able to export to the trace query store.

## Initializing ChatClient Without Losing Observability

In a Spring Boot application, inject the auto-configured `ChatClient.Builder`. This builder comes wired with the application's observation registry and customizers configured by Spring AI.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantChatConfiguration {

    @Bean
    ChatClient orderChatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

If you replace it with `ChatClient.create(chatModel)` or `ChatClient.builder(chatModel)` in an auto-configured application, you may bypass observation setup and registered `ChatClientBuilderCustomizer` beans. When configuring multiple `ChatModel`s manually, use `ChatClientBuilderConfigurer` or the `ChatClient.builder(chatModel, observationRegistry, ..., toolCallingAdvisorBuilder)` overload matching your project version.

An important note from the 2.x API: if you pass a `ToolCallingAdvisor.Builder` with its own `ToolCallingManager`, `ChatClient`'s registry is not necessarily applied automatically to that custom manager. Configure `ObservationRegistry` on the manager via the appropriate builder for your version; otherwise `spring.ai.chat.client` may appear while `spring.ai.tool` is missing.

In Spring AI 1.x, the tool execution loop lived inside `ChatModel`; starting in Spring AI 2.x, `ToolCallingAdvisor` orchestrates the tool loop in the advisor chain. This architectural difference changes span placement and advisor iteration behavior; always check against your project's BOM.

## End-to-End Example: A Tool Calling an Order Service

Suppose the application has an `order-service` exposing a REST API and the request has already been authenticated in the controller. The goal is to see a dedicated span for the business operation along with HTTP client/server spans in the same trace.

### 1. Registering an HTTP Client with Tracing

Spring Boot automatically attaches instrumentation and trace propagation to the auto-configured `RestClient.Builder` or `WebClient.Builder`. Inject the Boot-configured builder:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
class OrderHttpClientConfiguration {

    @Bean
    RestClient orderServiceRestClient(
            RestClient.Builder builder,
            @Value("${partners.order-service.base-url}") String baseUrl) {
        return builder.baseUrl(baseUrl).build();
    }
}
```

```yaml
partners:
  order-service:
    base-url: ${ORDER_SERVICE_URL:http://localhost:8090}
```

If you call `RestClient.create(...)`, instantiate `new RestTemplate()` manually, or use an uninstrumented HTTP SDK, trace context may not be sent automatically. When using a different HTTP client, check how to instrument it and test the `traceparent` header rather than assuming it is propagated.

### 2. Tool Callback Accepting Only Business Arguments

```java
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderLookupTools {

    private final OrderLookupService orderLookupService;

    public OrderLookupTools(OrderLookupService orderLookupService) {
        this.orderLookupService = orderLookupService;
    }

    @Tool(name = "orders_lookup", description = "Look up status for an authorized order")
    public OrderStatus lookup(
            @ToolParam(description = "Order reference code") String orderReference,
            ToolContext toolContext) {

        Object rawTenant = toolContext.getContext().get("tenantId");
        if (!(rawTenant instanceof String tenantId) || tenantId.isBlank()) {
            throw new IllegalStateException("Missing authenticated tenant");
        }
        return this.orderLookupService.findAuthorized(tenantId, orderReference);
    }
}
```

`tenantId` comes from `ToolContext` populated by the application from the principal, not from JSON arguments proposed by the model. Spring AI can create a `spring.ai.tool` span for the `orders_lookup` call; the callback preserves trace context if it executes within the current context.

### 3. Service Creating a Business Observation and Making the HTTP Call

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class OrderLookupService {

    private final RestClient orderServiceRestClient;
    private final ObservationRegistry observationRegistry;
    private final TenantAccessPolicy tenantAccessPolicy;

    public OrderLookupService(
            @Qualifier("orderServiceRestClient") RestClient orderServiceRestClient,
            ObservationRegistry observationRegistry,
            TenantAccessPolicy tenantAccessPolicy) {
        this.orderServiceRestClient = orderServiceRestClient;
        this.observationRegistry = observationRegistry;
        this.tenantAccessPolicy = tenantAccessPolicy;
    }

    public OrderStatus findAuthorized(String tenantId, String orderReference) {
        return Observation.createNotStarted("business.orders.lookup", this.observationRegistry)
                .lowCardinalityKeyValue("dependency", "order-service")
                .lowCardinalityKeyValue("operation", "lookup")
                .observe(() -> {
                    this.tenantAccessPolicy.assertCanRead(tenantId, orderReference);

                    return this.orderServiceRestClient.get()
                            .uri("/orders/{reference}", orderReference)
                            .retrieve()
                            .body(OrderStatus.class);
                });
    }
}
```

`OrderStatus` and `TenantAccessPolicy` are application-defined business types. The external service endpoint must enforce service-to-service authentication and resource scope checks; checking once in the application callback does not make the network connection inherently trusted.

`business.orders.lookup` is a custom observation wrapping the **service logic**, while `spring.ai.tool` is created by Spring AI to measure callback execution. When `RestClient` is instrumented, the HTTP client span is a child within the active observation scope. Do not create another span named `spring.ai.tool` around the callback, as that creates duplicate spans describing the same operation.

If the external service hangs, the trace will typically show `spring.ai.tool` taking a long time; the HTTP span reveals the URI template, status code, or transport error; the custom observation helps separate business processing time from model reasoning time.

### 4. Orchestrating ChatClient Within an Authenticated HTTP Request

```java
import java.util.Map;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class OrderAssistantService {

    private final ChatClient chatClient;
    private final OrderLookupTools orderTools;

    public OrderAssistantService(ChatClient chatClient, OrderLookupTools orderTools) {
        this.chatClient = chatClient;
        this.orderTools = orderTools;
    }

    public String answer(String message, String authenticatedTenantId) {
        return this.chatClient.prompt()
                .user(message)
                .tools(this.orderTools)
                .toolContext(Map.of("tenantId", authenticatedTenantId))
                .call()
                .content();
    }
}
```

This example assumes the HTTP controller has already authenticated and extracted `authenticatedTenantId` from a trusted principal. If multiple `ChatClient` beans exist, inject the right bean using `@Qualifier`. A request might not need any tools; in that case the trace contains only model spans and no `spring.ai.tool` span.

When the provider requests multiple tool calls in a single response, each callback execution can generate its own tool span. If callbacks run in parallel, trace context must be propagated to each executor/thread so spans remain in the same trace instead of spawning unrelated root traces.

## How Do Traces Travel Over HTTP?

When a service is instrumented, the HTTP client creates an outbound request span and injects trace context into HTTP headers. Under the W3C Trace Context standard, the common header is:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

In this string, the 32 hex characters represent the trace ID, the next 16 characters represent the parent span ID, and the final byte represents trace flags. Each hop creates a new span with its own span ID while keeping the original request's trace ID if context is propagated properly.

On the `order-service` side, the HTTP server must be instrumented to accept trace context from the caller. It extracts context from headers, creates a child server span, and continues propagating context if it calls databases or other HTTP services. Observing only the client side shows that the request was sent, but does not display internal spans of the target service unless that service also exports traces to a queryable backend.

You do not need to manually add `traceparent` via `.header(...)` when using a properly Boot-instrumented HTTP client. Manually constructing the header from `Tracer.currentSpan()` without creating a valid client span can break parent-child relationships. Prefer HTTP client instrumentation, and only configure manual propagators when using a transport the framework does not yet support.

### Conditions for Traces to Link Across the Network

1. The calling application has Micrometer Tracing enabled with an exporter.
2. `RestClient`/`WebClient`/the actual SDK has client instrumentation and is created via a properly configured builder.
3. The target service has server instrumentation and extracts the same propagation format, such as W3C `traceparent`.
4. Proxies or API gateways do not strip required propagation headers.
5. Spans are exported to a backend where they can be queried together or linked by trace ID.
6. The sampling policy does not drop the trace being verified.

If the target service uses a different tracer, ensure propagators are compatible. Both systems using OpenTelemetry does not automatically guarantee they use the same header format or export to the same trace store.

## Using Trace IDs to Find Related Logs

Spring Boot with Micrometer Tracing typically adds `traceId` and `spanId` to MDC whenever a tracing context is active. When logs are emitted inside a tool callback or service, they share the same trace ID so you can locate all records for a request.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class OrderAuditLogger {

    private static final Logger log = LoggerFactory.getLogger(OrderAuditLogger.class);

    public void recordToolOutcome(String toolName, String outcome) {
        log.info("Tool completed: tool={}, outcome={}", toolName, outcome);
    }
}
```

When `recordToolOutcome(...)` runs inside an active trace, Spring Boot's log formatter can include correlation IDs like `[traceId-spanId]`. The application does not need to log prompts or tool arguments to connect logs with traces.

If you need to read the trace ID for diagnostics in an internal API, you can use `io.micrometer.tracing.Tracer`:

```java
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;

Span current = tracer.currentSpan();
String traceId = current == null ? "none" : current.context().traceId();
```

`tracer` is an injected bean. The value `"none"` can occur in untraced code or when context was lost; do not use it as a durable correlation ID. A trace ID is technical metadata and **not a credential**; at the same time, avoid exposing raw trace IDs directly in end-user output if doing so could reveal internal system structure or enable uncontrolled internal log lookups.

### What Should a Log Entry Contain?

| Field | Recommended | Avoid |
| --- | --- | --- |
| `traceId`, `spanId` | Linking logs and spans | Attaching as low-cardinality metric labels. |
| Tool name | `orders_lookup`, `inventory_check` | Embedding customer IDs or tenant names in the tool name. |
| `outcome` | `success`, `timeout`, `permission_denied` | Raw exceptions containing tokens, SQL, or PII. |
| `durationMs` | Tracking latency | Using as an unbounded metric label. |
| `workflowId`, `requestId` | Reference IDs for audit/correlation | Copying the entire conversation history into logs. |
| Service endpoint | Service alias or URI template | Full URL containing PII query params or access tokens. |

Standardize error outcome codes across services, callbacks, and HTTP gateways. If a provider returns 503, logs should distinguish remote API failures from model/provider failures and `@Tool` validation errors.

## Linking Traces Across Multiple Model Calls

In Spring AI 2.x, `ToolCallingAdvisor` repeats model calls until a final response or stop condition is reached. One request can emit multiple `gen_ai.client.operation` spans and multiple `spring.ai.tool` spans.

| Event | Meaning When Reading a Trace |
| --- | --- |
| Long `ChatClient` span | Total request duration, including the model and tool loop. |
| Model iteration 1 | Time for the model to decide to call a tool; may carry token usage. |
| Tool span 1 | Callback execution duration, including service logic and HTTP calls. |
| Model iteration 2 | Time for the model to read tool results and possibly propose next steps. |
| Tool span 2 | Another tool runs or the same tool runs again. |
| Final model iteration | Model generates the final answer. |

Do not conclude "the model is slow" merely from a long `ChatClient` span. Compare the durations of model spans against tool spans and against HTTP client spans inside tools. An 8-second request might consist of 1 second for the first model call, 6 seconds in an external service, and 1 second for the final model call.

To tell which loop turn a model call belongs to, use timestamps, span hierarchy, and tool names together with available metadata. If you need explicit iteration numbers, you can add an advisor or custom orchestrator recording metadata, keeping in mind that an advisor **inside** `ToolCallingAdvisor` runs multiple times. Do not create duplicate spans for the same model call just by adding a tracking advisor.

`spring.ai.tool.call.id` is the tool call identifier from the model; it is useful for pairing a request with its result and debugging a turn. It can change when the model is called again, so never use it as an idempotency key for payments/cancellations or as a `workflowId`.

## Do Not Equate Tracing with Error Handling

A tool may return an error result as a string via `ToolExecutionExceptionProcessor`; the model then still returns HTTP 200 with an explanation to the user. In that situation:

- `spring.ai.tool` shows whether the callback failed or was denied based on actual metadata/exceptions.
- The HTTP client span may show a `5xx` or timeout from the external service.
- The final `ChatClient` span may still finish successfully at the HTTP/model level.
- Business audits must explicitly record whether the operation succeeded or failed, rather than treating HTTP 200 as proof.

If a tool converter catches an exception and returns a `{"status":"error"}` payload as a normal result, tracing will not automatically mark it as a business error. Record the outcome using a low-cardinality tag or a filtered structured event in the service. Do not throw fake exceptions just to turn a span red; accurately reflect both technical and business states.

Example measuring a step with exceptions and safely recording error codes:

```java
public OrderStatus lookupWithObservation(String ref) {
    Observation observation = Observation.createNotStarted(
            "business.order.remote_lookup", observationRegistry)
            .lowCardinalityKeyValue("dependency", "order-service");

    observation.start();
    try (Observation.Scope ignored = observation.openScope()) {
        OrderStatus result = orderGateway.lookup(ref);
        observation.lowCardinalityKeyValue("outcome", "success");
        return result;
    }
    catch (RemoteOrderTimeoutException ex) {
        observation.lowCardinalityKeyValue("outcome", "timeout");
        observation.error(ex);
        throw ex;
    }
    finally {
        observation.stop();
    }
}
```

This snippet assumes `orderGateway` and `observationRegistry` are service dependencies, and `RemoteOrderTimeoutException` is an application-defined exception type. The `success`/`timeout` outcome tags are set before `stop()` so the observation carries those labels. For errors other than `RemoteOrderTimeoutException`, the snippet rethrows without setting an outcome tag; in production code you can catch additional classified errors or use a shared handler. `Observation.observe(...)` is simpler when custom exception classification is unnecessary.

## Preserving Trace Context Across `@Async` and Executors

A common reason a tool span or HTTP call becomes a **new root trace** is a thread switch. Active observations are typically stored in thread-locals; when a callback offloads work to `@Async`, `CompletableFuture`, a custom pool, or parallel tasks, context does not automatically propagate to every thread.

In Spring Boot 3.5, you can register a `ContextPropagatingTaskDecorator` for Spring executors:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
class AsyncTraceConfiguration {

    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
```

The decorator must actually be used by the executor running the task. If the application configures a custom executor, attach the decorator to it; merely declaring a bean that a custom executor ignores will not guarantee propagation.

Spring Boot 4.2 adds `spring.task.execution.propagate-context: true` for auto-configured `AsyncTaskExecutor`s. Do not apply Boot 4.2 options to a 3.5 project without verifying support. For non-Spring executors or libraries managing their own threads, use Micrometer Context Propagation's `ContextSnapshot`/decorator appropriately, ensuring the scope is closed after the task completes.

If a callback launches background work outliving the HTTP request, context capture maintains causal linkage during the request's lifetime, but does not replace durable queues/recovery. When background work runs after a restart, old thread-local observations cannot be restored; you need a new trace for the new execution and durable business identifiers to link them.

### With Reactor and Streaming

With `WebClient` and `ChatClient.stream()`, processing steps may run across multiple threads. Spring Boot provides the property:

```yaml
spring:
  reactor:
    context-propagation: auto
```

Automatic mode for Reactor transfers observation context between Reactor `Context` and thread-locals when operators switch threads. Test permissions, timeouts, and outcomes when a stream is cancelled mid-flight; active spans must close cleanly without leaking context to another subscriber.

Do not read `Tracer.currentSpan()` once while assembling a `Flux` and assume it will be the subscriber's span at execution time. In reactive pipelines, most work runs at subscription time on a different thread. When writing custom instrumentation, use Reactor context and Micrometer's context propagation mechanisms at execution time.

Spring AI 2.1 documentation notes a specific quirk: with OpenAI streaming, the SDK-level HTTP span may be emitted but not nested under the chat-model span because the SDK switches to `ForkJoinPool.commonPool()` without preserving observation context. Thus, if you see an HTTP span detached from the ChatModel tree, check the provider/SDK and sync vs. streaming path before concluding all tool tracing is broken. For synchronous calls and Anthropic streaming, documentation notes parent-child nesting is preserved properly.

## Connecting Remote MCP Tools

In Spring AI, tools from MCP servers are also adapted into `ToolCallback`s. The application typically sees a tool observation when the callback executes. However, **a callback span inside the Spring AI process does not mean everything inside the MCP server is traced**.

| MCP Connection | Observable | What to Check for Distributed Tracing |
| --- | --- | --- |
| MCP over Streamable HTTP | Tool callback and HTTP request to MCP server, if transport is instrumented | HTTP client must inject W3C context and server must extract and export spans. |
| MCP over legacy SSE/HTTP | Connections/HTTP calls per instrumentation support | Tracing context may differ between request and stream channels; test each transport. |
| MCP over STDIO | Tool span in application and MCP process logs | No native HTTP `traceparent`; requires a context-passing mechanism supported by both sides. |
| MCP server calling downstream business APIs | Remote tool result or server span | MCP server needs its own tracing and must propagate context to downstream HTTP clients. |

If the MCP transport uses a separate HTTP library, the application's `RestClient.Builder` might not instrument it. Verify actual HTTP spans or configure instrumentation for the MCP client/SDK per version. Do not pass full trace context as model tool arguments or stuff tokens into `ToolContext` solely to link traces.

When reconciling between an MCP client and server that cannot propagate W3C context, you can use a verified `requestId`/`workflowId` sent over mutually agreed metadata/contracts. This correlation label helps locate two separate traces, but **does not turn them into a single parent-child trace**. Do not confuse log correlation with transport-level trace propagation.

## Background Workflows, Message Queues, and Restarts

An AI request may create a workflow running longer than the HTTP request. The API accepts the workflow, writes to the database/outbox, and later a worker consumes the message and executes tools/services at another time.

```mermaid
flowchart LR
    A[HTTP /assistant] --> B[ChatClient]
    B --> C[Tool creates workflow]
    C --> D[DB + Outbox]
    D --> E[Queue]
    E --> F[Recovery Worker]
    F --> G[External Service]
    B -. technical trace 1 .-> C
    F -. technical trace 2 .-> G
```

In this case, `workflowId` is the durable key linking executions. If the broker and consumer support propagation, W3C context can be passed in message headers to establish causality. When work runs hours later or across retries/restarts, consider starting a new trace and using **span links** or business correlation IDs rather than stretching one giant trace across multiple executions.

Store the latest `traceId` in audit or event metadata if security policy permits, but do not treat it as the source of truth for workflow state. When a process crashes, the worker must read the operation ledger to know which steps completed, rather than replaying every tool call simply because the previous trace ended abnormally.

## Distinguishing Cardinality of Attributes and Metrics

Micrometer Observation distinguishes **low cardinality** and **high cardinality**. Low-cardinality keys can become metric labels; putting user IDs, tenant IDs, order IDs, or trace IDs there will cause time series counts to explode.

| Information | Appropriate Place | Reason |
| --- | --- | --- |
| Stable tool name | Low-cardinality (`spring.ai.tool.definition.name`) | Bounded set of tool names when the registry is well managed. |
| Result category | Low-cardinality `outcome=success/timeout/denied` | Few values, useful for error statistics. |
| Dependency name | Low-cardinality `dependency=order-service` | Fixed set of services, suitable for metric aggregation. |
| `traceId`, `spanId` | Log/tracing metadata | New value per trace/span; should not be a metric tag. |
| Tool call ID / workflow ID | High-cardinality trace attribute or controlled audit | Useful to locate a single execution, unsuitable for metric labels. |
| Prompt, tool arguments, tool result | Do not export by default | Contains PII, secrets, and can be very large. |
| Raw exception message | Do not export unfiltered | May contain URLs, SQL, user IDs, or credentials. |

You do not need to attach `workflowId` to every span. If you need to locate a trace by workflow, consider attaching a pseudonymized attribute to the main business span and keeping the mapping in an access-controlled audit store. For metrics, use only tags with small, stable value sets.

## Protecting Data When Exporting Traces

Spring AI keeps sensitive content disabled by default. Key settings to review:

```properties
spring.ai.chat.client.observations.log-prompt=false
spring.ai.chat.client.observations.log-completion=false
spring.ai.chat.observations.log-prompt=false
spring.ai.chat.observations.log-completion=false
spring.ai.chat.observations.include-error-logging=false
spring.ai.tools.observations.include-content=false
```

Do not set `spring.ai.tools.observations.include-content=true` in production just to inspect tool inputs/outputs, as arguments or results may contain addresses, financial details, phone numbers, or tokens. If you need to investigate an execution, write a redacted audit record with dedicated access controls instead of sending raw business data to the tracing backend.

Traces also have their own lifecycle: configure sampling, access control, encryption, and retention at the collector/backend. A span containing a full HTTP URL with sensitive IDs or query strings can still leak data even when Spring AI does not export prompts; use URI templates and avoid PII in URLs/query strings. Never add `Authorization` headers, cookies, or raw `ToolContext` as span attributes.

If tracing context must leave toward an untrusted service or model-suggested endpoint, the application must allowlist endpoints and enforce clear propagation policies. Having a clean trace must never override authorization rules or leak information via HTTP headers.

## Sampling, Performance, and Storage Cost

In development environments, `management.tracing.sampling.probability: 1.0` lets you inspect every request and verify parent-child spans. In production, 100% sampling can inflate collector, storage, and egress costs.

Common options:

- Head sampling at a rate fitting your traffic, e.g., 0.1 (10%) for baseline tracing.
- Keep separate metrics for total tool calls, errors, and latency since sampling drops a fraction of traces.
- If your backend supports it, consider tail sampling at the collector to retain traces with errors or abnormal latency.
- When investigating, use a test environment or controlled sampling instead of enabling prompt/argument logging across production.
- Monitor the exporter itself: an unavailable collector, dropped buffers, or misconfigured endpoint lets business requests succeed with zero visible traces.

Never compute production request counts or error rates solely from exported traces when sampling is below 100%. Use Micrometer metrics, audits, or properly designed measurement systems for operational numbers.

## Testing Traces End-to-End

A good tracing test verifies **relationships between spans**, not merely HTTP 200 or a `traceId` appearing in logs. Use a fake model returning deterministic tool calls, a fake HTTP service, and an in-memory tracer/exporter or test collector to capture spans.

Preparation checklist:

1. Spring Boot test context has a Micrometer Tracing bridge/exporter or appropriate test reporter.
2. Sampling is 100% in tests.
3. `ChatClient` is built from the auto-configured builder.
4. `RestClient`/`WebClient` is built from the auto-configured builder.
5. Fake model emits an `orders_lookup` tool call and then returns a final answer.
6. Fake `order-service` captures HTTP headers and returns valid JSON.

### Evidence to Collect

| Check | Expected Outcome |
| --- | --- |
| Root HTTP server span | Span exists for `POST /assistant/orders` or equivalent route. |
| `ChatClient` observation | `spring.ai.chat.client` exists with the same trace ID as the HTTP request. |
| ChatModel spans | Model call spans appear before and after the tool (if fake model runs two iterations). |
| Tool span | `spring.ai.tool` exists with `spring.ai.tool.definition.name=orders_lookup`. |
| Custom observation | `business.orders.lookup` appears within the tool scope. |
| HTTP client span | Outbound request to `order-service` appears with matching method/status. |
| Header propagation | Fake server receives a valid `traceparent` with matching trace ID. |
| Downstream server span | When downstream is instrumented, server span shares the trace ID and valid parent-child linkage. |
| Error path | HTTP 503 or timeout is recorded on the right span; handled business error is not misclassified as a model error. |
| Sensitive content | No API keys, PII, full prompts, or tool arguments/results appear in span attributes when content is off. |

A test can validate the `traceparent` header received by the HTTP client like this:

```java
String traceparent = recordedRequest.getHeader("traceparent");

assertThat(traceparent)
        .matches("^00-[0-9a-f]{32}-[0-9a-f]{16}-[0-9a-f]{2}$");
```

Here `recordedRequest` is the request captured by the fake HTTP server; this is just one illustrative assertion. A complete test should also compare the trace ID in the header against the trace ID of exported spans, since valid header syntax alone does not prove spans were properly linked.

### Testing Asynchronous Context Propagation

Invoke a callback with `@Async` or a custom executor from an active trace; verify that spans created inside the task still carry the original trace ID. Then temporarily remove the decorator to verify the test catches detached root spans. For Reactor, set `spring.reactor.context-propagation=auto`, call `.stream()`, and verify spans keep their parent across `publishOn`/`subscribeOn` thread hops.

### Testing MCP and Queues

For MCP HTTP, verify `spring.ai.tool` first, then confirm the MCP client request carries `traceparent` and the MCP server creates a span in the same trace if the transport supports it. For MCP STDIO, test correlation using agreed-upon metadata and accept that there is no default HTTP propagation.

For queue-based workflows, send `workflowId` and trace metadata per policy, run the consumer later, and verify the new trace can be traced back to the workflow. Do not treat two retry executions as "duplicate traces" merely because they share the same `workflowId`.

## Diagnosing Broken Traces or Missing Spans

| Symptom | Possible Cause | How to Check and Fix |
| --- | --- | --- |
| HTTP server span exists but no `spring.ai.chat.client` | `ChatClient` created bypassing auto-configured builder or missing observation registry | Inject `ChatClient.Builder`; if using a custom builder, pass the registry and customizers. |
| ChatClient span exists but no `spring.ai.tool` | Model didn't call a tool, tool execution disabled, custom manager missing registry, or callback ran outside manager | Check actual tool calls, manager wiring, and execution path. |
| Tool span exists but no HTTP client span | `RestClient.create()` / manually instantiated client, or uninstrumented SDK | Use the Boot-managed builder or instrument the actual SDK. |
| HTTP client span starts a new trace | Observation context lost before HTTP call | Check thread hops, Reactor context, and decorators. |
| Downstream span has a different trace | `traceparent` not sent/received or incompatible propagators | Capture HTTP headers, compare trace IDs, inspect gateway and server config. |
| No trace in Jaeger/Tempo despite traceId in logs | Sampling disabled, exporter failing, or collector/backend unreachable | Check sampler, endpoint/port, exporter logs, and collector. |
| Tool span uses old `tool_call ...` name | Using Spring AI 1.x or dashboard filtering by legacy naming | Check version and update queries/dashboards accordingly. |
| OpenAI streaming HTTP span not nested in model span | SDK thread switch drops context on a streaming path | Check provider/SDK docs; inspect model/tool spans independently. |
| Tool arguments/results missing | `include-content=false` by default | Correct security behavior; use redacted audit records if needed. |
| All spans named right but total latency looks wrong | Concurrent branches or overlapping spans | Analyze critical path; do not mechanically sum child span durations. |
| Logs missing traceId | Code ran outside scope, MDC not propagated, or log pattern altered | Check active span, MDC format, and `@Async`/Reactor propagation. |

## Step-by-Step Implementation Workflow

1. Lock the Spring AI BOM and Spring Boot version; verify whether the tool loop runs in `ChatModel` (1.x) or `ToolCallingAdvisor` (2.x).
2. Enable Spring Boot Actuator, the Micrometer Tracing bridge, and the right exporter; configure collector and sampling.
3. Build `ChatClient` from the auto-configured `ChatClient.Builder`; ensure the tool manager uses the same `ObservationRegistry`.
4. Attach local/MCP tools per request permissions; verify `spring.ai.tool` observations appear when the model calls tools.
5. Add custom observations at meaningful business boundaries such as `business.orders.lookup`, avoiding duplicating framework spans.
6. Use Boot-managed `RestClient.Builder`/`WebClient.Builder` for outbound HTTP and verify `traceparent` at target services.
7. Enable context propagation for `@Async`, executors, and Reactor whenever the application uses those execution paths.
8. Log `traceId`/`spanId` alongside filtered outcomes; retain conversation IDs/workflow IDs for durable business correlation.
9. Keep prompts, completions, tool arguments, and tool results out of traces by default; enforce cardinality, retention, and access controls.
10. Test the trace tree, cross-service propagation, error paths, async/MCP/queues, and sampling costs before going live.

When traces are linked properly, engineering teams can answer concrete questions: whether a request was slow due to the model or a business service, which tool ran, where a timeout occurred, and which logs belong to the same execution. Spring AI provides observations for the AI layer; Spring Boot and Micrometer connect them to HTTP spans; the application adds business observations and ensures context is preserved across thread, process, and message-queue boundaries.

## References

- [Spring AI 2.1 — Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI 1.0 — Observability and Attribute Differences](https://docs.spring.io/spring-ai/reference/1.0/observability/index.html)
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — ChatClient and Builder Configuration](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1 — Upgrade Notes on Tool Calling Span Names](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring Boot 3.5 — Tracing with Micrometer/OTLP](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html)
- [Spring Boot 3.5 — Observability and Context Propagation](https://docs.spring.io/spring-boot/3.5/reference/actuator/observability.html)
- [Spring Boot 4.2 — Tracing and OpenTelemetry Starter](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [Spring Boot 4.2 — Observability, @Async, and Reactor](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Micrometer Observation — API and Lifecycle](https://docs.micrometer.io/micrometer/reference/observation/introduction.html)
- [Micrometer Tracing — Creating Custom Observations](https://docs.micrometer.io/tracing/reference/configuring.html)
- [W3C Trace Context](https://www.w3.org/TR/trace-context/)
