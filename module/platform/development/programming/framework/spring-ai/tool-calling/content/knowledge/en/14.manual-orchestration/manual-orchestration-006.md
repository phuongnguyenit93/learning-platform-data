# Preserving Tool Call IDs, Message Ordering, and Results

When manually orchestrating tool calling in Spring AI, the application must preserve the exact correlation between the model's tool call requests and their execution results. Each request carries a **tool call ID**; the result must reply to that exact ID, keep the right tool name, and appear in the conversation history after the assistant message containing the tool call request.

A single loop turn may invoke multiple tools. When executed concurrently, completion order can differ from the order requested by the model. Even so, the application must construct tool results in the original order of the tool call list and match each ID properly. Mismatched, missing, or reordered messages can cause the provider to reject the next request or lead the model to attribute results to the wrong tool.

This article targets Spring AI 2.1 and focuses on data flow from `ChatResponse` to `ToolResponseMessage`, using `ToolCallingManager` to preserve history, assembling messages manually with a custom executor, and testing multiple tool calls.

## 1. Why Do Tool Call IDs Matter?

A tool call is not just a function name and JSON arguments. In `AssistantMessage.ToolCall`, Spring AI models each request with four fields:

| Field | Meaning |
|---|---|
| `id` | Identifier of the specific tool invocation returned by the model/provider |
| `type` | Tool call type, typically `function` |
| `name` | Name of the tool the application must resolve |
| `arguments` | JSON string containing the arguments |

For example, the model requests two calls to the same tool:

~~~json
{
  "tool_calls": [
    {
      "id": "call_inv_01",
      "type": "function",
      "name": "lookupInventory",
      "arguments": "{\"sku\":\"SKU-100\",\"warehouse\":\"HANOI\"}"
    },
    {
      "id": "call_inv_02",
      "type": "function",
      "name": "lookupInventory",
      "arguments": "{\"sku\":\"SKU-200\",\"warehouse\":\"DANANG\"}"
    }
  ]
}
~~~

Both calls share the same `name`, yet they are two independent operations. `call_inv_01` looks up SKU-100; `call_inv_02` looks up SKU-200.

The results must preserve the exact pairings:

- `call_inv_01` receives the lookup result for SKU-100.
- `call_inv_02` receives the lookup result for SKU-200.

Never use the tool name as a unique key because a single tool can be invoked multiple times within the same response. Never generate a new ID for a result, as that ID will not match the request sent by the model.

## 2. Message Ordering in a Tool-Calling Round

A conversation with tool calls must preserve message sequencing:

~~~mermaid
sequenceDiagram
    participant U as User
    participant M as ChatModel
    participant A as AssistantMessage
    participant T as ToolCallback
    participant R as ToolResponseMessage

    U->>M: UserMessage
    M-->>A: AssistantMessage with tool calls
    Note over A: call_01 and call_02 in model-returned order
    A->>T: Execute each call with its respective arguments
    T-->>R: ToolResponse for call_01
    T-->>R: ToolResponse for call_02
    Note over R: IDs, names, and order match assistant tool calls
    R->>M: Send back full conversation history
    M-->>U: Final AssistantMessage
~~~

The minimum history for a turn with tool calls includes:

1. Prior messages, including the `UserMessage`.
2. The `AssistantMessage` containing the list of tool calls just requested by the model.
3. The `ToolResponseMessage` containing the corresponding result for each tool call.
4. The subsequent assistant response after the model receives the results.

The assistant tool-call message must precede the tool response message. If you drop the assistant message or send only raw tool results, the model can no longer see which requests those results answer.

In Spring AI 2.1, `ToolResponseMessage` holds an ordered list of results. Each `ToolResponseMessage.ToolResponse` has three fields:

- `id`: ID of the tool call that the result answers.
- `name`: tool name.
- `responseData`: result payload as a string.

Consequently, every tool call needs a corresponding tool response. Maintain the original call order in the message so the history is easy to inspect and compatible with provider protocols.

## 3. The Safest Approach: Using ToolCallingManager

Under manual orchestration with `ChatModel` in Spring AI 2.x, `ChatModel` only returns the raw response. It does not automatically execute tool calls. `ToolCallingManager` handles resolving callbacks, executing tool calls, and creating `ToolExecutionResult`.

Synchronous loop example:

~~~java
ChatModel chatModel = ...;

// Spring Boot can provide ToolCallingManager automatically.
// If not using auto-configuration, create the manager with its builder.
ToolCallingManager toolCallingManager =
    ToolCallingManager.builder().build();

ToolCallback[] tools = ToolCallbacks.from(new InventoryTools());

ChatOptions chatOptions = ToolCallingChatOptions.builder()
    .toolCallbacks(tools)
    .build();

Prompt prompt = new Prompt(
    "Look up SKU-100 at warehouse HANOI and SKU-200 at warehouse DANANG.",
    chatOptions
);

ChatResponse response = chatModel.call(prompt);

while (response.hasToolCalls()) {
    ToolExecutionResult execution =
        toolCallingManager.executeToolCalls(prompt, response);

    if (execution.returnDirect()) {
        // The application returns history with tool results directly to the caller.
        return execution.conversationHistory();
    }

    // Keep the history produced by the manager intact.
    prompt = new Prompt(execution.conversationHistory(), chatOptions);
    response = chatModel.call(prompt);
}

String finalAnswer = response.getResult().getOutput().getText();
~~~

`executeToolCalls(prompt, response)` processes the tool call requests in the response and returns a `ToolExecutionResult`. Its `conversationHistory()` holds the original messages, the assistant tool-call request, and the executed tool responses.

Therefore, when using the manager, pass `conversationHistory()` directly as the messages of the next prompt. Do not append the assistant message or tool response again; doing so duplicates the same turn.

### 3.1. What the Manager Preserves for the Application

| Task | ToolCallingManager Responsibility |
|---|---|
| Read tool calls | Extracts the list of calls from the assistant response |
| Locate callbacks | Resolves callbacks by tool name |
| Pass arguments | Forwards JSON arguments to callbacks |
| Forward context | Passes `ToolContext` provided by the application |
| Execute | Invokes the matching callback |
| Build results | Creates tool responses linked to the executed calls |
| Update history | Returns conversation history with assistant calls and tool results |
| Return direct | Signals that results should be returned straight to the caller |

`ToolExecutionResult.returnDirect()` indicates whether results should go back to the model or be returned directly to the caller. When a turn has multiple tool calls, the outcome is considered return-direct only if every tool invoked in that turn is configured for return-direct.

## 4. Building ToolResponseMessage Manually with a Custom Executor

In some applications, a custom executor needs to control dispatch behavior, concurrency, or result capture. In those cases, the application can construct tool responses itself.

First, extract the exact assistant message and call list:

~~~java
AssistantMessage assistantMessage =
    response.getResult().getOutput();

List<AssistantMessage.ToolCall> calls =
    assistantMessage.getToolCalls();
~~~

Do not reconstruct tool calls from parsed JSON. Keep the original call objects returned by the model to preserve ID, name, and arguments.

After executing each call, create a `ToolResponse` using the ID and name directly from that call:

~~~java
List<ToolResponseMessage.ToolResponse> toolResponses =
    calls.stream()
        .map(call -> {
            String responseData = executeToolSafely(
                call.name(),
                call.arguments()
            );

            return new ToolResponseMessage.ToolResponse(
                call.id(),
                call.name(),
                responseData
            );
        })
        .toList();
~~~

Create the response message:

~~~java
ToolResponseMessage toolResponseMessage =
    ToolResponseMessage.builder()
        .responses(toolResponses)
        .build();
~~~

Then append messages in the exact order:

~~~java
List<Message> nextMessages =
    new ArrayList<>(prompt.getInstructions());

nextMessages.add(assistantMessage);
nextMessages.add(toolResponseMessage);

Prompt nextPrompt = new Prompt(nextMessages, chatOptions);
ChatResponse nextResponse = chatModel.call(nextPrompt);
~~~

These snippets illustrate the pattern for a custom execution path. `executeToolSafely` represents the application-implemented dispatch helper: finding an allowed callback, validating arguments, passing context, and converting errors into safe outputs. Unless you specifically need a custom executor, let `ToolCallingManager` perform these steps.

Note: `ToolResponseMessage.Builder.responses(List)` creates text-based results. In Spring AI 2.1, when you need rich payloads such as media or error flags in `ToolResultPart`, use `result(...)`, `results(...)`, or `parts(...)` and read them via `getResults()`. `getResponses()` is only a text view over result parts.

## 5. Multiple Tool Calls in the Same Turn

A response can contain multiple tool calls. There are two execution strategies:

- **Sequential:** suitable when a later tool depends on an earlier tool's output or operations have business ordering requirements.
- **Concurrent:** suitable when calls are independent and share no conflicting state.

Regardless of strategy, the final list of tool responses must correspond to the original order of `assistantMessage.getToolCalls()`.

Example:

| Position in Assistant Message | Tool Call ID | Tool | Arguments |
|---:|---|---|---|
| 0 | `call_01` | `lookupInventory` | SKU-100 |
| 1 | `call_02` | `lookupInventory` | SKU-200 |
| 2 | `call_03` | `lookupCustomer` | CUS-50 |

Suppose `call_03` finishes first, `call_01` finishes second, and `call_02` finishes last. When assembling results, the order must still be `call_01`, `call_02`, `call_03`. Completion timing must never dictate result placement in the message.

### 5.1. Running Concurrently While Collecting Results in Original Order

You can hold one future per call in the original list:

~~~java
List<CompletableFuture<ToolResponseMessage.ToolResponse>> pending =
    calls.stream()
        .map(call -> CompletableFuture.supplyAsync(() -> {
            String data = executeToolSafely(
                call.name(),
                call.arguments()
            );

            return new ToolResponseMessage.ToolResponse(
                call.id(),
                call.name(),
                data
            );
        }, executor))
        .toList();

// This stream traverses futures in the original order of calls,
// even if tasks may finish in a different order.
List<ToolResponseMessage.ToolResponse> orderedResponses =
    pending.stream()
        .map(CompletableFuture::join)
        .toList();
~~~

The `pending` list is created in `calls` order. Calling `join()` sequentially across this list collects results in the exact input order, even when later futures finish earlier.

Do not push results into a shared list as each task completes. That approach makes ordering dependent on tool latency and can break alignment with the model's requested order.

Run concurrently only when operations are independent. If two tools mutate the same resource, share data dependencies, or require transactional ordering, execute sequentially or use domain-level synchronization.

## 6. Do Not Confuse Tool Call ID with Tool Name or Index

These three values serve distinct roles:

| Value | Purpose | Is It Unique? |
|---|---|---|
| Tool call ID | Correlates a response with a specific invocation | Usually unique within a reply; provider-dependent |
| Tool name | Resolves the execution callback | Can appear multiple times in one reply |
| List index | Preserves ordering and internal correlation | Unique within a single reply |

For example, two calls to `lookupInventory` share the same name but have different IDs and arguments. Using `toolName` as a Map key to store results would cause the second call to overwrite the first.

In a custom executor, you can pair the index with the call object:

~~~java
record IndexedToolCall(
    int index,
    AssistantMessage.ToolCall call
) {}
~~~

The index is useful for tracking and restoring order. When building the tool response, still copy ID and name from the original call object.

### 6.1. Provider Omits ID or Returns Duplicate IDs

Some providers may omit IDs or return the same ID for two calls. Never assume ID is universally unique in every case.

- Keep the original order and original assistant reply object intact.
- Use position in the reply as the internal correlation key when IDs are missing or duplicated.
- Never alter IDs in the received assistant reply.
- With Spring AI 2.1's tool call confirmation flow, use `ToolCallDecisions.toolCallKeys(assistantMessage)` to generate decision keys: the ID if unique, otherwise positional keys such as `#0`, `#1`.
- Positional keys from `ToolCallDecisions` are for mapping confirmation decisions; never substitute them into the ID field of a tool response.

If a provider integration has specific rules for calls without IDs, verify that adapter/provider's expectations and preserve the exact data it expects. Never invent replacement IDs.

## 7. Handling Errors Without Breaking Correlation

If a tool fails, the conversation loop still needs a result tied to the right call. For recoverable errors, the application can return a sanitized error message as the tool result so the model can explain or suggest a next step.

Example:

~~~json
{
  "error": "INVENTORY_SERVICE_UNAVAILABLE",
  "message": "Unable to look up inventory at the moment. Please try again."
}
~~~

The tool response must still preserve the original call's ID and name:

~~~java
new ToolResponseMessage.ToolResponse(
    call.id(),
    call.name(),
    safeErrorJson
);
~~~

Never send stack traces, SQL, tokens, internal addresses, or sensitive data in a response to the model. Log full details server-side with an appropriate correlation ID; return a safe error code and message.

When using `ToolCallingManager`, callback exceptions go through `ToolExecutionExceptionProcessor`. Depending on policy, the processor converts the exception into a tool result message or throws it back to the caller. With a custom executor, the application must implement an equivalent policy and ensure every call in the batch is accounted for explicitly.

Never skip a failed call and send responses only for the remaining calls as if the batch were complete. If continuing, emit an error result with the matching ID for the failed call, or halt the turn and handle the error at the application level per your chosen contract.

## 8. Return Direct and Loop Termination

By default, tool results are sent back to the model so it can continue reasoning and formulate a final answer.

If a tool is configured with `returnDirect = true`, `ToolCallingManager` can instruct the application to return the result directly without calling the model again. Check `ToolExecutionResult.returnDirect()` before building the next prompt.

When multiple tool calls appear in one turn, `returnDirect()` is `true` only if all invoked tools are configured for return-direct. Never ignore remaining tool results simply because one call in the batch has return-direct set.

## 9. Streaming: Process Only Complete Tool Calls

In streaming, a provider can emit fragments of a tool call. These chunks may carry incomplete IDs, names, or partial JSON arguments.

Never execute a partial tool call. An individual argument fragment is generally not valid JSON and may not yet have a complete ID or name. Aggregate the stream into a complete response before checking `response.hasToolCalls()` and invoking tools.

Spring AI provides `MessageAggregator` and `ChatClientMessageAggregator` to assemble chunks. `AssistantMessage.getToolCalls()` and `hasToolCalls()` skip partial `ToolCallPart` fragments; complete tool calls are emitted afterward and executed only then.

If you need to show progress, you can send deltas to the UI as an argument-streaming status indicator. Never record those deltas as a complete tool call message in conversation history.

## 10. Testing IDs, Ordering, and History

A thorough test suite should verify all three dimensions: ID correlation, result ordering, and message sequencing.

| Scenario | What to Verify |
|---|---|
| Single tool call | Tool response uses the exact ID and name |
| Two calls with the same tool name | Both results retain distinct IDs and arguments |
| Multiple calls with different names | Each result matches the right callback |
| Tools finishing out of order | Response list still follows the original call order |
| One call fails | Error result retains the matching ID |
| Missing or duplicate IDs | Executor uses internal index without overwriting results |
| Assistant message | Preserved intact in history |
| Tool response message | Follows the assistant tool-call message |
| Next model turn | Receives full history containing tool results |
| Return direct | Does not call model again when result should return directly |
| Streaming | Partial tool calls are never executed |

Example test verifying ID matching:

~~~java
@Test
void toolResponsesKeepCallIdsAndOriginalOrder() {
    AssistantMessage.ToolCall first =
        new AssistantMessage.ToolCall(
            "call_01", "function", "lookupInventory",
            "{\"sku\":\"SKU-100\"}"
        );

    AssistantMessage.ToolCall second =
        new AssistantMessage.ToolCall(
            "call_02", "function", "lookupInventory",
            "{\"sku\":\"SKU-200\"}"
        );

    List<ToolResponseMessage.ToolResponse> responses = List.of(
        new ToolResponseMessage.ToolResponse(
            first.id(), first.name(), "{\"quantity\":12}"
        ),
        new ToolResponseMessage.ToolResponse(
            second.id(), second.name(), "{\"quantity\":4}"
        )
    );

    ToolResponseMessage message = ToolResponseMessage.builder()
        .responses(responses)
        .build();

    assertThat(message.getResponses())
        .extracting(ToolResponseMessage.ToolResponse::id)
        .containsExactly("call_01", "call_02");

    assertThat(message.getResponses())
        .extracting(ToolResponseMessage.ToolResponse::responseData)
        .containsExactly("{\"quantity\":12}", "{\"quantity\":4}");
}
~~~

Beyond builder unit tests, include integration tests for the manual loop:

1. Mocked model returns an assistant message with two tool calls.
2. Callbacks are invoked with each call's exact arguments.
3. Manager or custom executor constructs both tool responses.
4. History places the assistant message before the tool response message.
5. The next model turn receives both results.
6. The final response has no tool calls and is returned to the caller.

You do not need a live model for unit tests. Use mock callbacks and deterministic responses to verify exact ordering, IDs, and invocation counts.

## 11. Version Differences to Remember

In Spring AI 1.x, each `ChatModel` implementation contained an internal tool-calling loop. Applications typically did not see the intermediate messages exchanged with the model.

Starting in Spring AI 2.0, the internal loop was removed from `ChatModel`. Calling `chatModel.call(prompt)` returns responses with tool calls, and the application must orchestrate manually via `ToolCallingManager` or use `ChatClient` with `ToolCallingAdvisor`.

Spring AI 2.1 further clarifies the message model:

- `AssistantMessage.ToolCall` represents ID, type, name, and arguments.
- `ToolResponseMessage.ToolResponse` represents ID, tool name, and response text.
- `ToolResponseMessage` contains ordered result parts.
- `getResults()` returns `ToolResultPart` entries; `getResponses()` returns the text view of results.
- Avoid accessing the deprecated `responses` field; use accessors or the builder.

If upgrading from 1.x, inspect where your application maintains conversation history and move message-appending logic into your application's orchestration layer. Do not assume `ChatModel` still appends assistant tool-call messages and tool responses automatically as in older versions.

## 12. Checklist Before Sending History Back to the Model

- [ ] Preserve the assistant message containing tool calls from the original response.
- [ ] Create one tool response for every processed tool call.
- [ ] Copy exact IDs and names from each tool call.
- [ ] Never use tool name as a unique key.
- [ ] Keep result order matching the original call order.
- [ ] When executing concurrently, collect futures in the original list order.
- [ ] Append the assistant message before the tool response message.
- [ ] Avoid duplicating assistant calls or tool results in history.
- [ ] Handle errors with safe responses or halt the turn per policy.
- [ ] Check `returnDirect()` before calling the model again.
- [ ] Aggregate streaming tool calls before executing.
- [ ] Test duplicate tool names, missing/duplicate IDs, and out-of-order completion.

## References

- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html): manual loop, `ToolCallingManager`, `ToolExecutionResult`, and conversation history.
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool execution, result conversion, error handling, tool call limits, and user-controlled execution.
- [AssistantMessage.ToolCall API — 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/AssistantMessage.ToolCall.html): ID, type, name, and arguments structure.
- [ToolResponseMessage API — 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/ToolResponseMessage.html): ordered result parts, `getResults()`, and `getResponses()`.
- [ToolResponseMessage.ToolResponse API — 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/ToolResponseMessage.ToolResponse.html): meaning of ID, name, and responseData.
- [Tool Call Confirmation — Spring AI 2.1](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/tools/confirmation.html): decision keys by ID or position when IDs are missing or duplicated.

Preserving tool call IDs, assistant messages, and result ordering is essential so the model accurately knows which result answers which request. When using `ToolCallingManager`, Spring AI generates the assembled history; when building a custom executor, the application must ensure every result matches the IDs and ordering of the original reply.
