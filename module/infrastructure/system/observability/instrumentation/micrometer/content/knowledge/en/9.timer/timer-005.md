# Timer.Sample for Separating Start and Stop Points

## When Start and End Times Are in Two Different Locations

Micrometer provides **Timer** to measure the duration of an operation and the number of times it is recorded. For a short block of code, you can use **Timer.record(...)** to measure execution time directly inside a single block. However, in real applications, the start and end points of an operation sometimes lie in two different locations: a request starts in a filter and finishes in a handler layer, a message is received and completes after processing, or an asynchronous task only finishes inside a callback.

**Timer.Sample** solves this by separating the start of measurement from selecting the Timer and recording the result. The application creates a sample at the start point, keeps the sample within the scope of the operation, and calls **stop(timer)** when the operation completes. The Timer is chosen at stop time, so you can decide the meter name or tags based on the newly known outcome.

This is the most useful aspect of `Timer.Sample`: **the start point is recorded upfront, while the target Timer can be chosen later**. As a result, an application can measure a single processing flow while classifying outcomes into `success`, `failure`, or `timeout` without guessing the outcome beforehand.

## How Does Timer.Sample Work?

### Starting Measurement

Create a sample using the registry that will receive the measurement:

~~~java
Timer.Sample sample = Timer.start(registry);
~~~

This call captures the start timestamp from the registry's clock. `Timer.Sample` stores the information needed to calculate the elapsed interval. It has not yet recorded any measurement into any Timer at this point.

### Stopping and Recording into a Timer

When the operation finishes, pass the target Timer into **sample.stop(timer)**:

~~~java
Timer.Sample sample = Timer.start(registry);

processOrder();

Timer timer = registry.timer("orders.processing");
sample.stop(timer);
~~~

At stop time, Micrometer computes the elapsed duration and records one measurement into the passed-in Timer. The Timer receives count and total time; if configured with appropriate histograms or percentiles, it can also update the corresponding distribution data.

Distinguish the two steps:

1. **start:** stores the start point using the registry's clock.
2. **stop:** calculates the duration and records it into the selected Timer.

If a sample is created but never stopped, that measurement is never recorded into a Timer. Therefore, every completion path of the operation must have a mechanism to call `stop`, including when the operation fails or is cancelled.

### Using the Same Registry for Sample and Timer

Create the sample from the registry managing the target Timer. For example, if the sample starts from a **MeterRegistry** injected in Spring Boot, the Timer passed to `stop` should also be registered on that registry. This keeps the clock, configuration, and export target consistent.

Do not create a sample on a no-op registry and expect to record into a different registry at stop time. The sample uses the registry's clock at start time; the target Timer determines where data is recorded. The simplest and easiest-to-test design is to use the same registry for both steps.

## Basic Example: Measuring an Operation with Separated Start and Stop

Suppose a service receives a message, processes it, and only then determines the result:

~~~java
Timer.Sample sample = Timer.start(registry);

// Start the unit of work to measure.
messageHandler.handle(message);

// When processing completes:
sample.stop(registry.timer("messaging.message.processing"));
~~~

In this example, the sample can be stored in an object representing that message-processing execution or passed across relevant methods. What matters is that the sample is tied to exactly one processing run. Do not use a shared sample variable across all messages because executions may overlap or run concurrently.

If `start` and `stop` reside in the same method, `Timer.record` is usually more concise. `Timer.Sample` adds value when the two points are in different locations, or when the application needs to decide the target Timer after the outcome is known.

## Selecting the Timer After Knowing the Processing Outcome

### Attaching an Outcome Tag at Stop Time

An operation can end in success or failure. If the `outcome` tag is only known after processing finishes, `Timer.Sample` allows choosing the meter at the end of the operation:

~~~java
Timer.Sample sample = Timer.start(registry);
String outcome = "success";

try {
    paymentService.charge(command);
} catch (RuntimeException ex) {
    outcome = "failure";
    throw ex;
} finally {
    Timer timer = Timer.builder("payment.processing")
        .description("Payment processing time")
        .tag("outcome", outcome)
        .register(registry);

    sample.stop(timer);
}
~~~

If processing succeeds, the sample is recorded into the Timer tagged **outcome=success**. If a `RuntimeException` occurs, `catch` updates `outcome` to `failure`, the exception continues to be thrown, and `finally` still executes `stop` and records the duration into the Timer tagged **outcome=failure**.

By choosing the Timer at completion time, the application avoids creating a separate sample per outcome. The same elapsed interval is recorded into the right meter according to the final result.

### Only Use Tags with a Bounded Set of Values

The `outcome` tag should have a small, controlled set of values, such as:

- `success`
- `failure`
- `timeout`
- `cancelled`

Do not put exception messages, stack traces, request IDs, user IDs, order IDs, or full URLs into tags. These values can differ per execution and cause cardinality to grow rapidly. If you need to store detailed error or request information, use logs or traces; metrics should only keep classification dimensions suited for aggregation.

Classification rules should also be consistent. If a timeout is treated as `failure` in one place and tagged `timeout` in another, dashboards may double-count or become difficult to reconcile. Choose a clear outcome model and use the same value set across all instances.

### Creating the Timer Once vs. Registering at Stop Time

When tags are known upfront, it is best to obtain the Timer once and use `Timer.record` or `sample.stop` with that Timer. When tags are only known at the end, you can create or look up the corresponding Timer at stop time. Micrometer identifies meters by name, type, and tags; registrations with the same identity refer to the same meter in the registry.

With a bounded outcome set, the application can also pre-register the corresponding Timers and select one at the end:

~~~java
Timer successTimer = Timer.builder("payment.processing")
    .tag("outcome", "success")
    .register(registry);

Timer failureTimer = Timer.builder("payment.processing")
    .tag("outcome", "failure")
    .register(registry);

Timer.Sample sample = Timer.start(registry);

try {
    paymentService.charge(command);
    sample.stop(successTimer);
} catch (RuntimeException ex) {
    sample.stop(failureTimer);
    throw ex;
}
~~~

This approach fits when the result set is small, stable, and can be prepared ahead of time. If you need to handle additional completion paths such as timeout or cancellation, ensure each path calls `stop` exactly once.

## Ensuring Stop on Every Exit Path

### Using `finally` to Avoid Missing Measurements

If you only call `stop` after the successful processing statement, exceptions will prevent the sample from being recorded. Placing `stop` inside `finally` ensures duration is recorded even when the operation ends abnormally.

Example using a success flag:

~~~java
Timer.Sample sample = Timer.start(registry);
boolean success = false;

try {
    paymentService.charge(command);
    success = true;
} finally {
    Timer timer = Timer.builder("payment.processing")
        .tag("outcome", success ? "success" : "failure")
        .register(registry);

    sample.stop(timer);
}
~~~

If the operation throws an exception, `finally` still runs and records `failure` before the exception continues propagating. This works well when every non-successful exit falls into a single `failure` bucket. If business rules require distinguishing timeout, cancellation, and business errors, update the `outcome` variable accordingly before leaving the `try` block.

### Avoiding Double Recording

A sample should be managed as a measurement with a single completion point. Do not call `stop` in both `catch` and `finally` for the same execution flow. If you already stopped in `catch`, `finally` must not stop it again.

Do not share the same sample across two independent operations either. Each sample represents one time interval from `start` to `stop`. Reusing it or calling `stop` multiple times can record multiple observations contrary to measurement intent.

When multiple branches can race to finish an operation—such as a success callback and a timeout callback running close together—you need a mechanism to guarantee that only one branch is allowed to complete the measurement. You can use atomic completion state or the framework's built-in completion coordination mechanisms.

## Timer.Sample in Asynchronous Processing

### Stopping When the Work Actually Completes

In asynchronous processing, the method that initiates work may return immediately while the task is still running. If you stop the sample right after calling the submit method, the Timer only measures the time to enqueue or launch the task, not the actual processing time.

Keep the sample alongside the task's lifecycle and call `stop` in the completion callback:

~~~java
Timer.Sample sample = Timer.start(registry);

CompletableFuture<Result> future = service.processAsync(command);

future.whenComplete((result, error) -> {
    String outcome = error == null ? "success" : "failure";

    Timer timer = Timer.builder("service.async.processing")
        .tag("outcome", outcome)
        .register(registry);

    sample.stop(timer);
});
~~~

In this example, the duration covers the interval from starting the call to `processAsync` until the `CompletableFuture` completes. If you want to measure only the processing phase after the task actually begins running, create the sample at the point where the worker starts executing rather than at submission time.

Clearly define measurement boundaries:

- **Queue wait time:** starts when submitted and ends when a worker picks up the work.
- **Processing time:** starts when the worker begins and ends when processing finishes.
- **End-to-end time:** starts at request/message ingestion and ends when the entire flow finishes.

Separate Timers can be used for each phase. Do not combine intervals with different meanings into the same meter just because they are both measured in milliseconds or seconds.

### Handling Timeouts and Cancellations

An asynchronous task can complete with success, failure, timeout, or cancellation. Each completion type should be classified according to business rules. With `CompletableFuture`, the completion callback runs when the future completes normally or exceptionally; if a timeout is represented by an exception or a cancel operation, map that state to the corresponding outcome.

Do not leave a sample dangling indefinitely if a task might never emit a completion callback. Design timeout or cancellation paths to finalize the measurement. If multiple competing completion mechanisms exist, ensure `stop` is executed only once.

If the callback runs on a different thread, the sample can still be retained and passed to the callback to compute the duration. You do not need `ThreadLocal` to store the sample. `ThreadLocal` can cause bugs when tasks switch threads or when a thread pool reuses threads across multiple tasks.

## Timer.Sample Uses a Monotonic Clock

`Timer.Sample` measures elapsed time using the registry's clock, which is normally based on a monotonic time source suited for measuring durations. It is not intended to store calendar timestamps, timezone-aware start times, or wall-clock end times.

A monotonic clock avoids distortion caused by system clock adjustments while an operation is running. When measuring elapsed time, what matters is the elapsed interval, not two calendar timestamps.

If you need to record when an event happened, use logs, traces, or an appropriate timestamp field. `Timer.Sample` focuses on duration and records that result into a Timer.

Do not compute duration manually by taking two `System.currentTimeMillis` values and recording them into a Timer unless there is a specific reason. Prefer `Timer.Sample` or Micrometer's `Duration`/`TimeUnit` APIs so Micrometer uses the proper clock and timing conventions.

## Timer.Sample vs. Timer.record: Which to Choose?

| Scenario | Recommended Approach | Reason |
|---|---|---|
| Measuring a synchronous code block, start and stop in same scope | `Timer.record(...)` | Concise, automatically records even when the block ends with an exception |
| Measuring a callable and returning its result | `Timer.recordCallable(...)` | Wraps the call and preserves the result or exception |
| Start and stop in two different methods or callbacks | `Timer.Sample` | Sample can be passed along the operation lifecycle |
| Outcome or tags only known after processing finishes | `Timer.Sample` | Target Timer is chosen when calling `stop` |
| Measuring an asynchronous task | `Timer.Sample` | Preserves the start point until the completion callback |
| Measuring multiple distinct phases | Multiple `Timer.Sample`s or corresponding Timers | Each interval has its own boundary and meaning |

You do not need to use `Timer.Sample` for every Timer. If the code fits neatly inside a single block, `Timer.record` is usually easier to read and manages less state. Use `Sample` when separating start/stop or picking the Timer after knowing the outcome provides a clear benefit.

## Integrating Timer.Sample in Spring Boot

Inject `MeterRegistry` via the constructor and create a sample at the start of the operation. Example service measuring payment processing time:

~~~java
@Service
public class PaymentServiceMetrics {

    private final MeterRegistry registry;

    public PaymentServiceMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public Receipt charge(PaymentCommand command) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return performCharge(command);
        } catch (RuntimeException ex) {
            outcome = "failure";
            throw ex;
        } finally {
            Timer timer = Timer.builder("payment.processing")
                .description("Payment processing time")
                .tag("outcome", outcome)
                .register(registry);

            sample.stop(timer);
        }
    }

    private Receipt performCharge(PaymentCommand command) {
        // Call payment gateway and return result.
        return gateway.charge(command);
    }
}
~~~

The registry is managed by Spring per application context. The service does not need to access `Metrics.globalRegistry`, allowing the registry to be swapped in tests and keeping metrics configuration centralized.

In multi-instance systems, every instance should use the same meter name, outcome set, unit, and histogram/SLO configuration. If tags vary by instance—or if one instance uses `outcome=error` while another uses `outcome=failure`—dashboards will have to deal with inconsistent series.

## Histograms, Percentiles, and SLOs on the Target Timer

A Timer chosen at stop time can still be configured with histograms, percentiles, or SLOs like any normal Timer. For example:

~~~java
Timer timer = Timer.builder("payment.processing")
    .description("Payment processing time")
    .tag("outcome", outcome)
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1)
    )
    .register(registry);

sample.stop(timer);
~~~

Distribution configurations must be consistent across instances if histogram aggregation is required. Also consider the number of outcomes and other tags to avoid excessive cardinality. A meter with many tags combined with a histogram can generate a large number of time series in the backend.

Do not enable percentile histograms simply because you are using `Timer.Sample`. Sample only controls how the interval is measured and when it is recorded; distribution statistics capabilities come from the Timer and registry configuration.

## Testing Timer.Sample

### Verifying a Sample Produces Exactly One Recording

You can use `SimpleMeterRegistry` to verify that a sample records into the target Timer:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

Timer.Sample sample = Timer.start(registry);
Timer timer = Timer.builder("test.operation")
    .tag("outcome", "success")
    .register(registry);

sample.stop(timer);

assertThat(timer.count()).isEqualTo(1);
assertThat(timer.totalTime(TimeUnit.NANOSECONDS))
    .isGreaterThanOrEqualTo(0.0);
~~~

This test confirms that `stop` records one observation into the Timer. Do not rely on a specific minimum duration in unit tests because the operation can complete very quickly.

### Verifying Tags Selected After Processing

You can verify that two outcomes are recorded into two different Timers:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

Timer.Sample successSample = Timer.start(registry);
Timer successTimer = registry.timer(
    "payment.processing",
    "outcome",
    "success"
);
successSample.stop(successTimer);

Timer.Sample failureSample = Timer.start(registry);
Timer failureTimer = registry.timer(
    "payment.processing",
    "outcome",
    "failure"
);
failureSample.stop(failureTimer);

assertThat(registry.get("payment.processing")
    .tag("outcome", "success")
    .timer()
    .count()).isEqualTo(1);

assertThat(registry.get("payment.processing")
    .tag("outcome", "failure")
    .timer()
    .count()).isEqualTo(1);
~~~

In component tests, cover success, exception, timeout, and cancellation paths. For asynchronous processing, wait for the callback to finish before asserting `count`. You can use Micrometer's mock clock in tests that need to verify exact durations, provided your library version and test fixtures support that clock.

`SimpleMeterRegistry` tests behavior at the Micrometer layer. It does not prove that the exporter emits the exact name, histogram, or unit at the backend. For critical backends, add integration tests at the exporter boundary.

## Common Mistakes

**Starting a sample and forgetting to stop it.** Without calling `stop`, the measurement is never recorded into a Timer. Ensure every completion path finalizes the sample.

**Stopping right after submitting an asynchronous task.** That only measures task submission time, not actual processing time. Stop in the callback or where the work truly finishes.

**Sharing one sample across multiple requests.** Operations can overlap and record incorrect durations. Each processing run needs its own sample.

**Calling `stop` multiple times.** A sample should be finalized exactly once. Coordinate callbacks, timeouts, and cancellations to prevent duplicate recordings.

**Choosing tags from unbounded data.** Exception messages, request IDs, and user IDs cause cardinality to spike. Only use tags with a bounded set of values.

**Using `Timer.Sample` when `Timer.record` is sufficient.** Sample introduces extra state to manage. For a synchronous block of code, `Timer.record` is usually clearer.

**Measuring the wrong business boundary.** Starting before submission and stopping when the worker starts measures queue wait time; starting when the worker runs and stopping after processing measures processing time. Place `start`/`stop` according to the exact question you want to answer.

**Using a wall clock to compute duration manually.** System clock changes can distort the interval. Prefer `Timer.Sample` or Micrometer's duration APIs.

## Timer.Sample Design Checklist

Before putting measurements into production, verify:

1. Is the start point at the exact moment you intend to measure?
2. Does the end point reflect when the operation actually finishes?
3. Do all success, exception, timeout, and cancellation paths call `stop`?
4. Does each operation have its own sample and complete it only once?
5. Is the target Timer selected based on a standardized outcome?
6. Do tags have a bounded value set and controlled cardinality?
7. Do the sample and Timer use the right registry and consistent configuration?
8. For asynchronous tasks, is the sample retained until the completion callback?
9. Are histograms and SLOs necessary, and consistent across instances?
10. Do tests verify `count`, tags, and all exit paths?

## Conclusion

`Timer.Sample` lets you decouple the measurement start point from the end point and from choosing the target Timer. This mechanism fits when an operation spans multiple layers, completes in an asynchronous callback, or determines its outcome only after processing finishes.

Create the sample from the appropriate registry, keep it tied to the lifecycle of a single operation, and call `stop` exactly once on the selected Timer. Use `finally` or an equivalent completion mechanism so errors are not missed, keep tag cardinality low, and place measurement boundaries in alignment with business semantics. When `start`, `stop`, and `outcome` are clearly defined, `Timer` provides meaningful duration metrics for dashboards, SLOs, and alerts.
