# Automatic Loop

## Identifying Responses That Need Tool Execution vs. Completed Responses

In tool calling, not every response from a model is the final answer for the user. Some responses contain requests to call one or more tools; some contain completed content; and others are truncated, blocked by filters, or awaiting user confirmation of an action.

In the `SPRING_AI_TOOL_CALLING` module, the application supplies tool definitions through `@Tool`, `ToolCallback`, input schemas, and `ToolContext`. The model decides whether to request a tool call. The application executes the request and sends the result back to the model so it can continue answering. For the loop to work properly, you must accurately identify the response type before deciding the next step.

In Spring AI 2.1.0, the direct signal for whether the model requested tools is `ChatResponse.hasToolCalls()`. `ToolCallingAdvisor` uses this exact condition by default to decide whether to continue the loop. The finish reason adds further context on why the model stopped, helping the application distinguish normal completion from token limits, refusals, or content filters.

### 1. Three Message Roles in a Tool-Calling Round

Before examining finish reasons, distinguish the three kinds of content that commonly appear in a conversation:

| Type | Source | Meaning |
| --- | --- | --- |
| Tool-call request | Model | The model asks the application to run a tool with a specific name and arguments |
| Tool response | Application after callback runs | Execution result tagged to the corresponding tool call and added to conversation history |
| Final assistant response | Model | Content generated after the model receives sufficient context, typically the final answer for the user |

For example, suppose a user asks: "Where is order ORD-2048 and when is it expected to arrive?". The model may request `lookup_order` and `get_delivery_status`. Those are tool-call requests. The application runs both callbacks, fetches data from the order and shipping systems, and appends the tool responses to history. The model receives the updated history and generates an answer such as "The order left the Hanoi warehouse and is scheduled for delivery tomorrow". Only that last message is the final assistant response.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Application / ChatClient
    participant M as Model
    participant T as ToolCallingManager
    participant S as Business Service

    U->>A: Ask order status
    A->>M: Prompt + tool definitions
    M-->>A: Tool-call request: lookup_order
    A->>T: Execute tool call
    T->>S: Look up order
    S-->>T: Order data
    T-->>A: Tool response
    A->>M: Conversation history + tool response
    M-->>A: Final assistant response
    A-->>U: Completed answer
```

A tool-call request is not an execution result. A tool response is not necessarily the model's final answer either. When the application sends a tool response back to the model, the model may request additional tools or generate a final answer.

### 2. Using `ChatResponse.hasToolCalls()` to Detect Tool Call Requests

`ChatResponse.hasToolCalls()` returns `true` when the response contains at least one tool execution request. This is the direct signal that the model wants the application to do more work.

```java
ChatResponse response = chatModel.call(prompt);

if (response.hasToolCalls()) {
    // The model requested execution of at least one tool.
    ToolExecutionResult result =
        toolCallingManager.executeToolCalls(prompt, response);
}
else {
    // No tool calls in this response.
    // Check finish reason before classifying the result for the user.
}
```

Do not scan natural-language text for phrases like "call tool", "search", or "looking up" to detect tool calls. That is just natural language; the model might say it will look something up without emitting a structured tool-call request. Conversely, a response containing tool calls may have no human-readable text at all.

`hasToolCalls()` also does not mean the tools have already run. It only indicates that the model requested execution. Callbacks run only when `ToolCallingManager` or an equivalent orchestrator receives and executes that request.

### 3. Finish Reason Tells You Why the Model Stopped

Each `Generation` carries metadata about why the model stopped. `getFinishReason()` returns the raw provider-specific string, such as `stop`, `end_turn`, `STOP`, `content_filter`, `refusal`, or `SAFETY`. These names vary across providers.

Spring AI 2.1.0 introduces `FinishReasonCategory` to normalize common stop reasons:

| Category | Meaning | How the application should interpret it |
| --- | --- | --- |
| `COMPLETED` | The model finished generating the answer | Can be treated as a normal ending after checking content and business rules |
| `TRUNCATED` | Output was cut off due to length or token limit | Content may be incomplete; consider continuing or reporting the limit |
| `TOOL_CALL` | The model requested tool calls | Hand off the request to the tool-execution mechanism if valid tool calls exist |
| `FILTERED` | Safety filter stopped the response or the model refused | Handle as blocked/refused; do not treat as a normal answer |
| `OTHER` | Reason has no shared meaning or is not yet recognized by Spring AI | Inspect provider-specific metadata and application policy |
| `UNSPECIFIED` | Provider did not supply a finish reason | Rely on content and other structured signals; do not assume completion |

Reading the category on a generation:

```java
Generation generation = response.getResult();

if (generation != null) {
    ChatGenerationMetadata metadata = generation.getMetadata();
    FinishReasonCategory category = metadata.getFinishReasonCategory();
    String rawReason = metadata.getFinishReason();

    // category is the normalized value; rawReason is the provider-returned name.
}
```

At the response level, `response.hasFinishReasonCategory(category)` returns `true` if at least one generation ended with that category. `response.hasFinishReasons(Set<String>)` compares raw provider finish reasons case-insensitively.

### 4. Do Not Treat Raw Finish Reasons as a Universal Standard

Two providers may use the same raw finish reason for different situations, or use two different names for the same meaning. Spring AI classifies based on each `ChatModel`'s knowledge of its provider's responses.

For example:

- OpenAI may report a normal raw finish reason of `stop` while a separate metadata field indicates a model refusal. Spring AI classifies that generation as `FILTERED` and stores the refusal details in the message metadata.
- Gemini and Ollama may report a normal raw stop when the model requests a tool. Spring AI still classifies that generation as `TOOL_CALL`.

Therefore, avoid writing logic that checks only `"tool_calls".equals(rawFinishReason)` across all providers. If the application needs portable stop-reason checks, prefer `FinishReasonCategory`. Raw finish reasons are better suited for logging, provider diagnostics, or rules tailored to a specific known model.

### 5. Combining `hasToolCalls()` and Finish Reason

These two signals answer two different questions:

- `hasToolCalls()`: did the model request running a tool in this response?
- Finish reason category: how does the provider classify why the generation stopped?

In Spring AI 2.1.0, `ToolCallingAdvisor` uses a default checker equivalent to:

```java
response -> response != null && response.hasToolCalls()
```

This is a suitable default for most applications because it relies on structured tool requests rather than provider-specific finish-reason strings.

If your application needs a stricter policy, you can supply a custom `ToolExecutionEligibilityChecker`. The example below continues only when the response has tool calls and the model classifies the finish reason as `TOOL_CALL`:

```java
ToolExecutionEligibilityChecker checker = response ->
    response != null
        && response.getResult() != null
        && !response.getResult().getOutput().getToolCalls().isEmpty()
        && response.getResult().getMetadata().getFinishReasonCategory()
            == FinishReasonCategory.TOOL_CALL;

ToolCallingAdvisor advisor = ToolCallingAdvisor.builder()
    .toolExecutionEligibilityChecker(checker)
    .build();
```

This is stricter than the default policy. Use it only when your provider and Spring AI version consistently classify the category across all models you use. If the category is omitted or unmapped, the checker may skip a valid tool call. Do not add finish-reason checks merely to check more signals; clarify the exact goal of the extra condition first.

The checker example above pairs tool calls with the finish category of the first generation. It assumes one generation per response. If configured for multiple generations, specify which generation is allowed to execute and inspect tool calls and metadata on that same generation; never pair one generation's tool calls with another generation's finish category.

### 6. Decision Table by Response Type

| `hasToolCalls()` | Finish category | Interpretation | Next step |
| --- | --- | --- | --- |
| `true` | `TOOL_CALL` | Tool call requested | Execute tool calls per configured permissions and limits |
| `true` | `UNSPECIFIED` or `OTHER` | Tool call requested, but provider classification unclear | Default still relies on structured tool calls; log metadata for tracking |
| `false` | `COMPLETED` | Model completed generation | Return content to user after checking application policies |
| `false` | `TRUNCATED` | Model stopped due to length limit | Report incomplete output or continue with a dedicated strategy |
| `false` | `FILTERED` | Response blocked or refused | Handle refusal/filter; do not treat as normal completion |
| `false` | `OTHER` or `UNSPECIFIED` | No tool call and unclear stop reason | Inspect text, metadata, and business rules before concluding |

Having no tool calls only means the loop has no tools to execute for that response. It does not prove the answer is complete, accurate, or safe to show the user. Finish category and metadata help classify why generation stopped, while the application must still validate the output against business requirements.

### 7. Multiple Tool Calls in a Single Response

A single response can include multiple tool calls. For example, the model requests `lookup_order` and `get_shipping_status` in the same turn. `hasToolCalls()` is merely a boolean flag indicating at least one request; it does not report the count or individual status of each tool.

`ToolCallingManager.executeToolCalls(prompt, response)` takes the response and executes its tool calls. The resulting `ToolExecutionResult` holds the updated conversation history, including the model's tool call requests and the corresponding tool responses. The advisor sends this history back to the model so it can proceed.

```java
if (response.hasToolCalls()) {
    ToolExecutionResult result =
        toolCallingManager.executeToolCalls(prompt, response);

    // History includes the assistant tool-call request and tool responses.
    Prompt nextPrompt = new Prompt(result.conversationHistory(), chatOptions);
    ChatResponse nextResponse = chatModel.call(nextPrompt);
}
```

Do not assume one tool call corresponds to one final response. The model can request multiple tools in a single turn, and then request more tools after seeing the initial results. The application must preserve the exact tool call IDs and matching tool responses in history.

### 8. When Does the Loop Terminate?

With `ChatClient`, `DefaultChatClient` auto-registers `ToolCallingAdvisor` when tools are present. The advisor owns the loop and repeats until the response has no tool calls or a special termination condition occurs.

Default flow:

1. Send the prompt and tool definitions to the model.
2. Receive the response.
3. If `hasToolCalls()` is `true`, hand the requests to `ToolCallingManager`.
4. Append tool responses to the conversation history.
5. Send the updated history to the model.
6. Repeat until no tool calls remain.
7. Return the final response to the caller.

```mermaid
flowchart TD
    A[ChatClient sends prompt] --> B[Model returns ChatResponse]
    B --> C{hasToolCalls?}
    C -->|Yes| D[ToolCallingManager executes callback]
    D --> E[Append tool responses to history]
    E --> B
    C -->|No| F[Check finish category and content]
    F --> G[Return result or handle special state]
```

In Spring AI 2.x, if you call `ChatModel` directly, the model only returns the raw response and does not run tools automatically. The caller must write the loop itself. This is a major difference from Spring AI 1.x, where each `ChatModel` contained an internal tool-execution loop.

### 9. Example: Manually Orchestrating the Loop with `ChatModel`

The following example illustrates checking `hasToolCalls()` when the application orchestrates manually. `renderDirectToolResult(...)` and `classifyFinalResponse(...)` are application helpers to convert results according to your actual API contract.

```java
public String askWithTools(String question) {
    Prompt prompt = new Prompt(question, chatOptions);
    ChatResponse response = chatModel.call(prompt);

    int maxIterations = 8;
    int iteration = 0;

    while (response.hasToolCalls()) {
        if (iteration++ >= maxIterations) {
            throw new IllegalStateException("Tool-calling loop limit exceeded.");
        }

        ToolExecutionResult result =
            toolCallingManager.executeToolCalls(prompt, response);

        if (result.returnDirect()) {
            return renderDirectToolResult(result);
        }

        prompt = new Prompt(result.conversationHistory(), chatOptions);
        response = chatModel.call(prompt);
    }

    return classifyFinalResponse(response);
}
```

In the normal termination branch, `classifyFinalResponse` should check the finish category before extracting text:

```java
private String classifyFinalResponse(ChatResponse response) {
    Generation generation = response.getResult();
    if (generation == null) {
        throw new IllegalStateException("Model did not return a generation.");
    }

    FinishReasonCategory category = generation.getMetadata().getFinishReasonCategory();
    if (category == FinishReasonCategory.FILTERED) {
        throw new IllegalStateException("Response was refused or blocked by content filter.");
    }

    if (category == FinishReasonCategory.TRUNCATED) {
        throw new IllegalStateException("Response incomplete due to length limit.");
    }

    return generation.getOutput().getText();
}
```

The example uses `IllegalStateException` to make the branches clear. A real application should map filtered, truncated, or missing-generation cases to error codes and messages appropriate for its API. For `OTHER` or `UNSPECIFIED`, decide based on provider behavior and product policy rather than assuming success.

### 10. The `returnDirect` Case

Some tools produce a final result directly without needing further interpretation by the model. Setting `returnDirect = true` in tool metadata lets `ToolCallingAdvisor` stop the loop right after executing the tool and return the tool result directly to the caller.

A fitting example is a RAG retrieval tool that produces the exact content to display or a tool returning a structured result that the application wants to handle directly.

When `returnDirect` is enabled:

1. The tool still executes normally.
2. `ToolCallingAdvisor` reads the flag on `ToolExecutionResult`.
3. The advisor terminates the loop.
4. The tool result is returned to the caller as a `ChatResponse` whose generation content is the tool's result.

The model never receives the tool result and generates no further answer. This is a valid loop termination path, though it does not mean the model just completed a text answer. If a turn contains multiple tool calls, `returnDirect` applies only when every tool call in the turn has `returnDirect = true`; otherwise, the results are sent back to the model and the loop continues.

### 11. The Awaiting User Confirmation Case

A tool with side effects such as canceling an order, sending an email, or making a payment may require confirmation. In Spring AI 2.1.0, `ToolCallingManager` can throw `ToolCallConfirmationRequiredException` when it encounters a tool call requiring a user decision.

When this happens:

- `ToolCallingAdvisor` stops the loop.
- None of the tool calls in that reply are executed.
- The advisor returns a response to the caller along with the list of awaiting call keys in metadata under `ToolCallDecisions.AWAITING_DECISION_METADATA_KEY`.
- The application presents the action needing confirmation, collects allow/deny decisions, and calls `ToolCallingManager` again with those decisions.
- The application sends the tool results or denial notice back to the model in the next request to continue the conversation.

This is a paused state—neither a final assistant answer nor a completed tool response. The application must retain the conversation history along with user decisions to resume the exact turn properly.

### 12. Distinguishing Token Limits, Tool Errors, and Completed Responses

Not every stop of the loop means the model answered successfully.

| Situation | Common signal | Handling approach |
| --- | --- | --- |
| Model requests a tool | `hasToolCalls() == true` | Execute the tool call |
| Model finished answering | No tool calls, category `COMPLETED` | Present the answer |
| Model hit length limit | Category `TRUNCATED` | Report incomplete content or continue under controlled limits |
| Model refused or was filtered | Category `FILTERED` | Return refused/blocked status |
| Tool execution failed | `ToolExecutionException` or tool error response per exception processor | Handle error; optionally send a safe error to the model so it can respond |
| Call limit exceeded | `ToolCallLimitExceededException` or error tool response per config | Stop or inform the model the limit was reached |
| Awaiting confirmation | `ToolCallConfirmationRequiredException` and awaiting-decision metadata | Pause and wait for user decision |
| Tool returns directly | `ToolExecutionResult.returnDirect() == true` | Return tool result to caller without calling the model again |

Spring AI 2.1 enforces per-tool and total call limits within a turn. When exceeded, the manager throws `ToolCallLimitExceededException` by default; `ToolCallingAdvisor` returns the error as the final response. You can configure `RETURN_ERROR_RESPONSE` to generate an error tool response for the model and keep the conversation going. Limits prevent runaway loops or excessive tool invocations.

### 13. Handling Multiple `Generation` Instances

`ChatResponse` can contain multiple `Generation` instances, each with its own metadata. `getResult()` returns only the first generation; `getResults()` returns the full list. `hasFinishReasonCategory(category)` checks whether any generation ended with that category.

Therefore, if your application requests multiple generations in a single response, do not inspect only `getResult()` and assume every generation shares the same finish reason. Inspect each generation individually when separate evaluation is needed:

```java
for (Generation generation : response.getResults()) {
    ChatGenerationMetadata metadata = generation.getMetadata();
    FinishReasonCategory category = metadata.getFinishReasonCategory();

    // Classify this generation by its own metadata.
}
```

For typical tool calling, single-generation configuration is far more common. If a provider supports multiple generations, define clearly which generation's tool calls the application processes and how results are combined before execution.

### 14. Streaming: Never Execute from a Partial Argument Fragment

During streaming, some providers split tool-call arguments across multiple chunks. Each chunk may contain only a fragment of JSON, for example:

```text
Chunk 1: {"order
Chunk 2: Id":"ORD-
Chunk 3: 2048"}
```

These fragments are represented as partial `ToolCallPart` elements. A partial `ToolCallPart` is not yet a complete tool call; `AssistantMessage.getToolCalls()` and `ChatResponse.hasToolCalls()` ignore partial parts. `ToolCallingManager` executes only when a complete tool call appears in the aggregated response.

Never invoke a tool immediately on the first chunk or while JSON arguments are incomplete. In a manually orchestrated stream, use `ChatClientMessageAggregator` to combine chunks into a `ChatClientResponse`, then check `response.chatResponse().hasToolCalls()` before calling `ToolCallingManager`.

When using `ChatClient` with the automatic `ToolCallingAdvisor`, the advisor handles both `.call()` and `.stream()`. Tool-call chunks are processed by the advisor inside the loop; argument deltas may still be emitted to subscribers for progress UI updates, but they are not complete tool calls. If you only want to observe per-iteration progress, placing a custom advisor inside the loop is usually preferable to disabling auto-registration. When orchestrating streaming manually, the application must handle chunk aggregation, UI progress streaming, and conversation history across iterations.

### 15. Testing Continuation and Termination Conditions

Tests should prove that the application executes tools only on complete tool-call requests and handles every termination type correctly.

**Testing response classification:**

- Responses with tool calls make `hasToolCalls()` return `true`.
- Text-only responses do not trigger tool execution.
- Responses with `COMPLETED` are classified as finished generations.
- Responses with `TRUNCATED` are not treated as complete answers.
- Responses with `FILTERED` are handled as refused/blocked.
- Different raw finish reasons mapping to the same category are handled consistently.
- `OTHER` and `UNSPECIFIED` flow through an explicit policy branch.

**Testing the loop:**

- When a response has tool calls, `ToolCallingManager` is invoked.
- Tool responses are added to conversation history before the next model turn.
- The loop stops when the response contains no tool calls.
- Multiple tool calls in the same turn are processed properly.
- `returnDirect` stops the loop when all tools in the turn are direct.
- Confirmation-required stops the loop without running any tool call in that reply.
- Exceeding tool call limits is handled per configuration.

**Testing streaming:**

- Partial `ToolCallPart` deltas do not trigger execution.
- Only aggregated responses with complete tool calls are executed.
- Text chunks and argument deltas are delivered appropriately to the UI.
- Canceling the stream stops loop continuation per application policy.

Example test for a custom eligibility condition:

```java
@Test
void requiresToolCallAndToolCallFinishCategory() {
    ToolExecutionEligibilityChecker checker = response ->
        response != null
        && response.getResult() != null
        && !response.getResult().getOutput().getToolCalls().isEmpty()
        && response.getResult().getMetadata().getFinishReasonCategory()
            == FinishReasonCategory.TOOL_CALL;

    assertThat(checker.isToolCallResponse(responseWithToolCallCategory()))
        .isTrue();
    assertThat(checker.isToolCallResponse(responseWithoutToolCalls()))
        .isFalse();
}
```

This test demonstrates a strict policy. If your application uses multiple providers, add tests for how each provider classifies finish reasons so the checker does not drop valid tool calls.

### 16. Checklist When Inspecting a Model Response

Before returning content to the user or running tools, check in order:

1. Is there a valid `ChatResponse` and generation?
2. Is `hasToolCalls()` `true`? If so, handle tool calls before treating the response as a final answer.
3. If there are no tool calls, is the finish category `COMPLETED`, `TRUNCATED`, `FILTERED`, `OTHER`, or `UNSPECIFIED`?
4. Is there a special state such as `returnDirect`, awaiting confirmation, or tool call limit exceeded?
5. If streaming, has the response been aggregated and is the tool call complete?
6. Does the conversation history preserve the assistant tool-call request and matching tool responses?
7. Can the content be returned to the user, or should a refused, incomplete, or confirmation-pending status be shown?

The practical rule is to use `hasToolCalls()` to detect tool execution requests, use finish reason categories to understand why the model stopped, and use `ToolExecutionResult` state or exceptions to handle special branches. Never treat a response without tool calls as a successful answer if metadata shows the content was truncated or blocked.

### References

- [Spring AI 2.1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 Reference — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 Reference — ChatClient API and Finish Reason Categories](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 Reference — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1.0 API — ChatResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/model/ChatResponse.html)
- [Spring AI 2.1.0 Reference — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/confirmation.html)

API examples in this article are based on Spring AI 2.1.0. `FinishReasonCategory` and `ChatResponse.hasFinishReasonCategory(...)` were introduced in 2.1.0; if your project uses an older minor version, check the corresponding APIs and how your provider maps finish reasons.
