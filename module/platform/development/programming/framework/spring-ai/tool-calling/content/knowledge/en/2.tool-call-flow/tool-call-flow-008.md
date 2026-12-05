# Tool Call Flow

## Loop Orchestration Relocation Between Spring AI 1.x and 2.x

In the `SPRING_AI_TOOL_CALLING` module, two responsibilities must be distinguished: executing a single tool call and orchestrating the entire exchange loop between the model and tools. `ToolCallingManager` handles resolving and executing tool call requests. The orchestration component decides when to send requests to the model, when to execute tool calls, how to put results back into the conversation, and when to stop the loop.

From Spring AI 1.x to 2.x, the default orchestration location changed significantly. In 1.x, each `ChatModel` implementation typically contained the tool-calling loop internally. Starting in 2.0, this loop was moved up into `ChatClient`'s advisor chain and is managed by `ToolCallingAdvisor`. `ChatModel` became a lower layer: it sends requests to the provider and returns responses, while tool execution is orchestrated at an upper layer or managed by the application itself.

### 1. What steps make up the tool-calling loop?

Tool calling does not mean the model connects to a database itself or directly invokes a Java method. The application publishes tool definitions consisting of name, description, and input schema. The model can return a tool call request with a matching name and arguments. The application is what resolves callbacks, checks permissions, runs business logic, and sends results back to the model.

A complete loop typically proceeds as follows:

1. The application builds a prompt and supplies the tools available for the request.
2. The model answers directly or emits one or more tool calls.
3. The orchestration component checks whether the response contains tool calls.
4. If so, it forwards the requests to `ToolCallingManager`.
5. `ToolCallingManager` resolves `ToolCallback`, invokes the callback with the received arguments, and produces an execution result.
6. The result is added to conversation history as a tool response and sent back to the model.
7. These steps repeat until the model returns a response with no tool calls, or another stop condition triggers.

```mermaid
flowchart TD
    U[Application sends prompt and tool definitions] --> M[Model generates response]
    M --> D{Has tool calls?}
    D -->|No| F[Return final answer]
    D -->|Yes| T[ToolCallingManager resolves callback]
    T --> X[Application executes business logic]
    X --> R[Tool result]
    R --> H[Add tool response to conversation]
    H --> M
```

The key point to track in this lesson is who calls the model again after a tool finishes running. `ToolCallingManager` remains important in both version lines, but it is not synonymous with the entire loop. The loop's location determines per-turn observability, integration with memory advisors, inserting approval steps, and switching orchestration strategies.

### 2. Spring AI 1.x: the loop lives inside `ChatModel`

In Spring AI 1.x, the default mechanism is that each `ChatModel` implementation manages the tool execution loop itself. When the application calls `chatModel.call(prompt)` and the prompt includes tool definitions, `ChatModel` sends the request to the provider. If the response contains tool calls and `internalToolExecutionEnabled` is enabled, `ChatModel` passes the requests to `ToolCallingManager`, receives the results, and sends tool responses back to the model. `ChatModel` keeps calling the provider until it receives a response without tool calls or hits a corresponding stop condition.

```mermaid
flowchart TD
    A[Application calls ChatModel.call] --> M[ChatModel sends request to model]
    M --> D{Response has tool calls?}
    D -->|No| O[ChatModel returns final response to application]
    D -->|Yes and internal execution enabled| T[ChatModel calls ToolCallingManager]
    T --> X[Execute ToolCallback]
    X --> R[Tool result]
    R --> B[ChatModel builds next request with tool response]
    B --> M
    D -->|Yes but internal execution disabled| C[ChatModel returns tool-call response to application]
```

With default usage, the application usually sees only the final outcome. Intermediate messages for requesting tools and returning tool results are handled inside the `ChatModel` implementation. This is convenient because the caller does not have to write a loop manually, but it makes intervening on individual turns harder: advisors outside `ChatModel` typically observe only the overall call and cannot easily wrap each individual model re-invocation.

Example of default usage in 1.x:

```java
ChatModel chatModel = ...;

ToolCallback[] tools = ToolCallbacks.from(new CustomerTools());
ChatOptions options = ToolCallingChatOptions.builder()
    .toolCallbacks(tools)
    .build(); // internalToolExecutionEnabled defaults to true

Prompt prompt = new Prompt(
    "Tell me the details of customer with ID 42.", options);

// ChatModel executes tool calls and calls the model again when needed.
ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

In common usage with `ChatClient`, the application can also write this concisely:

```java
String answer = ChatClient.create(chatModel)
    .prompt("Tell me the details of customer with ID 42.")
    .tools(new CustomerTools())
    .call()
    .content();
```

`ChatClient` is a convenient application-side API, yet in the default 1.x architecture, the tool execution loop is still handled underneath by `ChatModel`.

#### Disabling the internal loop in 1.x

If step-by-step control is needed, the application can set `internalToolExecutionEnabled(false)`. Then `ChatModel` returns the response containing tool calls and hands orchestration back to the caller. The caller checks `hasToolCalls()`, invokes `ToolCallingManager.executeToolCalls(...)`, feeds the updated conversation history into a new prompt, and makes the next `ChatModel` call.

```java
ChatModel chatModel = ...;
ToolCallingManager toolCallingManager = ToolCallingManager.builder().build();

ChatOptions options = ToolCallingChatOptions.builder()
    .toolCallbacks(ToolCallbacks.from(new CustomerTools()))
    .internalToolExecutionEnabled(false)
    .build();

Prompt prompt = new Prompt(
    "Tell me the details of customer with ID 42.", options);
ChatResponse response = chatModel.call(prompt);

while (response.hasToolCalls()) {
    ToolExecutionResult result =
        toolCallingManager.executeToolCalls(prompt, response);
    prompt = new Prompt(result.conversationHistory(), options);
    response = chatModel.call(prompt);
}

String answer = response.getResult().getOutput().getText();
```

`internalToolExecutionEnabled` defaults to `true`. In 1.x, `ToolExecutionEligibilityPredicate` is used to decide whether a response qualifies for tool execution; the default implementation inspects this flag and whether the response has tool calls. When the flag is off, the caller can inspect tool calls and orchestrate manually. This is a `ChatModel`-layer option, not the default orchestration path.

#### Orchestrating advisor in 1.x releases

In 1.x releases that support this advisor, an application can also use `ToolCallAdvisor` to move the loop into the advisor chain. The advisor invokes `ToolCallingManager`, sends tool results back to the model, and continues until no tool calls remain. This lets other advisors observe individual turns and integrate with memory. `ToolCallAdvisor` actively disables the model's internal loop so two places do not orchestrate the same request simultaneously.

This is an optional mechanism in 1.x. The important distinction is that the default path still keeps the loop inside `ChatModel`, whereas `ToolCallAdvisor` is a way to shift orchestration up to the advisor chain.

### 3. Spring AI 2.x: the loop lives in the advisor chain

Spring AI 2.0 removes the internal tool execution loop from all `ChatModel` implementations. Consequently, when calling `chatModel.call(prompt)` or `chatModel.stream(prompt)` directly, the result is the raw response from the model. If the response contains tool calls, `ChatModel` returns that request to the caller; it does not invoke `ToolCallingManager` automatically and does not call the provider again to finish the loop.

For standard application flows, `ChatClient` automatically registers `ToolCallingAdvisor` in the advisor chain. This advisor takes full responsibility for the tool-calling lifecycle: sending requests, checking responses, asking `ToolCallingManager` to execute tools, appending tool results to conversation history, and calling the model again. The loop stops when the response has no tool calls or another configured stop condition is met.

```mermaid
flowchart TD
    A[Application calls ChatClient] --> C[Advisor chain]
    C --> T[ToolCallingAdvisor]
    T --> M[ChatModel sends request to model]
    M --> D{Response has tool calls?}
    D -->|No| F[Advisor chain returns final response]
    D -->|Yes| X[ToolCallingManager executes ToolCallback]
    X --> R[Tool result]
    R --> H[ToolCallingAdvisor updates conversation history]
    H --> M
    F --> O[Application receives result]
```

2.x example using `ChatClient`:

```java
ChatModel chatModel = ...;

String answer = ChatClient.create(chatModel)
    .prompt("Tell me the details of customer with ID 42.")
    .tools(new CustomerTools())
    .call()
    .content();
```

The `ChatClient` calling code looks quite similar to the 1.x example. The difference lies in the underlying architecture: starting in 2.x, `DefaultChatClient` automatically registers `ToolCallingAdvisor` to orchestrate the loop. Thus, a single `.call()` may perform multiple model calls and multiple tool invocations before returning the final result.

`ToolCallingAdvisor` is a recursive advisor: it can invoke the remainder of the advisor chain multiple times. It implements both blocking (`CallAdvisor`) and streaming (`StreamAdvisor`) paths, so the same orchestration mechanism serves both `.call()` and `.stream()`.

### 4. Responsibilities of each component after moving to 2.x

Moving the loop's location does not make `ToolCallingManager` disappear. The components hold distinct responsibilities:

| Component | Spring AI 1.x default | Spring AI 2.x with `ChatClient` |
| --- | --- | --- |
| `ChatModel` | Sends requests, receives responses, and orchestrates the internal tool loop | Sends requests to provider and returns responses to advisor; does not execute tool calls itself |
| `ToolCallingManager` | Called by `ChatModel` to resolve and execute tools | Called by `ToolCallingAdvisor` to resolve and execute tools |
| Component holding the loop | Internal code of each `ChatModel` implementation | `ToolCallingAdvisor` in the advisor chain |
| `ChatClient` | High-level API for building requests; underlying model executes the default loop | High-level API and entry point into the advisor chain containing the default loop |
| Caller | Receives final result, or orchestrates manually when internal execution is disabled | Receives final result, or disables advisor auto-registration to orchestrate manually |
| Extension points | Model predicate or advisor depending on usage | Advisor order, `ToolCallingAdvisor` hooks, checker, and custom advisors |

`ToolCallingManager` focuses on execution mechanics: resolving tool names, passing arguments to callbacks, and constructing `ToolExecutionResult`. The component that owns the loop decides whether to call the model again. Avoid conflating these two responsibilities into a single concept when reading logs or designing a custom orchestrator.

### 5. Advisor order affects per-turn observability

A major benefit of the 2.x architecture is that the loop becomes part of the advisor chain. Other advisors can be placed outside or inside `ToolCallingAdvisor` depending on execution order.

In Spring AI 2.1, `ToolCallingAdvisor.DEFAULT_ORDER` is `Ordered.HIGHEST_PRECEDENCE + 300`. An advisor with a lower order value sits outside the tool loop and only sees the result after the loop completes. An advisor with a higher order value runs inside the tool loop, allowing it to observe each individual iteration's request and response.

For example, an advisor recording events per turn can set an order of `HIGHEST_PRECEDENCE + 400`:

```java
public class ToolIterationObserver implements CallAdvisor, StreamAdvisor {

    private final Consumer<ChatClientResponse> observer;

    public ToolIterationObserver(Consumer<ChatClientResponse> observer) {
        this.observer = observer;
    }

    @Override
    public int getOrder() {
        // Higher than ToolCallingAdvisor.DEFAULT_ORDER (+300): sits inside the loop.
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {
        // Each iteration receives a request containing tool responses from previous turns.
        ChatClientResponse response = chain.nextCall(request);
        observer.accept(response);
        return response;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {
        return chain.nextStream(request).doOnNext(observer);
    }
}
```

The example above only illustrates relative advisor placement; production logging must mask sensitive data. If an advisor only needs to process the final answer, placing it outside the loop is more appropriate. When you need to persist the full history of tool calls and tool responses, choose a memory advisor and backend that support those message types.

`ToolCallingAdvisor` also provides hooks for extending behavior without rewriting the loop:

- `doInitializeLoop`: runs once before the loop, suitable for initializing per-request state or caches.
- `doBeforeCall`: runs before each turn sent to the model, useful for enriching context or adjusting available tools.
- `doAfterCall`: runs after each response, suitable for recording observations or checking continuation conditions.
- `doFinalizeLoop`: runs once when the loop ends, suitable for aggregating metrics and cleaning up state.

If you only need to observe or add logic around each turn, placing an advisor inside the loop is usually simpler than disabling the automatic mechanism and reimplementing full orchestration yourself.

### 6. Manual loop orchestration in Spring AI 2.x

2.x still supports application-managed orchestration when integrating with a custom workflow engine, pausing for approval, streaming turns over SSE/WebSocket, or enforcing stop conditions tied to external state.

When using `ChatModel` directly, there is no `ToolCallingAdvisor`, so the application must inspect responses and drive the loop. The example below demonstrates using `ToolCallingManager`:

```java
ChatModel chatModel = ...;
ToolCallingManager toolCallingManager = ToolCallingManager.builder().build();

ToolCallback[] tools = ToolCallbacks.from(new CustomerTools());
ChatOptions options = ToolCallingChatOptions.builder()
    .toolCallbacks(tools)
    .build();

Prompt prompt = new Prompt(
    "Tell me the details of customer with ID 42.", options);
ChatResponse response = chatModel.call(prompt);

while (response.hasToolCalls()) {
    ToolExecutionResult result =
        toolCallingManager.executeToolCalls(prompt, response);

    prompt = new Prompt(result.conversationHistory(), options);
    response = chatModel.call(prompt);
}
```

This snippet serves as a skeleton for the conversation-continuation branch. If a tool is configured with `returnDirect`, inspect `ToolExecutionResult.returnDirect()` and return the execution result directly according to your service or controller contract; do not construct a next prompt to send that result back to the model. You also need to add iteration limits, timeouts, error handling, state persistence, and cancellation when the workflow stops.

If you still want to use `ChatClient` while orchestrating manually, you can disable `ToolCallingAdvisor` auto-registration for a specific request:

```java
ChatClientResponse response = chatClient.prompt()
    .user(question)
    .tools(tools)
    .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
    .call()
    .chatClientResponse();
```

In this mode, tool definitions are still sent to the model, but tool calls in the response are not executed automatically. The caller must invoke `ToolCallingManager` and send the conversation history back to `ChatClient` on subsequent turns. Auto-registration can also be disabled globally for auto-configured `ChatClient` instances with the property:

```properties
spring.ai.chat.client.tool-calling.enabled=false
```

Disable it only at the scope required. If an application disables auto-registration without handling tool calls itself, the model may return tool call requests while the corresponding business logic never runs.

### 7. Migrating from 1.x to 2.x

When upgrading, review both code and configuration. Key changes directly affecting orchestration placement include:

| 1.x component | Change in 2.x | Action needed |
| --- | --- | --- |
| `ChatModel` internal loop | Removed from all implementations | If relying on the automatic loop, migrate to `ChatClient` with `ToolCallingAdvisor` |
| `internalToolExecutionEnabled(true/false)` | Removed from `ToolCallingChatOptions` and provider options | Remove this builder call; choose advisor-controlled or user-controlled execution |
| `spring.ai.<provider>.chat.internal-tool-execution-enabled` | Property removed | Remove the old property; use `ChatClient` auto-registration config if needed |
| `ToolExecutionEligibilityPredicate` | Deprecated in 2.0 and removed in 2.1; loop continuation moved to advisor checker | Move conditional logic to `ToolExecutionEligibilityChecker` on `ToolCallingAdvisor` |
| `ToolCallAdvisor` in 1.1.x | Renamed to `ToolCallingAdvisor` in 2.0 | Update imports and builders; re-check advisor ordering and auto-registration behavior |

#### Case A: applications using the default loop

If 1.x code simply calls `ChatClient` and passes `.tools(...)`, you can usually keep this high-level call style. When running on 2.x, `ChatClient` uses the auto-registered `ToolCallingAdvisor` to execute the loop. Check any previously self-registered advisor beans or configurations to avoid having two advisors both owning the tool loop.

#### Case B: applications calling `ChatModel` directly

This is the case most likely to change behavior. On 1.x, `chatModel.call(prompt)` could automatically execute tool calls. On 2.x, the exact same call returns only the response containing tool calls. If the application still expects final text content, it may receive an incomplete response or never see business execution results.

For most applications, switching to `ChatClient` is the concise option:

```java
// Spring AI 2.x: ChatClient orchestrates the tool loop via ToolCallingAdvisor.
String answer = ChatClient.create(chatModel)
    .prompt(question)
    .tools(new CustomerTools())
    .call()
    .content();
```

If calling `ChatModel` directly is intentional, add a manual loop using `ToolCallingManager` as shown earlier. The application then takes responsibility for capping iterations, preserving conversation history, and handling termination conditions.

#### Case C: previously disabled internal execution

In 1.x, code often looked like:

```java
ToolCallingChatOptions.builder()
    .toolCallbacks(tools)
    .internalToolExecutionEnabled(false)
    .build();
```

In 2.x, remove `.internalToolExecutionEnabled(false)`. If you want manual orchestration, call `ChatModel` directly, check `response.hasToolCalls()`, and use `ToolCallingManager`. If you want to keep using `ChatClient`, disable auto-registration with `AdvisorParams.toolCallingAdvisorAutoRegister(false)` on the request and drive the loop yourself.

#### Case D: previously customized execution eligibility

In 1.x, `ToolExecutionEligibilityPredicate` was attached to `ChatModel` to decide whether tools should execute. In 2.x, loop continuation policy belongs on `ToolCallingAdvisor` via `ToolExecutionEligibilityChecker`. This reflects the relocated extension point: loop continuation belongs to the component that owns the loop, no longer to individual `ChatModel` providers.

### 8. Verification checklist when upgrading

- **No automatic tool execution in `ChatModel`.** Write an integration test confirming `ChatModel.call()` returns a response with tool calls without executing callbacks automatically; then verify `ChatClient` executes properly via its advisor.
- **Only one component owns the loop.** Never configure two `ToolCallingAdvisor` instances simultaneously or combine automatic advisor execution with manual execution on the same response.
- **Advisor order matches intent.** Verify advisors that must observe every turn sit inside the tool loop; advisors needing only the final result sit outside.
- **Complete conversation history.** Every subsequent cycle must include both tool call requests and matching tool responses. When orchestrating manually, use `ToolExecutionResult.conversationHistory()` to build the next prompt.
- **Streaming handled properly.** With manual orchestration, tool calls may span multiple chunks; aggregate the response before deciding to run tools. With `ChatClient` and advisors, test both `.stream()` and subscription cancellation.
- **Loop bounds.** Enforce limits on model call rounds, tool timeouts, and result sizes. Handle cases where the model repeatedly requests tools or tools return errors.
- **Authorization remains in the application.** Moving the loop does not alter callback responsibilities for authentication, permission checks, argument validation, and auditing.
- **Check for removed configuration.** Search configs, code, and tests for `.internalToolExecutionEnabled(...)` and `spring.ai.*.internal-tool-execution-enabled` to remove or migrate them.

Spring AI 2.0 also brings major platform baseline changes: the 2.0 line targets Spring Boot 4, Spring Framework 7, and Jackson 3. When upgrading a production project, check dependency compatibility and other non-tool-calling API changes against the full upgrade guide.

### 9. Which orchestration location should you choose?

| Need | Choice in Spring AI 2.x |
| --- | --- |
| Standard chatbot or business application | Use `ChatClient` and let `ToolCallingAdvisor` auto-register |
| Need progress tracking, memory integration, or per-turn logic | Place custom advisors inside `ToolCallingAdvisor` using appropriate advisor order |
| Need to alter loop continuation conditions | Customize `ToolCallingAdvisor` or `ToolExecutionEligibilityChecker` |
| Need to pause for approval, workflow engine, or custom stop conditions | Disable auto-registration on the needed requests and orchestrate via `ToolCallingManager` |
| Building custom infrastructure or a dedicated orchestrator | Use `ChatModel` directly and own the loop in the orchestrator |

The guiding rule is to let `ChatClient` with `ToolCallingAdvisor` handle the loop whenever no special orchestration requirements exist. Switch to manual orchestration only when the application requires step-by-step control. Whether the loop lives in `ChatModel`, the advisor chain, or a workflow engine, the model still only proposes tool calls; the application remains responsible for executing them and protecting business services.

### References

- [Spring AI 1.1.8 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/1.1/api/tools.html)
- [Spring AI 2.1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 Reference — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI — Upgrading to 2.0](https://docs.spring.io/spring-ai/reference/upgrading/spring-ai-2-0.html)
- [Spring AI 2.0.0 GA — Agentic support improvements](https://spring.io/blog/2026/06/12/spring-ai-2-0-0-GA-available-now/)

The 1.x examples in this lesson are based on Spring AI 1.1.8 documentation; the 2.x advisor and migration examples are based on Spring AI 2.1.0 documentation. Always check the exact minor version your project uses, as class names, builders, and configuration properties can change across releases.
