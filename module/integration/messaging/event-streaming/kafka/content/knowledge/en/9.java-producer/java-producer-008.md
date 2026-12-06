# flush, close, and Controlled Application Shutdown

Kafka Producers send records asynchronously. After an application calls `send()`, a record may still reside in the accumulator or await broker acknowledgement. Therefore, when finishing a job, stopping a service, or shutting down a JVM, the application must follow a procedure to complete pending sends and release producer resources.

Three operations often mentioned together are `flush()`, `close()`, and controlled shutdown, each serving a distinct role:

- `flush()` creates a synchronization barrier: it pushes records sent prior to the call out of the buffer and waits for their send outcomes to complete.
- `close()` ends the producer lifecycle: it stops accepting new sends, waits for in-flight requests within a timeout, and releases threads, sockets, buffers, and associated resources.
- Controlled shutdown coordinates the entire application: it stops accepting new work, completes or drains workers, settles transactions/offsets if any, and only then closes the producer and dependent components.

Understanding these steps prevents losing buffered records, closing the producer while workers are still calling `send()`, and keeping the JVM alive indefinitely due to a hung send operation.

## 1. Why are flush and close needed?

`KafkaProducer.send()` usually returns quickly after placing the record into a buffer. A background producer thread groups records by partition, builds batches, compresses them, and sends Produce requests to brokers. Results are delivered via `Future<RecordMetadata>` or callbacks.

```mermaid
flowchart TD
    A["Application calls send(record)"] --> B["Record enters producer accumulator"]
    B --> C["Batched by partition"]
    C --> D["Sender transmits Produce request"]
    D --> E["Broker processes and responds"]
    E --> F["Future / callback completes"]
    G["flush()"] -.->|Push pending batches and wait for results| C
    H["close()"] -.->|Terminate producer after handling pending sends| D
```

If an application terminates immediately after `send()` without waiting for the producer to finish, records may not yet have been transmitted or acknowledged. When a producer is forcefully closed or the JVM terminates abruptly, buffered records may never be delivered to brokers.

Modern producers maintain dedicated buffers and sender threads, so applications do not need to call `flush()` after every record. Normally, allow the producer to batch naturally while the service runs and introduce flush points only when a completion boundary is genuinely required.

## 2. How does `flush()` work?

`flush()` makes records currently buffered at call time eligible for immediate sending—even if `linger.ms` has not expired—and blocks the calling thread until all sends submitted before `flush()` have completed. Corresponding callbacks are also invoked before `flush()` returns.

Example:

```java
try (KafkaProducer<String, String> producer = new KafkaProducer<>(props)) {
    producer.send(new ProducerRecord<>("orders", "order-1", "CREATED"));
    producer.send(new ProducerRecord<>("orders", "order-2", "CONFIRMED"));

    // Wait for the records sent above to complete.
    producer.flush();

    // The producer remains open and can still accept new send() calls.
    producer.send(new ProducerRecord<>("orders", "order-3", "SHIPPED"));
}
```

After `flush()`, the producer continues operating normally, and the application can keep sending new records. `flush()` does not close sockets, stop the sender thread, or dispose of the producer.

### What flush guarantees and does not guarantee

- Flush waits for records sent prior to the call to complete on the producer side, whether they succeed or fail.
- Flush may cause partially filled batches to be sent early, impacting batching efficiency and throughput.
- Flush does not return a list of per-record outcomes. Inspect callbacks or `Future` instances to learn whether specific records succeeded or failed.
- Flush does not increase durability on its own. Acknowledgement guarantees still depend on `acks`, replication factor, ISR, and `min.insync.replicas`.
- Flush does not mean the broker called `fsync` for each record. Kafka relies heavily on OS page cache and replication; client-side flush is purely a producer send-lifecycle barrier.
- Flush does not commit a Kafka transaction. With transactional producers, the application must still explicitly call `commitTransaction()` or `abortTransaction()` according to business outcomes.

`flush()` is generally appropriate when an application needs a clear barrier, such as after submitting a batch of work and before proceeding to the next step. Avoid calling flush after every record, as doing so breaks batching, increases small requests, and hurts throughput.

### Send errors must be observed via callback or Future

`flush()` waits for sends to finish, but does not convert asynchronous errors into a single aggregated exception for the application to catch. Record errors in callbacks or check `Future` instances when per-record results are needed.

```java
producer.send(record, (metadata, exception) -> {
    if (exception != null) {
        logger.error("Could not send event", exception);
        return;
    }

    logger.debug("Wrote topic={}, partition={}, offset={}",
            metadata.topic(), metadata.partition(), metadata.offset());
});

producer.flush();
```

Errors can occur immediately during `send()` (e.g., serialization errors or a closed producer) or asynchronously afterward (e.g., timeouts or broker unavailability). Handle both synchronous exceptions at the call site and exceptions delivered to callbacks/Futures.

## 3. `close()` ends the KafkaProducer lifecycle

`close()` releases producer resources. The producer completes in-flight requests within the close timeout, stops the sender thread, and closes network/buffer resources it owns. After closing, you must not call `send()` or treat the producer as an active client.

Two common ways to close:

```java
producer.close();
```

Or specifying a deadline:

```java
producer.close(Duration.ofSeconds(20));
```

`close()` without a timeout waits for pending sends to complete per API semantics. `close(Duration)` bounds the wait time; if the timeout expires before all requests finish, the producer can force-close and fail remaining pending sends. Choose the timeout based on shutdown SLAs and realistic send times; do not set a timeout so short that routine maintenance drops pending data.

Once `close()` has been called, the producer is no longer usable. Manage the producer as a resource with a clear lifecycle and assign a single component responsibility for closing it.

## 4. Using try-with-resources for short-lived Java applications

For one-shot programs, batch jobs, or command-line producers, `try-with-resources` is a simple way to ensure `close()` runs even when exceptions occur.

```java
Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, "true");

try (KafkaProducer<String, String> producer = new KafkaProducer<>(props)) {
    for (int i = 1; i <= 100; i++) {
        ProducerRecord<String, String> record = new ProducerRecord<>(
                "orders", "order-" + i, "CREATED");

        producer.send(record, (metadata, error) -> {
            if (error != null) {
                logger.error("Send failed", error);
            }
        });
    }

    // Optional: create an explicit barrier before running subsequent steps.
    producer.flush();
}
// Upon exiting the try block, close() is invoked automatically.
```

In this example, `flush()` is optional if the sole goal is to close the producer immediately after the loop, since `close()` also waits for pending sends. An explicit flush helps when you need all callbacks to complete before running additional logic inside the same `try` block.

If a record fails to send, the callback logs the error while the example program continues. Production batch jobs must aggregate errors and decide the exit code, retry strategy, or durable persistence for failed records. Do not merely log errors and report job success when business requirements demand every record be delivered.

## 5. Stopping long-running services in order

A continuously running service may receive work from HTTP endpoints, schedulers, internal queues, or consumers. Upon receiving a stop signal, do not close the producer immediately if workers might still call `send()`.

Typical shutdown sequence:

1. **Stop accepting new work:** disable readiness or stop accepting new HTTP requests/scheduled triggers.
2. **Stop generating new tasks:** instruct workers to stop pulling new tasks and finish active tasks within a deadline.
3. **Wait for pending sends:** await Futures/callbacks or call `flush()` once all workers have stopped sending.
4. **Finalize transactions:** if using Kafka transactions, explicitly commit or abort open transactions; for consume-transform-produce, coordinate outputs and offsets as designed.
5. **Close the producer:** call `close(Duration)` with an appropriate timeout.
6. **Close remaining resources:** consumers, executors, connection pools, and application components in dependency order.

```mermaid
flowchart TD
    A["Receive SIGTERM / shutdown request"] --> B["Stop accepting new requests"]
    B --> C["Stop taking new tasks"]
    C --> D["Wait for workers to finish"]
    D --> E["Finalize sends / transactions / offsets"]
    E --> F["Close KafkaProducer with deadline"]
    F --> G["Close remaining resources"]
    G --> H["JVM exits"]
```

If workers do not stop before the deadline, define a clear policy: wait slightly longer within bounds, mark unfinished tasks for later recovery, or terminate forcefully while accounting for pending record risk. Never let an unbounded thread keep the JVM alive indefinitely, nor close the producer out from under threads still sending data.

## 6. Using shutdown hooks in Java

JVM shutdown hooks are useful for reacting to normal termination signals such as SIGTERM or process stop commands. Hooks execute during shutdown, so they should do minimal work, enforce timeouts, and avoid operations that could hang indefinitely.

Example service with a background worker and internal queue:

```java
AtomicBoolean accepting = new AtomicBoolean(true);
BlockingQueue<ProducerRecord<String, String>> queue =
        new LinkedBlockingQueue<>();
KafkaProducer<String, String> producer = new KafkaProducer<>(props);
CountDownLatch workerStopped = new CountDownLatch(1);

Thread worker = new Thread(() -> {
    try {
        while (accepting.get() || !queue.isEmpty()) {
            ProducerRecord<String, String> record =
                    queue.poll(200, TimeUnit.MILLISECONDS);
            if (record != null) {
                producer.send(record, (metadata, error) -> {
                    if (error != null) {
                        logger.error("Send failed", error);
                    }
                });
            }
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    } finally {
        workerStopped.countDown();
    }
}, "kafka-publisher");

worker.start();

Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    // Stop accepting new tasks; worker drains the existing queue.
    accepting.set(false);

    boolean stopped = false;
    try {
        stopped = workerStopped.await(15, TimeUnit.SECONDS);
        if (!stopped) {
            logger.warn("Publisher worker did not stop within shutdown deadline");
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }

    if (stopped) {
        // Only close the producer after the worker has stopped using it.
        producer.close(Duration.ofSeconds(20));
    } else {
        // Record incomplete shutdown; do not close producer under a running worker.
        logger.error("Publisher worker did not stop; shutdown could not complete safely");
    }
}, "kafka-shutdown"));
```

This is a skeletal example illustrating lifecycle ordering. Production services must stop upstream task sources before setting `accepting=false`, bound queue drain time, and define how remaining queued items are handled if the deadline expires. The snippet avoids interrupting the worker upon timeout because doing so might discard queued items; the producer is closed only after the worker exits. If the worker remains active, shutdown is logged as incomplete and the process manager may terminate the process once the grace period ends. Persist unfinished tasks and apply an appropriate retry/replay policy.

Shutdown hooks do not run in every scenario: `Runtime.halt()`, forced process kills, power loss, or immediate container termination can bypass hooks. Durability must therefore rely on acknowledgements, replication, and retry design; never treat a shutdown hook as a data guarantee mechanism.

## 7. Keeping callbacks short and decoupled from shutdown coordination

Producer callbacks typically execute on the I/O thread dispatching requests. Callbacks should be brief and non-blocking so the sender can keep processing other batches and callbacks. Do not place application lifecycle orchestration inside a callback or rely on callbacks to wait for the entire producer to close.

Limit callbacks to actions such as:

- Recording success/failure metrics.
- Controlled logging.
- Enqueueing errors onto a queue for a dedicated worker to process.
- Completing a future/promise or signaling a lifecycle coordinator.

A callback can notify a lifecycle coordinator or push errors to a queue. Stopping workers, flushing, and closing should be orchestrated from the application's lifecycle management thread after new work sources have stopped.

## 8. Producer transactions and shutdown

For transactional producers, `flush()` only waits for sends to finish; it does not decide whether a transaction commits or aborts. The application must manage transaction state explicitly:

```java
producer.initTransactions();

try {
    producer.beginTransaction();
    producer.send(new ProducerRecord<>("orders", "order-42", "CONFIRMED"));
    // Related outputs/offsets are sent within the same transaction.
    producer.commitTransaction();
} catch (Exception e) {
    producer.abortTransaction();
    throw e;
}
```

During shutdown, do not start new transactions once the application has stopped accepting work. For any open transaction, enforce a clear policy: commit if all business operations completed, or abort if incomplete. Do not merely call `flush()` and assume transactional data is visible to `read_committed` consumers.

In a consume-transform-produce pipeline, when atomicity between output records and input offsets is required, use `sendOffsetsToTransaction()` within the same transaction using the appropriate API and group metadata. Committing consumer offsets independently before closing the producer can introduce gaps or duplicates depending on failure ordering.

## 9. Integration with Spring Kafka

In Spring applications, `KafkaTemplate` is typically used instead of instantiating `KafkaProducer` inside individual services. `KafkaTemplate` sends asynchronously and returns `CompletableFuture<SendResult<K, V>>` in modern Spring Kafka versions.

Example:

```java
@Service
public class OrderPublisher {
    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderPublisher(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<SendResult<String, String>> publish(
            String orderId, String event) {
        return kafkaTemplate.send("orders", orderId, event);
    }
}
```

The application can wait on `CompletableFuture` when business logic needs the send result, or attach a callback to record errors. `KafkaTemplate.flush()` can be used when the template-managed producer must be flushed; avoid calling it after every message so batching stays intact.

Producer lifecycle in Spring is normally managed by `ProducerFactory` and the Spring `ApplicationContext`. When the context stops, bean lifecycle destruction tears down the factory and closes producers managed by the factory. Therefore:

- Do not manually close the underlying producer obtained from `KafkaTemplate` inside individual services.
- Let Spring manage `ProducerFactory` shutdown via bean lifecycle.
- If the application runs custom workers, stop those workers before the context closes the producer factory.
- If producers are configured as thread-bound, release thread-bound producers using the corresponding `ProducerFactory` API.
- Enable framework/container graceful shutdown so active requests and send callbacks have enough time to finish.

Exact API names and lifecycle details may vary across Spring Kafka versions. Verify your project's dependency version before applying specific examples or settings.

## 10. Timeouts and causes of prolonged shutdown

Shutdown can slow down when the producer is waiting on:

- Missing topic/partition metadata or unavailable brokers.
- Full buffers causing threads calling `send()` to wait for memory up to `max.block.ms`.
- Slow broker Produce request processing or request timeouts.
- `acks=all` waiting on replication/ISR.
- Slow or blocking application callbacks.
- Uncommitted/unaborted transactions.
- Workers continuing to produce records during shutdown.

Relevant settings:

| Setting | Role |
|---|---|
| `max.block.ms` | Maximum time operations like `send()` wait for metadata or buffer allocation |
| `request.timeout.ms` | Time the client waits for a broker response to a single request |
| `delivery.timeout.ms` | Total time the producer allows for delivering a record, including batching and retries |
| `retries` / `retry.backoff.ms` | Retry policy when encountering retriable errors |
| `linger.ms` | Time spent accumulating batches before sending when batches are not full |
| `acks` | Condition for broker acknowledgement of Produce requests |

Not all timeouts need to be equal. `delivery.timeout.ms` must fit `request.timeout.ms`, `linger.ms`, and the retry budget per the Kafka client version's constraints. The application/container shutdown timeout should exceed the time budgeted for worker draining plus producer close, with extra margin for logging/cleanup.

For example, if a service has 45 seconds to shut down, you might allocate 15 seconds to stop intake and drain workers, 20 seconds to close the producer, and the remainder to cleanup. This is only an illustrative split; measure actual times and align with Kubernetes `terminationGracePeriodSeconds` or your process manager's timeout.

## 11. Verifying safe producer shutdown

After implementing graceful shutdown, verify via observation and testing:

1. Send a countable batch of records, then trigger a normal service stop.
2. Confirm the service stops accepting new tasks before the producer closes.
3. Count successful callbacks, send failures, and tasks still pending at shutdown.
4. Read the topic with an independent consumer to reconcile record counts and key/event IDs.
5. Repeat the test while a broker is temporarily unavailable or ISR drops to observe retries and close timeouts.
6. Send SIGTERM and compare with SIGKILL; confirm the application logs warnings when graceful shutdown cannot complete.
7. Monitor shutdown duration, producer error rate, request latency, retry rate, and buffer pool wait time.

When zero missed business operations are required, use unique event IDs and reconcile work sources against acknowledged records. A successful producer callback does not replace end-to-end business checks when external databases or services are also involved.

## 12. Common misconceptions

- **"Once `send()` returns, the record is on the broker."** `send()` usually only places the record into a buffer; results arrive later via callback/Future.
- **"`flush()` closes the producer."** Flush only waits for previously submitted sends to complete; the producer remains usable.
- **"`close()` only closes sockets."** Close also waits for pending requests within the timeout and shuts down producer threads and resources.
- **"Flush guarantees the broker called fsync."** Flush is a client-side barrier, not a per-record fsync command on the broker.
- **"Close always delivers every record successfully."** Close has a timeout and can force-close, causing pending records to fail.
- **"Flush throws an aggregated error if one record fails."** Observe callbacks/Futures to know each record's outcome.
- **"Shutdown hooks always run when the JVM exits."** Hooks can be skipped on forced process kills or power loss.
- **"You can close the producer before workers stop."** Workers calling `send()` after close will encounter errors and risk losing in-flight work.
- **"Flush equals committing a transaction."** Transactions must be explicitly committed or aborted.

## 13. Implementation checklist

- [ ] Producer is created once per service/job lifecycle and reused.
- [ ] All send errors are captured via callbacks/Futures; never rely solely on `flush()`.
- [ ] `flush()` is used only at required wait boundaries, not after every record.
- [ ] `close(Duration)` uses a timeout aligned with the shutdown SLA.
- [ ] Workers stop accepting new tasks and finish/drain existing tasks before closing the producer.
- [ ] Producer callbacks are short; a lifecycle coordinator handles flush/close after workers stop.
- [ ] Transactions are explicitly committed/aborted before closing the producer.
- [ ] Shutdown hooks or framework lifecycles enforce timeouts and handle workers that fail to stop.
- [ ] Spring's `ProducerFactory` is left to framework management; never close internal producers from services.
- [ ] Tested against SIGTERM, broker unavailability, timeouts, and post-shutdown record reconciliation.

`flush()` is a barrier waiting for sends already accepted by the producer to finish; `close()` releases producer resources; graceful shutdown coordinates all application workers and transactions. By stopping new intake first, waiting for workers to complete, verifying send outcomes, and closing the producer within a clear deadline, services can stop predictably and reduce the risk of losing pending records.
