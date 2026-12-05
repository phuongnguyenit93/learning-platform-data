# Advisor Extensions

## Creating a ToolAdvisor or Extending ToolCallingAdvisor Across Versions

In Spring AI, an application can allow a model to call `@Tool` or `ToolCallback`, receive the tool result, and continue querying the model. A valuable part of `ChatClient` is the ability to place **advisors** into that process: observing each turn, adjusting the tool list, controlling budgets, or coordinating with business services. However, if you extend the wrong class or register two tool calling loops at the same time, a tool may be executed twice, history may be duplicated, or results from external services may be recorded incorrectly.

This article belongs to the `SPRING_AI_TOOL_CALLING` module, focusing on application execution responsibilities: `@Tool`, `ToolCallback`, input schema, `ToolContext`, authorization, limits, errors, and testing. For this topic, we distinguish three design decisions:

1. **Only observe or lightly intervene per model round:** create a standard `CallAdvisor`/`StreamAdvisor`, **without** the `ToolAdvisor` marker.
2. **Change how the tool loop calls the model while keeping most framework logic:** extend `ToolCallingAdvisor` and override protected hooks.
3. **Own the entire tool lifecycle yourself:** implement an advisor carrying the `ToolAdvisor` marker, then execute or delegate the entire loop yourself; requires greater care.

The main examples use **Spring AI 2.1.0**, followed by a comparison with Spring AI 1.1.x and 2.0.x.

### 1. Where Does the Tool Calling Loop Run?

With `ChatClient` in Spring AI 2.x, `DefaultChatClient` automatically registers a `ToolCallingAdvisor` unless disabled or replaced. This advisor implements the synchronous `CallAdvisor` path and the streaming `StreamAdvisor` path.

```mermaid
sequenceDiagram
    participant U as User Request
    participant C as ChatClient
    participant T as ToolCallingAdvisor
    participant I as Inner Advisor
    participant M as ChatModel
    participant X as ToolCallingManager
    participant S as Business Service

    U->>C: prompt + tool definitions
    C->>T: Initial turn
    T->>I: iteration 1
    I->>M: Model request
    M-->>I: ChatResponse with tool calls
    I-->>T: Model response
    T->>X: executeToolCalls
    X->>S: ToolCallback.call(args, ToolContext)
    S-->>X: Tool result
    X-->>T: ToolExecutionResult + history
    T->>I: iteration 2 + updated history
    I->>M: Model request
    M-->>I: Final answer
    I-->>T: Final response
    T-->>C: Return response
    C-->>U: Result
```

`ToolCallingAdvisor` owns the loop and uses `ToolCallingManager` to resolve and execute callbacks. An advisor placed **outside** the loop typically sees only the initial request and final response; an advisor placed **inside** can see each model iteration and tool responses from prior iterations. Therefore, you must choose the appropriate extension class and advisor order.

### 2. `ToolAdvisor` Is Effectively a Marker Interface

In Spring AI **2.0+**, the interface `org.springframework.ai.chat.client.advisor.api.ToolAdvisor` extends `Advisor` and `Ordered` but **does not define a tool execution method itself**. It is a marker telling `DefaultChatClient` that this advisor **owns the lifecycle of tool calls**.

Any advisor intended to operate in the blocking/streaming path must still implement `CallAdvisor`, `StreamAdvisor`, or both, with the corresponding `adviseCall(...)`/`adviseStream(...)`.

| Interface/Class | Purpose | Should it be used when only logging is needed? |
| --- | --- | --- |
| `CallAdvisor` | Intercept/transform synchronous call path | Yes |
| `StreamAdvisor` | Intercept/transform streaming path | Yes |
| `ToolAdvisor` | Marks the advisor that owns the **tool execution loop** | No |
| `ToolCallingAdvisor` | Framework-implemented loop with protected hooks | Only when customizing the loop |
| `ToolSearchToolCallingAdvisor` | Extends the loop and adds progressive tool disclosure | When catalog is large and tool search is needed |
| `ToolCallingManager` | Resolves callbacks and executes tool calls | Swap manager if only changing execution layer |

**Single-ToolAdvisor invariant:** an advisor chain may contain **only one** advisor carrying `ToolAdvisor`. If none is present, `DefaultChatClient` automatically attaches the default `ToolCallingAdvisor`. If one custom `ToolAdvisor` is present, auto-registration is skipped. If two custom `ToolAdvisor`s are present, chain creation fails rather than allowing tools to run twice.

Do not place the `ToolAdvisor` marker on an advisor that only counts tokens, logs, or validates prompts. Doing so replaces the default tool loop when your advisor does not yet know how to execute tools.

### 3. Choosing an Extension Point by Requirement

| Requirement | Preferred solution | Why |
| --- | --- | --- |
| Record metrics, audit intent, emit progress | Standard advisor inside the loop | No need to rewrite the tool loop |
| Modify input before each model call | Override `doBeforeCall` and `doBeforeStream` | Receives per-iteration request |
| Inspect/record response each round | Override `doAfterCall` and `doAfterStream` | Receives per-turn model result |
| One-time index setup | Override `doInitializeLoop` and stream variant | Per-loop initialization |
| Transform final result, cleanup | Override `doFinalizeLoop` and stream variant | After loop ends |
| Choose history for next iteration | Override `doGetNextInstructionsForToolCall` and stream variant | Directly affects protocol messages |
| Change condition for model response continuation | `ToolExecutionEligibilityChecker` on builder | Avoids overriding the entire loop |
| Change resolver, limits, exception processor | Customize `ToolCallingManager` and pass to builder | Changes execution instead of orchestration |
| Pause/orchestrate complex workflow yourself | Custom `ToolAdvisor` or user-controlled loop | Requires lifecycle ownership |
| Only need user confirmation for dangerous tools | `ToolCallingManager` confirmation policy | No need to write a custom approval protocol |

Prefer the smallest extension layer that satisfies the requirement. Every time you rewrite the loop yourself, you must handle tool call IDs, `ToolContext`, tool errors, `returnDirect`, streaming, cancellation, and conversation history.

### 4. Observing Each Iteration Only: No `ToolAdvisor` Needed

A `CallAdvisor`/`StreamAdvisor` whose `getOrder()` is **greater than** `ToolCallingAdvisor.DEFAULT_ORDER` is placed inside the loop. The default order of `ToolCallingAdvisor` is `Ordered.HIGHEST_PRECEDENCE + 300`; for example, an observer uses `+400`.

```java
public final class ToolIterationObserver
        implements CallAdvisor, StreamAdvisor {

    private final AuditSink audit;

    public ToolIterationObserver(AuditSink audit) {
        this.audit = audit;
    }

    @Override
    public String getName() {
        return "ToolIterationObserver";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        ChatClientResponse response = chain.nextCall(request);
        recordRequestedTools(response);
        return response;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        return chain.nextStream(request)
            .doOnNext(this::recordRequestedTools);
    }

    private void recordRequestedTools(ChatClientResponse response) {
        if (response == null || response.chatResponse() == null) {
            return;
        }
        response.chatResponse().getResults().forEach(generation -> {
            generation.getOutput().getToolCalls().forEach(call ->
                audit.recordIntent(call.name(), call.id()));
        });
    }
}
```

Registering the observer:

```java
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(new ToolIterationObserver(auditSink))
    .build();

String answer = client.prompt()
    .user("Check order status for ORD-2048")
    .tools(orderTools)
    .call()
    .content();
```

`DefaultChatClient` still automatically registers `ToolCallingAdvisor`. The observer does not own the loop and does not need to call `ToolCallingManager`. With `.stream()`, the observer may receive multiple chunks within one iteration; distinguish partial argument deltas from complete tool calls and deduplicate by call ID if the provider emits multiple related responses.

**Intent audit is different from execution audit.** `recordIntent(...)` proves the model *requested* the tool, not that the callback ran or the service committed. Record execution and authorization in `ToolCallback`/business service; do not log raw arguments or `ToolContext`.

### 5. When to Use a Custom `ToolAdvisor` Instead of Subclassing?

You can implement an advisor carrying `ToolAdvisor` when the application has its own engine or needs to compose multiple policies under a protocol unsupported by protected hooks. However, the marker **does not execute tools on its own**. A lower-risk approach is to **delegate** running the loop to an internal `ToolCallingAdvisor`, and add preconditions.

```java
public final class GuardedToolAdvisor
        implements ToolAdvisor, CallAdvisor, StreamAdvisor {

    private final ToolCallingAdvisor delegate;
    private final RequestPolicy policy;

    public GuardedToolAdvisor(
            ToolCallingManager manager, RequestPolicy policy) {

        this.delegate = ToolCallingAdvisor.builder()
            .toolCallingManager(manager)
            .build();
        this.policy = policy;
    }

    @Override
    public String getName() {
        return "GuardedToolAdvisor";
    }

    @Override
    public int getOrder() {
        return delegate.getOrder();
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        policy.validateRequestScope(request);
        return delegate.adviseCall(request, chain);
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        return Flux.defer(() -> {
            policy.validateRequestScope(request);
            return delegate.adviseStream(request, chain);
        });
    }
}
```

`RequestPolicy` is an application-defined component. Register **only** `GuardedToolAdvisor` in the chain; `delegate` is invoked inside Java and **must not be registered as a separate advisor**. Because the marker is present, `DefaultChatClient` does not attach the default loop a second time.

This wrapper example only validates scope before starting; it does **not** replace permission checks at each tool/service. If a policy needs to check dynamically generated tools in subsequent iterations, enforce it in the callback/manager or the corresponding protected hook, not just an initial preflight.

### 6. If Only Swapping Manager or Checker, No Subclass Needed

In Spring AI 2.1, `ToolCallingAdvisor.builder()` supports:
- `toolCallingManager(...)`: replaces the execution manager.
- `toolExecutionEligibilityChecker(...)`: determines which response triggers the next round.
- `advisorOrder(...)`: changes position in the chain.
- `conversationHistoryEnabled(...)`: toggles internal history.
- `disableInternalConversationHistory()`: shortcut when a memory advisor sits inside the loop.

```java
ToolCallingManager manager = ToolCallingManager.builder()
    .maxCallsPerTool(12)
    .maxTotalToolCalls(35)
    .build();

ToolExecutionEligibilityChecker checker =
    response -> response != null && response.hasToolCalls();

ToolCallingAdvisor toolAdvisor = ToolCallingAdvisor.builder()
    .toolCallingManager(manager)
    .toolExecutionEligibilityChecker(checker)
    .advisorOrder(ToolCallingAdvisor.DEFAULT_ORDER)
    .build();

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(toolAdvisor)
    .build();
```

`checker` here only checks for tool calls. If you also need to inspect provider finish reasons, you can combine metadata checks, but test carefully because providers use different reason names; do not block valid tool calls just because a finish reason string mismatches.

Tool-call limits in the manager are distinct from request limits or concurrent thread limits. `ToolCallingManager` is also responsible for handling confirmation, errors, `ToolContext`, and `ToolExecutionResult`. Use a custom manager if you need to change how tools execute, and a custom advisor if you need to change **how the model is re-invoked**.

### 7. Extending `ToolCallingAdvisor`: Modifying the Loop via Protected Hooks

When you need per-round logic while still letting the framework handle tool calls, extend `ToolCallingAdvisor`. The Spring AI 2.1 class provides a protected constructor:

```java
protected ToolCallingAdvisor(
    ToolCallingManager manager,
    ToolExecutionEligibilityChecker checker,
    int advisorOrder,
    boolean conversationHistoryEnabled);
```

Corresponding protected hooks for blocking and streaming:

| Call path | Stream path | When |
| --- | --- | --- |
| `doInitializeLoop` | `doInitializeLoopStream` | Once before the first iteration |
| `doBeforeCall` | `doBeforeStream` | Before each model request |
| `doAfterCall` | `doAfterStream` | After each model response |
| `doGetNextInstructionsForToolCall` | `doGetNextInstructionsForToolCallStream` | After tool result, before next iteration |
| `doFinalizeLoop` | `doFinalizeLoopStream` | When the loop ends |

`doAfterStream` receives the **aggregated** response from an iteration's chunks. `doFinalizeLoopStream` can transform the final `Flux<ChatClientResponse>`. If the application supports both `.call()` and `.stream()`, implement both required paths.

### 8. Subclass Example: Recording Tool-Call Intent for Both Call and Stream

This example preserves the core `adviseCall` and `adviseStream`, adding only data-minimized audit events. An intent audit indicates the **model requested** the tool, not that the service executed it.

```java
public final class AuditingToolCallingAdvisor extends ToolCallingAdvisor {

    private final AuditSink audit;

    public AuditingToolCallingAdvisor(
            ToolCallingManager manager,
            ToolExecutionEligibilityChecker checker,
            int order,
            boolean historyEnabled,
            AuditSink audit) {

        super(manager, checker, order, historyEnabled);
        this.audit = Objects.requireNonNull(audit, "audit");
    }

    @Override
    protected ChatClientResponse doAfterCall(
            ChatClientResponse response, CallAdvisorChain chain) {

        recordToolIntent(response);
        return response;
    }

    @Override
    protected ChatClientResponse doAfterStream(
            ChatClientResponse aggregatedResponse,
            StreamAdvisorChain chain) {

        recordToolIntent(aggregatedResponse);
        return aggregatedResponse;
    }

    private void recordToolIntent(ChatClientResponse response) {
        if (response == null || response.chatResponse() == null) {
            return;
        }

        response.chatResponse().getResults().forEach(generation ->
            generation.getOutput().getToolCalls().forEach(call ->
                audit.recordIntent(call.name(), call.id())));
    }

    public static Builder<?> builder() {
        return new Builder<>();
    }

    public static class Builder<T extends Builder<T>>
            extends ToolCallingAdvisor.Builder<T> {

        private AuditSink audit;

        public T audit(AuditSink audit) {
            this.audit = Objects.requireNonNull(audit);
            return self();
        }

        @Override
        public AuditingToolCallingAdvisor build() {
            return new AuditingToolCallingAdvisor(
                getToolCallingManager(),
                getToolExecutionEligibilityChecker(),
                getAdvisorOrder(),
                isConversationHistoryEnabled(),
                audit);
        }

        @Override
        protected ToolCallingAdvisor.Builder<?> newCopy() {
            return new Builder<>();
        }

        @Override
        public ToolCallingAdvisor.Builder<?> copy() {
            ToolCallingAdvisor.Builder<?> copied = super.copy();
            ((Builder<?>) copied).audit = this.audit;
            return copied;
        }
    }
}
```

Types like `AuditSink` and the event-recording service are application-defined components. Do not record raw `call.arguments()`, tokens, or the entire `ToolContext` in audits. To know whether a callback ran and a transaction committed, place auditing in `ToolCallback`/service, rather than inferring from the model response.

The subclass inherits the `ToolAdvisor` marker automatically; there is no need to add `implements ToolAdvisor`.

### 9. Why Must the Builder Handle `copy()` and `newCopy()`?

`DefaultChatClient` may use `ToolCallingAdvisor.Builder.copy()` to obtain configuration for a specific request. If a subclass builder holds extra fields such as `audit` or `policy` without copying them, the new advisor may lose dependencies or no longer be the expected subclass.

The 2.1 builder provides getters:
- `getToolCallingManager()`.
- `getToolExecutionEligibilityChecker()`.
- `getAdvisorOrder()`.
- `isConversationHistoryEnabled()`.

And two extension points:
- `newCopy()` creates a blank builder **of the exact subclass type**.
- `copy()` copies both base configuration and subclass-specific fields.

Example test for copy semantics:

```java
AuditingToolCallingAdvisor.Builder<?> original =
    AuditingToolCallingAdvisor.builder()
        .audit(auditSink)
        .toolCallingManager(manager)
        .advisorOrder(ToolCallingAdvisor.DEFAULT_ORDER);

ToolCallingAdvisor.Builder<?> copied = original.copy();

assertThat(copied).isInstanceOf(AuditingToolCallingAdvisor.Builder.class);
assertThat(copied.build()).isInstanceOf(AuditingToolCallingAdvisor.class);
```

Per-conversation state must not be stored in a singleton builder or singleton advisor. Builders hold configuration; request/session state should go through request context or keyed storage.

### 10. Spring Boot: Providing a Custom Builder for Auto-Configuration

Spring AI Spring Boot creates `ChatClient.Builder` and the default tool advisor builder conditionally with `@ConditionalOnMissingBean`. The application can provide a bean **typed as `ToolCallingAdvisor.Builder<?>`** to replace that template:

```java
@Configuration(proxyBeanMethods = false)
public class CustomToolAdvisorConfiguration {

    @Bean
    ToolCallingAdvisor.Builder<?> toolCallingAdvisorBuilder(
            ToolCallingManager manager, AuditSink audit) {

        return AuditingToolCallingAdvisor.builder()
            .toolCallingManager(manager)
            .audit(audit)
            .advisorOrder(ToolCallingAdvisor.DEFAULT_ORDER);
    }

    @Bean
    ChatClient orderChatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

Do not simultaneously provide a custom builder and also register another custom `ToolAdvisor` via `defaultAdvisors(...)` on the same client.

If writing a reusable starter, Spring AI recommends ordering the auto-configuration before `ChatClientAutoConfiguration`:

```java
@AutoConfiguration(
    beforeName =
        "org.springframework.ai.model.chat.client.autoconfigure.ChatClientAutoConfiguration"
)
@ConditionalOnProperty(
    prefix = "app.audit-tool-advisor",
    name = "enabled",
    havingValue = "true"
)
public class AuditingAdvisorAutoConfiguration {

    @Bean
    @ConditionalOnMissingBean
    ToolCallingAdvisor.Builder<?> toolCallingAdvisorBuilder(
            ToolCallingManager manager, AuditSink audit) {

        return AuditingToolCallingAdvisor.builder()
            .toolCallingManager(manager)
            .audit(audit);
    }
}
```

For a starter, you also need to register the class via Spring Boot auto-configuration imports and test scenarios where multiple modules attempt to own the tool loop. Avoid letting two starters register two independent `ToolAdvisor`s.

### 11. Without Boot: Registering an Instance or Builder

**Approach A — register a subclass instance:**

```java
AuditingToolCallingAdvisor advisor =
    AuditingToolCallingAdvisor.builder()
        .toolCallingManager(manager)
        .audit(auditSink)
        .build();

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(advisor)
    .build();
```

**Approach B — pass the builder into the auto-registration overload:**

```java
ChatClient client = ChatClient.builder(
        chatModel,
        observationRegistry,
        null,
        null,
        AuditingToolCallingAdvisor.builder()
            .toolCallingManager(manager)
            .audit(auditSink))
    .build();
```

Approach B is an overload intended for direct Spring AI 2.x configuration; only use it if your actual dependency has that signature. With Spring Boot, inject `ChatClient.Builder` or use `ChatClientBuilderConfigurer` so customizers and observability are not bypassed.

A custom subclass already implementing the marker causes auto-registration to skip the default advisor. Do not place a second `ToolCallingAdvisor` in the chain.

### 12. Advisor Order and Memory Advisors

```mermaid
flowchart TD
    A[Request] --> B[Memory/SessionTurn +200: outside loop]
    B --> C[ToolCallingAdvisor +300: execution loop]
    C --> D[Observer +400: per iteration]
    D --> E[SessionMemoryAdvisor +1000: message history]
    E --> F[ChatModel]
    F --> G{Has tool calls?}
    G -->|Yes| H[ToolCallingManager]
    H --> D
    G -->|No| I[Final response]
    I --> B
```

| Advisor position | Behavior |
| --- | --- |
| Order less than `ToolCallingAdvisor.DEFAULT_ORDER` | Outside loop: typically once for the entire turn |
| Order greater than `ToolCallingAdvisor.DEFAULT_ORDER` | Inside loop: once per model round |
| Legacy `MessageChatMemoryAdvisor` +200 | Outside loop, stores user/final assistant by default |
| `SessionTurnAdvisor` +200 | Wraps the turn, handles special results |
| `SessionMemoryAdvisor` +1000 | Inside loop, retains Spring AI 2.1 tool transcript |

`ToolCallingAdvisor` keeps internal history by default. If a `MemoryAdvisor` is inside, internal history must be disabled so messages are not appended twice. `DefaultChatClient` auto-registration can adjust automatically when detecting an inner memory advisor. With a **custom advisor instance or builder**, actively check `conversationHistoryEnabled(false)`/`disableInternalConversationHistory()` according to the actual setup.

In Spring AI 2.1, `SessionAdvisors.builder(sessionService).build()` creates a pair of `SessionTurnAdvisor` and `SessionMemoryAdvisor`. They must coordinate so tool results are not lost on `returnDirect` or limit branches.

### 13. When Is It Safe to Override the History Hook?

`doGetNextInstructionsForToolCall(request, response, result)` receives `ToolExecutionResult` after callbacks have run. Depending on configuration, the default returns either the full history or a minimal message set for an inner memory advisor to reconstruct context.

Without a very specific reason, keep the default:

```java
@Override
protected List<Message> doGetNextInstructionsForToolCall(
        ChatClientRequest request,
        ChatClientResponse response,
        ToolExecutionResult result) {

    return super.doGetNextInstructionsForToolCall(
        request, response, result);
}
```

When modifying history, preserve these invariants:

- Keep `AssistantMessage` with tool calls and corresponding `ToolResponseMessage`s with matching call IDs.
- Do not cross-send tool results from one session into another session.
- Do not re-append old history if `result.conversationHistory()` already contains it.
- Do not delete current tool responses just to save tokens; instead use turn-aware compaction.
- Do not drop system/developer policy messages or required runtime `ToolContext`.
- Do not treat the model's final answer as proof that the callback committed business state.

When storing multi-turn conversations, use Session Memory (Spring AI 2.1) with `SessionAdvisors` rather than manually stitching messages across turns inside a singleton advisor.

### 14. Streaming Hooks, Cancellation, and Reactive Programming

A custom advisor must support both blocking and streaming requests if the application uses both. A streaming loop may emit many chunks before a model tool call is complete; `doAfterStream` receives the **aggregated response for the iteration**, while `doFinalizeLoopStream` receives the final `Flux`.

```java
@Override
protected Flux<ChatClientResponse> doFinalizeLoopStream(
        Flux<ChatClientResponse> output,
        StreamAdvisorChain chain) {

    return output.doFinally(signal ->
        metrics.recordLoopTermination(signal.name()));
}
```

`metrics` is an application-defined service. On errors or cancellation, the `doFinally` callback runs with the Reactor signal. However, cancelling an HTTP streaming response **does not guarantee** that a side effect from an MCP/REST service has rolled back.

Do not call JDBC, synchronous HTTP, or `block()` inside `doOnNext` on the Reactor event loop. For durable auditing, write inside the business callback/outbox instead of pushing sensitive contents through a stream observer. A partial `ToolCallPart` is an in-flight fragment of arguments; do not execute tools from partials. If orchestrating streaming manually, use `ChatClientMessageAggregator` before checking `hasToolCalls()`.

### 15. When to Use `ToolSearchToolCallingAdvisor`?

With large catalogs, sending every tool schema in every prompt consumes tokens and can make the model choose the wrong tool. Spring AI 2.1 provides `ToolSearchToolCallingAdvisor`, a subclass of `ToolCallingAdvisor` applying progressive disclosure: initializing a catalog index, exposing a search tool, and adding only discovered tools in subsequent iterations.

This is a practical example of **overriding hooks** to change the tool set per turn without rewriting the whole tool loop. In multi-tenant applications, scope the index and tool list by authenticated permissions before allowing the model to search.

Enable auto-configuration per the documentation:

```properties
spring.ai.chat.client.tool-search-advisor.enabled=true
# Index type: regex (default), lucene, or vector depending on dependency.
```

Do not add `ToolSearchToolCallingAdvisor` alongside the default `ToolCallingAdvisor`. Because both carry the `ToolAdvisor` marker, choose **one** single tool loop.

### 16. Version-by-Version Migration

| Version | Class/interface to use | Tool execution loop | Things to verify |
| --- | --- | --- | --- |
| Spring AI 1.0.x/1.1.x | `ToolCallAdvisor` in 1.1.x; no `ToolAdvisor` marker yet | Usually inside `ChatModel`; `ToolCallAdvisor` could move orchestration into the advisor chain | Constructor and builder differ from 2.x; `streamToolCallResponses` exists in 1.1 API |
| Spring AI 2.0 milestone/RC | `ToolCallingAdvisor`, `ToolAdvisor` marker | Advisor loop gradually becoming default | Some RCs still had `streamToolCallResponses`; review auto-registration |
| Spring AI 2.0 GA/2.0.x | `ToolCallingAdvisor` and `ToolAdvisor` | `ChatClient` auto-registers, `ChatModel` does not execute tools internally | Do not register two loops; `streamToolCallResponses` removed in GA |
| Spring AI 2.1.0 | `ToolCallingAdvisor`, `ToolExecutionEligibilityChecker`, Session Memory | Recursive advisor supporting call/stream and sessions | `ToolCallAdvisor` deprecated; builder copy/newCopy; default memory moved to Session API |

Changes likely to cause compile errors during migration:

**Advisor name:**

```java
// Spring AI 1.1.x:
ToolCallAdvisor legacy = ToolCallAdvisor.builder().build();

// Spring AI 2.1.0:
ToolCallingAdvisor current = ToolCallingAdvisor.builder().build();
```

`ToolCallAdvisor` remains deprecated in 2.1 for compatibility, but should not be used for new code.

**Do not use removed streaming option:**

```java
// Legacy code in 1.x or 2.0 preview:
// ToolCallAdvisor.builder().streamToolCallResponses(true);
// ToolCallingAdvisor.builder().streamToolCallResponses(true);

// Spring AI 2.0 GA / 2.1: option removed.
ToolCallingAdvisor currentAdvisor =
    ToolCallingAdvisor.builder().build();
```

The `streamToolCallResponses` option was removed because emitting assistant tool-call request chunks downstream without corresponding tool responses could cause memory advisors to store invalid transcripts. To observe each iteration, use an observer at order +400 or user-controlled streaming.

**Do not use legacy model-internal execution flag:**

```java
// No longer the API to control the tool loop in current Spring AI 2.x:
// options.internalToolExecutionEnabled(false);

// Now use ChatClient auto loop, or explicitly disable auto-registration.
ChatClientResponse raw = client.prompt()
    .user(question)
    .tools(allowedTools)
    .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
    .call()
    .chatClientResponse();
```

When auto-registration is disabled, the model still sees tool definitions but callbacks **do not run automatically**. The caller is responsible for executing via `ToolCallingManager` and building the next prompt from `ToolExecutionResult.conversationHistory()`.

### 17. Avoiding Double Auto-Registration

In Spring AI 2.1, `DefaultChatClient` attaches the default loop when no `ToolAdvisor` is found. Valid setups:

1. **No custom tool loop:** use `ChatClient.builder(model).build()`, then `.tools(...)` on the request.
2. **Observer only:** register `CallAdvisor`/`StreamAdvisor` without the `ToolAdvisor` marker.
3. **Replace loop via subclass:** register exactly one `AuditingToolCallingAdvisor` or custom builder.
4. **User-controlled:** disable auto-registration per request or for the entire client, and run `ToolCallingManager` manually.

Dangerous configuration:

```java
// Do not register two ToolAdvisors in the same chain.
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        ToolCallingAdvisor.builder().build(),
        AuditingToolCallingAdvisor.builder()
            .toolCallingManager(manager)
            .audit(auditSink)
            .build())
    .build();
```

This case must fail fast due to the single-`ToolAdvisor` invariant. Do not try to work around it by tweaking order so both coexist: order only adjusts position, not turning two execution loops into one.

If the same application has multiple `ChatClient`s for different workflows, configure each client with its own tool advisor matching its permissions and purpose; do not share mutable conversation state across clients.

### 18. Testing That Extensions Do Not Execute Tools Twice

Minimum test cases:

| Group | Scenario | What to assert |
| --- | --- | --- |
| Auto-register | Client without custom tool advisor | Exactly one loop and callback runs once |
| Custom marker | Exactly one `GuardedToolAdvisor` | No second default tool loop appears |
| Duplicate marker | Two custom `ToolAdvisor`s | Fails fast on chain creation |
| Observer | Advisor order +400 | Called after each model round; does not execute tools |
| Subclass hooks | Call and stream paths | Corresponding hooks run exact number of times with right data |
| Custom builder | `copy()` and `newCopy()` | Copy retains subclass and dependencies |
| Eligibility checker | Model returns tool calls or final answer | Does not drop valid tool calls, stops properly |
| Multi-tool batch | Model requests two tools | Preserves call IDs, exact two tool responses |
| Memory | Session advisor inside loop | History does not duplicate or lose tool results |
| `returnDirect` | All tools direct | No further model call |
| Confirmation | Tool requires approval | Not executed before confirmation |
| Call limits | Model keeps requesting tools | Stops per limit, preserves partial results |
| Streaming | Provider emits partial argument deltas | Does not execute before complete tool call |
| Authorization | Model proposes out-of-allowlist tool | Tool is not called even though advisor is active |

Example subclass test skeleton:

```java
@Test
void customToolAdvisorOwnsExactlyOneExecutionLoop() {
    // modelStub: response 1 requests lookupOrder,
    // response 2 is the final answer.
    ChatClient client = ChatClient.builder(modelStub)
        .defaultAdvisors(customToolAdvisor)
        .build();

    String result = client.prompt()
        .user("Look up ORD-2048")
        .tools(orderTools)
        .call()
        .content();

    verify(orderService, times(1))
        .findVisibleOrder(tenantId, userId, "ORD-2048");
    assertThat(result).contains("ORD-2048");
}
```

Objects `modelStub`, `customToolAdvisor`, `tenantId`, `userId`, and `orderTools` are built in the test fixture. Also add streaming tests with `StepVerifier`, `Builder.copy()` tests, and multi-`ToolAdvisor` configuration error tests. Do not check only final text; check **callback invocation count** and message history.

### 19. Security, Errors, and Business State Stay in the Service

An advisor extension does not automatically grant permissions. When a subclass adds tools in `doBeforeCall`, select callbacks strictly by server-authenticated role/tenant. `ToolContext` carries runtime scope, while real authorization must be checked in the callback/service.

Notes:
- Do not put tokens or raw `ToolContext` into logs, prompts, or metadata sent to MCP.
- Do not alter tool-call IDs or drop part of history when transforming responses.
- Do not retry commands with side effects solely due to streaming/cancellation errors.
- Auditing that the model **requested** a tool is distinct from auditing that the tool **executed**.
- For exceptions, retain `ToolExecutionExceptionProcessor` or safe mapping; never send stack traces to the model.
- For tool confirmation, limits, and `returnDirect`, prefer using the framework mechanisms in `ToolCallingManager`.

### 20. Decision and Implementation Checklist

1. Determine whether you need observation, per-iteration behavior changes, or full lifecycle replacement.
2. Observation only: use `CallAdvisor`/`StreamAdvisor` with order greater than `ToolCallingAdvisor.DEFAULT_ORDER`, **without** `ToolAdvisor`.
3. Callback execution/resolver/limits changes only: customize `ToolCallingManager` and pass it to the builder.
4. Loop hooks needed: extend `ToolCallingAdvisor` and override both corresponding blocking and streaming hooks.
5. If using a builder subclass, ensure `build()`, `copy()`, and `newCopy()` preserve subtype and dependencies.
6. With Spring Boot, provide a `ToolCallingAdvisor.Builder<?>` bean or properly ordered auto-configuration.
7. Never place two `ToolAdvisor`s in the same chain.
8. Check memory advisor placement and internal history flag; Spring AI 2.1 prefers Session Memory.
9. Preserve the call ID/result protocol and expose tools strictly by authenticated permissions.
10. Test callback count, history, `returnDirect`, confirmation, limits, errors, and streaming.
11. When migrating, verify APIs for the **exact minor version**, removing obsolete flags/builder options.
12. Write redacted logs and manage state per request/session, not inside singletons.

### Conclusion

`ToolAdvisor` is the **convention for owning the tool execution loop**, while `ToolCallingAdvisor` is the **framework-implemented loop**. For most needs, an observer advisor or customizing manager/builder is enough. When behavior between iterations must change, subclassing with protected hooks is a much lower-risk path than rewriting the entire lifecycle. Understanding the Spring AI 1.x, 2.0, and 2.1 APIs helps prevent double registration, lost tool results, and corrupted history while keeping security and transaction responsibilities in the application.

### References

- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — Tool Calling and Custom ToolAdvisor](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — ChatClient and Auto-Registration](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.x API — ToolAdvisor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/api/ToolAdvisor.html)
- [Spring AI 2.1.x API — ToolCallingAdvisor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/ToolCallingAdvisor.html)
- [Spring AI 2.1.x API — ToolCallingAdvisor.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/ToolCallingAdvisor.Builder.html)
- [Spring AI 2.1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI 1.1.8 API — ToolCallAdvisor](https://docs.spring.io/spring-ai/docs/1.1.x/api/org/springframework/ai/chat/client/advisor/ToolCallAdvisor.html)
- [Spring AI 2.1.0 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)

Code snippets involving `AuditSink`, `RequestPolicy`, `OrderTools`, `OrderService`, and test stubs are application-defined business examples. They illustrate Spring AI 2.1.0 extension points; when converting them to production code, align imports, dependencies, and project-specific Spring Boot/configuration structure.
