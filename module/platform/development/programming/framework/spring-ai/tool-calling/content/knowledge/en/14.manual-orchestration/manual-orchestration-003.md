# Reading Tool Calls from ChatResponse and Preparing Execution Context

When the model requests a tool invocation, Spring AI returns a `ChatResponse` containing the assistant message and a list of tool calls. Each tool call carries an **ID**, **tool name**, **call type**, and **arguments as a JSON string**. The application reads this data to understand what the model is requesting, then prepares callbacks, validates arguments, and attaches a trusted context before execution.

A key principle in a manual orchestration flow is that `ChatResponse` is solely the output returned by the model. The presence of a tool call in the response does not mean the tool has already run. The application is responsible for checking the request, resolving the appropriate callback, enforcing policies, and returning accurate results to the conversation.

## 1. Where Are Tool Calls Located in ChatResponse?

In Spring AI, the response structure typically follows this hierarchy:

1. `ChatResponse` contains one or more `Generation` instances.
2. Each `Generation` holds the `AssistantMessage` produced by the model.
3. `AssistantMessage` contains text content, metadata, and any `ToolCall` objects if the model requested tool invocations.
4. Each `AssistantMessage.ToolCall` provides `id`, `type`, `name`, and `arguments`.

```mermaid
flowchart TD
    A["ChatResponse"] --> B["Generation"]
    B --> C["AssistantMessage"]
    C --> D["getToolCalls()"]
    D --> E["ToolCall: id"]
    D --> F["ToolCall: type"]
    D --> G["ToolCall: name"]
    D --> H["ToolCall: arguments JSON"]
    E --> I["Prepare invocation"]
    F --> I
    G --> I
    H --> I
```

Example of a model requesting an order lookup:

```json
{
  "role": "assistant",
  "tool_calls": [
    {
      "id": "call_order_01",
      "type": "function",
      "function": {
        "name": "getOrderStatus",
        "arguments": "{\"orderId\":\"ORD-42\"}"
      }
    }
  ]
}
```

In Spring AI's Java API, you do not need to parse the JSON wire format above yourself. The provider adapter normalizes tool calls into `AssistantMessage.ToolCall` instances for the application to read via accessors.

## 2. Inspecting the Response Before Reading Tool Calls

`ChatResponse.hasToolCalls()` is a quick way to check whether the model requested tool execution. If there are no tool calls, the application can extract the final answer text from the first generation:

```java
ChatResponse response = chatModel.call(prompt);

if (response == null || !response.hasToolCalls()) {
    Generation generation = response != null ? response.getResult() : null;
    String answer = generation != null
            ? generation.getOutput().getText()
            : "";
    return answer;
}
```

`getResult()` returns the first generation and may be `null` if the response has no results. In standard chat configurations with a single candidate, this is usually the generation to process. `getResults()` returns the full list of generations; if the application configures multiple candidates (`n > 1`), determine the selected candidate according to your provider policy before executing tool calls. Never treat alternative candidates as sequential steps of the same plan.

## 3. Reading the AssistantMessage.ToolCall List

When the response contains tool calls, retrieve the assistant message and read the list of calls:

```java
import java.util.List;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.model.ChatResponse;

Generation generation = response.getResult();
if (generation == null) {
    throw new IllegalStateException("ChatResponse has no Generation");
}

AssistantMessage assistantMessage = generation.getOutput();
List<AssistantMessage.ToolCall> toolCalls = assistantMessage.getToolCalls();

for (AssistantMessage.ToolCall toolCall : toolCalls) {
    String id = toolCall.id();
    String type = toolCall.type();
    String name = toolCall.name();
    String argumentsJson = toolCall.arguments();

    log.info("Model requested tool: id={}, type={}, name={}", id, type, name);
}
```

Each field has a distinct purpose:

| Field | Meaning | Usage |
| --- | --- | --- |
| `id()` | Identifier of this specific call | Preserve as-is to correlate results with the corresponding request |
| `type()` | Provider-normalized tool call type | Use when handling differs by call/provider type |
| `name()` | Name of the tool the model wants to invoke | Look up the callback in the permitted tool set |
| `arguments()` | JSON string containing parameters | Parse and validate against the input schema/DTO |

`AssistantMessage.ToolCall` is a record, so access fields with `id()`, `type()`, `name()`, and `arguments()`. Do not call `toString()` to parse or log the entire record, as arguments may contain sensitive data.

## 4. Distinguishing ID, Tool Name, and Arguments

Three fields are commonly confused:

- **ID** identifies one specific call instance. The same tool can be called multiple times within a single response, each with its own ID.
- **Tool name** identifies which callback should be resolved, e.g., `getOrderStatus`.
- **Arguments** describe the input values the model wants to pass to the callback, e.g., `{"orderId":"ORD-42"}`.

Never substitute the tool name for the ID. If a response contains two calls to `searchCustomer` with two different argument sets, they are still two separate invocations. When constructing a tool response manually, the result's ID must match the original request's ID. Never generate a new ID to replace the one returned by the provider.

Some providers may omit IDs or return duplicate IDs. If you build your own request/response matching protocol, follow the identification rules of your active provider; do not guess IDs. `ToolCallingManager` is a safer choice when you want Spring AI to manage pairing tool calls with tool responses.

## 5. Parsing JSON Arguments into Typed Data

`arguments()` is a raw JSON string, not a validated Java object. Parse it with Jackson or an appropriate converter and validate the fields before execution.

Example DTO for an order lookup tool:

```java
public record OrderStatusRequest(String orderId) {
}
```

Reading arguments:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonNode arguments = objectMapper.readTree(toolCall.arguments());
if (!arguments.isObject()) {
    throw new IllegalArgumentException("Tool arguments must be a JSON object");
}

OrderStatusRequest request = objectMapper.treeToValue(
        arguments, OrderStatusRequest.class);

if (request.orderId() == null || request.orderId().isBlank()) {
    throw new IllegalArgumentException("orderId is required");
}
```

For tools with no parameters, providers typically represent arguments as an empty object `{}`. Handle this case according to the tool's schema; never replace malformed or truncated JSON with `{}` as doing so can mask data errors.

JSON Schema helps the model produce properly structured arguments, but the application must still validate them. Check types, required fields, lengths, formats, numeric bounds, unexpected extra fields, and business rules. Do not assume the model or provider will always return valid JSON.

### Never Use Arguments as an Identity Source

If the model includes `tenantId`, `userId`, `role`, or `isAdmin` in arguments, never use those fields to make authorization decisions. Identity and tenant must come from verified authentication/session state and be passed via `ToolContext`. Arguments should only carry business inputs that the model is permitted to propose.

## 6. Preparing Execution Context from the Application

Before sending the prompt, the application constructs context from the authenticated principal. Context may include subject, tenant, conversation ID, and request ID:

```java
public record ToolExecutionContext(
        String subjectId,
        String tenantId,
        String conversationId,
        String requestId) {
}

ToolExecutionContext executionContext = new ToolExecutionContext(
        authenticatedSubjectId,
        authorizedTenantId,
        authorizedConversationId,
        requestId);
```

Pass the context into `ToolCallingChatOptions` along with the callbacks:

```java
import java.util.Map;
import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbacks;

ToolCallback[] callbacks = ToolCallbacks.from(orderTools);

ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(callbacks)
        .toolContext(Map.of("execution", executionContext))
        .build();

Prompt prompt = new Prompt(
        "Check the status of order ORD-42.",
        options);
```

`ToolContext` is passed directly to the callback at execution time and is not included in the JSON arguments visible to the model. Each request must construct its own context. Never store `subjectId`, `tenantId`, or `ToolContext` in a mutable field on a singleton callback.

## 7. Building an Invocation Plan Before Execution

In a custom orchestrator, you can map parsed tool calls into an internal structure to inspect before invoking callbacks:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.ArrayList;
import java.util.List;
import org.springframework.security.access.AccessDeniedException;

public record PreparedToolInvocation(
        String toolCallId,
        String toolName,
        JsonNode arguments) {
}
```

Example of preparing each invocation:

```java
List<PreparedToolInvocation> prepared = new ArrayList<>();

for (AssistantMessage.ToolCall toolCall : toolCalls) {
    if (toolCall.name() == null || toolCall.name().isBlank()) {
        throw new IllegalArgumentException("Tool name is missing");
    }

    if (!allowedToolNames.contains(toolCall.name())) {
        throw new AccessDeniedException("Tool is not permitted");
    }

    JsonNode args = objectMapper.readTree(toolCall.arguments());
    if (!args.isObject()) {
        throw new IllegalArgumentException("Arguments must be a JSON object");
    }

    prepared.add(new PreparedToolInvocation(
            toolCall.id(), toolCall.name(), args));
}
```

This is a preparation and validation step, not callback execution yet. The allowlist should be derived from the tools the application registered for the request. The fact that the model returned a tool name does not automatically make that tool valid.

You can add a policy decision step prior to execution: verify whether the caller is authorized to invoke the corresponding action on the resource identified by the arguments. For write operations, verify approval or require user confirmation before proceeding to execution.

## 8. Using ToolCallingManager to Execute After Reading the Response

In most cases, you do not need to write your own callback resolver and response assembler. `ToolCallingManager` accepts the `Prompt` and `ChatResponse`, resolves callbacks by name, passes arguments, forwards `ToolContext` from options, and produces a `ToolExecutionResult` with the updated conversation history.

```java
import org.springframework.ai.model.tool.ToolCallingManager;
import org.springframework.ai.model.tool.ToolExecutionResult;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.model.tool.ToolCallingChatOptions;

void runManualLoop(ChatModel chatModel, Prompt prompt, ToolCallingChatOptions options) {
    ToolCallingManager toolCallingManager = ToolCallingManager.builder().build();
    ChatResponse response = chatModel.call(prompt);
    ToolExecutionResult directResult = null;

    while (response.hasToolCalls()) {
        // Optionally inspect/log tool names and apply policies before this step.
        ToolExecutionResult result = toolCallingManager.executeToolCalls(
                prompt, response);

        if (result.returnDirect()) {
            // All tools in this turn allow returning the result directly.
            directResult = result;
            break;
        }

        prompt = new Prompt(result.conversationHistory(), options);
        response = chatModel.call(prompt);
    }

    if (directResult != null) {
        sendToolResultToCaller(directResult); // Map the result according to the application's API.
        return;
    }

    String finalAnswer = response.getResult().getOutput().getText();
    sendTextToCaller(finalAnswer);
}
```

When using a Spring Boot starter, `DefaultToolCallingManager` is usually auto-configured and ready to inject. If not using auto-configuration, create the manager via its builder. `executeToolCalls(...)` executes all tool calls in the response according to the manager's mechanics and returns:

The two functions `sendToolResultToCaller(...)` and `sendTextToCaller(...)` in the example are application-defined integration points to deliver results back to an HTTP/API layer or UI. They are not Spring AI APIs.

- Conversation history containing the initial prompt, assistant tool calls, and tool responses.
- The `returnDirect()` flag indicating whether all invoked tools in that turn allow returning results directly.

When `returnDirect()` is `true`, do not call the model for another round; the tool result itself is the output for the caller. If `false`, use `conversationHistory()` as the messages for the next prompt. Never reconstruct history manually from isolated text snippets, as doing so can drop assistant tool-call messages or tool responses.

## 9. API Differences Across Spring AI Versions

How you read `ChatResponse` depends on whether the automatic loop is enabled. Check the exact Spring AI version and entry point your application uses:

| Version / Entry Point | Behavior | How the Application Receives Raw Tool Calls |
| --- | --- | --- |
| Spring AI 1.x `ChatModel` | Each `ChatModel` has an internal tool execution loop by default | Set `internalToolExecutionEnabled(false)` in `ToolCallingChatOptions` |
| Spring AI 2.x `ChatModel` | No internal execution loop; returns raw response | Call `chatModel.call(prompt)` and read `ChatResponse` |
| Spring AI 2.x `ChatClient` | Auto-registers `ToolCallingAdvisor` to run the loop | Disable auto advisor per request via `AdvisorParams.toolCallingAdvisorAutoRegister(false)` or the corresponding global config |

Example with Spring AI 1.x:

```java
ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(callbacks)
        .toolContext(Map.of("execution", executionContext))
        .internalToolExecutionEnabled(false)
        .build();

ChatResponse response = chatModel.call(new Prompt(question, options));
// response may contain tool calls for the application to read and orchestrate.
```

In Spring AI 2.x, when using `ChatModel` directly, `internalToolExecutionEnabled(false)` is not needed to turn off an internal loop because that loop has been removed. When using `ChatClient`, be aware that `ToolCallingAdvisor` is auto-registered; to read responses manually, disable the automatic advisor for the request and inspect `ChatClientResponse.chatResponse()`.

Starting example with ChatClient 2.x:

```java
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.AdvisorParams;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatResponse;
import java.util.List;
ChatClientResponse clientResponse = chatClient.prompt()
        .user(question)
        .options(options)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatClientResponse();

ChatResponse response = clientResponse.chatResponse();
if (response != null && response.hasToolCalls()) {
    AssistantMessage assistant = response.getResult().getOutput();
    List<AssistantMessage.ToolCall> calls = assistant.getToolCalls();
}
```

When orchestrating multiple turns manually through ChatClient, continue using `ToolCallingManager.executeToolCalls(...)`, then pass `result.conversationHistory()` into the next request while keeping the automatic advisor disabled on that request as well. Otherwise, the automatic loop can execute inside your manual loop.

## 10. When a Response Contains Multiple Tool Calls

A single `AssistantMessage` can contain multiple `ToolCall` entries. Iterate through the full list and keep ID, name, and arguments separate for each invocation:

```java
for (AssistantMessage.ToolCall call : assistantMessage.getToolCalls()) {
    PreparedToolInvocation invocation = prepare(call, executionContext);
    // Pass the invocation through the policy gate before executing.
}
```

Do not assume callbacks finish in the exact order of the tool calls. If using `ToolCallingManager`, the manager handles coordination and result assembly. If executing concurrently yourself, each task must retain its own invocation ID and arguments—never correlate results by completion order.

For tools with dependencies, orchestrate sequentially or build a higher-level business tool that encapsulates the workflow. For independent tools, run concurrently only when the underlying service, transactions, and resource limits permit.

## 11. Streaming: Never Execute an Incomplete Tool Call

In the streaming API, a tool call can arrive across multiple deltas. A chunk may contain only a fragment of arguments or part of a name/ID; that partial JSON is not guaranteed to be parseable and does not represent a complete invocation.

Do not invoke callbacks from individual deltas. Aggregate a turn's chunks into a complete `ChatResponse` using `MessageAggregator` or `ChatClientMessageAggregator` before checking `hasToolCalls()` and reading `AssistantMessage.getToolCalls()`. Spring AI ignores partial `ToolCallPart` fragments when determining the list of complete tool calls.

```java
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.MessageAggregator;
AtomicReference<ChatResponse> aggregated = new AtomicReference<>();

new MessageAggregator().aggregate(
        chatModel.stream(prompt),
        aggregated::set)
        .blockLast();

ChatResponse completeResponse = aggregated.get();
if (completeResponse != null && completeResponse.hasToolCalls()) {
    // Read and prepare invocations from the aggregated response.
}
```

If you need to show progress to the user, you can stream deltas as progress indicators. However, only execute once you have a complete, parsed, and validated tool call.

## 12. Safety Checks Before Proceeding to Execution

`ChatResponse` is data coming from the model/provider, not an application-approved command. Before executing each invocation, ensure you:

- Verify the tool name belongs to the callback set registered for the request.
- Parse arguments and validate types, required fields, sizes, and limits.
- Build caller/tenant context from verified authentication, never from arguments.
- Check permissions on the specific action and resource.
- Check approval if the tool has side effects requiring confirmation.
- Enforce limits on tool call count, wait time, result size, and loop rounds.
- Preserve the tool call ID to correlate results and log correlation identifiers.

Do not log full arguments if they might contain personal data or secrets. At minimum, log tool name, ID, request ID, duration, and policy outcome; mask payload fields or log them only under strict controls.

## 13. Testing the Reading and Preparation Steps

You can use synthetic `ChatResponse` instances or a mocked `ChatModel` to test your orchestrator without calling a live provider. Scenarios to cover:

| Scenario | What to Verify |
| --- | --- |
| Response without tool calls | Extracts text response and ends the turn |
| Single tool call | Reads ID, type, name, and arguments accurately |
| Multiple tool calls | Every invocation is prepared separately without mixing IDs |
| Malformed JSON arguments | Stops before callback and returns a safe error |
| Unregistered tool name | Rejects without invoking arbitrary callbacks |
| Arguments with spoofed tenant | Does not override tenant from ToolContext |
| Missing context | Does not execute tools that require context |
| Multiple generations | Selects candidate per policy rather than executing all alternatives |
| Incomplete streaming deltas | Does not invoke tool before aggregation finishes |
| `returnDirect` | Does not call the model again when the result is already the answer |

Example extraction assertion:

```java
AssistantMessage assistant = response.getResult().getOutput();
List<AssistantMessage.ToolCall> calls = assistant.getToolCalls();

assertThat(calls).hasSize(1);
assertThat(calls.get(0).id()).isEqualTo("call_order_01");
assertThat(calls.get(0).name()).isEqualTo("getOrderStatus");
assertThat(calls.get(0).arguments()).contains("ORD-42");
```

Test context preparation separately to ensure `subjectId`, `tenantId`, `conversationId`, and `requestId` originate from the application. Add integration tests for `ToolCallingManager` to confirm tool responses are included in conversation history and the subsequent prompt.

## 14. Pre-Execution Checklist for Tool Calls

- [ ] Identified the exact Spring AI version and entry point (`ChatModel` vs. `ChatClient`).
- [ ] Confirmed the automatic loop is disabled via the right mechanism if the application orchestrates manually.
- [ ] Checked `response.hasToolCalls()` before reading tool calls.
- [ ] Retrieved the proper `Generation` and `AssistantMessage` from `ChatResponse`.
- [ ] Iterated through `AssistantMessage.ToolCall` entries and preserved every ID.
- [ ] Resolved tool names against the request's callback allowlist.
- [ ] Parsed JSON arguments and validated them before execution.
- [ ] Built `ToolContext` from application-authenticated identity and tenant.
- [ ] Evaluated policy and required approval prior to side effects.
- [ ] Used `ToolCallingManager` to execute and update conversation history where appropriate.
- [ ] Aggregated streaming responses before execution.
- [ ] Bounded loop rounds and handled `returnDirect` properly.

## References

- [Spring AI 2.1 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 1.0 — Tool Calling and User-Controlled Tool Execution](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [ChatResponse API — Spring AI 2.1](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/model/ChatResponse.html)
- [AssistantMessage.ToolCall API — Spring AI](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/messages/AssistantMessage.ToolCall.html)
- [ToolCallingManager API — Spring AI 1.0](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/model/tool/ToolCallingManager.html)

Reading tool calls from `ChatResponse` is the transition from model output to a controllable execution request. Preserve tool IDs and names, parse arguments as untrusted input, construct context from verified application sources, and pass invocations to callbacks only after authorization checks. When managing the loop and conversation history, `ToolCallingManager` preserves the proper Spring AI tool call and tool response structure.
