# Enforcing a Single ToolAdvisor in the Chain Across Versions

In Spring AI, `ChatClient`'s tool-calling loop is orchestrated by `ToolCallingAdvisor`. This advisor receives responses from the model, executes tool calls via `ToolCallingManager`, appends results to the conversation history, and calls the model again until no tool calls remain. Because the advisor owns this loop, an advisor chain should have only one component responsible for orchestrating tool calling.

Spring AI uses the `ToolAdvisor` marker interface to identify that component. In default mode, `DefaultChatClient` auto-registers one `ToolCallingAdvisor`. If the chain already contains an advisor implementing `ToolAdvisor`, auto-registration skips the default advisor. If two custom `ToolAdvisor` instances exist in the same chain, Spring AI refuses to build the chain and fails fast. This constraint prevents two loops from executing the same tool call or mutating conversation history simultaneously.

The rules evolved during Spring AI 2.0's development. Consequently, when upgrading an application, review any code that manually adds `ToolCallingAdvisor`, custom advisors managing tool loops, and auto-registration settings.

After this lesson, you will be able to:

- Explain why each advisor chain has at most one `ToolAdvisor` managing the tool loop.
- Distinguish the behaviors of Spring AI 1.x, 2.0 milestone/RC releases, and 2.1.x.
- Avoid registering `ToolCallingAdvisor` twice when upgrading.
- Use the `ToolAdvisor` marker properly when writing a custom advisor that owns the loop.
- Customize the default advisor, disable auto-registration, or drive the tool loop manually.
- Place observing, memory, and request-processing advisors at the right position in the chain.

## 1. Why Should There Be Only One ToolAdvisor?

A tool call has a multi-step lifecycle: sending tool definitions, receiving a request from the model, executing the callback, pairing the result with the original request, and sending the result back to the model. `ToolCallingAdvisor` manages this entire cycle and can iterate multiple times within a single request.

If two advisors simultaneously owned the loop, both could see a response containing tool calls. Both could invoke `ToolCallingManager`, execute callbacks, append tool responses, or call the model for an extra turn. Potential consequences include:

- A business operation executing twice.
- Conversation history containing duplicate or misordered tool responses.
- One advisor ending the loop while the other continues.
- Inconsistent handling of `returnDirect`, user confirmation, or call limits.
- Unexpected increases in token cost and model invocation count.

Spring AI solves this at the advisor-chain level using the `ToolAdvisor` marker. The marker informs `DefaultChatClient` that the chain already has a tool-calling manager, avoiding auto-adding a second `ToolCallingAdvisor`.

```mermaid
flowchart TD
    A[ChatClient builds advisor chain] --> B{Advisor implementing ToolAdvisor present?}
    B -->|No| C[Register default ToolCallingAdvisor]
    B -->|One present| D[Use existing ToolAdvisor]
    C --> E[Check ToolAdvisor count]
    D --> E
    E --> F{More than one?}
    F -->|Yes| G[Fail fast on chain build]
    F -->|No| H[Single orchestrator for tool loop]
```

Important point: `ToolAdvisor` is a marker interface, not a complete tool execution engine. A custom advisor that merely implements the marker without implementing the required logic will not automatically gain a loop. If managing the tool lifecycle yourself, that advisor must also implement the appropriate advisor contracts and handle execution, history, and blocking/streaming per its design.

## 2. How Rules Evolved Across Versions

| Version | How the tool loop is managed | Implications for advisor configuration |
| --- | --- | --- |
| Spring AI 1.x | Tool execution loop tied to each `ChatModel` implementation | No `ToolCallingAdvisor` owning the loop inside `ChatClient`'s advisor chain. |
| Spring AI 2.0.0-M7 | `ChatClient` auto-adds `ToolCallingAdvisor` when tools are configured on request or defaults | Code that manually added the advisor could create duplicate loops. |
| Spring AI 2.0.0-RC2 onward | `ChatClient` auto-adds the default advisor for every request unless explicitly disabled | The advisor is still added even when tools are injected dynamically at runtime by another advisor. |
| Spring AI 2.1.x | Preserves auto-registration and the `ToolAdvisor` marker; `DefaultChatClient` enforces at most one marker advisor in the chain | If a custom `ToolAdvisor` is present, the default advisor is skipped; two custom `ToolAdvisor`s cause the chain to fail fast. |

The two milestones 2.0.0-M7 and 2.0.0-RC2 are easily confused. In M7, auto-registration occurred only when tools were already declared. From RC2 onward, the advisor is registered unconditionally by default to support tools added while the advisor chain executes.

In 2.1.x, the accurate mental model is: default mode provides one `ToolCallingAdvisor`; the chain invariant is at most one `ToolAdvisor`. An application can deliberately disable auto-registration and control the loop manually, in which case there is no `ToolAdvisor` in the chain.

## 3. Standard Usage in Spring AI 2.1.x

For most applications, there is no need to create `ToolCallingAdvisor` manually. `DefaultChatClient` auto-registers the default advisor. Simply supply the tools:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .build();

String answer = chatClient.prompt()
        .user("What is the current weather in Da Nang?")
        .tools(weatherTools)
        .call()
        .content();
```

When the model requests `get_current_weather`, `ToolCallingAdvisor` delegates the request to `ToolCallingManager`, gets the result, and sends it back to the model. If the model requests another tool, the advisor continues the loop. Once the model replies with no remaining tool calls, `ChatClient` returns the final result.

Because auto-registration is active, do not add an explicit `ToolCallingAdvisor`:

```java
// Do not add ToolCallingAdvisor again in the default 2.x configuration.
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(auditAdvisor)
        .build();
```

In this example, `auditAdvisor` only observes or transforms requests/responses. It does not own the tool loop and does not implement `ToolAdvisor`, so it can coexist with the default advisor.

## 4. Common Pitfalls When Upgrading from 1.x to 2.x

In an older application, you might have manually added `ToolCallingAdvisor` because earlier versions did not auto-register the advisor in `ChatClient`:

```java
// Legacy declaration that may appear in code migrated to Spring AI 2.x.
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(ToolCallingAdvisor.builder().build())
        .build();
```

Since Spring AI 2.0.0-RC2, `ToolCallingAdvisor` implements `ToolAdvisor`. `DefaultChatClient` recognizes this marker and skips default auto-registration. When code uses the marker-enabled API, the explicit advisor becomes the single loop-managing advisor.

However, in transitional releases before the marker was introduced, manually adding the advisor alongside auto-registration could produce two advisors. Therefore, when upgrading, check the exact Spring AI version and remove redundant legacy registration code.

Safe rules for 2.1.x applications:

- When using default behavior, only supply tools; let `ChatClient` add `ToolCallingAdvisor` automatically.
- When custom configuration is needed, provide a builder or a single custom `ToolAdvisor` to replace the default advisor.
- Never register two advisors implementing `ToolAdvisor` in the same chain.
- If a custom advisor runs its own tool loop, implement `ToolAdvisor` so `DefaultChatClient` knows not to add the default loop.

## 5. Creating a Custom ToolAdvisor to Replace the Default Advisor

When you need to customize loop logic—such as adding budget checks, auditing each call, or altering tool selection—you can extend `ToolCallingAdvisor`. Subclasses inherit the `ToolAdvisor` marker, so auto-registration recognizes the advisor and does not add a default one.

```java
public class AuditingToolCallingAdvisor extends ToolCallingAdvisor {

    private final AuditService auditService;

    @Override
    protected ChatClientResponse doAfterCall(
            ChatClientResponse response,
            CallAdvisorChain chain) {

        var toolCalls = response.chatResponse()
                .getResult().getOutput().getToolCalls();

        for (var toolCall : toolCalls) {
            auditService.recordToolIntent(toolCall.name());
        }

        return response;
    }
}
```

This shows an illustrative hook; the subclass constructor and builder are omitted. The subclass builder should forward necessary superclass configuration and supply `AuditService`. `ToolCallingAdvisor` provides separate hook pairs for the `call` and `stream` paths. If custom logic must apply to both modes, override both corresponding hook groups.

With a subclass, do not add another `ToolCallingAdvisor` alongside it. Supply exactly one custom instance/builder to `ChatClient`.

## 6. Configuring the Default Advisor via ToolCallingAdvisor.Builder

If you only need to swap `ToolCallingManager`, the eligibility checker, or the advisor order without writing a subclass, you can configure the default builder.

In a Spring Boot application, declare a `ToolCallingAdvisor.Builder<?>` bean:

```java
@Configuration(proxyBeanMethods = false)
public class ToolCallingConfiguration {

    @Bean
    ToolCallingAdvisor.Builder<?> toolCallingAdvisorBuilder(
            ToolCallingManager toolCallingManager) {

        return ToolCallingAdvisor.builder()
                .toolCallingManager(toolCallingManager)
                .advisorOrder(ToolCallingAdvisor.DEFAULT_ORDER);
    }
}
```

Spring Boot uses this builder to instantiate the auto-registered advisor. This keeps one advisor in the chain while changing its configuration. When using a custom `ToolCallingAdvisor` subclass, the builder can instantiate that subclass instead of the default one.

Without Spring Boot auto-configuration, you can pass the configured builder to the corresponding `ChatClient.builder(...)` overload for your Spring AI version. That overload accepts `ToolCallingAdvisor.Builder<?>` alongside `ChatClient`'s observation components.

Do not declare both a custom builder bean and another `ToolCallingAdvisor` instance inside `.defaultAdvisors(...)`. Choose a single configuration point for the loop-owning advisor.

## 7. Disabling Auto-Registration Globally or Per Request

There are two ways to disable the default `ToolCallingAdvisor`.

**Disable for all requests on auto-configured ChatClient instances:**

```properties
spring.ai.chat.client.tool-calling.enabled=false
```

**Disable for a single request:**

```java
String response = chatClient.prompt()
        .user("Look up current weather")
        .tools(weatherTools)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .content();
```

When auto-registration is disabled, tool definitions can still be sent to the model. However, `ChatClient` does not automatically execute tool calls in responses. The application switches to user-controlled mode: reading `ChatResponse`, checking for tool calls, calling `ToolCallingManager.executeToolCalls(...)`, passing `conversationHistory()` into the next turn, and looping until no tool calls remain.

Condensed blocking example:

```java
ToolCallingManager manager = ToolCallingManager.builder().build();
ToolCallback[] callbacks = ToolCallbacks.from(weatherTools);

ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(callbacks)
        .build();

Prompt prompt = new Prompt(question, options);
ChatResponse response = chatModel.call(prompt);

while (response.hasToolCalls()) {
    ToolExecutionResult result = manager.executeToolCalls(prompt, response);
    prompt = new Prompt(result.conversationHistory(), options);
    response = chatModel.call(prompt);
}

String answer = response.getResult().getOutput().getText();
```

When orchestrating manually, the application is responsible for loop limits, timeouts, retries, conversation history, observability, and error handling. This mode fits when per-turn control is required; for routine progress observation, placing an observing advisor inside the loop is usually simpler.

The code above is a minimal illustrative loop. In a real application, add branches for `returnDirect`, user confirmation, call limits, and exceptions according to system policy.

## 8. How Does ToolAdvisor Differ from Regular Advisors?

Not every advisor is a `ToolAdvisor`. Regular advisors can augment prompts, log, measure latency, validate data, or observe responses. They do not own the tool-calling loop and can coexist with one `ToolCallingAdvisor`.

| Advisor type | Implements `ToolAdvisor`? | Role |
| --- | --- | --- |
| `ToolCallingAdvisor` | Yes | Orchestrates the tool loop and executes callbacks. |
| Subclass of `ToolCallingAdvisor` | Yes, inherited from superclass | Modifies or extends the existing loop. |
| Custom advisor managing its own tool loop | Must implement it | Replaces the default advisor and owns the entire loop. |
| Logging/metrics advisor | No | Observes requests/responses without creating a second loop. |
| Context or guardrail advisor | No, unless managing tool lifecycle | Runs outside or inside the loop depending on order. |

If an advisor only needs to see each model invocation, place it inside the loop using an `advisorOrder` higher than `ToolCallingAdvisor`'s order. For instance, the default advisor uses `HIGHEST_PRECEDENCE + 300`; an observing advisor can use `HIGHEST_PRECEDENCE + 400`:

```java
public class ToolCallObservingAdvisor implements CallAdvisor, StreamAdvisor {

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        ChatClientResponse response = chain.nextCall(request);
        // Record metrics or observe the response of the current iteration.
        return response;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {
        return chain.nextStream(request);
    }
}
```

This advisor does not implement `ToolAdvisor`, so the default `ToolCallingAdvisor` is still auto-registered. Because it sits after the loop-coordinating advisor, it executes on every iteration.

## 9. Understanding Advisor Order: Inside vs. Outside the Loop

By default, `ToolCallingAdvisor` uses:

```java
Ordered.HIGHEST_PRECEDENCE + 300
```

In the advisor chain, lower orders apply on the outside; higher orders sit deeper inside the chain. `ToolCallingAdvisor` is a recursive advisor: it re-invokes the portion of the advisor chain after it for each iteration.

| Example order | Position | Executions in a tool loop |
| --- | --- | --- |
| `HIGHEST_PRECEDENCE + 200` | Before `ToolCallingAdvisor`, outside the loop | Usually once for the overall request |
| `HIGHEST_PRECEDENCE + 300` | Default `ToolCallingAdvisor` | Manages the entire loop |
| `HIGHEST_PRECEDENCE + 400` | After `ToolCallingAdvisor`, inside the loop | Re-runs on every iteration |

For example, a memory advisor at order `+200` loads history before the tool loop begins and saves the user question/final answer after the loop ends. An advisor at order `+400` can observe intermediate responses and tool responses from preceding iterations.

You can configure the default advisor's order via `spring.ai.chat.client.tool-calling.advisor-order`. The property takes an absolute integer value. The default corresponds to `Ordered.HIGHEST_PRECEDENCE + 300`; usually keep the default and change it only after accounting for all other advisors' orders.

```properties
spring.ai.chat.client.tool-calling.advisor-order=-2147483348
```

This value is the numeric representation of `Integer.MIN_VALUE + 300`, matching the default order. When customizing, the property must be lower than advisors intended to run inside the loop and higher than advisors intended to run outside.

Changing the order neither adds nor removes a `ToolAdvisor`; it only shifts the position of that single advisor in the chain.

## 10. Customizing ToolCallingAdvisor vs. Driving the Loop Yourself

Pick the extension approach based on the level of control required:

| Need | Suitable approach |
| --- | --- |
| Standard tool calling | Let `ChatClient` auto-register `ToolCallingAdvisor`. |
| Changing `ToolCallingManager` or order | Configure a `ToolCallingAdvisor.Builder<?>` bean or `ChatClient` builder. |
| Recording per-iteration metrics/audit | Add a regular advisor inside the loop via order. |
| Adding logic before/after each iteration | Subclass `ToolCallingAdvisor` and override the relevant hooks. |
| Replacing the entire tool execution mechanism | Custom advisor implementing `ToolAdvisor`, replacing the default advisor. |
| Streaming step-by-step and deciding programmatically whether to continue or stop | Disable auto-registration and orchestrate manually with `ToolCallingManager`. |

`ToolCallingAdvisor` provides hooks for both blocking and streaming paths: loop initialization, before each model call, after each response, and loop finalization. If you only need auditing or metrics, there is no need to rewrite the loop. If you need to change loop logic, prefer extending the existing advisor to retain the framework's history management and execution handling.

## 11. Testing the Single-ToolAdvisor Invariant

Tests should verify the number of loop-owning advisors and execution behavior, not just the final response text.

| Scenario | Expected outcome |
| --- | --- |
| No custom ToolAdvisor declared | ChatClient auto-registers exactly one `ToolCallingAdvisor`. |
| One custom subclass of ToolCallingAdvisor added | Default advisor is skipped; custom advisor is the sole owner. |
| One custom advisor implementing ToolAdvisor added | Auto-registration is skipped. |
| Two custom ToolAdvisors added | Advisor chain fails fast when constructed. |
| Regular audit advisor added | One ToolCallingAdvisor and the audit advisor both run. |
| Per-request auto-registration disabled | Tool definitions still sent; tool calls do not auto-run. |
| Global auto-registration disabled | All requests using auto-configured ChatClient switch to user-controlled mode. |
| Response containing a tool call | Callback runs only once per tool call ID. |
| Model calls multiple tools sequentially | A single advisor orchestrates all iterations until the final answer. |
| Blocking and streaming | Consistent loop behavior across both `.call()` and `.stream()`. |

An integration test can use a fake chat model returning: first tool call, follow-up tool call, and final answer. Use a spy on the callback to verify each tool call runs only once. Add a custom advisor to check hook execution counts; an inner advisor must observe every iteration.

When upgrading versions, re-run these checks:

1. No leftover manual advisor registrations duplicating auto-registration.
2. Custom advisors owning the tool loop implement `ToolAdvisor`.
3. No advisor chain contains two `ToolAdvisor`s.
4. Global/per-call opt-out settings match the intended operating mode.
5. Orders of memory, audit, and guardrail advisors still place them inside or outside the loop as required.

## 12. Version Upgrade Checklist

- **From 1.x to 2.0:** check code that relied on `ChatModel`'s internal tool loop or manually added advisors; direct `ChatModel` calls no longer run a tool loop automatically.
- **If upgrading from M7:** verify whether the application relied on the advisor appearing only when tools were declared.
- **From RC2 onward:** remember the default advisor is added even without statically declared tools to support dynamically added tools.
- **From RC2 onward:** custom advisors managing the tool loop must implement the `ToolAdvisor` marker.
- **When moving to 2.1.x:** remove redundant manual advisors; use a builder bean when customizing the default advisor.
- **All 2.x versions:** verify only one loop orchestrator exists in the chain; use regular advisors for logging/metrics.
- **When manual orchestration is needed:** disable auto-registration intentionally and test the entire manual loop.

## Key Points to Remember

- `ToolCallingAdvisor` is the recursive component managing `ChatClient`'s tool execution loop in Spring AI 2.x.
- `ToolAdvisor` is the marker telling `DefaultChatClient` that the chain already has a tool lifecycle owner.
- In default mode, `ChatClient` auto-registers one `ToolCallingAdvisor`; if the chain already contains a `ToolAdvisor`, the default advisor is skipped.
- Two custom advisors implementing `ToolAdvisor` in the same chain cause chain construction to fail.
- Starting in 2.0-RC2, auto-registration runs by default for every request unless disabled; M7 auto-registered only when tools were already declared.
- Advisor order determines whether components run outside or inside the loop; it does not control the number of `ToolAdvisor` instances.
- Use regular advisors to observe individual iterations; replace `ToolCallingAdvisor` only when you genuinely need to own the loop.
- Disabling auto-registration means the application must execute tool calls and manage conversation history itself.

## References

- [Spring AI Reference 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI Reference 2.1.0 — ChatClient Tool Calling](https://docs.spring.io/spring-ai/reference/api/chatclient.html#_tool_calling)
- [Spring AI Reference — Tool Calling Loop](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI Upgrade Notes — Automatic ToolCallingAdvisor Registration](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

Version milestones in this article are based on the upgrade notes and stable Spring AI 2.1.0 documentation. When using another milestone, release candidate, or patch version, check the upgrade notes for that exact artifact because when auto-registration and the `ToolAdvisor` marker were introduced directly affects advisor chain configuration.
