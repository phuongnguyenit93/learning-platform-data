# Handling Both Synchronous Call and Streaming Paths

When extending advisors in Spring AI, a feature that works with `ChatClient.call()` is not guaranteed to work with `ChatClient.stream()`. The synchronous path operates on a single complete response; the streaming path emits multiple data chunks over time. If an advisor intercepts only the synchronous path, it may skip streaming flows. If you apply synchronous handling to a `Flux`, it may break incremental emission, increase latency, cause stream errors, or corrupt the tool calling loop.

In the **SPRING_AI_TOOL_CALLING** module, this matters even more: the model can request tools via `@Tool` or `ToolCallback`, the application executes tools through `ToolCallingManager`, and then returns results to the model. A custom advisor used for event recording, policy limits, request adjustment, or result observation must handle both modes properly and respect execution authority controlled by the application.

This article uses the **Spring AI 2.1.0** API: `CallAdvisor`, `StreamAdvisor`, `BaseAdvisor`, `ToolCallingAdvisor`, `ChatClientRequest`, and `ChatClientResponse`. Examples focus on `ChatClient` orchestration. Details in Spring AI 1.x branches may differ, especially because Spring AI 2.x moved the tool calling loop from `ChatModel` into `ToolCallingAdvisor`.

## 1. Distinguishing Synchronous and Streaming Paths

Two typical invocation styles:

~~~java
// Synchronous: receives the answer after completion.
String answer = chatClient.prompt()
    .user("Where is order ORD-8F31A2?")
    .tools(orderTools)
    .call()
    .content();

// Streaming: receives content chunks as they are emitted.
Flux<String> contentStream = chatClient.prompt()
    .user("Where is order ORD-8F31A2?")
    .tools(orderTools)
    .stream()
    .content();
~~~

On the synchronous path, `.call()` waits for the response, and `.content()` returns the content extracted from it. On the streaming path, `.stream().content()` returns a `Flux<String>`; the stream executes when subscribed. These two snippets can yield the same final content but **do not share the same lifecycle**.

| Aspect | Synchronous `call()` | Streaming `stream()` |
|---|---|---|
| Advisor API | `CallAdvisor` | `StreamAdvisor` |
| Method | `adviseCall(...)` | `adviseStream(...)` |
| Chain | `CallAdvisorChain.nextCall(...)` | `StreamAdvisorChain.nextStream(...)` |
| Result type at advisor | `ChatClientResponse` | `Flux<ChatClientResponse>` |
| Observation timing | When the full response arrives | As each chunk emits; plus complete/error/cancel |
| Typical handling | Validate request, invoke chain, observe response | Transform/tap Flux without breaking streaming |
| Risks | Timeout, exceptions, repeated calls | Blocking event-loop, multiple subscriptions, missed cancellation, collecting entire stream |

**Note:** streaming answer content does not mean a Java callback declared with `@Tool` automatically becomes a reactive tool. Many tools have synchronous methods calling REST/SDKs; the tool calling loop can execute the tool and then continue streaming the answer. Distinguish streaming on the model–client connection from the execution model of business services.

## 2. Advisor Interfaces in Spring AI

Spring AI 2.1.0 places these interfaces in package `org.springframework.ai.chat.client.advisor.api`.

~~~java
public interface CallAdvisor extends Advisor {
    ChatClientResponse adviseCall(
        ChatClientRequest request,
        CallAdvisorChain chain
    );
}

public interface StreamAdvisor extends Advisor {
    Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain
    );
}
~~~

To pass execution to the next advisor or chat model, call:

~~~java
// Synchronous path
ChatClientResponse result = callChain.nextCall(request);

// Streaming path
Flux<ChatClientResponse> chunks = streamChain.nextStream(request);
~~~

`ChatClientRequest` holds the `Prompt` along with `context` for the advisor chain. `ChatClientResponse` wraps the model response and chain context. `getOrder()` on `Advisor` governs advisor ordering; `getName()` provides a name for logs/observability.

An advisor may implement only `CallAdvisor` or only `StreamAdvisor` if its behavior genuinely applies to only one mode. However, if the same `ChatClient` serves both synchronous REST and SSE streaming, shared policies such as access control, business limits, and auditing should be implemented for both paths.

## 3. Execution Model of the Advisor Chain

Each advisor can inspect/transform the request, call the next advisor, and then process the response. The chain operates like a stack:

~~~mermaid
sequenceDiagram
    participant U as Application
    participant A as Advisor A (lower order)
    participant B as Advisor B (higher order)
    participant M as ChatModel
    U->>A: Request
    A->>B: nextCall / nextStream
    B->>M: nextCall / nextStream
    M-->>B: Response or Flux chunks
    B-->>A: Response or Flux chunks
    A-->>U: Result
~~~

**Lower order values run first** on the request path and last on the response path. If two advisors share the same order, do not rely on their relative ordering.

With streaming, the response direction is a publisher, not an already materialized value. Advisor A only receives a `Flux` from B; chunks arrive after subscription. Therefore, operations that must occur as each chunk arrives must live inside the reactive pipeline.

Contrasting example:

~~~java
// Synchronous: statement after nextCall runs once response is available.
ChatClientResponse response = chain.nextCall(request);
audit.recordCompletion();
return response;

// Streaming: statement after nextStream runs when the Flux is assembled,
// potentially before the first chunk or before any subscription.
Flux<ChatClientResponse> flux = chain.nextStream(request);
audit.recordCompletion(); // WRONG if intending to record when stream completes.
return flux;
~~~

On the streaming path, use `doOnComplete` when the stream succeeds or `doFinally` when handling complete, error, and cancel together.

## 4. Role of ToolCallingAdvisor on Both Paths

In Spring AI 2.1.0, `DefaultChatClient` automatically registers a `ToolCallingAdvisor` unless explicitly disabled. This advisor implements both `CallAdvisor` and `StreamAdvisor`, and also carries the `ToolAdvisor` marker so the framework ensures only one advisor owns the tool calling loop in the chain.

High-level processing loop:

~~~mermaid
flowchart TD
    A["ChatClient.call() or .stream()"] --> B[ToolCallingAdvisor]
    B --> C[Send definitions to model]
    C --> D{Model requests tool?}
    D -- No --> E[Return final response/stream]
    D -- Yes --> F[ToolCallingManager selects and runs ToolCallback]
    F --> G[Append ToolResponseMessage to history]
    G --> C
~~~

The synchronous and streaming paths share the **same business responsibilities**: preserving tool call IDs, executing callbacks under authenticated permissions, appending results into history, and continuing until the model stops requesting tools. They differ in how response chunks are received and when a complete tool call is identified.

### Relationship with Custom Advisors

A standard observing advisor implements only `CallAdvisor`/`StreamAdvisor` and lets `ToolCallingAdvisor` manage the tool loop. Do not mark an observing advisor with `ToolAdvisor`, because that marker is reserved for an advisor that actually replaces tool orchestration.

If the application adds **two** `ToolAdvisor` implementations, the framework refuses to build the chain to prevent tools from being executed twice.

## 5. Example: An Advisor Observing Both Call and Stream

Suppose the application wants to record processing duration and chunk counts to track service quality without logging user content, arguments, or tool results. The following advisor works in both modes.

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.core.Ordered;

import reactor.core.publisher.Flux;

public final class ToolLifecycleAdvisor
        implements CallAdvisor, StreamAdvisor {

    private static final Logger log =
        LoggerFactory.getLogger(ToolLifecycleAdvisor.class);

    @Override
    public String getName() {
        return "tool-lifecycle";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        long started = System.nanoTime();
        try {
            ChatClientResponse response = chain.nextCall(request);
            log.info(
                "mode=call outcome=success elapsedMs={}",
                elapsedMs(started)
            );
            return response;
        }
        catch (RuntimeException error) {
            log.warn(
                "mode=call outcome=error type={} elapsedMs={}",
                error.getClass().getSimpleName(),
                elapsedMs(started)
            );
            throw error;
        }
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        return Flux.defer(() -> {
            long started = System.nanoTime();
            AtomicLong chunkCount = new AtomicLong();

            return chain.nextStream(request)
                .doOnNext(chunk -> chunkCount.incrementAndGet())
                .doOnError(error -> log.warn(
                    "mode=stream errorType={}",
                    error.getClass().getSimpleName()
                ))
                .doFinally(signal -> log.info(
                    "mode=stream termination={} chunks={} elapsedMs={}",
                    signal,
                    chunkCount.get(),
                    elapsedMs(started)
                ));
        });
    }

    private static long elapsedMs(long started) {
        return TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - started
        );
    }
}
~~~

Explanation of decisions in the example:

- `adviseCall` calls `chain.nextCall(request)` exactly once, returns the original `ChatClientResponse`, and rethrows exceptions.
- `adviseStream` returns `Flux<ChatClientResponse>`, does not `block()`, does not `collectList()`, and does not `subscribe()` itself.
- `Flux.defer` initializes the counter and start timestamp **per subscription**, avoiding shared counter state across requests.
- `doOnNext` only counts chunks without mutating output or logging sensitive data.
- `doOnError` receives error details; `doFinally` runs on complete, error, **or cancel**.
- `Ordered.HIGHEST_PRECEDENCE + 400` places the advisor **inside** the default `ToolCallingAdvisor` (order +300), allowing it to observe every model-call round of the tool loop.

This is an observing advisor, not a tool executor. Permission checks, validation, and business error handling still live in callbacks or application services.

## 6. Registering the Advisor and Invoking Both Modes

Use a `ChatClient` with the newly created advisor:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(new ToolLifecycleAdvisor())
    .build();
~~~

Tools can be an object containing `@Tool` methods:

~~~java
public final class OrderTools {

    private final OrderService orderService;

    public OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(
        description = "Look up order status that the user is authorized to view"
    )
    public OrderStatusResult getOrderStatus(
            @ToolParam(description = "Order number")
            String orderNumber,
            ToolContext toolContext) {

        Actor actor = verifiedActor(toolContext);
        return orderService.getAuthorizedStatus(
            actor, orderNumber
        );
    }
}
~~~

`OrderService`, `Actor`, and `verifiedActor(...)` are illustrative business components. `Actor` must be constructed from server-side authentication data; never ask the model to supply roles or tenants inside JSON arguments.

~~~java
// Synchronous call
String answer = chatClient.prompt()
    .user("Check status of order ORD-8F31A2")
    .tools(orderTools)
    .toolContext(Map.of("actor", authenticatedActor))
    .call()
    .content();

// Streaming call
Flux<String> answerFlux = chatClient.prompt()
    .user("Check status of order ORD-8F31A2")
    .tools(orderTools)
    .toolContext(Map.of("actor", authenticatedActor))
    .stream()
    .content();
~~~

The same tool and advisor are used across both calls. In a WebFlux controller, you can return `answerFlux` to the client as SSE and let the framework manage subscription, cancellation, and connection lifecycle.

Note: `.tools(...)` adds per-request tools to `.defaultTools(...)` configured on the client rather than replacing them. For tools with side effects or special privileges, expose them only within the appropriate request scope.

## 7. When to Use BaseAdvisor Instead of Both Interfaces?

`BaseAdvisor` extends both `CallAdvisor` and `StreamAdvisor`. It provides shared `before(...)` and `after(...)` methods for modifying requests or inspecting aggregated responses, reducing duplicated code.

~~~java
public final class PromptTagAdvisor implements BaseAdvisor {

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request,
            AdvisorChain chain) {

        Prompt updated = request.prompt().augmentUserMessage(
            "Present the order status concisely and clearly."
        );

        return request.mutate()
            .prompt(updated)
            .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response,
            AdvisorChain chain) {

        return response;
    }
}
~~~

`BaseAdvisor` fits when logic only transforms requests and processes the aggregated response without needing per-chunk control. Its default implementation covers both paths using an appropriate scheduler for streaming.

When you need stream control, per-chunk observation, custom complete/error/cancel handling, or deliberate retries, implement both `CallAdvisor` and `StreamAdvisor` directly as in `ToolLifecycleAdvisor`.

**Do not confuse:** `BaseAdvisor.after(...)` in streaming mode processes an aggregated response; it does not automatically run once per chunk. If you need to observe individual fragments to push status updates to a UI, use `StreamAdvisor.adviseStream(...)`.

## 8. Choosing Inside vs. Outside the Tool Loop

Advisor ordering affects not only before/after order, but also whether the advisor observes **a single user request** or **each model-call round** inside tool calling.

Spring AI 2.1.0 sets `ToolCallingAdvisor.DEFAULT_ORDER` at `Ordered.HIGHEST_PRECEDENCE + 300`.

| Custom advisor order | Position relative to tool loop | Behavior |
|---|---|---|
| Less than +300, e.g., +100 | Outside | Tends to see initial request and final result after the whole tool loop |
| Greater than +300, e.g., +400 | Inside | Runs every time `ToolCallingAdvisor` calls down to the model in the tool loop |
| Equal to +300 | Order not guaranteed | Avoid |

Example user query: "Check inventory then calculate shipping". The model may call `lookupInventory` in round one, `calculateShipping` in round two, and answer in round three.

~~~text
Outer Advisor (+100)
  ToolCallingAdvisor (+300)
    Inner Advisor (+400): model iteration #1 -> lookupInventory
    Tool execution -> ToolResponseMessage
    Inner Advisor (+400): model iteration #2 -> calculateShipping
    Tool execution -> ToolResponseMessage
    Inner Advisor (+400): model iteration #3 -> final answer
Outer Advisor receives final result
~~~

Therefore:

- Count **user requests**: place the advisor outside the tool loop.
- Count **model calls / observe tool-call intent**: place the advisor inside the tool loop.
- Measure **total task duration**: measure outside.
- Measure **per-model-round duration**: measure inside.
- Control **tool execution**: place authorization in the tool/application service, not relying on a logging advisor.

Note that an advisor outside the loop may not see intermediate tool call messages in the final response. You cannot accurately infer all intermediate rounds from the final response without inner instrumentation.

## 9. Streaming Is Incremental Data, Not a Complete Response

When the model streams text, received `ChatClientResponse` objects may contain short text fragments, metadata, or tool-call deltas. Never assume each chunk is a complete sentence or a complete JSON object.

Example content:

~~~text
chunk 1: "Order "
chunk 2: "ORD-8F31A2 "
chunk 3: "is currently "
chunk 4: "shipping."
~~~

If an advisor wants to inspect output strings to detect sensitive data or JSON structure, it cannot evaluate each chunk independently assuming a chunk holds a whole word, sentence, or document. Data can be split across any boundary.

There are three processing patterns:

1. **Observe per chunk**: count, record metrics, emit progress events, pass stream through unchanged.
2. **Aggregate to read the result**: use an aggregator if a final report is needed while still returning a stream.
3. **Stateful transformation**: requires an incremental parser or bounded buffer, especially if format/PII checking is required.

If a task requires reviewing the entire content before sending it to the user, raw token-by-token streaming may not meet that requirement. Choose an appropriate moderation flow or defer emission until enough data is available to decide.

## 10. Observing the Final Result Without Blocking Streaming

Spring AI provides `ChatClientMessageAggregator` to aggregate `ChatClientResponse` chunks into a single response for end-of-round reading/recording without forcing the application to call `collectList()`.

Example inside a `StreamAdvisor`:

~~~java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    Flux<ChatClientResponse> source = chain.nextStream(request);

    return new ChatClientMessageAggregator()
        .aggregateChatClientResponse(
            source,
            complete -> audit.recordSafeSummary(complete)
        );
}
~~~

`audit.recordSafeSummary(...)` is an illustrative application API; it should only extract safe metadata such as response finish reason or whether tool calls were present, never arbitrarily logging raw prompts/arguments/results.

The aggregator is useful when you want to observe the **aggregated response**. It is not where you execute tool calls yourself. In `ToolCallingAdvisor`'s streaming loop, the framework is responsible for aggregating the chunks needed to detect **complete tool calls** and then running `ToolCallingManager`.

If you only need chunk counts and duration metrics, `doOnNext` / `doFinally` are lighter. If the aggregation callback is CPU- or memory-intensive, account for output size and resource limits.

## 11. Streaming Tool Call Arguments: Handling Partial and Complete

Some models/providers support emitting fragments of tool-call arguments. Spring AI 2.1.0 puts such fragments in `ToolCallPart` marked with `StreamingParts.isPartial(part)`.

Example while the model is generating arguments:

~~~text
partial 1: {"order
partial 2: Number":"ORD
partial 3: -8F31A2"}
complete: {"orderNumber":"ORD-8F31A2"}
~~~

Partial fragments are **not a complete tool call**. They may not form valid JSON, and must not be executed via `ToolCallingManager`. Spring AI only processes complete calls according to the tool calling contract.

Example tracking progress in a UI:

~~~java
chatClient.prompt()
    .user("Check order ORD-8F31A2")
    .tools(orderTools)
    .stream()
    .chatResponse()
    .subscribe(response ->
        response.getResults().forEach(generation -> {
            for (MessagePart part : generation.getOutput().getParts()) {
                if (part instanceof ToolCallPart toolCallPart
                        && StreamingParts.isPartial(part)) {

                    ToolCall delta = toolCallPart.toolCall();

                    progressSink.accept(
                        delta.id(),
                        delta.name()
                    );
                }
            }
        })
    );
~~~

`MessagePart`, `ToolCallPart`, and `StreamingParts` follow the Spring AI streaming API; `progressSink` is an application callback receiving events. The example emits only **ID and tool name**, avoiding exposing argument fragments since they may contain personal data or sensitive information. In a real REST controller, let the reactive runtime manage subscription; do not call `subscribe` directly and turn a WebFlux request into work running outside the connection lifecycle.

`AssistantMessage.getToolCalls()` and `ChatResponse.hasToolCalls()` ignore partial tool-call parts. The framework executes only once complete information is available; if an advisor treats partials as real requests, it may invoke tools prematurely or repeatedly as fragments stream in.

`stream().content()` focuses only on text, so it cannot be used to observe tool-call argument deltas that contain no text. When tool-call events are needed, read `chatResponse()` or observe at the appropriate advisor/observability layer.

## 12. Extending ToolCallingAdvisor Hooks Must Cover Both Sides

If you need to intervene **inside the tool orchestration loop** rather than just observing before/after, Spring AI 2.1.0 allows subclassing `ToolCallingAdvisor` and overriding the corresponding synchronous and streaming hooks.

| Tool loop stage | Synchronous path | Streaming path | Purpose |
|---|---|---|---|
| Loop initialization | `doInitializeLoop` | `doInitializeLoopStream` | Prepare index, session, context |
| Before each model round | `doBeforeCall` | `doBeforeStream` | Add/filter tool definitions, update request |
| After each model round | `doAfterCall` | `doAfterStream` | Audit, inspect aggregated response |
| Loop completion | `doFinalizeLoop` | `doFinalizeLoopStream` | Summarize metrics, clean up resources |
| Prepare next-round history | `doGetNextInstructionsForToolCall` | `doGetNextInstructionsForToolCallStream` | Keep messages and tool responses in proper order |

Method-level skeleton example:

~~~java
@Override
protected ChatClientRequest doBeforeCall(
        ChatClientRequest request,
        CallAdvisorChain chain) {

    return restrictToolsToAuthorizedSet(request);
}

@Override
protected ChatClientRequest doBeforeStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    return restrictToolsToAuthorizedSet(request);
}
~~~

`restrictToolsToAuthorizedSet(...)` is an illustrative helper that must return a new `ChatClientRequest` with validly filtered options/tool definitions. The same policy must apply to both paths. The helper **does not replace** authorization when the tool executes, as the callback itself must still verify permissions on specific resources.

A few notes:

- `doAfterStream` receives the aggregated response for one iteration; it does not run once per chunk.
- `doFinalizeLoopStream` returns `Flux<ChatClientResponse>`, so preserve reactive behavior if only observing.
- Never override only the synchronous hook and assume streaming handles the equivalent automatically.
- If replacing the advisor that manages the tool loop, the replacement must be recognized as a `ToolAdvisor`; do not register a second `ToolAdvisor`.
- `ToolSearchToolCallingAdvisor` is a real-world example: it uses hooks on both paths to search and progressively disclose tools while inheriting the execution loop from `ToolCallingAdvisor`.

For requirements that only add logging/tracing, a standard advisor placed inside the loop is less risky than subclassing the tool orchestrator.

## 13. Do Not Block on the Reactive Path

Incorrect example:

~~~java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    List<ChatClientResponse> all =
        chain.nextStream(request).collectList().block();

    return Flux.fromIterable(all);
}
~~~

The design flaw here is **collecting the entire stream and blocking**. This can destroy streaming, consume memory proportional to output size, slow down time-to-first-token, and fail when invoked on threads that forbid blocking.

If an advisor must call a **synchronous/blocking** service to fetch policy or metadata before continuing the stream, schedule that work on an appropriate scheduler and return a `Flux` to the caller:

~~~java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    return Mono.fromCallable(
            () -> policyService.loadForRequest(request)
        )
        .subscribeOn(Schedulers.boundedElastic())
        .flatMapMany(policy -> {
            ChatClientRequest safeRequest =
                applyPolicy(request, policy);

            return chain.nextStream(safeRequest);
        });
}
~~~

`loadForRequest(...)` and `applyPolicy(...)` are application helpers. Using `boundedElastic` for the blocking segment is a pragmatic choice, but configure timeouts, queue bounds, and thread pool limits. Avoid making unbounded blocking API calls inside an advisor or on the event-loop.

Reactive pipelines can switch threads across operators. Never use `ThreadLocal` as the sole source of identity or tenant; propagate authenticated context properly via `ChatClientRequest.context()`, server-derived `ToolContext`, and/or Reactor Context per application design.

## 14. Errors, Timeouts, Retries, and Cancellation in Streaming

The synchronous path typically ends with a response or an exception. Streaming adds a **cancel** state when a client navigates away, closes SSE, or cancels the subscription.

### Error Handling

~~~java
return chain.nextStream(request)
    .doOnError(error -> metrics.recordFailure(
        error.getClass().getSimpleName()
    ))
    .doFinally(signal -> metrics.recordTerminal(
        signal.name()
    ));
~~~

This is an example callback inside `adviseStream`. `metrics` is an application component; avoid recording raw exception messages because they may contain internal details.

**Do not** use `onErrorResume(error -> Flux.empty())` as a general rule. That turns errors into an empty stream and can mislead clients into thinking the request succeeded. For UI/SSE, define a clear policy to surface error state and close the response appropriately.

### Timeout

You can set time limits with Reactor `timeout(...)`, but must decide timeouts for:

- **Time-to-first-token**: wait time for the first element.
- **Idle gap between chunks**: longest interval without data.
- **Total task duration**: may include multiple model calls and tool calls.

`Flux.timeout(Duration)` typically guards the interval between elements; it does not enforce an absolute overall deadline if the stream keeps emitting data. To enforce a total deadline, use an overall deadline or external cancellation mechanism suited to the application. HTTP/SDK callback timeouts must also fit within the budget.

### Retry

~~~java
return chain.nextStream(request)
    .retry(1); // Dangerous if the request/tool has side effects.
~~~

`retry` works by **re-subscribing to the publisher**, which can re-execute the model call and tool calls. For tools that cancel orders, transfer funds, create transactions, or send emails, blind retries can cause duplicate actions.

Only retry after classifying errors, defining safe conditions, and applying idempotency keys/transactions on callbacks with side effects. Usually, handling retries at a specific HTTP/SDK boundary and surfacing clear error status to the caller is safer than retrying the whole advisor chain.

### Cancellation

When a subscriber cancels the stream:

- `doOnComplete` may **not** run.
- `doFinally(CANCEL)` still runs for an active subscription.
- Cancellation does not guarantee a tool with side effects that already ran will roll back automatically.
- Do not keep pushing events onto a closed connection; use proper resource lifecycle handling.
- Do not record a response as "completed successfully" just because a few tokens were emitted.

## 15. Backpressure and Resource Limits

Reactor `Flux` provides demand/backpressure mechanics, yet actual effectiveness depends on the provider/model adapter and how data travels over HTTP, SSE, or WebSocket. Do not assume slowing down a subscriber immediately halts the model or business callbacks.

Common issues:

| Situation | Risk | Mitigation |
|---|---|---|
| Slow reading client | Growing buffers or high latency | Bounded backpressure/buffers; consider dropping only non-critical telemetry |
| Advisor uses `collectList()` | Buffers entire response in RAM | Keep streaming or use an aggregator only when truly needed |
| Logging every chunk with blocking I/O | Blocks pipeline, adds overhead | Record lightweight metrics or use a bounded async sink |
| Long-running synchronous tool | No new content while tool runs | Tool timeouts, separate progress events, UI reflecting status |
| Client cancels while tool is running | Side effects may still complete | Clear idempotency and cancellation policies |
| Duplicate subscriber | May trigger model/tool calls again | Do not `subscribe()` multiple times to a cold publisher |

You can use `limitRate`, bounded `onBackpressureBuffer`, or gateway throttling, but understand the data impact and never drop answer text if it corrupts sentence meaning. Telemetry events can tolerate loss; tool result contents and protocol messages generally cannot be dropped.

## 16. Distinguishing Three Context Types in the Application

Implementing streaming advisors is prone to security bugs if model context, advisor context, and tool execution context are conflated.

| Context | Purpose | Examples | Sent to model? |
|---|---|---|---|
| Prompt / tool input schema | Data and arguments the model needs | Order number, query type | Yes |
| `ChatClientRequest.context()` | Share metadata among advisors | Trace ID, policy ID, session key | Not automatically part of prompt |
| `ToolContext` | Server data passed to callback at execution | Authenticated actor, verified tenant ID | Not placed in tool arguments sent to model |

With a shared `ChatClient` handling concurrent requests, never store `currentUser`, `lastPrompt`, `sessionId`, or `chunkCount` in mutable fields of a singleton advisor. Per-request data should live in request context or variables local to each subscription.

Unsafe example:

~~~java
@Component
class UnsafeStreamingAdvisor {
    private String currentTenant; // Shared across requests
    private long chunkCount;      // Race condition under parallel streams
}
~~~

Replace with server-populated context values and a local counter:

~~~java
return Flux.defer(() -> {
    AtomicLong countForThisSubscriber = new AtomicLong();

    return chain.nextStream(request)
        .doOnNext(chunk ->
            countForThisSubscriber.incrementAndGet()
        );
});
~~~

Authorization must be verified when the callback executes; an advisor allowing a tool to appear in a request is not sufficient to grant access to all resources.

## 17. Testing Both Paths and Multi-Round Tool Calling

Advisor behavior can be tested independently of a real LLM by mocking the chain and responses. There is no need to stand up a full application just to verify these properties.

### Testing Synchronous Pass-Through Without Altering Response

~~~java
@Test
void callPassesResponseThrough() {
    ChatClientRequest request = mock(ChatClientRequest.class);
    CallAdvisorChain chain = mock(CallAdvisorChain.class);
    ChatClientResponse expected = mock(ChatClientResponse.class);

    when(chain.nextCall(request)).thenReturn(expected);

    ToolLifecycleAdvisor advisor = new ToolLifecycleAdvisor();
    ChatClientResponse actual = advisor.adviseCall(request, chain);

    assertThat(actual).isSameAs(expected);
    verify(chain, times(1)).nextCall(request);
}
~~~

### Testing Streaming Emits All Chunks and Completes

~~~java
@Test
void streamPassesChunksThroughWithoutCollecting() {
    ChatClientRequest request = mock(ChatClientRequest.class);
    StreamAdvisorChain chain = mock(StreamAdvisorChain.class);

    ChatClientResponse first = mock(ChatClientResponse.class);
    ChatClientResponse second = mock(ChatClientResponse.class);

    when(chain.nextStream(request))
        .thenReturn(Flux.just(first, second));

    StepVerifier.create(
            new ToolLifecycleAdvisor().adviseStream(request, chain)
        )
        .expectNext(first, second)
        .verifyComplete();

    verify(chain, times(1)).nextStream(request);
}
~~~

### Testing Errors and Cancellation

Streaming tests need `Flux.error(...)` cases and cancellation before completion. With `StepVerifier`, you can verify the advisor propagates errors downstream to the subscriber and handles cancel signals in `doFinally`. If an advisor has side effects such as audit or metrics, mock the recorder to verify `ON_ERROR` / `CANCEL` outcomes. For testing the `ToolLifecycleAdvisor` example which only uses a logger, test stream behavior or replace the logger with a spyable recorder.

### Recommended Test Matrix

| Scenario | Synchronous | Streaming |
|---|---|---|
| No tool calls | Returns normal response | Emits normal chunks, completes |
| One tool call | Tool runs once, correct answer | Tool runs once, streams final result |
| Multiple tool call rounds | Preserves IDs and history, no duplicated results | Does not execute partial arguments, only complete tool calls |
| Tool callback error | No stack trace leaked, handles exception per policy | Stream reports error properly, no "false success" |
| Unauthorized user | Does not call business API | Does not call business API even if partials received |
| Client cancels mid-stream | Not applicable | Receives cancel, cleans up resources, does not auto-rollback side effects |
| Retry or resubscribe | Does not unintentionally invoke tool twice | Verifies idempotency when publisher re-runs |
| Observability advisor inside tool loop | Counts exact number of rounds | Counts exact chunks/rounds, cleans up per subscription |
| Observability advisor outside tool loop | Counts user requests | Counts full task stream |
| Data mutation operations | Confirmation/authorization | Same, never treat a chunk as approval |

Add integration tests using a fake `ChatModel` producing one response with a tool call, one tool result, and one final response. Run the same scenario through `.call()` and `.stream()`, and verify identical business outcomes, callback invocation counts, and message ordering. Streaming tests should use `StepVerifier` and not depend on real network timing.

## 18. Common Mistakes When Extending Advisors

| Mistake | Symptom | Fix |
|---|---|---|
| Implementing only `CallAdvisor` | `.stream()` is not observed or misses the same policy | Implement `StreamAdvisor` or use `BaseAdvisor` where appropriate |
| Calling `nextStream` then immediately logging "complete" | Completion metrics fire before data arrives | Use `doOnComplete` / `doFinally` |
| `block()` or `collectList()` | Loses streaming, consumes memory | Let `Flux` flow without blocking |
| Logging raw `ChatClientRequest` or tool results | Leaks prompts, PII, tokens, arguments | Log only controlled metadata |
| Treating each partial tool argument as an invocation | Callback may run prematurely or repeatedly | Let framework process only complete tool calls |
| Using mutable singleton fields for request state | Cross-session data leaks, race conditions | Use request/context or subscription-local state |
| Using `ThreadLocal` across reactive boundaries | Lost or mismatched actor/tenant | Pass context explicitly, use proper security context |
| Wrong advisor order | Cannot observe individual tool rounds | Choose inside/outside `ToolCallingAdvisor` intentionally |
| Registering two `ToolAdvisor`s | Chain initialization fails | Exactly one tool loop advisor |
| `retry()` over the whole chain | Tools with side effects may re-run | Conditional retries and idempotency |
| Cancelling stream and assuming full rollback | Data may already be written | Independent transaction policies and reconciliation |
| Masking errors with `Flux.empty()` | Client assumes task completed | Classify and propagate errors safely |

## 19. Production Readiness Checklist

- [ ] Advisor explicitly designed to use `BaseAdvisor` or both `CallAdvisor` and `StreamAdvisor`.
- [ ] Required logic is present in both `adviseCall` and `adviseStream`.
- [ ] `getOrder()` aligns with observing outside or inside the tool loop.
- [ ] Never adds two `ToolAdvisor`s in the same chain.
- [ ] Streaming path does not `block()` and does not collect all chunks unnecessarily.
- [ ] Metrics distinguish success, error, and cancel; never log raw sensitive payloads.
- [ ] Partial tool-call arguments are never executed.
- [ ] Tool callbacks receive trusted `ToolContext` and check permissions on execution.
- [ ] Mutable request/session state is not stored in singleton advisors.
- [ ] Clear timeout, retry, and idempotency limits exist for tools with side effects.
- [ ] Backpressure, client disconnects, buffering, and latency are accounted for.
- [ ] Unit tests exist for sync, stream, error, cancel, and resubscription.
- [ ] Integration tests cover multi-round tool calls and final results across both paths.
- [ ] APIs and behavior verified against the exact Spring AI version used by the application.

## References

- [Spring AI 2.1.0 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `CallAdvisor`, `StreamAdvisor`, chain, order, `BaseAdvisor`, streaming patterns.
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallingAdvisor` loop, streaming tool-call arguments, `ToolContext`, tool call limits, and security.
- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): corresponding sync and streaming hooks, advisor position in the tool loop, observation, and user-controlled streaming.
- [Spring AI 2.1.0 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): calling `.call()`, `.stream()`, registering advisors and tools.
- [Reactor 3 — Flux Reference](https://projectreactor.io/docs/core/release/reference/): subscription semantics, backpressure, errors, cancellation, and scheduling.

**Key takeaway:** a well-extended advisor preserves the semantics of both invocation paths. For sync, process a single complete response; for streaming, handle a `Flux` with its own lifecycle that can be cancelled. With tool calling, place advisors intentionally inside or outside the `ToolCallingAdvisor` loop, execute only complete tool calls, and always enforce execution authority in the application.
