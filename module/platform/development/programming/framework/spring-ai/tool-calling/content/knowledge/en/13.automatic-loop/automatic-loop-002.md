# Advisor Auto-Registration When Using ChatClient Across Versions

Spring AI needs a component to orchestrate the tool-calling loop: sending the prompt and tool list to the model, receiving tool calls, executing callbacks, passing results back to the model, and continuing until the model responds normally. This orchestration component has changed across versions.

- **Spring AI 1.x:** the tool-execution loop lived inside each `ChatModel` implementation. When using `ChatClient` and providing tools, the model performed subsequent calls internally.
- **Spring AI 2.0.x:** the loop moved out of `ChatModel` into `ToolCallingAdvisor`. `ChatClient` auto-registered the advisor when the request included tools.
- **Spring AI 2.1.x:** `DefaultChatClient` auto-registers `ToolCallingAdvisor` in the advisor chain, even when tools are added dynamically by another advisor at runtime. This mechanism can be disabled globally or per request.

Understanding this evolution helps avoid two common mistakes: manually adding an advisor while `ChatClient` already auto-registers it, causing duplicate loop configuration; or calling `ChatModel` directly in 2.x and expecting tools to run automatically even though the model only returns tool call requests.

## 1. How Does an Advisor Participate in Tool Calling?

An `Advisor` is a component in `ChatClient`'s processing chain. An advisor can read or modify a request before it is sent to the model, intercept the response after the model replies, or orchestrate additional calls.

`ToolCallingAdvisor` is the advisor dedicated to the tool execution lifecycle. It works with `ToolCallingManager` to resolve and invoke callbacks. When the model returns a tool call, the advisor executes the tool and sends the conversation history containing the tool result back to the model. This process continues until the response has no more tool calls or another termination condition applies.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient
    participant A as ToolCallingAdvisor
    participant M as ChatModel
    participant T as ToolCallingManager
    participant B as ToolCallback

    U->>C: Question
    C->>A: ChatClientRequest
    A->>M: Prompt + tool definitions
    M-->>A: Tool call + JSON arguments
    A->>T: Execute tool call
    T->>B: Invoke callback
    B-->>T: Tool result
    T-->>A: ToolExecutionResult
    A->>M: Conversation history + tool result
    M-->>A: Next response
    Note over A,M: Repeat if response still has tool calls
    A-->>C: Final answer
    C-->>U: Response content
~~~

The model only requests tool calls and supplies arguments. The application remains in control of which callbacks are provided, permission validation, business operations, and returned results. `ToolCallingAdvisor` automates the loop; it does not delegate business API execution authority to the model.

## 2. Version-by-Version Mechanism Comparison

| Version | Tool loop orchestrator location | Behavior with ChatClient | Key points to note |
|---|---|---|---|
| Spring AI 1.0.x and 1.1.x | Inside `ChatModel` implementations via `ToolCallingManager` | Provide tools to ChatClient; the model runs the tool loop internally | `internalToolExecutionEnabled` controls internal execution |
| Spring AI 2.0.0 | `ToolCallingAdvisor` in the advisor chain | `ChatClient` auto-registers the advisor when the request has tools | The internal loop in `ChatModel` was removed |
| Spring AI 2.0.1 and 2.0.x | `ToolCallingAdvisor` | The advisor continues orchestrating; global tool resolution fallback is disabled by default since 2.0.1 | Tools must be attached explicitly to the request or default tools |
| Spring AI 2.1.x | `ToolCallingAdvisor` | `DefaultChatClient` auto-registers the advisor by default, even when tools are added dynamically by another advisor | Can opt out; `ToolAdvisor` marker prevents duplicate registration |

The biggest difference lies between 1.x and 2.x: 1.x let each model implementation orchestrate internally, whereas 2.x lifted the loop to the `ChatClient` advisor layer. In 2.1, auto-registration was broadened to support tools that may only appear after another advisor processes the request.

## 3. Spring AI 1.x: ChatModel Runs the Internal Loop

In Spring AI 1.x, `ChatModel` implementations contained an internal tool-execution loop. When an application called `chatModel.call(prompt)` with tool callbacks, the model called the provider, received tool calls, used `ToolCallingManager` to execute callbacks, and sent tool results back to the model. The model kept calling until no tool calls remained.

Therefore, a simple `ChatClient` example could directly pass a POJO containing `@Tool` methods:

~~~java
@Component
class InventoryTools {

    private final InventoryService inventoryService;

    InventoryTools(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Tool(description = "Look up inventory by SKU and warehouse code.")
    StockView lookupInventory(
            String sku,
            String warehouse) {
        return inventoryService.lookup(sku, warehouse);
    }
}
~~~

Using the tool in a request:

~~~java
String answer = ChatClient.create(chatModel)
    .prompt("Check SKU-100 at Hanoi warehouse.")
    .tools(inventoryTools)
    .call()
    .content();
~~~

In 1.x, `ChatClient` passes tool definitions/callbacks to `ChatModel`. The automatic execution loop lives inside the model implementation; the application does not need to manually add an advisor to handle each tool call in the default flow.

### 3.1. Controlling Internal Execution

In 1.x, `ToolCallingChatOptions` and some provider-specific options had an `internalToolExecutionEnabled` property. When disabled, the model returned tool calls for the application to handle manually instead of running callbacks automatically.

Conceptual configuration example:

~~~java
ToolCallingChatOptions options = ToolCallingChatOptions.builder()
    .toolCallbacks(ToolCallbacks.from(inventoryTools))
    .internalToolExecutionEnabled(false)
    .build();
~~~

Option names and configurability varied by provider, but this was the control model in 1.x.

When upgrading to 2.0, stop using this property. `internalToolExecutionEnabled` and its corresponding properties were removed because the execution loop no longer resides in `ChatModel`.

## 4. Spring AI 2.0: The Loop Moves to ToolCallingAdvisor

Starting in Spring AI 2.0, the internal tool-execution loop was removed from all `ChatModel` implementations. When calling `chatModel.call(prompt)` or `chatModel.stream(prompt)` directly, the application receives the raw response from the model; tool calls are not executed automatically.

The mechanism moved to `ToolCallingAdvisor`, a recursive advisor responsible for:

1. Sending the request to the next advisor/model.
2. Checking whether the response contains tool calls.
3. Using `ToolCallingManager` to execute callbacks.
4. Appending tool calls and tool results to the conversation history.
5. Calling the model again.
6. Finishing when the response no longer contains tool calls.

In Spring AI 2.0.0, `ChatClient` auto-registered `ToolCallingAdvisor` when a request included tools. Thus, applications could still use the simple syntax:

The advisor class name also changed during this upgrade: `ToolCallAdvisor` in the older API was renamed to `ToolCallingAdvisor` in 2.0. The rename accompanied the larger architectural shift: moving the execution loop from `ChatModel` to a `ChatClient` advisor.

~~~java
String answer = ChatClient.create(chatModel)
    .prompt("Check SKU-100 at Hanoi warehouse.")
    .tools(inventoryTools)
    .call()
    .content();
~~~

There is no need to call `ToolCallingAdvisor.builder()` manually in typical usage.

### 4.1. Why Shouldn't You Call ChatModel Directly and Expect Callbacks to Auto-Run?

The following snippet calls the model only once:

~~~java
ChatResponse response = chatModel.call(prompt);
~~~

In 2.x, if the response contains a tool call, that is a request returned by the model. `ChatModel` does not execute callbacks automatically and does not call the model again.

If an application genuinely needs to call `ChatModel` directly, it must orchestrate manually using `ToolCallingManager`:

~~~java
ChatResponse response = chatModel.call(prompt);

if (response.hasToolCalls()) {
    ToolExecutionResult result =
        toolCallingManager.executeToolCalls(prompt, response);

    Prompt nextPrompt = new Prompt(
        result.conversationHistory(),
        chatOptions
    );

    response = chatModel.call(nextPrompt);
}
~~~

This snippet illustrates a single turn. A real application needs to loop until the response has no tool calls, while also enforcing turn limits and error handling. For most conversational flows, using `ChatClient` so `ToolCallingAdvisor` manages the loop is much simpler.

## 5. Spring AI 2.1: Advisor Is Auto-Registered Even When Tools Are Added Dynamically

In Spring AI 2.1, `DefaultChatClient` auto-registers `ToolCallingAdvisor` in the advisor chain unless this mechanism is disabled or the chain already contains an advisor implementing `ToolAdvisor`.

The change compared to 2.0.0 is that the advisor is registered even when the initial request does not yet contain tools. This matters when another advisor discovers or adds tools while processing the request.

For example, a search advisor can add tools after reading the question:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(toolDiscoveryAdvisor)
    .build();

String answer = chatClient.prompt()
    .user("Look up the status of my most recent order.")
    .call()
    .content();
~~~

If `toolDiscoveryAdvisor` adds tools to the request at runtime, `ToolCallingAdvisor` is already present in the chain to handle any tool calls returned by the model.

If no tools are added and the model returns no tool calls, the advisor finishes after the normal response. Having the advisor registered does not mean every request must invoke a tool.

### 5.1. The ToolAdvisor Marker and the Single-Tool-Advisor Rule

`ToolCallingAdvisor` implements the `ToolAdvisor` marker interface. `DefaultChatClient` inspects the advisor chain:

- If no advisor implements `ToolAdvisor`, `ChatClient` auto-registers the default `ToolCallingAdvisor`.
- If the chain already has a `ToolAdvisor`, auto-registration of the default advisor is skipped.
- If multiple custom advisors implement `ToolAdvisor`, chain creation fails to prevent two tool-calling loops from executing the same tool call.

If you build a custom advisor that owns the entire tool-calling lifecycle, implement `ToolAdvisor` so `ChatClient` knows the chain already has a tool orchestrator.

A chain should only have one advisor owning the tool-calling lifecycle. If you want to replace the default advisor with a custom configuration, have the custom advisor implement `ToolAdvisor` or disable auto-registration for the request before adding the manual orchestrating advisor.

## 6. Disabling Auto-Registration Application-Wide

Spring AI 2.x provides the property:

~~~yaml
spring:
  ai:
    chat:
      client:
        tool-calling:
          enabled: false
~~~

The `spring.ai.chat.client.tool-calling.enabled` property defaults to `true`. Set it to `false` to disable auto-registration of `ToolCallingAdvisor` for auto-configured `ChatClient` instances.

When disabled:

- Tools passed via `.tools(...)` can still be sent as tool definitions to the model.
- Responses containing tool calls are not automatically executed via the default advisor.
- The application must orchestrate callback execution itself, for example using `ToolCallingManager`.

This property is useful when the application wants centralized loop control in a dedicated orchestrator or is building a tool-call confirmation flow before execution.

Note: this property controls auto-registration for the auto-configured `ChatClient`. If you construct a `ChatClient` with a custom builder, verify the actual builder configuration and advisor chain rather than assuming every builder picks up the same property.

## 7. Disabling Auto-Registration for a Single Request

Not every request needs to disable the automatic loop. You can opt out per request using `AdvisorParams.toolCallingAdvisorAutoRegister(false)`:

~~~java
ChatClientResponse response = chatClient.prompt()
    .user("Look up SKU-100 inventory.")
    .tools(inventoryTools)
    .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
    .call()
    .chatClientResponse();
~~~

This request still sends tool definitions to the model, but the default `ToolCallingAdvisor` does not run callbacks automatically. The application receives `ChatClientResponse` and can check `response.chatResponse().hasToolCalls()` before deciding to execute.

If you want to use a custom advisor for a specific request, you can combine opting out with that advisor:

~~~java
String answer = chatClient.prompt()
    .user(question)
    .tools(inventoryTools)
    .advisors(
        AdvisorParams.toolCallingAdvisorAutoRegister(false),
        customToolCallingAdvisor
    )
    .call()
    .content();
~~~

This approach fits when certain requests require moderation, user confirmation, auditing, or orchestration different from the default loop.

## 8. Customizing the Default ToolCallingAdvisor in Spring Boot

In most applications, creating the advisor manually is unnecessary. If you need to adjust the default advisor's configuration, Spring AI 2.1 supports two common approaches.

### 8.1. Adjusting Advisor Order

You can set the order via property:

~~~yaml
spring:
  ai:
    chat:
      client:
        tool-calling:
          advisor-order: -2147483348
~~~

The default value corresponds to `Ordered.HIGHEST_PRECEDENCE + 300`. Advisors with a lower order run earlier as the request travels down the chain; responses unwind in reverse stack order.

Order determines which advisors run outside and which run inside the tool-calling loop. For instance, an advisor logging only the overall request/final response can sit outside; an advisor needing to observe every iteration can sit inside the loop.

### 8.2. Providing a Custom ToolCallingAdvisor.Builder

Spring Boot lets you declare a `ToolCallingAdvisor.Builder<?>` bean. This builder replaces the auto-configured builder and is used when `ChatClient` auto-registers the advisor.

~~~java
@Configuration
class ToolAdvisorConfiguration {

    @Bean
    ToolCallingAdvisor.Builder<?> toolCallingAdvisorBuilder(
            ToolCallingManager toolCallingManager) {

        return ToolCallingAdvisor.builder()
            .toolCallingManager(toolCallingManager)
            .advisorOrder(ToolCallingAdvisor.DEFAULT_ORDER);
    }
}
~~~

The example above uses the application-configured `ToolCallingManager` to control callback resolution and execution.

The builder also lets you customize `ToolExecutionEligibilityChecker` to decide which responses require another iteration:

~~~java
ToolCallingAdvisor.Builder<?> builder =
    ToolCallingAdvisor.builder()
        .toolExecutionEligibilityChecker(response ->
            response != null && response.hasToolCalls()
        );
~~~

The default checker continues the loop when `ChatResponse` has tool calls. Replace the checker only if the provider or business logic requires extra stopping conditions, such as checking the finish reason.

Avoid declaring multiple builder beans of the same type for one configuration without a clear selection mechanism. Auto-configuration can only use a single matching builder.

## 9. Advisor Order and Conversation History

In Spring AI 2.1, `ToolCallingAdvisor` has a default order of:

~~~java
ToolCallingAdvisor.DEFAULT_ORDER
// Ordered.HIGHEST_PRECEDENCE + 300
~~~

Advisors with a lower order run outside the tool-calling loop; advisors with a higher order run inside the loop. This is critical when combining memory, logging, tracing, or tool-injecting advisors.

By default, `ToolCallingAdvisor` retains conversation history internally across iterations, including user messages, assistant tool calls, and tool responses. As a result, subsequent model turns receive the full context of the loop.

If a `MemoryAdvisor` is placed inside the loop, that advisor needs to manage per-iteration history. `DefaultChatClient` recognizes the `MemoryAdvisor` marker and automatically disables internal conversation history on the auto-registered advisor when appropriate. When constructing `ToolCallingAdvisor` manually, configure `disableInternalConversationHistory()` if an inner memory advisor already handles history.

Do not change order arbitrarily. First decide whether an advisor needs to observe a single model turn, the entire tool loop, or only the final result, and then pick its position.

## 10. Distinguishing Advisor Auto-Registration from Tool Registration

These two mechanisms are independent:

- `ToolCallingAdvisor` auto-registers to provide the execution orchestration loop.
- `.tools(...)` or `.defaultTools(...)` supplies the tool definitions/callbacks that a request can use.

Having the advisor without tools creates no new business capability. Having tool definitions without an automatic execution loop means the model can still request tool calls, but the application must handle the response itself.

| Configuration | Tool definitions sent to model | Tool calls executed automatically |
|---|---|---|
| Has tools, advisor auto-registered | Yes | Yes |
| Has tools, advisor disabled | Yes | No |
| No tools, advisor auto-registered | No | No tools to run |
| Custom ToolAdvisor in chain | Per request | Orchestrated by custom advisor |
| Calling ChatModel directly in 2.x | Per prompt/options | No; application orchestrates manually |

Having a `ToolCallback` bean present in the Spring context also does not mean the tool is automatically exposed to every request. Register the appropriate toolset per request or as default tools, and enforce permissions in the backend.

## 11. Common Upgrade Pitfalls

| Symptom | Common cause | Resolution |
|---|---|---|
| Upgraded to 2.x but callbacks don't auto-run when calling ChatModel | Internal loop was removed from ChatModel | Switch to ChatClient or orchestrate manually with ToolCallingManager |
| Advisor executes twice | Auto-registration active alongside a custom advisor not recognized as ToolAdvisor | Implement the ToolAdvisor marker or disable auto-registration before adding manual advisor |
| Tool call returned but not executed | Auto-registration disabled or request only has tool definitions | Check properties and AdvisorParams |
| Tools added by another advisor are not executed | Using 2.0.0 which only auto-registered when tools were present initially, or advisor disabled | Check version; 2.1 auto-registers the advisor even when tools are added at runtime |
| Compile error on internalToolExecutionEnabled | Using 1.x API removed in 2.0 | Remove option and move to ToolCallingAdvisor or manual loop |
| Loop does not stop as expected | Checker or response still reports tool calls | Inspect tool results, finish reason, and eligibility checker |
| Memory missing tool calls/results | Memory advisor placed on the wrong side of the loop | Check advisor order and history management mechanism |

When upgrading, do not just check that compilation succeeds. Run an end-to-end request with an actual tool call to verify that the callback executes only once per tool call and that the model receives the tool result in the next iteration.

## 12. Testing the Auto-Registration Mechanism

Test three layers separately: advisor configuration, sending tool definitions, and callback execution.

| Case | Expected outcome to verify |
|---|---|
| Spring AI 1.x, tools attached to ChatClient | ChatModel handles the internal tool-calling loop |
| Spring AI 2.0.x, request has tools | ToolCallingAdvisor is auto-registered |
| Spring AI 2.1.x, tools added by another advisor | Default ToolCallingAdvisor is still present in the chain |
| Global auto-registration disabled | Tool definitions still sent, callbacks do not auto-execute |
| Per-request auto-registration disabled | Only that request switches to user-controlled mode |
| Custom ToolAdvisor present | Default advisor is not added again |
| Two ToolAdvisors present | Chain rejects duplicate role configuration |
| Valid tool call | Callback runs and tool result returns to the model |
| Response without tool calls | Loop terminates |
| Streaming | Loop processes tool calls properly over the stream |

An integration test should use a mock model returning two consecutive responses: the first with a tool call, the second with the final answer. Verify the callback is invoked once, the second request receives the tool result, and the final result returns to the caller.

There is no need to call real AI providers in unit tests. Reserve separate smoke tests for environments with credentials to verify model/provider compatibility.

## 13. Checklist for Using ChatClient by Version

- [ ] Confirm the Spring AI version in use from the BOM.
- [ ] For 1.x, understand that the tool-calling loop lives in ChatModel.
- [ ] For 2.0.x, use ChatClient and ToolCallingAdvisor for the automatic loop.
- [ ] For 2.1.x, understand that DefaultChatClient auto-registers ToolCallingAdvisor even when tools are added dynamically.
- [ ] Do not add a second tool advisor to the default chain.
- [ ] Use `spring.ai.chat.client.tool-calling.enabled=false` if global auto-registration must be disabled in auto-configured ChatClient.
- [ ] Use `AdvisorParams.toolCallingAdvisorAutoRegister(false)` if disabling is needed for only one request.
- [ ] When custom configuration is needed, use `ToolCallingAdvisor.Builder<?>` or an appropriate advisor order.
- [ ] When calling ChatModel directly in 2.x, orchestrate manually with ToolCallingManager.
- [ ] Verify tool definitions, callbacks, ToolContext, and access permissions independently.
- [ ] Test both call and stream paths if the application supports streaming.

## References

- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): recursive advisor mechanism, auto-registration, builder, advisor order, marker interface, and opt-out.
- [Spring AI 2.1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): changes from 1.x to 2.0, auto-registration changes in 2.1, and configuration properties.
- [Spring AI 2.1.0 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): auto-configured ChatClient.Builder and constructing ChatClient.
- [Spring AI 1.0.9 — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html): tool-execution loop in ChatModel in 1.x.
- [Spring AI 1.1.8 — Tool Calling](https://docs.spring.io/spring-ai/reference/1.1/api/tools.html): tool-calling behavior of the 1.1.x line.
- [Spring AI 1.0.9 — Advisors API](https://docs.spring.io/spring-ai/reference/1.0/api/advisors.html): advisor chain, advisor order, and advisor registration in 1.x.

Advisor auto-registration varies across versions. Clearly identify whether your application runs Spring AI 1.x, 2.0.x, or 2.1.x before adding, replacing, or disabling `ToolCallingAdvisor`, while keeping tool selection and execution authority on the application side.
