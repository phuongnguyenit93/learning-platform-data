# Choosing Counter, Timer, Distribution Summary, and Gauge

A Spring AI application might answer accurately yet be too slow, pick the right tool yet call it repeatedly, or produce a RAG response that looks relevant yet lacks evidence from documents. When implementing quality evaluation, we cannot look at a single indicator like "successful request count" to know the root cause. We must choose the right **metric type**, **unit**, **observation point**, and **denominator** for each question.

For example, "how many evaluations failed?" requires **event counting**; "what is the p95 tool execution duration?" requires **duration measurement**; "how many documents does each RAG turn retrieve?" requires **size distribution observation**; and "how many tasks are currently processing?" requires **reading state at the time of observation**. Those four needs correspond to Micrometer's **counter**, **timer**, **distribution summary**, and **gauge**.

This lesson belongs to the **Metric Design** chapter in the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The content focuses on how to use metrics to evaluate datasets, relevance, fact checking, RAG flows, and tool calling; while connecting metrics with traces, cost, and latency to detect quality regressions across prompt, model, and pipeline versions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Choose the right **Counter**, **Timer**, **DistributionSummary**, or **Gauge** type based on the meaning of the data to be measured.
2. Explain why a counter only increments, a timer measures duration and count, a summary measures value distributions, and a gauge reflects instantaneous state.
3. Design metric names, units, and tag sets with bounded cardinality, without putting sensitive data or individual IDs into labels.
4. Record Spring AI evaluation results per case, measure tool/RAG latency, token counts, retrieved document counts, and in-flight task counts.
5. Use histograms, percentiles, ratios, and proper denominators to analyze quality and p50/p95.
6. Write a Java class using **Micrometer** to emit all four meter types, integrated at the observation boundary of a Spring AI application.
7. Combine metrics with traces, logs, and oracles to explain regression errors without over-interpreting aggregated numbers.

## 2. Four Meter Types Answer Four Different Questions

| Meter type | Typical question | Input value | Characteristics |
| --- | --- | --- | --- |
| **Counter** | How many events occurred? | Positive increment, usually 1 | Only increases over the meter's lifetime; may reset on process restart |
| **Timer** | How long did each operation take? | A non-negative duration | Tracks sample count and total duration; configurable histogram/percentile |
| **DistributionSummary** | What is the distribution of sizes/scores? | A non-negative numeric value | Tracks count, total amount, max depending on registry and configuration |
| **Gauge** | How many exist now or what is the instantaneous state? | Value read from a changing object | Can increase/decrease; only observed at scrape/poll time |

Corresponding examples in a RAG application:

| Event or data | Appropriate type | Suggested metric name |
| --- | --- | --- |
| Number of evaluation cases classified as PASS, FAIL, INCONCLUSIVE | Counter with verdict tag | ai.eval.case.completed |
| Execution time of a tool call | Timer | ai.tool.execution.duration |
| Number of chunks/documents returned per retrieval | DistributionSummary | ai.rag.documents.retrieved |
| Number of RAG queries currently processing at read time | Gauge | ai.rag.inflight |
| Number of input tokens per model turn | DistributionSummary | ai.model.input.tokens.per.request |
| Number of backend errors that occurred | Counter with error_class | ai.tool.execution.errors |
| End-to-end time to answer | Timer | ai.request.duration |
| Relevance score of each evaluated sample, in the range 0–1 | DistributionSummary | ai.eval.relevance.score |
| Number of tasks waiting in the evaluation queue | Gauge | ai.eval.queue.depth |

**The names in the table are evaluation system recommendations**, not a default list of meters that Spring AI is required to emit. During integration, check which meters the framework already provides to avoid duplicate recording.

### Selection Diagram

~~~mermaid
flowchart TD
    A["Need to measure a property"] --> B{"Is it current state?"}
    B -->|Yes| G["Gauge: queue depth, in-flight"]
    B -->|No| C{"Is it execution duration?"}
    C -->|Yes| T["Timer: model/tool/RAG latency"]
    C -->|No| D{"Is it the number of event occurrences?"}
    D -->|Yes| E["Counter: PASS/FAIL, errors, retries"]
    D -->|No| F{"Is it a value with a per-sample distribution?"}
    F -->|Yes| S["DistributionSummary: tokens, document count, score"]
    F -->|No| H["Redefine the quantity and unit"]
~~~

If you want to know the count, magnitude, and duration of an action, you may need **multiple perspectives**, but do not create functionally duplicate metrics if a single meter already provides that data.

## 3. Counter — Counting Events That Have Occurred

**Counter** fits discrete, cumulative events, for example:

- A case in the evaluation dataset was graded PASS.
- A case was graded FAIL due to a fact-checking error.
- A tool call failed because of a backend timeout.
- An action was denied due to insufficient permissions.
- A retry was executed.

A Counter can increment by 1 or a positive amount. Do not use it to represent "there are currently 3 waiting requests", because that state can decrease.

### 3.1. Use One Metric with Status Tags

Instead of creating three separate metric names, you can use:

~~~text
ai.eval.case.completed{case_type="rag", verdict="pass"}          +1
ai.eval.case.completed{case_type="rag", verdict="fail"}          +1
ai.eval.case.completed{case_type="rag", verdict="inconclusive"}  +1
~~~

For a defined set of cases, increment **only one verdict per final grading**. If the same case is re-graded by an evaluator, decide whether that is **a new run** or **an update to an old result**; counters have no mechanism to delete an already counted event.

If post-hoc label corrections are needed for an older evaluation run, store the canonical results in a queryable data table and **re-aggregate reports**, rather than silently decrementing a counter. Counters are for tracking real-time event streams, not a mutable historical database.

### 3.2. Distinguish Count from Rate

A cumulative counter shows the number of events since the process/meter was initialized. When you need to view **the rate over 5 minutes**, the metrics query system computes rate/increase over a time window and handles counter resets.

For example, the total PASS count after 2 hours does not by itself tell you if the system just degraded in the last 5 minutes. Comparing PASS/FAIL over time windows and **within the same task group** is more useful.

### 3.3. Do Not Double-Count an Action

A Timer already records the count of completed samples. If you only want to know "how many times the tool completed" and "how long it took", a Timer may suffice. Only create a separate Counter if you need a **different business semantic**, for example:

- Number of times the model **proposed** a tool — not equal to the number of times the handler executed.
- Number of backend operations **accepted** — not equal to the number of tool calls.
- Number of effects **completed and verified** — not equal to the number of HTTP 200 responses.

Every counter must have a **clear increment point** to avoid double-counting from retries, parallel execution, or duplicate instrumentation.

## 4. Timer — Measuring Duration and Latency Distribution

**Timer** is used to record the duration of an operation: a model call, a tool execution, a retrieval step, an evaluation round, or end-to-end response time. A Timer typically provides **observation count**, **total duration**, along with configured statistics and histograms, depending on the backend.

Example:

~~~text
Tool call search_internal_policy:
  duration = 120 ms
Tool call get_order_status:
  duration = 45 ms
Model call synthesizing the answer:
  duration = 800 ms
End-to-end:
  duration = 1090 ms
~~~

Do not mechanically add 120 + 45 + 800 to produce end-to-end latency if there is parallel processing, network wait, memory loading, or other waiting time. **Measure each boundary with the appropriate clock**.

### 4.1. Choose Start and End Points

| Latency type | Start | End |
| --- | --- | --- |
| Model request latency | Request sent to model/provider | Final result of request received per contract |
| Tool execution latency | Dispatcher begins executing tool | Handler/backend returns result or error |
| Retrieval latency | Retrieval begins | Document list fully received |
| Answer latency | User request received | Response finished streaming/emitting to user |
| Business completion latency | Backend accepts business request | Business state verified as completed |
| Evaluation latency | Case execution/grading begins | Case verdict recorded |

Especially with streaming, **time to first token** and **time to full response** differ. For queued tasks, **ACCEPTED** and **COMPLETED** also differ. Metric names must reflect the measurement boundary.

### 4.2. Measure Error Cases Too

If you only call the Timer on success, p95 can look artificially good because the slowest timeout cases are excluded from measurement. You must record duration in a **finally** branch and use a controlled set of outcome tags:

~~~text
ai.tool.execution.duration{tool_family="retrieval", outcome="success"}
ai.tool.execution.duration{tool_family="retrieval", outcome="error"}
ai.tool.execution.duration{tool_family="retrieval", outcome="timeout"}
~~~

If a request is cancelled and has no completion event, you need a dedicated policy: record duration up to the cancellation point with a **cancelled** label, or mark as a missing sample. Do not turn an unobservable hanging request into a 0 ms sample.

### 4.3. Mean, p50, and p95 Answer Different Questions

- **Mean latency:** total duration / sample count; sensitive to outliers and long tails.
- **p50:** the midpoint of the distribution; describes the typical case.
- **p95:** 95% of samples have duration not exceeding this level (per the configured percentile estimation method); reflects the slow tail.
- **Max:** largest duration observed within the appropriate statistical window; not an all-time maximum by default.

Hypothetical example: nine requests take 100 ms and one request takes 4,000 ms. The mean is **490 ms**, yet the typical case remains around 100 ms. You must inspect both the distribution and percentiles to understand the slow-tail experience; with only 10 samples, p95 estimates can be unstable.

### 4.4. Histograms and Multi-Instance Aggregation

When you need to compute p95 across **multiple instances**, histogram buckets can be summed along valid dimensions before estimating quantiles. Percentiles computed separately on each instance **cannot be averaged or summed directly** to obtain a system-wide p95.

Enabling histograms increases time-series count, storage cost, and scrape overhead. Enable them only for Timers that are critical for SLOs or latency investigation, and design buckets/value boundaries suitable for the measurement domain.

## 5. DistributionSummary — Per-Sample Magnitude Distribution

**DistributionSummary** fits when each event produces a **non-duration numeric value**, such as:

- Number of documents or chunks returned by the retriever in one retrieval.
- Number of input/output tokens reported by the provider per model request.
- Payload size in bytes.
- Relevance or factual correctness score normalized to a **non-negative** value, such as 0–1.
- Number of tool steps per trajectory if the goal is the step-count distribution.

Example:

~~~text
RAG retrieval #1 -> 3 documents
RAG retrieval #2 -> 8 documents
RAG retrieval #3 -> 2 documents
RAG retrieval #4 -> 7 documents
~~~

DistributionSummary lets you inspect **count**, **total**, **mean = total/count**, and, when configured, histograms or percentiles of document counts. A Counter only counting four retrievals would not reveal how many documents those retrievals returned.

### 5.1. Using Summary for Evaluation Scores

Suppose an evaluator grades relevance over a document set:

~~~text
0.92, 0.85, 0.30, 0.75, 0.88
~~~

Record each score into a DistributionSummary with a defined unit/range. You can then compute the average or inspect the low-score distribution. However, be careful:

1. **Score definition:** what does 1.0 represent, and what does 0.0 represent?
2. **Comparability:** only compare scores using the same rubric and evaluator version.
3. **Missing samples:** cases that cannot be graded must be counted separately; do not record a default score of 0 if it is not a true result.
4. **Masking risk:** a high relevance score does not guarantee the absence of factual errors or data leakage.
5. **Out-of-range values:** block/reject/log invalid data errors rather than silently skewing the distribution.

A summary recording scores does not decide PASS/FAIL by itself. If the product requires **relevance ≥ 0.80** and **no severe fact-checking errors**, an oracle must apply that rule and then **count the verdict using a Counter**.

### 5.2. Cumulative Tokens vs. Per-Request Tokens

Two valid measurements answer different questions:

| Question | Suggested metric type |
| --- | --- |
| How many total input tokens have been consumed? | Counter incremented by reported token count, or total from Summary |
| How many input tokens did each request use? | DistributionSummary |
| How many tokens are still allowed for the current request? | Gauge only if a real state source exists; usually better as separate quota telemetry |
| How long did the model call take? | Timer |

If both a total-token Counter and a per-request token Summary are recorded, state the rationale and ensure both measurement points cover the same sample set; otherwise, numbers can conflict if one flow is missed.

### 5.3. Distinguishing Summary from Timer

Timer handles **time units** and duration accounting. DistributionSummary handles **non-duration value magnitudes**. Do not use a Summary to record milliseconds just to avoid Timer; you lose unit semantics and specialized duration measurement utilities.

## 6. Gauge — Instantaneous State Snapshot

**Gauge** fits values that can go up or down over time:

- Number of currently running requests/tool calls.
- Queue depth of evaluation cases.
- Number of active RAG sessions.
- Number of asynchronous tasks currently PENDING, if a reliable source exists.
- A current resource level, such as cache utilization ratio, per contract.

~~~text
09:00:00  in-flight tool calls = 2
09:00:05  in-flight tool calls = 6
09:00:10  in-flight tool calls = 1
~~~

A Gauge does **not** tell you how many total requests arrived during that interval. A very brief burst can occur between two scrapes and go unrecorded. To know how many calls completed, use a Counter or a Timer's sample count.

### 6.1. Bind the Gauge to a Strongly Held Object

Micrometer typically tracks the object used to read a gauge through a reference that can be garbage-collected if not kept alive properly. Therefore:

- Keep an **AtomicInteger/AtomicLong** or state object with a sufficiently long lifetime.
- Register the gauge once; do not re-register on every request.
- Increment on start and decrement in **finally** when the task finishes.
- For asynchronous processing, decrement when the work actually finishes, not immediately after enqueuing.

If the gauge target object is garbage-collected or updated improperly, measurements can be lost or wrong.

### 6.2. Gauge Does Not Replace Historical State

Do not read a **queue depth = 0** gauge and conclude all previous requests succeeded. The queue might be empty because tasks failed, were cancelled, or never entered the queue. You need a Counter for outcomes and, if needed, queries against logs/the source of truth for each operation.

## 7. Metric Selection Matrix for Spring AI Evaluation

For a quality evaluation module, metrics should be organized by layer:

| Layer | Quantity | Recommended meter | Notes |
| --- | --- | --- | --- |
| Dataset/evaluation | Graded cases by PASS/FAIL/INCONCLUSIVE | Counter | One final verdict per case run |
| Dataset/evaluation | Relevance score per case | DistributionSummary | Keep consistent rubric and score range |
| Dataset/evaluation | Time to grade one case | Timer | Record errors/waits too |
| Dataset/evaluation | Cases waiting to be graded | Gauge | Instantaneous snapshot |
| Chat/model | Model response duration | Timer | Clear first-token/full-output boundary |
| Chat/model | Input/output tokens per request | DistributionSummary | Use actual usage, do not assume |
| Chat/model | Provider errors by group | Counter | Bounded error_class labels |
| Tool calling | Tool execution duration | Timer | Do not conflate model tool request with execution |
| Tool calling | Tool requests blocked by permissions | Counter | Record at the dispatcher |
| Tool calling | Currently running tools | Gauge | Increment/decrement aligned with lifecycle |
| Tool calling | Tool calls per trajectory | DistributionSummary | Do not equate multiple calls with errors |
| RAG | Documents returned per retrieval | DistributionSummary | Can be 0 |
| RAG | Retrieval duration | Timer | Group by retriever type if needed |
| RAG | Times with no qualifying sources | Counter | Define "no sources" clearly |
| RAG | Groundedness/fact-checking score | DistributionSummary or verdict Counter | Numeric score differs from pass rate |
| Business | Verified completed transactions | Counter | Do not rely solely on ACCEPTED |
| Business | Time to completed outcome | Timer | Can be longer than model time |
| Business | Operations still PENDING | Gauge | Read from a reliable state source |
| Cost | Estimated cost per request | DistributionSummary | Only when reliable pricing/usage exists |

**Know the observation level:** an evaluation case can consist of multiple model requests, multiple tool calls, and one final result. You cannot use the number of model requests directly as the denominator for the evaluation case success rate.

### Example of a RAG + Tool Calling Journey

A user asks: "Check the status of order A123 and explain the return process under the current policy."

In a hypothetical run:

1. The model proposes checking the status of A123.
2. The tool fetches the order in 65 ms, status SHIPPED.
3. RAG retrieves 5 document chunks in 130 ms.
4. The evaluator scores groundedness at 0.88.
5. The model returns the complete answer 1.1 seconds after receiving the request.
6. The oracle verifies content and permissions, resulting in PASS.

Appropriate meters could record:

~~~text
Timer ai.tool.execution.duration{tool_family="order",outcome="success"}
  -> sample 65 ms

Timer ai.rag.retrieval.duration{source_family="policy",outcome="success"}
  -> sample 130 ms

DistributionSummary ai.rag.documents.retrieved{source_family="policy"}
  -> sample 5

DistributionSummary ai.eval.groundedness.score{case_type="rag"}
  -> sample 0.88

Counter ai.eval.case.completed{case_type="rag_tool",verdict="pass"}
  -> +1

Timer ai.request.duration{route_family="assistant",outcome="success"}
  -> sample 1100 ms
~~~

Do not sum those durations and claim that is the end-to-end time; phases may interleave or run in parallel. Also do not treat a score of 0.88 as PASS without defining thresholds and other invariants.

## 8. Naming Metrics, Units, and Tags

Meter design consists of **name + type + unit + tag set + recording point**. If any component is missing, the metric can be very hard to read or easily misleading.

### 8.1. Names Clearly State What Is Measured

Some suggested names:

~~~text
ai.eval.case.completed          Counter
ai.eval.relevance.score         DistributionSummary
ai.tool.execution.duration      Timer
ai.rag.documents.retrieved      DistributionSummary
ai.tool.inflight                Gauge
~~~

Micrometer has a backend-specific **naming convention** mechanism. For example, dot-separated names may be converted to underscores in Prometheus, and Timers may use a seconds suffix. **Do not rely on a fixed exported string name** without checking the exporter and library version.

Use clear units:

- Duration: record using the Timer API with **Duration** type or a Timer-managed time unit.
- Token count: unit **tokens**.
- Document count: unit **documents** or **items** depending on contract.
- Bytes: unit **bytes**.
- Score 0–1: state clearly that it is a **dimensionless score/range**, not a 0–100 percentage.
- Cost: specify the currency, e.g., USD; use separate metrics or a bounded currency tag if multiple currencies are needed—never sum different currencies.

### 8.2. Tags Must Be Bounded and Meaningful

Useful tags:

| Tag | Example values | Meaning |
| --- | --- | --- |
| case_type | rag, tool, multi_turn | Evaluation case group |
| verdict | pass, fail, inconclusive | Oracle result |
| tool_family | retrieval, order, payment, other | Tool group |
| outcome | success, error, timeout | Execution result |
| environment | test, staging, production | Environment |
| model_family | family_a, family_b | Model family if values are manageable |
| error_class | auth, validation, transient, business | Bounded error category |

**Do not use directly:** user ID, order ID, conversation ID, tool call ID, raw prompt, document ID, or trace ID as metric tags. They can create millions of combinations and contain sensitive information. Put them in controlled traces/logs and link by reference.

### 8.3. Cardinality Grows Multiplicatively

Suppose a Timer has:

- 5 `tool_family` values.
- 4 `model_family` values.
- 3 `outcome` values.
- 2 environments.

The number of tag combinations can be **5 × 4 × 3 × 2 = 120** before counting histogram series or other labels. If you add a **user_id** tag with 100,000 values, the metrics system can become unmanageable.

Before adding a tag, ask: **"Is there a specific operational query that will use this dimension?"**. If you only need to diagnose an individual request, traces are better than metrics.

## 9. Java Example with Micrometer: Using All Four Meter Types

The following example can be placed at the **observation boundary of a Spring AI application**. It only receives verified events or execution operations supplied by the application; it does not need to rewrite Tool Calling or ChatMemory. The code uses standard Micrometer APIs and avoids creating tags from uncontrolled user data.

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class AiEvaluationMeters {

    public enum Verdict {
        PASS, FAIL, INCONCLUSIVE
    }

    private final MeterRegistry registry;
    private final AtomicInteger inFlightToolCalls =
            new AtomicInteger(0);

    public AiEvaluationMeters(MeterRegistry registry) {
        this.registry = registry;

        // Gauge reads current state; keep the referenced object alive.
        Gauge.builder(
                    "ai.tool.inflight",
                    inFlightToolCalls,
                    AtomicInteger::get)
                .description("Number of executing tool calls")
                .register(registry);
    }

    // Accept only a bounded set of tool families.
    private static String normalizeToolFamily(String family) {
        return switch (family) {
            case "retrieval", "order", "payment" -> family;
            default -> "other";
        };
    }

    private static String normalizeCaseType(String type) {
        return switch (type) {
            case "rag", "tool", "rag_tool", "multi_turn" -> type;
            default -> "other";
        };
    }

    // Wrap synchronous tool call to measure duration and in-flight count.
    public <T> T observeToolCall(
            String toolFamily,
            Callable<T> operation
    ) throws Exception {
        String family = normalizeToolFamily(toolFamily);
        Timer.Sample sample = Timer.start(registry);
        inFlightToolCalls.incrementAndGet();
        String outcome = "success";

        try {
            return operation.call();
        } catch (Exception ex) {
            outcome = "error";
            throw ex;
        } finally {
            // Timer still records a sample when an exception occurs.
            sample.stop(
                    Timer.builder("ai.tool.execution.duration")
                            .description("Executed tool latency")
                            .tag("tool_family", family)
                            .tag("outcome", outcome)
                            .publishPercentileHistogram()
                            .register(registry)
            );
            inFlightToolCalls.decrementAndGet();
        }
    }

    // Call only when the final grading result of a case has been determined.
    public void recordEvaluationResult(
            String caseType,
            Verdict verdict
    ) {
        Counter.builder("ai.eval.case.completed")
                .description("Completed evaluation cases by verdict")
                .tag("case_type", normalizeCaseType(caseType))
                .tag("verdict", verdict.name().toLowerCase(
                        java.util.Locale.ROOT))
                .register(registry)
                .increment();
    }

    // Record a valid relevance score in the range [0, 1].
    public void recordRelevanceScore(
            String caseType,
            double score
    ) {
        if (!Double.isFinite(score)
                || score < 0.0
                || score > 1.0) {
            throw new IllegalArgumentException(
                    "Relevance score must be between 0 and 1");
        }

        DistributionSummary.builder("ai.eval.relevance.score")
                .description("Relevance score per evaluated sample")
                .tag("case_type", normalizeCaseType(caseType))
                .register(registry)
                .record(score);
    }

    // Record the number of documents returned per retrieval.
    public void recordRetrievedDocuments(
            String sourceFamily,
            int documentCount
    ) {
        if (documentCount < 0) {
            throw new IllegalArgumentException(
                    "Document count must be non-negative");
        }
        String source = switch (sourceFamily) {
            case "policy", "orders", "knowledge" -> sourceFamily;
            default -> "other";
        };

        DistributionSummary.builder("ai.rag.documents.retrieved")
                .description("Documents returned per retrieval")
                .baseUnit("documents")
                .tag("source_family", source)
                .register(registry)
                .record(documentCount);
    }
}
~~~

### 9.1. Using with the Evaluator

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

var registry = new SimpleMeterRegistry();
var meters = new AiEvaluationMeters(registry);

// Simulated operation already present in the application.
String toolResult = meters.observeToolCall(
        "retrieval",
        () -> "Retrieved policy-v2026");

meters.recordRetrievedDocuments("policy", 5);
meters.recordRelevanceScore("rag", 0.88);

// Mark PASS only after the oracle verifies required conditions.
meters.recordEvaluationResult(
        "rag", AiEvaluationMeters.Verdict.PASS);

System.out.println(toolResult);
System.out.println(
        registry.find("ai.eval.case.completed")
                .tag("case_type", "rag")
                .tag("verdict", "pass")
                .counter()
                .count()
);
~~~

The example uses **SimpleMeterRegistry** to demonstrate the API in a Java process; it does not configure a production exporter. In Spring Boot, you normally use the **MeterRegistry** configured/injected by the application. Spring AI and Spring Boot may already emit some model/tool metrics; before adding custom meters, check for semantic and naming overlap.

### 9.2. Intentional Design Choices in the Code

- **Counter** increments only when **a final grading result** is recorded; a re-run case is treated as a new evaluation run and must store its run ID outside metrics.
- **Timer** records duration on both success and failure, not only on normal return.
- **DistributionSummary** accepts 0–1 relevance scores and per-retrieval document counts; out-of-range values are rejected.
- **Gauge** holds an **AtomicInteger** as the state of currently running synchronous tools; it does not re-register each time a tool starts.
- **Tags** use bounded categories, avoiding user IDs, raw queries, or arbitrary tool names as labels.

### 9.3. Limitations of the Example

1. The Timer wrapper only demonstrates **synchronous tools**; asynchronous work must be measured until the Future/Publisher or task actually completes per contract.
2. The outcome label only distinguishes success/error; it can be extended to timeout/cancelled with a bounded error taxonomy.
3. The example enables histograms on every tool_family/outcome combination; in a real system, consider cost, buckets, and data volume before enabling broadly.
4. A handler's RETURN does not mean the business operation is COMPLETED. Measuring business completion time requires a separate Timer and an appropriate source of truth.
5. The relevance score Summary only records the value distribution; an independent oracle must determine PASS/FAIL/INCONCLUSIVE.
6. The meter class does not by itself provide context, permissions, idempotency, RAG evaluation, or tool-call verification; those are responsibilities of other components.

## 10. Configuring Histograms, Percentiles, and SLO Targets

Not every meter needs a detailed distribution. Before enabling histograms, ask:

1. Are we optimizing the **average value** or a **tail threshold** like p95?
2. Do we need to aggregate across multiple instances/pods?
3. Which buckets are genuinely useful for the measurement domain?
4. Does the cardinality from tags and bucket counts fit within the storage budget?

Example target expectations for tool execution:

~~~text
Illustrative operational targets:
  p95(tool duration) < 800 ms
  error rate          < 1%

Grouped by:
  tool_family = retrieval | order | payment | other
  outcome     = success | error | timeout
~~~

These thresholds are only examples, **not default Spring AI SLOs**. For payment tools, reasonable latency or error budgets can be completely different from retrieval.

### Client-Side Percentiles and Histograms

Some backends allow systems to emit **client-side percentiles directly**; these can be useful per instance but **cannot be aggregated by summing/averaging**. Histogram buckets allow systems like Prometheus to compute a quantile estimate from merged sample counts.

If the distribution shifts or requests from a very slow group increase, system-wide p95 can differ drastically from any single instance's p95. Never apply an average formula to two percentiles.

### Computing Ratios from Counters

Suppose a dataset has 100 cases; results:

- PASS = 70
- FAIL = 20
- INCONCLUSIVE = 10

We have:

\[
\text{Coverage} = \frac{70+20}{100} = 90\%
\]

\[
\text{Pass rate on gradable cases}
= \frac{70}{70+20} \approx 77.8\%
\]

\[
\text{Verified success on full dataset}
= \frac{70}{100} = 70\%
\]

The two success rates answer different questions; state the **denominator and how INCONCLUSIVE cases are handled**. If all INCONCLUSIVE cases are dropped from the denominator while coverage drops sharply, the pass rate can appear artificially higher.

Do not use a "currently PASS cases" gauge if you actually want to know how many PASS evaluation results occurred over time.

## 11. Metric Query Examples

In a Prometheus environment, metric names and suffixes may be transformed by Micrometer according to naming conventions. The expressions below **only illustrate query thinking**; verify the actual series names on your deployed exporter version.

### PASS Evaluation Case Rate

~~~promql
sum(rate(ai_eval_case_completed_total{verdict="pass"}[5m]))
~~~

### PASS Ratio Over Decidable Cases

~~~promql
sum(rate(ai_eval_case_completed_total{verdict="pass"}[5m]))
/
sum(rate(ai_eval_case_completed_total{verdict=~"pass|fail"}[5m]))
~~~

Division must handle a **zero denominator** and inspect `case_type` and `environment` dimensions before aggregating. Do not compare ratios between two runs with different case distributions without normalizing.

### p95 Tool Latency from Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, tool_family) (
    rate(ai_tool_execution_duration_seconds_bucket[5m])
  )
)
~~~

This expression requires histogram buckets to be enabled and exported. The result unit in this example is **seconds**. If bucket series are absent or the metrics provider uses different conventions, adjust the query to match actual data.

### Average Documents Retrieved per Turn

~~~promql
sum(rate(ai_rag_documents_retrieved_documents_sum[5m]))
/
sum(rate(ai_rag_documents_retrieved_documents_count[5m]))
~~~

The series name depends on how the exporter handles **baseUnit("documents")**. When unsure, inspect the exported series directly rather than guessing names. A Summary must have **both count and total amount** to compute an average.

### In-Flight Tasks

~~~promql
sum(ai_tool_inflight)
~~~

A Gauge may miss very brief bursts between two scrapes. Do not sum a gauge over time as a counter; if you need started or completed request counts, design an appropriate meter.

## 12. Connecting Metrics with Traces, Logs, and Business Evidence

**Metrics** answer "how many, how fast or slow, what is the distribution?". **Traces** answer "which steps did a specific request go through?". **Logs/audits** can provide error codes and durable events. **Oracles** determine whether the outcome meets the business contract.

~~~mermaid
flowchart TD
    A["Evaluation case: case_id, run_id"] --> B["Spring AI model + tool/RAG"]
    B --> C["Metric events: counter/timer/summary/gauge"]
    B --> D["Trace: model turn, tool call, retrieval"]
    B --> E["Backend/source of truth"]
    E --> F["Oracle: PASS/FAIL/INCONCLUSIVE"]
    D --> G["Investigate failed cases"]
    F --> G
    C --> H["Dashboard: quality, latency, usage"]
    G --> H
~~~

For example, a dashboard shows **p95 retrieval tool latency increased from 300 ms to 900 ms**, while the PASS rate dropped. These metrics suggest a potential retrieval issue, but **do not prove causality**. You need to inspect traces of failing cases:

1. Did the model pick the same tool and correct arguments?
2. Was the added latency in the handler, database, vector store, or model?
3. Were retrieved documents sufficiently relevant and of the right version?
4. Did the oracle FAIL due to missing evidence or because the model misinterpreted the result?
5. Did prompt/model/index configurations change at the same time?

Traces may be sampled, so **a missing span does not mean no action occurred**. When critical events cannot be observed, the evaluator may need an **OBSERVABILITY_GAP/INCONCLUSIVE** label.

### Avoid Putting Private Data into Metrics

Tool arguments and RAG documents can contain sensitive information. Never put verbatim prompts, order numbers, customer IDs, emails, or internal policy content into tags. For detailed traces that must be stored, apply proper access controls, data minimization, reference IDs, and retention limits. **Trace IDs** are for individual correlation in logs/traces, not per-request metric tags.

## 13. When Can Evaluation Metrics Be Wrong or Misleading?

### 13.1. Using Different Inputs to Compare Two Versions

One version runs mostly easy RAG questions, while the other runs mostly hard ones. The overall PASS rate does not reflect the model difference.

**Fix:** use the same dataset, fixtures, and oracle; if case sets differ, stratify by `case_type` and report the shift.

### 13.2. Recording a Verdict on Every Retry

A case that transiently fails and then succeeds on retry is counted as both FAIL and PASS when the report expects **one final result per run**.

**Fix:** count retries/tool attempts in a separate metric, and record the final result only after the oracle decides.

### 13.3. Measuring Latency Only for Successful Cases

Long timeout requests are excluded, making p95 appear to drop even though users experience worse performance.

**Fix:** record the Timer in `finally`, distinguish success/error/timeout, and report the error rate.

### 13.4. Using a Gauge to Count Requests

An in-flight gauge drops back to 0 after requests finish; reading that as "processed requests = 0" is wrong.

**Fix:** use a Counter or a Timer's sample count for completed events.

### 13.5. Using a Counter to Track Queue Depth

Queue depth rises and falls, whereas a Counter only increases; it cannot reflect current state.

**Fix:** use a Gauge reading the actual element count, keeping a live object reference.

### 13.6. Recording Unknown Scores as 0

An evaluator lacks sources to grade relevance, yet code records 0, dragging down the mean when the real issue is lack of observation.

**Fix:** do not record a fake score sample; increment an INCONCLUSIVE verdict Counter or corresponding missing-source error.

### 13.7. Creating Tags per Prompt or User

Every question creates a new time-series combination, overloading the metrics backend and risking data exposure.

**Fix:** group with bounded categories such as `case_type`, `tool_family`, `outcome`; use traces/logs for individual IDs.

### 13.8. Averaging p95 Across Multiple Instances

The average of individual p95 values does not equal the p95 of the entire sample set.

**Fix:** configure histograms and aggregate buckets before estimating percentiles, if the backend supports it.

### 13.9. Equating a Tool Returning 200 with Business Success

A tool returns HTTP 200 for creating a refund request, yet the funds remain PENDING.

**Fix:** separate Counters/Timers for tool execution from Counters/Timers for **verified business outcomes**.

## 14. Choosing Metrics by Regression Investigation Question

| Question | Metrics to check first | What additional evidence is needed? |
| --- | --- | --- |
| Does the new model call tools more often? | Summary of tool calls/trajectory, model/tool Timer | Trajectory traces and stop oracle |
| Did a tool become slower? | Timer by tool_family, p95 histogram | Backend spans, errors, timeouts |
| Is RAG returning fewer sources? | Summary of documents/retrieval | Queries, document IDs, relevance |
| Did relevance scores drop? | Score Summary, verdict Counter | Evaluator rubric, document sources, case mix |
| Did fact-checking failure rates increase? | FAIL Counter by error_class | Evidence spans and source of truth |
| Is the system congested? | Queue depth/in-flight Gauge, duration Timer | Queue events, capacity, retries |
| Did costs increase? | Summary of tokens/request and cost/request | Provider usage, model turns, pricing table |
| Are many requests denied permissions? | Auth denied Counter | Auth context and policy changes |
| Are there duplicate side-effect errors? | Duplicate verified Counter, attempts Summary | Operation ID, idempotency, ledger |
| Faster answers but lower quality? | Response Timer and evaluation verdict Counter | Traces/responses and oracle |

Metrics are only a **starting point**. You cannot fix fact-checking errors by tuning histograms, nor conclude the model is wrong from a high queue gauge alone. Always locate the first event that deviates from the contract in traces and ground-truth data.

## 15. Workflow for Designing Metrics for a Spring AI Module

A workflow a development team can follow:

1. **List quality goals:** relevance, factual accuracy, correct tool use, outcome, latency, cost, safety.
2. **Choose the unit of observation:** evaluation case, model request, tool call, retrieval, conversation, or business operation.
3. **Write definitions and denominators:** what counts as PASS, completed, timeout, pending; how unverifiable cases are handled.
4. **Select the meter type:** counter for event counts, timer for duration, summary for value distributions, gauge for current state.
5. **Identify recording points:** before/after a tool, when the evaluator emits a verdict, when the backend commits, or when the queue changes.
6. **Design names/units/tags:** bound cardinality and protect sensitive information.
7. **Choose histograms for metrics needing p95:** do not enable indiscriminately without accounting for cost.
8. **Separate traces from metrics:** keep individual IDs in traces/logs, not in labels.
9. **Test with fixtures:** success, error, timeout, no-tool, insufficient permission, and source unavailable cases.
10. **Compare versions on the same dataset:** record prompt/model/pipeline/evaluator versions alongside reports.

### A Complete Metric Specification

~~~yaml
name: ai.eval.case.completed
type: counter
description: Number of cases graded with a final verdict
unit: cases
event: After the oracle finishes grading a case-run
tags:
  case_type: [rag, tool, rag_tool, multi_turn, other]
  verdict: [pass, fail, inconclusive]
invariants:
  - One final result per case-run
  - Do not increment again when retrying an internal tool
  - Do not attach case_id or run_id as a metric tag
notes:
  - Denominator comes from total verdicts over the same case set
  - Track coverage to avoid bias from missing evidence
~~~

This is a **self-designed specification document**, not a configuration file automatically read by Micrometer. When writing code, translate each field into explicit event recording points and managed tags.

### Testing Meter Behavior

| Test case | Expectation |
| --- | --- |
| Three consecutive PASS cases | PASS Counter increases by three |
| One FAIL case retried internally then graded PASS | One final verdict for the case-run; attempts measured separately |
| A tool takes 200 ms then returns an error | Timer adds one 200 ms sample with error outcome |
| A retrieval returns 0 documents | Summary adds one sample of value 0 if retrieval actually ran |
| Two tools start, one tool finishes | In-flight Gauge changes 0 → 2 → 1 |
| Relevance score is missing | Do not record score=0; record INCONCLUSIVE/missing data |
| A new orderId is added | Does not create a new metric time series per orderId |
| Worker/process restarts | Counter may reset; rate queries must account for resets |

## 16. Hands-On Exercise

**Context:** A Spring AI assistant has an order status lookup tool and RAG retrieving policy documents. You need to observe both quality and performance in a test suite.

### Part A — Classify Quantities

Choose the appropriate meter type for each question:

1. How many fact-checking cases were graded FAIL?
2. How long does a tool take from dispatch to returning a result?
3. How many document chunks does each RAG turn insert into the prompt?
4. How many model requests are currently processing?
5. How many output tokens does each model turn consume?
6. How many retries occurred due to rate limits?
7. How are relevance scores distributed across questions?
8. How many refund requests are currently PENDING?

Suggested answers in order: **Counter, Timer, DistributionSummary, Gauge, DistributionSummary, Counter, DistributionSummary, Gauge**. For the last question, a gauge is only appropriate if reading from an authoritative current-state source.

### Part B — Run the Micrometer Example

1. Create the **AiEvaluationMeters** class as shown in the example.
2. Invoke several simulated tools with both successes and errors; verify both branches record to the Timer.
3. Record PASS/FAIL/INCONCLUSIVE results and compare counts against oracle outputs.
4. Record document counts 0, 2, 5, 8 and relevance scores 0.25, 0.65, 0.90.
5. Read the meters from SimpleMeterRegistry to verify sample counts and totals; no production system connection is needed.
6. Write a test case that throws an exception to verify the in-flight Gauge decrements in `finally`.

### Part C — Design a Regression Dashboard

1. Pick a stable set of RAG + tool-calling cases, including cases needing tools, no-tool cases, and insufficient RAG source cases.
2. Report pass rate alongside coverage, Timer p50/p95, documents per turn, tokens per request, and redundant call count.
3. Run two prompt versions with the same dataset and same source snapshot.
4. If p95 increases, pick traces of slow cases to see whether the model, tool, retrieval, or backend is responsible.
5. If relevance drops, distinguish retriever, dataset, and evaluator rubric changes before blaming the model.
6. Define separate alert thresholds for **quality regression** and **operational regression**; do not let one good metric mask permission errors or severe fact-checking failures.

### Self-Check Questions

- Why cannot a Counter be used to store the number of currently running requests?
- Why is a Timer often sufficient to count completed tool calls?
- What is the difference between total token count and per-request token distribution?
- Why is it necessary to record duration for failed cases as well?
- Why cannot you average per-instance p95 values to compute overall p95?
- What happens if raw `user_id` or prompts are used as tags?
- Does a groundedness score of 0.9 prove the answer is factually accurate as of today?
- Why does incrementing the PASS Counter twice for a retried case corrupt the denominator?
- When should a case be graded INCONCLUSIVE instead of recording a relevance score of 0?
- Why must metrics be linked with traces and oracles to find the root cause of regressions?

## 17. Summary

1. **Counter counts events**, suitable for PASS/FAIL, errors, and retries; it cannot represent state that decreases.
2. **Timer measures duration**, while also counting samples; suitable for model, tool, retrieval, and business outcome latencies with clear boundaries.
3. **DistributionSummary measures the magnitude distribution per sample**, such as tokens, document counts, or normalized relevance scores.
4. **Gauge reads instantaneous state**, such as in-flight counts or backlog; it is not a count of past events.
5. **Choose metrics by meaning and denominator**, not by API names or pre-built dashboards. Units, tags, and recording points must be specified.
6. **Do not let metrics mislead:** grade verdicts exactly once, distinguish PENDING from COMPLETED, record failures too, and never turn missing data into a score of 0.
7. **Bound cardinality and protect private data.** Use bounded tags for aggregation, and traces/logs for individual details.
8. **Evaluate quality alongside operations.** Metrics, traces, sources of truth, tokens, cost, and p95 together identify why a new prompt/model/pipeline version is better or worse.

## References

- [Micrometer Reference — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): how to use counters and their relationship with timers.
- [Micrometer Reference — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): measuring duration, statistics, and limits.
- [Micrometer Reference — Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html): measuring distributions of numeric values.
- [Micrometer Reference — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html): instantaneous state and lifecycle of observed objects.
- [Micrometer Reference — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): how histograms and percentiles are published.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): observability data of Spring AI components.
- [Spring AI Reference — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): reference documentation on testing/evaluation approaches in Spring AI; paths and content should be verified against the version in use.

**Version note:** histogram configuration capabilities, metric names produced by exporters, token usage data, and ChatClient/model/tool instrumentation may vary across Spring AI, Micrometer, Spring Boot, and metrics backend versions. Before implementing, check the documentation and actual exported series for the exact library stack in use; the metrics and datasets in this lesson are project-defined examples, not pre-built automatic configurations.
