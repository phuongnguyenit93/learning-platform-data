# Observability and Operations

An application event flow is reliable only when the engineering team knows where events are, how long listeners take, which errors repeat, and what to do when publications get stuck. Scattered logs or merely checking that the application process is alive are not enough to operate an asynchronous system. You need metrics, logs, traces, publication status, backlog visibility, and incident-response procedures working together.

This hands-on exercise builds observability and operations for a Spring Modulith flow: the Orders module emits `OrderPlaced`, and the Inventory module consumes it to reserve stock and then publishes `InventoryReserved` or `InventoryRejected`. We will define SLIs/SLOs, add instrumentation with Micrometer, monitor the Event Publication Registry, design dashboards and alerts, create runbooks, and drill common failure modes.

## 1. Project Goals

Upon completion, the system should answer the following questions without manually reading through raw logs:

- How many events were emitted and how many listeners succeeded?
- Which listeners are slow or experiencing rising error rates?
- Which publications remain incomplete and how long have they been waiting?
- Are events being retried or redelivered repeatedly?
- If a broker is present, what are the consumer lag and dead-letter queue states?
- Which steps has a specific order passed through?
- When an alert fires, what is the safe recovery procedure?

Operational scope covers both internal flows inside the modular monolith and externalization when the application sends events to a broker. Not every application needs Kafka or RabbitMQ; enable broker dashboards only when the actual topology includes a broker.

## 2. Flow Model to Observe

The example uses two modules:

- `orders`: creates orders, saves state `PENDING_INVENTORY`, and publishes `OrderPlaced`.
- `inventory`: receives the event, checks stock, records a reservation, and emits the outcome event.

```mermaid
flowchart LR
    A[Orders transaction] --> B[OrderPlaced]
    B --> C[Event Publication Registry]
    C --> D[Inventory listener]
    D --> E[Inventory transaction]
    E --> F[InventoryReserved / InventoryRejected]
    F --> G[Orders result listener]
    G --> H[Order state updated]
```

If events are externalized, add the adapter/outbox and broker at the proper boundary. Distinguish internal publication status from broker delivery status and consumer processing status. A broker confirmation does not mean business listeners have completed.

## 3. Defining SLIs and SLOs Before Building Dashboards

An SLI is an indicator reflecting service quality; an SLO is the target for that SLI over a time window. Choose indicators based on what users or business processes experience.

| SLI | How It Is Measured | Meaning |
|---|---|---|
| Event processing success rate | Successful executions / total valid executions | Are listeners finishing their work? |
| Event processing latency | Time from receiving the event to listener completion | Are consumers processing fast enough? |
| End-to-end business latency | From `occurredAt` until the order leaves its pending state | Is the business workflow slowing down? |
| Oldest incomplete publication | Age of the oldest incomplete publication | Is work stuck? |
| Retry rate | Retries / total executions | Is a dependency unstable? |
| Backlog size/age | Pending publications or outbox deliveries and their age | Is the system keeping up with emission rate? |
| Duplicate rate | Events recognized as duplicates | Are abnormal redeliveries or retries happening? |

Example initial SLOs for an internal system:

- 99% of `OrderPlaced` events are processed by Inventory within 5 seconds.
- 99.9% of valid events succeed or reach an observable error state within 10 minutes.
- No incomplete publication exists longer than 15 minutes without alerting.

These are illustrative starting values. Pick thresholds based on business SLAs, traffic, actual processing times, and recovery capability. Never choose an SLO just because a number looks nice on a dashboard.

## 4. Distinguishing Latency Components

To locate bottlenecks accurately, do not lump all latency into a single number:

| Duration | Start/End Points | Where It Helps Investigate |
|---|---|---|
| Publish latency | Start of publish until publisher finishes per API | Publisher/adapter |
| Publication wait | Publication recorded until listener begins | Event infrastructure/executor |
| Listener duration | Listener starts until processing finishes | Listener/application service |
| Broker delivery latency | Producer send until consumer receipt | Broker/transport |
| End-to-end latency | Event occurs until target business state commits | Correlation/traces and database |

With `AFTER_COMMIT` or `@ApplicationModuleListener` listeners, publish time and listener execution time can differ. Use timestamps with clear semantics, synchronize clocks across processes, and prefer trace/span durations for segments within the same trace.

## 5. Designing Event Metadata for Tracing

Event contracts should include stable identifiers to link processing steps:

```java
public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    String correlationId,
    String causationId,
    Instant occurredAt,
    List<OrderLineData> lines
) {}
```

Meanings:

- `eventId`: identifies an event; preserved across retries and replays.
- `orderId`: business key to inspect order state.
- `correlationId`: links multiple events within the same business flow.
- `causationId`: the event or command that directly caused the current event, if any.
- `occurredAt`: when the business fact occurred, not when the consumer received it.

If an event contract is already published, do not add fields casually while ignoring schema compatibility. Carry correlation metadata in an envelope/headers if you prefer not to alter the business payload. Event IDs and order IDs have high cardinality; use them in logs/traces, never as metric labels.

## 6. Structured Logging

Structured logs let you search by event ID, module, listener, outcome, and correlation ID. Avoid unstructured sentences lacking consistent fields or logging entire payloads at every step.

Example with SLF4J:

```java
@Component
class InventoryEventListener {

    private static final Logger log = LoggerFactory.getLogger(
        InventoryEventListener.class
    );

    private final InventoryReservationService reservations;

    InventoryEventListener(InventoryReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        try (var eventId = MDC.putCloseable("eventId", event.eventId().toString());
             var orderId = MDC.putCloseable("orderId", event.orderId().toString());
             var correlationId = MDC.putCloseable("correlationId", event.correlationId())) {
            log.info("Handling OrderPlaced");
            reservations.reserve(event);
            log.info("OrderPlaced handled successfully");
        } catch (RuntimeException exception) {
            log.error("OrderPlaced handling failed", exception);
            throw exception;
        }
    }
}
```

The example uses SLF4J's `MDC.putCloseable` to restore MDC automatically afterward. Handle nullable metadata appropriately and adapt to your SLF4J version. For asynchronous listeners, do not assume MDC or `ThreadLocal` automatically propagates from the publisher thread to the executor thread; use an appropriate context-propagation mechanism or carry correlation metadata on the event/envelope.

Logs should capture key milestones: event received, use case started, completed, retried, or transitioned to an error state. Never log access tokens, payment details, full addresses, or payloads containing personal data without a clear need and policy.

## 7. Using Micrometer Observation for Listeners

Micrometer Observation provides a single instrumentation point that produces metrics and, when a tracing bridge is present, spans. Wrap the event-handling use case with an observation to measure duration and record errors:

```java
@Component
class InventoryEventListener {

    private final InventoryReservationService reservations;
    private final ObservationRegistry observationRegistry;

    InventoryEventListener(
        InventoryReservationService reservations,
        ObservationRegistry observationRegistry
    ) {
        this.reservations = reservations;
        this.observationRegistry = observationRegistry;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        Observation.createNotStarted("app.event.process", observationRegistry)
            .lowCardinalityKeyValue("event.type", "OrderPlaced")
            .lowCardinalityKeyValue("listener", "inventory")
            .highCardinalityKeyValue("event.id", event.eventId().toString())
            .highCardinalityKeyValue("order.id", event.orderId().toString())
            .observe(() -> reservations.reserve(event));
    }
}
```

Observation names and low-cardinality values should remain stable. `event.id` and `order.id` should only serve as high-cardinality context for traces/logs; never turn them into metric tags. When `reserve` throws an exception, the observation records the error and the exception continues propagating so infrastructure handles it per policy.

If the application already uses Spring Boot/Micrometer Observation or Spring Modulith's instrumentation, avoid creating duplicate spans for the same execution segment. Pick clear boundaries: framework spans for dispatch and a dedicated observation for the business use case if distinguishing the two durations is needed.

## 8. Creating Metrics with Micrometer

Metrics should answer operational questions using low-cardinality tag sets. Example using `MeterRegistry`:

```java
@Component
class EventProcessingMetrics {

    private final MeterRegistry registry;

    EventProcessingMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void recordSuccess(String eventType, String listener) {
        Counter.builder("app.events.processed")
            .tag("event_type", eventType)
            .tag("listener", listener)
            .tag("outcome", "success")
            .register(registry)
            .increment();
    }

    void recordFailure(String eventType, String listener, String errorType) {
        Counter.builder("app.events.processed")
            .tag("event_type", eventType)
            .tag("listener", listener)
            .tag("outcome", "failure")
            .tag("error_type", errorType)
            .register(registry)
            .increment();
    }
}
```

Use `error_type` only for standardized exception categories, never exception messages or stack traces. Never add `eventId`, `orderId`, emails, arbitrary tenant IDs, or full URLs to metric labels because time series can grow unbounded.

In a real application, wrap metric recording in an interceptor/decorator or helper so listeners do not manage multiple instrumentation branches themselves. Ensure each execution increments exactly one outcome. If an Observation handler already emits metrics, avoid double-counting with custom counters of the same meaning.

## 9. Minimal Metric Set

An operational metric set can include:

| Metric | Suggested Type | Bounded Tags |
|---|---|---|
| `app.events.received` | Counter | event type, listener |
| `app.events.processed` | Counter | event type, listener, outcome |
| `app.events.processing` | Timer | event type, listener |
| `app.events.retry` | Counter | event type, listener, retry reason |
| `app.events.duplicate` | Counter | event type, consumer |
| `app.events.incomplete` | Gauge | listener or destination |
| `app.events.oldest.incomplete.seconds` | Gauge | listener or destination |
| `app.outbox.pending` | Gauge | destination |
| `app.outbox.publish` | Timer | destination, outcome |
| `app.outbox.failed` | Counter | destination, error category |

These metric names are application-chosen conventions, not metrics guaranteed out of the box by Spring Modulith. Use consistent prefixes and include units. Use `Timer` for durations, `Gauge` for current counts, and `Counter` for cumulative totals.

## 10. Measuring Incomplete Publications

Spring Modulith's Event Publication Registry tracks publications to managed listeners. With a suitable persistence implementation, incomplete publications can be queried or resubmitted using the APIs supported by your application version.

Operations teams need to know:

- How many publications are incomplete per listener?
- How long has the oldest publication been waiting?
- What category is the most recent error?
- Which listeners have high failure rates?
- Do publications resume processing after dependencies recover?

Never query or mutate internal registry tables directly to build dashboards or mark publications complete. Use the public APIs/abstractions provided by your Spring Modulith version and persistence implementation. If you need metrics for incomplete publications, build an operational adapter reading through the appropriate abstraction or update metrics from application-owned dispatch/recovery paths.

Distinguish `incomplete` from `failed permanently`. A publication may be waiting for a listener, undergoing retry, or requiring intervention. Dashboards must display state clearly enough so operators do not accidentally resubmit an event that is still running.

## 11. Monitoring Outbox and Broker When Externalizing

If the application uses a transactional outbox, measure delivery states separately:

- Row counts for `PENDING`, `IN_FLIGHT`, `RETRY`, `PUBLISHED`, and `FAILED`.
- Age of the oldest pending outbox row.
- Attempt count and next retry time.
- Expired leases or failed worker claims.
- Publish latency and confirm latency per destination.

For Kafka, add consumer lag by group/topic/partition, producer errors, request latency, and rejected record counts. For RabbitMQ, add queue depth, unacked messages, redeliveries, publish confirms, returned messages, and DLQ depth.

Do not merge internal registry backlog, outbox pending rows, and broker consumer lag into one combined metric. They represent distinct pipeline stages; one stage can be healthy while the next stage is congested.

## 12. Distributed Tracing and Correlation

Traces link publishers, listeners, and downstream calls. For a multi-module flow inside one process, you can create spans for event dispatch and business processing. When externalizing across a broker, trace context can propagate via message headers if instrumentation and adapters support it.

A trace can represent:

```mermaid
flowchart TD
    A[HTTP place order] --> B[Orders transaction]
    B --> C[Publish OrderPlaced]
    C --> D[Inventory listener]
    D --> E[Reserve inventory]
    E --> F[Database commit]
    F --> G[Publish InventoryReserved]
    G --> H[Orders result listener]
```

Each span should have a stable operation name and low-cardinality attributes such as module, event type, listener, and outcome. Event ID, order ID, and correlation ID are high-cardinality identifiers; attach them to spans/logs only when permitted by the tracing system and security policy.

Across a broker, traces may split into a new trace if context propagation is not configured. In that case, preserve correlation ID and causation ID in the envelope to connect events via logs or trace links. Never manually copy an entire `ThreadLocal` across threads.

## 13. Health Checks Do Not Replace Event Health

An application returning HTTP 200 or `UP` on a health endpoint does not prove the event pipeline is healthy. The broker can be unavailable, listeners can be failing continuously, or the publication backlog can grow while the web server keeps serving requests.

Distinguish:

- **Liveness:** the process is alive and not deadlocked.
- **Readiness:** the application is ready to accept traffic based on required dependencies.
- **Event pipeline health:** publications, listeners, outbox, and broker are meeting operational targets.

Do not wire transient broker errors into liveness probes, or the orchestrator will restart pods in a crash loop. Readiness may reflect mandatory dependencies for use cases requiring synchronous publishing; with an outbox, the application can still accept requests and persist intent in the database while the broker is temporarily unavailable. Decide based on architecture and backlog tolerance.

## 14. Configuring Actuator and Exporting Metrics

Spring Boot Actuator can expose health, metrics, and scrape endpoints for monitoring systems. Example configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  metrics:
    tags:
      application: spring-modulith-application-events
```

The `prometheus` endpoint requires the corresponding registry/exporter dependency. Expose only needed endpoints and protect them with network policies and authentication. Never expose metrics or environment/configuration endpoints to the public Internet.

If using OpenTelemetry or another tracing backend, configure exporters, sampling, resource attributes, and propagation per platform standards. Do not enable 100% sampling in high-traffic production without evaluating cost and sensitive-data exposure.

## 15. Designing Operational Dashboards

Organize dashboards around the questions operators ask:

### Event Pipeline Overview

- Event throughput by event type.
- Success/failure rate by listener.
- p50/p95/p99 processing latency.
- Incomplete publication count and oldest age.
- Retry/duplicate counts.

### By Module/Listener

- Which listener is slowest?
- Which listener has a high failure rate?
- How many publications are pending per listener?
- Did processing duration change after a deployment?

### By Broker/Destination

- Outbox pending/failed by destination.
- Broker publish latency and error rate.
- Consumer lag or queue depth.
- DLQ size and redelivery rate.

### By Business View

- Number of orders still in `PENDING_INVENTORY`.
- Age of the oldest pending order.
- Rate of orders with inventory reserved vs. rejected.
- End-to-end latency from order creation to inventory result.

Technical dashboards and business dashboards complement one another. A listener can have low latency while still producing wrong business state; conversely, rising broker lag does not necessarily impact users if consumers have sufficient buffer and SLOs remain intact.

## 16. Alerting on Symptoms and Impact

Alerts should trigger concrete action, not merely report a slight bump in a metric.

| Alert | Illustrative Condition | First Action |
|---|---|---|
| Old incomplete publication | Publication age exceeds SLO | Identify the listener and latest error |
| Listener failure spike | Failure ratio exceeds threshold over a sustained window | Check deployments, dependencies, and exception categories |
| Backlog growing | Pending count/age grows continuously | Compare ingress rate with processing throughput |
| Outbox stuck | Pending delivery or expired lease lasts too long | Check dispatcher, DB locks, and broker connectivity |
| Consumer lag high | Lag exceeds threshold and keeps rising | Check consumer capacity, rebalances, and slow processing |
| DLQ messages | DLQ receives new messages or grows rapidly | Classify errors, preserve payloads, and start investigation |
| Business process stuck | Orders remain in a pending state past threshold | Inspect traces/event IDs and check publications/consumers |

Use time windows, severity levels, and sustained-condition thresholds to avoid alert noise. For example, a single transient error that retries successfully may only need a metric; prolonged errors pushing backlog past SLO should page on-call.

## 17. Runbook for Listener Failures

When an alert reports that the `inventory` listener is failing, follow these steps:

1. Identify the event type, listener, start time, and recent deployments.
2. Inspect failure rate, duration, retry count, and oldest incomplete publication.
3. Grab a sample `eventId` from logs/traces and check the corresponding order state.
4. Classify the error: invalid data, domain error, database issue, external dependency, or timeout.
5. Check whether the listener is swallowing exceptions or falsely marking publications complete.
6. Verify the dependency has recovered and enough capacity exists to drain the backlog.
7. Invoke the supported retry/resubmission mechanism once processing state is understood.
8. Monitor duplicates, business state, and backlog after recovery.
9. Document root cause, affected event IDs, and actions taken.

Never bulk-resubmit immediately upon seeing incomplete publications. First verify the consumer is idempotent and the event is safe to reprocess. If the listener executed an external side effect outside the database before failing, reconcile with the target system.

## 18. Runbook for Outbox or Broker Congestion

If the application uses an outbox or broker:

1. Check the oldest pending outbox row and delivery counts per destination.
2. Confirm the dispatcher is running, leases have not expired, and DB queries are not blocked by locks.
3. Check broker connectivity, authentication, publish confirms, and quotas.
4. Compare event ingress rate against publish/consume throughput.
5. Restore the broker or dispatcher per infrastructure procedures.
6. Adjust concurrency/batch size only if the database and broker have headroom.
7. Watch backlog drain rate, consumer lag, and DLQ.
8. Reconcile event IDs across the impacted time window.

Never delete outbox rows just to make dashboards look clean. Never raise worker concurrency unboundedly while a broker is overloaded; doing so amplifies errors and retries.

## 19. Retries, DLQ, and Recovery

Retries should be bounded with exponential backoff and jitter. Distinguish transient errors from permanent errors:

- Network timeouts or broker unavailability: retryable.
- Invalid authentication/ACL: alert and avoid tight retries.
- Unparseable/undeserializable payload: quarantine or DLQ for investigation.
- Business invariant violations: handle as domain outcomes or classified exceptions, never infinite retries.

A DLQ holds messages that cannot be processed automatically for operator investigation. When replaying, record who performed it, why, the event scope, timestamp, and outcome. Preserve event IDs so consumers deduplicate. If a payload must be corrected, use a versioned/audited repair workflow rather than silently mutating messages.

For the Event Publication Registry, use the recovery/resubmission APIs supported by your Spring Modulith version. Never update internal tables directly to mark publications complete or erase errors.

## 20. Capacity Planning and Measuring Throughput

A system may perform fine under normal load yet build backlog when events arrive faster than listeners process them. Measure at least:

- Ingress rate: events emitted per second.
- Processing rate: event listeners completed per second.
- Average and p95 processing duration.
- Concurrency and queue/executor utilization.
- Database connection pool usage and transaction duration.
- Retry amplification: executions per event ID.
- Broker lag/queue depth if applicable.

If ingress rate exceeds processing rate over a sustained period, backlog grows. Increasing thread pool sizes helps only when concurrency is the bottleneck and downstream capacity remains available. If the database or partner API is already saturated, raising concurrency can make matters worse.

Rough estimation example: 400 events/second with an average 25 ms CPU per listener requires roughly 10 cores of pure CPU before accounting for I/O, GC, serialization, and lock contention. Run load tests in a production-like environment to validate; never substitute back-of-the-envelope math for benchmarks.

## 21. Load Testing and Backpressure Verification

Design load tests across stages:

1. **Baseline:** normal traffic and average payload sizes.
2. **Peak:** expected peak load over a defined window.
3. **Burst:** sudden spike to observe queues and backlog.
4. **Slow consumer:** intentionally slow down listeners to verify backpressure.
5. **Dependency degraded:** introduce latency or failures in the database or external service.
6. **Recovery:** restore the dependency and measure backlog drain rate.

Monitor p95/p99 latency, error rate, backlog age, CPU, memory, GC, database pools, and broker lag. Do not measure only total events sent; verify final business state and absence of duplicates.

Backpressure can come from bounded executor queues, broker consumer pauses, rate limiting, or throttling producers. Choose the mechanism suited to your architecture. An unbounded in-memory queue can turn a burst into an `OutOfMemoryError` instead of an observable backlog.

## 22. Failure Drills

Run controlled failure drills to validate runbooks and recovery mechanisms:

| Drill | How to Induce | What to Observe |
|---|---|---|
| Listener exception | Have the use case throw an intentional error in test/staging | Incomplete publication, retry/error logs, and alerts |
| Slow listener | Inject bounded latency in a test environment | Duration, backlog age, and executor utilization |
| Database unavailable | Make the test datasource unreachable | Transaction rollbacks, connection errors, and recovery |
| Broker unavailable | Stop the test broker or block connectivity in staging | Outbox pending, retries, and publish recovery |
| Duplicate delivery | Resend the same event ID | Inbox prevents duplicate business effects |
| Process restart | Stop the application while publications/outbox remain pending | Work recovers after restart |
| Poison message | Send an invalid payload | Quarantine/DLQ and alerts |

Never run destructive failure drills in production without an approved procedure. Start in integration tests or staging, bound the blast radius, and document findings.

## 23. Verifying Metric Correctness

Wrong metrics are more dangerous than missing metrics because they create false confidence. Verify:

- Success counters increment only after the use case completes per chosen semantics.
- Failure counters increment when exceptions actually propagate.
- Duplicates are counted separately, not lumped into business failures.
- Retry attempts are not counted as brand-new business events.
- Timers measure the intended listener/use case without unrelated wait time.
- Backlog gauges reflect current state and do not retain stale values after restarts.
- Tag values come from bounded sets and never contain individual IDs.

If an event runs three times due to retries before succeeding, distinguish attempt counts from completed event ID counts. Those two numbers answer different questions.

## 24. Telemetry Security and Retention

Logs, traces, and DLQs can contain business data. Establish policies for:

- Which fields may be logged and which must be masked.
- Who has permission to search traces/logs containing order IDs or customer IDs.
- Retention periods for logs, traces, and DLQs.
- Deletion or redaction procedures for valid compliance requests.
- Ensuring secrets never appear in exception messages, headers, or metric tags.
- Restricting Actuator/Prometheus endpoints to internal networks.

Correlation IDs should be opaque identifiers without embedded emails, phone numbers, or personal details. Never attach full event payloads as trace attributes.

## 25. Testing Instrumentation

Instrumentation needs tests too, so metrics stay accurate without altering listener behavior:

- A successful listener increments the success counter exactly once.
- A failing listener increments the failure counter and still propagates the exception.
- Timers record duration even when the method throws an exception.
- Duplicates are counted separately by outcome.
- Event IDs do not appear in meter tags.
- MDC is cleared after execution so context does not leak to the next message.
- Observations finish whether the method succeeds or fails.

Use `SimpleMeterRegistry` for metric unit tests and real-configuration integration tests to verify exporters and Observation handlers. Not every instrumentation test needs a broker; use a broker container only when verifying end-to-end context propagation across transport.

## 26. Step-by-Step Implementation Plan

A practical implementation plan can follow these steps:

1. Pick a key event such as `OrderPlaced` and define the business outcome to track.
2. Standardize event ID, correlation ID, `occurredAt`, and naming conventions.
3. Add structured logs at the publisher, listener, and business outcome points.
4. Add Observations/Timers and counters with low-cardinality tags.
5. Define how to read incomplete publications through supported APIs.
6. If using an outbox/broker, add backlog, publish latency, consumer lag, and DLQ metrics.
7. Build overview, per-listener, and business dashboards.
8. Configure alerts based on SLOs and oldest pending age.
9. Write runbooks for listener failures, broker outages, and backlog growth.
10. Drill duplicates, restarts, slow consumers, and dependency outages in test/staging.
11. Measure baseline, peak, burst, and recovery throughput.
12. Review log/trace retention, access control, and sensitive data handling.

## 27. Operational Checklist

- [ ] Events include event ID, correlation/causation metadata, and clear timestamps.
- [ ] Structured logs include event type, listener, outcome, and trace identifiers.
- [ ] Listener duration, successes, failures, retries, and duplicates are measured.
- [ ] Metric tags have low cardinality; individual IDs live only in logs/traces.
- [ ] Incomplete publications and oldest age are observed via supported abstractions.
- [ ] Outbox/broker metrics are separated from registry metrics when externalizing.
- [ ] Dashboards show both technical health and business process state.
- [ ] Alerts align with SLOs and link to concrete actions/runbooks.
- [ ] Retries are bounded; DLQ/quarantine has an audited replay process.
- [ ] Health checks do not cause restart loops during transient dependency errors.
- [ ] Capacity tests measure ingress, processing, backlog, and recovery rates.
- [ ] Failure drills verify restarts, duplicates, slow listeners, and dependency outages.
- [ ] Telemetry never exposes secrets or sensitive personal data.
- [ ] Owners are assigned to monitor and respond to alerts.

Observing and operating application events requires tracking the entire journey from event creation to target business state commit. In Spring Modulith, combining the Event Publication Registry, listener instrumentation, structured logs, Micrometer metrics, and tracing surfaces stuck publications, slow listeners, and recurring errors. When an outbox or broker is present, measure delivery and consumer lag separately; then use dashboards, alerts, runbooks, load tests, and failure drills to ensure the system can safely detect, recover from, and explain incidents.
