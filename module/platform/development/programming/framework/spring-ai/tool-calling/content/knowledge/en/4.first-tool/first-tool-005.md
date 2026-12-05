# Checking Results When the Model Chooses Not to Call a Tool

When an application provides one or more tools to a model, the model still retains the decision that the current question does not require calling a tool. This is normal behavior in automatic selection mode: if it can answer from conversation context or existing knowledge, the model can produce a direct answer. The application must recognize this case properly and not treat every response without a tool call as an error.

With the `SPRING_AI_TOOL_CALLING` module, checking the outcome is not merely seeing whether the user received text. You need to determine whether the model requested a tool, whether a tool was actually executed, whether the response terminated normally, and whether the application is using the right Spring AI orchestration mechanism. These checks help avoid unintended calls to business services and catch cases where the model skips a tool when the task genuinely needs external data.

## Not Calling a Tool Can Be the Right Outcome

Tool calling is not a mandatory command for every question. When the application sends tool definitions to the model, the model sees their names, descriptions, and input schemas. The model evaluates the current request and may:

- Answer directly if the question only requires general knowledge or information already in the conversation.
- Ask the user for clarification if data is missing or the request has multiple interpretations.
- Request a tool call if it needs to look up fresh data, perform business calculations, or carry out an action in the system.
- Refuse or fail to produce an answer if the request is blocked by a safety policy, the response is truncated, or the provider encounters an issue.

For example, suppose the application has a `lookupStock` tool to look up inventory. For the question “What is an SKU?”, the model can explain the term without calling the inventory service. For the question “How many units of SKU A-102 are left in stock?”, the model should consider calling the tool because stock counts change over time.

Therefore, **having no tool call does not equal an error**. What matters is whether the response fits the request and whether not calling a tool aligns with the application's policy.

## Processing Flow in Spring AI

In Spring AI 2.x, `ChatClient` registers `ToolCallingAdvisor` automatically by default. The advisor attaches tool definitions to the request, receives the model's response, and checks whether the response contains tool calls. If so, `ToolCallingManager` executes the `ToolCallback` instances, appends the results to history, and sends them back to the model. The loop continues until the model returns a response with no more tool calls. If the first response has no tool calls, the loop ends immediately and the content is returned to the application.

```mermaid
flowchart TD
    A[Application sends prompt and tool definitions] --> B[Model evaluates request]
    B --> C{Tool call requested?}
    C -->|No| D[Check content and finish reason]
    D --> E[Return answer or handle special status]
    C -->|Yes| F[ToolCallingManager executes tool]
    F --> G[Append result to history]
    G --> B
```

With standard `ChatClient` calls, Spring AI manages this loop. If you use `ChatModel` directly, the application receives the raw response from the model; Spring AI 2.x does not automatically execute tool calls inside `ChatModel.call(Prompt)`. The application must check `ChatResponse.hasToolCalls()` and orchestrate calling `ToolCallingManager` itself if it wants to execute them. This is an important distinction when diagnosing “the model called a tool, yet the tool did not run”.

## Distinguishing Three Easily Confused States

| State | Symptom | Interpretation and Handling |
|---|---|---|
| Model did not request a tool | Raw response has `hasToolCalls() == false`; assistant content may be a direct answer | Valid if the question requires no external data or action |
| Model requested a tool, but application did not execute it | Raw response has `hasToolCalls() == true`, yet execution counters do not increase | Check whether `ChatModel` is called directly or `ToolCallingAdvisor` was disabled; the application must orchestrate it |
| Response has no tool call, yet is not a complete answer | Empty content, refused, filtered, or truncated | Inspect finish reason, metadata, provider errors, and safety policies before returning the result |

In particular, when `ChatClient` runs with the default `ToolCallingAdvisor`, `chatResponse()` returns the final response after the loop has finished. If the model called a tool in a previous turn and then generated the final answer, the final response typically no longer contains tool calls. Therefore, `hasToolCalls() == false` on the final `ChatClient` response does not prove that no tool was ever called during the request. To verify that a tool did not run, observe the execution itself—for example, via a counter in tests, a mocked business service, or traces/observations.

## Inspecting Content and Finish Reasons

Spring AI provides `ChatResponse.hasToolCalls()` to check whether a response requests any tool calls. When using `ChatModel` directly or controlling the loop manually, this is the primary check to decide whether a tool execution step follows.

```java
ChatResponse response = chatModel.call(prompt);

if (response.hasToolCalls()) {
    // The model requested tools; the application decides whether to execute them.
    ToolExecutionResult result = toolCallingManager.executeToolCalls(prompt, response);
    // Use result.conversationHistory() to continue the application's loop.
} else {
    // The model did not request tools in this response.
    String answer = response.getResult().getOutput().getText();
}
```

The snippet above illustrates the check branch at the `ChatModel` level; the continuation loop is omitted to focus on the no-tool-call condition. If the application uses `ChatClient`, you normally do not need to call `ToolCallingManager` yourself because `ToolCallingAdvisor` manages the loop.

Do not check only whether the content string is empty. Also inspect the generation's finish reason category to distinguish normal answers from other states:

| `FinishReasonCategory` | Meaning | Suggested Handling |
|---|---|---|
| `COMPLETED` | Model finished the response | Can return the answer if content satisfies the request |
| `TOOL_CALL` | Model requested a tool call | Inspect tool calls and proceed to execution |
| `TRUNCATED` | Response was cut off due to length or token limits | Do not treat incomplete content as a complete answer; consider continuing or reporting the limit |
| `FILTERED` | Safety filter blocked the response or the model refused | Handle according to safety policy; do not interpret as not needing a tool |
| `OTHER` or `UNSPECIFIED` | Provider returned a non-standard reason or provided no reason | Inspect raw finish reason and provider metadata |

Example status check:

```java
ChatResponse response = chatClient.prompt()
        .user("What is an SKU?")
        .tools(stockTools)
        .call()
        .chatResponse();

if (response.hasFinishReasonCategory(FinishReasonCategory.FILTERED)) {
    // Handle refusal or safety filter according to application policy.
}

String answer = response.getResult().getOutput().getText();
```

`ChatClient` in the example already ran the tool-calling loop automatically. Therefore, `response` is the final response; use tool execution counts or observations to check whether tool calls occurred in earlier rounds. With streaming, evaluate the aggregated response. A partial `ToolCallPart` containing only deltas of a name or arguments is not yet a complete tool call and must not be treated as evidence that a tool executed.

## Example Tool and a Question That Does Not Need Calling It

Suppose the application has an inventory lookup tool:

```java
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class StockTools {

    private final StockService stockService;
    private final AtomicInteger invocationCount;

    public StockTools(StockService stockService, AtomicInteger invocationCount) {
        this.stockService = stockService;
        this.invocationCount = invocationCount;
    }

    @Tool(description = "Look up current stock quantity by SKU code. Use only when the question requires actual stock numbers.")
    public StockInfo lookupStock(
            @ToolParam(description = "SKU code to look up") String sku) {
        invocationCount.incrementAndGet();
        return stockService.findStock(sku);
    }
}
```

When the user asks a general concept question, answering may not need to access the inventory service:

```java
String answer = chatClient.prompt()
        .user("What is an SKU and what is it used for?")
        .tools(stockTools)
        .call()
        .content();
```

If the model chooses to answer directly, `lookupStock` is not executed and the counter stays at 0. For a question requiring current inventory, the model can request `lookupStock`; the application executes the method and sends the result back to the model to synthesize the answer.

Tool descriptions influence the model's decision. Descriptions should clearly state the data the tool provides, when to use it, and important limitations. If the description is too vague, the model has trouble distinguishing a general knowledge question from a request requiring business data. Nor should you phrase the description in a way that forces the model to call the tool on every question.

## Testing When the Model Does Not Call a Tool

A reliable test should verify at least three things:

1. The application returns valid assistant content.
2. The tool method or business service is not invoked.
3. The model is called only once in the no-tool-call case, instead of entering an unnecessary loop.

You can use a mocked `ChatModel` to return a fixed text response. This tests the application's handling branch without depending on a live model's probabilistic choices:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.client.ChatClient;

class NoToolCallTests {

    @Test
    void doesNotExecuteToolWhenModelReturnsDirectAnswer() {
        ChatModel chatModel = mock(ChatModel.class);
        ChatResponse modelAnswer = new ChatResponse(List.of(
                new Generation(new AssistantMessage(
                        "An SKU is an identifier used to distinguish each product in an inventory system."))));

        when(chatModel.call(any(Prompt.class))).thenReturn(modelAnswer);

        AtomicInteger invocationCount = new AtomicInteger();
        StockService stockService = mock(StockService.class);
        StockTools stockTools = new StockTools(stockService, invocationCount);
        ChatClient chatClient = ChatClient.builder(chatModel).build();

        String answer = chatClient.prompt()
                .user("What is an SKU?")
                .tools(stockTools)
                .call()
                .content();

        assertThat(answer).contains("identifier");
        assertThat(invocationCount).hasValue(0);
        verify(stockService, never()).findStock(any());
        verify(chatModel, times(1)).call(any(Prompt.class));
    }
}
```

`StockService` and `StockInfo` are example business types. In a real project, replace them with your actual interfaces and DTOs; Mockito verifies the inventory service is not called when the model answers directly.

The test above simulates a response without a tool call and confirms `ChatClient` does not run the tool. It does not prove a live model will always choose correctly. For integration checks, you can add a separate test against a real provider/model with a clear question that needs no external data. Integration tests should check tool execution counts and response status, avoiding exact word-for-word string comparisons since natural language output varies across runs.

## When a Tool Is Expected but the Model Does Not Call It

If the request clearly requires external data yet the response has no tool call, check these items in order:

1. **Is the tool registered in the request?** With `ChatClient`, check `.tools(...)` or `.defaultTools(...)` and ensure the right instance or `ToolCallback` was passed. A tool omitted from the request will not appear in the definitions sent to the model.
2. **Are the name and description clear?** Descriptions need to distinguish the tool from general answering capability, specify the exact kind of data it supplies, and avoid vague wording.
3. **Does the schema provide enough information?** Parameters must have clear names, types, and descriptions. If the question lacks required data, the model may ask follow-up questions instead of calling the tool with guessed arguments.
4. **Do the provider and model support tool calling?** This capability depends on both Spring AI integration and the specific model/endpoint. A text-only chat model may ignore or reject tool definitions.
5. **Does tool choice allow automatic selection?** `AUTO` mode typically lets the model decide. `NONE` mode prevents tool calling; `ANY` or an equivalent forced mode forces the model to choose a tool if the provider supports it. Option names and behavior depend on the provider; do not assume a single universal API.
6. **Are there conflicting instructions in the prompt?** If the system instruction says to always answer from built-in knowledge or forbids using tools, the model may follow that instruction.
7. **Is the application using the right execution path?** `ChatClient` enables `ToolCallingAdvisor` by default; if auto-registration is turned off, tool definitions may still be sent while tool calls are not executed automatically. Direct `ChatModel` in Spring AI 2.x also returns raw tool calls and leaves execution to the application.
8. **Was the response filtered or truncated?** Check the finish reason category and raw finish reason before concluding the model intentionally chose to answer directly.

In Spring AI 2.x, `ToolCallingAdvisor` is auto-registered by `DefaultChatClient`. It can be disabled globally via `spring.ai.chat.client.tool-calling.enabled=false` or disabled for a single request via `AdvisorParams.toolCallingAdvisorAutoRegister(false)`. When disabled, the application must inspect and execute tool calls manually if it wants to continue the loop.

Do not switch to forced tool-calling mode just to mask a registration or tool description bug. Only use forced mode when the business contract truly requires every response to pick one of the allowed tools and the provider supports that behavior. For requests missing information, asking the user for clarification is usually safer than forcing the model to fabricate arguments.

## Logging and Observing Non-Tool-Call Outcomes

To analyze behavior in real environments, record the following data correlated by request ID:

- List of tool names supplied to the request, without logging full schemas if schemas contain sensitive details.
- Model/provider and tool choice mode used.
- `hasToolCalls()` status on raw responses if the application drives `ChatModel` directly.
- Finish reason category and raw finish reason.
- Execution count per tool, execution duration, and success/failure outcome.
- How the request ended: direct answer, tool result, refusal, filter, timeout, or error.

With `ChatClient` and automatic `ToolCallingAdvisor`, observing tools at the execution layer is a reliable way to know whether tool calls occurred in prior turns. Spring AI provides observations for tool activity; `DEBUG` logging for Spring AI packages can be enabled when investigating in development environments. Do not log API keys, personal data, full arguments, or sensitive results unless necessary and covered by appropriate policy.

## Scenarios to Include in the Test Suite

| Scenario | Expected Outcome |
|---|---|
| General knowledge question, model answers directly | Valid content; tool is not executed |
| Question needing live data, model requests tool call | Tool executes once and result is sent back to the model |
| Prompt missing required parameter | Model asks for clarification or application rejects input; tool is not called with guessed values |
| Unregistered tool | Do not assume the tool can run; record missing configuration and handle error properly |
| Tool choice is `NONE` | No tool calls per provider configuration |
| `ToolCallingAdvisor` disabled | Raw tool calls may be received without automatic execution; custom orchestrator takes responsibility |
| Response is `FILTERED` or `TRUNCATED` | Do not treat as a complete direct answer |
| Streaming emits partial deltas | Process complete tool calls only after aggregation; do not execute from JSON fragments |

Mocked tests should run in unit or slice tests for fast, stable logic verification. Tests against live providers should be separated, configured with credentials via secrets, cost-capped, and independent of exact word-for-word response text.

## Conclusion

When the model chooses not to call a tool, the application should treat that as a valid outcome branch if the response is complete and matches the request. Use `ChatResponse.hasToolCalls()` to inspect raw responses, finish reasons to distinguish completion from refusal or truncation, and counters/observations to verify whether tools executed. In Spring AI 2.x, distinguish `ChatClient`'s automatic loop from direct `ChatModel` calls or requests with `ToolCallingAdvisor` disabled. These distinctions enable accurate testing and keep execution control in the application.

## References

- [Spring AI — The Tool Calling Loop](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/tools/loop.html) — how `ToolCallingAdvisor` handles tool calls and terminates the loop when no tool calls remain.
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/tools/tool-calling-advisor.html) — continuation conditions, auto-registration configuration, and advisor customization.
- [Spring AI — Tool Calling with ChatModel](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/tools/chatmodel.html) — checking `ChatResponse.hasToolCalls()` and controlling low-level execution manually.
- [Spring AI — Responses and Streaming](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/chatclient/responses.html) — `ChatResponse`, finish reason categories, and `ChatClient` return types.
- [Spring AI — Defining Tools](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/tools/defining.html) — registering tools with `@Tool`, `ToolCallback`, and `ChatClient`.
