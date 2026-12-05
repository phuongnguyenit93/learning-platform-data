# Executing with ToolCallingManager and Handling ToolExecutionResult

When orchestrating tool calling manually, the application needs to perform two tasks after each model response: instruct Spring AI to execute the tool calls, and ingest the properly structured result to decide the next step. `ToolCallingManager.executeToolCalls(...)` handles execution; `ToolExecutionResult` returns the conversation history already populated with tool results along with information indicating whether another model call is needed.

This low-level control model fits scenarios where the application must inject business logic between turns, persist conversation state in a custom way, stream progress, wait for approvals, or integrate with a workflow engine. If you do not need that level of control, `ChatClient` with `ToolCallingAdvisor` already runs the loop automatically. When choosing manual orchestration, the application assumes responsibility for maintaining the right prompt, response, tool options, and history across every round.

## Where `executeToolCalls` Fits in a Conversation Turn

`ChatModel` sends the prompt and tool definitions to the provider. The model returns a `ChatResponse`, which may contain either a final answer or tool call requests. `ChatModel.call(...)` does not automatically execute tool calls in Spring AI 2.x. The application checks `response.hasToolCalls()` and passes the `Prompt` and `ChatResponse` pair to `ToolCallingManager`.

```mermaid
sequenceDiagram
    actor U as User
    participant A as Application Orchestrator
    participant M as ChatModel
    participant T as ToolCallingManager
    participant C as ToolCallback
    U->>A: Send question
    A->>M: Prompt + ToolCallingChatOptions
    M-->>A: ChatResponse with tool call
    A->>T: executeToolCalls(prompt, response)
    T->>C: Resolve and execute callback
    C-->>T: Tool result
    T-->>A: ToolExecutionResult
    A->>A: Inspect returnDirect and conversationHistory
    alt Model needs to process result
        A->>M: New Prompt from conversationHistory
        M-->>A: Next response
    else Tool returns directly
        A->>A: Map tool result to application response
    end
    A-->>U: Return result
```

`ToolCallingManager` does not invoke the model for the next turn. It executes the callbacks requested by the model and returns a `ToolExecutionResult`. The application must decide whether to continue calling `ChatModel`, return the result directly, wait for confirmation, or stop due to an error or policy.

## Preparing `ToolCallingManager` and the Callback List

When using the Spring Boot Starter, Spring AI auto-configures `DefaultToolCallingManager`, which can be constructor-injected. If the application does not use auto-configuration, you can create the default implementation using its builder:

```java
ToolCallingManager toolCallingManager = ToolCallingManager.builder()
        .build();
```

Define the callbacks and `ToolCallingChatOptions` before calling the model:

```java
ToolCallback[] callbacks = ToolCallbacks.from(new OrderTools(orderService));

ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(callbacks)
        .toolContext(Map.of("tenantId", authenticatedTenantId))
        .build();

Prompt prompt = new Prompt(
        "Check the status of order ORD-2048",
        options);
```

`ToolCallbacks.from(...)` converts an object with `@Tool` methods into callbacks. You can substitute registered `ToolCallback` instances or callbacks built via `MethodToolCallback`/`FunctionToolCallback`. The callback list in options determines which tools are advertised to the model and eligible to execute in this request.

When using `ChatModel` directly, tool callbacks in request-level options override the model's default tool list if both are configured. If you want both default tools and additional tools, explicitly combine them in the runtime list. For high-privilege tools or destructive operations, add callbacks only on the requests that need them rather than exposing them globally.

## Executing a Response Containing Tool Calls

After calling the model, check `hasToolCalls()` before invoking the manager:

```java
ChatResponse response = chatModel.call(prompt);

if (response.hasToolCalls()) {
    ToolExecutionResult result =
            toolCallingManager.executeToolCalls(prompt, response);

    // Process result before deciding whether to call the model again.
}
else {
    String finalAnswer = response.getResult().getOutput().getText();
}
```

`executeToolCalls(prompt, response)` must receive the exact prompt that produced that response. The prompt holds the request's tool options, callbacks, and context. Never pass a different prompt missing callbacks or context to execute an older response. The manager reads the tool calls in the assistant message, resolves callbacks by name, passes arguments to the callbacks, collects results, and constructs the corresponding tool responses.

If the response contains multiple tool calls, the manager executes those calls and collects their results into the history. The application must ensure every callback is safe when invoked within the same batch. Never infer business dependencies from completion order; if operation B depends on the outcome of operation A, design the tools/flow so step B is only requested after A completes.

## Reading `ToolExecutionResult`

`ToolExecutionResult` exposes two main pieces of information:

```java
public interface ToolExecutionResult {
    List<Message> conversationHistory();
    boolean returnDirect();
}
```

| Member | Meaning | Usage |
|---|---|---|
| `conversationHistory()` | History containing prior messages, the assistant message with tool calls, and corresponding tool responses | Use as messages for the next model call or persist to conversation storage |
| `returnDirect()` | Indicates whether this turn's tool result can be returned straight to the caller or must be sent back to the model | If `true`, stop the loop and convert the tool result into the application's response |

`conversationHistory()` does not contain just the result text. It preserves the protocol structure required for the model to know which tool calls were requested and which results answer each call. Tool responses must stay correlated with the original tool call IDs. Therefore, when continuing the conversation, use this full history rather than appending results as a new plain text message.

## Continuing Model Calls with Conversation History

The typical case is that the tool result needs to be read, combined, or interpreted by the model. When `returnDirect()` is `false`, build a new prompt from the returned history while retaining the request options:

```java
ToolExecutionResult result =
        toolCallingManager.executeToolCalls(prompt, response);

if (!result.returnDirect()) {
    prompt = new Prompt(result.conversationHistory(), options);
    response = chatModel.call(prompt);
}
```

The new prompt must continue the same conversation and the same permitted tool set. If you omit `options`, the model may not receive tool definitions on the next round, or the manager may lack the callbacks/context needed for subsequent requests. If each round needs a different tool set by policy, construct the new options intentionally and ensure they still match permitted callbacks.

For example, the user asks: “Check order ORD-2048 and tell me whether it is eligible for an address change.” The model may call `lookupOrder`. The manager executes it and places the order status into `conversationHistory()`. The application calls the model again with that history; the model can answer immediately or request `checkAddressChangeEligibility` in the next round. Results from the prior step remain in the right positions so the model understands the context.

## Handling `returnDirect()` and Returning Results to the Caller

Some tools return data that is already the final output, such as a retrieved document snippet, an approved report, or a DTO the endpoint wants to return verbatim. In that case, declare the tool with `returnDirect = true`. After execution, check `result.returnDirect()` and skip further model calls.

```java
@Tool(
        description = "Retrieve an order summary already confirmed by the system",
        returnDirect = true)
public OrderSummary getConfirmedOrder(String orderId) {
    return orderService.getConfirmedSummary(orderId);
}
```

In a direct-return case, `ToolExecutionResult` still includes `conversationHistory()` containing the tool response. You can use the `ToolExecutionResult.buildGenerations(result)` helper to convert tool results into `Generation` instances suitable for application responses or provider adapters.

```java
if (result.returnDirect()) {
    List<Generation> generations = ToolExecutionResult.buildGenerations(result);
    return new DirectToolOutcome(generations);
}
```

`DirectToolOutcome` is an application-defined response DTO. The application can translate those generations into an HTTP response, event, or workflow outcome. There is no need to ask the model to rephrase the data when the tool contract defines its output as final.

If the model invokes multiple tools in the same turn, `returnDirect()` is `true` only when every invoked tool has `returnDirect = true`. If even one callback lacks this flag, the manager requires the application to send the batch results back to the model for synthesis. A rejected tool in a confirmation flow also sends results back to the model so the model can respond to the rejection decision.

## A Complete Orchestrator for a Blocking Flow

The example below returns an application result type distinguishing a model-generated answer from a directly returned tool result:

```java
public record ManualTurnResult(
        String answer,
        List<Generation> directGenerations,
        boolean returnedDirect) {
}
```

```java
public class OrderAssistant {

    private final ChatModel chatModel;
    private final ToolCallingManager toolCallingManager;
    private final ToolCallback[] callbacks;

    public OrderAssistant(
            ChatModel chatModel,
            ToolCallingManager toolCallingManager,
            OrderTools orderTools) {
        this.chatModel = chatModel;
        this.toolCallingManager = toolCallingManager;
        this.callbacks = ToolCallbacks.from(orderTools);
    }

    public ManualTurnResult ask(String question) {
        ToolCallingChatOptions options = ToolCallingChatOptions.builder()
                .toolCallbacks(callbacks)
                .build();

        Prompt prompt = new Prompt(question, options);
        ChatResponse response = chatModel.call(prompt);

        while (response.hasToolCalls()) {
            ToolExecutionResult result =
                    toolCallingManager.executeToolCalls(prompt, response);

            if (result.returnDirect()) {
                return new ManualTurnResult(
                        null,
                        ToolExecutionResult.buildGenerations(result),
                        true);
            }

            prompt = new Prompt(result.conversationHistory(), options);
            response = chatModel.call(prompt);
        }

        return new ManualTurnResult(
                response.getResult().getOutput().getText(),
                List.of(),
                false);
    }
}
```

This snippet focuses on the blocking loop and consuming results. In a production application, add per-request context, an overall deadline, round/model call limits, cancellation handling, and exception mapping. Never store `callbacks` holding per-request mutable user state in a singleton; user context should be passed in options/tool context per request.

## Using `ChatClient` While Handling Results Manually

If you still want `ChatClient`'s advisor chain while making decisions after every round, disable `ToolCallingAdvisor` auto-registration for that request. `ChatClient` then returns a `ChatClientResponse` wrapping the raw response; the application invokes the manager and sends the updated history on the next request.

```java
ChatClientResponse response = chatClient.prompt()
        .user(question)
        .options(options)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatClientResponse();

Prompt prompt = new Prompt(List.of(new UserMessage(question)), options);

while (response.chatResponse() != null
        && response.chatResponse().hasToolCalls()) {

    ToolExecutionResult result = toolCallingManager.executeToolCalls(
            prompt, response.chatResponse());

    if (result.returnDirect()) {
        return DirectToolOutcome.from(result);
    }

    prompt = new Prompt(result.conversationHistory(), options);
    response = chatClient.prompt()
            .messages(result.conversationHistory())
            .options(options)
            .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
            .call()
            .chatClientResponse();
}

return ModelAnswer.from(response.chatResponse());
```

Auto-registration must stay disabled on every subsequent request; if forgotten, `ToolCallingAdvisor` can run an inner loop automatically while the application's orchestrator runs an outer loop. That creates two layers of execution that are hard to observe and can cause tool calls to be processed unexpectedly. Under manual orchestration, the application also assumes responsibility for history, observability, and loop termination.

## Saving and Restoring Conversations Properly

`conversationHistory()` is the full history the manager uses to continue the current turn. When the application persists conversations itself, store messages in their exact order and roles:

1. Required system/developer instructions for the session.
2. The user message for the current turn.
3. The assistant message containing tool calls.
4. The tool response message corresponding to each tool call.
5. Any subsequent model/tool turns if present.
6. The final assistant message when the model finishes.

Do not save only the final text while discarding assistant tool calls and tool responses if you need to accurately resume an in-flight turn or continue after a service restart. Providers may require tool call and tool result messages to match.

When persisting history to a database, avoid repeatedly appending the entire `conversationHistory()` after every round if your store appends incremental messages. `conversationHistory()` typically includes all prior messages; re-appending the whole list after each iteration duplicates user/assistant/tool messages. Two common approaches are:

- Persist a new snapshot of the entire history and replace the old snapshot atomically.
- Diff the new history against what is already stored and append only new messages in order.

For concurrent requests on the same conversation ID, use locking/versioning or optimistic concurrency so two orchestration loops do not overwrite each other's history. A request should only resume from a snapshot it acquired and verified as still valid.

## Handling Results in Streaming Mode

With `ChatModel.stream(prompt)`, each chunk is only part of the response. A tool call may be emitted across multiple name and JSON argument fragments. Never invoke the manager from an individual chunk. First aggregate all chunks of the current round into a complete `ChatResponse` using `ChatClientMessageAggregator` or the corresponding aggregator for your version; only then check `hasToolCalls()` and call `executeToolCalls(...)`.

A manual streaming flow can be structured like this:

```java
while (true) {
    AtomicReference<ChatResponse> aggregated = new AtomicReference<>();

    new ChatClientMessageAggregator().aggregate(
            chatModel.stream(prompt).doOnNext(this::forwardChunkToClient),
            aggregated::set)
        .blockLast();

    ChatResponse response = aggregated.get();
    if (response == null || !response.hasToolCalls()) {
        break;
    }

    ToolExecutionResult result =
            toolCallingManager.executeToolCalls(prompt, response);

    if (result.returnDirect()) {
        handleDirectResult(result);
        break;
    }

    prompt = new Prompt(result.conversationHistory(), options);
}
```

This illustrates each streaming round; `forwardChunkToClient` and `handleDirectResult` are application handlers. If running on a Reactor event loop, never call `.blockLast()` directly on that event-loop thread. Run blocking orchestration on an appropriate scheduler or build a non-blocking reactive chain. Either way, each round must wait for a complete response before executing tool calls.

## Confirming Before Calling Impactful Tools

Spring AI 2.1.0 supports marking tools that require confirmation via `requiresConfirmation = true` or `ToolMetadata`. When `ToolCallingManager` receives a response with at least one tool call requiring confirmation, it throws `ToolCallConfirmationRequiredException` without executing any tool call in that batch.

The application must retain the submitted `Prompt` and pending `ChatResponse`, present the tool calls to the user, and collect a `ToolCallDecision` for each call. Once the user decides, invoke the `executeToolCalls(prompt, reply, decisions)` overload; only approved tools execute, while rejected tools receive a rejection message as their tool result. Then use `conversationHistory()` to continue calling the model.

Key principles:

- Persist the paused reply in a server-side store that clients cannot tamper with. Never accept a `ChatResponse` back from a client payload, as a client could alter tool names or arguments.
- Decisions must cover every tool call in the reply, including tools not required by policy to be confirmed.
- Authenticate the decision maker and verify they are authorized to approve the action.
- Mark the pause as resolved or enforce idempotency so the same decision cannot execute the tool twice.
- If the user rejects, the rejection message is sent back to the model as a tool result; do not include secrets or unsafe data in rejection messages.

Confirmation does not replace service-layer authorization. Even after user approval, the service must still verify permissions and data state immediately prior to execution.

## Handling Cases Where the Manager Does Not Return ToolExecutionResult

`executeToolCalls(...)` returns `ToolExecutionResult` only when execution completes according to contract. Certain cases throw an exception instead of returning normally:

| Scenario | Symptom | How to Handle |
|---|---|---|
| Callback not found | Tool name is absent from permitted callbacks and the resolver finds no fallback | Check tool definitions, callback names, and callbacks attached to the prompt; never fall back to invoking a similarly named tool |
| Tool execution failure | `ToolExecutionException` is passed to `ToolExecutionExceptionProcessor` | Depending on policy, the processor can produce a tool error response or propagate the error to the caller |
| Tool call limit exceeded | `ToolCallLimitExceededException` when configured with `THROW` | Stop the turn, log the limit, and return a controlled state; optionally configure `RETURN_ERROR_RESPONSE` so the model receives the error as a tool result |
| Confirmation required | `ToolCallConfirmationRequiredException` | Persist prompt/reply, await decision, and resume via the overload taking `ToolCallDecisions` |
| Provider/network error | `ChatModel.call(...)` fails before or after the tool step | Handle retry/timeout at the integration layer; never assume a tool did not run if an error occurs after a side effect |
| Result serialization failure | Callback fails to convert its result to a string | Fix the DTO/converter and never return fabricated success data |

For write operations, a timeout does not prove the service failed to perform the side effect. If retrying is necessary, use an idempotency key or query transaction state before reissuing the command. Never let the model decide to retry indefinitely.

## Loop Limits and Execution Boundaries

A manual loop needs explicit bounds because the application itself manages model call counts and tool executions. Use `DefaultToolCallingManager`'s built-in limits alongside application-level budgets:

- Maximum calls per tool and total tool calls per turn.
- Maximum model calls and overall request deadline.
- Individual timeouts for each callback/downstream service.
- Token/cost budgets, record counts, and tool result size limits.
- Cancellation support when the user aborts the request or the workflow stops.

In Spring AI 2.1.0, `DefaultToolCallingManager` defaults to 40 calls per tool and 150 total tool calls per turn. You can customize these via builder or properties. When calling the manager directly, the application must handle `ToolCallLimitExceededException`; there is no outer `ToolCallingAdvisor` to automatically turn every limit error into a final response.

The callback list in the prompt defines the boundary of tools exposed for that turn. Do not enable a global resolution fallback unless the resolver is strictly controlled. Tool callbacks must still validate arguments and permissions in the service layer; `ToolCallingManager` orchestrates invocation but does not replace authorization.

## Testing ToolExecutionResult Handling

A thorough test suite should verify both the manager's output and how the orchestrator consumes it:

| Test Case | What to Verify |
|---|---|
| Model answers immediately | `executeToolCalls` is not called; final assistant content is returned |
| Single tool call succeeds | Manager calls the right callback; history contains assistant tool call and tool response |
| Multiple tool calls | Each tool response matches its tool call ID and history ordering is preserved |
| `returnDirect = false` | Orchestrator builds the next prompt from `conversationHistory()` and calls the model again |
| All tools `returnDirect = true` | Orchestrator stops model round-trips and returns generations/tool results to the caller |
| Mixed direct and non-direct batch | `returnDirect()` is false; results return to the model |
| Per-request context | Callback receives the right `ToolContext` and tenant/user for the current request |
| Tool failure | Exception processor applies the configured policy; no stack traces or secrets leaked |
| Unknown tool | Wrong callback is never called; application logs tool configuration/list mismatch |
| Limit exceeded | Manager stops under `THROW` or returns an error response per config |
| Confirmation | No tool in the batch runs before a decision; resume uses the server-stored reply |
| Conversation persistence | Full history is not duplicated when updating snapshots across rounds |
| Streaming | Manager is called only after the aggregator produces a complete response |

Mock `ChatModel` to simulate a deterministic sequence of responses: the first returns a tool call, the second returns another tool call, and the last returns text. Verify that the prompt on each call includes the prior assistant tool calls and tool responses. For the manager, use mock callbacks with counters to verify execution counts, outputs, and `returnDirect`.

## Implementation Checklist

1. Pass the exact `Prompt` that produced the `ChatResponse` when calling the manager.
2. Provide `ToolCallingChatOptions` containing the request's callbacks, context, and options.
3. Call `executeToolCalls(...)` only when `response.hasToolCalls()` is true.
4. Read `ToolExecutionResult.conversationHistory()` and preserve tool call/result messages intact.
5. Check `returnDirect()` before calling the model again.
6. When continuing, construct a new `Prompt` from history while retaining required options.
7. When persisting conversations, avoid re-appending messages already present in the full history.
8. Handle unknown tools, tool exceptions, limits, and confirmations explicitly.
9. Bound round counts, timeouts, token/cost budgets, and concurrency.
10. Enforce permissions in the service layer; never treat a model's tool request as user authorization.
11. For streaming, aggregate each round's response before checking for tool calls.
12. Test direct model answers, continuing tool results, and `returnDirect` branches.

## Conclusion

`ToolCallingManager.executeToolCalls(prompt, response)` executes the tool calls requested by the model and returns a `ToolExecutionResult`. The application reads `conversationHistory()` to continue the conversation protocol properly and inspects `returnDirect()` to decide whether to call the model again or return the tool result to the caller. Under manual orchestration, preserve each round's prompt/response, options, and context, store history without duplication, handle errors/confirmation/limits explicitly, and enforce execution permissions inside business services. This forms the foundation for an observable, controllable, and testable tool-calling loop.

## References

- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html) — manual blocking/streaming loops, `ToolCallingManager`, `ToolExecutionResult`, `returnDirect`, and `ToolContext`.
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html) — tool-calling architecture, callbacks, `ChatClient`, `ToolCallingAdvisor`, and user-controlled execution.
- [Spring AI 2.1.0 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html) — pausing, deciding, and resuming tool calls via `ToolCallDecisions`.
- [Spring AI 2.1.x — ToolCallingManager API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallingManager.html) — method signatures for tool call execution.
- [Spring AI 2.1.x — ToolExecutionResult API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolExecutionResult.html) — conversation history, `returnDirect()`, and `buildGenerations(...)`.
