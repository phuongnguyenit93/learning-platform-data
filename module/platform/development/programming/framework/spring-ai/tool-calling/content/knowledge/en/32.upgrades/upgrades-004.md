# Distinguishing Older ToolCallAdvisor from ToolCallingAdvisor

In the **SPRING_AI_TOOL_CALLING** module, an application provides business tools to a model using `@Tool`, `ToolCallback`, input schemas, and `ToolContext`. When upgrading Spring AI, the name of the advisor orchestrating the tool-calling loop changes from **`ToolCallAdvisor` to `ToolCallingAdvisor`**. However, renaming the class is only one piece of a larger architectural change: starting in Spring AI 2.0, the tool-execution loop no longer lives inside each `ChatModel`, moving instead into `ChatClient`'s advisor chain.

This lesson belongs to the **Upgrades** chapter, focusing on **Spring AI 1.x → 2.0 → 2.1.0**. The goal is to read legacy code accurately, pick the migration path with minimal churn, avoid creating two execution loops or losing tool-call history, and preserve the application's access controls and error handling.

After this lesson, you will be able to:

- Identify the exact role, inheritance relationship, and deprecation status of both classes.
- Distinguish direct `ChatModel` calls from `ChatClient` calls in Spring AI 2.1.
- Fix advisor configuration to follow auto-registration and the single-`ToolAdvisor`-per-chain invariant.
- Verify conversation history, removed APIs, and loop termination conditions after upgrading.

## 1. Conclusions to Grasp Before Editing Code

**`ToolCallingAdvisor` is the API name to use in Spring AI 2.1.0.** The older class `org.springframework.ai.chat.client.advisor.ToolCallAdvisor` still appears in the 2.1.0 Javadoc as a **subclass of `ToolCallingAdvisor`**, marked `@Deprecated(since = "2.0.0", forRemoval = true)`. It is retained for compatibility during the transition period; the documentation warns it will be removed in a future release.

This leads to two distinct conclusions:

1. **Code using only the old name may still compile on 2.1.0**, depending on whether other APIs in the chain still exist. Do not claim "`ToolCallAdvisor` was immediately deleted in 2.0/2.1."
2. **New code and migrating code must switch to `ToolCallingAdvisor`** to drop dependencies on a compatibility class scheduled for removal.

This is a **rename of the loop-orchestrating advisor**—not renaming `@Tool` to `@ToolCalling`, not an OpenAI-SDK-specific upgrade, and it does not change the tool names seen by the model.

## 2. Timeline of Changes

| Phase | Where Tools Execute | Advisor and Related Behavior |
| --- | --- | --- |
| **Spring AI 1.x** | Most provider `ChatModel` implementations had an internal tool-calling loop; `chatModel.call(prompt)` could auto-invoke callbacks and re-call the model | `ToolCallAdvisor` appeared in versions using an orchestrating advisor; tool handling still depended on the call path |
| **Spring AI 2.0 (upgrade milestone)** | Removed the auto-execution loop from `ChatModel`, moving the loop into an advisor or application orchestrator | `ToolCallAdvisor` renamed to `ToolCallingAdvisor`; the old name kept as a deprecated alias/subclass |
| **2.0.0-M7 → RC2** | `ChatClient` added the advisor automatically when given tools, then changed to always auto-register unless opted out | At M7, auto-registration depended on tools being passed on the request; starting in RC2, the advisor registers by default so it can also handle tools added dynamically by other advisors |
| **Spring AI 2.1.0** | `ToolCallingAdvisor` is the default orchestrator for `ChatClient`; direct `ChatModel` only returns tool requests | `ToolCallAdvisor` remains deprecated; introduces `ToolAdvisor` marker, history mechanisms, tool-call limits, and memory/session improvements |

**Do not assume "since 1.x had `ToolCallAdvisor`, 2.1 just needs an import change."** In 2.1, the semantics of `ChatModel.call(...)`, memory advisor placement, callback registration, streaming results, and stop conditions all warrant inspection.

## 3. Same Responsibility, Different Execution Lifecycle

### 3.1. Architectural Picture

```mermaid
flowchart TD
    subgraph OLD["Spring AI 1.x (conceptual model)"]
      U1[Application] --> M1[ChatModel]
      M1 --> P1[LLM Provider]
      P1 -->|Tool request| X1[Execution loop inside ChatModel]
      X1 --> T1[Tool callback]
      T1 --> X1
      X1 --> P1
      P1 --> M1
    end
    subgraph NEW["Spring AI 2.1 (ChatClient)"]
      U2[Application] --> C2[ChatClient + advisor chain]
      C2 --> A2[ToolCallingAdvisor]
      A2 --> M2[ChatModel]
      M2 --> P2[LLM Provider]
      P2 -->|Tool request| A2
      A2 --> G2[ToolCallingManager]
      G2 --> T2[ToolCallback]
      T2 --> G2
      G2 --> A2
      A2 -->|Next round or finish| C2
    end
```

In both versions, the model **chooses** tools and generates arguments, while the application **executes** them. In Spring AI 2.1, `ToolCallingAdvisor` collaborates with `ToolCallingManager` to resolve the matching callback, run the tool, and append results to history; the advisor continues calling the model if the response contains further tool calls. Both `.call()` and `.stream()` paths are supported.

Conversely, in Spring AI 2.1:

```java
// Illustrates only the lifecycle difference:
ChatResponse response = chatModel.call(prompt);

if (response.hasToolCalls()) {
    // Model REQUESTED a tool; this does NOT mean the callback already ran.
    // Must use ChatClient/ToolCallingAdvisor or orchestrate ToolCallingManager manually.
}
```

This is a common source of post-upgrade regressions: the program still receives a `ChatResponse` object so superficial tests appear to pass, yet the downstream business action never executed.

### 3.2. Direct Comparison of the Two Classes

| Aspect | `ToolCallAdvisor` (Legacy Name) | `ToolCallingAdvisor` (Standard 2.1 Name) |
| --- | --- | --- |
| Fully qualified name | `org.springframework.ai.chat.client.advisor.ToolCallAdvisor` | `org.springframework.ai.chat.client.advisor.ToolCallingAdvisor` |
| Status in **2.1.0** | Deprecated since 2.0.0, `forRemoval=true` | Officially documented API |
| Class relationship | Extends `ToolCallingAdvisor`, with a deprecated compatibility builder | Base class for the tool-calling loop |
| Role | Compatibility shim for code using the old name | Orchestrates model → tool → model calls |
| Key interfaces | Inherits `CallAdvisor`, `StreamAdvisor`, `ToolAdvisor` | Implements `CallAdvisor`, `StreamAdvisor`, `ToolAdvisor` |
| Long-term usage | Replace in code being upgraded | Let `ChatClient` auto-register it, or configure explicitly as needed |
| Grants tool permissions? | No | No |

`@Tool`, `ToolCallback`, and `ToolContext` belong to the **tool definition / execution layer**, distinct from the orchestrating advisor. A `@Tool` method does not become an advisor, and an advisor does not automatically perform authorization, validation, timeouts, or quotas for you.

## 4. Simplest Migration Example: Dropping Manual Advisor Registration

Suppose you have an order-status lookup assistant. The Java tool class can remain intact:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class OrderTools {
    private final OrderService orders;

    public OrderTools(OrderService orders) {
        this.orders = orders;
    }

    @Tool(name = "getOrderStatus",
          description = "Look up authenticated order status")
    public String getOrderStatus(
            @ToolParam(description = "Order ID") String orderId) {
        // OrderService must verify resource ownership before returning data.
        return orders.readStatusForCurrentUser(orderId);
    }
}
```

`OrderService` is a placeholder service illustrating the business boundary. `@Tool` only exports name, description, and schema to the model. Permission checks for a **specific order** must rely on trusted identity, never on parameters asserted by the model.

### 4.1. Legacy Code You Might Encounter

```java
// Legacy advisor name pattern (reference when reading pre-2.0 Spring AI code).
var advisor = ToolCallAdvisor.builder().build();

var client = ChatClient.builder(chatModel)
    .defaultAdvisors(advisor)
    .build();
```

If you rename the class while keeping all manual wiring in an app that needs no customization, the code remains harder to maintain than necessary. Spring AI 2.1 auto-registers the advisor on `ChatClient`.

### 4.2. Recommended Code in 2.1

```java
import org.springframework.ai.chat.client.ChatClient;

ChatClient client = ChatClient.create(chatModel);

String answer = client.prompt()
    .user("Where is order DH-102?")
    .tools(new OrderTools(orderService))
    .call()
    .content();
```

Here `ChatClient` **already includes `ToolCallingAdvisor`** (unless disabled). When the model requests `getOrderStatus`, the advisor uses `ToolCallingManager` to run the tool and re-invoke the model. You do not need to register `ToolCallAdvisor` or `ToolCallingAdvisor` explicitly on the standard path.

**Do not rename `getOrderStatus`, alter the Java schema, or rewrite tool callbacks just to accommodate the advisor rename.** If the system still uses legacy bean-name APIs such as `.toolNames(...)`, that belongs to a separate API change and must be migrated independently.

## 5. When You Need to Configure `ToolCallingAdvisor` Manually

Defaults fit most applications. Configure the advisor explicitly only when you genuinely need a custom tool manager, custom loop continuation rules, or specific interaction order with memory/observability.

### 5.1. Using the New Builder with a Bounded Manager

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.model.tool.ToolCallingManager;

ToolCallingManager manager = ToolCallingManager.builder()
    .maxCallsPerTool(3)
    .maxTotalToolCalls(8)
    .build();

ToolCallingAdvisor advisor = ToolCallingAdvisor.builder()
    .toolCallingManager(manager)
    .build();

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(advisor)
    .build();
```

This **explicitly supplies the sole advisor**, rather than stacking a second advisor on top of the default. In Spring AI 2.1, `DefaultChatClient` checks for the `ToolAdvisor` marker to decide on auto-registration: when the chain already contains one advisor of this type, the framework uses the supplied advisor and does not auto-add another. If you configure **two custom `ToolAdvisor` instances**, the framework rejects the chain at construction time because tools could otherwise execute twice.

`maxCallsPerTool` and `maxTotalToolCalls` cap *tool calls within a single turn*. They do not establish external service timeouts, replace per-tenant quotas, or cap token consumption. For side-effecting actions, you still need authorization checks, idempotency, bounded retries, and audit logging.

> Imports and builder signatures in these examples target Spring AI 2.1; if upgrading from a specific milestone or RC, cross-check the BOM and Javadoc for that exact milestone. Do not assume a class was removed merely because your IDE shows a deprecation warning.

### 5.2. Opting Out of Auto-Registration per Request for Manual Orchestration

When the application must inspect or approve each request before tools execute, you can disable the automatic loop on **a single request**:

```java
import org.springframework.ai.chat.client.advisor.api.AdvisorParams;

var response = client.prompt()
    .user("Check order DH-102")
    .tools(new OrderTools(orderService))
    .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
    .call()
    .chatResponse();

if (response != null && response.hasToolCalls()) {
    // Application decides whether to allow, reject, or orchestrate tools
    // with ToolCallingManager and send ToolResponse to the model.
}
```

Disabling auto-registration still **sends tool descriptions to the model**; the model can request tool calls, which the app must then handle. `AdvisorParams.toolCallingAdvisorAutoRegister(false)` toggles automatic advisor insertion—it is **not an authorization mechanism**. When returning a `ChatResponse` with unexecuted tool calls, do not present it as a final user answer.

Spring Boot also provides an option scoped to **auto-configured `ChatClient` instances**:

```yaml
spring:
  ai:
    chat:
      client:
        tool-calling:
          enabled: false
```

`spring.ai.chat.client.tool-calling.enabled=false` disables auto-registration globally across Boot-configured `ChatClient` beans. Use this only when the application intentionally supplies its own handling loop; if defaults work for most requests, per-request opt-out is clearer.

## 6. Avoid the Misconception "Renaming Is Enough"

| Legacy Code / Assumption | What Happens in Spring AI 2.1 | Action |
| --- | --- | --- |
| `ToolCallAdvisor.builder()` | May still run via the deprecated subclass | Switch to `ToolCallingAdvisor.builder()`, or drop manual advisor wiring if unneeded |
| `chatModel.call(prompt)` auto-runs tools | `ChatModel` only returns the tool-call request | Move to `ChatClient` or manage the loop with `ToolCallingManager` |
| `.internalToolExecutionEnabled(true/false)` | Property removed from `ToolCallingChatOptions` and provider options | Remove completely; pick framework-controlled or user-controlled |
| Supplying tools via `.toolNames("name")` / `SpringBeanToolCallbackResolver` | Implicit bean-name resolution API is gone | Pass `ToolCallback` or `@Tool` objects directly |
| Legacy `FunctionCallback` | Replaced and deprecated APIs removed | Use `ToolCallback`, `FunctionToolCallback`, `MethodToolCallback` |
| `.tools(t -> ... )` using old `ToolSpec` | Consumer API was removed | Use `.tools(toolCallback)`, `.tools(toolObject)`; pass context via `.toolContext(...)` |
| `streamToolCallResponses(true)` | Option removed in 2.0 because stream lacked paired tool responses | Observe each round via an advisor placed **inside** the loop, or orchestrate manually |
| Configuring advisor on builder and manually registering again | May violate the single-`ToolAdvisor` rule | Keep exactly one owner of the loop |

Not every row comes directly from the class rename; these are **changes that commonly surface together in the tool-calling module during an upgrade**. Each change has its own root cause, so address and test them separately for faster troubleshooting.

## 7. Advisor Chain, `ToolAdvisor` Marker, and Conversation History

### 7.1. Advisor Position Determines What You See

`ToolCallingAdvisor` is a **recursive advisor**: when the model requests a tool, it re-invokes the portion of the chain **downstream** of itself. Advisors **outside** the loop observe one user request and the final outcome; advisors **inside** the loop observe each individual model call.

```text
Lower order runs outside (wraps) higher order

Memory/Logging OUTSIDE    (HIGHEST_PRECEDENCE + 200)
    ToolCallingAdvisor    (HIGHEST_PRECEDENCE + 300)
        Auditing INSIDE   (HIGHEST_PRECEDENCE + 400)
            ChatModel -> Provider
```

For example, an observation advisor placed *after* `ToolCallingAdvisor` in chain order can record metrics for every model round, though it must mask tool arguments and results. Placed *before* the tool advisor, it primarily sees the initial request and final answer. By default, `ToolCallingAdvisor.DEFAULT_ORDER` is `Ordered.HIGHEST_PRECEDENCE + 300`.

### 7.2. `ToolAdvisor` Is a Marker, Not a Callback

`ToolCallingAdvisor` implements `CallAdvisor`, `StreamAdvisor`, and the `ToolAdvisor` marker. The marker signals to `DefaultChatClient` that the chain already has a component **owning the tool-execution loop**. A plain logging advisor must not implement `ToolAdvisor` because it does not run tools. Only custom advisors that genuinely manage the tool-call lifecycle should implement this marker; if you only need logging, use a standard observation advisor.

When deeper extension is needed, `ToolCallingAdvisor` exposes protected hooks for blocking and streaming:

| Hook | Timing | Example |
| --- | --- | --- |
| `doInitializeLoop` / `doInitializeLoopStream` | Once before the loop | Initialize call-scoped state |
| `doBeforeCall` / `doBeforeStream` | Before each model round | Filter allowed tool list |
| `doAfterCall` / `doAfterStream` | After each round's response | Audit requested tool names |
| `doFinalizeLoop` / `doFinalizeLoopStream` | Once upon completion | Aggregate usage/metrics |
| `doGetNextInstructionsForToolCall` | When preparing the next round | Customize how tool history enters the prompt |

Because these hooks alter execution behavior, subclassing requires testing both `.call()` and `.stream()`. For small tasks like latency tracking, an observation advisor is usually sufficient and less risky than modifying the loop.

### 7.3. Consequences for Memory in 2.1

In typical configurations, `ToolCallingAdvisor` **maintains tool-turn history internally within a single turn** and forwards it to the next model call. That does not guarantee every `ChatMemoryRepository` can persist `ToolResponseMessage`.

With legacy `MessageChatMemoryAdvisor`, the default order is lower than the tool advisor's (typically `HIGHEST_PRECEDENCE + 200`), placing it **outside the loop** so it only persists the user/final assistant pair. If you place a memory advisor *inside the loop* to persist tool requests and responses, ensure the backend supports those message types and avoid double-managing history; when supplying a manual `ToolCallingAdvisor`, call `disableInternalConversationHistory()` if inner memory already tracks rounds. With auto-registration, the framework detects compatible `MemoryAdvisor` beans to coordinate this automatically.

**Additional change in Spring AI 2.1:** `ChatMemory` and `MessageChatMemoryAdvisor` are marked deprecated in favor of **session memory**. `SessionMemoryAdvisor` runs inside the tool-calling loop by default and manages turn-based history. Therefore, do not mechanically apply 1.x/2.0 memory advice to 2.1 without confirming whether you use legacy chat memory or session memory.

## 8. End-to-End Verification Scenario

Suppose a user asks: "Check status of DH-102 and let me know if it can be canceled." The assistant has `getOrderStatus` (read) and `cancelOrder` (write). Expected behavior:

1. The application authenticates the user and grants only authorized tools for the request; `getOrderStatus` verifies the order belongs to the user.
2. `ChatClient` passes tool definitions to the model; `ToolCallingAdvisor` orchestrates automatically when the model picks `getOrderStatus`.
3. `ToolCallingManager` executes the callback with validated arguments and trusted identity context, obtaining the order status.
4. The advisor appends the tool result to history and re-calls the model. The model answers whether cancellation is allowed under verified business rules.
5. `cancelOrder` never runs merely because the model mentions it in an explanation; if the user actually asks to cancel, the app checks permissions, preconditions, and approval/confirmation if the workflow requires it.

```mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient
    participant A as ToolCallingAdvisor
    participant M as ChatModel / LLM
    participant T as ToolCallingManager
    participant S as OrderService
    U->>C: "Status of DH-102?"
    C->>A: Prompt + getOrderStatus
    A->>M: Model request
    M-->>A: ToolCall(getOrderStatus, DH-102)
    A->>T: executeToolCalls(...)
    T->>S: Verify permissions + read order
    S-->>T: Valid status
    T-->>A: ToolResponse
    A->>M: History + ToolResponse
    M-->>A: Final answer
    A-->>C: Final response
    C-->>U: Order status
```

This diagram shows the normal case. Providers can emit multiple tool calls in one response, refuse tool invocation, or return errors; enforce round limits, timeouts, and quotas, and never let the model bypass authorization. In 2.1, `ToolCallingManager` enforces default tool-call limits; business tasks often require stricter caps.

## 9. Regression Tests for the Migration

Test against the **exact Spring AI 2.1.x version you are deploying**; live provider APIs are unnecessary for testing orchestration logic. Use a fake `ToolCallback` that increments a counter and a fake model returning a tool call on round one and a final answer on round two, then verify execution counts.

| Scenario | Condition to Verify |
| --- | --- |
| Old code used `ToolCallAdvisor.builder()` | New code uses `ToolCallingAdvisor` or omits manual advisor setup; zero deprecation warnings |
| `ChatClient` with tools, auto-registration enabled | Callback runs the expected number of times; final response produced |
| Direct `ChatModel.call(...)` | Receives tool call only; **no** automatic callback execution |
| Explicitly supplying one `ToolCallingAdvisor` | Single loop owner; no unintended double execution |
| Two custom `ToolAdvisor` instances | Chain fails fast instead of executing tools twice |
| Per-request opt-out | No callbacks run automatically; response retains tool calls for app handling |
| Tool added dynamically by an advisor | Auto-registered `ToolCallingAdvisor` still handles the request cleanly |
| Model calls across multiple consecutive rounds | First-round tool responses flow into the next round; stops when tool calls end |
| Streaming | Tool calls and final answers aggregate/observe cleanly under the stream contract |
| Memory outside the loop | Records only final turn text; does not write tool messages to unsupported repositories |
| Memory/session inside the loop | No duplicate history; valid tool-call → tool-response ordering |
| Tool requires authorization, model passes someone else's `orderId` | Service denies access; no sensitive data returned |
| Tool hits timeout / quota / callback error | No infinite loop; controlled, observable error outcome |

Do not assert only on the final response string. Count **model requests, tool-call requests, callback executions, tool results, round count, and finish reason**; bugs like "model emitted a tool call but callback never ran" are caught immediately.

### Common Upgrade Mistakes

**1. "My IDE still accepts `ToolCallAdvisor`, so I'll leave the old code."** It exists solely for compatibility and is marked `forRemoval=true`. Migrate to the new API during the current upgrade.

**2. "Changing the import is enough."** Changes in `ChatModel`, `internalToolExecutionEnabled`, `toolNames`, and memory can break runtime behavior even when code compiles.

**3. "Register both advisors to guarantee tools always run."** A chain should have only **one** `ToolAdvisor` owning the loop. Adding extra advisors reduces reliability rather than increasing it.

**4. "Disabling auto-registration stops the model from requesting tools."** False. Tool definitions may still be sent to the model; the application must handle or reject the requests.

**5. "Since the framework manages the loop, limits aren't needed."** You still need tool-call caps, timeouts, quotas, stop conditions, and service-level idempotency.

**6. "`ToolContext` contains the full chat history."** `ToolContext` carries application context for callbacks; conversation history is managed by the advisor/session layer and sent to the **model**, not automatically handed wholesale to Java methods.

## 10. Practical Migration Sequence for Real Projects

1. **Lock the baseline:** confirm actual Spring AI BOM, provider starters, `ChatClient`/`ChatModel` call sites, and existing tests before editing code.
2. **Rename:** migrate `ToolCallAdvisor` → `ToolCallingAdvisor`. If no custom setup is needed, let `ChatClient` auto-register the advisor.
3. **Clean up removed APIs:** delete `internalToolExecutionEnabled`, `toolNames`/`SpringBeanToolCallbackResolver`, and `streamToolCallResponses`; migrate callbacks and `ToolContext` passing to the new APIs.
4. **Pick one loop owner:** use default `ChatClient`, a single custom `ToolAdvisor`, or manual orchestration with `ToolCallingManager`. Never run two loop owners together.
5. **Verify memory:** determine whether you use legacy `MessageChatMemoryAdvisor` or `SessionMemoryAdvisor`; verify tool messages persist properly without history duplication.
6. **Enforce business boundaries:** validate schemas, check resource-level permissions in services, enforce tool-call limits, timeouts, quotas, and protect mutating operations.
7. **Test both blocking and streaming paths:** verify tool call, single execution, tool result, and final answer; measure model/tool round counts and error handling.

Moving from `ToolCallAdvisor` to `ToolCallingAdvisor` is a small naming change that reflects a major shift from **an opaque model-internal execution loop** to **an observable, controllable execution loop inside the advisor chain**. In Spring AI 2.1.0, `ChatClient`'s default mechanism handles that loop automatically; applications focus on configuring tools, enforcing permissions and stop conditions, and extending advisor hooks only when per-round intervention is genuinely needed.

### Cross-Check Documentation

- [Spring AI 2.1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): *Renamed: ToolCallAdvisor → ToolCallingAdvisor*, removal of `ChatModel` internal loop, auto-registration, removal of `internalToolExecutionEnabled`, and related APIs.
- [Spring AI 2.1.0 — Javadoc ToolCallAdvisor](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/client/advisor/ToolCallAdvisor.html): compatibility class extending `ToolCallingAdvisor`, deprecated since 2.0.0, `forRemoval=true`.
- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): lifecycle, builder, `ToolAdvisor` marker, hooks, ordering, and user-controlled mode.
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): creating/attaching tools, loop handling, and memory.
- [Spring AI 2.1.0 — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient` auto-registration, updated tool attachment, and advisor configuration.
- [Spring AI 2.1.0 — Session Memory, ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): memory running inside the tool-calling loop and turn-based history orchestration.
- [Spring Team, 2026-06-15 — Tool Calling in Spring AI 2.0: A Composable, Agentic Architecture](https://spring.io/blog/2026/06/15/spring-ai-composable-tool-calling/): explains the motivation for moving the tool-calling loop to the advisor chain.
