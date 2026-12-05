# Distinguishing No Data from a Zero Value

A Spring AI dashboard displaying **0 errors** can mean two completely opposite things: either the system observed requests and none failed, or the system failed to collect error metrics, Prometheus failed to scrape the target, or the meter was never registered. Both situations look like the number 0 if the dashboard auto-fills a default value. When that happens, a telemetry outage can be misread as a healthy system.

Conversely, a blank panel does not automatically prove the application is broken. There might be no traffic yet, no evaluation cases run yet, the metric may only be created lazily on first event, or label filters might exclude all series. **No data** and **a zero value** are semantically different states.

This lesson belongs to the **Metric Design** chapter in the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module evaluates Spring AI application quality using datasets, relevance and fact-checking criteria, and RAG/tool-calling tests; while measuring metrics, traces, cost, and latency to detect regression causes across prompt, model, and pipeline versions. Distinguishing missing from zero is essential so dashboards, SLOs, and regression reports do not draw false conclusions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **zero**, **empty result**, **missing series**, **no sample**, **NaN**, **stale series**, and **scrape failure**.
2. Explain why an unregistered Counter differs from a registered Counter holding value 0.
3. Understand Prometheus behavior when a selector matches no series, when `rate` lacks enough samples, and when a target fails to scrape.
4. Use `absent()`, `absent_over_time()`, `up`, `or vector(0)`, and PromQL operators intentionally.
5. Design dashboards that distinguish **No traffic**, **No data**, **Zero events**, and **Telemetry unavailable**.
6. Apply the same principle to evaluation: a relevance score of 0 differs from ungraded, no documents, evaluator timeout, or skipped cases.
7. Use Micrometer to pre-initialize meters, maintain Gauge/Counter lifecycles, and inspect data at the registry/exporter.
8. Design completeness, freshness, and coverage metrics to detect missing observability data.
9. Write alerts and tests protecting against false greens and false zeros in Spring AI applications.

## 2. Four States That Must Not Be Conflated

Start with four questions:

- **Was an event observed?**
- **Was a sample collected?**
- **What value does the sample hold?**
- **If no sample exists, do we know why?**

Example with a tool-timeout metric:

| State | Meaning | What can be concluded |
| --- | --- | --- |
| Sample exists, value 0 | Metric was recorded/collected and currently has 0 cumulative timeouts (or Gauge is 0) | Observed data with value 0 |
| Series does not exist | Never registered, label combination absent, filtered out, or exporter did not emit | Timeout count unknown |
| Query returns empty vector | Selector found no matching series/samples in the query scope | No matching result, not the number 0 |
| Query returns `NaN` | Undefined arithmetic or special input values | Cannot be interpreted as zero |

### 2.1. Zero Is a Meaningful Observation

A value of 0 can mean:

- No requests are currently in-flight at scrape time.
- The Counter was registered and has recorded zero events so far.
- Out of 100 evaluation cases, zero cases FAILED.
- Retrieval executed validly yet returned 0 documents.
- 50 requests were evaluated by the limiter and 0 were rejected.

In every example, 0 is meaningful because **there was an actual measurement or valid denominator/observation condition**.

### 2.2. Missing Means Lack of Evidence

A series may fail to appear because:

- The meter was not created because that code path has not executed.
- No event triggered lazy meter registration.
- That label combination has never occurred.
- The meter was denied by `MeterFilter` or filtered by the registry.
- The endpoint does not expose that metric.
- The Prometheus target has not been scraped or scraping failed.
- The selector uses the wrong name or labels.
- `rate()` lacked enough samples in the window.
- The series became stale after no longer being scraped.

You cannot infer zero events merely from the absence of a series.

### 2.3. Quick Decision Table

| Observation | Right interpretation | Wrong interpretation |
| --- | --- | --- |
| Counter sample = 0 | Zero events observed | No data |
| Gauge sample = 0 | Current value is zero | Never scraped |
| Selector returns empty | No matching series/sample | Metric equals 0 |
| `up = 0` | Target scrape failed | Application is definitely not running |
| `up` does not exist | No `up` series in query range | Target is healthy |
| Evaluation has not run | No evaluation data | PASS rate = 100% |
| Evaluator returns score 0 | True score of 0 per rubric | Missing score |
| Retrieval returns a valid empty list | Zero documents retrieved | Retriever is down |

## 3. Spring AI Example: 0 Errors Differs from Missing Error Metric

Suppose the application has a logical Counter:

~~~text
app.ai.tool.execution.failed
~~~

Two states:

**Case A — initialized and zero failures**

~~~text
app_ai_tool_execution_failed_total{
  tool_family="retrieval"
} 0
~~~

**Case B — no series**

~~~text
# No matching samples in scrape.
~~~

In Case A, we have a series and value 0. In Case B, the meter may not have been registered, the label may never have occurred, or data was lost. Dashboards must not turn Case B into the same conclusion as Case A without additional evidence.

### 3.1. A Realistic Scenario

A new deployment rolls out, and no request has called the `payment` tool yet. If instrumentation registers the Counter only inside the catch block, `tool.execution.failed` with `tool_family=payment` does not exist yet. The payment error panel is blank. Operators cannot conclude payment has had no errors; nor can they conclude the payment tool was exercised and succeeded.

If the application pre-registers key Counters for every supported tool family, the series can export 0 even before any failure occurs. Still, execution count remains 0; you need request/execution counts to tell whether the tool was actually called.

### 3.2. Both Metrics May Be Needed Together

To distinguish "no errors" from "never executed", you can track:

| Metric | Meaning |
| --- | --- |
| `app.ai.tool.execution.completed` | Completed tool executions |
| `app.ai.tool.execution.failed` | Tool executions ending in failure |

If `completed = 0` and `failed = 0`, no execution has occurred yet. If `completed = 100` and `failed = 0`, 100 executions ran with zero recorded failures. If `completed` has no series while `failed = 0`, instrumentation may be insufficient to draw conclusions.

In many cases, a single Timer with `count` and an `outcome` tag can substitute for duplicate Counters. What matters is that the metric contract defines the **unit of observation** and how series are created.

## 4. Missing Data Has Multiple Causes

Missing data is a symptom; to understand it, locate which layer is missing it.

| Layer | Cause | Example |
| --- | --- | --- |
| Application | Code path has not run or lazy meter not registered | No tool invocation yet |
| Instrumentation | Meter filtered out or wrong registry | `MeterFilter.deny()` |
| Actuator/exporter | Endpoint not exposed or wrong base path | `/actuator/prometheus` unavailable |
| Scrape | Target DOWN, auth/path/network failure | Prometheus fails to scrape metrics |
| Storage | Retention, ingestion failure, or stale series | No samples left in query range |
| Query | Wrong metric name/label/range | Filtering `outcome=ok` when value is `success` |
| Dashboard | Null converted to 0 | Panel shows false green |
| Evaluation pipeline | Batch not run, evaluator error, or case skipped | No verdict |

### 4.1. Check in Order

~~~mermaid
flowchart TD
    A["Empty panel or empty query"] --> B{"Is the target being scraped?"}
    B -->|No| C["Check up, target health, path, auth, network"]
    B -->|Yes| D{"Is the metric in scrape output?"}
    D -->|No| E["Check MeterRegistry, lazy registration, filters, labels"]
    D -->|Yes| F{"Does selector match series?"}
    F -->|No| G["Fix metric name, label matchers, range"]
    F -->|Yes| H{"Does query function have enough samples?"}
    H -->|No| I["Check rate window, scrape interval, staleness"]
    H -->|Yes| J["Read value and unit; distinguish zero/NaN"]
~~~

Do not start by slapping `or vector(0)` onto every query. First understand **why the series is missing**.

## 5. Prometheus Data Model: Empty Vector Is Not Zero

PromQL returns one of four result types:

- **Instant vector:** set of time series with a sample at the evaluation timestamp.
- **Range vector:** set of sample ranges over a time span.
- **Scalar:** a single numeric value.
- **String:** a string value (rarely used in typical dashboards).

A selector:

~~~promql
app_ai_tool_execution_failed_total
~~~

if no matching series is found, returns an **empty instant vector**. It does not synthesize a series with value 0.

### 5.1. `sum()` Over Empty Data

A common misconception is that:

~~~promql
sum(app_ai_tool_execution_failed_total)
~~~

returns 0 when no series exist. In reality, aggregating an empty vector returns an **empty vector**, not a scalar 0. If a dashboard wants to display 0, define an explicit fallback and verify conditions ensuring missing truly means zero.

### 5.2. Comparisons Do Not Synthesize Series Either

~~~promql
app_ai_tool_execution_failed_total == 0
~~~

This only filters existing series whose value equals 0. If the series does not exist, the result remains empty. You cannot use this expression to catch both zero and missing at once.

### 5.3. `NaN` Is Not Zero

Example:

~~~promql
0 / 0
~~~

Dividing `0/0` yields `NaN`; dividing a positive number by 0 can yield `+Inf` under IEEE 754 arithmetic. `NaN` means **Not a Number**, not that the metric equals 0. Inspect the denominator, selector, and dashboard rendering behavior.

Some panels hide `NaN`, show null, or leave blank depending on the frontend. Never infer solely from colors or display labels; inspect the query result and raw values.

## 6. `up`: Target Scrape Succeeded or Failed

Prometheus generates the `up` metric for every scraped target:

- `up = 1`: the target's most recent scrape succeeded.
- `up = 0`: the most recent scrape failed.
- No `up` series: target is outside discovery/query scope or no longer present within the lookup window.

Example:

~~~promql
up{job="spring-ai"}
~~~

Check which targets are failing scrapes:

~~~promql
up{job="spring-ai"} == 0
~~~

The second expression returns only existing `up` series with value 0; targets with no `up` series will not appear in the result.

### 6.1. Target DOWN Differs from Application Metric Being 0

If `up=0`, Prometheus did not obtain a successful scrape. An application Counter not updating during that scrape does not mean the Counter is 0. Older values may persist in storage under staleness/lookback rules, or a range query may include samples from before the target failed.

Do not interpret a flat chart while the target is DOWN as the system having zero errors.

### 6.2. Target Missing from Discovery

If a target disappears from service discovery or gets dropped by relabeling, `up` can vanish after Prometheus processes stale markers. Track **target inventory/expected targets** too if you want to alert on missing targets; `up` alone cannot detect targets that should exist but were never discovered.

## 7. Staleness and Lookback: Why Series Can Disappear

Prometheus stores samples with timestamps. When a series stops being scraped or disappears from exposition, the system can mark the series **stale**. Instant queries only select samples satisfying lookback and staleness rules.

### 7.1. Lookback Delta

A Prometheus instant selector typically looks for the most recent sample within a lookback window (commonly 5 minutes by default, configurable). If no sample is recent enough, the series drops out of the instant vector.

This means:

- A metric that had a value 5 minutes ago can vanish from instant queries once staleness/lookback expires.
- A series with no fresh samples cannot be treated as zero.
- Range queries may still show history prior to when the series went stale.

### 7.2. `absent()` and `absent_over_time()`

`absent()` returns a single series with value 1 if the input expression yields no series; if at least one series exists, it returns empty.

~~~promql
absent(app_ai_request_completed_total)
~~~

This query helps alert when a metric family is completely absent, though it does not distinguish an unregistered metric from a scrape failure or typo in the query name. Pair it with `up` and expected targets.

`absent_over_time()` checks for zero samples over a time range:

~~~promql
absent_over_time(app_ai_request_completed_total[10m])
~~~

This is useful to detect a metric missing for 10 minutes. However, if the service truly receives no traffic or uses lazy registration, the alert can false-positive. Pair with a heartbeat/registration metric or traffic conditions.

## 8. Detecting Missing Data Per Group

`absent()` is typically used when **an entire selector returns nothing**. If a metric has multiple label values and only one group is missing while others exist, `absent()` will not report that specific missing group.

For example, `retrieval` and `order` exist while `payment` has no series yet:

~~~text
app_ai_tool_execution_completed_total{tool_family="retrieval"} 10
app_ai_tool_execution_completed_total{tool_family="order"} 7
~~~

Query:

~~~promql
absent(app_ai_tool_execution_completed_total)
~~~

returns an empty vector because the metric family still has at least one series. It does not indicate `payment` is missing.

### 8.1. Using an Info Metric as Expected Dimensions

If the application emits an info metric for configured tool families:

~~~text
app_ai_tool_family_info{tool_family="retrieval"} 1
app_ai_tool_family_info{tool_family="order"} 1
app_ai_tool_family_info{tool_family="payment"} 1
~~~

you can compare expected dimensions against actual dimensions:

~~~promql
app_ai_tool_family_info
unless on (tool_family)
group by (tool_family) (
  app_ai_tool_execution_completed_total
)
~~~

The result lists tool families present in the catalog that do not yet have execution series. That means **no execution series seen yet**, not automatically an error; the tool may simply not have been called. Dashboards should clearly label it "no execution samples yet".

If you want to display zero executions, you can use the info set to synthesize 0:

~~~promql
sum by (tool_family) (
  app_ai_tool_execution_completed_total
)
or on (tool_family)
(
  0 * max by (tool_family) (app_ai_tool_family_info)
)
~~~

`max by (tool_family)` deduplicates identical families when the info metric is scraped across multiple instances. This query assumes the info metric is registered for the exact set of tool families and the execution Counter is initialized/exported properly. If the goal is a windowed rate, apply `rate()` before aggregating and ensure enough samples; never blindly turn an empty rate caused by missed scrapes into zero.

### 8.2. A Missing Label Combination Can Be Valid

Not every `outcome × tool_family` combination has to exist. If `payment` has never timed out, `payment/timeout` may not exist yet. To assert **0 timeouts**, use one of:

- Pre-initialize Counters for all valid combinations and ensure the exporter emits them.
- Use an info metric for expected combinations with conditional zero fallback.
- Use an event store/aggregation job generating reports with complete denominators.

Do not pre-initialize every combination if the taxonomy is huge; pre-initialization increases cardinality too. Only initialize dimensions truly needed operationally.

### 8.3. `absent_over_time` Does Not Prove the Service Is Down

`absent_over_time(metric[10m])` only proves no matching sample arrived in that window. The cause could be zero events, lazy meters, scrape failures, or renamed metrics. Combine with `up`, heartbeat/application info metrics, request counters, and expected target inventory.

## 9. Designing Metrics for Completeness and Freshness

If a dashboard must separate no traffic from telemetry failure, measure **observability health** as part of the system.

### 9.1. Application Heartbeat

A Gauge or Info metric can be registered at application startup:

~~~java
Gauge.builder("app.ai.telemetry.ready",
                telemetryState, state -> state.isReady() ? 1 : 0)
        .description("Application telemetry initialization state")
        .register(registry);
~~~

`telemetryState` must remain strongly referenced and follow lifecycle updates. Value 1 means instrumentation initialized per contract; it does not prove every meter works or no events were dropped.

A static info metric like service build metadata helps confirm the service/version is being scraped. Never use timestamps as labels; if a heartbeat timestamp is needed, use a numeric Gauge with epoch seconds or a timestamp metric per chosen convention.

### 9.2. Heartbeat Differs from Traffic

A service can be healthy with zero requests. Therefore:

- Heartbeat/target health answers **is the service observed and telemetry ready?**
- Request counter answers **is there traffic?**
- Error counter answers **how many errors were observed?**
- Evaluation batch counter answers **how many cases ran?**

Do not use one metric to answer all four questions.

### 9.3. Data Freshness

A panel can have old samples without fresh ones. Track the timestamp of the last observation or heartbeat. With an application-updated timestamp Gauge:

~~~promql
time() - app_ai_telemetry_last_successful_observation_timestamp_seconds
~~~

The result is the age of the last successful observation in seconds, when the timestamp metric is present. If the selector is empty, the result is empty; pair with a separate missing alert. The timestamp must be the sample value in epoch seconds, never a label.

### 9.4. Completeness and Coverage for Evaluation

A batch has 100 cases:

~~~text
cases_expected = 100
cases_started = 100
cases_completed = 96
cases_pass = 80
cases_fail = 12
cases_inconclusive = 4
~~~

We have:

- **Completion coverage** = 96/100 = 96%.
- **Pass rate on conclusive cases** = 80/(80+12) ≈ 86.96%.
- **Inconclusive rate on completed cases** = 4/96 ≈ 4.17%.
- **Pass yield on all expected cases** = 80/100 = 80%.

Never report a single ratio without stating the denominator. Four INCONCLUSIVE cases and four unfinished cases are two distinct groups; both must be surfaced separately.

A batch that has not run does not have a 0% or 100% pass rate. It has **No evaluation data**.

## 10. Dashboards: Clearly Displaying No Data, No Traffic, and Zero

Dashboards are where missing data most easily turns into a false green. Define display states for every panel.

### 10.1. Four Panel States

| State | Condition | Recommended display |
| --- | --- | --- |
| **Zero** | Valid sample exists and value equals 0 | Display 0 with unit |
| **No traffic** | Telemetry works yet zero requests in window | Display "No traffic" |
| **No data** | No sample or empty query, cause undetermined | Display "No data" |
| **Telemetry unavailable** | Target down, scrape error, or lost heartbeat | Separate warning, never paint green |

If a panel only supports numeric values, use null/NaN/no-value states alongside a scrape/heartbeat status panel. Never force every state to 0 just to keep a line chart continuous.

### 10.2. Grafana No Data and Null Handling

Grafana provides No Data/Null handling options at the panel or alert rule level depending on version and datasource type. Check actual configuration:

- No Data can render as N/A or trigger a dedicated alert state.
- Null can be connected, skipped, or replaced depending on display mode.
- Alert rules can distinguish Normal, Pending, Alerting, No Data, and Error.

Never assume Grafana automatically turns empty queries into zero. Inspect the query inspector, raw data, and alert states for your exact version.

### 10.3. Example Dashboard Layout

~~~text
┌───────────────────────────────┬───────────────────────────────┐
│ Scrape / heartbeat            │ Request traffic                │
│ up = 1, telemetry_ready = 1    │ 0 requests/s -> No traffic     │
├───────────────────────────────┼───────────────────────────────┤
│ Tool failures                 │ Tool execution count           │
│ 0 observed failures            │ 0 executions                   │
├───────────────────────────────┼───────────────────────────────┤
│ Evaluation coverage           │ Evaluation pass rate           │
│ 96 / 100 cases completed      │ 80 / 92 decided cases          │
└───────────────────────────────┴───────────────────────────────┘
~~~

This example shows **zero failures** can only be interpreted alongside traffic/execution counts and health. Evaluation pass rate needs the decided-cases denominator and separate coverage.

## 11. Alerting: Zero, Missing, and Stale Alerts Differ

An alert should state clearly which condition it detects:

### 11.1. Alert on Target Scrape Failure

~~~promql
up{job="spring-ai"} == 0
~~~

This catches targets with an `up` series whose latest scrape failed. Handle missing `up` separately.

### 11.2. Alert on Metric Family Having No Samples

~~~promql
absent_over_time(app_ai_request_completed_total[10m])
~~~

This alert requires appropriate traffic/expected-target conditions; if the service receives no requests for 10 minutes, it can false-positive when metrics are only created on request execution.

### 11.3. Alert on Lost Application Heartbeat

~~~promql
absent_over_time(app_ai_telemetry_ready[5m])
~~~

Useful if the metric is registered at application startup and scraped periodically. Pair with `up` to separate target down from instrumentation failing to emit heartbeat.

### 11.4. Alert on Traffic Present Without Execution Metrics

Suppose the request counter is pre-initialized while tool executions emit only when called:

~~~promql
sum(rate(app_ai_request_completed_total[5m])) > 0
and
absent_over_time(app_ai_tool_execution_completed_total[5m])
~~~

This is only worth investigating if the application contract expects requests to invoke tools. If many requests are chat-only, missing tool executions is not an error. Add `route`/`case_type` or an expected-component metric.

### 11.5. Do Not Alert on "Zero Errors" as an Incident

Condition:

~~~promql
app_ai_tool_execution_failed_total == 0
~~~

is normally not an incident; it is a healthy state when the series exists, traffic is present, and telemetry is valid. Alerts should target rising error rates, missing series, scrape failures, or lost heartbeats. **Zero is not an incident; zero without evidence is the problem.**

## 12. `or vector(0)` and the Risk of Creating False Zeros

PromQL can use the **or** set operator to supply a fallback when the left-hand expression returns no series:

~~~promql
sum(rate(app_ai_tool_execution_failed_total[5m])) or vector(0)
~~~

If the left side has results, they are kept. If the left side is empty, `vector(0)` creates an instant vector with value 0 and no labels. This can be useful for **a single global total** once the team has verified that missing series truly means zero events in scope.

However, it can also mask unreachable targets, renamed metrics after deploy, filtered/unregistered meters, typos in selectors, or zero traffic. Therefore, use a zero fallback only when an independent signal proves **the data source is active and the observation scope is registered**.

### 12.1. `vector(0)` Does Not Preserve Labels

Suppose a panel displays tool failures by `tool_family`. Query:

~~~promql
sum by (tool_family) (
  rate(app_ai_tool_execution_failed_total[5m])
) or vector(0)
~~~

`vector(0)` does not know which `tool_family` values to display. When the left side is empty, it produces a single unlabeled series. When the left side has series with `tool_family` labels, `vector(0)`'s empty label set does not match them either, so it can emit an extra unlabeled zero series alongside the grouped ones. Never use this fallback on grouped panels; use info metrics/pre-initialization if per-family zeros are needed.

### 12.2. Creating Fallbacks Over a Known Group Set

If the application initializes an info metric for supported tool families:

~~~text
app_ai_tool_family_info{tool_family="retrieval"} 1
app_ai_tool_family_info{tool_family="order"} 1
app_ai_tool_family_info{tool_family="payment"} 1
~~~

you can use it as the canonical value set to synthesize zeros for families without failures:

~~~promql
sum by (tool_family) (
  rate(app_ai_tool_execution_failed_total[5m])
)
or on (tool_family)
(
  0 * max by (tool_family) (app_ai_tool_family_info)
)
~~~

The right side produces 0 while retaining the `tool_family` label from the info metric; `max by` deduplicates identical families across multiple instances. This technique works when **expected groups are known and stably registered**. The info metric must be properly initialized, low-cardinality, and independently monitored; if it goes missing too, the fallback cannot synthesize expected groups.

### 12.3. Pre-Initializing Series Is Often Clearer Than Fallbacks

For a bounded outcome/tool family set, register Counters at application startup:

~~~java
for (ToolFamily family : ToolFamily.values()) {
    Counter.builder("app.ai.tool.execution.failed")
            .tag("tool_family", family.value())
            .register(registry);
}
~~~

When supported by the registry/exporter and the meter is registered, the series can export with an initial value of 0. With lazy instrumentation that creates meters only on failure, series will not exist for groups that have never failed.

**Pre-initialization only solves missingness caused by unregistered meters in known dimensions.** It does not solve scrape failures, exporter filters, bad queries, or disappearing targets.

## 13. Counter, Gauge, and Meter Lifecycle in Micrometer

Micrometer distinguishes cumulative values from instantaneous values. Initializing meters and keeping data sources alive determines whether series appear.

### 13.1. Pre-Registered Counter vs. Counter Registered on Error

Pre-registered:

~~~java
Counter failures = Counter.builder("app.ai.tool.execution.failed")
        .description("Failed tool executions")
        .tag("tool_family", "retrieval")
        .register(registry);

// Not incremented yet; counter is registered with initial value 0.
~~~

Lazy registration in the error branch:

~~~java
if (toolFailed) {
    Counter.builder("app.ai.tool.execution.failed")
            .tag("tool_family", family)
            .register(registry)
            .increment();
}
~~~

In the second example, if the tool has never failed, the meter may not be registered and the series will not appear. This is a crucial distinction when designing dashboards by outcome.

### 13.2. Counters Only Increase; Never Represent Current State

A Counter represents cumulative events since the process/meter started. When registered with no events yet, value 0 is valid. On process restart, Counters can reset; PromQL `rate`/`increase` handle counter resets under proper scraping conditions.

Never use a Counter to represent currently running requests. Use a Gauge for instantaneous state.

### 13.3. A Gauge Equal to 0 Differs from a Non-Existent Gauge

~~~java
AtomicInteger inFlight = new AtomicInteger(0);

Gauge.builder("app.ai.request.inflight",
                inFlight, AtomicInteger::get)
        .register(registry);
~~~

If the Gauge is registered and the source object is alive, a sample of 0 means **zero requests are currently in-flight**. If the Gauge was never registered, queries may return empty. If the source object is garbage-collected, the Gauge can stop reporting expected values; maintain a strong reference throughout the lifecycle.

### 13.4. `FunctionCounter` and Object-Backed Gauges

Some meters read values from a tracked object. If the object no longer exists, the meter may stop supplying values or return invalid states depending on type and implementation. Never register a Gauge against a temporary object whose reference is dropped immediately.

Keep state sources alive, verify scrape output, and verify bean/registry lifecycles.

### 13.5. Never Increment a Counter Just to Create a Zero

Do not increment and subtract a Counter trying to create a zero sample; Counters are not designed to decrease. Register the meter without incrementing, or initialize an appropriate info/gauge metric. If your exporter configuration does not emit zero meters, verify via scrape rather than assuming.

## 14. Reading `rate()` and `increase()` When Samples Are Missing

`rate()` and `increase()` require enough samples in the range vector to compute change. If the range contains fewer than two samples, the expression typically yields no result for that series.

Example:

~~~promql
rate(app_ai_tool_execution_failed_total[5m])
~~~

If the target was scraped only once in 5 minutes or the metric appeared near the end of the window, the result may be empty. That **does not mean the rate is 0**.

### 14.1. Pick Range Based on Scrape Interval and Traffic

With a 30-second scrape interval, a 1-minute range typically contains only two or three samples under steady scraping. Scrape delays, target restarts, or newly appearing metrics can leave too few samples. Longer ranges increase sample availability at the cost of slower reaction.

Choose windows matching scrape interval, real traffic, ingestion latency, alert/dashboard goals, and evaluation batch length. Never copy-paste the same range across every metric from another dashboard.

### 14.2. `increase()` Returns Estimated Events in the Range

~~~promql
increase(app_ai_tool_execution_failed_total[15m])
~~~

This is the estimated Counter increase over 15 minutes, which may be extrapolated to the range boundaries. It is not always an exact integer when scrapes do not align with window edges.

Without enough samples, the result can still be empty. Do not add a zero fallback before confirming traffic and healthy scraping.

### 14.3. Aggregation Does Not Turn Missing Data into Zero

~~~promql
sum by (tool_family) (
  rate(app_ai_tool_execution_failed_total[5m])
)
~~~

If a `tool_family` has no input series, that group does not appear in the output. `sum` does not synthesize every group in the taxonomy. Use info metrics or pre-initialization if dashboards must display all groups at zero.

## 15. Evaluation: Score of 0 Differs from No Result Yet

The zero/missing principle does not apply only to Prometheus. In a Spring AI evaluation system, a score of 0 can be a valid rubric grade; a missing score can mean the evaluator never ran, errored, or the case was not graded.

### 15.1. Relevance Score

| State | Meaning | How to report |
| --- | --- | --- |
| Score = 0.0 | Evaluator graded and judged irrelevant per rubric | Keep score sample 0 |
| Score = 0.7 | Evaluator graded, moderate score per rubric | Keep score sample 0.7 |
| Score missing | No score result | UNKNOWN/NOT_EVALUATED |
| Evaluator timeout | Judge did not return within deadline | EVALUATOR_ERROR or INCONCLUSIVE |
| Case skipped | Case skipped per policy | SKIPPED, never count as score 0 |

Replacing missing scores with 0 artificially drags down mean relevance. Dropping all missing scores without reporting coverage artificially inflates mean relevance by keeping only easy-to-grade cases.

### 15.2. RAG Retrieval Returns 0 Documents

Three distinct states:

1. **Retrieval executed, valid empty result:** query succeeded yet no qualifying documents matched. Retrieved documents = 0.
2. **Retrieval not executed:** pipeline skipped the retriever, e.g. a non-RAG route. This is NOT_APPLICABLE or NOT_RUN.
3. **Retrieval failed:** vector store timeout or connection error; unknown how many documents would have matched.

Never collapse all three into `documents=0`. Recording 0 documents on a failed retrieval misleads teams into thinking the retriever is healthy and just found no sources.

### 15.3. Fact Checking and Groundedness

A claim is graded:

- SUPPORTED: supporting evidence exists.
- UNSUPPORTED: checked and insufficient evidence found.
- CONTRADICTED: authoritative source contradicts the claim.
- INCONCLUSIVE: insufficient evidence or evaluator could not conclude.
- NOT_CHECKED: policy did not require grading this claim.

Do not assign score 0 to every non-SUPPORTED state. If a rubric assigns score 0 to UNSUPPORTED, keep INCONCLUSIVE/NOT_CHECKED separate so missing evidence does not turn into a false verdict.

### 15.4. Token Usage of 0 Differs from Unavailable Usage

A model request can genuinely use 0 output tokens if refused before generation starts, whereas if the provider returns no usage metadata, that is **unknown/missing**, not 0 tokens.

If the system estimates tokens from prompts, separate provider-reported input/output tokens, application-estimated tokens, and usage unavailable. Never record `estimated=0` when the tokenizer did not run or metadata is absent. Never mix estimated and reported values in the same series without a clear source/estimation-method dimension.

### 15.5. Cost of 0 Differs from Unknown Cost

Cost equal to 0 can be true when requests are free per policy, run on an unbilled local model, or incur no billable usage. If model pricing, usage, or currency is unknown, cost is **unknown**, not 0 USD.

Never emit `cost=0` when pricing tables are missing. Report known estimated cost, provider billed cost if available, usage known but price unavailable, and usage unavailable. Also preserve currency units and distinguish estimated from billed.

## 16. Practical PromQL: Separating Zero, Missing, and No Traffic

Metric names in these examples are application-defined custom names. Verify actual scrape output and registry labels before using them.

### 16.1. Is There Traffic?

~~~promql
sum(rate(app_ai_request_started_total[5m]))
~~~

If the result is 0 and the series exists, samples were observed with zero request rate in the window. If the query returns empty, no series or insufficient samples exist. Inspect `up`/heartbeat too.

### 16.2. Are There Errors?

~~~promql
sum(increase(app_ai_tool_execution_failed_total[15m]))
~~~

A value of 0 means the Counter did not increase in the window, provided enough samples and valid series exist. An empty result does not mean zero failures.

### 16.3. Check Target Health

~~~promql
up{job="spring-ai"}
~~~

Combine with:

~~~promql
absent(up{job="spring-ai"})
~~~

The second expression detects when no `up` series match the selector. It does not know how many targets are expected; pair with expected target inventory or service discovery monitoring.

### 16.4. Check Metric Freshness

~~~promql
time() - app_ai_telemetry_last_successful_observation_timestamp_seconds
~~~

When the metric is present, a large value indicates stale observations. If the metric vanishes completely, this query returns empty; pair with `absent_over_time` to detect missingness.

### 16.5. Compute PASS Rate Without Turning Missing into 100%

~~~promql
sum(rate(app_ai_eval_case_completed_total{verdict="pass"}[15m]))
/
sum(rate(app_ai_eval_case_completed_total{verdict=~"pass|fail"}[15m]))
~~~

If there are no PASS/FAIL cases, the denominator is 0, or no series exist, the ratio is undefined. Dashboards must show N/A/no evaluated cases rather than filling 100%.

### 16.6. Evaluation Coverage

If expected and completed case Counters share the same run scope:

~~~promql
sum(app_ai_eval_case_completed_total)
/
sum(app_ai_eval_case_expected_total)
~~~

This applies only as an example for a single current batch if both metrics share the same scope and are properly reset/versioned. In production, cumulative Counters across multiple runs cannot be divided directly unless `expected`/`completed` share the same lifecycle. Use a Gauge for the active batch or store evaluation run summaries in a dedicated store.

### 16.7. No Traffic While Telemetry Remains Healthy

A status panel can combine:

~~~promql
up{job="spring-ai"} == 1
~~~

and:

~~~promql
sum(rate(app_ai_request_started_total[5m])) or vector(0)
~~~

The fallback traffic query can be read as zero only when `up=1` and the request metric is pre-initialized/stably exported. If the target is down or series are missing, the health panel must alert separately. Never use one fallback expression to represent both traffic and health.

### 16.8. `clamp_min` Does Not Fix Missing Data

~~~promql
clamp_min(
  sum(rate(app_ai_tool_execution_failed_total[5m])),
  0
)
~~~

`clamp_min` only clamps values of existing series in the result; it does not create series if the input is empty. Never use it as a way to turn missing into zero.

## 17. Java Micrometer Example: Pre-Initializing and Tracking Telemetry

The example below demonstrates a component pre-registering Counters for a bounded list of tool families, a request Counter, and telemetry-state Gauges. Names are application custom metrics.

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public final class AiMetricBootstrap {

    public enum ToolFamily {
        RETRIEVAL("retrieval"),
        ORDER("order"),
        PAYMENT("payment"),
        OTHER("other");

        private final String value;

        ToolFamily(String value) {
            this.value = value;
        }

        public String value() {
            return value;
        }
    }

    private final MeterRegistry registry;
    private final AtomicInteger inFlight = new AtomicInteger();
    private final AtomicInteger telemetryReady = new AtomicInteger(0);

    public AiMetricBootstrap(MeterRegistry registry) {
        this.registry = registry;
    }

    public void initialize() {
        // Pre-create series for known tool families.
        for (ToolFamily family : ToolFamily.values()) {
            Counter.builder("app.ai.tool.execution.failed")
                    .description("Failed tool executions")
                    .tag("tool_family", family.value())
                    .register(registry);

            Counter.builder("app.ai.tool.execution.completed")
                    .description("Completed tool executions")
                    .tag("tool_family", family.value())
                    .register(registry);
        }

        registry.counter("app.ai.request.started");

        Gauge.builder("app.ai.request.inflight",
                        inFlight, AtomicInteger::get)
                .description("Requests currently in flight")
                .register(registry);

        Gauge.builder("app.ai.telemetry.ready",
                        telemetryReady, AtomicInteger::get)
                .description("Telemetry initialization state")
                .register(registry);

        telemetryReady.set(1);
    }

    public void requestStarted() {
        registry.counter("app.ai.request.started").increment();
        inFlight.incrementAndGet();
    }

    public void requestFinished() {
        inFlight.decrementAndGet();
    }

    public void recordToolFailure(ToolFamily family) {
        registry.counter(
                "app.ai.tool.execution.failed",
                "tool_family", family.value())
                .increment();
    }

    public void recordToolCompleted(ToolFamily family) {
        registry.counter(
                "app.ai.tool.execution.completed",
                "tool_family", family.value())
                .increment();
    }
}
~~~

### 17.1. What This Example Proves and Does Not Prove

It proves the application can **pre-register a bounded set of meters** so zero-valued series have a chance to appear when the registry is scraped. It does not prove Prometheus scraped successfully, endpoints are exposed, all instances share the same taxonomy, metrics were not filtered, or requests never drop events.

Thus dashboards still need `up`, heartbeats, and metric completeness checks. Never treat pre-initialization as an end-to-end guarantee.

### 17.2. Managing Gauges in `finally`

When updating in-flight counts, use `try`/`finally` so the Gauge never gets stuck if a request throws an exception:

~~~java
metrics.requestStarted();
try {
    return handleAssistantRequest();
} finally {
    metrics.requestFinished();
}
~~~

For asynchronous work, decrement only when the `Future`/`Publisher` actually finishes or cancels per contract. Never decrement immediately upon returning a handle for work still running.

## 18. Testing Zero vs. Missing Distinction

A metric test suite should verify not only values, but also **series presence, initialization conditions, coverage, and scrape health**.

### 18.1. Registry Test: Meter Registered at Zero

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class ZeroVersusMissingTest {

    @Test
    void registeredCounterExistsAtZeroBeforeAnyFailure() {
        var registry = new SimpleMeterRegistry();

        Counter.builder("app.ai.tool.execution.failed")
                .tag("tool_family", "retrieval")
                .register(registry);

        var found = registry.find("app.ai.tool.execution.failed")
                .tag("tool_family", "retrieval")
                .counter();

        assertNotNull(found);
        assertEquals(0.0, found.count());
    }

    @Test
    void lazyCounterIsAbsentUntilFailurePathRuns() {
        var registry = new SimpleMeterRegistry();

        var before = registry.find("app.ai.tool.execution.failed")
                .tag("tool_family", "payment")
                .counter();

        // Meter for payment is not registered yet.
        assertNull(before);

        Counter.builder("app.ai.tool.execution.failed")
                .tag("tool_family", "payment")
                .register(registry)
                .increment();

        var after = registry.find("app.ai.tool.execution.failed")
                .tag("tool_family", "payment")
                .counter();

        assertNotNull(after);
        assertEquals(1.0, after.count());
    }
}
~~~

This example uses `SimpleMeterRegistry` to test Micrometer registration logic. To verify series names and values in Prometheus exposition, write an integration test with the appropriate Prometheus registry.

### 18.2. Query and Scrape Tests

In an integration environment:

1. Start the application with the configured registry/exporter.
2. Verify metrics endpoints and Prometheus scrape succeed.
3. Verify pre-registered meters emit zero samples if required by contract.
4. Skip lazy code paths and confirm those series do not appear yet.
5. Trigger the first event and confirm the series appears with the right value.
6. Cause a controlled target scrape failure in the test environment; confirm dashboards/alerts do not convert the scrape error into zero.
7. Test `rate` queries over a range with fewer than two samples and confirm dashboards show No data.

### 18.3. Evaluation Coverage Tests

With a batch fixture:

- 100 expected cases.
- 96 completed.
- 80 PASS.
- 12 FAIL.
- 4 INCONCLUSIVE.
- 4 not completed.

Verify reports keep completion coverage, pass rate on decided cases, inconclusive rate, and not-completed counts separate. Never replace missing verdicts with score 0.

### 18.4. Testing Empty Retrieval vs. Retrieval Failure

Create two cases:

1. Retriever runs successfully and returns an empty list.
2. Retriever throws a timeout exception.

The first case records retrieval execution success and document count 0. The second case records outcome `timeout`/`error`; document count must not automatically record 0 as if the query had finished. Whenever a document-count metric exists, pair it with a status or outcome for interpretation.

## 19. Hands-On Exercise

**Context:** A Spring AI application has a `ChatClient`, an order lookup tool, a policy retriever, and an evaluation runner. The dashboard currently shows 0 tool failures, yet the team does not know whether the tool has never been called or ran with no errors.

### Part A — Classify States

For each scenario, decide whether it is zero, missing, no traffic, no evaluation data, or telemetry unavailable:

1. The tool failure Counter is registered and holds value 0.
2. The tool failure Counter is created only on exception; no tool has failed yet.
3. The Prometheus target has `up=0`.
4. A Prometheus query returns an empty vector because the `tool_family` filter does not match.
5. 20 retrieval executions succeeded, each returning 0 documents.
6. The retriever was not called because the route is chat-only.
7. The evaluator timed out so there is no relevance score.
8. The evaluator graded a relevance score of exactly 0.
9. The evaluation batch has not run yet.
10. The evaluation batch has 100 expected cases, with only 80 completed.

### Part B — Write PromQL

1. Query checking target scrape health.
2. Query detecting a metric family with no samples for 10 minutes.
3. Query counting errors over 15 minutes when the series exists.
4. Query distinguishing no traffic from target down.
5. Query using an info metric to synthesize zero across known `tool_family` values.
6. Query computing pass rate without returning 100% when zero cases have been graded.
7. Query checking the age of the latest telemetry observation.

### Part C — Design Instrumentation

1. Pre-register Counters for `retrieval`, `order`, and `payment`.
2. Create an in-flight Gauge with a strongly held source object.
3. Create a heartbeat/telemetry-ready metric.
4. Specify which meters are lazy and which are pre-initialized.
5. Write tests proving a zero series differs from a missing series.
6. Verify scrape output and dashboard No Data behavior.

### Part D — Analyze an Evaluation Report

A batch has 100 expected cases: 80 PASS, 12 FAIL, 4 INCONCLUSIVE, 4 incomplete.

1. Compute completion coverage.
2. Compute pass rate on decided cases.
3. Compute pass yield across all expected cases.
4. Explain why the four INCONCLUSIVE cases and four incomplete cases must not be replaced with score 0.
5. If mean relevance score across the 92 conclusive cases is 0.82, how should coverage and sample scope be reported?

### Self-Check Questions

- Why does a query returning an empty vector not mean the metric equals 0?
- Does `sum()` over an empty vector automatically return scalar 0?
- Does `or vector(0)` preserve group label values?
- When should Counters be pre-initialized?
- Why does a Gauge equal to 0 differ from a missing Gauge?
- Does target `up=0` prove the application is not running?
- Does `absent()` detect a single missing label combination when other groups still exist?
- Why can `rate()` return empty when a new series has only one sample?
- Why does an evaluation batch that has not run not have a 0% or 100% pass rate?
- How does a relevance score of 0 differ from a missing score?
- How does retrieval returning an empty list differ from a retrieval timeout?
- How does a dashboard distinguish No traffic from Telemetry unavailable?

## 20. Key Takeaways

1. **Zero is an observed value; missing is a lack of evidence.** Never convert empty queries into zero automatically.
2. **Empty vectors, `NaN`, and stale series are not 0.** Check raw query results, sample timestamps, and scrape health.
3. **`up=0` differs from missing `up`.** A failed target scrape differs from a target absent from discovery or lacking series.
4. **Meter lifecycle determines whether series appear.** Pre-initialize meters for bounded dimensions when explicit zeros are needed.
5. **`or vector(0)` does not preserve labels and can mask scrape/query failures.** Use fallbacks only with expected dimensions and independent health signals.
6. **`rate()`/`increase()` require enough samples.** An empty query due to insufficient samples does not mean rate is 0.
7. **No traffic differs from No data.** Heartbeats, target health, and request counters must be observed separately.
8. **Evaluation score 0 differs from ungraded.** Keep INCONCLUSIVE, SKIPPED, evaluator errors, and missing evidence separate.
9. **Empty retrieval differs from retrieval failure.** Record `documents=0` only when the query ran and returned a valid empty result.
10. **Dashboards and alerts must surface completeness/freshness.** Avoid false greens caused by null handling or zero fallbacks.

## References

- [Prometheus — Querying Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vectors, range vectors, selectors, and lookback.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `absent`, `absent_over_time`, `rate`, `increase`, and `time`.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): set operators, `or`, `unless`, and vector matching.
- [Prometheus — Jobs and Instances](https://prometheus.io/docs/concepts/jobs_instances/): `up` metric and target scrape status.
- [Prometheus — Staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/#staleness): stale series behavior and instant selectors.
- [Micrometer Reference — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): Counter registration and semantics.
- [Micrometer Reference — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html): Gauges, object lifecycles, and instantaneous values.
- [Micrometer Reference — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): filtering meters and capping tag values.
- [Spring Boot Reference — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): registries, endpoints, and metric exporting.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/): observability for `ChatClient`, models, and tools.
- [Grafana Documentation — Alert rule evaluation](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/): No Data and Error states in alert evaluation.

**Version note:** zero-meter export behavior, Actuator endpoints, Prometheus lookback/staleness, and Grafana No Data handling depend on configuration, version, and datasource type. `app.ai` names in this lesson are application-defined example metrics. Before deploying, verify registry behavior, scrape output, query results, and dashboard behavior in your actual environment.
