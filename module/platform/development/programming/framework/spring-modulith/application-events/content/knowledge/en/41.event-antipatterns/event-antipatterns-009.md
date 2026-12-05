# Lack of Observability

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events enable Spring Modulith modules to communicate via business events, reducing direct dependencies and protecting business boundaries. However, when a publisher simply emits an event and continues, listeners execute on different threads, and modules may span multiple services, it is very easy to lose track of the processing flow. **Lack of observability** is an anti-pattern where the application does not provide sufficient logs, metrics, traces, and operational state to know where an event was published, received, processed, retried, or failed.

A system without observability can still run fine under low load. When an incident strikes, operations teams do not know which event is stuck, which listener is failing, which consumer is lagging behind, or whether side effects have committed. Investigation has to rely on guesswork, restarts, or speculative replays, increasing the risk of data loss and duplicate processing.

## 1. Recognizing the anti-pattern

An event flow can span multiple steps: publisher commits a transaction, publication is recorded, an internal listener processes it, the event is sent through a broker, a consumer updates a read model, and another service executes a side effect. If each step fails to emit correlatable signals, nobody can answer the question "where is this event right now?".

Common symptoms:

- Publishers emit no logs or metrics when publishing an event.
- Listeners log only a generic line like "received event" with no event ID or correlation ID.
- Exceptions are caught and ignored, making the system report success even though business work did not finish.
- Processing duration, failure rates, and event backlogs are not measured.
- No trace links the publisher to asynchronous listeners.
- Incomplete publications, consumer lag, retry topics, or DLTs are not monitored.
- Dashboards show only CPU, memory, and HTTP requests without reflecting the event pipeline.
- Alerts rely solely on process UP status, even when consumers have stopped processing.
- During an incident, it is impossible to tell whether an event has committed its side effects.

For example, an order confirmation API returns HTTP 200, yet the Inventory listener never updates the reservation. Without traces, metrics, or publication state, operators cannot tell whether the event was never published, the listener was never invoked, the listener failed, or the projection updated a different database.

## 2. Why event-driven systems need observability

Event-driven architecture decouples publish time from processing time. Publishers usually do not wait for every consumer to finish. Therefore, the HTTP status of the initial request does not reflect the complete business outcome.

Lack of observability causes several issues:

| Issue | Consequence |
| --- | --- |
| No event identity | Unable to track the same event across modules, retries, and brokers. |
| No structured logging | Difficult to filter and correlate processing steps. |
| No metrics | Unaware of rising errors, dropping throughput, or growing backlogs. |
| No distributed tracing | Unable to pinpoint which step causes latency or errors. |
| No publication state | Unclear whether internal listeners finished or remain incomplete. |
| No broker metrics | Consumer lag, rebalances, or rising DLTs go undetected. |
| No alerts | Incidents are only discovered when users report failures. |
| No runbooks | Every on-call responder improvises and risks dangerous recovery actions. |

Observability is not just for debugging. It enables defining SLOs, catching degradation before SLA breaches, verifying retry effectiveness, evaluating capacity, and proving that events are processed according to business invariants.

## 3. Distinguishing logs, metrics, and traces

The three signal types answer three distinct groups of questions:

| Signal | Primary question | Example |
| --- | --- | --- |
| Logs | What happened to a specific event? | Event evt-123 was rejected by the Inventory listener due to a dependency timeout. |
| Metrics | How is the system performing overall and what is the trend? | Listener failure rate rose to 8%; oldest incomplete publication is 12 minutes old. |
| Traces | Which components did a flow traverse and where was time spent? | Order confirmation request → publisher → listener → database projection. |

Audit records can provide complementary evidence of business actions or operational interventions. Auditing and observability serve different goals: audits require integrity and policy-governed retention; technical logs may be sampled or expire per retention rules.

Do not rely on just one signal type. Logs alone do not reveal trends; metrics do not explain why a specific event failed; traces may not be kept for every request if sampling is enabled.

## 4. Designing event metadata for traceability

Events should carry stable identifiers and minimal metadata to connect processing steps. An envelope can include:

| Field | Purpose |
| --- | --- |
| eventId | Unique identifier of an event; preserved when retrying or replaying the same event. |
| eventType | Event type per contract. |
| schemaVersion | Payload version for choosing the appropriate parser/upcaster. |
| occurredAt | Business occurrence timestamp in UTC. |
| correlationId | Links events and operations belonging to the same business flow. |
| causationId | Indicates the event or command that directly produced the current event. |
| aggregateId | Identifier of the related aggregate, if appropriate for the contract. |
| aggregateVersion | Supports ordering checks and stale-event detection. |

Not every event needs every field. Select metadata based on traceability goals and system contracts. `eventId` must not change when the same event is redelivered; if a new business event is created after a processing step, the new event needs its own ID and can retain the prior event's `causationId`.

Example envelope:

~~~java
public record EventEnvelope<T>(
    UUID eventId,
    String eventType,
    int schemaVersion,
    Instant occurredAt,
    String correlationId,
    UUID causationId,
    T payload
) {}
~~~

This is an illustrative model. You can use broker metadata headers or an in-payload envelope, as long as producers and consumers agree on the contract. Never put access tokens, session cookies, passwords, or full security contexts into event metadata.

## 5. Producing structured logs in the publisher

Publishers must emit signals showing which event was created and which business transaction it belongs to. Logs should contain discrete fields so log search tools can filter them rather than concatenating everything into free-form text.

Example:

~~~java
@Service
@RequiredArgsConstructor
class OrderService {

    private static final Logger log =
        LoggerFactory.getLogger(OrderService.class);

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    @Transactional
    public void confirm(UUID orderId, String correlationId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.confirm();

        UUID eventId = UUID.randomUUID();
        OrderConfirmed event =
            new OrderConfirmed(eventId, orderId, correlationId);

        events.publishEvent(event);

        log.info(
            "Application event published eventId={} eventType={} "
                + "aggregateId={} correlationId={}",
            eventId,
            "OrderConfirmed",
            orderId,
            correlationId
        );
    }
}
~~~

This log records that the publisher invoked `publishEvent` inside the transaction. For transactional listeners, this is not yet proof that listeners succeeded. Clearly distinguish `published` from `handled` or `completed` to avoid emitting false success signals.

If the transaction rolls back after logging, the publisher log line still exists even though publication records and business data may roll back. Therefore, logs should indicate phase or outcome explicitly, while commit status should be observed via transaction completion or the appropriate publication registry.

## 6. Observing listeners and not swallowing exceptions

Listeners must log processing outcomes and preserve exception semantics so the framework or registry knows processing failed. Example:

~~~java
@Component
@RequiredArgsConstructor
class InventoryListener {

    private static final Logger log =
        LoggerFactory.getLogger(InventoryListener.class);

    private final InventoryService inventory;

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        try {
            inventory.reserve(event.orderId());
            log.info(
                "Application event handled eventId={} "
                    + "eventType={} listener={} outcome=success",
                event.eventId(),
                "OrderConfirmed",
                "inventory-order-listener"
            );
        } catch (RuntimeException exception) {
            log.error(
                "Application event handling failed eventId={} "
                    + "eventType={} listener={} exceptionType={}",
                event.eventId(),
                "OrderConfirmed",
                "inventory-order-listener",
                exception.getClass().getSimpleName(),
                exception
            );
            throw exception;
        }
    }
}
~~~

The example assumes the event provides `eventId()` and `orderId()`. On error, the handler logs and rethrows the exception so the listener's transaction fails as configured. Do not catch exceptions solely to log them and return normally; that behavior can cause the publication to be marked completed even though side effects never ran.

Do not log full payloads or sensitive personal information. Logging event ID, event type, listener, exception category, and correlation ID is usually sufficient to look up records safely.

## 7. Measuring metrics for the event pipeline

Metrics show whether the system is healthy or degrading over time. A baseline metric set can include:

| Metric | Meaning |
| --- | --- |
| application.events.published | Number of events emitted by publishers. |
| application.events.handled | Number of completed listener executions. |
| application.events.failed | Number of failed listener executions. |
| application.event.listener.duration | Listener execution duration. |
| application.event.publication.incomplete | Count of incomplete publications. |
| application.event.publication.oldest.age | Age of the oldest incomplete publication. |
| messaging.consumer.lag | Distance between consumer progress and latest data. |
| messaging.retry.records | Number of records in retry routes or retry attempt counts. |
| messaging.dlt.records | Number of records routed to dead-letter topics. |

Actual metric names depend on your naming conventions and instrumentation. Align on units, metric types, and counting semantics: one event can be delivered multiple times, so `handled` may count successful invocations rather than strictly unique events.

Example using Micrometer to time a listener:

~~~java
@Component
class TimedInventoryListener {

    private final MeterRegistry meterRegistry;
    private final InventoryService inventory;

    TimedInventoryListener(
            MeterRegistry meterRegistry,
            InventoryService inventory) {
        this.meterRegistry = meterRegistry;
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        Timer.Sample sample = Timer.start(meterRegistry);
        String outcome = "success";

        try {
            inventory.reserve(event.orderId());
        } catch (RuntimeException exception) {
            outcome = "failure";
            throw exception;
        } finally {
            sample.stop(
                Timer.builder("application.event.listener.duration")
                    .tag("listener", "inventory-order")
                    .tag("event_type", "order-confirmed")
                    .tag("outcome", outcome)
                    .register(meterRegistry)
            );
        }
    }
}
~~~

In this example, tags have bounded value sets. Never use `eventId`, `orderId`, `customerId`, or `correlationId` as metric tags; every new value creates a distinct time series and explodes cardinality. Those IDs belong in controlled logs or trace attributes.

## 8. Avoiding high metric cardinality

A common anti-pattern is attaching every business key to metrics:

~~~java
// Avoid: orderId can have millions of distinct values.
Counter.builder("application.event.failed")
    .tag("order_id", orderId)
    .register(meterRegistry)
    .increment();
~~~

The metrics backend must maintain a separate time series for every tag combination. High cardinality inflates RAM, storage, and query cost, and can destabilize monitoring right when an incident happens.

Use tags with finite value sets:

- `event_type`: normalized event type.
- `listener`: stable logical handler name.
- `outcome`: `success`, `failure`, or `skipped`.
- `failure_category`: `transient`, `contract`, `business`, or `unknown`.
- `destination`: `main`, `retry`, or `dlt`.
- `environment`: deployment environment.

If per-tenant or per-aggregate analysis is needed, use access-controlled logs/tracing or an analytics system built for high-cardinality data. Do not turn metrics into an event identity store.

## 9. Distributed tracing for asynchronous events

Traces connect a request or business flow across publishers, listeners, and brokers. In asynchronous systems, trace context must propagate across thread and message boundaries.

Illustrative flow:

~~~mermaid
flowchart LR
    A[HTTP request] --> B[Order module]
    B --> C[Publish OrderConfirmed]
    C --> D[Inventory listener]
    C --> E[Notification listener]
    D --> F[Inventory database]
    E --> G[Notification provider]
~~~

Traces should capture:

- Request/publisher span.
- Consumer processing span for each listener.
- Message/event identity and destination.
- Queue/wait time between publish and consume if supported by instrumentation.
- Database or external dependency spans.
- Exceptions and outcome of each step.

Not every listener stays in the same trace if a message is processed after a long delay or across a broker. You can start a new span and link it to the trace context carried in the message. Implementation details depend on Micrometer Tracing, OpenTelemetry, and broker instrumentation.

## 10. Context propagation across threads and brokers

`@ApplicationModuleListener` supports asynchronous execution. The thread running a listener can differ from the thread that received the HTTP request. Never assume `ThreadLocal`, MDC, or `SecurityContext` is automatically present in listeners.

Principles:

- Use context propagation supported by your executor/tracing integration to pass trace context across threads.
- With brokers, propagate trace context via headers per your instrumentation standard.
- Keep a separate business `correlationId` when linking multiple events belonging to the same process.
- Clear or close context after execution to avoid leaking context into other tasks.
- Verify actual traces in integration tests, not merely that code calls a logger.

Correlation ID and trace ID serve different purposes. A trace ID identifies a technical trace; a correlation ID can link multiple traces across many business steps or long durations. Never use a correlation ID as a credential or proof of authorization.

## 11. Observing the Event Publication Registry

Spring Modulith's Event Publication Registry exposes publication status for transactional listeners. It is an essential signal source for internal listeners:

- Incomplete publication count.
- Age of the oldest incomplete publication.
- Publications completed over time.
- Listeners showing abnormal failure rates or processing times.
- Recovery/resubmission counts if tracked by the application.

The registry helps identify which publications remain pending or incomplete under library semantics. It is not automatically a distributed trace, does not replace handler logs, and does not reflect Kafka consumer offsets.

When observing the registry:

1. Use APIs supported by your running Spring Modulith version.
2. Track both count and age instead of incomplete count alone.
3. Group by listener/event type if the data source supports it.
4. Avoid querying the full publication history on every scrape.
5. Never edit internal tables directly or delete incomplete records just to make dashboards look clean.

A newly created incomplete publication lasting a few seconds can be normal. Publications lingering beyond SLO or climbing steadily should trigger policy-driven alerts.

## 12. Observing Kafka, retries, and DLTs

For Kafka, you need visibility into consumer progress and error paths:

| Area | Signals to monitor |
| --- | --- |
| Producer | Send rate, send errors, acknowledgement latency, and serialization failures. |
| Topic | Incoming rate, bytes, partition distribution, and retention. |
| Consumer group | Member count, partition assignment, rebalances, and commit progress. |
| Lag | Per-partition lag and oldest record age. |
| Retry topic | Backlog, retry attempts, and wait duration. |
| DLT | Record count, event type, exception category, and record age. |
| Security | Authentication failures, authorization denials, and ACL changes. |

Non-zero consumer lag is not automatically an incident. Look at growth trends, processing speed, and business SLAs. A sudden spike in DLT records may indicate schema incompatibility, bad data, or a dependency outage.

For RabbitMQ or other brokers, pick the corresponding metrics such as ready/unacked messages, consumer count, redeliveries, and dead-letter queue depth. Do not apply Kafka metric names to other brokers.

## 13. Business-flow-oriented dashboards

A useful dashboard should answer both technical and business questions. Example dashboard for an order confirmation flow:

| Group | Contents |
| --- | --- |
| Volume | Orders confirmed, events published, events handled. |
| Reliability | Listener success/failure rate, incomplete publications, retries, and DLTs. |
| Latency | Time from publish to listener completion; p50/p95/p99. |
| Backlog | Consumer lag, oldest event age, and retry backlog. |
| Business outcome | Successful reservations, insufficient stock, orders pending beyond SLA. |
| Dependencies | Database latency, broker availability, and downstream APIs. |

Do not show only total event counts. A single event type may have low volume yet carry huge business impact. Dashboards should support filtering by service, event type, listener, environment, and release version with controlled label values.

## 14. SLO- and behavior-based alerting

Alerts should fire when SLOs or business invariants are at risk, not merely when a single exception appears.

Example alert conditions:

- Listener failure rate exceeds threshold over a time window.
- Age of the oldest incomplete publication exceeds SLA.
- Consumer lag grows continuously or oldest record age crosses a limit.
- New records for a critical event land in the DLT.
- Retry backlog grows faster than drain capacity.
- Ratio of published events lacking a business outcome spikes abnormally.
- Traces/metrics show processing duration exceeding SLO.

Thresholds must be grounded in baselines and business requirements. Use evaluation windows, minimum sample sizes, and hysteresis to prevent flapping alerts. A good alert states the service, event type/listener, scope, impact, dashboard link, and relevant runbook.

Do not alert on every normal retry. Retries are a recovery mechanism; alert only when retry rates, age, or backlogs indicate the system is no longer recovering within acceptable bounds.

## 15. Distinguishing health checks from observability

Health checks tell whether a component is fit to serve at the moment of inspection. Observability explains why a component degraded and what happened beforehand.

For example:

- `/actuator/health/readiness` may report UP because the process and required dependencies are reachable.
- Metrics show listener failure rates climbing.
- Traces show the Inventory dependency taking 4 seconds per call.
- Logs filtered by `eventId` show a specific event retried twice.

An UP health endpoint does not prove every event was processed. Conversely, a single incomplete publication does not necessarily require marking an entire instance readiness DOWN. Combine health, logs, metrics, and traces for an accurate assessment.

## 16. Securing observability data

Observability must never leak business secrets or sensitive data:

- Never log access tokens, passwords, session cookies, or private keys.
- Never log full payloads if they contain PII or payment data.
- Mask or strip sensitive fields before logging.
- Restrict access to traces, logs, and health details.
- Set appropriate retention for logs and traces.
- Never use event payloads as metric labels.
- Control who can query events by `eventId`/tenant.
- Audit access or replay actions involving sensitive data.

Event metadata should hold essential technical identifiers, not credentials. When investigating sensitive data, use IDs to query an access-controlled data source rather than copying payloads into logs.

## 17. Testing observability

Observability should be tested as part of operational behavior. Key scenarios:

| Scenario | What to verify |
| --- | --- |
| Publisher emits event successfully | Publish log/metric exists with event type and correlation ID. |
| Publisher transaction rolls back | No false business-completion signal emitted. |
| Listener succeeds | Duration metric and success outcome recorded. |
| Listener throws exception | Failure log, failure metric, and exception propagates per policy. |
| Listener runs asynchronously | Trace/context propagates properly or creates appropriate span links. |
| Incomplete publication | Count/age metrics reflect state. |
| Consumer lag increases | Dashboard/alert surfaces per group and partition. |
| Retry or DLT | Attempt/destination/outcome and event metadata recorded. |
| Metric labels | No high-cardinality `eventId`/`orderId`/`tenantId` labels. |
| Sensitive payloads | Logs/traces contain no secrets or prohibited fields. |

You can use `SimpleMeterRegistry` to assert metrics registered in unit tests. Integration tests should verify log/trace context across async listeners or real brokers when critical. Avoid asserting exact full log strings if formatting may evolve; assert meaningful fields instead.

## 18. Runbook when observability is missing

If you discover during an incident that an event pipeline lacks sufficient signals:

1. Identify affected event types, producers, listeners/consumers, and time window.
2. Gather business keys, event IDs if available, correlation IDs, topic/partition/offset, and release version.
3. Check whether the publisher transaction committed or rolled back.
4. Query the Event Publication Registry via supported APIs if available.
5. For brokers, inspect consumer groups, lag, retry topics, and DLTs.
6. Reconcile database state, inbox/outbox tables, and business side effects.
7. Do not replay or resubmit before knowing whether side effects committed.
8. Add temporary, scoped, time-bound logs/metrics if needed to isolate the issue.
9. After recovery, add durable instrumentation and tests for the missing signals.

If `eventId` or `correlationId` was absent beforehand, use business keys and timestamps to narrow the scope while noting lower confidence. Avoid running overly broad log queries or dumping sensitive payloads to compensate for missing metadata.

## 19. Checklist for avoiding the lack-of-observability anti-pattern

- Every event has a stable identity and appropriate traceability metadata.
- Publishers distinguish publishing from transaction commit and listener completion.
- Listeners log outcomes and never swallow exceptions unintentionally.
- Logs are structured and include `eventId`, `eventType`, `listener`, and correlation ID.
- Metrics cover volume, failures, duration, backlog, retries, and DLTs.
- Metric tags have low cardinality; business IDs are never used as labels.
- Trace context propagates across async threads and brokers per instrumentation.
- The Event Publication Registry is monitored via incomplete count and age.
- Kafka/RabbitMQ dashboards track consumer progress and queue backlogs.
- Alerts tie to SLOs and business impact.
- Health checks are not treated as proof that the entire event flow completed.
- Logs, traces, and health details are protected from sensitive data exposure.
- Tests cover success, failure, rollback, async context, and metric labels.
- Runbooks include steps for investigation, recovery, and side-effect verification.

Lack of observability turns an event-driven system into a blind processing chain: publishers do not know whether listeners finished, consumers do not see backlogs building up, and operators cannot tell where an event stopped. By combining structured logs, low-cardinality metrics, distributed traces, publication states, and broker signals, development teams can trace individual events, spot SLO degradation early, and recover using evidence instead of guesswork.
