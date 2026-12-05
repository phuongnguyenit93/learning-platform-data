# Keeping Valid Tool Request and Tool Response Pairs in Conversations

When a model requests calling a tool, the conversation history must retain that request together with its corresponding returned result. An assistant message can contain one or more tool calls; the application executes the calls and then appends tool responses matching each call before sending the next turn to the model.

If the history retains only the tool response without the assistant tool request, or retains the tool request without the result, many model providers will reject the conversation because the message sequence is invalid. If results are matched by tool name instead of each call's identifier, two calls to the same tool within one turn can be mismatched.

Spring AI 2.x represents tool requests with `AssistantMessage` and tool responses with `ToolResponseMessage`. Starting in Spring AI 2.1.0, message content is also modeled as ordered `MessagePart` elements, including `ToolCallPart` and `ToolResultPart`. This lesson explains how to preserve the proper structure, match pairs by tool-call ID, persist and restore history, and handle cases where IDs are missing or a turn is waiting for results.

After this lesson, you will be able to:

- Distinguish assistant tool requests from tool responses in conversation history.
- Explain the roles of `AssistantMessage.ToolCall`, `ToolResponseMessage`, and `ToolResultPart`.
- Match each result to the right tool call by ID and verify the tool name.
- Preserve order and message parts when saving, reloading, or compacting history.
- Choose the appropriate way to store history with `ToolCallingAdvisor`, `ChatMemory`, or Session Memory.
- Detect orphan requests, orphan responses, duplicate IDs, and pending turns.
- Test serialization, resumption, and transcript validity before resending to the model.

## 1. Why must request/response pairs be preserved?

Tool calling is part of the conversational protocol between the application and the model provider. The model does not merely return a function name for the application to run; it produces an assistant message containing a tool invocation request. After the application executes it, the result must be sent back in a tool response message linked to that request.

A typical cycle looks like this:

```text
UserMessage
    User asks about an order

AssistantMessage
    ToolCall(id=call_order, name=get_order_status, arguments=...)
    ToolCall(id=call_stock, name=get_inventory, arguments=...)

ToolResponseMessage
    ToolResult(id=call_order, name=get_order_status, content=...)
    ToolResult(id=call_stock, name=get_inventory, content=...)

AssistantMessage
    Model's synthesized answer
```

Two tool calls can appear together in the same assistant message. Each call needs a corresponding result before the application sends the continuation of the conversation to the model. A missing, duplicate, or mismatched-ID result can cause the provider to reject the transcript or cause the model to misinterpret the data.

The history must also preserve each message's role. Do not convert a tool request into a `UserMessage`, do not merge a tool result into an arbitrary assistant text block, and do not save only text content if the message contains tool calls.

## 2. Important message types and fields

In Spring AI, `AssistantMessage.ToolCall` holds the information for a single tool request:

```java
public record ToolCall(
    String id,
    String type,
    String name,
    String arguments
) {}
```

Meaning of the fields:

- `id`: identifier of the tool call returned by the provider.
- `type`: tool call type according to the provider protocol.
- `name`: name of the tool requested by the model.
- `arguments`: JSON string containing the arguments.

`AssistantMessage.getToolCalls()` returns the list of calls in the assistant message. A tool name can repeat within the same turn; therefore, `name` is not sufficient to identify a specific invocation.

In the legacy compatibility representation, `ToolResponseMessage.ToolResponse` is a record holding `id`, `name`, and `responseData`:

```java
public record ToolResponse(
    String id,
    String name,
    String responseData
) {}
```

Starting in Spring AI 2.1.0, `ToolResponseMessage` stores content as a list of `ToolResultPart` entries. Each result part can hold:

| Field | Meaning |
|---|---|
| `id` | ID of the tool call that the result answers; may be null if the provider does not emit IDs |
| `name` | Tool name; may be null if the adapter does not know the name |
| `content` | List of `MessagePart` elements containing the result content, which may include text or media |
| `isError` | Indicates whether the tool result is marked as an error |
| `payload` | Provider-specific data that must be retained for replay if present |
| `attributes` | Serialization-safe metadata, such as provider item ID |

Read `ToolResponseMessage.getResults()` when you need the full structure, including media and the error flag. `getResponses()` is only a compatibility view returning the text portion of each result; it cannot represent content that a plain text string cannot carry.

## 3. `MessagePart` preserves content order

Starting in Spring AI 2.1.0, `AssistantMessage`, `UserMessage`, and `ToolResponseMessage` can contain an ordered list of `MessagePart` elements. Key part types include:

- `TextPart`: a segment of text.
- `ReasoningPart`: model reasoning data if supplied by the provider.
- `ToolCallPart`: a tool call wrapping `AssistantMessage.ToolCall`.
- `ToolResultPart`: the result of a tool call.
- `MediaPart`: image, audio, video, or document.
- `UnknownPart`: preserves a piece of provider data not yet modeled by the current version.

For example, an assistant message can contain text, a tool call, and then another text part. Do not reconstruct a message solely from `getText()` because that drops non-text parts. Likewise, `ToolResponseMessage.getResponses()` returns only text; use `getResults()` when you need to preserve media, the error flag, and the provider payload.

Some providers attach special data in `OpaquePayload`, such as reasoning signatures or tokens that must be sent back verbatim. When storing history for the same provider, keep the payload and attributes on the message parts. If you drop them or convert all content to plain text, the next request may no longer be valid under the provider's protocol.

## 4. Matching rules: ID first, order when the provider has no ID

The general rule is to match `ToolResultPart.id()` with `AssistantMessage.ToolCall.id()`. After matching by ID, also verify the tool name if both the request and the result carry a name.

Do not match solely by tool name. For instance, one turn might call `get_weather("Hanoi")` and `get_weather("Paris")`. Both calls share the same `name` but have different IDs and arguments. Using name as the key could swap the weather results.

Some providers do not return tool-call IDs. In that case, `ToolResultPart.id()` can be null. Only use positional matching when the adapter/provider guarantees that result order corresponds to call order within the same response. If order is not guaranteed or only some IDs are missing, treat the mapping as ambiguous and do not guess.

`ToolCallDecisions.toolCallKeys(...)` in Spring AI's confirmation flow also illustrates how to handle non-unique IDs: use the ID when it is present and unique; if the ID is missing or duplicated, use positional keys such as `#0`, `#1`. These are decision keys for confirmation and do not alter the original IDs in message history.

## 5. Example of a valid history with multiple tool calls

Suppose the user asks for an order status and stock quantity. The model produces two tool calls:

```json
{
  "role": "assistant",
  "tool_calls": [
    {
      "id": "call_order_01",
      "type": "function",
      "name": "get_order_status",
      "arguments": "{\"orderId\":\"ORD-104\"}"
    },
    {
      "id": "call_stock_02",
      "type": "function",
      "name": "get_inventory",
      "arguments": "{\"sku\":\"KB-104\"}"
    }
  ]
}
```

The application executes each tool and then appends two corresponding results:

```json
{
  "role": "tool",
  "tool_results": [
    {
      "tool_call_id": "call_order_01",
      "name": "get_order_status",
      "content": "{\"status\":\"PROCESSING\"}"
    },
    {
      "tool_call_id": "call_stock_02",
      "name": "get_inventory",
      "content": "{\"availableQuantity\":12}"
    }
  ]
}
```

This is JSON illustrating the protocol, not the verbatim serialization format of every provider. In Spring AI, the request lives in `AssistantMessage`, while the results live in `ToolResponseMessage` as result parts. Only after both results have been appended does the model receive the updated history to synthesize the answer.

## 6. Letting `ToolCallingAdvisor` manage loop history

With `ChatClient`, `DefaultChatClient` automatically registers `ToolCallingAdvisor`. The advisor sends the prompt to the model, receives tool calls, forwards them to `ToolCallingManager`, appends tool results to the conversation history, and calls the model again. These rounds are managed within a single `.call()` or `.stream()` invocation.

```java
ChatClient chatClient = ChatClient.builder(chatModel).build();

String answer = chatClient.prompt()
    .user("Check status of ORD-104 and inventory for SKU KB-104")
    .tools(orderTools, inventoryTools)
    .call()
    .content();
```

On this path, there is no need to construct `AssistantMessage` or `ToolResponseMessage` manually. The advisor maintains the history across iterations and ensures tool results are fed back to the model before ending the turn. This is the right option when the application does not need to control each step manually.

Do not manually append a second `ToolResponseMessage` after the advisor has already executed the callbacks. Doing so can create duplicate results or cause the history to no longer match the tool calls emitted by the model.

## 7. When orchestrating manually with `ChatModel`

If you invoke `ChatModel` directly in Spring AI 2.x, the model only returns a response that may contain tool calls; it does not execute callbacks automatically. The application uses `ToolCallingManager.executeToolCalls(...)` to execute them and obtains `ToolExecutionResult.conversationHistory()`.

```java
ToolCallback[] callbacks = ToolCallbacks.from(orderTools, inventoryTools);

ToolCallingChatOptions options = ToolCallingChatOptions.builder()
    .toolCallbacks(callbacks)
    .build();

Prompt prompt = new Prompt(
    List.of(new UserMessage(question)),
    options
);

ChatResponse response = chatModel.call(prompt);

while (response.hasToolCalls()) {
    ToolExecutionResult result = toolCallingManager.executeToolCalls(prompt, response);

    // History already contains the assistant tool request and corresponding ToolResponseMessage.
    prompt = new Prompt(result.conversationHistory(), options);
    response = chatModel.call(prompt);
}

String finalAnswer = response.getResult().getOutput().getText();
```

The key point is to pass `result.conversationHistory()` intact as input to the next round. Do not extract only `UserMessage` and `AssistantMessage.getText()`, as that drops the required tool calls and tool results.

If you need to persist history across requests, persist the complete message list from `conversationHistory()`, including both assistant tool call requests and tool responses. On restore, read them back in exact order and construct a new `Prompt`. `ToolCallingManager` cannot repair a transcript that has lost tool call IDs or their corresponding results.

## 8. Building `ToolResponseMessage` when implementing an adapter

In most cases, let `ToolCallingManager` build tool responses. Only construct `ToolResponseMessage` manually when building an adapter or a specialized integration layer.

For simple text results, the compatibility builder accepts `ToolResponseMessage.ToolResponse`:

```java
ToolResponseMessage responseMessage = ToolResponseMessage.builder()
    .responses(List.of(
        new ToolResponseMessage.ToolResponse(
            call.id(),
            call.name(),
            resultJson
        )
    ))
    .build();
```

The builder creates a text-only `ToolResultPart` for each `ToolResponse`. If you need to store an error flag, media, or provider payload, use `ToolResultPart` and the `result(...)`/`results(...)` API instead of only a list of text responses.

```java
ToolResultPart resultPart = new ToolResultPart(
    call.id(),
    call.name(),
    List.of(TextPart.of(resultJson)),
    isError,
    null,
    Map.of()
);

ToolResponseMessage responseMessage = ToolResponseMessage.builder()
    .result(resultPart)
    .build();
```

When manually constructing responses for multiple calls in the same assistant message, add one result part per call, preserving the corresponding IDs and order. If a callback throws or returns an error, represent the error state explicitly in the result part or payload per the adapter's protocol; do not turn an exception into an empty success result.

## 9. Validating a pair by ID

For providers that return unique IDs, you can validate requests and results using maps. The following example validates an assistant message and a tool response message:

```java
public static void validateToolPairById(
        AssistantMessage assistant,
        ToolResponseMessage toolResponse) {

    Map<String, AssistantMessage.ToolCall> expected = new LinkedHashMap<>();

    for (AssistantMessage.ToolCall call : assistant.getToolCalls()) {
        if (call.id() == null || call.id().isBlank()) {
            throw new IllegalStateException("Tool call is missing an ID; a provider-specific validator is required.");
        }
        if (expected.putIfAbsent(call.id(), call) != null) {
            throw new IllegalStateException("Duplicate tool call ID: " + call.id());
        }
    }

    Map<String, ToolResultPart> actual = new LinkedHashMap<>();

    for (ToolResultPart result : toolResponse.getResults()) {
        if (result.id() == null || result.id().isBlank()) {
            throw new IllegalStateException("Tool result is missing an ID; a provider-specific validator is required.");
        }
        if (actual.putIfAbsent(result.id(), result) != null) {
            throw new IllegalStateException("Duplicate tool result ID: " + result.id());
        }

        AssistantMessage.ToolCall call = expected.get(result.id());
        if (call == null) {
            throw new IllegalStateException("Tool result has no matching request: " + result.id());
        }
        if (result.name() != null && !result.name().equals(call.name())) {
            throw new IllegalStateException("Tool result name does not match tool request: " + result.id());
        }
    }

    if (!expected.keySet().equals(actual.keySet())) {
        throw new IllegalStateException("Missing tool result for one or more tool calls.");
    }
}
```

This is a strict validator for cases where every call has a unique ID. For providers that may omit IDs, use a validator matching the adapter contract: verify that the request and result counts match and match positionally only when the adapter guarantees ordering. Do not skip missing entries and fall back to matching by tool name.

In a turn with multiple assistant tool-call messages or multiple tool-response messages, a conversation-level validator must track the set of pending calls across messages and only allow advancing to the next turn once all calls in the turn have valid results.

## 10. Common structural errors

| Error | Why it is invalid | Fix |
|---|---|---|
| Assistant tool call present without tool response | Model provider receives an unanswered request | Continue execution, return an error result, or resolve the pending state before a new turn |
| Tool response present without preceding assistant tool call | Result has no request to ground it | Discard the corrupted record or restore the proper assistant message from a trusted source |
| Result uses wrong ID | Model may associate the result with another call | Match by ID and verify name; reject mismatched transcripts |
| One call has two results | Model receives duplicate results for the same request | Reject duplicate IDs or use a deduplicating execution ledger |
| Two same-named calls matched by name | Results for different arguments may be swapped | Use unique IDs; fall back to positional matching per adapter if IDs are missing |
| Only assistant text is stored | Tool call structure and arguments are lost | Persist the full `AssistantMessage` and its message parts |
| Only `getResponses()` is stored | Media, error flag, and payload may be lost | Use `ToolResponseMessage.getResults()` |
| History sliced between request and response | New turn starts with an orphaned tool request | Compact on turn boundaries, never mid-pair |
| Tool result stored as a user message | Wrong protocol role | Use `ToolResponseMessage` |

## 11. Persisting history: ChatMemory and Session Memory

In Spring AI 2.1.0, `ChatMemory` and `MessageChatMemoryAdvisor` were deprecated in favor of Session Memory. Distinguish between two needs:

**Keeping history within a tool-calling loop.** By default, `ToolCallingAdvisor` automatically retains the full loop history, including user messages, assistant tool-call requests, and tool responses. The model receives all necessary history across iterations.

**Persisting transcripts across requests.** If you only use `MessageChatMemoryAdvisor` in its default position outside `ToolCallingAdvisor`, memory loads history before the loop and saves the user message and final assistant reply after the loop completes. It does not save intermediate tool requests and tool responses. This is a safe default for repositories that only support user/assistant messages.

If you need to save the full tool transcript with the legacy API, the memory advisor must be placed inside the loop and the repository must be able to serialize both assistant tool-call messages and `ToolResponseMessage`. Not every `ChatMemoryRepository` supports these message types. When placing memory inside the loop, avoid having both memory and `ToolCallingAdvisor` record history simultaneously; `DefaultChatClient` handles this automatically, whereas manually constructed advisors must configure `.disableInternalConversationHistory()`.

Session Memory is the recommended approach starting in Spring AI 2.1.0. A session stores the conversation as an event log, preserving tool calls and tool results, and builds views for the prompt. Turn-based compaction avoids slicing between a turn's tool requests and tool responses. For long conversations, this is far more suitable than trimming a message list by an arbitrary element count.

## 12. Do not cut history mid-tool-turn

A turn can span multiple model/tool rounds. When limiting the context window or compacting a transcript, treat the entire following sequence as a single logical unit:

```text
UserMessage
  -> AssistantMessage (tool calls)
  -> ToolResponseMessage (matching results)
  -> AssistantMessage (subsequent tool calls, if any)
  -> ToolResponseMessage (matching results)
  -> AssistantMessage (final answer)
```

If you keep only the final `AssistantMessage` or drop tool results while retaining the tool request, the provider may report missing tool responses. If you drop the tool request while keeping the result, the model receives a result without invocation context. Compact along complete turn boundaries or condense older turns into a summary message only after the turn has finished.

Do not use a summary to replace a pending tool request awaiting execution. Summaries should only describe what has already completed; a pending tool call must be stored separately as workflow state until a result or a reject/cancel decision is recorded.

## 13. Handling conversations with pending tool calls

A turn can pause before callbacks execute—for example, when a tool requires user confirmation. In that state, the assistant message contains tool calls without a corresponding `ToolResponseMessage`. This is an intentional pending state, not a completed transcript.

The application must store the original response on the server, mark the pending tool calls, and avoid sending a new turn to the model as if the old turn had completed. When the approver decides:

1. Retrieve the exact paused response from server-side storage.
2. Verify that the approver has permission.
3. Construct a decision for each tool call.
4. Invoke `ToolCallingManager.executeToolCalls(prompt, reply, decisions)`.
5. Append the tool results to history and continue calling the model.

Do not accept a `ChatResponse` back from the browser to resume. A user could alter the tool name or arguments if the application trusts client-submitted content. Resumption also needs to be idempotent so the same decision does not execute a callback twice.

If the user abandons confirmation and sends a new question, the application must resolve the pending calls before accepting the new turn. Session Memory provides `SessionTurnAdvisor` to resolve an undecided paused turn with neutral results when a new turn begins; if you want the model to explicitly know the user denied the call, the application should record an explicit deny decision before continuing.

## 14. Safely storing and restoring messages

When persisting conversation history, store messages in structured form rather than plain text alone:

- Message type (`USER`, `ASSISTANT`, `TOOL`) and position in the conversation.
- Assistant tool call ID, type, name, and raw arguments.
- Each tool result ID, name, content parts, and error flag.
- Order of `MessagePart` elements.
- Provider payload and attributes required for replay.
- Conversation ID, turn ID, timestamp, pending/completed status, and storage schema version.

If media or provider payload data is present, use a serializer that understands the corresponding part types. `UnknownPart` is designed to preserve unmodeled provider data; do not strip it just because application code does not currently inspect it.

On read, validate integrity before sending a prompt: no orphan tool results, no missing results for turns marked completed, no duplicate IDs, and every pending call must belong to an active awaiting workflow. If the storage schema has changed, migrate data according to version; never silently drop unrecognized fields.

## 15. Protecting the source of history

Conversation history can contain model-generated arguments and requests with business impact. If a client can submit an arbitrary assistant message containing tool calls and the application feeds it straight into `ToolCallingManager`, the client can forge tool requests with chosen arguments.

Therefore:

- Store and restore history from server-side storage bound to the proper conversation/user/tenant.
- Never accept client-supplied `AssistantMessage` tool calls or paused `ChatResponse` objects as the source of truth.
- Check authorization before running callbacks; valid history does not imply the caller is authorized to execute.
- Do not allow modifying `toolCallId`, tool name, or arguments of a model-emitted response.
- Record execution status to prevent replaying the same tool call and causing duplicate side effects.

`ToolContext` is application-provided data passed to callbacks, not content to be extracted from conversation text. Pass tenant, user, or request context through this mechanism and still enforce authorization in the business service.

## 16. Streaming and incomplete messages

During streaming, providers may emit partial `ToolCallPart` fragments containing chunks of ID, name, or arguments. An arguments fragment is usually not yet valid JSON and not yet a complete tool call.

Spring AI 2.1.0 marks partial parts using `StreamingParts`. `AssistantMessage.getToolCalls()` and `hasToolCalls()` ignore partial parts; `MessageAggregator` does not persist those deltas either. The model adapter must emit a complete `ToolCallPart` once the tool call is finished. Only then does the tool loop execute and build the corresponding response.

The UI can display progress from partial parts, but do not store them as complete tool requests and do not execute callbacks from fragments. When persisting streaming responses, use `MessageAggregator`/`ChatClientMessageAggregator` to assemble parts by index and response ID before persisting.

## 17. Testing the validity of tool request/response pairs

Tests should cover:

| Case | Expected outcome |
|---|---|
| One tool call and one result with matching ID | Valid pair |
| One assistant message with three calls and three results | Every result matches the right ID and name |
| Two calls with the same name but different IDs | Results are still matched accurately by ID |
| Missing one result | Turn is marked incomplete; not forwarded as a completed turn |
| Result without a request | Orphan result detected |
| Duplicate call ID | Rejected or routed to provider-supported positional rules |
| Result uses nonexistent ID | Mismatch detected |
| Provider omits ID | Use adapter-specific positional mapping and preserve order |
| Serialize then deserialize history | Message types, parts, IDs, payloads, and order are preserved |
| Compaction | Never cuts between assistant tool request and tool response |
| Pending confirmation | Original reply is kept on the server and resumed exactly once |
| Client tampers with history | Request is rejected or history is loaded from server instead of client |
| Streaming partial tool call | Deltas are neither executed nor persisted; only complete parts are used |

Example unit test for the ID-based validator:

```java
@Test
void rejectsToolResultWithUnknownCallId() {
    AssistantMessage assistant = assistantWithToolCalls(
        new AssistantMessage.ToolCall(
            "call_01", "function", "get_order_status", "{\"orderId\":\"ORD-104\"}"
        )
    );

    ToolResponseMessage response = ToolResponseMessage.builder()
        .result(new ToolResultPart(
            "call_other",
            "get_order_status",
            List.of(TextPart.of("{\"status\":\"PROCESSING\"}")),
            false,
            null,
            Map.of()
        ))
        .build();

    assertThatThrownBy(() -> validateToolPairById(assistant, response))
        .isInstanceOf(IllegalStateException.class)
        .hasMessageContaining("has no matching request");
}
```

`assistantWithToolCalls` is a test fixture. In integration tests, use a mock model returning tool calls, execute callbacks via `ToolCallingManager`, and then verify `ToolExecutionResult.conversationHistory()` contains the assistant tool request and tool response with matching IDs before the model is invoked again.

## 18. Common issues

| Symptom | Cause | Fix |
|---|---|---|
| Provider reports missing tool response | History contains an assistant tool call whose result was not saved | Restore or resolve the pending call before a new turn |
| Model receives mismatched results | Results were matched by name instead of ID | Match by ID and verify `name` |
| Tool response vanishes after reading memory | Repository only stores user/assistant text | Use Session Memory or a repository supporting tool messages |
| History breaks after compaction | List was cut between request and response | Compact along complete turn boundaries |
| Reasoning or tool payload is lost | Serialized via `getText()` or `MessagePart` elements were ignored | Persist all parts, payloads, and attributes |
| A tool call re-runs after resume | Paused response was replayed or executed status was not persisted | Use an idempotency key and execution ledger |
| ID-less results are mismatched | Matched by tool name while the same tool was called multiple times | Use provider-contract ordering or reject ambiguous mappings |
| Client forges tool calls | History sent by the client was trusted | Use a server-side conversation store and enforce authorization |

## 19. Key takeaways

- An assistant tool call requires a matching tool response before the conversation turn is considered complete.
- `AssistantMessage.ToolCall` holds the ID, name, and arguments; `ToolResponseMessage` holds the results for each call.
- In Spring AI 2.1.0, `ToolResponseMessage.getResults()` holds the full `ToolResultPart` entries; `getResponses()` is a text-only compatibility view.
- Match by tool-call ID when unique IDs are available; if a provider does not emit IDs, match positionally only when the adapter guarantees ordering.
- `ToolCallingAdvisor` maintains loop history automatically; the manual `ChatModel` path should use `ToolExecutionResult.conversationHistory()`.
- Session Memory stores an event log containing tool calls and tool results; avoid cutting mid-turn when compacting history.
- Preserve `MessagePart` order, provider payloads, and attributes when replaying to the same provider.
- History is execution-sensitive data: load it from the server, enforce authorization, and prevent replay.

When persisting or restoring conversations with tool calling, treat the assistant tool request and tool response as two halves of the same protocol transaction. Preserve IDs, names, order, and message structure; verify every call has a valid result before continuing. Use `ToolCallingAdvisor` or `ToolCallingManager` to produce canonical history, and use Session Memory when full transcripts must be persisted across requests.

## References

- [Spring AI 2.1.0 — Tool Calling and Memory in the Tool Loop](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1.0 API — ToolResponseMessage](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/ToolResponseMessage.html)
- [Spring AI 2.1.0 API — ToolResultPart](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/messages/part/ToolResultPart.html)
- [Spring AI 2.1.0 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
