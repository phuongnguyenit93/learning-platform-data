# Timer Measures Operation Duration Along with Count and Total Time

In Java applications, many operational questions revolve around time: how long a service call takes, how many times an operation has run, what the total processing time is, and how typical latency is changing. Micrometer provides `Timer` to record the duration of an operation along with the number of times the operation is performed.

A Timer is more than a stopwatch. It is a meter that can aggregate the number of recordings, total time, and configurable distribution statistics. As a result, an application can use the same instrumentation point to observe throughput, total time spent, and latency. This lesson introduces how to create a timer, record durations using the Micrometer API, read basic statistics, and choose the right distribution configuration.

## Objectives

After this lesson, you will be able to:

- Explain how a Timer records both the duration and the count of operations.
- Create a timer with an appropriate name and tags.
- Measure a block of code using `record(Runnable)`, `recordCallable`, or by recording a known duration.
- Read `count`, `totalTime`, `mean`, and `max` in the desired unit.
- Use `Timer.Sample` when tags need to be chosen after an operation finishes.
- Distinguish client-side percentile statistics from histograms that can be aggregated at the backend.

## What Does a Timer Measure?

A Timer is designed for operations that have a duration. Each recording contributes to two foundational measurements:

- **Count:** the number of times the operation has been recorded.
- **Total time:** the total duration of all recordings.

From these two measurements, the average duration can be calculated:

\[\text{mean} = \frac{\text{total time}}{\text{count}}\]

If no recordings have occurred yet, the mean is considered 0. A Timer can also provide the maximum value and distribution statistics when supported by the registry and configuration.

For example, suppose a timer records three service calls with durations of 40 ms, 60 ms, and 100 ms:

| Statistic | Value |
|---|---:|
| Count | 3 |
| Total time | 200 ms |
| Mean | 66.67 ms |
| Max | 100 ms |

Count indicates how many times the operation was recorded, including runs that end in an exception if wrapped with a `record` API; total time indicates the cumulative duration. These are two distinct quantities. An operation can have a high count with very fast individual runs, or a low count with a large total time because each run takes a long time.

A Timer is also useful for calculating processing rate. If the backend observes count increasing by 600 within one minute, the average rate during that interval is 10 operations/second. Rate is usually computed at the backend using operations on an increasing counter, such as PromQL `rate(metric_count[5m])`.

## When to Use a Timer?

Use a Timer when you want to measure the duration of an operation with a clear start and end point:

- Processing time of an HTTP request or a route.
- Database query execution time.
- Time spent calling a payment gateway or external service.
- Time spent processing a message or a batch.
- Execution time of a step in a business workflow.

If you only need to count how many times an event occurs without caring about duration, use a `Counter`. If you need to measure payload size or a numeric value that is not time, use a `DistributionSummary`. If you need to observe a long-running task that is still in progress and how much time has elapsed before it completes, consider `LongTaskTimer`.

There is no need to create a separate counter just to count occurrences of the same operation already measured by a timer. `Timer.count()` already provides that recording count.

## Creating and Registering a Timer

A Timer is registered through `MeterRegistry`. You can use the concise API:

~~~java
Timer timer = registry.timer(
    "checkout.processing",
    "operation", "authorize"
);
~~~

Or use the builder to declare a description, tags, and distribution configuration:

~~~java
Timer timer = Timer.builder("checkout.processing")
    .description("Checkout step processing time")
    .tag("operation", "authorize")
    .register(registry);
~~~

The meter name should describe the quantity being measured, while tags represent valuable dimensions for analysis. For example, `operation=authorize` can distinguish the payment authorization step from `operation=capture`. Tags must have a small and stable domain of values; do not put request IDs, user IDs, or URLs containing dynamic IDs into a timer.

When the same name and the same set of tags are registered multiple times on the same registry, Micrometer finds and reuses the corresponding meter. If the tags differ, a different meter ID is created. Therefore, design tags carefully before introducing instrumentation into high-traffic code paths.

## Recording Durations with Timer

### Using `record(Runnable)`

This is the direct approach when the code block being measured does not return a result:

~~~java
Timer timer = registry.timer("inventory.lookup");

timer.record(() -> {
    inventoryService.findAvailableItems();
});
~~~

Micrometer starts measuring before executing the code block and ends the measurement when the block finishes. The duration is recorded even if the code throws an exception; the exception is still propagated to the caller to handle.

This approach is suitable when you want to measure a short block of work without manually managing start and end timestamps.

### Using `recordCallable` When a Return Value Is Needed

If the operation returns a value, you can use `recordCallable`:

~~~java
Timer timer = registry.timer("catalog.search");

SearchResult result = timer.recordCallable(
    () -> catalogService.search(query)
);
~~~

The return value of the callable is returned to the caller. If the callable throws a checked exception, the calling method must handle or declare that exception. The Timer still records the execution duration of the callable.

### Recording a Known Duration

When you already have a duration from another source or are writing a deterministic example, you can call `record(long, TimeUnit)`:

~~~java
timer.record(120, TimeUnit.MILLISECONDS);
timer.record(80, TimeUnit.MILLISECONDS);
~~~

Each call contributes one to count and the corresponding duration to total time. This approach is useful in tests, simulations, or when time is measured in another layer. In typical business code, it is better to wrap the operation directly with the timer to reduce the risk of miscalculating durations.

### Wrapping a `Runnable` to Measure Later Execution

`wrap(Runnable)` creates a new `Runnable` that records its duration when executed:

~~~java
Runnable timedTask = timer.wrap(() -> reportGenerator.generate());
executor.execute(timedTask);
~~~

The code is only recorded when `timedTask` is actually executed. This is useful when passing work to an executor or an API that only accepts a callback. If the task is cancelled before running, there is no execution duration to record.

## Complete Java Example

The example below uses `SimpleMeterRegistry` to demonstrate a timer without needing Spring Boot or a monitoring backend:

~~~java
package example;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import java.util.concurrent.TimeUnit;

public class TimerDemo {

    public static void main(String[] args) {
        MeterRegistry registry = new SimpleMeterRegistry();

        try {
            Timer checkoutTimer = Timer.builder("checkout.processing")
                .description("Checkout processing duration")
                .tag("operation", "authorize")
                .register(registry);

            // Record two known durations to demonstrate count and total time.
            checkoutTimer.record(120, TimeUnit.MILLISECONDS);
            checkoutTimer.record(80, TimeUnit.MILLISECONDS);

            System.out.println("Count: " + checkoutTimer.count());
            System.out.println(
                "Total time (ms): "
                    + checkoutTimer.totalTime(TimeUnit.MILLISECONDS)
            );
            System.out.println(
                "Mean (ms): "
                    + checkoutTimer.mean(TimeUnit.MILLISECONDS)
            );
            System.out.println(
                "Max (ms): "
                    + checkoutTimer.max(TimeUnit.MILLISECONDS)
            );

            // In real applications, measure the unit of work directly.
            checkoutTimer.record(() -> authorizePayment());
            System.out.println(
                "Count after payment: " + checkoutTimer.count()
            );
        } finally {
            registry.close();
        }
    }

    private static void authorizePayment() {
        // Replace with gateway call or operation to measure.
    }
}
~~~

After the first two recordings, the expected values are:

- Count equals 2.
- Total time equals 200 ms.
- Mean equals 100 ms.
- Max equals 120 ms.

After calling `authorizePayment()`, count increases by one. The duration of this call depends on the actual work; if the method is empty as in the example, the time is very small and should not be used to infer the performance of a real gateway.

`SimpleMeterRegistry` keeps measurements in memory. It is suitable for learning and testing recording logic; it does not expose a Prometheus endpoint or send data to a monitoring system on its own.

## Reading Timer Statistics

Timer provides several common read methods:

| API | Meaning |
|---|---|
| `count()` | Total number of recordings |
| `totalTime(unit)` | Total time in the requested unit |
| `mean(unit)` | Average duration in the requested unit |
| `max(unit)` | Maximum duration in the current statistics window |
| `measure()` | Measurements published by the timer |

### Count

`count()` returns the number of times the timer has recorded an observation. For an HTTP timer, this may be the number of measured requests. For a database query timer, this is the number of recorded query executions.

Count is not the number of currently running requests. A Timer usually records when an operation completes; if you need to track the number of tasks still in progress, use a gauge or `LongTaskTimer` depending on the semantics.

### Total Time

`totalTime(TimeUnit)` returns the total recorded time, converted to the specified unit. For example:

~~~java
double totalMillis = timer.totalTime(TimeUnit.MILLISECONDS);
double totalSeconds = timer.totalTime(TimeUnit.SECONDS);
~~~

Choose the unit that matches the question you want to answer. Micrometer manages time units internally and converts them when reading or exporting according to the registry. Do not assume every backend represents time in the same unit.

### Mean

`mean(TimeUnit)` returns the average duration of recordings. When count is greater than 0, this value corresponds to total time divided by the number of recordings. Mean is useful for tracking overall trends, but it can hide a small number of very slow requests. Therefore, you should not rely solely on mean to evaluate latency.

### Max

`max(TimeUnit)` returns the maximum duration in the statistics window that the timer is using. In common Micrometer implementations, max is a time-windowed distribution statistic; when there are no new observations for a sufficiently long period, the max value can return to 0 after the window expires. Thus, max is not necessarily the largest value since the application started.

If you need to analyze the tail of the distribution, such as p95 or p99, configure percentiles or histograms instead of treating max as representative of all latency.

## Using `Timer.Sample` When Tags Must Be Decided After the Operation Finishes

Normally, tags are known before starting the measurement. However, sometimes you need to choose tags based on the outcome of the operation, such as whether a payment succeeded or failed. `Timer.Sample` allows you to start measuring first and then choose the target timer when stopping:

~~~java
Timer.Sample sample = Timer.start(registry);
String outcome = "success";

try {
    paymentGateway.charge(command);
} catch (RuntimeException exception) {
    outcome = "error";
    throw exception;
} finally {
    Timer timer = Timer.builder("payment.processing")
        .tag("provider", "gateway")
        .tag("outcome", outcome)
        .register(registry);

    sample.stop(timer);
}
~~~

`Timer.start(registry)` starts a sample using the registry's clock. When `sample.stop(timer)` is called, the duration is recorded into the selected timer. Because the `outcome` tag is only determined after the operation completes, this is an appropriate way to group by result.

Keep the set of `outcome` values bounded, such as `success`, `error`, or `rejected`. Do not attach raw exception messages to a timer. If you need to investigate error details, log or trace them with controlled data.

Do not call `sample.stop` multiple times for the same execution. Each sample represents one measurement interval; stop it exactly once in the appropriate completion branch.

## Measuring Multiple Operations and Choosing the Right Scope

A timer should wrap the exact operation that its name and tags describe. For example, `payment.authorization` should measure the authorization step, not the time spent waiting for a user to fill out a form or processing an unrelated task.

~~~java
Timer authorizationTimer = registry.timer(
    "payment.authorization",
    "provider", "gateway"
);

authorizationTimer.record(() -> paymentGateway.authorize(command));
~~~

If you want to measure the entire checkout, create another timer wrapping the entire checkout flow. Two timers can be nested if there is a clear purpose, but you should not add their total times together as if they were two independent periods of time: the same time interval may appear in both the parent and child measurements.

For asynchronous operations, choose start and end points corresponding to the actual lifecycle of the work. Do not measure only the time it takes to create a `Future` and treat that as the task completion time. You can use a callback or a sample to stop the timer when the asynchronous result completes; ensure success, failure, and cancellation branches are all handled according to business requirements.

## Histograms and Percentiles

Count and total time provide an aggregate view but do not fully describe the distribution. Two systems can have the same mean while having very different p95 latencies. Micrometer allows configuring distribution statistics on the builder:

~~~java
Timer requestTimer = Timer.builder("http.server.requests")
    .tag("route", "/orders/{id}")
    .publishPercentiles(0.5, 0.95, 0.99)
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1)
    )
    .register(registry);
~~~

Three mechanisms need to be distinguished:

- `publishPercentiles(...)` requests computing percentiles on the client side. These values are useful for viewing the distribution in each process, but you cannot add or average percentiles across multiple instances to get an accurate cluster-wide percentile.
- `publishPercentileHistogram()` requests exporting a histogram according to the registry's capabilities. With backends that support histogram buckets, data from multiple instances can be aggregated before computing percentiles.
- `serviceLevelObjectives(...)` declares duration thresholds of interest. With supporting registries, these thresholds can be exported as boundary buckets to query the ratio of operations completing within target.

Histograms generate additional data for each meter ID. Only enable them when dashboards or alerts require distribution analysis; choose appropriate buckets/SLOs to avoid unnecessary cardinality and storage costs.

## Reading Timer in a Prometheus Backend

When using the Prometheus registry, a timer is typically represented as series for count and sum; the exact metric names and units follow the registry's export rules. An illustrative example might look like this:

~~~text
checkout_processing_seconds_count{operation="authorize"} 2
checkout_processing_seconds_sum{operation="authorize"} 0.2
~~~

Count is the number of recordings; sum is the total time in seconds in the example. From these two series, Prometheus can compute the request rate:

~~~promql
rate(checkout_processing_seconds_count[5m])
~~~

And the average duration over a five-minute window:

~~~promql
rate(checkout_processing_seconds_sum[5m])
/
rate(checkout_processing_seconds_count[5m])
~~~

When a timer exports histogram buckets, percentiles can be calculated across multiple instances. For example, p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

The metric names in the queries are examples; inspect the export endpoint to use the exact names and units generated by your actual registry. When grouping by route or method, keep those labels in the aggregation; when calculating application-wide percentiles, aggregate the buckets by `le` before calling `histogram_quantile`.

Do not average the p95 values of individual instances to produce a cluster-wide p95. Aggregate the histogram buckets first, then calculate the percentile.

## Choosing Tags for a Timer

Tags should indicate the context in which the operation is measured without creating high cardinality:

| Appropriate Tag | Example Values |
|---|---|
| `operation` | `authorize`, `capture`, `refund` |
| `provider` | `gateway_a`, `gateway_b` |
| `route` | `/orders`, `/orders/{id}` |
| `method` | `GET`, `POST` |
| `outcome` | `success`, `error`, `rejected` |

Avoid tags such as user ID, request ID, order ID, actual URLs with dynamic IDs, or exception messages. Each tag combination can create a separate meter ID and time series; histograms further multiply the number of statistical series per meter ID.

If you need to correlate a latency observation with a specific request, use trace context or correlation IDs in logs. Metrics should keep aggregated tags so trends can be compared and alerts can be created.

## `Timer` and `LongTaskTimer`

A `Timer` normally records duration after the operation finishes. When you need to monitor a long-running piece of work that is still executing, `LongTaskTimer` has a different meaning: it provides information about the number of active tasks and the elapsed time of those tasks before they finish.

For example, a standard timer is suited for the processing time of completed HTTP requests. A long task timer is better suited for observing a long synchronous task, such as generating a large report or running an extended maintenance job, when you want to know how many tasks are currently active and how long they have been running.

Do not replace a timer with a long task timer simply because an operation might be slow. Choose based on the question you need to answer: the duration of completed runs or the state of work currently in progress.

## Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Count is 0 | `record` has not been called or reading a meter with different tags | Check the recording call and meter ID |
| Total time is 0 | Operation was not measured or read unit is inappropriate | Check the `record` placement and `TimeUnit` |
| Mean is low but users still experience very slow requests | A few slow requests are masked by the mean | Inspect p95/p99 or histograms |
| Max returns to 0 after some time | The max statistics window expired without new observations | Understand max window semantics; use histograms/percentiles for distributions |
| Count increases twice | Same operation is measured in two layers or two instrumentations run together | Define measurement boundaries and remove duplicate recordings |
| Per-instance p95 differs from cluster p95 | Client-side percentiles cannot be merged directly | Aggregate histogram buckets before computing percentiles |
| Too many series | Tag has a large value domain or unnecessary histograms | Standardize tags and configure distributions as needed |

## Testing a Timer

You can use `SimpleMeterRegistry` to test count and total time without connecting to a backend:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

Timer timer = registry.timer(
    "checkout.processing",
    "operation", "authorize"
);

timer.record(120, TimeUnit.MILLISECONDS);
timer.record(80, TimeUnit.MILLISECONDS);

assertEquals(2, timer.count());
assertEquals(200.0, timer.totalTime(TimeUnit.MILLISECONDS));
assertEquals(100.0, timer.mean(TimeUnit.MILLISECONDS));

registry.close();
~~~

This test verifies that two recordings are counted in count and total time. You can add a test for `record(Runnable)` using a simulated operation, but you should not assert an exact duration when execution time depends on the scheduler and machine load.

For application instrumentation, verify:

- The timer is registered with the exact name and tags.
- Each completed operation is recorded only once.
- Exception branches are still measured if that is the desired behavior.
- The `outcome` tag is selected accurately based on the result.
- Histogram/SLO configurations are applied only to timers that require distribution analysis.
- Total time and count are read in the appropriate units.

Testing with `SimpleMeterRegistry` verifies logic at the application level. Separate integration tests are needed if you want to verify backend metric names, units, buckets, or export protocols.

## Key Takeaways

- A Timer measures operation duration and automatically records the number of executions.
- `count()` is the number of recordings; `totalTime(unit)` is the total duration.
- `mean(unit)` is the average duration; `max(unit)` reflects the maximum in the current statistics window.
- Use `record(Runnable)` or `recordCallable` to wrap an operation; use `record(amount, unit)` when you already have a duration.
- Use `Timer.Sample` when you need to choose the meter or tags after the operation completes.
- Client-side percentiles cannot be directly merged across multiple instances; histogram buckets are better suited for distributed aggregation.
- Keep tags bounded and stable; do not use individual IDs or error messages as tags.
- Use `LongTaskTimer` when you need to observe tasks that are still running.
- `SimpleMeterRegistry` is suitable for learning and testing; an exporting registry is needed to send metrics to a monitoring system.

By placing timers at the right operation boundaries and selecting appropriate statistics, you can simultaneously answer three critical questions: how many times an operation runs, how much total time it consumes, and whether its latency distribution meets operational goals.
