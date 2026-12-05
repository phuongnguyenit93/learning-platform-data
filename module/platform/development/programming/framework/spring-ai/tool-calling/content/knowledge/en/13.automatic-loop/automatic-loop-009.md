# Distinguishing the ChatClient Path from Direct ChatModel Calls

Spring AI provides two common ways to send requests with tools to a model: calling via `ChatClient` or calling `ChatModel` directly. Both can send tool definitions and receive tool calls, yet their orchestration responsibilities differ.

With `ChatClient`, `ToolCallingAdvisor` is auto-registered in the advisor chain by default. The advisor sends tool definitions to the model, receives tool calls, asks `ToolCallingManager` to execute callbacks, appends results to conversation history, and calls the model again until an answer arrives with no remaining tool calls. Applications typically only need `.call().content()` to get the final text.

With `ChatModel` directly, `call(prompt)` and `stream(prompt)` are lower-level APIs. In Spring AI 2.x, they simply send the request to the provider and return the raw response, even when it contains tool calls. The caller must detect tool calls, invoke `ToolCallingManager`, update history, and call the model again. This option fits when the application needs to own the workflow and every orchestration step.

The `SPRING_AI_TOOL_CALLING` module focuses on how models request tools via `@Tool`, `ToolCallback`, input schemas, and `ToolContext`. Regardless of which path you pick, the application still owns callbacks, permission checks, and business execution. The difference lies in where the loop is driven.

## 1. Quick Comparison of the Two Paths

| Aspect | `ChatClient` | Direct `ChatModel` |
|---|---|---|
| Role | High-level API for conversational apps | Low-level request/response API with the model provider |
| Sending tool definitions | Via `.tools(...)`, `.defaultTools(...)`, or callback providers | Via `ToolCallingChatOptions.toolCallbacks(...)` in `Prompt` |
| Executing tool calls | `ToolCallingAdvisor` orchestrates automatically by default | Caller must execute manually |
| Multi-turn loop | Advisor loops automatically until the model stops requesting tools | Caller writes the loop and decides stop conditions |
| Callback executor | `ToolCallingManager` used by the advisor | Caller invokes `ToolCallingManager.executeToolCalls(...)` |
| Advisor chain | Composes memory, retrieval, observability, and other advisors | No `ChatClient` advisor chain |
| Per-iteration control | Extend via advisors or disable auto-loop to drive manually | Direct control over every request/response |
| Best suited for | Chat apps, assistants, RAG, and most conversational use cases | Custom orchestrators, workflow engines, or self-built infrastructure |

```mermaid
flowchart TB
    subgraph CC[ChatClient Path]
        U1[Application] --> P1[ChatClient.prompt]
        P1 --> A1[Advisor chain]
        A1 --> TCA[ToolCallingAdvisor]
        TCA --> M1[ChatModel / Provider]
        M1 -->|Tool call| TCA
        TCA --> TM1[ToolCallingManager]
        TM1 --> CB1[ToolCallback]
        CB1 --> TCA
        TCA -->|Loop until final answer| A1
        A1 --> R1[ChatClientResponse / content]
    end
    subgraph CM[Direct ChatModel Path]
        U2[Application / Orchestrator] --> M2[ChatModel.call]
        M2 -->|Raw response + tool calls| U2
        U2 --> TM2[ToolCallingManager.executeToolCalls]
        TM2 --> CB2[ToolCallback]
        CB2 --> TM2
        TM2 -->|Conversation history| U2
        U2 -->|Call ChatModel next round| M2
        M2 -->|No more tool calls| R2[Final ChatResponse]
    end
```

## 2. The ChatClient Path: Automatic Loop via ToolCallingAdvisor

In Spring AI 2.1, `DefaultChatClient` auto-registers `ToolCallingAdvisor` into the advisor chain unless auto-registration is disabled or a custom `ToolAdvisor` is already supplied. When a request includes tools, the advisor takes charge of running the loop.

Processing flow:

1. The application creates a prompt and registers callbacks via `.tools(...)` or default tools via `.defaultTools(...)` on the builder.
2. `ToolCallingAdvisor` sends the prompt and tool definitions to the model.
3. The model returns an assistant message. If there are no tool calls, the advisor finishes the loop and returns the result.
4. If there are tool calls, the advisor delegates them to `ToolCallingManager`.
5. The manager finds callbacks, executes them, and builds corresponding tool responses.
6. The advisor adds the assistant tool-call message and tool responses to conversation history, then sends that history back to the model.
7. These steps repeat until the model responds without requesting tools, or another stop condition applies.

Minimal example:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .build();

String answer = chatClient.prompt()
        .user("What is the status of order ORD-2048?")
        .tools(orderTools)
        .call()
        .content();
```

`orderTools` can be an object with `@Tool` methods, a `ToolCallback`, or a suitable group of callbacks. `content()` returns the final response text after the advisor completes the tool-calling loop. Application callers do not need to parse `AssistantMessage.getToolCalls()` themselves under the default automatic flow.

If the model does not request tools, the advisor returns the normal response. If it requests one or more tools, the advisor handles each tool call via the registered callbacks and continues the conversation. Thus, the same `.call().content()` line may represent a single model invocation or multiple model invocations depending on the responses.

## 3. Per-Request vs. Default Tool Registration with ChatClient

`ChatClient` supports two registration scopes:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultTools(commonReadOnlyTools)
        .build();

String answer = chatClient.prompt()
        .user(question)
        .tools(orderTools)
        .call()
        .content();
```

- `.defaultTools(...)` attaches baseline tools to requests built by that client.
- `.tools(...)` adds tools for a specific request.

On the `ChatClient` path, request-level tools combine with the client's `defaultTools`. This differs from how options override defaults when calling `ChatModel` directly.

Place only genuinely safe tools needed across every request in `defaultTools`. Tools that write data, issue refunds, delete records, or perform sensitive actions should be attached per use case and request permissions. Having a tool present in the prompt does not replace authorization in callbacks/services.

## 4. The Direct ChatModel Path: Raw Responses Only

`ChatModel` is the lower-level interface between the application and the provider. When sending tool definitions via `ToolCallingChatOptions`, the model can return tool calls, but `ChatModel` does not execute callbacks automatically in Spring AI 2.x.

Example sending a single request:

```java
ToolCallback[] tools = ToolCallbacks.from(new OrderTools());

ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(tools)
        .build();

Prompt prompt = new Prompt(
        "What is the status of order ORD-2048?",
        options);

ChatResponse response = chatModel.call(prompt);
```

After that call, inspect the response:

```java
if (response.hasToolCalls()) {
    // Model requested a tool call.
    // Caller must orchestrate execution and call the model again.
} else {
    String finalAnswer = response.getResult().getOutput().getText();
}
```

`response.hasToolCalls()` indicates whether the response contains at least one complete tool call. If so, it is still an execution request from the assistant, not the final answer. The application must pass the response along with the prompt to `ToolCallingManager`.

## 5. Driving the Loop Manually with ToolCallingManager

`ToolCallingManager` executes the tool calls inside a `ChatResponse`. Calling `executeToolCalls(prompt, response)` returns a `ToolExecutionResult`, which includes the conversation history appended with the assistant tool-call message and tool responses.

Basic blocking loop (placed inside a method returning `ToolRunResult`):

```java
public ToolRunResult run(String question) {
    ToolCallingManager toolCallingManager = ToolCallingManager.builder().build();

    ToolCallback[] tools = ToolCallbacks.from(new OrderTools());
    ToolCallingChatOptions options = ToolCallingChatOptions.builder()
            .toolCallbacks(tools)
            .build();

    Prompt prompt = new Prompt(question, options);
    ChatResponse response = chatModel.call(prompt);

    int round = 0;
    int maxRounds = 8;

    while (response.hasToolCalls()) {
        if (++round > maxRounds) {
            throw new IllegalStateException("Tool-calling loop limit exceeded.");
        }

        ToolExecutionResult result =
                toolCallingManager.executeToolCalls(prompt, response);

        if (result.returnDirect()) {
            // Tools in this round requested returning results directly.
            // Return conversation history or extract output per application contract.
            return new ToolRunResult(null, result.conversationHistory(), true);
        }

        prompt = new Prompt(result.conversationHistory(), options);
        response = chatModel.call(prompt);
    }

    String finalAnswer = response.getResult().getOutput().getText();
    return new ToolRunResult(finalAnswer, List.of(), false);
}
```

This snippet assumes `chatModel` is injected and `Message`, `List`, and related types are imported. The return type captures both the final assistant answer and direct tool results; callers can read `answer` when `direct=false`, or hand `conversationHistory` to an adapter per the tool's contract when `direct=true`.

Example application result record:

```java
public record ToolRunResult(
        String answer,
        List<Message> conversationHistory,
        boolean direct) {
}
```

When `result.returnDirect()` is `true`, the caller can pass history to an adapter layer to extract the tool result per the tool's contract. When the loop ends because the model has no more tool calls, extract text from the final `AssistantMessage` and return `answer`.

`ToolCallingManager` is auto-configured by Spring Boot as `DefaultToolCallingManager`. If the application does not use Spring Boot auto-configuration, create the manager via its builder as shown. You can customize the resolver, exception processor, and execution limits per your version's API.

## 6. Keeping Conversation History Accurate Across Rounds

Each time the model requests a tool, history must include:

1. Earlier messages, including system and user messages.
2. The assistant message containing the model-generated tool calls.
3. The tool response corresponding to each tool call ID.

Once `ToolCallingManager.executeToolCalls(...)` returns, pass `result.conversationHistory()` as the message list for the next prompt. Never send back only the standalone tool result, because the model needs to see which tool call it is answering and which assistant message originated it.

```java
ToolExecutionResult result =
        toolCallingManager.executeToolCalls(prompt, response);

Prompt nextPrompt = new Prompt(
        result.conversationHistory(),
        options);

ChatResponse nextResponse = chatModel.call(nextPrompt);
```

Do not invent fresh IDs for tool responses or pair results by completion order when multiple tool calls run. `ToolCallingManager` handles correlating results with their requests. If your application writes a custom executor from scratch, ensure every tool response references the exact tool call ID.

A loop can span multiple rounds. For instance, the model calls `findLatestOrder`, receives an order ID, then calls `getOrderStatus`, and only then answers. Never assume every question takes only one tool execution round.

## 7. Differences When Passing Tool Options

This difference easily causes bugs when migrating configuration from `ChatClient` to `ChatModel`:

| Setting | `ChatClient` | Direct `ChatModel` |
|---|---|---|
| Default tools | `.defaultTools(...)` on the client | Tool callbacks in the model's default options (if supported by the model builder) |
| Per-request tools | `.tools(...)` adds onto default tools | `ToolCallingChatOptions.toolCallbacks(...)` in prompt options generally replaces default options |
| Combining default + extra tools | Add `.tools(...)` to the request | Must manually merge default callbacks into runtime options |
| Default + runtime context | Request context merges with default context; runtime overrides duplicate keys | Request options replace default options; full context must be supplied in request options |

Example with a `ChatModel` having a default tool list:

```java
ChatModel chatModel = /* model configured with default options */;

ToolCallingChatOptions runtimeOptions = ToolCallingChatOptions.builder()
        .toolCallbacks(otherTool)
        .build();

ChatResponse response = chatModel.call(
        new Prompt(question, runtimeOptions));
```

For most providers, options attached to a `Prompt` replace `ChatModel`'s default options as a complete options set. Thus, the request above uses only `otherTool` without automatically adding the default tool list. If both are needed, merge the lists explicitly:

```java
List<ToolCallback> combined = new ArrayList<>(defaultTools);
combined.add(otherTool);

ToolCallingChatOptions runtimeOptions = ToolCallingChatOptions.builder()
        .toolCallbacks(combined)
        .build();
```

Some APIs/providers follow specific option rules; for example, Spring AI documentation notes an exception for the OpenAI Responses API. When switching providers, check precedence in the adapter documentation rather than assuming all models handle options identically.

## 8. When Should You Use ChatClient?

Choose `ChatClient` when the primary goal is building conversational experiences and you want Spring AI to manage the default tool-calling loop.

Suitable scenarios:

- Customer assistant APIs answering after one or more tool calls.
- RAG combining retrieval tools, memory, and other advisors.
- Applications that do not need to intervene between every model/tool round.
- Wanting blocking or streaming while retaining advisor composition.
- Extending behavior by adding advisors instead of writing an orchestration loop yourself.

Example combining tools with memory or another advisor:

```java
String answer = chatClient.prompt()
        .user(question)
        .tools(orderTools)
        .advisors(memoryAdvisor)
        .call()
        .content();
```

The advisor chain lets tool calling compose with memory, retrieval, observability, and pre/post-model-call logic. Advisor order can affect message history and the context sent to the model; verify ordering whenever an application uses multiple advisors.

Do not pick `ChatClient` solely for fewer lines of code if the use case requires approval gates, stateful workflows, or custom per-step stop conditions. You can extend the loop with advisors or disable auto-registration for that specific request.

## 9. When Should You Call ChatModel Directly?

Choose `ChatModel` when the application intentionally wants to own the request/response cycle and does not need `ChatClient`'s advisor chain.

Suitable scenarios:

- Workflow engines deciding next steps based on tool outcomes.
- Custom orchestrators needing to pause, resume, or require approval before certain tool calls.
- Infrastructure or libraries building a higher-level API atop Spring AI.
- Strict control over iteration counts, callback ordering, total timeouts, and retry policies.
- Stopping the loop on side-channel signals or long-running workflow state.

When calling directly, the application assumes full responsibility for:

- Detecting tool calls in `ChatResponse`.
- Executing callbacks via `ToolCallingManager` or an application executor.
- Appending accurate conversation history.
- Calling the model again after receiving tool results.
- Capping iteration count, duration, and tool call count.
- Handling errors, request cancellation, retries, and per-step observability.
- Stopping on `returnDirect` or when the model returns a final answer.

If you do not need that level of control, using `ChatClient` significantly reduces the orchestration code your application must maintain.

## 10. Controlling the Loop Yourself While Still Using ChatClient

You do not necessarily have to drop down to `ChatModel` just to control certain iterations. You can disable `ToolCallingAdvisor` auto-registration for a single request with:

```java
ChatClientResponse response = chatClient.prompt()
        .user(question)
        .tools(tools)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatClientResponse();
```

When auto-registration is disabled, tool definitions can still be sent to the model, but tool calls in the response are not executed automatically. The caller must check `response.chatResponse().hasToolCalls()`, call `ToolCallingManager.executeToolCalls(...)`, and invoke `ChatClient` again with the updated history while keeping auto-registration disabled for those application-driven turns.

```java
ToolCallingManager manager = ToolCallingManager.builder().build();
ToolCallback[] tools = ToolCallbacks.from(new OrderTools());
ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(tools)
        .build();

ChatClientResponse response = chatClient.prompt()
        .user(question)
        .tools(tools)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatClientResponse();

Prompt prompt = new Prompt(List.of(new UserMessage(question)), options);

while (response.chatResponse() != null
        && response.chatResponse().hasToolCalls()) {

    ToolExecutionResult result = manager.executeToolCalls(
            prompt, response.chatResponse());

    if (result.returnDirect()) {
        break;
    }

    prompt = new Prompt(result.conversationHistory(), options);
    response = chatClient.prompt()
            .messages(result.conversationHistory())
            .tools(tools)
            .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
            .call()
            .chatClientResponse();
}
```

This snippet illustrates the user-controlled loop pattern; add iteration limits, null-response handling, error handling, and direct-result handling per your application's contract. When disabling the automatic advisor, also ensure you understand which other advisors still run and which are bypassed. When using `ChatModel` directly, there is no `ChatClient` advisor chain in the first place.

You can disable auto-registration globally for auto-configured `ChatClient` instances with:

```yaml
spring:
  ai:
    chat:
      client:
        tool-calling:
          enabled: false
```

Set this globally to `false` only when the application intentionally owns the tool loop across all requests of the client. If only one use case needs intervention, disabling per request limits the blast radius better.

## 11. Streaming: The Difference Remains Who Owns the Loop

With `ChatClient`, `.stream()` still passes through the advisor chain and `ToolCallingAdvisor` can orchestrate the tool loop automatically. Applications can receive final content deltas or observe `ChatResponse` depending on the chosen streaming API.

With `ChatModel.stream(prompt)`, the model returns a `Flux<ChatResponse>` of chunks. When orchestrating tool calling manually, the caller must aggregate an iteration's chunks into a complete response before checking `hasToolCalls()` and running tools. Never execute a callback upon receiving only a partial tool name or arguments fragment, because the JSON arguments may still be incomplete.

Conceptual example:

```java
AtomicReference<ChatResponse> aggregated = new AtomicReference<>();

new MessageAggregator().aggregate(
        chatModel.stream(prompt),
        aggregated::set)
    .blockLast();

ChatResponse response = aggregated.get();
if (response != null && response.hasToolCalls()) {
    ToolExecutionResult result =
            toolCallingManager.executeToolCalls(prompt, response);
    // Update history and continue to the next round if needed.
}
```

If you need to push progress to SSE/WebSocket, forward chunks while still aggregating the full response of the current round. Never treat a partial `ToolCallPart` delta as a complete tool call; wait for the completed call via the framework's aggregator mechanism.

## 12. `returnDirect` on Both Paths

A tool can declare `returnDirect = true`. In that case, the tool result is returned to the caller instead of being sent back to the model for further narration.

- On the automatic `ChatClient` path, `ToolCallingAdvisor` handles the metadata and terminates the loop when the direct condition holds.
- On the direct `ChatModel` path, `ToolCallingManager.executeToolCalls(...)` returns `ToolExecutionResult`; check `result.returnDirect()` before building the next prompt.
- If a round contains multiple tool calls, `returnDirect()` is `true` only when every tool called in that round has `returnDirect = true`.

Do not keep calling the model once results are configured to return directly. Callers must handle the result in the format produced by the tool's converter.

## 13. Loop Limits and Resource Protection

An automatic loop must not be treated as unbounded. A model can keep requesting tools across many turns, or a tool result can cause the model to repeat an action. Applications need overall limits aligned with the use case.

Limits to consider:

- Maximum model/tool rounds per request.
- Maximum tool calls in a single assistant message and across the entire turn.
- Per-callback timeouts and an overall request deadline.
- Token budgets, model costs, and conversation history size.
- Concurrency caps and per-user/tenant rate limits.
- Bounded retry policies and idempotency for write tools.
- Canceling the loop when the client disconnects or a workflow expires.

With `ChatClient`, use `ToolCallingAdvisor` configuration and version-appropriate manager/advisor limits, or add a custom advisor to enforce stopping criteria. With `ChatModel` directly, the loop lives in application code, so counters and deadlines can be checked directly on every iteration.

Do not limit only round counts. A single round can invoke multiple tools in parallel; cap total callback invocations, total duration, and side effects. Every callback must still verify permissions independently.

## 14. Common Pitfalls When Choosing the Wrong Call Path

| Symptom | Cause | Resolution |
|---|---|---|
| Calling `ChatModel.call()` but callbacks don't run | Spring AI 2.x no longer has an internal tool loop in ChatModel | Use ChatClient or invoke `ToolCallingManager` manually |
| `ChatClient` returns final content without intermediate tool results | ToolCallingAdvisor handled the loop automatically | Retrieve `ChatClientResponse` or use a custom advisor if deep observation is needed |
| ChatClient calls tools repeatedly | Model keeps requesting tools; missing limits or insufficient tool results | Set max rounds, timeouts, and review result contracts |
| Default tools disappear when adding options to ChatModel | Runtime options replaced default options | Merge default callbacks into request options |
| ChatClient has more tools than expected | `.tools(...)` adds onto `.defaultTools(...)` | Check both registration scopes |
| Tool call appears in response but does not execute | Auto ToolCallingAdvisor disabled or not registered | Re-enable the advisor or orchestrate via ToolCallingManager |
| Streaming JSON arguments incomplete | Executing callback from a partial delta | Aggregate the round's response before running tools |
| `returnDirect` ignored in manual loop | Caller ignored `ToolExecutionResult.returnDirect()` | Check the flag before calling the model again |
| After upgrading 1.x to 2.x tools stop auto-running | Internal ChatModel tool loop was removed in 2.0 | Switch to ChatClient or write a manual loop |

## 15. Migrating from Spring AI 1.x to 2.x

In Spring AI 1.x, each `ChatModel` implementation included an internal tool-execution loop. As a result, some applications called `chatModel.call(prompt)` directly with tool options and expected callbacks to execute automatically.

Spring AI 2.0 removed this internal loop from `ChatModel` implementations. After upgrading:

- `chatModel.call(prompt)` returns a model response that may contain tool calls without executing callbacks automatically.
- For most applications, switch to `ChatClient`; `ToolCallingAdvisor` runs the loop automatically.
- If you must use `ChatModel`, call `ToolCallingManager.executeToolCalls(...)`, append conversation history, and call the model again.
- Re-check precedence of tool callbacks and options per provider.

Do not simply bump the dependency and keep 1.x assumptions. Add integration tests verifying that callbacks actually run and results return to the model before the final answer is produced.

## 16. Testing Both Call Paths

A test suite should cover equivalent behaviors as well as intentional differences:

| Test case | Automatic ChatClient | Direct ChatModel |
|---|---|---|
| Model requests no tools | Returns final answer | Caller reads final `AssistantMessage` |
| Model requests one tool | Advisor runs callback and re-calls model | Caller invokes manager then re-calls model |
| Model requests multiple tools | Advisor/manager executes and pairs tool responses | Caller/manager executes and pairs tool responses |
| Model requires multiple rounds | Advisor loops automatically | Caller loop repeats until no tool calls remain |
| `returnDirect=true` | Advisor returns result per direct contract | Caller checks `ToolExecutionResult.returnDirect()` |
| Callback throws error | Follows tool manager's exception processor | Follows tool manager's exception processor and caller |
| Loop limits | Verify advisor/manager configuration | Verify counters/deadlines inside the loop |
| Tool context | Per-request context reaches callback | Context resides in prompt's `ToolCallingChatOptions` |
| Memory/observability advisors | Composable in the advisor chain | Caller implements equivalent cross-cutting concerns |

Use a mocked model to return sequentially: final answer, one tool call, multiple tool calls, and multi-round tool calls. Verify model invocation counts, callback execution counts, result tool call IDs, and conversation history. For streaming tests, verify callbacks execute only after complete tool calls are assembled.

## 17. Rules for Choosing a Call Path

Start with `ChatClient` for typical conversational applications. Use `.tools(...)` for per-request tools and `.defaultTools(...)` for genuinely stable baseline tools. Let `ToolCallingAdvisor` own the loop and compose with the advisor chain.

Switch to direct `ChatModel` when the application workflow requires step-by-step control, or when building custom orchestration infrastructure. In that case, treat detecting tool calls, executing callbacks, updating history, capping iterations, handling errors, and honoring direct results as the orchestrator's responsibility.

If you only need to intervene in part of a `ChatClient` flow, consider a custom advisor or disabling auto-registration for that specific request. Do not migrate an entire application to the lower-level path merely to insert a simple check between rounds.

## 18. Pre-Deployment Checklist

- Identified clearly which layer owns the tool-calling loop.
- If using ChatClient, understand that `ToolCallingAdvisor` is auto-registered and know how to disable it when needed.
- If using ChatModel directly, implemented a loop calling `ToolCallingManager` and updating conversation history.
- Checked `hasToolCalls()` before treating an assistant response as the final answer.
- Handled `returnDirect()` properly.
- Configured iteration, callback, timeout, and cost limits.
- Verified default tools vs. request tools semantics on the active API.
- Passed `ToolContext` per request and enforced authorization in services.
- Handled errors, retries, and idempotency for write operations.
- If streaming, execute tools only after aggregating complete tool calls.
- Added integration tests for single tool, multiple tools, multi-round calls, and final answers.
- If upgrading from 1.x, accounted for the removal of the internal `ChatModel` loop in 2.0.

## 19. References

- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallingAdvisor`, ChatClient automatic loop, user-controlled execution, and auto-registration configuration.
- [Spring AI 2.1 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html): low-level API, `ToolCallingChatOptions`, manual loop, `ToolCallingManager`, and `ToolExecutionResult`.
- [Spring AI 2.1 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): advisor chain, default tools, and request-level tools.
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): removal of `ChatModel`'s internal tool execution loop in Spring AI 2.0.

`ChatClient` is the high-level path where Spring AI orchestrates tool calling automatically through `ToolCallingAdvisor`. Direct `ChatModel` is the low-level path where the application receives raw tool calls and drives the loop itself with `ToolCallingManager`. Choose the right path based on the workflow control you need, while keeping validation, authorization, and business execution on the application side.
