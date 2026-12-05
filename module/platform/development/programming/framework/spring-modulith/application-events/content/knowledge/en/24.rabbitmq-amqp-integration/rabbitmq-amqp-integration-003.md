# Queues

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events enable Spring Modulith modules to communicate via publishers and listeners. When events need to pass through RabbitMQ, a queue is where the broker holds messages so consumers can receive and process them at their own pace. Queue design affects load tolerance, data durability, processing order, retries, and recovery when consumers fail.

A queue does not itself decide which messages are sent to it. In RabbitMQ's AMQP 0-9-1 model, publishers send messages to an exchange; the exchange routes messages via bindings to one or more queues. Consumers subscribe to receive messages from queues. Understanding the three components—exchange, binding, and queue—is foundational to designing reliable event flows.

## 1. Queues in the RabbitMQ model

A queue is a storage area holding messages awaiting consumer processing. A queue has its own name, properties, and lifecycle. Messages enter a queue through exchange routing rules; consumers retrieve messages and confirm upon processing according to the acknowledgement policy.

A basic flow:

1. The publisher sends a message to an exchange.
2. The exchange evaluates the exchange type, routing key, and bindings.
3. RabbitMQ routes the message to matching queues.
4. The queue holds the message until a consumer receives and processes it.
5. The consumer sends an acknowledgement (ack) or negative acknowledgement (nack/reject).
6. The broker deletes acknowledged messages, or handles rejected messages according to the requeue/dead-letter configuration.

Components:

| Component | Responsibility | Example |
|---|---|---|
| Exchange | Receives messages from publishers and routes them | orders.events |
| Binding | Rule connecting an exchange to a queue | routing key orders.confirmed |
| Queue | Holds messages awaiting consumers | orders.confirmed.q |
| Publisher | Emits messages | Order module |
| Consumer | Receives and processes messages | Inventory service |

In a direct exchange, the routing key must match the binding key. A topic exchange supports patterns like **orders.*** or **orders.#**. A fanout exchange broadcasts messages to all bound queues. A headers exchange routes based on headers. The choice of exchange determines how messages reach queues; the queue determines how messages are stored and delivered to consumers.

An event can be routed to multiple queues so multiple consumers process it independently. For example, OrderConfirmed can go to Inventory, Billing, and Analytics queues. Each consumer has its own backlog, processing rate, and retry policy.

## 2. Queue naming and responsibility boundaries

Queue names should indicate the owning domain or consumer and the type of messages received. For example:

- **orders.fulfillment.q**: Inventory consumer receiving events related to order fulfillment.
- **orders.invoice.q**: Billing consumer receiving order events requiring invoicing.
- **orders.analytics.q**: Analytics consumer receiving order events.
- **orders.confirmed.dlq**: Quarantine location for messages that cannot be processed after the retry policy.

Avoid sharing one queue across all event types if they have different priorities, access permissions, processing speeds, or retention needs. One slow consumer can grow the shared queue's backlog and affect unrelated workloads.

Also avoid creating a separate queue for every single message without an independent need. Each queue adds topology, bindings, ACLs, metrics, alerts, retention, and operational overhead. Group queues by consumer or business workflow with shared processing requirements.

For multiple instances of the same consumer, instances typically consume from the same queue in a competing consumers model. RabbitMQ distributes messages among the consumers subscribed to that queue. If you want multiple independent systems to each receive a copy of a message, create a separate queue for each system and bind each queue to the exchange; multiple consumers reading from the same queue do not create a copy per consumer.

## 3. Queue declaration and properties

Queues can be declared proactively by the application or pre-created by infrastructure. Declarations typically include:

- Queue name.
- Durable or transient.
- Exclusive or not.
- Auto-delete or not.
- Additional arguments such as queue type, TTL, dead-letter exchange, max length, or priority.

Declaring an existing queue with the same properties is usually idempotent. However, if the application re-declares the same name with incompatible properties, the broker may reject it with a channel error such as **PRECONDITION_FAILED**. Therefore, queue names and configurations should be managed as part of the topology, not changed arbitrarily at runtime.

Agree on a single source of topology ownership. If the application declares queues, exchanges, and bindings itself, ensure all instances deploy the same configuration. If the platform team manages topology centrally, the application must declare the exact names and granted permissions.

## 4. Durable queues and persistent messages

Two concepts are frequently confused:

- **Durable queue**: the queue definition is preserved across broker restarts per RabbitMQ's storage mechanism.
- **Persistent message**: the message is marked persistent so the broker can store it durably per the corresponding mechanism.

A durable queue does not automatically make all messages inside it persistent. Conversely, a persistent message published to a transient queue does not make the queue survive a restart.

For business events requiring reliable delivery, usually evaluate simultaneously:

1. Whether the queue is durable.
2. Whether the message has persistent delivery mode.
3. Whether the publisher uses publisher confirms to know if the broker acknowledged receipt.
4. Whether the consumer sends acknowledgements after processing.
5. Whether the broker has storage and replication mechanisms suited to the data's criticality.

Durability does not equal an absolute guarantee of zero data loss. You must understand node configuration, storage, replication, disk alarms, backups, and how the broker confirms messages. A publisher confirm only confirms the broker handled the publish per its semantics; it does not prove the consumer completed business processing.

## 5. Choosing a queue type

RabbitMQ provides queue types with different characteristics and trade-offs. Choose based on durability, throughput, ordering, and operational requirements.

### Classic queue

A classic queue is the standard queue type for many basic use cases. It suits workloads that do not require quorum-level queue data replication. You can use a durable classic queue with persistent messages and publisher confirms, though node fault tolerance differs from quorum queues.

Do not rely on legacy mirrored classic queues for new architectures; RabbitMQ has removed classic queue mirroring from modern versions. If you need replicated queues and node fault tolerance, evaluate quorum queues.

### Quorum queue

A quorum queue is a Raft-based replicated queue type suited for critical messages requiring node fault tolerance. The queue requires a replica group and operates by quorum to maintain consistency.

Quorum queues are typically well-suited for business commands or events requiring durable storage and high recoverability. In return, replication introduces network, disk, and resource overhead; replica counts, node placement, and quorum must be designed appropriately.

Do not choose a quorum queue just because it has the word "quorum." Evaluate throughput, latency, message size, retention duration, queue count, and cluster operability. For reproducible messages or telemetry data where loss is acceptable per policy, classic queues may be more appropriate.

### Stream

RabbitMQ Streams is an append-only log message storage structure supporting replay and multiple independent consumer offsets. Streams have different semantics from traditional queues: consumers can re-read data by offset and messages are not removed from the log upon acknowledgement like in a standard queue.

If the requirement is distributing work to competing consumers and deleting messages after processing, traditional queues are usually more suitable. If historical replay, multiple independent consumers reading separately, or log-based retention are needed, evaluate Streams as a distinct model rather than treating it as an equivalent queue type.

## 6. Exclusive, auto-delete, and temporary queues

Queues can be declared with different lifecycles:

- **Exclusive queue** is only used by the owning connection and is typically deleted when the owning connection closes.
- **Auto-delete queue** is deleted after the last subscribed consumer disconnects, per broker conditions.
- **Server-named queue** lets the broker generate the name, useful for temporary queues or reply queues.

These properties fit reply-to, temporary RPC, or short-lived subscriptions. Do not use exclusive or auto-delete for business queues that must persist when the application restarts or when consumers are temporarily offline.

For temporary queues, define timeouts and behavior when the connection drops. If a reply arrives after the queue has been deleted, the publisher or requester needs clear timeout handling rules.

## 7. Bindings and routing messages into queues

Queues do not filter events by payload content themselves. Exchanges decide routing through bindings.

Example with a direct exchange:

~~~text
Exchange: orders.events
Binding key: orders.confirmed
Queue: orders.fulfillment.q
~~~

The publisher sends a message with routing key **orders.confirmed**. The direct exchange finds the matching binding key and places the message into the queue.

With a topic exchange, patterns can be used:

| Binding key | Match |
|---|---|
| orders.* | One segment after orders |
| orders.# | Zero or more segments after orders |
| orders.confirmed | Only this exact routing key |
| *.confirmed | Any single segment before confirmed |

A message can be routed to multiple queues if multiple bindings match. If no queue matches, the message may be discarded or returned to the publisher depending on the mandatory flag, alternate exchange, and configuration. For critical messages, design unroutable message handling and check publisher confirms along with return callbacks per client semantics.

## 8. Consumer acknowledgement

Acknowledgements tell the broker how far a consumer has processed a message. This is a core part of reliability.

Common modes:

- **Automatic acknowledgement at the RabbitMQ protocol level (autoAck=true):** the broker considers the message acknowledged immediately upon delivery to the consumer. If the consumer dies before finishing processing, the message can be lost from the queue.
- **Manual acknowledgement:** the consumer sends an ack after successful processing; if the connection closes before the ack, the broker can redeliver the message.
- **Negative acknowledgement (nack/reject):** the consumer rejects the message. Depending on the requeue flag and dead-letter configuration, the message can be returned to the queue or routed to a dead-letter exchange.

For business events, acknowledgement should occur after the consumer completes the work that must be protected. If the consumer updates the database and then acks, there is a failure window: the database commit succeeds but the ack is lost. The broker may redeliver the message. Therefore, consumers need idempotency to handle duplicates safely.

An ack does not create an atomic transaction between RabbitMQ and the application database. If you need to synchronize database state and recording that a message was processed, you can save the processed event ID in the same transaction as the business changes, and then ack after commit.

Watch out for a confusing mode name: Spring AMQP's **AUTO** does not mean the RabbitMQ protocol flag **autoAck=true**. With Spring AMQP AUTO, the listener container sends an ack when the listener completes successfully; if the listener throws an exception, retry/requeue behavior depends on the container and recoverer configuration.

## 9. Prefetch and in-flight message count

Prefetch limits the number of unacknowledged messages the broker can deliver ahead to a consumer. It affects how much work resides in consumer memory and how messages are distributed among consumers.

- A prefetch that is too large can cause one consumer to receive more messages than it can handle, increasing memory usage and wait times.
- A prefetch that is too small can reduce throughput when message processing has high latency.
- Prefetch should be chosen together with concurrency, consumer count, message size, and database/downstream capacity.
- When using multiple consumers, monitor message distribution to avoid one consumer holding too many unacked messages.

Prefetch is part of consumer-side backpressure. It does not limit total queue capacity and does not directly throttle publisher speed. To control the entire flow, combine consumer limits with admission control, publisher flow control, and backlog monitoring.

## 10. TTL, queue length, and overflow

RabbitMQ supports lifecycle and capacity limits for queues/messages.

### Message TTL and queue TTL

Message TTL specifies how long a message is allowed to stay in a queue. Expired messages can be dropped or dead-lettered depending on configuration. Queue TTL can cause a queue to auto-delete after a period of disuse per broker conditions.

Do not set a TTL shorter than the downstream outage duration that can be tolerated if the event must be delivered after the service recovers. TTL is a lifecycle policy, not a retry mechanism.

### Maximum length

A queue can limit the number of messages or total message bytes. When the limit is exceeded, behavior depends on the overflow policy:

- Drop the oldest messages (drop-head) to keep new messages.
- Reject new publishes (reject-publish), which can cause the publisher to receive a failure result depending on the confirmation mechanism.

For business events that must be preserved, carefully evaluate the overflow policy. Do not use drop-head without explicitly accepting the loss of old messages. Reject-publish must be detected by the publisher and handled via retries or alternative durable storage.

### Managing with policies

Properties such as TTL, dead-lettering, and max length can often be managed via RabbitMQ policies. Policies allow adjusting certain operational behaviors without modifying and redeploying the application. Immutable properties or the queue type still need to be declared accurately when creating the queue.

## 11. Dead-letter queues and retries

A dead-letter exchange (DLX) receives dead-lettered messages, such as when a consumer rejects/nacks without requeue, a message expires due to TTL, or a queue exceeds limits per applicable configuration.

A dead-letter queue (DLQ) helps quarantine unprocessable messages for investigation. It does not solve errors by itself and should not become an unmonitored dumping ground for messages indefinitely.

A typical topology includes:

- A primary queue receiving normal messages.
- A dead-letter exchange receiving dead-lettered messages.
- A dead-letter queue storing messages needing investigation or replay.
- A retry queue with TTL if a delay is needed before the next attempt.

Avoid immediately requeuing failing messages in a loop. That can create a hot loop, spiking CPU and logs while stalling queue progress. Use retries with backoff, bound the attempt count, and dead-letter after exceeding the threshold. When replaying, preserve the event ID and ensure consumer idempotency.

## 12. Example topology declaration with Spring AMQP

The following example declares a direct exchange, a primary quorum queue, a dead-letter exchange, a dead-letter queue, and bindings. Names and settings are illustrative and should be adapted to the environment's topology.

~~~java
@Configuration
class OrdersRabbitConfiguration {

    @Bean
    Declarables ordersTopology() {
        DirectExchange eventsExchange =
            new DirectExchange("orders.events");

        DirectExchange deadLetterExchange =
            new DirectExchange("orders.dlx");

        Queue ordersQueue = QueueBuilder
            .durable("orders.confirmed.q")
            .quorum()
            .deadLetterExchange("orders.dlx")
            .deadLetterRoutingKey("orders.confirmed.failed")
            .build();

        Queue deadLetterQueue = QueueBuilder
            .durable("orders.confirmed.dlq")
            .build();

        Binding ordersBinding = BindingBuilder
            .bind(ordersQueue)
            .to(eventsExchange)
            .with("orders.confirmed");

        Binding deadLetterBinding = BindingBuilder
            .bind(deadLetterQueue)
            .to(deadLetterExchange)
            .with("orders.confirmed.failed");

        return new Declarables(
            eventsExchange,
            deadLetterExchange,
            ordersQueue,
            deadLetterQueue,
            ordersBinding,
            deadLetterBinding
        );
    }
}
~~~

The example requires corresponding Spring AMQP imports such as org.springframework.amqp.core.* and org.springframework.context.annotation.*. Declaring a primary queue referencing a DLX does not replace declaring the target exchange and queue; the example declares both required exchanges and bindings.

Declaring topology via beans only takes effect if the application has permissions to create topology and RabbitAdmin is configured to declare it. If topology is platform-managed, use the exact provisioned names and properties rather than letting multiple applications compete to manage the same resources.

## 13. Consumers with Spring AMQP

A listener can subscribe directly to a queue using **@RabbitListener**:

~~~java
@Component
class OrderConfirmedConsumer {

    private final OrderFulfillmentService fulfillment;

    OrderConfirmedConsumer(OrderFulfillmentService fulfillment) {
        this.fulfillment = fulfillment;
    }

    @RabbitListener(queues = "orders.confirmed.q")
    public void handle(OrderConfirmed event) {
        fulfillment.start(event.orderId());
    }
}
~~~

Spring AMQP's listener container manages message reception and acknowledgement according to the configured acknowledgement mode. With the common AUTO mode, the container acknowledges when the listener finishes successfully and handles exceptions per the requeue/retry configuration. Configure retry, recoverer, and dead-lettering explicitly; do not rely on unverified default behavior in the running version.

If using manual acknowledgement, the listener or adapter must ack/nack at the right moment. Do not ack before protected business work completes. Also do not hold unacked messages too long without bounding concurrency or prefetch, as that can reduce distribution capacity and increase memory pressure.

## 14. Idempotency and processing order

RabbitMQ can redeliver messages when a consumer loses connection before acknowledging. Therefore, consumers must assume a message can be received multiple times.

A common approach is writing the event ID to a processed_events table with a unique constraint in the same transaction as business changes. If the event ID already exists, the consumer knows the event was already processed and can ack without repeating side effects. For external APIs, use an idempotency key if the API supports it.

Processing order must be evaluated separately:

- A basic FIFO queue preserves enqueue order at the queue level, but multiple concurrent consumers can finish in different orders.
- Redelivery can cause an older message to reappear after a newer message.
- Retry queues and DLQs can alter processing order.
- If per-aggregate ordering is needed, use an appropriate routing/partitioning strategy and serialize processing within that aggregate's scope.
- Never assume global ordering across multiple queues or multiple consumers.

If an OrderConfirmed event must be processed before OrderShipped, the consumer needs a version or sequence per order ID to detect out-of-order messages and decide whether to wait, retry, or quarantine.

## 15. Queues, Spring Modulith, and externalization

Spring Modulith manages application events and the publication registry within application boundaries. RabbitMQ is an external transport used to pass messages between processes or systems. A RabbitMQ queue does not replace Spring Modulith's publication registry.

A flow can be broken down into:

1. The business module publishes an application event inside a transaction.
2. The publication registry records the publication according to the configured transaction boundary.
3. The externalization adapter sends the message to RabbitMQ.
4. The exchange routes the message to a queue.
5. An independent consumer receives and processes it.
6. The consumer acks after completion according to policy.

Distinguish publication status inside the application from message status at the broker. A publication is marked complete when the adapter finishes the delivery leg per integration semantics; that does not mean the consumer finished business processing. Consumers need their own acknowledgements and idempotency mechanisms.

If the requirement is reliable message transfer to the broker, configure publisher confirms, unroutable message handling, persistent delivery, durable/replicated queues, and appropriate consumer acknowledgements. Do not infer that merely declaring a queue provides end-to-end guarantees for the entire flow.

## 16. Queue observability and troubleshooting

Monitor the following metrics for each queue:

| Metric | Meaning |
|---|---|
| Ready messages | Number of messages waiting for consumers |
| Unacknowledged messages | Number of messages delivered but not yet acked |
| Publish rate | Rate at which messages are published |
| Deliver/ack rate | Rate at which the broker delivers and consumers ack |
| Consumer count | Number of subscribed consumers |
| Oldest message age | Age of the oldest message |
| Redelivery rate | Rate of redelivered messages |
| Dead-letter rate | Number of messages moved to DLQ |
| Queue memory/disk | Storage resource usage |
| Connection/channel errors | Connection or channel failures |

A queue with continuously growing ready messages typically indicates consumers are not keeping up. Growing unacked counts can indicate slow consumer processing, overly high prefetch, or a hung listener. A queue with zero consumers should trigger an alert if it is expected to have active consumers.

When backlog grows:

1. Check publish rate and ack rate.
2. Inspect consumer count, unacked count, redeliveries, and oldest message age.
3. Check consumer logs, downstream call latency, and connection pools.
4. Determine whether there is a hot key, oversized message, or poison message.
5. Tune prefetch/concurrency if downstream still has capacity.
6. Use retries with backoff and DLQ to quarantine permanent errors.
7. Only scale up consumers if the database and backend services can handle the added load.

Do not delete queues or purge messages to reduce backlog without assessing business impact and having a recovery plan.

## 17. Security and access control

RabbitMQ enforces permissions by virtual host, configure, write, and read permissions. Producers typically need write permission on exchanges; consumers need read permission on queues; components declaring topology need appropriate configure permissions.

Principles:

- Separate virtual hosts or namespaces by environment and trust boundaries when needed.
- Grant least-privilege permissions to each producer and consumer.
- Use TLS for connections over untrusted networks.
- Manage credentials via a secret store, never hardcode in source code.
- Restrict who can declare or delete exchanges, queues, and bindings.
- Do not put sensitive data in routing keys, queue names, or logs.
- Set appropriate retention, backup, and access controls on DLQs since failed messages may contain sensitive payloads.

## 18. Queue design checklist

- [ ] Identified the consumer owning the queue and the message types received.
- [ ] Clearly documented exchanges, routing keys, and bindings.
- [ ] Queue name reflects the domain or consumer responsibility.
- [ ] Selected classic or quorum based on durability and load requirements.
- [ ] Distinguished durable queues from persistent messages.
- [ ] Configured publisher confirms and unroutable message handling when needed.
- [ ] Consumer acknowledgement aligns with business completion timing.
- [ ] Prefetch and concurrency match consumer capacity.
- [ ] Made explicit decisions on TTL, max length, and overflow policies.
- [ ] Configured DLX, DLQ, and retries with backoff if needed.
- [ ] Consumer is idempotent and has an ordering strategy.
- [ ] Topology is managed by a single clear owner.
- [ ] Metrics exist for backlog, unacked, redeliveries, and oldest message age.
- [ ] Access permissions, TLS, and secrets are managed securely.
- [ ] Tested broker restarts, consumer crashes, redelivery, and backlog recovery.

## 19. Principles for using queues

A queue is the storage and work distribution boundary between the broker and consumers. Design queues around consumer responsibilities, choose queue types based on durability and replication requirements, configure appropriate acknowledgements and prefetch, and set deliberate TTL/capacity limits.

With Spring Modulith, the publication registry protects tracking of application event delivery inside the application; RabbitMQ exchanges and queues handle routing, storage, and external message distribution. When both layers are configured properly—combining publisher confirms, consumer acknowledgements, idempotency, DLQs, and backlog observability—the system can deliver events reliably across module and process boundaries.
