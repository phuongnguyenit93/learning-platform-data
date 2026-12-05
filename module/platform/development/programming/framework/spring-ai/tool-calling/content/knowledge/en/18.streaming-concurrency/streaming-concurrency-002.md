# Aggregating Full Tool Names and Arguments from Tool Call Parts Before Execution

When using streaming, the model can produce a tool call across many small parts. One chunk might only contain a fragment of JSON arguments, while another chunk supplies the name or ID of the call. While the model is still generating data, the arguments string may not yet be valid JSON and the tool name may still be incomplete. Therefore, the application must distinguish **deltas used for displaying progress** from **complete tool calls eligible for execution**.

In Spring AI 2.1.0, streaming parts are represented by `ToolCallPart`. A part flagged as `partial` is a delta for the UI to display while the model is writing the call. It is not a complete tool call: `AssistantMessage.getToolCalls()` and `hasToolCalls()` ignore partial parts; `MessageAggregator` also ignores partial `ToolCallPart` elements. Afterward, the model adapter emits a complete `ToolCallPart` at the same index. Only this complete call is passed to `ToolCallingManager`.

## Why Not Execute Immediately Upon Receiving a Chunk?

Suppose the model needs to call `lookupOrder` with arguments `orderId` and `includeItems`. The provider may emit the content across multiple deltas:

```text
Chunk 1: tool id = call_91, name = lookupOrder, arguments = "{\"orderId\":"
Chunk 2: tool id = call_91, name = lookupOrder, arguments = "\"ORD-2048\","
Chunk 3: tool id = call_91, name = lookupOrder, arguments = "\"includeItems\":"
Chunk 4: tool id = call_91, name = lookupOrder, arguments = "true}"
Final chunk: complete tool call
             id = call_91
             name = lookupOrder
             arguments = {"orderId":"ORD-2048","includeItems":true}
```

If you call the service at Chunk 1, the JSON is still incomplete. If you only look at Chunk 2, the application still does not know all the arguments. If you execute after Chunk 4 but before the response ends, the application could miss another tool call in the same response or a final normalization step from the provider.

A tool call is only eligible for execution when the application receives its complete representation with:

- The tool call ID to correlate the tool result with the original request.
- The full tool name to resolve the right `ToolCallback`.
- The complete JSON arguments.
- The end of the model response or the corresponding completion signal from the adapter.

Do not parse a partial arguments fragment as final JSON, do not guess the missing parts, and do not call services with in-flight data.

## Tool Call Parts in Spring AI 2.1.0

Spring AI 2.1.0 uses a message model composed of ordered `MessagePart` elements. Assistant content can contain `TextPart`, `ReasoningPart`, `ToolCallPart`, or other parts. When streaming, a part may be emitted as deltas before its complete version appears.

| Component | Meaning | How to use |
|---|---|---|
| `ToolCallPart` partial | Partial tool call information, usually including ID/name and a new arguments fragment | Display progress; do not execute |
| `ToolCallPart` complete | The entire completed tool call | Used to build an `AssistantMessage` with tool calls and pass to the manager |
| `StreamingParts` | Attributes marking partial/complete status and the part's position in the stream | Helps distinguish deltas, complete parts, and content block positions |
| `MessageAggregator` | Aggregates chunks of a single model response into one `ChatResponse` | Wait for aggregation to finish before checking `hasToolCalls()` |
| `ToolCallingManager` | Resolves and invokes callbacks for complete tool calls | Only runs after the response has been aggregated |

A partial part may carry a very short arguments fragment, or even an empty string. The name or ID may also arrive in a separate delta. Some providers send both name and arguments in the very first delta; others split them. The application must not assume a fixed structure for every chunk.

## Distinguishing Progress Deltas from Complete Tool Calls

In Spring AI 2.1.0, you can detect a partial `ToolCallPart` using `StreamingParts.isPartial(part)`:

```java
chatModel.stream(prompt)
        .doOnNext(response -> response.getResults().forEach(generation -> {
            for (MessagePart part : generation.getOutput().getParts()) {
                if (part instanceof ToolCallPart toolCallPart
                        && StreamingParts.isPartial(part)) {

                    AssistantMessage.ToolCall delta = toolCallPart.toolCall();
                    progressPublisher.publish(
                            delta.id(),
                            delta.name(),
                            delta.arguments());
                }
            }
        }));
```

`progressPublisher` is an application-defined UI or SSE component. This code only emits progress information; it does not call `ToolCallback` and does not pass `delta.arguments()` into a service. The UI should tolerate ID/name being absent in the first delta, show a generating state, and update as more data arrives.

Do not use `.stream().content()` if the UI needs to inspect tool call parts. Argument deltas are not text content, so `content()` does not emit them as text. Use `.stream().chatResponse()` or `ChatModel.stream(...)` to observe message part structure.

## Multiple Tool Calls Can Be Interleaved

A response can contain multiple tool calls. The provider may emit deltas interleaved by content block:

```text
Response R-17
  index 0: call_A / lookupCustomer / arguments fragment 1
  index 1: call_B / lookupOrders   / arguments fragment 1
  index 0: call_A / lookupCustomer / arguments fragment 2
  index 1: call_B / lookupOrders   / arguments fragment 2
  index 0: complete lookupCustomer(...)
  index 1: complete lookupOrders(...)
```

Do not concatenate all fragments into a single string. Each tool call must preserve its own grouping and ordering. Streaming metadata uses the content block index to distinguish parts, while the response ID distinguishes different model responses. When building your own collector for UI or adapter use, key state by response ID and part index; inside that state, track the corresponding ID, name, and arguments.

The tool call ID correlates execution results with requests in the conversation protocol. The part index is used to assemble parts within the stream. These two values serve different purposes; do not replace the index with an element's position in a new `List` created per chunk.

## How Does `MessageAggregator` Handle Streaming Parts?

In Spring AI 2.1.0, `MessageAggregator` aggregates the chunks of one model call into a single `ChatResponse`. Indexed parts are ordered by content block position and grouped by response ID. However, partial `ToolCallPart` elements are skipped in the aggregated message; the model adapter must emit an additional complete `ToolCallPart` at the same index. Partial deltas can still be observed on the raw stream to display progress.

This matters for a custom `ChatModel` or provider adapter:

- If the adapter only emits partial `ToolCallPart` elements without emitting the complete part, `getToolCalls()` will have no calls to execute.
- The adapter must emit the complete tool call after the deltas, at the matching index.
- The complete part is the canonical source the framework uses to create `AssistantMessage.ToolCall`.
- Do not re-assemble partials and append them to the complete part's arguments, or the arguments will be duplicated.

In milestone/RC versions prior to 2.1.0 GA, partial tool call aggregation behaved differently. When implementing against 2.1.0 GA, follow the current contract: partial for display, complete for execution.

If you write your own provider adapter, the translation layer from the provider protocol to Spring AI needs an internal accumulator per content block. Each delta updates the ID, name, and arguments of the matching call; the adapter can emit partial `ToolCallPart` elements for UI tracking. When the provider signals that function/tool input is finished, the adapter emits a complete `ToolCallPart` containing the full ID, name, and JSON arguments at the same index. If the provider does not supply an index, the adapter must assign a stable index in content block order before emitting parts. Do not emit individual fragments as if each fragment were a separate tool call.

## Aggregating Each Streaming Iteration Before Calling ToolCallingManager

When manually controlling the loop with `ChatModel`, the application needs to aggregate each iteration's stream before checking for tool calls. The standard pattern uses `MessageAggregator`:

```java
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.MessageAggregator;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.model.tool.ToolCallingManager;
import org.springframework.ai.model.tool.ToolExecutionResult;

public String ask(String question) {
    Prompt prompt = new Prompt(question, chatOptions);

    while (true) {
        AtomicReference<ChatResponse> aggregated = new AtomicReference<>();

        new MessageAggregator().aggregate(
                chatModel.stream(prompt)
                        .doOnNext(this::forwardChunkToClient),
                aggregated::set)
                .blockLast();

        ChatResponse response = aggregated.get();
        if (response == null) {
            throw new IllegalStateException("Model stream ended without a response.");
        }

        if (!response.hasToolCalls()) {
            return response.getResult().getOutput().getText();
        }

        ToolExecutionResult result =
                toolCallingManager.executeToolCalls(prompt, response);

        if (result.returnDirect()) {
            return convertDirectResult(result);
        }

        prompt = new Prompt(result.conversationHistory(), chatOptions);
    }
}
```

`chatOptions` holds the permitted `ToolCallback` instances, context, and request options. `forwardChunkToClient(...)` can send text or tool-call progress to SSE/WebSocket. `convertDirectResult(...)` converts direct results according to the application's response contract.

The example above is a blocking orchestration loop that should run on an appropriate thread. Do not call `.blockLast()` directly on the WebFlux Reactor event-loop; in a reactive application, compose aggregation, response inspection, and manager invocation using a non-blocking reactive chain, or offload blocking work to a dedicated scheduler.

Keep this sequence intact:

1. Receive chunks of a single model response.
2. Forward raw chunks to the UI if progress display is needed.
3. Wait for `MessageAggregator` to finish and obtain the aggregated `ChatResponse`.
4. Check `response.hasToolCalls()` on the complete response.
5. Only when complete tool calls exist, invoke `executeToolCalls(prompt, response)`.
6. Use `conversationHistory()` for the next iteration, unless `returnDirect()` requires returning immediately.

Do not call `executeToolCalls(...)` inside `doOnNext` for each chunk. That callback runs multiple times and each invocation may only hold a fragment of a tool call; doing so can cause duplicate executions, JSON parse errors, or invoking the wrong tool.

## Using ChatClient When You Want the Framework to Run the Tool Loop

With `ChatClient`, `ToolCallingAdvisor` manages the loop by default. The advisor sends tool definitions to the model, receives the response, forwards complete tool calls to `ToolCallingManager`, appends tool results to history, and calls the model again as needed.

```java
chatClient.prompt()
        .user("Check order ORD-2048 and report the status")
        .tools(orderTools)
        .stream()
        .chatResponse()
        .subscribe(response -> response.getResults().forEach(generation -> {
            for (MessagePart part : generation.getOutput().getParts()) {
                if (part instanceof ToolCallPart toolCallPart
                        && StreamingParts.isPartial(part)) {
                    AssistantMessage.ToolCall delta = toolCallPart.toolCall();
                    progressPublisher.publish(
                            delta.id(), delta.name(), delta.arguments());
                }
            }
        }));
```

Here, the application observes deltas to update the UI; `ToolCallingAdvisor` executes complete calls through the automatic loop. Do not call the manager again inside the subscriber, as that could create a second execution path alongside the advisor.

If the application needs manual control over each iteration, you can disable auto-registration of `ToolCallingAdvisor` for the request and implement your own loop. In that case, you must aggregate each iteration, inspect complete tool calls, and invoke the manager like the `ChatModel` example above. Never both let the advisor run the tool loop automatically and execute tool calls manually inside the subscriber.

## Accumulating Deltas Yourself to Display Progress

The UI may need to assemble argument fragments to show JSON as it is being generated. The UI accumulator must remain independent from execution data:

```java
public record ToolCallProgressKey(String responseId, String partIndex) {
}

public final class ToolCallProgress {
    private String id;
    private String name;
    private final StringBuilder arguments = new StringBuilder();

    public void accept(AssistantMessage.ToolCall delta) {
        if (delta.id() != null && !delta.id().isBlank()) {
            this.id = delta.id();
        }
        if (delta.name() != null && !delta.name().isBlank()) {
            this.name = delta.name();
        }
        if (delta.arguments() != null) {
            this.arguments.append(delta.arguments());
        }
    }
}
```

This is progress state for UI display, not an object for invoking services. When implementing a collector, retrieve `responseId` from response metadata and `partIndex` from the part's streaming attributes; clear the state when the response finishes or is canceled. Do not use a single shared `StringBuilder` for all tool calls.

In particular, do not convert `ToolCallProgress` into an `AssistantMessage.ToolCall` to invoke a callback. Use the complete tool call emitted by the adapter and retained by the message aggregator. Final arguments can differ slightly from UI-assembled deltas; for example, a provider may normalize an argumentless tool call to `{}` in the complete part.

## Provider Differences to Account For

Not every provider emits tool-call arguments the same way:

| Provider/adapter | Streaming behavior you may encounter | What the application should do |
|---|---|---|
| Anthropic | Emits individual input deltas in partial `ToolCallPart` elements | Group by call/content block for display; wait for complete part to execute |
| OpenAI Chat Completions | May emit name/ID and arguments across multiple deltas | Do not assume the first delta contains both name and arguments |
| OpenAI Responses | Emits tool call parts structured by response item | Preserve response ID and index, wait for complete call |
| Amazon Bedrock Converse | Emits tool use block and input deltas; complete part may normalize missing arguments to `{}` | Use complete call as the execution source |
| DeepSeek | May emit argument deltas; some endpoints only emit complete calls | Support both streams with deltas and streams with only complete parts |
| Other OpenAI-compatible servers | May send ID and name in separate deltas or not stream tool call deltas | Do not guess from one chunk; rely on the final complete call |

Supported providers and specific behaviors can vary by model/API version. Test the actual adapter in use rather than assuming every OpenAI-compatible endpoint emits deltas the same way.

## Handling Premature Stream End, Errors, or Cancellation

An incomplete tool call without a complete part must never be executed. Cases where you must stop safely:

- The stream is canceled before receiving a complete `ToolCallPart`.
- The provider returns an error while emitting arguments.
- The response is truncated or lacks complete parts corresponding to the deltas.
- A custom adapter emits an incorrect index, response ID, or fails to emit a complete part.
- Complete JSON arguments are invalid against the schema or fail tool validation.

In these cases, the application must report an error or cancellation status at the conversation layer, release resources, and avoid calling downstream services with incomplete JSON. Upon receiving a complete tool call, the callback must still parse and validate arguments like any other request; streaming completeness does not guarantee business validity.

If a response has multiple tool calls and one call lacks a complete part, do not manually piece that call together from remaining fragments to force a partial batch run. Follow the provider/adapter contract and only execute tool calls that the framework identifies as complete, well-formed, and attributable to the original response.

## Testing Tool Call Aggregation

Tests should simulate chunk sequences rather than only checking an already-completed `ChatResponse`. Key test cases:

| Test case | Expected result |
|---|---|
| Name and arguments arrive in one chunk | Aggregator retains one complete tool call |
| Arguments arrive across multiple partial chunks | UI receives each delta; manager does not run from partials |
| ID and name arrive in different deltas | UI collector updates the same progress entry; complete call has full metadata |
| Two interleaved tool calls | Each call keeps its own index/ID; arguments are not mixed |
| A response ends with a complete call | `hasToolCalls()` is true after aggregation |
| Only partial `ToolCallPart`s, no complete part | Aggregated message has no executable tool calls |
| Complete call follows partials at the same index | Complete call is used for execution; arguments are not appended twice |
| Bedrock normalizes empty arguments to `{}` | Callback receives the normalized complete value |
| Provider does not stream tool-call deltas | Tool loop still runs from the complete call |
| Stream canceled or errors before completion | Callback is not invoked |
| Complete tool arguments with malformed JSON | Callback validation rejects before reaching downstream |
| Multiple tool calling iterations | Each iteration has its own aggregator and the next prompt holds prior tool results |

Example test verifying the rule of not executing from partials:

```java
@Test
void partialToolCallDeltaIsNotExecutable() {
    AssistantMessage partialMessage = assistantMessageWithPartialToolCall(
            "call-91", "lookupOrder", "{\"orderId\":");

    assertThat(partialMessage.getToolCalls()).isEmpty();
    assertThat(partialMessage.hasToolCalls()).isFalse();
}
```

`assistantMessageWithPartialToolCall(...)` is a test helper that builds a message with a `ToolCallPart` marked partial. In an integration test, construct a stream with multiple deltas and one complete part, run `MessageAggregator`, and verify that the manager calls the callback only once with the full name and JSON arguments. Also test a partial-only stream and verify the mock service is never called.

## Implementation Checklist

1. Use `StreamingParts.isPartial(part)` to distinguish deltas from complete parts when observing the stream.
2. Only use partial `ToolCallPart` elements for UI progress; do not parse or execute them.
3. Keep deltas separated by response ID and content block index if accumulating progress yourself.
4. Do not mix fragments of multiple tool calls into the same buffer.
5. Wait for the complete `ToolCallPart` emitted at the same index before executing.
6. Use `MessageAggregator` to aggregate each `ChatModel.stream(...)` iteration before checking `hasToolCalls()`.
7. With a custom chat model, emit a complete tool call; a partial-only stream will not produce an executable tool call.
8. Choose `ChatClient`/`ToolCallingAdvisor` if you want the framework to run the tool loop; do not invoke the manager again inside the subscriber.
9. Handle cancellation, provider errors, response truncation, and validation failures without running incomplete tool calls.
10. Test multiple interleaved tool calls, different providers, and missing complete-part scenarios.

## Conclusion

In streaming tool calling, partial `ToolCallPart` elements only reflect the model's progress while generating tool names and arguments. The application may forward them to the UI, but must never treat them as execution requests. Spring AI 2.1.0 emits the complete tool call after the deltas; `getToolCalls()` and `hasToolCalls()` skip partials, while `MessageAggregator` retains complete parts to form an executable response. When orchestrating `ChatModel` manually, aggregate each full iteration before calling `ToolCallingManager`. When using `ChatClient`, let `ToolCallingAdvisor` execute complete tool calls and observe partials strictly for progress display. This preserves the exact name, ID, and full arguments of each tool call, even when multiple calls are emitted interleaved.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html) — Streaming Tool Call Arguments, partial `ToolCallPart`, `ToolCallingAdvisor`, and the execution loop.
- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html) — aggregating each iteration with `MessageAggregator` before inspecting and executing tool calls.
- [Spring AI 2.1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html) — streaming contract of message parts and partial tool call behavior changes in 2.1.0 GA.
- [Spring AI 2.1.0 GA Announcement](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/) — providers emitting argument deltas and complete tool calls at the same index.
- [Spring AI — StreamingParts API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/part/StreamingParts.html) — metadata marking partial/complete status and message part index.
