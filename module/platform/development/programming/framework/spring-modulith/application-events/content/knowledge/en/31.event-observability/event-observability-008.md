# Operations dashboard

Application events allow Spring Modulith modules to communicate without depending directly on each other's implementations. As the volume of events, listeners, and externalization flows grows, operations teams need a single place to see whether events are published, processed, and forwarded on schedule. An operations dashboard brings together the indicators, states, and traces needed to spot backlogs, locate failing listeners, and identify which boundary an event stopped at.

A dashboard does more than display event counts. It must help answer these questions: which publications are pending, which listeners are running slowly, are errors rising, is the broker receiving messages, are consumers lagging, and what is the business impact? With Spring Modulith, distinguish publication state inside the application from processing state in external systems.

## 1. What does an operations dashboard need to observe?

An event can pass through multiple stages: a business module publishes the event, the Event Publication Registry tracks publications to listeners, listeners update data or externalize the event, the broker receives the message, and consumers in other systems process it. Each stage emits distinct operational signals.

~~~mermaid
flowchart LR
    A[Business module] --> B[Application event]
    B --> C[Event Publication Registry]
    C --> D[Module listeners]
    C --> E[Externalization listener]
    E --> F[Message broker]
    F --> G[External consumers]
    C -. metrics / logs / traces .-> H[Operations dashboard]
    D -. metrics / logs / traces .-> H
    E -. metrics / logs / traces .-> H
    F -. lag / DLT .-> H
    G -. metrics / traces .-> H
~~~

The dashboard should help distinguish at least four states:

- **Published:** the application emitted the event and publications were registered according to the active mechanism.
- **Listener completed:** an internal listener or externalization listener finished its work.
- **Sent to broker:** the message was acknowledged by the adapter/broker per the configured delivery mechanism.
- **Consumer processed:** the receiving system completed its business work or updated its read model.

Do not infer a downstream stage's state solely from an upstream stage's state. For instance, an externalization listener completing does not prove a Kafka consumer has processed the message.

## 2. Data sources for the dashboard

Multiple sources can be combined to form a complete picture:

| Source | Useful data | Purpose |
| --- | --- | --- |
| Event Publication Registry | Pending and completed publications, creation timestamps, and per-listener processing status | Track internal event delivery and recover incomplete publications |
| Micrometer metrics | Counters, timers, gauges, and processing statuses recorded by the application | Measure throughput, errors, latency, and backlogs |
| Application logs | Event ID, event type, listener, correlation ID, exceptions, and attempts | Investigate a specific event or execution attempt |
| Distributed tracing | Spans from the publishing use case through listeners and dependency calls | Identify which step is slow and which dependency causes delays |
| Message broker | Producer send results, consumer lag, partitions, retry topics, and DLT | Monitor message delivery and external consumers |
| Business read model | Order, payment, or workflow state | Understand business impact of delayed or failed events |

Spring Modulith provides the Event Publication Registry to track publications. However, do not assume every desired metric appears automatically on dashboards simply by adding the dependency. Identify which data the registry or persistence adapter provides, then fill gaps with Micrometer metrics, logs, traces, and broker metrics.

With Spring Boot Actuator and Micrometer, applications can export metrics to a monitoring system such as Prometheus or an equivalent observability platform. Dashboards like Grafana query data from the metrics backend; logs and traces are typically queried via their respective systems. Metric names and export behavior depend on configuration and application version.

## 3. Core metrics

A dashboard should start with a small set of clearly defined indicators:

| Metric | Interpretation | Operational meaning |
| --- | --- | --- |
| Published events | Number of events published in a time window | Measures incoming traffic |
| Completed publications | Number of listener publications completed | Measures completed work inside the application |
| Pending publications | Number of incomplete publications at measurement time | Detects backlogs |
| Oldest pending age | Age of the oldest incomplete publication | Detects events stuck for a long time |
| Listener processing duration | Time from listener start to completion | Finds slow listeners |
| Listener failure rate | Ratio of failed listener executions | Detects code bugs or dependency errors |
| Retry attempts | Number of retries by listener or error type | Detects unstable dependencies |
| Externalization send failures | Number of failed integration event sends | Monitors broker/API boundaries |
| Consumer lag | Difference between written messages and committed consumer offsets | Tracks how well consumers keep up |
| Dead-letter count | Number of messages routed to DLT/quarantine | Flags messages needing investigation |

Define consistent units and measurement windows. `Pending publications` is a point-in-time record count; `Published events` is a rate/count within a window. Do not place these two numbers side by side and treat their difference as backlog without accounting for states and target listeners.

## 4. Recommended dashboard layout

An operations dashboard can be organized into the following rows:

### Row 1 — Overall health

Display system status and the highest-priority signals:

- Events published over 5 minutes, 1 hour, and 24 hours.
- Current pending publications.
- Age of the oldest pending publication.
- Listener success and failure rates.
- Processing latency p50, p95, and p99.
- Messages in DLT and highest consumer lag.

Place actionable signals in prominent positions. Every number should show its unit, time window, and a link to detail views to prevent misinterpretation.

### Row 2 — Publication Registry

Display publication counts by status and listener target. Use time-series charts to see whether pending counts grow steadily or drain after recovery. A detail table can display:

| Field | Content |
| --- | --- |
| Event type | Application event type |
| Listener | Target listener responsible for processing |
| Created at | Timestamp when the publication was created |
| Pending age | How long the publication has remained incomplete |
| Last failure | Most recent error category if available |
| Attempts | Execution/retry count if tracked by the system |
| Correlation ID | Key linking to the business workflow |

Not every persistence adapter stores all of the fields above. Only display data backed by a real source; if attempts or last failure are not persisted, instrument them at the listener or corresponding retry system.

### Row 3 — Listeners

Place throughput, latency, and errors side by side per listener. A listener can be slow due to database queries, CPU processing, or external dependency calls. Breaking out by listener highlights when one module has trouble while others remain healthy.

Charts should include:

- Successful/failed executions per listener.
- Processing duration p50/p95/p99.
- Retries by exception class or error category.
- Pending publications per listener.
- Processing time and backlog by event type.

### Row 4 — Externalization and broker

For externalized events, display send outcomes per destination, producer errors, send latency, and retry counts. On the broker side, monitor consumer lag, throughput, partition skew, retry topics, and DLT.

Keep a clear boundary between publishing-application metrics and broker/consumer metrics. If the producer sends successfully while consumer lag climbs, the issue likely lies in the consumer or broker. If externalization publications are pending, the issue likely lies before or during the send operation.

### Row 5 — Business impact and investigation links

Enable navigation from event type or correlation ID to matching traces, logs, and business records. For example, if `OrderConfirmed` is delayed, operators need to know which orders are affected and which listeners are waiting.

Display only the minimal necessary business data. General dashboards should not display addresses, payment details, or sensitive payloads merely for investigation convenience.

## 5. Example instrumenting a listener with Micrometer

Micrometer can record counters for processing outcomes and timers for listener execution duration. The example below illustrates instrumenting a specific listener:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryProjectionListener {

    private final InventoryProjectionService projection;
    private final MeterRegistry registry;

    InventoryProjectionListener(
            InventoryProjectionService projection,
            MeterRegistry registry) {
        this.projection = projection;
        this.registry = registry;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            projection.apply(event);
        } catch (RuntimeException ex) {
            outcome = "failure";
            throw ex;
        } finally {
            sample.stop(Timer.builder("application.event.listener.duration")
                    .description("Listener processing duration")
                    .tag("listener", "inventory-projection")
                    .tag("event.type", "order-confirmed")
                    .tag("outcome", outcome)
                    .register(registry));

            registry.counter("application.event.listener.processed",
                    "listener", "inventory-projection",
                    "event.type", "order-confirmed",
                    "outcome", outcome).increment();
        }
    }
}
~~~

This example uses fixed tags for a known listener and event type. In a real system, standardize metric names and tags under shared conventions; do not create new metrics per event ID or aggregate ID.

With asynchronous listeners, the timer measures listener execution time. If you want to measure end-to-end lag, you need the event creation timestamp and completion timestamp, then record a separate metric. Do not use processing duration as a substitute for event age or publication lag.

## 6. Measuring backlog and latency accurately

Backlog and latency answer two different questions:

- **Backlog:** how many publications/messages are waiting to be processed?
- **Age/latency:** how long has the work been waiting?

A backlog of 100 events may be normal if listeners process quickly during rising traffic; a single publication pending for hours can be critical if it blocks an important workflow.

Define the measurements:

1. `pending_count`: incomplete publications at scrape time.
2. `oldest_pending_age_seconds`: current time minus creation time of the oldest pending publication.
3. `listener_duration_seconds`: time from listener start to finish for one execution.
4. `event_processing_lag_seconds`: listener completion time minus event occurrence time.
5. `consumer_lag`: difference between log-end offset and committed consumer offset as defined by the broker.

Do not sum pending publications across multiple listeners into a count of unique business events when one event targets multiple listeners. One event can produce multiple publication targets; dashboards must state clearly whether they count events or publications.

## 7. Designing tags and avoiding high cardinality

Metrics need useful analytical dimensions, yet time-series counts must stay controlled. Typically appropriate tags:

- `listener`: stable listener name.
- `event.type`: standardized or allowlisted event name.
- `outcome`: success, failure, retry, or skipped per clear definitions.
- `destination`: logical name of the configured destination.
- `exception`: stable exception category, not the full message.

Do not use values that change continuously or have large cardinalities as tags:

- `eventId`, `orderId`, `customerId`, `correlationId`.
- Emails, phone numbers, unbounded tenant IDs, or personal data.
- Exception messages containing dynamic values.
- Full URLs with query strings or request bodies.

Place unique identifiers in controlled structured logs or trace attributes instead of metric labels. When filtering by event ID is needed, operators can query logs/traces by ID after opening the detail view from the dashboard.

## 8. Alerting based on SLOs and operational thresholds

Alerts should tie to impact and actionability. Avoid paging on a single processing failure if the system automatically retries and recovers within SLA.

| Signal | Example alert condition | Initial action |
| --- | --- | --- |
| Oldest pending age | Exceeds allowed processing time for the business flow | Inspect listener, dependencies, and retry backlog |
| Pending count | Rises steadily across multiple measurement windows | Identify bottlenecked listener and processing capacity |
| Listener failure rate | Exceeds threshold over a sustained window | Classify exceptions and inspect sample traces/logs |
| Processing latency | p95/p99 breaches SLO | Locate slow step, database, or external dependency |
| Externalization failure | Persistent producer send errors | Check broker connectivity, ACLs, serializer, and adapter |
| Consumer lag | Grows without draining over time | Check consumer health, throughput, and partition assignment |
| DLT/quarantine growth | New messages arrive or count grows abnormally | Classify errors, inspect payloads, and review replay process |

Thresholds must be based on each flow's SLA/SLO. For example, a reporting dashboard update event can tolerate longer latency than a fulfillment-initiating event. No single pending or latency threshold fits every event.

Alerts require an owner, priority, runbook, and links to dashboards/traces. Use evaluation windows and sustained-duration conditions to reduce flapping alerts. Multi-window alerting can detect both sudden error spikes and prolonged degradation.

## 9. Correlating metrics, logs, and traces

Metrics show where a problem is occurring and its scale. Logs explain a specific execution. Traces show the path across components and time spent in each step.

Each execution should record appropriate fields:

- `event.id`: stable event identifier.
- `event.type`: event type.
- `listener`: handling listener name.
- `aggregate.id` and `aggregate.version`: business entity and version if available.
- `correlation.id`: links operations belonging to the same workflow.
- `causation.id`: event or command that led to the current event if tracked by the system.
- `attempt`: execution or retry attempt.
- `outcome`: success/failure and error category.

Do not turn these IDs into high-cardinality metric labels. Use structured logging and tracing to look up by ID. When events pass through a broker, propagate trace context via headers using a tracing standard shared across services.

## 10. Dashboard for the Event Publication Registry

The registry is an essential source for observing publications to listeners. Dashboards can present:

1. Total pending and completed publications over time windows.
2. Pending publications by listener and event type.
3. Age of the oldest pending publication.
4. Pending growth/drain trends.
5. List of aged publications needing investigation if the persistence adapter provides detailed fields.

Do not query internal registry tables with handwritten SQL without understanding the schema and persistence adapter version. Prefer APIs or query mechanisms supported by Spring Modulith and the active adapter. If richer dashboards are needed, build an operational read model from published data or a stable persistence abstraction.

Completed publications can be purged per retention policies. Long-term historical dashboards therefore need metrics stored in a dedicated monitoring or audit system; do not rely on retaining every completed publication indefinitely inside the registry.

## 11. Investigation workflow from the dashboard

When an alert fires, operators can follow this sequence:

1. **Determine scope:** event type, listener, destination, and when the anomaly started.
2. **Inspect backlog:** pending count, oldest pending age, and growth/drain trend.
3. **Classify errors:** inspect exception classes, status codes, retry attempts, and sample traces.
4. **Pinpoint the failing boundary:** publisher/registry, internal listener, externalization adapter, broker, or consumer.
5. **Check dependencies:** database, HTTP services, KMS, broker, credentials, or network.
6. **Choose an action:** wait for retry, restore dependency, scale capacity, or move failing messages to quarantine per procedure.
7. **Verify recovery:** pending drains, processing latency returns to SLO, consumer lag drops, and business state reaches the expected outcome.

Do not delete pending publications or DLT messages simply to make dashboards green. Before resubmitting/replaying, determine whether the listener or consumer already created partial side effects and ensure idempotency to avoid duplicate processing.

## 12. Testing dashboards and observability data

Dashboards should be tested alongside instrumentation to guarantee numbers are meaningful:

- Publish an event and verify counters increment once according to definition.
- Successful and failed listeners record their respective outcomes.
- Slow listeners raise duration and lag as expected.
- Pending publications are accurately reflected in pending count/age.
- Retries increment attempts without counting the business event as multiple new events.
- Successful externalization sends do not automatically force consumer lag to zero.
- Event ID and correlation ID appear in logs/traces without becoming metric tags.
- Alerts fire according to SLOs and link to runbooks.

Tests should verify metric names, tags, and units; avoid fragile string comparisons of dashboard text. When renaming listeners or event types, update instrumentation conventions so charts do not split unnecessarily across multiple series.

## 13. Securing operations dashboards

Dashboards can reveal system topology, business types, transaction frequencies, and dependency states. Therefore:

- Require authentication and role-based authorization for operators.
- Separate permission to view aggregate metrics from permission to inspect detailed logs/traces.
- Mask or omit payloads, personal data, tokens, and credentials.
- Restrict access to DLT queries and publication details.
- Audit resubmission, replay, purge, or state-modifying operations.
- Protect Actuator endpoints; expose only necessary endpoints over administrative networks.

Dashboards should only support observation according to granted permissions. Actions that alter data or replay events require separate workflows, confirmations, and proper auditing.

## 14. Mistakes to avoid

- Treating a completed publication as proof that external consumers have finished processing.
- Displaying only total event counts without breaking down by listener, destination, and consumer.
- Using event ID, order ID, or tenant ID as metric labels.
- Measuring processing duration and mislabeling it as end-to-end event lag.
- Counting one event with multiple listeners as multiple business events without stating the unit.
- Using a single alert threshold for all event types.
- Reading internal registry schemas directly without considering adapter/version differences.
- Putting sensitive payloads into dashboards, logs, or traces.
- Deleting pending/DLT items to clean up metrics instead of fixing root causes.

## Conclusion

An operations dashboard for Spring Modulith must show where events sit in their lifecycle: publication, listener, externalization, broker, or consumer. Combine the Event Publication Registry with Micrometer, logs, traces, broker metrics, and business state to measure backlog, publication age, processing latency, errors, retries, and consumer lag. Use low-cardinality tags, SLO-based alerts, and clear runbooks so operators can pinpoint the failing boundary, recover safely, and verify system convergence.
