# Broker Configuration

Broker configuration determines where the application connects, which confirmation mechanism it uses to publish events, how consumers receive messages, and how messages are recovered upon failure. In production, this configuration directly impacts the reliability, latency, scalability, and safety of communication between modules or across systems.

With Spring Modulith, application events represent business events inside the application and enable modules to communicate via contracts. When events need to be sent out to a broker, the application requires an appropriate integration adapter, such as Spring AMQP for RabbitMQ or Spring Kafka for Kafka. Broker configuration must align with that adapter and with the semantics of the broker in use.

There is no single property set for every broker. RabbitMQ uses exchanges, queues, bindings, acknowledgements, and publisher confirms; Kafka uses topics, partitions, offsets, and consumer groups. This article focuses on production principles and illustrates RabbitMQ configuration using Spring Boot/Spring AMQP, while also pointing out considerations when using Kafka.

## 1. Defining the broker's role in the architecture

Before setting properties, determine which role the broker is serving:

- Distributing application events from one module to consumers in another module.
- Externalizing events from a Spring Modulith application to other systems.
- Receiving commands or messages from an external system.
- Buffering messages while a consumer is unavailable.
- Supporting retries, dead-lettering, replay, and load distribution.

An application can use both Spring Modulith application events in-process and a broker for out-of-process communication. These two layers have distinct boundaries:

~~~mermaid
flowchart TD
    A["Business module"] --> B["Spring ApplicationEvent"]
    B --> C["Internal module listener"]
    B --> D["Externalization / messaging adapter"]
    D --> E["Broker"]
    E --> F["Consumer adapter"]
    F --> G["Application service"]
    G --> H["Receiving module or system"]
~~~

An application event does not automatically become a broker message merely by being published. Externalization or an adapter must be configured to translate the event into a message. Likewise, messages from the broker must be deserialized, validated, and routed into an application service or internal event according to the designed contract.

Do not place broker connection logic into the domain model. Domain events should describe what happened; adapters are responsible for transport, serialization, routing, acknowledgement, and connection errors.

## 2. Distinguishing the Event Publication Registry from the broker

The Spring Modulith Event Publication Registry records publications of application events to listeners managed by Spring Modulith. The registry helps identify incomplete publications and recover listeners according to the configured mechanism.

The broker manages messages at the transport boundary. It can confirm publishes, store messages, deliver messages, track offsets, or route messages to dead-letter queues. The two mechanisms do not replace each other.

| Component | Responsibility | Question answered |
|---|---|---|
| Application event | Describes a business event in the application | What happened? |
| Event Publication Registry | Tracks publications to internal listeners | Has the listener completed the publication? |
| Messaging adapter | Converts events to messages or vice versa | How are payload and metadata transferred in/out? |
| Broker | Stores and distributes messages | Has the broker received, delivered, or confirmed the message? |
| Inbox/idempotency store | Tracks business processing at the consumer | Has the consumer applied this logical event yet? |
| Outbox | Records messages to send within the business transaction | How do we avoid losing send requests when the database commits? |

A RabbitMQ publisher confirm or a Kafka acknowledgement/offset does not by itself prove that business processing at the consumer has completed. Conversely, completion of an internal publication does not prove the message was durably stored by the broker. Clearly define each boundary and observe state in the appropriate place.

## 3. Choosing topology and contracts before configuring

For RabbitMQ, define exchanges, queues, bindings, and routing keys. For Kafka, define topics, partitions, replication factors, retention, and consumer groups.

Before creating topology, align on:

- Event type names and schema versions.
- The producer and consumers owning each contract.
- Corresponding routing keys or topics.
- Whether queues/topics require durability or long retention.
- Which consumers are allowed to read and trigger side effects.
- Where retries, dead-lettering, and replay are performed.
- Whether event ordering must be preserved per aggregate.
- Which sensitive data fields are permitted in the payload.

Exchange, queue, topic, and routing key names should be stable, straightforward to authorize, and clearly reflect ownership. Avoid names tied to hostnames, instance IDs, or random runtime values, as they are difficult to operate and permission.

Example RabbitMQ flow:

~~~text
Exchange: orders.events
Routing key: order.paid
Queue: accounting.order-paid
Consumer: accounting
Dead-letter exchange: orders.dlx
Dead-letter queue: accounting.order-paid.dead
~~~

One queue can receive multiple event types if the consumer handles a shared contract. Conversely, one event can be routed to multiple independent queues when multiple bounded contexts need to react.

## 4. Separating configuration by environment

Do not use the same configuration for local, test, staging, and production. These environments differ in broker addresses, credentials, TLS, topology, concurrency, and retry policies.

A Spring Boot structure can separate shared defaults from environment-specific settings:

~~~text
application.yml
application-local.yml
application-test.yml
application-staging.yml
application-prod.yml
~~~

The shared file contains safe defaults and non-sensitive application configuration. Environment profiles supply addresses, vhosts, TLS, consumer counts, and appropriate limits. Credentials are injected via environment variables or a secret manager.

Example RabbitMQ configuration for a production environment:

~~~yaml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/application}
    connection-timeout: 5s
    requested-heartbeat: 30s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    ssl:
      enabled: true
    listener:
      simple:
        acknowledge-mode: manual
        concurrency: 4
        max-concurrency: 12
        prefetch: 20
        default-requeue-rejected: false
~~~

Properties must match the application's Spring Boot and Spring AMQP versions. The example above is a reference configuration for RabbitMQ; do not copy it verbatim if the application uses `DirectMessageListenerContainer`, Kafka, or another adapter.

For local development, you can use a broker container or a dedicated development broker. Never let the local profile be accidentally activated in production. Verify active profiles on application startup and log broker endpoint/vhost safely without logging passwords.

## 5. Managing credentials and TLS

The broker is a critical infrastructure boundary. Connection accounts must follow least privilege, scoped to the exact vhost, exchanges, queues, and operations required.

Security principles:

- Never commit production usernames/passwords to the repository.
- Use a secret manager or the deployment platform's secret provisioning system.
- Create dedicated accounts per application or workload.
- Grant configure/write/read permissions only on required resources.
- Rotate credentials on a schedule and verify connectivity after rotation.
- Enable TLS when connecting over untrusted networks or when required by platform security policies.
- Verify the broker's certificate chain and hostname.
- Restrict access to the management UI and administrative APIs.

With RabbitMQ, TLS must be configured on both the broker and the client. Merely enabling the SSL flag on the application side is insufficient if the truststore, certificate, or hostname verification is misconfigured. Never disable certificate verification to bypass production connection errors.

When using Kafka, the same principles apply, though properties and authentication mechanisms differ—such as SASL/SCRAM, SASL/OAUTHBEARER, or mTLS depending on the platform. Do not extrapolate Kafka configuration from RabbitMQ settings.

## 6. Configuring connection timeouts and heartbeats

Broker connections can be disrupted by networks, load balancers, firewalls, or broker restarts. Clients need appropriate timeouts and heartbeats to detect dead connections and recover.

Parameters to consider:

| Parameter | Effect | What to avoid |
|---|---|---|
| Connection timeout | Limits connection establishment time | Too long hangs startup/health checks |
| Heartbeat | Detects unresponsive peers | Too low triggers false disconnects on jittery networks |
| Channel/cache size | Limits channel resources | Creating excessive channels beyond actual demand |
| Recovery interval | Wait interval before reconnecting | Retrying too aggressively overloads the broker |
| Socket timeout | Limits client-side network operations | Too low causes normal requests to fail |

Do not set an ultra-low timeout just to fail fast if downstream systems have variable latency. Nor should you set a timeout so high that threads remain blocked long after the broker has disconnected.

Connection recovery should use backoff and jitter if the application coordinates reconnects itself. When many instances start simultaneously after a broker outage, synchronized reconnects can cause a connection storm.

## 7. Declaring durable exchanges, queues, and bindings

With RabbitMQ, topology should be declared intentionally and reproducibly. Durable exchanges and queues preserve topology across broker restarts; message persistence ensures messages are stored according to queue/exchange and broker semantics.

Example configuration using Spring AMQP:

~~~java
@Configuration
class OrderBrokerTopology {

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(
            "orders.events",
            true,
            false
        );
    }

    @Bean
    Queue accountingOrderPaidQueue() {
        return QueueBuilder.durable("accounting.order-paid")
            .build();
    }

    @Bean
    Binding accountingOrderPaidBinding(
            Queue accountingOrderPaidQueue,
            DirectExchange ordersExchange) {
        return BindingBuilder
            .bind(accountingOrderPaidQueue)
            .to(ordersExchange)
            .with("order.paid");
    }
}
~~~

This snippet illustrates a durable exchange, a durable queue, and a direct binding. Names and exchange types must follow the application's contract. If multiple queues receive the same event, declare separate bindings for each consumer.

Do not confuse a durable queue with persistent messages. A durable queue retains topology across restarts; message persistence and broker confirmation provide the storage guarantees for messages. For production requirements, evaluate queue type, replication, disk capacity, and publisher confirms as well.

In multi-team environments, topology may be managed by the platform or a provisioning pipeline rather than created by each application. In that case, the application should verify that resources exist and permissions are appropriate; do not attempt to redeclare queues with differing arguments.

## 8. Choosing queue types and availability levels

RabbitMQ provides classic queues and quorum queues with different characteristics. Quorum queues rely on replication to improve node fault tolerance and are generally suited for important messages requiring high durability. Classic queues have different trade-offs and costs, so choose based on requirements rather than defaulting blindly.

Decide on:

- Which queues must survive node failures.
- Replica counts and failure-domain placement.
- Required throughput and latency targets.
- Retention and backlog capacity.
- Behavior when a node fails or a network partition occurs.
- Delivery limits and dead-letter policies.
- Disk, memory, and replication traffic overhead.

Quorum queues do not replace backups, disaster recovery, or idempotent consumer design. Replication protects against certain node failures, but it does not prevent consumers from processing duplicates or wrongly deleting messages via premature acknowledgement.

With Kafka, durability is typically evaluated through replication factor, `min.insync.replicas`, producer acks, and retention. These properties have their own semantics; do not map them directly onto RabbitMQ durable/quorum queues.

## 9. Publisher confirms and unroutable messages

When publishing a message to RabbitMQ, the send method returning does not necessarily prove the broker persisted the message. Publisher confirms let the producer receive the broker's confirmation of the publish. Publisher returns help detect unroutable messages when mandatory publishing is enabled.

Reference configuration:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

The producer must handle both situations:

- Broker nack or channel/connection error: the publish was not confirmed as successful.
- Broker confirms ack, but the message cannot be routed: inspect returned messages if mandatory publishing is enabled.

A confirm ack only indicates that the broker accepted the message according to broker and queue semantics. It does not prove a consumer has processed it. If the producer misses a confirm due to timeout, the outcome is indeterminate: the message may already have been accepted by the broker. When resending, preserve the logical event ID, and ensure consumers are idempotent.

With Kafka, producers typically use `acks=all` and client idempotence settings to strengthen publish reliability. You still must handle retries, timeouts, and duplicates according to producer/consumer semantics.

## 10. Preventing message loss between database and broker

A common mistake is updating the database and sending a message as two independent operations:

1. The database transaction commits the business change.
2. The application publishes a message to the broker.
3. The broker or network fails after commit.

If step 2 fails, business data has changed, but consumers never receive the event. Conversely, if the message is sent before commit and the transaction rolls back, consumers may receive an event for a change that never existed.

The transactional outbox solves this gap by writing business state and an outbox record within the same database transaction. A separate publisher reads the outbox, sends the message, and updates the status upon confirmation.

~~~mermaid
flowchart TD
    A["BEGIN database transaction"] --> B["Update business state"]
    B --> C["Insert outbox record"]
    C --> D["COMMIT"]
    D --> E["Outbox publisher"]
    E --> F["Publish to broker"]
    F --> G{"Broker confirm"}
    G -->|ACK| H["Mark outbox sent"]
    G -->|NACK / timeout| I["Retry later"]
~~~

An outbox typically provides at-least-once publishing: a message may be resent if the publisher is uncertain whether the previous attempt succeeded. Consumers still require an inbox/idempotency check to prevent duplicate side effects.

Spring Modulith's Event Publication Registry can track internal publications and assist listener recovery. When atomicity between the database and the broker is required, choose an appropriate externalization/outbox mechanism and verify its actual semantics; do not assume the registry automatically creates a distributed transaction with the broker.

## 11. Configuring consumer acknowledgements

Consumer acknowledgement confirms to the broker that it can remove a message from the in-delivery state. With RabbitMQ, acknowledgement should happen after the consumer completes its durable work according to design.

Common modes:

| Mode | Behavior | Suitable when |
|---|---|---|
| AUTO | Container acks when the listener completes normally and handles exceptions per configuration | Simple listeners with clear container retry |
| MANUAL | Listener or integration code explicitly decides ack/nack/reject | Fine-grained acknowledgement control is needed |
| NONE | Broker does not wait for acknowledgement | Only when semantics and message-loss risk are acceptable |

With manual ack, acknowledge only after the business transaction has committed or the work has been persisted into a durable work queue. If you ack first and write to the database afterward, a process crash can lose the message with no way to redeliver it.

If the database commit succeeds but the ack fails, the broker can redeliver the message. This is why an inbox/idempotency mechanism must exist on the consumer side. Acknowledgement does not replace deduplication.

Manual-ack listeners must handle exceptions and channels in accordance with container configuration. Never catch an error and ack the message as successful when business processing did not complete.

## 12. Prefetch and concurrency

Prefetch limits the number of unacknowledged messages the broker delivers to a consumer. Concurrency determines how many consumer workers process messages simultaneously. These two parameters affect throughput, memory, fairness, and ordering.

Example:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 4
        max-concurrency: 12
        prefetch: 20
~~~

This configuration is an illustrative starting point, not a universal recommendation. A large prefetch can raise throughput but holds many unbuffered messages on one consumer, starving other consumers and increasing memory usage. A small prefetch improves fairness across consumers but can hurt throughput when broker round-trip latency is high.

High concurrency increases load on the database and downstream dependencies. Size it based on CPU count, connection pools, database limits, handler duration, target throughput, and business parallelism.

If events for the same aggregate must stay ordered, increasing concurrency can cause events to process out of order or concurrently. Use key-based partitioning, per-aggregate serialization, or optimistic locking. Do not assume a queue with multiple consumers automatically preserves completion order.

## 13. Retry, requeue, and dead-lettering

Not every error should be immediately requeued. Immediate retries can create tight hot loops, spike load, and congest the queue if a dependency is down.

A policy is typically split into:

- Transient errors: retry with backoff and a retry limit.
- Data/contract errors: reject or route to dead-letter for investigation.
- Valid business errors: record the business outcome and finish the message per contract.
- Unknown errors: preserve state for reconciliation before re-executing side effects.

With RabbitMQ, you can use retry queues with TTL and dead-letter exchanges to introduce wait intervals between attempts. Once retries are exhausted, the message moves to a final DLQ. Distinguish clearly between requeue, retry queue, and dead-letter queue as separate states.

If using a Spring AMQP retry interceptor, configure max attempts, backoff, exception classification, and post-exhaustion behavior. If the listener container automatically requeues exceptions, messages can loop indefinitely. Check `default-requeue-rejected` and dead-letter topology to prevent infinite loops.

## 14. Serialization and schema versioning

Brokers transport bytes or records; producers and consumers must agree on serializer, content type, encoding, and schema. Never serialize persistence entities directly or objects containing internal relationships outside the contract.

Payloads should carry the necessary metadata:

~~~json
{
  "eventId": "7d6b0d85-8a2e-4d2c-9c2d-2c4b7b1a9120",
  "eventType": "order.paid",
  "schemaVersion": 2,
  "occurredAt": "2026-11-25T10:15:30Z",
  "correlationId": "checkout-42",
  "data": {
    "orderId": "ORD-42",
    "amount": "125000.50",
    "currency": "VND"
  }
}
~~~

`schemaVersion` helps consumers choose how to deserialize and support older payloads during migrations. `eventId` stays stable across retries and redrives so consumers remain idempotent. `correlationId` helps trace a business flow, though it should not be used as an idempotency key if a single flow emits multiple events.

When changing a schema, evaluate backward/forward compatibility and message retention windows. New consumers may still need to read older messages sitting in a queue or topic. Never remove fields or change data types simply because the producer was deployed ahead of consumers.

## 15. Configuring consumer groups when using Kafka

If the application uses Kafka instead of RabbitMQ, configure producers and consumers according to Kafka semantics. Common properties to consider:

~~~yaml
spring:
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS}
    producer:
      acks: all
      properties:
        enable.idempotence: true
    consumer:
      enable-auto-commit: false
      auto-offset-reset: earliest
      properties:
        isolation.level: read_committed
~~~

This example illustrates a few common options. You must configure serializers/deserializers, security protocol, group ID, transaction ID prefix, retry/DLT, and offset commit strategy appropriate for the application.

Consumer groups govern how instances share partitions. Scaling instances beyond the number of partitions does not add active consumers for the same topic. Committing offsets too early can lose messages on crash; committing after processing can cause messages to be re-read if a crash happens in between. Therefore, consumers still need idempotency.

Kafka ordering is guaranteed per partition, not across the entire topic. If per-aggregate ordering is required, the producer should choose a stable key such as the aggregate ID so events for the same aggregate land in the same partition.

## 16. Resource limits and protecting the broker

The broker is shared infrastructure. An uncontrolled producer or consumer can impact many other applications.

Configure and monitor:

- Connection and channel limits.
- Consumer concurrency and prefetch.
- Message size and payload size limits.
- Queue depth, disk watermarks, and memory watermarks.
- Producer publish rates and consumer throughput.
- Retry/backoff when the broker is overloaded.
- Timeouts and circuit breakers for downstream calls.
- Rate limits or quotas per vhost, tenant, or client if supported by the platform.

Do not embed large files or large binary blobs in events when object storage can hold the payload and the event can carry a reference. Oversized payloads strain network, disk, memory, and serialization time.

When the broker is overloaded, the application needs backpressure rather than unbounded concurrency growth. Capping worker counts, pausing intake, or throttling publish rates protects the broader system more effectively.

## 17. Observability and health checks

Production broker configurations must be observable. An open connection does not imply messages are routing properly, consumers are processing, or backlogs are shrinking.

Metrics to monitor:

- Connection/channel counts and reconnect rates.
- Publish confirm acks/nacks and returned messages.
- Ready messages, unacknowledged messages, and queue depth.
- Consumer counts, throughput, and processing latency.
- Retries, requeues, dead-letters, and redrives.
- Consumer lag/offsets when using Kafka.
- Handler error rates and event age.
- Outbox backlog or incomplete publications.

Health checks should distinguish liveness from readiness. Liveness indicates whether the process is alive; readiness indicates whether the application can accept traffic or messages per policy. If the broker temporarily drops connectivity, avoid continuously restarting the entire application; allow client recovery while readiness reflects dependency status.

Structured logs should include event ID, event type, source, destination, routing key/topic, consumer, attempt, and correlation ID. Never log passwords, tokens, or full sensitive payloads. Metric tags must remain low-cardinality; specific IDs belong in logs or traces.

## 18. Configuration changes and safe deployment

Broker configuration changes can impact all consumers. Roll them out in a controlled sequence:

1. Create or update exchanges, queues, bindings, topics, policies, and permissions on the broker.
2. Verify topology and credentials from the application environment.
3. Deploy consumers capable of reading both the current and new schemas if a migration requires it.
4. Deploy producers or adapters with the new routing/serializer.
5. Monitor confirms, routing, backlog, retries, and error rates.
6. Shift traffic in batches or via feature flags if needed.
7. Retain rollback plans and checkpoints.
8. Decommission old resources once the replay/rollback window closes.

Do not change routing keys, queue arguments, or schemas simultaneously without a compatibility plan. Some queue argument changes require deleting and recreating the queue, which can lose messages if handled improperly. For production, use broker-supported policies or verified migration procedures.

When rotating credentials, deploy the new credentials in parallel, verify connectivity, and then revoke the old credentials. Avoid changing secrets and restarting all consumers at once if doing so creates a connection storm or large backlog.

## 19. Testing broker configuration before production

Testing must cover client configuration and real broker behavior, not just YAML syntax validation.

| Category | Scenario | Expectation |
|---|---|---|
| Connectivity | Broker unavailable at startup | Timeout/recovery behaves per policy |
| Security | Invalid credentials or invalid TLS certificate | Connection rejected with clear logging |
| Topology | Missing exchange/queue/binding | Configuration error detected, no silent message loss |
| Routing | Publish with an unbound routing key | Returned or alerted per mandatory policy |
| Durability | Broker restart | Topology and messages persist as configured |
| Confirms | Broker ack/nack or timeout | Producer records state accurately |
| Consumer ack | Consumer crashes before ack | Message is redelivered per semantics |
| Retry | Transient dependency failure | Bounded retry with backoff |
| Dead-letter | Invalid payload | Message routes to the expected DLQ |
| Idempotency | Message redelivered | No duplicate side effects created |
| Ordering | Events for the same aggregate | Partition/serialization policy honored |
| Capacity | Backlog increases | Backpressure and alerts activate |

Use Testcontainers or a compatible broker environment for integration tests that verify exchanges, queues, TTL, dead-lettering, headers, acknowledgements, or partitions. Mocks are only suitable for unit-testing mapping logic and error handling.

Do not run destructive topology tests against a production broker. Tests need isolated queues/topics, vhosts, or namespaces, plus bounded cleanup. For asynchronous tests, wait on conditions with timeouts instead of fixed sleeps.

## 20. Common configuration mistakes

**Committing credentials into checked-in config files.** Secrets can leak through git history or build artifacts. Use a secret manager or environment injection.

**Enabling TLS only on the client side.** Certificates or hostname verification may be misconfigured. Verify the trust chain and align broker and client configuration.

**Confusing publisher confirms with consumer completion.** Confirms only indicate the broker accepted the publish per broker semantics. Monitor consumer acknowledgements and business processing separately.

**Immediately requeuing every exception.** Messages can enter tight retry loops. Classify errors and use backoff retries and DLQs.

**Setting prefetch and concurrency too high.** Databases or downstream services can be overwhelmed. Tune according to real throughput and capacity.

**Omitting mandatory publish or ignoring returns.** Messages may fail to route to any queue without the producer noticing. Configure explicit routing-failure handling.

**Assuming a durable queue alone prevents message loss.** You also need to account for message persistence, publisher confirms, queue types, replication, and consumer acks.

**Letting multiple instances declare inconsistent topology.** Queue declarations with mismatched arguments can fail. Manage topology centrally or declare it uniformly.

**Failing to version payloads.** Consumers may fail to read older messages left in queues. Maintain contract compatibility and test schema evolution.

**Assuming the Event Publication Registry replaces a broker outbox.** The registry manages internal publications; atomicity between the database and the broker requires an appropriate mechanism such as a transactional outbox or verified integration.

## Conclusion

Production broker configuration must be designed around contracts and reliability requirements: topology, security, connection recovery, publisher confirms, acknowledgements, concurrency, retries, dead-lettering, serialization, and observability. Every property should tie to a testable behavior and an operational owner.

In Spring Modulith, keep application events and business rules independent of the broker. Use adapters to externalize or receive messages, configure the broker according to transport semantics, and combine the Event Publication Registry with an outbox/inbox when durable recovery is required. When topology is managed consistently, consumers are idempotent, and metrics reflect each boundary accurately, the system can roll out broker changes while keeping event communication reliable.
