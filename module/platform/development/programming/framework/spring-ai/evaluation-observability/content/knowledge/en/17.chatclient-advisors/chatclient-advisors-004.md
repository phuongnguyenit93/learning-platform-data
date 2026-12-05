# Advisor Duration Includes Nested Steps

## 1. When an advisor takes 1.5 seconds, what does that mean?

An internal Q&A application built with Spring AI runs three steps: fetching conversation history, retrieving RAG documents, and calling a model to generate an answer. Looking at metrics, the development team sees:

| Observation | Hypothetical duration |
|---|---:|
| `spring.ai.chat.client` | 1,600 ms |
| `spring.ai.advisor` — memory | 1,570 ms |
| `spring.ai.advisor` — RAG | 1,480 ms |
| `db.vector.client.operation` | 260 ms |
| `gen_ai.client.operation` — chat | 1,040 ms |

If you sum all those numbers, you get **5,950 ms**, whereas the user only waited around 1,600 ms at the `ChatClient` layer. Did Spring AI measure wrongly? **No.** Those observations are mostly **nested**: the memory advisor's duration already contains RAG and the model; RAG's duration already contains retrieval and the model.

**Core rule of this lesson: advisor duration is *inclusive* time, meaning it includes the work of steps executing inside it.**

This lesson belongs to the **ChatClient and Advisors** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module aims to evaluate Spring AI application quality with datasets, relevance, fact checking, and RAG/tool-calling flows while measuring metrics, traces, cost, and latency to uncover root causes of quality regressions across prompt, model, and pipeline versions.

After this lesson, you should be able to accurately read a nested trace, distinguish inclusive time from self time, compute time uncovered by child spans, understand tool loop and streaming scenarios, and build quality–performance reports without double-counting.

## 2. How does Spring AI define advisor observations?

Spring AI 2.1.0 Observability documentation states:

- Whenever an advisor executes, Spring AI can record an observation named `spring.ai.advisor`.
- The observation carries the advisor name and its order in the chain.
- **Measured duration includes the duration of inner advisors**.
- Tracing context is propagated so inner activities can appear as child spans.
- To see metrics and traces in a backend, the application needs Micrometer Observation infrastructure, appropriate registries/handlers, and exporters.

Key attributes:

| Key | Documented cardinality | Meaning |
|---|---|---|
| `gen_ai.operation.name` | Low | `framework` |
| `gen_ai.system` | Low | `spring_ai` |
| `spring.ai.kind` | Low | `advisor` |
| `spring.ai.advisor.name` | Low | Advisor name |
| `spring.ai.advisor.order` | High | Advisor position in the chain |

Low-cardinality attributes work well as metric grouping dimensions. High-cardinality attributes are typically meant for traces; never add user questions or verbatim documents into metric labels.

**Note:** an observation is not a pure CPU usage measurement. Duration is **wall-clock elapsed time**, which can include network, I/O, model wait, tool execution, buffering, retries, and downstream steps.

Official documentation: [Spring AI Observability](https://docs.spring.io/spring-ai/reference/observability/).

## 3. Why can one advisor wrap another?

Advisors are ordered in the chain by `getOrder()`. On the **request** path, lower order values run earlier; on the **response** path, those same advisors finish last.

Visualize three advisors A, B, and C:

```text
request
  A.before
    B.before
      C.before
        ChatModel.call()
      C.after
    B.after
  A.after
response
```

If A is instrumented across its full execution from `before` to `after`, A's clock keeps ticking while B, C, or `ChatModel` is running. Likewise, B's clock keeps ticking while C and the model execute.

This is a **call stack**, not a flat list of sequential steps where each timer measures only a separate task.

### 3.1. Order relationships and wrapping scope

| Advisor | Illustrative order | Position in chain | What time it can include |
|---|---:|---|---|
| A — Session | -100 | Outermost | B, C, model, response processing |
| B — RAG | 0 | Inside A | C, retrieval, model, postprocessing |
| C — Guardrail | 100 | Inside B | Model or short-circuited response |
| ChatModel advisor | End of chain | Innermost | Model call/provider path |

The values -100, 0, and 100 in this table **illustrate ordering only**, not the default orders of all built-in advisors.

Two advisors with the same `getOrder()` have **no guaranteed relative order**. If outer/inner wrapping is required by instrumentation or business rules, assign distinct orders and verify with real traces.

### 3.2. Call flow diagram and time regions

```mermaid
sequenceDiagram
    participant U as Request
    participant A as Advisor A
    participant B as Advisor B
    participant V as VectorStore
    participant M as ChatModel
    U->>A: begin A
    A->>B: nextCall (begin B)
    B->>V: retrieval
    V-->>B: documents
    B->>M: generation
    M-->>B: answer
    B-->>A: end B
    A-->>U: end A
```

In this diagram:

- A's duration includes **B + retrieval + model**.
- B's duration includes **retrieval + model**.
- `VectorStore` and `ChatModel` measure specialized steps inside B.
- If the model returns an error, observations A and B may still terminate with an error; their durations do not become "advisor self-processing time".

## 4. Distinguishing inclusive, exclusive, and critical path

Three concepts should be clearly documented in reports and dashboards:

| Concept | Definition | When to use |
|---|---|---|
| **Inclusive duration** | Time from start to end of a span, including work inside it | Understand how long a boundary/chain took |
| **Estimated exclusive/self time** | Portion of the parent span not covered by the **union of intervals** of observed direct child spans | Find gaps not yet attributed to child spans |
| **Critical path** | Dependency chain whose total time determines completion time | Locate bottlenecks in parallel execution |

**Exclusive/self time derived from traces is not synonymous with Java CPU time.** Intervals uncovered by child spans may include uninstrumented I/O, queues, locks, serialization, memory lookups, scheduling, or unlinked async work.

In Spring AI documentation, `spring.ai.advisor` directly represents **inclusive duration**; Spring AI does not guarantee a built-in `advisor.self.duration` metric.

### 4.1. Formula for one parent span and child spans

Let:

- \(P=[s_P,e_P)\) be the parent span interval.
- \(C_i=[s_i,e_i)\) be the direct child span intervals, clipped to the bounds of \(P\).

Then:

\[
T_{\mathrm{inclusive}}=e_P-s_P
\]

\[
T_{\mathrm{uncovered}}
=T_{\mathrm{inclusive}}
-\left|\bigcup_i(C_i\cap P)\right|
\]

The notation \(\left|\bigcup_i(C_i\cap P)\right|\) denotes the **length of the union of intervals**, not the sum of interval lengths.

Only when child spans are sequential and non-overlapping can you simplify to:

\[
T_{\mathrm{uncovered}}
=T_{\mathrm{parent}}-\sum_i T_{\mathrm{child},i}
\]

If children overlap, subtracting the sum of durations yields wrong results.

## 5. Timing example: one request, multiple nested spans

Suppose a trace has these timestamps (in ms, using the same trace clock):

| Span | Start | End | Inclusive |
|---|---:|---:|---:|
| ChatClient | 0 | 1,600 | 1,600 |
| SessionAdvisor | 20 | 1,580 | 1,560 |
| RagAdvisor | 50 | 1,500 | 1,450 |
| VectorStore query | 100 | 360 | 260 |
| ChatModel chat | 410 | 1,450 | 1,040 |

Timeline structure:

```text
ChatClient       [0................................1600] 1600 ms
 SessionAdvisor    [20.............................1580] 1560 ms
  RagAdvisor         [50........................1500]   1450 ms
   Vector query          [100..360]                     260 ms
   ChatModel                         [410..........1450] 1040 ms
```

In this assumption, `VectorStore` and `ChatModel` are both direct child spans of `RagAdvisor` and do not overlap.

### 5.1. Valid calculations

Total `RagAdvisor` time not covered by these two child spans:

\[
1450-260-1040=150\ \text{ms}
\]

**150 ms is not necessarily time spent computing retrieval-advisor logic.** It can include prompt preparation, document formatting, scheduling, calling an uninstrumented dependency, or other work.

`SessionAdvisor` time outside the **direct `RagAdvisor` span** is:

\[
1560-1450=110\ \text{ms}
\]

However, to find total non-model time for the *entire request*, inspect **spans at the appropriate levels** or timeline intervals; do not add 150 + 110 onto the full `RagAdvisor` duration as if they were separate requests.

### 5.2. Invalid calculation

```text
ChatClient + SessionAdvisor + RagAdvisor + VectorStore + ChatModel
= 1600 + 1560 + 1450 + 260 + 1040
= 5910 ms

=> NOT the duration of a single request!
```

The figure 5,910 ms sums durations of multiple **overlapping** regions. It may reflect cumulative recorded span-time across span types, but it is **never end-to-end latency**.

## 6. When child steps run in parallel, never subtract the sum of durations

Suppose an advisor has a parent span:

```text
Parent      [0--------------------------------1000] 1000 ms
Child A        [100--------------700]            600 ms
Child B              [400--------------900]      500 ms
```

Child A and Child B overlap over `[400,700)` for 300 ms.

Therefore:

\[
T_A+T_B=600+500=1100\ \text{ms}
\]

but:

\[
T_{A\cup B}=600+500-300=800\ \text{ms}
\]

Parent time uncovered by direct child spans:

\[
T_{\mathrm{uncovered}}=1000-800=200\ \text{ms}
\]

Naively subtracting `1000 - 1100` produces **-100 ms** — a nonsensical result for uncovered time.

### 6.1. Do not confuse total work with wait time

Two queries run in parallel:

- Vector retrieval A takes 350 ms.
- Keyword search B takes 200 ms.
- Both launch together and must finish before the reranker starts.

Ignoring overhead, wait time for the parallel stage is close to:

\[
\max(350,200)=350\ \text{ms}
\]

not 550 ms. The **550 ms total** may represent cumulative active time across both tasks, but not the wall-clock latency the request waited before reranking.

To optimize latency, target the branch **on the critical path**, not merely the span category with the largest summed duration.

## 7. Java example: computing time uncovered by child spans

Given trace data collected on the **same clock coordinate system**, you can compute the length of the union of child intervals and subtract it from the parent.

```java
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public final class SpanWindowMath {

    private SpanWindowMath() {}

    // Caller chooses the time unit: nanoseconds or microseconds.
    public record Window(long start, long end) {
        public Window {
            if (end < start) {
                throw new IllegalArgumentException(
                    "end must not be less than start"
                );
            }
        }

        public long duration() {
            return end - start;
        }
    }

    /**
     * Pass ONLY DIRECT child spans of the parent.
     * Returns the portion of parent time not inside any child.
     */
    public static long uncovered(
            Window parent,
            List<Window> immediateChildren) {

        Objects.requireNonNull(parent);
        Objects.requireNonNull(immediateChildren);

        List<Window> clipped = immediateChildren.stream()
            .peek(Objects::requireNonNull)
            .filter(child ->
                child.end() > parent.start()
                && child.start() < parent.end())
            .map(child -> {
                return new Window(
                    Math.max(parent.start(), child.start()),
                    Math.min(parent.end(), child.end())
                );
            })
            .filter(child -> child.end() > child.start())
            .sorted(Comparator.comparingLong(Window::start))
            .toList();

        long covered = 0L;
        long rightmost = parent.start();

        for (Window child : clipped) {
            if (child.end() > rightmost) {
                long start = Math.max(rightmost, child.start());
                covered += child.end() - start;
                rightmost = child.end();
            }
        }

        return parent.duration() - covered;
    }
}
```

**Function limitations:** callers must supply **immediate child spans** rather than mixing children, grandchildren, and great-grandchildren (which distorts parent-child analysis). Child intervals are clipped to parent bounds. This example assumes start/end values are already normalized to the **same clock and unit**; never compare raw `System.nanoTime()` values from two different machines.

### 7.1. Unit test for overlap handling

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class SpanWindowMathTest {

    @Test
    void usesUnionWhenChildrenOverlap() {
        var parent = new SpanWindowMath.Window(0, 1000);

        var children = List.of(
            new SpanWindowMath.Window(100, 700),
            new SpanWindowMath.Window(400, 900)
        );

        assertEquals(
            200,
            SpanWindowMath.uncovered(parent, children)
        );
    }

    @Test
    void noChildMeansEntireParentUncovered() {
        var parent = new SpanWindowMath.Window(0, 1000);

        assertEquals(
            1000,
            SpanWindowMath.uncovered(parent, List.of())
        );
    }

    @Test
    void clipsOrSkipsChildrenOutsideParent() {
        var parent = new SpanWindowMath.Window(100, 900);

        var children = List.of(
            new SpanWindowMath.Window(0, 200),
            new SpanWindowMath.Window(800, 1200),
            new SpanWindowMath.Window(1500, 1800)
        );

        // Union of portions inside parent has length 200 ms.
        assertEquals(
            600,
            SpanWindowMath.uncovered(parent, children)
        );
    }
}
```

This is a deterministic unit test of **interval arithmetic**, requiring neither a model nor Spring Boot. It does not prove an application's full trace is complete or that spans share the right parent; verify that in your tracing backend.

### 7.2. Why not label this output as "CPU time"?

The function only computes the parent wall interval not covered by the **supplied child spans**. If an uninstrumented network call occurs, those 200 ms might contain 150 ms of network wait. Therefore, name the metric `uncoveredDuration` or `residualWallTime`, not `advisorCpuTime`.

To measure true CPU usage, use CPU profiling or dedicated CPU measurement tools.

## 8. Time layers of a RAG pipeline

A pipeline may include:

```mermaid
flowchart TD
    CLIENT["ChatClient observation"] --> OUTER["Memory / Session advisor"]
    OUTER --> RAG["RAG advisor observation"]
    RAG --> REWRITE["Query rewrite / expansion"]
    RAG --> RETRIEVAL["Retriever: VectorStore"]
    RAG --> RANK["Reranking / context building"]
    RAG --> MODEL["ChatModel observation"]
    MODEL --> PROVIDER["Provider HTTP"]
```

**RAG advisor duration is not pure retrieval latency.** It can include:

1. Rewriting the query or prepending conversation history.
2. One or more search/vector store queries.
3. Reranking, source filtering, context assembly, and prompt formatting.
4. Calling downstream advisors and `ChatModel`.
5. Processing the response or attaching metadata.
6. Retries/loops triggered by inner advisors.

Hence, saying "the RAG advisor took 2 seconds" does not mean the vector store took 2 seconds. You need VectorStore, reranker, query rewrite traces, or custom stage timers.

### 8.1. Diagnostic example with numbers

```text
RagAdvisor inclusive:       1800 ms
  Query rewrite model:       220 ms
  VectorStore:               150 ms
  Reranker:                   90 ms
  Generation ChatModel:     1050 ms
  Remaining/overhead:        290 ms
```

These numbers only add up as shown when the four branches **do not overlap**, all sit completely inside the advisor, and the breakdown is verified on the timeline. If a model call occurs **inside another child advisor**, do not count both the child advisor and the model span separately.

### 8.2. Accurate retrieval matters more than mere speed

The same RAG advisor can become faster by reducing `topK` from 8 to 3, yet leave answers lacking evidence. To decide whether a change is beneficial, track alongside timings:

- IDs/versions of documents actually retrieved.
- Retrieval quality against gold documents (e.g., recall@k).
- Final context supplied to the model.
- Factuality/relevance scores on the dataset.
- Tokens, cost, and P95 latency after the pipeline change.

Observations tell you **how long it took**, while evaluation tells you **whether it met quality criteria**.

## 9. With ToolCallingAdvisor, the same advisor can run multiple times

In Spring AI 2.1, `ToolCallingAdvisor` is a **recursive advisor**: after the model requests a tool call, it can re-invoke the downstream portion of the chain so the model can process the tool output.

Suppose a single turn runs:

```text
ChatClient (one user question)
└─ SessionTurnAdvisor (outside tool loop, runs once)
   └─ ToolCallingAdvisor (orchestrates two rounds)
      ├─ Round 1: RagAdvisor → ChatModel → Tool lookupOrder
      └─ Round 2: RagAdvisor → ChatModel → final answer
```

In the trace, `RagAdvisor` may appear as **two spans**, while `SessionTurnAdvisor` appears as **one span wrapping the entire loop**.

This is not a duplicate-observation bug. Execution count depends on `getOrder()` position:

- Order **lower** than `ToolCallingAdvisor`: advisor sits **outside** the loop, typically running once per ChatClient turn.
- Order **higher**: advisor sits **inside** the loop, potentially running on every model round.
- Other recursive advisors (such as structured-output validation) can also repeat downstream steps.
- If an advisor short-circuits early, model call count can be 0.

**Never equate total advisor observation counts with user count, question count, or HTTP request count.**

### 9.1. Do not multiply or blindly sum recursive advisor durations

Suppose:

| Activity | Duration |
|---|---:|
| ToolCallingAdvisor (wraps entire loop) | 2,200 ms |
| Round 1 RagAdvisor | 800 ms |
| Round 1 ChatModel | 600 ms |
| Tool execution | 300 ms |
| Round 2 RagAdvisor | 1,000 ms |
| Round 2 ChatModel | 800 ms |

Never sum `2,200 + 800 + 600 + 300 + 1,000 + 800` as a "tool request duration". Model spans sit inside the rounds, and the rounds sit inside `ToolCallingAdvisor`.

In a strictly sequential pipeline, the sum of two **non-overlapping round spans** can measure the combined time of those two rounds. Still, verify which round contains tool execution and whether any spans overlap.

### 9.2. Tool correctness differs from tool duration

A tool span may show `lookupOrder` took 300 ms and returned HTTP success. That **does not prove** the `orderId` argument was correct. Verifying tool flows requires expected vs. actual tool selection, arguments, results, and dataset labels.

## 10. Call and stream: inclusive duration follows different lifecycles

For synchronous calls, you typically write:

```java
String answer = chatClient.prompt()
    .user("What is the refund deadline?")
    .call()
    .content();
```

The execution to observe is retrieving the result from the terminal operation, not merely building the request/spec.

For streaming:

```java
import reactor.core.publisher.Flux;

Flux<String> chunks = chatClient.prompt()
    .user("What is the refund deadline?")
    .stream()
    .content();
```

Holding a `Flux` does not mean a stream has been processed. In standard reactive usage, the publisher is consumed upon subscription. Streaming observation duration must be understood according to the framework/provider lifecycle, covering complete, error, and potentially cancel depending on implementation.

| Scenario | Meaning of duration |
|---|---|
| `call()` success | From operation execution until full result returns |
| `stream()` complete | From stream execution until terminal completion per instrumentation |
| `stream()` error | Time elapsed before emitting the error |
| `stream()` cancel | Time elapsed before subscriber cancellation; verify how your version records it |
| Stream with early first chunk | Improves perceived UX; does not necessarily reduce total duration |

**Do not call a streaming advisor's duration "time to first token"**. It can span all chunks, tool calls, and downstream processing until the stream terminates.

### 10.1. First chunk and full duration are two distinct KPIs

Example:

```text
RAG preparation:    400 ms
First model chunk:  200 ms after model starts
Complete stream:   1400 ms after model starts

Time-to-first-chunk from RAG start ≈ 600 ms
Total RAG+stream duration          ≈ 1800 ms
```

Numbers illustrate a sequential path. The user may see the first text after 600 ms, yet the full answer still takes 1,800 ms. To know whether the model or retrieval is slow, also measure when the model call begins and `VectorStore` duration; inclusive advisor observation alone is insufficient.

### 10.2. Stream cancellation is not completion

If the client disconnects after 700 ms, the advisor span may end with cancel or be handled specially depending on version and reactive context. An answer with only 3 chunks must not be fed into fact checking as a **full output** unless explicitly tagged as partial.

When writing custom streaming instrumentation, `doFinally` or an equivalent hook distinguishes `ON_COMPLETE`, `ON_ERROR`, and `CANCEL`. Never call `subscribe()` inside a service and assume the HTTP response and trace are managed properly.

## 11. ChatClient, Advisor, and ChatModel observations sit at three distinct levels

Spring AI documentation describes these operations:

| Metric/observation | Boundary measured | What NOT to mistake it for |
|---|---|---|
| `spring.ai.chat.client` | One ChatClient invocation, including advisor chain | Pure model inference |
| `spring.ai.advisor` | One advisor invocation, including downstream | Advisor self CPU time |
| `gen_ai.client.operation` | One instrumented model operation | Full latency of a RAG request |
| `db.vector.client.operation` | One vector store operation | RAG correctness |
| `spring.ai.tool` | One tool invocation | Tool selection correctness |
| `gen_ai.client.token.usage` | Token usage when provider reports data | USD billed cost |

In a request with multiple model rounds, the count of `gen_ai.client.operation` can exceed the count of `spring.ai.chat.client`.

### 11.1. Difference between model timer and provider processing time

The model timer measures model activity on the application side. It can include network, SDK overhead, queueing, parsing, and related steps. Never label that number "GPU inference time", because internal provider execution is not necessarily isolated for the caller.

In certain async streaming flows, provider HTTP traces may lose their parent–child link to the model span due to context propagation limits. Never deduce from a missing HTTP child span that the provider was not called.

## 12. Inspecting advisor metrics by name without double-counting

From Micrometer Observation, metrics backends can export a timer for:

```text
spring.ai.advisor
```

Per Prometheus examples in Spring AI 2.1 documentation, series may share prefixes like:

```text
spring_ai_advisor_seconds_count
spring_ai_advisor_seconds_sum
```

Naming depends on exporter and version; verify via `/actuator/prometheus` or backend queries.

### 12.1. Mean inclusive duration per advisor

PromQL example:

```promql
sum by (spring_ai_advisor_name) (
  rate(spring_ai_advisor_seconds_sum[5m])
)
/
sum by (spring_ai_advisor_name) (
  rate(spring_ai_advisor_seconds_count[5m])
)
```

The returned value is **mean elapsed time** of completed invocations in the window, **by advisor name**. It is not automatically self time, and a recursive advisor can have multiple invocations per user request.

Filter by environment, model/pipeline version, and status when those labels actually exist. Never use user identities or individual prompts as analysis labels.

### 12.2. P95/P99 requires histograms

Timer `_sum` and `_count` suffice only for means, not percentiles. Computing P95 in Prometheus requires histogram buckets or supported percentile mechanisms.

Illustrative Micrometer/Boot configuration:

```properties
management.metrics.distribution.percentiles-histogram.spring.ai.advisor=true
```

Once `_bucket` series exist, you can use:

```promql
histogram_quantile(
  0.95,
  sum by (le, spring_ai_advisor_name) (
    rate(spring_ai_advisor_seconds_bucket[5m])
  )
)
```

Verify actual series names, histogram buckets, sample counts, and exporter settings. Do not blindly enable histograms on every metric due to storage costs.

### 12.3. Never subtract means or P95s from different sets

Example:

```text
P95 RagAdvisor = 2.2 s
P95 ChatModel  = 1.4 s
```

You cannot conclude **P95 retrieval = 0.8 s**. The two P95s can come from different requests, and percentiles are nonlinear:

\[
P_{95}(R-M)\ne P_{95}(R)-P_{95}(M)
\]

in general.

To compute `R - M`, match **the same run**, verify the model interval sits inside the RAG interval, account for multiple or overlapping model spans, and compute the derived metric **per case**. Only then take the P95 of that distribution.

## 13. When should you add custom timers alongside spring.ai.advisor?

Spring AI already measures inclusive advisor duration. Avoid writing a custom timer with **the exact same boundary** and storing two series with identical meaning, unless serving a specific need.

Valuable custom timer scenarios:

- Measuring prompt transformation **before** calling downstream.
- Measuring postprocessing **after** downstream returns.
- Measuring cache lookup and cache hit/miss rates.
- Measuring reranking that lacks its own built-in observation.
- Measuring wait time until the first chunk, distinct from full stream duration.
- Recording stream outcomes cancel/error with clear application semantics.

### 13.1. Example: separating phases in a custom CallAdvisor

Suppose an advisor records a policy version in context before forwarding. We measure **logic inside before** and **nextCall** separately using two differently tagged timers:

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.core.Ordered;

public final class PolicyContextTimingAdvisor implements CallAdvisor {

    private final MeterRegistry meters;

    public PolicyContextTimingAdvisor(MeterRegistry meters) {
        this.meters = meters;
    }

    @Override
    public String getName() {
        return "PolicyContextTimingAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        long beforeStart = System.nanoTime();

        ChatClientRequest enriched = request.mutate()
            .context("app.policy.version", "v3")
            .build();

        record("before", System.nanoTime() - beforeStart);

        long downstreamStart = System.nanoTime();

        try {
            return chain.nextCall(enriched);
        }
        finally {
            // Measures inner vector/tool/model/advisors as well.
            record("downstream",
                System.nanoTime() - downstreamStart);
        }
    }

    private void record(String phase, long durationNanos) {
        Timer.builder("app.ai.policy.advisor.phase")
            .tag("advisor", getName())
            .tag("phase", phase)
            .register(meters)
            .record(durationNanos, TimeUnit.NANOSECONDS);
    }
}
```

**How to interpret this:**

- `phase=before` measures the tiny cost of building a request with updated context.
- `phase=downstream` measures **the entire `nextCall(...)` duration**, including subsequent advisors and the model.
- Neither necessarily equals the full `spring.ai.advisor` duration, because the built-in observation may include additional framework boundary work.
- This example implements only `CallAdvisor` and **does not handle streaming**. If the app also uses `stream()`, implement `StreamAdvisor` measuring from subscription to terminal signal.
- Context data uses an application-defined key; the model will not automatically know policy version v3 unless another advisor injects that information into the prompt.

**Limitations:** if the before logic throws an exception before `record(...)`, the before timer is not recorded. In production, wrap the before phase in `try/finally` with separate outcome/error tags. `System.nanoTime()` within the same JVM is valid for durations, not for comparing wall-clock timestamps across machines.

### 13.2. Why not treat phase=downstream as CPU time?

`chain.nextCall(...)` may block on multiple network calls to the model and vector store. This timer measures **downstream elapsed time**, not just Java execution inside the advisor.

If you need CPU profiling, use a profiler. If you need to time prompt assembly, place the timer directly around the assembly code, not around the next chain.

## 14. Observing streaming without mistaking Flux creation for execution

With `StreamAdvisor`, downstream returns a reactive publisher. The goal is to measure from **subscription** to complete/error/cancel, not just when the `Flux`-building method runs.

Illustrative snippet inside a custom advisor:

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Timer;
import reactor.core.publisher.Flux;

// Inside StreamAdvisor.adviseStream(request, chain):
return Flux.defer(() -> {
    long started = System.nanoTime();

    return chain.nextStream(request)
        .doFinally(signal -> {
            String outcome = switch (signal) {
                case ON_COMPLETE -> "complete";
                case ON_ERROR -> "error";
                case CANCEL -> "cancel";
                default -> "other";
            };

            Timer.builder("app.ai.advisor.stream.downstream")
                .tag("advisor", getName())
                .tag("outcome", outcome)
                .register(meters)
                .record(
                    System.nanoTime() - started,
                    TimeUnit.NANOSECONDS
                );
        });
});
```

This is a **snippet inside a class** where `meters`, `getName()`, and `chain` are already declared. It illustrates the Reactor lifecycle rather than a standalone compilable Java file.

Notes:

- `Flux.defer` creates a dedicated clock per subscription.
- `doFinally` runs for `ON_COMPLETE`, `ON_ERROR`, or `CANCEL`.
- An early subscriber cancellation lacks a full answer; do not pass partial content to an evaluator as a full answer unless the dataset has a dedicated rubric.
- Trace context propagation across schedulers, SDKs/providers, or cross-thread boundaries must be verified with real traces.
- This streaming timer measures **downstream inclusive duration**, not CPU or first-token latency.

## 15. Interpreting anomalous patterns

| Symptom | Possible explanation | What to check |
|---|---|---|
| Advisor A ~ ChatClient duration | A wraps most of the chain | Order and nested spans |
| RagAdvisor slow while VectorStore fast | Model or inner reranking/logic is slow | Model spans and self gaps |
| RagAdvisor fast but wrong retrieval | Wrong/missing sources fetched quickly | Gold document IDs and factuality |
| Missing model span | Cache/guardrail short-circuit or missing instrumentation | Trace, advisor logic, sampling |
| Same advisor name appears 3 times | Tool loop, validation retry, multiple invocations | Order, rounds, and parent spans |
| Sum of model spans exceeds ChatClient wall time | Parallel model calls or overlapping spans | Start/end timestamps and critical path |
| Advisor P95 rises while model P95 stays flat | Retrieval, tools, retries, or case mix shifted | Per-run traces and versions |
| Parent span shorter than child span | Broken context, clock skew, or mismatched boundaries | Trace consistency, SDK/exporter |
| Fast first chunk but long stream advisor | Stream keeps generating long output | Total duration, chunk count, tokens |
| Judge errors slow down evaluation pipeline | Judge is a separate scoring step, not live serving | Separate generation and judge spans |

### 15.1. Investigating from a specific trace

Start from a specific SLA-violating case rather than guessing from an aggregate table:

1. Confirm which endpoint and prompt/model/pipeline version the trace belongs to.
2. Check HTTP server and `ChatClient` spans to isolate work outside `ChatClient`.
3. Inspect the `spring.ai.advisor` sequence by order.
4. Expand child spans and inspect start/end intervals; determine whether they are sequential or parallel.
5. Inspect VectorStore, ChatModel, and Tool spans for each round.
6. Identify cache hits, retries, tool loops, or short-circuits.
7. If spans are missing, check sampling, context propagation, and provider limitations.
8. Correlate findings with the answer, sources, and quality verdict to decide where to optimize.

Never assume a large gap between spans is "Advisor CPU overhead" without finer-grained instrumentation.

## 16. Combining duration tracking with relevance and fact checking

In the **SPRING_AI_EVALUATION_OBSERVABILITY** module, speeding up an advisor is only an improvement if the application still satisfies quality requirements.

Suppose a team optimizes RAG:

| Version | RAG inclusive mean | VectorStore mean | Factuality pass rate | Judge coverage |
|---|---:|---:|---:|---:|
| v1 | 1,800 ms | 400 ms | 92% | 99% |
| v2 | 1,300 ms | 180 ms | 79% | 99% |

Illustrative numbers. Version v2 may have altered `topK`, filters, the index, or context truncation to retrieve faster while dropping vital evidence.

Investigate:

- Which sources were actually retrieved in each version?
- What final context did the model actually receive?
- Did the model, embedding, or reranker change?
- Were the judge and evaluation rubric kept identical?
- Do cases that flipped from pass to fail share a common cause?
- Was generation, tool, or judge latency accidentally folded into the advisor timer?

**Never substitute duration for quality.** `spring.ai.advisor` answers "how long did the processing path take"; `EvaluationResponse.isPass()` answers "did the answer satisfy the chosen criterion", while `getScore()` depends on the implementation.

### 16.1. Manifest for reproducible comparisons

An application-designed record:

```json
{
  "runId": "eval-2026-11-27-004",
  "caseId": "refund-deadline-007",
  "promptVersion": "prompt-v9",
  "modelId": "model-generation-a",
  "retrieverVersion": "retrieval-v4",
  "advisorConfigVersion": "advisor-config-v2",
  "judgeModel": "judge-b",
  "rubricVersion": "fact-v3",
  "traceId": "trace-example-007",
  "ragAdvisorInclusiveMs": 1300,
  "vectorQueryMs": 180,
  "factualityPass": false
}
```

This is **not** JSON auto-generated by Spring AI. In real systems, store `runId/traceId`, versions, and verdicts in a report/test store. Never put unique IDs into low-cardinality metric labels. You may also need `generationLatency`, token usage, and per-model cost.

## 17. Separating cost and tokens from inclusive duration

A very slow advisor does not necessarily consume many tokens. Conversely, a fast retrieval advisor might stuff dozens of documents into the prompt, inflating `ChatModel` input tokens.

In Spring AI:

- `gen_ai.client.token.usage` tracks tokens reported by the provider.
- `gen_ai.client.operation` tracks model operation invocations.
- `spring.ai.advisor` tracks advisor duration **including inner operations**.

Never use advisor duration directly to calculate monetary cost. Cost can be estimated as:

\[
C_{\mathrm{model}}=
N_{\mathrm{input}}\times p_{\mathrm{input}}+
N_{\mathrm{output}}\times p_{\mathrm{output}}
\]

plus embedding, reranking, tool, or retrieval fees if applicable. Preserve pricing units (often per million tokens), pricing table version, provider, and actual usage data. A single retry or tool loop can trigger multiple model calls inside **one** advisor observation.

If a provider omits usage on a cancelled stream, record a missing-data status rather than treating cost as zero.

### 17.1. Do not triple-count input/output/total tokens

Prometheus metrics may emit `gen_ai_client_token_usage_total` with `gen_ai_token_type=input`, `output`, and `total`. When `total` already includes the two components, never sum all three. Use **total** or **input + output**, depending on available data and reporting goals.

## 18. Testing nesting behavior and observability

This problem requires at least three test levels:

| Level | Objective | Needs a real model? |
|---|---|---|
| Time window math unit tests | Ensure overlapping interval unions compute accurately | No |
| Custom advisor unit tests | Ensure chain proceeds once without altering response | No, mocks suffice |
| Spring AI observation integration tests | Verify advisor/model/vector spans actually appear | Can use mock model + test registry/tracing |
| End-to-end RAG/tool tests | Measure real pipeline and preserve quality | Depends on test infra, often uses provider |
| Dataset regressions | Compare pass rate and duration across versions | Depends on judge, may consume tokens |

### 18.1. Testing a custom advisor without calling a real model

Using `PolicyContextTimingAdvisor` from section 13, you can verify it forwards requests with updated context and preserves the response via Mockito and `SimpleMeterRegistry`.

```java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.prompt.Prompt;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class PolicyContextTimingAdvisorTest {

    @Test
    void recordsSeparateBeforeAndDownstreamTimers() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            ChatClientRequest request = new ChatClientRequest(
                new Prompt("Refund deadline?"),
                java.util.Map.of()
            );
            ChatClientResponse response = mock(ChatClientResponse.class);
            CallAdvisorChain chain = mock(CallAdvisorChain.class);

            when(chain.nextCall(any(ChatClientRequest.class)))
                .thenReturn(response);

            var advisor = new PolicyContextTimingAdvisor(registry);
            ChatClientResponse actual = advisor.adviseCall(request, chain);

            assertSame(response, actual);

            var captured = ArgumentCaptor.forClass(
                ChatClientRequest.class
            );
            verify(chain).nextCall(captured.capture());
            assertEquals(
                "v3",
                captured.getValue().context().get("app.policy.version")
            );

            Timer before = registry.find("app.ai.policy.advisor.phase")
                .tag("phase", "before")
                .timer();
            Timer downstream = registry.find("app.ai.policy.advisor.phase")
                .tag("phase", "downstream")
                .timer();

            assertNotNull(before);
            assertNotNull(downstream);
            assertEquals(1L, before.count());
            assertEquals(1L, downstream.count());
        }
    }
}
```

This test invokes the real `adviseCall(...)` on our custom advisor, using a mocked `CallAdvisorChain` to avoid calling a model. It verifies the request forwards with the new context, the response stays intact, and both timers record once. This test **does not prove** Spring AI emits the default `spring.ai.advisor` in a Spring Boot runtime; that requires an integration test with an `ObservationRegistry` and appropriate handlers.

### 18.2. Cases to include in a real test suite

- Outer advisor wraps inner advisors and model; spans show accurate parent–child links.
- Advisor runs once when placed before the tool loop, and multiple times when placed after the tool loop.
- Retrieval/cache short-circuit omits the model span without breaking the trace.
- Downstream chain exceptions terminate the outer advisor timer cleanly with outcome/error.
- Streaming complete/error/cancel outcomes are categorized distinctly.
- When tracing sampling is low, not every request yields a trace while metric counts remain complete.
- Metrics export with the expected names and units in the backend.
- No prompts, PII, secrets, or tool arguments leak unintentionally into tags.

## 19. Common mistakes and fixes

| Mistake | Why it is wrong | Fix |
|---|---|---|
| Summing all advisor durations | Parent spans contain child spans | Inspect nested waterfall |
| Treating RAG advisor duration as VectorStore time | RAG also includes model and processing | Measure vector query separately |
| Subtracting sum of child durations when children run in parallel | Double-counts overlaps | Compute the union of intervals |
| Treating residual wall time as advisor CPU | Includes uninstrumented work and waits | Use a profiler if CPU data is needed |
| Subtracting advisor P95 and model P95 | Distributions may reflect different runs | Compute per-run difference then take P95 |
| Treating advisor count as user count | Tool loops/retries repeat calls | Attach correlation IDs and round numbers |
| Changing order just to make spans look neat | Can alter memory/tool semantics | Re-test full behavior |
| Using Flux creation time as stream duration | No subscription has happened yet | Measure along the reactive lifecycle |
| Evaluating partial streams as full answers | Incomplete response data | Tag partial/cancel and score separately |
| Adding custom metrics duplicating `spring.ai.advisor` | Wastes telemetry cost | Measure only distinct meaningful phases |
| Calling the model timer "GPU time" | Includes network, SDK, and queueing | Check provider metrics if available |
| Using trace ID or question text as metric tags | Cardinality explosion and PII leak | Finite tags; details in traces/reports |
| Optimizing advisor duration without checking quality | May drop crucial RAG evidence | Evaluate factuality/relevance in parallel |

## 20. Practice exercises

### Exercise 1 — Computing nested durations

A `ChatClient` takes 1,200 ms; `MemoryAdvisor` takes 1,150 ms; `RagAdvisor` takes 1,000 ms; `ChatModel` takes 750 ms. Can you sum these to 4,100 ms?

**Answer:** No. These are nested intervals; the request still took around 1,200 ms at the `ChatClient` boundary. Nor can you deduce that retrieval alone took 250 ms while other work happens inside `RagAdvisor`.

### Exercise 2 — Two overlapping child spans

Parent span `[0,1000]`, child A `[100,700]`, child B `[400,900]`. How much of the parent is uncovered by children?

**Answer:** The union of children is `[100,900]`, length 800; the remaining uncovered portion is 200 ms. Do not subtract `600 + 500`.

### Exercise 3 — P95 cannot be subtracted directly

Advisor P95 = 2.1 s, model P95 = 1.4 s. Can you assert non-model P95 = 0.7 s?

**Answer:** No. You must match per run, handle child spans properly, and compute percentiles over the resulting per-run values.

### Exercise 4 — Tool loop increases counts

A user sends one question, `ToolCallingAdvisor` runs two rounds, and `RagAdvisor` sits inside the loop. How many `RagAdvisor` spans may appear?

**Answer:** Potentially two, or another count depending on the actual loop path and short-circuits. Never substitute `RagAdvisor` count for user request count.

### Exercise 5 — When vector queries are not the culprit

`RagAdvisor` = 1.8 s, `VectorStore` query = 70 ms, model = 1.5 s. Can you treat the vector store as the main bottleneck?

**Answer:** There is no basis for that from these numbers. The model accounts for most of the observed elapsed time; inspect traces for the remaining intervals and verify context.

### Exercise 6 — Cancelled stream

A subscriber receives two chunks and cancels. Why can advisor duration not replace answer quality evaluation?

**Answer:** Duration measures execution time; truncated output is not a complete answer. Classify as cancelled and use a dedicated rubric for partial outputs if you choose to evaluate them.

### Exercise 7 — Optimizing RAG while pass rate drops

After reducing RAG advisor duration from 1.5 s to 0.9 s, factuality pass rate drops from 95% to 82%. Was the optimization successful?

**Answer:** You cannot judge solely from latency. Inspect actually retrieved sources, final context, dataset, rubric, judge version, and regressed cases.

## 21. Checklist before publishing an advisor latency chart

- [ ] Verified exact Spring AI/Boot/Micrometer versions and actual metric names?
- [ ] Understood `spring.ai.advisor` is inclusive time, not self CPU?
- [ ] Know `getOrder()` and parent–child structure of the chain?
- [ ] Avoided summing nested spans or overlapping child spans?
- [ ] Avoided subtracting two P95s to infer remaining P95?
- [ ] Accounted for recursive advisors and model/tool rounds?
- [ ] Distinguished ChatClient vs. ChatModel vs. VectorStore vs. Tool observations?
- [ ] For streams, separated subscription, complete, error, and cancel?
- [ ] Handled traces with missing spans, sampling, or lost context?
- [ ] Ensured any custom timers have clear, non-redundant boundaries?
- [ ] Held datasets and versions constant before comparing performance?
- [ ] Evaluated relevance/factuality/tool correctness alongside latency?
- [ ] Separated model generation usage/cost from judge usage/cost?
- [ ] Kept metric tags finite-cardinality and free of PII?
- [ ] Secured Prometheus/Actuator endpoints and application traces/logs?

## 22. Summary and references

The key takeaway when reading Spring AI observability is that **an advisor's duration includes the steps executing inside it**. A memory advisor can wrap RAG; RAG can wrap vector retrieval and model calls; a tool loop can re-invoke part of the chain. Consequently, figures across multiple observations **are not independent quantities that can be summed** into total latency.

For accurate analysis, start with per-run traces, inspect parent/child links, start/end intervals, and overlaps; measure critical steps such as `VectorStore`, `ChatModel`, tools, rerankers, and prompt processing separately. For streaming, distinguish complete/error/cancel and incomplete text. Finally, correlate telemetry with quality criteria and cost to avoid optimizing into "fast but wrong".

**Official sources:**

1. [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/): confirms `spring.ai.advisor` includes inner advisors; name/order attributes, model, tool, and vector observations.
2. [Spring AI 2.1.0 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): advisor chain, `getOrder()`, before/after relationships, and writing advisors.
3. [Spring AI — Metrics Reference](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): timer naming, means, histograms, and token usage metrics. Snapshot URLs must be checked against your deployed stable release.
4. [Spring AI — Recursive Advisors](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html): `ToolCallingAdvisor`, `copy(after)`, and downstream loops.
5. [Spring AI — Writing an Advisor](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): custom `CallAdvisor` / `StreamAdvisor` / `BaseAdvisor` and request context.
6. [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): terminal operations, streaming, and advisor configuration.
7. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) and [Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer, tracing/exporters, histograms, and sampling.

*Timing tables, charts, interval-math examples, and `app.ai.*` metrics in this lesson are teaching illustrations. In production, verify measurement boundaries, trace completeness, token/cost data, and quality on real datasets before making decisions.*
