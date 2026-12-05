# Recognizing Multiple Model Turns in One ChatClient Request

## 1. One ChatClient call does not mean only one model call

A customer support assistant receives the question: "Where is order A123 and what return policy applies?". To answer, the model may have to:

1. Read the question and request an order status lookup.
2. Wait for the tool to return shipment status.
3. Receive the tool result and request a return policy lookup.
4. Receive the second result and generate the final answer.

On the application side, the user invokes only a single call:

~~~java
String answer = chatClient.prompt()
    .user("Where is order A123 and what return policy applies?")
    .tools(orderTools, policyTools)
    .call()
    .content();
~~~

Yet behind the scenes, the model may have been called three times. One `ChatClient` invocation can encompass multiple model operations, multiple tool executions, and multiple advisor runs.

This is why when reading traces or dashboards, you cannot treat the number of `ChatClient` calls as the number of model calls. Nor can you treat the number of tool calls as the number of model rounds: a single model response can request multiple tools within the same round.

This lesson belongs to the **ChatClient and Advisors** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module focuses on evaluating Spring AI application quality using datasets, relevance, fact checking, and RAG/tool calling tests, while measuring metrics, traces, cost, and latency to detect regressions across prompt, model, and pipeline versions.

After this lesson, you will be able to:

- Distinguish `ChatClient` invocation, model operation, model round, tool call, and advisor invocation.
- Explain why `ToolCallingAdvisor` generates multiple model calls within a single `ChatClient` call.
- Recognize other loops such as structured-output validation and retry advisors.
- Read traces and accurately count each operation.
- Observe every iteration in the advisor chain across both `call` and `stream`.
- Understand how loops impact tokens, latency, cost, and quality.
- Design evaluation records to compare multiple rounds under the same case.

## 2. Five concepts to distinguish

| Concept | Definition | Example |
|---|---|---|
| User turn | One request turn submitted by a user | "Look up order A123" |
| ChatClient invocation | One execution of a `ChatClient` terminal operation like `call()` or `stream()` | One call to the `ChatClient` service |
| Model operation | One call to `ChatModel.call()` or `ChatModel.stream()` | One request sent to the model |
| Model round | One iteration of the orchestration loop, usually containing one model operation and possibly tool executions | Model requests `lookupOrder` |
| Tool call | One specific tool execution requested inside a model response | `lookupOrder("A123")` |

In addition, there are:

- **Tool execution**: the application running a tool call via `ToolCallback`.
- **Advisor invocation**: one actual execution of an advisor in the chain.
- **Evaluation run**: an application-defined dataset run or experiment.
- **HTTP request**: a web-layer request; it may trigger one or more `ChatClient` invocations.

These concepts often have one-to-many relationships. For instance, one HTTP request can trigger two `ChatClient` invocations; one `ChatClient` invocation can trigger four model operations; one model operation can request three tool calls.

## 3. Visualizing a ChatClient invocation with three model rounds

Suppose a request requires two sequential tool phases:

~~~text
One HTTP request
└─ One ChatClient invocation
   └─ ToolCallingAdvisor
      ├─ Model round 1
      │  └─ ChatModel operation #1
      │     ├─ tool call: lookupOrder(A123)
      │     └─ tool call: getShipment(A123)
      │
      ├─ Tool execution batch
      │  ├─ lookupOrder
      │  └─ getShipment
      │
      ├─ Model round 2
      │  └─ ChatModel operation #2
      │     └─ tool call: getReturnPolicy(category)
      │
      ├─ Tool execution
      │  └─ getReturnPolicy
      │
      └─ Model round 3
         └─ ChatModel operation #3
            └─ final answer
~~~

In this example:

| Metric | Count |
|---|---:|
| HTTP requests | 1 |
| ChatClient invocations | 1 |
| Model rounds | 3 |
| ChatModel operations | 3 |
| Tool calls | 3 |
| Tool executions | 3 |
| Final answer | 1 |

Model round 1 requested two tool calls, yet it is still **one model operation**. After the tools finish executing and results return to the model, model round 2 begins.

If two tool calls in the same batch execute in parallel, wait time does not necessarily equal the sum of both tool durations. The execution count is still two, while wall-clock latency must be read from the timeline.

## 4. How does ToolCallingAdvisor create a model loop?

In Spring AI 2.x, `ChatClient` uses `ToolCallingAdvisor` to manage the tool-execution lifecycle inside the advisor chain. `DefaultChatClient` auto-registers this advisor when a request provides tools, unless auto-registration is disabled or replaced with a custom `ToolAdvisor`.

Execution flow:

~~~mermaid
flowchart TD
    A["ChatClient invocation"] --> B["ToolCallingAdvisor"]
    B --> C["Send request to ChatModel"]
    C --> D{"Model response has tool calls?"}
    D -->|"No"| E["Return final response"]
    D -->|"Yes"| F["ToolCallingManager executes tools"]
    F --> G["Append tool results to conversation history"]
    G --> H["Re-invoke downstream advisor chain"]
    H --> C
    E --> I["ChatClient returns result"]
~~~

Each trip back to `ChatModel` is a new model operation. The loop continues until `ToolExecutionEligibilityChecker` determines the response no longer needs tool execution.

Pseudocode illustrating the idea:

~~~text
response = downstreamChain(request)

while response has tool calls
      and eligibilityChecker allows continuing:

    toolResults = executeToolCalls(response.toolCalls)
    nextRequest = appendToolResults(conversationHistory, toolResults)
    response = downstreamChain(nextRequest)

return response
~~~

This is a conceptual model, not the complete implementation. `ToolCallingAdvisor` also handles metadata, conversation history, tool errors, return-direct, and special stop conditions.

### 4.1. Each iteration has one model call

In the standard loop, each iteration sends one request to `ChatModel` and receives one response. The response can:

- Contain no tool calls: the loop terminates with the model's answer.
- Contain one tool call: the app executes one tool and loops again.
- Contain multiple tool calls: the app executes the requested tools and loops again with their results.
- Stop via return-direct or a custom eligibility condition.

Therefore:

~~~text
model rounds = number of times the orchestration loop calls ChatModel
tool calls   = total tool invocations requested by the model
tool batches = number of responses with tool calls processed
~~~

Never equate these three quantities.

### 4.2. ToolCallingAdvisor is a recursive advisor

`ToolCallingAdvisor` does not re-run the entire advisor chain from the beginning. It builds a sub-chain consisting solely of advisors positioned **after itself** via a mechanism like `CallAdvisorChain.copy(this)`. Consequently:

- Advisors placed before `ToolCallingAdvisor` do not re-run on every tool iteration.
- Advisors placed after `ToolCallingAdvisor` can re-run on every iteration.
- Additional downstream recursive advisors can introduce even more model calls.
- Each iteration sees a request updated with tool messages from previous rounds.

This explains why a single `ChatClient` invocation can emit multiple advisor observations bearing the same name.

## 5. One model response can contain multiple tool calls

For example, the model returns two tool calls at once:

~~~json
{
  "tool_calls": [
    {
      "id": "call-01",
      "name": "lookupOrder",
      "arguments": {"orderId": "A123"}
    },
    {
      "id": "call-02",
      "name": "getShipment",
      "arguments": {"orderId": "A123"}
    }
  ]
}
~~~

The application executes both via `ToolCallingManager` and feeds their results back to the model in conversation history.

In this scenario:

- One `ChatModel` operation produced the response.
- One model round completed.
- There are two tool calls.
- There may be two tool executions.
- If the model needs to read those results and answer, another model operation occurs on the next iteration.

Never count two tool calls as two model rounds. One round can contain zero, one, or many tool calls.

### 5.1. Tool execution batch differs from tool call count

A batch is the group of tool calls originating from one model response. Depending on the implementation, tools may execute sequentially or in parallel. Record them separately:

| Field | Example |
|---|---|
| `modelRound` | 1 |
| `toolBatchIndex` | 1 |
| `toolCallCount` | 2 |
| `toolExecutionCount` | 2 |
| next `modelCallIndex` | 2 |

Applications can store these indicators in evaluation records. Spring AI does not automatically export all of these fields as metrics.

## 6. A ChatClient request can loop for multiple reasons

Tool calling is the most obvious case, yet not the only cause of multiple model operations.

| Cause | Loop condition | Example |
|---|---|---|
| `ToolCallingAdvisor` | Model requests tools | Order lookup, CRM data fetch |
| Structured-output validation | Output fails schema validation | Generate JSON then fix invalid fields |
| Retry advisor | Transient error or unmet output condition | Retry with adjusted prompt/options |
| Evaluation-and-revision advisor | Judge scores answer below threshold | Regenerate answer |
| Custom recursive advisor | Business condition incomplete | Call model until sufficient data is gathered |
| Application-level loop | Service invokes `ChatClient` multiple times | Loop managed by application code |

Distinguish a **recursive advisor loop inside `ChatClient`** from an **application loop outside `ChatClient`**:

- Recursive loop: typically one `ChatClient` invocation wrapping multiple model operations.
- Application loop: each `ChatClient` terminal call is a separate invocation, usually emitting its own `ChatClient` observation.

One HTTP request can involve both loop types.

## 7. Identifying loops with observations and traces

Spring AI provides observations at multiple boundaries:

| Observation | Reflects |
|---|---|
| `spring.ai.chat.client` | One `ChatClient` call/stream invocation |
| `spring.ai.advisor` | One advisor execution |
| `gen_ai.client.operation` | One `ChatModel` call/stream operation |
| `spring.ai.tool` | One tool execution |
| `db.vector.client.operation` | One `VectorStore` operation if instrumented |
| `gen_ai.client.token.usage` | Token usage reported by model/provider |

A logical trace might look like:

~~~text
spring.ai.chat.client                         (1 invocation)
└─ ToolCallingAdvisor
   ├─ gen_ai.client.operation                 (model round 1)
   ├─ spring.ai.tool: lookupOrder             (tool call 1)
   ├─ spring.ai.tool: getShipment             (tool call 2)
   ├─ gen_ai.client.operation                 (model round 2)
   ├─ spring.ai.tool: getReturnPolicy         (tool call 3)
   └─ gen_ai.client.operation                 (model round 3)
~~~

Exact parent–child nesting can vary by provider, reactive context, and tracing bridge. Rely on observation names, trace IDs, span IDs, and actual timelines; never assume every backend draws the exact same tree.

### 7.1. Counting model rounds from ChatModel observations

When one `ChatClient` invocation contains multiple `gen_ai.client.operation` spans, it signals multiple model operations.

An analysis workflow:

1. Find the `ChatClient` span by trace ID.
2. Locate all `ChatModel` observations associated with that invocation.
3. Sort by start time or parent–child hierarchy.
4. Match tool spans sitting between model operations.
5. Determine whether the final operation produced the final response or another loop round.
6. Cross-check advisor spans to identify which recursive advisor drove the loops.

If spans are dropped by sampling or lost trace context, trace counts can be incomplete. When exact counts are needed, use metrics/counters at the model boundary or event instrumentation rather than relying solely on sampled traces.

### 7.2. Distinguishing ChatClient duration from total model duration

`ChatClient` observations measure overall invocation duration. Model observations measure individual model calls. Tool observations measure tool executions.

If steps are sequential, `ChatClient` duration generally encompasses model calls, tool executions, advisor work, and other overhead. If work runs in parallel, the sum of child durations can exceed wall-clock duration.

Never sum inclusive durations of `ChatClient`, advisors, and models as total latency. Read the waterfall and critical path.

## 8. Computing mean model operations per ChatClient invocation

A helpful metric ratio is:

\[
\text{Mean model operations per invocation}
=
\frac{\text{Total model operations}}
{\text{Total ChatClient invocations}}
\]

Example over a five-minute window:

| Metric | Count |
|---|---:|
| ChatClient invocations | 1,000 |
| ChatModel operations | 1,850 |
| Tool executions | 1,120 |

Then:

\[
1850 / 1000 = 1.85
\]

On average, each `ChatClient` invocation triggered 1.85 model operations.

This is an aggregate ratio and does not show how many rounds individual requests took. Some requests had one operation, while others had five. To inspect the per-request distribution, use correlation/run IDs in traces or an application event store.

### 8.1. Using finite-cardinality metrics

You can maintain application-managed counters:

~~~text
app.ai.chatclient.invocations
app.ai.model.operations
app.ai.tool.executions
app.ai.model.rounds
~~~

Use only finite tags such as model family, mode (call/stream), outcome, or tool names from a controlled catalog. Never use conversation ID, trace ID, request ID, or case ID as metric labels.

These metric names are custom examples, not default Spring AI series names.

### 8.2. Never rely on sampled traces for exact counts

Tracing sampling may retain only a fraction of requests. Dividing model spans from a trace store by `ChatClient` spans can yield skewed ratios if sampling or retention applies unevenly.

For operational ratios:

- Use Micrometer counters/observations independent of trace sampling.
- Use traces to investigate structure and root causes.
- Keep time windows, environments, and filters consistent.
- Separate failed, cancelled, and completed requests when SLAs require it.

## 9. Observing each iteration with an advisor inside the tool loop

To observe each round, place a custom advisor after `ToolCallingAdvisor`. That advisor gets invoked again whenever `ToolCallingAdvisor` re-enters the downstream chain.

Example:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;

import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class DownstreamIterationObserver implements CallAdvisor {

    private final MeterRegistry registry;

    public DownstreamIterationObserver(MeterRegistry registry) {
        this.registry = registry;
    }

    @Override
    public String getName() {
        return "DownstreamIterationObserver";
    }

    @Override
    public int getOrder() {
        return ToolCallingAdvisor.DEFAULT_ORDER + 100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        long started = System.nanoTime();
        String outcome = "success";

        try {
            return chain.nextCall(request);
        }
        catch (RuntimeException exception) {
            outcome = "error";
            throw exception;
        }
        finally {
            Timer.builder("app.ai.downstream.iteration")
                .tag("advisor", getName())
                .tag("mode", "call")
                .tag("outcome", outcome)
                .register(registry)
                .record(
                    System.nanoTime() - started,
                    TimeUnit.NANOSECONDS
                );
        }
    }
}
~~~

Because its order is higher than `ToolCallingAdvisor`, this advisor sits inside the tool loop. Every time the downstream chain is invoked, the timer records one sample.

**Understand the timer boundary properly:** this measures time from the observer to the end of the downstream chain, not purely `ChatModel` time. If other advisors, tool operations, or deeper recursive advisors exist, the timer includes them too.

If another recursive advisor sits after this observer, it can re-invoke the chain as well, causing the observer to run more times than the tool rounds. Therefore, name the metric `downstream.iteration` and do not claim it always equals model call counts. To count model operations accurately, use the `gen_ai.client.operation` observation.

### 9.1. Registering the observer

~~~java
ChatClient client = chatClientBuilder
    .defaultAdvisors(
        new DownstreamIterationObserver(meterRegistry)
    )
    .build();
~~~

`ChatClient` still uses the auto-registered `ToolCallingAdvisor`. The observer joins the chain to track each execution of the chain after the tool loop.

Never add a second `ToolCallingAdvisor`. `DefaultChatClient` enforces having only one `ToolAdvisor` in the chain to avoid double execution.

## 10. Observing streams and individual model rounds

With `ChatClient.stream()`, a single `ChatClient` invocation can contain multiple model stream operations if the tool loop repeats. Each iteration returns a `Flux` of chunks; `ToolCallingAdvisor` processes tool-call responses and can initiate the subsequent stream.

A stream-observing advisor can inspect chunks in each iteration:

~~~java
import reactor.core.publisher.Flux;

import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class StreamIterationObserver implements StreamAdvisor {

    @Override
    public String getName() {
        return "StreamIterationObserver";
    }

    @Override
    public int getOrder() {
        return ToolCallingAdvisor.DEFAULT_ORDER + 100;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        return chain.nextStream(request)
            .doOnNext(chunk -> observeChunk(chunk));
    }

    private void observeChunk(ChatClientResponse chunk) {
        // Controlled event logging; never log full content by default.
    }
}
~~~

An advisor inside the loop can observe every iteration, including chunks related to tool-call requests. However, callers consuming `ChatClient.stream()` do not necessarily receive every internal tool-call chunk: `ToolCallingAdvisor` filters tool-call chunks from the returned stream, while some providers may emit argument deltas so the UI can show progress.

Never equate chunks with model rounds. A single round can emit many chunks; chunk count is not model call count.

### 10.1. Measuring stream duration from subscription to terminal signal

To measure the duration of each stream iteration, start the timer when the publisher is subscribed to and stop it on complete/error/cancel:

~~~java
import io.micrometer.core.instrument.Timer;
import reactor.core.publisher.Flux;

return Flux.defer(() -> {
    Timer.Sample sample = Timer.start(registry);

    return chain.nextStream(request)
        .doFinally(signal -> {
            String outcome = switch (signal) {
                case ON_COMPLETE -> "complete";
                case ON_ERROR -> "error";
                case CANCEL -> "cancel";
                default -> "other";
            };

            sample.stop(
                Timer.builder("app.ai.stream.iteration.duration")
                    .tag("outcome", outcome)
                    .register(registry)
            );
        });
});
~~~

This snippet sits inside a `StreamAdvisor` where `registry`, `chain`, and `request` are available. `Flux.defer` creates a timer per subscription; it does not time mere publisher construction.

If a stream is cancelled, never treat it as a normally completed model round. Partial outputs must be tagged separately before passing to evaluators.

## 11. ToolCallingAdvisor hooks: initialize once, iterate many times

To observe the loop directly, `ToolCallingAdvisor` provides hook methods:

| Hook | Frequency | Purpose |
|---|---|---|
| `doInitializeLoop` | Once before the first round | Initialize per-invocation state |
| `doBeforeCall` | Before each model iteration | Adjust tools/options/context for the round |
| `doAfterCall` | After each model response | Observe response, metrics, or decisions |
| `doFinalizeLoop` | Once after the loop ends | Aggregate results and clean up state |
| `doGetNextInstructionsForToolCall` | When building the next request | Decide messages/history for the next round |

Corresponding hooks exist for streaming, such as `doBeforeStream`, `doAfterStream`, and `doFinalizeLoopStream`.

Rule of thumb:

~~~text
initialize: 1 time
before:     N times
after:      N times
finalize:   1 time
~~~

`N` is the actual number of iterations, including the final round where the model returns a response without tool calls.

These are clean extension points when you need exact tool-loop telemetry without rebuilding the loop yourself. When subclassing, override both call and stream hooks if your application supports both modes.

## 12. Cases that end the loop early

Not every response containing tool calls triggers another model operation after tool execution.

### 12.1. Return-direct

If a tool has metadata `returnDirect = true`, `ToolCallingAdvisor` executes the tool and returns its result straight to the caller without sending the tool result back to the model.

When a response contains multiple tool calls, return-direct applies only if **all** tools in that turn have `returnDirect = true`. Otherwise, results go back to the model and the loop continues.

Consequently:

- A model round can request tool calls.
- Tool executions still happen.
- Yet there is no subsequent model round.
- The final `ChatClient` result can come from the tool rather than model generation.

### 12.2. Tool call requiring confirmation

If `ToolCallingManager` signals that a tool call requires human confirmation, `ToolCallingAdvisor` halts the loop and returns a response with metadata about pending calls.

The application handles the decision and submits tool results in a subsequent request. That follow-up request is **a new `ChatClient` invocation**, not a continuation of the paused invocation.

When measuring latency, separate human wait time from the execution time of a single `ChatClient` call.

### 12.3. Tool execution eligibility checker

By default, `ToolExecutionEligibilityChecker` continues the loop if the response contains tool calls. You can swap the checker per provider/application—for example, to inspect finish reasons beyond `hasToolCalls()`.

If the checker returns `false`, the loop stops per application logic even when the response has tool calls. Inspect this carefully because the requested tools may not have executed.

## 13. Auto-registration and user-controlled loops

By default, `DefaultChatClient` auto-registers `ToolCallingAdvisor` when a request includes tools. Applications can disable this:

~~~properties
spring.ai.chat.client.tool-calling.enabled=false
~~~

Or disable it for a single call:

~~~java
chatClient.prompt()
    .user(question)
    .tools(orderTools)
    .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
    .call()
    .content();
~~~

When auto-registration is disabled:

- Tool definitions can still be sent to the model.
- Tool calls in responses are not executed automatically.
- The application is responsible for invoking `ToolCallingManager` and returning results to the model.
- If the application calls `ChatClient` again on each round, each call can produce a separate `ChatClient` invocation.
- Advisor composition and observability of a self-managed loop differ from a framework-orchestrated loop.

Do not compare `ChatClient` invocation counts directly between these two modes without accounting for that difference. If your goal is observing each iteration while keeping the framework loop, you can normally place a custom advisor inside `ToolCallingAdvisor` instead of disabling auto-registration.

## 14. Conversation history across model rounds

`ToolCallingAdvisor` manages conversation history internally during the loop by default. The next model round receives history containing:

- The initial user message.
- Model responses containing tool call requests.
- Tool responses from prior executions.
- Intermediate model responses if any.

This enables the model to see which tools were already called and what results were returned.

If a `MemoryAdvisor` sits inside the tool loop, it can manage history per round. With the auto-registered `ToolCallingAdvisor`, `DefaultChatClient` detects an in-loop `MemoryAdvisor` and disables internal history so two components do not manage history simultaneously. When manually constructing `ToolCallingAdvisor`, call `disableInternalConversationHistory()` if an in-loop memory advisor owns the history.

In Spring AI 2.1, `SessionAdvisors` creates two advisors with distinct scopes:

- `SessionTurnAdvisor` sits outside the loop and runs once per `ChatClient` call.
- `SessionMemoryAdvisor` sits inside the loop and runs on each model call.

This explains why memory operations can repeat across model rounds while the session turn itself is recorded only once.

## 15. Cumulative token usage across multiple model rounds

A model round spends tokens on:

- System prompt.
- User message.
- Conversation history.
- Tool definitions.
- Tool call arguments and tool results.
- RAG context.
- Model output.

When a tool loop runs multiple rounds, the model may re-read a growing history on every round. Total input tokens can grow much faster than the number of user questions.

Spring AI `ToolCallingAdvisor` accumulates token usage across iterations; the final `ChatResponse` can reflect combined usage from multiple model calls rather than just the last turn. Always verify semantics for your provider and version.

### 15.1. Never double-count usage

There are two ways to retrieve usage:

1. Per-`ChatModel` operation usage from observations/provider.
2. Cumulative usage on the final `ChatResponse` of the tool loop.

If the final `ChatResponse` already carries cumulative usage, do not add per-model-operation usage on top of it again. If you only have per-operation usage, aggregate operations belonging to the same invocation.

Cost estimation formula:

\[
Cost = \sum_{i=1}^{N}
\left(
InputTokens_i \times InputPrice_i
+
OutputTokens_i \times OutputPrice_i
\right)
\]

where `N` is the actual number of model operations. Keep the corresponding model/provider and pricing table for each operation, as a tool loop might switch models or options between rounds.

Never equate tool execution count with model token count. Tools can run many times without consuming model tokens directly.

## 16. Latency: total time does not equal the sum of all span durations

One `ChatClient` invocation can have three model operations and two tool executions. If steps run sequentially, total time usually covers model calls, tool calls, advisor work, and other overhead.

However, watch out for cases where:

- Multiple tools in one batch execute in parallel.
- A `VectorStore` query runs in parallel with another step.
- Advisor spans include downstream spans.
- Model spans sit nested inside advisor spans.
- A provider SDK performs internal retries inside a single model operation.

Therefore, never sum durations across all spans as if they were independent.

### 16.1. Example timeline

~~~text
ChatClient invocation                  0 ms ---------------- 3100 ms

Model round 1                          100 ms --- 800 ms
  Tool lookupOrder                                  810 ms - 1050 ms
  Tool getShipment                                  810 ms - 1250 ms

Model round 2                         1300 ms -------- 2050 ms
  Tool getReturnPolicy                              2060 ms - 2300 ms

Model round 3                         2400 ms ---------------- 3000 ms
~~~

In this example, the first two tool calls run in parallel, so batch wait time is close to 440 ms, not `240 + 440 = 680 ms`. Total `ChatClient` time is around 3.1 seconds, not the sum of `ChatClient + advisor + model + tool` spans.

### 16.2. P95 of ChatClient vs. model operations

`ChatClient` P95 latency and model-operation P95 latency come from two different distributions. Never compute:

~~~text
P95(ChatClient) - P95(ChatModel)
~~~

to infer P95 tool overhead. The percentiles may come from different requests, and one `ChatClient` call can contain multiple model operations.

To calculate non-model latency, align start/end intervals per trace/invocation, account for overlaps and the critical path, and then compute percentiles over the per-invocation results.

## 17. Linking model rounds with evaluation datasets

A single evaluation case can trigger one `ChatClient` invocation and multiple model operations. To investigate regressions, store correlation data in the evaluation orchestration layer:

~~~json
{
  "runId": "eval-run-007",
  "caseId": "order-status-012",
  "chatClientInvocation": 1,
  "traceId": "trace-91ab",
  "promptVersion": "prompt-v12",
  "modelVersion": "model-a",
  "toolSetVersion": "tools-v4",
  "modelRounds": [
    {
      "round": 1,
      "modelOperation": 1,
      "toolCalls": ["lookupOrder", "getShipment"]
    },
    {
      "round": 2,
      "modelOperation": 2,
      "toolCalls": ["getReturnPolicy"]
    },
    {
      "round": 3,
      "modelOperation": 3,
      "toolCalls": []
    }
  ],
  "quality": {
    "relevance": "PASS",
    "factuality": "PASS",
    "toolSelection": "PASS"
  }
}
~~~

This is an application-defined schema, not JSON emitted automatically by Spring AI.

### 17.1. Evaluating tool selection separately from the final answer

A correct final answer does not prove every tool call was right. Evaluations should separate:

- Tool selection: did the model pick the right tools?
- Tool arguments: did arguments match user intent and access permissions?
- Tool result handling: did the model use tool outputs properly?
- Final answer relevance: did the answer address the question?
- Factuality: are claims supported by evidence?
- Efficiency: were redundant tool or model calls made?

If model rounds jump from two to five after a prompt update, inspect tool-loop and retry traces. The answer may still pass while cost and latency spike sharply.

### 17.2. Detecting regressions by round

Keep the same dataset and compare:

| Metric | Version A | Version B |
|---|---:|---:|
| Mean model operations / ChatClient | 1.7 | 2.8 |
| Mean tool executions / ChatClient | 0.9 | 1.6 |
| P95 ChatClient latency | 2.1 s | 3.8 s |
| Mean input tokens / case | 2,400 | 4,100 |
| Factuality pass rate | 93% | 94% |
| Tool selection pass rate | 96% | 91% |

Illustrative numbers. Version B slightly improved factuality while using significantly more model calls, tokens, and tool executions. That may be an unacceptable trade-off under tight latency or cost budgets.

Never judge a new prompt solely by round count. Examine quality, tool behavior, model/provider, RAG index, and rubric/judge versions.

## 18. Testing a ChatClient invocation with multiple model rounds

An integration test should use a deterministic model fixture to verify model operation and tool execution counts.

Scenario:

~~~text
Model response #1:
  tool call lookupOrder("A123")

Tool result:
  status = SHIPPED

Model response #2:
  tool call getReturnPolicy("electronics")

Tool result:
  returnWindowDays = 14

Model response #3:
  final answer
~~~

Expected assertions:

~~~text
chatClientInvocationCount == 1
modelOperationCount       == 3
toolExecutionCount        == 2
finalAnswerCount          == 1
~~~

This is a test scenario; exact `ChatModel`/`ToolCallingManager` fixtures depend on your provider and version APIs.

### 18.1. Additional test cases to cover

| Case | Expected outcome |
|---|---|
| Model returns final answer on first round | 1 model operation, 0 tool executions |
| One response requests two tools | 1 model operation, 2 tool executions |
| Tool result leads model to call another tool | Multiple model operations in one `ChatClient` invocation |
| `returnDirect` tool | Tool execution without a subsequent model round |
| Tool confirmation required | Loop pauses; app resumes via a new invocation |
| Tool execution error | Error outcome recorded; not treated as a successful final answer |
| Structured-output retry | Downstream model operation repeats without tool calls |
| Stream cancel | Partial output and cancellation categorized separately |
| Auto-registration disabled | App orchestrates manually; potentially multiple `ChatClient` invocations |
| Memory advisor inside loop | Memory runs per round without duplicate history writes |

## 19. Common mistakes when counting model rounds

| Mistake | Why it is wrong | Fix |
|---|---|---|
| One `ChatClient` call = one model call | `ToolCallingAdvisor` can call the model multiple times | Count `gen_ai.client.operation` |
| One tool call = one model round | One response can request multiple tools | Count model responses and tool executions separately |
| One tool batch = multiple model rounds | Multiple tools can come from one response | Use model operation boundaries |
| Advisor invocation = model operation | Advisors can short-circuit or loop | Use model observations to count model calls |
| `ChatClient` span count = user turn count | One HTTP request can make multiple `ChatClient` calls | Track web/user turn layer separately |
| Missing child model span means no model call | Sampling or context propagation can drop spans | Cross-check metrics and logs |
| Stream chunks = model rounds | One round emits many chunks | Count `ChatModel` stream operations |
| Adding `ChatResponse` cumulative usage to per-round usage | Double-counts tokens | Pick one consistent usage source |
| Summing all span durations | Parent spans include child spans | Analyze waterfall/critical path |
| Ignoring retry advisors | Retries generate extra model operations | Attach retry/iteration metadata |
| Counting provided tools as executed tools | Tool definitions do not prove the model called them | Inspect tool observations |
| Ignoring `returnDirect` | Tool can end loop without another model call | Check `ToolExecutionResult` |
| Conflating manual loops with framework loops | Different `ChatClient` invocation counts | Document loop owner and boundary clearly |

## 20. Operational checklist

- [ ] Distinguished user turn, HTTP request, `ChatClient` invocation, model operation, model round, and tool execution?
- [ ] Confirmed whether `ToolCallingAdvisor` is auto-registered, replaced, or disabled?
- [ ] Checked advisor order and any other recursive advisors?
- [ ] Accounted for a single model response requesting multiple tool calls?
- [ ] Distinguished tool call batches from model rounds?
- [ ] Observed model operations via `gen_ai.client.operation`?
- [ ] Observed tools via `spring.ai.tool`?
- [ ] Checked `returnDirect`, confirmation, and eligibility checker behavior?
- [ ] Handled both `call` and `stream`, including complete/error/cancel?
- [ ] Verified whether custom observers sit before or after recursive advisors?
- [ ] Avoided double-counting nested span durations?
- [ ] Computed cumulative token usage without double-counting?
- [ ] Linked `runId`/`caseId`/`traceId` with model and tool versions?
- [ ] Evaluated tool selection, arguments, relevance, and factuality?
- [ ] Compared latency, rounds, tokens, and cost on the same dataset?
- [ ] Checked trace sampling and context propagation before concluding a model call is missing?

## 21. Summary and references

A single `ChatClient` call can span multiple model rounds because `ToolCallingAdvisor` and other recursive advisors re-invoke the downstream chain. Each model round normally maps to one `ChatModel` operation, while a single response can contain multiple tool calls. Consequently, you must count `ChatClient` invocations, model operations, tool calls, tool executions, and advisor invocations separately.

To identify them accurately, use `spring.ai.chat.client` for invocation boundaries, `gen_ai.client.operation` for model calls, `spring.ai.tool` for tool executions, and advisor observations to understand the chain. Combine trace timelines with metric counts, token usage, and evaluation datasets. Whenever changing prompts, models, or advisor order, compare round counts alongside relevance, factuality, tool correctness, latency, and cost to verify whether the change genuinely improved the pipeline.

**Official documentation:**

1. [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): tool loop, builder, eligibility checker, hooks, return-direct, conversation history, and user-controlled streaming.
2. [Spring AI — Recursive Advisors](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html): sub-chains, `CallAdvisorChain.copy(this)`, and recursive advisor variants.
3. [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool-calling loop, tool execution, streaming arguments, memory ordering, and custom `ToolAdvisor`.
4. [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient` call/stream, auto-registration, and tool-calling advisor order property.
5. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): `ChatClient`, `Advisor`, `ChatModel`, tool observations, and token usage.
6. [Spring AI — Session Memory / ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionTurnAdvisor` and `SessionMemoryAdvisor` at distinct scopes.
7. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) and [Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): registry, tracing bridges, exporters, histograms, and sampling.

*Round counts, latencies, tokens, tool batches, and evaluation records in this lesson are teaching examples. Actual operation counts depend on model responses, advisor order, retry/validation logic, tool eligibility, return-direct, providers, and application orchestration. Verify traces and metrics on your exact deployed release before setting SLAs or budgets.*
