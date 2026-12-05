# Estimating Model Turns for a Multi-Tool Task

In **SPRING_AI_TOOL_CALLING**, a user request can cause the model to request multiple `@Tool` or `ToolCallback` instances, the application to execute the callbacks, send the results via `ToolResponseMessage`, and then call the model again to decide the next step. When analyzing performance and cost, the critical question is not simply "how many tools are there?", but:

> **How many times must the model be called to gather sufficient data, execute dependent steps, and produce the final result?**

Three tool calls in a single model response might trigger only one subsequent model call. Conversely, three tools that must run sequentially might require four model calls. A tool that calls another LLM itself, an error retry loop, or a Tool Search step can drive the total number of model calls even higher.

This lesson explains how to construct **a lower-bound estimate, a typical forecast, and operational limits**, and then translate them into token, cost, and latency projections. The content is based on the mechanisms of `ChatClient`, `ToolCallingAdvisor`, `ToolCallingManager`, and `ToolContext` in **Spring AI 2.x**. Some code snippets are application examples, not built-in framework APIs.

## 1. Standardizing Counting Units

Before calculating, you must distinguish at least five units.

| Unit | Example | Is it a model call? |
|---|---|---|
| **User turn** | User asks "Where is order ORD-8F31A2 being delivered?" | No; one turn can contain multiple model calls |
| **ChatClient exchange** | A single call to `chatClient.prompt().call()` | Not necessarily; the tool loop can call the model multiple times |
| **Model call / model iteration** | An actual request to `ChatModel` or the provider | **Yes** |
| **Tool call** | The model requests `lookupInventory` with a set of arguments | No; the application executes the callback |
| **Remote API attempt** | The tool calls a REST API and retries once | No, unless the tool itself calls a model |

Example:

~~~text
User turn 1
  ChatClient exchange 1
    Model call #1 -> 2 tool calls
      Tool A -> HTTP request #1
      Tool B -> HTTP request #2, retry #3
    Model call #2 -> answer
~~~

In this example there is one user turn, one ChatClient exchange, **two model calls**, **two tool calls**, and **three HTTP attempts**.

In particular, a streaming response with hundreds of text chunks **does not equal hundreds of model calls**. Chunks are parts of the same model invocation, unless the application actively initiates a new model request.

## 2. The Basic Tool Calling Loop in Spring AI

In Spring AI 2.x, `ChatClient` defaults to having `ToolCallingAdvisor` orchestrate the tool-calling loop. Flow:

~~~mermaid
flowchart TD
    A[User request + tool definitions] --> B[Model call #1]
    B --> C{Response contains tool calls?}
    C -- No --> Z[Return answer]
    C -- Yes --> D[ToolCallingManager executes ToolCallback]
    D --> E[Append AssistantMessage and ToolResponseMessage to history]
    E --> F[Next model call]
    F --> C
~~~

Whenever the model returns one or more tool calls, the advisor executes those requests, appends the results to history, and then calls the model again, except in early-termination cases such as `returnDirect`, waiting for confirmation, or stopping due to limits/errors.

Example of a status lookup tool:

~~~java
public class OrderTools {

    private final OrderService orderService;

    public OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(
        name = "get_order_status",
        description = """
            Look up the order status that the user is authorized to view.
            Do not use to cancel an order or modify information.
            """
    )
    public OrderStatusResult status(
            @ToolParam(description = "Order number")
            String orderNumber,
            ToolContext toolContext) {

        Actor actor = requireAuthenticatedActor(toolContext);
        return orderService.readAuthorizedStatus(
            actor, orderNumber
        );
    }
}
~~~

Calling it from `ChatClient`:

~~~java
ChatResponse response = chatClient.prompt()
    .user("Tell me where ORD-8F31A2 currently is.")
    .tools(orderTools)
    .toolContext(Map.of("actor", serverAuthenticatedActor))
    .call()
    .chatResponse();
~~~

The model only sees the tool definition and the arguments it is allowed to propose. Identity/tenant data in `ToolContext` must come from the server, not from model JSON. Execution permissions are checked in `OrderService` even when the model selects a reasonable tool.

A simple diagram does not tell you the exact number of calls: the model might answer immediately, call a tool once, call multiple tools in one response, or keep requesting additional tools after receiving results.

## 3. Baseline Formula: Initial Model Call and Return Rounds

Let:

- `M`: total **direct model calls** in a ChatClient exchange.
- `B`: number of **tool result batches** that the application sent back to the model to continue.
- `T`: total tool calls executed in the exchange.
- `Kᵢ`: number of tool calls in batch `i`.

If the model only produces tool-call responses in `B` rounds and finally returns a response with no remaining tool calls, with no retries or auxiliary models:

~~~text
M = B + 1

T = Σ Kᵢ, i from 1 to B
~~~

**There is no general formula `M = T + 1`.** That formula only holds when the model calls exactly one tool per round, the result is always sent back, and one final model call is needed to synthesize.

Examples:

| How it unfolds | T (tool calls) | B (batches returned to model) | M (model calls) |
|---|---:|---:|---:|
| Model answers without tools | 0 | 0 | 1 |
| One tool, then answer | 1 | 1 | 2 |
| Two tools in the **same model response**, then answer | 2 | 1 | 2 |
| Three independent tools in one batch | 3 | 1 | 2 |
| Three dependent tools, one tool per round | 3 | 3 | 4 |
| Five tools, split into two batches | 5 | 2 | 3 |

This table reflects **hypothetical scenarios** and does not guarantee that a model/provider will always produce a multi-tool response. The ability to call multiple tools in the same response depends on the provider, model, tool-calling configuration, and request content.

### When the Formula Needs Adjustment

- `returnDirect=true` can terminate immediately after the tool **without needing a final synthesis model call**.
- There is a model call step solely to search for tools, validate output, or self-evaluate: add those model calls.
- There are retries at the model/HTTP provider layer: count the requests actually sent.
- A tool calls a `ChatModel`/embedding model itself: count these as **nested model calls**, not confused with the outer `ToolCallingAdvisor` loop.
- Blocked at a confirmation step, quota limit, or error: may stop without a final answer.

Therefore, M should be expressed in terms of **actual events**, while `B + 1` is the structural estimate of a normal loop.

## 4. Two Independent Tools: Can Be Batched into the Same Response

Suppose the user asks:

> "How many units of SKU-100 are left in Hanoi and what is the shipping fee to Da Nang?"

Two tools:

~~~text
lookup_inventory(sku, warehouse)
estimate_shipping(sku, destination)
~~~

If both inputs are available and neither tool needs the other's result, the model **can** propose both in a single response:

~~~mermaid
sequenceDiagram
    participant U as User
    participant M as Model
    participant A as App / Tool manager
    participant I as Inventory tool
    participant S as Shipping tool

    U->>M: Ask for inventory and shipping fee
    M-->>A: Model call #1 -> 2 tool calls
    A->>I: lookup_inventory
    A->>S: estimate_shipping
    I-->>A: inventory result
    S-->>A: shipping result
    A->>M: Model call #2 with both results
    M-->>U: Final answer
~~~

In that case `T=2` but `M=2`.

However, **a batch of tool calls does not mean the two callbacks are guaranteed to run in parallel at runtime**. Parallel/sequential execution still depends on `ToolCallingManager`, executor configuration, callback thread-safety, and business policy. In terms of model call count, both results can still be combined and passed into the next model call.

If the model only proposes `lookup_inventory` on the first turn and then, after receiving the data, remembers to call `estimate_shipping`:

~~~text
Model #1 -> lookup_inventory
Model #2 -> estimate_shipping
Model #3 -> final answer
~~~

Then **the two tools are unchanged, yet M increases from 2 to 3**. This is why you must measure on a realistic question set rather than inferring from the number of registered tools.

## 5. Tools with Dependencies: Layers Determine Minimum Rounds

A task can contain data dependencies:

~~~text
A: get_customer_order(orderNumber)
B: get_shipment_tracking(shipmentId from A)
C: estimate_delivery(trackingEvents from B)
~~~

B cannot be called without knowing `shipmentId`, and C cannot be called without `trackingEvents`. Even though all three callbacks already exist, the model typically needs three separate batches:

~~~mermaid
flowchart TD
    A[Model #1: choose get_customer_order] --> B[Tool A: returns shipmentId]
    B --> C[Model #2: choose get_shipment_tracking]
    C --> D[Tool B: returns trackingEvents]
    D --> E[Model #3: choose estimate_delivery]
    E --> F[Tool C: returns ETA]
    F --> G[Model #4: synthesize answer]
~~~

Define `D` as the number of **tool dependency layers** on the longest path in a directed acyclic graph, counted by the layers that require separate model rounds. Under ideal conditions:

~~~text
M_min ≈ D + 1
~~~

Conditions for the formula:

1. The model can identify which tool to call once the corresponding inputs are ready.
2. Tools in the same layer are requested by the model in a single response.
3. There are no retries, verification calls, tool-search rounds, or auxiliary models.
4. Tool results are sent back to the model after each layer.
5. There is one final model call to answer.

With three sequential tools: `D=3`, so `M_min=4`. With five independent tools: `D=1`, so `M_min=2`.

**This is a structural bound for a design with a known graph**, not a guarantee that the model will always choose optimally. If the model splits independent tools, the call count can be higher. If an application service consolidates multiple operations into one business tool, the number of layers the model sees can decrease, even though the underlying remote API calls do not decrease.

## 6. Fan-Out / Fan-In Graph: Practical Example

Consider a workflow to determine whether to offer a shipping discount:

- A — `lookupInventory`: retrieves stock quantity.
- B — `estimateShipping`: retrieves shipping fee.
- C — `evaluateFulfillment`: requires data from both A and B.
- D — Model synthesizes the answer.

~~~mermaid
flowchart TD
    U[User query] --> M1[Model call #1]
    M1 --> A[Tool A: inventory]
    M1 --> B[Tool B: shipping]
    A --> M2[Model call #2]
    B --> M2
    M2 --> C[Tool C: fulfillment decision]
    C --> M3[Model call #3: final answer]
~~~

The tool graph has three nodes but only two layers:

~~~text
Tool layer #1: A and B — independent
Tool layer #2: C — depends on both A and B
Final: model answers
~~~

Hence the ideal forecast:

~~~text
D = 2
T = 3
M_min = D + 1 = 3
~~~

A less efficient execution:

~~~text
Model #1 -> A
Model #2 -> B
Model #3 -> C
Model #4 -> final
~~~

`M=4` even though no new business requirement arose. When you see the call count increase, you need to investigate whether **the model failed to batch independent tools** or **the business logic actually introduced a new dependency**.

### Do Not Force Everything into One Giant Tool

A composite tool such as `answer_everything` can reduce model rounds, but it bloats the schema, obscures permissions, and makes testing and partial retries difficult. Consolidate in the application service when it represents **a business workflow with a clear contract**, not an endpoint that lets the model call arbitrary APIs or SQL.

## 7. Establish Three Estimation Scenarios Before Deployment

You should not report a fixed number like "there will definitely be 3 model calls" for a model-driven task.

| Scenario | Assumptions | Meaning |
|---|---|---|
| **Best case** | Model batches all independent tools, no errors, no tool re-lookup | Close to `D+1` |
| **Typical case** | Based on real data: some tools are split across batches, reasonable retry rate | Used for capacity/cost forecast |
| **Stress case** | Tool failures, wrong tool selection, re-querying, large catalog, or slow provider | Used for guardrails and alerts |

For a task with five tools and two dependency layers:

~~~text
Best case:     M = 3 (2 batches + final)
Typical case:  M = 4 or 5 (model splits into extra batches)
Stress case:   M can be higher due to errors, re-lookups, retries
~~~

The "Stress case" only becomes a finite upper bound if the application layer sets **limits on model iterations**, retries, and timeouts. Limiting the number of tool calls **is not strictly equivalent** to limiting model calls: model requests for validation, routing, or retries without tools still cost money.

## 8. Why Does a Large Tool Catalog Affect Call Count?

A large tool catalog increases the number of candidates the model must choose from:

- Tools with similar names or descriptions cause the model to pick the wrong one and then need another tool.
- Overly long schemas consume input tokens on every model iteration.
- A generic tool with many arguments causes the model to try multiple argument sets.
- Multiple tools with the same name from local/MCP sources can cause conflicts.
- A discovery/tool-search step may be needed before choosing a specific callback.

Trimming the catalog can reduce both **cost per model call** and **calls caused by wrong selections**, though fewer tools is not always better: omitting a necessary tool will cause the task to fail or loop in searches.

In Spring AI 2.1.x, `ToolSearchToolCallingAdvisor` can use progressive disclosure: the model calls a search tool first and only then sees relevant definitions. This reduces context bloat, though it **may add a model/tool-search round**.

Forecast example:

~~~text
Without Tool Search:
  Model #1 picks lookupInventory
  Model #2 answers
  -> M = 2

With Tool Search:
  Model #1 calls toolSearchTool
  Model #2 picks lookupInventory
  Model #3 answers
  -> M = 3
~~~

Another request with 80 tool definitions might significantly reduce total input tokens when using Tool Search despite adding one round. You must measure **total input tokens, task completion, and latency** together, not just `M`.

## 9. Return-Direct Can Skip the Final Synthesis Round

By default, the tool result is sent back to the model so the model can generate the response. For a tool whose output is already the exact result the user needs and has been safety-checked, `returnDirect = true` can be used:

~~~java
@Tool(
    name = "get_public_exchange_rate",
    description = "Return normalized exchange rate result.",
    returnDirect = true
)
public ExchangeRateResult rate(
        @ToolParam(description = "Base currency code")
        String base,
        @ToolParam(description = "Target currency code")
        String target) {

    return exchangeRateService.lookup(base, target);
}
~~~

Single-tool scenario:

~~~text
Default:
  Model #1 -> requests tool
  Tool -> result
  Model #2 -> interprets
  M = 2

returnDirect:
  Model #1 -> requests tool
  Tool -> result returned directly to caller
  M = 1
~~~

This is one way to **reduce model round-trips**, but the direct result must be in a format the caller understands, contain no sensitive fields, and have passed validation and authorization. Do not use `returnDirect` to bypass business checks or confirmation for risky operations.

**Note on multiple tools in one batch:** Spring AI only treats return-direct as terminating if **all** tools called in the same iteration have return-direct metadata. If the batch still includes a tool that requires model synthesis, the loop continues.

## 10. When Tool Errors Cause the Model to Add Extra Rounds

Tool calling is not just the happy path. Branching events:

| Event | How can it affect M? | What to control |
|---|---|---|
| Tool returns valid result | Model can synthesize on the next round | No additional rounds required |
| Model arguments fail schema | Model may fix arguments and retry | Validation, attempt limits |
| Tool timeout | Retry in gateway or model switches tool | Timeout, backoff, idempotency |
| Tool returns business error | Model may explain immediately or call another tool | Error classification, limits |
| Tool lacks permission | Must not execute without authorization; may return denial | Actor/resource authorization |
| Rate limited | May wait or switch approach | Retry budget, provider quota |
| Tool name does not exist | Model may re-select if app allows | Allowlist and catalog quality |
| Tool result too long | Increases prompt size of next round | Structured truncation, pagination |

Example of a required tool where the model tries invalid arguments:

~~~text
Model #1 -> lookupInventory({"sku":"??"})
Tool result -> INVALID_SKU
Model #2 -> lookupInventory({"sku":"SKU-100"})
Tool result -> 18
Model #3 -> answer
~~~

One business tool still ends up called twice, and `M=3` instead of `M=2`.

You should not automatically retry every error. For tools with side effects such as canceling an order or issuing a refund, repeated execution can cause duplicate transactions. Place permission checks in the callback/application service, use idempotency when needed, and do not send stack traces or secrets back to the model.

## 11. Distinguishing Model Retries from REST/SDK Retries

Example:

~~~text
Model #1 -> calls calculateShipping
  Tool calculateShipping:
    HTTP attempt 1 -> timeout
    HTTP attempt 2 -> 200
Model #2 -> answer
~~~

If both HTTP attempts occur **inside a single tool execution** and the tool eventually returns data successfully:

~~~text
Model calls = 2
Tool calls = 1
HTTP attempts = 2
~~~

An HTTP retry does not create a model call by itself. Conversely, if the error is packaged as a tool response and the model requests another call:

~~~text
Model #1 -> calculateShipping
Tool -> TIMEOUT
Model #2 -> calculateShipping
Tool -> OK
Model #3 -> answer
~~~

Then `M=3` and `T=2`.

Capacity planning needs to count at the right level. On dashboards, separate `model_call_attempt`, `tool_call`, and `remote_attempt` so vendor cost or latency is not misattributed to the model.

## 12. Confirmation and Limits Can Stop the Loop Mid-Way

State-changing tools like `cancel_order` or `refund_payment` may require user confirmation. In Spring AI 2.1.x, `ToolCallingManager` has a confirmation mechanism before execution.

An example flow:

~~~text
Model #1 -> proposes cancel_order
ToolCallingManager -> requests confirmation, has not executed yet
Application -> displays approval prompt
User -> approves/rejects
Application -> completes process according to policy
Model may be called again in a subsequent exchange
~~~

Important point: **user wait time is not ChatModel latency**, and resuming may become a new ChatClient exchange. Standardize on a `turnId`/workflow attempt to measure the whole process without miscounting each resume as a model call from the previous turn.

If a tool exceeds a limit, the loop can terminate early with an error; the observed model calls will then be lower than the happy-path forecast, but **the task failed**. Therefore, optimization should not aim to minimize model calls at all costs.

## 13. Streaming: Many Chunks Are Still One Model Iteration

Two ways to invoke:

~~~java
String answer = chatClient.prompt()
    .user(question)
    .tools(orderTools)
    .call()
    .content();

Flux<String> chunks = chatClient.prompt()
    .user(question)
    .tools(orderTools)
    .stream()
    .content();
~~~

In streaming mode:

- One model iteration can emit many `ChatClientResponse` chunks.
- Tool-call arguments may be emitted in fragments, not yet complete JSON.
- `ToolCallingAdvisor` aggregates sufficient information before running the tool.
- After tool results, the advisor can open a new model iteration to stream further content.
- The number of chunks or subscriptions is not the number of tool rounds, unless resubscription actually creates a new request.

Do not count model calls with `doOnNext(chunk -> counter.increment())`. That measures **chunks**, not calls.

Also do not call `collectList().block()` inside an advisor just to make counting easier: it defeats streaming, adds memory usage, and can block the event loop.

When a client cancels a stream, the model call may already have started and been billed; a tool with side effects may already have finished executing. Record `cancelled`/`partial` outcomes with appropriate usage quality instead of assuming cost is 0.

## 14. Estimating Latency from Dependency Layers

Let:

- `L_model,i`: latency of the `i`-th model call.
- `L_toolBatch,j`: time waiting for the `j`-th tool batch to complete.
- `L_overhead`: serialization, network, advisor, queue, and other internal processing.

If model iterations and tool batches run sequentially one after another, a rough estimate is:

~~~text
L_total ≈ Σ L_model,i
        + Σ L_toolBatch,j
        + L_overhead
~~~

For a batch of independent tools:

~~~text
If executed truly in parallel:
L_toolBatch ≈ max(L_tool_1, ..., L_tool_k) + overhead

If executed sequentially:
L_toolBatch ≈ Σ L_tool_i + overhead
~~~

**Do not assume runtime is always parallel.** Latency depends on the executor, thread pool, provider limits, dependencies, and transactions. You need to measure `ToolCallingManager`/tool callbacks directly.

### Hypothetical Example

Workflow A + B before C, with:

~~~text
Model #1: 0.7 seconds
Tool A:   0.3 seconds
Tool B:   0.9 seconds
Model #2: 0.8 seconds
Tool C:   0.4 seconds
Model #3: 0.9 seconds
~~~

If A and B actually run in parallel:

~~~text
L ≈ (0.7 + 0.8 + 0.9)
  + max(0.3, 0.9)
  + 0.4
  = 3.7 seconds + overhead
~~~

If A and B run sequentially in the same batch:

~~~text
L ≈ 2.4 + (0.3 + 0.9) + 0.4
  = 4.0 seconds + overhead
~~~

The number of model calls in both cases is still **3**. Therefore, parallel optimization can improve latency, but **it does not necessarily reduce the number of model calls**.

## 15. Estimating Tokens: Prompts Grow After Every Tool Result

Model call count is only one component of cost. By the second or third round, the prompt typically carries additional content:

- Assistant history requesting the tool.
- `ToolResponseMessage` containing data from the tool.
- Prior chat turns if preserved by the workflow/memory.
- Tool definitions that may be resent.
- System instructions and policy context.

A simple token model:

~~~text
InputTokens_i ≈ BasePromptTokens
              + ToolDefinitionTokens_i
              + HistoryTokens_i
              + ToolResultTokensSoFar_i
              + ProviderOverhead_i

OutputTokens_i ≈ ToolCallJsonTokens_i
               or FinalAnswerTokens_i
~~~

The `≈` sign emphasizes that this is an estimate. Tokenizers, providers, tool-call formatting, and prompt caching can all affect actual counts.

**Do not extrapolate total tokens as `M × tokens of the first model call`.** Later rounds usually have longer histories.

### Example of Growing Input

| Model iteration | Hypothetical input tokens | Hypothetical output tokens | Notes |
|---|---:|---:|---|
| #1 | 1,600 | 180 | Selects two tools A, B |
| #2 | 2,400 | 120 | Reads A, B results and selects tool C |
| #3 | 3,000 | 480 | Reads C result and answers |
| **Total** | **7,000** | **780** | **7,780 tokens** |

If each tool returns a document of several thousand tokens, input in subsequent rounds can surge much faster. Optimizing **tool result size**, definition catalogs, history compaction, and retry count can yield cost savings comparable to eliminating an entire model call.

`ToolContext` holds internal actor/tenant/tokens rather than JSON arguments sent to the model; keep that data on the application side instead of putting it into the prompt just for orchestration convenience.

## 16. From Tokens to Money: Calculating Per Model Call

Model cost depends on the model, provider, input/output rates, and special token categories such as cached input or reasoning tokens. A simple text-only formula ignoring cache/modality:

~~~text
ModelCost ≈ Σ [
    InputTokens_i × InputPrice_i
  + OutputTokens_i × OutputPrice_i
]
~~~

Unit prices must match token units. If pricing is per million tokens, use:

~~~text
ModelCostUsd ≈ Σ [
    InputTokens_i × InputUsdPerMillion_i / 1,000,000
  + OutputTokens_i × OutputUsdPerMillion_i / 1,000,000
]
~~~

Using the token table example and **hypothetical pricing** of $2/1M input and $8/1M output:

~~~text
Input cost  = 7,000 × $2 / 1,000,000 = $0.014
Output cost =   780 × $8 / 1,000,000 = $0.00624

Model cost = $0.02024
~~~

Suppose the three tools have external fees:

~~~text
Tool A: $0.002
Tool B: $0.001
Tool C: $0.003

External cost = $0.006
Total direct estimated cost = $0.02624
~~~

**All unit prices above are illustrative figures**, not current provider pricing. When cached-read, cache-write, audio, or reasoning-specific pricing applies in production, you must use a price adapter matching the exact provider/model/pricing version and avoid double-counting tokens already included in totals.

A tool may call REST/SDK/DB without consuming tokens, yet still incur API/infrastructure costs. If a tool invokes a separate `ChatModel`, the auxiliary model's usage must be recorded separately and attributed back to the same business task.

## 17. Cumulative Usage in ChatClient and the Double-Counting Bug

Spring AI 2.x provides `ChatResponseMetadata.getUsage()`. When the final response comes out of a tool-calling loop, the usage obtained from `ChatClient` is **cumulative across the model calls in the exchange**, not just the final call.

~~~java
ChatResponse response = chatClient.prompt()
    .user(question)
    .tools(orderTools)
    .call()
    .chatResponse();

Usage accumulated = response.getMetadata().getUsage();

if (accumulated != null) {
    Integer inputTokens = accumulated.getPromptTokens();
    Integer outputTokens = accumulated.getCompletionTokens();
    Integer totalTokens = accumulated.getTotalTokens();
}
~~~

With the three calls in the example above, the total might be `7,780` tokens.

If you simultaneously collect `gen_ai.client.token.usage` from each model call, **do not add 7,780** on top of the per-call metrics. That counts the same usage twice. Use:

- `ChatClient` cumulative usage to report the exchange total.
- Per-`ChatModel` usage/metrics to analyze each individual model call.
- A ledger keyed by `turnId` when one user task spans multiple exchanges or different models.

If the provider does not report `Usage` on some requests or streaming is cancelled, record `UNKNOWN`/`PARTIAL` instead of treating it as 0. If financial reconciliation is required, store the provider request ID and rate card version.

## 18. Tool Limit Configuration Is Not a Model-Round Limit

Spring AI 2.x lets you limit how many times tools can be called per turn. Example product-policy configuration:

~~~properties
spring.ai.tools.limits.max-total-tool-calls=8
spring.ai.tools.limits.max-calls-per-tool-default=3
spring.ai.tools.limits.on-limit-exceeded=THROW
~~~

These values are **illustrative policies**, not framework defaults.

Meaning:

- At most 8 tool calls in a single turn.
- A specific tool at most 3 times, barring overrides.
- When exceeded, use `THROW` behavior according to the advisor/manager mechanism.

According to Spring AI documentation, `DefaultToolCallingManager` has default limits on tool calls, but those **count tool invocations** and do not directly guarantee at most 4 model iterations. In particular, tool-search, structured-output retries, external model orchestration, or other workflows can consume extra calls.

The application should enforce separate limits:

~~~text
PerTaskBudget:
  maxModelCalls: 6
  maxToolCalls: 8
  maxCallsPerTool: 3
  maxElapsedTime: 25 seconds
  maxEstimatedUsd: $0.05
  maxToolResultBytes: 16 KB
~~~

All numbers are examples. For financial or data-mutating tools, add authorization, confirmation, idempotency, and transaction policies; do not treat a budget as an authorization layer.

## 19. Observing Each Model Iteration in the Advisor Chain

`ToolCallingAdvisor` defaults to order `Ordered.HIGHEST_PRECEDENCE + 300`. A regular advisor with a **higher** order (e.g., +400) is placed **inside the tool loop** and therefore runs on every model iteration. An advisor with a lower order may only see the overall exchange.

Example of an observer that only counts **started** iterations, supporting both `call()` and `stream()`:

~~~java
public final class ModelIterationCounterAdvisor
        implements CallAdvisor, StreamAdvisor {

    private final MeterRegistry meterRegistry;

    public ModelIterationCounterAdvisor(
            MeterRegistry meterRegistry) {
        this.meterRegistry = meterRegistry;
    }

    @Override
    public String getName() {
        return "model-iteration-counter";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        meterRegistry.counter(
            "assistant.model.iteration.started",
            "mode", "call"
        ).increment();

        return chain.nextCall(request);
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        return Flux.defer(() -> {
            meterRegistry.counter(
                "assistant.model.iteration.started",
                "mode", "stream"
            ).increment();

            return chain.nextStream(request);
        });
    }
}
~~~

Register it as a standard observer; `DefaultChatClient` still uses the default `ToolCallingAdvisor`:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        new ModelIterationCounterAdvisor(meterRegistry)
    )
    .build();
~~~

Explanation:

- The observer **does not** implement `ToolAdvisor` and does not replace the execution loop.
- For `call()`, each time the advisor is invoked it records an event and continues the chain.
- For `stream()`, `Flux.defer` counts per subscription rather than when creating the publisher.
- The counter measures iterations **entering the inner chain**, which may not match billed provider requests 100% if an error occurs before transport; reconcile using model operation observations/provider IDs.
- Do not attach `userId`, `turnId`, raw arguments, or prompts to metric tags. To correlate by task, store correlation in an access-controlled trace/event store.

When using `ToolSearchToolCallingAdvisor` or a custom tool advisor, verify the actual ordering so the observer remains inside the loop. If there is another retry or structured-output advisor, know which iteration is being counted; do not assume every observer invocation is a single model call if the chain below has retry logic.

## 20. Separating Model-Call Metrics from Tool-Call Metrics

You can build dashboards across three layers:

| Metric | Source | Purpose |
|---|---|---|
| Business task attempts | Application boundary | Denominator for success rate |
| Model calls per task | Model invocation ledger / properly ordered advisor | Detect long loops |
| ChatClient exchanges per task | Controller/workflow | See how many exchanges a task takes |
| Tool calls per task | `ToolCallingManager`/tool callback | Identify repeatedly called tools |
| Tool batches per task | Group tool calls by assistant response | Measure batching effectiveness |
| Remote attempts/tool call | HTTP/SDK gateway | Detect retries/fan-out |
| Input/output tokens | `Usage`/Micrometer | Calculate tokens and cost |
| Tool-result bytes | Result converter/response mapper | Detect context bloat |
| End-to-end latency | Business timer | User experience |
| Task success rate | Business outcome | Avoid optimizing call count at the expense of task success |

Model call counts should be grouped by `turnId` to analyze distributions (p50, p90, p95), not just averages.

A request that answers correctly with four model calls may be better than one that answers incorrectly with one model call. **Estimating M is an input for performance decisions, not an independent quality KPI.**

## 21. Using Real Data to Calibrate Estimates

Recommended workflow:

1. **Select workflows** such as `order_status_lookup`, `shipping_quote`, `support_ticket_create`.
2. **Draw the dependency graph** at the logical level and determine the tool layer count `D`.
3. **Establish the best case**: `D+1` assuming a final response is needed and no return-direct is used.
4. **Create synthetic cases**: no tools, one multi-tool batch, dependency chain, failing tool, long tool result.
5. **Run the same question set in staging** with fixed model/version/prompt/tool catalog; collect model calls, tokens, latency, and outcomes.
6. **Compute the actual distribution of M** by workflow, tool call count, and dependency classes.
7. **Separate the causes of increased M**: real dependencies, wrong tool selection, retries, missing data, or confirmation.
8. **Update forecasts** for p50/p95, cost, and capacity; re-measure after changing models or tool schemas.
9. **Set up alerts** for abnormally long loops, cost/task, and task failures; do not page just for a single difficult request.

### Hypothetical Example Data

| Workflow | Best-case M | Hypothetical measured mean M | Hypothetical p95 M |
|---|---:|---:|---:|
| Single order-read tool | 2 | 2.2 | 3 |
| Inventory + shipping fee (independent) | 2 | 2.7 | 4 |
| Inventory/shipping fee -> fulfillment decision | 3 | 3.6 | 5 |
| Lookup + tool search | 3 | 3.4 | 5 |

Mean/p95 figures only illustrate how to structure the report, **not a benchmark of Spring AI or any specific model**.

From the distribution data, expected calls:

~~~text
E[M] = Σ m × P(M = m)

Expected total model calls per day
  ≈ Expected business tasks × E[M]
~~~

If there are 10,000 tasks/day and `E[M]=3.2`:

~~~text
Model calls/day ≈ 10,000 × 3.2 = 32,000
~~~

Break this down by workflow and model/provider because tasks differ in structure and price, and task volume does not grow uniformly across groups.

## 22. Capacity Planning and Concurrent Request Budgets

Total model calls/day helps estimate volume, but is not enough to calculate concurrency. You must measure **arrival rate** and latency per model request.

Estimate model calls per second:

~~~text
ModelCallsPerSecond ≈ BusinessTasksPerSecond × E[M]
~~~

For example, at peak 5 tasks/s and `E[M]=3.2`:

~~~text
Expected model calls/s ≈ 16
~~~

If average model call latency is 0.8 seconds, by Little's Law, average concurrency at the model layer can be around:

~~~text
Concurrent model calls ≈ 16 × 0.8 = 12.8
~~~

This is an estimate for a steady-state system with constant arrival rate and average service time. Peak bursts, provider rate limits, queueing, retries, tokens-per-minute, and mixed model types can push actual demand much higher.

Keep in mind:

- Each model request has different input/output tokens; TPM cannot be derived from RPS alone.
- Tool execution has its own concurrency and quotas.
- On provider 429s, retries can enlarge the queue.
- If a task has a per-user/tenant budget, reservation must be atomic when multiple requests run concurrently.
- Tools with side effects need separate write-rate limits and idempotency mechanisms.

## 23. Testing Turn-Count Hypotheses

Unit/integration tests can use a fake `ChatModel` with a scripted list of responses. Do not use a real model as the sole oracle for turn counts because its output is probabilistic.

Matrix:

| Scenario | Expected model calls | What is verified |
|---|---:|---|
| No tools | 1 | Advisor does not make extra calls |
| One tool, result returned to model | 2 | One callback, one final response |
| Two tools in the same assistant response | 2 | Two callbacks, same batch |
| Two tools with dependency | 3 | Tool B is only called after A's result |
| Three sequential tools | 4 | Preserves history and tool call IDs |
| One return-direct tool | 1 | No final synthesis model call |
| Batch containing a non-return-direct tool | 2 or more | Does not skip final round when a tool needs synthesis |
| Tool returns error then model fixes arguments | 3 | No infinite loop |
| HTTP retry inside a tool | 2 | Remote attempts increase, but M does not |
| Tool Search before business tool | 3 or more | Discovery costs a model iteration |
| Streaming many chunks | Designed iteration count | Chunks are not counted as model calls |
| Confirmation pause | Per actual exchanges | Does not execute before approval |
| Error/limit early termination | May be lower than forecast | Task failure is reported properly |

### Example Test for Counter Advisor (Illustrative Skeleton)

~~~java
@Test
void oneAdvisorCallCountsOneIteration() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    ModelIterationCounterAdvisor advisor =
        new ModelIterationCounterAdvisor(registry);

    ChatClientRequest request = mock(ChatClientRequest.class);
    CallAdvisorChain chain = mock(CallAdvisorChain.class);
    ChatClientResponse response = mock(ChatClientResponse.class);

    when(chain.nextCall(request)).thenReturn(response);

    ChatClientResponse actual = advisor.adviseCall(
        request, chain
    );

    assertThat(actual).isSameAs(response);
    verify(chain).nextCall(request);

    double count = registry.get("assistant.model.iteration.started")
        .tag("mode", "call")
        .counter()
        .count();

    assertThat(count).isEqualTo(1.0);
}
~~~

This test verifies that **the observer records once when invoked once**; it does not prove that `ToolCallingAdvisor` invoked it N times for a tool flow. You need an integration test combining the advisor + fake model responses, then asserting that the model invocation count and counter match. For streaming, use `StepVerifier` to check subscription, complete/error/cancel, and resubscription.

### Checking the Formula with a Pure Java Example

~~~java
record PlanEstimate(
    int dependencyLayers,
    int toolCalls,
    boolean requiresFinalModelAnswer) {}

static int idealModelCalls(PlanEstimate plan) {
    if (plan.toolCalls() == 0) {
        return 1;
    }
    // Assume each layer is requested in a single model response.
    return plan.dependencyLayers()
        + (plan.requiresFinalModelAnswer() ? 1 : 0);
}
~~~

When `requiresFinalModelAnswer=false`, the result applies to the ideal `returnDirect` branch, not to every mid-loop error or stop. `dependencyLayers` must be properly analyzed by the application; the program cannot infer it simply by counting total registered tool callbacks.

## 24. When Call Counts Rise, What Should You Optimize First?

A diagnostic guide:

**Case 1: M rises because tools are too similar.** Review tool names, descriptions, schemas, and the tool set exposed for the request. Consider a per-workflow shortlist instead of sending the entire catalog.

**Case 2: M rises because each tool only returns part of the needed data.** Check whether a valid composite business tool can be built, or let the model batch independent tools. Do not merge actions with different permissions solely to save a round-trip.

**Case 3: M matches the dependency graph, yet latency is high.** Check whether tool batches can run in parallel and which backend is on the critical path; optimizing latency does not necessarily reduce model call counts.

**Case 4: Input tokens grow sharply across rounds.** Bound tool results, paginate, return lean DTOs, and manage chat history and catalog definitions. Do not look only at call counts.

**Case 5: Tools fail repeatedly.** Investigate timeouts, rate limits, JSON schemas, and input data. Set clear retry policies and round budgets.

**Case 6: M is low, but the task fails.** Do not treat this as optimal. Check whether the model skipped a required tool, lacked permissions, or hit overly tight limits.

### A Short Decision Table

| Observation | Likely cause | Intervention |
|---|---|---|
| Many tool calls, few model calls | Good model batching | Check runtime concurrency and quotas |
| Few tool calls, many model calls | Retries/validation/discovery/auxiliary models | Inspect per-iteration traces |
| M increases after schema changes | Wrong model selection or argument errors | Add tool-selection regression tests |
| M unchanged, tokens increase | History/tool result/schema bloat | Optimize payload/context |
| M unchanged, latency increases | Slow backend or provider | Critical-path tracing |
| M drops, task success drops | Overly aggressive tool/round caps | Relax policy in a controlled way |
| Cost rises while M stays flat | Pricing/model mix, cache, output, or external API | Per-provider/tool ledger |

## 25. Common Mistakes

| Mistake | Why it is wrong | Do this instead |
|---|---|---|
| `M = tool count + 1` in all cases | Multi-tool batches group multiple tools into one model response | `M = B + 1` in normal loops |
| Counting each streaming chunk as a model call | Chunks are merely parts of one invocation | Count at the model boundary/iteration |
| Treating one `ChatClient.call()` as one model call | The tool loop can iterate multiple times | Instrument inside `ToolCallingAdvisor` |
| Assuming tools in the same batch always run in parallel | Runtime may execute sequentially | Measure the actual critical path |
| Assuming tool retries always increase M | Internal REST retries may not call the model again | Separate model/tool/remote attempts |
| Reducing M via a composite tool accepting arbitrary URLs | Expands permissions and hinders auditing | Use business tools with validation/authz |
| Enabling `returnDirect` for unnormalized data | Leaks PII or returns wrong format | Only use direct return when safe and appropriate |
| Using tool-call limits as a hard cap on model calls | Model retries/discovery happen outside tool counts | Set separate iteration/deadline limits |
| Adding cumulative usage to per-call usage | Double-counts tokens | Maintain a ledger with clear levels and sources |
| Ignoring cached tokens/model pricing | Fewer M does not mean lower cost | Price by usage category |
| Optimizing only for model call count | Can degrade task success | Track outcome, latency, and cost together |
| Putting `turnId`/userId in Prometheus tags | High cardinality, data leakage | Correlate in access-controlled traces/ledgers |
| Auto-retrying write tools | Causes duplicate side effects | Use idempotency, confirmation, and retry policies |
| Computing p95 by summing per-layer p95s | Percentiles are not additive | Measure true end-to-end latency |

## 26. Pre-Production Checklist

- [ ] Clearly define business turn, ChatClient exchange, model iteration, tool call, and remote attempt.
- [ ] Draw the dependency graph of key workflows; know the tool layer count `D`.
- [ ] Use `M ≈ D + 1` only under the assumptions of a final model answer, proper batching, and no retries.
- [ ] Verify whether the model/provider can request multiple tool calls in a single response.
- [ ] Do not confuse single-response batching with parallel backend execution.
- [ ] Prepare best/typical/stress scenarios instead of a single rigid forecast number.
- [ ] Account for tool-search, validation, confirmation/resume, errors, and nested model calls.
- [ ] Configure timeouts, max model iterations, max tool calls, and token/USD budgets.
- [ ] Protect tools with side effects using authz, confirmation, and idempotency.
- [ ] Place per-model-call instrumentation at the right position in the advisor chain.
- [ ] Do not count streaming chunks as model calls.
- [ ] Do not double-count `ChatClient` cumulative usage with model usage events.
- [ ] Track M, T, batch count, tokens, latency, and outcome per workflow.
- [ ] Collect staging benchmark data for the actual model/version, prompt, catalog, and policies.
- [ ] Maintain regression tests for no-tool, batch, dependency, return-direct, retry, error, and stream cases.
- [ ] Prioritize task success on dashboards rather than aiming solely for "lowest model calls".
- [ ] Set alerts for abnormal loops, rising cost/task, token bloat, and task failures.

## References

- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallingAdvisor`, `ToolCallingManager`, multiple tool calls in one response, return-direct, and tool turn limits.
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): recursive loop, call/stream hooks, advisor ordering, and per-iteration observation.
- [Spring AI — Chat Response Metadata](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): `Usage` and cumulative token usage in multi-step tool loops.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `CallAdvisor`, `StreamAdvisor`, and advisor ordering.
- [Spring AI — Tool Search Tool](https://docs.spring.io/spring-ai/reference/api/tools/tool-search-tool.html): progressive disclosure can reduce input tokens at the cost of an extra discovery step.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): model/tool observations, metrics, and traces for measuring real cost and latency.
- [Micrometer — Documentation](https://docs.micrometer.io/): timers, counters, and metric distributions.

**Key takeaway:** do not infer model call count from the total number of tools. Determine **how many tool batches must return to the model**, especially across data dependency layers: in a normal loop with a final answer, `M = B + 1`. Forecast the best case from the dependency graph, then calibrate with traces and actual metrics. Ultimately, optimize **task completion rate, model call count, tokens, cost, latency, and execution safety** together rather than minimizing a single metric.
