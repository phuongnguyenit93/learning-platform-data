# Histograms, Percentiles, and How to Read Latency

A Spring AI assistant might respond in 200 milliseconds on most turns, yet occasionally take 8–12 seconds due to document retrieval, high token generation, or slow backend tools. Reporting only **mean latency** hides these waits. Conversely, a rising p95 chart does not automatically mean the model degraded in quality: the cause could be harder questions, more tool calls, retries, connection errors, or a change in metric collection.

**Histograms** preserve duration distribution information across thresholds; **percentiles** (or quantiles) express the latency threshold below which a given fraction of samples falls. To interpret these numbers, readers must know **which action's latency**, **in what unit**, **which cases are included**, **over which window**, and **how it is estimated**.

This lesson belongs to the **Metric Design** chapter in the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The goal is to read and design metrics/traces to evaluate Spring AI application quality with datasets, relevance, fact checking, and RAG/tool-calling tests, while identifying causes of quality, cost, and latency regressions across prompt, model, and pipeline versions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish end-to-end, model, tool, retrieval, time-to-first-token, and asynchronous business completion latencies.
2. Explain latency distributions, mean, p50, p90, p95, p99, max, and the effect of rare samples or observation windows.
3. Read Prometheus cumulative **classic histogram buckets**, **_count**, **_sum**, **_bucket** series, and the **le** label.
4. Understand the limitations of raw-sample percentiles, client-side percentiles, and histogram-estimated percentiles.
5. Use Micrometer **Timer**, **publishPercentileHistogram**, **publishPercentiles**, **serviceLevelObjectives**, and SLO-aligned duration thresholds.
6. Write PromQL for mean, p95, threshold compliance rate, throughput, and grouped latency analysis without mis-summing or averaging percentiles.
7. Combine histograms with verdicts, traces, tokens, tool calls, and RAG relevance/fact checking to explain performance regressions.

## 2. Before Measuring: Where Does "Latency" Start and End?

Not every quantity measured in seconds represents the same latency. Multiple distinct clocks can run inside a single Spring AI request.

| Quantity | Start point | End point | Example purpose |
| --- | --- | --- | --- |
| **User-response end-to-end latency** | Application receives user request | Full response completes per API contract | Answer waiting experience |
| **Time to first token / first chunk** | Streaming request starts per defined boundary | First meaningful chunk/token received | Initial responsiveness |
| **Time to full response** | Response turn begins | Final content received/written | Total streaming time |
| **Model request latency** | Request begins sending to provider | Model response received | Latency of each model call |
| **Tool execution latency** | Dispatcher starts running tool | Tool handler finishes or reports error | Tool execution performance |
| **RAG retrieval latency** | Retrieval begins | Document/chunk list is ready | Retriever performance |
| **Evaluator latency** | Case/claim grading begins | Oracle or evaluator returns verdict | Evaluation time cost |
| **Business completion latency** | Business request accepted per contract | Backend verifies postconditions achieved | Actual completion duration |
| **Verification lag** | Business state actually changes | Evaluator observes the evidence | Verification delay |

For example, a user asks "Refund order A123." The tool might return **ACCEPTED after 150 ms**, while the backend takes 40 seconds to confirm the funds were transferred. Concluding "refund took 150 ms" is wrong if the measurement target is **business completion**. You need two Timers or two observation sources with distinct names.

### 2.1. Sequence Diagram of a Request with RAG and Tool

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant M as Model
    participant T as Tool/backend
    participant R as Retriever
    U->>A: Ask about order and policy
    A->>M: Model request 1
    M-->>A: Propose tool call
    A->>T: get_order_status
    T-->>A: Status + as-of
    A->>R: Retrieve policy
    R-->>A: Relevant documents
    A->>M: Model request 2 + evidence
    M-->>A: Final answer
    A-->>U: Complete response
~~~

If steps run sequentially, total end-to-end time includes multiple model calls, tools, retrieval, and overhead. If some steps run in parallel, **you cannot sum per-step p95 values to infer end-to-end p95**. Measure an end-to-end Timer with its own boundary as well.

### 2.2. Time Units

Micrometer **Timer** is specialized for measuring `Duration`; when exported to Prometheus, duration series are typically expressed in **seconds**. For example:

~~~text
250 milliseconds = 0.250 seconds
1.4 seconds      = 1400 milliseconds
125000000 ns     = 0.125 seconds
~~~

On dashboards, if querying **_seconds** series with PromQL, either display seconds or convert to milliseconds exactly **once**. Never multiply by 1,000 in PromQL and also enable seconds-to-milliseconds conversion in the dashboard visualization.

## 3. Latency Distribution: Why Mean Is Not Enough

Consider 20 requests of the same type; 19 complete in **200 ms**, and one takes **4,000 ms**:

~~~text
200, 200, 200, 200, 200,
200, 200, 200, 200, 200,
200, 200, 200, 200, 200,
200, 200, 200, 200, 4000  (unit: ms)
~~~

The mean is:

\[
\overline{x}=\frac{19\times 200+4000}{20}=390\;\mathrm{ms}.
\]

**390 ms** neither describes most waits (200 ms) well nor reflects the slowest request's experience (4,000 ms). Latency typically has a **right-skewed** distribution, with a slow tail caused by high load, network delays, long model outputs, tool timeouts, or retries.

### 3.1. What Is a Percentile?

Given a sorted ascending set of n samples, the **q-th percentile** is a duration threshold at or below which approximately a fraction q of the data falls. A simple empirical definition is **nearest-rank**: pick the sample at position \(\lceil qn\rceil\), with q in (0,1].

In the 20-sample example, by nearest-rank:

| Metric | Position | Value |
| --- | ---: | ---: |
| p50 | ceil(0.50 × 20) = 10 | 200 ms |
| p90 | ceil(0.90 × 20) = 18 | 200 ms |
| p95 | ceil(0.95 × 20) = 19 | 200 ms |
| p99 | ceil(0.99 × 20) = 20 | 4,000 ms |
| Max | Largest sample | 4,000 ms |
| Mean | Sum divided by 20 | 390 ms |

**A single slow sample making up 5% may still leave nearest-rank p95 unchanged.** That does not make p95 "wrong"; it just shows p95 does not represent every part of the tail. For strict requirements, you may also need p99, timeout rates, and SLO thresholds.

### 3.2. Percentile Calculation Methods Can Differ

Nearest-rank is an easy-to-understand explanation, **not a mandatory algorithm** in Micrometer, Prometheus, or every statistical library. Tools may interpolate between samples, use histograms, or use approximate sketch structures. On small sample sets, p95 from two methods can differ noticeably.

Therefore, document **data source, estimation method, window, bucket resolution, and sample size** when comparing percentiles across dashboards or tool versions.

### 3.3. What Are p50, p95, p99, and Max Used For?

| Measure | What it reveals | Blind spot |
| --- | --- | --- |
| **Mean** | Average time cost per sample | Pulled by outliers |
| **p50 (median)** | Typical experience | Ignores most of the slow tail |
| **p90** | Wait level of the slower 10% | Still misses the slowest 1% |
| **p95** | The slowest 5% tail | May still miss rare timeouts |
| **p99** | The slowest 1% tail, useful with enough samples | Needs many samples, sensitive to histogram config |
| **Max** | Largest observed sample in the stats window | Sensitive to outliers and window size |

There is no "best" percentile for every system. For user assistants, end-to-end p95 is often very useful; for payments or strict SLAs, tail latency and timeout rates may matter more. Whichever you choose, ensure sufficient samples and consistent task cohorts.

## 4. What Is a Histogram and How Does It Represent Distributions?

A **Histogram** groups duration values into thresholds or buckets to estimate distributions without storing every individual sample in the metrics system. In a **Prometheus classic histogram**, each bucket has a **le** (*less than or equal*) label and holds the **cumulative count of samples not exceeding that threshold**.

Suppose there are 10 simulated durations (seconds):

~~~text
0.06, 0.09, 0.12, 0.18, 0.20,
0.23, 0.40, 0.48, 0.90, 1.60
~~~

Cumulative buckets:

| Bucket `le` (s) | Samples ≤ threshold | Cumulative percentage |
| ---: | ---: | ---: |
| 0.10 | 2 | 20% |
| 0.25 | 6 | 60% |
| 0.50 | 8 | 80% |
| 1.00 | 9 | 90% |
| 2.00 | 10 | 100% |
| +Inf | 10 | 100% |

This is a **cumulative** histogram. Bucket **le=0.50** already includes the 2 samples in **le=0.10** and the next 4 samples up to 0.25 seconds; **never sum sample counts across all buckets to get the total request count**.

### 4.1. Example Prometheus Exposition

Series names only illustrate common Micrometer Prometheus registry output; actual exporters may vary:

~~~text
app_ai_tool_execution_duration_seconds_bucket{tool_family="retrieval",le="0.1"} 2
app_ai_tool_execution_duration_seconds_bucket{tool_family="retrieval",le="0.25"} 6
app_ai_tool_execution_duration_seconds_bucket{tool_family="retrieval",le="0.5"} 8
app_ai_tool_execution_duration_seconds_bucket{tool_family="retrieval",le="1.0"} 9
app_ai_tool_execution_duration_seconds_bucket{tool_family="retrieval",le="2.0"} 10
app_ai_tool_execution_duration_seconds_bucket{tool_family="retrieval",le="+Inf"} 10
app_ai_tool_execution_duration_seconds_count{tool_family="retrieval"} 10
app_ai_tool_execution_duration_seconds_sum{tool_family="retrieval"} 4.26
~~~

In this example:

- **_count = 10**: number of duration samples recorded.
- **_sum = 4.26 seconds**: total duration of the 10 samples.
- **Mean = 4.26 / 10 = 0.426 seconds**.
- **_bucket{le="1.0"} = 9**: nine out of ten requests finished in at most one second.
- **_bucket{le="+Inf"} = 10**: total samples in the histogram.

These lines are **snapshots of cumulative values**. Across multiple instances over time, PromQL typically computes **rate(bucket[5m])** or **increase(bucket[5m])**, rather than reading a single snapshot as if it only covered the last 5 minutes.

### 4.2. Histograms Differ from Raw Samples

A histogram only knows which side of certain thresholds samples fall on—**it does not store each exact duration** in the metric time series. If two requests take 0.26 s and 0.49 s, they both fall into `(0.25, 0.50]`. From the buckets alone, you cannot recover those two exact original values.

In return, histograms let you track trends over massive request volumes without storing every individual latency in the metrics backend. Traces can retain detailed individual requests, yet are usually sampled, so they do not replace the full-traffic distribution either.

### 4.3. Histograms Do Not Exist Automatically on Every Timer

Registering a Timer does not mean the exporter automatically emits **_bucket**. Micrometer provides settings such as **publishPercentileHistogram** or **serviceLevelObjectives**; whether buckets are exported depends on the registry, version, and filter configuration. Verify the **actual scrape output** before writing histogram-based p95 queries.

## 5. Percentiles Computed from Histograms Are Estimates

With the buckets in Section 4, to find p95 we need the threshold containing the 95th-percentile sample. The cumulative fraction at **1.00 s** reaches only 90%; at **2.00 s** it reaches 100%. Thus p95 must lie in the **interval (1.00, 2.00] s**, as the histogram does not know the exact sample was at 1.60 s.

In a **Prometheus classic histogram**, `histogram_quantile` typically performs linear interpolation **within the bucket** containing the quantile. With the example buckets, p95 is estimated around **1.5 seconds**, even though the nearest-rank percentile from raw samples at position 10 is **1.6 seconds**.

The two results differ due to **loss of precision inside the bucket** and different estimation methods. Never treat `histogram_quantile` as an exact recovery of the raw-data percentile.

### 5.1. Illustrative Interpolation Formula

Suppose the bucket containing the quantile has:

- Lower bound L.
- Upper bound U.
- Cumulative fraction at L equal to \(F_L\).
- Cumulative fraction at U equal to \(F_U\).
- Target quantile q lying between those two fractions.

Simple linear estimation:

\[
P_q\approx L+\frac{q-F_L}{F_U-F_L}(U-L).
\]

With q=0.95, L=1.00 s, U=2.00 s, \(F_L=0.90\), \(F_U=1.00\):

\[
P_{95}\approx1.00+\frac{0.95-0.90}{1.00-0.90}(2.00-1.00)
=1.50\;\mathrm{s}.
\]

This is only a basic illustration for a **classic histogram with finite-bound buckets**. Prometheus has special rules when the quantile falls into the first bucket or the `+Inf` bucket, and different histogram versions/types use different algorithms. Do not apply this formula mechanically to every case.

### 5.2. Overly Sparse Buckets Increase Estimation Error

If you only have **le=1 s** and **le=10 s**, p95 gets interpolated across a 9-second span, which is unhelpful for a 1.5-second SLO. Choose buckets dense enough **around critical threshold regions**, without making them so dense that collection costs explode.

If most requests exceed the highest finite bucket and only land in **+Inf**, the histogram lacks resolution to estimate the tail accurately. Design finite bounds covering the latency range you need to monitor.

### 5.3. Reading Percentiles Together with Sample Count

A p99 computed from 8 requests in 5 minutes carries huge uncertainty. If a dashboard alerts on rising p99 while total request count plummeted, inspect **request count**, error rates, and the time window before assigning a cause.

Do not compare p95 from **10 requests** against p95 from **100,000 requests** as if both estimates had equal confidence. Percentiles do not inherently provide confidence intervals; assessing statistically meaningful differences may require bootstrapping, repeated runs, or appropriate analysis over queryable sample records.

## 6. Micrometer Timer: Source Data for Duration Histograms

In Micrometer, **Timer** is the right meter type for recording execution durations. A Timer tracks at least **sample count** and **total duration**; depending on the registry and configuration, it may also provide max, histograms, and percentiles.

Example:

~~~java
import java.time.Duration;
import io.micrometer.core.instrument.Timer;

Timer timer = Timer.builder("app.ai.tool.execution.duration")
        .description("Duration of executed tool handler calls")
        .tag("tool_family", "retrieval")
        .tag("outcome", "success")
        .register(registry);

timer.record(Duration.ofMillis(120));
timer.record(Duration.ofMillis(480));
~~~

If you only care about the two completed calls and mean duration:

~~~text
count = 2
totalTime = 0.600 seconds
mean = 0.600 / 2 = 0.300 seconds
~~~

**You do not need a duplicate Counter** just to count the two samples recorded into the Timer. However, concepts such as **model-proposed tool calls**, **tool calls blocked by the dispatcher**, and **verified business completions** differ from tool execution count and may need separate Counters.

### 6.1. `publishPercentileHistogram`

When you need to query p95 aggregated across instances in a backend supporting histograms (such as Prometheus classic histograms), you can use:

~~~java
Timer timer = Timer.builder("app.ai.tool.execution.duration")
        .description("Tool handler duration")
        .tag("tool_family", "retrieval")
        .publishPercentileHistogram()
        .minimumExpectedValue(Duration.ofMillis(10))
        .maximumExpectedValue(Duration.ofSeconds(10))
        .register(registry);
~~~

**publishPercentileHistogram()** expresses intent to export bucket distributions per registry capability. **minimumExpectedValue** and **maximumExpectedValue** hint at bounding the required bucket range to avoid emitting an overly wide set of thresholds.

These options **do not truncate or force all durations into [10 ms, 10 s]**. Statistical configuration and handling of out-of-range samples depend on the registry/implementation; check scrape output and docs for your exact version. Do not confuse histogram bounds with business deadlines.

### 6.2. `serviceLevelObjectives`: Buckets at SLO Thresholds

Suppose the team needs to know how many tool calls finish within **250 ms**, **1 second**, and **3 seconds**. You can add those boundaries:

~~~java
Timer timer = Timer.builder("app.ai.tool.execution.duration")
        .tag("tool_family", "retrieval")
        .publishPercentileHistogram()
        .serviceLevelObjectives(
                Duration.ofMillis(250),
                Duration.ofSeconds(1),
                Duration.ofSeconds(3))
        .register(registry);
~~~

SLO boundaries help answer **"What percentage of calls did not exceed 1 second?"** directly from a specific bucket, instead of approximating p95 from buckets nowhere near 1 second.

**These thresholds are design examples, not default Spring AI SLOs.** Read tools, write tools, answer generation, and retrieval usually have different time budgets.

### 6.3. `publishPercentiles`: Client-Side Percentiles

Micrometer also provides:

~~~java
Timer timer = Timer.builder("app.ai.model.request.duration")
        .publishPercentiles(0.50, 0.95, 0.99)
        .register(registry);
~~~

This requests computing and exporting percentiles client-side when supported by the registry. These values can be useful for a single instance or tag set, but **client-side percentiles cannot be summed or averaged directly** to derive a multi-instance percentile.

| Configuration | Advantage | Main limitation |
| --- | --- | --- |
| **publishPercentiles** | Easy to view local p50/p95 | Computed percentiles do not aggregate linearly across instances |
| **publishPercentileHistogram** | Aggregatable buckets for Prometheus classic histograms | Estimates depend on buckets, adds many series |
| **serviceLevelObjectives** | Counts samples at explicit SLO thresholds | Does not replace the full distribution if buckets are sparse |

A Timer can combine multiple options, yet you should not enable all of them blindly. Choose based on operational questions, backend capabilities, and telemetry budget.

### 6.4. `Timer.Sample` and Execution Duration

Micrometer supports **Timer.Sample** to start timing upfront and choose the right Timer/tags once the outcome is known:

~~~java
Timer.Sample sample = Timer.start(registry);
String outcome = "success";
try {
    executeTool();
} catch (RuntimeException ex) {
    outcome = "error";
    throw ex;
} finally {
    Timer timer = Timer.builder("app.ai.tool.execution.duration")
            .tag("tool_family", "order")
            .tag("outcome", outcome)
            .register(registry);
    sample.stop(timer);
}
~~~

This ensures **error cases are recorded too**, though only when execution reaches the instrumented exit path. If an operation hangs or gets cancelled at another layer bypassing `finally`, measure additionally at the **deadline/cancellation enforcement point** and record an observability-gap label rather than silently dropping the sample.

## 7. Complete Java Example: Measuring Model/Tool/RAG Without Mixing Units

To avoid mixing latencies across layers, the recorder class below uses **three distinct Timer names**: model request, tool execution, and retrieval. It does not rebuild `ChatClient` or the tool dispatcher; the application invokes the wrapper at appropriate boundaries.

~~~java
import java.time.Duration;
import java.util.Locale;
import java.util.concurrent.Callable;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class SpringAiLatencyMeters {

    private final MeterRegistry registry;

    public SpringAiLatencyMeters(MeterRegistry registry) {
        this.registry = registry;
    }

    // Ensure bounded tag cardinality.
    private static String toolFamily(String value) {
        if ("retrieval".equals(value)
                || "order".equals(value)
                || "payment".equals(value)) {
            return value;
        }
        return "other";
    }

    private static String outcomeClass(Throwable failure) {
        if (failure == null) {
            return "success";
        }
        // Application can extend taxonomy for timeout/cancelled.
        return "error";
    }

    // Boundary: from invoking handler until handler completes.
    public <T> T measureTool(
            String rawToolFamily,
            Callable<T> operation
    ) throws Exception {
        String family = toolFamily(rawToolFamily);
        Timer.Sample sample = Timer.start(registry);
        Throwable failure = null;

        try {
            return operation.call();
        } catch (Exception ex) {
            failure = ex;
            throw ex;
        } catch (Error err) {
            failure = err;
            throw err;
        } finally {
            Timer timer = Timer.builder(
                            "app.ai.tool.execution.duration")
                    .description("Executed tool handler duration")
                    .tag("tool_family", family)
                    .tag("outcome", outcomeClass(failure))
                    .minimumExpectedValue(Duration.ofMillis(10))
                    .maximumExpectedValue(Duration.ofSeconds(15))
                    .serviceLevelObjectives(
                            Duration.ofMillis(250),
                            Duration.ofSeconds(1),
                            Duration.ofSeconds(3))
                    .publishPercentileHistogram()
                    .register(registry);
            sample.stop(timer);
        }
    }

    // Boundary: one completed provider/model call.
    public void recordModelLatency(
            String outcome,
            Duration elapsed
    ) {
        String normalized = "success".equals(outcome)
                ? "success" : "error";

        Timer.builder("app.ai.model.request.duration")
                .description("One model request duration")
                .tag("outcome", normalized)
                .publishPercentileHistogram()
                .register(registry)
                .record(elapsed);
    }

    // Boundary: one completed retriever call.
    public void recordRetrievalLatency(
            String sourceFamily,
            Duration elapsed
    ) {
        String source = switch (sourceFamily) {
            case "policy", "knowledge", "orders" -> sourceFamily;
            default -> "other";
        };

        Timer.builder("app.ai.rag.retrieval.duration")
                .description("One retrieval duration")
                .tag("source_family", source)
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(300),
                        Duration.ofSeconds(1))
                .register(registry)
                .record(elapsed);
    }
}
~~~

Note that **recordModelLatency** here accepts a `Duration` already computed at the proper layer; the method does not time the model end-to-end itself. **recordRetrievalLatency** works similarly. If the application or Spring AI already emits Timers with the same semantics, do not write a second sample into the same meter without clearly establishing ownership of the measurement point.

### 7.1. Testing with Fixed Data

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

var registry = new SimpleMeterRegistry();
var metrics = new SpringAiLatencyMeters(registry);

metrics.recordModelLatency(
        "success", Duration.ofMillis(900));
metrics.recordModelLatency(
        "success", Duration.ofMillis(1100));

metrics.recordRetrievalLatency(
        "policy", Duration.ofMillis(125));
metrics.recordRetrievalLatency(
        "policy", Duration.ofMillis(375));

Timer retrieval = registry.find(
                "app.ai.rag.retrieval.duration")
        .tag("source_family", "policy")
        .timer();

System.out.println(retrieval.count()); // 2
System.out.println(retrieval.totalTime(TimeUnit.SECONDS)); // 0.5
~~~

This example uses **SimpleMeterRegistry** to test internal data; it does not prove histogram buckets were exported to Prometheus. To verify **_seconds_bucket**, use an appropriate Prometheus registry/exporter or a metrics endpoint integration test.

### 7.2. Inspecting Actual Series Shapes

In a Micrometer environment using a compatible **PrometheusMeterRegistry**, you can run:

~~~java
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;

PrometheusMeterRegistry prometheusRegistry =
        new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);

Timer timer = Timer.builder("app.ai.tool.execution.duration")
        .tag("tool_family", "retrieval")
        .publishPercentileHistogram()
        .serviceLevelObjectives(
                Duration.ofMillis(250),
                Duration.ofSeconds(1))
        .register(prometheusRegistry);

timer.record(Duration.ofMillis(150));
timer.record(Duration.ofMillis(900));

System.out.println(prometheusRegistry.scrape());
~~~

The **io.micrometer.prometheusmetrics** package matches the Micrometer branch using the newer Prometheus client; older projects may use the **io.micrometer.prometheus** namespace. Series names, bucket counts, `max`, and metadata must be verified via **actual scrape output** of your exact version, not assumed from examples.

### 7.3. Measurement Semantics in RAG and Tool Scenarios

- **Tool Timer** only measures handler invocation; if the model proposes a tool that gets blocked before the handler, this Timer records no sample.
- **Model Timer** measures one provider request; a multi-turn tool/model user task can contain multiple model requests.
- **Retrieval Timer** measures one retrieval operation; if a pipeline retrieves from multiple sources in parallel, clearly define per-source duration vs. total duration.
- **Business completion Timer** needs a separate postcondition source if the task is asynchronous; never substitute the Tool Timer.
- **Evaluation Timer** measures grading duration, while the **evaluation verdict Counter** tracks quality. Fast does not equal accurate.

## 8. Prometheus: Series to Read and PromQL Formulas

Suppose the exporter emits classic histogram series for the Timer:

~~~text
app_ai_tool_execution_duration_seconds_count
app_ai_tool_execution_duration_seconds_sum
app_ai_tool_execution_duration_seconds_bucket
~~~

Series names here are **illustrative patterns only**; the application must verify actual exported names from **/actuator/prometheus** or **registry.scrape()**.

### 8.1. Throughput of Completed Tool Calls

~~~promql
sum(rate(
  app_ai_tool_execution_duration_seconds_count[5m]
))
~~~

The value is **completed tool attempts per second**, not end-to-end tasks/s and not verified business completions/s. If one task calls a tool three times, all three enter the count.

### 8.2. Mean Latency Over Window

~~~promql
sum(rate(
  app_ai_tool_execution_duration_seconds_sum[5m]
))
/
sum(rate(
  app_ai_tool_execution_duration_seconds_count[5m]
))
~~~

The result unit is **seconds/call**. This is the average across samples in the window, not `_sum` alone.

To break down by `tool_family`:

~~~promql
sum by (tool_family) (
  rate(app_ai_tool_execution_duration_seconds_sum[5m])
)
/
sum by (tool_family) (
  rate(app_ai_tool_execution_duration_seconds_count[5m])
)
~~~

**Numerator and denominator must share the exact same label set and event definition.** If the denominator is 0 or there are too few samples for `rate`, report undefined rather than filling in 0 seconds.

### 8.3. p95 and p99 by `tool_family`

~~~promql
histogram_quantile(
  0.95,
  sum by (le, tool_family) (
    rate(app_ai_tool_execution_duration_seconds_bucket[5m])
  )
)
~~~

For p99, replace **0.95** with **0.99**. This formula uses a **classic histogram** and preserves the **le** label when aggregating. It does not work as-is if the metric has no buckets or the backend uses a different histogram type.

### 8.4. Completion Ratio Under an SLO Threshold

If the Timer genuinely exports a **le="1.0"** bucket, the ratio of tool attempts completing in at most 1 second is:

~~~promql
sum(rate(
  app_ai_tool_execution_duration_seconds_bucket{le="1.0"}[5m]
))
/
sum(rate(
  app_ai_tool_execution_duration_seconds_count[5m]
))
~~~

The result is a **ratio in [0,1]**. You must use the exact **le** value present in the scrape output: depending on the exporter, it might appear as **1**, **1.0**, or another format. If there is no bucket at the exact threshold, do not swap in a nearby bucket and call it an exact SLO measurement.

Important: the expression above counts **fast-failing calls too** if the Timer records them and you do not filter `outcome`. Thus it measures **latency compliance**, not **successful service level**. A request that is both **fast** and **successful** requires combining `outcome="success"` with the appropriate denominator:

~~~promql
sum(rate(
  app_ai_tool_execution_duration_seconds_bucket{
    le="1.0",outcome="success"
  }[5m]
))
/
sum(rate(
  app_ai_tool_execution_duration_seconds_count[5m]
))
~~~

The second expression is the ratio of **calls completing successfully and within the threshold** over all completed calls with a Timer sample. It still **excludes hanging requests or dropped instrumentation** if no sample was recorded. A strict user-level SLO may require a separate Counter for **total attempts including timeout**.

### 8.5. Converting Seconds to Milliseconds

If you want a p95 chart in milliseconds:

~~~promql
1000 *
histogram_quantile(
  0.95,
  sum by (le, tool_family) (
    rate(app_ai_tool_execution_duration_seconds_bucket[5m])
  )
)
~~~

The dashboard axis must be labeled **ms**, not `s`. Never convert twice in both the query and the display layer.

### 8.6. Notes on `rate` and `increase`

Classic histogram **_bucket**, **_count**, and **_sum** series are normally cumulative values suited to `rate`/`increase` over a time range. When a process restarts, counter-like series may reset; **rate** is designed to handle resets under proper sampling conditions.

With low traffic, **rate(...[1m])** can be very noisy or lack enough samples; you may need a wider window and to inspect actual sample counts. If the goal is completed requests over 10 minutes, **increase(count[10m])** directly expresses the sample count in that interval better than a per-second rate.

### 8.7. Do Not Confuse p95 Across Layers

~~~text
p95(model request)    != p95(user request)
p95(tool execution)  != p95(business completion)
p95(retrieval)       != p95(RAG answer)
~~~

Even when steps are sequential, **the sum of per-step p95 values does not equal the p95 of total request duration**. Distributions do not preserve linearity at percentiles; measure a separate end-to-end Timer and use traces to explain slow requests.

## 9. Multi-Instance Histogram Aggregation and Limits of Client-Side Percentiles

Suppose a Spring AI system runs three replicas of the same service version. Each replica records its own Timer. If you need **system-wide** p95, a common wrong approach is:

~~~text
p95(replica A) = 0.8 s
p95(replica B) = 1.2 s
p95(replica C) = 3.0 s

(0.8 + 1.2 + 3.0) / 3 = 1.67 s  <-- NOT the combined p95
~~~

The three replicas may receive different request counts; even when equal, percentiles do not sum or average like sample counts. To estimate overall p95 from **classic histograms with compatible bucket schemas**, sum the **bucket rates** by **le** before calling **histogram_quantile**:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(app_ai_tool_execution_duration_seconds_bucket[5m])
  )
)
~~~

If you want to keep `tool_family` grouping:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, tool_family) (
    rate(app_ai_tool_execution_duration_seconds_bucket[5m])
  )
)
~~~

### 9.1. Conditions for Meaningful Aggregation

1. Instances measure the **same quantity**: identical start/end, units, and observed entity.
2. Histograms share **compatible bucket boundaries**.
3. Only aggregate over labels that truly share semantics; keep grouping dimensions when differences matter.
4. Do not merge successes and failures while forgetting to account for **outcome**.
5. Do not treat partial data from missed scrapes as full traffic.
6. Do not mix Timer versions whose semantics changed under the same name.

For example, if one version records **tool handler time** while another records **queue wait time too** under the same name, the combined percentile no longer describes a consistent measurement.

### 9.2. The Task-Mix Shift Problem

A system handles:

- **Order status lookups**: mostly fast requests.
- **RAG long-contract analysis**: much slower requests.

If week A has 90% order lookups and 10% contract analysis, while week B has 40% lookups and 60% analysis, overall p95 can jump sharply even if **each group's p95 did not change**.

This is the **case mix** problem (shifting group proportions). When investigating regressions, check p95 by bounded **route_family, case_type, tool_family, or workload class**, then compare on the same dataset or normalize workload distributions if needed.

**Do not use raw user ID, order ID, or prompt as labels** just to retain every distinction: cardinality will explode and data may leak. Individual details belong in traces or access-controlled evaluation result stores.

## 10. Choosing Buckets by SLO and Cardinality Budget

A super-granular histogram is not always better. Every extra bucket, multiplied by tags, creates additional time series in Prometheus.

### 10.1. Start from the Decision Questions

Suppose the team wants to know:

- **95% of retrievals** must complete within 500 ms.
- **99% of tool status reads** should stay under 1 second.
- **Timeout** occurs when exceeding 5 seconds per the tool contract.

An illustrative bounded bucket sequence could be:

~~~text
0.05 s
0.10 s
0.25 s
0.50 s   <- retrieval SLO threshold
0.75 s
1.00 s   <- threshold for tool reads
2.00 s
3.00 s
5.00 s   <- deadline threshold
10.0 s
+Inf
~~~

This is an **illustrative threshold set**. For models generating long answers, ranges of tens of seconds may matter more than 50 ms; for tiny internal APIs, sub-100 ms buckets matter more. Do not apply one identical histogram to every operation just because they all use a Timer.

### 10.2. SLO Buckets and Percentile Histograms Serve Different Purposes

**SLO threshold:** "How many requests did not exceed 500 ms?" A bucket at 0.5 s lets you count samples below the threshold directly, given sufficient evidence and denominator.

**Percentile:** "What is the threshold below which 95% of requests fall?" Requires estimation from the distribution; accuracy depends on buckets near the quantile.

You do not need many buckets to compute **compliance with a single specific SLO threshold**, whereas percentiles need enough buckets for reasonable resolution and multi-range latency investigation.

### 10.3. Series Budget

Suppose a Timer has:

| Dimension | Value count |
| --- | ---: |
| tool_family | 4 |
| outcome | 3 |
| region | 2 |
| deployment_cohort | 2 |

That produces **4 × 3 × 2 × 2 = 48 tag combinations**. If each combination exports 20 buckets plus count, sum, and extra series, total series can exceed **1,000** for a single metric.

Therefore:

- Keep only tags genuinely needed for analysis or SLOs.
- Bound the value set of each tag.
- Use tailored buckets instead of enabling the widest possible configuration.
- Never create unique labels per request/case/document.
- Check actual series counts and storage costs after enabling histograms.

### 10.4. Choosing the Query Window

Short windows detect sudden shifts quickly but suffer from low sample counts or noise. Long windows yield smoother estimates yet blur brief spikes.

| Window | Advantage | Limitation |
| --- | --- | --- |
| 1 minute | Fast reaction | Easily under-sampled, especially p99 |
| 5 minutes | Common for dashboards | Still noisy under low traffic |
| 30 minutes | Smoother | Slow to catch brief regressions |
| 1 day | Macro trend | Mixes multiple deploys, loads, and case mixes |

There is no universally right window. For offline evaluation suites, **one evaluation run over the same dataset** is usually a much more useful comparison unit than all production requests within an hour.

## 11. Timeouts, Cancellations, and Incomplete Samples

A p95 chart built solely from **successful requests** can create the illusion that the system got faster as the slowest requests turn into timeouts and drop out of the sample set. Example:

~~~text
Before change:
  100 requests
  100 complete
  p95 = 1.2 s

After change:
  100 requests
   85 complete
   15 timeout at 10 s
  p95 on 85 successes only = 0.9 s
~~~

The **success p95 = 0.9 s** looks better, yet **15% timeouts** make the overall experience worse. This is **selection bias**: the measured sample set changed.

### 11.1. Design Metrics So Failures Are Not Hidden

| Data | Measurement tool | Meaning |
| --- | --- | --- |
| Duration of completed attempts | Timer with `outcome` | Execution latency distribution |
| Started attempts | Start Counter | Denominator including unfinished attempts |
| Timeouts/cancellations | Counter by `reason`/`outcome` | Track errors and cancellations |
| Current in-flight | Gauge | Detect backlog |
| Time to deadline | Timer/counter at deadline point | Measure observable timeout branch |
| Verified business outcome | Oracle + backend state | Distinguish completion from acceptance |

Do not record duration **0** for timed-out requests just because a completion timestamp is missing; also never record **COMPLETED** when a tool only returned ACCEPTED.

### 11.2. Right-Censoring and Still-Running Tasks

A task that has been running for 5 seconds and has not yet finished when the dashboard is read **is neither a completed 5-second duration sample nor a 0-second sample**. It is an **incomplete** observation (*right-censored*, depending on statistical framing).

If your problem requires estimating completion times for very long or asynchronous tasks, looking only at percentiles of finished tasks causes bias. Track:

- Count of unfinished tasks.
- Age of pending tasks.
- Count of exceeded deadlines.
- Final outcomes VERIFIED_SUCCESS/VERIFIED_FAILURE/UNKNOWN.
- Observation windows and wait-expiration rules.

For sufficiently simple tasks, completion Timer plus timeout rate may suffice. For workflows spanning hours or days, add a **state-event model** rather than forcing everything into a request-latency histogram.

### 11.3. When Retries Occur

If a user task calls a tool three times because the first two timed out:

~~~text
Tool attempt #1: timeout
Tool attempt #2: timeout
Tool attempt #3: success
Final user task: success
~~~

The **tool attempt latency** distribution has three samples (if instrumented), whereas **task duration** has one sample. Do not use tool attempt count as the denominator for task success. Retries can raise cost and end-to-end latency even if the final individual successful attempt was fast.

Keep **retries per task**, **model turns per task**, and **cost per verified success** as well to assess the true impact of prompt/model/tool pipeline changes.

## 12. Streaming: Time-to-First-Token Differs from Time-to-Last-Token

With streaming responses, users might see the first word after 300 ms yet wait another 15 seconds for the full content. If you only measure **time to first token (TTFT)**, dashboards may conclude the experience is great while answers are overly verbose or streams drop mid-way.

| Scenario | TTFT | Full response | Meaning |
| --- | ---: | ---: | --- |
| Model replies quickly with a short answer | 0.25 s | 0.90 s | Good on both |
| Model writes a long answer | 0.25 s | 12.0 s | Fast start but slow completion |
| Slow stream initialization | 4.00 s | 5.00 s | Slow start |
| Stream fails after partial content | 0.30 s | No valid completion | Do not grade full success |

The TTFT definition must be consistent: measured from request arrival at the app or from provider call? Is "first token" a model-generated token or the first metadata chunk? If the API emits a stream-open event immediately, do not count that as a content token if the goal is measuring when the user sees meaningful content.

A clear metric design:

~~~text
app.ai.response.first_token.duration  -> Timer
app.ai.response.full.duration         -> Timer
app.ai.response.stream.completed      -> Counter (status)
~~~

**Names are application-defined examples.** If Spring AI/provider already emits equivalent meters, prefer existing instrumentation and check the exact version's documentation.

### 12.1. Streaming Calls Failing After the First Chunk

A stream might emit its first token and then fail. TTFT has one valid sample, but **full response success** must not be graded PASS. Store the outcome, emitted token/chunk count if available, and error reason. Never infer completion merely from stream-open events or the connection's HTTP status.

### 12.2. Client-Side vs. Server-Side Differences

The time from when the **client sends a request** to when the **client receives content** includes network and rendering, whereas a server-side Timer only sees server processing. Measuring full user-perceived experience may require client-side telemetry. Never label server processing duration as "user-perceived latency" if you are not measuring that full boundary.

## 13. Combining Latency with Spring AI Quality and Cost

A fast RAG query does not guarantee right sources. A fast tool does not guarantee right arguments. When evaluating model or prompt changes, place latency distributions alongside **oracle verdicts**, **usage**, and **business evidence**.

| Layer | Quality metrics | Time metrics | Resource metrics |
| --- | --- | --- | --- |
| Model | Groundedness, factual correctness | Model request p50/p95 | Input/output tokens |
| Tool calling | Right tool/arguments, business outcome achieved | Tool execution p95, task p95 | Call count, retries, API fees |
| RAG | Retrieval relevance, source freshness, answer faithfulness | Retrieval p95, answer p95 | Documents/chunks/tokens |
| Multi-turn | Context consistency, trajectory success | Time per turn, end-to-end scenario | Model/tool turn counts |
| Evaluation | PASS/FAIL/INCONCLUSIVE, coverage | Eval latency p95 | Evaluator calls, grading cost |

### 13.1. Do Not Filter Only PASS Cases to Compare Speed

Suppose Prompt A answers 95/100 cases correctly with p95=2.5 s; Version B gets only 60/100 right yet its p95 on PASS cases is 1.0 s. Reporting "B is 2.5x faster" without stating the FAIL rate does not serve quality goals.

You should report:

1. **Latency across all cases with valid observations** and outcome taxonomy.
2. **Latency of PASS cases** as a supplemental slice, not replacing the overall metric.
3. **Verified success** and INCONCLUSIVE rate.
4. **Timeout/cancellation rate**.
5. **Cost per verified success**, not just cost/request.

Every metric must have a clear denominator and observation scope. Stratify by **case_type** if the dataset mixes easy and hard cases.

### 13.2. Longer Prompts Can Increase Latency and Quality

A prompt with thorough instructions on source verification and permissions may increase input tokens and model duration while cutting hallucinations. Looking solely at a rising Timer might cause a team to miss quality gains. Evaluate the trade-off against product requirements rather than assuming lower latency is always better in every aspect.

### 13.3. Do Not Treat Histograms as Causal Proof

Histograms show **the distribution changed**, not **why**. To attribute causes, you need traces and version/case metadata:

~~~text
case_id -> prompt/model version -> model calls
        -> tool/retrieval spans -> source data
        -> answer + oracle verdict -> latency + cost
~~~

Do not put `case_id`, `conversation_id`, or `trace_id` into per-request Prometheus labels. Use access-controlled trace stores and evaluation results; metrics should hold only bounded value groups like `tool_family`, `outcome`, and `case_type`.

## 14. Regression Investigation Example: p95 Increases After Prompt Change

Suppose the same **200 RAG + tool-calling cases** are run with two prompts under identical models, data, tool fixtures, and oracle. **Hypothetical** numbers:

| Metric | Prompt A | Prompt B |
| --- | ---: | ---: |
| Verified trajectory success | 84% | 89% |
| Fact-check PASS on gradable cases | 91% | 90% |
| End-to-end p50 | 1.1 s | 1.3 s |
| End-to-end p95 | 2.8 s | 4.9 s |
| Tool execution p95 | 0.45 s | 0.47 s |
| Retrieval p95 | 0.31 s | 0.32 s |
| Model request p95 | 1.7 s | 2.3 s |
| Input tokens/model request | 820 | 1,380 |
| Model calls/user task | 1.4 | 2.1 |
| Estimated cost/verified success | 0.012 USD | 0.019 USD |

**What can be confirmed from the table:** full-trajectory success increased, latency and cost increased, model calls/tokens increased, while tool/retrieval p95 remained nearly flat. **What cannot yet be confirmed:** whether the sole cause is a longer prompt or a slower model. Changes in memory history or how the model decides to call tools could also contribute.

### Investigation Workflow

1. **Check the metric contract:** do both versions' p95 share identical start/end, second units, tags, histogram config, and windows?
2. **Check coverage:** were all 200 cases graded and measured properly; were error/timeout cases filtered differently?
3. **Stratify by case type:** did p95 rise in RAG, tool-only, or multi-turn cases?
4. **Inspect token/call counts:** is the model reading much more context or generating extra call rounds?
5. **Open slow traces:** which requests spend the most time on model turns, provider waits, retrieval, or retries?
6. **Cross-check the oracle:** did the slower cases yield better outcomes or just redundant calls?
7. **Decide the trade-off:** are the product's quality goals and latency/cost budgets acceptable?

For instance, if traces reveal the model repeatedly calls the same tool even with fresh data already present, the fix may be improving stop policies or tool result presentation. If retries happen due to genuine timeouts, investigate the backend/transport. **The same symptom of rising p95 can have very different root causes.**

## 15. Designing an Explainable Latency Dashboard

A dashboard with only a single **system-wide p95** line is rarely enough to pinpoint incidents. Combine **sample volume**, **distributions**, **error rates**, and **processing layers**.

### 15.1. Recommended Dashboard Panel Structure

| Panel group | Metric/unit | Question answered |
| --- | --- | --- |
| Traffic | Request/task throughput, tasks/s | How many tasks are entering the system? |
| Model latency | p50, p95, p99 in seconds | Did model requests slow down? |
| Tool latency | p95 by `tool_family`/`outcome` | Which tool group drives the slow tail? |
| Retrieval latency | p50/p95 and docs/retrieval | Is the retriever slower or returning fewer sources? |
| End-to-end | p95 and SLO compliance | How long do users actually wait? |
| Errors | Timeout/cancelled/error rate | Are slow cases dropping out of the success Timer? |
| Work in progress | In-flight/queue depth Gauge | Is a backlog building up? |
| Quality | Verified success, fact-check, grounding | Is it faster yet more wrong? |
| Resources | Tokens/request, calls/task, cost/success | Is slowdown due to many model calls or large context? |
| Observability coverage | Sample size, missing usage, missing trace | Is there enough data to conclude? |

Every panel's axis must state the **appropriate unit**. For example: **tool p95 (s)** differs from **tool p95 (ms)**; **requests/s** differs from **requests per evaluation run**.

### 15.2. Setting Alert Thresholds in Practice

Example team decision:

~~~text
Latency objective:
  >= 95% successful user tasks complete <= 3 seconds

Reliability objective:
  timeout rate <= 1% of total user tasks

Quality gate:
  verified task success >= 90% on a fixed dataset
  unauthorized side effects = 0
~~~

These thresholds only illustrate separating objectives; **they are not default Spring AI standards**. Instrumentation must define exact successful user task criteria, start/end points, timeout handling, and case sets. If the application only has a Timer for **model requests**, never use it to claim **user tasks** met their SLO.

### 15.3. Prefer Bucket Ratios When the Question Is a Single Threshold

To answer **"How many requests finished under 3 seconds?"**, an exact bucket at that threshold computes the ratio directly. To answer **"What is the current p95?"**, use `histogram_quantile`. The two expressions serve different goals; an approximate p95 around 3 seconds does not fully substitute for checking SLO compliance on the 3-second bucket.

When using p95 for alerting, watch sample sizes and histogram configuration too. Under very low traffic, a single outlier can swing p95 wildly; adding minimum-traffic conditions and wider windows reduces false alarms.

## 16. Testing Histograms and Percentiles with Fixed Data

Automated evaluation suites need **metric contract tests**. The goal is not merely confirming a Timer exists, but checking the meaning of recorded samples and how the exporter presents them.

### 16.1. Programmatically Verifiable Checks

| Test | Fixture | Pass condition |
| --- | --- | --- |
| Right unit | Durations 125 ms and 750 ms | `count=2`, `totalTime=0.875` seconds |
| Include error | Tool throws exception after running | Timer records one sample with `outcome=error` |
| SLO bucket | Durations 100, 250, 800 ms | 1 s bucket has all 3 samples |
| No histogram | Timer has buckets disabled | Does not assume `_bucket` exists |
| Cumulative buckets | Thresholds 0.1/0.25/1 s | Bucket values never decrease as `le` grows |
| Mean | Non-zero `sum` and `count` | `Mean = sum/count`, right unit |
| Small-sample p95 | 10 samples | Reports sample size; avoids strong claims |
| Process reset | Counter resets after restart | `rate`/`increase` queries handle it properly |
| Label cardinality | 1,000 different user IDs | Does not emit 1,000 series per user ID |
| No successful observations | All requests time out | SLO report does not emit fake PASS |
| Streaming failure | First token arrives then stream fails | Does not grade full response COMPLETED |
| Wrong timer boundary | Model call vs. task call | Two metric names, two clear denominators |

### 16.2. Testing Mean with `SimpleMeterRegistry`

A simple example verifying Timer accuracy:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

var registry = new SimpleMeterRegistry();
Timer timer = Timer.builder("app.ai.tool.execution.duration")
        .tag("tool_family", "retrieval")
        .register(registry);

timer.record(Duration.ofMillis(125));
timer.record(Duration.ofMillis(750));

if (timer.count() != 2) {
    throw new AssertionError("Wrong Timer sample count");
}

double sumSeconds = timer.totalTime(TimeUnit.SECONDS);
if (Math.abs(sumSeconds - 0.875) > 1e-9) {
    throw new AssertionError("Wrong Timer total seconds");
}

double meanSeconds = sumSeconds / timer.count();
if (Math.abs(meanSeconds - 0.4375) > 1e-9) {
    throw new AssertionError("Wrong mean latency");
}
~~~

This test **does not verify how Prometheus interpolates p95**. For histograms, test separately with **PrometheusMeterRegistry** or your version's scrape endpoint. Avoid asserting exact full-text scrape snapshots when runtime values or sample order can vary; assert names, labels, bucket boundaries, and key counts.

### 16.3. Testing with Prometheus Exposition

Suggested procedure:

1. Provision a clean registry/application unaffected by other test cases.
2. Create the Timer with required histogram and SLO buckets.
3. Record fixed `Duration` values.
4. Fetch scrape text and verify **_count, _sum, _bucket** along with `le` labels.
5. Verify buckets are cumulative and selected thresholds appear.
6. Run corresponding PromQL in an integration environment if verifying the full pipeline.
7. Document Micrometer/Prometheus registry versions and any differences in names/formats.

**Note:** having a bucket at the exact SLO threshold does not guarantee `histogram_quantile` is exact. Tests should not require p95 to equal a nearest-rank sample value if the backend interpolates within buckets.

## 17. Common Mistakes When Reading Latency

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Reporting mean as every user's experience | Slow tail is hidden | Inspect distribution/p95 and timeouts |
| Reading p95 as "95% of requests take exactly p95 seconds" | p95 is a threshold, not a fixed duration | State quantile definition |
| Averaging p95 across multiple replicas | Percentiles do not aggregate linearly | Sum compatible histogram buckets |
| Summing p95 of model/tool/RAG | Percentile of sum ≠ sum of percentiles | Measure end-to-end separately |
| Treating histogram buckets as disjoint bins | Classic buckets are cumulative | Never sum bucket counts directly |
| Dropping `le` label when aggregating buckets | Loses histogram boundaries | Keep `le` in `sum by` |
| Reading `_sum` directly as mean | `_sum` is total duration | Divide `rate(sum)` by `rate(count)` |
| Reading Timer `_count` as seconds | `_count` is sample count | Use `_sum` for total seconds |
| Using `_bucket` without enabling histograms | Series does not exist | Enable histogram/SLO if needed |
| Buckets too sparse near p95 | Poor interpolation accuracy | Adjust bucket resolution |
| Using p99 from just a few requests | Unstable estimate | Report count, widen window |
| Recording Timer only on success | Timeouts/slow cases excluded | Measure errors too and report failure rate |
| Recording timeout as 0 ms | Artificially lowers latency | Record actual deadline/cancellation event |
| Using accepted latency as business completion | Two different states | Measure source of truth and postconditions |
| Mixing streaming first token with full output | Two different experiences | Two Timers with clear boundaries |
| Putting user ID in histogram labels | Cardinality explodes | Bounded groups; IDs in traces |
| Mixing hard/easy RAG traffic across versions | p95 skews from case mix | Use same dataset or stratify |
| Comparing p95 from exporters with different schemas | Different buckets/units/methods | Version the metric contract |
| Looking only at latency without quality | Fast yet wrong still looks good | Combine oracle and error/usage |

One situation deserves special attention: a dashboard can show p95 dropping while **timeouts actually rise**. That is why you should always check **sample scope and coverage** before claiming an improvement.

## 18. Hands-On Exercise

**Context:** You have a Spring AI application with a `ChatClient`, a **get_order_status** tool, a policy retriever, and a relevance/fact-checking evaluator. Your task is to design a latency measurement system to analyze prompt or pipeline changes.

### Part A — Define Time Accurately

1. Write **start/end** definitions for model request latency, tool execution latency, RAG retrieval latency, and end-to-end response latency.
2. Distinguish **ACCEPTED** receipt time from **VERIFIED_COMPLETED** time for a simulated business task.
3. If using streaming, define time to first token and time to full response; describe how to handle streams that fail after the first chunk.
4. Build a table of base units and display units for each Timer.

### Part B — Compute from Samples

Given 10 durations (s):

~~~text
0.06, 0.09, 0.12, 0.18, 0.20,
0.23, 0.40, 0.48, 0.90, 1.60
~~~

1. Compute the mean and nearest-rank p50/p95.
2. Build a classic histogram table for thresholds **0.1, 0.25, 0.5, 1, 2, +Inf seconds**.
3. Locate the bucket containing p95 and estimate p95 by linear interpolation.
4. Explain why bucket interpolation can differ from the raw-sample percentile.
5. Compute the fraction of requests completing in at most 1 second from the buckets.

**Quick check answers:** mean = **0.426 s**; nearest-rank p50 = **0.20 s**; nearest-rank p95 = **1.60 s**; p95 bucket lies in **(1, 2] s**, illustrative interpolation ≈ **1.50 s**; fraction at or under 1 second = **9/10 = 90%**.

### Part C — Micrometer and Prometheus

1. Create a Timer for **app.ai.tool.execution.duration** with **publishPercentileHistogram**.
2. Add SLO buckets for 250 ms, 1 s, and 3 s.
3. Record simulated success, error, and timeout runs; verify `outcome` is grouped using a bounded tag.
4. Verify `count` and `totalTime` using `SimpleMeterRegistry`.
5. Use `PrometheusMeterRegistry` or an authorized Actuator endpoint to inspect actual **_seconds_count/_sum/_bucket** series names.
6. Write PromQL for mean, p95 by `tool_family`, and ratio of calls under 1 second.
7. Confirm seconds units in metrics and display units on the dashboard.

### Part D — Quality and Cost Regressions

1. Prepare the same 100 RAG/tool-calling cases with fixed fixtures and oracle.
2. Run two prompt/model versions; report **p50, p95, p99**, counts, and timeout rates.
3. Also report **verified outcome**, relevance, fact-check, model/tool call counts, and input/output tokens.
4. Pick a slow-but-PASS case and a fast-but-FAIL case; use traces to distinguish the causes.
5. Try shifting the proportion of hard vs. easy RAG cases and explain the change in overall p95.
6. Simulate a request hanging past its deadline: decide which metrics can be recorded and when to mark UNKNOWN/PENDING.
7. Present the version selection decision: which quality, latency, cost, and risk trade-offs matter most for the product goal?

### Self-Check Questions

- Does p95 mean 95% of requests take exactly the p95 duration?
- Why can nearest-rank p95 and classic-histogram p95 differ?
- In Prometheus, what does the **le** label represent?
- Why must you never sum sample counts across all classic histogram buckets?
- When should you use `histogram_quantile`, and when should you use a bucket ratio at an SLO threshold?
- Why cannot client-side percentiles be averaged across instances?
- If the largest finite bucket is followed only by `+Inf`, how does that affect tail accuracy?
- Does a Timer without `_bucket` mean it is not recording latency?
- If timeouts rise while success-only p95 drops, is concluding the system got faster accurate?
- Why does model request duration differ from the time a user waits for a complete response?
- When a stream sends its first token but fails before finishing, which metric still holds valid data?
- Why must latency be compared alongside verified success, fact checking, tokens, and cost?

## 19. Key Takeaways

1. **Latency always has a measurement boundary and unit.** Model, tool, retrieval, streaming, end-to-end, and business completion are distinct quantities.
2. **Mean, p50, p95, p99, and max provide different perspectives.** A small mean does not rule out very slow requests.
3. **Prometheus classic histograms have cumulative buckets by `le`.** `_count` is sample count, `_sum` is total duration, and `_bucket` is samples not exceeding the threshold.
4. **Percentiles from histograms are bucket-based estimates.** Sparser buckets near key regions lower accuracy; sample count and observation window also affect interpretability.
5. **Micrometer Timer is the right place to record duration.** Configure `publishPercentileHistogram`, `publishPercentiles`, and `serviceLevelObjectives` according to goals, backend, and telemetry budget.
6. **Do not aggregate percentiles by summing or averaging.** For compatible classic histograms, sum bucket rates before calling `histogram_quantile`.
7. **p95 must accompany throughput, errors, timeouts, and coverage.** Measuring only PASS cases can hide the slowest failures.
8. **Per-step latency does not replace end-to-end latency.** Multiple tool/model calls, retries, or streaming add time and cost.
9. **Metrics must be placed beside quality and real evidence.** Relevance, fact checking, verified task success, and traces distinguish fast-via-optimization from fast-via-skipping-steps.
10. **Evaluate regressions on the same dataset and metric contract.** Keep start/end, units, tags, bucket config, and missing-data handling consistent before concluding one version is better.

## References

- [Micrometer Reference — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): Timer, Duration, recording, count, and total time.
- [Micrometer Reference — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): `publishPercentileHistogram`, `publishPercentiles`, SLO buckets, and aggregability.
- [Micrometer Reference — Prometheus](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): registry, exposition, and related configuration.
- [Micrometer Reference — Meter Naming](https://docs.micrometer.io/micrometer/reference/concepts/naming.html): logical names and registry naming conventions.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): observations and metrics for ChatClient, models, and tools in the Spring AI ecosystem.
- [Spring Boot Reference — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `MeterRegistry`, metrics endpoints, and exporting.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): classic histograms, cumulative buckets, and quantile interpretation.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `histogram_quantile`, `rate`, `increase`, and statistical functions.
- [Prometheus — Native Histograms](https://prometheus.io/docs/specs/native_histograms/): introduction to native histogram representation vs. classic histograms.

**Version and practical usage note:** series names, `max`/percentile export support, histogram types, SLO bucket configuration, and Spring AI observation APIs may vary by Micrometer, Prometheus client, Spring Boot, and telemetry backend version. **app.ai** names and SLO thresholds in this lesson are self-defined examples only. When implementing, check **APIs for your exact version and actual scrape output**, while ensuring access controls and protecting sensitive data in metrics/traces.
