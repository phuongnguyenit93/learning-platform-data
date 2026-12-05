# Event count metrics

*Measuring throughput, processing outcomes, and backlogs of application events in Spring Modulith*

When multiple modules communicate via application events, operations teams need to know how many events each flow emits, how many listeners process, how many retries occur, and which publications are piling up. **Event count metrics** provide aggregated measurements to observe traffic and detect anomalies before users notice stale data or stalled business workflows.

A single "event count" figure can carry multiple meanings. A business event published once may be delivered to multiple listeners; a listener may receive the same event multiple times; a processing attempt may fail and be retried. Therefore, you must clearly define whether you are counting events created, publications dispatched, delivery attempts, processing executions, or unique events completed. Without separating these concepts, dashboards can show rising numbers even when no new business transactions occurred.

## 1. Defining exactly what to count

An application event flow typically has multiple observation points:

1. **Created / published:** the source module creates and publishes the application event.
2. **Publication:** the registry records delivery of the event to a listener or externalization target.
3. **Delivery attempt:** the listener or adapter starts an execution/dispatch attempt.
4. **Processed:** a processing attempt finishes successfully.
5. **Failed:** a processing attempt ends with an error.
6. **Retried / redelivered:** the event is redelivered after a failure or incomplete state.
7. **Duplicate skipped:** the handler receives an already-applied event and skips it via idempotency.
8. **Dead-lettered:** the message is moved to a stream requiring investigation or manual handling.

These metrics are not interchangeable. For example, one `OrderCompleted` may produce one event but three publications for three listeners. If the notification listener retries twice before succeeding, the system has one business event, one set of publications per listener, multiple delivery attempts, and one final successful processing outcome for that listener.

| Metric name | Unit counted | Question answered |
|---|---|---|
| Event created | Event publications at the source module | How many events is the module producing? |
| Publication created | Publications per listener/target | How many delivery tasks did the registry record? |
| Delivery attempts | Number of times listeners/adapters are invoked | How many attempts is the system having to make? |
| Processing successes | Number of successful executions | How many executions did consumers complete? |
| Processing failures | Number of failed executions | How many executions encountered errors? |
| Duplicate skipped | Number of duplicate deliveries skipped | How many duplicates are retries/redeliveries generating? |
| Incomplete publications | Number of currently incomplete publications | What is the current backlog? |

Document metric definitions and increment points in operational documentation. For instance, `processed` may be defined as one successful listener completion rather than the count of unique event IDs across the whole system.

## 2. Counter, gauge, and timer

Micrometer provides meter types suited to different questions:

- **Counter:** the number of times a measured event occurs. Its value increases monotonically over the meter's lifetime; commonly used for events created, delivery attempts, successes, failures, retries, and duplicates.
- **Gauge:** a current value that can go up or down. Used for incomplete publications, queue depth, active workers, or events currently in `PROCESSING` state.
- **Timer:** measures the duration of an operation while also recording observation counts. Used for listener processing time, event delivery latency, or publication wait time.
- **Distribution summary:** distribution of a non-time quantity, such as payload size when monitoring message limits.

A Counter fits total execution counts over a time window; a Gauge fits current backlog at a point in time. Do not use a Counter to represent pending publications because that number needs to decrease when publications complete. Do not use a Gauge for total events published because it does not represent cumulative history.

A Timer already tracks invocation counts via `count`. If the goal is simply to count executions and measure duration, do not add a redundant Counter with the same meaning without a clear reason. Avoid creating multiple differently named metrics with the same definition that make dashboards hard to reconcile.

## 3. Baseline metric set for an event flow

A practical metric set can start with the following groups:

| Logical metric | Type | Suggested tags | Meaning |
|---|---|---|---|
| `application.events.created` | Counter | `event_type`, `module` | Events emitted by the source module |
| `application.events.delivery.attempts` | Counter | `event_type`, `listener`, `target` | Number of times a listener or adapter is invoked |
| `application.events.processing` | Timer | `event_type`, `listener`, `outcome` | Execution count and duration |
| `application.events.processing.failures` | Counter | `event_type`, `listener`, `error_category` | Processing failures by error category |
| `application.events.retries` | Counter | `event_type`, `listener`, `retry_reason` | Number of retries |
| `application.events.duplicates` | Counter | `event_type`, `consumer` | Number of already-processed events skipped by handlers |
| `application.events.publications.incomplete` | Gauge | `listener` or `target` | Current number of incomplete publications |
| `application.events.publication.oldest.age` | Gauge or Timer-derived | `listener` or `target` | Age of the oldest incomplete publication |
| `application.events.dead.lettered` | Counter | `event_type`, `destination` | Number of messages routed to dead-letter |

These are logical metric names to standardize across the application. Micrometer and the exporting registry may normalize names differently per backend; check the actual names exposed on the scrape endpoint or monitoring system. You do not need to implement all of them from day one. Pick metrics that answer the most critical operational questions and expand as needed.

## 4. Counting events published at the source module

Event created should be incremented at a clearly defined point in the source module. For example, once a use case decides to emit an event, the application records the metric by event type and module. This metric shows business traffic entering the event flow, but it does not prove that listeners received or processed the event.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
class ApplicationEventMetrics {

    private final MeterRegistry registry;

    ApplicationEventMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void eventCreated(String eventType, String module) {
        Counter.builder("application.events.created")
            .description("Number of application events emitted by a module")
            .tag("event_type", eventType)
            .tag("module", module)
            .register(registry)
            .increment();
    }
}
```

In a real application, `eventType` and `module` should come from a controlled list of names, such as fixed event contract names and module names. Do not use dynamically generated class names, tenant names, or request data as tags if the set of values can grow without bound.

In-memory metrics do not participate in database transactions. If a transaction rolls back after the counter increments, the measurement may still record an attempted publish even though the business change did not commit. Therefore, name and define the measurement point accurately—for example, `events.publish.requested` if measured before commit, or `events.created` at a point where business commit is confirmed. If exact audit figures are required, query durable data such as an event store, outbox, or business tables; metrics serve aggregated observability.

## 5. Counting listener deliveries and outcomes

One event may be dispatched to multiple listeners. Count delivery attempts and outcomes per listener to detect which module is slowing down or failing. The attempt counter increments when a listener begins an execution; the success or failure counter increments once the outcome of that execution is known.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
class ListenerMetrics {

    private final MeterRegistry registry;

    ListenerMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void attempt(String eventType, String listener) {
        counter("application.events.delivery.attempts", eventType, listener, "attempt")
            .increment();
    }

    void outcome(String eventType, String listener, String outcome) {
        counter("application.events.processing.outcomes", eventType, listener, outcome)
            .increment();
    }

    private Counter counter(
            String name, String eventType, String listener, String outcome) {
        return Counter.builder(name)
            .tag("event_type", eventType)
            .tag("listener", listener)
            .tag("outcome", outcome)
            .register(registry);
    }
}
```

`outcome` should belong to a finite set of values such as `success`, `failure`, `duplicate`, or `rejected`. This snippet illustrates the Micrometer API; in an application, wrap instrumentation in a shared component or observation convention so all listeners record metrics consistently. If placing metrics inside a listener, increment `success` after the business logic finishes successfully. When an exception is thrown, record `failure` in a surrounding layer that can observe the final result.

With `@ApplicationModuleListener`, you can use a wrapper/interceptor or an instrumentation component compatible with the listener mechanism of your Spring Modulith version. Avoid copying slightly different manual metric logic across every listener, which makes it easy to miss a branch or double-count one execution.

## 6. Measuring processing duration and counts via Timer

Event counts show traffic volume; processing duration shows whether consumers are keeping up. A Timer records both observation count and duration distribution:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;

class EventProcessingTimer {

    private final MeterRegistry registry;

    EventProcessingTimer(MeterRegistry registry) {
        this.registry = registry;
    }

    void record(
            String eventType,
            String listener,
            String outcome,
            Duration elapsed) {
        Timer.builder("application.events.processing")
            .tag("event_type", eventType)
            .tag("listener", listener)
            .tag("outcome", outcome)
            .register(registry)
            .record(elapsed);
    }
}
```

From a Timer, you can observe count, total time, and percentiles/histograms if configured. Percentiles should be configured deliberately because histograms create additional time series and storage overhead. Use p50, p95, or p99 when you need to catch slow distribution tails; averages alone can hide a small group of events taking very long to process.

Define the measured interval clearly: from when the listener starts to when the handler finishes, or from when the event was created to when the consumer finished processing. These two intervals differ. If you need to measure end-to-end latency, you must have source and processing timestamps from synchronized clocks; a local Timer only measures in-process duration.

## 7. Measuring backlog with Gauge

Backlog is the number of publications or messages waiting to be processed at measurement time. It can be represented with a Gauge:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.stereotype.Component;

@Component
class PublicationBacklogMetrics {

    private final AtomicLong incompleteCount = new AtomicLong();

    PublicationBacklogMetrics(MeterRegistry registry) {
        Gauge.builder(
                "application.events.publications.incomplete",
                incompleteCount,
                AtomicLong::doubleValue)
            .description("Current number of incomplete event publications")
            .register(registry);
    }

    void updateSnapshot(long count) {
        incompleteCount.set(count);
    }
}
```

`updateSnapshot` should be called from an appropriate state-update mechanism or snapshot task. Keep a strong reference to the object observed by the gauge throughout the bean's lifecycle; if the object is garbage-collected, the gauge may stop reporting values. Do not run heavy database queries on every metric scrape. You can update the snapshot periodically or when publication state changes, depending on traffic and query cost.

With Spring Modulith, the event publication registry exposes the state of incomplete publications. How you query or integrate that state into a gauge depends on the version and persistence implementation. Use the supported API/repository in your application and measure by listener or externalization target; do not assume a built-in metric with a fixed name exists across all versions.

Backlog count should be paired with the age of the oldest publication. A small backlog that has persisted for hours can be more severe than a large backlog that is draining quickly. If using a broker like Kafka or RabbitMQ, combine publication registry gauges with broker consumer lag, queue depth, or unacknowledged messages to see the entire pipeline.

## 8. Choosing low-cardinality tags

Every tag combination creates a separate time series. If a tag has too many values, the number of time series grows rapidly, consuming memory, storage, and query cost. This is the cardinality problem.

Typically appropriate tags:

- `module`: fixed module names such as `orders`, `billing`, `reporting`.
- `event_type`: event contract names from a finite list.
- `listener`: fixed listener names in the application.
- `outcome`: a small status set such as `success`, `failure`, `duplicate`.
- `error_category`: normalized error groups such as `timeout`, `connection`, `serialization`, `business`.
- `destination`: preconfigured topic/queue/target names.

Do not use the following values as metric tags:

- `eventId`, `aggregateId`, `orderId`, `customerId`, or `correlationId`.
- Full URLs, exception messages, or stack traces.
- Timestamps, request IDs, emails, or tenant IDs with large value sets.
- Payloads or user-submitted values.

Specific identifiers belong in controlled logs or traces, not in metric labels. When investigating an event, use the event ID in logs and trace links; metrics only show aggregated trends.

## 9. Accuracy of counts during retries and duplicates

Counters measure how many times instrumentation is invoked; they do not inherently know whether an event ID is unique. If a listener is invoked three times and the first two fail, `delivery.attempts` increases by three; `processing.successes` increases by one; `processing.failures` increases by two. If on the last attempt the handler detects that the event was already applied and skips it, `duplicates` can be incremented per your definition.

Do not sum `success + retry + failure` and call it the number of unique events. A retry is an attempt, not a new event. One event can produce multiple publications for multiple listeners, so total delivery attempts does not equal the number of events published in the source module either.

In-process counters can also lose values when the application restarts. Monitoring backends typically handle counter resets when computing rates, yet metrics are not a durable ledger. If you need to know accurately how many unique business events committed in a period, query a durable data source with event IDs and deduplication rules.

## 10. Computing rates, error ratios, and throughput

Cumulative counts are useful for overviews, but operations typically need rates of change over time. With counters, you can compute:

- **Event rate:** number of events published or processed per second/minute.
- **Failure rate:** number of failed executions per unit of time.
- **Retry rate:** number of retries per unit of time.
- **Success ratio:** successful executions divided by total executions with an outcome in the same window.
- **Duplicate ratio:** duplicates skipped divided by total delivery attempts.

Illustrative Prometheus query example:

```promql
sum(rate(application_events_delivery_attempts_total[5m]))
```

Failure rate can be computed similarly on the failure counter. Error ratio must use the same label scope and the same time window in both numerator and denominator. If there are no attempts or outcomes in the window, the result may be undefined; dashboards should handle missing data rather than displaying 0% as if the system were healthy.

Actual metric names are normalized by the Micrometer registry and backend. The PromQL example only illustrates calculations on a counter exported under the corresponding name; check the application's metrics endpoint before using it in dashboards.

## 11. Combining metrics with the Event Publication Registry

The event publication registry tracks delivery status of events to transactional listeners or externalization targets. This data can be used to build publication metrics:

- Number of publications created in a time window.
- Number of currently incomplete publications.
- Number of completed publications and publications marked failed per application mechanisms.
- Age of the oldest incomplete publication.
- Number of resubmissions or publications completed after resubmission if tracked by the application.

Metrics must accurately reflect the registry's lifecycle. Do not treat an incomplete publication as a new business event. An event with multiple listeners can have multiple publications; each listener's completion state is independent.

Spring Modulith and persistence implementations may change registry access APIs or configuration across versions. Build a metrics adapter on top of the API supported by your project's version. Do not query internal tables directly or depend on implementation column names without a stable contract.

Registry metrics also do not replace detailed investigation data. When a backlog gauge rises, use logs, traces, and publication records with identifiers to locate the bottlenecked listener or event. Do not add event ID to tags just to drill down.

## 12. Dashboards and alerts from count metrics

Dashboards should organize metrics around operational questions:

1. **Throughput:** events created, delivery attempts, and processed counts by module/event type.
2. **Outcomes:** success, failure, retry, duplicate, and dead-letter counts by listener.
3. **Backlog:** incomplete publications, queue depth, consumer lag, and oldest publication age.
4. **Performance:** processing duration p50/p95/p99 and end-to-end latency if measurable.
5. **Comparison:** publish rate versus processing rate to see whether consumers are keeping up with producers.

Alerts can trigger when backlog climbs continuously, publication age exceeds SLOs, failure ratio stays high across multiple windows, or dead-letters appear on critical flows. Do not alert merely because a failure counter increments by one; consider rate, duration, and business impact.

A flow may emit few events seasonally or receive zero traffic at night. "No events" alerts only make sense when there is a clear traffic expectation, such as a batch job that must run every hour. For unscheduled flows, absence of traffic does not mean an error.

## 13. Testing metrics

Testing instrumentation helps prevent undercounting, double-counting, or creating uncontrolled tags. With Micrometer, `SimpleMeterRegistry` can be used in unit tests:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class ApplicationEventMetricsTest {

    @Test
    void incrementsCreatedCounterForEventType() {
        var registry = new SimpleMeterRegistry();
        var metrics = new ApplicationEventMetrics(registry);

        metrics.eventCreated("OrderCompleted", "orders");
        metrics.eventCreated("OrderCompleted", "orders");

        double count = registry.get("application.events.created")
            .tag("event_type", "OrderCompleted")
            .tag("module", "orders")
            .counter()
            .count();

        assertEquals(2.0, count);
    }
}
```

Tests should verify:

- Counters increment accurately at event created, attempt, success, failure, retry, and duplicate points.
- Retries increment attempts without being counted as newly created events.
- Timers record counts and durations under the right outcome.
- Gauges reflect the current number of publications and decrease when publications complete.
- Tags only use controlled value sets; event IDs do not appear in tags.
- A listener does not record metrics twice for the same outcome due to instrumentation placed at multiple layers.
- Exported metrics have the expected names and tags on the target registry/backend.

Unit tests with `SimpleMeterRegistry` verify instrumentation logic. Integration tests should confirm metrics are exported under the real Spring Boot Actuator/registry configuration and that dashboard queries use the standardized names.

## 14. Implementation and operations workflow

When adding metrics to an event flow, begin by aligning count definitions with the module-owning team and the operations team. Select a few core metrics such as created, delivery attempts, processing outcomes, and incomplete publications. Set low-cardinality tags, then validate the numbers on dashboards with a controlled event-publishing scenario.

When delivery attempts rise without a matching rise in successes, inspect listener failures and retries. When events created remain steady while backlog climbs, consumers may be slow or a dependency may be failing. When failures drop yet backlog stays high, check whether current processing throughput is enough to catch up with producers. When duplicates increase, check retries/redeliveries and idempotency; properly skipped duplicates may represent safe behavior, though an unusual spike can signal broker or consumer instability.

Do not use metrics to automatically delete publications or skip events. Metrics only provide signals; any retry, resubmit, replay, or state-correction action must follow a controlled operational procedure with an audit trail for reconciliation.

## 15. Key takeaways

- Distinguish event created, publication, delivery attempt, processing outcome, retry, duplicate, and backlog before naming metrics.
- Counters measure occurrence counts; gauges measure current values; timers measure durations and also provide counts.
- Measure listener processing counts by event type and listener to pinpoint bottlenecks.
- Use gauges for incomplete publications, queue depth, and consumer lag; also track backlog age.
- Keep tag cardinality low; do not put event ID, aggregate ID, correlation ID, or payloads into tags.
- Counters serve aggregated observability, not an exact ledger for unique business event counts.
- Combine metrics with the Event Publication Registry, logs, and traces to monitor and investigate event flows.

When every count type is clearly defined, instrumentation is placed at the right processing points, and tag cardinality stays low, metrics help operations teams understand event throughput, spot lagging consumers, and detect abnormal retries. Combining Counters, Gauges, and Timers with Spring Modulith publication state builds a reliable observability foundation for inter-module communication.
