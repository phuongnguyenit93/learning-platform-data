# Distinguishing Chat Streaming from Tools Returning Mono, Flux, or Future

In Spring AI, chat streaming and a tool returning an asynchronous type are two different concepts. Chat streaming describes how the application receives model responses incrementally. In contrast, `Mono`, `Flux`, `Future`, and `CompletableFuture` are Java types representing a deferred result or a stream of results. The fact that `ChatClient` can emit a `Flux` of model content does not mean a tool method is allowed to return a `Mono` or `Future` for Spring AI to wait on and unwrap automatically.

For standard Spring AI tools, callbacks execute under a synchronous contract and return a result serialized into a `String` for the tool calling loop. Reactive and asynchronous types such as `Mono`, `Flux`, `Future`, or `CompletableFuture` are not automatically subscribed, awaited, or unwrapped by `MethodToolCallback`. When a reactive service or background task is needed, the application must choose an appropriate conversion strategy and manage wait timeouts, errors, cancellation, and business results.

## After This Lesson, You Will Be Able To

- Distinguish a `ChatClient` streaming `Flux` from `Mono`, `Flux`, or `Future` declared as a tool return type.
- Explain how `ToolCallingAdvisor` coordinates chat streaming with the tool calling loop.
- Understand why a tool call is only executed after the model finishes emitting the tool call request.
- Recognize parameter and return type restrictions of `MethodToolCallback` and `FunctionToolCallback`.
- Write a streaming chat endpoint while keeping tools returning synchronous DTOs.
- Choose how to handle reactive dependencies or long-running tasks without returning publishers/futures directly from tools.
- Avoid blocking the event loop, hidden subscriptions, lost errors, and untracked tasks.
- Test streaming flows, tool execution, and asynchronous adapters.

## Two Distinct Data Flows

### Chat Streaming: Receiving Model Responses Chunk by Chunk

When calling `ChatClient` via its streaming API, Spring AI returns a publisher so the application receives parts of the model response:

- **`Flux<String>` `content()`:** generated text segments from the model.
- **`Flux<ChatResponse>` `chatResponse()`:** response chunks with metadata and generation structures.
- **`Flux<ChatClientResponse>` `chatClientResponse()`:** responses accompanied by `ChatClient` and advisor execution context.

Example:

~~~java
Flux<String> answer = chatClient.prompt()
        .user("Explain the status of order DH-1024")
        .stream()
        .content();
~~~

This `Flux` represents the output of the chat request. It lets the UI render content incrementally while the model is generating an answer. It is not the return type of a tool method.

A WebFlux endpoint can return that publisher to the browser:

~~~java
@RestController
public class AssistantController {

    private final ChatClient chatClient;
    private final OrderTools orderTools;

    public AssistantController(
            ChatClient chatClient,
            OrderTools orderTools) {
        this.chatClient = chatClient;
        this.orderTools = orderTools;
    }

    @GetMapping(
            value = "/assistant/stream",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    public Flux<String> stream(@RequestParam String question) {
        return chatClient.prompt()
                .user(question)
                .tools(orderTools)
                .stream()
                .content();
    }
}
~~~

In this example, the controller returns a `Flux` to stream chat content to the client. Tools are still registered separately via the `OrderTools` object. Returning a `Flux` from the controller does not change the method signature of the tools.

### Tool Result: A Value Sent Back to the Model

When the model requests a tool call, the application executes the callback and converts its return value into a string for conversation history. For method-based tools, the return value is typically a DTO, record, string, number, or any data type supported for serialization by Spring AI. For `FunctionToolCallback`, the function has synchronous input and output types.

Example:

~~~java
public record OrderStatus(
        String orderId,
        String status,
        String currentLocation
) {
}

@Component
public class OrderTools {

    private final OrderService orderService;

    public OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "Look up order status by order ID")
    public OrderStatus getOrderStatus(
            @ToolParam(description = "Order ID to look up")
            String orderId) {
        return orderService.getStatus(orderId);
    }
}
~~~

The tool returns a concrete `OrderStatus`. Spring AI converts this value into a tool result, sends it back to the model, and continues the conversation loop if the model needs to interpret the result.

## ChatClient Streaming Can Still Run the Tool-Calling Loop

In Spring AI 2.x, `ChatClient` auto-registers `ToolCallingAdvisor` to manage the tool calling loop. Both `call()` and `stream()` support this loop:

1. The advisor sends the prompt and tool definitions to the model.
2. The model returns content or requests one or more tools.
3. If there are complete tool calls, `ToolCallingManager` resolves and executes callbacks.
4. Tool results are added to conversation history.
5. The advisor sends the updated history to the model.
6. Iterations continue until the model returns a response without tool calls.

~~~mermaid
sequenceDiagram
    participant UI as Browser
    participant CC as ChatClient
    participant TA as ToolCallingAdvisor
    participant LLM as Chat Model
    participant TM as ToolCallingManager
    participant Tool as ToolCallback

    UI->>CC: Send question
    CC->>TA: stream()
    TA->>LLM: Prompt + tool definitions
    LLM-->>TA: Response chunks
    TA-->>UI: Text chunks (if any)
    LLM-->>TA: Complete tool call
    TA->>TM: Execute tool call
    TM->>Tool: call(input)
    Tool-->>TM: Serialized result
    TM-->>TA: Tool execution result
    TA->>LLM: History + tool result
    LLM-->>TA: Next answer chunks
    TA-->>UI: Final content Flux
~~~

The key distinction is that model streaming and tool execution occur within the same request under different contracts. The model may emit several chunks before requesting a tool. Once the tool call is complete, the application executes the callback. Afterward, the model can resume streaming the answer within the same chat stream.

## Streaming Tool Calls Have Incomplete Parts

Some providers can stream tool call arguments while the model generates them. Spring AI represents each piece as a `ToolCallPart` marked partial. Providers listed in current docs include Anthropic, OpenAI Chat Completions and Responses, Amazon Bedrock Converse, and DeepSeek.

For example, the model is constructing a call:

~~~json
{
  "name": "getOrderStatus",
  "arguments": {
    "orderId": "DH-1024"
  }
}
~~~

During streaming, the application may receive fragments such as:

~~~text
{"order
Id":
"DH-1024"
}
~~~

An individual fragment is usually not valid JSON yet. Never treat an individual delta as complete arguments to invoke a tool. Spring AI only considers a tool call complete once all call information has been received. `ToolCallingManager` does not execute partial `ToolCallPart` elements.

If you need to show tool call progress in the UI, inspect response parts via `chatResponse()` or `ChatClientResponse` and display only a "model is preparing to call tool" state. Never display partial JSON as a confirmed business result.

~~~java
chatClient.prompt()
        .user("Look up the status of order DH-1024")
        .tools(orderTools)
        .stream()
        .chatResponse()
        .subscribe(response -> {
            // You can read metadata and response parts here.
            // Only process tool calls when the response contains a complete call.
        });
~~~

Tool call deltas do not carry ordinary text content. Consequently, `stream().content()` does not emit tool-call argument fragments as text. If the UI needs to display tool invocation progress, use a metadata-rich response type and check whether your provider supports streaming tool-call arguments.

## Why Are Mono, Flux, and Future Not Tool Return Types?

A tool method is converted into a `MethodToolCallback`. Method return types must be representable as data that the converter can serialize. Spring AI does not automatically subscribe to `Mono`/`Flux` or call `get()`/`join()` on `Future` and `CompletableFuture` to obtain the final value.

The following example is not a supported tool signature:

~~~java
@Component
public class OrderTools {

    @Tool(description = "Look up order status")
    public Mono<OrderStatus> getOrderStatus(String orderId) {
        return orderClient.getStatus(orderId);
    }
}
~~~

The method returns `Mono<OrderStatus>`, which is a publisher that may emit a value in the future. The tool callback does not subscribe to that publisher to wait for `OrderStatus`. The result sent back to the model must be a completed business value, not an object describing a reactive pipeline.

Similarly, the following signatures are not supported as method-based tool return types:

~~~java
@Tool
public Flux<OrderEvent> watchOrder(String orderId) {
    return orderEventService.watch(orderId);
}

@Tool
public CompletableFuture<OrderStatus> getStatusAsync(String orderId) {
    return orderService.getStatusAsync(orderId);
}

@Tool
public Future<OrderStatus> getStatusFuture(String orderId) {
    return executor.submit(() -> orderService.getStatus(orderId));
}
~~~

Restricted types include:

| Type | Number of values represented | Why not use as tool return type |
|---|---|---|
| `Mono<T>` | Zero or one value | It is a publisher, not a completed DTO |
| `Flux<T>` | Zero, one, or many values | It is a stream; a standard tool result requires one serializable outcome |
| `Future<T>` | One future result | Framework does not await Futures automatically |
| `CompletableFuture<T>` | One future result | Framework does not await or compose futures automatically |
| `Flow<T>` | Reactive element sequence | Not unwrapped by `MethodToolCallback` into a tool result |

These restrictions apply to both method-based tools and function-based tools per the documented contract. `FunctionToolCallback` accepts synchronous `Function`, `Supplier`, `Consumer`, or `BiFunction`; setting output type `O` to `Mono<T>` or `Future<T>` does not make the callback an asynchronous API.

### Distinguishing Future from DTO

A DTO describes data that already exists:

~~~java
public record OrderStatusResult(
        String orderId,
        String status,
        Instant updatedAt
) {
}
~~~

A Future describes a computation that will yield a result later:

~~~java
CompletableFuture<OrderStatusResult> pendingResult;
~~~

The model needs the data inside `OrderStatusResult` to answer the user. It cannot interpret a `CompletableFuture` or know when a future completes. The application must coordinate the computation and place only concrete results into the tool result.

## FunctionToolCallback Also Uses a Synchronous Contract

`FunctionToolCallback` builds tools from `Function`, `Supplier`, `Consumer`, or `BiFunction`. These functional interfaces have execution methods that return a direct Java value.

Example:

~~~java
public record OrderLookupRequest(String orderId) {
}

public record OrderLookupResult(
        String orderId,
        String status
) {
}

Function<OrderLookupRequest, OrderLookupResult> lookupFunction =
        request -> orderService.lookup(request.orderId());

ToolCallback lookupTool = FunctionToolCallback
        .builder("lookupOrder", lookupFunction)
        .description("Look up order by ID")
        .inputType(OrderLookupRequest.class)
        .build();
~~~

The output is `OrderLookupResult`, not `Mono<OrderLookupResult>`. Once the function returns, `FunctionToolCallback` passes the result through the tool result converter and returns a `String` to the tool calling flow.

Do not declare:

~~~java
Function<OrderLookupRequest, Mono<OrderLookupResult>> lookupFunction;
~~~

Merely switching `Function` to `BiFunction` or `Supplier` does not change this rule. Those interfaces still execute synchronously under `FunctionToolCallback`'s contract.

## Using Reactive Services Inside a Tool

An application may use `WebClient`, R2DBC, or reactive services in its business layer. That does not mean tool methods are allowed to return publishers. There are three common design approaches depending on requirements.

### When the Result Is Needed Immediately in the Same Conversation Turn

If the model needs complete data to continue answering, the tool must return a concrete DTO. The service can use a synchronous adapter with an explicit timeout to fetch the result from the reactive dependency.

Illustrative example for an application where tool callbacks are confirmed to run on an appropriate worker thread:

~~~java
@Service
public class OrderLookupService {

    private final WebClient webClient;

    public OrderLookupService(WebClient webClient) {
        this.webClient = webClient;
    }

    public OrderStatus getStatus(String orderId) {
        return webClient.get()
                .uri("/orders/{id}/status", orderId)
                .retrieve()
                .bodyToMono(OrderStatus.class)
                .block(Duration.ofSeconds(3));
    }
}
~~~

The tool calls the service and returns a concrete result:

~~~java
@Tool(description = "Look up order status")
public OrderStatus getOrderStatus(String orderId) {
    return orderLookupService.getStatus(orderId);
}
~~~

The `.block()` call is strictly an adapter from a reactive dependency to the synchronous tool contract. You must enforce a timeout and ensure this operation never blocks the Reactor Netty event loop. Do not use `.block()` casually on a WebFlux request thread; if execution could run on the event loop, offload the entire blocking call to a bounded worker executor or redesign the invocation path.

Simply calling `.subscribe()` inside a tool and returning immediately is also wrong:

~~~java
@Tool
public String refreshOrder(String orderId) {
    orderClient.refresh(orderId)
            .subscribe();

    return "Refresh started";
}
~~~

This causes the tool result to return before the work finishes. Subsequent errors may never reach the tool-calling loop, and the model receives no confirmed status data. Only use fire-and-forget if the domain genuinely models accepting a job and returning a tracking ID.

### When the Task Is Long-Running: Return a Job ID

If a task takes many seconds or minutes, do not hold the tool calling loop open waiting on a `Future`. The tool can submit work to a queue or job service and return a DTO containing a job ID.

~~~java
public record JobAccepted(
        String jobId,
        String status
) {
}

public record ReportStatus(
        String jobId,
        String status,
        String downloadUrl
) {
}
~~~

Tool that initiates the job:

~~~java
@Component
public class ReportTools {

    private final ReportJobService reportJobService;

    public ReportTools(ReportJobService reportJobService) {
        this.reportJobService = reportJobService;
    }

    @Tool(description = "Start generating a report and return a tracking ID")
    public JobAccepted startReport(ReportRequest request) {
        return reportJobService.submit(request);
    }

    @Tool(description = "Check report generation status by job ID")
    public ReportStatus getReportStatus(String jobId) {
        return reportJobService.getStatus(jobId);
    }
}
~~~

The first tool returns `JobAccepted` immediately—for example `jobId=job-812` and `status=QUEUED`. A separate worker processes the report in the background. The model can inform the user that the report is being generated or invoke `getReportStatus` in a subsequent turn when checking status.

Benefits of the job pattern:

- Avoids holding chat requests open during long-running work.
- Tool results carry clear status and tracking IDs.
- Status checks can be retried safely without re-triggering the job.
- Jobs can be canceled or reconciled via business APIs.
- The UI can use a dedicated endpoint to stream job progress if needed.

Do not return `Future<JobAccepted>` from the tool. The job service may use `Future`, queues, or reactive pipelines internally, but the tool returns a concrete DTO for Spring AI to serialize.

### When a Truly Reactive Workflow Is Needed

If business logic needs to combine multiple publishers, propagate subscription cancellation, manage backpressure, or fan out over streams, place the reactive workflow at the application layer. Let the endpoint orchestrate reactive steps and invoke models/tools only at boundaries supported by Spring AI's contract.

Do not assume `ToolCallingManager` or `ToolCallback` will automatically turn the whole tool loop reactive just because the controller returns a `Flux`. If a fully asynchronous tool dispatcher is needed, the application must own that orchestration and map tool calls to reactive operations under its own contract. When driving the loop manually, the application must also manage conversation history, errors, cancellation, observability, and iteration limits.

## Streaming Does Not Mean Tools Execute in Parallel

A `Flux` of chat responses represents chunks emitted over time. It does not dictate whether multiple tool calls in a single response run concurrently, nor does it make callbacks non-blocking.

Distinguish three mechanisms:

| Mechanism | Role |
|---|---|
| Chat streaming | Emits model content or metadata chunk by chunk |
| Tool calling loop | Receives complete tool calls, executes callbacks, and returns results to the model |
| Tool/service concurrency | Determines whether business tasks run sequentially, in parallel, or via queues |

If a response contains multiple tool calls, handling depends on `ToolCallingManager` and execution configuration. Never infer that because chat output is a `Flux`, all tools run in parallel. If concurrent execution is needed, explicitly design concurrency bounds, timeouts, rate limits, and cancellation for business services.

For background tasks, use bounded executors or queues. Avoid spawning unbounded threads or calling `subscribe()` without tracking lifecycle. Collect metrics for active jobs, queued jobs, errors, and completion times.

## Blocking and Reactive Code in the Same Application

Spring AI 2.1.0 documentation distinguishes two processing paths:

- Streaming chat is supported only via the reactive stack.
- Non-streaming chat uses the servlet stack.
- Built-in advisors have blocking paths for `call` and non-blocking paths for `stream`.
- Tool calling remains imperative and can create blocking workflows.

This means an application can stream model responses while still having synchronous tool execution segments. If a tool method calls blocking JDBC or a blocking HTTP client, tool execution still holds a thread until the method returns.

Operational guidelines:

- Do not call `block()` on the Reactor Netty event loop.
- Do not use unbounded `Future.get()` or `CompletableFuture.join()`.
- Set per-dependency timeouts and an overall request deadline.
- When running blocking I/O in a reactive app, offload to a bounded scheduler/executor at a controlled boundary.
- For long-running tasks, return a job ID instead of holding tool calls open indefinitely.
- Track cancellation and ensure write operations are idempotent.

Do not force every service to become reactive just to stream chat. Choose the I/O model suited to the execution layer and how tool callbacks are invoked.

## Handling Errors and Timeouts When Bridging Async to Sync

When a tool must wait on a reactive dependency or future, explicitly define:

- Maximum wait timeout for a single wait.
- Timeout behavior: throw an exception or return an appropriate business status.
- Behavior when the caller cancels the request.
- How upstream errors are handled.
- Whether retries are allowed.
- Whether write operations carry an idempotency key.

For example, with `Future`, if the application must await a result to return in the same turn, use a bounded timeout and handle interruption:

~~~java
public OrderStatus awaitStatus(
        Future<OrderStatus> future,
        Duration timeout) {

    try {
        return future.get(
                timeout.toMillis(),
                TimeUnit.MILLISECONDS
        );
    }
    catch (TimeoutException ex) {
        future.cancel(true);
        throw new OrderLookupTimeoutException(ex);
    }
    catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new OrderLookupInterruptedException(ex);
    }
    catch (ExecutionException ex) {
        throw new OrderLookupException(ex.getCause());
    }
}
~~~

This is internal service adapter logic, not a tool signature. The tool still calls `awaitStatus` and returns a concrete `OrderStatus`. `cancel(true)` only sends an interrupt request; it does not guarantee that the task or remote server has stopped. For write operations, a timeout does not prove the server has not committed, so idempotency or reconciliation is mandatory.

If the operation's outcome cannot be determined, return an unknown status with a tracking ID rather than reporting success or retrying blindly.

## When Should You Control the Tool Loop Yourself?

`ChatClient` with `ToolCallingAdvisor` is the default choice when you want the framework to manage the tool calling loop. The application can use `.stream()` to receive model chunks while retaining built-in tool execution.

Driving the loop yourself is appropriate when you need to:

- Decide explicitly when each tool call executes.
- Integrate a reactive workflow outside the callback contract.
- Emit custom per-iteration progress events.
- Stop or redirect the workflow based on external signals.
- Manage approvals, cancellation, or job states at the orchestration layer.

In Spring AI 2.x, you can disable `ToolCallingAdvisor` auto-registration per request with `AdvisorParams.toolCallingAdvisorAutoRegister(false)`, then read tool calls from `ChatResponse` and invoke `ToolCallingManager` to run callbacks. However, `ToolCallback` still has a synchronous `call()` contract. If you want truly reactive `Mono` or `Future` execution, manage your own dispatcher/loop outside `ToolCallback` rather than expecting `ToolCallingManager` to unwrap publishers.

Driving the loop manually makes the application responsible for managing conversation history, appending tool results, enforcing loop limits, error handling, and observability. Only choose it when the workflow genuinely needs that level of control.

## Common Mistakes

- **Confusing chat `Flux<String>` with tool `Flux<T>`:** one is the model response stream, the other is a dependency publisher. Standard tool callbacks do not return publishers.
- **Assuming Spring AI auto-subscribes to `Mono`:** `MethodToolCallback` does not subscribe to or unwrap reactive return types.
- **Assuming the framework awaits `Future`:** `Future` and `CompletableFuture` are not automatically awaited for tool results.
- **Calling `subscribe()` and returning "done":** the tool result returns before the work finishes, and subsequent errors can be silently lost.
- **Calling `block()` on the event loop:** can stall all other requests sharing that event loop.
- **Calling `Future.get()` without a timeout:** a tool can hold requests and threads indefinitely.
- **Assuming `stream()` runs tools in parallel:** streaming and concurrency are independent mechanisms.
- **Using partial tool-call deltas as input:** argument fragments are unlikely to be valid JSON and are not complete tool calls.
- **Creating unbounded threads for background jobs:** the system can exhaust resources when many requests submit jobs concurrently.
- **Retrying write operations after timeout without idempotency:** the server may have already committed, causing duplicate data or transactions.
- **Driving the loop manually but forgetting to append history:** the model never sees prior tool results and may repeat calls or answer inaccurately.

## Testing Streaming and Tool Return Types

Test streaming endpoints, tool callbacks, and async adapters separately.

Cases to cover:

- Endpoint returns `Flux<String>` and emits content across multiple chunks.
- Streaming endpoint still executes tools and feeds tool results back to the model before emitting the final answer.
- Tool method returns a DTO that serializes properly.
- Methods returning `Mono`/`Flux`/`Future` are not used as tool return types.
- Partial `ToolCallPart` elements do not trigger callbacks.
- Complete tool calls execute only once per valid ID/invocation.
- Reactive dependencies convert into DTOs within bounded timeouts.
- Timeouts and interruptions map to safe errors.
- Background jobs return `JobAccepted` immediately and status can be queried.
- Subscription cancellation leaves no unmanaged background tasks behind.
- Concurrent requests do not exhaust the bounded executor.
- Retried write operations reuse the same idempotency key.

Example test for a streaming endpoint using `WebTestClient`:

~~~java
import org.springframework.test.web.reactive.server.FluxExchangeResult;
import reactor.test.StepVerifier;

@Test
void shouldStreamChatContent() {
    FluxExchangeResult<String> result = webTestClient.get()
            .uri("/assistant/stream?question=Hello")
            .accept(MediaType.TEXT_EVENT_STREAM)
            .exchange()
            .expectStatus().isOk()
            .expectHeader()
            .contentTypeCompatibleWith(MediaType.TEXT_EVENT_STREAM)
            .returnResult(String.class);

    StepVerifier.create(result.getResponseBody())
            .expectNextCount(1)
            .thenCancel()
            .verify();
}
~~~

This test verifies the endpoint actually emits chunks over the response stream. To verify the full answer, replace `thenCancel()` with assertions on final content and `verifyComplete()`.

Example test for a service converting a reactive dependency into a DTO:

~~~java
@Test
void shouldReturnConcreteOrderStatus() {
    OrderStatus expected = new OrderStatus(
            "DH-1024",
            "IN_TRANSIT",
            "Da Nang"
    );

    when(orderClient.getStatus("DH-1024"))
            .thenReturn(Mono.just(expected));

    OrderStatus actual = orderService.getStatus("DH-1024");

    assertThat(actual).isEqualTo(expected);
}
~~~

These examples require mocking `ChatClient`/`WebClient` and configuring project-appropriate test contexts. For tool callbacks, verify `ToolDefinition` and the resulting `String` after the converter serializes the DTO. You do not need to call a real model just to verify that a tool method returns the expected DTO.

## Pre-Release Checklist

- [ ] Distinguished chat output `Flux` from tool return types.
- [ ] Streaming endpoints use `.stream().content()` or `.stream().chatResponse()` appropriately.
- [ ] Tool methods return Spring AI-supported DTOs/values, never `Mono`, `Flux`, or `Future`.
- [ ] `FunctionToolCallback` uses synchronous `Function`/`Supplier`/`Consumer`/`BiFunction`.
- [ ] Partial tool-call arguments are never executed before completion.
- [ ] Reactive dependencies have explicit adapters and bounded timeouts when same-turn results are required.
- [ ] Reactor event loop is never blocked.
- [ ] Long-running tasks use job IDs or managed background workflows.
- [ ] Cancellation, retries, and idempotency are designed per business rules.
- [ ] Concurrency is bounded and monitored with metrics.
- [ ] Tests cover streaming, tool results, timeouts, and job status.

## Design Takeaways

`ChatClient.stream()` returns a `Flux` of model response chunks. It can stream text content, metadata, and parts of tool call arguments while the model generates a response. `ToolCallingAdvisor` still manages the tool calling loop and executes tool calls only once calls are complete.

`MethodToolCallback` and `FunctionToolCallback` do not automatically subscribe to `Mono`/`Flux` or await `Future`/`CompletableFuture`. Standard tools must return a concrete value for the converter to turn into a `String` sent back to the model. If a dependency is reactive, convert it in a controlled manner to a synchronous DTO with appropriate timeouts and threads; if a task is long-running, return a job ID and track it via a background workflow. Chat streaming, tool return types, and concurrency must be designed as three separate concerns.

Loop examples in this lesson target Spring AI 2.1.0, where `ChatClient` uses `ToolCallingAdvisor` to manage tool execution. Spring AI 1.x placed the execution loop inside each `ChatModel`, yet the `Mono`, `Flux`, `Future`, and `CompletableFuture` return-type restrictions were still documented for both method-based and function-based tools.

## References

- [Spring AI 2.1.0 Reference — ChatClient Streaming](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 Reference — Tool Calling Loop and Streaming Tool Call Arguments](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 Reference — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 1.0 Reference — Method and Function Tool Limitations](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
