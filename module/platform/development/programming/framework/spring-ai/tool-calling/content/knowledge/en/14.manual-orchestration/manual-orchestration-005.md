# Manual Orchestration

## Building the Next Call Turn from Updated History

When an application manually orchestrates tool calling with `ChatModel`, after each tool execution the model must receive the complete context required to continue reasoning. Spring AI provides `ToolExecutionResult.conversationHistory()` to return the updated message list. The application uses this list as the contents of the next `Prompt`.

In the `SPRING_AI_TOOL_CALLING` module, the model only produces tool invocation requests; `ToolCallingManager` executes callbacks and returns results. The application is responsible for constructing the next turn, preserving message ordering, retaining tool configurations and `ToolContext`, and deciding when the loop terminates.

The core pattern of this lesson is:

```java
ToolExecutionResult result = toolCallingManager.executeToolCalls(prompt, response);
prompt = new Prompt(result.conversationHistory(), chatOptions);
response = chatModel.call(prompt);
```

`conversationHistory()` already includes the initial prompt, the model's tool call request, and the newly executed tool responses. Therefore, the application uses this history directly to build the new prompt rather than appending old messages again.

### 1. Why Build a Next Prompt?

`ChatModel` is a low-level request/response API. In Spring AI 2.x, `chatModel.call(prompt)` sends the prompt to the provider and returns the model's response. If the response contains tool calls, `ChatModel` neither executes callbacks automatically nor calls the provider again after tools run.

The application must orchestrate the steps:

1. Send the question along with the list of tool definitions to the model.
2. Receive a response containing one or more tool calls.
3. Call `ToolCallingManager.executeToolCalls(prompt, response)` to execute them.
4. Receive the `ToolExecutionResult` containing the updated conversation history.
5. Build a new `Prompt` from that history and send it back to the model.
6. Repeat until the response has no more tool calls or another termination condition is met.

With `ChatClient`, `ToolCallingAdvisor` performs this loop automatically. Manual orchestration with `ChatModel` is appropriate when the application has its own workflow engine, needs turn-by-turn control, or needs to pause between steps to wait for an external decision.

### 2. How Does History Change After a Tool Call?

Suppose the user asks: “Where is order ORD-2048?”. The initial prompt contains a system message and a user message. The model returns an assistant message requesting `lookup_order`. After the callback runs, Spring AI appends the corresponding tool response to the history.

```mermaid
flowchart TD
    A[Initial Prompt] --> B[SystemMessage]
    A --> C[UserMessage: Look up ORD-2048]
    B --> D[ChatModel returns AssistantMessage with tool call]
    C --> D
    D --> E[ToolCallingManager executes lookup_order]
    E --> F[ToolExecutionResult.conversationHistory]
    F --> G[SystemMessage]
    F --> H[Original UserMessage]
    F --> I[AssistantMessage: lookup_order request]
    F --> J[ToolResponseMessage: order result]
    G --> K[Next Prompt]
    H --> K
    I --> K
    J --> K
    K --> L[ChatModel continues and generates answer]
```

After execution, the history typically follows this order:

| Order | Message | Source | Role |
| --- | --- | --- | --- |
| 1 | `SystemMessage` | Initial prompt | Guides model behavior and scope |
| 2 | `UserMessage` | Initial prompt | User question |
| 3 | `AssistantMessage` with tool call | Model response | Records tool name, arguments, and tool call ID |
| 4 | `ToolResponseMessage` | `ToolCallingManager` | Execution result linked to the corresponding tool call |

If the model invokes multiple tools in the same turn, the history preserves the tool call requests and each tool's result matched by call ID. Receiving this history gives the model full context on which operations it requested and what each operation returned.

### 3. What Does `ToolExecutionResult.conversationHistory()` Contain?

`ToolExecutionResult` is returned by `ToolCallingManager` after processing tool calls. `conversationHistory()` returns the message list for the exchange, including:

- Messages already present in the input prompt.
- The model's assistant message containing tool call requests.
- Tool responses containing execution results.

It is the updated history needed to continue the same conversation turn. The application does not need to manually rebuild assistant tool-call messages or construct `ToolResponseMessage` instances when using `ToolCallingManager`.

```java
ToolExecutionResult result =
    toolCallingManager.executeToolCalls(prompt, response);

List<Message> updatedHistory = result.conversationHistory();
```

`updatedHistory` is properly assembled according to the tool-calling protocol. Use it directly as the message list for the next prompt.

### 4. Creating the Next `Prompt` from Updated History

The `Prompt(List<Message>, ChatOptions)` constructor combines the message history with the call configuration. In Spring AI 2.1.0, the standard pattern is:

```java
Prompt nextPrompt = new Prompt(
    result.conversationHistory(),
    chatOptions);

ChatResponse nextResponse = chatModel.call(nextPrompt);
```

The two parts of the prompt serve distinct roles:

- `result.conversationHistory()` carries the conversation content: system, user, assistant tool-call requests, and tool responses.
- `chatOptions` carries request configuration: tool callbacks, model options, and `ToolContext`.

Do not create the next prompt using only `new Prompt(result.conversationHistory())` if the request must preserve configured tool callbacks or context. With `ChatModel`, request-level options replace the model's default options; omitting options when creating the next prompt can strip configuration needed by subsequent turns.

### 5. Complete Example: Order Lookup and Building the Next Turn

The example below uses `ChatModel` directly, `ToolCallingManager`, and tools built from an object with `@Tool` methods.

The application can define a result type to clearly distinguish the two termination paths: the model generating a final answer vs. a tool returning a direct result.

```java
record OrchestrationOutcome(
        ChatResponse modelResponse,
        List<Generation> directToolGenerations) {
}

OrchestrationOutcome ask(String question) {
ToolCallingManager toolCallingManager = ToolCallingManager.builder().build();

ToolCallback[] tools = ToolCallbacks.from(new OrderTools(orderService));

ToolCallingChatOptions chatOptions = ToolCallingChatOptions.builder()
    .toolCallbacks(tools)
    .toolContext(Map.of(
        "tenantId", authenticatedUser.tenantId(),
        "userId", authenticatedUser.id()))
    .build();

Prompt prompt = new Prompt(
    List.of(
        new SystemMessage("Look up orders using the provided tool. Do not guess the status."),
        new UserMessage("Where is order ORD-2048?")
    ),
    chatOptions);

ChatResponse response = chatModel.call(prompt);

int maxIterations = 8;
int iteration = 0;
while (response.hasToolCalls()) {
    if (iteration++ >= maxIterations) {
        throw new IllegalStateException("Exceeded tool call round limit.");
    }

    ToolExecutionResult result =
        toolCallingManager.executeToolCalls(prompt, response);

    if (result.returnDirect()) {
        // Tool result is the final output; do not call the model again.
        return new OrchestrationOutcome(
            null, ToolExecutionResult.buildGenerations(result));
    }

    prompt = new Prompt(result.conversationHistory(), chatOptions);
    response = chatModel.call(prompt);
}

return new OrchestrationOutcome(response, List.of());
}
```

This code demonstrates the core of the loop. In a real application, wrap model outputs and `returnDirect` outputs in an application result type, enforce iteration limits, handle tool failures, and record request IDs. Outside Spring Boot auto-configuration, create `ToolCallingManager` as shown; with Spring Boot, inject the auto-configured `DefaultToolCallingManager`.

### 6. Why Must `ChatOptions` Be Preserved Across Turns?

Message history does not hold the entire request configuration. For example, `ToolContext` is passed separately to tools, not as messages read by the model. Tool callbacks are also declared in options so the provider sends tool definitions to the model.

Suppose the first turn uses:

```java
ToolCallingChatOptions chatOptions = ToolCallingChatOptions.builder()
    .toolCallbacks(orderTools)
    .toolContext(Map.of(
        "tenantId", "tenant-a",
        "userId", "user-17"))
    .build();
```

After a tool returns its result, creating the next prompt with different options or no options means subsequent turns may lose the same tool list or context. Consequences can include:

- The model no longer sees tools required to handle the next step of the question.
- Callbacks fail to receive the required `tenantId` or `userId`.
- The request uses different model parameters than the initial turn.
- Access permissions or data scoping become inconsistent within the same turn.

Therefore, preserve the request options throughout the loop. If the application needs to change options between turns, do so deliberately and ensure required callbacks, context, and security boundaries are maintained.

`ToolContext` should be populated from server-authenticated identity. Never take tenant, user, or role from model-generated content. Callbacks and services must still enforce authorization at execution time; preserving context across turns does not replace permission checks.

### 7. Avoid Duplicating Messages in History

A common mistake is taking `result.conversationHistory()` and appending the previous prompt or the latest assistant response again. This duplicates messages and breaks protocol ordering.

Example of what not to do:

```java
List<Message> messages = new ArrayList<>(prompt.getInstructions());
messages.addAll(result.conversationHistory()); // Duplicates the initial prompt
messages.add(response.getResult().getOutput()); // Tool call is already in history

prompt = new Prompt(messages, chatOptions);
```

`conversationHistory()` already contains the original prompt and the assistant message with tool calls. `ToolCallingManager` has also appended the tool responses. Thus, you simply need:

```java
prompt = new Prompt(result.conversationHistory(), chatOptions);
```

Each new round replaces the current prompt with the updated history. Do not append the new history onto the old history again.

### 8. Handling Multiple Tool Calls in the Same Turn

The model may request multiple tools in a single response. For example, an order question might require `lookup_order` and `get_shipping_status`. `ToolCallingManager.executeToolCalls(...)` executes those requests and returns a history containing the assistant message with tool calls and the corresponding tool responses.

The application should never match results by thread completion order or tool name alone. Tool responses must preserve the exact tool call ID so the provider knows which result answers which request. Use the `ToolExecutionResult.conversationHistory()` produced by the manager.

```java
if (response.hasToolCalls()) {
    ToolExecutionResult result =
        toolCallingManager.executeToolCalls(prompt, response);

    prompt = new Prompt(result.conversationHistory(), chatOptions);
    response = chatModel.call(prompt);
}
```

After the next turn, the model may request additional tools. Hence, the loop must not be written for a single call only. Loop until the response no longer contains tool calls or another stopping condition triggers.

### 9. Handling `returnDirect`

Some tools return results that are already sufficient for direct application use without needing the model to interpret them again. In such cases, the tool can set `returnDirect = true`.

After execution, check:

```java
if (result.returnDirect()) {
    List<Generation> generations =
        ToolExecutionResult.buildGenerations(result);
    return new OrchestrationOutcome(null, generations);
}
```

`OrchestrationOutcome` is the application-defined result type from the earlier example. The caller inspects `directToolGenerations` to build the direct output; if empty, it reads `modelResponse`.

`returnDirect()` returns `true` only when every tool call in that turn is configured for direct return. If at least one tool is not direct, the turn's results are sent back to the model and the loop continues.

When `returnDirect` is `true`, do not create a subsequent `Prompt` or call `chatModel.call(...)` again. The caller is responsible for transforming the tool result into an HTTP response, UI output, or suitable output format.

### 10. Single-Turn History vs. Multi-Turn User Conversation History

`ToolExecutionResult.conversationHistory()` manages the history required to complete the current tool-calling loop. If the application needs to remember multiple consecutive user questions, it must also persist the final result after the loop completes.

Example of a complete turn:

```text
SystemMessage
UserMessage: Where is order ORD-2048?
AssistantMessage: tool call lookup_order
ToolResponseMessage: order status
AssistantMessage: The order is in transit and expected to be delivered tomorrow.
```

Once `chatModel.call(prompt)` returns a final response with no tool calls, the final assistant message resides in `response`, not in the previous tool round's `ToolExecutionResult`. If the application retains history across user turns, append the final assistant message to the application's conversation store after handling the final response.

Example:

```java
List<Message> completedTurn = new ArrayList<>(prompt.getInstructions());
completedTurn.add(response.getResult().getOutput());

conversationStore.save(conversationId, completedTurn);
```

On the next user turn, the application loads the saved history, appends the new `UserMessage`, and builds a prompt with the appropriate options:

```java
List<Message> nextTurnMessages =
    new ArrayList<>(conversationStore.load(conversationId));
nextTurnMessages.add(new UserMessage("What about order ORD-2049?"));

Prompt nextTurnPrompt = new Prompt(nextTurnMessages, chatOptions);
```

This illustrates manual history management. Bound history length, prune or summarize old messages when approaching the context window limit, and ensure histories from two users or tenants are never mixed.

### 11. Do Not Confuse Message History with `ToolContext`

Message history is sent to the model. `ToolContext` holds runtime data not meant for the model, such as tenant ID, user ID, request ID, or application-verified authentication details.

In Spring AI 2.x, conversation history is no longer automatically added to `ToolContext`. This is an intentional design choice: tools should receive business arguments and needed runtime context, while conversation management belongs to the orchestration/advisor layer.

| Data | Where Stored / Passed | Visible to Model? |
| --- | --- | --- |
| User question | `Prompt` messages | Yes |
| Assistant tool-call request | Updated `Prompt` messages | Yes |
| Tool response | Updated `Prompt` messages | Yes |
| `tenantId`, `userId` | `ToolContext` in `ChatOptions` | No |
| Tool callbacks and schemas | `ToolCallingChatOptions` | Model sees schemas, not implementations |
| Internal tokens or secrets | Secure secret store/configuration | Never sent to history or tool results |

When constructing the next turn, pass options/context forward deliberately. Never put secrets into message history just to persist them across rounds.

### 12. Using `ChatClient` and `ToolCallingAdvisor` When Manual Orchestration Is Not Needed

If the application does not need step-by-step control, let `ChatClient` manage the loop:

```java
String answer = ChatClient.create(chatModel)
    .prompt()
    .user("Look up order ORD-2048")
    .tools(new OrderTools(orderService))
    .toolContext(Map.of(
        "tenantId", authenticatedUser.tenantId(),
        "userId", authenticatedUser.id()))
    .call()
    .content();
```

`DefaultChatClient` auto-registers `ToolCallingAdvisor` to execute tool calls, update conversation history, and call the model again. The advisor maintains full history inside the loop by default. The application does not have to manually build a new `Prompt` for each tool response.

If you manually configure `ToolCallingAdvisor` and place a memory advisor inside the loop, you can disable internal history via `disableInternalConversationHistory()` so the memory advisor owns intermediate messages. If the memory advisor sits outside the loop, keep `ToolCallingAdvisor`'s internal history enabled so each model call receives all prior tool calls and tool responses.

### 13. Streaming: Aggregate Each Round Before Building the Next Prompt

With `ChatModel.stream(prompt)`, tool-call arguments may arrive across multiple chunks. Never execute a tool while JSON arguments are incomplete. Aggregate a round's chunks into a complete `ChatResponse` first, then check `hasToolCalls()`.

Example using `MessageAggregator`:

```java
while (true) {
    AtomicReference<ChatResponse> aggregated = new AtomicReference<>();

    new MessageAggregator().aggregate(
        chatModel.stream(prompt).doOnNext(this::forwardChunkToClient),
        aggregated::set
    ).blockLast();

    ChatResponse response = aggregated.get();
    if (response == null || !response.hasToolCalls()) {
        break;
    }

    ToolExecutionResult result =
        toolCallingManager.executeToolCalls(prompt, response);

    if (result.returnDirect()) {
        break;
    }

    prompt = new Prompt(result.conversationHistory(), chatOptions);
}
```

The example uses `.blockLast()` to illustrate sequential orchestration. In reactive applications, do not block the event loop; compose aggregation, tool execution, and subsequent model calls using Reactor. Whether blocking or reactive, the rule remains: construct a new prompt only after aggregating the response and completing the current round's tool calls.

### 14. Common Mistakes When Building the Next Turn

| Symptom | Cause | Fix |
| --- | --- | --- |
| Model repeats the same tool call | Tool response was not added to history or history was assembled incorrectly | Use `result.conversationHistory()` for the next prompt |
| Provider reports missing tool response or mismatched tool call ID | Manually constructed messages or misordered results | Let `ToolCallingManager` produce tool responses |
| User/system messages appear multiple times | Appended new history onto old prompt even though history already contained prior messages | Replace the prompt with the new history rather than appending again |
| Subsequent turns cannot invoke tools | New prompt dropped `ToolCallingChatOptions` | Pass the same options or equivalent configuration |
| Tool does not receive tenant/user | Context was omitted from the new prompt's options | Preserve per-request `toolContext` across rounds |
| Infinite loop | Missing iteration limit or model keeps requesting tools | Enforce round limits and tool call limits |
| Direct result sent back to the model | Failed to check `result.returnDirect()` | Return the result directly to the caller and break the loop |
| Next user turn forgets the previous answer | Saved only tool execution history, omitting the final assistant message | Persist the final assistant message in the conversation store |

### 15. Testing History and Subsequent Prompts

Tests should verify both message contents and request configuration. Checking only the final text is insufficient to catch duplicated messages or lost `ToolContext`.

Cases to include:

- Initial prompt preserves the proper `SystemMessage` and `UserMessage`.
- A response with tool calls triggers execution of the expected callback.
- `conversationHistory()` contains the assistant tool-call request and corresponding tool response.
- The next prompt uses the exact updated history and the same `ChatOptions`.
- User/system messages are not duplicated across multiple rounds.
- Multiple tool calls preserve call IDs and tool response ordering.
- The model can request additional tools on a later round and the loop continues.
- `returnDirect` exits the loop without calling the model again.
- Round limit stops the loop when the model keeps requesting tools.
- Contexts from two concurrent requests do not mix tenant or user values.
- Streaming executes only after the response has been aggregated.
- The final assistant message is persisted to the conversation store for the next user turn.

Example assertion verifying the history passed to the next prompt:

```java
ToolExecutionResult result =
    toolCallingManager.executeToolCalls(prompt, responseWithToolCall);

Prompt nextPrompt = new Prompt(result.conversationHistory(), chatOptions);

assertThat(nextPrompt.getInstructions())
    .containsExactlyElementsOf(result.conversationHistory());
assertThat(nextPrompt.getOptions()).isSameAs(chatOptions);
```

This illustrates asserting on history and options; in actual tests, inspect specific roles, tool call IDs, tool names, and `ToolResponseMessage` payloads rather than only comparing the whole list.

### 16. Execution Procedure for Each Loop Round

1. Hold the current `Prompt`, including history and request `ChatOptions`.
2. Call `chatModel.call(prompt)` to obtain the response.
3. If `response.hasToolCalls()` is `false`, classify the final response and end the turn.
4. If tool calls are present, call `toolCallingManager.executeToolCalls(prompt, response)`.
5. If `result.returnDirect()` is `true`, deliver the tool result to the caller and stop.
6. If continuing, create a new prompt via `new Prompt(result.conversationHistory(), chatOptions)`.
7. Call the model with the new prompt and repeat, enforcing round limits and timeouts.
8. Once the final assistant response is received, save it along with the completed history if the application supports multi-turn user conversations.

`ToolExecutionResult.conversationHistory()` bridges tool execution and the next model invocation. Using this exact message list preserves the correlation between model requests and application results. Re-passing `ChatOptions` retains tool callbacks and `ToolContext`. Together, this enables the application to orchestrate multiple rounds without losing context or accidentally executing tools outside the request boundary.

### References

- [Spring AI 2.1.0 Reference — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 API — ToolExecutionResult](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolExecutionResult.html)
- [Spring AI 2.1.0 API — DefaultToolExecutionResult](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/DefaultToolExecutionResult.html)
- [Spring AI 2.1.0 Reference — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)

Examples in this lesson are based on Spring AI 2.1.0. When using a different version, verify the APIs for `ToolExecutionResult`, `ToolCallingChatOptions`, `Prompt`, and the corresponding tool-calling mechanism; note in particular that Spring AI 1.x had an internal tool execution loop inside each `ChatModel`, whereas Spring AI 2.x moves orchestration responsibility to the caller or `ToolCallingAdvisor`.
