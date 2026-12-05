# Setting Time, Token, and Action Budgets

In Spring AI Tool Calling, one user turn does not necessarily equal one model call. `ChatClient` can receive a request, call the model once, execute a `ToolCallback`, return the tool result to the model, and continue for multiple rounds. A valid yet unbounded sequence can generate dozens of model rounds, hundreds of API calls, expensive queries, and latency far beyond what users tolerate.

For example, take the request "check inventory, compare three shipping options, and place an order for me": a model might repeatedly call `inventory_check`, `shipping_quote`, or `orders_create`. If each round tries another option without a stopping condition, the problem is not just token cost; data mutations can occur unexpectedly. In a Spring AI project, **the application owns tool execution** and must decide upfront how much time, how many tokens, and how many actions a single request may consume.

This lesson builds a **budget policy** per request/turn and workflow, distinguishes provider quotas from application limits, guides using `ToolCallingManager` limits in supported versions, adds deadline/usage guards, and tests budget-exceeded scenarios. The numbers in examples are **illustrative figures**, not fixed defaults or recommendations for every product.

## Three Distinct Yet Related Budgets

| Budget axis | Question to answer | Unit | Main control points |
| --- | --- | --- | --- |
| **Time** | How long can the user wait? | ms, seconds, deadline | Entry point, each model call, HTTP tool/SDK, retries, and queues. |
| **Tokens** | How many input/output tokens may a turn consume? | tokens or estimated cost | Before each model call, after receiving `Usage`, summed across rounds. |
| **Action count** | How many model/tool invocations and side effects are permitted? | Call counts, weighted units | `ToolCallingManager`, request guards, business gateways. |

Never substitute tool-call count for time: a single tool call can take 20 seconds. Never substitute the model's `maxTokens` for a total token budget: it is usually an **output cap for one call**, whereas a tool-calling loop spans multiple calls with growing history. Never rely on tool-call limits to govern executed transactions: a single `capturePayment` call is already enough to cause a side effect.

A policy can also add budgets for **monetary cost**, **retry attempts**, **concurrent traffic**, and **per-tenant/user quotas**. Those limits are enforced across multiple layers, not all inside `ChatOptions`.

### Example Policy for a Lookup Request

Suppose an order-lookup assistant endpoint uses a `standard-read` profile:

```yaml
app:
  ai:
    budgets:
      standard-read:
        total-duration: 12s
        model-calls: 4
        total-tokens: 6000
        max-output-tokens-per-model-call: 600
        total-tool-calls: 5
        max-calls-per-tool: 3
        max-side-effect-actions: 0
        max-parallel-tool-calls: 2
```

This is **application configuration** (`app.ai.budgets.*`), **not built-in Spring AI properties**. You must write the policy binder/validation and corresponding guards. `max-side-effect-actions=0` fits a read-only flow; an order-cancellation flow needs its own profile, permissions, and approval/idempotency mechanisms.

A request may stop before exhausting its budget. A budget is a **ceiling**, not a target for the model to try to spend completely. Prompts should encourage calling tools only when needed, yet ultimate enforcement must sit in the backend rather than relying on instructions like "stop after three times".

## Scoping Budgets Properly

"One turn" can mean several things. Define the scope clearly before setting thresholds:

| Scope | Example | Storage and limit enforcement |
| --- | --- | --- |
| **One model call** | One reasoning step prior to tool execution | `maxTokens` / request timeout / response `Usage`. |
| **One ChatClient turn** | One `.prompt().call()` with multiple model/tool iterations | Deadline, total model calls, tokens, tool calls. |
| **One conversation/session** | Multiple user questions within the same conversation | Cumulative session tokens/cost, refreshed on clear windows. |
| **One business workflow** | Order cancellation/refund flow across requests and restarts | Total side effects/retries, operation ledger, deadline longer than an HTTP request. |
| **User/tenant/project** | Daily/monthly organizational quota | Shared/distributed quota store, rate limits, billing/audit. |
| **Provider/account** | Rate limits or credits from the model provider | Rate limiters, quota tracking, and response headers. |

A shared `ToolCallingManager` can count tool calls within the **current turn**, yet it does not maintain monthly tenant quotas, enforce deadlines, or replace an operation ledger for multi-step workflows. If a user fires two concurrent requests, each request can obey `maxTotalToolCalls=5` while the tenant total exceeds 5. To enforce tenant-wide limits, use a quota store supporting atomic updates.

Never use `conversationId` as a `traceId` or a provider's tool call ID as an idempotency key. When execution spans restarts, `workflowId` is the durable business identifier; remaining workflow budget must be read from durable storage.

## Hard Limits, Soft Limits, and Exhaustion Handling

A system should distinguish these levels:

| Type | Purpose | Behavior |
| --- | --- | --- |
| **Soft threshold** | Warn before hitting the ceiling | Shrink context/tool results, reduce searches, prefer concise answers. |
| **Hard limit** | Prevent any new operation from exceeding the budget | Check before calling model/tool or starting a side effect; reject/defer. |
| **Safety limit** | Protect data and permissions regardless of remaining budget | Always verify authorization, tenant, approval, and business state. |
| **Provider limit** | Provider rejects due to quota/rate limit | Handle 429, retry after appropriate wait, circuit-break; never treat as the entire app policy. |

Upon reaching a hard limit, never give the model an extra round just to "explain that tokens ran out" if that round violates the same budget. Some products reserve a small output allowance for a closing reply; once even that is gone, return a deterministic application message like "Unable to complete within current limits" alongside verified state.

Never automatically treat **budget exhausted** as **the task failed and the whole flow must rerun**. If an earlier step already created a cancellation request or inventory hold, read the operation ledger and report in-progress status; never repeat side effects simply because the model loop ran out of time to conclude.

## The Tool-Calling Loop and Budget Consumption Points

```mermaid
flowchart TD
    A[HTTP request: authenticate + policy] --> B[Initialize deadline and quotas]
    B --> C{Enough budget for model call?}
    C -->|No| Z[Return bounded result / pause]
    C -->|Yes| D[Model call and record token usage]
    D --> E{Model requests tools?}
    E -->|No| F[Validate result and answer]
    E -->|Yes| G{Enough tool/action budget and permission?}
    G -->|No| Z
    G -->|Yes| H[Reserve tool before running]
    H --> I[ToolCallback → service → external API]
    I --> J[Record result / side effect]
    J --> C
```

Suppose the model returns **three tool calls in a single response**: you must not increment only a "model iteration" counter once and assume only one action was spent. Each executed callback is a separate tool invocation. If only two more tool calls are permitted, the system must decide how to handle the batch, preserve already-executed results, and never silently lose side-effect state.

With streaming, partial-argument `ToolCallPart` fragments do not count as tool executions. Count a tool execution only when the callback is actually invoked; you may count requested tool calls separately to detect when the model asks past the limit. If the model aborts streaming mid-way, close/cancel resources and reconcile the state of any tool that already ran.

## Built-In Tool Call Limits in Spring AI 2.x

**Spring AI starting from 2.0.1** provides limits inside `DefaultToolCallingManager`. Spring AI 2.0.2/2.1 documentation notes two fairly generous defaults: **40 calls per tool name in a turn** and **150 calls across all tools in a turn**. These exist to prevent runaway loops and should not be treated as an approved product budget.

| Version line | What to verify before configuring |
| --- | --- |
| **1.x** | Tool execution loop lives in `ChatModel`; do not copy `ToolCallingAdvisor` or 2.x properties. Total time, token, and action limits need version-appropriate guards. |
| **2.0.0** | `ToolCallingAdvisor` manages the loop via `ChatClient`; do not assume all newer tool-call limits exist. |
| **2.0.1 / 2.0.2** | Supports tool-call limits via manager and `spring.ai.tools.limits.*`; defaults 40/tool and 150/turn, with limit-exceeded behaviors. |
| **2.1.x** | Continues supporting tool limits; 2.1 docs also describe cumulative `Usage` across the tool loop, helpful for post-turn token accounting. |

When creating a **custom `ToolCallingManager`**, ensure the builder configures the desired limits explicitly; never assume auto-configuration properties override a custom manager. Lock your BOM and test actual behavior before relying on a default to protect production.

To enforce tighter limits, use the built-in properties (on supported versions):

```yaml
spring:
  ai:
    tools:
      limits:
        max-calls-per-tool-default: 3
        max-calls-per-tool:
          local_inventory_check: 2
          local_orders_find: 2
        max-total-tool-calls: 5
        on-limit-exceeded: THROW
```

Here `max-calls-per-tool-default` limits by **tool name**; `max-calls-per-tool.local_inventory_check` is a per-tool override; `max-total-tool-calls` caps total tool invocations in a turn. Names must match the final `ToolDefinition.name()` after applying local/MCP prefixes. If an MCP tool name changes on reconnect, the old override may stop matching.

You can also build the manager in Java configuration:

```java
import org.springframework.ai.model.tool.ToolCallLimitBehavior;
import org.springframework.ai.model.tool.ToolCallingManager;

ToolCallingManager manager = ToolCallingManager.builder()
        .maxCallsPerTool(3)
        .maxCallsPerTool("local_inventory_check", 2)
        .maxTotalToolCalls(5)
        .onLimitExceeded(ToolCallLimitBehavior.THROW)
        .resolutionFallbackEnabled(false)
        .build();
```

If constructing `ToolCallingAdvisor` manually, pass this manager into the advisor:

```java
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;

ToolCallingAdvisor toolAdvisor = ToolCallingAdvisor.builder()
        .toolCallingManager(manager)
        .build();

// Register exactly one ToolAdvisor in ChatClient configuration.
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(toolAdvisor)
        .build();
```

This illustrative snippet belongs in application configuration with an already-created `manager` and `chatModel`. Spring AI 2.x requires **only one `ToolAdvisor`** in the chain; do not register a second advisor orchestrating the same tool loop. When creating a manager manually, make sure the observation registry, exception processor, and required defaults are not accidentally omitted; verify with an integration test.

### Counting Scope and Limit-Exceeded Handling

Built-in limits count `ToolResponseMessage` entries in the **current turn**, from the most recent `UserMessage` onward. This avoids holding mutable shared counters on `ToolCallingManager`, allowing one manager to serve concurrent requests. Prior turns in memory do not increment the new turn's counter.

With `on-limit-exceeded: THROW`, the manager throws `ToolCallLimitExceededException`, carrying violation details and **any tool results already completed in that batch**. In the automatic loop, `ToolCallingAdvisor` turns this exception into a final response with a dedicated finish reason (`ToolCallLimitExceededException.FINISH_REASON`) and stores partial tool responses in metadata when available. Thus, **never assume callers will always catch an exception directly** from `.call()`; check metadata/finish reason per your version's API.

`RETURN_ERROR_RESPONSE` is an alternative: the manager skips executing the over-limit callback and returns an error tool response to the model so the model can continue. This helps if the application wants the model to scale back its plan, yet **it is not a hard full-turn stop** since subsequent model calls can still consume tokens. For hard budgets or side effects, prefer stopping at the orchestrator layer and returning an application-controlled final result.

Pay special attention to `ToolCallLimitExceededException` in multi-call batches: earlier tools may already have succeeded even though a later tool was blocked. Never replay the whole batch without idempotency and an operation ledger.

### Never Disable Limits Without a Replacement Policy

Spring AI also offers `unlimitedCallsPerTool()`, `unlimitedTotalToolCalls()`, `-1` property values, and per-tool exemptions. These are technical escape hatches, not safe defaults. A tool excluded from **per-tool limits** still counts toward **total tool calls**, unless the total cap is also disabled.

If a tool genuinely needs multiple pagination rounds, add a justified per-tool override and cap pages/records inside the service rather than raising total limits to unlimited just to pass a test. For sensitive tools like refunds, per-tool quotas should stay small and be paired with independent approval, authorization, and idempotency.

## Tool Call Count Differs From Business Action Count

One tool invocation might only read cache, or it might place an order or issue multiple HTTP requests. Therefore, add an **action budget** at the application layer:

| Action | Counts toward tool-call count? | Can carry business weight? | Additional limits |
| --- | --- | --- | --- |
| `local_orders_find` | Yes | 1 read unit | Max lookups and HTTP duration. |
| `local_inventory_check` | Yes | 1 read unit | Max SKUs/pages/calls. |
| `mcp_catalog_search` | Yes | 1–2 units depending on remote cost | Max results, timeout, rate limit. |
| `local_orders_cancel_request` | Yes | 5 risk units | Approval, max one logical operation, idempotency. |
| `local_payments_refund_request` | Yes | 10 risk units | Permissions, approval, monetary and transaction caps. |
| `sendNotification` | Yes | 3 units | Recipient limits, deduplication, external quota. |

Weights merely illustrate internal admission control; **they never replace real quantity caps**, monetary limits, permissions, or business invariants. Maintain at least two counters: `toolAttempts` and `sideEffectOperations`. The same tool may be retried, yet the logical business operation must be created at most once for the same idempotency key.

For side-effecting actions, budgets must be enforced **before execution** alongside duplicate-execution protection. Never wait until a callback finishes to discover you exceeded the email-send limit.

## Per-Request Budget Guards and Concurrency Control

A practical pattern is creating **a dedicated budget state per request** and passing it to callback wrappers constructed at request time. Avoid storing user counters in a singleton `@Component`: concurrent requests could consume each other's quotas.

Guards must update atomically. The following Java 17+ snippet demonstrates elapsed-time tracking with `System.nanoTime()` alongside model-call and tool-action unit counters:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

public final class RequestBudget {

    private final long startedNanos = System.nanoTime();
    private final long maxElapsedNanos;
    private final int maxModelCalls;
    private final int maxActionUnits;

    private final AtomicInteger modelCalls = new AtomicInteger();
    private final AtomicInteger actionUnits = new AtomicInteger();

    public RequestBudget(Duration maxDuration, int maxModelCalls, int maxActionUnits) {
        if (maxDuration.isZero() || maxDuration.isNegative()
                || maxModelCalls < 1 || maxActionUnits < 0) {
            throw new IllegalArgumentException("Budget must have valid values");
        }
        this.maxElapsedNanos = maxDuration.toNanos();
        this.maxModelCalls = maxModelCalls;
        this.maxActionUnits = maxActionUnits;
    }

    public boolean expired() {
        // Monotonic clock; unaffected by system clock adjustments.
        return System.nanoTime() - startedNanos >= maxElapsedNanos;
    }

    public long remainingNanos() {
        return Math.max(0L, maxElapsedNanos - (System.nanoTime() - startedNanos));
    }

    public boolean reserveModelCall() {
        return reserve(modelCalls, 1, maxModelCalls);
    }

    public boolean reserveAction(int weight) {
        if (weight <= 0) {
            throw new IllegalArgumentException("Action weight must be positive");
        }
        return reserve(actionUnits, weight, maxActionUnits);
    }

    private boolean reserve(AtomicInteger usedCounter, int amount, int limit) {
        for (;;) {
            if (expired()) {
                return false;
            }
            int used = usedCounter.get();
            if (amount > limit - used) {
                return false;
            }
            if (usedCounter.compareAndSet(used, used + amount)) {
                return !expired();
            }
        }
    }

    public int usedModelCalls() { return modelCalls.get(); }
    public int usedActionUnits() { return actionUnits.get(); }
}
```

`reserve(...)` intentionally **does not refund** quota if a callback fails: the quota tracks **attempts**, including attempts that actually started. A reservation might commit right before the deadline elapses after the CAS; failing closed here prefers blocking further actions. If you need quotas counted by completed transactions, maintain a separate counter tied to the operation ledger instead of decrementing the attempt counter on HTTP failures.

The guard above illustrates budgeting within one JVM. It **does not** replace distributed multi-instance quotas, terminate in-flight I/O on timeout, or solve idempotency. For multi-node workloads, implement token/action quotas using Redis transactions/Lua, conditional database updates, or a quota service performing atomic reservations keyed by `tenantId + window` or `workflowId`.

### Wrapping `ToolCallback` to Block Before Execution

A `ToolCallback` decorator can inspect the tool name and invoke `reserveAction()` before running the delegate. The example below cleanly isolates identity and counters per request:

```java
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.execution.ToolExecutionException;
import org.springframework.ai.tool.metadata.ToolMetadata;

public final class BudgetedToolCallback implements ToolCallback {

    private final ToolCallback delegate;
    private final RequestBudget budget;
    private final int weight;

    public BudgetedToolCallback(ToolCallback delegate, RequestBudget budget, int weight) {
        this.delegate = delegate;
        this.budget = budget;
        this.weight = weight;
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return delegate.getToolDefinition();
    }

    @Override
    public ToolMetadata getToolMetadata() {
        return delegate.getToolMetadata();
    }

    private void requirePermit() {
        if (!budget.reserveAction(weight)) {
            throw new ToolExecutionException(getToolDefinition(),
                    new BudgetExceededException("TOOL_ACTION_BUDGET_EXCEEDED"));
        }
    }

    @Override
    public String call(String toolInput) {
        requirePermit();
        return delegate.call(toolInput);
    }

    @Override
    public String call(String toolInput, ToolContext context) {
        requirePermit();
        return delegate.call(toolInput, context);
    }
}

final class BudgetExceededException extends RuntimeException {
    BudgetExceededException(String code) { super(code); }
}
```

Here `weight` must be determined by the **application** from the tool catalog, never read from model-generated JSON arguments. For example, the catalog assigns `orders_find=1`, `inventory_check=1`, `orders_cancel_request=5`. If a new MCP tool is discovered without a policy weight, refuse to register it or assign a conservative policy default—never default weight to 0.

Create fresh wrappers per request and pass them in the tool list sent to the model:

```java
RequestBudget budget = new RequestBudget(Duration.ofSeconds(12), 4, 6);

List<ToolCallback> guardedCallbacks = allowedCallbacks.stream()
        .map(callback -> new BudgetedToolCallback(
                callback, budget, actionWeightFor(callback.getToolDefinition().name())))
        .map(ToolCallback.class::cast)
        .toList();

String response = chatClient.prompt()
        .user(question)
        .tools(guardedCallbacks)
        .call()
        .content();
```

`allowedCallbacks`, `actionWeightFor(...)`, `chatClient`, and `question` are application-supplied. The list must already be filtered by role/tenant before this step. `ChatClient` **must not carry privileged default tools** running outside the wrapped list; in Spring AI 2.x, `.tools(...)` adds to `.defaultTools(...)` rather than clearing defaults. If combining multiple callback sources (local, MCP, resolvers), verify every one passes through quota and authorization checks.

### Budget Exceptions Must Actually Stop the Loop

`ToolExecutionException` is handled in Spring AI via `ToolExecutionExceptionProcessor`. By default, certain runtime tool errors are turned into messages sent back to the model, letting the model keep calling other tools and spending tokens. To make budget exhaustion a hard stop, configure **rethrow** for this error type or use a custom fail-closed processor. Global behavior can be configured as:

```yaml
spring:
  ai:
    tools:
      throw-exception-on-error: true
```

This property affects **all** tool errors, not just `BudgetExceededException`; design API error handling accordingly. If you prefer not to alter global behavior, implement a custom `ToolExecutionExceptionProcessor` that recognizes budget errors and rethrows them to the caller while handling other business errors per policy. Never rely solely on prompts or exception text to assume the loop stopped.

An action-unit wrapper also does not replace `ToolCallingManager.maxTotalToolCalls`, as the two metrics target different goals: one limits calls per tool name/total, while the other caps total capability risk or cost. Both can work together with distinct error codes so you know which cap triggered first.

## Model Call Budgets and Reasoning Rounds

A request may invoke 1 tool yet make 3 model calls. Thus, `maxTotalToolCalls` is not `maxModelCalls`. Factors that increase model calls include:

- The model calls a tool, reads the result, and continues answering.
- The model requests additional tools in subsequent rounds.
- An advisor retries an invalid response or structured-output validation failure.
- HTTP/model provider retries due to timeouts, rate limits, or transient faults.
- Branching workflows requiring the model to re-decide.

In Spring AI 2.x, `ToolCallingAdvisor` provides extension hooks `doBeforeCall` and `doAfterCall` (plus streaming variants) to observe each iteration. In a custom subclass, `doBeforeCall` can invoke `reserveModelCall()` before each round, and `doAfterCall` can record that round's response token usage. Hooks must match the **exact signatures of your minor version**, and **only one `ToolAdvisor`** may be registered. If you do not want a custom advisor, use user-controlled execution and orchestrate `ChatModel` directly to control each round.

Illustrative orchestrator logic (pseudocode, not full Java API):

```text
while (true):
    budget.requireRemainingTime()
    budget.reserveModelCallOrStop()
    estimatedInput = tokenEstimator.estimate(prompt, toolDefinitions)
    tokenLedger.reserveBeforeModelCall(estimatedInput + outputAllowance)

    response = chatModel.call(promptWithTools)
    tokenLedger.settleFromProviderUsage(response.metadata.usage)

    if response.hasNoToolCalls():
        return validatedFinalAnswer(response)

    for requestedToolCall in response.toolCalls:
        validateAllowedNameAndArguments(requestedToolCall)
        budget.reserveActionOrStop(weightFor(requestedToolCall))
        toolResult = executeThroughAuthorizedGateway(requestedToolCall)
        appendResponseToHistory(toolResult)

    promptWithTools = nextPromptFromHistory()
```

When using a user-controlled loop, the application must preserve the exact sequence of `AssistantMessage` tool-call requests and `ToolResponseMessage` responses so malformed structures are never sent to the model. When a batch contains multiple calls, validate **all** names/arguments and plan reservations/execution properly before running side effects.

### Reserving Beforehand Differs From Checking Afterward

Merely checking `usage.getTotalTokens()` after the model replies means the cost has already been incurred. That is **post-hoc accounting**—useful for reporting, yet **not a hard cap**. To prevent exceeding the ceiling, estimate input (including history, system prompt, tool definitions, and tool responses) before the next model call, reserve an output allowance, and block if insufficient.

Concurrent model calls must reserve token capacity atomically before sending. If three calls all observe "1,000 tokens remaining" and each spends 800 tokens, the tenant budget gets blown. This is why shared quotas need reservation/settlement rather than reading a plain counter.

## Token Budgets: Output Limits Differ From Total Cost

Models process **input tokens** (system/user messages, history, JSON schemas, tool results) and generate **output tokens**. In a tool-calling loop, the resent history grows on each round because it adds assistant tool-call requests and tool responses. A 4-round loop does not merely multiply output by 4; the same long tool result can appear in the input of multiple subsequent rounds.

Spring AI provides `ChatOptions.maxTokens()` as a common chat option, generally used to cap **output tokens generated in a single call**. Exact provider mapping (`max_tokens`, `max_completion_tokens`, reasoning token caps, etc.) varies by provider and model, so verify your specific adapter.

Example limiting response size per model call:

```java
import org.springframework.ai.chat.prompt.ChatOptions;

ChatOptions options = ChatOptions.builder()
        .maxTokens(600)
        .build();

ChatResponse result = chatClient.prompt()
        .user("Look up and summarize status of ORD-1042")
        .tools(allowedTools)
        .options(options)
        .call()
        .chatResponse();
```

`maxTokens(600)` **does not** guarantee the whole turn uses only 600 tokens: post-tool model calls generate their own output, while input tokens, tool definitions, history, and retries all consume resources too. For models with internal reasoning, the output allowance may also cover tokens absent from the final reply. Never use string character length as an exact token count.

### Reading Provider-Returned `Usage`

Spring AI exposes metadata via `ChatResponse.getMetadata().getUsage()`:

```java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;

ChatResponse response = chatClient.prompt()
        .user("Check inventory for SKU-A")
        .tools(allowedTools)
        .call()
        .chatResponse();

Usage usage = response == null || response.getMetadata() == null
        ? null : response.getMetadata().getUsage();

if (usage != null && usage.getTotalTokens() != null) {
    int totalTokens = usage.getTotalTokens();
    // Record sanitized token usage into metrics/billing ledger.
}
```

This is **post-completion** accounting. `getPromptTokens()`, `getCompletionTokens()`, and `getTotalTokens()` are common fields; completeness depends on the provider, model, and streaming mode. Never treat `null`, default `0`, or missing usage as zero actual tokens.

**Version difference:** Spring AI 2.1 documentation notes that `ToolCallingAdvisor` accumulates `Usage` across **all model calls in the tool loop** into the final `ChatResponse`, rather than showing only the last call's usage as in some earlier versions. When accumulated, `getNativeUsage()` may be `null` because provider-specific structures cannot be safely merged. Therefore:

- If reading the final accumulated 2.1 `ChatResponse`, **do not add** individual model call usages on top again.
- If instrumenting per iteration, record each model call's usage **exactly once** and sum totals in your budget ledger.
- Do not assume final `Usage` in Spring AI 1.x/2.0.x carries identical semantics; verify your version and test a loop with at least two model calls.
- With streaming, close/cancel behavior and final usage events vary by provider; mark missing figures as unknown and reconcile against billing when necessary.

### Input Estimation and Headroom

Before sending a model call, the application can use a model-matching tokenizer, a provider token-counting API if supported, or a calibrated estimator. Estimates must include:

1. System instructions and developer/application prompts.
2. User messages and retained conversation history.
3. Tool names, descriptions, and JSON Schemas sent to the model.
4. Tool call requests and results from earlier rounds.
5. RAG results, documents, and other prompt context.
6. Token overhead from message formatting, provider wrappers, and reasoning/output allowances.

Rough rules like `chars / 4` are suitable only for **coarse sizing**, not safe hard caps for Vietnamese, JSON, or multilingual text. Keep safety headroom and block before the model call if `estimatedInput + reservedOutput > remainingTokenBudget`.

When prompts exceed limits, controlled cost-reduction options include summarizing history with provenance, filtering less relevant tools, capping RAG `topK`, pruning tool outputs via field allowlists, paginating, and keeping only essential data. Never randomly delete tool responses paired with tool calls in conversation history; many providers require valid pairs.

### Reservation and Settlement for Token Quotas

A token ledger can operate like this:

```text
totalBudget = 6000
usedActual = 0
reservedInFlight = 0

Before each model call:
    estimatedInput = estimate(fullPromptAndTools)
    reservedOutput = configuredOutputAllowance
    required = estimatedInput + reservedOutput
    if usedActual + reservedInFlight + required > totalBudget:
        stopBeforeSendingRequest()
    reserveAtomically(required)

After each model call:
    if providerUsageKnown:
        settleReservation(required, providerUsageTotal)
    else:
        markUnknownAndReconcile()

Before next iteration:
    check remaining token budget and deadline again
```

If actual usage exceeds the reservation, the ledger must reflect the overrun and block further calls; billed tokens cannot be reclaimed. If a request times out after reaching the provider, actual usage may be **unknown**, so do not immediately refund the full reservation and send a new request as if nothing was spent. Hold the reserve until reconciliation or apply a conservative policy.

When multiple tenants share a provider account, maintain two layers: a per-request token budget and a per-tenant/provider spend ledger. Reservations for shared quotas must be atomic in a store with sufficient consistency; an `AtomicLong` in one instance does not protect multiple replicas.

## From Tokens to Monetary Cost

Provider billing is not strictly linear in **total tokens**: input and output have different unit prices, and cached input or other modalities may be billed separately. Therefore, if the system enforces a **cost budget**, store pricing tables by model, region, effective date, and token category.

For a hypothetical model priced at **0.002 USD per 1,000 input tokens** and **0.006 USD per 1,000 output tokens**, four model calls consuming 8,000 input and 2,000 output tokens in total have an illustrative cost of:

```text
Input:  8,000 / 1,000 × 0.002 USD = 0.016 USD
Output: 2,000 / 1,000 × 0.006 USD = 0.012 USD
Total:                              0.028 USD
```

These prices merely illustrate the arithmetic and **do not reflect current pricing from any provider**. Never compute cost solely from final-answer tokens if the model also generates reasoning tokens or uses caching. When providers report cached token breakdowns, read the corresponding usage metadata and actual pricing tiers instead of multiplying `getTotalTokens()` by a flat rate.

Beyond model token costs, measure search/vector-database fees, MCP/partner API charges, storage, and human approval/reconciliation effort when significant to the business. A token-cheap tool can incur steep external API fees; action budgets and monetary budgets are therefore separate layers.

## Time Budgets: Turn-Wide Deadlines and Per-Hop Timeouts

An HTTP request with a 12-second budget must not configure **12 seconds for the model + 12 seconds per tool + 12 seconds per retry**. Chained sequentially, latency can far exceed 12 seconds.

Establish the end-to-end deadline first, then allocate remaining time across hops:

| Stage | Illustrative max timeout | Role |
| --- | ---: | --- |
| Auth, policy check, prompt build | 0.5 s | Must finish before model. |
| First model call | 4.0 s | Routing or direct answer. |
| HTTP data-read tool | 2.0 s | Prevent holding requests too long on external services. |
| Post-tool model call | 3.0 s | Generate final answer. |
| Headroom, transport, and error handling | 2.5 s | Buffer for variance, cleanup, serialization. |
| **Total** | **12.0 s** | End-to-end cap. |

This is a **hypothetical allocation plan**, not Spring AI default timeouts. For workloads with large models, multi-source tools, or streaming, measure real P50/P95/P99 latency and tune accordingly. Headroom should cover unpredictable stages rather than letting the first model call spend the entire budget.

### Use a Monotonic Clock Instead of Wall-Clock Time

`System.nanoTime()` measures **elapsed time** unaffected by NTP or wall-clock jumps. Within a single process, `RequestBudget` calculates `remainingNanos()` this way. At each hop:

```java
long remainingMillis = Duration.ofNanos(budget.remainingNanos()).toMillis();

if (remainingMillis < 200) {
    throw new BudgetExceededException("DEADLINE_TOO_CLOSE");
}

long operationTimeoutMillis = Math.min(2000, remainingMillis - 150);
```

For example, leave 150 ms for response/cleanup. Never pass negative or zero values as timeouts since many APIs interpret 0 as "unlimited". Clamp HTTP client timeouts to valid SDK bounds and reserve buffer for connection/serialization overhead.

For workflows surviving restarts, never persist `System.nanoTime()` to a database for another worker: that value is meaningful only inside the originating process. Persist `deadlineAt` as an **absolute UTC timestamp** in the workflow ledger; when a worker picks up the job, compute remaining budget from the system clock with clock-skew safeguards, then use monotonic time during active worker execution.

### Multi-Layer Timeouts

| Layer | Why a timeout is needed | Warning |
| --- | --- | --- |
| HTTP endpoint/gateway | Avoid holding connections too long | Proxy timeouts do not stop backend tools automatically. |
| Model provider SDK | Cap model connect/read wait | Client timeout does not guarantee the model spent zero tokens. |
| Tool callback | Stop starting new work once deadline expires | Does not replace inner HTTP/DB/SDK timeouts. |
| `RestClient`/`WebClient` | Prevent hung external dependencies | Separate connect timeout from response/read timeout. |
| DB query | Prevent runaway queries | Use statement timeouts or query timeouts. |
| Retries | Retry only while time remains | Retries + backoff must fit inside the overall deadline. |
| Workflow worker | Stop/defer before new side effects | Handle leases and idempotency independently. |

With `RestClient` in Spring Boot, generally inject the auto-configured `RestClient.Builder` to preserve observability and integration factory/timeout settings. Example configuring an independent request factory:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class PartnerClientConfig {

    @Bean
    RestClient inventoryClient(RestClient.Builder builder) {
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(500);
        factory.setReadTimeout(2000);

        return builder.baseUrl("https://inventory.internal.example")
                .requestFactory(factory)
                .build();
    }
}
```

This example uses a placeholder host and fixed timeouts; in production, configure from properties and align with remaining deadlines. An HTTP client's `ReadTimeout` does not necessarily cover the full model–tool loop duration. For clients supporting per-request timeouts/deadlines, pass the turn's remaining time into the gateway layer; for clients without it, keep profile timeouts tight and abort before calling if headroom is exhausted.

**Never treat `CompletableFuture.orTimeout(...)`, Reactor `.timeout(...)`, or an HTTP client abort as a business rollback.** They may stop the caller from waiting while the callback or external API already executed the side effect. For payments, emails, or order updates, enforce idempotency keys, operation state tracking, and reconciliation when outcomes are uncertain.

### Retries Must Consume the Shared Budget

Suppose 1.2 seconds remain before the deadline; an HTTP tool receives 503 and the retry policy waits 2 seconds of backoff. Do not schedule a retry in the current turn, since it certainly cannot finish in time. Check formula:

```text
remainingTime >= nextBackoff + estimatedNextAttemptTimeout + responseHeadroom
```

Alongside the deadline, check `remainingToolCalls`, `remainingActionUnits`, rate limits, and provider quotas before retrying. A second attempt is **a new outbound call**, even if it belongs to the same logical tool invocation. Track `ToolCallback` invocation counts separately from HTTP retry attempt counts so gateway costs are never overlooked.

## Concurrency Limits and Multi-Request Pressure

Even requests obeying per-request budgets can overload the system when hundreds of users invoke tools simultaneously. Therefore, enforce limits on **in-flight model calls**, **in-flight tool calls**, and connections to each external dependency alongside per-request budgets.

```java
import java.util.concurrent.Semaphore;

public final class ToolConcurrencyLimiter {

    private final Semaphore permits = new Semaphore(8);

    public <T> T runWithinLimit(java.util.concurrent.Callable<T> task) throws Exception {
        if (!permits.tryAcquire()) {
            throw new IllegalStateException("TOOL_CONCURRENCY_LIMIT");
        }
        try {
            return task.call();
        }
        finally {
            permits.release();
        }
    }
}
```

This snippet uses **8 permits within one JVM** to illustrate a fail-fast bulkhead. Production applications must choose how to handle exhaustion: return `429/503`, queue with a deadline, or shed load by priority. Across multiple instances, a local `Semaphore` does not create a tenant-wide concurrency cap; combine with global quotas/rate limiters or size aggregate connection pools accordingly.

When tools can run concurrently, check quotas before submitting rather than letting every task read a counter and assume quota remains. When the model requests 10 tool calls in one response yet the budget permits only 3, you may **reject the batch upfront** to avoid half-executing when business rules require behavioral atomicity. For independent read-only tools, you may run the permitted subset and clearly report what was skipped—never present partial data as complete.

A concurrency limiter differs from a rate limiter: rate limiters cap requests per time window, bulkheads cap simultaneously running work, and budgets cap total consumption of one request/workflow. All three may be needed across MCP/HTTP/DB and model providers.

## Side-Effect Budgets Must Bind to an Operation Ledger

Tools like `refund_request`, `orders_cancel_request`, or `send_notification` must not rely on in-memory counters as their sole protection. On JVM restart, in-memory counters vanish while the payment or email already went out. Durable workflows must store:

- Application-generated `workflowId` and `operationId`.
- A stable `idempotencyKey` per logical action.
- Counts of accepted, running, completed, or unknown-outcome actions.
- Retry limits and `nextAttemptAt` per step.
- External references and reconciliation state from the target system.
- Workflow deadline/expiration and related permissions/approvals.

Business-layer database transaction example:

```sql
UPDATE workflow_budget
SET reserved_actions = reserved_actions + 1,
    version = version + 1
WHERE workflow_id = :workflowId
  AND reserved_actions < max_actions
  AND version = :expectedVersion;
```

Create a new operation only when the update modifies exactly one row. **Moreover, updating the quota and inserting the operation record must occur in the same transaction** to prevent deducting quota without recording the action or recording the action without reserving quota. For a duplicate `idempotencyKey`, the transaction must return the existing operation rather than charging the budget twice.

Never refund attempt counts just because of an HTTP timeout. The tool may have completed its side effect on the remote service while the response was lost; mark the workflow `UNKNOWN_OUTCOME` and reconcile before deciding whether to retry. If budget runs out after some steps succeeded, return a **partial/pending** status referencing operation IDs rather than replaying the whole chain.

### Tenant Budgets Must Never Depend on Model-Chosen `ToolContext`

`tenantId` and `subjectId` must come from the authenticated principal. The application uses them to build quota keys, never letting the model supply tenant or quota values via arguments. `ToolContext` passes non-model data to local tools, yet when integrating MCP, default converters may forward certain context entries into `_meta` sent to remote servers. Therefore, never place secrets, account balances, authorization tokens, or raw `RequestBudget` instances into `ToolContext` assuming they never leave the JVM.

In the wrapper example earlier, `RequestBudget` stays inside the per-request callback closure. If state must be shared across components, pass only an opaque `requestId` and look up state in an access-controlled server-side store—never turn `requestId` into a bearer credential. For queue-backed workflows, use `workflowId` and a durable quota ledger rather than passing Java objects from thread-locals.

## Provider Rate Limits and Application Quotas Are Different Things

Model providers may enforce requests/minute, tokens/minute, or concurrency limits per API key/project. Spring AI exposes `RateLimit` metadata from `ChatResponse` when supported by the provider, such as `getRequestsRemaining()`, `getTokensRemaining()`, and reset intervals.

Do not confuse these numbers with **product budgets**:

| Provider quota | Application budget |
| --- | --- |
| May be shared across multiple apps or tenants using the same key | Defined by role, user, tenant, workflow, and cost targets. |
| May reset per minute or provider billing window | May reset per request, day, month, or workflow lifecycle. |
| Provider returns 429 when exceeded | Application may block early to preserve fairness and prevent overload. |
| Response metadata is not always complete | Application must maintain its own authoritative quota state. |

On a 429, read `Retry-After` or rate-limit reset headers if available, yet still verify **remaining deadline and attempt budget** before waiting and retrying. If the wait exceeds the current budget, terminate the turn or transition to an asynchronous workflow. Never retry indefinitely "waiting for the provider to recover".

Note that some Spring AI implementations return `EmptyRateLimit` when the provider does not supply metadata; accessors may return 0 despite having no data. Distinguish **no information available** from a genuine remaining quota of 0 so you do not shut down the whole system by misinterpretation.

## Cost-Reduction Strategies Without Breaking Business Correctness

A budget is not only a kill switch. Within the soft threshold zone, the application can adapt **before** hitting the ceiling:

| Measure | Expected impact | Risks to control |
| --- | --- | --- |
| Expose only tools needed for intent/role | Cuts tool schema tokens and mis-selections | Never hide a tool actually required for the task. |
| Summarize conversation history | Reduces input tokens in later rounds | Never drop permission constraints, parameters, or tool-call pairing. |
| Trim tool result DTOs | Reduces tokens fed back to the model | Keep enough fields for accurate answers. |
| Cache read-only results with TTL | Cuts HTTP calls, latency, and cost | Tenant-aware keys, freshness, and invalidation. |
| Pagination and sensible `topK` | Avoids single queries returning huge payloads | Verify completeness when users ask for everything. |
| Use cheaper/faster model for routing | Reduces pre-tool-call cost | Measure routing error and quality regressions. |
| `returnDirect` for suitable tools | Saves one model round-trip | Use only when tool output is already a safe final answer. |
| Stop once enough info is gathered | Avoids wasted model/tool iterations | Never skip mandatory checks or approvals. |

`returnDirect=true` in tool metadata lets `ToolCallingAdvisor` return the tool output directly without calling the model again when applicability rules are met. However, if a model response contains **multiple tool calls**, return-direct applies only when every corresponding call has `returnDirect=true`. Never use `returnDirect` for raw data containing PII, secrets, or content requiring post-processing or permission checks.

Caching is an optimization for **read tools**. Never cache "success" of a write action and replay it as a new side effect; use an idempotency ledger for that. Tenant A's cached data must never serve tenant B, and TTLs never replace real-time freshness requirements for "right now" queries.

## Observing Consumption Across Every Stage

To see where budgets are spent, measure model, tool, HTTP, and orchestration inside the same trace. Spring AI emits Micrometer observations for `ChatClient`, `ChatModel`, and tool execution. Useful metrics/attributes include:

| Group | Usable metric/field | Meaning |
| --- | --- | --- |
| ChatClient | `spring.ai.chat.client` | End-to-end duration of `.call()`/`.stream()`. |
| ChatModel | `gen_ai.client.operation` | Latency per model round, provider/model. |
| Tokens | `gen_ai.client.token.usage` | Input/output/total token usage when reported by provider. |
| Tool | `spring.ai.tool` | Execution time and name of executed tool. |
| Application | `budget.remaining_ms`, `budget.action_units_used`, `budget.exceeded` | Custom measurements added in application code. |
| Dependency | HTTP client/server spans, timeouts, retry attempts | Time consumed in external services. |

Table names represent conceptual observation/metric names; exported Prometheus names may be normalized, such as `gen_ai_client_token_usage_total`. The `budget.*` fields are **application-defined**, not built-in Spring AI meters.

Keep metric tags low-cardinality: `budgetType=time|token|action|model_call`, stable `toolName`, `outcome=allowed|denied|exceeded`, `modelTier`, and `dependency`. Never use `traceId`, `requestId`, `userId`, `tenantId`, raw tool arguments, or prompts as metric tags. Use access-controlled traces/audits when investigating a specific request.

Beyond limit-exceeded counts, track **utilization before stopping**: routinely hitting 95% of the token budget suggests oversized context/tool results; routinely hitting deadlines on HTTP tools points to optimizing dependencies rather than raising `maxTokens`.

### Returning a Clear Status When Stopped

Once a hard limit is hit, the API should return an actionable state:

```json
{
  "status": "PARTIAL",
  "reason": "TOOL_ACTION_BUDGET_EXCEEDED",
  "completedSteps": ["CHECK_ORDER", "CHECK_STOCK"],
  "pendingSteps": ["CHECK_SHIPPING"],
  "workflowReference": "wf-demo-1042",
  "retryable": false
}
```

This is an **application payload**, not a default Spring AI response type. Without durable workflow persistence, never claim steps completed based purely on model text. For in-flight workflows with side effects, `retryable=false` may simply mean do not blindly replay **the exact full request**, not that it cannot resume from saved state.

Never expose prompt text, PII-laden tool arguments, API keys, or sensitive internal quota details in error messages sent to the model or user. A concise error code naming which cap was reached is far better than a long stack trace.

## Testing Limits With Fake Models and Fake Tools

Budget tests should run **without a live model/provider** to avoid cost and non-determinism. Use a fake `ChatModel` returning scripted tool-call sequences, fake `ToolCallback` counters, a fake `RestClient`/HTTP server, and in-memory side-effect records scoped to each test.

| Test case | Configuration/condition | Expected result |
| --- | --- | --- |
| `T01` | Turn with 2 calls, total limit 2 | Both run; a 3rd call is rejected. |
| `T02` | Per-tool limit `orders_find=1`, model repeats same tool | Only the 1st call runs; 2nd is blocked. |
| `T03` | Global 5, per-tool 3, tool A called 4 times | Stops at per-tool limit before hitting global. |
| `T04` | `THROW`, batch of 3 calls, 3rd exceeds limit | Dedicated finish reason and partial results from completed calls. |
| `T05` | `RETURN_ERROR_RESPONSE`, tool over limit | Tool skipped; model sees error response, later rounds may still spend tokens. |
| `T06` | Model calls no tools, answers directly | Tool count = 0; still incurs 1 model call and token usage. |
| `T07` | Model loops tool requests infinitely | `maxModelCalls`/tool cap stops within budget without hanging. |
| `T08` | Parallel calls sharing one request budget | Total CAS reservations never exceed max action units. |
| `T09` | Tool gets 503 then retries HTTP 3 times | 1 callback invocation but 3 outbound attempts, both tracked. |
| `T10` | Too few tokens remain before model call | No further model request sent; returns budget-exhausted outcome. |
| `T11` | Missing provider usage or timeout | Marked `unknown`; never logged as 0 or recklessly refunded. |
| `T12` | Final `Usage` accumulated in Spring AI 2.1 | No double-counting when aggregating metrics/billing. |
| `T13` | Deadline expires mid-HTTP tool | Caller stops properly without claiming side effect never happened. |
| `T14` | Write tool succeeds before budget exhaustion | Resume/retry does not create a second operation due to idempotency. |
| `T15` | Two concurrent requests/tenants | Request counters stay isolated; tenant quotas use an atomic store. |
| `T16` | Application restarts mid-workflow | Durable quota/operation ledger; spent action counts do not reset. |
| `T17` | New local/MCP tool lacks a policy weight | Fails closed; never defaults to unlimited. |
| `T18` | Unauthorized role with plenty of budget | Privileged tools are neither exposed nor executed. |
| `T19` | 2 MB tool result despite remaining tool-call budget | Response size capped/filtered before reaching the model. |
| `T20` | Partial tool-call arguments during streaming | Partial chunks never counted as multiple callback invocations. |

### Unit Testing Atomic Reservations

```java
import static org.assertj.core.api.Assertions.assertThat;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

@Test
void concurrentReservationsCannotExceedActionBudget() {
    RequestBudget budget = new RequestBudget(Duration.ofSeconds(5), 4, 3);

    List<CompletableFuture<Boolean>> attempts = new ArrayList<>();
    for (int i = 0; i < 20; i++) {
        attempts.add(CompletableFuture.supplyAsync(() -> budget.reserveAction(1)));
    }

    long granted = attempts.stream()
            .map(CompletableFuture::join)
            .filter(Boolean::booleanValue)
            .count();

    assertThat(granted).isLessThanOrEqualTo(3);
    assertThat(budget.usedActionUnits()).isLessThanOrEqualTo(3);
}
```

This test proves the counter in **a single process** cannot exceed 3 across 20 concurrent attempts. It does not prove an external tool cannot execute twice due to retries or multiple nodes; write separate integration tests against the quota store and operation ledger.

### Unit Testing Tool Blocking Before Delegate Execution

```java
@Test
void budgetWrapperRejectsBeforeDelegateExecution() {
    RequestBudget budget = new RequestBudget(Duration.ofSeconds(5), 2, 1);
    ToolCallback delegate = fakeCallbackNamed("local_orders_find");
    ToolCallback guarded = new BudgetedToolCallback(delegate, budget, 1);

    guarded.call("{\"orderId\":\"ORD-1\"}");

    assertThatThrownBy(() -> guarded.call("{\"orderId\":\"ORD-2\"}"))
            .isInstanceOf(ToolExecutionException.class);

    verify(delegate, times(1)).call(anyString());
}
```

In this example, `fakeCallbackNamed(...)` must create or return a Mockito spy/mock callback with a stable `getToolDefinition()`; `verify(...)` demonstrates invocation counting. Never confuse an unintended exception from a fake callback with real budget enforcement. In integration tests with `ChatClient`, verify the tool exception processor genuinely **stops the loop per policy** rather than turning it into an error message and continuing.

### Testing Deadlines With Simulated Time

To avoid 12-second test sleeps and flakiness, wrap the monotonic time source behind an abstraction that can be mocked when testing deadlines. `RequestBudget` above calls `System.nanoTime()` directly for brevity; to test exact boundaries like `remainingNanos == 0`, `remainingNanos == 1`, or wraparound/overflow, refactor to an injected `NanoTimeSource`.

In true integration tests, configure the fake HTTP service delay to a few hundred milliseconds, assert that the request stops issuing model/tool calls once the deadline expires, and verify resources are cleaned up. For side-effecting tools, verify the operation ledger handles timeouts where the provider actually finished; a timeout exception alone never proves zero impact.

## When Do You Need a Custom `ToolAdvisor` Instead of Just Manager Configuration?

| Requirement | Layer that should handle it |
| --- | --- |
| Stop a tool name called too often in one turn | `spring.ai.tools.limits.*` / `ToolCallingManager`. |
| Cap total tool calls in a turn | `max-total-tool-calls`. |
| Cap risk-weighted actions per role/request | `BudgetedToolCallback` + service/operation ledger. |
| Cap total model iterations | Custom `ToolCallingAdvisor` hook or user-controlled loop. |
| Block total tokens across model calls before sending next request | Token reservation ledger + iteration guard. |
| Stop HTTP tools exceeding deadlines | Per-service timeouts and deadline propagation. |
| Daily/monthly per-tenant quotas | Distributed quota service/store. |
| Resume workflow after restart with remaining quota | Durable workflow/operation ledger. |

You do not need to rewrite all of `ToolCallingAdvisor` just to change `maxTotalToolCalls`. Conversely, setting tool limits on the manager does not create a hard token or time budget; that requires guards invoked at the right boundaries. Any custom advisor must support both `.call()` and `.stream()` if the product uses both, while maintaining correct advisor ordering and memory-advisor placement.

## Common Operational Failures

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Request hangs despite low tool count | A tool or provider HTTP call has no timeout | Set end-to-end deadline and per-dependency timeouts. |
| Model hits output limit yet still loops many times | `maxTokens` caps only a single model call | Add max model calls and a total-token ledger. |
| Final token usage looks unusually low after many rounds | Older version without cumulative usage or reading only last round | Measure per iteration / verify version; avoid double-counting in 2.1. |
| Provider returns 429s continuously | Rate limiter/provider quota decoupled from app budgets | Back off per reset header and check deadlines, concurrency, and quotas. |
| Default tool cap still allows dozens of calls | Defaults of 40/tool and 150/turn are quite wide | Lower limits per use case. |
| Limit exceeded yet model keeps replying | Using `RETURN_ERROR_RESPONSE` | Use hard stop policy in orchestrator when termination is required. |
| Callback exceeds action budget yet still runs | Guard placed after delegate or tool bypassed wrapper | Reserve before calling; audit default tools, MCP, and resolvers. |
| Two users share a budget | Counter stored in singleton or global variable | Scope state per request; store shared quotas in atomic backend. |
| Large tool results make later model calls expensive | Unbounded output and history sizes | Use minimal DTOs, pagination, and summarization. |
| Stopped on timeout then replayed write operation | Missing idempotency/operation ledger | Resume/reconcile instead of replaying the whole chain. |
| Set limits to unlimited to fix failing tests | Masking runaway loops or flawed tool design | Fix stopping conditions; raise quotas only with justification. |
| Metric cardinality explodes | Using user/tenant/trace IDs as metric labels | Tag by budget type/tool/outcome; keep IDs in audits. |

## Deployment Checklist

1. Define SLO/P95 latency, target token spend, risk tier, and workflow type before choosing thresholds.
2. Separate profiles: read-only, multi-read analyst, and side-effect workflows; verify role/tenant before attaching tools.
3. Set one end-to-end deadline using a monotonic clock, leaving headroom for responses and cleanup.
4. Configure timeouts across model providers, HTTP tools, databases, and retries—not only at the HTTP gateway.
5. Configure `ToolCallingManager.maxCallsPerTool` and `maxTotalToolCalls` for your version; avoid unlimited settings without alternative guards.
6. Add a **model-call** limit and account for tokens across the **entire loop**; never mistake `maxTokens` for a total token cap.
7. Before each model call, estimate prompt/tools/history and reserve input + output allowance; after the response, settle using provider usage when available.
8. Before each tool action, atomically reserve action budget, verify permissions/approvals, and execute via timeout-protected gateways.
9. Persist workflow/tenant action quotas in a durable ledger when requests span concurrency, multiple nodes, or restarts.
10. On limit exhaustion, return safe error codes, preserve confirmed partial results, and never auto-replay side effects.
11. Configure bulkheads/rate limiters and retries/backoff within deadlines; monitor P95/P99 and usage/cost metrics.
12. Test runaway loops, parallel batches, timeouts, missing usage, streaming, duplicate side effects, and recovery before rollout.

Effective budgeting is not merely setting a maximum number and hoping the model stops in time. It is an **execution contract** owned by the application: before any new model call or tool call, the system checks how much time, token capacity, and action authority remain; after each call finishes, it updates the ledger and decides whether to continue. Combining Spring AI's built-in limits with deadlines, token accounting, atomic action reservations, and idempotency controls cost without sacrificing business safety.

## References

- [Spring AI 2.1 — Tool Calling: per-tool and total tool call limits](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — ToolCallingAdvisor: loop and extension hooks](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1 — Chat Response Metadata: Usage and RateLimit](https://docs.spring.io/spring-ai/reference/api/usage-handling.html)
- [Spring AI 2.1 — Chat Model API and ChatOptions](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI 2.1 — Observability and token metrics](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring AI 2.1 — Tool Call Confirmation and resume limits](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring AI 2.1 — Upgrading notes: tool limits and cumulative usage](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [Spring Boot — Observability and HTTP client](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
