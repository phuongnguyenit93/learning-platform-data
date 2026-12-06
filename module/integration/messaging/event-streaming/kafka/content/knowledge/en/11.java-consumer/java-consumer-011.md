# `wakeup`, `WakeupException`, and Stopping a Consumer Safely

A Kafka consumer typically runs inside a loop calling `poll()` to fetch records. When the application needs to stop, the loop may be waiting for data or processing a batch. Simply setting a boolean flag and waiting can force the consumer to wait out the full poll timeout or continue running unexpectedly.

Kafka provides `wakeup()` so another thread can request the consumer to exit a blocking wait operation. The consumer will receive a `WakeupException` on the thread using `KafkaConsumer`. The application must recognize this as an intentional stop signal, finish permitted work, commit appropriate offsets, and close the consumer on its owning thread.

## 1. Why Is Controlled Consumer Shutdown Necessary?

A long-running consumer typically follows this cycle:

1. Call `poll()` to fetch records.
2. Process records in the application.
3. Commit offsets once processing meets success conditions.
4. Return to `poll()` to fetch the next batch.

When the process receives a shutdown signal, ensure:

- No unintended new batches are pulled.
- Already fetched records are either processed or left eligible to be re-read.
- Offsets advance only after the corresponding work completes.
- The consumer leaves the group and releases network connections, threads, and internal resources.
- Shutdown duration stays within the runtime environment's limits.

If the process terminates abruptly, the broker detects the consumer leaving via heartbeat/session timeout and may rebalance partitions to other consumers. This can lengthen disruption and cause extra duplicate processing if offsets were not committed.

## 2. `KafkaConsumer` Is Not Thread-Safe

`KafkaConsumer` is not designed for multiple threads to concurrently call methods such as `poll()`, `commitSync()`, `subscribe()`, or `close()`. Typically, one application thread owns the consumer and performs all its lifecycle operations.

There is one important exception: **`wakeup()` is designed to be safe to call from another thread**. This is the standard way to request the thread running the consumer to exit a blocking operation.

| Operation | Can Be Called from Another Thread? | Notes |
|---|---|---|
| `poll()` | No | Called only by the consumer-owning thread |
| `subscribe()` / `assign()` | No | Do not modify subscriptions from the shutdown thread |
| `commitSync()` / `commitAsync()` | No | Commit on the consumer-owning thread |
| `close()` | Should not | Let the consumer-owning thread close resources |
| `wakeup()` | Yes | Another thread can call it to wake up the consumer |

Do not call `consumer.close()` directly inside a shutdown hook while the main thread is still polling or processing records. Call `wakeup()` from the shutdown thread, then let the consumer-owning thread enter `finally` and close the consumer.

## 3. How Do `wakeup()` and `WakeupException` Work?

`wakeup()` is a signal to wake the consumer. When the consumer-owning thread is in a wakeup-able operation such as `poll()`, the Kafka client throws `WakeupException` to break out of that call.

Basic flow:

~~~mermaid
sequenceDiagram
    participant Hook as Shutdown thread
    participant App as Consumer thread
    participant Kafka as Kafka broker

    App->>Kafka: poll()
    Note over App,Kafka: Consumer is waiting for records
    Hook->>App: consumer.wakeup()
    App->>App: Kafka client wakes up poll operation
    App->>App: WakeupException
    App->>App: Detects shutdown in progress
    App->>App: finally -> consumer.close()
~~~

Important points:

- `wakeup()` is not a broker connection error; it is a control signal from the application.
- `WakeupException` is normally thrown on the thread performing consumer operations.
- If `wakeup()` is called when the consumer is not currently inside `poll()`, the next blocking operation may receive `WakeupException`.
- If the consumer is currently running Java record-processing code, `wakeup()` does not interrupt that code directly. It takes effect at the next wakeup-able consumer operation.
- If `WakeupException` occurs while the application has no intention of stopping, treat it as an abnormal signal and do not silently ignore it.

Therefore, catching `WakeupException` must check the shutdown state. Never catch the exception and unconditionally continue the loop, as that can prevent the consumer from ever stopping.

## 4. Safe Shutdown Pattern with a Shutdown Hook

The example below uses one main thread owning `KafkaConsumer` and a shutdown hook that only flips the running flag and calls `wakeup()`.

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Properties;
import java.util.concurrent.atomic.AtomicBoolean;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.errors.WakeupException;
import org.apache.kafka.common.serialization.StringDeserializer;

public class SafeOrderConsumer {

    public static void main(String[] args) {
        Properties props = new Properties();

        props.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        props.put(
            ConsumerConfig.GROUP_ID_CONFIG,
            "order-worker"
        );
        props.put(
            ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        props.put(
            ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
        props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
        props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, 100);

        AtomicBoolean running = new AtomicBoolean(true);

        KafkaConsumer<String, String> consumer =
            new KafkaConsumer<>(props);

        Thread shutdownHook = new Thread(() -> {
            running.set(false);
            consumer.wakeup();
        }, "kafka-consumer-shutdown");

        Runtime.getRuntime().addShutdownHook(shutdownHook);

        try {
            consumer.subscribe(List.of("orders"));

            while (running.get()) {
                ConsumerRecords<String, String> records =
                    consumer.poll(Duration.ofMillis(1000));

                // Finish current batch before exiting the loop.
                for (var record : records) {
                    processOrder(record.key(), record.value());
                }

                // Commit only after the entire batch succeeds.
                if (!records.isEmpty()) {
                    consumer.commitSync();
                }
            }
        } catch (WakeupException exception) {
            // Wakeup is expected when the application is shutting down.
            if (running.get()) {
                // Unexpected wakeup: propagate to application error handling.
                throw exception;
            }
        } finally {
            // Only the consumer-owning thread executes close().
            consumer.close(Duration.ofSeconds(10));
        }
    }

    private static void processOrder(String key, String value) {
        // Replace with actual business processing.
    }
}
~~~

In this example:

- The shutdown hook does not call `poll()`, `commitSync()`, or `close()`.
- The hook sets `running=false` and calls `wakeup()`.
- The consumer thread catches `WakeupException` and treats it as normal termination only when the `running` flag is off.
- `finally` always closes the consumer.
- Auto commit is disabled; the application commits only after batch processing succeeds.

The example finishes the already polled batch before exiting. If batches can be large or slow, configure `max.poll.records` and bound processing duration so shutdown does not exceed the platform's grace period. In applications needing faster stops, you can check the stop flag between records, but you must commit offsets individually only for contiguously completed records; never commit past unfinished records.

## 5. Handling Batches and Committing Offsets During Shutdown

Safe consumer shutdown depends on offset commit timing. With manual commit, commit only the progress the application has completed.

Suppose `poll()` returns offsets 10, 11, and 12 of partition `orders-0`:

| Situation | Processed Offsets | Appropriate Commit Action |
|---|---|---|
| 10, 11, and 12 all succeeded | 10–12 | Commit next offset 13 |
| 10 and 11 succeeded, 12 failed | 10–11 | May commit 12 so record 12 is read again |
| No records processed yet | None | Do not advance offset |
| Processing succeeded, but commit hit wakeup/timeout | Business logic ran, commit persistence uncertain | May be read again; processing must be idempotent |

The committed offset is the next position to read. If the last processed record was offset 11, commit offset 12 so the consumer resumes at 12 next time.

### 5.1. Simple: Process Entire Batch Then Commit

This is the pattern used in the Java example above. Only when all records in the batch succeed does the consumer call `commitSync()`.

Advantages:

- Straightforward logic.
- Never commits past unprocessed records.
- If a record fails, the batch can be read again after restart or rebalance.

The trade-off is that records processed successfully before the failed record may be reprocessed. Therefore, handlers must be idempotent or use event IDs to prevent duplicate side effects.

### 5.2. Process Record-by-Record and Commit per Partition

To resume from the first unfinished record, the application can track the next offset to commit for each partition. Commit only contiguously completed offsets; never commit a higher offset while an earlier gap remains unfinished.

With parallel processing, you cannot simply take the highest completed offset. For instance, if offset 12 finishes before offset 11, committing 13 risks losing the chance to re-read offset 11. Manage a per-partition completion watermark or design sequential processing per partition.

### 5.3. Do Not Rely on `close()` to Save Manual Progress

`close()` releases the consumer and leaves the group. With manual commit, commit at defined business checkpoints. Never assume `close()` automatically commits all records the application fetched.

If a commit is interrupted by `WakeupException`, timeout, or network error, the commit state may be uncertain. Re-reading records is normal at-least-once behavior; the consumer must be idempotent to handle it safely.

## 6. Shutting Down While Processing Records

`wakeup()` does not halt Java code currently running. If the consumer is inside `processOrder()`, the shutdown hook only flips the flag and sends the wakeup signal. The consumer keeps executing until it returns to a wakeup-able Kafka operation.

Two common policies:

| Policy | Approach | When Suitable |
|---|---|---|
| Complete current batch | Keep processing all polled records, commit if whole batch succeeds, then exit | Small batches, time-bounded processing |
| Stop after current record | Check flag between records, stop taking new work, and commit exact contiguous completed progress | Large batches or fast shutdown requirements |

If record processing can run for a long time, set timeouts on downstream calls and support cancellation at the business layer. Kafka cannot abort an ongoing HTTP request or database transaction in application code.

Never commit the entire batch's offsets merely because the consumer is preparing to shut down. If only part of a batch was processed, commit the exact next offset of the contiguously completed part per partition, or let unprocessed records be redelivered.

## 7. Distinguishing `wakeup` from Other Timeout Mechanisms

Consumer configurations have different goals:

| Mechanism | Purpose | Does It Replace `wakeup`? |
|---|---|---|
| `poll(Duration)` | Limits how long one poll waits for records | No; only bounds poll wait time |
| `wakeup()` | Actively wakes a consumer operation from another thread | This is the immediate stop signal mechanism |
| `max.poll.interval.ms` | Limits time between polls to detect stalled consumers | No; relates to group membership |
| `session.timeout.ms` | Time coordinator waits for heartbeats before evicting consumer | No; detects inactive consumers |
| `close(Duration)` | Closes consumer within a bounded wait timeout | No; used after the loop stops |

Relying only on `poll(Duration.ofSeconds(1))` means the consumer might wait up to that full duration before rechecking the stop flag. `wakeup()` wakes it immediately while waiting.

Never increase `max.poll.interval.ms` as a substitute for a shutdown signal. That setting governs consumer group progress, not application shutdown.

## 8. Handling `WakeupException` Properly

Some common anti-patterns:

**Wrong: ignoring all `WakeupException`s**

~~~java
try {
    consumer.poll(Duration.ofSeconds(1));
} catch (WakeupException ignored) {
    // Do nothing and continue.
}
~~~

Without a stop flag, the loop may keep polling and the consumer will never exit.

**Wrong: closing consumer from the shutdown hook**

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    consumer.close();
}));
~~~

If the main thread is using the consumer, this violates the single-owner-thread rule and can cause concurrency errors.

**Right: `wakeup` from another thread, `close` on the owning thread**

~~~java
AtomicBoolean running = new AtomicBoolean(true);

Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    running.set(false);
    consumer.wakeup();
}));

try {
    while (running.get()) {
        consumer.poll(Duration.ofMillis(500));
    }
} catch (WakeupException exception) {
    if (running.get()) {
        throw exception;
    }
} finally {
    consumer.close();
}
~~~

This condensed snippet illustrates the principle. Real applications still need batch handling, offset commits, business error handling, and consumer close timeouts.

## 9. Stopping Consumers in Multi-Threaded Applications

A service may have HTTP threads, schedulers, worker threads, and consumer threads. Only the consumer thread may call standard `KafkaConsumer` APIs. Other threads signal shutdown through a coordination component.

You can design a lifecycle component:

- `start()`: creates the consumer and starts the consumer thread.
- `stop()`: sets the stop flag and calls `wakeup()`.
- Consumer thread: owns `subscribe()`, `poll()`, commits, and `close`.
- `awaitTermination()`: waits for the consumer thread to finish within a time limit.

Do not use `Future.cancel(true)` or `Thread.interrupt()` as the primary control mechanism for `KafkaConsumer`. Use Kafka's `wakeup()` API; if the application has other work needing interruption, handle it separately per that work's contract.

When running multiple consumers, each instance needs its own `wakeup` signal and its own owning thread. Never share one consumer instance across multiple threads just to reduce connection count.

## 10. Spring Kafka: Let the Listener Container Manage the Lifecycle

When using `@KafkaListener`, Spring Kafka creates and manages `KafkaMessageListenerContainer` or `ConcurrentMessageListenerContainer`. The container owns consumer threads, the poll loop, rebalances, and lifecycle.

In this case:

- Do not manually call `wakeup()` or `close()` on a container-managed consumer.
- Use `KafkaListenerEndpointRegistry` to look up and stop listener containers when needed.
- Call `stop()` to ask the container to shut down per Spring's lifecycle.
- Configure acknowledgement modes and error handlers to determine which offsets get committed.
- Wait for the container to stop before closing dependencies used by the listener.

Example stopping a listener container by ID:

~~~java
@Component
public class ListenerShutdown {

    private final KafkaListenerEndpointRegistry registry;

    public ListenerShutdown(
            KafkaListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void stopOrderListener() {
        MessageListenerContainer container =
            registry.getListenerContainer("orders-listener");

        if (container != null) {
            container.stop();
        }
    }
}
~~~

The listener needs the corresponding ID:

~~~java
@KafkaListener(
    id = "orders-listener",
    topics = "orders",
    groupId = "order-worker"
)
public void onOrder(String payload) {
    processOrder(payload);
}
~~~

Exact shutdown behavior depends on container configuration and Spring Kafka version. In Spring Boot applications, integrate with Spring's lifecycle/shutdown phases so listeners stop before the databases, executors, or HTTP clients they depend on are closed.

## 11. Common Errors During Shutdown

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Application does not stop after Ctrl+C | Only set flag while poll waits a long time or `wakeup` was not called | Call `consumer.wakeup()` from the shutdown thread |
| `WakeupException` logged as critical error | Failed to distinguish shutdown signal from unexpected error | Check `running` flag inside `catch` |
| Consumer keeps processing after shutdown signal | Inside record processing logic; wakeup does not abort application code | Set timeouts/cancellation for work and pick a batch drain policy |
| Records re-read after restart | Offsets uncommitted or commit uncertain | Design idempotent processing and commit after processing |
| Records skipped | Offsets committed before processing completed | Commit only offsets of contiguously completed records |
| Concurrent access error | Shutdown thread called `close`/`commit` while consumer thread was running | Only call `wakeup` from another thread; let owner thread close |
| Prolonged shutdown | Batch too large or slow downstream | Limit `max.poll.records`, timeouts, and processing duration |
| Spring listener fails to stop cleanly | Directly closed container-managed consumer | Stop the container via `KafkaListenerEndpointRegistry` |

## 12. Recommended Shutdown Sequence

A sequence applicable to plain Java consumers:

1. Stop accepting new work from external callers.
2. Set the stop flag so the loop does not start the next batch.
3. Call `consumer.wakeup()` from the shutdown thread.
4. Consumer thread receives `WakeupException` and confirms it is a shutdown signal.
5. Finish the current batch per the chosen policy.
6. Commit offsets only for records processed successfully.
7. In `finally`, call `consumer.close(Duration)` on the owning thread.
8. Wait for the thread to exit within the shutdown grace period.
9. Log/record metrics for incomplete batches and events eligible for re-reading.

With Spring Kafka, replace direct `wakeup`/`close` calls with stopping the listener container through Spring's lifecycle.

## 13. Pre-Deployment Checklist

- [ ] Each `KafkaConsumer` is owned by a single thread.
- [ ] Other threads only call `wakeup()` to wake the consumer.
- [ ] A state flag distinguishes intentional shutdown from abnormal `WakeupException`.
- [ ] `WakeupException` is caught in the right place and does not silently resume polling while stopping.
- [ ] Clear policy exists for completing or stopping mid-batch.
- [ ] Offsets are committed only after successful, contiguous processing per partition.
- [ ] Business logic is idempotent to handle redelivery.
- [ ] Downstream timeouts and batch size limits are in place.
- [ ] Consumer is closed on its owning thread inside `finally`.
- [ ] Shutdown grace period is sufficient for batch processing and closing the consumer.
- [ ] With Spring Kafka, stop the listener container instead of manually managing internal consumers.
- [ ] Tested shutdown while consumer is polling, processing, and committing.

`wakeup()` is the safe control mechanism for another thread to tell a `KafkaConsumer` to exit a waiting operation. `WakeupException` is the signal the consumer thread must distinguish from real errors. A proper shutdown routine keeps consumer ownership on one thread, handles batches and offsets according to completion status, and closes the consumer in `finally`. This allows applications to stop quickly, reduce prolonged rebalances, and preserve safe replay when part of the work remains uncommitted.
