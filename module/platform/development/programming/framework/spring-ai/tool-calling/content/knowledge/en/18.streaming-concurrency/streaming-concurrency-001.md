# Distinguishing the Model Token Stream from Tool Execution Progress

When using streaming in Spring AI, the application receives parts of the model's response incrementally instead of waiting for the entire answer. However, a tool calling turn is not just a single continuous stream of tokens. The model may emit text content, emit fragments of tool call arguments, complete a tool call, wait for the application to execute the tool, receive the result, and then continue generating text in the next model turn.

Two processes need to be observed separately:

- **Model response stream:** chunks/deltas emitted as the provider generates content. A chunk may contain text, metadata, or a portion of tool-call arguments. A chunk does not necessarily correspond to an exact tokenizer token.
- **Tool execution progress:** the application receives a complete tool call, validates and invokes the callback/service, collects the result, and then returns that result to the model or directly to the caller.

Seeing arguments being generated does not mean the tool has run. Streaming text also does not mean the application has completed the business operation. For the UI to display accurate status, emit separate events for each stage and only confirm success after the callback/service returns a result.

This guide uses Spring AI 2.1.0 as its API baseline, focusing on `ChatClient.stream()`, `ToolCallingAdvisor`, streamed `ToolCallPart` elements, chunk aggregation, tool execution progress, concurrency, and coordinating progress over SSE/WebSocket.

## How Does a Streaming Turn with Tool Calling Work?

With ChatClient, ToolCallingAdvisor manages the tool calling loop for both `.call()` and `.stream()`. In an iteration, Spring AI sends the prompt and tool definitions to the model. The model can return text or a tool call. If there is a tool call, the advisor forwards the request to ToolCallingManager, receives the result, appends the tool response to the conversation history, and calls the model again.

~~~mermaid
sequenceDiagram
    participant UI as UI
    participant App as Application
    participant Model as Model Provider
    participant Advisor as ToolCallingAdvisor
    participant Tool as ToolCallback / Service

    App->>Advisor: Prompt + tool definitions
    Advisor->>Model: Send request
    loop Model response chunks
        Model-->>Advisor: Text delta or tool-argument delta
        Advisor-->>UI: Appropriate chunk/progress
    end
    Model-->>Advisor: Complete tool call
    Note over Advisor: Aggregate response and inspect tool calls
    Advisor->>Tool: Execute callback
    Tool-->>Advisor: Tool result
    Advisor->>Model: Tool response + conversation history
    loop Next answer chunks
        Model-->>Advisor: Text delta
        Advisor-->>UI: Text delta
    end
    Model-->>Advisor: Final response
    Advisor-->>UI: Turn completed
~~~

A turn can have multiple iterations:

1. The model streams partial arguments.
2. The model completes the tool call.
3. The application executes the tool.
4. The tool result is sent back to the model.
5. The model streams the follow-up answer or requests another tool.
6. The process repeats until the model gives a final answer or the application stops.

If the tool call specifies returnDirect, the loop can finish immediately after the tool runs; the model does not need to receive the result to generate an additional response.

## Streaming Chunks Do Not Equal Complete Tokens

Streaming APIs typically return `Flux<String>`, `Flux<ChatResponse>`, or `Flux<ChatClientResponse>`. The elements in the Flux are chunks/deltas emitted by the model provider. A chunk may contain part of a word, multiple tokens, metadata, or part of a message structure. You should not assume each Flux element corresponds to a single token according to the tokenizer.

Common options:

| API | Data received | When to use |
|---|---|---|
| .stream().content() | Generated text segments. | The UI only needs to display the response text. |
| .stream().chatResponse() | ChatResponse chunks, including output parts and metadata. | Need to read text, tool-call deltas, finish reason, or metadata. |
| .stream().chatClientResponse() | ChatClientResponse chunks, including ChatResponse and advisor execution context. | Need to observe additional data from the advisor chain. |

.content() only streams text. Tool-call argument deltas are not text, so they do not appear in `Flux<String>`. If you want to display the tool that the model is preparing to call, use chatResponse() or chatClientResponse() to read output parts.

## Tool-Call Arguments Can Be Streamed Incrementally

With providers that support streaming tool arguments, each delta may carry a `ToolCallPart` marked as partial. The first part may contain the ID and tool name without arguments; subsequent parts contain only new fragments of the arguments.

Spring AI 2.1.0 supports streaming these deltas with integrations such as Anthropic, OpenAI Chat Completions, OpenAI Responses, Amazon Bedrock Converse, and DeepSeek. Other providers may only return the complete tool call at the end of the response. Actual capability also depends on the model and endpoint in use.

Example of observing argument parts:

~~~java
chatClient.prompt()
        .user("Look up the weather in Hanoi")
        .tools(weatherTools)
        .stream()
        .chatResponse()
        .subscribe(response -> response.getResults().forEach(generation -> {
            for (MessagePart part : generation.getOutput().getParts()) {
                if (part instanceof ToolCallPart toolCallPart
                        && StreamingParts.isPartial(part)) {

                    ToolCall delta = toolCallPart.toolCall();
                    progressPublisher.publish(
                            new ToolCallDraftEvent(
                                    delta.id(),
                                    delta.name()
                            )
                    );
                }
            }
        }));
~~~

This is an event indicating that the model is constructing a tool call request. Arguments may be incomplete and are usually not valid JSON yet. If you need to display arguments, assemble fragments by tool-call ID and only expose fields permitted for public display.

**Do not parse or execute a partial ToolCallPart.** In Spring AI:

- AssistantMessage.getToolCalls() and hasToolCalls() ignore partial parts.
- ToolCallingManager only executes complete tool calls.
- MessageAggregator does not treat a partial part as a complete tool call to store in conversation history.
- The model emits the complete tool call after the deltas; the tool calling loop processes it at that point.

Do not assemble fragments yourself to invoke the callback early. The final part may add arguments, change the representation, or complete an argumentless call with an empty object depending on the provider.

## ToolCallingAdvisor Keeps the Model Stream Loop and Execution Loop Separate

In Spring AI 2.1.0, ToolCallingAdvisor implements both the call path and the stream path. When using:

~~~java
Flux<ChatResponse> stream = chatClient.prompt()
        .user("Find the order and tell me the shipping status.")
        .tools(orderTools, shippingTools)
        .stream()
        .chatResponse();
~~~

the advisor handles complete tool calls automatically. It aggregates the iteration's response, invokes ToolCallingManager, adds the tool response to the history, and sends the next request. The caller receives the final content stream; tool-call argument chunks can be observed as progress, while complete tool call chunks are used by the advisor for dispatch rather than displayed as text replies.

A tool result is not a model token stream. The callback typically returns a result according to the tool's execution contract; ToolCallResultConverter converts that result into tool response content. Only after that does the model resume streaming content or another tool call.

### Observing Each Iteration with a Custom StreamAdvisor

If you need to record or push progress for every iteration, you can place a custom StreamAdvisor inside the ToolCallingAdvisor loop. For example, an advisor with order HIGHEST_PRECEDENCE + 400 runs inside the default tool loop whose order is HIGHEST_PRECEDENCE + 300.

~~~java
public final class ToolProgressStreamAdvisor implements StreamAdvisor {

    private final Consumer<ChatClientResponse> progressSink;

    public ToolProgressStreamAdvisor(
            Consumer<ChatClientResponse> progressSink) {
        this.progressSink = progressSink;
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        return chain.nextStream(request)
                .doOnNext(progressSink);
    }
}
~~~

Registering the advisor:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(new ToolProgressStreamAdvisor(progressPublisher::publish))
        .build();
~~~

An advisor inside the loop can observe chunks from each iteration, including tool-call request chunks. The outer caller still receives the final stream according to ToolCallingAdvisor's rules. If you only need to push intermediate progress, this is usually easier to compose with the advisor chain than disabling the automatic loop.

When both blocking and streaming are needed, the advisor should implement both CallAdvisor and StreamAdvisor; each branch needs its corresponding hook. Do not invoke the same observer twice for the same event if both advisors are registered.

## Tool Execution Progress Is a Separate Event Sequence

A callback may call a database, HTTP API, payment system, or internal service. Execution time starts after the model has completed the tool call and the application dispatches the callback. The callback does not automatically emit tokens or incremental progress.

You should model progress as events with clear states:

| Event | Meaning | Emitter |
|---|---|---|
| MODEL_STREAMING | The model is emitting text or structured data. | Model stream subscriber/advisor. |
| TOOL_CALL_DRAFT | The model is generating a tool name or partial arguments. | Partial ToolCallPart. |
| TOOL_CALL_READY | The model has returned a complete tool call. | Aggregated response with hasToolCalls(). |
| TOOL_EXECUTION_STARTED | The application begins dispatching the callback. | Tool execution observer or wrapper callback. |
| TOOL_EXECUTION_SUCCEEDED | The callback finished and produced a result. | Tool execution observer/wrapper. |
| TOOL_EXECUTION_FAILED | The callback failed. | Error handler/observer. |
| MODEL_RESUMED | The tool result was sent back to the model and a new iteration started. | Tool loop advisor. |
| RUN_COMPLETED | The model returned the final answer or the workflow ended. | Orchestration layer. |

Do not emit TOOL_EXECUTION_STARTED as soon as partial arguments arrive; at that moment the model is still writing the request. Do not emit TOOL_EXECUTION_SUCCEEDED just because the model finished emitting tokens; the callback may not have run yet or may still fail.

Example event DTO:

~~~java
public record ToolProgressEvent(
        String runId,
        String toolCallId,
        String toolName,
        ToolProgressStatus status,
        Instant occurredAt,
        String safeMessage) {
}

public enum ToolProgressStatus {
    PROPOSED,
    STARTED,
    SUCCEEDED,
    FAILED
}
~~~

runId and toolCallId help the UI correlate events to the right request and the right tool call. Do not include raw arguments, access tokens, personal data, or internal content in events sent to the browser without filtering them first.

### Emitting Progress for a Long-Running Tool

If a callback invokes a long-running job, the application can emit progress through a side channel such as Reactor `Sinks.Many`, application events, a message broker, or WebSocket. That is progress produced by the application/service, not a model token stream.

Example wrapper at the application layer:

~~~java
public ToolResult executeReport(String reportId, String runId) {
    progressPublisher.publish(started(runId, "generateReport"));
    try {
        ToolResult result = reportService.generate(reportId, progress -> {
            progressPublisher.publish(
                    progressEvent(runId, "generateReport", progress)
            );
        });
        progressPublisher.publish(succeeded(runId, "generateReport"));
        return result;
    }
    catch (RuntimeException ex) {
        progressPublisher.publish(failed(runId, "generateReport"));
        throw ex;
    }
}
~~~

The callback still returns the final tool result according to the Spring AI contract. The side channel only updates status for the UI; it does not replace the tool response message sent back to the model.

## Using MessageAggregator When Self-Orchestrating Streaming

If you disable auto-registration of ToolCallingAdvisor to inspect and execute each tool call yourself, each streaming iteration must be aggregated into a complete response before dispatching tools.

With ChatClient, use ChatClientMessageAggregator:

~~~java
AtomicReference<ChatClientResponse> aggregated = new AtomicReference<>();

new ChatClientMessageAggregator().aggregateChatClientResponse(
        chatClient.prompt()
                .messages(prompt.getInstructions())
                .options(chatOptions)
                .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
                .stream()
                .chatClientResponse()
                .doOnNext(chunk -> forwardProgressToSse(chunk)),
        aggregated::set
).blockLast();

ChatClientResponse completeResponse = aggregated.get();
ChatResponse chatResponse = completeResponse.chatResponse();

if (chatResponse != null && chatResponse.hasToolCalls()) {
    ToolExecutionResult result =
            toolCallingManager.executeToolCalls(prompt, chatResponse);

    prompt = new Prompt(result.conversationHistory(), chatOptions);
}
~~~

aggregateChatClientResponse(...) receives chunks and provides the aggregated response to the callback when the iteration completes. Only after this step should you check hasToolCalls() and call the manager. On the direct ChatModel path, use MessageAggregator to aggregate `Flux<ChatResponse>` into a complete ChatResponse.

The example above uses blockLast() to illustrate an imperative flow. Do not invoke blocking operations on the Reactor Netty event-loop in WebFlux. In a reactive application, compose aggregation and subsequent execution using Mono/Flux, or offload blocking work to an appropriate scheduler.

After execution, use ToolExecutionResult.conversationHistory() to build the prompt for the next iteration. Each new iteration must be streamed and aggregated again; do not use chunks from a previous iteration to infer that the next tool call is complete.

## Streaming and Tool Execution in the Same Request

Spring AI 2.1.0 supports the stream path for ToolCallingAdvisor, yet tool execution remains an imperative operation and can be blocking. During a streaming call, tool execution runs on the Reactor bounded-elastic scheduler according to the framework's mechanism. This avoids running blocking tasks directly on the event-loop, but it does not turn a synchronous callback into a reactive API.

Design callbacks/services with:

- Timeouts for HTTP/database calls.
- Concurrency limits and connection pools.
- Cancellation policy if the user disconnects the stream.
- Idempotency for write operations that may be retried.
- No holding locks while waiting for a model stream or external service.
- No sharing mutable request state across multiple subscribers.

If a tool genuinely needs to stream large amounts of data, consider having the tool create a job and return a jobId, then let the application stream job progress over a side channel. Do not try to stuff a long progress stream into a String tool result.

## Distinguishing Parallel Tool Calls from Concurrent Execution

A model response can contain multiple tool calls. Some providers offer an option like parallelToolCalls to allow the model to return multiple tool calls in the same response. This option controls the model's ability to batch-generate calls; it does not automatically guarantee that callbacks on the application side execute concurrently.

In the DefaultToolCallingManager implementation of Spring AI 2.1.0, tool calls within the same assistant response are dispatched sequentially in list order. Thus, if three independent tools each take about two seconds, total execution time can be nearly six seconds even though the model returned all three in the same response.

Distinguish between:

| Concept | Where it happens | Meaning |
|---|---|---|
| Parallel tool-call generation | Model/provider | The model is allowed to propose multiple tool calls in a single response. |
| Sequential tool execution | Application/manager | Callbacks run one after another; results are matched to the corresponding tool call. |
| Concurrent tool execution | Application/custom manager | Multiple callbacks run concurrently using an executor or async mechanism managed by the application. |
| Concurrent chat requests | Application server | Multiple different users/requests are running at the same time. |

Do not infer callback concurrency from the option name parallelToolCalls. Check the actual ToolCallingManager implementation of the version you are using.

### When Should Tools Execute Concurrently?

Only run tool calls concurrently when they are independent and do not rely on each other's results or ordering. For example:

- Checking inventory across two independent warehouses.
- Fetching exchange rates and weather from two unrelated services.
- Reading a customer profile and shipping status when the two queries do not depend on each other.

Do not run concurrently when:

- Tool B requires an ID created by Tool A.
- Two tools update the same record or the same aggregate.
- Operation order has business significance.
- One tool can cancel or alter the condition for another tool to run.
- The entire batch requires a unified transaction, but the services do not support a shared transaction.

### If Concurrent Execution Is Needed

The application can implement a custom ToolCallingManager or a dedicated dispatch layer using a bounded executor. The design must ensure:

1. Checking the allowlist, authorization, confirmation, and limits before dispatch.
2. Only running independent calls that have been verified as safe in parallel.
3. Limiting concurrent tasks via a thread pool/semaphore; do not spawn unbounded threads per number of tool calls.
4. Preserving the original index to assemble ToolResponse entries in the exact tool call order requested by the model.
5. Collecting per-tool errors according to the chosen policy; do not lose completed results.
6. Handling returnDirect consistently across the whole batch.
7. Ensuring callbacks, clients, and ToolContext data are thread-safe under concurrent access.
8. Applying timeouts, cancellation, and idempotency for operations with side effects.

Do not blindly parallelize every tool call just to reduce latency. Concurrency can cause sudden load spikes on databases or external APIs, trigger race conditions, and leave returned results out of order.

## Concurrency Across Multiple Requests and Multiple Sessions

Concurrency across independent requests differs from multiple tool calls within a single response. A server can handle many users concurrently, but each conversation/session still needs its history managed in the proper order.

If two requests in the same session run in parallel:

- Both may read the same conversation history.
- Each request may generate its own assistant message/tool call.
- One request's tool response may be appended to the other request's history.
- A later-arriving result may overwrite or corrupt conversation ordering.

Serialize turns writing to the same session or use optimistic locking/version checks at the session store layer. For different sessions, requests can be processed in parallel if shared callbacks, memory stores, and dependencies are designed to be thread-safe.

Each request needs its own runId; each tool call needs its own ID. Do not use a single AtomicReference, StringBuilder, event list, or conversation history shared across all requests.

## Backpressure, Cancellation, and Stream Errors

Flux allows downstream consumers to receive data at the subscriber's pace. When building SSE/WebSocket:

- Avoid buffering all tokens/chunks in memory if you only need to forward them.
- Bound the event queue buffer; have a policy for slow-reading clients.
- Distinguish client disconnection from model errors.
- When a stream is canceled, do not start a new model iteration.
- A running tool may not stop immediately if the client/service does not support cancellation; set timeouts and check state before retrying.
- If a tool has already produced side effects before the stream is interrupted, do not assume cancellation rolls back the operation.
- Do not retry a write tool without an idempotency key or a mechanism to verify whether the previous run succeeded.

When a model stream errors mid-flight, the response may not be complete enough to determine a valid tool call. Do not execute a tool based on leftover partial arguments. Record the failed iteration and decide whether to continue, retry, or stop according to the application's policy.

## What Should the UI Display?

A good UI distinguishes model state from tool state:

| Internal state | Displayable content |
|---|---|
| Model generating text | Display text deltas incrementally. |
| Model generating tool arguments | "Preparing to look up order..." if the tool name has been identified and is allowed to be shown. |
| Complete tool call | "Lookup request identified..." |
| Callback running | "Looking up data..." based on TOOL_EXECUTION_STARTED. |
| Callback completed | "Order status retrieved." based on the service result. |
| Model synthesizing | Continue displaying the model's text deltas. |
| Completed | Mark as completed after the final response has ended. |
| Error | Display a safe error status without exposing stack traces or internal arguments. |

Do not display "Email sent", "Payment completed", or "Appointment scheduled" merely because the model emitted the corresponding tool call. Only confirm after the service returns a successful result and the business state has been verified.

## Testing Streaming and Execution Progress

Tests need to distinguish model chunks, partial tool-call arguments, tool dispatch, and tool results:

| Scenario | Expected result to verify |
|---|---|
| Model streams text normally | UI receives text deltas and finishes cleanly. |
| Provider streams partial ToolCallPart | UI can receive draft progress; callback has not run yet. |
| Arguments split across fragments | Do not parse/dispatch until a complete tool call is available. |
| Provider does not stream tool arguments | UI still works when receiving only a complete tool call. |
| Complete tool call appears | ToolCallingManager dispatches the right callback. |
| Long-running tool | Separate started/progress/succeeded events exist; token stream does not fake tool progress. |
| Tool fails | UI receives a safe error status; model continues or stops per exception policy. |
| Multiple tool calls in one response | Verify default dispatch order or custom manager concurrency policy. |
| parallelToolCalls enabled | Do not assume callbacks are executed concurrently by default. |
| Custom concurrent manager | Results are assembled in order; errors and cancellation are handled. |
| Two requests in different sessions | No mixing of events, context, or conversation history. |
| Two requests in the same session | Turns are serialized or version conflicts are handled. |
| Client cancels SSE | No next model iteration is started; in-flight side effects are managed. |
| Model stream terminates abnormally | Partial tool calls are not executed. |
| Tool ran but subsequent model call failed | Completed tool state is persisted to avoid unintended side-effect retries. |

Use a mock model emitting a fixed sequence of chunks: text delta, partial tool-call delta, complete tool call, then text delta after tool response. Use mock callbacks with deterministic runtimes to test ordering, concurrency, and event lifecycle. Do not rely on a real model to reproduce exact chunk ordering in unit tests.

## Hands-On Exercise

Build an SSE endpoint for order lookup:

1. Create tools `getOrderStatus(orderId)` and `getShipmentTracking(orderId)`.
2. Use `ChatClient.stream().chatResponse()` to observe text and partial ToolCallPart elements.
3. When seeing a partial tool call, emit TOOL_CALL_DRAFT; do not execute the callback.
4. Use the default ToolCallingAdvisor to manage the tool calling loop.
5. Wrap the service to emit TOOL_EXECUTION_STARTED, SUCCEEDED, or FAILED.
6. Emit model text deltas and tool progress as two separate event types.
7. Test with one provider that streams tool arguments and one provider that only returns complete tool calls.
8. Create a response containing two independent tool calls; measure default execution time and verify callback order.
9. If concurrency is needed, build a custom dispatcher with a bounded executor, preserve ToolResponse ordering, and test errors/cancellation.
10. Open two concurrent requests; verify events and conversation history are not mixed.
11. Disconnect SSE while a tool is running; verify the application does not trigger the next model iteration and does not blindly retry side effects.

You are done when you can accurately explain when the model is streaming, when a tool call is complete, when a callback starts/finishes, and how the result returns to the model. The UI must reflect the actual progress observed by the application.

## Pre-Implementation Checklist

- [ ] Selected the right stream API: content(), chatResponse(), or chatClientResponse().
- [ ] Did not assume one chunk corresponds to exactly one token.
- [ ] Used chatResponse()/chatClientResponse() if tool-call parts need to be observed.
- [ ] Partial ToolCallPart used only for draft progress; not parsed or executed.
- [ ] Tool calls dispatched only after the iteration response is aggregated and contains a complete tool call.
- [ ] Understood that ToolCallingAdvisor manages the loop for both call and stream.
- [ ] Tool execution progress emitted via separate events from the application/service.
- [ ] No business operation claimed successful before service confirmation.
- [ ] If self-orchestrating, used ChatClientMessageAggregator or MessageAggregator to aggregate each iteration.
- [ ] Did not call blockLast() on the Reactor event-loop.
- [ ] Blocking callbacks have timeouts and run on an appropriate scheduler.
- [ ] Distinguished parallelToolCalls from application-side concurrent execution.
- [ ] If running in parallel, only independent calls dispatched via bounded executor with result ordering preserved.
- [ ] Shared context, callbacks, and dependencies are thread-safe under concurrency.
- [ ] Turns in the same session are serialized or protected with versioning/locking.
- [ ] Cancellation, backpressure, timeout, and idempotency policies are in place.
- [ ] Sensitive raw arguments/results are not logged or sent to the browser.
- [ ] Unit/integration tests cover partial arguments, complete calls, tool lifecycle, and concurrent requests.

## References

- [Spring AI 2.1.0 – Tool Calling and Streaming Tool Call Arguments](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 – ToolCallingAdvisor and User-Controlled Streaming](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 – ChatClient Streaming API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 – ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1.0 – Spring AI 2.1.0 GA Release Notes](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/)
- [Spring AI source – DefaultToolCallingManager](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/model/tool/DefaultToolCallingManager.java)
