# Bounding Tool-Call Rounds and Request Budgets in a Conversation

> **Chapter:** Integrating MCP Tools with Spring AI ChatClient  
> **Module:** `SPRING_AI_MCP`  
> **Scope:** Designing and enforcing a **resource budget for a single conversation request** when `ChatClient` invokes tools from MCP Servers: capping model rounds, tool calls, elapsed time, tokens, cost, concurrency, and payload sizes. Examples align loop management via `ToolCallingAdvisor`/`ToolCallingManager` in Spring AI 2.x with MCP Client timeouts and business policies.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **model rounds**, **tool-call count**, **remote attempts**, **turns**, **token usage**, **deadline**, and **concurrency**—metrics that cannot be substituted for one another.
2. Describe the `ChatClient → model → ToolCallingAdvisor → MCP ToolCallback → MCP Server → model` loop and identify where budgets must be enforced.
3. Use `max-calls-per-tool` and `max-total-tool-calls` on `ToolCallingManager` in supporting Spring AI versions, and understand both limit-exceeded modes.
4. Design **model-round caps**, **wall-clock deadlines**, and **token/cost budgets** in an orchestration layer or custom advisor rather than relying on prompts saying “don't call too many times.”
5. Distinguish per-request MCP timeouts, HTTP connect timeouts, full call timeouts, and overall conversation deadlines.
6. Control write operations, parallel execution, retries, cancellation, authorization, and data cost across multiple MCP Servers.
7. Measure and test a multi-round conversation, especially when the model repeatedly requests tools or the backend returns errors.

## 1. Why Does a Tool-Calling Loop Need a Budget?

Consider the request:

> “Check order DH-42; if it is in transit, explain the shipping policy and tell me what I need to do.”

The application connects to two MCP Servers:

- `orders-mcp`: publishes `get_order_status` and `search_orders`.
- `policy-mcp`: publishes `get_shipping_policy` and `search_policy`.

A response turn can unfold as follows:

```mermaid
sequenceDiagram
    participant U as User
    participant H as ChatClient
    participant L as LLM
    participant A as ToolCallingAdvisor
    participant M as MCP Server(s)
    U->>H: Status of DH-42 and shipping policy?
    H->>A: Start request
    A->>L: Model round 1 + tool definitions
    L-->>A: tools: get_order_status, get_shipping_policy
    A->>M: MCP tools/call (2 calls)
    M-->>A: Two tool results
    A->>L: Model round 2 + tool results
    L-->>A: Call search_policy again
    A->>M: MCP tools/call (1 call)
    M-->>A: Policy excerpt
    A->>L: Model round 3
    L-->>A: Final answer (no more tools)
    A-->>H: Final response
    H-->>U: Data-grounded answer
```

In this example there are **3 model calls**, **3 tool calls** across **2 model tool-proposal batches**, and **1 user request**. If the model keeps searching the same policy every round, call counts and costs can escalate without bound.

Token fees are not the only cost: a tool can query databases, hit metered APIs, hold network connections, run slow queries, or trigger side effects. Therefore, you need an **application-enforced budget** before allowing any new request step.

## 2. Exact Definitions: Rounds, Calls, and Conversation Turns

| Quantity | What does it count? | Example | Commonly confused with |
|---|---|---|---|
| **User turn** | One user request asking the app for an answer | “Check DH-42” | A multi-turn conversation |
| **Model round / LLM call** | One request to the model provider | Model re-invoked after tool results | A single tool call |
| **Tool-call batch** | One model response proposing one or more tool calls | Model returns two tool calls at once | Number of tools in the batch |
| **Logical tool call** | One model/runtime-approved tool invocation | `get_order_status(DH-42)` | HTTP retry count |
| **Remote attempt** | One actual request dispatch to the MCP Server/backend | Retrying the same tool after timeout | Logical tool call |
| **Token usage** | Input/output tokens billed by the provider or estimated by the app | 3,000 input + 500 output | Response character count |
| **Elapsed time** | Wall-clock time from request start to completion | 12 seconds | Sum of individual call durations |
| **Cost** | Model, MCP tool, and auxiliary service expenses | LLM + paid search API | Pure token usage |
| **Concurrency** | Number of tasks/model/tool calls currently in flight | 4 calls in-flight | Total calls executed |

### 2.1. Why One Round Does Not Equal One Tool Call

One model round can return **0, 1, or multiple tool calls**. If you configure “max 3 rounds” and the model emits 5 tools in a single response, counting rounds alone **does not prevent 5 calls**. Conversely, capping at 5 tool calls **does not stop** the model from taking unproductive rounds if orchestration permits them.

Example:

```text
Request A:
  round 1 → get_order_status + get_shipping_policy + search_policy
  round 2 → final answer
=> 2 model rounds, 3 logical tool calls, possibly 3 remote attempts.

Request B:
  round 1 → search_policy
  round 2 → search_policy
  round 3 → search_policy
  round 4 → final answer
=> 4 model rounds, 3 logical tool calls.

Request C:
  round 1 → no tools, immediate answer
=> 1 model round, 0 tool calls.
```

Distinguish framework **per-turn limits** from application **per-request budgets**. One HTTP request may span multiple model rounds, while a human-confirmation flow may pause and resume as a new request. Policy must specify which budgets carry over across resumption so they are not reset accidentally.

## 3. Budget Map for a Conversation Request

A realistic design layers multiple limits:

```mermaid
flowchart TD
    R["Inbound chat request"] --> B["ConversationBudget<br/>deadline + tokens + cost + rounds"]
    B --> C["ChatClient / ToolCallingAdvisor"]
    C --> L["ChatModel: model calls"]
    L -->|"tool calls"| G["ToolCallingManager<br/>total/per-tool caps"]
    G --> P["Policy gate<br/>identity + confirmation + quota"]
    P --> M["MCP Client<br/>request timeout"]
    M --> S["MCP Server<br/>ACL + backend timeout + rate limit"]
    S --> P
    P --> C
    C --> O["Final response / budget exhausted"]
```

| Layer | Should enforce | What this layer **does not** guarantee alone |
|---|---|---|
| Inbound API/gateway | Authentication, user quotas, total request deadline, payload size | Internal model rounds |
| `ChatClient` / `ToolCallingAdvisor` | Model rounds, history, stopping before next model call | Authorization to read a record on the MCP Server |
| `ToolCallingManager` | Total logical tool calls and per-tool call caps within a turn | Token budget or full conversation wall-clock time |
| `ToolCallback` / policy wrapper | Allowlist, per-tool timeout, arguments, quota/cost | That the underlying network call actually rolled back on cancel |
| MCP Client transport | Request timeout, connect timeout, lifecycle, controlled retries | Model/provider latency or total request duration |
| MCP Server/backend | Authorization, rate limits, transactions, backend deadlines | Host-side model-call budgets |

**No single configuration property controls all of these.** Good designs pair **runtime hard limits** with **soft guidance for the model**.

## 4. Practical Budget Example

Suppose the SLA for `support-assistant` requires answering most requests within 15 seconds. The team sets an **illustrative** budget (not Spring AI defaults):

| Item | Example limit | When threshold is hit |
|---|---:|---|
| Total time per request | 15 seconds | Stop starting new work and report incomplete status |
| LLM rounds | 3 | Do not send another round to the model |
| Total logical tool calls | 5 | Do not execute further tools |
| `search_policy` | 2 calls/turn | Stop searching the same topic more than twice |
| `get_order_status` | 1 call/turn | Avoid repeated lookups within the same turn |
| Concurrent tool calls | 2 | Wait for a slot within deadline or reject |
| MCP request timeout | 3 seconds/call | Surface transient error or perform bounded retry |
| Input + output tokens (estimated) | 8,000 | Refuse prompts exceeding budget |
| Tool result fed to model | 8 KiB/tool | Truncate or reject oversized payloads |
| Inference/tool cost | Per provider pricing/billing | Block further requests if quota exceeded |

Tune numbers using real telemetry: p95/p99 latency, query complexity, model pricing, number of MCP Servers, and user budgets. Avoid picking one “universal default” for every request type.

### 4.1. Reserving Headroom for the Final Answer

If you have 15 seconds and a tool starts at second 14, there will rarely be time left for the model to interpret the result. **Reserve headroom** for the final model round and HTTP response delivery:

```text
totalDeadline = 15s
reservedFinalAnswer = 3s
usableForDiscoveryAndTools <= 12s
```

This is an illustrative policy. Once remaining time drops below the safety margin, the Host can stop launching new tools and return a limit notice, or generate a concise answer from already-verified data if budget remains.

## 5. How Spring AI's Tool Loop Varies Across Versions

### 5.1. Spring AI 2.x: `ToolCallingAdvisor` Orchestrates the Loop

In Spring AI 2.0/2.1 documentation, `ChatClient` uses **`ToolCallingAdvisor`**, auto-registered in `DefaultChatClient`, to:

1. Send the prompt + tool definitions to the model.
2. Receive a model response and inspect for tool calls.
3. Hand calls to `ToolCallingManager`.
4. Append tool results to conversation history.
5. Invoke the next model round.
6. Stop when the model returns an answer without tool calls, `returnDirect` applies, confirmation is needed, or a policy/exception terminates the loop.

Example wiring an MCP provider:

```java
// Spring AI 2.x: provider bean created by the MCP Client starter.
// mcpTools has the ToolCallbackProvider type matching the starter.
@Bean
ChatClient supportChatClient(
        ChatClient.Builder builder,
        ToolCallbackProvider mcpTools
) {
    return builder
            .defaultTools(mcpTools)
            .build();
}
```

**Note:** Older releases use `defaultToolCallbacks(...)` or other callback registration APIs. Match the exact signature in your BOM. The MCP Client starter creating a `ToolCallbackProvider` does not mean it attaches automatically to **every** `ChatClient`.

### 5.2. Spring AI 1.x: Do Not Copy 2.x Syntax Verbatim

In Spring AI 1.x, many model providers run the tool loop inside `ChatModel` via `ToolCallingManager`; depending on the release, `ToolCallAdvisor` or manual control may be used. The `internalToolExecutionEnabled` flag existed previously but **was removed in Spring AI 2.0**.

If your app runs on 1.x, follow that branch's docs and upgrade notes; do not copy 2.1's `ToolCallingAdvisor`, properties, or builders into an older codebase without upgrading.

### 5.3. API Differences Do Not Change Safety Requirements

Whether the loop runs inside `ChatModel`, inside `ToolCallingAdvisor`, or in your own orchestrator, you must enforce **execution limits** rather than only putting a prompt line like:

> “Call at most three tools.”

That sentence is merely **soft guidance**; the model may ignore it, or another client may call the MCP Server directly.

## 6. Built-In Tool-Call Limits in Spring AI 2.1

Spring AI 2.1 documentation introduces **`DefaultToolCallingManager`** with **per-turn** limits:

- `maxCallsPerTool`: how many times a specific tool may execute.
- `maxTotalToolCalls`: total calls allowed across all tools.
- `onLimitExceeded`: behavior when a limit is exceeded.
- Optional **per-tool limit** exclusion for a specific tool—use with extreme caution.

Per Spring AI 2.1 documentation, the manager defaults are **40 calls/tool/turn** and **150 total calls/turn**. These are **defaults of that release line**, not MCP protocol constants, not guaranteed across all Spring AI versions, and **not equivalent to 40 model rounds**.

### 6.1. Spring Boot Configuration

Example of a tighter policy for a customer support application:

```yaml
spring:
  ai:
    tools:
      limits:
        max-calls-per-tool-default: 3
        max-calls-per-tool:
          search_policy: 2
          get_order_status: 1
        max-total-tool-calls: 5
        on-limit-exceeded: THROW
```

These are properties from **Spring AI 2.1** documentation. Meaning:

- Any tool without a specific override can run at most **3 times** per turn.
- `search_policy` can run at most **2 times**.
- `get_order_status` can run at most **1 time**.
- All tools combined can run at most **5 calls**.
- `THROW` stops the loop when a violation occurs rather than feeding a tool error back so the model can keep going.

Never add `max-calls-per-tool.*` in Spring AI releases that do not support them and assume limits are active. Verify property binding and test real enforcement.

**Note for MCP servers:** Tool names may be prefixed or aliased by adapters when merging multiple sources. Overrides must match **the actual callback name sent to the model**. If the exposed name is `orders_get_order_status`, configuring a limit on `get_order_status` will not cap that tool as expected.

### 6.2. Java Builder Configuration

In releases supporting the corresponding API:

```java
ToolCallingManager toolCallingManager = ToolCallingManager.builder()
        .maxCallsPerTool(3)
        .maxCallsPerTool("search_policy", 2)
        .maxCallsPerTool("get_order_status", 1)
        .maxTotalToolCalls(5)
        .onLimitExceeded(ToolCallLimitBehavior.THROW)
        .build();

ToolCallingAdvisor toolCallingAdvisor = ToolCallingAdvisor.builder()
        .toolCallingManager(toolCallingManager)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultTools(mcpToolCallbackProvider)
        .defaultAdvisors(toolCallingAdvisor)
        .build();
```

This is a **Spring AI 2.1 illustration**; verify imports and bean wiring in a Spring Boot auto-configured app against your version. When registering a custom `ToolCallingAdvisor`, **do not** attach a second tool advisor alongside it. `DefaultChatClient` in 2.x requires **exactly one `ToolAdvisor`** in the chain to avoid duplicate tool execution.

### 6.3. Per-Tool and Total Limits Apply Together

Suppose `maxTotal=5`, `search_policy=2`, `get_order_status=1`:

```text
1) get_order_status      → used 1/1
2) search_policy         → used 1/2
3) search_policy         → used 2/2
4) get_shipping_policy   → used 1/3 (default)
5) search_orders         → used 1/3 (default)
6) search_policy         → VIOLATES both per-tool and total
```

Do not sum per-tool caps and assume they replace `maxTotal`. The total budget is an independent constraint. For a batch containing multiple tool calls, counters must track **each tool in the batch**, not count the whole batch as 1.

### 6.4. Counters Are Per-Turn, Not Global Bean State

Spring AI 2.1 docs describe limit counting based on `ToolResponseMessage` entries since the latest `UserMessage`. The manager does not hold a shared mutable counter on a singleton; it computes counts from the current turn's history. Thus one manager instance can be shared across requests without mixing counters.

**Consequence:** If your application needs quotas per **day**, **tenant**, **user**, or across a **multi-turn** workflow, add counters in a service/quota store. Per-turn limits do not replace monthly billing limits.

## 7. What Happens When a Limit Is Exceeded?

Two behaviors supported in Spring AI 2.1:

| `onLimitExceeded` | Mechanism | When to use |
|---|---|---|
| `THROW` | Manager throws `ToolCallLimitExceededException`. `ToolCallingAdvisor` catches it and terminates the loop with a response carrying a distinct finish reason, preserving metadata for completed calls in the batch. | **Hard stop** for tightly budgeted queries |
| `RETURN_ERROR_RESPONSE` | Skips the over-limit call and returns a tool error response to the model; the model may continue for another round. | When you want the model to explain the limit and choose another path, **provided** you also enforce model-round and time caps |

With `THROW`, **do not assume** the outer controller always receives an uncaught Java exception. When flowing through `ToolCallingAdvisor`, the violation is surfaced as a **terminal `ChatResponse`** with a specific `finishReason`; handlers should recognize limit-terminated outcomes so they are not treated as normal business answers. When calling `ToolCallingManager` directly, the exception may propagate to the caller.

With `RETURN_ERROR_RESPONSE`, **there is no guarantee the loop stops immediately**: the model may try another tool or keep proposing the exhausted tool. Use this mode only alongside independent limits on model rounds and wall-clock deadline.

### 7.1. Preserving Already-Completed Results

If the model requests a batch:

```text
get_order_status(DH-42)
search_policy("delayed delivery")
search_orders(...)
```

and the third call exceeds the limit, the first two calls may already have finished. Spring AI 2.1 preserves **partial tool responses** when terminating via `ToolCallLimitExceededException`.

The Host must not:

- Pretend the entire batch never ran.
- Automatically replay every call in the batch.
- Treat partial results as confirmation of an unexecuted step.
- Report “updated successfully” if the trailing write call was blocked.

Record the status of each operation/call and communicate **only verified facts** to the user.

## 8. Bounding Model Rounds: An Independent Budget

`maxTotalToolCalls=5` does not mean the model gets at most 5 reasoning rounds. For a requirement like “max 3 rounds,” implement a **round counter** in your orchestration layer or a custom `ToolCallingAdvisor`.

Control model:

```text
before model round:
  if modelRounds >= maxModelRounds:
      stop(BUDGET_MODEL_ROUNDS)
  if now >= deadline - reservedAnswerTime:
      stop(BUDGET_DEADLINE)
  if estimatedTokensNextRound > remainingTokenBudget:
      stop(BUDGET_TOKENS)
  else:
      increment/reserve model round
      invoke model
      observe usage and tool calls
```

This is **policy pseudocode**; there is no Spring Boot property named `max-model-rounds`. When the framework does not expose a corresponding setter, never invent YAML properties and claim they are enforced.

### 8.1. Where to Enforce Limits in Spring AI 2.x

`ToolCallingAdvisor` provides customization hooks:

| Hook | Timing | Budget application |
|---|---|---|
| `doInitializeLoop` | Before the first round | Initialize per-request state/deadline |
| `doBeforeCall` | Before each model call | Check `modelRounds`, deadline, and token reservation |
| `doAfterCall` | After each model response | Record usage, increment completed rounds, log tool requests |
| `doFinalizeLoop` | After the loop ends | Emit metrics, summarize stop reason |
| `doBeforeStream`/`doAfterStream` | Streaming path | Same checks, handling stream aggregation/chunks properly |

In Spring AI 2.1, a custom `ToolAdvisor` can subclass `ToolCallingAdvisor` and override these hooks. Check exact **Java signatures, state passing, and metadata APIs** for your version; never store an `int` counter in a singleton advisor field shared across users.

An observation advisor whose `order` sits **inside** the loop (higher than `ToolCallingAdvisor.DEFAULT_ORDER`) can inspect each model call; to block before a model round, use customization hooks or an orchestration gate that can **stop before calling the model**. Logging after the response arrives cannot prevent overspending.

### 8.2. Manual Loop Control for Complex Policies

When you need cross-turn logic, external confirmations, or custom billing, disable auto-registration of `ToolCallingAdvisor` for a request and drive the tool loop explicitly via `ToolCallingManager`.

In Spring AI 2.x, request-level opt-out (verify against your release branch):

```java
var first = chatClient.prompt()
        .user("Check status of order DH-42")
        .tools(mcpToolCallbackProvider)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatClientResponse();

// The response may contain tool calls, which have not executed automatically.
// The orchestrator must check budgets and invoke ToolCallingManager
// before sending tool-result history into the next model round.
```

Do not call `chatClient.prompt(...).call()` again with the same tool calls while leaving the default auto-advisor enabled, or you risk **duplicate execution**. Manual orchestration must maintain accurate conversation history and attach `ToolResponseMessage` entries matched to each tool call ID.

## 9. A Testable Per-Request Budget Model

Use an **immutable policy** paired with **request-scoped state**:

```java
// Example types; not Spring AI built-in types.
public record ConversationBudgetPolicy(
        int maxModelRounds,
        int maxToolCalls,
        int maxConcurrentToolCalls,
        long maxInputOutputTokens,
        java.time.Duration totalDeadline,
        java.time.Duration reservedFinalAnswer
) {}
```

Validate fields at configuration time: rounds > 0, tool calls >= 0, concurrency > 0, deadline > reserve, tokens > 0. Never allow `0` or negative numbers to mean “unlimited” silently unless explicitly defined by policy.

Per-request state:

```java
// Illustrative design; implement completely in your application.
final class RequestBudgetState {
    final ConversationBudgetPolicy policy;
    final long deadlineNanos;
    final java.util.concurrent.atomic.AtomicInteger modelRounds =
            new java.util.concurrent.atomic.AtomicInteger();
    final java.util.concurrent.atomic.AtomicInteger toolCalls =
            new java.util.concurrent.atomic.AtomicInteger();
    final java.util.concurrent.atomic.AtomicLong tokenUsage =
            new java.util.concurrent.atomic.AtomicLong();

    RequestBudgetState(ConversationBudgetPolicy policy) {
        this.policy = policy;
        this.deadlineNanos = System.nanoTime()
                + policy.totalDeadline().toNanos();
    }
}
```

**Important:** `System.nanoTime()` is a monotonic clock for measuring **elapsed duration**; it is not a Unix timestamp for audit logs or cross-process propagation. For long deadlines or specialized environments, handle overflow safely in addition/comparison. When propagating deadlines to another service, send remaining duration or a UTC timestamp under an explicit contract.

### 9.1. Reserve Call Slots Atomically Before Dispatch

If the model requests three parallel tools when only two slots remain, use **atomic** check-and-reserve logic, not:

```java
// BROKEN under concurrency: two threads both see an available slot.
if (toolCalls.get() < policy.maxToolCalls()) {
    toolCalls.incrementAndGet();
    executeRemoteTool();
}
```

Correct conceptual pseudocode:

```text
reserveToolSlots(batch):
  validate each tool name and per-tool quota
  atomically reserve N slots from remainingTotal
  if N > remainingTotal:
      reject/split batch according to explicit policy
  execute only approved slots
  record each call result and any partial success
  release concurrency permits (NOT spent-call quota)
```

If you use a `Semaphore` to cap in-flight calls, it controls **concurrency only**; spent-call quota is **never refunded** after a tool finishes. Those two counters solve two different problems.

## 10. Time Limits: MCP Timeout Is Not the Conversation Deadline

A single request traverses multiple layers:

```text
User HTTP request
  └── ChatClient
      ├── LLM round 1
      ├── MCP tool call A
      ├── MCP tool call B
      ├── LLM round 2
      └── LLM round 3 (final answer)
```

If each MCP call is allowed 20 seconds, a conversation with 5 sequential calls can take **over a minute** before even counting model time. Enforce an overall deadline **separately** from per-call timeouts.

The Spring AI MCP Client starter supports `request-timeout`:

```yaml
spring:
  ai:
    mcp:
      client:
        request-timeout: 3s
        toolcallback:
          enabled: true
```

In current MCP Client starter documentation, `request-timeout` defaults to **20 seconds** and applies to **a single exchange/request with the MCP Server**; transport connect timeout is a separate setting. Under the modern protocol, SDKs/starters also distinguish a single-exchange timeout from **`spring.ai.mcp.client.modern.call-timeout`** for an entire multi-turn call when supported.

**Do not conflate these:**

| Timeout | What it bounds | What it does not bound |
|---|---|---|
| HTTP connect timeout | Establishing connection to the MCP Server | Tool execution time |
| MCP request timeout | Waiting for one exchange | Total model rounds in a conversation |
| MCP modern call timeout | One full call including additional interactions if any | Other calls in the same user request |
| Backend DB/REST timeout | One query or service call | Model provider/API gateway |
| Chat request deadline | Total processing time for the client | Guaranteeing downstream rollback on cancel |

### 10.1. Computing the Next Step's Timeout from Remaining Budget

A helpful formula:

```text
remaining = deadline - now
allowedForNextTool =
    min(configuredMcpRequestTimeout,
        remaining - reservedFinalAnswer - safetyMargin)
```

If `allowedForNextTool <= 0`, **do not start a new call**. This formula is a policy rule; the MCP starter may not support per-request timeout overrides in every release. You may need a wrapper/transport with dynamic timeouts or pre-dispatch rejection.

Do not apply one static `timeout` to all tools: a 200 ms cache read and a 10-second summary report have different SLAs; the Host must choose tools and budgets per use case.

## 11. Token Budgets: Measuring, Reserving, and Preventing Context Bloat

When the model calls a tool, **the tool result is typically fed back** into the next round. Input tokens grow accordingly:

```text
model round 1:
  system + user + tool definitions

model round 2:
  system + user + tool definitions
  + assistant tool calls + tool results

model round 3:
  system + user + tool definitions
  + rounds 1–2 history + more tool results
```

Even if a tool runs only once, returning 200 KiB of text inflates context cost, latency, and the risk of hitting model context limits.

### 11.1. Consumed Tokens vs. Projected Tokens

In Spring AI 2.1, the final `ChatResponse` of a tool loop can carry **`Usage` aggregated across model calls**:

```java
ChatResponse response = chatClient.prompt()
        .user("Summarize lookup results for DH-42")
        .call()
        .chatResponse();

// After the request completes:
var usage = response.getMetadata().getUsage();
int consumed = usage.getTotalTokens(); // If provider/response reports usage.
```

The **final** total helps measure and reconcile, but **cannot turn back time** to undo spent tokens. For a hard budget, check **before each round** using estimated input plus reserved output, and **after each round** add actual provider-reported usage when available.

Not every provider reports complete usage. When absent, use a tokenizer or conservative estimator and tag the value as `estimated`—never claim an estimate is exact billable usage.

### 11.2. Reserving Output Tokens

Pseudocode:

```text
beforeRound(prompt):
    estimatedInput = tokenizer.estimate(prompt)
    reservedOutput = maxOutputTokensForThisRound
    if spentTokens + estimatedInput + reservedOutput > limit:
        stop("TOKEN_BUDGET")
    else:
        send model request with provider max-output setting

afterRound(response):
    spentTokens += actualInput + actualOutput, if available
    otherwise add a conservative estimate
```

Setting a per-response max output of 1,000 tokens does **not** cap total output across 10 rounds at 1,000. Per-response provider limits and **conversation token budgets** are two separate policies.

### 11.3. Trimming Tool Results

Best practices:

- Return only necessary fields in tool responses; strip tokens, stack traces, and repetitive HTML/JSON.
- Use pagination/chunking for `search_orders` and `search_policy`.
- Cap default result counts and schema `maxItems`/`pageSize`.
- Summarize or excerpt long payloads contextually while preserving source and timestamp.
- Never embed large Base64 blobs as prompt text for image/PDF resources; use a proper media pipeline.
- Bound both each MCP tool result and total data re-injected into the model.
- When full records must be retained, store them in trusted storage and pass a safe **reference** instead of the entire payload.

**Note:** A `ToolCallback` that only truncates **output length** does not stop the backend from querying or billing. Enforce caps upstream on the backend request (`limit`/`pageSize`) whenever possible.

## 12. Cost Budgets: Both Models and Tools Can Incur Charges

Total conversation cost:

```text
conversationCost =
    modelInputTokens * inputTokenRate
  + modelOutputTokens * outputTokenRate
  + externalToolProviderFees
  + resource/infra costs (if included in budget)
```

Rates change by model, cached inputs, batching, region, currency, and contract. Never hardcode “1 token = X currency” without current pricing. For each request, record:

- `modelId` / provider.
- `inputTokens`, `outputTokens`, and cache-read/cache-write tokens if reported.
- `toolName`, logical call count, remote attempt count, and applicable unit fees.
- `estimatedCost` for early circuit breaking, and `billedCost` from reconciliation when available.
- Tenant/user/feature identifiers for higher-level quotas.

Hard real-time cost limits are tricky because actual usage arrives **after** each model call. Combine **reservation + reconciliation**: reserve an estimated amount before the call, adjust once usage arrives, and fail safely when thresholds are exceeded.

## 13. Controlling Concurrency, Batches, and Multi-User Quotas

A single `ChatClient` request can yield multiple tool calls in **one model response**. Executing them in parallel reduces wall time to completion but spikes load on MCP Servers and backends.

Define separate ceilings:

| Ceiling | Scope | Effect |
|---|---|---|
| `maxConcurrentPerRequest` | One conversation request | Prevents firing 10 calls simultaneously just because the model asked |
| `maxConcurrentPerServer` | One MCP Server | Protects connection pools and thread pools from exhaustion |
| `maxConcurrentPerTenant` | One customer group | Ensures resource fairness |
| `maxTotalToolCalls` | One turn | Bounds total approved work |
| `rateLimitPerMinute` | Per identity/key | Curbs sustained abuse across turns |

Using a `Semaphore` to bound in-flight calls:

```java
// Java pseudocode: scope the semaphore properly and release in finally.
Semaphore slots = new Semaphore(2);

if (!slots.tryAcquire()) {
    throw new BudgetExceededException("TOOL_CONCURRENCY");
}
try {
    return invokeApprovedMcpTool();
} finally {
    slots.release();
}
```

`BudgetExceededException` and `invokeApprovedMcpTool` are application-defined components. To wait for a slot instead of failing immediately, use `tryAcquire(timeout, unit)` with a **wait bounded by remaining deadline**, never an unbounded `acquire()`.

### 13.1. Do Not Let Batches Exceed Budget via Races

If 2 tool slots remain and the model requests 4 calls, decide explicitly:

1. **Reject the entire batch** before any side effects occur; or
2. **Admit a subset** per policy while recording unexecuted calls; or
3. **Ask the user to narrow the request**.

Never secretly execute 2 of 4 and report as if all 4 succeeded. For batches containing write tools, check and reserve quota **before dispatch** to avoid half-completed states that are hard to reconcile.

### 13.2. Per-User Quotas Do Not Replace Per-Resource Security

A cap of 5 calls/user/turn does not mean the user may inspect every order. The MCP Server must still verify scope and ownership by `orderId`/tenant rather than trusting a `userId` placed in arguments by the model. Sensitive records can leak on **the very first call**.

## 14. Retries, Timeouts, and Cancellation: Avoiding Double Cost

### 14.1. One Logical Call Can Have Multiple Remote Attempts

```text
Logical tool call: get_order_status("DH-42")
   attempt 1 → timeout
   attempt 2 → success
=> 1 logical tool call, 2 remote attempts, 2 outbound requests
```

`ToolCallingManager`'s `maxTotalToolCalls` typically counts **per-turn tool invocations** and is unaware of HTTP/REST retries hidden inside a callback. To cap real spend and load, add a **remote attempt budget** in the transport or tool wrapper.

### 14.2. Never Retry Side-Effecting Tools Arbitrarily

Tools like `request_order_cancellation` or `issue_refund` may have committed before the client timed out. Retrying without idempotency duplicates actions.

Rules:

- **Read-only + transient failure:** may retry up to a small cap with backoff and deadline checks.
- **Write + server-supported idempotency key:** reconcile state and retry per policy.
- **Write without idempotency:** do not auto-retry; surface uncertain status and query operation state.
- **401/403, invalid arguments, JSON Schema failures:** never retry with the same payload.
- **429/resource exhausted:** honor backoff/`Retry-After` if provided, without exceeding the request deadline/quota.

### 14.3. Cancellation Is Not Rollback

A user closing the browser tab or a Reactor `Mono.timeout` firing does not guarantee the MCP Server stopped processing. Especially for database writes, emails, payments, or third-party workflows, side effects may already have occurred.

When the outcome is ambiguous, rely on **operation IDs, idempotency keys, and reconciliation queries** rather than issuing fresh commands or assuming success.

## 15. Streaming and Budgets

`chatClient.prompt().stream()` does not automatically cap total tool rounds. `ToolCallingAdvisor` has its own streaming path; the model can stream **partial JSON argument fragments** before a tool call is complete.

Never execute a tool from a fragment like `{"orderId":"DH-`: that is incomplete JSON. Wait until the framework assembles the complete tool call before dispatching.

Controls when streaming:

- Anchor the deadline to request start; never reset timeouts on each incoming chunk.
- Cap events/bytes streamed to the UI when multiple tool calls run.
- Increment logical tool counters only when a complete tool call is approved.
- On client disconnect, propagate cancellation to cancellable work, while **never** assuming side effects rolled back.
- With Reactor, manage subscriptions and schedulers cleanly; never call `subscribe()` fire-and-forget and report success before tools finish.
- Never run a blocking MCP Client on the event loop; use an async client or offload properly.
- Once streaming finishes, record total usage if supplied; to stop early, estimate/track per round.

Another limit is **idle timeout**: it detects stalled streams, but does not replace an absolute deadline; a server sending periodic heartbeats can keep a stream open forever if only an idle timeout is configured.

## 16. `returnDirect`, Confirmation, and Early Termination

Some tools return data ready to serve as the final answer without another model round. In Spring AI, tool metadata with `returnDirect=true` returns the tool output directly to the caller instead of sending it back into the model.

```java
// Illustrative application-owned Spring AI tool:
@Tool(
    name = "get_public_service_status",
    description = "Fetch public service status, read-only.",
    returnDirect = true
)
public ServiceStatus getPublicServiceStatus() {
    return service.currentPublicStatus();
}
```

**Note for MCP tools:** `returnDirect` is **Host-side Spring AI `ToolCallback`** metadata; server-published MCP tool attributes do not all automatically map to `returnDirect`. To customize behavior for an MCP callback, check your SDK adapter and configure/wrap the callback on the Host.

If the model requests **multiple tool calls in one round**, Spring AI applies return-direct to the batch only when **every invoked tool** is marked `returnDirect`, per supporting versions. If any call needs model synthesis, the loop continues.

### 16.1. Sensitive Actions Require Confirmation

A write tool like `request_order_cancellation` may require user confirmation. `requiresConfirmation` in Spring AI 2.x supports pausing before tool execution in releases that implement confirmation flows.

Do not fold “waiting for confirmation” into retries or let model rounds grow without bound. When a workflow pauses and resumes:

- Bind `conversationId`, `turnId`, and an appropriate **workflow budget**.
- Do not reset the entire tool/cost budget merely because the user clicked “Continue.”
- Resume only confirmed calls, and re-verify permissions at execution time.
- Enforce confirmation expiration and clean rejection handling.

## 17. Tool Definitions Also Consume Context and Budget

When an app integrates dozens of MCP Servers, `ChatClient` may receive **a large number of tool definitions**. `name`, `description`, and `inputSchema` all consume input tokens even if the model calls zero tools.

Ways to reduce overhead:

- **Allowlists per use case/role**: expose only tools needed for the task.
- **Connection filtering**: do not attach every MCP Server to every request.
- **Dynamic tool discovery** when supported by your version, while accounting for the cost of an extra discovery step.
- Keep descriptions clear without letting them grow unbounded.
- Minimize JSON Schemas and tool payloads per business need.
- Exclude privileged tools from model definitions when the user lacks permission.

Spring AI 2.1 includes `ToolSearchToolCallingAdvisor` for progressive discovery when tool counts are large. Example configuration:

```properties
spring.ai.chat.client.tool-search-advisor.enabled=true
```

This reduces context size for large catalogs, **but tool search itself adds activity/rounds** and must still fit within the same conversation budget. Do not enable it blindly when you only have a handful of tools and have not measured a net benefit.

### 17.1. Catalog Changes and Caching

An MCP Client may cache tool catalogs, especially under the modern protocol and per-request scoping. If user A and user B have different permissions, **never** share user A's tool listing with user B. Keep catalog caching, per-request token budgets, and tenant quotas clearly separated.

Changes in the tool definitions seen by the model also affect token usage and tool selection. Record catalog version/origin in traces to explain why identical questions took different call counts across runs.

## 18. Exhaustion Policy: Stop Meaningfully, Never Fabricate Answers

Define **behavior at the ceiling** before shipping to production.

| Stop reason | What Host should do | What to avoid |
|---|---|---|
| `MODEL_ROUNDS_EXCEEDED` | Stop new rounds; return bounded summary or incomplete notice | Calling the model endlessly to “explain itself” |
| `TOOL_CALLS_EXCEEDED` | Stop dispatching further tools; report already-run calls | Claiming all requested tools succeeded |
| `MCP_TIMEOUT` | Distinguish missing data from business failure | Guessing order status |
| `TOKEN_BUDGET_EXCEEDED` | Trim context, ask user to narrow scope, or terminate | Stuffing full tool payloads regardless |
| `COST_BUDGET_EXCEEDED` | Stop paid model/tool calls and surface appropriate notice | Hiding spend or retrying repeatedly |
| `CONCURRENCY_LIMIT` | Bound wait or return system-busy status | Growing unbounded queues |
| `AUTH_DENIED` | Deny safely; never switch servers/tools to bypass permissions | Falling back to a higher-privilege service account |
| `CONFIRMATION_REQUIRED` | Pause and prompt user for confirmation | Auto-approving write operations |

Example Host message:

> “I checked the order status, but could not finish retrieving the shipping policy within the current processing limit. You can ask separately to look up the shipping policy.”

Use phrasing like this **only when a verified status result actually arrived**. If no result succeeded, never claim “I checked.” Never let the model invent background facts from incomplete tool calls.

### 18.1. Conditional “Graceful Degradation”

If verified partial data exists and budget remains for one final round, the Host may generate a partial answer **citing sources and certainty**. If neither time nor tokens remain for a final round, return an application-crafted message without starting another model call.

Authorization denials or serious validation errors must never turn into endless “try another way” loops.

## 19. Observability: Count Accurately Per Layer and Per Request

Without accurate measurements, you cannot tell whether limits work. Propagate `requestId`, `conversationId`/`turnId`, and trace context from inbound API through `ChatClient`, MCP Client, and backend where supported by libraries.

| Metric / event | Suggested purpose |
|---|---|
| `model_rounds_per_request` | Spot runaway loops |
| `logical_tool_calls_per_request` | Verify `maxTotalToolCalls` |
| `tool_calls_by_name` | Detect repeatedly invoked tools |
| `mcp_remote_attempts` | Reveal transport/backend retries |
| `mcp_call_duration_ms` | Identify slow tools |
| `conversation_wall_time_ms` | Track end-to-end request SLA |
| `model_input_tokens` / `model_output_tokens` | Monitor token and cost burn |
| `tool_result_bytes` | Spot context bloat from large results |
| `budget_stop_reason` | Count which ceilings are hit most |
| `tool_inflight` / `queue_wait_ms` | Track concurrency/pool contention |
| `user/tenant quota consumption` | Manage service tiers and fairness |

Spring AI exposes Micrometer observations for tool calls—commonly named `spring.ai.tool`—alongside chat-model token-usage metrics such as `gen_ai_client_token_usage_total` in current observability setups. Never assume default metrics cover **all** items above; some require custom observations or counters in your policy wrapper or advisor.

### 19.1. Do Not Turn Observability into a Data Leak

- Never write bearer tokens, session IDs, sensitive tool arguments, or raw tool results to default logs.
- Use tool name, duration, status category, and request ID for metrics/tracing.
- Log short hashes or operation IDs per security policy.
- Store required audit records in a dedicated, access-controlled, retention-governed audit store.
- Never attach unbounded `conversationId` or `userId` values as metric labels (cardinality explosion).

### 19.2. A Configured Limit Needs Proof

Suppose you set `maxTotalToolCalls=5`. When testing a model that emits 6 tools, logs/traces must prove **no more than 5** calls executed, `TOOL_CALL_LIMIT` triggered properly, and completed calls were preserved—never just read a YAML file and assume it works.

## 20. Detailed Walkthrough: 3 Model Rounds, Max 5 Tool Calls

Assume:

- Deadline: 15 seconds.
- Max model rounds: 3.
- Max total tool calls: 5.
- `get_order_status` max 1 call.
- `search_policy` max 2 calls.
- Reserved final answer: 3 seconds.

A valid execution trace:

| Illustrative time | Event | Rounds used | Tool calls used | Action |
|---|---|---:|---:|---|
| 0.0s | Request starts; auth/budget checked | 0 | 0 | Permitted |
| 0.4s | Model round 1 starts | 1 | 0 | Send prompt + tool definitions |
| 2.0s | Model proposes `get_order_status` and `get_shipping_policy` | 1 | 0 | Reserve 2 slots |
| 4.0s | Both MCP calls return results | 1 | 2 | Append verified results |
| 4.1s | Model round 2 starts | 2 | 2 | Send results and history |
| 5.8s | Model proposes `search_policy` | 2 | 2 | Reserve 1 slot |
| 7.0s | MCP call returns policy excerpt | 2 | 3 | 2 tool slots left |
| 7.1s | Model round 3 starts | 3 | 3 | Send context within budget |
| 9.5s | Model answers with no more tools | 3 | 3 | Completed successfully |

Timings above are **simulated examples to explain budgets**, not MCP benchmarks or latency guarantees. Total time is 9.5s, 3 calls, 3 rounds—all within ceilings.

### 20.1. Exceeding the Call Cap

If model round 2 proposes 4 more tools, the total rises from 2 to 6 > 5. Policy `THROW` must prevent excess calls, retain partial responses per framework behavior, and stop instead of claiming everything ran.

### 20.2. Exceeding the Round Cap

If model round 3 proposes another tool, tool slots may still remain under `maxTotalCalls`. However, **no model round remains to interpret the result** when `maxRounds=3` and policy requires a final model round. By design, the Host should **decline to dispatch** a final tool whose result cannot be processed within budget, unless the app explicitly supports direct return.

### 20.3. Hitting the Deadline

If an MCP Server takes 10 seconds for a tool while only 2 seconds remain, the request must stop and report incomplete status rather than bumping `request-timeout` and making HTTP callers wait indefinitely.

## 21. Testing Limits with Fake Models and Mock MCP Servers

A test suite should include a **fake `ChatModel`** or scripted model responses to control exact tool counts per round, alongside an MCP Server fixture recording requests.

| Scenario | Model/transport input | What to assert |
|---|---|---|
| No tool called | Round 1 returns final text | 1 model round, 0 MCP calls |
| Single tool succeeds | Round 1 calls tool, round 2 returns text | 2 model rounds, 1 tool call |
| Multiple calls in one round | Round 1 proposes 3 tools | Counted as 3 logical calls, not 1 batch |
| Repeated same tool | 4 calls to `search_policy` | Stopped at per-tool limit = 2 |
| Exceeds total calls | Diverse tools totaling > 5 | Blocked before dispatching excess remote calls |
| Exceeds max rounds | Model keeps proposing tools | Model never called more than 3 times |
| MCP timeout | Fixture hangs or responds slowly | Stops at deadline; no fabricated data |
| Read retry | Attempt 1 fails, attempt 2 succeeds | Counted as 1 logical call, 2 attempts |
| Write retry | Write tool commits then times out | Never auto-retried without idempotency |
| Parallel batch | Two or three concurrent calls | Stays within max concurrency and quota |
| Oversized token/result | Tool returns 200 KiB | Truncated or rejected before next model round |
| Distinct identities | Users A/B share `ChatClient` bean | No shared budgets, tokens, or tool catalogs |
| Stream disconnect | Client stops reading mid-stream | Cancellable resources freed; no fake rollback claimed |
| Limit behavior | `THROW` or `RETURN_ERROR_RESPONSE` | Distinguishes terminal stop from tool error; no infinite loop |

### 21.1. Testing Per-Tool and Total Limits Separately

Configuration:

```yaml
spring:
  ai:
    tools:
      limits:
        max-calls-per-tool-default: 2
        max-total-tool-calls: 3
        on-limit-exceeded: THROW
```

Two distinct test cases:

```text
Test A (per-tool):
  search_policy, search_policy, search_policy
  → third tool call is blocked even though total cap = 3.

Test B (total):
  get_order_status, search_policy, get_shipping_policy, search_orders
  → fourth call is blocked even though each tool ran only once.
```

These confirm the two limits are not conflated. In Spring AI 2.1, check the `finishReason`/metadata returned by `ToolCallingAdvisor` on violation; if calling the manager directly, assert the expected exception.

### 21.2. Counting Model Rounds with a Fake Model

In a deterministic test, the scripted model responds:

```text
Round 1: tool_calls = [get_order_status]
Round 2: tool_calls = [search_policy]
Round 3: tool_calls = [search_policy]
Round 4: tool_calls = [search_policy]
Round 5: final answer
```

With `maxRounds=3`, **Round 4 must never be sent**. Assert that the mock model was invoked at most three times—not merely by counting MCP calls. If the app needs to return a closing message from existing data, use a designed fallback rather than sneaking in a fourth model round.

### 21.3. Testing Deadlines with Simulated Time

Avoid `Thread.sleep(15000)` in deadline tests because it is slow and flaky. For custom application budget components, inject `Clock` or a monotonic ticker abstraction to advance time deterministically. For real Reactor/HTTP timeouts, use appropriate test tools and delay-controlled fixtures.

Assert **both when new work stops being created** and **when the response closes**—not merely that an exception was thrown somewhere.

## 22. Common Design Mistakes

| Mistake | Consequence | Replacement |
|---|---|---|
| “Prompting the model to call at most 3 tools is enough” | Model may ignore instructions | Runtime hard caps and tests |
| Equating `maxTotalToolCalls` with max model rounds | Excess rounds or oversized batches | Cap both rounds and calls |
| Setting only `request-timeout=20s` | Total conversation can wait multiple 20s chunks | Overall request deadline plus per-call timeouts |
| Counting only successful calls | Failed/retried work escapes accounting | Track logical calls and remote attempts separately |
| Holding static/singleton per-request counters | Users/tenants bleed into each other's quotas | Per-request state and scoped quota stores |
| Setting `RETURN_ERROR_RESPONSE` and assuming loops stop | Model can keep trying | Independent `maxRounds` + deadline |
| Auto-retrying write commands on timeout | Side effects can duplicate | Idempotency/reconciliation |
| Truncating results after unbounded backend queries | Backend still gets overloaded | Bound inputs/`pageSize` as well as outputs |
| Checking token cap only after final response | Tokens already burned before stopping | Reserve before each round, reconcile after |
| Caching one user's tool catalog for all users | Leaks permissions/metadata | Scope Client/cache by identity |
| Leaving no headroom for final answer | Time runs out right after tool returns | Subtract final-round reserve from deadline |
| Counting a batch as one call | Parallel calls bypass quotas | Count each tool invocation |
| Executing partial streaming arguments | Malformed JSON, wrong side effects | Wait for complete tool call |
| Raising limits to unlimited to “fix errors” | Loses runaway-loop protection | Tune policies using real telemetry |
| Attaching two `ToolAdvisor` beans | Chain errors or double execution | Keep a single tool advisor |

## 23. Comprehensive Hands-On Exercise

**Prompt:** Build `orders-support-assistant` using Spring AI `ChatClient` and an MCP Client connected to two servers: `orders-mcp` and `policy-mcp`. Design a budget ensuring a single question cannot trigger unbounded tool loops.

**Configuration requirements:** Start with a Spring AI BOM version supporting the `spring.ai.tools.limits.*` properties from Section 6. Set max 5 total calls/turn, `get_order_status` max 1, `search_policy` max 2, `on-limit-exceeded=THROW`. Set MCP request timeout to 3 seconds. For 3 model rounds and a 15-second overall deadline, implement an additional counter/deadline in an advisor/orchestrator because no single built-in property covers every budget dimension.

**Steps:**

1. Configure MCP Client connections and register the right `ToolCallbackProvider` on `ChatClient`.
2. Record the actual tool names after any aliasing/prefixing; apply per-tool limits using the final callback names.
3. Configure per-turn tool-call caps with `spring.ai.tools.limits.*` for your Spring AI release.
4. Create `ConversationBudgetPolicy` and per-request state for `maxRounds`, deadline, and token estimates.
5. Before each model round, check round count, `deadline - reservedFinalAnswer`, and token reservation.
6. Before MCP tool dispatch, check allowlist, permissions, slots, and concurrency semaphore.
7. Measure tool result size, cap pagination/payload size, and attach source metadata so the Host avoids over-extrapolating.
8. Use a fake model emitting repeated tool calls and verify no round or call exceeds limits.
9. Use a mock MCP Server to simulate timeouts, errors, large payloads, and two parallel tool calls.
10. Add a case where a write command times out after backend commit; verify the app does not auto-retry without idempotency.
11. Log `modelRounds`, `logicalToolCalls`, `remoteAttempts`, `tokenUsage`, `stopReason`, and duration in traces/metrics.
12. Return a clear response when budgets are exhausted, presenting only verified data.

### Expected Outputs

| Item | Passing criterion |
|---|---|
| Integration | `ChatClient` calls tools through MCP Client, never unintended REST endpoints |
| Per-tool limit | `get_order_status` never runs more than once per turn |
| Total call limit | Total tool invocations never exceed 5 per turn |
| Model round limit | Model calls never exceed 3 per request |
| Deadline | Stops starting new work when valid time runs out |
| Token/result budget | Never forwards oversized tool results or prompts exceeding projected budget |
| Concurrency | Never exceeds 2 in-flight tools per request in the example |
| Error handling | Distinguishes limit, timeout, tool error, and auth failure |
| Security | MCP Server still enforces per-resource permissions with zero cross-tenant leaks |
| Observability | Traces prove limits actually took effect |

## 24. Production Readiness Checklist

- [ ] Pinned Spring AI BOM/MCP Java SDK and confirmed whether the loop framework is 1.x or 2.x.
- [ ] Enforced **hard caps** on total tool calls and per-tool limits per business group.
- [ ] Enforced **max model rounds** independently of tool-call counts.
- [ ] Configured a total deadline with headroom reserved for the final answer.
- [ ] Configured MCP request timeout, connect timeout, and backend timeouts without confusing them with the overall deadline.
- [ ] Bounded tool result sizes and fields before feeding them back to the model.
- [ ] Tracked actual/estimated tokens and cost per model/provider.
- [ ] Reserved slots/quotas atomically before dispatching parallel batches.
- [ ] Tracked remote attempts and retries separately from logical tool calls.
- [ ] Enforced auth, confirmation, idempotency, and audit logging on write tools.
- [ ] If `on-limit-exceeded=RETURN_ERROR_RESPONSE`, paired it with round/time caps to prevent loops.
- [ ] If `on-limit-exceeded=THROW`, verified the Host handles the terminal finish reason cleanly.
- [ ] Kept per-request budgets and per-tenant/user quotas isolated without cross-scope leaks.
- [ ] Ensured MCP Client caches and tool callback providers do not leak permissions across users.
- [ ] Verified streaming never executes partial arguments and has a clean cancellation policy.
- [ ] Separated model rounds, tool calls, attempts, latency, and stop reasons in traces/metrics.
- [ ] Tested multi-tool rounds, infinite loops, timeouts, partial success, no-tool turns, auth denials, and concurrency.
- [ ] Reviewed limits against real p95/p99 latency and spend rather than leaving arbitrary unlimited settings.

## Conclusion

In `SPRING_AI_MCP`, integrating MCP tools into `ChatClient` requires more than registering a `ToolCallbackProvider`. Once a model can propose tool calls iteratively, the application must govern **loop rounds**, **execution counts**, **time**, **tokens**, **cost**, **concurrency**, and **side effects** across the entire request.

In Spring AI 2.x, `ToolCallingAdvisor` orchestrates the model/tool loop while `ToolCallingManager` provides per-turn hard caps on individual tools and total calls in supporting releases. For **per-request model rounds, deadlines, tokens, and cost**, add a dedicated advisor/orchestrator with properly scoped policy state. MCP Client timeouts and MCP Server authorization are **complementary layers**, not substitutes for Host-side budgets.

A reliable solution knows how to **stop before exhausting its budget**, preserve verified results, identify incomplete work, and never turn errors or timeouts into fabricated answers.

### References

- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallingAdvisor`, `ToolCallingManager`, tool-call limits, and policies.
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): recursive loop, hooks, user-controlled execution, and advisor ordering.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): attaching tool callbacks and customizing the advisor chain.
- [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): MCP timeouts, client types, transports, and tool callback providers.
- [Spring AI — Chat Response Metadata](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): token usage details and aggregation across tool loops.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): metrics/tracing, token usage, and sensitive data handling.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): tool-calling changes in Spring AI 2.x.
- [MCP Specification — Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools): `tools/list`, `tools/call`, and `CallToolResult`.
- [MCP Java SDK](https://java.sdk.modelcontextprotocol.io/): client lifecycle, sync/async, and transports.

**Version note:** Examples of `spring.ai.tools.limits.*`, `ToolCallingAdvisor`, and limit behavior follow **Spring AI 2.1 documentation**. Do not assume they exist or keep identical signatures in Spring AI 1.x or every 2.0 release. Before implementing, pin your BOM, verify APIs against your actual release, and run integration tests proving limits are **enforced**, not merely declared.
