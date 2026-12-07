# Timing an Operation at the Boundary Users or Services Care About

An HTTP request can invoke multiple use cases, and a single use case can span multiple internal components. Therefore, the duration of an HTTP request does not always reflect the actual time a user or dependent service waits to complete a business operation.

Micrometer Timer helps measure duration at that meaningful boundary. The most important part is clearly defining when the operation starts, what condition counts as completion, and which work falls within the measurement scope. When boundaries are well defined, the numbers can be used to evaluate experience, detect regressions, and set SLOs.

## 1. What is a business operation boundary?

A business operation boundary consists of two milestones enclosing an action that is meaningful to the user or calling service. For example:

- A buyer places an order and receives a confirmation result.
- A user searches and receives a list of results.
- A service requests an inventory reservation and receives the reservation result.
- An operator requests report generation and receives the finished report.

Each operation needs a consistent start and end definition. If measurements use different boundaries, comparing latency over time or across versions becomes unreliable.

### Examples of choosing boundaries

| Operation | Start measurement | End measurement |
| --- | --- | --- |
| Synchronous order placement | Use case receives the place-order command | Order is persisted and required payment result is known |
| Search | Use case receives valid search criteria | Results are ready to be returned |
| Inventory reservation | Service receives reservation request | Reservation result or rejection is obtained |
| Background report generation | Worker begins processing the report | File/report is generated or task fails |

The boundary depends on the system's contract. If the API only commits to accepting a report generation request, the API operation ends when the job is successfully enqueued. File generation time is a separate operation, ending when the worker finishes.

## 2. Distinguish business latency from HTTP request latency

HTTP server metrics such as http.server.requests measure request handling time at the web layer. A business timer measures the duration of a specific use case. The two measurements can cover different parts of the work.

~~~mermaid
flowchart TD
    A["HTTP request starts"] --> B["Authentication / routing"]
    B --> C["Business operation starts"]
    C --> D["Validation and business processing"]
    D --> E["Database / dependent services"]
    E --> F["Business operation completes"]
    F --> G["Serialize response"]
    G --> H["HTTP request ends"]
~~~

In this example, HTTP latency includes authentication, routing, and response serialization. Business latency wraps only the use case. If a single request invokes multiple use cases, each use case can have its own timer while the HTTP server still records an overall timer.

Do not mechanically add or subtract timers to deduce component durations. Measured intervals can overlap or run concurrently. If you need dependency latency, measure the dependency with its own meter or use tracing to see parent/child relationships.

## 3. Clearly define the scope of included work

Before writing code, answer:

1. What outcome is the caller waiting for?
2. Does the operation start when the command arrives, after validation, or when a worker picks it up?
3. Does it include queue wait time?
4. Does it include database or external service calls?
5. How are success, business rejection, timeout, and technical errors terminated?
6. If the operation is cancelled or retried, does one measurement represent a single attempt or the entire journey?

For example, with synchronous order placement, if the user waits for payment confirmation, the business timer should include the payment provider call time. You can measure provider time separately to diagnose slowness, while the overall timer still reflects the use case experience.

If the payment provider runs asynchronously and the API only returns an accepted status, the API timer should stop when the request is accepted. Subsequent payment completion needs a separate metric or a trace linked to the workflow.

## 4. Use Timer for a synchronous operation

A Timer fits operations with a clear completion point. You can use Timer.record(...) to wrap a block of code or Timer.Sample when you need to select the meter after knowing the outcome.

Example with Timer.record:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class SearchService {

    private final Timer searchDuration;
    private final SearchRepository repository;

    public SearchService(
        MeterRegistry registry,
        SearchRepository repository
    ) {
        this.searchDuration = Timer.builder("business.search.duration")
            .description("Duration to complete the search use case")
            .register(registry);
        this.repository = repository;
    }

    public SearchResult search(SearchCommand command) {
        return searchDuration.record(() -> repository.search(command));
    }
}
~~~

Timer measures all code inside the lambda. If you need to include validation, mapping, calling multiple repositories, and aggregating results, place all of that inside the wrapped operation. Wrapping only the repository measures database access rather than business search latency.

## 5. Use Timer.Sample to classify outcomes

In many use cases, the final result determines the outcome tag. Timer.Sample allows starting the clock upfront, then selecting the appropriate Timer at completion time.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final MeterRegistry registry;
    private final InventoryService inventory;
    private final OrderRepository orders;

    public OrderService(
        MeterRegistry registry,
        InventoryService inventory,
        OrderRepository orders
    ) {
        this.registry = registry;
        this.inventory = inventory;
        this.orders = orders;
    }

    public Order placeOrder(PlaceOrderCommand command) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";

        try {
            inventory.reserve(command.items());
            Order order = orders.save(command);
            outcome = "success";
            return order;
        } catch (InventoryUnavailableException ex) {
            outcome = "rejected";
            throw ex;
        } finally {
            sample.stop(
                Timer.builder("business.order.place.duration")
                    .description("Duration to complete the place order use case")
                    .tag("outcome", outcome)
                    .register(registry)
            );
        }
    }
}
~~~

In this example:

- The Timer starts as soon as the use case is invoked.
- Inventory reservation and saving the order are within the same business operation.
- Success is tagged with outcome=success.
- Rejection due to out-of-stock is tagged with outcome=rejected.
- Other runtime errors keep the default outcome=error.
- finally ensures the sample is stopped even when an exception occurs.

Only create meaningful outcomes with a bounded value set. If you need to distinguish timeout, validation failure, or dependency failure, normalize them into stable groups instead of using exception messages as tags.

## 6. Choose start and end points accurately

A measurement is only useful when the milestones mean the same thing across invocations.

**The start point** is typically when the service receives a request eligible to enter the use case. If validation is part of the experience the user cares about, you can start before validation. If validation at a gateway lies outside the service boundary, document that clearly.

**The end point** is when the system has the outcome promised by the operation's contract. Do not stop the timer right after submitting work if the caller still has to wait for the work to finish.

For example:

- placeOrder: ends when the order has the result state returned by the API.
- reserveInventory: ends when a reservation result is available.
- generateReport: if synchronous, ends when the report is ready; if asynchronous, API submission and worker execution are two separate measurements.

Do not shift boundaries between versions just to make latency numbers look better. If the definition changes because the product contract changed, record that change in metric documentation and dashboards.

## 7. Measure queue wait time and processing time separately

For background tasks, total time from when a user submits a request to completion can consist of:

\[
T_{\text{end-to-end}} =
T_{\text{queue wait}} + T_{\text{execution}}
\]

If the worker starts timing when taking a job off the queue, the execution Timer excludes wait time. You can measure the two intervals separately:

~~~java
// When putting job into queue
Timer.Sample queueWait = Timer.start(registry);
queue.enqueue(job);

// When worker takes job out
queueWait.stop(
    registry.timer("business.report.queue.wait")
);

Timer.Sample execution = Timer.start(registry);
try {
    reportWorker.generate(job);
} finally {
    execution.stop(
        registry.timer("business.report.execution")
    );
}
~~~

This snippet only illustrates when enqueue and dequeue occur in the same process and same memory lifecycle. In distributed systems or durable queues, do not pass Timer.Sample across messages or processes. Use tracing context to link spans or design event timestamps with clear semantics and clock synchronization.

If users care about total workflow completion time, you need an end-to-end measurement matching the workflow boundary. Do not use the execution timer alone to represent how long the user waited.

## 8. Measure asynchronous operations until completion

When an operation returns a CompletableFuture, the method call might only submit work and return immediately. If you stop the Timer when the future is created, the measurement only reflects submission time.

You can stop Timer.Sample when the future completes:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;

public class AsyncReportService {

    private final MeterRegistry registry;
    private final ReportClient client;

    public AsyncReportService(
        MeterRegistry registry,
        ReportClient client
    ) {
        this.registry = registry;
        this.client = client;
    }

    public CompletableFuture<Report> generate(ReportRequest request) {
        Timer.Sample sample = Timer.start(registry);

        return client.generateAsync(request)
            .whenComplete((report, error) -> {
                String outcome;
                if (error == null) {
                    outcome = "success";
                } else if (error instanceof CancellationException) {
                    outcome = "cancelled";
                } else {
                    outcome = "error";
                }

                sample.stop(
                    Timer.builder("business.report.generate.duration")
                        .tag("outcome", outcome)
                        .register(registry)
                );
            });
    }
}
~~~

The sample is stopped when the future completes, whether normally or exceptionally. If the API only commits to accepting the request and returning a job ID, use a different timer for the submit operation and measure worker execution separately; the example above fits when the caller treats future completion as the final result of the operation.

In real-world designs, ensure the completion callback is responsible for stopping the sample only once. If timeout, cancellation, and retry callbacks can race, use a completion-state coordination mechanism to prevent duplicate recording.

## 9. An operation with retries: measure each attempt or the whole operation?

Retries change how latency is interpreted. For instance, a use case calls the payment provider three times before succeeding:

- A Timer per attempt reflects the latency and errors of the dependency.
- A Timer wrapping the entire use case reflects how long the user waited, including backoff and retries.

These two measurements answer two different questions. You can give them distinct names such as business.payment.attempt.duration and business.checkout.duration. Do not record both into the same metric name with the same tags if their semantics differ.

When measuring the whole operation, start before the retry loop and stop after the final outcome. When measuring an attempt, start and stop within each dependency call. If there is backoff, the overall operation timer includes wait time between attempts; the attempt timer excludes that wait.

## 10. Choose low-cardinality meter names and tags

Meter names should describe the business action, not a specific request:

| Recommended | Meaning |
| --- | --- |
| business.order.place.duration | Duration of the place order use case |
| business.search.duration | Duration of the search use case |
| business.inventory.reserve.duration | Duration of reserving inventory |
| business.report.generate.duration | Duration of generating a report |

Commonly useful tags:

- outcome=success|rejected|error|cancelled
- channel=web|mobile|partner
- operation=create|update|cancel
- region=north|central|south if the number of regions is bounded

Do not use:

- order_id
- customer_id
- request_id
- email
- exception messages or URLs containing dynamic IDs

Every combination of name and tag values can create a time series. High-cardinality tags increase registry memory, export cost, storage, and query cost. If you need to investigate a specific order, use logs or traces with a correlation ID instead of metric tags.

## 11. Read Timer and evaluate business latency

Timer provides recorded count and total time; the registry may provide max, histograms, or percentiles depending on configuration.

Common statistics:

- count: number of recorded operation completions.
- totalTime: sum of durations across operations.
- max: maximum duration according to the window/implementation.
- Histogram: count of observations falling within time buckets.
- Percentile: estimated position in the distribution if configured and supported by the registry.

Do not look only at the mean. An operation with a good p50 can still have a very high p99 that keeps a subset of users waiting a long time. For critical business operations, choose histogram/SLO buckets around thresholds the product cares about.

Example configuring thresholds:

~~~java
Timer checkout = Timer.builder("business.checkout.duration")
    .description("Duration to complete checkout")
    .serviceLevelObjectives(
        java.time.Duration.ofMillis(300),
        java.time.Duration.ofMillis(800),
        java.time.Duration.ofSeconds(2)
    )
    .register(registry);
~~~

Thresholds of 300 ms, 800 ms, and 2 seconds are only examples. Choose them based on user journeys, product requirements, and actual baselines. An SLO must clearly define the eligible set of operations and which outcomes count as good events.

## 12. Do not measure the same boundary twice

If the same operation is measured both by an annotation/aspect and manually via Timer.Sample, dashboards may end up with two metrics carrying duplicate meaning, or latency may be double-counted in aggregate reports.

Before adding a timer:

1. Check what HTTP server metrics already measure.
2. Check whether the service method already has Timed or Observation instrumentation.
3. Check whether a binder or AOP already creates a timer for the same purpose.
4. Pick a single owner for the business boundary.
5. Use different names if intentionally measuring different layers.

Timed can be convenient for method-level timing when TimedAspect/AOP is configured. However, a method boundary only equals a business boundary if that method truly represents the operation to be measured. Do not sprinkle annotations everywhere and assume every method is a business action.

## 13. Test boundaries and measurement results

You can use SimpleMeterRegistry to verify count, outcome tags, and recorded durations. Example:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class OrderMetricsTest {

    @Test
    void recordsOneSuccessfulBusinessOperation() {
        MeterRegistry registry = new SimpleMeterRegistry();
        Timer.Sample sample = Timer.start(registry);

        // Represents the use case work in the test.
        sample.stop(
            Timer.builder("business.order.place.duration")
                .tag("outcome", "success")
                .register(registry)
        );

        Timer timer = registry.find("business.order.place.duration")
            .tag("outcome", "success")
            .timer();

        assertThat(timer).isNotNull();
        assertThat(timer.count()).isEqualTo(1L);

        registry.close();
    }
}
~~~

This test checks Timer recording. Service-level tests should also verify:

- Successful operations record the right outcome.
- Business rejections and technical errors record the right outcome groups.
- Exceptions do not drop the recording.
- Duration includes all steps within the business boundary.
- Duration excludes work outside the operation's contract.
- Async timers stop only when the future completes.
- Cancellation/timeout does not stop the sample multiple times.
- Retries are measured separately per attempt and for the whole operation if both measurements are needed.

Do not use long sleeps to test timing. Check count, tags, and sample stop events; if exact elapsed time needs testing, use a controllable clock or a time abstraction appropriate for the Micrometer version in use.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Measuring the entire HTTP request and calling it business latency | Includes routing/serialization and work outside the use case | Place timer at the use case boundary |
| Measuring only the repository call | Omits validation, orchestration, and other dependencies | Wrap the entire operation to be observed |
| Stopping timer right after submitting future | Measures only submission time | Stop sample inside completion callback |
| Excluding queue wait in a workflow users wait on | Reported latency is lower than actual user experience | Measure queue wait or end-to-end separately |
| Using order ID as a tag | Cardinality grows with transaction count | Use logs/traces for identifiers |
| Not classifying outcomes | Hard to distinguish slowness on success vs failure | Use a bounded set of outcomes |
| Recording both attempt and whole operation into the same meter | Metrics no longer share the same semantics | Use separate metric names |
| Looking only at average | Hides latency tail | Use histograms/percentiles and SLOs |
| Stopping sample in competing branches | An operation can be recorded multiple times | Have a single coordinated completion point |

## 15. Business timer design process

When adding timing for a business action:

1. Choose the action users or dependent services genuinely care about.
2. Write clear start and end conditions.
3. Decide whether queue time, dependencies, retries, and backoff belong in scope.
4. Distinguish submission time from execution time if the operation runs in the background.
5. Use Timer or Timer.Sample to measure elapsed time via Micrometer's clock.
6. Choose outcomes and tags with bounded value sets.
7. Name the meter to express the business operation and semantics clearly.
8. Enable histogram/SLO buckets if experience thresholds need evaluation.
9. Test success, rejection, exception, timeout, cancellation, and async completion.
10. Cross-check with HTTP metrics, dependency metrics, and tracing to avoid misinterpretation.

A business timer is valuable when it accurately reflects the time a user or caller has to wait. Clear boundaries separate use case latency from HTTP server, queue, or dependency latency. By combining Timer.Sample, controlled outcomes, and suitable histograms, teams can track business operation quality with comparable, actionable metrics.
