# Correlation Tracking

A saga typically spans multiple modules and multiple asynchronous processing steps. For example, after an order is created, the system must reserve stock, authorize payment, create a shipment, and send notifications. Each step may emit new events, run in a different transaction, or be processed by a different instance. When a step fails, the development team needs to trace the entire flow to see where the event originated, what state the process manager is in, and which side effects already occurred.

Correlation tracking is the practice of linking related messages and operations with a stable identifier. In Spring Modulith, application events are the medium for modules to exchange business changes; a process manager uses those events to coordinate progress. Correlation metadata stitches together the steps of the same workflow, while durable saga state enables resumption after restarts.

## 1. Why a Saga Needs Correlation

An HTTP request may finish before the saga completes. Afterward, events like `PaymentAuthorized`, `InventoryReserved`, or `ShipmentCreated` are emitted at different times. If operators search logs only by the initial request ID, they may miss asynchronous steps occurring after the request returned.

A correlation ID creates an unbroken thread across the workflow. When every event, log entry, and process manager record carries the same correlation ID, operators can query all activity belonging to one business workflow, even when processed by multiple modules or instances.

Example order flow:

```mermaid
flowchart TD
    A[OrderPlaced] --> B[Process manager starts Saga]
    B --> C[InventoryReservationRequested]
    C --> D[InventoryReserved]
    D --> E[PaymentAuthorizationRequested]
    E --> F[PaymentAuthorized]
    F --> G[ShipmentRequested]
    G --> H[ShipmentCreated]
    H --> I[Saga completed]
```

Messages in the flow may be written across multiple transactions and services. The correlation ID groups them into one business workflow, while each event still retains its own identifier for deduplication and causality tracking.

## 2. Distinguishing Identifier Types

Do not use one ID for every purpose. A saga usually needs multiple identifiers with distinct roles:

| Identifier | Scope and purpose | Preserved across steps? |
| --- | --- | --- |
| `eventId` | Unique identifier of a specific event; used for duplicate detection and auditing. | No. Each new event gets a new ID; retries of the same event keep the ID. |
| `correlationId` | Groups events and operations belonging to the same business flow or overall request. | Yes. Preserved across the entire tracked workflow. |
| `causationId` | Indicates which event or command directly caused the current event. | No. Each new event references its direct cause. |
| `sagaId` | Identifies a specific process manager/saga instance. | Yes. Preserved for that instance's lifecycle. |
| `aggregateId` | Identifies the aggregate owning business state, e.g., `orderId`. | Yes across events belonging to that aggregate. |
| `traceId` | Identifies a distributed trace connecting related spans. | Usually propagated via trace context; may change when a new trace starts or execution splits. |
| `requestId` | Identifies a request at the HTTP or API boundary. | Typically meaningful only within the request; can be stored as initial metadata. |

For example, a checkout request might generate `correlationId=checkout-123`. The process manager creates `sagaId=saga-789`. The `OrderPlaced` event has `eventId=evt-001`; the `PaymentAuthorizationRequested` command emitted by the process manager has `eventId=evt-002` and `causationId=evt-001`. When the payment service replies with `PaymentAuthorized`, that event gets a new ID and its causation points to the command that triggered it.

One correlation ID can span multiple sub-sagas. Therefore, do not assume correlation ID is a unique key for a single saga row. Use `sagaId` to locate an instance; use `correlationId` to find a group of related activities.

## 3. Generating and Propagating Correlation IDs

A correlation ID should be generated at the first boundary of the business flow if the caller has not supplied a valid identifier under the API contract. Thereafter, every participating module must preserve that value when emitting subsequent events or commands.

An event can carry explicit correlation metadata:

```java
import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID correlationId,
        UUID causationId,
        Instant occurredAt) {
}
```

Upon receiving an order-creation request, the application service can generate a correlation ID if absent:

```java
@Transactional
public UUID placeOrder(PlaceOrderCommand command) {
    UUID correlationId = command.correlationId() != null
            ? command.correlationId()
            : UUID.randomUUID();

    Order order = orders.save(Order.create(command));

    events.publishEvent(new OrderPlaced(
            UUID.randomUUID(),
            order.getId(),
            correlationId,
            command.requestEventId(),
            clock.instant()));

    return order.getId();
}
```

This is an illustrative example; `PlaceOrderCommand`, `OrderRepository`, and `Order` belong to the application model. In practice, validate the format and scope of caller-supplied correlation IDs. If absent, generate a new one at the trust boundary. Never treat a correlation ID as proof of authentication or access rights.

When the process manager emits the next event, it copies the correlation ID from saga state and sets the causation ID to the event that triggered the current decision:

```java
PaymentAuthorizationRequested next = new PaymentAuthorizationRequested(
        UUID.randomUUID(),
        saga.orderId(),
        saga.sagaId(),
        saga.correlationId(),
        received.eventId());

events.publishEvent(next);
```

This way, the correlation ID connects the whole workflow, while the causation ID captures the direct link between two consecutive steps.

## 4. Storing Correlation in Process Manager State

The process manager must recover state after an application restart. Do not store the correlation ID or current step solely in instance fields, `ThreadLocal`, or an HTTP session.

A saga state table can store the following columns:

```sql
CREATE TABLE saga_instance (
    saga_id UUID PRIMARY KEY,
    correlation_id UUID NOT NULL,
    business_key VARCHAR(120) NOT NULL,
    saga_type VARCHAR(100) NOT NULL,
    current_step VARCHAR(100) NOT NULL,
    status VARCHAR(30) NOT NULL,
    version BIGINT NOT NULL,
    started_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP,
    last_error_code VARCHAR(100)
);

CREATE INDEX idx_saga_correlation
    ON saga_instance (correlation_id);

CREATE INDEX idx_saga_business_key
    ON saga_instance (saga_type, business_key);
```

This is an illustrative application-owned schema; UUID, timestamp types, and indexes should be tailored to your database. `saga_id` identifies one execution. `correlation_id` supports querying the entire flow. `business_key` links the execution to the order or related entity. `version` supports optimistic locking when competing events update the same saga.

If one correlation ID can cover multiple sagas, the correlation index should not have a unique constraint. If business rules guarantee at most one active saga per business key and workflow type, you can add an appropriate constraint for active states; exact syntax depends on your database and lifecycle model.

Process manager state must commit alongside the decision to emit the next command using a reliable delivery mechanism. When persisting saga state and publishing to a broker across two resources without a shared transaction, use an outbox or equivalent mechanism to prevent state advancing without the command being sent.

## 5. Structuring Event Envelopes and Metadata

For events exchanged across multiple applications or over Kafka/RabbitMQ, an envelope unifies metadata and payload:

```json
{
  "eventId": "evt-002",
  "eventType": "payments.authorization-requested",
  "occurredAt": "2026-11-25T10:15:30Z",
  "correlationId": "checkout-123",
  "causationId": "evt-001",
  "sagaId": "saga-789",
  "aggregateId": "order-456",
  "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
  "data": {
    "orderId": "order-456",
    "amount": 149.90,
    "currency": "USD"
  }
}
```

The envelope above is an application-defined contract example, not a default structure generated by Spring Modulith. Metadata can live in the payload, message headers, or both. The choice depends on persistence, serializer, broker, and consumer requirements.

Metadata fields should have stable semantics:

- `eventId`: identifies the logical message, preserved across retries.
- `correlationId`: links steps belonging to the same workflow.
- `causationId`: references the event/command that directly caused the message.
- `sagaId`: routes replies back to the right process manager instance.
- `aggregateId`: groups changes to the same aggregate.
- `traceparent`: carries W3C Trace Context if the tracing system uses this standard.

Do not cram full business payloads or personal data into metadata. Keep envelopes compact, easy to inspect, and schema-compatible across versions.

## 6. Correlation in Spring Modulith Application Events

Spring Modulith uses application events for modules to communicate through event contracts. An internal event can carry the correlation ID directly in its DTO:

```java
import java.util.UUID;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

public record PaymentAuthorized(
        UUID eventId,
        UUID orderId,
        UUID sagaId,
        UUID correlationId,
        UUID causationId) {
}

@Component
class OrderSagaProcessManager {

    private final SagaRepository sagas;

    OrderSagaProcessManager(SagaRepository sagas) {
        this.sagas = sagas;
    }

    @ApplicationModuleListener
    void on(PaymentAuthorized event) {
        SagaInstance saga = sagas.findById(event.sagaId())
                .orElseThrow(() -> new UnknownSagaException(event.sagaId()));

        if (!saga.correlationId().equals(event.correlationId())) {
            throw new CorrelationMismatchException(event.sagaId());
        }

        saga.paymentAuthorized(event.eventId());
        sagas.save(saga);
    }
}
```

This example illustrates using `sagaId` to look up the process manager and verify the correlation ID. `SagaRepository`, `SagaInstance`, and the exceptions are application components. The listener is annotated with `@ApplicationModuleListener` to execute under Spring Modulith's after-commit/transactional listener model; persisting saga state remains the application's responsibility.

The Event Publication Registry tracks publications to transactional listeners and delivery completion status. The registry does not automatically generate correlation IDs, attach `sagaId` to events, or replace the process manager's state table. Propagate correlation metadata in event contracts or header mechanisms supported by your adapters.

When externalizing events, `@Externalized` specifies the logical target for an adapter. Whether the correlation ID becomes a broker header or stays in the payload depends on adapter configuration and capabilities. Verify the adapter's exact mapping instead of assuming every header is forwarded automatically.

## 7. Correlation Across HTTP, Message Brokers, and Async Threads

A saga can cross multiple transport boundaries:

| Boundary | Common metadata propagation | Notes |
| --- | --- | --- |
| HTTP request | Headers such as `X-Correlation-ID`; W3C `traceparent` for tracing. | Generate an ID if missing; validate format and never use IDs for authorization. |
| Spring application event | Field in event DTO or explicitly mapped context. | Event must carry required metadata after the request completes. |
| Kafka | Record headers or envelope payload. | Preserve correlation across retries, retry topics, and dead-letter topics. |
| RabbitMQ/AMQP | Message properties/headers or envelope. | Preserve metadata on republish or DLQ routing. |
| Scheduled job | Store correlation ID in job data or saga state. | Do not rely on the original request thread. |
| Executor/thread pool | Configured context propagation or explicit metadata passing. | `ThreadLocal`/MDC are not guaranteed to survive async boundaries automatically. |

For asynchronous work, do not place the correlation ID only in `ThreadLocal` or MDC and expect another thread to pick it up automatically. Once an event is serialized, restarted, or handled on another instance, the original thread context no longer exists. Correlation data must live inside event or message metadata and be restored when a consumer begins processing.

MDC is helpful for automatically adding the correlation ID to logs on the current thread. However, MDC is a log-formatting mechanism, not the authoritative data source for a saga. Set and clear MDC within the handling scope to prevent leaking context from one message to the next on the same thread.

## 8. Correlation IDs and Distributed Tracing

Correlation IDs and trace IDs are related, but neither replaces the other.

- A correlation ID represents the business workflow to trace, which may span hours or days.
- A trace ID represents one distributed trace of related spans in an observability system.
- A saga may produce many traces across retries, callbacks, or scheduled actions while keeping a single correlation ID.
- A single trace may encompass multiple technical operations during one event handling pass; it does not necessarily correspond to a whole saga.

Micrometer Tracing or OpenTelemetry can propagate trace context across instrumented components. When sending asynchronous messages, producers and consumers can create producer/consumer spans linked via trace context per instrumentation setup. Keep the correlation ID separately in events so you can locate the entire workflow long after the initial trace has ended.

Never generate a new trace ID and overwrite the correlation ID with it. Also never use a correlation ID as `traceparent`, as the two values have different formats and semantics. When a retry starts a new trace, preserve the original correlation ID and link traces appropriately using your observability tooling.

## 9. Tracking Causality with Causation IDs

Correlation tells you messages belong to the same flow. Causation tells you why a particular message appeared. Combining both lets you reconstruct the causal graph:

```mermaid
flowchart TD
    E1[OrderPlaced<br/>eventId=E1] --> E2[InventoryReservationRequested<br/>eventId=E2, causationId=E1]
    E2 --> E3[InventoryReserved<br/>eventId=E3, causationId=E2]
    E3 --> E4[PaymentAuthorizationRequested<br/>eventId=E4, causationId=E3]
    E4 --> E5[PaymentAuthorized<br/>eventId=E5, causationId=E4]
    E5 --> E6[ShipmentRequested<br/>eventId=E6, causationId=E5]
```

All events in the diagram can share the same `correlationId`, while each has its own `eventId` and a `causationId` pointing to its immediate cause. If a process manager emits multiple independent commands from one event, those commands can share the same causation ID while carrying distinct event IDs.

Do not set `causationId` equal to `correlationId` just to reduce fields. Doing so loses the parent-child relationship between messages. If an event results from multiple causes, model multi-source causality explicitly instead of forcing it into a single causation field.

## 10. Correlation in Timeouts, Retries, and Compensation

When a saga step times out, the process manager may emit a retry command or a compensating command. New commands still belong to the same business workflow and must retain the correlation ID and saga ID. The new command's causation ID references the event or timeout decision that triggered it.

For example: `PaymentAuthorizationRequested` receives no response before its deadline. The process manager emits `PaymentAuthorizationTimedOut`, then decides to emit `PaymentAuthorizationRetryRequested` or `InventoryReleaseRequested`. Those events and commands keep the original correlation ID so operators can query the entire workflow.

Key principles:

- Retrying the exact same message keeps the original event ID and correlation ID; attempt counts can be tracked separately in operational metadata.
- A compensating command is a new business action with a new event ID, while retaining the original workflow's saga ID and correlation ID.
- Compensation should have `causationId` pointing to the timeout/failure decision that triggered it.
- Compensation outcome events reference the corresponding compensating command to identify exactly which step completed.
- Do not open a new saga on every retry if it is still the same workflow execution; if business rules spawn a new child workflow, give it its own saga ID while sharing the correlation ID when grouping is needed.

Example metadata on a compensating command:

```java
public record InventoryReleaseRequested(
        UUID eventId,
        UUID sagaId,
        UUID correlationId,
        UUID causationId,
        UUID orderId,
        String reason) {
}
```

If compensation fails and requires manual handling, the correlation ID helps locate both the original chain and compensation attempts. The process manager still must persist step states, retry outcomes, and error reasons; correlation logs alone cannot restore execution state.

## 11. Querying and Investigating by Correlation ID

During an incident, operators typically start from an order ID, saga ID, or correlation ID. The system should support querying by all three, then linking to events, publications, and traces.

Example query for sagas sharing a correlation ID:

```sql
SELECT
    saga_id,
    saga_type,
    business_key,
    current_step,
    status,
    started_at,
    updated_at,
    last_error_code
FROM saga_instance
WHERE correlation_id = :correlationId
ORDER BY started_at;
```

Querying events recorded by the process manager:

```sql
SELECT
    event_id,
    causation_id,
    event_type,
    received_at,
    processing_status,
    error_code
FROM saga_event_log
WHERE saga_id = :sagaId
ORDER BY received_at, event_id;
```

The `saga_event_log` table is an illustrative application-owned structure, not a built-in Spring Modulith table. If auditing or history reconstruction is required, define data retention and completeness requirements. Timestamps can collide or skew across machines; if deterministic ordering is needed, persist a process-manager-managed sequence or version.

To trace root causes, operators can follow:

1. Initial correlation ID and business key.
2. Corresponding saga instance, status, and current step.
3. Most recently received event and its causation ID.
4. Pending publications or broker message deliveries.
5. Traces and logs of event-publishing and event-receiving modules.
6. Emitted retry/compensation commands and confirmed outcomes.

## 12. Structured Logging and MDC

Logs for each step should include dedicated metadata fields instead of concatenating IDs into free-form strings:

```json
{
  "level": "INFO",
  "message": "Saga step completed",
  "correlation_id": "checkout-123",
  "saga_id": "saga-789",
  "event_id": "evt-005",
  "causation_id": "evt-004",
  "aggregate_id": "order-456",
  "event_type": "payments.payment-authorized",
  "saga_step": "PAYMENT_AUTHORIZED",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

With SLF4J MDC, the application can populate values around message handling:

```java
try {
    MDC.put("correlation_id", event.correlationId().toString());
    MDC.put("saga_id", event.sagaId().toString());
    MDC.put("event_id", event.eventId().toString());

    processManager.handle(event);
} finally {
    MDC.remove("correlation_id");
    MDC.remove("saga_id");
    MDC.remove("event_id");
}
```

This illustrates synchronous processing on a single thread. With executors, reactive pipelines, or asynchronous message listeners, use appropriate context propagation or pass metadata explicitly. Always clean up MDC in a `finally` block so pooled threads do not retain the previous message's correlation data.

## 13. Metrics and Dashboards for Sagas

Correlation IDs typically have very high cardinality, as every workflow can generate a unique value. Do not use correlation IDs as Prometheus/Micrometer metric labels, since time-series counts can grow without bound. Keep correlation IDs in logs and traces; group metrics by saga type, step, status, and error category.

Useful metrics:

| Metric | Purpose |
| --- | --- |
| Active saga count by `saga_type` | Shows how many workflows are running. |
| Saga age by status | Detects workflows stuck longer than SLA. |
| Duration by saga type/step | Pinpoints latency bottlenecks. |
| Timeout and retry counts | Exposes unstable dependencies. |
| Pending/failed compensations | Tracks workflows needing intervention. |
| Correlation lookup success/failure | Evaluates traceability and metadata errors. |
| Event processing error rate | Identifies problematic modules or event types. |

Dashboards can provide filters by correlation ID so operators can jump into corresponding logs/traces without creating per-correlation-ID metrics. Enforce access controls on investigation UIs, as results may reveal sensitive business data.

## 14. Security and Lifecycle Management of Correlation Data

Correlation IDs typically contain no secrets, yet they can link multiple operations and reveal customer behavior or internal processes. Treat them as controlled operational metadata:

- Never put names, emails, phone numbers, or personal data inside a correlation ID.
- Never treat a client-supplied correlation ID as proof of authentication or workflow ownership.
- Validate length, character set, and format before logging or persisting to a database.
- Restrict query permissions by tenant, business scope, and operational role.
- Apply retention policies to logs, event metadata, and saga history.
- Avoid displaying full payloads when operators only need IDs and status.

If a correlation ID comes from an external caller, normalize it or generate an internal ID while storing the external ID as reference metadata if required by contract. Never let a caller arbitrarily use another tenant's correlation ID to query saga status.

## 15. Testing Correlation Across the Workflow

A unit test for one process manager method can verify business decisions, but does not prove correlation survives transactions, serialization, and message brokers. Test the entire event chain.

Scenarios to include:

- **Initialization:** requests without a correlation ID receive a new one; valid contract-compliant requests preserve theirs.
- **Propagation:** events from the source module and commands from the process manager preserve the correlation ID.
- **Causation:** each new event references the exact event/command that directly caused it.
- **Persistence:** after restart, the process manager reads the saga ID, correlation ID, and current step.
- **Multiple sagas:** multiple sagas sharing a correlation ID remain distinguishable by separate saga IDs.
- **Duplicates:** repeated events do not create duplicate business steps or commands.
- **Retries/compensation:** correlation stays intact across retries and compensating actions.
- **Async boundaries:** metadata survives across executors, schedulers, and brokers.
- **Externalization:** correlation maps properly to payloads/headers per configured adapters.
- **Isolation:** a correlation ID cannot be used to read unauthorized tenant or workflow data.

Integration tests should verify persisted storage and actual message metadata. A test checking MDC only within the same thread does not prove context propagates across an asynchronous consumer or separate process.

## 16. Runbook for Investigating a Saga by Correlation

When an operator receives a correlation ID from logs, tickets, or alerts, they can follow this sequence:

1. Look up saga instances by correlation ID and note `sagaId`, business key, status, and current step.
2. Inspect event history by `sagaId`, checking `eventId`, `causationId`, and the sequence recorded by the process manager.
3. Identify the last completed event and whether the next command was emitted.
4. Cross-check the publication registry, broker messages, retries/DLQs, and traces of participating modules.
5. Check for timeouts, duplicates, correlation mismatches, or version conflicts.
6. If retry or compensation is needed, execute it through controlled operational tooling while preserving the correlation ID.
7. Verify the saga's final outcome and record an audit trail for the intervention decision.

Never edit the correlation ID of an active saga just to make logs easier to search. If metadata is wrong, log the defect, identify the emitting source, and apply a controlled data-correction procedure that preserves links to historical records.

## 17. Common Mistakes

- Reusing a single ID for event ID, correlation ID, causation ID, and saga ID.
- Storing correlation only in MDC or `ThreadLocal` without persisting it in events or state.
- Generating a fresh correlation ID in each module, splitting one saga across disconnected log groups.
- Using correlation ID as the unique key for a saga even when a workflow can spawn sub-sagas.
- Confusing correlation ID with trace ID and expecting one trace to span an entire long-running saga.
- Dropping correlation during retries or compensating commands.
- Having the process manager emit commands without persisting state/outbox durably.
- Using correlation ID as a metric label, causing unbounded cardinality.
- Embedding PII inside correlation IDs or treating them as authentication credentials.
- Checking correlation only in single-threaded unit tests without verifying broker/async boundaries.

## Design and Operations Checklist

- [ ] Correlation IDs are generated at the trust boundary and kept stable across the workflow.
- [ ] Event ID, causation ID, saga ID, aggregate ID, and trace ID each serve distinct purposes.
- [ ] The process manager persists the correlation ID alongside durable saga state.
- [ ] Events and commands carry enough metadata to be processed after the initial request/thread ends.
- [ ] Correlation propagates across application events and brokers per configured adapters.
- [ ] Retries and compensations retain links to the original saga.
- [ ] Causation IDs accurately reflect direct causal relationships.
- [ ] MDC is set/cleared in proper scope; async contexts have explicit propagation.
- [ ] Logs/traces contain needed metadata; metrics avoid high-cardinality correlation ID labels.
- [ ] Query access by correlation is restricted by tenant and role.
- [ ] Integration tests cover propagation, persistence, duplicates, retries, compensation, and async boundaries.
- [ ] A runbook exists to trace sagas, events, publications, and traces from a correlation ID.

Correlation tracking weaves scattered events into an investigable business story. When correlation IDs propagate consistently, causation IDs preserve causal links, saga IDs pinpoint the right process manager, and state is persisted durably, teams can trace sagas across modules, transactions, and retries while keeping every component's responsibilities clear.
