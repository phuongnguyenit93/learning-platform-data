# Comparing Auto-Execution Opt-Out Mechanisms and Changed Properties

> **Chapter:** Upgrades · **Module:** SPRING_AI_TOOL_CALLING · **Reference Baseline:** Spring AI **1.0.x → 2.0.x → 2.1.0 GA** (released November 20, 2026). This lesson focuses on how the model **proposes tool calls** via `@Tool` / `ToolCallback` and how the application **decides whether to execute them** via `ToolCallingManager`. When applying to a real project, lock your Spring AI BOM, Spring Boot version, and model provider, and read the release notes for that exact version.

## 1. The Upgrade Problem to Solve

Suppose an application has a read tool `getOrderStatus` and a refund request tool `requestRefund`. In Spring AI 1.x, the development team wrote:

```java
// SPRING AI 1.x SYNTAX — DO NOT USE TO COMPILE ON 2.x
ChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(ToolCallbacks.from(orderTools))
        .internalToolExecutionEnabled(false)
        .build();

ChatResponse response = chatModel.call(new Prompt("View order 42", options));
// Model may request tools; the application inspects before executing.
```

After upgrading to 2.x, `internalToolExecutionEnabled(false)` fails to compile. If you simply delete that line and move every call to `ChatClient` without reviewing the business flow, `ToolCallingAdvisor` may **automatically execute the tool** before the application can ask the user. Conversely, if you keep calling `ChatModel` directly as before, tools **never execute automatically**, even if `internalToolExecutionEnabled(true)` had previously been set.

Both symptoms stem from **changing who owns the loop**—not bugs in `@Tool`, JSON Schema, `ToolContext`, or the model. The goal of this lesson is to identify the exact opt-out points, properties, and execution responsibilities in each version.

**After this lesson, you will be able to:** distinguish "not exposing tools to the model" from "exposing tools without auto-executing them," migrate an approval workflow from 1.x to 2.1, update removed properties and APIs, preserve history during manual tool execution, and write tests proving callbacks have not executed unintentionally.

## 2. How the Execution Mechanism Changed from 1.x to 2.x

| Behavior | Spring AI 1.x | Spring AI 2.0.x and 2.1.0 |
| --- | --- | --- |
| Who manages the default tool loop? | Individual `ChatModel` implementations had an internal loop; calling the model with tools could run callbacks and re-call the model. | `ToolCallingAdvisor` in `ChatClient`'s advisor chain; uses `ToolCallingManager` to execute tools and return results to the model. |
| Want the caller to orchestrate manually? | `ToolCallingChatOptions.internalToolExecutionEnabled(false)` then inspect `ChatResponse`. | **Flag removed**. Call `ChatModel` directly, or disable **advisor auto-registration** on `ChatClient`. |
| `ChatModel.call(prompt)` / `stream(prompt)` | By default could run the tool loop inside the model itself. | Returns raw response and tool requests; **does not auto-run callbacks**. |
| `ChatClient.call()` / `stream()` with tools declared | Behavior depended on the model's internal loop and 1.x config. | Auto-registers `ToolCallingAdvisor` (unless opted out) and runs rounds until no tool calls remain. |
| Condition to keep running tools | `ToolExecutionEligibilityPredicate` checked the flag and `hasToolCalls()`. | `ToolCallingAdvisor`'s `ToolExecutionEligibilityChecker`, defaulting to `response != null && response.hasToolCalls()`. |
| Loop control | Relied on flags and model/caller logic. | Use default advisor, customize advisor, or manually orchestrate rounds via `ToolCallingManager`. |

```mermaid
flowchart TD
    M["Model emits tool call (name + JSON args + call ID)"] --> V{"Call path in Spring AI 2.1"}
    V --> C["ChatClient + auto ToolCallingAdvisor"]
    V --> P["ChatClient + per-request / config opt-out"]
    V --> R["Direct ChatModel"]
    C --> E["ToolCallingManager resolves ToolCallback and executes"]
    E --> L["Append ToolResponseMessage to history, call model next"]
    P --> U["Caller receives unexecuted tool request"]
    R --> U
    U --> G{"Application checks permissions / approval"}
    G -->|Approve| E
    G -->|Reject| X["Stop, or return denial response per workflow"]
```

The model only emits an *intent* to invoke a tool with arguments; the Java application retains authority to run services, enforce permissions, and account for external side effects. Disabling auto-execution is **not an authorization mechanism**: callbacks must still verify tenant, role, resource ownership, quotas, and idempotency.

## 3. Distinguishing Four Frequently Confused Scenarios

| Scenario | Does the model see tool definitions? | Does the callback auto-run? | Purpose |
| --- | --- | --- | --- |
| Default `ChatClient` + `.tools(...)` | Yes | **Yes**, if model requests it and advisor accepts | Data queries, pre-authorized workflows. |
| `ChatClient` + `AdvisorParams.toolCallingAdvisorAutoRegister(false)` | Yes | **No**, unless another `ToolAdvisor` executes it | Read tool requests, inspect, or request approval. |
| Direct `ChatModel` + `ToolCallingChatOptions.toolCallbacks(...)` | Yes | **No** | Custom orchestrator integration / caller-managed loop. |
| No tools supplied to request, or provider instructed not to select tools | No, or model instructed not to call | No valid tool call to execute | Disable *tool invocation capability* for a request, subject to provider support. |

**Key distinction:** disabling `ToolCallingAdvisor` means **turning off Spring AI automatic execution**, not stripping schemas from the request. The model can still return a `ChatResponse` containing tool calls. If you want the model **not to see** risky tools at all, omit them from the request (and verify `defaultTools` too) or use provider-level tool choice controls where supported. Never rely solely on a prompt saying "do not use tools"—that is not an execution barrier.

"Model emitted a tool call" and "tool executed successfully" are two distinct events. Logging only the tool name and input does not prove a service call occurred.

## 4. Disabling Auto-Execution on a Single `ChatClient` Request

Spring AI 2.0+ uses **`AdvisorParams.toolCallingAdvisorAutoRegister(false)`** to disable **auto-registration** of `ToolCallingAdvisor` for a single request:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.AdvisorParams;
import org.springframework.ai.chat.model.ChatResponse;

// Assume chatClient and orderTools are injected/configured by the application.
ChatClientResponse envelope = chatClient.prompt()
        .user("Check status of order 42")
        .tools(orderTools)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatClientResponse();

ChatResponse raw = envelope.chatResponse();
if (raw != null && raw.hasToolCalls()) {
    // At this point the tool request is only a proposal from the model.
    // ToolCallingManager has not been called => business service has not run.
    var requested = raw.getResult().getOutput().getToolCalls();
    // Pass requested calls to the application's permission and approval step.
}
```

`chatClient` and `orderTools` represent existing dependencies; this snippet shows the **request capture step** prior to callback handling. In manual orchestration mode, prefer `.chatClientResponse()` or `.chatResponse()` to inspect `hasToolCalls()`; calling `.content()` may yield plain text (or even empty text) and overlook tool calls.

Scope notes for this flag:

- It is a **per-request auto-registration opt-out**, not a global flag persisted on a `ChatModel`.
- If the application **already added** a `ToolCallingAdvisor`/`ToolAdvisor` manually to the advisor chain, opting out of auto-registration does not remove that manual advisor. Inspect the active advisor chain; Spring AI allows only one `ToolAdvisor` to own the loop.
- `.tools(...)` still supplies tool definitions and callbacks for the request. The caller decides whether to run them after receiving the response.
- With streaming APIs, read/aggregate the complete turn response before executing: *partial* `ToolCallPart` argument chunks are not executable tool calls.

## 5. Disabling `ToolCallingAdvisor` Auto-Registration via Application Config

For **Spring Boot auto-configured `ChatClient`**, the 2.x property is:

```properties
# Spring AI 2.0+ / 2.1.0: defaults to true
spring.ai.chat.client.tool-calling.enabled=false
```

Equivalent YAML representation:

```yaml
spring:
  ai:
    chat:
      client:
        tool-calling:
          enabled: false
```

When set to `false`, `ToolCallingAdvisor` does not auto-register on requests going through **auto-configured `ChatClient` instances**; tool definitions may still be sent to the model. Callers must handle tool requests if execution should proceed. Hence this property fits systems **always using an external orchestrator**—do not toggle it arbitrarily across environments if teams expect the same request to auto-run.

**Important scope detail:** this property applies to the auto-configured `ChatClient` path. If code explicitly constructs `ChatClient.create(chatModel)` or uses its own builder, check how that client assembles its advisor chain; to guarantee a single request never auto-executes, pass `AdvisorParams.toolCallingAdvisorAutoRegister(false)` and verify no executing advisor was manually added. An entry in `application.yml` **never substitutes** for verifying actual runtime wiring.

### 5.1. Do Not Treat the Opt-Out Flag as an Access Lock

Suppose today the property disables the advisor; tomorrow another endpoint adds an advisor in code or invokes `ToolCallingManager` directly. Tools will still run if the service permits them. Always restrict tools per user/request, authorize inside the service, disallow dangerous business actions, and audit *tool requested / approved / executed / failed* separately.

## 6. Using `ChatModel` Directly: No Internal Loop in 2.x

In Spring AI 2.1, both `ChatModel.call(prompt)` and `ChatModel.stream(prompt)` simply send the request to the provider and return the result. Calling `internalToolExecutionEnabled(false)` is neither needed nor possible.

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.support.ToolCallbacks;

// orderTools is an instance containing @Tool methods created or injected by the app.
ToolCallback[] callbacks = ToolCallbacks.from(orderTools);
ChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(callbacks)
        .build();

ChatResponse raw = chatModel.call(new Prompt(
        "Check status of order 42", options));

if (raw != null && raw.hasToolCalls()) {
    // Model requested a tool; callbacks were not auto-executed by Spring AI.
    var calls = raw.getResult().getOutput().getToolCalls();
    // At this point you can inspect, reject, or route to an approval workflow.
}
```

**Meaning:** `toolCallbacks(...)` tells the model which tools *may be requested*, not "execute these callbacks immediately." When running a custom loop, the application calls `ToolCallingManager.executeToolCalls(prompt, response)` after verification.

With `ChatModel`, if default options already contain 5 tools yet the prompt specifies `toolCallbacks(...)` with 1 tool, the runtime options' tool list **replaces** the defaults. Conversely, `ChatClient.prompt().tools(...)` **appends to** `ChatClient.builder().defaultTools(...)`. Verify precedence carefully during upgrades when using tool allowlists: a risky tool registered in `defaultTools` can still remain available even when a request only adds a safe tool.

## 7. Manual Orchestration When Approval Is Required

A business system may need to inspect tool requests, verify role/tenant, record approval, and only then execute. Using low-level `ChatModel`, the core pattern is:

```java
// Service method skeleton — chatModel, options, and approvalPolicy are provided.
// approvalPolicy is an application-defined policy, not a Spring AI class.
ToolCallingManager manager = ToolCallingManager.builder().build();
Prompt prompt = new Prompt("Look up order 42 and suggest next steps", options);

for (int round = 0; round < 8; round++) {
    ChatResponse response = chatModel.call(prompt);
    if (response == null) {
        throw new IllegalStateException("No model response received");
    }
    if (!response.hasToolCalls()) {
        // Final answer reached; application returns output to caller.
        break;
    }

    var requests = response.getResult().getOutput().getToolCalls();
    if (!approvalPolicy.allAllowed(requests)) {
        // Pause or return denial message per business workflow.
        // Do not call executeToolCalls while unapproved requests remain.
        break;
    }

    ToolExecutionResult result = manager.executeToolCalls(prompt, response);
    if (result.returnDirect()) {
        // Return tool result directly from result.conversationHistory();
        // do not issue another model turn.
        break;
    }
    prompt = new Prompt(result.conversationHistory(), options);
}
// When loop exits due to round limit, report an explicit error; never silently return stale output.
```

`ChatModel`, `ToolCallingManager`, `ToolExecutionResult`, and `Prompt` are Spring AI APIs; `approvalPolicy` is an illustrative application-authored object. This snippet demonstrates **control branches**; production code needs explicit return states for completion, denial, `returnDirect`, timeout, and round-budget exhaustion, plus consistent messaging for denied requests.

**When the model emits multiple tool calls in one response**, inspect the **entire batch** before calling `executeToolCalls`; approving solely by tool name while ignoring arguments can let out-of-scope operations slip through. `ToolExecutionResult.conversationHistory()` preserves the tool-request message, each call ID, and the matching `ToolResponseMessage`. Never concatenate all results into an un-correlated string without IDs. With `returnDirect`, direct return happens only when **all** tools in the batch declare `returnDirect=true`.

Never let `hasToolCalls()==true` alone drive an unbounded loop. Enforce service-level round limits, timeouts, and retries strictly for idempotent actions; Spring AI 2.1 adds default limits in `ToolCallingManager` of 40 calls **per tool** and 150 calls **total per user turn**. These limits do not replace the approval step.

### 7.1. When Pausing for User Confirmation

Not every confirmation scenario requires disabling the advisor. Spring AI 2.1 supports **Tool Call Confirmation**, allowing `ToolCallingAdvisor` to pause the loop when `ToolCallingManager` indicates confirmation is needed. For standard approval flows, evaluate `@Tool(requiresConfirmation = true)` or its metadata equivalent before building a custom loop. If business rules require deep intervention on every round, manual orchestration remains a clean option.

## 8. API and Property Migration Table

The table below focuses on changes directly impacting **auto-execution opt-out, tool registration, and loop control**. Most breaking changes landed in **2.0** and remain active in **2.1**; 2.1 adds tool limits and related policies.

| Before Upgrade | Spring AI 2.0+/2.1.0 | Impact / Fix |
| --- | --- | --- |
| `.internalToolExecutionEnabled(false)` / `true` | **Removed** from `ToolCallingChatOptions` and provider options | Delete builder call. Use `ChatClient` + advisor or `ChatModel`/`ChatClient` opt-out for manual orchestration. |
| `spring.ai.<provider>.chat.internal-tool-execution-enabled` | **Removed** | Delete provider property; it is not an alias for the new property. |
| No standalone auto-advisor switch | `spring.ai.chat.client.tool-calling.enabled` (default `true`) | Disable auto-registration on auto-configured `ChatClient` via `false`. |
| No per-request opt-out flag in new advisor path | `AdvisorParams.toolCallingAdvisorAutoRegister(false)` | Disable auto-registration on **one request**; inspect manually registered advisors too. |
| `ToolExecutionEligibilityPredicate` / `DefaultToolExecutionEligibilityPredicate` | **Removed** | Use `ToolExecutionEligibilityChecker` in `ToolCallingAdvisor.Builder`, or as a Boot-discovered bean; no `ChatModel`-level hook remains. |
| `ToolCallAdvisor` | `ToolCallingAdvisor` | Update class/import names and advisor setup. |
| `SpringBeanToolCallbackResolver`, `.toolNames(...)`, `toolBeanDefinitionNames` | **Removed** | Declare `ToolCallback` beans or `@Tool` objects and pass via `.tools(...)` / `.toolCallbacks(...)`. |
| `FunctionCallback`, `FunctionCallingOptions`, `.functions(...)` | Legacy API **removed** | Use `ToolCallback`, `FunctionToolCallback`, `ToolCallingChatOptions`, and `.tools(...)`. |
| `.streamToolCallResponses(...)` on advisor builder | **Removed** | Use an observation advisor **inside** the loop or orchestrate manually to emit progress. |
| `spring.ai.chat.client.tool-calling.stream-tool-call-responses` and `spring.ai.chat.client.tool-search-advisor.stream-tool-call-responses` | **Removed**; legacy config may be ignored | Remove properties; they were not renamed to another streaming flag. |
| `.tools(Consumer<ToolSpec>)` / `.defaultTools(Consumer<ToolSpec>)` | **Removed** | Pass `@Tool` objects, `ToolCallback`, or `ToolCallbackProvider` directly; pass context via `toolContext(...)`. |
| `ChatOptions.copy()` / `*Options.fromOptions(...)` | **Removed** (options are immutable) | Use `original.mutate().…​.build()`; do not mutate options collections in place. |
| Manually registering advisor on request when auto-add is active | `ChatClient` auto-registers one `ToolCallingAdvisor` | Remove duplicate registration; if writing a custom loop-owning advisor, implement `ToolAdvisor`. |
| No default limit on call counts | Spring AI 2.1: default `ToolCallingManager` limits | Monitor limit-exceeded events, tune via `spring.ai.tools.limits.*` or builder if needed, and design for idempotency. |

**Version property note:** in Spring AI 2.1, `ChatOptions` and provider options are **immutable**; builders use `mutate()` to create modified copies. Provider model properties also underwent changes (such as flattening the `.options` prefix); never conclude a tool upgrade succeeded merely because properties bind without error. For OpenAI, tool schema `strict` defaults to `false` in 2.1 (enable via `OpenAiChatOptions.builder().strict(true)`); `strict` governs provider schema validation, **not** tool execution toggling.

### 8.1. Customizing the Advisor's Tool Execution Condition

In 2.1, the default condition checks whether the response contains at least one tool call. When provider-specific behavior demands customization:

```java
// Can be registered as a Spring bean when using auto-config.
@Bean
ToolExecutionEligibilityChecker toolExecutionEligibilityChecker() {
    return response -> response != null && response.hasToolCalls();
}
```

Here the example returns the **exact default condition** simply to illustrate the new extension point. Avoid hardcoding `finishReason == "tool_calls"` to decide eligibility: providers may emit other finish reasons, or emit a normal finish reason alongside tool calls. The checker only governs loop continuation; **per-tool authorization still belongs in the application**.

### 8.2. Why Was `streamToolCallResponses` Removed?

The legacy option streamed **tool requests** outward without emitting the corresponding **tool response messages**, risking incomplete half-pairs in chat memory. Consequently, Spring AI removed it. To observe individual rounds, register a `CallAdvisor`/`StreamAdvisor` with an order **greater than** `ToolCallingAdvisor.DEFAULT_ORDER` (default `Ordered.HIGHEST_PRECEDENCE + 300`) so it executes inside the loop, or orchestrate manually.

In 2.1, **partial** `ToolCallPart` fragments in streaming are not complete calls; `ChatResponse.hasToolCalls()` ignores them. When orchestrating streams manually, aggregate complete turns via `MessageAggregator` (for `ChatModel`) or `ChatClientMessageAggregator` (for `ChatClient`) before executing. Receiving JSON argument deltas in the UI does not mean a callback ran.

## 9. Configuration Patterns When Migrating from Spring AI 1.x

**Before — application approves tools manually via `ChatModel`:**

```java
// Example for Spring AI 1.x
ChatOptions oldOptions = ToolCallingChatOptions.builder()
    .toolCallbacks(ToolCallbacks.from(orderTools))
    .internalToolExecutionEnabled(false)
    .build();
ChatResponse raw = chatModel.call(new Prompt(question, oldOptions));
```

**After — Spring AI 2.1, keeping direct `ChatModel` usage:**

```java
ToolCallback[] tools = ToolCallbacks.from(orderTools);
ChatOptions newOptions = ToolCallingChatOptions.builder()
    .toolCallbacks(tools)
    .build();
ChatResponse raw = chatModel.call(new Prompt(question, newOptions));
// No automatic callback execution; app checks hasToolCalls(), validates, and executes.
```

**After — keeping `ChatClient` for other advisors while executing tools manually:**

```java
ChatClientResponse pending = chatClient.prompt()
    .user(question)
    .tools(orderTools)
    .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
    .call()
    .chatClientResponse();
// Check pending.chatResponse().hasToolCalls() and verify permissions;
// then call ToolCallingManager, save history, and decide on the next turn.
```

**After — application wants the Spring AI-managed automatic loop:**

```java
String answer = chatClient.prompt()
    .user("Check status of order 42")
    .tools(orderTools)
    .toolContext(java.util.Map.of("tenantId", tenantId))
    .call()
    .content();
```

With `ToolContext`, populate `tenantId` from an authenticated security context—never from model-generated JSON. When moving from manual to automatic execution, scope allowed tools per request and expose mutating tools only after the workflow authorizes them. When human approval is needed, combine `requiresConfirmation` with service-layer policies.

## 10. Verifying Behavior After Upgrading

Do not just verify that the new version compiles. Use a fake/stub `ChatModel` emitting a **deterministic** tool-call response paired with an `AtomicInteger`-backed callback; compare model turns, callback counts, history, and return paths. Minimum test matrix:

| Scenario | Behavior to Assert |
| --- | --- |
| 1.x + `internalToolExecutionEnabled(false)` | Callback has not executed before caller invokes `ToolCallingManager`. Use as migration baseline. |
| 2.1 default `ChatClient` with `.tools(...)` | When model requests a valid tool, callback executes once per orchestrated call, model receives tool result, and flow completes. |
| 2.1 `ChatClient` + per-request opt-out | `ChatResponse.hasToolCalls() == true`, yet callback counter remains **0**. |
| 2.1 auto-configured `ChatClient` + global property `false` | Callback counter remains **0**; request still supplies registered tool definitions to the model. |
| 2.1 `ChatModel.call(prompt)` with tool callbacks | Receives raw tool request, callback counter **0**; do not expect a synthesized final answer. |
| Existing explicit `ToolCallingAdvisor` combined with opt-out | Detects advisor is still present and fixes wiring; do not assume opt-out strips manual advisors. |
| Two tools in one response, one risky unapproved tool | `executeToolCalls` is not called for the unapproved batch; zero side effects. |
| Approved tool executed by `ToolCallingManager` | Callback runs, `ToolResponseMessage` matches call ID, history holds complete tool request/response pair. |
| One tool `returnDirect=true`, another `false` | Loop does not stop immediately because not **all** tools are `returnDirect`. |
| Stream yields incomplete JSON fragment | Does not execute on partial chunk; executes only after aggregated response yields an approved complete call. |
| Round limit / timeout / tool error | Stops cleanly without swallowing errors or retrying side-effecting tools automatically. |
| Duplicate tool name or tool ungranted to user | Blocked by registry/allowlist; avoids picking the wrong callback when merging multiple tool sources. |

### 10.1. Tip for Testing Callback Invocation Counts

In your test suite, use a fake tool with a safe observable counter, such as:

```java
class CountingTools {
    private final java.util.concurrent.atomic.AtomicInteger invocations =
            new java.util.concurrent.atomic.AtomicInteger();

    @Tool(description = "Returns the number of times the tool was called")
    int getCount() {
        return invocations.incrementAndGet();
    }

    int invocationCount() {
        return invocations.get();
    }
}
```

Build a stub `ChatModel` returning an `AssistantMessage` requesting `getCount`, then test default `ChatClient`, opt-out, and direct `ChatModel` in turn. Asserting **counter == 0 or 1** provides behavioral proof; do not write tests that merely inspect config strings like `enabled=false`. For streaming, also test partial chunks arriving before the complete call to verify the tool never runs twice.

### 10.2. Diagnosing Unexpected Behavior

| Symptom | Likely Cause | First Thing to Check |
| --- | --- | --- |
| Compile error on `internalToolExecutionEnabled` / `toolNames` | API removed in 2.x | Check version-matched upgrade notes; switch to `toolCallbacks` / `AdvisorParams`. |
| Flag removed but tools never run | Calling `ChatModel` directly | Switch to auto `ChatClient` or invoke `ToolCallingManager` manually. |
| Global `enabled=false` set yet tools still execute | Manually constructed client, or an executing advisor was added | Inspect the actual client bean, advisor chain, and `executeToolCalls` call sites. |
| After opt-out, `.content()` is empty | Model is requesting a tool, no final text yet | Inspect `ChatResponse.hasToolCalls()` / `getToolCalls()`. |
| Tool runs twice or two advisor loops appear | Manually added `ToolCallingAdvisor` onto an auto-registering client | Keep one `ToolAdvisor` owning the loop; verify markers and ordering. |
| Request contains tool call but no callback found | Wrong tool registration, missing `ToolCallback`, name collision | Check callback list and tool names; never expose the whole catalog as a workaround. |
| Stream memory has tool request without response | Relied on legacy `streamToolCallResponses` / misordered custom observer | Remove old property; place observer inside the loop or manage history manually. |
| Loop runs indefinitely | Overly broad checker, missing round/time budget | Check `hasToolCalls()`, manager limits, and timeouts. |

## 11. Upgrade PR Review Checklist

1. Lock Spring AI/Boot BOMs, confirm 1.x vs. 2.x, and verify provider/model tool-calling support.
2. Remove `internalToolExecutionEnabled` and provider-specific properties; explicitly decide **who owns the loop** per endpoint.
3. When using auto `ChatClient`, audit risky tools in `defaultTools` and `tools`; never use global flags in place of business authorization.
4. When caller approval is needed, use `AdvisorParams.toolCallingAdvisorAutoRegister(false)` or direct `ChatModel`; inspect tool-call responses before invoking `ToolCallingManager`.
5. Migrate `toolNames` / bare `Function` beans, `ToolCallAdvisor`, `streamToolCallResponses`, `ToolSpec`, and legacy options per the migration table.
6. Customize `ToolExecutionEligibilityChecker` only when genuinely necessary; enforce permissions, schemas, `ToolContext`, and confirmation in the service layer.
7. Test both `call()` and `stream()`, multi-tool batches, `returnDirect`, failures, loop limits, idempotency, and tool-call ID history.
8. Trace correlation ID, tool-call ID, tool name, approval decision, and execution status; mask sensitive arguments/outputs and never log secrets.

## 12. Official Reference Documentation

1. [Spring AI 1.0.9 — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html) — 1.x `ChatModel` behavior and `internalToolExecutionEnabled(false)`.
2. [Spring AI 2.1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html) — 1.x to 2.0 upgrade notes (removed flags, tool loop, predicates, resolvers, streaming properties) and 2.1 notes (tool limits and options changes).
3. [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html) — auto advisor, opt-out, `ToolCallback`, `ToolContext`, result handling, and execution authorization.
4. [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html) — `ToolAdvisor` marker, advisor ordering, disabling auto-registration, and loop observation hooks.
5. [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html) — raw model responses, `ToolCallingManager`, passing tools, and manual loop orchestration.
6. [Spring AI 2.0 — Tool Calling in Spring AI 2.0](https://spring.io/blog/2026/06/15/spring-ai-composable-tool-calling/) — rationale for moving the tool loop to the advisor chain.
7. [Spring AI 2.1.0 GA](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/) — release milestone and streaming/tool-calling changes.

**Key reminder:** in Spring AI 2.1, "disabling auto-execution" means **disabling `ToolCallingAdvisor`'s automatic loop on `ChatClient`**, or **calling `ChatModel` directly**, which has no internal loop. In both cases the model can still propose tools; the caller decides whether to execute or reject them. Removed properties must be migrated per the upgrade guide, while real execution authorization must always be enforced by the application and services.
