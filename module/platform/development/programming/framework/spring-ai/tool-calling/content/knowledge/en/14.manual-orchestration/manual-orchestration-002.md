# Disabling the Automatic Loop According to Your Version's Mechanism

Spring AI can execute the tool-calling cycle automatically: sending tool definitions to the model, receiving tool calls, running callbacks, sending results back to the model, and looping until the model produces a final answer. This works well for standard applications. However, there are cases where the application needs to pause before a tool runs, request approval, inspect individual tool calls, stream progress over SSE/WebSocket, or apply custom rules between turns.

How you disable the automatic loop depends on the Spring AI version and the API you are using. Spring AI 1.x placed the loop inside each `ChatModel`; starting in Spring AI 2.0, that internal loop was removed and `ChatClient` uses `ToolCallingAdvisor` to orchestrate automatically. Therefore, a single configuration cannot be used across both generations.

This lesson focuses on identifying your version's mechanism, disabling the right automatic layer, running the loop manually with `ToolCallingManager`, and preserving limits, access controls, and conversation history when the application takes over orchestration.

## First, Identify Where the Loop Lives

| Version | Default Mechanism | How to Switch to Manual Control |
|---|---|---|
| Spring AI 1.0.x | Each `ChatModel` implementation has an internal tool execution loop. | Set `internalToolExecutionEnabled(false)` in `ToolCallingChatOptions`. The caller then inspects the response and invokes `ToolCallingManager`. |
| Spring AI 2.0.x–2.1.x | `ChatModel` no longer executes tool calls automatically. `ChatClient` auto-registers `ToolCallingAdvisor` to orchestrate the loop. | With `ChatClient`, disable auto-registration via `AdvisorParams.toolCallingAdvisorAutoRegister(false)` per request or via a global property. With `ChatModel` directly, the caller already owns the loop; there is no internal loop left to disable. |

The major shift happened moving from 1.x to 2.0:

- In 1.x, calling `chatModel.call(prompt)` with tools could execute tools and call the model again before returning the final response. To control it yourself, you had to disable internal execution.
- In 2.x, `chatModel.call(prompt)` returns the raw model response, including tool calls if present. It does not execute callbacks. The `ChatClient` path added `ToolCallingAdvisor`, which manages the loop automatically unless you opt out.

Check the actual Spring AI version in your dependency management and determine whether the code calls `ChatClient` or `ChatModel` before changing configuration.

## Spring AI 2.x: Disabling ToolCallingAdvisor for a Single Request

In Spring AI 2.0 and later, `DefaultChatClient` auto-registers `ToolCallingAdvisor`. This advisor receives the model's response, executes tool calls via `ToolCallingManager`, appends results to the history, and sends the history back to the model. It continues until no tool calls remain.

To disable the automatic loop for just one request, add `AdvisorParams.toolCallingAdvisorAutoRegister(false)`:

```java
String response = chatClient.prompt()
        .user("What is the weather in Hanoi today?")
        .tools(weatherTools)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .content();
```

When auto-registration is disabled, `.tools(...)` still sends tool definitions to the model. The difference is that a response containing tool calls is not executed automatically. The caller receives `ChatClientResponse` or `ChatResponse` to inspect and decide the next step.

Use `chatClientResponse()` instead of `content()` when you need to read tool calls:

```java
ChatClientResponse response = chatClient.prompt()
        .user(question)
        .tools(tools)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatClientResponse();

ChatResponse chatResponse = response.chatResponse();
if (chatResponse != null && chatResponse.hasToolCalls()) {
    // Inspect tool name and arguments before executing.
}
```

`content()` is only appropriate when you want the final text content. Under manual control, read `ChatResponse` to determine whether the model returned tool calls or finished its answer.

## Spring AI 2.x: Disabling Auto-Registration Globally

If your entire application using the auto-configured `ChatClient` needs manual orchestration, set the property:

```properties
spring.ai.chat.client.tool-calling.enabled=false
```

This property prevents `ChatClient` from auto-registering `ToolCallingAdvisor`. Tool definitions can still be sent to the model; responses containing tool calls are returned to the application without automatically running callbacks.

Only use global configuration when every relevant flow has code to handle tool calls manually. If another request still needs the automatic loop, use per-request opt-out or create a dedicated configuration/client as appropriate. For a `ChatClient` constructed manually outside auto-configuration, check how its builder is configured in your application; the Boot property primarily governs auto-configuration.

## Spring AI 1.x: Disabling ChatModel's Internal Loop

In Spring AI 1.0.x, `ChatModel` executes tool calls automatically by default. To receive the raw response and decide when to run callbacks yourself, set `internalToolExecutionEnabled(false)`:

```java
ToolCallback[] tools = ToolCallbacks.from(new WeatherTools());

ToolCallingChatOptions chatOptions = ToolCallingChatOptions.builder()
        .toolCallbacks(tools)
        .internalToolExecutionEnabled(false)
        .build();

Prompt prompt = new Prompt(
        "What is the weather in Hanoi today?",
        chatOptions
);

ChatResponse response = chatModel.call(prompt);
```

Once this flag is set, `ChatModel` returns the response containing tool calls for the caller to handle. The caller uses `ToolCallingManager.executeToolCalls(prompt, response)`, updates the prompt with the new conversation history, and calls the model again.

This mechanism is specific to 1.x. Do not add `internalToolExecutionEnabled(false)` to 2.x examples expecting it to disable `ToolCallingAdvisor`: the `ChatClient` loop in 2.x lives in the advisor chain, no longer inside `ChatModel`.

## Manually Orchestrating the Loop with ChatClient in Spring AI 2.x

Once `ToolCallingAdvisor` is disabled, the application is responsible for each turn. The flow consists of:

1. Sending the question along with the `ToolCallback` set and auto-registration disabled.
2. Checking whether the response contains tool calls.
3. If there are no tool calls, returning the final content to the caller.
4. If there are tool calls, validating each tool name, arguments, permissions, and business rules.
5. Using `ToolCallingManager` to execute allowed tool calls.
6. If the result requires `returnDirect`, returning the result per the application's contract and stopping.
7. If continuing, building a new prompt from `ToolExecutionResult.conversationHistory()` and sending it back to the model with the same tool set and opt-out configuration.
8. Repeating until a final answer is produced or an application-defined limit is reached.

Example using the Spring AI 2.1.0 API:

```java
ToolCallback[] tools = ToolCallbacks.from(new WeatherTools());

ToolCallingChatOptions chatOptions = ToolCallingChatOptions.builder()
        .toolCallbacks(tools)
        .build();

ToolCallingManager toolCallingManager = ToolCallingManager.builder().build();
String question = "What is the weather in Hanoi and Da Nang today?";

Prompt prompt = new Prompt(List.of(new UserMessage(question)), chatOptions);

ChatClientResponse response = chatClient.prompt()
        .user(question)
        .options(chatOptions)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatClientResponse();

int iteration = 0;
int maxIterations = 8;

while (response.chatResponse() != null
        && response.chatResponse().hasToolCalls()) {

    if (++iteration > maxIterations) {
        throw new IllegalStateException("Exceeded tool calling round limit");
    }

    // Check allowlist, arguments, authorization, and approval requirements here.
    ToolExecutionResult result = toolCallingManager.executeToolCalls(
            prompt,
            response.chatResponse()
    );

    if (result.returnDirect()) {
        return renderDirectToolResult(result);
    }

    prompt = new Prompt(result.conversationHistory(), chatOptions);

    response = chatClient.prompt()
            .messages(result.conversationHistory())
            .options(chatOptions)
            .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
            .call()
            .chatClientResponse();
}

return response.chatResponse()
        .getResult()
        .getOutput()
        .getText();
```

`renderDirectToolResult(...)` is an application function that converts the tool result into the final return type. If the method does not return `String`, adjust the return type to match your endpoint contract. Do not send `returnDirect` results back to the model.

`executeToolCalls(...)` processes the tool calls present in the response. If a response contains multiple tool calls and only some require approval, do not pass the entire response to the manager before making a decision. Inspect the whole batch and pause if any call still lacks approval. If you need per-call pause/resume while keeping the advisor loop, consider Tool Call Confirmation; if you need custom per-call dispatch policies, the application must implement the appropriate orchestration step itself.

An easy mistake to overlook is forgetting to disable auto-registration on both the initial request and every subsequent request. If you omit it on a later round, `ToolCallingAdvisor` can be re-added and the framework will resume running the loop automatically, taking away the control the application just established.

## Manually Orchestrating Directly with ChatModel in Spring AI 2.x

If you do not need `ChatClient`'s advisor chain, you can call `ChatModel` directly. In 2.x, `ChatModel` does not run a tool loop automatically, so no opt-out configuration is required:

```java
ToolCallback[] tools = ToolCallbacks.from(new WeatherTools());

ToolCallingChatOptions chatOptions = ToolCallingChatOptions.builder()
        .toolCallbacks(tools)
        .build();

ToolCallingManager toolCallingManager = ToolCallingManager.builder().build();
Prompt prompt = new Prompt(question, chatOptions);
ChatResponse response = chatModel.call(prompt);

int iteration = 0;
int maxIterations = 8;

while (response.hasToolCalls()) {
    if (++iteration > maxIterations) {
        throw new IllegalStateException("Exceeded tool calling round limit");
    }

    ToolExecutionResult result = toolCallingManager.executeToolCalls(prompt, response);

    if (result.returnDirect()) {
        return renderDirectToolResult(result);
    }

    prompt = new Prompt(result.conversationHistory(), chatOptions);
    response = chatModel.call(prompt);
}

return response.getResult().getOutput().getText();
```

On this path, `ChatModel` only sends tool definitions and returns responses. `ToolCallingManager` executes tool calls and produces a conversation history containing the assistant tool-call message and tool response messages. The caller passes that history in the next prompt.

In Spring Boot with auto-configuration, a default `ToolCallingManager` bean is usually already available. Only instantiate a manager yourself when the application needs custom configuration or does not use auto-configuration; avoid creating multiple managers with differing policies unintentionally.

## Spring AI 1.x: Manual Loop with ToolCallingManager

Full example for the `ChatModel` path in 1.x:

```java
ToolCallback[] tools = ToolCallbacks.from(new CustomerTools());

ToolCallingChatOptions chatOptions = ToolCallingChatOptions.builder()
        .toolCallbacks(tools)
        .internalToolExecutionEnabled(false)
        .build();

ToolCallingManager toolCallingManager = ToolCallingManager.builder().build();
Prompt prompt = new Prompt(question, chatOptions);
ChatResponse response = chatModel.call(prompt);

int iteration = 0;
int maxIterations = 8;

while (response.hasToolCalls()) {
    if (++iteration > maxIterations) {
        throw new IllegalStateException("Exceeded tool calling round limit");
    }

    ToolExecutionResult result = toolCallingManager.executeToolCalls(prompt, response);

    if (result.returnDirect()) {
        return renderDirectToolResult(result);
    }

    prompt = new Prompt(result.conversationHistory(), chatOptions);
    response = chatModel.call(prompt);
}

return response.getResult().getOutput().getText();
```

The key difference from the 2.x example is the `internalToolExecutionEnabled(false)` flag. If you omit this flag in 1.x, `ChatModel` may execute tools automatically before the caller receives the response; at that point, the manual loop no longer controls the stopping point.

## You Do Not Always Need to Disable the Entire Loop

Disabling automatic orchestration is the strongest way to control each step, but it also shifts many responsibilities onto the application. Before opting out, determine what you actually need to control.

| Need | Approach to Consider |
|---|---|
| Require user approval for a sensitive tool call | Use Tool Call Confirmation to pause the loop at the approval point. |
| Want to log or emit progress on every turn | Place a custom advisor inside the `ToolCallingAdvisor` loop; no need to write your own loop. |
| Want to alter the tool set or check conditions between turns | Extend `ToolCallingAdvisor` with the appropriate hooks. |
| Want manual control over history, approval, quotas, or stopping on external signals | Disable auto-registration and orchestrate with `ToolCallingManager`. |
| Do not want an advisor chain and need integration with another workflow engine | Call `ChatModel` directly and manage the loop yourself. |

If you only need visibility into each tool call, a custom advisor inside the loop generally preserves better composition, memory handling, and observability. Full opt-out is best when the application genuinely needs to own each iteration.

## Responsibilities Assumed Under Manual Orchestration

When the automatic loop is disabled, `ToolCallingManager` still helps resolve and execute callbacks. However, the application must manage the surrounding orchestration:

- **Conversation history:** always keep the assistant message containing the tool call and the corresponding tool responses. Use `ToolExecutionResult.conversationHistory()` as input for the next turn; do not resend only the initial question.
- **Tool set:** keep the right callbacks/`ToolCallingChatOptions` across subsequent rounds; verify unique tool names and per-request allowlists.
- **Authorization:** authenticate the user and check permissions on each resource at execution time. The model selecting a tool does not constitute authorization.
- **Approval:** pause before running impactful operations if human confirmation is required; never execute first and ask afterward.
- **Round limits:** enforce `maxIterations`, overall timeout, token/cost budgets, and domain-specific stopping conditions.
- **Tool call limits:** preserve `ToolCallingManager` per-tool and total-call limits per turn. LLM round limits and tool call limits are two distinct layers.
- **Errors:** distinguish JSON errors, authorization errors, business errors, and infrastructure failures; never loop indefinitely when a tool fails.
- **`returnDirect`:** if `ToolExecutionResult.returnDirect()` is `true`, exit the loop and return the result according to the application's contract.
- **Observability:** record latency, turn counts, tool names, and status yourself. When orchestrating manually outside the advisor loop, advisors/observations that normally run inside the automatic loop may no longer apply to each iteration.
- **Concurrency and cancellation:** support cancellation and timeouts, and never share mutable conversation state across requests.

## Preserving Limits and Security When Calling ToolCallingManager

`ToolCallingManager` does not make model-generated arguments trustworthy. Before execution, verify the tool name against the request's allowlist, validate inputs, and pass user/tenant identity via `ToolContext` from the application's security context.

Spring AI 2.1.0 includes default call limits in `DefaultToolCallingManager` (40 calls per tool and 150 total calls per turn). These can be configured via `spring.ai.tools.limits.*` or the corresponding builder. Do not use `maxIterations` as a substitute for these limits: one iteration can contain multiple tool calls, and one tool call can trigger another model turn.

For write operations, account for retries and duplicate invocations. Use idempotency keys, verify state before transitioning, emit audit events, and require user confirmation per policy. Set timeouts for each tool and for the overall request.

## Streaming Under Manual Orchestration

With `.stream()`, do not execute a tool from incomplete argument fragments. A tool call must only be executed once the response has been aggregated into a complete `ChatResponse`. Spring AI provides `ChatClientMessageAggregator` to collect chunks for each iteration; the application can forward chunks to SSE/WebSocket simultaneously.

General flow:

1. Call `.stream()` with auto-registration disabled.
2. Forward chunks to subscribers to display progress.
3. Use the aggregator to assemble a complete `ChatClientResponse`.
4. Check `chatResponse().hasToolCalls()`.
5. If present, execute via `ToolCallingManager`, build a prompt from the conversation history, and start the next stream.
6. If absent, finish with the final content.

Manual streaming is more complex than the blocking path because you must manage subscriptions, aggregation, cancellation, and errors for each Flux. Implement it only when the UI or workflow genuinely requires intermediate chunks.

## Testing the Opt-Out Mechanism

Tests must prove that the framework does not run tools automatically and that the application executes them only after explicitly invoking the manager.

| Scenario | What to Verify |
|---|---|
| Spring AI 2.x, per-request opt-out | First response retains tool calls; callbacks have not run yet. |
| Spring AI 2.x, default auto-registration | `ToolCallingAdvisor` executes tools and loops until the final answer. |
| Spring AI 2.x, global property disabled | Requests from the auto-configured ChatClient do not run tool calls automatically. |
| Spring AI 1.x, `internalToolExecutionEnabled(false)` | `ChatModel` returns raw tool calls; callbacks have not run yet. |
| Spring AI 1.x, opt-out flag omitted | Default internal tool execution behavior may run before the caller receives the response. |
| Response without tool calls | Loop terminates and returns final text. |
| Single response with multiple tool calls | All valid calls are checked and processed according to policy. |
| Tool call not in allowlist | No callback outside the allowlist is executed. |
| Tool requiring approval | Loop pauses before execution and resumes only after a valid decision. |
| Tool returning `returnDirect` | Tool result is not sent to a subsequent model turn. |
| Model repeating tool calls | Exceeding `maxIterations` or quota stops the loop safely. |
| Tool timeout or thrown exception | Error is handled according to policy without infinite looping. |
| Two concurrent requests | Conversation history, context, and tool lists are not mixed. |

Use a mocked model to generate responses with/without tool calls, multiple tool calls, errors, and multi-iteration sequences. Integration tests should verify callback invocation counts, conversation history contents, and that opt-out is applied to every request in the loop.

## Hands-On Exercise

Create a customer support flow requiring approval before issuing a refund:

1. Create `refundTools` containing a tool to read order details and a tool to request a refund.
2. In Spring AI 2.1.0, disable auto-registration per request using `AdvisorParams.toolCallingAdvisorAutoRegister(false)`.
3. Send the initial question and inspect `ChatClientResponse.chatResponse()`.
4. If the model requests a lookup, check the allowlist and call `ToolCallingManager.executeToolCalls(...)`.
5. If the model requests a refund, pause the loop and create an approval request for a staff member; do not execute the write callback yet.
6. Once approved, execute the action through a controlled flow, update the conversation history, and call the model again if needed.
7. Configure a maximum limit of 6 iterations, tool call limits, and timeouts.
8. Write a test proving the refund callback does not run before approval.
9. Write a 1.0.x example with `internalToolExecutionEnabled(false)` and document the API differences.

You are done when you can pinpoint which layer performs orchestration in your project's version, prove that opting out prevents callbacks from running automatically, and verify that the application executes only validated tool calls.

## Pre-Deployment Checklist

- [ ] Identified the Spring AI version and API in use (`ChatClient` or `ChatModel`).
- [ ] For 1.x, set `internalToolExecutionEnabled(false)` when manual control over the `ChatModel` loop is needed.
- [ ] For 2.x `ChatClient`, disabled auto-registration per request or via the global property.
- [ ] For 2.x `ChatModel` directly, not relying on the 1.x flag to disable an internal loop that no longer exists.
- [ ] Every subsequent request in the manual loop preserves the opt-out state.
- [ ] Using `chatClientResponse()`/`ChatResponse` to detect tool calls rather than only reading `.content()`.
- [ ] Using `ToolCallingManager` and `ToolExecutionResult.conversationHistory()` to execute and append history in order.
- [ ] Handled `returnDirect`, errors, approvals, and the no-tool-call case.
- [ ] Configured `maxIterations`, timeouts, tool call quotas, and cancellation conditions.
- [ ] Allowlist, authentication, and authorization are checked before every dispatch.
- [ ] Context and conversation history are isolated per request.
- [ ] Evaluated observability/advisors bypassed when orchestrating outside the advisor loop.
- [ ] Unit and integration tests cover both automatic and manual paths.

Disabling the automatic loop shifts orchestration ownership: the framework stops executing automatically and the caller takes responsibility for managing each iteration. Choose the right mechanism for your version, preserve conversation history, validate every tool call, and set clear limits so the manual loop remains safe and operable.

## References

- [Spring AI 2.1.0 – Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 – ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 – ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 1.0.9 – Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
