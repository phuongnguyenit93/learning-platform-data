# Impact of Advisor Order and the Tool-Calling Loop

## 1. One user question can trigger multiple processing rounds

Suppose a user asks: "Where is order A123 in delivery?". A Spring AI application has advisors: memory to fetch conversation history, RAG to retrieve documents, `ToolCallingAdvisor` to execute the order-lookup tool, and an advisor to validate output structure.

The model may need to call a tool before answering:

1. The model receives the question and requests `lookupOrder("A123")`.
2. The application executes the tool and obtains the order result.
3. The tool result is sent back to the model.
4. The model generates the final answer.

This is still **one user ChatClient turn**, yet there can be two or more model calls. An advisor placed before the tool-calling loop may run only once; an advisor placed after the tool-calling loop may run again on every model round.

Advisor placement determines not only processing order, but also:

- Whether an advisor runs once or multiple times.
- Whether RAG retrieves documents again on each round or only once.
- Whether memory sees only the initial request or intermediate tool transcripts too.
- Whether timers, logs, metrics, and side effects record once or multiple times.
- How tokens, cost, and latency change.
- Which data is fed into each model call and whether evaluation verdicts retain accurate context.

This lesson belongs to the **ChatClient and Advisors** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module aims to evaluate Spring AI application quality using datasets, relevance, fact checking, and RAG/tool calling tests, while measuring metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

After this lesson, you will be able to explain advisor ordering, predict which advisors repeat in a tool loop, position RAG/memory properly, prevent duplicate side effects, test execution round counts, and link traces to answer quality.

## 2. The advisor chain operates like a stack

Each advisor has a name via **getName()** and an order via **getOrder()**. Spring AI sorts advisors by order:

- **Lower** order values run earlier on the request path.
- An advisor that runs earlier on the request processes the response last.
- **Higher** order values run later on the request path and process the response sooner.
- Advisors sharing the same order have no guaranteed relative ordering.

Example:

| Advisor | Order | Request direction | Response direction |
|---|---:|---:|---:|
| A — Session | -100 | 1 | 3 |
| B — RAG | 0 | 2 | 2 |
| C — Guardrail | 100 | 3 | 1 |
| ChatModel advisor | End of chain | Last | First |

Stack model:

\[
Request \rightarrow A \rightarrow B \rightarrow C \rightarrow Model
\]

\[
Response \leftarrow A \leftarrow B \leftarrow C \leftarrow Model
\]

An advisor can modify the request, invoke the next advisor, and then process the response when the chain returns. It can also short-circuit without calling the rest of the chain, or invoke the downstream chain multiple times.

### 2.1. Why does order affect behavior?

Suppose advisor A records the start timestamp, advisor B retrieves documents, and advisor C logs the response.

If A wraps outside B and C:

- A receives the original request.
- B and C execute inside A.
- When the model responds, C runs first, then B, and finally A.
- A's inclusive duration can span all of B, C, and the model.

If you reverse the order, A may receive a request already enriched by B or inspect the response before B. Changing order therefore changes **the data an advisor sees**, not merely the trace shape.

### 2.2. Spring Ordered constants

```java
Ordered.HIGHEST_PRECEDENCE == Integer.MIN_VALUE
Ordered.LOWEST_PRECEDENCE  == Integer.MAX_VALUE
```

Smaller numbers indicate higher precedence. Use these constants rather than hardcoding huge negative literals in your code.

If two advisors share the same order, never rely on an accidental order seen in one run. Whenever order has business significance, assign distinct values and write tests to assert it.

## 3. ToolCallingAdvisor is a recursive advisor

`ToolCallingAdvisor` orchestrates the tool-calling loop inside the advisor chain. A model can return a response containing tool calls. The advisor executes the tools, appends results to the next request, and re-invokes the portion of the chain after it. This continues until the model stops requesting tools or another termination condition applies.

Diagram:

```mermaid
flowchart TD
    U["One ChatClient request"] --> A["Advisor before tool loop"]
    A --> T["ToolCallingAdvisor"]
    T --> D["Downstream advisors"]
    D --> M["ChatModel"]
    M --> Q{"Response has tool calls?"}
    Q -->|"Yes"| X["Execute tool call(s)"]
    X --> H["Add tool results to conversation"]
    H --> D
    Q -->|"No"| R["Final response"]
    R --> A
    A --> U
```

Critically, when looping, `ToolCallingAdvisor` re-invokes **the chain after itself**, not advisors preceding it. The recursive mechanism uses a sub-chain copy, such as `CallAdvisorChain.copy(this)` on the call path.

Pseudocode illustrating the idea:

```text
response = downstreamChain(request)

while response has tool calls and execution is allowed:
    toolResults = execute(response.toolCalls)
    nextRequest = appendToolResults(request/history, toolResults)
    response = downstreamChain(nextRequest)

return response
```

This is pseudocode explaining the lifecycle, not verbatim implementation. The real API also manages tool execution, conversation history, metadata, and responses.

### 3.1. One model round does not equal one tool call

A single model response can contain multiple tool calls. For instance, the model may request looking up an order and checking shipment status in the same turn. The tool manager can execute multiple tool calls before sending results back to the model.

Distinguish carefully:

| Concept | Meaning |
|---|---|
| User turn | One user request turn |
| ChatClient invocation | One ChatClient execution for that turn |
| Model round | One downstream chain call to the model inside the orchestration loop |
| Tool call | One specific tool invocation |
| Tool execution batch | Group of tool calls handled from one response |
| Advisor invocation | One actual execution of an advisor |

Example:

```text
User turn: 1
ChatClient invocation: 1

Model round 1:
  ChatModel call #1
  Tool calls: lookupOrder, lookupShipment

Model round 2:
  ChatModel call #2
  Tool calls: none
  Final answer
```

Here there is one user turn, one `ChatClient` invocation, two model rounds, and two tool calls. An advisor inside the tool loop may run twice; an advisor outside the loop may run only once.

Never use these counts interchangeably on dashboards.

### 3.2. Return-direct can end the loop early

A tool can be configured to return its result directly to the caller (`returnDirect`) instead of feeding it back to the model to write a follow-up answer. When that happens, the tool loop can end immediately after tool execution.

If the model requests multiple tool calls in a single turn, `return-direct` behavior depends on the metadata of all tools in that turn. Check the exact rules in your version's docs; never assume a single tool marked `returnDirect` is enough to terminate the loop.

According to the documented behavior of `ToolCallingAdvisor`, when a response contains multiple tool calls, return-direct applies only if **all** tools in that turn are marked return-direct.

Therefore, never assume every tool call always leads to another model call. When inspecting traces, check tool configuration, responses, and actual termination conditions.

## 4. Advisors before vs. after the tool loop have different execution counts

`ToolCallingAdvisor` has a default order:

```java
ToolCallingAdvisor.DEFAULT_ORDER
    == Ordered.HIGHEST_PRECEDENCE + 300
```

This is the key reference point for determining whether an advisor sits outside or inside the tool loop.

- Advisors with order **lower** than `ToolCallingAdvisor.DEFAULT_ORDER` sit before the tool loop: they typically run once per `ChatClient` invocation.
- Advisors with order **higher** than `ToolCallingAdvisor.DEFAULT_ORDER` sit after the tool loop: they re-run each time the tool loop re-invokes the downstream chain.
- Advisors with the same order have no guaranteed relative position; never use the same value when a specific before/after relationship is required.

Example:

```text
Order lower than ToolCallingAdvisor
  SessionTurnAdvisor
  └─ ToolCallingAdvisor
       └─ RAGAdvisor
            └─ ChatModel

Order higher than ToolCallingAdvisor
```

In the second configuration, RAG sits inside the tool loop and can retrieve again on every model round.

### 4.1. Diagram of the two placements

```mermaid
flowchart TB
    subgraph OUT["RAG outside tool loop"]
      A1["RAG advisor — once"] --> T1["ToolCallingAdvisor"]
      T1 --> M1["Model round 1"]
      M1 --> X1["Tool execution"]
      X1 --> M2["Model round 2"]
    end

    subgraph IN["RAG inside tool loop"]
      T2["ToolCallingAdvisor"] --> A2["RAG advisor — round 1"]
      A2 --> N1["Model round 1"]
      N1 --> X2["Tool execution"]
      X2 --> A3["RAG advisor — round 2"]
      A3 --> N2["Model round 2"]
    end
```

Both configurations can be valid. Choose placement based on whether retrieval should run once or refresh on every round.

### 4.2. ToolCallingAdvisor is auto-registered

In the default `ChatClient` setup, `DefaultChatClient` automatically registers `ToolCallingAdvisor` if the chain has no tool advisor yet and auto-registration is not disabled. This allows other advisors to add tools during request processing while tool-loop execution remains managed.

Do not add a second `ToolCallingAdvisor` or another `ToolAdvisor` to the same chain unless intentionally replacing it. `DefaultChatClient` maintains an invariant of at most one tool advisor to prevent executing tools twice. To swap implementations, use the replacement/auto-configuration mechanism supported by your release.

You can adjust the tool loop's position via property:

```properties
spring.ai.chat.client.tool-calling.advisor-order=100
```

In this example, a RAG advisor with default order 0 will sit before the tool loop; advisors with order greater than 100 will sit inside the loop. If multiple advisors need specific ordering, give them distinct orders rather than leaving duplicates. This property only changes the tool advisor's position; it does not automatically reorder other advisors.

If you disable auto-registration with `spring.ai.chat.client.tool-calling.enabled=false`, tool definitions can still be sent to the model, but the application must manage tool-call execution and return tool results to the model itself. Disable it only when you have a user-controlled tool loop or an equivalent replacement.

## 5. Default RAG advisors normally sit inside the tool loop

In Spring AI 2.1.x, RAG advisors such as `QuestionAnswerAdvisor` and `RetrievalAugmentationAdvisor` have default order `0`. The default order of `ToolCallingAdvisor` is `HIGHEST_PRECEDENCE + 300`, a far smaller number than `0`.

Consequently, default RAG advisors typically sit **after `ToolCallingAdvisor`**, i.e., inside the tool loop.

When the model calls tools multiple times, RAG can run again on each model round:

```text
ChatClient
└─ ToolCallingAdvisor
   ├─ Round 1
   │  └─ RAG advisor → VectorStore → ChatModel
   │                    ↓ tool call
   └─ Round 2
      └─ RAG advisor → VectorStore → ChatModel
                       ↓ final answer
```

This is useful when each round needs fresh documents based on new information from tool results. However, it can also:

- Issue multiple vector queries for a single question.
- Increase latency and retrieval/reranking cost.
- Feed different contexts into different model rounds.
- Emit multiple `spring.ai.advisor` observations with the same name in one trace.
- Increase input tokens if each round injects documents into the prompt.

### 5.1. When you want retrieval once per ChatClient invocation

Place the RAG advisor **before** the tool loop by choosing an order smaller than `ToolCallingAdvisor.DEFAULT_ORDER`.

Example with `QuestionAnswerAdvisor`:

```java
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.VectorStore;

QuestionAnswerAdvisor ragOnce = QuestionAnswerAdvisor
    .builder(vectorStore)
    .order(ToolCallingAdvisor.DEFAULT_ORDER - 50)
    .build();
```

Then register it on `ChatClient`:

```java
ChatClient client = chatClientBuilder
    .defaultAdvisors(ragOnce)
    .build();
```

`chatClientBuilder` and `vectorStore` must be configured in the application. For other RAG advisors, check the builder API of your running version; never assume all builders share identical methods.

### 5.2. When you want retrieval again on every round

Set a higher order:

```java
QuestionAnswerAdvisor ragEachRound = QuestionAnswerAdvisor
    .builder(vectorStore)
    .order(ToolCallingAdvisor.DEFAULT_ORDER + 50)
    .build();
```

Then RAG executes inside the tool loop. This makes sense if tool results change the search query or the model needs new evidence after each step.

**Note:** simply placing RAG inside the loop does not guarantee queries use the tool result properly. Inspect which request the advisor receives on each round and how it constructs the search query. In later rounds, the last message may be a tool result; never assume the last message is always the user's original question.

### 5.3. Cost trade-offs when retrieval repeats

Suppose each vector query takes 120 ms and a user turn involves three model rounds:

| RAG placement | Hypothetical retrieval count | Sequential total vector-query time |
|---|---:|---:|
| Outside tool loop | 1 | 120 ms |
| Inside tool loop | 3 | 360 ms |

This calculation illustrates sequential retrieval. In real systems, caching, parallel queries, and other steps can change wall-clock duration.

Running RAG once saves queries, though context might be stale or irrelevant to new tool results. Running RAG every round is more adaptive, though more resource-intensive. Measure both retrieval metrics and factuality before deciding.

## 6. Memory outside vs. inside the tool loop

Memory advisors must also be positioned carefully.

### 6.1. Memory outside the tool loop

A memory advisor with order lower than `ToolCallingAdvisor.DEFAULT_ORDER` typically runs once at the start of the user turn and once when the final response returns.

Advantages:

- Saves one conversation turn at the user-turn boundary.
- Avoids writing history repeatedly for every model round.
- Fits well when the tool loop manages intermediate transcripts internally.

Limitations:

- An outer memory advisor may not see individual intermediate tool requests/responses.
- If the application must persist detailed tool transcripts, identify where `ToolCallingAdvisor` manages history and how to extract it.

In Spring AI 2.1, `MessageChatMemoryAdvisor` and the legacy `ChatMemory` API were marked deprecated in favor of session memory. For new projects, use the recommended memory API for your release and verify that advisor's order.

### 6.2. Memory inside the tool loop

A memory advisor with order higher than `ToolCallingAdvisor.DEFAULT_ORDER` can run on every round. This helps when the model needs to see prior tool calls and tool results across subsequent rounds.

However, avoid recording the same conversation turn twice. When using the auto-registered `ToolCallingAdvisor`, `DefaultChatClient` can detect a `MemoryAdvisor` inside the loop and adjust internal conversation history so two components do not manage history concurrently. If instantiating `ToolCallingAdvisor` manually, configure conversation history according to your version's Javadoc.

Example configuring a manual `ToolCallingAdvisor` so an in-loop memory advisor manages history:

```java
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;

ToolCallingAdvisor toolLoop = ToolCallingAdvisor.builder()
    .disableInternalConversationHistory()
    .advisorOrder(ToolCallingAdvisor.DEFAULT_ORDER)
    .build();
```

Verify `disableInternalConversationHistory()` on your exact version. When relying on the auto-registered advisor, never add a second tool advisor merely to change order; use the supported property or configuration mechanism.

### 6.3. Choosing memory placement by goal

| Requirement | Suggested placement |
|---|---|
| Record a single user turn | Outside tool loop |
| Inspect each tool request/result per model round | Inside tool loop |
| Avoid duplicate memory writes | Pick one history owner; never write identical data in two places |
| Retain tool transcript for next model round | Use tool loop history or in-loop memory per configuration |
| Evaluate traces per round | Store run/round identifiers and required messages |

Never hold request-specific state in fields of a singleton advisor. Use advisor context, message history, or an appropriately scoped session store.

## 7. Other recursive advisors can also repeat the chain

Tool calling is not the only recursive pattern. An advisor can call the downstream chain multiple times to:

- Retry on empty output.
- Validate structured output and ask the model to fix invalid schemas.
- Critique an answer and trigger regeneration.
- Retry with adjusted prompts or parameters.

`CallAdvisorChain.copy(this)` builds a sub-chain containing advisors positioned after the current recursive advisor. Streaming provides the corresponding `StreamAdvisorChain.copy(this)`.

Rules:

- Advisors before the recursive advisor run once for that invocation.
- Advisors after the recursive advisor can run again on every iteration.
- Nested recursive advisors can multiply downstream execution counts.
- Each round uses the request passed by the recursive advisor into the sub-chain; never assume downstream mutations from an earlier round automatically carry into the next round.

### 7.1. Two loops can multiply execution counts

Suppose a tool loop runs three model rounds and an inner structured-output advisor takes up to two attempts per round. An advisor placed after both can execute up to:

\[
3 \times 2 = 6 \text{ times}
\]

This is an **illustrative upper bound** when both loops hit their maximums. Actual runs may be fewer if some rounds finish early, make no tool calls, or produce valid output on the first try.

Never mistake advisor repetition count for the number of user requests.

### 7.2. Choosing placement with multiple recursive advisors

When combining multiple recursive advisors, sketch the order before writing code:

```text
ChatClient
└─ UserTurnAdvisor                 (once)
   └─ ToolCallingAdvisor           (tool rounds)
      └─ StructuredOutputAdvisor  (validation retries)
         └─ RAGAdvisor
            └─ ChatModel
```

In this diagram, RAG can re-run on every tool round and every validation retry. If a tool round triggers three validations, RAG can run three times within that round. If RAG is expensive, consider caching or moving its placement, while verifying the context seen in each round.

## 8. Side effects: the biggest risk when an advisor repeats

An advisor positioned after a recursive advisor can execute multiple times for a single user turn. If it sends emails, writes to a database, increments balances, dispatches notifications, or writes audit records without safeguards, the loop can cause duplicate side effects.

Unsafe example:

```java
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request,
        CallAdvisorChain chain) {

    notificationService.send("Processing request");
    return chain.nextCall(request);
}
```

If this advisor sits inside the tool loop, the notification can fire on every model round.

### 8.1. Put once-only operations outside the loop

If the goal is one notification per user turn, place the advisor before `ToolCallingAdvisor` or run it in the service layer before calling `ChatClient`.

If it must remain inside the loop, use an idempotency key per user turn and persist execution state somewhere that outlives a single invocation.

Design example:

```text
idempotencyKey = conversationId + userTurnId + actionType

if actionStore.markIfAbsent(idempotencyKey):
    sendNotification()
else:
    skipDuplicate()
```

This pseudocode illustrates the concept; `markIfAbsent` must be atomic to prevent two rounds or concurrent requests from triggering the side effect together.

### 8.2. Tools with side effects must have their own idempotency

Tools that create orders, update records, or process payments can be requested multiple times by the model. Never rely on "the model usually only calls it once".

Ensure you:

- Authenticate the user and authorize permissions on every tool invocation.
- Validate arguments before execution.
- Use idempotency keys or transaction guards for mutating operations.
- Record tool call IDs, user turn IDs, and execution outcomes.
- Distinguish technical retries from a fresh tool call requested by the model.
- Avoid blindly re-executing after a client timeout without checking whether the previous operation already completed.

Advisor order is not a security boundary. Putting an advisor outside the loop never replaces service/tool-layer authorization.

## 9. Advisors must be repeatable and safe across multiple runs

An advisor inside a recursive chain must be designed to execute multiple times with different requests.

Guidelines:

1. Never assume the last message is always a user message; on later rounds it may be a tool result.
2. Compute request mutations from the request received in the current round.
3. Never store per-request state in fields of a singleton advisor.
4. Use context or conversation data to pass appropriately scoped state.
5. Operations permitted only once must be idempotent or placed outside the loop.
6. Never use static counters to drive business logic across concurrent requests.
7. If an advisor needs original request info, store the user turn or correlation ID explicitly rather than inferring it from the last message.

### 9.1. Example advisor that only counts invocations

A counter can help inspect how many times an advisor re-runs:

```java
import java.util.concurrent.atomic.LongAdder;

import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class InvocationCountingAdvisor implements CallAdvisor {

    private final LongAdder invocations = new LongAdder();
    private final int order;

    public InvocationCountingAdvisor(int order) {
        this.order = order;
    }

    @Override
    public String getName() {
        return "InvocationCountingAdvisor";
    }

    @Override
    public int getOrder() {
        return order;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        invocations.increment();
        return chain.nextCall(request);
    }

    public long totalInvocations() {
        return invocations.sum();
    }
}
```

This is an **aggregate counter for illustration**, not a production way to count user turns. `LongAdder` is thread-safe, yet its value totals all advisor invocations on the instance without separating requests. To count per user turn, attach correlation IDs to traces or log per-run events in the orchestration layer.

Example registering the advisors:

```java
var outsideCounter = new InvocationCountingAdvisor(
    ToolCallingAdvisor.DEFAULT_ORDER - 100
);

var insideCounter = new InvocationCountingAdvisor(
    ToolCallingAdvisor.DEFAULT_ORDER + 100
);
```

In an integration test with a mock model executing two tool rounds, the outside-loop counter is expected to increment by one; the inside-loop counter increments by the actual number of downstream model rounds. You cannot verify loop iteration counts with a unit test that invokes the advisor only once.

## 10. Observing advisor order and tool loops with traces

Spring AI emits observations for:

| Observation | Role |
|---|---|
| `spring.ai.chat.client` | One `ChatClient` invocation |
| `spring.ai.advisor` | One advisor invocation |
| `gen_ai.client.operation` | One model operation |
| `spring.ai.tool` | Tool execution |
| `db.vector.client.operation` | Vector store operation |
| `gen_ai.client.token.usage` | Token usage when reported by provider |

When an advisor sits inside the tool loop, multiple spans with the same advisor name may appear in one `ChatClient` trace. That is not necessarily duplicate instrumentation; it can reflect repeated invocations along the recursive chain.

### 10.1. Counting the right units

A dashboard should distinguish:

| Application-defined metric | Unit counted |
|---|---|
| `app.ai.user.turns` | User turns |
| `app.ai.chatclient.invocations` | ChatClient invocations |
| `app.ai.model.rounds` | Model rounds |
| `app.ai.tool.executions` | Tool executions |
| `app.ai.advisor.invocations` | Advisor invocations |
| `app.ai.rag.retrievals` | Retrieval executions |
| `app.ai.evaluation.cases` | Evaluation dataset cases |

These `app.ai.*` names are custom metrics, not Spring AI defaults. Never use `spring.ai.advisor` observation counts as the number of user questions.

### 10.2. Using traces to pinpoint which advisor repeated

Hypothetical trace:

```text
ChatClient invocation #1
└─ UserTurnAdvisor                    (1)
   └─ ToolCallingAdvisor
      ├─ RAGAdvisor                    (1)
      │  └─ ChatModel operation #1
      ├─ Tool lookupOrder              (1)
      ├─ RAGAdvisor                    (2)
      │  └─ ChatModel operation #2
      └─ Final response
```

Inspect:

- Is the parent span of each RAG observation the same `ToolCallingAdvisor`?
- Which round does each model operation belong to?
- Which two model calls does the tool span sit between?
- Is another validation/retry advisor introducing extra rounds?
- Did a cache short-circuit or `return-direct` terminate the loop early?

Identical advisor names alone do not prove two spans belong to the same run; verify parent/child links, start/end timestamps, and correlation IDs.

### 10.3. Do not sum durations of nested spans

An advisor span can include the durations of inner models and tools. Never sum:

```text
ToolCallingAdvisor duration
+ RAGAdvisor duration
+ ChatModel duration
+ Tool duration
```

and call the result request latency. These intervals can overlap via nesting. Inspect the waterfall/critical path and distinguish inclusive duration from self time.

## 11. Impact on latency, tokens, and cost

A multi-step tool loop increases the number of model calls. If a RAG advisor sits inside the loop, each model round can trigger an extra retrieval.

Suppose:

| Component | Per call | Count | Total |
|---|---:|---:|---:|
| ChatModel | 700 ms | 3 | 2,100 ms model elapsed if sequential |
| VectorStore | 100 ms | 3 | 300 ms query elapsed if sequential |
| Tool | 250 ms | 2 | 500 ms tool elapsed if sequential |

If these steps are strictly sequential, path duration approaches the sum of intervals plus other overhead. If any branches run in parallel, you cannot sum them like this table; inspect the trace timeline.

Token usage can also rise because:

- Each model round re-sends conversation/tool transcripts.
- Memory advisors prepend history.
- RAG injects context into every prompt.
- The model invokes tools multiple times before generating the final answer.
- Structured-output advisors request regeneration.

**One user turn can consume multiple model operations and multiple retrievals.** To estimate cost, sum token usage per model operation by input/output type and corresponding model; never use only the last model call's token usage.

### 11.1. Cumulative token usage

Some tool-calling paths aggregate usage across model rounds so the final `ChatResponse` reflects cumulative usage. When building reports, verify the semantics of your version and provider:

- If the final response already holds cumulative usage, do not add each round's usage on top again.
- If the provider reports usage per operation only, aggregate operations sharing the same run ID.
- Never sum `input + output + total` when `total` already includes input and output.
- Flag missing usage when a stream is cancelled or the provider omits token data.

### 11.2. Trade-off: retrieval once vs. every round?

| Criterion | RAG outside loop | RAG inside loop |
|---|---|---|
| Retrieval count | Usually once | Potentially once per model round |
| Context freshness | Context anchored to initial turn | Can fetch data matching new tool results |
| Retrieval latency/cost | Lower with multi-round loops | Scales up with round count |
| Adaptability | Limited if tool results shift the question | More flexible |
| Stale context risk | Higher if underlying state changes | Potentially lower if query updates |
| Best fit | Static context, general policies | State- or round-dependent retrieval |

No single placement is optimal for every system. Decide based on per-round data needs, retrieval quality, and latency/cost budgets.

## 12. Streaming and the tool-calling loop

`ToolCallingAdvisor` supports both call and stream. For streaming, keep in mind:

- A model may emit tool-call arguments across multiple chunks.
- A single chunk contains partial arguments; never execute a tool before arguments are complete and validated.
- Tool execution and model re-entry can create multiple processing phases within one publisher.
- `ToolCallingAdvisor` handles tool-call responses inside the loop. Some streaming paths may emit argument deltas to subscribers; those are partial fragments, not complete tool invocations.
- A `StreamAdvisor` placed inside the tool loop can observe each iteration, including intermediate responses; the publisher returned to the caller may filter out certain tool-call chunks. Verify exact behavior for your provider and version.
- Subscribers can cancel before the tool loop completes.

Never equate a chunk with a complete tool call. A tool call requires an ID, name, and reassembled/validated arguments matching the contract before execution.

### 12.1. When does the UI receive intermediate tool progress?

If you want the UI to show progress like "looking up order", use an advisor or event stream tailored to emit controlled status updates. Never assume `stream().content()` always emits raw tool calls, arguments, or tool results identically across all providers.

On cancellation, a tool with side effects may already have started. Cancelling a client stream does not automatically roll back business operations. Tools must implement their own transactions, idempotency, and status tracking.

## 13. Loop limits and safety during tool execution

A model can keep requesting tools if results are insufficient or prompts are ambiguous. Loops must never be assumed to run unboundedly without consuming resources.

Essential safeguards:

1. Overall timeout for the `ChatClient` invocation.
2. Limit on model/tool rounds at the orchestration layer matching your API and version.
3. Limits on tool call counts and per-tool execution timeouts.
4. Argument, schema, permission, and tenant/user-scope validation.
5. Tool error classification so the model does not endlessly retry a futile action.
6. Idempotency for tools with side effects.
7. Per-run tracking of tokens, cost, and round counts.
8. Terminating the loop once the response has no more tool calls or a stop condition is met.

`ToolCallingAdvisor` uses `ToolExecutionEligibilityChecker` to decide whether a response should re-enter the tool loop; by default this typically checks `chatResponse.hasToolCalls()`. If you customize the checker for a provider/app, ensure it neither skips valid tool calls nor loops after completion.

Never assume every Spring AI release exposes an identical `maxIterations` property. If you need an explicit loop cap, check your release's builder API or wrap orchestration with a concrete budget guard.

### 13.1. Tool authorization must still be enforced server-side

Never rely on prompts or advisor order to decide what the model is allowed to do. Every tool call must verify:

- Does the current user have permission on that resource?
- Do IDs/tenants in the arguments belong to the user's scope?
- Is the action allowed in the current state?
- Is explicit confirmation required before performing a side effect?
- If the request repeats, is there an idempotency key preventing duplicate writes?

Model output is untrusted input; validate and authorize in the service/tool layer.

## 14. Testing advisor order and execution counts

To test placement properly, do not merely assert that `ChatClient` returns an answer. Verify:

1. Advisor order relative to `ToolCallingAdvisor.DEFAULT_ORDER`.
2. A custom advisor before the loop runs once.
3. An advisor after the loop re-runs on each downstream model round.
4. RAG retrieval count matches the one-shot or per-round goal.
5. Tool arguments and tool results are accurate.
6. Side effects are never duplicated unexpectedly.
7. Stream complete/error/cancel outcomes are classified separately.

### 14.1. Unit test for order relationships

Example with `QuestionAnswerAdvisor`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.VectorStore;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;

class AdvisorOrderTest {

    @Test
    void ragCanBePlacedOutsideToolLoop() {
        VectorStore vectorStore = mock(VectorStore.class);

        var rag = QuestionAnswerAdvisor.builder(vectorStore)
            .order(ToolCallingAdvisor.DEFAULT_ORDER - 50)
            .build();

        assertTrue(
            rag.getOrder() < ToolCallingAdvisor.DEFAULT_ORDER
        );
    }

    @Test
    void ragCanBePlacedInsideToolLoop() {
        VectorStore vectorStore = mock(VectorStore.class);

        var rag = QuestionAnswerAdvisor.builder(vectorStore)
            .order(ToolCallingAdvisor.DEFAULT_ORDER + 50)
            .build();

        assertTrue(
            rag.getOrder() > ToolCallingAdvisor.DEFAULT_ORDER
        );
    }
}
```

This test verifies that order is configured properly. It **does not execute the tool loop**, so it does not prove how many times the advisor actually runs.

### 14.2. Integration test with a scripted mock model

To verify execution counts, build a test fixture with a scripted `ChatModel` returning a deterministic response sequence:

```text
Response 1: tool call lookupOrder("A123")
Tool result: status = SHIPPED

Response 2: final answer "The order has been shipped."
```

Register a counting advisor before and after `ToolCallingAdvisor`. Run a `ChatClient` request with a fake tool callback, then assert:

```text
outsideAdvisorCount == 1
insideAdvisorCount  == numberOfDownstreamModelRounds
toolExecutionCount  == expectedToolCalls
```

This is a **test scenario**, not a complete JUnit class, because mocking `ChatModel`/`ToolCallingManager` depends on provider and version APIs. Use deterministic tool callbacks so tests never call real services.

### 14.3. Testing side effects

Create a fake notification service or repository and count invocations:

- Outside-loop advisor: one notification per user turn.
- Inside-loop advisor: if intentionally recording every round, count must match rounds.
- If a side effect is permitted only once despite being inside the loop, verify the idempotency key blocks duplicates.
- When a tool retries after timeout, verify two transactions are not created.

Tests should assert both call counts and the actual persisted data.

## 15. Observing each round and linking to datasets

In the **SPRING_AI_EVALUATION_OBSERVABILITY** module, counting rounds is needed not just to explain latency, but also to explain why an answer changed.

An application-designed run record might include:

```json
{
  "runId": "run-order-001",
  "caseId": "order-status-012",
  "userTurn": 1,
  "advisorConfigVersion": "advisor-v3",
  "toolLoopRound": 2,
  "modelCallIndex": 2,
  "advisor": "QuestionAnswerAdvisor",
  "retrievalDocumentIds": ["shipping-policy-v4"],
  "toolNames": ["lookupOrder"],
  "toolCallCount": 1,
  "promptVersion": "p12",
  "generationModel": "model-a",
  "judgeModel": "judge-b",
  "rubricVersion": "fact-v2",
  "evaluationStatus": "EVALUATED_PASS"
}
```

This is an application-defined schema, not default Spring AI output. Do not turn `runId`, `caseId`, questions, or document IDs into metric labels if they cause high cardinality or expose data.

### 15.1. Evaluating RAG against per-round context

If a RAG advisor runs multiple times, one user turn can have multiple context snapshots. To evaluate factuality:

- Save the context actually supplied to each model round.
- Save document IDs/versions and document ordering.
- Identify which contexts and tool results the final answer relies on.
- Pass the right final context or valid evidence set to the evaluator.
- To evaluate retrieval per round, use dedicated criteria and gold documents for each query.

Never use round 1's documents to grade a round 2 answer if round 2 retrieved different sources. Likewise, never treat a passing final answer as proof that tool arguments were right; tool selection and arguments require separate evaluators or assertions.

### 15.2. Comparing advisor order across versions

| Metric | Before | After |
|---|---|---|
| ChatClient invocations | Per user turn | Per user turn |
| RAG advisor invocations | Usually 1/turn | Potentially multiple/turn |
| Vector queries | Usually 1/turn | Potentially multiple/turn |
| Model operations | 1 or more | Potentially more |
| Tool executions | Per tool call | Per tool call |
| Factuality/relevance | Dataset result | Dataset result |
| Latency/tokens/cost | Per run | Per run |

Keep dataset, model, prompt, index, judge, and rubric constant whenever possible. Changing multiple variables simultaneously prevents attributing effects to advisor order.

## 16. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming every advisor runs once | Misses recursive downstream calls | Compare order against recursive advisors |
| Assuming larger order numbers run earlier | Reverses the chain unintentionally | Lower numbers run earlier on requests |
| Setting RAG order to 0 thinking it is outside tool loop | Retrieval can repeat every round | Compare against `ToolCallingAdvisor.DEFAULT_ORDER` |
| Treating every tool call as one model round | Miscounts when one response has multiple tools | Count tool calls and model rounds separately |
| Counting advisor spans as user turns | Wrong units on dashboards | Attach run/turn IDs in traces/reports |
| Sending notifications inside an in-loop advisor | Sends duplicate notifications | Move outside loop or use idempotency |
| Updating DB from a repeating advisor without guards | Duplicate side effects | Use idempotency/transaction guards |
| Treating the last request message as original user query | Later rounds may carry tool results | Store original user turn/query separately |
| Assuming downstream mutations carry into next round | Recursive advisors may construct fresh requests | Inspect requests/history passed per round |
| Writing memory both inside and outside the loop | Duplicates conversation history | Pick a single history owner |
| Leaving tool loops unbounded | Inflates latency, tokens, and cost | Enforce timeouts, eligibility, and round budgets |
| Assuming `returnDirect` always calls model again | Loop may end right after the tool | Verify tool configuration |
| Scoring final answer while ignoring tool arguments | Misses wrong tool invocations | Assert expected vs. actual tool calls |
| Comparing metrics after changing both judge and advisor order | Cannot isolate regression source | Pin versions or split experiments |

## 17. Practice exercises

### Exercise 1 — Identifying RAG placement

`ToolCallingAdvisor.DEFAULT_ORDER` is `HIGHEST_PRECEDENCE + 300`. A RAG advisor has order `0`. Is it inside or outside the tool loop?

**Answer:** `0` is greater than `Integer.MIN_VALUE + 300`, so RAG sits after `ToolCallingAdvisor` and executes inside the loop under default configuration.

### Exercise 2 — Moving RAG to run once

How should you set order so RAG retrieves once per `ChatClient` invocation?

**Answer:** Choose an order smaller than `ToolCallingAdvisor.DEFAULT_ORDER`, such as `DEFAULT_ORDER - 50`, then verify against your builder API and real traces.

### Exercise 3 — Counting model rounds

A model invokes two tools in one response, the tool manager executes both, and then the model produces the final answer. How many tool calls and model rounds occurred?

**Answer:** Two tool calls and two model rounds (the initial turn requesting tools and the subsequent turn producing the final answer), with one tool-execution batch if both were processed together.

### Exercise 4 — User-turn counter advisor increments three times

A counter advisor has an order higher than `ToolCallingAdvisor`. One user request triggers three model rounds. Why did the counter increment three times?

**Answer:** The advisor sits in the downstream recursive chain, so it runs on every model round. Place the counter before `ToolCallingAdvisor` if the goal is counting once per user turn.

### Exercise 5 — Duplicate memory writes

A memory advisor sits inside the loop while `ToolCallingAdvisor` also retains conversation history. What should you check?

**Answer:** Prevent two components from managing/writing the same tool transcript. Check in-loop `MemoryAdvisor` detection and `ToolCallingAdvisor` history options for your actual version.

### Exercise 6 — Tool timeout after creating a transaction

The client times out, and then the model requests the tool again. How do you avoid creating the transaction twice?

**Answer:** Use an idempotency key and check transaction status before creating a new one; never treat a timeout as proof the earlier operation did not run.

### Exercise 7 — Faster RAG but lower factuality

Moving RAG outside the tool loop reduced queries and improved latency, yet answers now use new tool results without matching context. What should you do?

**Answer:** Inspect what context is maintained across rounds. If answers depend on new tool results, you may need in-loop retrieval or a conditional retrieval step after tool execution. Re-measure factuality and cost.

### Exercise 8 — Two recursive advisors

A tool loop triggers three model rounds; an inner structured-output advisor needs up to two attempts per round. At most how many times can an advisor after both run?

**Answer:** Up to six times if all three rounds require two attempts; actual execution count depends on stop conditions.

## 18. Checklist before changing advisor order

- [ ] Verified `ToolCallingAdvisor.DEFAULT_ORDER` in your exact dependency version?
- [ ] Compared explicit `getOrder()` values rather than relying on registration order?
- [ ] Decided whether each advisor should run once or every round?
- [ ] Distinguished user turn, `ChatClient` invocation, model round, tool call, and advisor invocation?
- [ ] Checked whether RAG needs to re-retrieve based on new tool results?
- [ ] Checked whether memory overlaps with `ToolCallingAdvisor` history management?
- [ ] Audited custom advisors for side effects or unsafe singleton state when re-run?
- [ ] Enforced argument validation, authorization, and idempotency in tools?
- [ ] Configured timeouts, round budgets, and loop termination conditions?
- [ ] Tested both `call` and `stream` on deterministic model/tool fixtures?
- [ ] Confirmed traces clearly show each round and repeated spans?
- [ ] Measured retrieval count, model operations, tool executions, tokens, and cost?
- [ ] Evaluated relevance/factuality/tool correctness on the same dataset?
- [ ] Pinned prompt/model/index/judge/rubric versions during comparisons?

## 19. References

1. [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): advisor chain, `getOrder()`, request/response ordering, and built-in advisors.
2. [Spring AI — Recursive Advisors](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html): `CallAdvisorChain.copy(this)`, sub-chains, and rules for advisors before/after recursive advisors.
3. [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): default order, builder, tool loop, return-direct, and conversation history.
4. [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): how tool calls and tool results flow through conversations.
5. [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): auto-registration of `ToolCallingAdvisor` and order configuration.
6. [Spring AI — RAG](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `QuestionAnswerAdvisor`, `RetrievalAugmentationAdvisor`, and ordering relative to the tool loop.
7. [Spring AI — Advisors and Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/chatclient/advisors.html): memory placement inside/outside the tool loop; cross-check snapshot docs against your stable release.

*Order values, round counts, and cost examples in this lesson explain underlying principles. Builder APIs, auto-registration, memory behavior, and tool execution can vary across Spring AI versions. Before deploying, check your dependency's Javadoc/release notes, run integration tests with tool fixtures, and inspect per-round traces.*
