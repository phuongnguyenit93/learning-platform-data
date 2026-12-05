# Distinguishing Micrometer Names from Prometheus Exported Names

When using Micrometer in a Spring AI application, developers often register a metric named **app.ai.tool.execution.duration**, yet on **/actuator/prometheus** they see series such as **app_ai_tool_execution_duration_seconds_count**, **app_ai_tool_execution_duration_seconds_sum**, or **app_ai_tool_execution_duration_seconds_bucket**. Searching for the raw Java name in PromQL and finding no data is a very common mistake. Even worse, a dashboard author might mistakenly pick **_count** as duration, treat **_sum** as average latency, or compare milliseconds in code with seconds in Prometheus.

The issue is not simply replacing dots with underscores. Micrometer uses a **logical meter ID**; Prometheus uses one or more **time series** to represent a Counter, Timer, DistributionSummary, or Gauge. The registry/exporter also applies naming, unit, and suffix rules by metric type. Therefore, the **Micrometer name**, **metric family name**, and **exported series names** must be clearly distinguished.

This lesson belongs to the **Metric Design** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. In this module, we evaluate Spring AI application quality using datasets, relevance, fact checking, RAG flows, and tool calling; while measuring metrics, traces, cost, and latency to pinpoint the root cause of regressions across prompt, model, and pipeline versions. Proper naming and proper querying are essential so evaluation results are not misinterpreted.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Micrometer Meter.Id**, names produced by **NamingConvention**, **Prometheus metric families**, and actual queryable **sample series**.
2. Explain why dots in logical names are usually converted to underscores, why units or meter types add suffixes, and why one Timer can export multiple series.
3. Conditionally predict common naming forms for Counter, Timer, DistributionSummary, and Gauge, while **never treating predictions as ground truth in place of actual scrape output**.
4. Use **MeterRegistry** to inspect logical names and the **Prometheus scrape endpoint** to verify exported names.
5. Write PromQL for event rate, PASS ratio, mean latency, p95 histogram, token usage, and in-flight requests with accurate units and denominators.
6. Avoid post-normalization name collisions, suffix errors, high cardinality, wrong series selection, and breakage across exporter upgrades.
7. Design metric contract tests for a Spring AI application to protect dashboards, alerts, and regression evaluation reports.

## 2. Four Naming Concepts That Must Be Kept Separate

| Concept | Where it appears | Illustrative example | Responsibility |
| --- | --- | --- | --- |
| **Logical meter name** | Java code, Micrometer registry | app.ai.tool.execution.duration | Describes the measurement in the application |
| **Meter.Id** | Micrometer: name + tags + type + baseUnit + description | Timer with tool_family=retrieval | Meter identity and metadata |
| **Normalized metric family name** | Prometheus exposition | app_ai_tool_execution_duration_seconds | Metric family with shared type/metadata |
| **Sample/time series name** | Scrape output, PromQL queries | ..._seconds_count, ..._seconds_sum, ..._seconds_bucket | Represents specific quantities |

**Meter.Id is not just a name.** Two meters with the same name and type but different tags create distinct series. Conversely, two different logical names can **collide after normalization**.

Example:

~~~text
Micrometer name:
  app.ai.tool.execution.duration

Type:
  TIMER

Tags:
  tool_family = retrieval
  outcome     = success

A typical set of Prometheus series that may be exported:
  app_ai_tool_execution_duration_seconds_count
  app_ai_tool_execution_duration_seconds_sum
  app_ai_tool_execution_duration_seconds_max

If an appropriate histogram is enabled:
  app_ai_tool_execution_duration_seconds_bucket
~~~

These strings are **common examples**, not a guarantee that a given registry version always exports every single series. **_max**, percentiles, histograms, and exact suffixes depend on configuration, registry/client, and version.

### Do Not Conflate the Three Observation Stages

~~~mermaid
flowchart LR
    A["Java: MeterRegistry + Meter.Id<br/>app.ai.tool.execution.duration"] --> B["PrometheusMeterRegistry<br/>naming, type, baseUnit"]
    B --> C["Exposition /actuator/prometheus<br/>family + samples"]
    C --> D["Prometheus scrapes and stores time series"]
    D --> E["PromQL / Dashboard / Alert"]
    A --> F["/actuator/metrics<br/>logical names and Micrometer stats"]
~~~

Reading meter registration code only tells you the **naming intent**. To know the actual Prometheus name to query, you must inspect the **post-exporter output**.

## 3. Common Name Normalization Rules

In Micrometer, logical names are usually written in lowercase with dots:

~~~text
app.ai.eval.case.completed
app.ai.model.request.duration
app.ai.tool.execution.duration
app.ai.rag.retrieval.size
app.ai.eval.relevance.score
app.ai.tool.inflight
~~~

Prometheus uses naming conventions compatible with its ecosystem. A very common rule of the Micrometer Prometheus registry is converting hierarchy **dots** into **underscores**:

~~~text
app.ai.model.request.duration
           |
           v
app_ai_model_request_duration
~~~

This is only the **base normalization** step. Next come **unit** suffixes (such as `seconds`) and **sample structure** suffixes (such as `total`, `sum`, `count`, `bucket`).

### 3.1. Do Not Edit Code Names to Match Exported Series Names Literally

If Prometheus exports **app_ai_model_request_duration_seconds_count**, you should not rename the Timer in Java to **app_ai_model_request_duration_seconds_count**. The registry may still append suffixes or apply another transformation layer, yielding confusing names and duplicated semantics.

The name in code should express the measurement: **model request duration**. The **count/sum/bucket** structure is how the exporter represents one Timer, not a new Timer named by the application.

### 3.2. Units Are Included in Names by Exporter Convention

A Timer recording duration in the application may be exported in **seconds**, even though Java calls **Duration.ofMillis(250)** or measures elapsed time in nanoseconds. Check the unit at scrape and PromQL time before labeling chart axes.

A DistributionSummary with **baseUnit=bytes** may export series containing the **_bytes** suffix. A Counter with **baseUnit=calls** may take a **_calls_total** form. If the unit is already repeated in the logical name, the exported name can become awkward or vary across registry rules.

**Recommendation:** give the logical name to the quantity; manage units via `baseUnit` and meter type; verify exported series rather than guessing concatenation rules manually.

### 3.3. Metric Family Differs from Sample Name

A metric family such as **app_ai_tool_execution_duration_seconds** can contain multiple samples representing count, sum, and buckets. In PromQL, you usually query the **specific sample name**; for example, **_bucket** for `histogram_quantile` and **_sum/_count** for the average.

Do not conclude a family does not exist just because no sample in Prometheus has the exact family name.

## 4. Distinguishing Counter, Timer, Summary, and Gauge in Prometheus Export

| Micrometer meter | Data to measure | A typical Prometheus series form | How to read properly |
| --- | --- | --- | --- |
| **Counter** | Cumulative event count | ..._total | Cumulative; use rate/increase over a window |
| **Timer** | Execution duration per call | ..._seconds_count, ..._seconds_sum | Count is sample count; sum is total seconds |
| **Timer + histogram** | Duration distribution | ..._seconds_bucket with `le` | Use `histogram_quantile` to estimate p95 |
| **DistributionSummary** | Numeric value distribution | ..._count, ..._sum and bucket if enabled | Mean = sum/count for the same group |
| **Gauge** | Current value | Normalized name, optionally with unit | Snapshot at scrape time |

**The naming patterns in the table are indicative**, not a fixed export schema for all backends or Prometheus client versions. Some statistics (max, percentiles, created, buckets) are optional or runtime-dependent.

### 4.1. Counter: Cumulative Events and the `total` Suffix

Register a Counter:

~~~java
Counter.builder("app.ai.eval.case.completed")
        .baseUnit("cases")
        .description("Final verdict for each evaluation case run")
        .tag("case_type", "rag")
        .tag("verdict", "pass")
        .register(registry)
        .increment();
~~~

An illustrative series name might be:

~~~text
app_ai_eval_case_completed_cases_total{
  case_type="rag", verdict="pass"
} 1
~~~

Here **cases** is the declared unit and **total** indicates the cumulative nature of a Counter under common Prometheus naming conventions. A Counter may reset when the process restarts; for PASS cases over 5 minutes, typically use **rate()** or **increase()** rather than naively subtracting two samples.

**Do not append `_total` to the Java name just to try to control the exporter.** Suffixes and base units should follow the registry's actual naming convention.

### 4.2. Timer: `count` Is Not Milliseconds

Register a Timer:

~~~java
Timer timer = Timer.builder(
                "app.ai.tool.execution.duration")
        .description("Executed tool latency")
        .tag("tool_family", "retrieval")
        .register(registry);

timer.record(java.time.Duration.ofMillis(250));
~~~

Example scrape output:

~~~text
app_ai_tool_execution_duration_seconds_count{
  tool_family="retrieval"
} 1

app_ai_tool_execution_duration_seconds_sum{
  tool_family="retrieval"
} 0.25
~~~

Interpretation:

- **_count = 1:** one Timer sample was recorded, not one second.
- **_sum = 0.25:** total duration is **0.25 seconds**, not 0.25 milliseconds.
- **_sum/_count = 0.25 seconds per call** in this one-sample example.

If another 750 ms call is recorded:

~~~text
_count = 2
_sum   = 1.00 seconds
mean   = 1.00 / 2 = 0.50 seconds
~~~

Do not read **_sum** as the duration of an individual request; it is the cumulative total since the meter started in the measurement window, depending on registry export behavior. Also never use **_count** to represent latency.

### 4.3. DistributionSummary: `count` and `sum` Have Different Units from Timer

Suppose we want to measure the number of documents in each retrieval. The logical name is **app.ai.rag.retrieval.size** and the base unit is **documents**:

~~~java
DistributionSummary summary = DistributionSummary.builder(
                "app.ai.rag.retrieval.size")
        .baseUnit("documents")
        .tag("source_family", "policy")
        .register(registry);

summary.record(3);
summary.record(7);
~~~

A possible series form is:

~~~text
app_ai_rag_retrieval_size_documents_count{
  source_family="policy"
} 2

app_ai_rag_retrieval_size_documents_sum{
  source_family="policy"
} 10
~~~

**_count = 2 retrieval samples; _sum = 10 documents**. The mean is 5 documents/retrieval. Do not read **sum=10** as ten retrievals. When reading Prometheus, verify the actual series names because how `baseUnit` is applied can vary by meter type and registry.

### 4.4. Gauge: Current Value, No Natural `count`/`sum`

~~~java
AtomicInteger inFlight = new AtomicInteger(0);

Gauge.builder("app.ai.tool.inflight",
                inFlight, AtomicInteger::get)
        .baseUnit("calls")
        .register(registry);

inFlight.incrementAndGet();
~~~

One possible exported name is **app_ai_tool_inflight_calls** with value **1** at scrape time. When the work finishes and the counter decrements to 0, the Gauge returns to 0. It does not represent the total number of calls that ever occurred.

Keep the **AtomicInteger** referenced alive long enough; a Gauge does not create a historical counter. If you want total call counts, use a Counter or the sample count from a Timer.

## 5. A Timer Can Generate More Series Than You Think

A Timer configured with histograms can produce sample forms such as:

~~~text
..._seconds_count  -> number of recorded calls
..._seconds_sum    -> total seconds
..._seconds_max    -> max in the statistical window, when exported
..._seconds_bucket{le="0.1"} -> samples <= 0.1 seconds
..._seconds_bucket{le="0.5"} -> samples <= 0.5 seconds
..._seconds_bucket{le="+Inf"} -> total samples
~~~

Not every Timer has **_bucket**. Histograms must be enabled via appropriate configuration and will increase time-series count. Client-side percentiles, histograms, and max behave differently; do not assume all of them are exported by the same registry.

### 5.1. Histogram Buckets Are Cumulative Across Thresholds

Suppose 5 duration samples are 0.1 s, 0.2 s, 0.3 s, 0.9 s, 1.2 s. Illustrative buckets:

| `le` (seconds) | Samples with duration not exceeding threshold |
| ---: | ---: |
| 0.1 | 1 |
| 0.5 | 3 |
| 1.0 | 4 |
| +Inf | 5 |

These are **cumulative buckets**, not four disjoint bins. Do not sum the buckets directly to get total requests. Use **_count** or the `+Inf` bucket per the contract of the histogram in use.

### 5.2. p95 Requires an Appropriate Histogram

On a Prometheus classic histogram, for example:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, tool_family) (
    rate(app_ai_tool_execution_duration_seconds_bucket[5m])
  )
)
~~~

This query estimates **p95 duration by `tool_family`** from buckets in a 5-minute window. The result is in **seconds** if the metric exports in seconds.

This cannot be replaced by:

~~~text
average(p95_instance_A, p95_instance_B)
~~~

Averaging two separate percentiles does not yield the p95 of the combined dataset. When aggregating across multiple instances, histogram buckets allow valid summation across compatible bucket schemas; verify configuration compatibility before summing.

### 5.3. Native Histograms and Newer Formats

Prometheus also supports different histogram mechanisms depending on version and configuration. The **_bucket** syntax above fits the common **classic histogram** export. If your backend deploys native histograms or OpenMetrics in a different format, inspect the actual series/sample types and adjust queries accordingly; do not treat this example as an absolute universal rule.

## 6. Micrometer Tags and Prometheus Labels

In Micrometer, grouping attributes are called **tags**; in Prometheus, they appear as **labels**.

~~~java
Timer.builder("app.ai.tool.execution.duration")
        .tag("tool_family", "retrieval")
        .tag("outcome", "success")
        .register(registry);
~~~

In the scrape output, these dimensions may be exported as:

~~~text
..._seconds_count{
  tool_family="retrieval",
  outcome="success"
} 12
~~~

Label names also have normalization rules and validity constraints. Do not assume every dot or special character in a tag key is preserved verbatim when exported to Prometheus.

### 6.1. Do Not Use Individual Data as Labels

Suitable labels might be:

| Label | Bounded values |
| --- | --- |
| case_type | rag, tool, multi_turn, no_tool |
| verdict | pass, fail, inconclusive |
| tool_family | retrieval, order, payment, other |
| outcome | success, error, timeout, cancelled |
| model_group | group_a, group_b, other |
| error_class | auth, validation, transient, business |

Avoid **user_id, order_id, conversation_id, tool_call_id, case_id, run_id, trace_id, raw prompts, document_id** as metric labels. They cause high cardinality and can leak information. Specific identifiers belong in evaluation results and access-controlled traces/logs.

### 6.2. A Series Is a Combination of Name and Labels

For the same Timer name, two label sets:

~~~text
tool_family=retrieval, outcome=success
tool_family=retrieval, outcome=error
~~~

are **two separate series**. If you add 100,000 user IDs, the series count explodes dramatically, especially when histograms are enabled. When designing metrics for a Spring AI application, calculate **number of label combinations × number of series generated per meter**.

### 6.3. Changing Tags Can Break Data Continuity

If an older version uses **tool_family=retrieval** and a newer version uses **tool_family=search**, Prometheus treats them as two distinct series. Dashboards with hardcoded old filters may suddenly show missing data. Manage a **tag dictionary** and metric contract versions whenever changing names or values.

## 7. Names Prone to Post-Normalization Collision

Two logical names:

~~~text
app.ai.tool.calls
app_ai_tool_calls
~~~

may both normalize to a form like **app_ai_tool_calls**. Distinct names in Java do not guarantee distinct names at the exporter.

Similarly, a Counter and a Gauge with the same logical name, or names producing identical suffixes, can cause metric type or family collisions in Prometheus. Behavior varies by registry: it may throw registration/collection errors, fail to export as expected, or keep only one set of series.

Prevention rules:

1. Give **semantically distinct logical names**, not just dots swapped for underscores.
2. Never create a Counter, Timer, and Gauge with the same name but different types.
3. Avoid manually adding structural suffixes like **_total**, **_count**, **_sum** to logical names if the exporter manages them.
4. Set `baseUnit` intentionally; avoid accidentally creating duplicate unit suffixes.
5. Inspect the full **post-export** name list, not only `MeterRegistry` names.
6. When renaming a metric already used by dashboards or alerts, establish a migration plan and managed transition period.

## 8. Actuator Metrics and the Prometheus Endpoint Are Two Perspectives

In a Spring Boot application with Micrometer and the appropriate endpoints enabled, you usually have two places to inspect numbers:

| Endpoint/Location | Typically displays | What is it used for? |
| --- | --- | --- |
| **/actuator/metrics** | List of logical meter names; measurement details and available tags | Verify meters registered inside the application |
| **/actuator/metrics/{name}** | Micrometer statistics for one logical name | Verify data recorded into the registry |
| **/actuator/prometheus** | Prometheus exposition text, normalized series names, HELP/TYPE, and samples | Identify exact names for PromQL |
| **Prometheus query API/UI** | Prometheus series scraped and stored successfully | Verify queries, labels, rates/histograms |

Paths and accessibility depend on Spring Boot Actuator configuration, registry dependencies, security, and base path. Endpoints may **not be exposed by default**; being unable to access an endpoint does not by itself prove metrics are not being recorded.

### 8.1. Investigation Flow When "Metrics Are Missing"

~~~mermaid
flowchart TD
    A["Was metric recorded in code?"] --> B{"Does MeterRegistry have the logical meter?"}
    B -->|No| C["Check recording point, bean/registry, execution conditions"]
    B -->|Yes| D{"Does the scrape endpoint have the corresponding family?"}
    D -->|No| E["Check Prometheus registry, filters, naming, collision, and endpoint"]
    D -->|Yes| F{"Does Prometheus scrape the target and series?"}
    F -->|No| G["Check target, auth, path, network, scrape errors, and retention"]
    F -->|Yes| H["Fix PromQL name, labels, range, units, and query"]
~~~

This is an **observability verification workflow**, not a list of failures that necessarily occur together.

### 8.2. Fixing the Wrong-Name Lookup Mistake

If **/actuator/metrics** shows **app.ai.tool.execution.duration** yet querying Prometheus with:

~~~promql
app.ai.tool.execution.duration
~~~

returns no data, do not rush to conclude Micrometer failed to record. Check the scrape output first; if you see:

~~~text
app_ai_tool_execution_duration_seconds_count
app_ai_tool_execution_duration_seconds_sum
~~~

then use those exact series or histogram buckets (if present) to build your query. **A logical name is not automatically a valid Prometheus query.**

## 9. Java Example: Comparing `Meter.Id` with Scrape Output

The example below registers all four meter types using Micrometer, records a few test samples, and prints both **logical names** and the **full scrape text**. This is the clearest way to see the difference between names in Java and exported names.

The example uses the **io.micrometer.prometheusmetrics** package from the newer Prometheus registry implementation branch. Some projects on older versions may use **io.micrometer.prometheus**; pick imports and dependencies matching your project version.

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.Timer;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;

public final class PrometheusNameProbe {

    public static void main(String[] args) {
        PrometheusMeterRegistry registry =
                new PrometheusMeterRegistry(
                        PrometheusConfig.DEFAULT);

        // 1. Counter: evaluation cases with a final verdict.
        Counter cases = Counter.builder(
                        "app.ai.eval.case.completed")
                .description("Finished evaluation case runs")
                .baseUnit("cases")
                .tag("case_type", "rag")
                .tag("verdict", "pass")
                .register(registry);
        cases.increment();
        cases.increment();

        // 2. Timer: tool execution duration, with histogram.
        Timer execution = Timer.builder(
                        "app.ai.tool.execution.duration")
                .description("Tool handler execution duration")
                .tag("tool_family", "retrieval")
                .tag("outcome", "success")
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(500),
                        Duration.ofSeconds(1))
                .register(registry);
        execution.record(Duration.ofMillis(125));
        execution.record(Duration.ofMillis(750));

        // 3. Summary: documents returned per retrieval.
        DistributionSummary retrieved = DistributionSummary
                .builder("app.ai.rag.retrieval.size")
                .description("Documents returned by retrieval")
                .baseUnit("documents")
                .tag("source_family", "policy")
                .register(registry);
        retrieved.record(3);
        retrieved.record(7);

        // 4. Gauge: currently running tools at scrape time.
        AtomicInteger inFlight = new AtomicInteger(2);
        Gauge.builder("app.ai.tool.inflight",
                        inFlight, AtomicInteger::get)
                .description("Currently running tool calls")
                .baseUnit("calls")
                .register(registry);

        System.out.println("=== LOGICAL METER IDs ===");
        for (Meter meter : registry.getMeters()) {
            Meter.Id id = meter.getId();
            System.out.println(
                    id.getName()
                            + " | type=" + id.getType()
                            + " | baseUnit=" + id.getBaseUnit()
                            + " | tags=" + id.getTags());
        }

        System.out.println("=== PROMETHEUS SCRAPE ===");
        System.out.println(registry.scrape());

        inFlight.set(0);
        System.out.println("=== SCRAPE AFTER GAUGE CHANGE ===");
        System.out.println(registry.scrape());
    }
}
~~~

### 9.1. What to Observe

In the **LOGICAL METER IDs** block, look for these names:

~~~text
app.ai.eval.case.completed
app.ai.tool.execution.duration
app.ai.rag.retrieval.size
app.ai.tool.inflight
~~~

In the **PROMETHEUS SCRAPE** block, find the series corresponding to each name. Under common conventions, you might encounter forms such as:

~~~text
app_ai_eval_case_completed_cases_total
app_ai_tool_execution_duration_seconds_count
app_ai_tool_execution_duration_seconds_sum
app_ai_tool_execution_duration_seconds_bucket
app_ai_rag_retrieval_size_documents_count
app_ai_rag_retrieval_size_documents_sum
app_ai_tool_inflight_calls
~~~

This list is only a search aid. **Actual names and lines must be taken from `registry.scrape()` of the running version**; never treat an example list as an automatic contract across all Micrometer registries.

### 9.2. Relationship Between Samples and Values

With the fixture in the code:

| Meter | Recorded data | Statistical meaning |
| --- | --- | --- |
| Counter completed | Incremented twice | 2 PASS cases recorded |
| Timer duration | 125 ms and 750 ms | Count=2, total 0.875 seconds |
| Summary retrieval.size | 3 and 7 documents | Count=2, total 10 documents |
| Gauge inFlight | 2, then 0 | Instantaneous value that can decrease |

You may see additional series such as `max` or many buckets, but do not let them alter the arithmetic conclusions above. Histograms contain multiple thresholds and do not inflate the Timer call count.

### 9.3. Applying This in Spring Boot

A Spring Boot application typically declares appropriate **spring-boot-starter-actuator** and **micrometer-registry-prometheus** dependencies. Exposing endpoints depends on configuration and security policies. Example development environment configuration:

~~~properties
management.endpoints.web.exposure.include=health,info,metrics,prometheus
~~~

Once configured and with proper access permissions, query:

~~~text
GET /actuator/metrics
GET /actuator/metrics/app.ai.tool.execution.duration
GET /actuator/prometheus
~~~

In production environments, metrics endpoints may require authentication, internal network access, or restricted access policies. Never expose them publicly just for observability convenience. If the application uses a non-default **management.endpoints.web.base-path**, paths change accordingly.

### 9.4. Why Not Hard-Code Exported Names in the Metric Recording Class?

A Spring AI business layer should work with **MeterRegistry and Meter.Id**, rather than constructing output names like **..._seconds_sum** itself. If tooling switches from Prometheus to another backend, suffix rules and time-series storage layouts can differ.

Conversely, **Prometheus dashboards and alert rules** must use the exact actual series names provided by the exporter. This boundary keeps code relatively independent while keeping backend queries accurate.

## 10. Write PromQL Using Series Names, Not Java Names

The expressions below use **hypothetical series names from the example** above. Before copying them, verify against your real system's exporter.

### 10.1. PASS Case-Run Rate

~~~promql
sum(
  rate(
    app_ai_eval_case_completed_cases_total{verdict="pass"}[5m]
  )
)
~~~

The unit is **cases/second**. Do not call this expression a success rate: it is the **PASS event rate**.

### 10.2. Pass Rate Over Cases with a Decisive Verdict

~~~promql
sum(rate(
  app_ai_eval_case_completed_cases_total{verdict="pass"}[5m]
))
/
sum(rate(
  app_ai_eval_case_completed_cases_total{verdict=~"pass|fail"}[5m]
))
~~~

The value lies in **[0,1]** when data and labels are consistent. Dashboards can multiply by 100 to display %. If the denominator is 0, report missing data instead of defaulting to 100%.

When comparing two cohorts, filter by the same **case_type**, dataset, and evaluation window; a rate across all case types can mask shifts in test-set difficulty distribution.

### 10.3. Coverage of Evaluation Results

~~~promql
sum(rate(
  app_ai_eval_case_completed_cases_total{verdict=~"pass|fail"}[5m]
))
/
sum(rate(app_ai_eval_case_completed_cases_total[5m]))
~~~

Coverage measures the ratio of cases with a PASS or FAIL conclusion out of all cases graded PASS/FAIL/INCONCLUSIVE. If INCONCLUSIVE spikes, the pass rate on the remaining cases can look artificially better than reality.

### 10.4. Mean Tool Duration

~~~promql
sum(rate(
  app_ai_tool_execution_duration_seconds_sum[5m]
))
/
sum(rate(
  app_ai_tool_execution_duration_seconds_count[5m]
))
~~~

The numerator is **seconds/second** from the rate of growth of total duration; the denominator is **calls/second**. The quotient has unit **seconds/call**. Never use `_sum` alone and call it mean latency.

If a dashboard groups by `tool_family`:

~~~promql
sum by (tool_family) (
  rate(app_ai_tool_execution_duration_seconds_sum[5m])
)
/
sum by (tool_family) (
  rate(app_ai_tool_execution_duration_seconds_count[5m])
)
~~~

Both numerator and denominator must aggregate over the **exact same label set**. Mixing different grouping sets can produce wrong ratios or fail to return expected data.

### 10.5. p95 Tool Latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le, tool_family) (
    rate(app_ai_tool_execution_duration_seconds_bucket[5m])
  )
)
~~~

Use this only when **classic histogram buckets** are actually exported. If histograms are not enabled or native histograms with a different query syntax are used, this formula cannot be applied as-is.

### 10.6. Average Documents per Retrieval

~~~promql
sum(rate(
  app_ai_rag_retrieval_size_documents_sum[5m]
))
/
sum(rate(
  app_ai_rag_retrieval_size_documents_count[5m]
))
~~~

The result is **documents/retrieval** across retrievals that emitted samples. This is not documents per second; for documents/s throughput, look only at the growth rate of `_sum` with appropriate semantics.

### 10.7. Total Currently Running Tool Calls

~~~promql
sum(app_ai_tool_inflight_calls)
~~~

This is a Gauge value **at observation time**. Do not apply `rate` as you would with a Counter to simulate completed tool executions. If a burst occurs between two scrapes, the Gauge may miss that peak.

### 10.8. When a Query Returns Empty

An empty query result can be caused by:

- Series name does not match the exporter.
- No sample has been recorded yet, or the meter is created lazily and has never run.
- Not scraped yet, target is DOWN, wrong path, or missing permissions.
- Wrong label filter, e.g. **outcome=ok** while the exporter emits **outcome=success**.
- The `[5m]` range does not have enough samples to compute `rate`.
- Histogram buckets are not enabled yet the query uses `_bucket`.
- Registry is filtered, meter was registered in a different registry, or a name collision occurred.

The sensible troubleshooting order is **check MeterRegistry → scrape → target → series → query**, rather than randomly renaming code metrics until you locate which layer is missing data.

## 11. Metric Names for Spring AI and Evaluators: Which Ones Are Custom Additions?

Spring AI provides observability integrated with Micrometer Observation, but **exact instrumentation names, tags, and data scope depend on the version**. Do not treat custom names starting with **app.ai** in this lesson as meters automatically emitted by Spring AI.

Examples of **custom-designed** metrics for an evaluation suite:

| Goal | Logical Micrometer name | Required data form |
| --- | --- | --- |
| PASS/FAIL evaluation case count | app.ai.eval.case.completed | Counter by verdict |
| Duration to run an evaluation case | app.ai.eval.case.duration | Timer |
| Relevance score per RAG case | app.ai.eval.relevance.score | DistributionSummary range [0,1] |
| Fact-checking results | app.ai.eval.fact_check.completed | Counter by verdict |
| Tool handler duration | app.ai.tool.execution.duration | Timer |
| Proposed tool calls denied | app.ai.tool.call.denied | Counter by reason |
| Documents returned per retrieval | app.ai.rag.retrieval.size | Summary baseUnit documents |
| Tokens per model request | app.ai.model.token.usage | Summary baseUnit tokens |
| Pending operations | app.ai.operation.pending | Gauge |
| Time to verified outcome | app.ai.operation.completion.duration | Timer |

**Do not create a meter duplicating the name or semantics of a meter Spring AI already provides** without a clear reason. You can keep framework meters for latency/model usage, while the evaluation layer emits only verdicts, quality scores, and business outcomes—things the framework does not necessarily know.

### 11.1. A Correct Answer Cannot Be Inferred from Low Latency

A tool can finish fast yet pick the wrong order ID. A RAG response can be fast and relevant yet cite an expired source. Speed metrics do not replace relevance, groundedness, fact-checking, and access-control evaluations.

### 11.2. HTTP 200 Does Not Equal Business Completed

A tool sending an order-cancellation command might return HTTP 200 or ACCEPTED while the business operation remains PENDING. If the model says "cancelled completely", the oracle must check the source of truth and may grade FAIL. The **tool execution Timer** only measures tool duration, not the time for the business state to transition.

### 11.3. Avoid Overly Broad Names

The name **app.ai.success** does not state success at which layer. Distinguish:

~~~text
app.ai.model.request.completed       (model call)
app.ai.tool.execution.completed      (tool handler)
app.ai.eval.case.completed           (oracle verdict)
app.ai.operation.verified.completed   (business outcome)
~~~

This set of names is an illustrative guide, not a mandate to create all of these Counters. A Timer already provides a count, so adding another Counter on the exact same event may be unnecessary duplication.

## 12. Preserving Units When Analyzing Quality, Cost, and Latency

A Spring AI application typically involves multiple units simultaneously:

| Quantity | Example unit | Suggested meter type | Notes |
| --- | --- | --- | --- |
| Model/tool/retrieval latency | duration; seconds on common exporters | Timer | p50/p95 and error latency |
| Input/output tokens per model request | tokens | DistributionSummary | Use only real usage |
| RAG documents/chunks | documents or chunks | DistributionSummary | Do not merge the two |
| Relevance/groundedness score | [0,1], dimensionless | DistributionSummary | Same rubric/version |
| PASS/FAIL/INCONCLUSIVE cases | cases | Counter | One final verdict/case-run |
| Cost/request | USD or defined currency | Summary | Estimated differs from billed |
| In-flight tasks | tasks or calls | Gauge | Instantaneous value |
| Verified outcomes | operations | Counter | Verified at backend |

### 12.1. Convert Seconds to Milliseconds in the Right Place

If the exporter emits **seconds**, PromQL returns results in seconds. Dashboards wishing to display milliseconds can convert:

~~~promql
1000 * (
  sum(rate(app_ai_tool_execution_duration_seconds_sum[5m]))
  /
  sum(rate(app_ai_tool_execution_duration_seconds_count[5m]))
)
~~~

When displaying, label the axis **ms/call**. Never multiply by 1,000 while keeping the `s` label, or convert twice in both the query and the dashboard.

### 12.2. Relevance Score Is Not PASS Rate

An evaluator may return **relevance score = 0.87** for an answer. That does not prove 87% of system questions are correct. **Pass rate** must be computed from verdict Counters and a proper denominator, whereas relevance score is a rubric-based score distribution.

### 12.3. Token Cost and Currency Units

If using tokens to estimate cost, record **input/output tokens**, pricing table by model and timestamp, cost scope, currency unit, and distinguish estimated vs. billed. If usage or authoritative pricing is missing, report UNKNOWN; never record a `cost=0` sample and conclude the application is free.

Never add USD and VND metrics into a single total unit without a verified conversion. Aggregated metrics are not an accounting ledger.

## 13. Beware of Prometheus Text Format, OpenMetrics, and Library Versions

There is no single static formula converting Java names to Prometheus names across all configurations and versions:

1. **Micrometer core** holds the meter ID and defines the meter type.
2. **Prometheus registry** applies name conversion rules and base units.
3. **Prometheus client** together with exposition format determines details such as suffixes and metadata.
4. **Micrometer/Prometheus client versions** can change how Counter naming or histograms are interpreted.
5. **Backend/Prometheus scrape** may add external labels or apply relabeling policies.

In Micrometer versions using the newer Prometheus client, the registry Java package is typically **io.micrometer.prometheusmetrics**. Some older versions use **io.micrometer.prometheus**. Do not swap imports by guesswork; check your actual dependencies and matching documentation.

### 13.1. HELP/TYPE and Sample Lines

A scrape endpoint may include:

~~~text
# HELP app_ai_eval_case_completed_cases_total ...
# TYPE app_ai_eval_case_completed_cases_total counter
app_ai_eval_case_completed_cases_total{case_type="rag",verdict="pass"} 2.0
~~~

This is a **structural illustration**, not a fixed dump from every version. In some formats, the name on the TYPE/HELP line is the family name, while sample names may carry suffixes defined by the metric type. Read the full context when investigating; do not regex-match a single line and infer the meter type.

### 13.2. Histograms and Percentiles

A Timer without histograms enabled may still export **count/sum** without **bucket**. Enabling histograms can create many buckets and raise cardinality. Client-side percentiles emit different information and are unsuitable for computing system-wide p95 by averaging.

With native histograms or other OpenMetrics configurations, series names and types may differ from classic histogram examples. **Make decisions based on actual scrape output and backend capabilities**, not solely on name suffixes.

### 13.3. Do Not Mistake Version Differences for Quality Regressions

After upgrading a registry, Counter names can change and old dashboards can go blank. That is a **telemetry/migration contract error**, not proof that the model, prompt, or RAG suddenly degraded.

Before upgrading, diff the list of metric families, sample series, HELP/TYPE lines, tags, units, and critical alerts between the old and new versions in a test environment.

## 14. Metric Dictionary: Keeping Both Names in One Contract

Instead of storing a single name in runbooks and guessing how the exporter transforms it, the team should maintain a **metric dictionary** with:

- **Logical name:** the Micrometer name registered by the application.
- **Meter type:** Counter, Timer, DistributionSummary, Gauge.
- **Observation unit:** one model request, one tool execution, one retrieval, one case-run...
- **Base unit:** duration, cases, documents, tokens, calls...
- **Tags:** allowed keys and value sets.
- **Record event:** the exact moment the meter is recorded.
- **Exporter family/samples:** actual Prometheus names verified for a given version.
- **Aggregation/query:** denominator, output unit, and time window.
- **Contract version:** managed whenever semantics or exporters change.

A YAML **specification** example (not a config file automatically read by Micrometer):

~~~yaml
metric_contract_version: v1
logical_name: app.ai.tool.execution.duration
meter_type: timer
observation_unit: one_executed_tool_invocation
base_unit: duration
record_at: after_tool_handler_ends
include_errors: true
source: application_tool_wrapper
tags:
  tool_family: [retrieval, order, payment, other]
  outcome: [success, error, timeout, cancelled]
prometheus:
  exporter_version: verify_in_environment
  example_family: app_ai_tool_execution_duration_seconds
  expected_samples_when_present:
    - app_ai_tool_execution_duration_seconds_count
    - app_ai_tool_execution_duration_seconds_sum
  histogram_sample_if_enabled:
    - app_ai_tool_execution_duration_seconds_bucket
queries:
  average: rate(sum_series) / rate(count_series)
  percentile_95: histogram_quantile_on_bucket_rates
unit_after_export: seconds
invariants:
  - One Timer sample per completed tool execution
  - No user_id or tool_call_id in metric tags
  - Do not include time waiting for business completion
~~~

The **verify_in_environment** placeholder reminds implementers to confirm via an actual scrape. Do not use a dictionary file as proof that the exporter emitted the expected names without running the corresponding registry.

### 14.1. General Dictionary Example

| Logical Micrometer name | Type and unit | Series form to verify | Analysis |
| --- | --- | --- | --- |
| app.ai.eval.case.completed | Counter, cases | ..._cases_total | PASS rate, pass rate, coverage |
| app.ai.model.request.duration | Timer, duration | ..._seconds_count/sum | Mean model latency |
| app.ai.tool.execution.duration | Timer, duration | ..._seconds_bucket if enabled | Tool p95 |
| app.ai.rag.retrieval.size | Summary, documents | ..._documents_count/sum | Mean documents/retrieval |
| app.ai.eval.relevance.score | Summary, score [0,1] | ..._count/sum | Mean relevance per rubric |
| app.ai.tool.inflight | Gauge, calls | ..._calls | Current in-flight calls |

Series names in the table are **expected patterns only** and must be replaced with verified exported names during deployment. The same contract may serve multiple backend dashboards, so do not put all semantics exclusively into the Prometheus field.

### 14.2. Assigning Owners and Lifecycle

Every metric needs an owner responsible for:

1. Correct recording points without dropped or duplicated samples.
2. Proper data types and in-range values.
3. Bounded label sets.
4. Rules for renaming or changing units.
5. Verifying dashboards and alerts keep working after upgrades.

In a Spring AI team, model metrics might be owned by the observability platform, while verdicts and quality scores are owned by the evaluation runner. Never let two teams emit a metric with the same name but different definitions.

## 15. Testing Names and Units Like an API Contract

Metrics are a data interface. PromQL, dashboards, SLOs, and alerts depend on series names, labels, and units; silent changes can blind monitoring systems from detecting failures.

### 15.1. Unit Tests with `MeterRegistry`

With **SimpleMeterRegistry** or an appropriate registry, verify:

- The logical meter is registered under the exact expected name.
- The meter type is Timer/Counter/Summary/Gauge as contracted.
- Base unit and tags match.
- Sample counts, totals, and durations match fixture inputs.
- No tags contain user IDs, prompts, or run IDs.
- An evaluation case records only one final verdict, even with internal retries.

Conceptual verification example:

~~~java
Timer timer = registry.find(
        "app.ai.tool.execution.duration")
        .tag("tool_family", "retrieval")
        .timer();

if (timer == null) {
    throw new AssertionError("Missing logical Timer");
}
if (timer.count() != 2) {
    throw new AssertionError("Expected two Timer samples");
}

double seconds = timer.totalTime(
        java.util.concurrent.TimeUnit.SECONDS);

if (Math.abs(seconds - 0.875) > 1e-9) {
    throw new AssertionError("Duration unit mismatch");
}
~~~

The fixture above assumes two durations **125 ms and 750 ms** were recorded into the same Timer. This check verifies **internal Micrometer data** is right; it **does not yet prove the Prometheus series names**.

### 15.2. Integration Tests with `PrometheusMeterRegistry`

An additional verification step:

~~~java
String scrape = prometheusRegistry.scrape();

// Check meaningful invariants rather than comparing the entire
// scrape text verbatim by order and timestamp.
if (!scrape.contains(
        "app_ai_tool_execution_duration_seconds_count")) {
    throw new AssertionError("Expected count series absent");
}

if (!scrape.contains(
        "app_ai_tool_execution_duration_seconds_sum")) {
    throw new AssertionError("Expected sum series absent");
}
~~~

This illustrates a set of names **confirmed for the exporter version used in tests**. For another version, update contract tests intentionally. In real tests, parse lines and metadata rather than using **contains** alone if you need to accurately catch collisions, labels, and types.

Do not snapshot and compare full scrape text verbatim when series order, changing values, or runtime data are unstable. It is better to assert **key invariants**: names, types, units, allowed labels, count/sum, buckets, and absence of collisions.

### 15.3. Useful Test Case Matrix

| Test case | Action | Pass condition |
| --- | --- | --- |
| Logical name | Register Timer `app.ai.tool.execution.duration` | `MeterRegistry` finds the right Timer |
| Name conversion | Call `scrape` | Family and series follow convention |
| Unit conversion | Record 250 ms | Sum reflects 0.250 seconds if exporter emits seconds |
| Counter suffix | Record 2 PASS cases | Counter series shows exactly 2 events |
| Histogram | Enable `publishPercentileHistogram` | Buckets match configuration |
| Histogram disabled | Disable histogram | Dashboards must not depend on non-existent buckets |
| Gauge lifecycle | Change `AtomicInteger` 2 → 0 | Two scrapes reflect the changing state |
| Label normalization | Register bounded tags | Scrape has proper labels and no IDs |
| Collision | Test two logical names that normalize identically | Test detects or prevents collision |
| Exporter upgrade | Change registry version | Contract diff reveals name/unit/tag changes |
| Missing samples | Tool not called yet | Do not treat lazy uncreated meter as broken |
| Reset | Restart process | Rate/alerts handle counter reset properly |

### 15.4. Checking with Actuator

An integration test can:

1. Trigger a fixture that activates a tool and produces an evaluation result.
2. Verify logical names via **/actuator/metrics** if the endpoint is accessible.
3. Fetch **/actuator/prometheus** and record family and sample names.
4. Check that the Prometheus target is scraping the right endpoint.
5. Run minimal PromQL and compare against expected values over a window with sufficient samples.
6. Confirm dashboards and alerts use the right units.

Do not expose or weaken security on production endpoints just to run tests. Run against test/staging environments with equivalent permissions and configuration.

## 16. Troubleshooting: From Display Bugs to Root Causes

| Symptom | Check first | Resolution |
| --- | --- | --- |
| Dot-separated name query returns nothing | Scrape endpoint | Use the normalized series name |
| `_count` has data but `_bucket` is empty | Timer histogram settings | Enable histograms if p95 is truly needed |
| `_sum` rises while dashboard shows abnormally huge latency | Seconds/ms units | Convert units exactly once |
| Counter has value, `rate` is empty | Range window, scrape sample count | Widen window or check target |
| Gauge drops to 0 | Work finished or target GC'd | Check lifecycle and state source |
| Metric in registry but absent in Prometheus | Registry/exporter/target/filters | Inspect scrape output and config |
| Two families with similar names | Logical names and naming collisions | Rename with distinct semantics |
| Metric disappears after upgrade | Version/naming/client changes | Diff scrape output, migrate dashboard |
| Label `outcome=success` no longer appears | Tag dictionary changed | Align value set and queries |
| Histogram generates too many series | Buckets × labels | Reduce cardinality/tune histograms |
| p95 increases while mean stays flat | Slow tail of distribution | Inspect buckets, slow traces, timeouts |
| Pass rate rises while many cases go ungraded | INCONCLUSIVE dropped from denominator | Report coverage separately |
| Model metric has two duplicate sources | Overlapping instrumentation | Choose one owner, avoid double counting |

### Diagnostic Procedure for an Empty Query

**Step 1 — Check the event:** did the test case actually pass through the recording point? If no tool invocation occurred, a lazily created Timer might not exist yet.

**Step 2 — Check the registry:** did `MeterRegistry` receive the meter with the expected logical name, type, and tags?

**Step 3 — Check the scrape:** what families and samples appear, and what are their units/suffixes? Are there name collisions?

**Step 4 — Check the Prometheus target:** is scraping succeeding, timely, and retained?

**Step 5 — Check PromQL:** is there an error in sample name, label filter, time range, histogram mode, or arithmetic?

**Step 6 — Check business semantics:** if the query returns data yet the meaning looks wrong, revisit the metric dictionary, event source, and oracle.

An empty dashboard panel can be a **presentation/collection bug**, not proof that the Spring AI application stopped calling the model. Likewise, a lower Timer value does not prove fact-checking quality improved.

## 17. Reading Spring AI Evaluation Results Across Both Naming Layers

Suppose two prompt versions A and B are run on the **same 200 case-runs**, same RAG document snapshot, and same evaluator rubric. Illustrative figures:

| Metric and unit | Prompt A | Prompt B |
| --- | ---: | ---: |
| Verified task success (%) | 84% | 88% |
| Fact checking PASS on gradable cases (%) | 91% | 86% |
| Model latency p95 (s) | 1.4 | 2.1 |
| Mean tool latency (ms) | 120 | 135 |
| Input tokens/model request | 800 | 1,150 |
| Tool executions/user task | 1.7 | 2.3 |
| Estimated cost/verified success (USD) | 0.010 | 0.016 |

If the metric dictionary specifies that the model Timer exports seconds, yet a new dashboard labels it milliseconds, viewers might think model latency dropped 1,000x. Before concluding Prompt B is faster or slower, check **series names, unit conversions, model filters, and measurement windows**.

Once measurements are verified, Prompt B shows higher verified task success but **worse fact checking**, higher latency, more tokens, more tool calls, and higher cost. This cannot be decided from a single metric alone.

### 17.1. Assigning a Meaningful Error Class

A RAG case might FAIL due to:

- **wrong_source_version**: retrieved an outdated policy version.
- **unsupported_claim**: answer contains a statement unsupported by sources.
- **wrong_tool_arguments**: used wrong `orderId` or date.
- **false_completion_claim**: claimed COMPLETED when backend was only ACCEPTED.

Error class is a bounded tag useful for dashboard aggregation, while detailed `case_id`, `document_id`, or tool call IDs stay in evaluation traces/audits. That balances **high-level metrics** with **investigative evidence** without exploding cardinality.

### 17.2. Comparing Error Sources

When Prompt B makes more tool calls:

1. Check if the model proposes redundant tools.
2. Check if the dispatcher retries due to timeouts.
3. Check if RAG returns insufficient sources, forcing extra retrievals.
4. Check if memory drops facts already obtained in prior turns.
5. Check actual backend events to see if duplicate side effects occurred.

Tool call Counters and tool duration Timers tell only part of the story. Correct tool selection, context retention, and business outcome must be verified by an **independent oracle**.

## 18. Hands-On Exercise

**Context:** A Spring AI application uses Micrometer to monitor two tools—reading orders and retrieving policies—alongside a relevance/fact-checking evaluator. You need to configure a Prometheus dashboard for the development team.

### Part A — Predict Names, Then Verify Beyond Predictions

1. Register a logical Counter **app.ai.eval.case.completed** with `baseUnit=cases`.
2. Register a logical Timer **app.ai.tool.execution.duration**.
3. Register a logical Summary **app.ai.rag.retrieval.size** with `baseUnit=documents`.
4. Register a logical Gauge **app.ai.tool.inflight** with `baseUnit=calls`.
5. Write down your **expected** series names, then run the registry to obtain the **actual scrape**; compare the two lists.
6. Document any differences if your project's Prometheus client library uses different suffix rules than the examples.

### Part B — Pick the Right Sample and Unit

1. Record two tool durations: 125 ms and 750 ms. Verify Timer `count=2` and `sum=0.875` seconds.
2. Explain why `_count` must never be used as latency.
3. Record Summary values 3 and 7 documents; compute the mean 5 documents/retrieval from `_sum/_count`.
4. Change the in-flight Gauge from 2 to 0; explain why a Gauge is not a Counter.
5. Enable histograms and write a p95 query by `tool_family`; verify buckets actually exist.

### Part C — Actuator and PromQL

1. Compare the list at **/actuator/metrics** with the names at **/actuator/prometheus** in an authorized environment.
2. Write PromQL for PASS rate, coverage, mean tool latency, p95 tool latency, and in-flight calls.
3. If Prometheus returns empty, use the **registry → scrape → target → query** procedure to locate the issue.
4. Check that all chart axes display the correct seconds/milliseconds, cases/second, or percentage ratios.

### Part D — Contract Testing and Upgrades

1. Write a metric dictionary for all four registered meters.
2. Try creating two different logical names that could normalize to the same name; verify your test suite catches the collision.
3. Add a simulated `user_id` tag with thousands of values and explain why it must be removed before production.
4. Simulate an exporter upgrade: capture series lists from version A and B and tabulate changes in names, tags, units, and types.
5. Propose a migration plan for dashboards and alerts without losing the ability to detect Spring AI quality regressions.

### Self-Check Questions

- How does the name in **Meter.Id** differ from a Prometheus time-series name?
- Why does a Timer in Java have only one name while Prometheus can export `_count`, `_sum`, and `_bucket`?
- Does `_seconds_count` have units of seconds?
- To compute mean tool execution time, which series are required?
- Why does `_bucket` not always exist?
- Can you average per-instance p95 values to obtain overall p95?
- When using a Counter with `baseUnit=cases`, why check actual series names instead of manually appending suffixes?
- Why should `case_id` or prompts not be used as labels?
- When upgrading Micrometer, if a dashboard loses data, does that mean the model stopped working?
- Why is editing the metric name in code not the first step to fix an empty PromQL query?
- Does a tool returning HTTP 200 prove the business task completed?
- Why does Spring AI evaluation need metrics, traces, and an oracle together?

## 19. Key Takeaways

1. **Micrometer names and Prometheus names are two separate layers.** `Meter.Id` holds logical name, tags, type, and unit; exporters can transform names and emit multiple series.
2. **Dots usually become underscores**, alongside unit rules and meter-type suffix rules. Simply replacing dots is not enough.
3. **Counters typically export cumulative series, Timers have count/sum, Histograms have buckets, Summaries have count/sum, and Gauges have an instantaneous value.** Optional statistics depend on configuration.
4. **A Timer's `count` is sample count, and `sum` is total duration**, commonly exported in seconds in Prometheus; mean requires `sum/count` over the same set.
5. **Never guess series names for dashboards.** Check `MeterRegistry` for logical names, then inspect the scrape output for actual Prometheus names and labels.
6. **Exported names can collide after normalization.** Do not manually append `_total`/`_count`/`_sum` to code names to force the exporter; govern names/units/tags as a contract.
7. **Cardinality and privacy matter.** Use bounded labels for metrics, and store individual IDs in access-controlled traces/audits.
8. **Test contracts before upgrading.** Diff metric families, sample names, units, types, and alerts; a telemetry change is not by itself a model quality regression.
9. **Metrics only describe operational behavior.** Correctness of RAG, tool calls, and business outcomes requires datasets/oracles and source-of-truth evidence; traces help pinpoint root causes.

## References

- [Micrometer Reference — Naming Meters](https://docs.micrometer.io/micrometer/reference/concepts/naming.html): logical names and registry naming conventions.
- [Micrometer Reference — Prometheus](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): Prometheus registry, client versions, and scraping.
- [Micrometer Reference — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): event counting properties.
- [Micrometer Reference — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): duration, count, and total time.
- [Micrometer Reference — Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html): numeric value samples and units.
- [Micrometer Reference — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html): instantaneous values.
- [Micrometer Reference — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): histograms, percentiles, and aggregation.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): observing ChatClient, models, tools, and Spring AI components.
- [Spring Boot Reference — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): registries, endpoints, and metric management.
- [Prometheus — Metric and Label Naming](https://prometheus.io/docs/practices/naming/): naming and unit conventions.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): histogram/summary series and quantiles.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate` and `histogram_quantile`.

**Version note:** the series names in this lesson are **examples of common patterns**, not a rigid contract for every Micrometer, Prometheus client, Spring Boot, or exporter version. When building real systems, inspect **Meter.Id**, the scrape endpoint, HELP/TYPE metadata, units, and labels of your exact running version before locking in PromQL, dashboards, or alerts.
