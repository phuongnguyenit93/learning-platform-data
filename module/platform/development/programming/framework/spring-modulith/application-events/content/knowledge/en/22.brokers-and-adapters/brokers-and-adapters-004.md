# Consumer Adapter

## Objectives

When a Spring Modulith application receives messages from Kafka, RabbitMQ, or another messaging system, business modules should not need to know details about brokers, headers, offsets, or acknowledgement modes. A **consumer adapter** is the component at the outer boundary that receives messages, validates contracts, translates transport data into application commands or data, and invokes the responsible module.

The adapter helps preserve the boundary between external protocols and the internal business model. It is also the right place to enforce sender authentication, schema validation, idempotency key recording, transport error classification, and coordination of acknowledgement with the processing transaction.

After this lesson, you will be able to:

- Distinguish a consumer adapter from Spring Modulith's internal application event listeners.
- Design an inbound adapter that receives messages and translates them into application API calls or application events.
- Determine a safe ordering between database transactions and broker acknowledgements.
- Prevent duplicate processing with inbox/idempotency and understand the limits of exactly-once delivery.
- Design retries, dead-letters, schema evolution, security, and adapter testing.

## 1. Where Does the Consumer Adapter Sit?

Suppose a Partner system sends a `partner.order-confirmed.v1` message to a broker. The application needs to confirm the order and publish an `OrderConfirmed` application event so internal modules can continue processing.

The architectural flow may include:

1. **Broker** receives and stores the message according to transport semantics.
2. **Consumer adapter** reads the message, checks metadata, decodes the payload, and validates the external contract.
3. **Mapper/translator** converts the external DTO into a command or application data type.
4. **Module application service** executes the business logic within a transaction.
5. **Application event** is published so internal modules communicate via Spring Modulith contracts.
6. **Acknowledgement** is sent after the application has completed durable intake responsibility.

```mermaid
flowchart LR
    A[External producer] --> B[Message broker]
    B --> C[Consumer adapter]
    C --> D[Validate and translate]
    D --> E[Module application API]
    E --> F[(Database and inbox)]
    E --> G[Application event]
    G --> H[Spring Modulith listeners]
    C --> I[Broker acknowledgement]
```

The consumer adapter belongs to the application's integration/inbound layer. It depends on the public API of the business module, while the business module does not depend back on Kafka or RabbitMQ libraries.

## 2. Distinguishing Broker Consumers and Application Event Listeners

Both kinds of consumers can coexist, but they serve two different boundaries:

| Component | Receives data from? | Primary responsibility |
| --- | --- | --- |
| Consumer adapter | Broker or external system | Translates external protocols/messages into application calls; manages acknowledgements and transport errors. |
| `@ApplicationModuleListener` | Spring application events in the same application | Handles business events across modules along module boundaries; Event Publication Registry can track publications. |
| `@EventListener` | Spring application events | Handles events within the Spring context; durability and retries depend on configuration and additional mechanisms. |

For example, a Kafka listener receives `PartnerOrderConfirmed` and then calls `OrderApplicationService.confirmFromPartner(...)`. The service updates the order and publishes `OrderConfirmed`. The Inventory or Notification module receives the application event via a Spring Modulith listener.

Do not turn every broker message directly into an application event type simply because both carry data. Transport messages have their own headers, partitions, offsets, retries, and schemas. Application events should represent what occurred in the business domain. The adapter is responsible for translating between the two contracts.

## 3. Designing the External Message Contract

A message envelope should provide enough metadata for identification, correlation, and version checking. Example JSON contract:

```json
{
  "messageId": "bcb5a62d-5e5d-4a2d-9d7d-2c4efb9e2c31",
  "messageType": "partner.order-confirmed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-25T10:15:30Z",
  "correlationId": "b4c55f1d-90f2-4c2c-9c8d-82a8bbfbe8bd",
  "payload": {
    "partnerOrderId": "P-100045",
    "ourOrderReference": "ORD-7001",
    "confirmedAt": "2026-11-25T10:15:20Z"
  }
}
```

Key fields:

- `messageId`: stable ID assigned by the producer; used to detect message redeliveries.
- `messageType`: contract name independent of Java class names.
- `schemaVersion`: payload version so the adapter can pick the right DTO/mapper.
- `occurredAt`: when the event happened on the producer side; distinct from when the consumer receives the message.
- `correlationId`: links the message to a process or request spanning multiple systems.
- `payload`: minimal business data required by the consumer.

Metadata can be placed in broker headers instead of the body. Agree on a convention for `messageId`, content type, schema version, correlation ID, and event type. Do not use Java class names, packages, or topic names as the sole contract identifier, as those details can change with implementation.

### Validating Before Calling the Module

The adapter should verify:

- Whether the message has all required headers/fields and the right content type.
- Whether the message type and schema version are supported.
- Whether the payload conforms to structure, data type, and size limits.
- Whether IDs and timestamps are valid per contract.
- Whether the sender is authenticated and authorized to send this message type.

Structural validation differs from business validation. For example, `ourOrderReference` may be formatted correctly yet not exist in the system. The adapter validates the shape of the message; the application service decides the meaning and validity of the operation in the business domain.

## 4. Translating Messages into Application Commands

Never pass `ConsumerRecord`, `Message<?>`, `Acknowledgment`, `Channel`, or broker-specific DTOs into business modules. Convert them into application-owned data types.

Example external DTO and internal command:

```java
public record PartnerOrderConfirmedPayload(
        String partnerOrderId,
        String ourOrderReference,
        Instant confirmedAt) {}

public record ConfirmOrderFromPartner(
        UUID messageId,
        String partnerOrderId,
        String orderReference,
        Instant confirmedAt,
        String correlationId) {}
```

The mapper performs explicit conversion:

```java
@Component
class PartnerOrderMessageMapper {

    ConfirmOrderFromPartner toCommand(PartnerMessage message) {
        PartnerOrderConfirmedPayload payload = message.payload();

        return new ConfirmOrderFromPartner(
                message.messageId(),
                payload.partnerOrderId(),
                payload.ourOrderReference(),
                payload.confirmedAt(),
                message.correlationId());
    }
}
```

The Orders module's application service only accepts the command:

```java
@Service
class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void confirmFromPartner(ConfirmOrderFromPartner command) {
        Order order = orders.findByPartnerReference(
                        command.orderReference())
                .orElseThrow(() -> new OrderNotFoundException(
                        command.orderReference()));

        order.confirmFromPartner(command.partnerOrderId(), command.confirmedAt());
        orders.save(order);

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                command.messageId(),
                command.correlationId(),
                command.confirmedAt()));
    }
}
```

`OrderConfirmed` is the system's own application event, not a partner-defined DTO. Other modules only need to know this business contract; they do not need to know whether the original message arrived via Kafka, RabbitMQ, or an HTTP callback.

## 5. Acknowledgements and Database Transactions

One of the most critical decisions in a consumer adapter is when to acknowledge a message to the broker. If acknowledgement occurs before data is durably persisted, the application can lose messages. If the database commits but the acknowledgement is never sent, the broker may redeliver the message. Consequently, the standard design is to embrace at-least-once delivery and make the consumer idempotent.

### Safe Processing Order

For a synchronous consumer, the baseline flow is:

1. The broker delivers the message.
2. The adapter decodes and validates it.
3. The application service processes it inside a database transaction.
4. The transaction commits successfully.
5. The adapter/container acknowledges or commits the offset.

If the transaction fails, the adapter does not acknowledge along the success path so the broker can retry or route the message according to the error policy. If the process crashes after step 4 but before step 5, the message may be redelivered; inbox/idempotency handles this case.

Example Kafka listener using manual acknowledgement illustrating calling the service before acknowledging:

```java
@Component
class PartnerOrderKafkaAdapter {

    private final PartnerMessageMapper mapper;
    private final InboundOrderHandler handler;

    PartnerOrderKafkaAdapter(
            PartnerMessageMapper mapper,
            InboundOrderHandler handler) {
        this.mapper = mapper;
        this.handler = handler;
    }

    @KafkaListener(topics = "partner.order-confirmed")
    void consume(
            PartnerMessage message,
            Acknowledgment acknowledgment) {
        ConfirmOrderFromPartner command = mapper.toCommand(message);
        handler.handle(command); // Transaction commit completes when the method returns.
        acknowledgment.acknowledge();
    }
}
```

```java
@Service
class InboundOrderHandler {

    private final OrderApplicationService orders;
    private final InboxRepository inbox;

    InboundOrderHandler(
            OrderApplicationService orders,
            InboxRepository inbox) {
        this.orders = orders;
        this.inbox = inbox;
    }

    @Transactional
    public void handle(ConfirmOrderFromPartner command) {
        if (!inbox.tryRegister("partner-order-confirmed", command.messageId())) {
            return; // Message has already been processed.
        }

        orders.confirmFromPartner(command);
    }
}
```

This example assumes `InboundOrderHandler` and `OrderApplicationService` participate in the same transaction manager/database; `tryRegister` uses a unique constraint to handle concurrency. `@KafkaListener` and `Acknowledgment` are Spring Kafka APIs, not Spring Modulith APIs. Container configurations such as ack mode, offset commits, retries, and error handlers must match the Spring Kafka version in use. With RabbitMQ, acknowledgement and channel mechanisms have different semantics; keep the same principle regarding durability ordering, but use the corresponding adapter's proper APIs.

### Why Can't Database Commit and Broker Ack Be Atomic by Default?

Database transactions and broker acknowledgements are typically two independent mechanisms. A database transaction may commit while the broker has not received the ack; or the broker may receive an ack while the database has not committed if the ordering is wrong. Do not claim end-to-end exactly-once merely because a broker supports transactions or a listener has `@Transactional`.

For systems requiring tight coordination between offsets/acks and the database, examine the specific transaction integration of the broker, transaction manager, and framework. Regardless of mechanism, identify the crash window, redelivery likelihood, and duplicate prevention strategy. The inbox pattern is a practical choice when business side effects reside in the application's database.

## 6. Inbox and Idempotency

A message broker can redeliver messages due to consumer disconnect, ack timeout, rebalance, crash, or errors during offset commit. Therefore, a resilient consumer must be able to handle the same message multiple times.

An inbox stores message IDs received/completed for a specific consumer. Example schema:

```sql
CREATE TABLE inbound_message (
    consumer_name VARCHAR(160) NOT NULL,
    message_id    UUID NOT NULL,
    received_at   TIMESTAMP WITH TIME ZONE NOT NULL,
    processed_at  TIMESTAMP WITH TIME ZONE,
    status        VARCHAR(24) NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
```

`consumer_name` allows the same message to be processed by different logical consumers without ID collisions. The unique constraint on `(consumer_name, message_id)` acts as the final guard when multiple threads or instances receive the same message simultaneously.

Ideal processing flow when business logic and inbox share the same database transaction:

```text
BEGIN
    INSERT inbound_message(consumer_name, message_id, status)
    if unique key already exists and is already processed:
        COMMIT and return duplicate result
    if newly registered:
        apply business changes
        record application event/publication within transaction
        update inbound_message to PROCESSED
COMMIT
ACK broker
```

If the transaction rolls back, the inbox record and business changes roll back together; a redelivery can attempt processing again. If the transaction commits but the ack fails, the redelivery hits the unique key and is recognized as an already-processed duplicate. Never mark the inbox as `PROCESSED` before business side effects commit.

If the consumer must call an external system during processing, the database transaction cannot cover that side effect. Use an outbox for outbound calls, idempotency keys supported by the target system, or a saga/compensation workflow. Do not hold a database transaction open across long network waits.

The inbox needs a retention policy. Only purge old IDs after the possible redelivery/replay window has passed and the business accepts duplicate risk. For events with financial or non-repeatable side effects, retain idempotency markers longer according to audit requirements.

## 7. Retries, Dead-Letter, and Error Handling

A consumer adapter must coordinate three error tiers:

- **Decode/validation failure:** the message cannot be converted into a valid command. It can be routed to quarantine/DLQ after saving the raw payload, metadata, and reason.
- **Transient application failure:** the transaction or a dependency temporarily fails. Let the exception propagate to the container's retry policy or chosen retry mechanism.
- **Business rejection/non-retryable:** record the business outcome or quarantine per policy; do not repeat the same operation indefinitely.

A retry policy should use exponential backoff, jitter, and an attempt limit or deadline. Avoid stacking independent retries simultaneously at the container, listener, HTTP client, and scheduler without a shared budget. Once retries are exhausted, the message can move to a DLQ or an application-managed quarantine.

### DLQ and Quarantine

A DLQ typically belongs to the broker/transport, while a quarantine can be a table in the application database. Both must store the message ID, source, destination, event type, schema version, payload or payload reference, failure timestamp, and error code. Preserve the correlation ID to link the message back to the business process.

Only acknowledge a failed message after it has been durably transferred to the DLQ/quarantine per policy. If writing the failure record fails, let the error trigger a retry or fallback mechanism; never ack and silently drop failure data.

Replay must be controlled. Before resending, verify that the root cause is fixed, the consumer version is compatible, and prior side effects are accounted for. Preserve the original message ID when replaying the exact same message so idempotency works. If it represents a new business action, generate a new message/event ID and link it to the original message via a causation ID.

## 8. Schema Evolution and Version Compatibility

Producers and consumers may be deployed at different times. Older messages may remain in the broker when a new consumer deploys; older consumers may also receive payloads emitted by a newer producer.

Principles to apply:

- Explicitly version schemas and select DTOs/mappers by `messageType` + `schemaVersion`.
- Favor backward-compatible changes such as adding optional fields with defaults.
- Never change field semantics or reuse field names for different data types.
- Define behavior for unknown fields, missing required fields, and unsupported versions.
- Store sample contracts and test consumers against payloads from all still-supported versions.
- Set a support lifecycle for old versions and a clear deprecation plan.

The adapter is the proper place to normalize multiple external message versions into a single stable internal command. Business modules should not have to maintain multiple transport DTOs just because a partner changed a schema.

## 9. Security and Reliability of the Inbound Adapter

A message broker is a trust boundary. The consumer adapter should verify producer identity via broker mechanisms, ACL/topic permissions, TLS, and appropriate credentials. If the payload carries a signature or token, verify it before running business logic. Never treat valid JSON as proof that a message came from a trusted source.

Controls to enforce:

- Limit message size and JSON depth/complexity to prevent excessive resource consumption.
- Validate fields, enums, timestamps, and identifiers before calling the module.
- Guard against unintended replay if the contract requires timestamps, nonces, or idempotency keys.
- Never log secrets, access tokens, or sensitive payloads.
- Use appropriate timeouts and concurrency limits so the broker cannot overload business modules.
- Monitor lag, in-flight messages, processing duration, and error rates.
- Segregate topics/queues and consume permissions by module responsibility; grant no broader permissions than needed.

Backpressure is also part of the adapter. If the database is overloaded, adding more consumer threads can make matters worse. Tune concurrency, prefetch, batch size, and pause/resume behavior to match module capacity and broker semantics.

## 10. Testing the Consumer Adapter

Test the adapter across multiple layers:

| Test type | Scope |
| --- | --- |
| Mapper/validator unit test | Converts DTOs accurately, rejects unsupported schemas/versions, handles optional fields. |
| Adapter unit test | Calls the right application API; acks only after handler returns; exceptions follow expected paths. |
| Database integration test | Inbox, business changes, and publications commit/roll back consistently. |
| Broker integration test | Verifies deserialization, ack/offset, redelivery, retries, and DLQ with a real broker or container. |
| Contract test | Sample payloads from producers are supported across versions by the consumer. |
| Failure test | Crash window after commit before ack; duplicates; transient DB/broker failures; malformed or oversized payloads. |

Example unit test for acknowledgement ordering:

```java
@Test
void acknowledgesOnlyAfterApplicationHandlerReturns() {
    InOrder order = inOrder(handler, acknowledgment);

    adapter.consume(message, acknowledgment);

    order.verify(handler).handle(command);
    order.verify(acknowledgment).acknowledge();
}

@Test
void doesNotAcknowledgeWhenHandlerFails() {
    doThrow(new TransientEventException("database unavailable"))
            .when(handler).handle(command);

    assertThatThrownBy(() -> adapter.consume(message, acknowledgment))
            .isInstanceOf(TransientEventException.class);

    verify(acknowledgment, never()).acknowledge();
}
```

This example assumes the adapter uses manual acknowledgement and the container is configured so exceptions trigger appropriate retries. For auto-ack or different transaction integrations, tests must verify the container's actual semantics rather than copying this example verbatim.

For Spring Modulith, verify that application events are published from the application service and internal listeners are tracked via the Event Publication Registry. Transaction tests must commit explicitly if they intend to trigger post-commit listeners; the default rollback at the end of a test can prevent listeners from running. Test crash windows and redelivery at the integration level, since unit tests cannot prove broker offset/ack semantics.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Pulling Kafka/Rabbit APIs into business modules | Modules couple to transport and become hard to test independently. | Have the adapter convert messages into commands or application events. |
| Acking before transaction commit | Messages can be lost even though business state was not saved. | Ack after the application handler returns post-commit. |
| No inbox/idempotency | Redeliveries can repeat side effects. | Use stable message IDs and a unique constraint. |
| Using partner DTOs as domain events | External contracts leak into internal modules. | Map to dedicated application commands/events. |
| Retrying schema-invalid messages forever | One bad message continuously consumes resources. | Quarantine/DLQ with failure reason and handling process. |
| Writing inbox before side effects in a separate transaction | Messages can be marked processed even if business logic rolls back. | Write inbox and business changes in the same transaction. |
| Not versioning messages | Producer/consumer version skew causes deserialization or semantic errors. | Use schema versions and contract tests. |
| Scaling concurrency beyond processing capacity | Database or downstream services get overloaded. | Apply backpressure and limit concurrency. |

## 12. Adoption Workflow

When building a consumer adapter for a Spring Modulith module:

1. Identify the broker, topic/queue, producer, and message contract to consume.
2. Define the envelope, message ID, event type, schema version, and correlation metadata.
3. Write the adapter to decode, authenticate, and validate messages; never pass transport types into business modules.
4. Map messages into application commands and invoke the public API of the owning business module.
5. Record inbox/idempotency in the same transaction as business changes and application events to be published.
6. Acknowledge only after intake responsibility has durably committed; expect redeliveries and handle duplicates.
7. Configure retries, DLQ/quarantine, business rejections, and controlled replay.
8. Establish schema evolution, security, backpressure, metrics, logging, and alerts.
9. Test mappers, transactions, acks, redeliveries, crash windows, DLQs, and contract versions.

A consumer adapter is the entry gate that routes external messages into the right module through a stable application contract. By separating the adapter from business logic, coordinating acknowledgements with transactions, and designing for idempotency, a Spring Modulith application can intake messages reliably while keeping modules independent of broker infrastructure.
