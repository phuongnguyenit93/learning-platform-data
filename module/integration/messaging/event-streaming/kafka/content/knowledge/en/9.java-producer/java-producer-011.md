# Handling Errors in Callbacks Without Blocking the Send Pipeline

`KafkaProducer` sends records asynchronously. When the broker returns a result, the producer invokes a callback to report success or failure. Callbacks typically execute on the producer's I/O thread; if a callback performs slow work, waits on a database, makes HTTP calls, retries in a loop, or sleeps, it can delay completion of other requests and reduce producer throughput.

The proper design keeps callbacks very short: extract the outcome, submit a small payload to a dedicated processor, and immediately return control to the producer. Error handling, database writes, retries, and state updates run on a separate resource-bounded executor or worker.

## 1. Where does the callback sit in the send flow?

When an application calls `send()`, `KafkaProducer` serializes the record, selects a partition, buffers the record, and dispatches requests on a background thread. Once the broker responds or the producer finishes retrying, the callback is invoked with metadata or an exception.

~~~mermaid
sequenceDiagram
    participant App as Application thread
    participant Producer as KafkaProducer
    participant Sender as Producer I/O thread
    participant Broker as Kafka broker
    participant Pool as Result executor

    App->>Producer: send(record, callback)
    Producer-->>App: Future<RecordMetadata>
    Producer->>Sender: Queue record batch
    Sender->>Broker: Produce request
    Broker-->>Sender: Produce response
    Sender->>Pool: Submit compact send result
    Pool-->>Sender: Return immediately
    Pool->>Pool: Persist outcome / retry policy
~~~

Callbacks do not run on a dedicated per-message thread. Normally, callbacks run on the producer's I/O thread. Therefore, a slow callback ties up that thread longer than intended and affects other send requests. Some errors raised immediately when calling `send()` may be thrown directly on the application thread before the record enters the send pipeline.

Two principles to remember:

- Callbacks perform fast operations only, without waiting on external resources.
- Potentially blocking or CPU-intensive work must be offloaded to a separate executor/worker.

## 2. Distinguishing synchronous and asynchronous errors

Not every error surfaces inside the callback.

| Timing | Examples | How to Detect |
|---|---|---|
| Immediately on `send()` | Serializer failure, invalid record, metadata fetch timeout, buffer wait timeout | Exception may be thrown on the calling thread; use `try/catch` |
| After record acceptance | Broker rejection, delivery timeout, authorization error, insufficient ISR after retries | Callback receives an exception or Future completes exceptionally |
| Application outcome handling | Executor full, database error, retry store unavailable | Application-layer error; needs separate metrics, logs, and recovery |

Example handling both error paths:

~~~java
try {
    producer.send(record, (metadata, exception) -> {
        // Callback handles asynchronous send outcome.
        dispatchResult(record, metadata, exception);
    });
} catch (KafkaException exception) {
    // Synchronous error: send() did not accept the record into the send pipeline.
    handleImmediateFailure(record, exception);
}
~~~

Never assume the callback will always be called if `send()` already threw during serialization or record validation. Conversely, never catch only around `send()` and assume all send errors are handled; final broker errors must be checked in the callback or Future.

## 3. Why should callbacks avoid heavy work?

A callback can be invoked very frequently under heavy producer load. If each callback waits on an external operation, completion times accumulate and create a bottleneck.

Operations to avoid inside callbacks:

- Calling REST/gRPC services and waiting for responses.
- Synchronous database writes or waiting on transactions.
- Calling `Future.get()`, `join()`, or waiting on a latch.
- `Thread.sleep()` for retry delays.
- Unnecessary parsing or transformation of large payloads.
- Running continuous retry loops.
- Calling `flush()` per record.
- Synchronous logging with huge payloads.

Example to avoid:

~~~java
producer.send(record, (metadata, exception) -> {
    if (exception != null) {
        // Avoid: callback ties up the I/O thread while sleeping.
        try {
            Thread.sleep(5000);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }

        // Avoid: retrying directly inside the callback.
        producer.send(record);
    }

    // Avoid: waiting on database or HTTP calls here.
    updateDatabaseSynchronously(record, metadata, exception);
});
~~~

This approach can stall the I/O thread, create hard-to-control retry loops, and delay new records. If many callbacks fail simultaneously, blocking waits severely degrade the producer right when the cluster is already stressed.

## 4. Offloading outcomes to a separate executor

The callback should build a compact outcome object and submit the work to an executor. Executor workers then handle database updates, logging, retries, or state transitions.

A send outcome can contain:

- Event ID to correlate with business state.
- Topic, partition, and offset on success.
- Exception on failure.
- Send timestamp or correlation ID for tracing.

Example using a Java record:

~~~java
public record SendOutcome(
    String eventId,
    String topic,
    Integer partition,
    Long offset,
    Exception error
) {}
~~~

Creating an executor with bounded threads and queue:

~~~java
ThreadPoolExecutor resultExecutor = new ThreadPoolExecutor(
    2,
    4,
    30,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(500),
    Executors.defaultThreadFactory(),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

A bounded queue keeps application memory from growing without limit when callback rates exceed result-processing speed. `AbortPolicy` surfaces overload via `RejectedExecutionException`.

The callback only forwards the outcome:

~~~java
producer.send(record, (metadata, exception) -> {
    SendOutcome outcome = new SendOutcome(
        eventId,
        metadata == null ? null : metadata.topic(),
        metadata == null ? null : metadata.partition(),
        metadata == null ? null : metadata.offset(),
        exception
    );

    try {
        resultExecutor.execute(() -> processOutcome(outcome));
    } catch (RejectedExecutionException rejected) {
        callbackQueueRejected.increment();
        applicationOverloaded.set(true);
    }
});
~~~

In this example, the callback performs no database queries, retries, or HTTP calls. It only constructs a small outcome object and submits the task. All heavy work runs on `resultExecutor` threads.

If the executor is full, never silently drop the error. Track rejection metrics, raise alerts, set overload state, and pause intake when needed. For critical pipelines, store send state in a transactional outbox or durable store so recovery workers can reconcile and resend. If a success outcome is lost when callback submission fails, the outbox remains pending and resends; consumers must be idempotent to handle duplicates safely.

Do not use `CallerRunsPolicy` for this executor. When the queue is full, `CallerRunsPolicy` runs the task on the thread calling `execute()`, which may be the producer I/O thread executing the callback—defeating the goal of not blocking the send pipeline.

## 5. Processing success and failure outcomes in workers

Workers receive `SendOutcome` and decide the next action:

~~~java
void processOutcome(SendOutcome outcome) {
    if (outcome.error() == null) {
        markOutboxDelivered(
            outcome.eventId(),
            outcome.topic(),
            outcome.partition(),
            outcome.offset()
        );
        return;
    }

    if (isRetryableAfterProducerExhausted(outcome.error())) {
        scheduleRetry(outcome.eventId(), outcome.error());
        return;
    }

    markAsPermanentFailure(outcome.eventId(), outcome.error());
}
~~~

The helper methods represent application logic:

- `markOutboxDelivered` updates business state after broker acknowledgement.
- `scheduleRetry` records the next retry attempt without sleeping in the worker.
- `markAsPermanentFailure` transitions the event to an intervention state or error workflow.

The executor isolates outcome processing from the I/O thread, yet the executor itself still needs bounds on threads, queue size, processing latency, and recovery behavior. If the database slows down for a sustained period, the worker pool can fill up; monitor queue depth and implement backpressure.

## 6. Classifying errors before retrying

The Kafka producer already retries transient errors internally. Callbacks typically receive the final outcome after the producer has retried per configuration and exhausted delivery limits such as delivery timeout.

Do not retry every exception the same way.

| Error Group | Examples | Handling Strategy |
|---|---|---|
| Transient errors | Brief broker disconnect, leader switch, request timeout | Consider application-level retry with backoff and cap |
| Configuration/permission errors | Topic or cluster denies write access to principal | Fix config or permissions; continuous retries will not succeed |
| Data errors | Serialization failure, invalid schema, record too large | Fix data or schema; route to appropriate error workflow |
| Producer lifecycle errors | Producer closed, transactional producer fenced | Recover or recreate producer per lifecycle/transaction rules |
| Uncertain outcome | Timeout or disconnect after broker may have appended record | Use event ID/idempotency to prevent duplicate processing on resend |

Specific exception names and retriability depend on client version and request state. Classify failures by exception type, Kafka error codes, and business context rather than matching message strings alone.

### 6.1. Internal retries vs. business retries

Two retry layers carry distinct responsibilities:

- **Internal `KafkaProducer` retries:** the client handles transient errors within configured limits, sequence numbers, and producer session bounds.
- **Application business retries:** executed after the producer returns a final failure or during recovery from an outbox.

Avoid immediately resending a record inside the callback right after the producer exhausts delivery timeout. Unbounded business retries can amplify load when brokers are already struggling.

### 6.2. Backoff and jitter

Application-layer retries should use increasing wait intervals, an attempt cap, and jitter so multiple producers do not retry simultaneously.

Illustrative policy example:

| Attempt | Base Wait Interval |
|---:|---:|
| 1 | 500 ms |
| 2 | 1 second |
| 3 | 2 seconds |
| 4 | 4 seconds |
| After limit | Transition to manual-intervention state or longer retry schedule |

Jitter adds a random offset within the chosen window. Never use `Thread.sleep()` inside callbacks. Use a scheduler, retry queue, or a `next_attempt_at` column in an outbox to schedule attempts.

### 6.3. Preventing duplicates on resend

When an application retries after a timeout, the broker may already have written the record while the acknowledgement was lost in transit. Resending can therefore create a business duplicate.

Generate a stable event ID prior to the first send and preserve that ID across every retry. Consumers can store processed event IDs with a unique constraint or apply an equivalent idempotency mechanism.

Producer idempotence protects internal retries within a producer session; it does not deduplicate an event when an application restarts and re-publishes it as a brand-new send. For high-reliability workflows, a transactional outbox persists events atomically with business state and enables safe crash recovery.

## 7. Preserving ordering during asynchronous error handling

Offloading callbacks to an executor can alter the completion order of outcome-processing tasks. For instance, event A is sent before event B, yet a worker finishes processing B's outcome first because A's database update took longer.

Kafka guarantees record order within a partition by append order. It does not guarantee that application-side post-processing tasks run by callbacks finish in that same order.

When business logic needs key-based ordering:

- Route events with the same aggregate key to the same partition.
- Use an aggregate sequence number or version to detect order.
- Optionally shard workers by key so events with the same key process sequentially.
- Decide explicitly whether a subsequent event may proceed or must wait if a prior event failed to send.
- Retrying an older event must preserve the original key and event ID.

Do not use an unconstrained parallel executor and assume callback order matches database update order. When order does not matter, parallel processing boosts throughput; when it does, build ordering into the worker design.

## 8. Backpressure when callbacks outpace workers

A bounded executor protects memory, but when its queue fills up, the application needs a defined response. Callbacks must never block indefinitely or silently discard outcomes without a trace.

Common mechanisms:

| Mechanism | How It Works | When Appropriate |
|---|---|---|
| Bounded queue | Caps pending outcome tasks | Any system with fluctuating load |
| Admission control | Temporarily pauses new requests under overload | Producers backing APIs or throttled pipelines |
| Circuit breaker | Marks downstream unhealthy and pauses new work per policy | Prolonged database/API outages |
| Durable outbox | Persists events and send state in a database for worker recovery | Business flows that cannot lose events |
| Retry scheduler | Schedules retries with backoff | Transient failures recoverable later |

Key metrics to monitor:

- Callback result queue depth.
- Executor rejection count.
- Outcome processing duration.
- Pending event count in outbox.
- Send success/failure rate.
- Retry counts and age of oldest pending event.
- Time from send to acknowledgement.

When queues approach capacity, slow down request intake, pause upstream emitters, or enter protective mode. Never raise thread or queue limits indefinitely to mask a lagging downstream dependency.

## 9. Java example: short callback, dedicated worker

The following example illustrates offloading send results to a bounded executor. Outbox persistence, error classification, and metrics serve as integration points for a real application.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.LongAdder;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.errors.KafkaException;

public class AsyncOrderPublisher implements AutoCloseable {

    private final KafkaProducer<String, String> producer;
    private final ThreadPoolExecutor resultExecutor;

    private final LongAdder callbackRejected = new LongAdder();
    private final AtomicBoolean overloaded = new AtomicBoolean(false);
    private final AtomicBoolean accepting = new AtomicBoolean(true);

    public AsyncOrderPublisher(
            KafkaProducer<String, String> producer) {
        this.producer = producer;

        this.resultExecutor = new ThreadPoolExecutor(
            2,
            4,
            30,
            TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(500),
            new ThreadPoolExecutor.AbortPolicy()
        );
    }

    public void publish(
            String eventId,
            ProducerRecord<String, String> record) {

        if (!accepting.get() || overloaded.get()) {
            throw new IllegalStateException(
                "Publisher is not accepting new events"
            );
        }

        try {
            producer.send(record, (metadata, exception) -> {
                SendOutcome outcome = new SendOutcome(
                    eventId,
                    metadata == null ? null : metadata.topic(),
                    metadata == null ? null : metadata.partition(),
                    metadata == null ? null : metadata.offset(),
                    exception
                );

                try {
                    resultExecutor.execute(
                        () -> processOutcome(outcome)
                    );
                } catch (RejectedExecutionException rejected) {
                    callbackRejected.increment();
                    overloaded.set(true);
                    // Signal overload; do not perform blocking work here.
                }
            });
        } catch (KafkaException exception) {
            // Synchronous error before the record entered the send pipeline.
            handleImmediateFailure(eventId, exception);
        }
    }

    private void processOutcome(SendOutcome outcome) {
        if (outcome.error() == null) {
            markOutboxDelivered(
                outcome.eventId(),
                outcome.topic(),
                outcome.partition(),
                outcome.offset()
            );
            return;
        }

        if (isRetryableAfterProducerExhausted(outcome.error())) {
            scheduleRetry(outcome.eventId(), outcome.error());
        } else {
            markPermanentFailure(outcome.eventId(), outcome.error());
        }
    }

    @Override
    public void close() {
        accepting.set(false);

        // Wait for accepted sends to finish so callbacks can submit outcomes.
        producer.flush();
        producer.close();

        // Shut down executor only after the producer has finished all callbacks.
        resultExecutor.shutdown();

        try {
            if (!resultExecutor.awaitTermination(30, TimeUnit.SECONDS)) {
                resultExecutor.shutdownNow();
            }
        } catch (InterruptedException interrupted) {
            resultExecutor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    private void handleImmediateFailure(
            String eventId,
            Exception exception) {
        // Propagate synchronous error to caller or record in outbox.
    }

    private boolean isRetryableAfterProducerExhausted(
            Exception exception) {
        // Classify by exception type, error code, and business policy.
        return false;
    }

    private void scheduleRetry(String eventId, Exception exception) {
        // Store nextAttemptAt; never Thread.sleep() in callbacks.
    }

    private void markOutboxDelivered(
            String eventId,
            String topic,
            Integer partition,
            Long offset) {
        // Update outbox state on the worker thread.
    }

    private void markPermanentFailure(
            String eventId,
            Exception exception) {
        // Record terminal failure state or route to error handling.
    }

    public long getCallbackRejectedCount() {
        return callbackRejected.sum();
    }

    public boolean isOverloaded() {
        return overloaded.get();
    }

    public record SendOutcome(
        String eventId,
        String topic,
        Integer partition,
        Long offset,
        Exception error
    ) {}
}
~~~

This example focuses on the callback flow. Production implementations must complete state persistence, metrics, retry scheduling, and outbox recovery. When the executor rejects tasks, the overload flag stops new event intake; monitoring must alert on this state and provide a clear recovery procedure.

When the producer is used inside a long-lived service, let dependency injection/the container manage the producer lifecycle. Shut down the publisher in order: stop accepting new events, flush/close the producer so callbacks finish, then shut down the executor and wait for submitted outcome tasks to complete.

## 10. Integration with Spring Kafka

Spring Kafka provides `KafkaTemplate`. Its `send()` method returns a future holding `SendResult`. Modern Spring Kafka versions use `CompletableFuture`; older versions may use `ListenableFuture`.

Outcome processing can be offloaded to a dedicated executor:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;

import org.apache.kafka.clients.producer.RecordMetadata;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;

CompletableFuture<SendResult<String, String>> future =
    kafkaTemplate.send("orders", orderId, eventJson);

future.whenComplete((result, exception) -> {
    try {
        resultExecutor.execute(() -> {
            if (exception != null) {
                handleSendFailure(orderId, exception);
                return;
            }

            RecordMetadata metadata =
                result.getRecordMetadata();

            markOutboxDelivered(
                orderId,
                metadata.topic(),
                metadata.partition(),
                metadata.offset()
            );
        });
    } catch (RejectedExecutionException rejected) {
        callbackRejected.increment();
        applicationOverloaded.set(true);
    }
});
~~~

This snippet assumes variables and handler methods are declared in the service. When using Spring Kafka, verify your actual version to select the right Future type. The same rule holds: the completion callback may run on the thread completing the send; never let it wait on a database or HTTP call.

Another option is `whenCompleteAsync` with a custom executor. In that case, handle executor rejections: the derived future can complete exceptionally with `RejectedExecutionException`. Regardless of the pattern, observe submission errors and provide a recovery path for unprocessed outcomes.

Do not use an unbounded default executor or the common `ForkJoinPool` for blocking work without understanding the impact. Use an executor configured with appropriate thread/queue limits and monitor load.

## 11. Shutting down safely

During application shutdown, the producer may still hold records awaiting acknowledgement with callbacks yet to fire. If the executor shuts down before the producer, arriving callbacks will fail to submit outcomes.

Recommended sequence:

1. Stop accepting new work and stop creating new `ProducerRecord` instances.
2. Wait for active business requests emitting events to finish or persist pending state to the outbox.
3. Call `flush()` or close the producer with an appropriate timeout to finish pending sends.
4. Wait for outcome tasks already submitted to the executor to finish.
5. Shut down the executor and supporting resources.
6. When shutdown time expires, leave remaining pending events recorded for recovery on the next run.

Do not call `shutdownNow()` upfront while callbacks may still submit results. Forced shutdown can lose post-processing for sends that already completed.

## 12. Testing callbacks and overload handling

Test suites should cover success paths, broker failures, and executor overload:

| Scenario | How to Simulate | What to Verify |
|---|---|---|
| Successful send | Send record to an existing topic | Callback receives metadata; worker updates state |
| Temporarily unavailable broker | Stop broker or block connectivity in test environment | Producer retries internally; callback receives final outcome |
| Insufficient ISR | Drop ISR below `min.insync.replicas` | Callback receives final failure; retry policy applies |
| Serializer error | Use a serializer that throws | Error is caught on the `send()` call path |
| Executor full | Use slow workers and a tiny queue in tests | Rejections are counted; system enters overload state |
| Slow database | Inject delay into outcome processor | Callback still returns fast; queue depth grows bounded |
| Shutdown with pending requests | Send many records then close publisher | Producer finishes callbacks before executor stops |
| Timeout with uncertain outcome | Drop response after request may have reached broker | Retries preserve event ID; consumer handles idempotently |

Measure callback duration separately from worker processing duration. If callback duration rises while producer throughput drops, the callback is doing too much work. If callbacks stay fast while queue depth and worker latency climb, the bottleneck sits in the outcome processor or downstream systems.

## 13. Callback design checklist

- [ ] Callbacks make no database, HTTP, or blocking calls.
- [ ] Callbacks never call `Future.get()`, `sleep()`, or retry loops.
- [ ] Callbacks only build a compact outcome and submit it to a separate executor.
- [ ] The executor enforces thread and queue limits.
- [ ] `CallerRunsPolicy` is not used where it would force callbacks to run heavy tasks.
- [ ] Metrics track callback duration, queue depth, and rejected tasks.
- [ ] Synchronous `send()` errors and asynchronous callback/Future errors are handled separately.
- [ ] Internal `KafkaProducer` retries are distinguished from business-level retries.
- [ ] Retries use backoff, jitter, attempt caps, and idempotency keys.
- [ ] Key-based ordering is preserved if required by business logic.
- [ ] Critical outcomes have a recovery path via outbox or durable storage.
- [ ] Producer shuts down before the executor so callbacks can finish submitting outcomes.

`KafkaProducer` callbacks are delivery-notification hooks, not the place to execute full post-processing workflows. Keeping callbacks short, offloading outcomes to bounded workers, enforcing backpressure, and persisting recoverable state lets the producer sustain throughput even when databases or downstream services slow down. Retries require clear policies and idempotency to handle failures without creating retry storms or breaking business ordering.
