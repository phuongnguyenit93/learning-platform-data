# Moving from the 1.x ChatModel Internal Loop to the 2.x Mechanism

> **Chapter:** Upgrades  
> **Module:** `SPRING_AI_TOOL_CALLING`  
> **Reference Baseline:** Spring AI **1.1.x → 2.0.x → 2.1.0** (stable 2.1.0 release, November 2026).
>
> This lesson focuses on the tool-calling loop in Java applications: how `@Tool`, `ToolCallback`, JSON Schema, `ToolContext`, execution authorization, conversation history, multi-turn calls, failures, and testing change when moving from the 1.x `ChatModel` architecture to 2.x.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain the **exact architectural shift**: the internal auto-execution loop inside 1.x `ChatModel` was removed; 2.x `ChatClient` orchestrates via `ToolCallingAdvisor`, or the application orchestrates manually when using low-level `ChatModel`.
2. Identify 1.x code that will **fail to compile** versus code that still compiles yet **changes behavior** after upgrading.
3. Migrate a feature using `@Tool`/`ToolCallback` to 2.x `ChatClient` while preserving `ToolContext`, authorization checks, multi-tool calls, and final responses.
4. Orchestrate manually with `ToolCallingManager` when a custom orchestrator is genuinely required; handle conversation history and `returnDirect` properly.
5. Verify blocking/streaming execution paths, access permissions, retries, loop limits, and post-upgrade observability.

## 2. Concept: The Model Requests, the Application Executes

A user asks: "Where is order ORD-108 in transit?" The application exposes the `get_order_status` tool definition—comprising its name, description, and JSON Schema for input `orderId`—to the model. The model can return a tool-call request, for example:

```json
{
  "name": "get_order_status",
  "arguments": "{\"orderId\":\"ORD-108\"}"
}
```

This is a **logical illustration**; the exact wire structure varies by provider. The model **never directly calls** a repository, REST API, or database. The application must resolve the matching `ToolCallback`, validate parameters and permissions, execute the tool, feed the result back to the model, and repeat until a final answer is produced.

**Key upgrade question:** which layer owns the cycle of "receive tool call → run callback → append tool result → re-invoke model"?

### Spring AI 1.x: Loop Inside Each ChatModel

```mermaid
flowchart TB
    A["App calls ChatModel.call(prompt)"] --> B["Provider ChatModel implementation"]
    B --> C["Send tool list to model"]
    C --> D{"Response has tool calls?"}
    D -- "Yes" --> E["ChatModel resolves and executes ToolCallback"]
    E --> F["Append result to messages"]
    F --> C
    D -- "No" --> G["Return final answer"]
```

In Spring AI 1.x, `ChatModel` ran an internal loop by default whenever internal tool execution was enabled. `ChatClient` could sit as a façade in front of this path, yet the loop still lived inside the model implementation. Options such as `internalToolExecutionEnabled` controlled whether execution was automatic or self-managed.

### Spring AI 2.x: Loop in the Advisor or Application

```mermaid
flowchart TB
    A["App calls ChatClient.prompt().call()"] --> B["ToolCallingAdvisor in advisor chain"]
    B --> C["ChatModel.call(prompt)"]
    C --> D{"Response has tool calls?"}
    D -- "Yes" --> E["ToolCallingManager executes ToolCallback"]
    E --> F["Advisor appends ToolResponse to history"]
    F --> C
    D -- "No" --> G["Return final response"]
```

With 2.x `ChatClient`, `DefaultChatClient` automatically registers **one** `ToolCallingAdvisor` unless explicitly disabled; that advisor delegates execution to `ToolCallingManager`. If you call `ChatModel.call(prompt)` or `ChatModel.stream(prompt)` **directly**, they only send tool definitions and return the model's raw response—they **do not execute** tool calls.

This is a **behavioral and responsibility** change, not a mere API rename. Bumping dependencies to 2.x while keeping legacy `ChatModel.call(...)` calls can produce "AI keeps asking to call tools, yet the database is never queried."

## 3. Comparing 1.x and 2.x Side by Side

| Aspect | Spring AI 1.x | Spring AI 2.x (2.1.0 baseline) | Action Required |
| --- | --- | --- | --- |
| Who runs the tool loop? | Inside provider `ChatModel` | `ChatClient`'s `ToolCallingAdvisor` or an application-written loop | Choose **one loop owner** |
| `ChatModel.call(prompt)` with tools | Could auto-execute and re-invoke model | Returns tool-call request, **does not execute** | Move up to `ChatClient` or use `ToolCallingManager` manually |
| `ChatModel.stream(prompt)` | Could use internal loop | Low-level streaming response; does not auto-run tools | Use `ChatClient.stream()` or aggregate/manage streams per round |
| `internalToolExecutionEnabled` | Used to toggle internal loop | **Removed** from `ToolCallingChatOptions`/provider options and legacy properties | Remove setters/properties |
| `ToolExecutionEligibilityPredicate` | Legacy extension point tied to model/options | **Removed**; use advisor `ToolExecutionEligibilityChecker` when needed | Move decision logic to the advisor |
| `ToolCallback`, `@Tool` | Define and execute tools | Still used, routed through `ToolCallingManager` | Keep contracts, check schemas/names |
| `Function` bean + `toolNames(...)` | Had name-based resolution | `SpringBeanToolCallbackResolver` and `toolNames()` removed | Register explicit `ToolCallback`/`@Tool` |
| Memory/advisors | Typically saw only user/final assistant while loop was inside model | Advisor order determines whether memory sits outside or inside the tool loop | Check history and avoid duplicate tool transcripts |
| Observability | Observed via legacy model/tool hooks | Observations on tool/advisor across multiple rounds in the advisor chain | Check traces, call counts, and token usage |
| Loop termination | Depended on provider/model loop | Clear advisor/manager APIs plus tool call limits in 2.1 | Configure appropriate limits and handle limit exceeded |
| `returnDirect` | Concept of direct result | Advisor stops and returns tool result directly when conditions hold | Ensure app does not assume LLM-synthesized text is always present |

**Version note:** the core change "remove the loop inside `ChatModel`" is documented officially under **Upgrading to 2.0.0**. Additions specific to **2.1.0** (such as default tool-call limits, usage aggregation changes, and session memory) must be checked separately rather than conflated with 2.0.0.

## 4. Quick Upgrade: Moving Direct ChatModel Calls to ChatClient

### 4.1. Typical 1.x "Before" Example

The snippet below represents legacy usage; **do not use it to compile on 2.x**:

```java
// Spring AI 1.x — illustrates legacy code relying on model auto-executing tools.
ToolCallback[] callbacks = ToolCallbacks.from(new OrderTools(orderService));

ChatOptions options = ToolCallingChatOptions.builder()
    .toolCallbacks(callbacks)
    .internalToolExecutionEnabled(true) // REMOVED in 2.x
    .build();

ChatResponse response = chatModel.call(
    new Prompt("Status of order ORD-108?", options)
);

// In 1.x with internal loop: usually already the final answer.
String answer = response.getResult().getOutput().getText();
```

If you keep `chatModel.call(...)` on 2.x after deleting `internalToolExecutionEnabled(...)`, the code may run yet return a `ChatResponse` with `hasToolCalls() == true`. No call to `OrderTools` occurs. Reading `getText()` from that response may yield empty text or not the answer the user expected.

### 4.2. Preferred 2.1.0 "After" Example

```java
import java.util.Map;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.tool.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

record OrderStatus(String orderId, String state) {}

interface OrderService {
    // Implementation must verify tenant and permission to view order.
    OrderStatus findForUser(String tenantId, String userId, String orderId);
}

final class OrderTools {
    private final OrderService orderService;

    OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(
        name = "get_order_status",
        description = "Look up status of an order the user is authorized to view. " +
                      "Do not create, modify, or cancel orders."
    )
    public OrderStatus getOrderStatus(
            @ToolParam(description = "Order ID, e.g. ORD-108")
            String orderId,
            ToolContext toolContext) {

        if (orderId == null || !orderId.matches("ORD-[0-9]{1,12}")) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        Object tenant = toolContext.getContext().get("tenantId");
        Object user = toolContext.getContext().get("userId");
        if (!(tenant instanceof String tenantId) || tenantId.isBlank()
                || !(user instanceof String userId) || userId.isBlank()) {
            throw new SecurityException("Missing authenticated identity");
        }
        return orderService.findForUser(tenantId, userId, orderId);
    }
}

final class OrderAssistant {
    private final ChatClient chatClient;
    private final OrderTools orderTools;

    OrderAssistant(ChatModel chatModel, OrderService orderService) {
        this.chatClient = ChatClient.create(chatModel);
        this.orderTools = new OrderTools(orderService);
    }

    String ask(String question, String authenticatedTenant, String authenticatedUser) {
        // Identity must be server-authenticated, never taken from model messages.
        return chatClient.prompt()
            .user(question)
            .tools(orderTools)
            .toolContext(Map.of(
                "tenantId", authenticatedTenant,
                "userId", authenticatedUser))
            .call()
            .content();
    }
}
```

**Expected flow on 2.1.0:**

1. `ChatClient` sends the `get_order_status` schema to the model.
2. If the model requests the tool, `ToolCallingAdvisor` detects the tool-call response.
3. `ToolCallingManager` resolves the callback, deserializes JSON into `orderId`, and invokes the Java method with `ToolContext`.
4. The service verifies permissions, queries the order, and returns `OrderStatus`.
5. The advisor appends the result to history, re-invokes the model, and `.content()` returns the final answer.

Reusing a stably configured `ChatClient` across requests is appropriate; each `.prompt()` call builds a dedicated request spec. Never store `tenantId`/`userId` in fields on `OrderTools`; `ToolContext` should be constructed freshly per request with server-side data, and the service must still check resource permissions.

**Key takeaway:** even though older code may already use `ChatClient` rather than `ChatModel`, upgrading does not necessarily require rewriting every call site. `ChatClient.prompt().tools(...).call()` remains the recommended pattern; audit places customizing loops, advisor ordering, default tools, and observability.

## 5. Inside ToolCallingAdvisor: What Moved Where

`ToolCallingAdvisor` is a **recursive advisor** in the advisor chain; each round producing a tool call re-enters the downstream portion of the chain. By default, it manages the full history of the active turn:

```text
user prompt
  → model response: tool_call(get_order_status, {"orderId":"ORD-108"})
  → callback result: {"orderId":"ORD-108","state":"IN_TRANSIT"}
  → model response: "Order ORD-108 is in transit."
```

Both the tool-call request and the tool result must appear in the messages when re-invoking the model. Sending only a tool result string while omitting the preceding assistant tool request causes some providers to reject the call or leaves the model unable to correlate results with requests.

Components to distinguish:

| Component | Role |
| --- | --- |
| `ToolDefinition` | Name/description/`inputSchema`; tells the model what it can request |
| `ToolCallback` | Java contract to execute a single tool |
| `ToolCallingManager` | Resolves tools, runs callbacks, converts errors/results, returns `ToolExecutionResult` |
| `ToolCallingAdvisor` | Coordinates model → tool → model rounds, manages history and stop points |
| `ChatClient` | High-level entry point executing the advisor chain |
| `ChatModel` | Single provider invocation (blocking/streaming) returning raw responses |
| `ToolContext` | Application data passed directly to callbacks, never generated by the model |

Spring AI 2.1.0 enforces the rule of **one `ToolAdvisor` in the chain**. `DefaultChatClient` uses the default advisor automatically or accepts a single custom replacement tool advisor. Do not insert two `ToolCallingAdvisor` instances expecting two-tier tool execution; such a configuration may be rejected when building the chain.

When you need logging or adjustments before/after each round, inspect `ToolCallingAdvisor` hooks: `doInitializeLoop`, `doBeforeCall`, `doAfterCall`, `doFinalizeLoop`, and their streaming counterparts. Most applications only need to configure the advisor or place other advisors at appropriate orders.

## 6. When Forced to Use ChatModel Directly: Self-Managed Loop

Infrastructure libraries, workflow engines, or custom orchestrators may prefer not to use `ChatClient`. In that case, you must **write the full loop yourself**. The blocking pattern below is adapted from the Spring AI 2.1.0 documentation and illustrates the core mechanism:

```java
// Related types:
// ChatModel, ChatOptions, ToolCallingChatOptions, Prompt, ChatResponse,
// ToolCallback, ToolCallbacks, ToolCallingManager, ToolExecutionResult

ToolCallback[] callbacks = ToolCallbacks.from(new OrderTools(orderService));
ChatOptions options = ToolCallingChatOptions.builder()
    .toolCallbacks(callbacks)
    .build();

ToolCallingManager manager = ToolCallingManager.builder().build();
Prompt prompt = new Prompt("Status of order ORD-108?", options);

ChatResponse response = chatModel.call(prompt);

while (response.hasToolCalls()) {
    ToolExecutionResult result = manager.executeToolCalls(prompt, response);

    if (result.returnDirect()) {
        // Return tool result directly to API layer per application contract.
        // Do not call the model for another turn.
        handleDirectToolResult(result.conversationHistory());
        break;
    }

    // Includes user, assistant tool-call request, and tool response.
    prompt = new Prompt(result.conversationHistory(), options);
    response = chatModel.call(prompt);
}

if (!response.hasToolCalls()) {
    String finalAnswer = response.getResult().getOutput().getText();
    deliverToCaller(finalAnswer);
}
```

`handleDirectToolResult(...)` and `deliverToCaller(...)` are boundary placeholders; this snippet illustrates the loop structure rather than a standalone runnable method. In production, funnel both `returnDirect` and final answers through a **single output pathway**. For `ToolContext`, configure the appropriate options/context types or pass it via `Prompt` per the low-level API; never assume `ChatClient` context carries into direct `ChatModel` calls.

Edge cases to clarify:

- `response.hasToolCalls()` is the guard before executing tools. A single response may carry **multiple** tool requests; let `ToolCallingManager` dispatch each callback.
- `manager.executeToolCalls(prompt, response)` returns a `ToolExecutionResult`. `conversationHistory()` provides the message list for the next round; do not manually extract only tool results.
- If `result.returnDirect() == true`, do not query the model again. In a multi-tool batch, return-direct triggers only when **all** tools in the batch are marked as direct-return.
- The loop must enforce termination when no tool calls remain, total round/timeout caps, error handling, and authorization checks. `ToolCallingManager` 2.1 enforces tool-call limits, but the application must still bound total model round-trips, token/time budgets, and retries.
- When orchestrating manually, you own session context, history, observability, and missing-tool behavior. Do not rely on side effects from an advisor chain you bypassed.

### 6.1. When You Need "Raw Tool Calls" While Still Using ChatClient

If you want to inspect or approve tool calls before running them, Spring AI 2.x allows **disabling auto-registration per request**:

```java
ChatClientResponse raw = chatClient.prompt()
    .user("Check order ORD-108")
    .tools(orderTools)
    .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
    .call()
    .chatClientResponse();

ChatResponse response = raw.chatResponse();
if (response != null && response.hasToolCalls()) {
    // Inspect, approve, or orchestrate manually with ToolCallingManager.
}
```

`AdvisorParams` belongs to the Spring AI advisor API; add the corresponding imports in application code. Avoid checking `.content()` to detect tool calls since it only extracts text and can be empty when the model requests a tool. Application-wide auto-registration can be disabled via:

```properties
spring.ai.chat.client.tool-calling.enabled=false
```

This property affects every auto-configured `ChatClient`, so evaluate carefully before enabling it. In standard scenarios, **keep the default advisor** and only take manual control when business requirements truly demand it.

## 7. Advisor Ordering, Memory, and Conversation History

This is an architectural difference easily overlooked. In 1.x, when the loop lived hidden inside `ChatModel`, an outer memory advisor usually saw only the user/final assistant pair, missing individual tool requests and results. In 2.x, **advisor ordering** governs which history is observed and stored.

- **Memory outside the loop:** loads history once before tool execution and persists user/final assistant turns once the loop finishes. This mirrors 1.x behavior most closely.
- **Memory inside the loop:** can record assistant tool-call and tool-response turns. The repository must serialize every message type cleanly, or conversation history can become corrupted.
- By default, `ToolCallingAdvisor` tracks history across rounds internally; if an inner memory advisor also persists turns, avoid duplicate recording. `DefaultChatClient` adjusts recognized memory advisors automatically during auto-registration; when wiring advisors manually, check `disableInternalConversationHistory()`.

**2.1.0 milestone:** `ChatMemory` and `MessageChatMemoryAdvisor` are marked *deprecated* ahead of moving to the **Session API**. For long-term upgrades, inspect session memory and conversation storage semantics instead of investing deeper into deprecated APIs. Within the same session, the application must guard against concurrent requests interleaving history; moving the loop to an advisor **does not automatically serialize** concurrent turns on the same conversation.

### 7.1. Avoid Running the Wrong Advisor Twice

Spring AI 2.x lets other advisors run **inside** or **outside** the loop. Placing retry, logging, RAG, or permission advisors without checking order can cause upgraded code to run them once per model round instead of once per user request. Inspect the actual advisor chain order and clarify which operations are *per-turn* versus *per-model-call*.

## 8. Related API and Configuration Upgrades

### 8.1. Removing Model-Level Loop Flags

**Before (1.x):**

```java
ToolCallingChatOptions.builder()
    .toolCallbacks(callbacks)
    .internalToolExecutionEnabled(false)
    .build();
```

**After (2.x, when self-managing):**

```java
ToolCallingChatOptions.builder()
    .toolCallbacks(callbacks)
    .build();
```

Whether the old flag was `true` or `false`, 2.x no longer accepts it. The `spring.ai.<provider>.chat.internal-tool-execution-enabled` property was also removed. Direct calls through `ChatModel` are always low-level; automatic execution goes through `ChatClient` advisors.

### 8.2. Replacing Legacy Function Beans + toolNames

In 1.x code, a `Function` bean could be resolved by name via `toolNames("currentWeather")`. 2.x removed `SpringBeanToolCallbackResolver` for that pattern as well as `toolNames()`. Register tools explicitly:

```java
@Bean
ToolCallback getWeatherTool(WeatherService service) {
    return FunctionToolCallback.builder(
            "get_weather",
            (WeatherRequest input) -> service.getWeather(input.city()))
        .description("Get weather information by city name")
        .inputType(WeatherRequest.class)
        .build();
}

record WeatherRequest(String city) {}
```

Then pass the callback to `.tools(getWeatherTool)` or `.defaultTools(getWeatherTool)` according to your access policy. `@Tool` remains the simpler choice when you own the Java method; both ultimately produce a `ToolCallback`. Stop assuming ordinary `Function` beans will be auto-discovered for the model.

### 8.3. Default Tools and Execution Permissions

In `ChatClient`, request-level `.tools(...)` **augments** client-level `.defaultTools(...)`; it does not remove default tools. When catalogs must vary by role, attach tools **per request** instead of registering sensitive actions as defaults and expecting omission from the request spec to hide them.

In low-level `ChatModel`, tool callbacks in request options can **replace** model-level default options (unlike `ChatClient`). Verify this precedence carefully when migrating tools from provider options to `ChatClient`.

Spring AI 2.1.0 also tightens execution of unattached tools: falling back to the application resolver when a model names a tool not attached to the request is disabled by default. Do not rebuild a "call any bean by name" workaround to mimic the old behavior.

## 9. Errors, Retries, Limits, and Side Effects

Moving the loop changes **where failures surface** and **how many times tools are called**. Consider a `reserve_inventory` tool that reserves stock: one model turn might request it multiple times, or the app might retry after a timeout. Upgrades must ensure actions cannot run twice unintentionally.

### 9.1. Limits in 2.1.0

`DefaultToolCallingManager` in 2.1.0 sets default thresholds:

| Limit | Default | Scope |
| --- | ---: | --- |
| Calls to **a single tool** | **40** | One user turn |
| Total tool calls | **150** | One user turn |

These can be adjusted via `ToolCallingManager.builder().maxCallsPerTool(...)`, `.maxTotalToolCalls(...)`, or documented `spring.ai.tools.limits.*` properties. They are not limits on concurrent HTTP requests, provider quotas, or model round-trips. The limit counter inspects the turn's tool-response history rather than a shared mutable field on the manager, allowing the manager to be safely shared under that contract.

When a limit is exceeded, the advisor returns a response carrying finish-reason/metadata reflecting `ToolCallLimitExceededException` behavior. The application should detect this condition and terminate gracefully. Some tools may already have executed before the batch exceeded the limit; never blindly retry the whole batch when side effects exist.

### 9.2. Avoid Returning Internal Error Details to the Model

By default, `DefaultToolExecutionExceptionProcessor` can convert a `RuntimeException` message into a tool result sent to the model. If the exception message includes tokens, SQL, tenant details, or customer data, that leaks sensitive information. Configure:

```properties
spring.ai.tools.throw-exception-on-error=true
```

to propagate failures to the caller layer (designing appropriate error mapping there), or implement a processor returning sanitized messages. Every callback must still validate JSON inputs, tenant/user from `ToolContext`, business permissions, timeouts, and transaction state.

### 9.3. Action Confirmation

Spring AI 2.1.0 provides `@Tool(requiresConfirmation = true)` and `ToolCallConfirmationPolicy` for tools requiring human approval. When the loop pauses, the application receives a pending decision request; the advisor does not hold paused state in memory. Persist the relevant prompt/response if recovery across restarts is required. For mutating commands, combine confirmation, service-layer authorization, and idempotency keys; never treat a prompt saying "please ask first" as a reliable enforcement policy.

## 10. Streaming in 2.x: Verify Chunked Output Too

Upgrading from 1.x `ChatModel.stream(prompt)` to 2.x has clear impact: model-level streaming **does not** orchestrate the tool loop. Use:

```java
Flux<String> stream = ChatClient.create(chatModel)
    .prompt()
    .user("Check status of order ORD-108")
    .tools(new OrderTools(orderService))
    .stream()
    .content();
```

`Flux` here is `reactor.core.publisher.Flux`. With `.stream().content()`, the UI receives final/post-round text content; if you need to observe tool-call progress, stream `ChatResponse`/parts or use observation hooks. **Partial tool-call argument deltas** may stream as incomplete parts; **never execute callbacks on partial JSON fragments**. Execute only once tool requests are complete and `hasToolCalls()` is valid.

If you use `ChatModel.stream(prompt)` directly, aggregate chunks into a `ChatResponse` before checking `hasToolCalls()` (2.1 docs illustrate `MessageAggregator`). After each tool execution, build a new prompt containing full history and open a new model stream. Simply concatenating text chunks is insufficient to reconstruct assistant tool calls and tool results.

## 11. Migration Test Scenarios

You cannot prove an upgrade succeeded simply because "the server starts" or "the model produces an answer." You must verify end-to-end results and callback execution counts.

| Test Case | Expected 1.x Path | 2.x Behavior to Verify |
| --- | --- | --- |
| User asks a question needing 1 tool | `ChatModel.call` runs tool and returns answer | `ChatClient` runs the right callback **once** and returns final answer |
| User needs two sequential tools | Internal loop runs multiple rounds | Advisor runs all needed rounds; tool results enter history |
| Direct `ChatModel` call | Often auto-executed if internal enabled | `hasToolCalls() == true`; **callback has not run** unless app invokes manager |
| Missing/wrong-type input | Callback layer handles error | JSON Schema/deserialization and domain validation still block bad data |
| Unauthorized user | Forbidden action blocked | Tool is unattached or service denies; `ToolContext` carries verified principal |
| Model requests unregistered tool | Sensitive service not called | Fallback disabled; tools outside attached allowlist cannot run |
| Tool returns `returnDirect` | Skips extra model round if direct | Advisor stops properly; do not assume LLM-generated text always exists |
| Model loops infinitely on tool calls | Could run excessively | Manager limits plus total deadline cleanly stop the loop |
| Tool throws SQL/HTTP error | Error hides internal details | Processor does not leak stack traces or credentials to the LLM |
| Streaming with tool calls | Output streamed via old path | Never executes on partial deltas; 2.x stream completes full loop |
| Memory records conversation | User/final assistant stored | No duplicate user messages or orphaned tool transcripts |
| Retrying a write tool | Could duplicate action | Idempotency ensures the write happens at most once |

### 11.1. Minimal Test Using a Fake Tool

One worthwhile test: use a callback counting invocations with an `AtomicInteger`; a fake `ChatModel` returns a `ChatResponse` containing a tool request on round one and a text answer on round two. When invoked via `ChatClient`, assert the callback count is 1 and the round-two model input includes the assistant tool-request / tool-response **pair**; when invoked via `ChatModel` directly, assert the callback count is 0 before the app calls the manager. You do not need live LLM API calls to verify this architectural difference.

After unit tests, run integration tests against a real provider to catch differences in tool-call formatting and schema enforcement; never rely solely on natural-language output text to infer whether a tool actually executed.

### 11.2. Post-Deployment Observability

Trace correlation IDs end to end across `HTTP → ChatClient → ChatModel → ToolCallingAdvisor → ToolCallingManager → business service`; track model round-trips, tool-call counts, latency, token usage, and limit-exceeded stops. Spring AI 2.1.0 accumulates `Usage` across all model calls in the loop inside `ToolCallingAdvisor`; dashboards or tests expecting only the final round's token count need updating.

Restrict logging of raw inputs and tool outputs, since payloads may contain customer data and secrets. Verify observation/span names during upgrades so alerts do not silently break on renamed 1.x labels.

## 12. Practical Upgrade Roadmap

1. **Locate 1.x code:** search for `chatModel.call(`/`chatModel.stream(` paired with tool callbacks, `internalToolExecutionEnabled`, `toolNames`, custom resolvers, and `while` loops executing tools manually.
2. **Pick the API for the job:** for standard chat/RAG/agents, move to `ChatClient`; for workflow engines intentionally owning the loop, stay on `ChatModel` with `ToolCallingManager`.
3. **Remove deleted APIs:** strip `internalToolExecutionEnabled` flags and properties, replace `Function` bean resolution with explicit `ToolCallback`/`@Tool`, and migrate custom eligibility logic into `ToolCallingAdvisor` if needed.
4. **Enforce permissions:** select tools per role/request; pass tenant/user via trusted `ToolContext` and authorize in the service; never let prompts or schemas grant access.
5. **Verify history:** test assistant tool-call ↔ tool-response pairing, advisor/memory order, concurrent turns in the same session, `returnDirect`, and streaming.
6. **Protect the system:** configure limits, deadlines, error policies, idempotency, and observability; identify operations requiring human confirmation.
7. **Run migration verification:** logic-level tests with fake models, provider integration tests, and load/concurrency tests for stateful tools; compare callback counts, side effects, latency, and token usage before and after.
8. **Controlled rollout:** deploy to canary or a traffic slice, monitor tool-call success rates, authorization denials, tool-limit-exceeded events, and retries; keep a dependency rollback path ready if compatibility gaps emerge.

## 13. Common Misconceptions

**"Just deleting `internalToolExecutionEnabled(true)` is enough."** Incorrect. 2.x `ChatModel` no longer runs an auto-execution loop; you must move to `ChatClient` or orchestrate manually.

**"Putting `@Tool` on a method means it runs automatically whenever the model asks."** `@Tool` only builds the definition and callback. The model emits a request; `ToolCallingManager` plus an orchestrator actually run it.

**"2.x `ChatClient` always returns text content."** By default with valid tools it runs the loop, yet `returnDirect`, errors, limits, or advisor opt-out can alter output. Direct `ChatModel` calls can return tool-call responses with no final text.

**"I need to add one `ToolCallingAdvisor` per tool."** A single advisor manages the entire loop. `DefaultChatClient` registers one automatically; adding a duplicate `ToolAdvisor` can cause an error.

**"Memory automatically persists every tool response cleanly."** You must check advisor ordering, repository message-type support, and session concurrency; never duplicate transcripts by enabling both internal history and inner-loop memory.

**"Upgrading to 2.1 removes the need for authorization checks."** Tool calling on every version requires the application to authenticate callers, enforce limits, prevent duplicate retries, and validate inputs. The model only proposes actions.

## 14. Cross-Checked References

1. [Spring AI 2.1.0 — Upgrading to 2.0.0 / Tool Calling](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): **Removed: Internal Tool Execution Loop in ChatModel**, `internalToolExecutionEnabled`, `ToolExecutionEligibilityChecker`, `SpringBeanToolCallbackResolver`/`toolNames()`, auto-registration changes, and API migration.
2. [Spring AI 1.1.x — Tool Calling](https://docs.spring.io/spring-ai/reference/1.1/api/tools.html): historical calling paths, `@Tool`, `ChatModel`, and internal tool execution.
3. [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallingAdvisor` + `ToolCallingManager` architecture, JSON Schema, `ToolContext`, result conversion, exception processing, limits, streaming, and observability.
4. [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html): `ChatModel` non-auto-execution, `hasToolCalls()` / `executeToolCalls()` / `conversationHistory()` loop pattern, and default vs. request tools differences.
5. [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): auto-registration, single `ToolAdvisor` rule, builders, hooks, memory, and per-request opt-out.
6. [Spring AI 2.1.0 — Session API](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): session memory and concurrent turn considerations.

**Verification scope:** This lesson uses official Spring AI **2.1.0** documentation at the time of writing. "Before" Java snippets illustrate 1.x patterns for identification; low-level and test snippets are illustrative patterns requiring actual project imports, adapters, services, and dependencies. No build execution or dedicated Content QA pass was run while authoring this article.
