# ToolCallingAdvisor and the Loop Architecture in Spring AI 2.x

Spring AI 2.x moves the tool-calling loop into the `ChatClient` advisor chain. When an application provides tools and calls `.call()` or `.stream()`, `ToolCallingAdvisor` orchestrates sending tool definitions to the model, receiving tool calls, delegating callback execution to `ToolCallingManager`, adding the results back to the conversation history, and calling the model again until a final answer is produced.

This architecture cleanly separates three responsibilities. The model decides whether a tool is needed and generates arguments. `ToolCallingAdvisor` manages the loop and its position in the advisor chain. `ToolCallingManager` resolves and executes `ToolCallback` instances. The application still owns execution authority, validation, authorization, resource limits, and business rules.

In Spring AI 1.x, the tool-execution loop was managed inside each `ChatModel`. Starting with Spring AI 2.0, the loop became a composable component within the `ChatClient` advisor chain. As a result, advisors for memory, observability, retries, and custom logic can run either outside or inside the loop depending on their order. This lesson focuses on that architecture and the stable APIs of Spring AI 2.1.0.

After this lesson, you will be able to:

- Describe the automatic loop from `ChatClient` to the model, callbacks, and final answer.
- Explain the roles of `ToolCallingAdvisor`, `ToolCallingManager`, and `ToolCallback`.
- Understand recursive advisors and how advisor order affects each iteration.
- Choose how to store conversation history when tool calls span multiple iterations.
- Use `ToolCallingAdvisor` hooks to observe or extend the loop.
- Disable auto-registration when you truly need to control the loop yourself.
- Configure limits, operation confirmation, error handling, and safe testing.

## 1. Overall Architecture

In standard usage, the application creates a `ChatClient`, registers tools on the prompt, and calls `.call()` or `.stream()`. `DefaultChatClient` automatically registers a `ToolCallingAdvisor` in the advisor chain to manage the tool-calling loop.

```mermaid
flowchart TD
    U[User] --> P[ChatClient Prompt]
    P --> A[Advisor chain]
    A --> T[ToolCallingAdvisor]
    T --> M[Language model]
    M --> R{Response has tool call?}
    R -->|No| F[Final answer]
    R -->|Yes| C[ToolCallingManager]
    C --> L[Resolve name and select ToolCallback]
    L --> X[Validate / execute callback]
    X --> S[Business service]
    S --> O[Tool result]
    O --> H[Update conversation history]
    H --> T
    F --> Z[Caller]
```

The components collaborate as follows:

| Component | Responsibility |
|---|---|
| `ChatClient` | Builds the prompt, accepts tools, and runs the advisor chain |
| `ToolCallingAdvisor` | Controls model invocation iterations and decides when to continue or stop |
| `ToolCallingManager` | Executes tool calls, locates callbacks, handles context, confirmation, and limits |
| `ToolCallback` | Provides the tool definition and execution code |
| Business service | Validates data, permissions, state, and performs the actual operation |
| Other advisors | Add memory, logging, metrics, retries, or custom logic |

The model is never granted permission to call databases or internal APIs directly. It only returns structured requests. The application decides which callbacks are provided and whether a given callback is allowed to run.

## 2. How Does the Automatic Loop Work?

Suppose a user asks: "Check the weather in Hanoi and tell me whether I should bring an umbrella?". The application provides `WeatherTools` to the prompt. The model can request `get_weather`, receive the result, and then generate the final answer.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as ChatClient
    participant A as ToolCallingAdvisor
    participant M as Model
    participant TM as ToolCallingManager
    participant CB as Weather ToolCallback
    participant S as WeatherService

    U->>C: Ask about Hanoi weather
    C->>A: Prompt + tool list
    A->>M: Send initial request
    M-->>A: ToolCall(get_weather, city=Hanoi)
    A->>TM: executeToolCalls(...)
    TM->>CB: Find callback and invoke with arguments
    CB->>S: getCurrentWeather("Hanoi")
    S-->>CB: WeatherReport
    CB-->>TM: Tool result
    TM-->>A: ToolExecutionResult
    A->>A: Add tool call and tool response to history
    A->>M: Send updated history
    M-->>A: Answer without tool calls
    A-->>C: Final ChatClientResponse
    C-->>U: Display answer
```

The loop consists of four phases:

1. **Send request.** The advisor sends the prompt along with the definitions of registered tools to the model.
2. **Inspect response.** If the response contains no tool calls, the advisor finishes and returns the result. If it contains tool calls, the advisor forwards them to `ToolCallingManager`.
3. **Execute and update history.** The manager finds the matching callback, executes it, and produces a tool response. The advisor appends the necessary messages to the conversation history.
4. **Call the model again.** The advisor sends the updated history to the model. Steps 2–4 repeat until the model responds without requesting tools, or the loop stops due to metadata/policy.

Because the loop is managed within a single `ChatClient` call, the caller typically receives only the final answer. Intermediate tool calls and tool responses are managed by the advisor during processing.

## 3. Getting Started with `ChatClient`

With the default configuration, there is no need to create `ToolCallingAdvisor` manually. `DefaultChatClient` automatically adds the required advisor when handling tool calling.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Component;

@Component
public class WeatherAssistant {

    private final ChatClient chatClient;
    private final WeatherTools weatherTools;

    public WeatherAssistant(
            ChatClient.Builder chatClientBuilder,
            WeatherTools weatherTools) {
        this.chatClient = chatClientBuilder.build();
        this.weatherTools = weatherTools;
    }

    public String answer(String question) {
        return chatClient.prompt()
            .user(question)
            .tools(weatherTools)
            .call()
            .content();
    }
}
```

`WeatherTools` is an object with one or more `@Tool` methods. Spring AI converts those definitions into `ToolCallback` instances and supplies them to the advisor. If callbacks are already built, you can pass them via `.tools(callback)`; both forms go through the same loop.

For a shared client, `.tools(...)` on a prompt provides additional tools only for that request. Default tools configured at the builder level will be present in every prompt of the client by default. Do not register sensitive or destructive tools as defaults if only certain requests are allowed to use them.

## 4. `ToolCallingAdvisor` Is a Recursive Advisor

`ToolCallingAdvisor` implements `CallAdvisor`, `StreamAdvisor`, and the marker interface `ToolAdvisor`. It is a recursive advisor: after processing one iteration, it can invoke the portion of the advisor chain that sits after it again to execute the next iteration.

In the advisor chain, `CallAdvisorChain.copy(this)` creates a sub-chain containing only the advisors positioned after the current advisor. Therefore:

- Advisors positioned before `ToolCallingAdvisor` typically run once before the loop starts.
- Advisors positioned after `ToolCallingAdvisor` are executed again on each model invocation iteration.
- `ToolCallingAdvisor` does not re-invoke advisors positioned before it when recursing.

This allows an observability advisor to see each tool-call iteration, while an advisor that prepares context or loads history can run once outside the loop.

`ToolCallingAdvisor` uses `ToolExecutionEligibilityChecker` to determine whether a response requires tool execution and another iteration. By default, the checker checks `chatResponse != null && chatResponse.hasToolCalls()`. If a provider has specific finish-reason rules, you can configure a stricter checker.

## 5. Advisor Order Determines Each Iteration's Scope

Advisor order does not only determine request processing order. With recursive advisors, it also determines which advisors run on each iteration.

`ToolCallingAdvisor.DEFAULT_ORDER` is:

```java
Ordered.HIGHEST_PRECEDENCE + 300
```

An advisor with an order lower than 300 sits outside the tool-calling loop; an advisor with an order higher than 300 sits inside and can observe each iteration. For example:

| Advisor | Illustrative Order | Position |
|---|---:|---|
| Legacy default memory advisor | `HIGHEST_PRECEDENCE + 200` | Outside the loop |
| `ToolCallingAdvisor` | `HIGHEST_PRECEDENCE + 300` | Controls the loop |
| Custom audit/metrics advisor | `HIGHEST_PRECEDENCE + 400` | Inside the loop |

If you need to record every time the model requests a tool or every tool response result, place the observability advisor inside the loop. If you only need to record the initial input question and the final answer, place the advisor outside.

You should not add multiple `ToolCallingAdvisor` instances to the same chain. `ToolAdvisor` is a marker interface so `DefaultChatClient` ensures there is at most one tool advisor in the chain. When an application provides a custom advisor implementing `ToolAdvisor`, the default advisor is replaced. If two custom tool advisors are registered at the same time, the chain throws an error to prevent executing tools twice.

## 6. Conversation History Inside and Outside the Loop

The model needs to receive the history of tool calls and tool responses from previous iterations to know what the application did and what the results were. By default, `ToolCallingAdvisor` maintains conversation history internally within the loop. Each subsequent model call receives the full user message, assistant tool calls, and tool responses from prior iterations.

With the legacy `MessageChatMemoryAdvisor`, its default order is lower than `ToolCallingAdvisor`, so memory sits outside the loop. It loads history before the loop and only saves the user/final assistant exchange after the loop finishes. It does not see intermediate tool calls and tool responses.

If you want memory to store the transcript of every iteration as well, you must place the memory advisor inside the loop. For example, with the legacy memory API:

```java
var memoryAdvisor = MessageChatMemoryAdvisor.builder(chatMemory)
    .order(BaseAdvisor.HIGHEST_PRECEDENCE + 400)
    .build();

var chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(memoryAdvisor)
    .build();
```

When the memory advisor sits inside, do not let both memory and `ToolCallingAdvisor` record duplicate history. If you build `ToolCallingAdvisor` manually, call `.disableInternalConversationHistory()` so memory manages per-iteration history. With an auto-registered advisor, `DefaultChatClient` detects a memory advisor inside the loop and disables internal history automatically.

Starting in Spring AI 2.1.0, `ChatMemory` and `MessageChatMemoryAdvisor` are deprecated in favor of Session Memory. The Session Memory advisor is placed inside the tool-calling loop by default and supports storing transcripts as events. When using a memory repository inside the loop, ensure the repository can serialize both assistant tool call requests and `ToolResponseMessage`, not just plain user/assistant text.

## 7. Streaming and Partial Tool Calls

`ToolCallingAdvisor` supports both `.call()` and `.stream()`. With streaming, some models/providers emit pieces of tool-call arguments across multiple chunks. These pieces are deltas, not complete tool calls, and are often not yet valid JSON.

Spring AI represents deltas using `ToolCallPart` with a partial state. `AssistantMessage.getToolCalls()` and `hasToolCalls()` ignore partial parts. `ToolCallingManager` only executes complete tool calls when the model finishes its response. Therefore, the application must not manually parse or execute a streamed arguments fragment.

If the UI needs to display progress, you can read `.stream().chatResponse()` and check `MessagePart`/`StreamingParts.isPartial(part)` to show the tool name and incoming argument fragments. Once a complete tool call arrives, the advisor executes it in the loop as usual. `.stream().content()` only emits text content; argument deltas are not text, so they do not appear in the content stream.

Example illustrating delta observation:

```java
chatClient.prompt()
    .user("Check the weather in Amsterdam and Paris")
    .tools(weatherTools)
    .stream()
    .chatResponse()
    .subscribe(response -> response.getResults().forEach(generation -> {
        for (MessagePart part : generation.getOutput().getParts()) {
            if (part instanceof ToolCallPart toolCallPart
                    && StreamingParts.isPartial(part)) {
                var delta = toolCallPart.toolCall();
                ui.showToolProgress(
                    delta.id(), delta.name(), delta.arguments()
                );
            }
        }
    }));
```

This is purely a progress display stream. Execution is still handled by the advisor and manager after the complete tool call is received.

## 8. Explicitly Configuring `ToolCallingAdvisor`

Most applications rely on auto-registration. Create the advisor directly only when you need a custom manager, a custom checker, a different order, or a custom subclass.

```java
ToolCallingAdvisor toolCallingAdvisor = ToolCallingAdvisor.builder()
    .toolCallingManager(toolCallingManager)
    .advisorOrder(BaseAdvisor.HIGHEST_PRECEDENCE + 300)
    .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(toolCallingAdvisor)
    .defaultTools(weatherTools)
    .build();
```

Key configuration options:

| Builder option | Meaning |
|---|---|
| `toolCallingManager(...)` | Manager that executes tool calls |
| `toolExecutionEligibilityChecker(...)` | Determines whether a response triggers the next tool iteration |
| `advisorOrder(...)` | Places the advisor outside or inside other advisors |
| `conversationHistoryEnabled(true)` | The advisor maintains full history across iterations internally; this is the default |
| `disableInternalConversationHistory()` | Passes only the latest messages to the chain; used when inner memory manages history |

Example of a custom checker when a provider requires the finish reason to be `tool_calls`:

```java
ToolExecutionEligibilityChecker checker = response ->
    response != null
        && response.hasToolCalls()
        && "tool_calls".equals(response.getMetadata().getFinishReason());

ToolCallingAdvisor advisor = ToolCallingAdvisor.builder()
    .toolExecutionEligibilityChecker(checker)
    .build();
```

Add a finish-reason condition only when the provider actually requires it. If the checker is too strict and does not match actual responses, valid tool calls may never be executed.

## 9. Hooks for Extending the Loop

`ToolCallingAdvisor` provides protected hooks for both call and stream paths. A custom subclass can add auditing, metrics, context, or request adjustments without rewriting the entire loop.

| Hook | Execution timing | Common purpose |
|---|---|---|
| `doInitializeLoop` | Once before the first iteration | Prepare per-session state, indexes, or caches |
| `doBeforeCall` | Before each model call | Add/remove tools, update options or context |
| `doAfterCall` | After each model response | Record tool intent, metrics, or inspect results |
| `doGetNextInstructionsForToolCall` | After callbacks run | Select messages to send for the next iteration |
| `doFinalizeLoop` | Once after completion | Aggregate metrics, clean up state, or transform the final response |

Each hook on the call path has a corresponding hook on the stream path, such as `doBeforeStream`, `doAfterStream`, and `doFinalizeLoopStream`. If a custom advisor supports both modes, it should implement both hook families for consistent behavior.

Conceptual example: recording the tool names requested by the model after each iteration in a `ToolCallingAdvisor` subclass.

```java
@Override
protected ChatClientResponse doAfterCall(
        ChatClientResponse response,
        CallAdvisorChain chain) {

    if (response.chatResponse() != null
            && response.chatResponse().hasToolCalls()) {
        var toolCalls = response.chatResponse()
            .getResult().getOutput().getToolCalls();

        toolCalls.forEach(call ->
            auditService.recordRequestedTool(call.name(), call.arguments())
        );
    }

    return response;
}
```

This shows the illustrative hook body inside a subclass; a real class needs its own constructor and builder to receive dependencies, and should also override the corresponding stream hook if streaming is supported. When building a custom builder for use with auto-configuration, properly implement the `newCopy()` and `copy()` mechanism that `DefaultChatClient` uses per prompt.

A custom `ToolAdvisor` can be integrated automatically by providing a `ToolCallingAdvisor.Builder<?>` bean in an auto-configuration that runs before `ChatClientAutoConfiguration`. This approach fits when you want to replace the default advisor at the application or library level. For simple logic that only needs to observe each iteration, a regular advisor placed inside the loop may suffice and is less complex than subclassing `ToolCallingAdvisor`.

## 10. Observing Each Iteration Without Writing the Loop Yourself

If your goal is to push progress over SSE/WebSocket, record audits, or measure the duration of each iteration, you do not necessarily have to disable the automatic advisor. You can place an observing advisor inside `ToolCallingAdvisor` using an order greater than 300:

```java
public class ToolCallObservingAdvisor implements CallAdvisor, StreamAdvisor {

    private final Consumer<ChatClientResponse> observer;

    public ToolCallObservingAdvisor(Consumer<ChatClientResponse> observer) {
        this.observer = observer;
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {
        ChatClientResponse response = chain.nextCall(request);
        observer.accept(response);
        return response;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {
        return chain.nextStream(request).doOnNext(observer);
    }
}
```

Register the observing advisor with `ChatClient`:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(new ToolCallObservingAdvisor(this::publishProgress))
    .build();
```

Because the observing advisor sits inside the loop, it is invoked on every iteration. The outer caller still receives the final result through `ToolCallingAdvisor`'s flow; the observing advisor can emit intermediate events to a side channel. When logging arguments or results for auditing, mask sensitive data and restrict log access.

## 11. When Do You Need to Control the Loop Yourself?

The automatic loop covers most needs. Disable auto-registration only when the application needs to control each iteration, for example:

- Waiting on an external approval system before executing.
- Streaming per-iteration progress and deciding programmatically when to continue.
- Receiving a stop signal from another channel.
- Enforcing business conditions between two model calls that advisor hooks cannot express.

Disable the advisor for a single prompt:

```java
ChatClientResponse response = chatClient.prompt()
    .user(question)
    .tools(weatherTools)
    .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
    .call()
    .chatClientResponse();
```

Or disable auto-registration globally for the auto-configured `ChatClient`:

```properties
spring.ai.chat.client.tool-calling.enabled=false
```

Once disabled, tool definitions can still be sent to the model, but tool calls in the response are not executed automatically. The application must check `ChatResponse.hasToolCalls()`, call `ToolCallingManager.executeToolCalls(...)`, pass the new history into the next prompt, and loop until no tool calls remain.

Skeleton example of a blocking loop:

```java
ToolCallingManager manager = ToolCallingManager.builder().build();
ToolCallback[] tools = ToolCallbacks.from(weatherTools);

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
        prompt, response.chatResponse()
    );

    prompt = new Prompt(result.conversationHistory(), options);

    response = chatClient.prompt()
        .messages(result.conversationHistory())
        .tools(tools)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatClientResponse();
}
```

This is a skeleton pattern illustrating orchestration responsibilities; the application must add final response handling, error handling, iteration limits, history persistence, and context propagation per its actual API. For streaming, you need to aggregate chunks to detect complete tool calls while optionally forwarding raw chunks over SSE. Controlling the loop manually also means the application must handle advisors, observations, memory, and stopping rules that the framework otherwise provides automatically.

In a real loop, check `result.returnDirect()` right after `executeToolCalls`. If `true`, convert the tool result into generations returned to the caller using `ToolExecutionResult.buildGenerations(result)` and stop; do not send that result back to the model. When using `ToolCallingAdvisor`, the advisor handles this branch automatically.

## 12. `returnDirect`: Finishing Immediately After Tool Results

By default, callback results are sent back to the model so it can interpret them and continue. When a tool's metadata sets `returnDirect = true`, `ToolCallingAdvisor` ends the loop and returns the tool result directly to the caller without sending it back to the model.

This fits when the tool's output is already the final answer or a stably formatted payload. If the model needs to synthesize multiple sources or explain the result, leave `returnDirect = false`.

If an iteration contains multiple tool calls, `returnDirect` applies only when every tool in the batch has `returnDirect = true`. If at least one tool does not enable this flag, the results are sent back to the model and the loop continues.

`returnDirect` only controls result routing. It does not replace validation, authorization, operation confirmation, or data checks before display.

## 13. Confirming Operations Before Execution

For operations with side effects such as placing a booking, canceling an order, or submitting a transaction, the model should not decide to execute immediately on its own. Starting in Spring AI 2.1.0, `ToolCallingManager` supports `ToolCallConfirmationPolicy` to pause the loop when user approval is needed.

You can mark a tool with `requiresConfirmation`:

```java
class BookingTools {

    @Tool(description = "Book a flight", requiresConfirmation = true)
    String bookFlight(String flightNumber) {
        return bookingService.book(flightNumber);
    }

    @Tool(description = "Look up flight status")
    String flightStatus(String flightNumber) {
        return bookingService.status(flightNumber);
    }
}
```

If a response contains a tool call requiring confirmation, the manager throws `ToolCallConfirmationRequiredException`; the advisor stops and returns a response containing the pending calls awaiting a decision. The application displays the details to an authorized approver, records allow/deny, and then calls `ToolCallingManager.executeToolCalls(prompt, reply, decisions)` using the server-side stored response. It then sends the tool results back to the model to continue the conversation.

The framework does not authenticate the approver or prevent replays on its own. The application must verify the approver's permissions, store the paused response where the client cannot tamper with it, mark decisions as consumed, and make resuming idempotent. Never accept a raw `ChatResponse` from the client and execute it, because the client could alter tool names and arguments.

## 14. Call Limits and Error Handling

The loop needs limits to prevent the model from requesting tools endlessly, burning tokens, or creating uncontrolled load. `DefaultToolCallingManager` supports per-tool call limits and a total tool-call limit within a turn.

Configuration example:

```java
ToolCallingManager manager = ToolCallingManager.builder()
    .maxCallsPerTool(20)
    .maxCallsPerTool("search_inventory", 8)
    .maxTotalToolCalls(60)
    .onLimitExceeded(ToolCallLimitBehavior.THROW)
    .build();
```

Corresponding properties:

```properties
spring.ai.tools.limits.max-calls-per-tool-default=20
spring.ai.tools.limits.max-calls-per-tool.search_inventory=8
spring.ai.tools.limits.max-total-tool-calls=60
spring.ai.tools.limits.on-limit-exceeded=THROW
```

Spring AI 2.1.0 defaults to 40 calls per tool and 150 total calls in a turn. You can choose `RETURN_ERROR_RESPONSE` to produce a tool response reporting the limit and let the model continue, or `THROW` to stop and return an error to the caller. Raise limits only after evaluating budget and actual load.

When a callback throws an exception, `ToolExecutionExceptionProcessor` decides whether to send an error message back to the model or throw the error to the caller. The default processor sends the message of a `RuntimeException` back to the model; checked exceptions and `Error` are rethrown. You can configure:

```properties
spring.ai.tools.throw-exception-on-error=true
```

When sending errors back to the model, use sanitized messages that contain no stack traces, SQL, access tokens, or internal configuration. If the caller needs to handle errors directly, enable throw mode or provide an appropriate processor.

## 15. Observing and Measuring the Loop

A single request can trigger multiple model calls and multiple callback executions. Measuring only the total duration of `.call()` will not reveal which iteration was slow or which tool failed.

You should observe:

- Number of model invocation iterations in a turn.
- Tool call counts by name and success/failure status.
- Duration of each model call and each callback.
- Cumulative token usage across all iterations.
- Number of stops due to limits, confirmation, or errors.
- Ratio of final responses without tools versus responses with tool calls.

Spring AI emits Micrometer observations for tool calls under the name `spring.ai.tool`. Arguments and results can be included in span attributes if configured, though this is disabled by default for sensitivity reasons. Log only necessary fields and mask personal data or secrets.

## 16. When You Have Dozens or Hundreds of Tools

By default, `ToolCallingAdvisor` sends all registered tool definitions to the model on every request. With a small toolset, this is simple. With dozens of tools or multiple MCP servers, large schemas increase context size, token cost, and the chance of the model choosing the wrong tool.

Spring AI 2.1.0 provides `ToolSearchToolCallingAdvisor` for progressive tool disclosure. The advisor indexes the toolset and includes only a search tool in the initial request; the model uses the search tool to discover relevant tools. Discovered tools are then provided for subsequent iterations.

You can enable it with:

```properties
spring.ai.chat.client.tool-search-advisor.enabled=true
```

This is an option for large toolsets. For small toolsets, providing tools directly via `.tools(...)` remains easier to control and debug.

## 17. Key Differences Between Spring AI 1.x and 2.x

| Aspect | Spring AI 1.x | Spring AI 2.x |
|---|---|---|
| Tool execution loop | Internal loop inside each `ChatModel` | `ToolCallingAdvisor` in the `ChatClient` advisor chain |
| Advisor integration | Advisors struggled to observe internal model iterations | The advisor chain can run inside each iteration |
| History management | Tool loop lived inside the model, so memory missed tool messages | Memory advisor can be placed outside or inside the loop |
| Manual control | Depended on model and manager APIs | Disable auto-registration and use `ToolCallingManager` |
| Extending the loop | No equivalent recursive advisor extension point | `ToolCallingAdvisor` hooks and custom `ToolAdvisor` |

Calling `ChatModel.call()` directly in Spring AI 2.x still supports sending tool definitions and receiving tool calls, but it does not run the loop automatically. If you do not use `ChatClient`, the application must call `ToolCallingManager`, update history, and call the model again until no tool calls remain.

## 18. Testing the Loop Architecture

Test components individually as well as the integrated flow.

**Testing the automatic loop:** mock the first model response with a tool call and the subsequent response without a tool call. Verify that the callback executes, the tool result is added to history, and the model is called again the expected number of times.

**Testing without tool calls:** the model returns text immediately; the callback is not invoked and the caller receives that answer.

**Testing multiple tool calls:** a single iteration requests two tools; verify each callback is mapped properly, results are tagged with the matching tool call ID, and the next iteration receives all tool responses.

**Testing returnDirect:** a tool enables `returnDirect`; verify the advisor ends the loop after execution. If a batch has one tool without the flag, verify the results are sent back to the model.

**Testing advisor order:** advisors outside the loop run once; advisors inside the loop run on every iteration. Verify that memory does not record duplicate history.

**Testing streaming:** partial tool-call deltas are not executed; only complete tool calls are processed by the manager. Verify the final stream still returns content per contract.

**Testing limits and errors:** exceeding max calls, callback timeouts, callbacks throwing exceptions, and tool calls requiring confirmation. Verify the loop stops or continues according to policy.

**Testing permissions:** a callback cannot read cross-tenant data or perform actions when unauthorized, even if the model generates schema-valid arguments.

## 19. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Model returns a tool call but callback does not run | Auto-registration is disabled or calling `ChatModel` directly | Re-enable `ToolCallingAdvisor` or drive the loop manually with manager |
| Two tool advisors execute together | Registered both default advisor and custom advisor without proper replacement | Keep only one `ToolAdvisor` in the chain |
| Model does not see prior tool results | History is not passed to the next iteration or memory is misplaced | Check internal history and advisor order |
| Memory misses tool transcript | Memory advisor sits outside the loop | Place memory inside when tool messages must be saved and check repository |
| Memory records duplicate history | Both memory and advisor manage history | Disable internal history when memory is inside |
| Tool calls run for too many iterations | No call limit configured or limit is too high | Configure max calls, timeouts, and token budgets |
| UI sees incomplete JSON arguments | Reading streaming partial deltas | Display progress only; do not parse/execute deltas |
| Write tool executes without approval | `requiresConfirmation`/policy not enabled | Configure confirmation policy and verify approver |
| Internal errors sent to the model | Default exception processor sends `RuntimeException` messages | Sanitize messages or configure throw-to-caller |

## 20. Takeaways

- In Spring AI 2.x, `ToolCallingAdvisor` drives the tool-calling loop inside the `ChatClient` advisor chain.
- `ToolCallingManager` resolves and executes callbacks; results are added to conversation history and sent back to the model.
- `ToolCallingAdvisor` is a recursive advisor; advisor order determines which components run once and which run on every iteration.
- Auto-registration fits most needs. Disable it only when the application needs to control each iteration manually or has a suitable custom `ToolAdvisor`.
- Memory must be placed on the right side of the loop; Session Memory is the recommended direction in Spring AI 2.1.0.
- Streaming partial tool-call deltas are not complete tool calls and must not be executed.
- Tool call limits, exception processors, confirmation, and service-level authorization are essential parts of a safe architecture.

When building an assistant with Spring AI 2.x, start with `ChatClient`'s automatic loop. Extend the advisor only when you need to observe or adjust individual iterations; control the manager manually only when you truly need control over the entire lifecycle. Either way, the application must still enforce call limits, validate data and permissions, and test both happy paths and stops caused by errors or approvals.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — Recursive Advisors](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html)
- [Spring AI 2.1.0 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
