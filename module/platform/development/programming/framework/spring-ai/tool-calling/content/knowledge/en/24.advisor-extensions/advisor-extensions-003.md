# Initialize, Before Call, After Call, and Finalize Loop Hooks

In Spring AI, `ToolCallingAdvisor` is not just the component that automatically executes tool call requests. It is also a **recursive advisor** with extension points (`protected hook`s) so the application can prepare context before the loop, adjust each model call, observe each response, and process results when the loop finishes.

For example, a customer support assistant may need to initialize per-session data, send only the `ToolCallback`s authorized for the current turn, record how many times the model proposes calling tools, and emit aggregate metrics on completion. Hooks allow adding that logic without rewriting the entire model → tool → model loop.

In the `SPRING_AI_TOOL_CALLING` module, the model still only requests tools by name and JSON arguments; `ToolCallingManager` is what resolves and executes callbacks, while application services must verify authorization, handle errors, and safeguard business side effects. **Hooks are orchestration extension points, not a mechanism that implicitly grants execution authority to the model.**

Method names and signatures below are aligned with Spring AI **2.1.0**. Some APIs differ significantly between Spring AI 1.x, 2.0, and 2.1, so verify the actual dependency version when applying them.

## 1. The Loop Owned by the Advisor

When using `ChatClient` with tools, `DefaultChatClient` normally auto-registers `ToolCallingAdvisor`. This advisor wraps the downstream advisor chain behind it and can re-invoke that sub-chain multiple times:

1. Prepare the request and tool definitions.
2. Send the request to the model.
3. If the model responds with tool calls, `ToolCallingManager` resolves the matching callbacks, executes them, and builds tool responses.
4. Add results to history and call the model on the next iteration.
5. Repeat until a final answer or another stop condition such as `returnDirect`, confirmation, or tool limits.

```mermaid
sequenceDiagram
    autonumber
    participant U as Application / ChatClient
    participant A as ToolCallingAdvisor
    participant M as ChatModel
    participant T as ToolCallingManager
    participant B as Business service
    U->>A: Prompt + tool list
    Note over A: doInitializeLoop (once)
    loop Each model iteration
        Note over A: doBeforeCall
        A->>M: Current round prompt
        M-->>A: ChatResponse
        Note over A: doAfterCall
        opt Response has tool calls and is eligible for execution
            A->>T: executeToolCalls
            T->>B: Callback + authorization check
            B-->>T: Business result
            T-->>A: ToolExecutionResult
            Note over A: doGetNextInstructionsForToolCall
        end
    end
    Note over A: doFinalizeLoop (when loop terminates along advisor path)
    A-->>U: ChatClientResponse
```

Importantly, **each iteration is one model call**, which does not equate to one callback invocation. One assistant response may call no tools, one tool, or multiple tools in the same batch. Therefore, the count of `doBeforeCall`/`doAfterCall` invocations is not the number of tool executions.

## 2. Four Main Phases and the Next-Round History Hook

`ToolCallingAdvisor` provides five pairs of hooks, of which the first four correspond directly to this lesson's title:

| Phase | Blocking `.call()` | Streaming `.stream()` | Frequency and purpose |
|---|---|---|---|
| Loop initialization | `doInitializeLoop` | `doInitializeLoopStream` | Once before the first iteration; prepare request data |
| Before model call | `doBeforeCall` | `doBeforeStream` | Before each iteration; add/filter tools, options, context |
| After model response | `doAfterCall` | `doAfterStream` | After each iteration; observe response and tool-call intent |
| Loop finalization | `doFinalizeLoop` | `doFinalizeLoopStream` | Once on the loop completion path; aggregate/transform final response |
| Build next request | `doGetNextInstructionsForToolCall` | `doGetNextInstructionsForToolCallStream` | After tools run; choose messages sent in the next iteration |

There is no hook named `onBeforeToolExecution` or `onAfterToolExecution` in the list above. **`doBeforeCall` and `doAfterCall` wrap the model call, not directly each tool execution.** If you need to block before sending an email, transferring funds, or writing to a database, place authorization and confirmation in `ToolCallingManager`/callback/service, not solely inside `doBeforeCall`.

## 3. Exact Signatures of Blocking Hooks

As of Spring AI 2.1, the following methods are `protected` in `ToolCallingAdvisor` and may be overridden in a subclass:

```java
protected ChatClientRequest doInitializeLoop(
        ChatClientRequest request,
        CallAdvisorChain chain);

protected ChatClientRequest doBeforeCall(
        ChatClientRequest request,
        CallAdvisorChain chain);

protected ChatClientResponse doAfterCall(
        ChatClientResponse response,
        CallAdvisorChain chain);

protected ChatClientResponse doFinalizeLoop(
        ChatClientResponse response,
        CallAdvisorChain chain);

protected List<Message> doGetNextInstructionsForToolCall(
        ChatClientRequest request,
        ChatClientResponse response,
        ToolExecutionResult executionResult);
```

`doInitializeLoop` and `doBeforeCall` accept/return `ChatClientRequest`: this is where you can modify the prompt, tool options, or context in a controlled way. `doAfterCall` and `doFinalizeLoop` accept/return `ChatClientResponse`: this is where you observe or transform the response if genuinely needed. The fifth hook also receives tool execution results to build history for the next round.

**Safety rule:** if only observing, do not mutate request/response contents; always return the original object or call `super` to preserve the framework's baseline behavior.

## 4. Streaming Hook Signatures and Key Differences

The streaming path has corresponding method names:

```java
protected ChatClientRequest doInitializeLoopStream(
        ChatClientRequest request,
        StreamAdvisorChain chain);

protected ChatClientRequest doBeforeStream(
        ChatClientRequest request,
        StreamAdvisorChain chain);

protected ChatClientResponse doAfterStream(
        ChatClientResponse response,
        StreamAdvisorChain chain);

protected Flux<ChatClientResponse> doFinalizeLoopStream(
        Flux<ChatClientResponse> responseFlux,
        StreamAdvisorChain chain);

protected List<Message> doGetNextInstructionsForToolCallStream(
        ChatClientRequest request,
        ChatClientResponse response,
        ToolExecutionResult executionResult);
```

Two common sources of confusion:

- `doAfterStream` receives **a single `ChatClientResponse` aggregated from the iteration's chunks**, not a callback running per streaming delta. If you need to emit progress on each chunk, use an observing `StreamAdvisor` inside the loop or operate on the `Flux`.
- `doFinalizeLoopStream` accepts and returns **`Flux<ChatClientResponse>`**, not a single `ChatClientResponse`. You can use Reactor operators such as `doOnNext`, `doOnError`, and `doFinally`, but never call `block()` or actively `subscribe()` inside the hook.

A `ToolCallPart` appearing while the model streams partial arguments is a **partial chunk**, not a complete tool call yet. Do not execute callbacks from individual deltas; let `ToolCallingManager` process complete tool calls after the framework aggregates the response.

## 5. Initialization Hook: `doInitializeLoop`

The initialization hook runs before the first iteration of a **looping `ChatClient` call**, which does not mean it runs only once across an entire multi-HTTP-request conversation.

Suitable tasks:

- Initialize a correlation ID or request-scoped context configuration.
- Inspect catalog version configuration, tool strategy, or timeout for the current turn.
- Build a read-only view of callbacks permitted for the actor/tenant.
- Increment a "loop started" metric or create an observation span/record.
- Inject instructions guiding the model on how to search tools into the system prompt when using dynamic disclosure.

A real example from Spring AI is `ToolSearchToolCallingAdvisor`: it overrides `doInitializeLoop` to build a tool index and add search instructions, then uses `doBeforeCall` to expose the discovered tool set.

Do not perform business side effects like sending invoices or cancelling orders in this hook. At this stage there is not yet evidence that the model requested a specific action, let alone user confirmation.

## 6. Pre-Iteration Hook: `doBeforeCall`

`doBeforeCall` runs **before the current iteration's request goes down to `ChatModel`**. It can be used to update information that changes between rounds:

- Expose only the `ToolCallback`s permitted under the current policy.
- Select tool schemas based on workflow state or catalog snapshot.
- Update options such as validated token limits or metadata.
- Add static system instructions suited to the task.
- Check the overall request deadline before making another model call.

Example scenario: in the first iteration, the model only sees lookup tools. After a tool returns data, a policy engine may expose a draft-creation tool. Even then, **never add write tools to the request merely because the model suggests "I need permission"**; policy must be grounded in server-verified actor, session, permissions, and use case.

If changing tool options in the hook, ensure the definitions seen by the model match the callbacks executed by the resolver/manager. A stale `ToolDefinition` paired with an incompatible callback version can misparse arguments or cause unintended actions.

## 7. Post-Iteration Hook: `doAfterCall`

`doAfterCall` sees the model's response for the just-completed iteration. Suitable work:

- Count how many tool calls the model **proposed**.
- Record model latency, token usage for that response turn, or finish reason.
- Validate response structure before the loop continues.
- Write sanitized audit metadata about tool-call intent.
- Classify model/provider errors per policy without silently swallowing failures.

Do not record `tool-executed=true` simply because `response.chatResponse().hasToolCalls()` is `true`: at this point the manager may not have been invoked yet. Tool calls can still be blocked by confirmation, limit exhaustion, missing matching callbacks, or failures before the service runs.

For instance, if an assistant message contains two tool calls, `doAfterCall` may count two **requests**. However, if one tool requires confirmation, Spring AI 2.1 can pause the entire batch before running any callback. To measure actual executions, instrument `ToolCallingManager`, the callback, or the business service.

## 8. Finalization Hook: `doFinalizeLoop`

`doFinalizeLoop` processes `ChatClientResponse` after the advisor determines the loop has terminated along its execution flow. This is the right place to:

- Emit metrics for a completed conversation turn.
- Attach summary metadata or transform the final response if the API contract requires it.
- Mark completion state in a request tracker.
- Record an end milestone for tracing.

**Do not confuse the finalize hook with Java `finally`.** When the provider throws an exception, a callback fails unhandled, a subscriber cancels streaming, or the process crashes, do not assume `doFinalizeLoop` always ran. If the system needs cleanup on errors or cancellation, use `try/finally` at the appropriate blocking boundary and `Flux.doFinally(...)` or Reactor lifecycle management for streaming.

Beyond a normal final answer, `ToolCallingAdvisor` may terminate early due to `returnDirect=true`, a confirmation request, or tool call limits. Inspect finish reason, response metadata, and actual conditions to distinguish **success**, **pending approval**, **limit reached**, and **failure**. A `finalize` event alone does not confirm that all side effects completed.

## 9. Fifth Hook: History for the Next Round

`doGetNextInstructionsForToolCall(...)` runs after `ToolCallingManager` produces `ToolExecutionResult`; it selects the message list to send in the next iteration. This is a dedicated extension point, not a replacement for the four main lifecycle hooks.

Default behavior depends on `conversationHistoryEnabled`:

| Configuration | Data sent to the chain on the next round | Best suited for |
|---|---|---|
| `true` (default) | Full history of the current loop: user, assistant tool call, and tool response | Loop retains history itself; memory sits outside the loop |
| `false` | Only system message and latest tool response per advisor contract | Memory advisor sits inside the loop and handles saving/loading history |

```java
@Override
protected List<Message> doGetNextInstructionsForToolCall(
        ChatClientRequest request,
        ChatClientResponse response,
        ToolExecutionResult result) {

    List<Message> messages = super.doGetNextInstructionsForToolCall(
            request, response, result);
    audit.record("next-iteration-history", messages.size());
    return messages;
}
```

Never drop the assistant tool-call message or alter tool-call IDs when constructing history; many providers require every tool call to have a matching tool response. If summarization or compaction is needed, use a session/memory component capable of preserving tool-pair integrity rather than arbitrarily slicing between an assistant tool call and its tool result.

## 10. Subclass Example Recording the Four Blocking Hooks

The following example uses a `ToolCallingAdvisor` subclass to record events at the four lifecycle points. `LoopAuditSink` is an application interface that intentionally accepts only phase and tool call count so sensitive arguments or results are not leaked.

```java
public interface LoopAuditSink {
    void record(String phase, int count);
}

public final class AuditedToolCallingAdvisor extends ToolCallingAdvisor {

    private final LoopAuditSink audit;

    public AuditedToolCallingAdvisor(
            ToolCallingManager manager,
            LoopAuditSink audit) {

        this(
                manager,
                response -> response != null && response.hasToolCalls(),
                ToolCallingAdvisor.DEFAULT_ORDER,
                true,
                audit);
    }

    public AuditedToolCallingAdvisor(
            ToolCallingManager manager,
            ToolExecutionEligibilityChecker checker,
            int order,
            boolean conversationHistoryEnabled,
            LoopAuditSink audit) {

        super(
                manager,
                checker,
                order,
                conversationHistoryEnabled);
        this.audit = audit;
    }

    @Override
    protected ChatClientRequest doInitializeLoop(
            ChatClientRequest request,
            CallAdvisorChain chain) {
        audit.record("loop-initialized", 0);
        return super.doInitializeLoop(request, chain);
    }

    @Override
    protected ChatClientRequest doBeforeCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {
        audit.record("before-model-call", 0);
        return super.doBeforeCall(request, chain);
    }

    @Override
    protected ChatClientResponse doAfterCall(
            ChatClientResponse response,
            CallAdvisorChain chain) {

        int requestedCalls = 0;
        if (response.chatResponse() != null
                && response.chatResponse().hasToolCalls()) {
            requestedCalls = response.chatResponse()
                    .getResult()
                    .getOutput()
                    .getToolCalls()
                    .size();
        }

        audit.record("after-model-call", requestedCalls);
        return super.doAfterCall(response, chain);
    }

    @Override
    protected ChatClientResponse doFinalizeLoop(
            ChatClientResponse response,
            CallAdvisorChain chain) {
        audit.record("loop-finalized", 0);
        return super.doFinalizeLoop(response, chain);
    }
}
```

`AuditedToolCallingAdvisor` inherits the `ToolAdvisor` marker from `ToolCallingAdvisor`, making it the loop owner. The short constructor uses the default checker and retains internal conversation history; the full constructor accepts values from a builder. You do not need to invoke `ToolCallingManager` manually in any hook in this example because the base class executes it according to the lifecycle.

Imports and the `LoopAuditSink` implementation are omitted; the sink interface should have a thread-safe implementation that does not throw exceptions merely because the metrics backend is unavailable. In production, audit events also need a server-generated trace/request ID to distinguish concurrent requests.

## 11. Registering the Subclass Without Creating Two ToolAdvisors

Pass the subclass into `ChatClient` in place of the auto-registered advisor:

```java
@Configuration(proxyBeanMethods = false)
public class ChatClientConfiguration {

    @Bean
    ChatClient assistantChatClient(
            ChatModel chatModel,
            ToolCallingManager toolCallingManager,
            LoopAuditSink auditSink) {

        AuditedToolCallingAdvisor advisor =
                new AuditedToolCallingAdvisor(toolCallingManager, auditSink);

        return ChatClient.builder(chatModel)
                .defaultAdvisors(advisor)
                .build();
    }
}
```

In Spring AI 2.1, `DefaultChatClient` enforces the invariant **each advisor chain has exactly one `ToolAdvisor`**. When it detects a subclass of `ToolCallingAdvisor`, it does not add the default `ToolCallingAdvisor`. If two custom `ToolAdvisor`s are registered simultaneously, the chain fails fast instead of silently running two loops and producing duplicate side effects.

If you only need observation without changing the lifecycle, **do not create a subclass**. A standard `CallAdvisor`/`StreamAdvisor` ordered inside the loop is usually simpler and less prone to conflict (see section 14).

## 12. Equivalent Hooks in Streaming

When supporting `.stream()`, override the corresponding `*Stream` hooks. Do not assume blocking hooks are invoked on the reactive path.

```java
@Override
protected ChatClientRequest doInitializeLoopStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {
    audit.record("stream-initialized", 0);
    return super.doInitializeLoopStream(request, chain);
}

@Override
protected ChatClientRequest doBeforeStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {
    audit.record("before-model-stream", 0);
    return super.doBeforeStream(request, chain);
}

@Override
protected ChatClientResponse doAfterStream(
        ChatClientResponse response,
        StreamAdvisorChain chain) {
    audit.record("after-aggregated-iteration", 0);
    return super.doAfterStream(response, chain);
}

@Override
protected Flux<ChatClientResponse> doFinalizeLoopStream(
        Flux<ChatClientResponse> responseFlux,
        StreamAdvisorChain chain) {

    return super.doFinalizeLoopStream(responseFlux, chain)
            .doFinally(signal ->
                    audit.record("stream-finished-" + signal, 0));
}
```

This snippet complements the subclass in section 10 rather than being a standalone class. `doFinally` can run when the publisher completes, errors, or cancels. If auditing requires durable persistence, design it asynchronously and avoid blocking the Reactor event loop; never call `.block()` inside an advisor.

A cold publisher can be subscribed to multiple times. Do not store per-subscription counters in mutable fields of a singleton advisor. If you need isolated round counts or total duration, scope state per request/subscription, or use an appropriate tracing context and a thread-safe store cleaned up at terminal state.

## 13. Customizing the Builder and Auto-Configuration Integration

Spring AI 2.1 provides a builder for `ToolCallingAdvisor`:

```java
ToolCallingAdvisor advisor = ToolCallingAdvisor.builder()
        .toolCallingManager(toolCallingManager)
        .advisorOrder(ToolCallingAdvisor.DEFAULT_ORDER)
        .conversationHistoryEnabled(true)
        .build();
```

The builder also has `toolExecutionEligibilityChecker(...)` and `disableInternalConversationHistory()`. In systems needing a subclass while preserving Spring Boot configurability, you can extend `ToolCallingAdvisor.Builder<T>` with your subclass builder. Protected getters such as `getToolCallingManager()` and `isConversationHistoryEnabled()` assist in constructing the instance.

Example builder skeleton:

```java
public static class Builder<T extends Builder<T>>
        extends ToolCallingAdvisor.Builder<T> {

    private LoopAuditSink audit;

    public T audit(LoopAuditSink sink) {
        this.audit = sink;
        return self();
    }

    @Override
    public AuditedToolCallingAdvisor build() {
        return new AuditedToolCallingAdvisor(
                getToolCallingManager(),
                getToolExecutionEligibilityChecker(),
                getAdvisorOrder(),
                isConversationHistoryEnabled(),
                audit);
    }
}
```

This is the builder skeleton for the subclass in section 10, calling the full five-parameter constructor. If you only need the short constructor, no custom builder is necessary. When creating a builder subclass for auto-configuration, you must implement `newCopy()` and `copy()` so copies retain custom fields such as `audit`. Omitting this can lose configuration when `DefaultChatClient` copies the builder per request.

Spring Boot auto-configuration provides an extension point for a `ToolCallingAdvisor.Builder<?>` bean; when the user supplies a custom builder, the default configuration uses it. Only add a custom builder when you truly need to change the loop application-wide. If only a single dedicated client needs hooks, configuring `.defaultAdvisors(...)` as in section 11 is usually clearer.

## 14. When Only Observing, Use an Advisor **Inside** the Tool Loop

If the goal is solely emitting progress or recording per-turn metrics, you can keep the default `ToolCallingAdvisor` and add a `CallAdvisor`/`StreamAdvisor` with an order **greater than** `ToolCallingAdvisor.DEFAULT_ORDER`.

```java
public final class IterationObserver implements CallAdvisor, StreamAdvisor {

    private final LoopAuditSink audit;

    public IterationObserver(LoopAuditSink audit) {
        this.audit = audit;
    }

    @Override
    public String getName() {
        return "iterationObserver";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {
        audit.record("model-iteration-start", 0);
        ChatClientResponse response = chain.nextCall(request);
        audit.record("model-iteration-finished", 0);
        return response;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {
        return chain.nextStream(request)
                .doOnNext(chunk -> audit.record("stream-chunk", 1));
    }
}
```

This observing advisor does **not** implement `ToolAdvisor` and does **not** call `ToolCallingManager`. It simply wraps each model iteration. When registered on `ChatClient`, the default `ToolCallingAdvisor` still owns tool execution:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(new IterationObserver(auditSink))
        .build();
```

With streaming, an observer inside the loop can see chunks that an outer caller never receives, such as tool-call messages; partial argument deltas are emitted directly depending on the provider. Do not read sensitive data from chunks and forward it unchecked to the UI.

## 15. Advisor Order Determines Hook Observation Scope

Spring AI orders advisors by `getOrder()`; **smaller** values run in the outer ring and **larger** values run in the inner ring. With the default Spring AI 2.1 configuration:

| Advisor | Relative order | How often does it observe? |
|---|---:|---|
| `SessionTurnAdvisor` | `HIGHEST_PRECEDENCE + 200` | Once per `ChatClient` turn, outside the loop |
| `ToolCallingAdvisor` | `HIGHEST_PRECEDENCE + 300` | Owns the model/tool loop |
| Observer advisor in example above | `HIGHEST_PRECEDENCE + 400` | Once per model iteration, inside the loop |
| `SessionMemoryAdvisor` | `HIGHEST_PRECEDENCE + 1000` | Every model iteration, loads/saves session history |

```mermaid
flowchart TD
    A[ChatClient Application] --> B[SessionTurnAdvisor / outer observer - +200]
    B --> C[ToolCallingAdvisor - +300]
    C --> D[IterationObserver - +400]
    D --> E[SessionMemoryAdvisor - +1000]
    E --> F[ChatModel]
    C -->|Model/tool loop| D
```

Orders +200/+300/+400/+1000 illustrate defaults only; not every application has all of these advisors. If you change `ToolCallingAdvisor` order, adjust observer order accordingly. An observer outside the loop sees only the final response, not all intermediate rounds.

The legacy `ChatMemory`/`MessageChatMemoryAdvisor` APIs are deprecated in Spring AI 2.1; new applications should use Session Memory. Coordinate `conversationHistoryEnabled` with any memory advisor inside the loop to avoid sending duplicate history. When `DefaultChatClient` auto-registers the tool advisor, the framework handles some memory coordination automatically; with a manually constructed subclass, design this configuration explicitly.

## 16. ToolSearchToolCallingAdvisor: A Practical Hook Example

An application with hundreds of tools does not want to put all definitions into the prompt upfront. `ToolSearchToolCallingAdvisor` is a `ToolCallingAdvisor` subclass using progressive tool disclosure:

1. In `doInitializeLoop`/`doInitializeLoopStream`, it indexes callbacks and prepares tool search instructions.
2. In `doBeforeCall`/`doBeforeStream`, it exposes only the discovered tools for the current iteration.
3. When the model calls a discovered business tool, the base loop still invokes `ToolCallingManager` to execute it.
4. Remaining hooks are inherited to preserve the execution cycle and history handling.

This clearly shows that hooks are used to **adjust the tool surface visible to the model** without replacing the default manager. If doing something similar for per-tenant catalogs, filter and authorize by actor before indexing/disclosing, then re-verify permissions inside the callback when the tool executes.

## 17. ToolExecutionEligibilityChecker Differs from Authorization

`ToolExecutionEligibilityChecker` is configured on the builder; by default it checks whether `ChatResponse` has tool calls:

```java
ToolExecutionEligibilityChecker checker = response ->
        response != null && response.hasToolCalls();

ToolCallingAdvisor advisor = ToolCallingAdvisor.builder()
        .toolExecutionEligibilityChecker(checker)
        .build();
```

A custom checker can add provider-specific `finishReason` conditions. However, the checker only decides **whether the loop enters the tool-call handling branch**, not whether the user is authorized to call `cancelOrder` or `transferMoney`.

Never use a predicate over model text as the sole authorization boundary. Permission, tenant, resource, confirmation, quota, and idempotency policies must still be enforced in `ToolCallingManager` and services.

## 18. Loop Limits, Deadlines, and Budgets

A loop can span multiple model calls. Hooks are useful for collecting iteration counts, latency, and token usage, but you should not enforce termination by deleting tool calls from the response or dropping messages to "exit the loop". Doing so can produce invalid history.

In Spring AI 2.1, tool call limits can be configured on `ToolCallingManager`:

```java
ToolCallingManager manager = ToolCallingManager.builder()
        .maxCallsPerTool(20)
        .maxTotalToolCalls(80)
        .onLimitExceeded(ToolCallLimitBehavior.THROW)
        .build();
```

When limits are reached, the framework handles them per `ToolCallLimitBehavior` and preserves information about already-executed calls according to the version contract. In addition, the application should enforce end-to-end deadlines, token/cost caps, and per-actor/tenant rate limits.

Do not use `doAfterCall` to automatically retry a mutating tool after a timeout without an operation ID or idempotency; the result may have committed without returning. If complex pause, resume, or approval workflows are required, consider Tool Call Confirmation, service orchestration, or an appropriate user-controlled loop.

## 19. Exceptions, Cancellation, and `returnDirect`

Exit paths are not all identical:

| Exit path | What happens | What to observe |
|---|---|---|
| Model gives final answer, no tool call | Advisor stops naturally | Final response and total iteration count |
| Tool result `returnDirect=true` | Returns tool result directly to caller; no more model round | Business result exists, not necessarily a new model answer |
| Tool call requires confirmation | Manager pauses batch before running tools | Paused reply and pending decision keys; do not mark tools executed |
| Tool limit exceeded | Advisor/manager returns error or stops per behavior | Finish reason, partial results, and workflow state |
| Provider or callback throws exception | Request may fail before normal finalize step | Metrics/error handler outside loop and cause chain |
| Streaming subscriber cancels | Publisher is cancelled | `doFinally(CANCEL)`, release subscription resources |

`returnDirect` takes effect for a batch when all invoked tools are configured to return directly; if any tool is not `returnDirect`, the manager may send results back to the model as usual. Confirmation is an application approval request, not a successful tool result.

If a tool callback fails, `ToolExecutionExceptionProcessor` handles the wrapped error per contract; post-model-call hooks do not replace that exception processor. For authorization errors or critical failures, fail closed and never silently convert them into a success message just to exit the loop.

## 20. Per-Request State and Thread Safety

A `ToolCallingAdvisor` is typically reused across many requests. Never store round counts, `actorId`, `tenantId`, latest tool call, or mutable request history in unsynchronized bean fields:

```java
// Unsafe if the advisor is shared across requests.
private int currentRound;
private String currentActorId;
```

Safer solutions:

- Create request-scoped context/trace IDs at the authenticated boundary.
- Use `ChatClientRequest`/advisor context or a store keyed by request/trace ID to retain required metadata.
- Use thread-safe metric counters for aggregate totals, but do not treat them as per-conversation state.
- With Reactor, keep state per subscription (`Flux.defer`, Reactor Context) if needed and clean up in `doFinally`.
- Never share mutable `ToolContext` maps across requests or tenants.
- Do not rely on thread-local `SecurityContextHolder` as the sole security source if streaming/async paths may switch threads.

If you need to know whether tools completed, instrument the callback/service. Pre/post model hooks cannot reliably count actual mutations, especially when a batch contains multiple tools or tools run in parallel.

## 21. Testing Lifecycle Hooks

A fake model can return in sequence: one response with a tool call, then one response without tool calls. Use an audit sink to record phases and verify ordering, while spying on callbacks to verify how many times the service ran.

| Test case | Expectation |
|---|---|
| No tool call | Initialize once, before/after one round, finalize on completion path |
| One tool call then final answer | Initialize once; before/after two iterations; callback once; finalize once |
| Two tool calls in one response | `doAfterCall` counts two requests but only one model iteration |
| Multiple tool rounds | Before/after run per model call; history is maintained properly |
| `returnDirect=true` | No next model turn; direct result goes to caller |
| Tool requires confirmation | No callback has run; response contains pending decision metadata |
| Callback error | Exception/error policy applies properly; do not rely on finalize as sole cleanup |
| Observer order +400 | Observer is invoked each iteration, does not call manager itself |
| Outer observer order +200 | Observer sees only final turn, must not count per iteration |
| Streaming | `doAfterStream` receives aggregated response; finalize hook receives Flux |
| Streaming cancel | `doFinally` receives CANCEL; no request state retained in singleton |
| Two concurrent users | Never mixes actor, session, counters, or tool definitions across requests |
| Two `ToolAdvisor`s | Chain creation fails fast; no duplicate execution |

Example assertion pseudocode for one tool round:

```java
// Fake ChatModel: response 1 has one tool call;
// response 2 returns final answer. LoopAuditSink is a spy/stub.

String answer = client.prompt()
        .user("What status is order ORD-2048 in?")
        .tools(orderTools)
        .call()
        .content();

verify(audit, times(1)).record("loop-initialized", 0);
verify(audit, times(2)).record("before-model-call", 0);
verify(audit, times(1)).record("after-model-call", 1);
verify(audit, times(1)).record("after-model-call", 0);
verify(audit, times(1)).record("loop-finalized", 0);
verify(orderService, times(1)).getOrderStatus("ORD-2048");
```

This is a test skeleton; imports, fake model, and tool fixture setup are omitted. When testing streaming, verify `complete`, `error`, and `cancel` signals as well; do not merely mock `Flux.just(...)` and assume every real request follows the same schedule.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating `doAfterCall` as a post-callback hook | Audit falsely records a completed transaction | Count tool intent here; measure execution in manager/service |
| Using `doInitializeLoop` as one-time setup for an entire session | Second request is not initialized as expected | Understand the scope is one loop/`ChatClient` invocation |
| Overriding only blocking hooks | `.stream()` is not instrumented like `.call()` | Override the matching `*Stream` hook pair |
| Assuming `doAfterStream` runs per chunk | Missing progress events | Use a `StreamAdvisor` inside the loop or Flux operators |
| Using `doFinalizeLoop` as unconditional cleanup | Resource leaks on exceptions/cancellation | Use `finally`, Reactor `doFinally`, or dedicated lifecycle handlers |
| Adding a custom `ToolAdvisor` alongside another default advisor | Ownership conflict or double execution | Keep exactly one `ToolAdvisor` |
| Observing iterations with an advisor outside the loop | Sees only final response | Choose order greater than `ToolCallingAdvisor.DEFAULT_ORDER` |
| Logging full arguments/results | Exposes PII, tokens, or secrets | Use minimal metadata, masking/hashing |
| Editing history while dropping tool responses | Provider rejects prompt or model reasons poorly | Keep assistant tool calls and tool responses paired |
| Keeping `currentRound` in a singleton field | Race conditions across concurrent requests | Keep per-request/subscription state and thread-safe metrics |
| Using hooks to bypass permission checks | Write tools may execute unintentionally | Enforce authorization/confirmation in manager and business service |
| Leaving tool loops unbounded | Excessive tool calls and rising cost | Configure manager call limits and end-to-end request deadlines |

## 23. Checklist When Extending ToolCallingAdvisor

- Determined whether subclass hooks are needed or an observing advisor inside the loop is sufficient.
- Confirmed Spring AI 2.1 version and blocking/streaming hook signatures.
- `doInitializeLoop` performs only per-invocation initialization and stores no user state in a singleton.
- `doBeforeCall` adjusts tools/options strictly according to verified server-side policies.
- `doAfterCall` records model responses/tool-call intent without inferring callbacks executed.
- `doFinalizeLoop` handles final results per contract; separate cleanup exists for exceptions/cancellation.
- If overriding `doGetNextInstructionsForToolCall`, tool call/result pairs and memory semantics remain intact.
- For streaming, never block/subscribe inside hooks, and understand `doAfterStream` receives an aggregated response.
- Exactly one `ToolAdvisor` exists in the chain; standard observers do not implement this marker.
- Advisor order matches whether observation should occur per turn or per iteration.
- `conversationHistoryEnabled` is intentionally coordinated with Session Memory/`MemoryAdvisor`.
- Mutating tools still enforce authorization, confirmation, idempotency, and impact limits in services.
- Loop, timeout, callback count, and cost limits are configured; metrics contain no sensitive data.
- Unit/integration tests cover single-round, multi-round, returnDirect, confirmation, errors, streaming, and concurrency.

## 24. References

- [Spring AI 2.1 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): five hook pairs, builder, advisor ordering, subclassing, and termination paths.
- [Spring AI 2.1 — ToolCallingAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/ToolCallingAdvisor.html): blocking/streaming signatures of protected methods.
- [Spring AI 2.1 — ToolCallingAdvisor.Builder Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/ToolCallingAdvisor.Builder.html): constructor/builder fields, copy semantics, and getters for subclasses.
- [Spring AI 2.1 — Recursive Advisors](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html): advisor loop, `CallAdvisorChain.copy(this)`, and usage accumulation.
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): manager/callback, streaming partials, Tool Call Limits, and execution boundaries.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionTurnAdvisor`/`SessionMemoryAdvisor` outside/inside the loop and history preservation.
- [Spring AI 2.1 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html): pausing before execution, allow/deny decisions, and safe resumption.

Understanding the lifecycle lets an application extend `ToolCallingAdvisor` without rewriting the tool loop. **Initialize once, intervene before/after each model call, and finalize when the loop ends** are the four core points; the next-instructions hook manages history between rounds. Regardless of which hook you use, verifying permissions, executing callbacks, and safeguarding business side effects remain the application's responsibility.
