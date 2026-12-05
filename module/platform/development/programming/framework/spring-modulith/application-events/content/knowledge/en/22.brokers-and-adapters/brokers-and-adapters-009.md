# Adapter Observability

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events enable modules to communicate through business events, while brokers and adapters carry events across process or system boundaries. When an event is not sent, a listener runs slowly, or a broker experiences an incident, developers need to pinpoint whether the issue lies in the publishing module, publication registry, adapter, transport, or consumer. Adapter observability provides the data needed to track event delivery flows, detect anomalies, and investigate incidents.

An adapter may send events over Kafka, AMQP, or another messaging mechanism. Regardless of transport, observability should unify three signals: logs tell what happened, metrics show trends and magnitude, and traces show which components an event passed through. These signals must correlate with publication state and broker operational telemetry.

## 1. Observing the Entire Event Delivery Flow

An event can pass through multiple steps: the use case publishes an event, the Event Publication Registry records the publication, the adapter converts the payload to transport format, the broker receives the message, and the consumer processes it. Each step can succeed or fail independently.

~~~mermaid
flowchart LR
    A["Use case / publisher"] --> B["Application event"]
    B --> C["Publication registry"]
    C --> D["Externalization / messaging adapter"]
    D --> E["Broker"]
    E --> F["Consumer adapter"]
    F --> G["Consumer use case"]
    A -. "logs / metrics / traces" .-> H["Observability"]
    C -. "publication state" .-> H
    D -. "send result / latency" .-> H
    E -. "broker signals" .-> H
    F -. "consume result / lag" .-> H
~~~

Distinguish these status milestones:

- **Event created:** the application creates and emits an event in the business flow.
- **Publication recorded:** the registry records the publication to be handled per configuration.
- **Adapter send attempted:** the adapter begins sending the message.
- **Broker acknowledged:** the transport confirms receipt according to the guarantee level used by the adapter.
- **Publication completed:** the publication is marked completed in the registry per the application's mechanism.
- **Consumer processed:** the consumer completes its business task.

These milestones are not synonymous. For example, broker acknowledgement does not prove the consumer completed business logic. Likewise, `publication completed` reflects completion of the corresponding publication step under the integration mechanism; if you need to know the consumer processed it, observe the consumer side or use a dedicated acknowledgement event.

## 2. Establishing End-to-End Identifiers

To link logs, metrics, traces, and publication state, events need consistent metadata. Depending on the system, you can use these fields:

| Field | Role |
|---|---|
| eventId | Unique identifier of an event, preserved across retries |
| eventType | Stable event name in the contract |
| aggregateId | Related business entity |
| publicationId | Publication record identifier if provided by the registry |
| correlationId | Links events belonging to the same business workflow |
| causationId | Indicates the event or command that led to the current event |
| traceId / spanId | Links distributed traces |
| destination | Logical name of the topic, queue, or exchange |
| attempt | Current send or processing attempt, if tracked by the application |

`eventId` locates a specific message. `correlationId` locates an entire workflow—such as from order confirmation through stock reservation and notification. `traceId` and `spanId` connect steps in a tracing system.

Never generate a new `eventId` on each retry. If the initial send fails and the adapter resends the same event, `eventId` must remain unchanged so logs, deduplication, and reconciliation recognize it as the same event. Use a separate `attempt` or retry counter to distinguish attempts.

Do not blindly dump all metadata everywhere. Decide which fields belong in the payload, which belong in message headers, and which serve only telemetry. Trace context can be propagated in headers per the W3C Trace Context standard if your stack supports it. The adapter must configure context injection and extraction; do not assume the broker automatically propagates trace context end-to-end.

## 3. Structured Logging for Adapters

Adapter logs should describe key state transitions and send outcomes. Use structured logging so each log entry has queryable fields instead of concatenating everything into a plain text string.

A successful send log entry might include these fields:

~~~json
{
  "level": "INFO",
  "message": "Event sent to broker",
  "eventId": "9a8b6c30-1d75-4f1a-9a20-4f1c4b4d6a11",
  "eventType": "orders.order-confirmed",
  "destination": "orders",
  "adapter": "kafka",
  "attempt": 1,
  "durationMs": 24,
  "outcome": "success",
  "correlationId": "workflow-8271"
}
~~~

A failure record should include exception class, transport error code, and retry details if available. Do not log entire payloads by default; payloads may contain personal information, financial data, or secrets. If payload contents must be retained for investigation, use an access-controlled store with a separate retention policy.

Example using SLF4J:

~~~java
@Slf4j
@Component
class ObservedEventSender {

    private final BrokerClient brokerClient;

    ObservedEventSender(BrokerClient brokerClient) {
        this.brokerClient = brokerClient;
    }

    void send(OutboundEvent event) {
        long startedAt = System.nanoTime();

        try {
            brokerClient.send(event);

            long durationMs =
                (System.nanoTime() - startedAt) / 1_000_000;

            log.info(
                "Event sent: eventId={}, eventType={}, destination={}, durationMs={}",
                event.eventId(),
                event.eventType(),
                event.destination(),
                durationMs
            );
        } catch (RuntimeException exception) {
            log.error(
                "Event send failed: eventId={}, eventType={}, destination={}, errorType={}",
                event.eventId(),
                event.eventType(),
                event.destination(),
                exception.getClass().getSimpleName(),
                exception
            );
            throw exception;
        }
    }
}
~~~

This is an illustrative adapter example. In production code, use the message types and APIs of the deployed broker; never swallow exceptions if the publication mechanism must detect failed sends to retain incomplete state or trigger retries.

You can use MDC to attach `eventId`, `correlationId`, and `traceId` to every log within a single execution. With asynchronous processing, MDC does not always propagate automatically across executors or thread pools. Use appropriate context propagation or a `TaskDecorator`, and clear the context after processing so metadata from one event does not leak into the next.

## 4. Metrics with Micrometer

Metrics answer system-level questions: how many events the adapter sent, whether error rates are rising or falling, how latency is shifting, and whether pending publications are piling up. In Spring Boot, Micrometer integrates with Actuator and can export data to a compatible observability backend.

Key metrics include:

| Metric | Meaning |
|---|---|
| events.adapter.send.total | Total adapter sends, broken down by outcome |
| events.adapter.send.duration | Event send duration |
| events.adapter.send.failures | Count of failed sends |
| events.adapter.retry.total | Count of retries |
| events.publication.incomplete | Count of incomplete publications |
| events.publication.oldest.age | Age of the oldest incomplete publication |
| events.listener.duration | Listener processing duration |
| events.listener.failures | Count of listener failures |
| events.consumer.lag | Consumer lag behind broker data |
| events.deadletter.total | Count of messages moved to dead-letter |

Exact metric names should follow system conventions. What matters is defining units, recording points, and meaning for each metric. For example, send duration should measure from when the adapter initiates the send until the client confirmation result arrives—excluding consumer processing time if the adapter does not wait for the consumer.

### Choosing Low-Cardinality Tags

Tags group metrics by adapter, destination, or outcome. Use values from finite, stable sets:

- `adapter`: `kafka`, `amqp`, or internal adapter name.
- `destination`: configured logical name, not dynamic per-event names.
- `outcome`: `success`, `failure`, or `timeout`.
- `event.type`: event type from a controlled catalog.
- `consumer.group`: predefined consumer group.

Never use `eventId`, `aggregateId`, `customerId`, `correlationId`, `traceId`, or message payloads as metric tags. Those values are nearly unique per event, driving up cardinality and potentially causing the metrics system to exhaust memory or exceed time-series limits. Granular identifiers belong in logs and traces.

### Example Measuring Send Duration

The snippet below illustrates recording a counter and timer with Micrometer. Tags are adapter name, logical destination, and outcome:

~~~java
@Component
class AdapterMetrics {

    private final MeterRegistry registry;

    AdapterMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void recordSuccess(
            String adapter,
            String destination,
            long durationNanos) {

        Counter.builder("application.events.adapter.send")
            .tag("adapter", adapter)
            .tag("destination", destination)
            .tag("outcome", "success")
            .register(registry)
            .increment();

        Timer.builder("application.events.adapter.send.duration")
            .tag("adapter", adapter)
            .tag("destination", destination)
            .register(registry)
            .record(durationNanos, TimeUnit.NANOSECONDS);
    }

    void recordFailure(String adapter, String destination) {
        Counter.builder("application.events.adapter.send")
            .tag("adapter", adapter)
            .tag("destination", destination)
            .tag("outcome", "failure")
            .register(registry)
            .increment();
    }
}
~~~

In the illustrative code, you can cache registered `Timer` references rather than re-registering on every call; `MeterRegistry` also manages meters by name and tags. Standardize units and metric names across the application. If you need latency distributions, configure histograms or percentiles suited to your metrics backend.

Avoid counting a single failed send under multiple overlapping error types if dashboards compute ratios from those metrics. Clearly define an attempt as one actual transport call by the adapter, whereas a single event may have multiple attempts. Event eventual success rate differs from per-attempt success rate.

## 5. Distributed Tracing and Observation

Traces show which components an event passed through and how much time was spent at each step. For asynchronous events, a trace may end at the producer and continue at the consumer via trace context propagated in message headers.

Micrometer Observation provides a unified API to instrument an operation. When the application has an `ObservationRegistry` and appropriate tracing bridge, an observation can emit both metrics and spans per configuration. Example:

~~~java
void send(OutboundEvent event) {
    Observation.createNotStarted(
            "application.event.externalization",
            observationRegistry)
        .lowCardinalityKeyValue("adapter", adapterName)
        .lowCardinalityKeyValue("destination", event.destination())
        .lowCardinalityKeyValue("event.type", event.eventType())
        .highCardinalityKeyValue("event.id", event.eventId().toString())
        .observe(() -> brokerClient.send(event));
}
~~~

Low-cardinality keys can flow into metrics. Event ID is high-cardinality—better suited to traces or logs and should not be used as a metrics time-series label. Consider trace retention policies and sensitive data before attaching metadata to spans.

With asynchronous processing, the consumer trace may be a continuation or a linked span referencing the producer trace, depending on the tracing model and context propagation. Do not assume a single parent trace always exists across every event flow. If an event originates from multiple sources or is batched, span links can represent relationships more accurately.

A useful trace can show these spans:

1. Executing the use case and emitting the event.
2. Recording the publication in the registry.
3. Adapter serializing and sending the message.
4. Broker client receiving confirmation.
5. Consumer receiving and deserializing the message.
6. Listener executing business logic and committing the transaction.

Not every system can instrument internal broker internals or every registry step. When a span is missing for a segment, use `eventId`, `correlationId`, and timestamps to correlate logs across components.

## 6. Observing the Event Publication Registry

The Event Publication Registry exposes information about publications tracked in the application. For transactional listeners, publication status shows whether a listener completed or remains incomplete. This is an essential signal for detecting events stuck after a business transaction has committed.

Monitor:

- Incomplete publication counts by listener or event type.
- Age of the oldest incomplete publication.
- Elapsed time from publication creation to completion.
- Resubmit or retry counts executed by the application.
- Outstanding publications remaining after application restarts.
- Last error or failure category if stored by the application.

Not every adapter exposes the same state model. Identify which publications the registry manages, when they are marked completed, and which conditions leave them incomplete. If your Spring Modulith version provides an Actuator endpoint or integration for publications, enable the endpoint under appropriate security settings to support operational inspection. Exact endpoint names and returned fields depend on version; do not rely on an endpoint without verifying it in your application.

You can use the incomplete publications management API to query or resubmit per application policy. However, a retry is an operational action, not a metric. Every resubmit should be audited to record who or what job triggered it, when, which event, and the outcome.

An incomplete publication does not necessarily mean the broker rejected the message. It can reflect a listener failure, an adapter send failure, a serialization error, or a process crash mid-flight. Combine registry state with logs, traces, and transport metrics to determine the root cause.

## 7. Observing Brokers and Consumers

The adapter is only one part of the messaging flow. To avoid misdiagnosis, also monitor the broker and consumers.

At the broker, useful signals typically include:

- Count of published messages and rejected messages.
- Throughput per topic, queue, or exchange.
- Active connections, channels, and consumers.
- Queue depth or partition offsets.
- Consumer lag and catch-up rate.
- Redelivery, retry, or dead-letter counts.
- Broker request handling latency and replication health, if applicable.

At the consumer, monitor deserialization duration, listener duration, success/failure message counts, skipped duplicates, and elapsed time from `occurredAt` or `publishedAt` to processing completion.

Metrics must be interpreted according to broker semantics. Queue depth in a queue broker is not equivalent to consumer lag in a log-based broker. A broker-acknowledged publish also does not mean the consumer has processed the message. Dashboards should separate producer, broker, and consumer views to clearly spot bottlenecks.

## 8. Health Checks, Readiness, and Alerting

Health checks indicate whether an application can serve traffic, but a single `UP` status does not prove the event pipeline is healthy. An application can serve HTTP requests normally while the publication backlog climbs rapidly or the broker loses connectivity.

Distinguish:

- **Liveness:** the process is running and not in a state requiring restart.
- **Readiness:** the application meets criteria to receive traffic per deployment policy.
- **Dependency health:** connection status of brokers or adapters.
- **Pipeline health:** backlog, incomplete publication age, consumer lag, and error rates.

Do not fail liveness merely because a broker is temporarily disrupted; doing so can trigger mass restarts and increase pressure when the broker recovers. Readiness can reflect the dependency if the application genuinely cannot serve business requests when the broker is unavailable. Base the decision on use-case requirements and durable publication storage.

Alerts should be based on trends and SLOs rather than single isolated errors:

| Alert | Suggested signal | Investigation action |
|---|---|---|
| Rising adapter send failures | Attempt failure rate exceeds threshold over a window | Check connectivity, auth, serializer, and broker response |
| Growing publication backlog | Incomplete count rises steadily | Group by listener, inspect errors and retries |
| Aging publication | Oldest publication age exceeds processing deadline | Find the first stuck event and related deployments |
| Increasing consumer lag | Lag rises despite steady producer throughput | Check consumer capacity, listener errors, and partitions |
| Rising dead-letters | Messages routed to DLQ increase | Analyze schemas, poison messages, and dependencies |
| Rising latency | p95/p99 send or processing duration climbs | Separate serialization, network, broker, and listener times |

Concrete thresholds depend on traffic volume, business requirements, and SLOs. For example, a payment confirmation flow may require tighter alerting than an email notification flow. Every alert should have an owner, dashboard, and remediation guide to avoid unactionable alert noise.

## 9. Adapter Operations Dashboard

A dashboard should let operators quickly answer four questions: was the event created, did the adapter send it, did the broker receive it, and did the consumer process it?

You can organize the dashboard into panels:

**Pipeline overview:** event throughput, success rate, incomplete publications, queue depth or consumer lag, and end-to-end latency.

**Adapter:** send attempts, success/failure, timeouts, serialization errors, retry counts, p50/p95/p99 send duration, and connection state.

**Publication registry:** incomplete counts by listener, oldest publication age, completed publications over time, and resubmit counts.

**Consumer:** receive throughput, deserialization failures, listener duration, duplicate counts, retries, and dead-letters.

**Incident breakdown:** event type, destination, adapter, exception class, correlation ID, and trace links. Filters must be constrained to avoid expensive dashboard queries or exposing sensitive payloads.

Link error-rate charts directly to corresponding logs and traces. Metrics show the error rate climbing; logs show which events failed; traces show which step consumed the time. The three signals complement one another.

## 10. Runbook When an Adapter Fails

When an event fails to be delivered, investigate sequentially from publisher to consumer. The goal is to locate the last completed step and the first failing step.

1. Search for the event by `eventId` or `correlationId` in logs and traces.
2. Verify whether the business transaction committed and whether the registry recorded the publication.
3. Check whether the adapter initiated the send; look for serialization, timeout, authentication, or routing errors.
4. Check whether the broker received the message and returned an acknowledgement.
5. Inspect queue depth, partition offsets, consumer lag, and consumer health.
6. Verify whether the consumer can deserialize the payload and whether the listener commits business state.
7. Determine whether the error is transient or a persistent data error before retrying or moving to dead-letter.

Common scenarios:

- **No adapter logs:** the event may not have been published, the publication has not reached the adapter, or instrumentation does not cover that code path.
- **Send attempt logged but no acknowledgement:** check network, timeouts, broker availability, and client configuration.
- **Acknowledgement logged but consumer lag rising:** check subscriptions, consumer groups, capacity, and processing errors.
- **Persistent incomplete publications:** inspect the corresponding listener/adapter, latest exception, and resubmit state.
- **Serialization failure:** check event type, custom serializers, Java Time module, circular references, and schema compatibility.
- **Duplicate delivery:** check retry semantics and consumer idempotency keys.
- **Rising dead-letters:** group errors by event type and schema version, then decide whether to fix data, fix the contract, or perform controlled replay.

Never delete publications or failed messages simply to lower dashboard numbers. Before replaying, confirm side effects are idempotent, the event is still valid, and consumers are ready. Every manual action should record the operator, reason, event scope, and outcome.

## 11. Telemetry Security and Quality

Observability is also a data pipeline. Logs, metric labels, trace attributes, and dashboards can leak information if sensitive payloads or identifiers are placed into them.

Apply these principles:

- Do not log full event payloads by default.
- Do not put tokens, credentials, payment details, or personal data into spans.
- Use logical destinations rather than broker addresses containing sensitive infrastructure details.
- Do not use `customerId`, `email`, `aggregateId`, or `eventId` as metric tags.
- Restrict access to logs, traces, dashboards, and publication admin endpoints.
- Set retention according to operational needs and data policies.
- Sanitize or mask data whenever diagnostic payload logging is required.
- Audit actions for resubmitting, replaying, or purging publications.

Do not leave system-wide log levels at `DEBUG` for long periods to investigate one adapter. If verbose logs are needed, scope them to specific loggers or time windows and revert configuration once the incident ends.

## 12. Testing Observability

An adapter can send messages accurately while emitting useless telemetry; conversely, metrics can record success even though the broker never received the message. Therefore, observability tests must verify that signals reflect real business milestones.

Scenarios to test:

1. **Send success:** success counter increments, timer records send duration, and logs contain `eventId`.
2. **Send failure:** failure counter increments, exception is logged, and error propagates to the publication mechanism.
3. **Retry:** each attempt is counted accurately; `eventId` stays constant and attempt number increments per policy.
4. **Publication incomplete:** registry reflects incomplete publication when listener or adapter fails.
5. **Publication completion:** completion state is recorded only when actual completion criteria are satisfied.
6. **Trace propagation:** trace context propagates via message headers and consumers link to the producer trace.
7. **Async context:** MDC or tracing context is neither lost nor leaked to other events when running on a thread pool.
8. **Cardinality:** metrics do not create new tag values for `eventId`, `aggregateId`, or `customerId`.
9. **Sensitive data:** logs and traces contain no policy-violating payloads or credentials.
10. **Alert behavior:** alerts fire when backlog or latency breaches thresholds and resolve once the pipeline recovers.

Tests can use `MeterRegistry` test utilities, `ObservationRegistry` test utilities, or stack-appropriate log appenders. With real brokers or integration containers, also verify acknowledgements, redeliveries, and consumer lag according to real transport semantics. Do not merely mock the send method and conclude the entire pipeline is adequately observed.

## 13. Implementation Roadmap

When adding observability to an adapter, proceed in order:

1. Map event milestones from publisher to consumer and align on the meaning of each state.
2. Standardize `eventId`, `eventType`, `correlationId`, trace context, and logical destinations.
3. Add structured logs at send, acknowledge, retry, and failure points.
4. Measure counters, timers, and backlog using Micrometer with low-cardinality tags.
5. Instrument the adapter with `Observation` or an appropriate tracing API.
6. Connect metrics with publication registry, broker, and consumer states.
7. Build dashboards, SLOs, and alerts with owners and runbooks.
8. Test success, failure, retry, async context, trace propagation, and sensitive data handling.
9. Review telemetry costs, retention, and access controls before broad rollout.

Adapter observability delivers value when operators can connect a specific event to its publication state, broker send attempt, and consumer outcome. Structured logs provide details, metrics show trends, traces map the path, and broker/consumer signals expose bottlenecks. When signals share consistent identifiers, clear semantics, and controlled cardinality, application event systems can be operated and recovered with much higher reliability.
