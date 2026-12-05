# When to Extend the Loop Instead of Rewriting Full Orchestration

In Spring AI, when a model requests a tool call instead of answering directly, the application must resolve the callback, validate data, execute the business service, pass the result back to the model, and continue until a final answer is produced. An intuitive option is to write a custom `while` loop calling `ChatModel` and `ToolCallingManager`. That approach gives high control, but forces the application to re-implement many responsibilities the framework already handles: tool-call/result history, exception handling, streaming, return-direct, call limits, advisor chain, observability, and confirmation of sensitive actions.

In Spring AI 2.1.0, `ToolCallingAdvisor` is a *recursive advisor* belonging to `ChatClient`. It already manages the model–tool loop. If you only need to observe each iteration, change tools before calling the model, adjust termination conditions, or add policies, prefer **extending the advisor or configuring existing components**. Only orchestrate manually when extension points cannot meet the transactional and state workflow that the application needs to own.

## Identifying the Right Extension Requirement

An order management assistant might need to:

- Record metrics for tool names proposed by the model after each call.
- Re-select tool definitions based on tenant permissions, workflow state, or intent.
- Set a model/tool budget per user turn.
- Pause before executing a refund command to wait for approval from an authorized person.
- Send streaming progress to an SSE/WebSocket interface.
- Store complete history of assistant tool calls and tool results.
- Orchestrate tool calls as a DAG, manage transactions, and recover progress after a server restart.

These requirements are not at the same level. Logging is observation; selecting tools is request mutation; confirmation has its own Spring AI mechanism; distributed transactions must be guaranteed by the service/workflow. Rewriting the entire loop just to log a few events creates unnecessary code and risk.

## What Does the Default Tool Calling Loop Do?

`ChatClient` automatically registers `ToolCallingAdvisor` when tool calling is enabled. The advisor sends the prompt and tool definitions to the model. If the response contains tool calls, it delegates to `ToolCallingManager` to resolve and invoke `ToolCallback`, obtains `ToolExecutionResult`, and places the tool responses into history so the model can continue. The loop ends when the model no longer calls tools or encounters a stop condition such as `returnDirect`, confirmation, error, or exceeding limits.

```mermaid
flowchart TD
    A[User request to ChatClient] --> B[Advisor outside the loop]
    B --> C[ToolCallingAdvisor]
    C --> D[Advisor inside the loop]
    D --> E[ChatModel]
    E --> F{Response has tool call?}
    F -->|No| K[Final response]
    F -->|Yes| G[ToolCallingManager]
    G --> H[ToolCallback + ToolContext]
    H --> I[Business service]
    I --> J[ToolExecutionResult]
    J --> L{returnDirect?}
    L -->|Yes| K
    L -->|No| C
    K --> B
```

Distinguish three responsibilities:

| Component | Owns |
|---|---|
| `ToolCallingAdvisor` | Model call loop, history between iterations, and termination conditions |
| `ToolCallingManager` | Callback resolution, tool call execution, confirmation, limits, and execution result |
| `ToolCallback` / business service | Argument parsing/validation, authorization, idempotency, and business side effects |

The model only proposes names and arguments; it does not receive direct access to the database, HTTP clients, or services behind the callback. In Spring AI 2.x, calling `ChatModel.call(...)` directly only returns a raw `ChatResponse`; it does **not** automatically execute tool calls like the old 1.x mechanism.

## Matrix: Configuration, Advisor, or Manual Loop?

| Need | Preferred extension point | When is manual orchestration needed? |
|---|---|---|
| Log tool intent per round | `CallAdvisor`/`StreamAdvisor` inside the loop | Almost never needed |
| Count rounds, record latency/tokens | Advisor inside the loop and Micrometer observation | When budget is owned by another workflow |
| Change tool definitions per round | Override `doBeforeCall`/`doBeforeStream` | When a custom execution engine is needed |
| Initialize/clean up loop state | `doInitializeLoop` / `doFinalizeLoop` and stream variants | When state needs durable checkpoints across multiple requests |
| Condition to recognize tool response | `ToolExecutionEligibilityChecker` | When provider protocol or workflow needs custom control |
| History between rounds | MemoryAdvisor or `doGetNextInstructionsForToolCall` | When an external workflow owns the transcript |
| Search tools in a large catalog | `ToolSearchToolCallingAdvisor` | When discovery has an architecture outside the framework |
| Confirm dangerous operations | `@Tool(requiresConfirmation=true)`, `ToolCallConfirmationPolicy` | When a distributed approval workflow requires a complex state store |
| Convert errors to message/exception | `ToolExecutionExceptionProcessor` | When orchestration outside the manager is truly needed |
| Limit tool calls | Configure `DefaultToolCallingManager` | When quotas/stop conditions span multiple systems |
| Multi-tool DAG/saga/partial commit | Business tool or dedicated workflow | When batches, transactions, and rollbacks must be controlled |

**Selection principle:** configuration first, simple advisor second, subclass/hook when needed, and only then a manual calling loop. Not every new requirement needs a custom `ToolAdvisor`.

## Four Levels of Extension

### Level 1 — Configure Callback or Manager

When behavior belongs only to a tool without modifying the loop:

- `@Tool(returnDirect=true)`: no need for another model round when the tool result is already sufficient.
- `@Tool(requiresConfirmation=true)`: pause before sensitive tools execute.
- `ToolContext`: pass trusted user ID, tenant ID, and request ID to the callback without sending them to the model.
- `ToolExecutionExceptionProcessor`: return sanitized errors to the model or throw to the caller.
- `DefaultToolCallingManager`: limit call counts and configure behavior when limits are exceeded.

Example:

```java
@Tool(
        description = "Cancel an order eligible for cancellation",
        requiresConfirmation = true)
public CancelResult cancelOrder(
        String orderId, ToolContext toolContext) {

    String tenantId = requireTrustedTenant(toolContext);
    return orderService.cancelIfAuthorized(tenantId, orderId);
}
```

The application must still create a preview for user approval, hold the pause on the server, and re-verify permissions on execution; however, it does not have to rewrite the model loop just for an approval step.

### Level 2 — Standard Advisor to Observe or Transform

A `CallAdvisor`/`StreamAdvisor` can read requests and responses, record metrics, enrich context, or forward events to the UI. It does not own the tool loop itself and must not invoke callbacks a second time.

### Level 3 — Customize ToolCallingAdvisor

When you need to intervene at a specific internal point of the loop (re-select tool definitions, modify next-round instructions, create per-session state), subclass `ToolCallingAdvisor` and override the appropriate hook. Keep the framework logic for creating tool responses and invoking the next model call.

### Level 4 — Manual Orchestration via ChatModel/ToolCallingManager

Use when the application must control each round, persist durable checkpoints, run a DAG, coordinate transactions, or receive external signals that can halt a workflow. At this point, the application must protect invariants for history, error handling, streaming, and idempotency itself.

## Advisor Order Determines One-Time vs. Per-Round Observation

`ToolCallingAdvisor` has the default order:

```java
ToolCallingAdvisor.DEFAULT_ORDER
// Ordered.HIGHEST_PRECEDENCE + 300
```

In a recursive chain, smaller order values are placed **outside**, and larger order values are placed **inside**:

| Advisor order | Position | Behavior |
|---|---|---|
| `Ordered.HIGHEST_PRECEDENCE + 200` | Outside tool loop | Runs once per user turn, sees final answer |
| `Ordered.HIGHEST_PRECEDENCE + 300` | `ToolCallingAdvisor` | Manages model/tool calls |
| `Ordered.HIGHEST_PRECEDENCE + 400` | Inside tool loop | Runs every time the loop calls the model |

```mermaid
flowchart LR
    U[User] --> O[Outer advisor +200]
    O --> T[ToolCallingAdvisor +300]
    T --> I[Inner advisor +400]
    I --> M[ChatModel]
    M --> I
    I --> T
    T -->|Needs tool and next model call| I
    T -->|Done| O
    O --> U
```

**Outside** is suitable for one-time request inspection, total latency, applying start-of-turn policies, or formatting the final answer.

**Inside** is suitable for monitoring individual model calls, observing tool-call intent, measuring per round, or tracking streaming chunks. If you place an observer outside expecting it to catch every tool call, you may only see the final response. If you place a memory advisor inside while still treating each iteration as a new user turn, you may duplicate history.

## Example: Observing Each Round While Keeping the Default ToolCallingAdvisor

Suppose we need to count tool names requested by the model. Create a standard advisor with an order greater than `DEFAULT_ORDER` that does not implement `ToolAdvisor`:

```java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.core.Ordered;
import reactor.core.publisher.Flux;

public final class ToolIntentMetricAdvisor
        implements CallAdvisor, StreamAdvisor {

    private final ToolMetrics metrics;

    public ToolIntentMetricAdvisor(ToolMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public String getName() {
        return "toolIntentMetricAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {
        ChatClientResponse response = chain.nextCall(request);
        recordCompleteToolCalls(response);
        return response;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {
        // Do not execute tools inside subscriber; observe only.
        return chain.nextStream(request)
                .doOnNext(this::recordCompleteToolCalls);
    }

    private void recordCompleteToolCalls(ChatClientResponse response) {
        if (response.chatResponse() == null
                || response.chatResponse().getResult() == null) {
            return;
        }
        for (AssistantMessage.ToolCall call :
                response.chatResponse().getResult()
                        .getOutput().getToolCalls()) {
            metrics.recordRequestedTool(call.name());
        }
    }
}
```

`ToolMetrics` is an application-defined interface that can record a Micrometer counter by tool name. This snippet counts **tool call intent**, not successful executions. To measure callback success/failure, instrument the manager/callback/service separately.

In streaming, `getToolCalls()` ignores partial `ToolCallPart`s. Only complete calls are counted; if an adapter can emit the complete call repeatedly across multiple chunks, deduplicate by request/response ID and tool call ID. Do not log raw JSON arguments containing customer data.

Register the advisor alongside the auto-registered tool loop:

```java
@Bean
ChatClient chatClient(ChatModel model, ToolMetrics metrics) {
    return ChatClient.builder(model)
            .defaultAdvisors(new ToolIntentMetricAdvisor(metrics))
            .build();
}
```

The application still calls it as usual:

```java
String answer = chatClient.prompt()
        .user("Has order ORD-2048 been delivered yet?")
        .tools(orderTools)
        .call()
        .content();
```

`ToolCallingAdvisor` manages model rounds and tool results itself; the observer simply sees each model response along the way.

## Example: Replacing the Manager and Eligibility Checker Without Subclassing

If the application only wants to set lower limits for a turn or change the error policy, configure the manager and pass it to `ToolCallingAdvisor`:

```java
ToolCallingManager manager = ToolCallingManager.builder()
        .maxCallsPerTool(8)
        .maxCallsPerTool("lookupOrder", 4)
        .maxTotalToolCalls(24)
        .onLimitExceeded(ToolCallLimitBehavior.THROW)
        .build();

ToolCallingAdvisor toolAdvisor = ToolCallingAdvisor.builder()
        .toolCallingManager(manager)
        .advisorOrder(Ordered.HIGHEST_PRECEDENCE + 300)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(toolAdvisor)
        .build();
```

`DefaultToolCallingManager` defaults to 40 calls per tool and 150 total tool calls per turn. The numbers `8`, `4`, `24` above are only examples of tighter limits. Call limits do not replace timeouts, concurrency caps, or business idempotency.

You can configure these via properties without manually creating a manager:

```properties
spring.ai.tools.limits.max-calls-per-tool-default=8
spring.ai.tools.limits.max-calls-per-tool.lookupOrder=4
spring.ai.tools.limits.max-total-tool-calls=24
spring.ai.tools.limits.on-limit-exceeded=THROW
```

### Changing How a Response Containing a Tool Call Is Detected

`ToolExecutionEligibilityChecker` defaults to returning true when `ChatResponse` has tool calls. A custom checker can be used if a provider also has a special finish reason condition:

```java
ToolExecutionEligibilityChecker checker = response ->
        response != null
                && response.hasToolCalls()
                && "tool_calls".equals(
                        response.getMetadata().getFinishReason());

ToolCallingAdvisor advisor = ToolCallingAdvisor.builder()
        .toolExecutionEligibilityChecker(checker)
        .build();
```

Only use this check when the provider actually uses that finish reason. If a valid response contains a tool call but the finish reason has another value, an overly strict checker will block the execution loop. This is a **protocol** extension point, not a place to check access permissions; authorization still belongs in the service.

## Protected Hooks of ToolCallingAdvisor

When a requirement needs to intervene at a specific moment inside the loop, `ToolCallingAdvisor` provides hooks. A subclass keeps framework logic intact and replaces only what is needed.

| Blocking hook | When it runs | Suitable for |
|---|---|---|
| `doInitializeLoop` | Once before the first iteration | Preparing session state/index/cache |
| `doBeforeCall` | Before each model call | Updating tools, instructions, or context per round |
| `doAfterCall` | After each model response | Recording tool intent/usage and reading result state |
| `doGetNextInstructionsForToolCall` | After callbacks run, before the next model call | Deciding messages sent to the model in the next round |
| `doFinalizeLoop` | When the loop finishes | Aggregating metrics, cleaning up state, or transforming results |

Corresponding hooks for streaming:

| Blocking | Streaming |
|---|---|
| `doInitializeLoop` | `doInitializeLoopStream` |
| `doBeforeCall` | `doBeforeStream` |
| `doAfterCall` | `doAfterStream` |
| `doGetNextInstructionsForToolCall` | `doGetNextInstructionsForToolCallStream` |
| `doFinalizeLoop` | `doFinalizeLoopStream` |

`doAfterStream` works with the **aggregated** response of an iteration, not individual token deltas. `doFinalizeLoopStream` processes the `Flux<ChatClientResponse>` of the whole turn, which differs from the return signature of `doFinalizeLoop`. If the application supports both `.call()` and `.stream()`, implement and test both paths instead of modifying only blocking hooks.

The example below shows an **override method** inside a subclass that already has an appropriate constructor and builder:

```java
@Override
protected ChatClientResponse doAfterCall(
        ChatClientResponse response,
        CallAdvisorChain chain) {

    if (response.chatResponse() != null
            && response.chatResponse().hasToolCalls()) {

        for (AssistantMessage.ToolCall call :
                response.chatResponse().getResult()
                        .getOutput().getToolCalls()) {
            audit.recordToolIntent(call.name());
        }
    }
    return response;
}
```

This pattern does not alter history or invoke tools directly. For complex logic, normalize tool names and IDs, use a correlation ID in metrics, and do not log arguments or user data by default.

When writing a full subclass, use `ToolCallingAdvisor.Builder<T extends Builder<T>>` to preserve inherited configurations such as manager, checker, order, and history management state. The subclass builder should support copying/mutating when the application customizes the advisor per request. Do not store per-user state in a mutable field of a singleton advisor; use per-request context or explicitly managed session state.

### Built-in Framework Example: ToolSearchToolCallingAdvisor

`ToolSearchToolCallingAdvisor` is a real-world subclass:

- `doInitializeLoop` creates a per-session tool index and adds search instructions for the model.
- `doBeforeCall` exposes only the tools that were matched in search.
- The execution loop, tool result handling, and subsequent model calls are inherited from `ToolCallingAdvisor`.

If the requirement is only a large catalog or progressive tool disclosure, use this component instead of rewriting the loop and building an equivalent search tool yourself.

## Only One ToolAdvisor in an Advisor Chain

`ToolAdvisor` is a marker interface for the component owning the tool loop. `ToolCallingAdvisor` implements `ToolAdvisor` along with `CallAdvisor` and `StreamAdvisor`.

Spring AI 2.1.0 guarantees:

- No custom tool advisor: `DefaultChatClient` automatically registers `ToolCallingAdvisor`.
- One custom `ToolCallingAdvisor` or subclass: this advisor replaces the auto-registered instance.
- **Two custom ToolAdvisors**: the framework fails fast, preventing two potential tool calling loops.

An advisor that only logs, such as `ToolIntentMetricAdvisor`, does **not** implement `ToolAdvisor` so it can sit alongside the single tool advisor. Conversely, writing a `CallAdvisor` class and running `ToolCallingManager` inside it in parallel with the default `ToolCallingAdvisor` can create a dual execution path even if the class does not implement the marker; avoid this approach completely.

### When Is Auto-Configuration Customization Needed?

If you are building a **Spring Boot starter or platform library** that wants to replace the default tool advisor across multiple applications, Spring AI provides the `ToolCallingAdvisor.Builder<?>` extension point. You can register a builder bean before `ChatClientAutoConfiguration`:

```java
@AutoConfiguration(beforeName =
        "org.springframework.ai.model.chat.client.autoconfigure.ChatClientAutoConfiguration")
@ConditionalOnProperty(
        prefix = "my.advisor",
        name = "enabled",
        havingValue = "true")
public class MyToolAdvisorAutoConfiguration {

    @Bean
    @ConditionalOnMissingBean
    ToolCallingAdvisor.Builder<?> toolCallingAdvisorBuilder(
            ToolCallingManager manager) {

        return MyCustomToolCallingAdvisor.builder()
                .toolCallingManager(manager);
    }
}
```

`MyCustomToolCallingAdvisor` is a project-defined subclass. When implementing a starter, you also need to declare and import the auto-configuration according to current Spring Boot conventions. The example above is an extension point configuration; it does **not** fully define a custom advisor on its own.

For a single application, `ChatClient.builder(...).defaultAdvisors(customToolAdvisor)` is usually sufficient. Only create an auto-configuration builder bean when you truly need a reusable replacement mechanism across multiple modules.

## Use Built-In Components Before Touching the Loop

### A. Per-Turn Tool Selection

If you only need different tools per request:

```java
chatClient.prompt()
        .user(question)
        .tools(authorizedCallbacks)
        .toolContext(Map.of(
                "userId", principal.userId(),
                "tenantId", principal.tenantId()))
        .call()
        .content();
```

`authorizedCallbacks` must be filtered by server policy. `.tools(...)` on `ChatClient` **adds** to `.defaultTools(...)` rather than replacing defaults. Do not attach sensitive tools to the defaults of a client shared across all users.

If the catalog has hundreds of tools, `ToolSearchToolCallingAdvisor` can expose only `toolSearchTool` initially, then add a few relevant definitions per round. The search mechanism only determines relevance; it does not replace authorization.

### B. Sensitive Tool Confirmation

`@Tool(requiresConfirmation = true)` and `ToolCallConfirmationPolicy` allow the manager to pause **the entire batch** when a call requires approval. The advisor returns a paused reply and metadata so the application can display a preview with concrete details; the application persists `Prompt` and `ChatResponse` on the server and resumes with `executeToolCalls(prompt, reply, decisions)`.

An approval flow can span across another HTTP request or a restart without keeping a `while` loop alive in memory. Use a state store and resume the exact approved request. Do not treat confirmation as a substitute for authorization or idempotency.

### C. Full Memory Inside the Tool Loop

By default, `ToolCallingAdvisor` keeps the full transcript inside the loop. If a memory advisor is placed **inside**, it can manage history on behalf of the advisor; avoid managing two parallel copies of history.

With the auto-registered advisor, `DefaultChatClient` automatically detects `MemoryAdvisor` inside the loop and disables internal history accordingly. If creating `ToolCallingAdvisor` manually, you can configure:

```java
ToolCallingAdvisor advisor = ToolCallingAdvisor.builder()
        .disableInternalConversationHistory()
        .advisorOrder(Ordered.HIGHEST_PRECEDENCE + 300)
        .build();
```

Only disable internal history when another component is responsible for building history between rounds. If disabled without a memory advisor or without manually passing the proper messages, the model may lose tool calls and tool results from previous rounds.

In Spring AI 2.1.0, legacy `ChatMemory` and `MessageChatMemoryAdvisor` are deprecated in favor of **Session Memory**. With tool calling, `SessionMemoryAdvisor` can retain intermediate rounds; `SessionTurnAdvisor` manages turn completion and compaction. Choosing the right memory is much more effective than manually storing unbounded `List<Message>` objects without clear boundaries.

### D. Error Handling and Budgets

If a tool throws an exception, `ToolExecutionExceptionProcessor` chooses whether to return a sanitized error string to the model or throw to the application. If tool call counts exceed limits, the manager applies the configured `ToolCallLimitBehavior`. Neither requirement calls for subclassing.

To stop due to token cost or overall request time limits, combine quotas, deadlines, and telemetry; an advisor inside the loop can track and reject new rounds. Do not rely solely on tool call counts to cap the cost of model rounds that do not call tools.

## When Is Manual Orchestration Truly Necessary?

Manual orchestration at the `ChatModel`/`ToolCallingManager` level makes sense in several scenarios:

1. **A workflow engine owns checkpoints:** each step has durable state and must pause/resume over days based on events outside `ChatClient`.
2. **DAG with data dependencies:** tools must be scheduled based on results or locks; some independent ones run in parallel while others must run sequentially.
3. **Batch business transactions:** the application must decide commit/compensation on partial failures or write actions.
4. **Execution via queues/separate workers:** each tool call is dispatched to an external service, results return asynchronously, and reconciliation is required.
5. **Complex stop conditions from multiple sources:** the engine must decide precisely when to start a model round based on external signals, budgets, or policies.

Merely wanting to log tool calls, display SSE progress, filter a catalog, or use default confirmation is **not** a strong enough reason to rewrite everything. Even when custom orchestration is needed, you can still reuse `ToolCallingManager` for callback resolution, execution, and building `ToolExecutionResult`.

## Minimal Manual Loop Example When Truly Needed

When calling `ChatModel` directly, the application must detect tool calls, maintain history, and decide the next step itself:

```java
public String answerWithManualLoop(
        ChatModel model,
        ToolCallingManager manager,
        ToolCallingChatOptions options,
        String question) {

    Prompt prompt = new Prompt(question, options);
    ChatResponse response = model.call(prompt);
    int modelRounds = 0;
    final int maxModelRounds = 12;

    while (response.hasToolCalls()) {
        if (++modelRounds > maxModelRounds) {
            throw new IllegalStateException(
                    "Exceeded model round budget.");
        }

        ToolExecutionResult result =
                manager.executeToolCalls(prompt, response);

        if (result.returnDirect()) {
            return convertDirectToolResult(result);
        }

        prompt = new Prompt(result.conversationHistory(), options);
        response = model.call(prompt);
    }

    return response.getResult().getOutput().getText();
}
```

`convertDirectToolResult(...)` is an application method, not a Spring AI API. `conversationHistory()` must preserve both assistant tool calls and tool responses. Do not concatenate results into a new `UserMessage` and drop tool call IDs; providers may reject it or the model will lose context.

`returnDirect()` is only true when all tool calls in the batch allow direct return. If a tool requires confirmation, the manager can pause before running and the application needs a safe resume flow.

With `ChatClient`, you can disable advisor auto-registration **per request only**:

```java
ChatClientResponse reply = chatClient.prompt()
        .user(question)
        .options(options)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatClientResponse();
```

When orchestrating manually, remember to apply `AdvisorParams.toolCallingAdvisorAutoRegister(false)` to **all subsequent ChatClient requests** in the loop; if forgotten, you create an automatic loop inside your manual loop. To disable globally:

```properties
spring.ai.chat.client.tool-calling.enabled=false
```

Only disable globally when every affected call path already has its own execution mechanism; do not use this setting just to attach an observing advisor.

## Added Responsibilities When Leaving the Default Advisor

A manual loop is not just a short `while` block. These boundaries must be redesigned and re-tested:

| Responsibility | When keeping default advisor | When orchestrating manually |
|---|---|---|
| Tool call detection and model looping | Advisor manages | App checks `hasToolCalls()` |
| Matching results to call IDs | Manager handles | Still use manager or build properly yourself |
| Assistant/tool history | Advisor manages within turn | App maintains `conversationHistory()` properly |
| Return direct | Advisor stops when appropriate | App checks `returnDirect()` |
| Streaming | Advisor aggregates then executes complete calls | App aggregates itself before calling manager |
| Confirmation | Manager/advisor pauses | App persists/restores `Prompt`, paused reply, decisions |
| Limits and exceptions | Manager applies configuration | App must not bypass manager policies |
| Advisor composition | Spring AI chain runs in order | App must decide which advisors still run |
| Cumulative token usage | Recursive advisor sums rounds | App must sum usage for quota/telemetry |
| Timeout, cancel, retry | Framework and service handle partially | App manages deadlines/checkpoints and side effect state |
| Idempotency | Still needed in service | Even more critical when resuming/retrying across workers |

With streaming, the model can emit multiple partial `ToolCallPart`s with incomplete arguments. Never call a service from a single chunk. When orchestrating manually, use `MessageAggregator` or `ChatClientMessageAggregator` to build a complete `ChatResponse` for each round before calling the manager. If using WebFlux, avoid calling `blockLast()` directly on the Reactor event-loop.

If writing a new **recursive advisor** instead of using `ToolCallingAdvisor`, note how `CallAdvisorChain.copy(this)` creates a downstream chain to re-invoke; upstream advisors are not re-run. Spring AI provides `UsageAccumulator` to sum tokens across rounds. If you only keep the usage of the final model call, quotas and cost reports will be wrong even if the final answer is right.

## Security: Extending the Loop Does Not Change Where Access Control Lives

An advisor can swap tools or instructions, but it does not prove resource access permissions by itself:

- `ToolContext` must be built by the application from an authenticated principal. Do not take user/tenant from prompts or model-generated JSON.
- `ToolCallback` receives untrusted arguments and must parse/validate before calling downstream.
- The service checks permissions on the exact resource, tenant, and state right before reading/writing.
- Tools that send emails, issue refunds, grant permissions, or delete data still require confirmation if policy demands it.
- Do not log raw arguments, tokens, SQL, credentials, or sensitive data in advisor metrics.
- `doBeforeCall` must not add callbacks that the user is not authorized to execute, even if the model deems the tool relevant.
- Keep `spring.ai.tools.resolution.fallback.enabled=false` unless there is a specially controlled custom resolver.
- Do not rely on an advisor to guarantee exactly-once execution. Side effects require idempotency and transaction policies in the service.

For advanced requirements like executing tools in a DAG, switching threads also affects `SecurityContext`, transaction, and tracing context. If scheduling manually, propagate trusted execution context, enforce concurrency limits/timeouts, and do not share `EntityManager` or mutable JPA entities across tasks.

## Testing the Extension Architecture

Testing is not just checking whether the model returns the right answer. You must prove there are no duplicate tool calls, no lost tool results, and no wrong advisor invocation counts:

| Scenario | Expected behavior to verify |
|---|---|
| No tool calls | Advisor stops and no callbacks run |
| Single tool call | Callback is called once, result returns to model with matching call ID |
| Two tool rounds before answering | Inner advisor observes each round, outer advisor runs once |
| `returnDirect` | No further model calls when all tools in batch are direct |
| Tool requires confirmation | Entire batch pauses before callbacks run; app receives paused reply |
| Manager limit exceeded | Does not continue calling tools; handles `ToolCallLimitExceededException` properly |
| Two custom ToolAdvisors | `DefaultChatClient` fails fast |
| One custom ToolAdvisor | Default is not auto-registered again |
| Memory inside | Does not duplicate or split assistant tool call/tool result |
| Memory outside | Does not confuse final response with individual model rounds |
| Streaming partial tool call | Does not execute from incomplete fragments |
| Streaming observer | Does not double-count a single call across multiple chunks |
| Provider-specific eligibility checker | Does not drop responses containing valid tool calls |
| Multiple concurrent users | Does not mix context, metrics, or budget state |
| Out-of-scope tool | Service does not run even if the model requests the name |
| Manual loop | No hidden `ToolCallingAdvisor` loop running inside |
| Cumulative usage | Total reflects all model rounds, not only the last turn |

Example test with a fake model returning three predetermined responses:

```text
Round 1 -> assistant calls lookupOrder(orderId = ORD-2048)
          -> tool returns PROCESSING status
Round 2 -> assistant calls getShipmentStatus(orderId = ORD-2048)
          -> tool returns ETA
Round 3 -> assistant returns final answer
```

Expect `ToolIntentMetricAdvisor` to record two tool intents (not three); each callback is called exactly once; the outer advisor sees only one user turn; the model receives the exact history containing both tool call/result pairs. Add `returnDirect` and confirmation tests to ensure special termination paths remain intact when changing advisors.

For streaming, produce multiple partial `ToolCallPart`s followed by a complete part, and verify no duplicate recording or execution. For callback errors, verify whether `ToolExecutionExceptionProcessor` sends a safe message to the model or throws an exception to the caller as configured. For cancellation and retries, verify no unintended side effects occur.

## Selection Checklist

1. Does the requirement belong to the tool/service or the model calling loop? If purely business logic, solve it in the service.
2. Do `@Tool` metadata, `ToolContext`, exception processor, confirmation, or manager limits already solve it?
3. Only need logging or SSE progress? Use a standard advisor inside the tool loop.
4. Only need to modify the model request/response at one point? Use the appropriate `ToolCallingAdvisor` hook.
5. Can a large catalog use `ToolSearchToolCallingAdvisor`?
6. Is advisor order correct for inside/outside? Is there any risk of duplicating history?
7. Is there **exactly one** `ToolAdvisor` in the chain?
8. If approval is needed, is tool-call confirmation enough to pause/resume?
9. If a manual loop is needed, have transcript, return-direct, streaming aggregation, limits, and exception handling been designed?
10. Are deadlines, idempotency, concurrency budgets, session state, and service-level authorization in place?
11. Have both blocking and streaming, multi-round, errors, retries, and concurrent requests been tested?
12. Have latency, token cost, tool execution count, and final outputs been measured before/after extending?

## Conclusion

Spring AI 2.1.0 already provides `ToolCallingAdvisor` and `ToolCallingManager` to manage most tool calling orchestration work. Therefore, when the need is only observation, modifying tool definitions, adjusting history, requiring confirmation, or limiting call counts, use configuration, standard advisors, or protected hooks first. Only write a custom orchestration loop if the application truly must own checkpoints, DAGs, transactions, and side effects beyond the advisor's scope. Choosing the smallest extension point reduces code, preserves the tool-call/result protocol, and ensures execution authority remains with the application.

## References

- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html) — builder, `ToolExecutionEligibilityChecker`, blocking/streaming hooks, advisor order, and single-ToolAdvisor invariant.
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html) — architecture, extension points, tool limits, memory, user-controlled execution, and auto-configuration.
- [Spring AI 2.1.0 — Recursive Advisors](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html) — recursive advisor chain, `copy(this)`, and `UsageAccumulator`.
- [Spring AI 2.1.0 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html) — `CallAdvisor`, `StreamAdvisor`, chaining, and observability.
- [Spring AI 2.1.0 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html) — pausing and resuming impactful tool calls.
- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html) — manual orchestration loop and `ToolExecutionResult`.
