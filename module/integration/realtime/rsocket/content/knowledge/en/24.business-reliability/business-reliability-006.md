# Coordinating Database Transactions with Message Sending

A business operation often needs to both update a database and notify another system. For example, when creating an order, a service must persist the order and emit an <code>OrderCreated</code> event so inventory, payments, or notifications can continue processing.

These two operations belong to two independent systems: the database and the messaging channel. A database ACID transaction does not automatically span an RSocket, Kafka, or message broker send. If message sending is invoked directly inside or immediately after the transaction, a process crash or network fault can leave data state and emitted messages out of sync.

Transactional Outbox solves this problem by writing the event to be sent in the same transaction as the business data. A separate relay reads committed records and sends the messages. On the receiving side, Inbox and idempotency handle safe processing when messages are redelivered. This is a practical coordination approach for Spring Boot, Reactor, and RSocket systems.

## 1. The Dual-Write Problem

Suppose the Order service must save an order to the database and send an event to the Inventory service. If the two operations run independently, there are two common orderings:

**Send message first, commit database second**

1. Service sends <code>OrderCreated</code>.
2. Inventory receives the event and reserves stock.
3. The transaction saving the order rolls back or fails to commit.
4. Inventory changed state while the source order does not exist.

**Commit database first, send message second**

1. Database commits the order successfully.
2. Process terminates abruptly before sending <code>OrderCreated</code>.
3. The order exists, yet Inventory never learns to reserve stock.

| Ordering | Failure that occurs | Consequence |
| --- | --- | --- |
| Send then commit | Database rolls back | Receiving system gets notified of an uncommitted change. |
| Commit then send | Process crashes or connection drops before sending | Data changed without a corresponding message. |
| Send and await reply inside DB transaction | Network timeout or slow peer | DB transaction stays open long; reply may still leave peer commit state uncertain. |

This is the dual-write problem: the application must update two systems without a shared atomic transaction spanning both.

Do not hold a database transaction open across network calls to simulate atomicity. Doing so prolongs lock and connection retention, increasing deadlocks, timeouts, and database load. Nor does RSocket provide distributed ACID transactions between a database and a peer.

## 2. Why `@TransactionalEventListener(AFTER_COMMIT)` Is Not Enough

Spring offers <code>@TransactionalEventListener(phase = AFTER_COMMIT)</code> to run listeners after a transaction commits. This is useful for reacting post-commit within the same application, but by itself it does not guarantee durable message emission.

For example:

1. Transaction commits successfully.
2. Process stops before the listener sends the message.
3. When the process restarts, in-memory events do not automatically reappear.

The listener can also fail to send after commit, at which point the database transaction has already finished and cannot be rolled back to restore consistency. `AFTER_COMMIT` can be used to wake up an outbox relay to reduce latency, while the outbox record in the database remains the durable source of truth.

## 3. How Transactional Outbox Works

Within a single database transaction, the application:

1. Writes or updates business data.
2. Creates an outbox record containing the event to emit.
3. Commits both changes together.

After commit, an independent relay reads the outbox and delivers events to destinations. If the transaction rolls back, neither business data nor outbox record exists. If the transaction commits, the event remains in the outbox even if the process stops before sending.

~~~text
Client
  |
  | command: create order
  v
Order Service
  |
  |--- BEGIN DATABASE TRANSACTION ----------------------+
  |                                                      |
  |  INSERT/UPDATE business_order                       |
  |  INSERT outbox_event                                 |
  |                                                      |
  |--- COMMIT -------------------------------------------+
  |
  v
Outbox Relay (polling or CDC)
  |
  | REQUEST_RESPONSE + eventId + payload
  v
Inventory Service
  |
  |--- BEGIN DATABASE TRANSACTION ----------------------+
  |  INSERT inbox_message (unique messageId)             |
  |  UPDATE inventory/business state                     |
  |--- COMMIT -------------------------------------------+
  |
  | application acknowledgement
  v
Outbox Relay marks event confirmed
~~~

Outbox requires no distributed transactions or two-phase commit between the database and message transport. It guarantees that recording the intent to emit an event is atomic with the source data change; the relay retries delivery until it succeeds or moves to a failure-handling state.

## 4. Designing the Outbox Table

A relational outbox table typically stores the event identifier, source aggregate, event type, payload, and delivery status. PostgreSQL example:

~~~sql
CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(150) NOT NULL,
    aggregate_sequence BIGINT NOT NULL,
    event_type VARCHAR(150) NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner VARCHAR(100),
    lease_until TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    last_error TEXT
);

CREATE INDEX idx_outbox_pending
    ON outbox_event (next_attempt_at, occurred_at)
    WHERE status IN ('PENDING', 'RETRY');

CREATE UNIQUE INDEX uq_outbox_aggregate_sequence
    ON outbox_event (aggregate_type, aggregate_id, aggregate_sequence);
~~~

Field meanings:

| Field | Purpose |
| --- | --- |
| <code>event_id</code> | Unique ID, used as the consumer's idempotency key. |
| <code>aggregate_type</code>, <code>aggregate_id</code> | Identifies the business entity generating the event. |
| <code>aggregate_sequence</code> | Event sequence within an aggregate to detect or preserve ordering. |
| <code>event_type</code> | Event type name, e.g., <code>OrderCreated</code>. |
| <code>payload</code> | Serialized event body. |
| <code>status</code> | Status such as PENDING, IN_PROGRESS, RETRY, PUBLISHED, or DEAD. |
| <code>attempts</code>, <code>next_attempt_at</code> | Controls retry attempts and backoff. |
| <code>lease_owner</code>, <code>lease_until</code> | Claims records when multiple relays run concurrently. |
| <code>published_at</code> | Timestamp when the relay received application acknowledgement. |
| <code>last_error</code> | Most recent error, scrubbed of sensitive information. |

A unique index on aggregate sequence fits when each aggregate version produces one event. If a single transaction emits multiple events for the same version, use a distinct per-event sequence or add an ordinal to the unique key.

Do not serialize entire JPA entities into the outbox. Create an event payload with an explicit schema containing only what consumers need. Include an event version or schema version to support contract evolution over time.

## 5. Writing Business Data and Outbox in the Same Transaction

The example below uses imperative Spring transactions with JDBC/JPA. Both the order repository and outbox repository must share the same transaction manager and database transaction.

Event definition:

~~~java
public record OrderCreated(
    UUID eventId,
    UUID orderId,
    long sequence,
    Instant occurredAt,
    BigDecimal total
) {}
~~~

Order creation service:

~~~java
@Service
public class OrderApplicationService {

    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final ObjectMapper objectMapper;

    public OrderApplicationService(
            OrderRepository orders,
            OutboxRepository outbox,
            ObjectMapper objectMapper) {
        this.orders = orders;
        this.outbox = outbox;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public UUID createOrder(CreateOrder command) {
        Order order = Order.create(command);
        orders.save(order);

        OrderCreated event = new OrderCreated(
            UUID.randomUUID(),
            order.id(),
            order.version(),
            Instant.now(),
            order.total()
        );

        try {
            outbox.insert(
                event.eventId(),
                "Order",
                order.id().toString(),
                event.sequence(),
                "OrderCreated",
                objectMapper.writeValueAsString(event)
            );
        } catch (JsonProcessingException error) {
            throw new IllegalStateException(
                "Cannot serialize OrderCreated event", error
            );
        }

        return order.id();
    }
}
~~~

<code>orders.save(...)</code> and <code>outbox.insert(...)</code> commit together or roll back together. If serializing the event or inserting into the outbox fails, the exception rolls back the transaction; the order is not persisted alone.

In real applications, the outbox repository can use <code>JdbcTemplate</code>, Spring Data JDBC, or JPA. What matters is that both operations participate in the same physical transaction. If they use two separate datasources or independent transaction managers, a standard <code>@Transactional</code> annotation does not provide atomicity between them.

Do not send over RSocket directly inside <code>createOrder</code>. The method only persists the data and the intent to emit the event. The relay handles sending after the transaction commits.

## 6. Relay Sending Events Over RSocket

The relay reads committed outbox rows, builds an event envelope, and sends it to the consumer. With RSocket, request-response can be used to receive a business acknowledgement:

~~~java
public record EventEnvelope(
    UUID eventId,
    String aggregateType,
    String aggregateId,
    long sequence,
    String eventType,
    int schemaVersion,
    JsonNode payload
) {}

public record DeliveryAck(
    UUID eventId,
    String status
) {}
~~~

Sending an event:

~~~java
Mono<DeliveryAck> send(EventEnvelope event) {
    return requester
        .route("events.consume")
        .data(event)
        .retrieveMono(DeliveryAck.class);
}
~~~

The <code>events.consume</code> route is an application-defined route on the consumer. The <code>DeliveryAck</code> response is also an application-defined contract. The consumer should return a successful ACK only after the transaction writing its inbox and updating business data has committed.

Both sides need compatible encoders/decoders for <code>EventEnvelope</code> and <code>DeliveryAck</code>, such as JSON with matching schema versions. Composite Metadata can carry routing, tracing, and authentication; never put credentials inside the event payload.

Do not treat completion of the client-side `Mono` or an open socket as proof that the consumer saved the data. Only an application acknowledgement per contract confirms the consumer processed to the expected business level.

### Why not use Fire-and-Forget for critical outbox events?

RSocket Fire-and-Forget uses `REQUEST_FNF` frames and produces no response. By protocol, FNF is best-effort; the responder might fail to process the message if SETUP is rejected, a frame is malformed, or another issue occurs. The sender receives no application acknowledgement indicating whether the consumer committed data.

Therefore:

- Use request-response if the relay needs confirmation that the consumer processed and committed.
- FNF can be used for telemetry or droppable notifications when best-effort is acceptable.
- If streaming events, request-stream/channel can be used, still requiring application-layer ACKs, cursors, retries, and persistence.

Even request-response does not create exactly-once. If the consumer commits and the response is lost on the network, the relay does not know for sure whether the transaction completed and may resend. The consumer must be idempotent.

## 7. Claiming Outbox Rows and Safe Retries

Polling relays typically run in batches. With multiple relay instances, they must claim rows to avoid processing the same record concurrently. With PostgreSQL, <code>FOR UPDATE SKIP LOCKED</code> can select rows not yet claimed by another instance.

Recommended workflow:

1. Open a short transaction to select a batch of due rows.
2. Set status to `IN_PROGRESS`, lease owner, and lease expiry.
3. Commit the claim transaction.
4. Send messages over RSocket outside the database transaction.
5. Upon receiving an ACK with matching event ID, update status to `PUBLISHED` and `published_at`.
6. On timeout or error, increment `attempts` and set `next_attempt_at` with backoff.
7. If the process stops, the lease expires so another instance can reclaim the row.

Do not hold database locks while awaiting network responses. Leases enable recovery when a relay crashes; they do not prevent duplicates if the relay sent successfully and died before recording `PUBLISHED`.

Pseudocode for the send step:

~~~java
void publishClaimed(OutboxEvent event) {
    EventEnvelope envelope = mapper.toEnvelope(event);

    requester.route("events.consume")
        .data(envelope)
        .retrieveMono(DeliveryAck.class)
        .timeout(Duration.ofSeconds(5))
        .subscribe(
            ack -> {
                if (ack.eventId().equals(event.eventId())
                        && "COMMITTED".equals(ack.status())) {
                    outbox.markPublished(event.eventId());
                } else {
                    outbox.scheduleRetry(
                        event.eventId(), "Unexpected acknowledgement"
                    );
                }
            },
            error -> outbox.scheduleRetry(
                event.eventId(), sanitize(error)
            )
        );
}
~~~

This is an outline of the relay flow; in production, status updates and concurrency limits must be managed by a controlled worker lifecycle. Never spawn unbounded subscriptions per row. Use batch sizes, concurrency caps, timeouts, retry policies, and shutdown hooks to drain or yield leases cleanly when stopping.

### Backoff and failure states

Retries should use exponential backoff with jitter—for example, stepping 1s, 2s, 4s, 8s up to a cap. Jitter prevents many relays from retrying simultaneously when a peer recovers.

When retry attempts are exhausted:

- Move the row to `DEAD` or route to a dead-letter workflow.
- Record error codes and diagnostics with credentials stripped.
- Emit metrics and alerts.
- Allow operators to replay once the root cause is resolved.
- Never delete rows merely because sending failed.

Distinguish transient errors—such as timeouts, connection resets, and peer unavailable—from permanent errors like unsupported schemas or invalid events. Infinitely retrying permanent errors wastes load and hides data issues.

## 8. Inbox and Consumer Idempotency

The outbox relay may send the same event multiple times. This happens when the consumer committed but the ACK was lost, the relay timed out and retried, or the relay crashed before marking the row sent.

The consumer must store processed message IDs. An inbox table has a unique key on consumer and event ID:

~~~sql
CREATE TABLE inbox_message (
    consumer_name VARCHAR(100) NOT NULL,
    message_id UUID NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, message_id)
);
~~~

When receiving an event, the consumer executes within one transaction:

1. Insert <code>(consumer_name, message_id)</code> into inbox.
2. If the insert produces no row because the key already exists, the event was already processed; return a duplicate ACK.
3. If the insert succeeds, update business data.
4. Commit both inbox and business update.
5. Only after commit, return ACK to the relay.

PostgreSQL and JDBC example:

~~~java
@Service
public class InventoryEventService {

    private final JdbcTemplate jdbc;
    private final InventoryRepository inventory;

    @Transactional
    public DeliveryAck handle(EventEnvelope event) {
        int inserted = jdbc.update("""
            INSERT INTO inbox_message (consumer_name, message_id)
            VALUES (?, ?)
            ON CONFLICT (consumer_name, message_id) DO NOTHING
            """,
            "inventory-service",
            event.eventId()
        );

        if (inserted == 0) {
            return new DeliveryAck(event.eventId(), "DUPLICATE");
        }

        OrderCreated order = decodeOrderCreated(event.payload());
        inventory.reserve(order.orderId(), order.total());

        return new DeliveryAck(event.eventId(), "COMMITTED");
    }
}
~~~

RSocket handler calling the transactional service:

~~~java
@Controller
public class InventoryRSocketController {

    private final InventoryEventService eventService;

    public InventoryRSocketController(
            InventoryEventService eventService) {
        this.eventService = eventService;
    }

    @MessageMapping("events.consume")
    Mono<DeliveryAck> consume(EventEnvelope event) {
        return Mono.fromCallable(() -> eventService.handle(event))
            .subscribeOn(Schedulers.boundedElastic());
    }
}
~~~

The example controller offloads blocking JDBC work to `boundedElastic`. The transactional service is a separate bean invoked through a Spring proxy; when the synchronous method returns, the interceptor has finished committing before the controller emits the ACK. If commit fails, the exception propagates as an RSocket error instead of a success ACK.

If the consumer uses R2DBC, use a reactive repository/`DatabaseClient` and reactive transaction manager within the same Reactor pipeline. Never mix blocking JDBC and R2DBC transactions expecting them to join the same transaction automatically.

## 9. Lost ACK After Consumer Commit

An important scenario:

1. Relay sends event ID `E-100`.
2. Consumer inserts into inbox, updates inventory, and commits.
3. Consumer sends ACK.
4. Connection drops before the relay receives the ACK.
5. Relay cannot distinguish a lost ACK from an unprocessed consumer, so it retries `E-100`.
6. Consumer hits the inbox unique conflict, skips the business update, and returns ACK `DUPLICATE`.
7. Relay marks the outbox row confirmed.

The result is that a message may be transmitted multiple times while the business effect is applied only once within the consumer's transaction.

~~~text
Relay                         Consumer
  |                               |
  |---- event E-100 ------------->|
  |                               | BEGIN
  |                               | INSERT inbox E-100
  |                               | UPDATE inventory
  |                               | COMMIT
  |<--- ACK COMMITTED ------------|
  X ACK lost on network           |
  |                               |
  |---- retry E-100 ------------->|
  |                               | INSERT inbox -> duplicate
  |<--- ACK DUPLICATE ------------|
  |                               |
  | mark outbox PUBLISHED         |
~~~

This is at-least-once delivery combined with idempotent processing. You can achieve an effectively-once business effect within properly designed transactions and idempotency keys, but you should not advertise end-to-end exactly-once across multiple independent systems.

## 10. Preserving Event Ordering

Many business workflows require ordered event processing. For example, <code>OrderCreated</code> must arrive before <code>OrderCancelled</code>. Sending order can become scrambled if multiple relays process rows for the same aggregate concurrently.

Ways to preserve ordering:

- Attach `aggregateId` and monotonically increasing `sequence` to each event.
- Claim and send sequentially per aggregate.
- Send the next sequence only after the previous sequence has been acknowledged.
- If using a partitioned broker, choose `aggregateId` as the message key so events of an aggregate land in the same partition.
- Consumer stores the last applied sequence and detects out-of-order arrivals.

Do not force the entire system onto a single sending thread just to maintain global ordering. Usually ordering is only needed within an aggregate or partition so concurrency remains available across aggregates.

If a consumer receives sequence 12 before sequence 11, it can buffer event 12 as pending, request replay of 11, or detect a gap and handle per policy. Never silently apply out-of-order events if business transformations are non-commutative.

## 11. Polling Publisher or CDC?

There are two common ways for a relay to read events from an outbox:

| Approach | How it works | When suitable |
| --- | --- | --- |
| Polling publisher | Worker queries the outbox table in batches by status. | Small or medium systems needing simple deployment and direct control. |
| Change Data Capture (CDC) | Connector reads the database transaction log and emits outbox changes. | High throughput, needing reduced polling load with existing CDC/broker infrastructure. |

With CDC, the Debezium Outbox Event Router can read changes from the outbox table and transform them into messages. Fields such as event ID, aggregate type, aggregate ID, and payload map to message key, headers, or value depending on configuration.

The schema example in Section 4 uses column names <code>event_id</code>, <code>aggregate_type</code>, and <code>aggregate_id</code>. Debezium has its own default column names for outbox tables; if keeping this custom schema, configure the Outbox Event Router mappings to match your column names. Alternatively, adopt the default column structure expected by the connector directly.

CDC does not eliminate consumer idempotency. Connectors, brokers, or downstream relays can still redeliver during offset recovery or errors. Consumers must still handle duplicates.

To route events into an RSocket service, a common architecture is:

~~~text
Database outbox
      |
      v
Debezium CDC
      |
      v
Message broker / durable log
      |
      v
RSocket gateway or consumer relay
      |
      v
RSocket request-response
      |
      v
Consumer service
~~~

CDC and polling are two alternative implementations of the outbox relay role. Avoid letting both publish from the exact same outbox table without explicit ownership and deduplication, as that creates two duplicate message streams.

## 12. Reactive Transactions with R2DBC

If the application uses R2DBC instead of JDBC/JPA, both the business row and outbox row can be written inside one reactive transaction. Spring uses <code>ReactiveTransactionManager</code> and Reactor Context to bind the database connection to the pipeline.

Example:

~~~java
@Service
public class ReactiveOrderService {

    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public ReactiveOrderService(
            OrderRepository orders,
            OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public Mono<UUID> create(CreateOrder command) {
        return orders.save(Order.from(command))
            .flatMap(order -> {
                OrderCreated event = OrderCreated.from(order);
                return outbox.save(OutboxEvent.from(event))
                    .thenReturn(order.id());
            });
    }
}
~~~

This code is safe only when both repositories share the same R2DBC `ConnectionFactory` and reactive transaction manager. Database operations must reside within the same reactive pipeline and Reactor Context.

Never call an RSocket peer or message broker inside a reactive database transaction. The transaction should enclose only the local database operations that must commit atomically. Only after the transaction pipeline completes does the separate relay send the event.

Never mix imperative and reactive transaction models:

- JDBC/JPA typically uses <code>PlatformTransactionManager</code> with thread-bound transactions.
- R2DBC uses <code>ReactiveTransactionManager</code> with Reactor Context-bound transactions.
- A reactive <code>@Transactional</code> method must return a Publisher such as `Mono` or `Flux`.
- Never call blocking JDBC inside a reactive transaction expecting JDBC to join the R2DBC transaction automatically.

<code>TransactionalOperator</code> can be used to explicitly scope a reactive transaction when annotations are undesirable.

## 13. What Outbox Does Not Solve for You

Transactional Outbox guarantees that source data and the intent to emit an event commit together. It does not automatically solve every distributed workflow challenge:

- Consumers still need idempotency and an inbox.
- Events can still arrive late or duplicated.
- Ordering still needs to be designed per aggregate/partition.
- Event schemas require versioning and compatibility rules.
- Permanent failures need dead-letter handling and replay procedures.
- Workflows spanning multiple services and databases require Sagas or compensating workflows.
- The outbox needs retention, archiving, and cleanup to avoid unbounded table growth.
- Sensitive payloads require access controls, encryption, and retention policies.

Outbox does not turn a chain of transactions across multiple services into a single global ACID transaction. Each service still commits its own data and emits subsequent events; a Saga coordinates steps and compensating actions when a step fails.

## 14. Observability and Operations

Track the following metrics:

| Metric | Meaning |
| --- | --- |
| Outbox pending count | Number of events waiting to be sent. |
| Oldest pending age | Age of the oldest waiting event; helps detect stalled relays. |
| Publish attempts | Retry counts per event or time interval. |
| Publish/ACK latency | Time from claiming to receiving application ACK. |
| Duplicate inbox count | Number of times consumers received already-processed events. |
| Dead event count | Number of events needing manual intervention. |
| Sequence gap count | Number of aggregates with missing or out-of-order events. |
| Lease expiry count | Number of rows reclaimed after a worker stopped. |

Logs should include event ID, aggregate ID, event type, sequence, relay instance, and correlation ID. Never log RSocket credentials, access tokens, or raw payloads containing sensitive data.

Set alerts when pending age exceeds business thresholds, `DEAD` counts rise, or ACK latency stretches out. Define runbooks for checking consumers, connections, schemas, retries, and replaying specific events.

## 15. Testing Failure Points

Happy-path testing is insufficient. Actively inject failures at boundaries between commit, send, and acknowledgement:

| Scenario | Expected verification |
| --- | --- |
| Business insert succeeds, outbox insert fails | Both roll back. |
| Transaction rolls back | No outbox row exists for the relay to publish. |
| Transaction commits, process stops before relay sends | Event remains and is sent after relay recovers. |
| Consumer unavailable | Outbox stays pending/retry; not marked published. |
| Consumer commits, ACK lost | Relay resends; inbox rejects duplicate; business effect runs once. |
| Relay crashes after ACK before marking published | Event may be resent; consumer handles idempotently. |
| Multiple relays running | Do not claim the same row concurrently within a valid lease. |
| Out-of-order event arrives | Sequence gap detected and handled per policy. |
| Unsupported event schema | Does not retry infinitely; moves to DEAD and alerts. |
| Consumer transaction rolls back | No committed inbox marker and no partial business update. |

In integration tests, use a real test database or Testcontainers to verify unique constraints, transaction rollbacks, row claiming, and crash behavior. Test RSocket request-response with timeouts to simulate cases where the consumer commits yet the ACK does not reach the relay.

## 16. Implementation Checklist

- [ ] Write business state and outbox row in the same database transaction.
- [ ] Generate stable event IDs and aggregate sequences.
- [ ] Never make network calls while a database transaction is open.
- [ ] Choose polling relay or CDC and define clear ownership.
- [ ] Claim rows with leases to support multiple relays.
- [ ] Send via RSocket request-response if application ACK is needed.
- [ ] Mark `PUBLISHED` only when ACK has matching event ID and valid status.
- [ ] Use retries with backoff, jitter, timeout, and dead-letter handling.
- [ ] Create inbox unique key and update business state in the same transaction on the consumer.
- [ ] Preserve ordering per aggregate if business logic requires it.
- [ ] Monitor outbox lag, duplicates, retries, ACK latency, and dead events.
- [ ] Test rollbacks, crashes, timeouts, duplicates, and replays.

## 17. Key Takeaways

- Dual-write occurs when one operation must update a database and send a message to another system.
- Sending before commit can emit events for rolled-back data; sending after commit can lose events if the process stops before sending.
- Transactional Outbox writes business state and events in the same transaction, then a relay sends committed events.
- RSocket Fire-and-Forget is best-effort with no application response; use request-response when business ACK is needed.
- Request-response does not guarantee exactly-once: ACKs can be lost after the consumer commits.
- An inbox with unique message ID and business updates in one transaction lets consumers handle duplicates safely.
- Outbox relays typically provide at-least-once delivery; idempotency creates an effectively-once business effect within the designed scope.
- Use aggregate sequences and partition keys to preserve ordering when needed.
- Polling publishers and CDC/Debezium are two common ways to relay an outbox.
- With R2DBC, use a reactive transaction manager and keep all database operations in the same Reactor Context.
- Outbox does not replace Sagas when business workflows coordinate multiple transactions across multiple services.

## References

- [Pattern: Transactional Outbox — microservices.io](https://microservices.io/patterns/data/transactional-outbox.html)
- [Transactional outbox pattern — AWS Prescriptive Guidance](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)
- [Debezium — Outbox Event Router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html)
- [RSocket Protocol — Fire and Forget, Request Response](https://rsocket.io/about/protocol/)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework — Reactive Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
