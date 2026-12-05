# Injecting Policy, Observing, or Adjusting the Tool Set Between Rounds

In a Spring AI application, a model may request a tool call, receive the result, and then request another tool. For example, a sales support assistant calls `findCustomer` to identify the customer, calls `listOrders` to fetch orders, and finally proposes `refundOrder`. Between model calls, the application may want to record progress for the UI, restrict which tools the model sees, adjust budgets, evaluate policies, or pause for confirmation.

**Advisors** are a suitable extension point for those needs. In Spring AI 2.1.0, `ToolCallingAdvisor` holds the model–tool loop inside the advisor chain. It sends tool definitions to the model, receives an `AssistantMessage` with tool calls, hands off to `ToolCallingManager` to execute callbacks, appends `ToolResponseMessage`, and calls the model again until a final answer is reached. Advisors placed **inside** the loop can observe each model round; `ToolCallingAdvisor` hooks allow customizing before/after each round without rewriting the loop.

However, one boundary must be kept: **observation** is not **authorization**. An advisor that only logs or modifies the tool list in the prompt cannot replace checks for permissions, schemas, business state, idempotency, and human confirmation right before a callback produces a side effect. This article explains how to choose extension points by responsibility and implement controls following the safety principles of the `SPRING_AI_TOOL_CALLING` module.

## 1. Distinguishing User Turn, Model Round, and Tool Call Batch

A **user turn** runs from when the application receives a question until it replies or pauses. Within one turn there can be multiple **model rounds**; each round is one model call. One round may contain multiple **tool calls** in the same `AssistantMessage`.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Advisor chain
    participant M as ChatModel
    participant T as ToolCallingManager
    participant B as Business service

    U->>A: User wants to look up and refund
    A->>M: Round 1: read-only tools only
    M-->>A: findCustomer + listOrders
    A->>T: Execute read batch
    T->>B: Query data under permissions
    B-->>T: Customer and Orders
    T-->>A: ToolResponseMessage
    A->>M: Round 2: history + allowed tool set
    M-->>A: Proposes refundOrder
    Note over A,T: Policy/confirmation before side effect
    A->>T: Request confirmation or deny per policy
    T-->>A: Paused reply or valid result
    A->>M: Next round if tool result exists
    M-->>A: Final answer
    A-->>U: Result / approval request
```

In this example, "allowing `refundOrder` to appear in round 2" is a **tool exposure** decision. "Whether the actor is actually permitted to refund this order" is **authorization** in the service. "Whether the user agreed to the exact amount and target" is **confirmation**. These three are related but distinct.

| Action | When | Suitable place |
| --- | --- | --- |
| Record each model request/response | Before/after each round | `CallAdvisor`/`StreamAdvisor` placed inside the loop |
| Filter/add callbacks before next model round | Before sending round prompt | `ToolCallingAdvisor.doBeforeCall` / `doBeforeStream` |
| Initialize index/catalog for a turn | When starting the tool loop | `doInitializeLoop` / `doInitializeLoopStream` |
| Record total tokens, latency, and outcome | When the turn finishes | `doFinalizeLoop` / `doFinalizeLoopStream` or outer advisor |
| Verify actor has permission for resource | Right before execution and in service | `ToolCallback` decorator / service authorization |
| Ask user to approve side effect | Before any call in the batch runs | `ToolCallConfirmationPolicy` in `ToolCallingManager` |
| Block exceeding tool call count limits | Before/at execution time | Tool-call limits in `ToolCallingManager` |
| Customize ordering, retries, or loop exit | Per application needs | Custom `ToolCallingAdvisor`/manual orchestration, with bounded controls |

## 2. Advisor Position Determines Running Once vs. Every Round

Spring AI orders advisors via `getOrder()`: **smaller values run first**. The execution chain behaves like a stack: an advisor running first on the request receives the response last.

`ToolCallingAdvisor.DEFAULT_ORDER` in Spring AI 2.1.0 is `Ordered.HIGHEST_PRECEDENCE + 300`. Advisors with a **smaller** order sit *outside* the loop; advisors with a **larger** order sit *inside* the loop and are re-invoked on every iteration when `ToolCallingAdvisor` invokes the downstream chain.

```mermaid
flowchart TD
    A[Application request] --> B[Outer advisor - order +200]
    B --> C[ToolCallingAdvisor - order +300]
    C --> D[Inner advisor - order +400]
    D --> E[ChatModel]
    E --> D
    D --> F{Model has tool calls?}
    F -- Yes --> G[ToolCallingManager executes and appends history]
    G --> C
    C --> D
    F -- No --> H[ToolCallingAdvisor finishes]
    H --> B
    B --> I[Response returned to caller]
```

Simplified diagram of the sync flow. `ToolCallingAdvisor` is a recursive advisor: it re-invokes a copy of the chain containing only downstream advisors (e.g., `CallAdvisorChain.copy(this)`). Upstream advisors do not re-run on each round. For streaming, the same principle applies using `StreamAdvisorChain` and `Flux`.

**Practical rule:** an advisor that validates the initial request or attaches a correlation ID once should sit outside; an advisor that measures each model round and observes tool intentions should sit inside. If two advisors share the same order, their relative order is not guaranteed; use distinct values whenever ordering affects outcomes.

A configuration option:

```properties
# Order of the ToolCallingAdvisor auto-registered by ChatClient.
spring.ai.chat.client.tool-calling.advisor-order=-2147483348
```

This number equals `Integer.MIN_VALUE + 300`; in code, use `ToolCallingAdvisor.DEFAULT_ORDER` instead of hard-coding it. Only change this property when arranging advisors around the loop; do not tweak ordering arbitrarily when memory, RAG, or tracing depend on it.

## 3. Spring AI 2.x: Only One ToolAdvisor

In Spring AI 1.x, the model adapter drove the tool loop itself. Starting in Spring AI 2.x, `ChatClient` auto-registers `ToolCallingAdvisor` by default and moves the tool calling loop into the advisor chain. Calling `ChatModel` directly only returns a response containing tool calls; it does **not** execute callbacks automatically.

`ToolCallingAdvisor` implements `CallAdvisor`, `StreamAdvisor`, and the `ToolAdvisor` marker interface. `DefaultChatClient` ensures there is **only one** `ToolAdvisor` in a chain:

- If only adding standard observing advisors, keep the auto-registered advisor.
- If manually registering one custom `ToolCallingAdvisor`, it replaces the default advisor.
- If two custom `ToolAdvisor`s are registered, the application fails fast to prevent a tool call from running twice.
- Do not disable auto-registration merely to log each round; placing a `CallAdvisor`/`StreamAdvisor` inside is sufficient.

Wiring pattern when a custom manager is desired:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.model.tool.ToolCallingManager;

ToolCallingManager manager = ToolCallingManager.builder().build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(ToolCallingAdvisor.builder()
                .toolCallingManager(manager)
                .build())
        .build();
```

In Spring Boot, if a `ToolCallingManager` bean already exists with the application's confirmation/limits/observability policies, use the **same instance** both where the advisor is constructed and where pending calls awaiting confirmation are resumed. If constructing a manager manually with the builder, configure all required policies and observations rather than accidentally omitting auto-configured defaults.

## 4. Observing Each Round with a Lightweight Advisor

For logging and progress events, there is no need to subclass `ToolCallingAdvisor`. An advisor at order `DEFAULT_ORDER + 100` can observe every time the model is called. Inspect the response from `chain.nextCall(request)` and record only safe metadata.

```java
import java.util.List;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import reactor.core.publisher.Flux;

public final class ToolRoundObservingAdvisor implements CallAdvisor, StreamAdvisor {

    private final RoundEventSink events;

    public ToolRoundObservingAdvisor(RoundEventSink events) {
        this.events = events;
    }

    @Override
    public String getName() {
        return "ToolRoundObservingAdvisor";
    }

    @Override
    public int getOrder() {
        return ToolCallingAdvisor.DEFAULT_ORDER + 100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        events.modelRoundStarted(request.context());
        ChatClientResponse response = chain.nextCall(request);
        events.modelRoundCompleted(
                request.context(), toolNames(response));
        return response;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {

        return Flux.defer(() -> {
            events.modelRoundStarted(request.context());
            return chain.nextStream(request)
                    .doOnNext(chunk ->
                            events.modelChunkObserved(request.context(), chunk))
                    .doOnComplete(() ->
                            events.modelRoundStreamFinished(request.context()));
        });
    }

    private List<String> toolNames(ChatClientResponse response) {
        if (response.chatResponse() == null
                || response.chatResponse().getResult() == null) {
            return List.of();
        }

        return response.chatResponse().getResult().getOutput()
                .getToolCalls().stream()
                .map(call -> call.name())
                .toList();
    }
}
```

`RoundEventSink` is an application-defined interface: it receives events and forwards them to Micrometer, audit logs, or SSE/WebSocket. During streaming, `modelChunkObserved` should process only filtered metadata/chunks; never write raw tokens, JSON arguments, or customer PII to default logs.

Wiring:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(new ToolRoundObservingAdvisor(events))
        .defaultTools(readOnlyTools)
        .build();
```

`ToolCallingAdvisor` is auto-registered outside the observing advisor. Every model round passes through the observer. For streaming, chunks before aggregation may only be fragments of arguments; never treat a partial chunk as a complete tool call. Rely on Spring AI's aggregation mechanism if you want to display complete tool calls at the end of a round.

## 5. What to Record and What Not to Record

From a tool calling loop, you can collect:

| Information | Benefit | How to protect |
| --- | --- | --- |
| `conversationId`/`correlationId` | Correlate rounds and tool events | Use server-issued IDs, do not put tokens in logs |
| `roundIndex` | Inspect model round count | Bind per request, never use mutable fields in singletons |
| Tool name | Track which tools were proposed | Only names from approved registry |
| Number of tool calls in batch | Detect abnormal workloads | Do not log full arguments |
| Model latency/token usage | Cost analysis | Measure per round, avoid mis-summing cumulative tokens |
| Tool execution latency/outcome | Identify slow/failing dependencies | Use tool manager/decorator observations |
| Policy decision | Audit allow/deny/needs approval | Log decision code, not secret entitlement details |
| Return-direct/finish reason | Explain why the loop stopped | Use low-cardinality bounded values |

A per-round observer sees the **model** response in the inner chain, not necessarily the **executed result** of callbacks. Tool execution happens afterward in `ToolCallingAdvisor`/`ToolCallingManager`. To accurately measure callback execution duration, inputs/outputs, and exceptions, use built-in observations or a decorator wrapping `ToolCallback` — do not infer tool success solely from a tool name appearing.

Spring AI includes Micrometer observations for tool execution and advisor processing. Sensitive argument/result payloads are not exported in full as span attributes by default; enable only with clear PII policies, log access controls, and retention rules.

## 6. Choosing an Extension Point by Intervention Level

There are three common levels of extension:

**Level 1 — An observing advisor inside the loop.** If you only need per-round measurements, stream progress, or reading requests/responses, use `CallAdvisor`/`StreamAdvisor` without replacing the tool loop. This is the lowest-risk option.

**Level 2 — A custom `ToolCallingAdvisor`.** If you need to swap the tool catalog before each model call, store per-turn state, inject context, or adjust conversation history, subclass the advisor and override hooks. Retain Spring AI's loop logic.

**Level 3 — Manual orchestration or custom `ToolCallingManager`.** If you must coordinate side effects in a workflow, external approvals, special batching, or complex transactions, use the controlled execution APIs. This requires the application to manage message history, tool limits, return-direct, exceptions, and streaming itself.

| Need | Suitable approach | Avoid doing |
| --- | --- | --- |
| Audit model intent proposing tool calls | Inner observer or `doAfterCall` | Logging full arguments/PII to console |
| Narrow tool definitions seen by model | Per-request tool registry or `doBeforeCall` | Relying on prompt "do not call forbidden tools" |
| Change catalog once more data is fetched | Custom advisor with per-session catalog | Storing open tools per user in a singleton field |
| Block a write operation by permission | Service guard + callback decorator | Only hiding the tool from prompt and skipping authorization |
| Wait for human approval | `ToolCallConfirmationPolicy`/`ToolCallDecisions` | Accepting `approved=true` from model as proof |
| Count budget per round | Inner advisor + manager call limits | Limiting only prompt token count |
| Edit history per round | `doGetNextInstructionsForToolCall` hook when truly needed | Stripping assistant tool call while keeping tool response |
| Bypass default loop and orchestrate manually | `AdvisorParams.toolCallingAdvisorAutoRegister(false)` | Registering two `ToolAdvisor`s simultaneously |

The core design principle is placing controls where sufficient context exists: the advisor sees model requests/responses; callbacks and services know identity, resources, and business rules; transactions know real state at side-effect time.

## 7. Hook Lifecycle of ToolCallingAdvisor

Spring AI 2.1.0 exposes protected hooks. A subclass can override the corresponding sync and stream hooks:

| Sync hook | Stream hook | Timing and purpose |
| --- | --- | --- |
| `doInitializeLoop` | `doInitializeLoopStream` | Once before the first round, build session index/cache |
| `doBeforeCall` | `doBeforeStream` | Before **each** round; change options, tool catalog, or context |
| `doAfterCall` | `doAfterStream` | After each round's model response, record intent or observation |
| `doFinalizeLoop` | `doFinalizeLoopStream` | When the loop ends; record summary, cleanup |
| `doGetNextInstructionsForToolCall` | `doGetNextInstructionsForToolCallStream` | After execution, choose history for next round |

Basic hook contracts:

```java
protected ChatClientRequest doBeforeCall(
        ChatClientRequest request, CallAdvisorChain chain);

protected ChatClientResponse doAfterCall(
        ChatClientResponse response, CallAdvisorChain chain);

protected ChatClientRequest doBeforeStream(
        ChatClientRequest request, StreamAdvisorChain chain);

protected ChatClientResponse doAfterStream(
        ChatClientResponse response, StreamAdvisorChain chain);
```

`doAfterStream` receives the **aggregated response of a model iteration**, unlike an inner `StreamAdvisor.adviseStream(...)` which can observe individual chunks. `doFinalizeLoopStream` receives an entire `Flux<ChatClientResponse>`, not a single response.

**Distinguish intent from execution:** `doAfterCall` is called after the model returns tool-call requests, but before `ToolCallingManager` executes them. Therefore, audits in this hook should record `PROPOSED`, not `EXECUTED`. Execution auditing requires events from the callback/service or manager observation.

## 8. Example: Adjusting the Tool Set Before Each Round

Suppose a system has three tools: `findCustomer` (read), `listOrders` (read), and `refundOrder` (write). Regular support agents only see the two read tools. Users with refund permissions who pass policy checks can see `refundOrder` in the appropriate round.

A custom subclass can adjust `ToolCallingChatOptions` on the request right before sending it to the model. The example below uses a **backend-pre-registered** tool catalog rather than taking tool names from the model:

```java
import java.util.List;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.model.tool.ToolCallingManager;
import org.springframework.ai.tool.ToolCallback;

public final class PolicyAwareToolCallingAdvisor extends ToolCallingAdvisor {

    private final ApprovedToolCatalog catalog;
    private final ToolExposurePolicy exposurePolicy;
    private final AuthenticatedActorResolver actorResolver;

    public PolicyAwareToolCallingAdvisor(
            ToolCallingManager manager,
            ApprovedToolCatalog catalog,
            ToolExposurePolicy exposurePolicy,
            AuthenticatedActorResolver actorResolver) {
        super(manager,
                response -> response != null && response.hasToolCalls(),
                ToolCallingAdvisor.DEFAULT_ORDER,
                true);
        this.catalog = catalog;
        this.exposurePolicy = exposurePolicy;
        this.actorResolver = actorResolver;
    }

    @Override
    protected ChatClientRequest doBeforeCall(
            ChatClientRequest request, CallAdvisorChain chain) {
        return selectTools(request);
    }

    @Override
    protected ChatClientRequest doBeforeStream(
            ChatClientRequest request, StreamAdvisorChain chain) {
        return selectTools(request);
    }

    private ChatClientRequest selectTools(ChatClientRequest request) {
        if (!(request.prompt().getOptions() instanceof ToolCallingChatOptions options)) {
            return request;
        }

        // Identity must be placed into advisor context by authenticated backend.
        AuthenticatedActor actor = actorResolver.require(request.context());

        // Catalog is the full per-request/session source, not round 1's filtered set.
        List<ToolCallback> approved = catalog.forActor(actor);
        List<ToolCallback> visible = exposurePolicy.allowedForNextRound(
                actor, request.prompt().getInstructions(), approved);

        ToolCallingChatOptions.validateToolCallbacks(visible);
        ToolCallingChatOptions nextOptions = options.mutate()
                .toolCallbacks(visible)
                .build();

        Prompt nextPrompt = request.prompt().mutate()
                .chatOptions(nextOptions)
                .build();

        return request.mutate().prompt(nextPrompt).build();
    }
}
```

`ApprovedToolCatalog`, `ToolExposurePolicy`, `AuthenticatedActorResolver`, and `AuthenticatedActor` are application abstractions. Callbacks are selected from an approved catalog; policies should default-deny when the actor is missing or permissions cannot be verified. A provider such as MCP can vary catalogs per session: in that case, the catalog must retrieve callbacks for the exact authorized caller rather than caching another user's array.

Wiring the replacement advisor:

```java
ToolCallingManager manager = ToolCallingManager.builder().build();

var policyAdvisor = new PolicyAwareToolCallingAdvisor(
        manager, approvedToolCatalog, exposurePolicy, actorResolver);

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(policyAdvisor)
        .build();
```

When the application receives a request, the backend must attach identity into the advisor context via an application-managed mechanism:

```java
String result = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param("authenticatedActor", authenticatedActor))
        .call()
        .content();
```

Never take `authenticatedActor` from model-generated JSON arguments or arbitrary client-supplied parameters. When using JWT/sessions, the controller adapter verifies signatures/sessions before creating the actor object.

### Key Details of Dynamic Tool Selection

1. **Align definitions and execution:** the model must see only policy-approved callbacks, and the manager must resolve only from the appropriate callbacks for that round. Never send "allowed" tool descriptions while giving the manager an uncontrolled full registry.
2. **Immutable catalog per request:** if you take round 1's filtered set as round 2's source, you cannot unlock tools newly opened by policy. Keep the approved source catalog separate and compute the visible set for each round.
3. **Never remove execution-time checks:** after the model proposes a tool, the service checks actor/resource/tenant again. Permissions can be revoked while the model is reasoning.
4. **Unique tool names:** local `@Tool`, `FunctionToolCallback`, and MCP callbacks can collide in name. Validate the entire visible set; apply a stable source-based prefix if needed.
5. **Schema/version:** a callback opened in round 2 may carry a different schema from a round 1 callback. Never reuse results cached under an old schema as if still valid.
6. **Context scope:** never store `currentActor`, `roundNumber`, or `allowedTools` of a conversation in a mutable singleton field of the advisor.

Example reasons to unlock tools in stages:

| Round | Visible to model | Condition for next round |
| --- | --- | --- |
| 1 | `findCustomer`, `listOrders` | Correct customer within tenant identified |
| 2 | `findCustomer`, `listOrders`, `previewRefund` | Order ownership verified and policy permits preview |
| 3 | `previewRefund` and confirmed write tool | Authorized approver; backend still rechecks |

This is **tool exposure**, not a permission grant. If a write tool is exposed in round 3, the callback itself must still verify approval and idempotency before transferring money or updating ledgers.

## 9. Progressive Tool Disclosure with ToolSearchToolCallingAdvisor

When there are dozens to hundreds of tools from local services and MCP servers, sending every JSON Schema to the model on every round burns tokens and can cause the model to pick a similarly named wrong tool. Spring AI 2.1.0 provides `ToolSearchToolCallingAdvisor`, a subclass of `ToolCallingAdvisor` implementing **progressive tool disclosure**:

1. At turn start, index the exposed tool callbacks per session.
2. Initially, the model sees only the catalog search tool `toolSearchTool`.
3. The model describes the needed capability; tool search returns matching names/definitions.
4. In the next round, the advisor adds the discovered tools to options.
5. The model calls business tools as usual; the manager executes callbacks.

```mermaid
flowchart LR
    A[Approved tool catalog] --> B[Per-session ToolIndex]
    B --> C[Model sees only toolSearchTool]
    C --> D[Model calls toolSearchTool]
    D --> E[Look up relevant names/schemas]
    E --> F[Next round: expose discovered tools]
    F --> G[Model calls business tool]
    G --> H[ToolCallingManager]
```

Example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.toolsearch.ToolSearchToolCallingAdvisor;
import org.springframework.ai.tool.toolsearch.LuceneToolIndex;

var advisor = ToolSearchToolCallingAdvisor.builder()
        .toolIndex(new LuceneToolIndex())
        .maxResults(5)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultTools(approvedTools)
        .defaultAdvisors(advisor)
        .build();
```

`approvedTools` here **must be the permission-filtered set of callbacks**. Do not feed an entire catalog containing forbidden tools into `ToolIndex` expecting search to perform authorization. A semantically matching search result does not prove the actor has permission to invoke it.

With Spring Boot, you can enable the starter:

```properties
spring.ai.chat.client.tool-search-advisor.enabled=true
spring.ai.chat.client.tool-search-advisor.tool-index-type=lucene
spring.ai.chat.client.tool-search-advisor.max-results=5
```

Requires the `spring-ai-starter-tool-search-advisor` dependency and corresponding index implementations. When auto-configuration is enabled, the Tool Search Advisor replaces the default `ToolCallingAdvisor` rather than running as a second tool loop. For small catalogs under roughly 10 tools, this mechanism is usually unnecessary; extra search rounds can take longer than sending the short list upfront.

### Watch Session Scope

`ToolIndex` is scoped per session. IDs must be backend-issued and bound to an authenticated principal/tenant; never use one fixed ID for all users. If two users share a session key, they can see tool references indexed from each other's context.

`ToolSearchToolCallingAdvisor` typically reads the session ID from advisor context via `MemoryAdvisor.CONVERSATION_ID`; applications can configure `sessionIdKeyName(...)`. Design eviction (LRU/TTL/logout) to free old indexes; when an actor's permissions change, re-index the permitted tool set. Session scoping does not replace service-level authorization.

**Integration note:** `ToolSearchToolCallingAdvisor` and the `PolicyAwareToolCallingAdvisor` subclass above are both `ToolAdvisor`s. Never register both simultaneously. If combining progressive disclosure with custom policies, integrate the policy into the catalog/`ToolIndex` source or design a single subclass inheriting the needed hooks.

## 10. Injecting Policy: Where Can Real Side Effects Actually Be Blocked?

Applications can place policies across multiple layers, each with a distinct role:

| Layer | What can it know? | What can it block? |
| --- | --- | --- |
| Advisor before model call | Actor from context; tool set; history | Omit a tool from model visibility in this round |
| Advisor after model response | Tool name, JSON arguments, model metadata | Observe, reject continuation, or transform response per policy |
| Tool manager before execution | Tool call batch, callback metadata, tool limits, confirmation | Pause entire batch for confirmation, enforce tool call limits |
| `ToolCallback` decorator | Tool name, arguments, `ToolContext`, callback type | Reject an invocation before delegating |
| Business service/transaction | Actor, tenant, resource state, version, approval | Block invalid side effects at the data source |

An advisor can "withhold `refundOrder` from the model", yet that is insufficient protection if another path (manual `ChatModel`, REST endpoint, retry worker) can still invoke the callback. Therefore, **authorization must live at the execution boundary and service**, not solely in the advisor layer.

Callback-layer decorator example:

```java
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.metadata.ToolMetadata;

public final class AuthorizedToolCallback implements ToolCallback {

    private final ToolCallback delegate;
    private final ToolAuthorizationService authorization;

    public AuthorizedToolCallback(
            ToolCallback delegate, ToolAuthorizationService authorization) {
        this.delegate = delegate;
        this.authorization = authorization;
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return delegate.getToolDefinition();
    }

    @Override
    public ToolMetadata getToolMetadata() {
        return delegate.getToolMetadata();
    }

    @Override
    public String call(String toolInput, ToolContext toolContext) {
        authorization.assertCanInvoke(
                getToolDefinition().name(), toolInput, toolContext);
        return delegate.call(toolInput, toolContext);
    }
}
```

`ToolAuthorizationService` is an application component: it must read actor/tenant from trusted `ToolContext`, validate arguments against the schema, and check resource permissions. The decorator preserves `ToolDefinition` and `ToolMetadata` so the model still sees the right contract; it can add execution-time observation or error mapping, but should avoid logging raw secrets.

In production, callbacks should standardize errors via Spring AI's `ToolExecutionException`/`ToolExecutionExceptionProcessor` so policies for returning errors or throwing to the caller behave consistently. When a tool has side effects, the service must recheck permissions and state inside the transaction before commit; the decorator is only an additional line of defense.

### Using ToolContext Instead of Arguments for Identity

```java
String response = chatClient.prompt()
        .user(question)
        .tools(authorizedCallbacks)
        .toolContext(Map.of(
                "principalId", authenticatedPrincipalId,
                "tenantId", authenticatedTenantId))
        .call()
        .content();
```

`authenticatedPrincipalId` and `authenticatedTenantId` must come from a verified session/JWT in the controller. The model must not supply those values in JSON. If a callback calls an MCP server, remember `ToolContext` entries may be forwarded into MCP `_meta` by the default `ToolContextToMcpMetaConverter`; forward only needed fields or configure an allowlist/no-op converter to avoid leaking tokens/identity across trust boundaries.

## 11. Confirmation: Pausing the Entire Batch Before Running

Spring AI 2.1.0 includes `ToolCallConfirmationPolicy` on `ToolCallingManager`. When any call in the response requires confirmation, **no call in that batch executes until the application collects decisions**.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.model.tool.ToolCallConfirmationPolicy;
import org.springframework.ai.model.tool.ToolCallingManager;

ToolCallConfirmationPolicy policy =
        ToolCallConfirmationPolicy.fromToolMetadata()
                .or(ToolCallConfirmationPolicy.forTools(
                        "refundOrder", "cancelInvoice"));

ToolCallingManager manager = ToolCallingManager.builder()
        .toolCallConfirmationPolicy(policy)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(ToolCallingAdvisor.builder()
                .toolCallingManager(manager)
                .build())
        .defaultTools(paymentTools)
        .build();
```

For local `@Tool`s, you can use `@Tool(requiresConfirmation = true)`. For MCP tools or tools from other sources, use `forTools(...)` with the exact name the model sees, including any prefix. A policy inspects only tool name/arguments/metadata, not principal/tenant; per-user authorization must still be checked separately.

The application can detect a paused reply via:

```java
import org.springframework.ai.model.tool.ToolCallDecisions;

ChatResponse reply = chatClient.prompt()
        .user("Refund order ORD-742")
        .call()
        .chatResponse();

List<String> awaiting = ToolCallDecisions.awaitingDecision(reply);
if (!awaiting.isEmpty()) {
    // Persist paused reply and prompt on server; display verified preview.
}
```

Once an authorized person confirms, construct **one decision for every tool call in the response** using `ToolCallDecision.allow(key)` or `deny(key, safeMessage)` and resume via the `executeToolCalls(savedPrompt, savedReply, decisions)` overload. Never let the client modify the paused reply; never re-execute when receiving duplicate approve requests; use server-issued action IDs and idempotency.

Specifically: an advisor observing `doAfterCall` is not a durable pause mechanism. Trying to halt by throwing arbitrary exceptions forces the application to maintain state, transcripts, and resumption itself. When human approval is all you need, using the confirmation API is safer and far less work.

## 12. Loop Limits and Budgets

A model can invoke tools repeatedly when it fails to find desired results. Adjusting the tool catalog does not replace budget limits.

Spring AI 2.1.0 caps tool calls per user turn using `ToolCallingManager`. Current defaults are 40 calls per tool and 150 total calls per turn, configurable via builder/properties.

```java
import org.springframework.ai.model.tool.ToolCallLimitBehavior;
import org.springframework.ai.model.tool.ToolCallingManager;

ToolCallingManager manager = ToolCallingManager.builder()
        .maxCallsPerTool(12)
        .maxCallsPerTool("searchOrders", 6)
        .maxTotalToolCalls(30)
        .onLimitExceeded(ToolCallLimitBehavior.RETURN_ERROR_RESPONSE)
        .build();
```

```properties
spring.ai.tools.limits.max-calls-per-tool-default=12
spring.ai.tools.limits.max-total-tool-calls=30
spring.ai.tools.limits.on-limit-exceeded=RETURN_ERROR_RESPONSE
```

These are **call limits**, not concurrency limits or token/latency limits. In addition, configure:

- End-to-end request deadlines and per-tool timeouts.
- Maximum model rounds or total token caps per application policy.
- Rate limits per principal/tenant and per dependency.
- Bounded executors/backpressure when many callbacks perform heavy I/O.
- Circuit breakers and idempotency for writes/retries.

If using an inner advisor to count model rounds, state must be **per request/stream subscription**, never a singleton field. You can use advisor context with an application-owned key or a per-request state object. When hitting a budget, return a controlled state or halt rather than turning errors into another unbounded model loop.

### Limits and Partial Results

When a limit is exceeded, `DefaultToolCallingManager` may throw `ToolCallLimitExceededException`; the advisor produces a final response indicating limit exhaustion while preserving metadata of previously executed tool responses if any. With `RETURN_ERROR_RESPONSE`, the manager returns a message to the model as a tool result so it has a chance to respond. This behavior does not roll back prior side effects; hitting a limit after a write operation requires auditing already-completed outcomes.

## 13. Message History with Advisors Inside the Loop

The tool loop must preserve the sequence:

```text
UserMessage
AssistantMessage(toolCalls=[call-a, call-b])
ToolResponseMessage(responses=[result-a, result-b])
AssistantMessage(toolCalls=[call-c])
ToolResponseMessage(responses=[result-c])
AssistantMessage(finalAnswer)
```

Each tool response must preserve the exact tool-call ID (and name when present) of the originating assistant message. If a hook builds history manually for the next round, never send a `ToolResponseMessage` without its matching assistant tool call, or re-bind previous call results onto new IDs. Many providers reject invalid transcripts.

By default, `ToolCallingAdvisor` manages full conversation history **within a single turn**. When a memory advisor sits outside the loop, it typically sees only the initial request and final answer, without automatically storing every intermediate round. If a memory advisor manages rounds inside the loop, configure it so both memory and `ToolCallingAdvisor` do not insert duplicate history.

```java
var toolAdvisor = ToolCallingAdvisor.builder()
        .disableInternalConversationHistory()
        .build();

// Use only when a memory advisor placed inside the loop genuinely
// owns reading/writing assistant tool calls and tool responses.
```

In Spring AI 2.1.0, legacy `MessageChatMemoryAdvisor`/`ChatMemory` APIs are being replaced by **Session Memory**. With auto-configuration, the framework can detect a `MemoryAdvisor` inside the loop and adjust internal history; when constructing advisors manually, verify the exact behavior of the builder you use.

### Do Not Edit History Just to "Erase" a Failed Tool Call

The `doGetNextInstructionsForToolCall(...)` hook lets you replace messages sent in the next round. Reserve this hook for necessary cases like turn-based compaction or context shaping; never use it to erase an executed command while keeping its result. If sensitive data must be removed from context, design redaction that retains enough metadata/IDs for a valid transcript; raw audit records are preserved server-side under separate access controls.

When using Session Memory across a multi-request session, verify session ownership by principal/tenant. Never treat a client-supplied conversation ID as proof of permission to read history. Live tool results such as prices, balances, and order statuses may be stale when a new turn starts; TTL or re-fetching tools is an application policy decision.

## 14. Streaming and Safe Progress Observation

Streaming does not mean a model tool call is complete in every chunk. Arguments can arrive across multiple deltas; callbacks execute only once Spring AI has received/aggregated a complete tool call.

There are two observation points:

- **Inner `StreamAdvisor`:** sees the sequence of `ChatClientResponse` chunks per round, suited for UI progress, though it may see only partial arguments.
- **`ToolCallingAdvisor.doAfterStream`:** runs after a model iteration has been aggregated, suited for observing complete tool-call intents before execution.

For SSE UIs, avoid streaming raw responses/arguments indiscriminately; emit events such as `MODEL_ROUND_STARTED`, `TOOL_PROPOSED`, `AWAITING_APPROVAL`, `TOOL_COMPLETED`, `ASSISTANT_COMPLETED` after filtering data.

```java
import reactor.core.publisher.Flux;

@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request, StreamAdvisorChain chain) {
    return Flux.defer(() -> {
        progressSink.emitStarted(correlationIdOf(request));
        return chain.nextStream(request)
                .doOnNext(chunk -> progressSink.emitSafeChunk(chunk))
                .doOnError(error -> progressSink.emitFailure(safeCodeOf(error)))
                .doOnComplete(() -> progressSink.emitCompleted());
    });
}
```

This snippet illustrates the method body of a custom `StreamAdvisor`; `progressSink`, `correlationIdOf`, and `safeCodeOf` are application components, not Spring AI APIs. If the UI disconnects, `doOnComplete` does not necessarily run; use `doFinally(signal -> ...)` to record completed/error/cancel cleanly.

Never call `.block()`, `.blockLast()`, `Thread.sleep()`, or synchronous HTTP/JDBC on the Reactor event loop. If you need to offload blocking callbacks or send audits to a synchronous service, use a dedicated bounded scheduler/queue rather than blocking inside `doOnNext`. Progress events should be pushed asynchronously; a slow UI must not stall the model call pipeline.

In systems requiring human approval, `ToolCallingAdvisor` may return a paused reply instead of a final answer. With streaming, the final chunk carries metadata for tools awaiting decisions; the backend must inspect metadata rather than just reading `content()` and assuming the model finished answering.

## 15. Combining with RAG, MCP, and ToolContext

Extended advisors often work alongside other components:

| Component | Boundary with tool loop | Risk if misplaced |
| --- | --- | --- |
| `QuestionAnswerAdvisor` or `RetrievalAugmentationAdvisor` | Injects document evidence before model call | Repeated retrieval per round increases cost; stale docs steer model |
| `SessionAdvisors`/conversation store | Manages multi-turn history | Duplicated history or lost tool-call/result pairs |
| MCP callback provider | Discovers tools from remote server | Wrong actor listing/schema or exposing sensitive tools |
| `ToolContext` | Passes principal/tenant/correlation data to callbacks | Tenant mix-up, taking identity from model, leaking via remote `_meta` |
| Micrometer observation | Records model/tool/advise timings | Double-counting or logging raw arguments/PII |

With RAG, decide intentionally whether retrieval happens once or on every model round. With MCP, a provider may fetch tool catalogs per request; never hold user A's callbacks in a singleton exposed to user B. With `ToolContext`, store only application-authenticated data with appropriate request/session scoping.

If passing `ToolContext` to an MCP callback, Spring AI may map entries into MCP `_meta` via the default `ToolContextToMcpMetaConverter`. Do not assume that what the model cannot see is also invisible to a remote server. Use an allowlist/no-op converter or proper transport authentication to restrict data crossing boundaries.

## 16. Error Handling When Injecting Advisors into the Loop

Misplacing hooks or swallowing exceptions can cause the model to continue when it should stop.

| Error | Originating layer | Safe behavior |
| --- | --- | --- |
| Missing actor in advisor context | Pre-round policy | Fail closed, do not send sensitive tools to model |
| Duplicate tool names in catalog | Pre-round tool selection | Reject configuration; never pick callback by arbitrary order |
| Incompatible tool schema | Model/tool resolution | Halt or report fix needed; never arbitrarily coerce arguments |
| Tool returns `ACCESS_DENIED` | Callback/service | Do not retry with another ID; write controlled audit |
| Tool timeout | Business dependency | Bounded retry based on idempotency/risk |
| Tool call requires confirmation | Manager | Pause batch, persist paused reply, request decision |
| Tool limit exceeded | Manager/advisor | Halt or return error response per config |
| Observer/SSE sink error | Observability layer | Must not falsely make business transaction look successful |
| RAG advisor error | Retrieval layer | Never fabricate sources/citations; state missing evidence |
| Stream cancelled | WebFlux/application | Do not assume callbacks rolled back side effects |

By policy, `ToolExecutionExceptionProcessor` decides which callback errors become tool responses and which must be thrown to the application. Exceptions thrown before the tool loop (e.g., provider resolution), inside advisor logic, or in `ChatModel` may **not** pass through the tool exception processor. Therefore, configure appropriate handlers at each layer and log with correlation IDs.

For observer errors, choose one of two explicit strategies:

- **Best-effort telemetry:** if non-mandatory metrics only, catch event-emission errors, log a minimal warning, and do not alter business outcomes.
- **Mandatory audit:** if auditing is required before financial actions, perform auditing via transaction/outbox or fail closed before side effects. Never treat a `doOnNext` log after tool execution as proof of approval.

Never write a blanket `catch(Throwable)` returning success for everything; JVM `Error`s and security exceptions must be handled at the proper level.

## 17. Testing Advisor Extensions Along Proper Boundaries

A test checking only the final answer does not prove the advisor ran on every round or that policies blocked side effects. Use a fake `ChatModel` (returning predetermined tool calls), fake callbacks, and event sinks to verify each step.

| Case | Key assertion |
| --- | --- |
| Advisor at order smaller than tool loop | Receives only initial request and final response |
| Inner observer at `DEFAULT_ORDER + 100` | Records each model round, does not duplicate callback execution |
| `ToolCallingAdvisor` and two custom `ToolAdvisor`s | Chain fails fast, no double-execution |
| Model returns multiple tool calls in a batch | Observer records exact intent count; callbacks receive matching call IDs |
| Round 1 has read-only tools only | `refundOrder` absent from definitions sent to model |
| Policy unlocks `previewRefund` in round 2 | Tool appears starting at exact round with unchanged schema |
| Missing actor / different tenant | Fails closed before exposure; service also rejects |
| Model calls unconfirmed write tool | Manager pauses, zero callbacks in batch run |
| User denies/allows | Complete single decision per call; deny causes zero side effects |
| Idempotency/retry | Same action executes only once |
| `ToolSearchToolCallingAdvisor` | Exposes only search tool initially, then adds session-scoped tools |
| Concurrent Session A/B | Tool catalogs/observability never mix actor or tenant |
| Streaming partial arguments | Never executes a tool from a single delta |
| Memory inside/outside loop | History has no duplicates, tool call/result pairs complete |
| Tool limit exceeded | Produces configured finish reason/error, no infinite loop |
| Return-direct batch | Returns direct only when all corresponding callbacks allow it |
| Event sink failure | Does not corrupt audit or alter tool outcome outside policy |

### Example Round-Observation Test

```java
@Test
void innerObserverSeesEachModelRound() {
    // Fake ChatModel:
    //   round 1 -> AssistantMessage with getOrderStatus
    //   round 2 -> AssistantMessage with final answer
    RoundEventSink events = mock(RoundEventSink.class);
    ChatClient client = fakeChatClientWithAdvisor(
            new ToolRoundObservingAdvisor(events), fakeModel, readOnlyTools);

    String answer = client.prompt()
            .user("Where is order ORD-742?")
            .call()
            .content();

    verify(events, times(2)).modelRoundStarted(anyMap());
    verify(events, times(2)).modelRoundCompleted(anyMap(), anyList());
    verify(orderQueryService, times(1)).findVisibleOrder(
            any(), eq("ORD-742"));
    assertThat(answer).isNotBlank();
}
```

`fakeChatClientWithAdvisor(...)` is a project test helper/fixture, not a Spring AI API. Tests must configure the fake `ChatModel` with two responses and concrete callbacks. Do not assert only log counts: verify that tool names + arguments resolve properly, principals match, and no out-of-policy side effects occur.

### Testing Advisor Ordering Explicitly

You can record `before/after` markers into a sink across two advisors with different orders. On a single two-round request, verify the outer advisor runs once and the inner advisor runs twice. Add streaming tests verifying `doOnNext` receives chunks in order and `doFinally` records cancellation. Avoid using `Thread.sleep()` as concurrency proof whenever latches/fake publishers can be used instead.

## 18. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding two `ToolCallingAdvisor`s to "wrap" each other | Double loop or single-ToolAdvisor invariant error | One tool advisor + inner observer or subclass |
| Placing observer before tool advisor and expecting per-round logs | Observes only the outer turn | Use order greater than `DEFAULT_ORDER` |
| Only hiding tools from the model for authorization | Other paths can still invoke the callback | Enforce authorization at callback/service |
| Changing tool schema after the model returned a tool call | Arguments and definition mismatch | Set tool set before the round, validate schema/version |
| Storing current actor/round in a singleton bean | State leaks across requests/tenants | Per-request/session state |
| Failing to update history when orchestrating manually | Broken transcript / missing tool results | Keep `AssistantMessage`/`ToolResponseMessage` with matching IDs |
| Running RAG advisor on every round unintentionally | Embedding/retrieval costs multiply | Set proper order or cache per request |
| Sending raw tool arguments into traces | Leaks personal data/secrets | Safe metrics, masking, and access control |
| Using `ToolCallConfirmationPolicy` as authorization | Policy has no principal/tenant | Enforce permissions in service |
| Not preventing replay after approval | Executes side effects twice | Atomic state + idempotency |
| Calling blocking code inside a stream advisor | Stalls WebFlux event loop | Non-blocking sink / bounded scheduler |

## 19. Implementation Checklist

- [ ] Clearly identified user turn, model round, and tool-call batch.
- [ ] Identified which advisors must run once vs. per round.
- [ ] Used `ToolCallingAdvisor.DEFAULT_ORDER` as baseline; avoided duplicate orders where sequence matters.
- [ ] Kept one `ToolAdvisor` in the chain; used an inner observer for simple telemetry.
- [ ] Used a custom `ToolCallingAdvisor` only when per-round hooks are genuinely needed.
- [ ] When adjusting the tool set, used a server-owned catalog filtered by allowlist, authorization, and actor scope.
- [ ] Preserved `ToolDefinition`/schema/`ToolMetadata` for selected callbacks and validated unique names.
- [ ] Passed trusted identity through backend-issued `ToolContext` or advisor context, never from the model.
- [ ] Protected execution with decorator/service guards and revalidated right before side effects.
- [ ] Used `ToolCallConfirmationPolicy` for human approval; persisted paused replies server-side and prevented replay.
- [ ] Configured call limits, round budgets, deadlines, retry/idempotency, and rate limits.
- [ ] Avoided breaking tool-call/result pairs when modifying conversation history.
- [ ] For streaming, never executed from partial chunks and never blocked the event loop.
- [ ] For Tool Search, isolated session indexes and refreshed when permissions/callback catalogs change.
- [ ] Measured model/tool/advise timings without secrets; distinguished intent from completed execution.
- [ ] Tested ordering, policy deny, allow, multi-round, pause/resume, tenant isolation, tool collisions, and partial failures.

Advisor extensions allow a Spring AI application to observe and tailor **how the model uses tools across rounds** without rewriting the entire tool calling loop. For simple cases, an inner `CallAdvisor`/`StreamAdvisor` is enough. When the catalog must change per round, use `ToolCallingAdvisor` hooks or built-in progressive disclosure. Execution authority, confirmation, idempotency, and business state must remain at trusted server-side boundaries. This separation creates a tool calling system that is observable, extensible, and safe to operate.

## References

- [Spring AI 2.1 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1 — Recursive Advisors](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html)
- [Spring AI 2.1 — Advisors API and Ordering](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — Tool Search Tool](https://docs.spring.io/spring-ai/reference/api/tools/tool-search-tool.html)
- [Spring AI 2.1 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring AI 2.1 — ToolCallingAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/ToolCallingAdvisor.html)
- [Spring AI 2.1 — ChatClientRequest.Builder Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientRequest.Builder.html)
- [Spring AI 2.1 — ToolCallingChatOptions Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallingChatOptions.html)
- [Spring AI 2.1 — ToolSearchToolCallingAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/toolsearch/ToolSearchToolCallingAdvisor.html)
