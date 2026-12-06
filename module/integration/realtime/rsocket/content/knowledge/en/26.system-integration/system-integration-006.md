# Distinguishing Direct RSocket from Brokers for Storage and Replay

RSocket and message brokers both help system components exchange data asynchronously, yet they solve two different problems. **Direct RSocket** establishes a communication session between two peers to send requests, streams, or channels with low latency and flow control. A **message broker** receives messages from producers, stores or queues them according to configuration, and distributes them to consumers according to the broker's retention, acknowledgement, and replay policies.

The key point to remember is that RSocket is a communication protocol; it does not automatically become a durable message store. An RSocket connection may be active and transmit data very efficiently, but if a peer goes offline or the session is lost, the application has no history to replay unless it stores the data itself or forwards it into a storage system or broker. Brokers are designed to decouple when a producer sends from when a consumer processes, while providing message retention and replay according to each product's model.

## 1. Two Models Solving Two Different Needs

### Direct RSocket

A client opens a TCP or WebSocket connection to an RSocket server. Both peers can exchange request-response, fire-and-forget, request-stream, or request-channel interactions over that session. A single connection can multiplex many streams and use backpressure to regulate the volume of in-flight payloads.

```text
Client  ───── RSocket connection ───── Server
          request / response
          stream / channel
```

This model fits when both sides need direct communication, immediate interaction, and are typically online together. The server can process requests, return responses, or emit real-time data. If messages must survive after the session ends, the application must separately persist them to a database, log, or broker.

### Message Broker

A producer sends messages to a broker. The broker takes responsibility for storing or queuing them per configuration, and consumers then read messages independently of when the producer sent them.

```text
Producer ─────> Broker ─────> Consumer A
                  │
                  ├─────────> Consumer B
                  │
                  └─────────> Consumer C
```

Consumers can go offline for a period of time and later read messages still within retention or the queue. A broker can also distribute messages to multiple consumers, load-balancing across consumer groups or queue subscriptions. Durability and replay capabilities depend on the broker type, replication configuration, retention, acknowledgements, and how consumers manage offsets.

## 2. Comparing Direct RSocket and Brokers

| Criterion | Direct RSocket | Message Broker |
|---|---|---|
| Primary goal | Bidirectional, real-time communication, requests, and streams | Storing, buffering, and distributing messages across components |
| Connection | Peers hold a TCP/WebSocket session | Producers/consumers connect to the broker independently |
| Latency | Usually low once the connection is open | Adds a hop and broker read/write cost; in return, producers need not wait for consumers to be online |
| Default storage | No durable message log provided by the protocol | Can persist queues or logs per broker configuration |
| Offline consumer | Does not automatically store messages for later reading | Messages can wait in a queue/log within the retention window |
| Replay | No arbitrary business replay; Resumption only recovers a session within session limits | Can re-read by offset, replay logs, or requeue depending on the broker |
| Fan-out | Server must manage subscriptions and emit to connected peers | Broker supports routing, topics, queues, or consumer groups |
| Flow control | Reactive Streams and RSocket `REQUEST_N` for streams/channels | Brokers have prefetch, credits, consumer lag, or their own flow control mechanisms |
| Acknowledgement | Depends on interaction and application contract | ACK/offset/commit per broker semantics |
| Ordering | Per stream and application session handling | Per partition, queue, or broker ordering guarantee |
| Recovery | Reconnect/Resumption, after which the application decides where to continue | Consumers can re-read unacked messages or resume from a saved offset |
| Best fit | Direct interaction, real-time UI, command-response, live sessions | Background jobs, multi-system integration, event fan-out, offline consumers, replay |

Neither choice is superior in every scenario. Choose based on latency requirements, disconnect tolerance, retention, consumer count, and processing acknowledgement needs.

## 3. RSocket Does Not Automatically Persist Messages for Replay

RSocket transmits payloads over a connection and provides various interaction models. The protocol does not require the server to write every payload to a database or durable log. When a connection closes, streams may terminate, and messages not saved by the application may be unrecoverable.

Interaction models have different semantics:

| Interaction | What is confirmed? | What is not automatically guaranteed? |
|---|---|---|
| Request-response | Client receives one response payload or an error | Does not automatically guarantee the response was sent only after a business transaction committed; the application must design the ACK point |
| Fire-and-forget | Requester sends a payload without waiting for a business response | No confirmation that the responder saved or processed it successfully |
| Request-stream | Responder emits multiple payloads per requester demand | Does not automatically save stream history for new consumers to read from the start |
| Request-channel | Both sides send multiple payloads in the same interaction | Does not automatically save input/output for replay after session loss |

Example client sending fire-and-forget:

```java
Mono<Void> sent = requester
    .route("metrics.publish")
    .data(new MetricEvent("device-01", 72.5))
    .send();
```

`send()` completes per the API's send contract, not as a business acknowledgement that the server persisted the metric to durable storage. If the metric must not be lost, route it through a durable write path with an appropriate confirmation mechanism.

## 4. Request-Response Can Return a Business ACK, But Must Define It Clearly

With request-response, the server can return an acknowledgement DTO:

```java
public record PublishEventRequest(
    String eventId,
    String eventType,
    String payload
) {}

public record PublishAck(
    String eventId,
    String status
) {}
```

```java
@Controller
class EventController {

    private final EventService eventService;

    EventController(EventService eventService) {
        this.eventService = eventService;
    }

    @MessageMapping("events.publish")
    Mono<PublishAck> publish(@Payload PublishEventRequest request) {
        return eventService.persist(request)
            .thenReturn(new PublishAck(request.eventId(), "PERSISTED"));
    }
}
```

In this example, `PERSISTED` should only be returned after `eventService.persist(...)` completes with the durability semantics promised by the system. If the handler returned `ACCEPTED` immediately after placing it in an in-memory queue, the client must not interpret that as durably persisted. The ACK status name must state precisely what occurred.

Even when the server commits and the response is lost, the client still may not know the outcome. Therefore, important write requests should include an `eventId`/idempotency key and a status lookup route or deduplication mechanism on resend.

## 5. Brokers Provide Retention and Replay Under Their Own Models

Not all brokers store and replay messages the same way. Distinguish two common groups:

### Log-Based Broker

A log-based broker like Apache Kafka appends records sequentially into partitions. Records are retained by retention time/size or compaction policy. A consumer group reads by offset and stores its committed position. Consumers can reset offsets or create a new consumer group to re-read records still within retention.

```text
Partition log:
offset 0 ── event A
offset 1 ── event B
offset 2 ── event C
offset 3 ── event D
             ↑
       consumer offset = 2
```

Consumers can resume from the committed offset or re-read from an earlier offset if policy permits. Replay does not mean the broker automatically makes re-running side effects safe; consumers need idempotency because records may be processed again.

### Queue-Based Broker

A queue-based broker like RabbitMQ typically holds messages in a queue until a consumer ACKs or the message is handled per queue policy. If a consumer disconnects before ACKing, the message can be requeued and redelivered. A dead-letter exchange/queue can receive rejected or expired messages per configuration.

Queue-based delivery usually serves competing consumers: one message is delivered to one consumer in the group at a time per queue semantics. To deliver one event to multiple systems simultaneously, fan out via exchanges/topics and corresponding queues/subscriptions.

### Check Actual Configuration

Replay capability depends at least on:

- Whether messages are persisted to disk or held only in memory.
- Replication and write acknowledgement levels.
- Retention time/size or queue TTL.
- ACK, offset commit, requeue, and dead-letter policies.
- Whether consumer groups/subscriptions maintain independent read states.
- Whether the broker deletes messages after ACK or retains them in a log.

Do not say “using a broker guarantees zero message loss.” A broker only provides the guarantees that have been configured; the application must define appropriate durability, replication, acknowledgement, and retention levels.

## 6. Replay Differs from Retry and RSocket Resumption

These three concepts solve different problems:

| Concept | Meaning |
|---|---|
| Retry | Re-sending an operation/request after an error; requires error classification and idempotency to avoid duplicate side effects |
| Replay | Re-reading stored messages/events from a log, queue, or history store by cursor/offset |
| RSocket Resumption | Continuing an interrupted RSocket session using session state and frame buffers still retained within configured limits |

RSocket Resumption is not a durable event log. It can help a peer resume a session and receive frames still held in the resume state, but it does not provide arbitrary retention, independent consumer groups, or the ability for a new consumer to read business history. If session state or the resume buffer is gone, the application still needs to reconnect and recover from its own durable cursor/store.

Broker replay is also not retrying an RPC request. Replay generally re-emits stored events to consumers; retrying invokes an operation again and can produce new side effects if not idempotent.

## 7. When Should You Use Direct RSocket?

Choose direct RSocket when two peers need immediate exchange and the outcome depends on an active communication session:

- A UI needs low-latency request-response calls to the backend.
- The server pushes real-time status to connected clients.
- Two services need a request-channel for continuous bidirectional data exchange.
- A working session carries transient state, such as device control or live task coordination.
- The client needs demand-based backpressure instead of continuous polling.

Example client reading an order directly:

```java
Mono<OrderView> order = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class);
```

The server can expose a status stream:

```java
@MessageMapping("orders.{orderId}.watch")
Flux<OrderEvent> watch(@DestinationVariable String orderId) {
    return orderService.watch(orderId);
}
```

If the client disconnects, that session's subscription ends or must be recovered according to application policy. If the client must receive every event even while offline, a direct stream alone is insufficient; persist events and let the client resume from a cursor or use a broker.

## 8. When Should You Use a Broker?

Choose a broker when producers and consumers do not need to be online at the same time, or when the system must store messages for later processing:

- Background jobs that can run seconds or minutes later.
- Integrating multiple systems without coupling the producer to every consumer.
- Multiple independent consumers needing the same event.
- Consumers that may stop for deployments or maintenance.
- Needing event replay to rebuild projections, rerun pipelines, or investigate incidents.
- Buffering traffic spikes when producers temporarily outpace consumers.
- Needing retries, dead-lettering, and poison-message management at the message delivery layer.

For example: the order service emits `OrderCreated`; warehouse, invoicing, and notification systems process it independently. The broker retains the event per retention/queue policy so each consumer progresses at its own pace. The order service does not need to open a direct RSocket stream to every receiving system.

## 9. Combining RSocket and Brokers in One Architecture

In many systems, the right solution is to use both:

- RSocket serves real-time interactions between clients and edge/application services.
- A database/outbox or broker stores events requiring durable processing.
- The broker distributes events to downstream systems.
- RSocket returns ACKs or streams live status directly to online clients.

```mermaid
flowchart LR
    C[Mobile / Web client] <-->|RSocket request / stream| E[Edge service]
    E -->|DB transaction| DB[(Business DB + Outbox)]
    DB -->|Outbox relay| B[(Message broker)]
    B --> W[Warehouse consumer]
    B --> I[Invoice consumer]
    B --> N[Notification consumer]
    E -->|RSocket response / live update| C
```

For example, a client submits an order request via RSocket. The server authenticates, validates the request, and writes the order and an outbox record in the same transaction. Once the transaction commits, a relay sends `OrderCreated` to the broker. The server can return `PERSISTED` to the client after commit. Warehouse, invoicing, and notification consume the event independently; if one consumer is offline, the broker holds the event per retention/queue policy.

This design avoids committing the database and directly calling multiple external systems in the same request, only to deal with cascading ambiguous timeouts.

## 10. Transactional Outbox Connecting Database and Broker

If an application writes to the database and sends to a broker in two independent operations, a failure window exists:

1. The database transaction commits.
2. The application crashes before publishing to the broker.
3. The business state exists, yet the event was never emitted.

Transactional Outbox closes this dual-write gap by saving the business change and the outbox record in the same transaction:

```sql
BEGIN;

INSERT INTO orders(order_id, customer_id, status)
VALUES ('ORD-1001', 'CUS-01', 'CREATED');

INSERT INTO outbox(event_id, aggregate_id, event_type, payload, created_at)
VALUES ('EVT-9001', 'ORD-1001', 'OrderCreated', '{...}', CURRENT_TIMESTAMP);

COMMIT;
```

A relay reads unpublished outbox rows, sends events to the broker, and marks delivery status upon acknowledgement. If the relay crashes after the broker receives the event but before marking the row, the event may be resent. Hence consumers still need deduplication by `event_id`.

Outbox guarantees that the business change and the intent to publish commit together; it does not automatically create exactly-once delivery across the database and broker.

## 11. Consumer Inbox/Dedup on Broker Redelivery

Brokers can often redeliver messages when a consumer crashes before ACKing or committing an offset. Consumers should use an inbox or deduplication table:

```sql
BEGIN;

WITH claimed AS (
    INSERT INTO processed_events(consumer_name, event_id, processed_at)
    VALUES ('warehouse', 'EVT-9001', CURRENT_TIMESTAMP)
    ON CONFLICT (consumer_name, event_id) DO NOTHING
    RETURNING event_id
)
UPDATE inventory_projection
SET pending_orders = pending_orders + 1
WHERE order_id = 'ORD-1001'
  AND EXISTS (SELECT 1 FROM claimed);

COMMIT;
```

The example uses PostgreSQL syntax. The `claimed` CTE returns a row only when the event ID has not been processed yet; the projection updates only if the insert succeeded. The inbox record and projection update live in the same transaction so a crash cannot leave “marked processed without updating projection” or vice versa. Only after commit does the consumer ACK the message or commit the offset per broker semantics.

In real consumer code, check the number of updated projection rows. If the aggregate does not exist or the update condition is unmet, roll back the transaction or route the event to error handling; never commit the inbox record as if the event were applied successfully.

Dedup retention must outlast how long the broker can replay messages and the operational replay window. Deleting inbox records too early allows an old replay to trigger side effects again.

## 12. Distinguishing RSocket ACKs from Broker ACKs

An ACK carries meaning specific to the layer that emitted it:

| ACK | What it can confirm | What should not be inferred |
|---|---|---|
| RSocket request-response | Responder produced a response per the application contract | Do not assume the database committed if the handler returns too early |
| RSocket `send()`/FNF completion | Requester completed the send operation per the API | Does not mean the responder processed or durably stored it |
| Application ACK `PERSISTED` | Server guarantees data was persisted per application definition | Does not mean all downstream consumers have processed it |
| Broker producer ACK | Broker acknowledged the message per durability/replication settings | Does not mean consumers have processed it |
| Consumer ACK/offset commit | Broker may treat the message/offset as confirmed by the consumer | Does not mean external side effects finished unless the consumer commits after side effects |

Use specific ACK names such as `RECEIVED`, `ACCEPTED`, `PERSISTED`, `PUBLISHED`, or `PROCESSED`. Document the exact moment each ACK is emitted and its corresponding durability condition.

## 13. Fan-Out, Competing Consumers, and Replay

Brokers support multiple distribution models:

- **Competing consumers**: multiple instances consume one queue/group to share load; each message is processed by one consumer in the group per broker semantics.
- **Fan-out/pub-sub**: multiple independent subscriptions or queues receive the same event.
- **Log consumers**: multiple consumer groups read the same log while maintaining separate offsets, so each group can process history independently.

Direct RSocket can also fan out to multiple online clients by having the server maintain subscriptions and emit data to each peer. However, the server must manually manage the subscriber list, backpressure, buffers, lifecycle, and offline-subscriber behavior. RSocket does not automatically create a durable queue per client.

If offline clients must catch up on events after logging back in, provide a cursor/offset or subscription ID backed by a durable store/broker. Never hold an in-memory `Flux` and treat it as replayable history.

## 14. Backpressure Does Not Replace Persistence

RSocket `REQUEST_N` throttles how many payloads a responder may emit based on requester demand. That prevents slow consumers from being flooded indefinitely if the source supports backpressure. However:

- Backpressure does not write messages to disk.
- Backpressure does not retain messages while a client is offline.
- Backpressure does not provide replay after session loss.
- Backpressure does not balance load or buffer messages for other consumers.

Brokers also have their own flow control, such as prefetch in queue brokers or consumer lag/partition fetch in log brokers. Flow control limits how many messages are in flight or read at once; retention and persistence are separate mechanisms.

If producers outpace consumers, a broker can accumulate a backlog within its storage and retention limits. Systems must monitor queue depth/consumer lag and alert when backlogs grow for too long.

## 15. Ordering and Partitions During Replay

An RSocket stream preserves emission order within a single stream at the protocol level, yet if the application processes concurrently with `flatMap`, business completion order can differ from input order. With brokers, ordering is usually guaranteed within a queue or partition, not necessarily across an entire topic.

If ordering per aggregate is required—such as all events for one order—use `orderId` as the partition key or appropriate routing key. When consumers run concurrently, events for the same aggregate must pass through a sequential pipeline or carry sequence/version numbers to detect out-of-order arrivals.

Replays can reintroduce older events after newer ones if a consumer resets offsets or processes multiple partitions concurrently. Handlers should check sequence/version and apply only valid state transitions.

## 16. Handling Poison Messages, Retries, and Dead Letters

A broker decouples sending from processing, but a permanently failing message can be redelivered repeatedly and block a queue or partition. Classify consumer errors:

- Transient errors: retry with backoff, cap attempts, and do not hold the message indefinitely.
- Permanent data/schema errors: route to a dead-letter queue/topic along with the failure reason.
- Dependency errors: pause/throttle the consumer or retry in a controlled manner.
- Unknown-outcome errors after side effects: use idempotency/inbox and status lookups.

A dead-letter queue is not a place to forget messages. Maintain observability, data repair procedures, selective replay, and audit trails of who triggered replays. Before replaying, ensure consumers deduplicate so old side effects do not recur.

Direct RSocket has no built-in protocol-level DLQ. If failed requests must be retained for later processing, the server must write the request/error to a store or broker and provide the corresponding administrative workflow.

## 17. Example Architecture Choices by Requirement

| Requirement | Typical Fit | Rationale |
|---|---|---|
| UI needs to watch live order status changes | RSocket request-stream | Client is online and needs live updates |
| Create an order and know whether it committed | RSocket request-response + idempotency | Return application ACK after commit; retry safely with key |
| Emit `OrderCreated` to warehouse, invoicing, and notifications | Outbox + broker | Multiple independent consumers needing persistence and distribution |
| Consumer may be offline for several hours | Broker with suitable retention/queue | Messages wait while the consumer is offline |
| Devices send high-rate telemetry; dashboard only needs latest state | RSocket stream or channel + sampling/aggregation; persist raw separately if needed | Optimizes real-time delivery; full history must be stored separately |
| Need to rebuild projections from event history | Log broker or event store | Provides cursors/offsets and historical replay |
| Device control command needing execution confirmation | RSocket request-response with operation ID, or broker command workflow | Needs business ACK, status lookup, and dedup |
| One service needs to call another immediately for data | RSocket request-response or HTTP/gRPC depending on system | No need to add a broker without storage/buffering/replay requirements |

## 18. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating an RSocket connection as a message queue | Messages are lost when peers go offline or sessions expire | Persist to database/broker if deferred delivery is required |
| Treating `send()` as server-processed | Client does not know if the event was saved | Use an appropriate application ACK or broker producer acknowledgement |
| Treating Resumption as history replay | Cannot recover data outside the resume session/buffer | Use cursors/offsets and a durable store |
| Using a broker without enabling proper durability/replication | Broker can lose data on machine failure or misconfiguration | Define durability SLA and verify actual configuration |
| Committing offsets before side effects | Crashes can lose side effects even though the message is marked processed | Atomically commit side effects and inbox, then ACK/commit offset |
| Retrying consumers without dedup | Side effects happen multiple times | Inbox/event ID/idempotency key |
| Using one queue for many consumers expecting every consumer to get a copy | Only one consumer in the group receives each message | Use fan-out subscriptions/queues or independent consumer groups |
| Using an RSocket stream for long-term offline consumers | No durable backlog for the client | Broker/event log or database cursor |
| Replaying the entire log into production uncontrollably | Traffic spikes and duplicate side effects | Replay into a dedicated consumer, throttle, and deduplicate |

## 19. Selection and Operations Checklist

- [ ] Determine whether consumers must be online at the same time as producers.
- [ ] Determine whether messages must survive after the connection/session ends.
- [ ] Determine whether retention, replay, fan-out, and consumer groups are mandatory requirements.
- [ ] Distinguish request-response/FNF/stream/channel from queue/log delivery.
- [ ] Define application ACKs precisely at `ACCEPTED`, `PERSISTED`, or `PROCESSED`.
- [ ] If using a broker, configure persistence, replication, retention/TTL, ACKs, and dead-lettering appropriately.
- [ ] Use an outbox to bridge database transactions with broker publishing when avoiding dual-writes.
- [ ] Use inbox/dedup/idempotency to handle redeliveries or replays.
- [ ] Choose partition/routing keys according to ordering requirements.
- [ ] Monitor consumer lag, queue depth, oldest message age, retries, and DLQs.
- [ ] Bound backlogs, replay rates, and consumer concurrency.
- [ ] Never confuse RSocket Resumption with durable replay.
- [ ] Test producer/consumer downtime, crashes after side effects before ACK, and duplicate replays.

Direct RSocket fits real-time communication between active peers; brokers fit messages that must be stored, distributed independently, and replayed later. RSocket Resumption recovers a session within the bounds of retained session state, whereas broker replay relies on messages persisted per retention/queue policies. In practical integration architectures, combining RSocket for direct interaction with an outbox and broker for durable work establishes a clean boundary between real-time experiences and reliable background processing.

## References

- [RSocket Protocol — Interaction Models and Resumption](https://rsocket.io/about/protocol/)
- [RSocket — Protocol Overview](https://rsocket.io/)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Apache Kafka — Design and Message Delivery](https://kafka.apache.org/documentation/#design)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/)