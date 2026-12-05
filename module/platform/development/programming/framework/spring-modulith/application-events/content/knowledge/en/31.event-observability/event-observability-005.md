# Handler latency metrics

Handler latency metrics show how long an event takes to be processed at a listener or handler. This is a critical indicator in event-driven systems because a publisher may have emitted an event successfully while a listener is still queued, running slowly, or retrying repeatedly.

A single latency number is rarely enough to explain an issue. You must distinguish handler execution duration, time the event waited before processing, event age at completion, and the duration of the entire business workflow. Measuring each interval accurately reveals whether latency comes from the listener, executor, broker, database, or an external service.

In Spring Modulith, application events enable modules to communicate across business boundaries. The Event Publication Registry tracks publications to listeners and supports recovering incomplete publications. The registry does not replace handler metrics on its own. Applications must proactively instrument listeners or handling services to record timing, outcomes, retries, and appropriate observational dimensions.

## 1. What types of handler latency exist?

Before creating metrics, agree on the start and end points. The following intervals answer different questions:

| Latency type | Start point | End point | Meaning |
|---|---|---|---|
| Handler execution duration | Handler begins executing | Handler finishes or throws an error | Time spent in code processing a single delivery |
| Queue wait | Broker receives or enqueues message | Consumer begins processing | Time a message waits before being processed |
| Event age | Event occurs or is created | Handler finishes | How old the event is when the work ends |
| Dispatch delay | Publication is ready to be dispatched | Listener begins running | Time waiting on executor or dispatch mechanism |
| End-to-end workflow duration | Business workflow begins | Workflow reaches terminal state | Time to complete the entire business process |

Handler execution duration is the most fundamental metric. It measures the interval from when a listener starts executing until it finishes. If the listener calls a database or external service synchronously, waiting on those calls is included in the duration.

Queue wait and event age require timestamps from milestones before the handler runs. Without a broker enqueue timestamp or event occurredAt, these intervals cannot be derived accurately from listener execution time alone.

End-to-end workflow duration is usually longer than handler duration because a workflow may involve multiple events, multiple listeners, retries, and external waiting steps. For sagas, measure separately from when the saga starts until it completes or is canceled.

## 2. Defining measurement boundaries

A metric is meaningful when every component uses the same definition. For example, consider a handler recording payment:

~~~text
event occurredAt
       |
       v
publisher commit
       |
       v
publication dispatched
       |
       v
handler starts  ---------------------+
       |                             |
       | validate                    |
       | database write              | handler execution duration
       | call external service       |
       |                             |
handler finishes or throws exception-+
       |
       v
publication status updated
~~~

When measuring handler execution duration, start right before the work being tracked and stop when that work finishes or fails. Do not place a timer on a layer that merely enqueues a task onto an executor and treat that as actual processing time. If a listener hands work off to another background worker and returns immediately, the listener's timer only measures enqueue time; the worker needs its own metric.

Clearly specify whether the measured handler is the listener method, the application service, or the entire synchronous processing chain. Measuring the same work at multiple layers can be useful for breaking down time, provided you give the metrics distinct names and avoid adding overlapping intervals together.

For post-commit listeners, waiting for the publishing transaction to commit is not included in handler execution duration if the timer only starts when the listener is invoked. To measure that wait, you need a timestamp when the event/publication is created and a timestamp when the listener starts.

## 3. Using Micrometer Timer to measure processing time

Spring Boot typically integrates Micrometer to record metrics into a MeterRegistry and export them to an observability system. Timer is the appropriate meter type for measuring operation duration. A Timer records execution count and total time; when histograms are enabled, the system can also compute percentiles and threshold compliance rates.

Example instrumenting a listener with Timer.Sample:

~~~java
@Component
class AccountingEventListener {

    private final AccountingService accountingService;
    private final MeterRegistry meterRegistry;
    private final Timer successTimer;
    private final Timer errorTimer;

    AccountingEventListener(
            AccountingService accountingService,
            MeterRegistry meterRegistry) {
        this.accountingService = accountingService;
        this.meterRegistry = meterRegistry;
        this.successTimer = buildTimer(meterRegistry, "success");
        this.errorTimer = buildTimer(meterRegistry, "error");
    }

    private static Timer buildTimer(
            MeterRegistry registry,
            String outcome) {
        return Timer.builder("application.events.handler.duration")
            .description("Time spent processing an application event")
            .tag("handler", "accounting")
            .tag("event_type", "order_paid")
            .tag("outcome", outcome)
            .publishPercentileHistogram()
            .serviceLevelObjectives(
                Duration.ofMillis(50),
                Duration.ofMillis(100),
                Duration.ofMillis(250),
                Duration.ofSeconds(1)
            )
            .register(registry);
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        Timer.Sample sample = Timer.start(meterRegistry);
        Timer result = successTimer;

        try {
            accountingService.recordPayment(event);
        } catch (RuntimeException | Error ex) {
            result = errorTimer;
            throw ex;
        } finally {
            sample.stop(result);
        }
    }
}
~~~

Two Timers are registered once in the constructor with the same name and fixed-value tags. The listener simply picks the corresponding meter and stops the sample in finally. This records duration for both successes and failures while preserving exceptions for the publication/retry mechanism to handle. If you prefer a single shared Timer regardless of outcome, you can use one meter for all executions and count errors with a separate Counter.

Timer.Sample uses Micrometer's clock to measure elapsed time. For intervals within the same process, rely on a library-managed monotonic clock rather than taking two wall-clock timestamps and subtracting them directly. This avoids inaccuracies if the system clock is adjusted or synced while the handler is running.

## 4. Measuring duration, event age, and queue wait separately

Do not combine every kind of latency into a single Timer. Each metric type needs an appropriate time source.

### Handler execution duration

Measures how long the handler executes during a single delivery. The timer starts as soon as the handler takes control and stops in finally so both successful and failed runs are recorded.

### Event age

Event age is the interval from when the event was created or occurred until the handler finishes. The event must carry occurredAt or an equivalent timestamp. It can be recorded when the handler finishes:

~~~java
Duration age = Duration.between(
    event.occurredAt(),
    clock.instant()
);

if (!age.isNegative()) {
    eventAgeTimer.record(age);
}
~~~

This measurement uses wall-clock timestamps at two points. If events cross multiple machines, producer and consumer clocks can drift apart. Synchronize clocks with NTP, standardize timestamps in UTC, and monitor negative or anomalous values. Do not silently clamp a negative event age to 0 and treat the data as valid.

### Queue wait

Queue wait is the interval from when the broker receives a message until the consumer starts processing it. If the broker or message header provides an enqueue timestamp, the consumer can compute this interval. With brokers that do not supply a suitable timestamp, the producer can attach publishedAt per contract, keeping in mind that it reflects when the producer sent the message rather than necessarily when the broker persisted it.

### Dispatch delay inside the application

With asynchronous listeners, an event may wait on an executor before the listener starts. To measure dispatch delay, you need a timestamp recorded when the publication becomes ready for dispatch and a timestamp at the start of the listener. Do not substitute the event occurrence time for dispatch time if the event was created earlier.

Suggested metric table:

| Metric | Type | Unit | Used to answer |
|---|---|---|---|
| application.events.handler.duration | Timer | seconds | How long does the handler take per execution? |
| application.events.handler.event.age | Timer | seconds | How old is the event when processing finishes? |
| application.events.handler.queue.wait | Timer | seconds | How long does a message wait before the handler starts? |
| application.events.handler.failures | Counter | count | How many times did the handler fail? |
| application.events.handler.retries | Counter | count | How many retries were performed? |

The names above are application metric conventions, not default metric names guaranteed to exist out of the box in Spring Modulith.

## 5. Measuring both successes and failures

Measuring duration only for successful executions hides cases where handlers fail fast or hang until timeout. Record duration for every execution and classify outcomes with a small set of values such as success, error, rejected, or timeout.

A failed execution must still stop the Timer in finally before the exception propagates. Recording metrics must not alter the exception flow:

~~~java
try {
    handler.process(event);
} catch (RuntimeException ex) {
    failureCounter.increment();
    throw ex;
} finally {
    sample.stop(handlerTimer);
}
~~~

If a business error is a valid outcome, such as PaymentDeclined, you can record the outcome as rejected and persist the corresponding result event. Do not classify a declined payment as a technical failure if it is a contract-defined outcome.

Separate these indicators:

- Duration: time taken by each individual attempt.
- Failure counter: number of failed handler executions.
- Retry counter: number of retries actually scheduled or executed.
- Completion counter: number of events reaching a terminal business state.
- In-flight: number of handlers currently executing at observation time, if needed.

An event retried three times produces three handler duration measurements. If you need total elapsed time from event creation until final success, record a separate event age or logical processing duration metric when the event reaches its terminal state. Do not treat the sum of the three attempt durations as event age because it omits the wait intervals between retries.

## 6. Histograms, percentiles, and SLOs

Latency usually has a skewed distribution: most events finish quickly while a few take much longer. Averages can hide tail latency. Therefore, track p50, p95, and p99 alongside histograms.

- **p50** shows how long a typical handler execution takes.
- **p95** shows that 95% of executions complete at or below that threshold.
- **p99** exposes the slow tail and rare but high-impact executions.
- **Histograms** allow the monitoring system to aggregate buckets across multiple instances.

Do not enable only client-side percentiles computed individually per instance and then sum or average them across instances to get a system-wide percentile. With Prometheus, histogram buckets can be aggregated and percentiles calculated across the entire series.

Latency SLOs should tie directly to business requirements. For example, a handler updating order status might target 95% of executions under 250 ms; a handler generating background reports might have a threshold of several seconds. Numbers must reflect latency budgets, real load, and downstream dependencies.

Micrometer Timers can enable percentile histograms and declare service level objectives. For example, thresholds at 50 ms, 100 ms, 250 ms, and 1 second give the histogram buckets suited for querying and SLO evaluation. Avoid choosing overly dense buckets if the number of meters and series significantly increases storage costs.

## 7. Metric names and low-cardinality tags

Tagged metrics let you compare handlers, event types, and outcomes. However, every tag combination creates a time series. If a tag takes nearly unique values per event, series counts can explode quickly.

Typically appropriate tags:

- handler: stable logical name of the listener, e.g., accounting or shipping.
- event_type: one of the published event types.
- module: module receiving the event.
- outcome: success, error, rejected, or timeout.
- transport: local, rabbitmq, or kafka if the same dashboard compares them.

Do not put the following values into metric tags:

- eventId, orderId, customerId, or correlationId.
- Email, username, or identifying personal data.
- Exception messages or stack traces.
- URLs with dynamic paths or unbounded tenant names.
- Timestamps, request IDs, or delivery tags.

High-distinctness values belong in logs or traces. You can log eventId and correlationId in structured logs to locate a specific execution without generating millions of metric series.

Handler names and event types should be controlled from code or configuration registries, not taken verbatim from external payloads. If an event type could be set by an untrusted source, normalize or map it to an allowlisted set before using it as a tag.

## 8. Integrating with Spring Modulith and Micrometer

Spring Modulith manages application events and publications; Micrometer measures processing duration. You can instrument directly in listeners or in the application services invoked by listeners.

Example listener:

~~~java
@Component
class ShippingEventListener {

    private final ShippingService shippingService;
    private final MeterRegistry registry;

    ShippingEventListener(
            ShippingService shippingService,
            MeterRegistry registry) {
        this.shippingService = shippingService;
        this.registry = registry;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            shippingService.prepareShipment(event);
        } catch (RuntimeException | Error ex) {
            outcome = "error";
            throw ex;
        } finally {
            sample.stop(
                Timer.builder("application.events.handler.duration")
                    .tag("handler", "shipping")
                    .tag("event_type", "order_paid")
                    .tag("outcome", outcome)
                    .register(registry)
            );
        }
    }
}
~~~

This example records one Timer per listener invocation. If production code has many handlers, extract a shared component to avoid duplicating instrumentation logic and guarantee consistent names/tags. That component must not catch exceptions and return normally; it must preserve the listener's error behavior.

Micrometer Observation can be used to combine metrics and tracing:

~~~java
Observation.createNotStarted(
        "application.events.handler",
        observationRegistry)
    .lowCardinalityKeyValue("handler", "shipping")
    .lowCardinalityKeyValue("event.type", "order_paid")
    .observe(() -> shippingService.prepareShipment(event));
~~~

Observation can be wired to meters and tracing handlers configured in the application. Whether specific metrics or spans are emitted depends on active ObservationHandlers, registries, and tracing exporters. Creating an Observation in code alone does not guarantee every backend receives data.

Do not assume Spring Modulith automatically provides built-in duration metrics per listener under a fixed name. Instrument at the handler boundary and inspect the Actuator endpoint or actual registry to confirm meters are registered and exported.

## 9. Using histograms with Prometheus and Grafana

When Micrometer exports a Timer to Prometheus with histograms, the metric typically exposes bucket, count, and sum series. Metric names are converted according to Prometheus conventions; dots in Micrometer names typically become underscores and Timers use seconds as the unit.

Example query for p95 by handler:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, handler) (
    rate(application_events_handler_duration_seconds_bucket[5m])
  )
)
~~~

Query for p99 by event type:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, event_type) (
    rate(application_events_handler_duration_seconds_bucket[5m])
  )
)
~~~

Failure rate can be tracked with a separate Counter:

~~~promql
sum by (handler) (
  rate(application_events_handler_failures_total[5m])
)
~~~

The series names above are examples following Micrometer Prometheus conventions. Inspect actual metrics at the scrape endpoint because names may vary by naming convention, registry configuration, or version.

Dashboards should display at least p50/p95/p99, throughput, error counts, retry counts, and incomplete publications. When p95 rises, compare it at the same timestamp against queue wait, event age, database latency, and downstream latency to locate the true bottleneck.

## 10. Alerting based on latency budgets

A useful latency alert needs a threshold, a time window, and a minimum traffic condition. If only one slow event occurs over a long quiet period, p99 can fluctuate sharply. Combine percentiles with request volume and error rate.

For instance, an alert can fire when p95 handler duration exceeds 250 ms continuously for 10 minutes with sufficient executions in that window. Actual thresholds depend on each handler's SLO.

Separate alerts should exist for:

- p95 or p99 exceeding budget over a sustained window.
- Queue wait rising even though handler execution duration stays normal.
- Event age rising, indicating events are delayed before the handler runs.
- Spikes in error rate or retry rate.
- Incomplete publications persisting too long.
- In-flight handlers rising steadily or failing to drop after load subsides.

Do not alert based on a single max value alone. Max is highly sensitive to a single outlier. Use percentiles, SLO breach rates, error rates, and backlogs to evaluate trends.

## 11. Analyzing root causes when latency increases

Combining multiple metrics helps identify the slow component:

| Observation | Likely cause | Investigation direction |
|---|---|---|
| Handler duration increases, queue wait stable | Handler code or downstream is slow | Traces, database queries, HTTP clients |
| Queue wait increases, handler duration stable | Insufficient consumer capacity or congested executor | Concurrency, thread pools, prefetch |
| Event age increases while handler duration stays low | Event was created or dispatched long before reaching handler | Publication backlog, broker queues, retry delays |
| p99 increases, p50 stable | Some requests hit tail latency | Lock contention, GC pauses, slow queries, network |
| Duration and error rate increase together | Downstream errors or timeouts | Dependency health, timeouts, circuit breakers |
| Retries increase, incomplete publications increase | Listener failing continuously | Exception types, retry config, bad input data |

A handler with low execution duration does not necessarily deliver a good experience. If an event waits 30 seconds in a queue and then processes in 10 ms, handler metrics look great while the business flow is still delayed. That is why you must also measure event age or queue wait.

Traces can show time broken down across spans such as deserialization, validation, database calls, and HTTP calls. Metrics reveal overall trends; traces help locate a specific execution; logs provide error context and identifiers for cross-referencing.

## 12. How retries affect reading latency

When a handler retries, distinguish the duration of a single attempt from the logical event completion time.

Example of an event with three attempts:

~~~text
Attempt 1: 120 ms, failed
Retry wait: 5 s
Attempt 2: 180 ms, failed
Retry wait: 30 s
Attempt 3: 90 ms, succeeded
~~~

Handler execution durations for the attempts are 120 ms, 180 ms, and 90 ms respectively. Total event age from creation to completion is nearly 35 seconds plus dispatch time and other processing gaps.

If you only report average handler duration, the system may fail to notice that events took nearly half a minute to complete. Track separately:

- Duration per attempt.
- Retry count per handler.
- Retry wait time if measurable.
- Event age at terminal completion.
- Number of events currently incomplete or pending retry.

When resubmitting a publication via the Event Publication Registry, the re-execution is also a new attempt. Keep the event ID stable so attempts can be linked across logs and traces. Do not put event IDs into metric tags; use traces or logs for traceability.

## 13. Clocks, precision, and anomalous data

Duration within the same process should be measured with a monotonic timer. Do not use LocalDateTime or two Instant.now() calls to measure handler execution because wall-clock time can be adjusted.

Event and broker timestamps may originate on different machines. To compute event age or queue wait:

- Use UTC and timestamp formats with explicit timezones.
- Synchronize machine clocks via NTP or an equivalent mechanism.
- Monitor negative timestamps or values far beyond business bounds.
- Do not mix epoch seconds with epoch milliseconds.
- Clarify whether a timestamp represents event occurredAt, publish time, or broker enqueue time.

Timer precision should also be appropriate. There is no need for microsecond precision on a handler with a multi-second SLO if instrumentation overhead adds no value. Use consistent standard units and let Micrometer export units suitable for the backend.

If an event lacks occurredAt, you can still measure handler duration and queue wait when a broker timestamp exists. Do not assign the consumer receive timestamp as the event occurrence time and label the metric as event age; doing so underestimates real latency.

## 14. Testing handler latency metrics

Instrumentation tests must verify that Timers are recorded for both successes and failures, exceptions still propagate, and tags have bounded cardinality.

SimpleMeterRegistry can be used in unit tests:

~~~java
@Test
void recordsHandlerDurationWhenProcessingSucceeds() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    AccountingEventListener listener =
        new AccountingEventListener(service, registry);

    listener.on(orderPaidEvent);

    Timer timer = registry.find("application.events.handler.duration")
        .tag("handler", "accounting")
        .tag("event_type", "order_paid")
        .tag("outcome", "success")
        .timer();

    assertThat(timer).isNotNull();
    assertThat(timer.count()).isEqualTo(1);
    assertThat(timer.totalTime(TimeUnit.MILLISECONDS))
        .isGreaterThanOrEqualTo(0);
}
~~~

Scenarios to verify:

- A successful handler records one Timer sample with outcome success.
- A handler throwing an exception still records duration with outcome error.
- The exception continues propagating so publication/retry handling works.
- Multiple handler invocations produce a count matching the number of attempts.
- The Timer uses the expected handler, event type, and outcome tags.
- Metrics do not contain eventId, orderId, or correlationId as tags.
- Event age is not recorded as negative when timestamps are invalid.
- Queue wait is only recorded when an appropriate source timestamp exists.
- Histograms include the configured buckets/SLOs in the exported registry.
- A listener enqueuing async tasks is not confused with worker execution time.

Unit tests with SimpleMeterRegistry validate meter recording logic. Integration tests with a real registry/exporter are needed to confirm naming conventions, histograms, and scrape endpoints. Avoid long sleeps to manufacture latency; assert counts and meter presence, or use a controllable clock/abstraction in tests.

## 15. Common mistakes

**Measuring only the publisher emitting the event.** That does not reflect listener processing time. Measure at the handler boundary.

**Combining queue wait with handler duration.** Both intervals have different causes. Define separate metrics to pinpoint the real bottleneck.

**Tracking only averages.** Averages can mask tail latency. Use histograms and p95/p99.

**Measuring only successful executions.** Failing runs can be slow and build backlogs. Record duration for both error and success.

**Swallowing exceptions to record metrics.** Instrumentation must not change error behavior. Record metrics in finally and rethrow the exception.

**Using event ID or order ID as tags.** Cardinality explodes quickly and overloads the metrics backend. Keep tags to low-cardinality dimensions.

**Computing duration with wall-clock time.** Clock adjustments can yield negative or inaccurate durations. Use a Timer or monotonic clock.

**Treating a single attempt as the whole event.** Retry waits can dominate event age. Measure attempt duration and event age separately.

**Assuming Spring Modulith provides built-in handler metrics under fixed names.** Instrument listeners or services and verify the actual registry.

**Treating metrics as a per-event tracing tool.** Metrics are for aggregated trends. Use logs and traces with event ID/correlation ID to investigate a single execution.

## Conclusion

Handler latency metrics require clear measurement boundaries and must separate handler execution duration from queue wait, event age, dispatch delay, and end-to-end workflow duration. Micrometer Timers are well suited to measuring each execution; histograms and percentiles expose tail latency, while Counters and backlog metrics complete the picture for errors and retries.

In Spring Modulith, instrument at the listener or service performing the actual work. Record both successes and failures, preserve exception propagation, use low-cardinality tags, and combine metrics with logs, traces, and the Event Publication Registry. When each time interval is measured independently, teams can tell whether events are delayed by the handler, executor, broker, or retry wait and improve the right component.
