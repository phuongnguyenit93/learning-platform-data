# Classifying Retriable, Abortable, and Fatal Producer Errors

A Kafka transactional producer can encounter errors when initializing transactions, sending records, sending consumer offsets, or finishing a transaction. How you handle an error depends on the **exception type and the operation being performed**. Some errors only require retrying the exact operation; some make the current transaction uncommittable and require aborting; and others put the producer into a fatal state, forcing you to close the producer.

Misclassifying errors can cause an application to commit an invalid transaction, abort a transaction whose commit is actually completing, or continue using a fenced producer. This lesson establishes how to recognize the three error categories, explains the transactional producer lifecycle, and provides handling patterns in the Kafka Java client and Spring Kafka.

## 1. What states does a transactional producer have?

When **transactional.id** is configured, the Kafka producer uses idempotence and the transaction mechanism. One producer can have at most one open transaction at a time.

`transactional.id` should remain stable for the same logical producer across restarts and unique among concurrently active producers. `initTransactions()` recovers transaction state from a previous session using the same ID: open transactions from a dead session are aborted, while transactions in the completion phase are awaited for resolution. This method also retrieves the producer ID and epoch for the current session.

Basic lifecycle:

1. Create the producer with `transactional.id`.
2. Call `initTransactions()` exactly once before transaction operations.
3. Call `beginTransaction()` to start a transaction.
4. Send records; the Kafka client automatically retries retriable requests within configured limits.
5. For consume-transform-produce flows, send input offsets via `sendOffsetsToTransaction()`.
6. Call `commitTransaction()` to commit everything or `abortTransaction()` to cancel everything.

~~~mermaid
flowchart TD
    A["Create producer<br/>transactional.id"] --> B["initTransactions()"]
    B --> C["beginTransaction()"]
    C --> D["send records / offsets"]
    D --> E{"Outcome and error state"}
    E -->|"Retriable"| F["Retry the exact operation"]
    F --> D
    E -->|"Transaction abortable"| G["abortTransaction()"]
    G --> H["Begin a new transaction"]
    E -->|"Fatal error / fenced"| I["close producer"]
    E -->|"All operations succeeded"| J["commitTransaction()"]
    J --> K["Transaction committed"]
~~~

Kafka has a transaction coordinator to manage transaction state. The coordinator records the producer ID/epoch, participating partitions, and the commit or abort decision. Upon completion, Kafka writes transaction markers to relevant partitions. Consumers using `isolation.level=read_committed` only read data belonging to committed transactions; data from aborted transactions is not returned to these consumers.

## 2. Three action categories to distinguish

| Category | State | Correct action |
|---|---|---|
| Retryable | Operation can succeed if retried; producer can still continue per API contract | Retry the exact operation in progress |
| Abortable | Current transaction cannot commit, yet producer can be used for a new transaction after aborting | Call `abortTransaction()`, then start another transaction |
| Fatal | Producer has been fenced or is in an unrecoverable state | Close the producer; create a new instance after resolving the root cause |

Do not classify solely by the parent class name `KafkaException`. That class can wrap fatal errors, abortable errors, or unexpected errors. Examine the specific exception, root cause, and the API just called.

## 3. Retriable errors

Retriable errors usually stem from a temporarily unavailable coordinator, network timeouts, or requests that have not yet received a response. When the API allows retrying, retry **the exact operation that failed**.

Examples:

- The Kafka client automatically retries retriable request errors while sending records.
- At the request layer, errors like `NetworkException`, `NotCoordinatorException`, or `CoordinatorNotAvailableException` can often recover once the client reconnects or refreshes coordinator metadata.
- `initTransactions()` can be called again if initialization timed out or the thread was interrupted before initialization succeeded.
- `commitTransaction()` can be retried upon receiving `TimeoutException` or `InterruptException`.
- `abortTransaction()` can also be retried if it hits a timeout or interrupt.

### Special behavior of commitTransaction()

If `commitTransaction()` times out, the producer cannot be sure whether the coordinator received and completed the commit request. The request may have reached the broker while the response did not return in time. Therefore:

- You can retry `commitTransaction()` to receive the final outcome.
- Do not call `abortTransaction()` while the commit may be completing.
- Do not start a new transaction on the same producer while the commit outcome remains unresolved.
- If the application decides not to retry, close the producer.

This is a critical rule: **a commit timeout does not mean the transaction aborted**.

### Timeout during abortTransaction()

`abortTransaction()` can also time out after the request has reached the broker. If you want to keep using the producer, retry `abortTransaction()` itself to finish the abort operation. Do not switch to `commitTransaction()` because the abort may be completing at the coordinator. If you do not retry, close the producer.

### Where to retry?

| Operation | Common errors | Action |
|---|---|---|
| `initTransactions()` | `TimeoutException`, `InterruptException` | Retry initialization; once initialization succeeds, do not call it again during that producer's lifecycle |
| Sending records | Transient network/request errors | Kafka client retries automatically; if a send ultimately fails unrecoverably inside a transaction, handle under abort/fatal |
| `sendOffsetsToTransaction()` | Timeout resolving metadata/sending offsets | Handle according to API contract and transaction state; do not commit offsets separately |
| `commitTransaction()` | `TimeoutException`, `InterruptException` | Retry the same commit; do not abort or start a new transaction |
| `abortTransaction()` | `TimeoutException`, `InterruptException` | Retry the same abort; do not switch to commit |

Do not build infinite retry loops for every exception. Retries must have deadlines and logging. If an operation cannot be confirmed within operational limits, close the producer per the API contract and recover with a new producer using the same `transactional.id` when appropriate.

## 4. Errors that require aborting the transaction

An abortable error makes the current transaction uncommittable, while the producer has not entered a fatal state. The application must cancel the open transaction before starting another transaction.

Common cases:

- A `send()` in the transaction finishes with an unrecoverable error; `commitTransaction()` reports the error of that failed send and does not commit the transaction.
- `sendOffsetsToTransaction()` throws `CommitFailedException`, for example because the consumer was removed from the group before offsets were added to the transaction.
- Business logic detects invalid data or an unmet business condition, and the entire current batch must be canceled to avoid emitting partial output.
- The Kafka client indicates the transaction is in an abortable state.

When abort succeeds:

- Records already written in the transaction are marked aborted.
- `read_committed` consumers do not see records belonging to that transaction.
- Offsets sent in the transaction are also not committed.
- The application can begin a new transaction on the still-valid producer.

With a transactional producer, `KafkaProducer` does not require the application to attach callbacks or call `get()` on every `Future` solely to detect send failures. If a send inside the transaction fails unrecoverably, `commitTransaction()` reports that error and the transaction does not commit. Callbacks remain useful for telemetry, but exceptions thrown from a callback do not automatically abort the transaction.

### Example: one record in a batch fails to send

Suppose a transaction sends three records A, B, C. A and B were appended by the broker, yet C hits an unrecoverable error. On commit, the producer reports that the transaction cannot commit. The application must abort so A and B do not become committed output either. If you simply skipped C and continued the transaction, downstream consumers could see a partial batch and violate atomicity.

### Abort then retry a new transaction

After a successful abort, you can rerun the entire unit of business work if:

- The input data still exists and can be re-read.
- Side effects outside Kafka have not occurred or are protected by idempotency.
- The root cause of the error is recoverable.
- Retries are bounded and use backoff.

Do not automatically retry schema errors, authorization errors, oversized records, or logic bugs indefinitely. Those errors require fixing data/configuration or routing the event to a separate handling path.

## 5. Fatal errors: must close the producer

Fatal errors render the transactional producer unable to continue operating. Calling `abortTransaction()` will not recover the producer if it has already been fenced or is in a fatal state.

Typical exceptions:

| Exception | Meaning | Action |
|---|---|---|
| `ProducerFencedException` | Another producer using the same `transactional.id` took over; current instance is a zombie | Close the current producer |
| `InvalidProducerEpochException` | Producer sent with an old epoch | Close the producer |
| `OutOfOrderSequenceException` | Sequence number is no longer valid per producer/broker state | Close the producer |
| `UnsupportedVersionException` | Broker does not support the required transaction API/protocol | Close the producer and address version compatibility |
| `AuthorizationException` in transaction operations | Principal lacks permission on the transactional ID or required resources | Close the producer; fix ACLs before recreating |
| `FencedInstanceIdException` when sending offsets with group metadata | Consumer instance was fenced due to invalid or duplicate group/member identity | Close current producer/flow and fix membership |

Once a producer is fatal, subsequent API calls may keep throwing `KafkaException` wrapping the same root error. Do not reuse that instance.

### Producer fencing and transactional.id

`transactional.id` must be:

- Stable for the same logical producer across restarts so Kafka can recover old transactions.
- Unique across concurrently active producers.
- Not accidentally shared across multiple independent replicas.

When a new instance starts with the same `transactional.id`, `initTransactions()` obtains a new producer ID/epoch and fences the old instance. This prevents a zombie producer from continuing to write data.

If two replicas use the same ID and keep restarting, they can fence each other, causing repeated `ProducerFencedException` errors. Fix how IDs are assigned; do not solve this by increasing retries.

## 6. Data errors and application state errors

Not every exception falls into the three broker error categories:

| Error | Cause | How to handle |
|---|---|---|
| `SerializationException` | Object cannot be serialized or serializer/schema is wrong | Fix payload/serializer; if the transaction already sent other records and needs atomicity, abort the transaction |
| `RecordTooLargeException` | Record exceeds configured limit | Reduce payload or adjust limits in a controlled manner; do not retry as-is |
| `IllegalStateException` | Calling APIs in the wrong lifecycle order, e.g., committing before begin or beginning before previous transaction finished | Fix application logic; do not blindly retry |
| `CommitFailedException` | Consumer lost permission to commit offsets for the group, usually due to rebalance/fencing | Abort the transaction holding output and reprocess input per group state |
| `TimeoutException` on commit/abort | Did not receive acknowledgment in time; operation may have reached broker | Retry the exact current operation; do not turn commit into abort or vice versa |

`KafkaException` is a general base class. Inspect the cause chain and producer state; do not treat every `KafkaException` as abortable. Fatal exceptions must be caught explicitly before handling the abortable group.

## 7. Decision sequence when encountering an exception

~~~mermaid
flowchart TD
    A["Exception from producer API"] --> B{"Fatal exception?"}
    B -->|"Yes"| C["close producer<br/>Do not reuse"]
    B -->|"No"| D{"Does API allow retrying the same operation?"}
    D -->|"Yes"| E["Retry that exact operation<br/>within deadline"]
    E --> F{"Outcome obtained?"}
    F -->|"Yes"| G["Proceed according to outcome"]
    F -->|"No"| H["Close producer<br/>and recover in controlled way"]
    D -->|"No"| I{"Is transaction abortable?"}
    I -->|"Yes"| J["abortTransaction()"]
    J --> K["Only after abort succeeds<br/>begin a new transaction"]
    I -->|"No / unclear"| L["Stop flow, inspect<br/>exception and API contract"]
~~~

Check order:

1. Check whether the specific exception belongs to the fatal group.
2. Identify whether the exception came from `initTransactions`, `send`, `sendOffsetsToTransaction`, `commitTransaction`, or `abortTransaction`.
3. If the API specifies it can be retried, retry that exact operation.
4. If the transaction is in an abortable state, abort and only start a new transaction after the abort is confirmed.
5. If fatal or the outcome cannot be safely resolved, close the producer and recover by `transactional.id`.

## 8. Java Kafka Producer example

The example below illustrates producer configuration and error branching. Retrying commit/abort operations is separated because timeouts on those two operations do not permit switching to the opposite operation.

~~~java
import java.time.Duration;
import java.util.Properties;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.errors.AuthorizationException;
import org.apache.kafka.common.errors.FencedInstanceIdException;
import org.apache.kafka.common.errors.InvalidProducerEpochException;
import org.apache.kafka.common.errors.OutOfOrderSequenceException;
import org.apache.kafka.common.errors.ProducerFencedException;
import org.apache.kafka.common.errors.UnsupportedVersionException;
import org.apache.kafka.common.KafkaException;
import org.apache.kafka.common.errors.InterruptException;
import org.apache.kafka.common.errors.TimeoutException;

Properties properties = new Properties();
properties.put("bootstrap.servers", "localhost:9092");
properties.put("transactional.id", "orders-writer-shard-0");
properties.put("key.serializer",
    "org.apache.kafka.common.serialization.StringSerializer");
properties.put("value.serializer",
    "org.apache.kafka.common.serialization.StringSerializer");
properties.put("transaction.timeout.ms", 60_000);

KafkaProducer<String, String> producer =
    new KafkaProducer<>(properties);

try {
    producer.initTransactions();

    producer.beginTransaction();
    try {
        producer.send(new ProducerRecord<>(
            "orders.events", "order-42", "OrderCreated"
        ));
        producer.send(new ProducerRecord<>(
            "orders.audit", "order-42", "Created"
        ));
    } catch (
        ProducerFencedException
        | InvalidProducerEpochException
        | OutOfOrderSequenceException
        | UnsupportedVersionException
        | AuthorizationException fatal
    ) {
        // Producer cannot recover; finally will close the producer.
        throw fatal;
    } catch (KafkaException abortableOrUnexpected) {
        // KafkaException may wrap fatal errors; classify cause/state.
        if (!isAbortableTransactionError(abortableOrUnexpected)) {
            throw abortableOrUnexpected;
        }
        producer.abortTransaction();
        throw abortableOrUnexpected;
    }

    try {
        commitWithRetry(producer, 3);
    } catch (TimeoutException | InterruptException unresolved) {
        // Commit was not confirmed within allowed retries.
        // finally will close the producer; never abort transaction here.
        throw unresolved;
    } catch (
        ProducerFencedException
        | InvalidProducerEpochException
        | OutOfOrderSequenceException
        | UnsupportedVersionException
        | AuthorizationException
        | FencedInstanceIdException fatal
    ) {
        throw fatal;
    } catch (KafkaException abortable) {
        if (!isAbortableTransactionError(abortable)) {
            throw abortable;
        }
        producer.abortTransaction();
        throw abortable;
    }
} finally {
    producer.close(Duration.ofSeconds(10));
}
~~~

In this pattern, `isAbortableTransactionError` is a classifier implemented by the application according to the exception cause and transaction state of your Kafka client version. Fatal errors propagate out and the producer is closed in `finally`. Timeouts after commit retries are handled separately without entering the abort branch. If an error falls outside abortable or fatal, inspect the cause chain and API contract before choosing an action.

### Pattern for handling commit timeouts

~~~java
void commitWithRetry(
    KafkaProducer<String, String> producer,
    int maxAttempts
) {
    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            producer.commitTransaction();
            return;
        } catch (TimeoutException | InterruptException retryable) {
            // Retry commitTransaction() itself.
            // Do not call abortTransaction() or beginTransaction() here.
            if (attempt == maxAttempts) {
                // Commit outcome unconfirmed: caller must close the producer.
                throw retryable;
            }
            backoffBeforeRetry(attempt);
        }
    }
}
~~~

`backoffBeforeRetry` is an application-provided helper. If attempts are exhausted without a result, the caller must close the producer; do not abort the transaction or start another transaction. For `abortTransaction()`, apply the same principle, retrying `abortTransaction()` itself.

## 9. Consume-transform-produce and offset send errors

In a flow where a consumer reads input and a producer writes output, input offsets must be sent into the same transaction:

~~~java
try {
    producer.beginTransaction();
    for (var record : records) {
        producer.send(new ProducerRecord<>(
            "orders.enriched",
            record.key(),
            enrich(record.value())
        ));
    }

    producer.sendOffsetsToTransaction(
        offsetsAfter(records),
        consumer.groupMetadata()
    );

    producer.commitTransaction();
} catch (org.apache.kafka.clients.consumer.CommitFailedException
         groupCommitFailed) {
    // Consumer lost permission to commit offsets (e.g., due to rebalance).
    // Must abort the current transaction's output.
    producer.abortTransaction();
    throw groupCommitFailed;
} catch (
    org.apache.kafka.common.errors.ProducerFencedException
    | org.apache.kafka.common.errors.InvalidProducerEpochException
    | org.apache.kafka.common.errors.FencedInstanceIdException
    | org.apache.kafka.common.errors.UnsupportedVersionException
    | org.apache.kafka.common.errors.AuthorizationException fatal
) {
    // Fatal error: close producer, do not call abort to recover.
    producer.close();
    throw fatal;
}
~~~

`offsetsAfter(records)` must contain the next offset N+1 per partition and include only contiguously processed progress. The consumer must set `enable.auto.commit=false` and not commit offsets via `commitSync()`/`commitAsync()` in this model.

If the consumer was kicked out of the group, `CommitFailedException` indicates offsets cannot be committed. Abort the transaction so output does not become committed data; then let consumer group/rebalance coordinate re-reading.

If `sendOffsetsToTransaction()` throws `TimeoutException`, do not commit offsets via `consumer.commitSync()`. Handle it according to your client version's API contract, keeping the transaction context intact until the outcome is determined; if it cannot be safely resolved, close the producer and let group/transaction recovery handle the next startup.

## 10. Configuring transactional.id and transaction timeout

Example configuration:

~~~properties
bootstrap.servers=localhost:9092
transactional.id=orders-writer-shard-0
transaction.timeout.ms=60000
acks=all
enable.idempotence=true
~~~

When `transactional.id` is configured, idempotence is enabled automatically along with dependent settings. `transaction.timeout.ms` limits how long the broker allows an unfinished transaction to stay open. Brokers have `transaction.max.timeout.ms` to limit the maximum value clients can request.

Do not increase transaction timeout just to mask hung transactions. Transactions kept open too long remain pending and can force `read_committed` consumers to wait for the last stable offset to advance.

Durability of participating topics is also important. Choose `replication factor` and `min.insync.replicas` appropriate for durability requirements, along with producer `acks=all`.

## 11. Configuring Spring Boot and Spring Kafka

Spring Kafka supports transactions via `DefaultKafkaProducerFactory`, `KafkaTransactionManager`, transactional listener containers, and `KafkaTemplate`.

With Spring Boot:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      transaction-id-prefix: ${INSTANCE_ID}-orders-tx-
      acks: all
      properties:
        transaction.timeout.ms: 60000
    consumer:
      enable-auto-commit: false
      properties:
        isolation.level: read_committed
~~~

`INSTANCE_ID` must differ across concurrently running application instances. The producer factory creates transactional producers from the prefix and a suffix; duplicate prefixes across replicas can cause fencing.

Spring Boot can auto-configure `KafkaTransactionManager` when `spring.kafka.producer.transaction-id-prefix` is present. With manual configuration, `KafkaTransactionManager` and `KafkaTemplate` must share the same transaction-capable `ProducerFactory`.

### Local transaction with KafkaTemplate

~~~java
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {

    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderPublisher(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publishOrder(String orderId) {
        kafkaTemplate.executeInTransaction(operations -> {
            operations.send("orders.events", orderId, "OrderCreated");
            operations.send("orders.audit", orderId, "Created");
            return true;
        });
    }
}
~~~

If the callback ends normally, Spring commits the transaction. If an exception escapes the callback, the transaction is rolled back. Do not catch an exception and return normally if business logic requires an abort; doing so causes the framework to treat the callback as successful and commit.

### Transactions in listener containers

When a listener container is configured with `KafkaTransactionManager`, the container starts a transaction before invoking the listener. If the listener succeeds, the container sends offsets into the transaction and commits. If the listener throws an exception, the transaction rolls back and records are handled according to the container/`AfterRollbackProcessor` mechanism.

Example:

~~~java
@KafkaListener(
    topics = "orders.events",
    groupId = "order-projection"
)
public void onOrder(String event) {
    kafkaTemplate.send("orders.processed", event);
}
~~~

For the listener snippet to participate in a Kafka transaction, the listener container must be configured to use `KafkaTransactionManager` and `KafkaTemplate` must use the corresponding transactional producer factory. Simply adding `@KafkaListener` does not enable transactions.

## 12. Kafka transactions and database transactions

Kafka transactions are only atomic within Kafka. If an application simultaneously updates a database, the two transactions do not automatically become a distributed transaction.

Spring can synchronize a Kafka transaction manager with a database transaction manager, yet commits of the two systems still occur sequentially and the second transaction can fail after the first has already committed. For example, the database commits and then Kafka fails to commit; the application needs a compensation strategy or outbox/inbox to recover.

To ensure database business logic is not duplicated when Kafka redelivers records, use inbox/idempotent writes inside the same database transaction. To emit Kafka events alongside database changes, consider the Transactional Outbox. Do not treat `@Transactional` combined with multiple transaction managers as proof that two systems commit with absolute atomicity.

## 13. Monitoring and diagnostics

Monitor:

- Number of transactions started, committed, and aborted.
- Transaction abort rate and causes.
- Producer fencing, invalid epoch, and out-of-order sequence errors.
- Coordinator errors, request timeouts, and commit/abort durations.
- Transactions open too long or exceeding `transaction.timeout.ms`.
- Duplicate `transactional.id` across instances.
- Consumer lag and last stable offset when using `read_committed`.
- ACLs for transactional IDs, topics, and consumer groups.

When seeing `ProducerFencedException`, first check whether two producers are running with the same `transactional.id`. When seeing `CommitFailedException` in `sendOffsetsToTransaction`, check rebalances and partition ownership. When seeing timeouts on commit/abort, identify the exact operation in progress before deciding to retry or close the producer.

## 14. Self-check exercises

1. A `commitTransaction()` throws `TimeoutException`. Why must you not immediately call `abortTransaction()`?
2. A `sendOffsetsToTransaction()` throws `CommitFailedException` because the consumer was kicked from the group. What must you do with the current transaction?
3. Why does `ProducerFencedException` require closing the producer?
4. What symptom can two replicas using the same `transactional.id` cause?
5. After `abortTransaction()` times out, which operation can be retried?
6. Why is `KafkaException` insufficient on its own to conclude an error is abortable?
7. How does Spring Boot use `transaction-id-prefix` to create transactional producers for multiple instances?

## Conclusion

Transactional producer errors must be handled according to the specific exception and the operation in progress. Retryable errors require retrying the exact API call; abortable errors require aborting the current transaction before beginning a new one; fatal errors such as producer fencing, invalid epoch, out-of-order sequence, unsupported version, or authorization require closing the producer.

In particular, timeouts on `commitTransaction()` or `abortTransaction()` can occur after the request has reached the broker. Retry the same operation; do not turn commit into abort or vice versa. Designing a stable yet unique `transactional.id`, configuring a sensible transaction timeout, and monitoring coordinator/fencing help producers recover safely when the cluster or application fails.

## References

- [Apache Kafka 4.4 – KafkaProducer Java API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/producer/KafkaProducer.html)
- [Spring for Apache Kafka – Transactions](https://docs.spring.io/spring-kafka/reference/kafka/transactions.html)
