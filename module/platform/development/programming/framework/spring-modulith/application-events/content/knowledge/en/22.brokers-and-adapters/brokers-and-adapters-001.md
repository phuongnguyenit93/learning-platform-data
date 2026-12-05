# The Role of a Message Broker

## Why Does a System Need a Message Broker?

In a Spring Modulith application, modules can communicate using application events. The Orders module publishes `OrderConfirmed`; the Fulfillment and Notification modules listen to that event to perform their own work. This organization reduces direct dependencies between the publishing module and the receiving modules.

When an event needs to reach another application or an independently running process, an in-memory application event inside the application is not enough. Two applications do not share the same `ApplicationContext` and may start, stop, or be deployed at different times. A message broker provides an intermediary point for producers to send messages and consumers to receive messages over a supported protocol.

A message broker is infrastructure that receives, stores, or forwards messages between components. Depending on the product and configuration, a broker can provide queues, event streams, routing, delivery to multiple consumers, message acknowledgement, and message retention for a period of time.

For example, when an order is confirmed:

~~~mermaid
flowchart LR
    O[Orders module] -->|OrderConfirmed| A[Spring Modulith externalization adapter]
    A -->|publish| B[(Message broker)]
    B --> F[Fulfillment service]
    B --> N[Notification service]
    B --> D[Data platform]
~~~

The Orders module only publishes the event according to the business contract. The adapter forwards the event to the broker. Consumers receive messages according to their own needs and processing pace. The producer does not need to call each consumer directly or know which machine a consumer is running on.

## Key Roles of a Message Broker

### Decoupling Producers from Consumers

A broker establishes a communication boundary between sender and receiver. The producer needs to know the destination and message contract; it does not need to maintain direct connections to every consumer.

This helps:

- Add new consumers without modifying the producer's business logic.
- Deploy or scale consumers independently.
- Allow producers and consumers to use different processes, servers, or technologies.
- Reduce impact when a consumer is temporarily unavailable.

The degree of decoupling also depends on the message contract. If a consumer has to know internal class details, Java packages, or the producer's database structure, the two sides remain coupled even when using a broker. Externalized events should represent stable, versioned business data and should not carry internal persistence objects.

### Load Buffering and Absorbing Speed Differences

Producers and consumers often have different processing speeds. A broker can hold messages while a consumer is busy, allowing the producer to continue its work within the broker's capacity limits and policies.

For example, Orders may publish many `OrderConfirmed` events during a promotion, while Fulfillment can only process a certain number of orders per second. The broker's queue or log retains unconsumed messages so the consumer can process them gradually.

A broker does not provide infinite processing capacity. When the publishing rate consistently exceeds the consumption rate, backlog grows and can hit capacity, retention, or quota limits. The system needs to monitor lag, pending message volume, and consumer scaling capability.

### Distributing One Event to Multiple Systems

A single business event can be useful for multiple purposes. `OrderConfirmed` can be used by Fulfillment to prepare shipping, by Notification to send emails, and by the Data Platform to update analytics models.

Brokers support the publish/subscribe model or equivalent subscription mechanisms. Each independent consumer can receive a copy of the message depending on broker configuration. With competing queues, multiple instances of the same consumer can share message processing to increase throughput.

Two needs should be distinguished:

- Multiple instances of the same consumer sharing load: they typically belong to the same consumer group or the same queue.
- Multiple independent systems each needing to receive every message: each system needs its own subscription, queue, or consumer group according to broker semantics.

If independent systems share a single competing queue, each message is typically delivered to only one consumer in the group rather than being broadcast separately to all systems.

### Message Routing

A broker can route messages by destination, routing key, binding, topic, or subscription. As a result, a producer can publish messages to a logical stream, and the broker decides which queue or consumer receives each message based on configuration.

For example, with RabbitMQ, an exchange receives a message and a routing key and matches them against bindings to select queues. With Kafka, a producer sends messages to a topic and a message key can be used to select a partition.

Routing helps categorize messages, but it does not replace designing an event contract. Consumers still need to validate the event type, payload version, and business conditions before processing.

### Message Retention and Recovery Support

Some brokers persist messages durably so consumers can resume after a restart or so new consumers can replay data within retention limits. This mechanism differs between queue brokers and log-based brokers.

Recovery capability depends on specific configurations such as:

- Whether messages are written to durable storage.
- Whether the queue or topic has replication and appropriate acknowledgement policies.
- At what point the broker acknowledges the producer.
- Whether messages are retained until consumer acknowledgement or until retention expires.
- How consumer offsets or acknowledgement state are persisted.

Do not assume that once a message is sent to a broker it will automatically exist forever. Durability is the result of broker type, configuration, replication, storage, and operational procedures.

## How Does a Broker Differ from Application Events and the Event Publication Registry?

These three components sit at different boundaries:

| Component | Role | Scope |
|---|---|---|
| Application event | Represents an event within the application | Communication between components in the `ApplicationContext` |
| Event Publication Registry | Records publications to be processed and the completion state of tracked listeners | Tracks publication lifecycle within the application |
| Message broker | Receives, retains, routes, and delivers messages between processes | Communication across messaging infrastructure |

Spring Modulith provides the Event Publication Registry to track application event processing by managed listeners. With proper persistence configuration, publications can be durably stored and recovered when the application restarts.

When an event is marked for externalization, the externalization mechanism and corresponding adapter forward the event to the broker. The registry helps the application track the publication step within the listener lifecycle; the broker manages the message after receipt according to its own semantics.

Reliability can be viewed as two legs:

1. **Application to broker:** the application must record the publication, send the message, and handle errors if the broker has not successfully received it. The Event Publication Registry supports tracking publications of externalization listeners.
2. **Broker to consumer:** the broker delivers the message to the consumer and manages acknowledgement, offsets, or message state according to the broker's mechanism. The consumer must process successfully and acknowledge according to the proper semantics.

Success in one leg does not automatically prove the other leg is complete. For example, the broker receiving a message does not mean Fulfillment has finished processing it; nor does the consumer processing a message mean that a downstream service called by the consumer has completed all external side effects.

## Role of the Adapter in Spring Modulith

The adapter is the bridge between Spring Modulith's application event model and the broker's messaging API. It converts event information into a message form that the integration can send, while applying target, routing key, header, and serialization rules supported by configuration.

Conceptual flow:

~~~mermaid
sequenceDiagram
    participant S as Spring Modulith
    participant R as Event Publication Registry
    participant A as Broker adapter
    participant B as Message broker
    participant C as Consumer

    S->>R: Record publication in transaction
    R->>A: Externalize event
    A->>B: Send message and metadata
    B-->>A: Acknowledge per protocol
    A-->>R: Complete externalization step
    B->>C: Deliver message
    C->>C: Process business logic
    C-->>B: Acknowledge or commit offset
~~~

The diagram illustrates responsibilities at a conceptual level. The exact timing and manner of publication updates depend on the adapter, transaction, and Spring Modulith version in use.

An adapter typically handles the following tasks:

- Selecting which events are externalized.
- Determining the target and routing metadata.
- Converting the event into a message payload.
- Attaching headers such as event type, content type, or correlation metadata if supported by the integration.
- Calling the broker's producer API.
- Translating message send failures into observable and retryable error states.
- Coordinating with the publication registry to complete or retain the publication based on the send outcome.

Do not assume every adapter supports the same headers, serializers, routing options, or delivery guarantees. Check the specific integration module and version your application uses.

## Choosing a Broker Type Based on Communication Needs

No single broker fits every scenario. Start from the processing model and operational requirements.

| Need | Typically suitable solution | Considerations |
|---|---|---|
| Work items to be picked up by one worker in a pool | Queue-based messaging | Acknowledgement, retry, dead-letter, and queue depth |
| Event streams replayable within a retention window | Distributed event log | Partitions, offsets, retention, replication, and consumer lag |
| Flexible routing to multiple queues by key or pattern | Exchange-based messaging | Exchange types, routing keys, bindings, and topology |
| Integration over enterprise messaging standards | JMS provider | Broker provider, transactions, and destination semantics |

For example:

- Kafka is commonly used as a distributed event log, suitable for event streams with multiple independent consumers, replay capability, and partition-based processing.
- RabbitMQ is commonly used for queues and exchange-based routing, suitable for workloads needing routing to queues, acknowledgements, and varied message exchange patterns.
- A JMS provider can suit systems standardized on the JMS API that need to integrate with corresponding messaging infrastructure.

These are general characteristics. Configuration, version, plugins, topology, and operational requirements can change the appropriate choice.

## Delivery Semantics: At-Most-Once, At-Least-Once, and Exactly-Once

Brokers and adapters need clear message delivery policies.

- **At-most-once:** a message may be lost but will not be redelivered under that policy. Suitable for droppable data or systems that tolerate message loss.
- **At-least-once:** a message is redelivered until an acknowledgement condition is met or the retry policy ends. Consumers may receive duplicates and must be idempotent.
- **Exactly-once:** some brokers provide exactly-once guarantees within the scope of supported protocols, transactions, or processing pipelines. That guarantee does not automatically extend to all databases and external APIs that a consumer calls.

In business systems, at-least-once combined with idempotent consumers is usually the practical approach. A consumer can store processed event IDs in the same transaction as business state changes. For external APIs, pass an idempotency key if the target system supports it.

Do not rely solely on a broker having producer idempotence or transactions to claim the entire business flow is exactly-once. If a consumer updates a database and then calls a payment API, the broker cannot automatically create an atomic transaction spanning both systems.

## Acknowledgement, Retry, and Dead-Letter

The broker needs to know whether a consumer has processed a message. Depending on the protocol:

- Queue-based brokers typically use acknowledgements to confirm a message has been processed.
- Kafka consumers typically commit offsets to record the processed position.
- Some systems support negative acknowledgement, visibility timeouts, or redelivery.

When a consumer fails transiently, the message can be retried. Retries should use backoff and appropriate limits to prevent a failing message from consuming all resources. When errors cannot self-recover, a dead-letter queue or quarantine mechanism holds the message for investigation.

| Situation | Handling approach to consider |
|---|---|
| Broker temporarily unavailable | Retry sending from the publisher/adapter side |
| Consumer transient failure | Redelivery or retry with backoff |
| Payload fails to deserialize | Quarantine/dead-letter and investigate schema |
| Invalid business data | Route to a controlled error-handling flow |
| Duplicate message delivery | Consumer idempotency |
| Consumer processing too slowly | Scale consumer capacity or adjust partitions/queues within limits |

Retries do not replace error handling. Record the failure reason, correlation ID, event ID, and attempt count so operations teams know why a message was held or moved to dead-letter.

## Ordering and Partitions

Processing order is a scoped property. Kafka generally preserves order within a partition; a message key helps events for the same aggregate go to the same partition according to the partitioner. There is no global order across all partitions.

RabbitMQ can preserve enqueue/delivery order under certain conditions, but multiple consumers, redeliveries, priorities, or complex topologies can alter the order observed at the application side. Do not treat message ordering as a business guarantee without clearly verifying the broker and configuration.

If events for the same aggregate must be processed sequentially:

1. Use the aggregate ID as the key if the broker supports key-based partitioning.
2. Keep the aggregate's events on the same partition or appropriate queue.
3. Avoid concurrent processing of multiple events for the same aggregate if business rules forbid it.
4. Handle redeliveries and late-arriving events.
5. Use an aggregate version or sequence number to detect stale or out-of-order events.

If business logic does not require global ordering, do not force all messages into a single partition or a single consumer, as that limits throughput.

## Backpressure and Backlog Control

Brokers absorb speed mismatches within resource limits. Backpressure is how the system reacts when consumers cannot keep up with producers.

Metrics and signals to monitor:

- Queue depth or number of unconsumed records.
- Consumer lag by partition or subscription.
- Age of the oldest message.
- Publish rate versus processing rate.
- Redelivery and dead-letter counts.
- Storage usage and quota utilization.

When backlog grows, you can scale out consumers if the broker and business logic allow it, optimize processing time, increase partitions under a controlled plan, or throttle producer throughput. Adding consumers does not always help: in Kafka, useful consumers in a group are bounded by the partition count; in queue brokers, too many consumers can cause resource contention or overload downstream systems.

If a consumer calls a database or API with load limits, configure concurrency, batch size, and prefetch appropriately. A broker only shifts pressure to a queue; it does not eliminate downstream system limits.

## Serialization and Message Contracts

Messages must use a format that consumers can read independently of the producer's source code. Avoid sending internal Java objects under the assumption that every consumer shares the same classpath or application version.

A message contract typically needs:

- A stable event type.
- A schema or payload version.
- An event ID and timestamp.
- An aggregate ID or correlation metadata if needed.
- Content type and encoding.
- Compatibility rules when adding, renaming, or removing fields.

Prefer explicit schemas and controlled serialization. When using JSON, define how dates/times, decimals, enums, and nullable fields are represented. When using a schema registry or binary formats, establish a process for managing schemas and consumer compatibility.

Do not place ORM entities, lazy proxies, or entire object graphs in the payload. An event should be an intentional data contract—sufficient for consumers to perform their work while avoiding coupling to the producer's storage model.

## Security When Connecting to a Broker

A broker is often the communication hub across multiple applications and business domains. Security configuration must cover both connections and destination permissions.

- Use TLS when connecting over untrusted networks or per infrastructure policy.
- Obtain credentials from secret management; never commit credentials to the repository.
- Grant publish and subscribe permissions following the principle of least privilege.
- Isolate destinations by environment and restrict cross-environment access.
- Avoid putting sensitive data into routing keys, headers, or logs.
- Maintain policies for credential rotation and revoking access when applications are retired.

When multiple applications share one broker, scoping permissions by topic, exchange, queue, or namespace reduces the risk of a producer accidentally writing to another system's data stream.

## Testing Brokers and Adapters

Testing should be divided by responsibility to make failures easy to diagnose:

| Test level | Scope |
|---|---|
| Publisher unit test | Business logic publishes the expected event with expected payload |
| Mapping unit test | Target, routing key, and metadata are computed accurately |
| Publication registry test | Publications are recorded, completed, or retained according to listener outcome |
| Adapter integration test | Adapter sends messages to the right destination with proper serialization |
| Broker integration test | Routing, partitioning, acknowledgements, and redelivery behave as configured |
| Consumer test | Consumer safely handles payloads, duplicates, and errors |
| Contract test | Producer and consumer remain compatible with the published schema |

You can use broker containers or dedicated test environments to verify real behavior. Tests that only mock the producer do not prove that messages were accepted by the broker, routed to the right queue, or remain readable after a restart.

For asynchronous tests, wait for completion conditions using bounded timeouts rather than fixed sleeps. Clean up test queues, topics, or consumer groups after execution so test runs stay independent.

## Observability from Application to Broker and Consumer

It should be possible to trace from when business logic publishes an event to when a consumer processes it. Useful fields include:

- Event ID and event type.
- Logical target and physical destination.
- Routing key or message key in a safe form.
- Correlation ID and trace ID.
- Publish timestamp, broker acknowledgement timestamp, and consumer processing timestamp.
- Pending, retried, or failed publications in the Event Publication Registry.
- Queue depth, consumer lag, redelivery count, and dead-letter count at the broker.

Name metrics according to your observability platform conventions and avoid metric labels with unbounded cardinality such as event ID or order ID. Those values belong in logs or traces instead.

When an event fails to reach a consumer, trace stage by stage: did the publisher emit the event; did the registry record the publication; did the adapter send successfully; did the broker receive and route the message; is the consumer subscribed properly; did the consumer acknowledge or commit the offset.

## Workflow for Designing Broker Integration

When externalizing a Spring Modulith event to another system, determine:

1. Does the event truly need to cross process boundaries, or can it be handled internally?
2. Do consumers need a work queue or a replayable event stream?
3. What naming contract governs broker destinations, targets, and routing keys?
4. Which adapter suits the broker and the Spring Modulith version in use?
5. How are Event Publication Registry persistence and transactions configured?
6. How are delivery semantics, acknowledgements, retries, and dead-letters designed?
7. Are consumers idempotent, and do they handle per-aggregate ordering?
8. How are schemas, security, retention, quotas, and observability managed?

A message broker establishes a flexible communication boundary between applications. When combined with stable event contracts, an appropriate adapter, the publication registry, delivery policies, and idempotent consumers, a system can scale communication while maintaining control over errors, load, and message lifecycles.

## References

- Spring Modulith Reference — Working with Application Events, Event Externalization section: https://docs.spring.io/spring-modulith/reference/events.html
- Apache Kafka Documentation — Introduction: https://kafka.apache.org/documentation/
- RabbitMQ Documentation — AMQP Concepts: https://www.rabbitmq.com/tutorials/amqp-concepts
