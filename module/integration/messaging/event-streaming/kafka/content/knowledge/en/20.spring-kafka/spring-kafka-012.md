# KafkaTransactionManager and Read-Process-Write Transactions

## Lesson Objectives

A Kafka consumer can read an event, execute business processing, and write results to another topic. If the output is written before the input offset commits, the consumer may re-read the input and produce duplicate output. If the input offset commits before the output is written, the result may be lost. Spring for Apache Kafka supports coordinating both operations with Kafka transactions and `KafkaTransactionManager`.

After this lesson, you can:

- Explain the roles of `KafkaTransactionManager` and a transactional `ProducerFactory`.
- Configure the transaction ID prefix in Spring Boot and Spring Java configuration.
- Use `@Transactional` and `KafkaTemplate` to send multiple records within a single Kafka transaction.
- Use `executeInTransaction()` when programmatic transaction control is needed.
- Configure listener containers so transactions encompass reading, processing, writing outputs, and committing input offsets.
- Understand commit, rollback, retry, and redelivery behavior when a listener fails.
- Distinguish Kafka transactions from database transactions and the limits of coordinating multiple resources.
- Configure downstream consumers with `read_committed`.
- Test failure windows and design idempotency for side effects outside Kafka.

## 1. Why Are Transactions Needed in Spring Kafka Applications?

A consume-transform-produce pipeline typically performs these steps:

```text
Input topic
    |
    v
Consumer reads record
    |
    v
Process / transform
    |
    v
Producer writes output topic
    |
    v
Commit input offset
```

If writing output and committing the input offset are two independent operations, the process can crash between them.

| Order and Timing of Failure | Consequence |
|---|---|
| Output written, process crashes before committing input offset | Input is re-read, potentially producing duplicate output |
| Input offset committed, process crashes before writing output | Input is not re-read, potentially losing output |
| Output and input offset share one Kafka transaction | Both commit together or the transaction aborts |

Kafka transactions allow writing output records and updating input offsets as an atomic unit within Kafka. Spring Kafka provides `KafkaTransactionManager` and listener container transactions to integrate this mechanism into the Spring model.

This guarantee is scoped to Kafka-to-Kafka. If the listener also updates a database, sends an email, or calls an HTTP service, those side effects do not automatically participate in the Kafka transaction.

## 2. What Is `KafkaTransactionManager`?

`KafkaTransactionManager<K, V>` is a Spring `PlatformTransactionManager` implementation that manages transactions backed by a transaction-enabled Kafka `ProducerFactory`.

When Spring starts a transaction:

1. The transaction manager obtains a transactional producer from the factory.
2. The producer begins a Kafka transaction.
3. `KafkaTemplate` within the same transaction uses the producer bound to the transaction context.
4. When the Spring transaction commits, the Kafka producer commits the transaction.
5. When the Spring transaction rolls back, the Kafka producer aborts the transaction.

`KafkaTransactionManager` manages transactions for Kafka producers. It does not replace the Kafka broker, manage consumer groups independently, or turn a database into a participant in the same transaction.

### 2.1. ProducerFactory Must Be Configured as Transactional

`KafkaTransactionManager` requires a `ProducerFactory` that produces transactional producers. With `DefaultKafkaProducerFactory`, configure a transaction ID prefix.

```java
DefaultKafkaProducerFactory<String, String> producerFactory =
    new DefaultKafkaProducerFactory<>(producerProperties);

producerFactory.setTransactionIdPrefix("order-service-instance-1-");
```

The prefix is used to generate transactional IDs for producers. With multiple application instances, each active instance needs a unique prefix to avoid unintended producer fencing.

When a factory is configured as transactional, Spring Kafka manages acquiring, using, and returning producers across the transaction lifecycle. Do not create a new `KafkaProducer` inside each listener method.

### 2.2. Transaction ID Prefix vs. Group ID

| Setting | Purpose |
|---|---|
| `group.id` | Identifies the consumer group and read progress per topic-partition |
| `transactionIdPrefix` | Generates transactional IDs for producers and supports fencing/recovery |

A consume-transform-produce application typically uses both. Group ID manages consumers and input offsets; transaction ID prefix identifies the producer executing transactions.

### 2.3. Transactional Producers and Idempotence

Transactional producers require producer idempotence to support transactional consistency. The Kafka client enables the relevant settings when transactions are configured; do not arbitrarily disable idempotence or override conflicting producer properties.

Producer idempotence and transactions have different scopes:

- Idempotence prevents duplicates caused by retries of the same producer sequence within Kafka's supported scope.
- Transactions combine multiple output records and input offsets into one atomic commit/abort unit.
- Neither automatically deduplicates side effects in databases or HTTP services.

## 3. Configuring Transactions in Spring Boot

### 3.1. Declaring `transaction-id-prefix`

With Spring Boot, configure transactional producers via `spring.kafka.producer.transaction-id-prefix`:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      transaction-id-prefix: ${INSTANCE_ID:local}-order-service-
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
    consumer:
      group-id: order-transformer
      enable-auto-commit: false
      isolation-level: read_committed
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
```

`INSTANCE_ID` must be unique among concurrently running instances, such as a pod name or a platform-assigned instance identifier. The value `local` is suitable only for a single local instance at a time.

When a transaction ID prefix is configured, Spring Boot can create a transactional `ProducerFactory` and related transaction beans depending on the Boot version. Verify the actual beans in the ApplicationContext. If the application needs a manager bean with a specific name or configuration, declare it explicitly as shown next.

### 3.2. Declaring `KafkaTransactionManager`

```java
@Configuration
public class KafkaTransactionConfiguration {

    @Bean
    KafkaTransactionManager<String, String> kafkaTransactionManager(
            ProducerFactory<String, String> producerFactory) {
        return new KafkaTransactionManager<>(producerFactory);
    }
}
```

The manager bean uses the same `ProducerFactory` as `KafkaTemplate`. When an application has multiple transaction managers, name them clearly and specify the manager in `@Transactional` so Spring does not pick the wrong one.

Do not create a `KafkaTransactionManager` over a factory without a transaction ID prefix. If the factory is not transactional, the manager cannot open valid Kafka transactions.

Spring Boot typically enables annotation-driven transaction management when appropriate transaction infrastructure is present. In Spring Framework applications without Boot, enable `@EnableTransactionManagement` so `@Transactional` is processed via proxy.

### 3.3. Java Configuration Without Boot

In Spring applications without Boot, manually configure producer properties, factory, template, and transaction manager:

```java
@Configuration
public class KafkaConfiguration {

    @Bean
    ProducerFactory<String, String> producerFactory() {
        Map<String, Object> props = new HashMap<>();
        props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class);
        props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class);

        DefaultKafkaProducerFactory<String, String> factory =
            new DefaultKafkaProducerFactory<>(props);
        factory.setTransactionIdPrefix("order-service-local-");
        return factory;
    }

    @Bean
    KafkaTemplate<String, String> kafkaTemplate(
            ProducerFactory<String, String> producerFactory) {
        return new KafkaTemplate<>(producerFactory);
    }

    @Bean
    KafkaTransactionManager<String, String> kafkaTransactionManager(
            ProducerFactory<String, String> producerFactory) {
        return new KafkaTransactionManager<>(producerFactory);
    }
}
```

This is a minimal configuration example. Production requires security, retries, timeouts, matching serializers, and a unique transaction ID prefix per instance.

## 4. Sending Multiple Records in `@Transactional`

### 4.1. Transaction for a Service Method

When a method is annotated with `@Transactional` referencing `KafkaTransactionManager`, sends via `KafkaTemplate` share the Kafka transaction active on that thread.

```java
@Service
public class OrderEventService {

    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderEventService(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    @Transactional(transactionManager = "kafkaTransactionManager")
    public void publishOrderEvents(String orderId,
                                   String orderCreated,
                                   String auditEvent) {
        kafkaTemplate.send("orders", orderId, orderCreated);
        kafkaTemplate.send("order-audit", orderId, auditEvent);
    }
}
```

When the method returns normally, Spring commits the Kafka transaction. If the method throws an exception matching rollback rules, Spring rolls back the transaction and records sent within it are not exposed as committed output.

### 4.2. Exceptions Must Propagate to the Transaction Boundary

If code catches an exception, logs it, and returns normally, Spring may commit the transaction because the method completed cleanly from the transaction interceptor's perspective.

Pattern to avoid:

```java
@Transactional(transactionManager = "kafkaTransactionManager")
public void publish(String key, String value) {
    try {
        kafkaTemplate.send("orders", key, value);
        validateBusinessRule();
    } catch (RuntimeException ex) {
        log.error("Publish failed", ex);
        // Swallowing the exception: the transaction may commit unless marked rollback-only.
    }
}
```

If you catch an exception for extra logging, rethrow it or mark the transaction rollback-only using Spring's API. Also remember the default rule: Spring normally rolls back on unchecked exceptions and `Error`; checked exceptions require explicit rollback rules if rollback is desired.

### 4.3. Asynchronous Sending Does Not Mean the Transaction Has Committed

`KafkaTemplate.send()` returns an asynchronous result. Returning a future does not mean the broker has committed the transaction. The transaction manager finishes the transaction when the method exits; send errors may surface in the future or during flush/commit.

In real applications:

- Do not ignore exceptions raised during sending or committing.
- Do not spawn fire-and-forget tasks running after the transactional method finishes if those tasks must participate in the current transaction.
- Keep record sends within the same transaction boundary and thread context.
- If waiting on individual send futures to inspect outcomes, handle futures in a controlled manner without unbounded waits.

### 4.4. Scope of `@Transactional`

Spring transactions are typically applied via proxies. Calling a transactional method from another method on the same object (self-invocation) bypasses the proxy and will not start a new transaction as expected. Place transaction boundaries on service beans invoked through Spring proxies or use explicit programmatic transaction management.

If a listener container has already opened a Kafka transaction and the listener calls a `@Transactional` service method using the same `KafkaTransactionManager` with default `REQUIRED` propagation, the service method joins the active transaction. If the service specifies a different transaction manager, that is a separate resource transaction and does not automatically become part of the Kafka transaction.

When multiple `PlatformTransactionManager` beans exist, always specify the exact manager:

```java
@Transactional(transactionManager = "kafkaTransactionManager")
```

Never assume `@Transactional` will automatically pick the Kafka manager just because the method calls `KafkaTemplate`.

## 5. Using `KafkaTemplate.executeInTransaction()`

If you prefer not to define transaction boundaries via annotations, you can use a callback:

```java
public void publishOrder(String orderId,
                         String createdEvent,
                         String auditEvent) {
    kafkaTemplate.executeInTransaction(operations -> {
        operations.send("orders", orderId, createdEvent);
        operations.send("order-audit", orderId, auditEvent);
        return null;
    });
}
```

`executeInTransaction()` begins and ends a Kafka transaction around the callback. If the callback finishes normally, the transaction commits; if it throws an exception, the transaction aborts and the exception propagates.

`executeInTransaction()` creates a transaction local to the callback; do not use it inside a listener expecting that transaction to automatically include the listener container's input offset. Inside a listener already running a container-managed transaction, send normally with `KafkaTemplate` to join the active transaction.

Choosing between the two approaches:

| Approach | Best Suited When |
|---|---|
| `@Transactional` + `KafkaTransactionManager` | You want service-method transaction boundaries integrated with Spring transaction abstraction |
| `KafkaTemplate.executeInTransaction()` | You want a short, local Kafka transaction wrapped directly in a callback |

`executeInTransaction()` does not automatically put input consumer offsets into the transaction. For consume-transform-produce, use listener container transactions or an appropriate transactional offset management API. Likewise, do not assume this callback joins database transactions or turns two resources into a distributed transaction.

## 6. Transactions for Listener Containers

### 6.1. The Container Starts a Transaction Before Calling the Listener

For consume-process-produce, the natural integration is configuring `KafkaTransactionManager` on the listener container factory.

The container performs:

1. Poll records from Kafka.
2. Start a Kafka transaction for the listener invocation.
3. Invoke the `@KafkaListener` method.
4. Sends via `KafkaTemplate` join the active transaction.
5. If the listener completes normally, the container sends input offsets into the transaction and commits.
6. If the listener throws an exception, the container rolls back the transaction; input offsets are not committed in that transaction.

With record listeners, the transaction typically wraps each record invocation; with batch listeners, it wraps the batch processing call. Exact details depend on listener type and container configuration.

### 6.2. Configuring the Listener Container Factory

Example with modern Spring Kafka APIs:

```java
@Configuration
public class TransactionalListenerConfiguration {

    @Bean
    ConcurrentKafkaListenerContainerFactory<String, String>
            kafkaListenerContainerFactory(
                    ConsumerFactory<String, String> consumerFactory,
                    KafkaTransactionManager<String, String> kafkaTransactionManager) {

        var factory = new ConcurrentKafkaListenerContainerFactory<String, String>();
        factory.setConsumerFactory(consumerFactory);
        factory.getContainerProperties()
            .setKafkaAwareTransactionManager(kafkaTransactionManager);
        return factory;
    }
}
```

`setKafkaAwareTransactionManager()` is used in modern Spring Kafka versions. In older versions, the `ContainerProperties` transaction manager setter may be named `setTransactionManager()`; check Javadoc for your exact project version because the older API was replaced/deprecated in newer releases.

When using Spring Boot, you can customize the default factory using `ConcurrentKafkaListenerContainerFactoryConfigurer` to keep Boot defaults and attach the transaction manager. Avoid accidentally dropping deserializers, error handlers, or consumer settings when replacing the default factory.

### 6.3. Listener Reading, Processing, and Writing Output

```java
@Component
public class OrderTransformer {

    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderTransformer(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    @KafkaListener(topics = "orders", groupId = "order-transformer")
    public void transform(String orderEvent) {
        String output = enrich(orderEvent);
        kafkaTemplate.send("order-enriched", extractOrderId(orderEvent), output);
    }
}
```

When the listener container is configured with `KafkaTransactionManager`, the `send()` call joins the container-started transaction. When the method returns normally, the container includes the input record's offset in the same transaction and commits.

If `enrich()` or the listener throws an exception before commit, the transaction rolls back. Output records sent inside the transaction do not become committed output, nor is the input offset committed by that transaction.

### 6.4. Downstream Consumers Must Use `read_committed`

To read only outputs of committed transactions, downstream consumers need:

```yaml
spring:
  kafka:
    consumer:
      isolation-level: read_committed
```

`read_uncommitted` consumers can observe records from uncommitted or aborted transactions. When a pipeline relies on transactions to keep outputs and input offsets consistent, downstream consumers should use `read_committed` to observe only committed results.

`read_committed` consumers may wait when an open transaction exists on a partition because the Last Stable Offset has not advanced past that transaction. Keep transactions short and complete them promptly.

## 7. Rollback, Retry, and Redelivery

### 7.1. Listener Throws an Exception

When a listener container manages a Kafka transaction and the listener throws an exception:

- The current Kafka transaction rolls back/aborts.
- Output records in the transaction are not exposed to `read_committed` consumers as committed outputs.
- Input offsets in the transaction are not committed.
- The container executes recovery/retries per configuration; records may be redelivered.

Rollback does not immediately delete physically appended log records. Kafka uses transaction markers and isolation levels to determine which records count as committed.

### 7.2. Retries After Rollback

Spring Kafka supports post-rollback handling via `DefaultAfterRollbackProcessor`. You can configure retries/backoff and, after exhausting attempts, route records to a Dead Letter Topic via a recoverer.

Conceptual policy diagram:

```text
Listener processes record
       |
       +-- Success --> commit output + input offset
       |
       +-- Exception --> rollback transaction
                            |
                            v
                     Retry per backoff
                            |
                  +---------+---------+
                  |                   |
           Retries left         Exhausted
                  |                   |
                  v                   v
              Redeliver          Recover / DLT
```

If the DLT recoverer also publishes via Kafka, recovery can be configured inside a transaction according to your Spring Kafka version and error handler capabilities. Verify that `commitRecovered`, the transaction manager, and the recoverer coordinate properly; do not assume every DLT flow is atomic by default.

### 7.3. Retries Do Not Replace Idempotency

Records can be reprocessed due to rollbacks, rebalances, or restarts. If a listener updates a database before the Kafka transaction commits, the database update may have already committed even though the Kafka transaction rolled back.

To survive redelivery:

- Attach a stable event ID to every event.
- Use an inbox/deduplication table with a unique constraint.
- Perform deduplication and business updates inside the same database transaction.
- Execute side effects only after confirming the event has not yet been processed.
- For HTTP/payment APIs, pass an idempotency key if supported by the target system.

## 8. Kafka Transactions vs. Database Transactions

### 8.1. `KafkaTransactionManager` Only Manages Kafka

Suppose a listener both updates a database and writes to an output topic:

```text
Input Kafka
    |
    v
Listener
    |--------------------|
    v                    v
Update database      Send output Kafka
    |                    |
    v                    v
DB commit            Kafka commit + input offset
```

Database transactions and Kafka transactions are two separate resource transactions. `KafkaTransactionManager` cannot roll back a committed database transaction; `DataSourceTransactionManager` cannot automatically roll back a committed Kafka transaction either.

### 8.2. Transaction Synchronization Is Not Distributed Atomic Commit

Spring offers transaction synchronization across transaction managers in certain setups. While that can coordinate commit/rollback ordering between resources, it does not create an atomic XA transaction spanning Kafka and a database.

If the first resource commits and the second fails, an inconsistency window still exists. Do not describe multi-transaction-manager configurations as end-to-end exactly-once without an actual distributed commit protocol and matching recovery capabilities.

### 8.3. Inbox Pattern for Kafka-to-Database

When a consumer updates a database, use the inbox pattern:

1. Start a database transaction.
2. Insert the event ID into an inbox table with a unique constraint.
3. If the event ID is new, execute the business update.
4. Commit the database transaction.
5. Then let the Kafka listener container commit the input offset.
6. If the process crashes between steps 4 and 5, the record is redelivered, yet the inbox recognizes the duplicate and skips reapplying the business update.

As a result, Kafka can deliver multiple times, while the database applies the business effect once per event ID.

### 8.4. Outbox Pattern for Database-to-Kafka

When a request updates a database and must emit an event, write business state and an outbox row inside the same database transaction. A publisher or CDC connector reads the outbox and sends the event to Kafka. If the publisher crashes after Kafka accepts the event but before marking the outbox row sent, the event may be sent again; downstream consumers still need idempotency.

Outbox ensures events are not detached from database write transactions. It does not require a Kafka transaction manager to manage the database.

## 9. Choosing the Right Transaction Boundary

| Requirement | Typically Appropriate Implementation |
|---|---|
| Service publishes multiple Kafka records as a unit | `@Transactional` with `KafkaTransactionManager` |
| A block of code needs a local Kafka transaction | `KafkaTemplate.executeInTransaction()` |
| Listener reads input, writes output topic, and commits input offset together | Kafka transaction on the listener container |
| Listener only updates a database | Database transaction + inbox/idempotency; container manages Kafka offset after listener succeeds |
| Listener updates both a database and Kafka | Inbox/outbox or coordinated recovery workflow; do not assume cross-resource atomicity |
| Complex Kafka-to-Kafka stream processing | Kafka Streams with suitable processing guarantees or designed listener transactions |

Do not open overly broad transactions. A transaction should wrap only the Kafka operations that must commit/abort together; never hold a transaction open while waiting on users, calling slow external APIs, or doing unrelated work.

## 10. Configuring and Operating Transactions in Spring Kafka

### 10.1. Unique Transaction ID Prefix

Each application instance can run multiple listener threads and producers. Spring Kafka uses the transaction ID prefix to generate transactional IDs for managed producers. The prefix must be distinct across concurrently active instances.

Deployment example:

```text
order-transformer-pod-a-
order-transformer-pod-b-
order-transformer-pod-c-
```

Do not reuse the same static prefix across all pods if doing so causes producers to generate identical transactional IDs. Producer fencing occurs when a new producer takes over the same ID; unexpected fencing can cause repeated listener failures.

### 10.2. Transaction Timeout

`transaction.timeout.ms` bounds how long a Kafka transaction may stay open; brokers enforce `transaction.max.timeout.ms` as an upper limit. Choose a timeout long enough for normal processing but not excessively long, as lingering open transactions hold back the Last Stable Offset and block `read_committed` consumers.

Measure record/batch processing time, output sends, and commits under peak load before choosing a timeout.

### 10.3. Consumer Auto-Commit

When using listener container transactions, do not enable Kafka consumer offset auto-commit. The container coordinates offsets with the Kafka transaction. Typical configuration:

```yaml
spring:
  kafka:
    consumer:
      enable-auto-commit: false
```

Do not call `consumer.commitSync()` manually inside a listener using container-managed transactions to commit the same offsets outside the transaction boundary.

### 10.4. Security and ACLs

Transactional producers need permissions to write to topics and use transactional IDs. Consumers need permissions to read topics, join groups, and related operations. If transactions fail to initialize, check ACLs on topics, groups, and transactional IDs—not just standard produce permissions.

## 11. Observability and Troubleshooting

When transactions fail to commit or listeners loop, check in order:

1. Does ProducerFactory have a transaction ID prefix?
2. Does `KafkaTransactionManager` share the same ProducerFactory as `KafkaTemplate`?
3. Is the listener container configured with the Kafka-aware transaction manager?
4. Does `@Transactional` specify the right manager and go through a Spring proxy?
5. Are exceptions caught/swallowed before reaching the transaction boundary?
6. Is another producer instance sharing the same transaction ID prefix/ID and fencing the active producer?
7. Does transaction duration exceed `transaction.timeout.ms`?
8. Are downstream consumers using `read_committed`?
9. Is the listener rolling back repeatedly due to a poison message or database failure?
10. If database side effects exist, are inbox/idempotency protections in place for redelivery?

Useful metrics/logs:

- Transaction commits/aborts and transaction duration.
- Producer send, commit, abort, and fencing errors.
- Listener errors, retry counts, and DLT record counts.
- Consumer lag and duration of stalled partition progress.
- Transaction coordinator request latency and coordinator errors.
- Event ID, topic, partition, offset, group ID, and transaction ID in logs.

Exact metric names depend on the Kafka client, Spring Kafka, and monitoring stack. Do not log full payloads if they contain personal data or secrets.

## 12. Testing Failure Scenarios

Transaction tests must verify both output topics and input offsets, not just that the listener method was invoked.

| Scenario | Expected Outcome with Kafka Transactions |
|---|---|
| Listener succeeds | Output and input offset commit together |
| Listener throws exception after sending output | Transaction rolls back; `read_committed` consumers do not see committed output, input is re-read |
| Process crashes mid-transaction | Old transaction is resolved by coordinator; input reprocesses if offset was not committed |
| Producer is fenced | Old instance cannot keep committing; stop/restart the proper logical instance |
| Downstream uses `read_committed` | Receives only committed transaction outputs |
| Downstream uses `read_uncommitted` | May see uncommitted/aborted records; unsuitable for verifying EOS |
| Database commits, Kafka rolls back | Input redelivery does not repeat business updates thanks to inbox |

Test against a real broker or equivalent integration environment capable of running transactions, restarting processes, and inspecting offsets. Mocking `KafkaTemplate` cannot verify the transaction coordinator, transaction markers, or read isolation.

## 13. Common Mistakes and Anti-Patterns

| Anti-Pattern | Consequence | Appropriate Practice |
|---|---|---|
| Creating `KafkaTransactionManager` with a non-transactional ProducerFactory | Cannot start Kafka transactions | Configure transaction ID prefix first |
| Sharing the same transactional ID across multiple running instances | Producers fence one another | Use a unique prefix per instance |
| Calling `KafkaTemplate` without a transaction boundary | Sends may not share a transaction as intended | Use `@Transactional`, container transactions, or `executeInTransaction()` |
| `@Transactional` selects the wrong database manager | Kafka sends do not join the Kafka transaction | Specify `transactionManager = "kafkaTransactionManager"` |
| Catching and swallowing exceptions | Spring may commit the transaction | Rethrow or mark rollback-only |
| Calling `executeInTransaction()` expecting input offsets to commit together | Output and input offsets are not in the same transaction | Use listener container transactions for consume-transform-produce |
| Enabling auto-commit in transactional listeners | Offsets can commit independently | Disable auto-commit and let the container manage offsets |
| Calling `commitSync()` manually in a transactional listener | Breaks transaction boundaries | Let the container send offsets into the transaction |
| Downstream using `read_uncommitted` | May read uncommitted/aborted output | Use `read_committed` |
| Thinking Kafka transactions roll back databases | DB side effects may still commit | Use inbox/outbox and idempotency |
| Keeping transactions open across slow external API calls | Timeouts, blocked LSO, and higher latency | Keep transactions short and separate external side effects |
| Retrying poison messages forever | Partitions stall and lag spikes | Use bounded retries, backoff, and DLT |

## 14. Implementation Checklist

- ProducerFactory is configured as transactional with a transaction ID prefix.
- Prefix is unique across active application instances.
- `KafkaTransactionManager` shares the same ProducerFactory as KafkaTemplate.
- `@Transactional` methods specify the right transaction manager.
- Listener containers are configured with a Kafka-aware transaction manager when read-process-write is needed.
- Consumer auto-commit is disabled when the container manages offsets transactionally.
- Kafka outputs and input offsets share the same transaction boundary.
- Downstream consumers use `read_committed` when they must see only committed outputs.
- Listeners never swallow exceptions in ways that cause unintended commits.
- Retries, backoff, and DLT are bounded and tested.
- Transaction timeout fits processing time and broker max timeout.
- Database/HTTP side effects have dedicated inbox/outbox or idempotency.
- Logs/metrics cover commits, aborts, fencing, retries, DLT, and lag.
- Crashes, rollbacks, producer fencing, and redelivery have been tested.

## 15. Self-Check Questions

1. Which resource does `KafkaTransactionManager` manage?
2. Why does ProducerFactory need a transaction ID prefix?
3. How does `transactionIdPrefix` differ from `group.id`?
4. When using `@Transactional`, how does `KafkaTemplate` join the active transaction?
5. Why can swallowing exceptions cause a transaction to commit unexpectedly?
6. How does `executeInTransaction()` differ from transactions managed by a listener container?
7. How does the listener container coordinate output records and input offsets?
8. Why should downstream consumers use `read_committed`?
9. What happens when a listener throws an exception after already sending output?
10. How can retries after rollback cause database side effects to repeat?
11. Why does KafkaTransactionManager not create atomic transactions with databases?
12. Which failure windows do inbox and outbox solve?
13. Why should auto-commit be disabled when the container manages offsets with Kafka transactions?
14. Which metrics help detect long-running transactions or producer fencing?

## Conclusion

`KafkaTransactionManager` connects Kafka transactions with Spring's transaction abstraction. In producer services, `@Transactional` or `KafkaTemplate.executeInTransaction()` can group multiple sends into one Kafka transaction. In consume-process-produce pipelines, the listener container must be configured with the transaction manager so output records and input offsets commit together; listener errors roll back the transaction and allow records to redeliver. Downstream consumers need `read_committed` to see only committed outputs. When also updating databases or calling HTTP APIs, use inbox/outbox and idempotency because Kafka transactions do not automatically span systems outside Kafka.
