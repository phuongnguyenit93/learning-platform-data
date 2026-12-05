# Asynchronous Completion and When to ACK or NACK in Spring AMQP

## 1. The Problem: Returning from a Listener Does Not Mean Processing Is Done

In a system using RabbitMQ and Spring AMQP, a consumer receives a message and performs work that can take time: writing data, calling an external service, generating a report, sending a notification, or running multiple steps in parallel. When work is offloaded to an `Executor`, `CompletableFuture`, or a reactive stream, the `@RabbitListener` method can return **before** the business task finishes.

This leads to a critical question: **Should RabbitMQ receive ACK/NACK when the listener method returns, or when all asynchronous processing completes?**

For example: a Payment service reads `payment.commands`, receives command `PAY-1001`, and records the payment in a database. If it ACKs right after queuing the task into a thread pool, and the process stops before writing the data, RabbitMQ considers the message processed and will not automatically redeliver it. Conversely, if it waits for the work to finish and ACKs only after the database write transaction commits, the system has a chance to redeliver when a consumer disconnects before ACK.

In Spring AMQP, you must understand the boundaries between **message received**, **task scheduled**, **task completed**, **data committed**, and **message ACKed**. They are not synonymous.

### Learning Objectives

- Distinguish `AcknowledgeMode.AUTO`, `MANUAL`, and `NONE` with RabbitMQ consumer acknowledgements.
- Determine when to ACK, NACK, or reject during synchronous and asynchronous processing.
- Use `@RabbitListener` returning `CompletableFuture` so the framework acknowledges after work actually completes.
- Understand how to manually ACK/NACK when managing async work manually, along with channel risks.
- Design timeouts, retries, dead-lettering, idempotency, and message-state observability for reliable systems.

## 2. ACK, NACK, and Message State in RabbitMQ

A message delivered to a consumer can be in the **unacknowledged** state (delivered but not yet acknowledged). In RabbitMQ's manual acknowledgement mode, the consumer sends signals on the channel that received the message:

| Signal | Meaning | Effect |
|---|---|---|
| `basicAck(deliveryTag, false)` | Successfully processed the message with the corresponding delivery tag | The broker can remove the message from the queue |
| `basicNack(deliveryTag, false, true)` | Not yet processed; request requeue | The message can be redelivered, risking a loop |
| `basicNack(deliveryTag, false, false)` | Reject without requeue | The message is dead-lettered **if** the queue has a matching DLX policy; otherwise it may be discarded |
| `basicReject(deliveryTag, requeue)` | Reject a single message | Similar to NACK for one message, without the `multiple` option |

`deliveryTag` is an identifier **scoped to the channel that received the message**, not a business ID and not `correlationId`. This value cannot be carried to another channel to ACK. When working with multiple concurrent async tasks, use `multiple=false` to avoid accidentally ACKing other deliveries on the same channel.

### Spring AMQP's Three Acknowledgement Modes

| Mode | Who acknowledges? | Baseline timing | Note for async tasks |
|---|---|---|---|
| `AcknowledgeMode.AUTO` | Spring AMQP listener container | After the listener runs successfully; errors are handled by container policy | If the listener starts a job and returns early, the container may ACK **before the job finishes** |
| `AcknowledgeMode.MANUAL` | Application or Spring's async-supporting adapter | When the managing party explicitly sends ACK/NACK | Suitable when waiting for a later completion signal; forgetting to ACK leaves messages stuck in `Unacked` |
| `AcknowledgeMode.NONE` | Broker treats message as acknowledged on delivery (RabbitMQ auto-ack) | Upon delivery, without waiting for processing confirmation | Cannot use ACK/NACK to recover from processing failures after delivery |

**Note on naming:** Spring's `AcknowledgeMode.AUTO` is **not** RabbitMQ's auto-ack mode. In `AUTO`, Spring still uses consumer acknowledgements and acknowledges based on the listener execution outcome. RabbitMQ auto-ack corresponds closely to `AcknowledgeMode.NONE`.

In Spring AMQP versions that support asynchronous return types for `@RabbitListener`, the adapter can switch to manual acknowledgement at the container level **so the framework sends ACK/NACK itself after the async object completes**. The listener author does not need to also call `basicAck` manually for that same message.

## 3. Two Timelines: Early ACK vs. Timely ACK

### Wrong case: fire-and-forget in a synchronous listener

```java
@RabbitListener(queues = "payment.commands")
public void receive(String paymentId) {
    executor.execute(() -> paymentService.process(paymentId));
    // Listener returns immediately; the worker may not have finished yet.
}
```

Suppose the listener container uses regular `AcknowledgeMode.AUTO`. It sees the `void` method return normally and sends an ACK. If `paymentService.process(...)` fails afterward, the error happens outside the listener's error-handling path, so there is no corresponding NACK for the already-ACKed request.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant L as @RabbitListener
    participant W as Worker thread
    Q->>L: Deliver payment.commands
    L->>W: executor.execute(job)
    L-->>Q: Returns successfully → ACK
    Note over Q,L: Message has been acknowledged
    W->>W: Write DB / call API
    W--xW: Job fails
    Note over Q,W: Broker does not automatically redeliver an ACKed message
```

`@Async` on a `void` method called from a listener can cause the exact same problem if the listener does not wait and does not return an appropriate completion signal. Having a background thread **does not by itself tell the container when processing finishes**.

### Right case: a future result encompassing all the work

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant L as Async @RabbitListener
    participant W as Worker thread
    participant D as Database
    Q->>L: Deliver payment.commands
    L->>W: Start work
    L-->>Q: Return pending CompletableFuture
    Note over Q,L: Message still awaiting acknowledgement
    W->>D: Write business data in transaction
    D-->>W: Commit succeeds
    W-->>L: Future completes successfully
    L->>Q: ACK message
```

If the future completes with an error, the adapter handles rejection according to the corresponding requeue/reject policy; the message should not be treated as successful. The steps below show how to write a listener following this model.

## 4. Recommended Approach: Returning CompletableFuture from @RabbitListener

Spring AMQP supports handling asynchronous responses from listeners via types such as `CompletableFuture<?>`; compatible versions/integrations also support reactive types such as `Mono<?>`. When the adapter recognizes the return type, it waits for the final outcome before ACKing or NACKing. Check the documentation for your Spring AMQP version if your project uses an older version or customizes the listener container.

The example uses Spring Boot, the `spring-boot-starter-amqp` dependency, a running RabbitMQ instance, and Java `CompletableFuture`. To stay focused on acknowledgement, the message payload is a `String` business code.

### 4.1. Declaring Queue, Dead-Letter, and Bounded Executor

```java
import java.util.concurrent.Executor;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class PaymentAmqpConfig {
    public static final String COMMAND_QUEUE = "payment.commands";

    @Bean
    Queue paymentCommands() {
        return QueueBuilder.durable(COMMAND_QUEUE)
                .deadLetterExchange("payment.dlx")
                .deadLetterRoutingKey("payment.failed")
                .build();
    }

    @Bean
    DirectExchange paymentDlx() {
        return new DirectExchange("payment.dlx");
    }

    @Bean
    Queue paymentFailedQueue() {
        return QueueBuilder.durable("payment.failed.queue").build();
    }

    @Bean
    Binding paymentFailedBinding(
            @Qualifier("paymentFailedQueue") Queue failedQueue,
            @Qualifier("paymentDlx") DirectExchange dlx) {
        return BindingBuilder.bind(failedQueue)
                .to(dlx)
                .with("payment.failed");
    }

    @Bean("paymentExecutor")
    Executor paymentExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("payment-work-");
        executor.initialize();
        return executor;
    }
}
```

The queues and bindings above declare a route to a dead-letter queue if a message is rejected with `requeue=false`. This configuration **does not automatically limit retry counts**; an explicit retry policy is needed if you want controlled retries. An `Executor` with bounded threads/queue helps prevent unbounded accumulation of pending work when traffic spikes.

You can send a sample request to the queue via the default exchange:

```java
rabbitTemplate.convertAndSend(
        "", PaymentAmqpConfig.COMMAND_QUEUE, "PAY-1001");
```

### 4.2. Listener Returning a Future Representing the Actual Work

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public class AsyncPaymentListener {
    private final PaymentService paymentService;
    private final Executor executor;

    public AsyncPaymentListener(
            PaymentService paymentService,
            @Qualifier("paymentExecutor") Executor executor) {
        this.paymentService = paymentService;
        this.executor = executor;
    }

    @RabbitListener(queues = PaymentAmqpConfig.COMMAND_QUEUE)
    public CompletableFuture<Void> receive(String paymentId) {
        try {
            return CompletableFuture.runAsync(
                    () -> paymentService.processAndCommit(paymentId),
                    executor
            );
        } catch (RejectedExecutionException ex) {
            // Worker pool is full; do not turn the incident into a successful result.
            return CompletableFuture.failedFuture(ex);
        }
    }
}
```

Here, `PaymentService` is a Spring bean containing business logic. The `processAndCommit` method must finish durable persistence before returning successfully. If using `@Transactional`, place the transaction on **the service method invoked on the worker thread** and ensure the call goes through a Spring proxy, for example:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PaymentService {
    @Transactional
    public void processAndCommit(String paymentId) {
        // Check idempotency key or already-processed record.
        // Validate business preconditions.
        // Write required DB changes.
        // Throw an exception if the transaction cannot complete.
        // When the method returns through the transaction proxy,
        // the transaction commits before the future completes successfully.
    }
}
```

This is an illustrative skeleton; replace the comments with real logic and duplicate prevention at the data layer. **Do not** assume that `@Transactional` placed on the listener method returning a future covers work running on a worker thread: transaction context does not automatically propagate across threads.

**Acknowledgement rules in this model:**

- Future completes **successfully** after work is deemed done → adapter ACKs.
- Future completes **exceptionally** → adapter handles NACK/reject according to the container's error and requeue policy.
- Future is **still pending** → do not ACK early; the message continues to occupy an unacknowledged slot.
- Executor **rejects** the work → return a failed future or let the error enter the listener's error handling; do not record it as successful.
- Do not additionally call `channel.basicAck(...)` in this listener: the framework is already managing acknowledgement for the same delivery.

In projects using a version or configuration that does not support async return types, do not use this pattern assuming the framework will wait on the future. In that case, upgrade the version or design a controlled `MANUAL` mode.

### 4.3. The Returned Future Must Cover the Final Step

Another mistake is returning a future that *only represents part* of the workflow:

```java
CompletableFuture<Void> save = CompletableFuture.runAsync(
        () -> paymentService.save(paymentId), executor);

// Starts post-processing without returning the post-processing future.
save.thenRunAsync(() -> auditService.persist(paymentId), executor);

return save; // May ACK before auditService.persist completes.
```

If persisting the audit record is a success condition for the consumer, return the full chain:

```java
return CompletableFuture.runAsync(
        () -> paymentService.save(paymentId), executor
).thenRunAsync(
        () -> auditService.persist(paymentId), executor
);
```

Conversely, if the consumer contract only requires **durably recording a job** into an internal queue or transactional outbox, you may ACK once that durable handoff completes. ACK timing depends on the **defined completion boundary**; merely placing a job in process memory is not a durable handoff.

### 4.4. Do Not Swallow Errors and Turn Them into ACKs

Consider a failing future where the listener handles the error in a way that turns it into success:

```java
return CompletableFuture.runAsync(
        () -> paymentService.processAndCommit(paymentId), executor
).exceptionally(ex -> {
    log.error("Payment failed", ex);
    return null; // The chain completes successfully: may ACK!
});
```

If you want to **only log and preserve the error**, use `whenComplete`:

```java
return CompletableFuture.runAsync(
        () -> paymentService.processAndCommit(paymentId), executor
).whenComplete((ignored, ex) -> {
    if (ex != null) {
        log.error("Processing paymentId={} failed", paymentId, ex);
    }
});
```

`exceptionally` and `handle` can be the right choice **if** the error has been intentionally handled as a business case. However, if you still want the broker to retry or dead-letter, the asynchronous result must reflect failure rather than returning a "false success".

## 5. When You Must Call basicAck or basicNack Manually

Some applications manage job lifecycles themselves, need to ACK via the RabbitMQ API, or cannot yet use async return support. In those cases, a listener can choose `ackMode = "MANUAL"` and decide when to acknowledge.

The snippet below illustrates the principle: **ACK once after the job succeeds; NACK when the job fails**. This is **an alternative** to the listener in section 4. Do not register both example consumers on the same queue at once when evaluating the behavior of each approach individually.

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public class ManualPaymentListener {
    private static final Logger log =
            LoggerFactory.getLogger(ManualPaymentListener.class);

    private final PaymentService paymentService;
    private final Executor executor;

    public ManualPaymentListener(
            PaymentService paymentService,
            @Qualifier("paymentExecutor") Executor executor) {
        this.paymentService = paymentService;
        this.executor = executor;
    }

    @RabbitListener(
            queues = PaymentAmqpConfig.COMMAND_QUEUE,
            ackMode = "MANUAL"
    )
    public void receive(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String paymentId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        CompletableFuture<Void> work;
        try {
            work = CompletableFuture.runAsync(
                    () -> paymentService.processAndCommit(paymentId),
                    executor
            );
        } catch (RejectedExecutionException ex) {
            // Not yet run: may perform controlled requeue if resources are temporarily full.
            channel.basicNack(tag, false, true);
            return;
        }

        work.whenComplete((ignored, error) -> {
            try {
                if (error == null) {
                    channel.basicAck(tag, false);
                } else {
                    log.error("Failed to process paymentId={}", paymentId, error);
                    // Example: route processing error to the configured DLQ.
                    channel.basicNack(tag, false, false);
                }
            } catch (IOException ackError) {
                // Do not blindly ACK/NACK a second time:
                // broker state may be indeterminate.
                log.error("Failed to send ACK/NACK for tag={}", tag, ackError);
            }
        });
    }
}
```

**Cautions for the manual example:**

- `Channel` and `deliveryTag` belong to the original delivery session; if the channel closes before the job completes, you cannot ACK on a new channel using the old tag. UnACKed messages are typically eligible for redelivery when the channel/connection closes.
- The completion callback runs on another thread. The RabbitMQ Java client allows sending acknowledgements from another thread under appropriate conditions, but **never use `multiple=true` with async ACKs**, do not arbitrarily share channels across publish/consume operations, and manage concurrency as well as channel lifecycle carefully. Prefer Spring AMQP's managed async support when available.
- The sample chooses `requeue=false` for handled failures; messages enter the DLQ only if DLX/routing are configured appropriately. For transient errors, design a separate retry path. Immediate `requeue=true` for every error can create an infinite loop.
- The completion callback must also account for application shutdown, executor termination, and futures that never finish. `MANUAL` mode has no automatic cleanup for a forgotten delivery ACK while the channel remains open.
- Never ACK/NACK the same delivery twice. Acknowledging twice or ACKing the wrong tag can cause a protocol error and close the channel.

If you do not need direct channel control or manual acknowledgement routing, returning `CompletableFuture` as in section 4 is usually lower-risk and simpler.

## 6. Deciding ACK, NACK, Requeue, and Dead-Letter by Outcome Type

Not every exception should be retried. An intentional policy can follow this table:

| Business outcome | Appropriate action | Reason |
|---|---|---|
| DB write/commit succeeded | ACK | No need to redeliver the same task |
| Job durably written to another queue/outbox, matching consumer contract | ACK after committing the handoff | The consumer has fulfilled its obligation |
| Data error unfixable by retrying | NACK/reject with `requeue=false` | Route to DLQ if DLX exists for inspection or data repair |
| Transient network/DB error | **Bounded** retry; DLQ after threshold | Avoid losing tasks and avoid requeue loops |
| Timed out waiting for result | Do not treat as success; handle per timeout policy | Background work may still be running |
| Consumer connection lost before ACK | Accept possibility of redelivery; use idempotency | Broker may not know the business processing outcome |
| Insufficient processing resources | Backpressure or controlled retry | Avoid unbounded job buildup or blocking consumers |

### NACK Does Not Automatically Mean "Sent to DLQ"

With `basicNack(tag, false, false)`, the broker dead-letters the message **only if** the queue has a matching dead-letter exchange/policy and the message can be routed to the destination. Without a DLX, the message is dropped. With `basicNack(tag, false, true)`, the broker can place the message back on the queue for redelivery, with no guaranteed delay. To retry with backoff or bounded attempts, use retry topology, TTL/DLX, quorum queue delivery-limit when appropriate, or an application retry strategy; distinguish in-listener retries from retries after broker redelivery.

### When Does an Error in CompletableFuture Lead to Requeue?

With a Spring-managed async listener, a future completing with an error triggers the **error-handling path**, but whether it requeues or rejects depends on configuration and exceptions recognized by the framework, such as `defaultRequeueRejected` or specific exceptions. Do not document business behavior assuming "every exception automatically goes to the DLQ". Test against the exact listener container, error handler, retry interceptor, and Spring AMQP version used by your project.

### Timeout Is Not Work Cancellation

`CompletableFuture.orTimeout(...)` completes the future with an error when the deadline expires, yet **does not automatically cancel** work running on another thread or a request already sent to an external service. If the framework NACKs after a timeout, the same task may be redelivered while the earlier attempt is still executing. Your design should include timeouts on outbound calls, cooperative cancellation where appropriate, duplicate-prevention/idempotency locks, and bounded retries.

## 7. Data Guarantees: ACK After Commit Can Still Be Redelivered

Consider this sequence of events:

1. Consumer receives message `PAY-1001`.
2. Worker writes payment data and DB commit succeeds.
3. Consumer crashes before the ACK reaches RabbitMQ.
4. Broker redelivers the message when the old connection disappears.
5. A new consumer processes `PAY-1001` again.

This is why consumers should use an **idempotency key**, such as `paymentId` or a unique command ID, along with unique constraints and proper transactions in the DB. A redelivery must never charge twice. Avoid relying on "timely" ACKs to claim end-to-end exactly-once semantics.

`publisher confirm` (confirming the broker received a publish) and `consumer ACK` (confirming message consumption) are **two separate acknowledgement flows**. They do not replace database commits or idempotency. Likewise, RabbitMQ's transaction feature does not create a single atomic transaction shared with a relational database or external payment API.

If a task produces a follow-up message after a DB commit, consider the **transactional outbox** pattern so events are not lost between the two systems. If a consumer receives events and applies DB writes, consider **inbox/deduplication** to handle redeliveries safely.

## 8. Prefetch, Concurrent Jobs, and Application Shutdown

ACKing is delayed while waiting for async completion, so the number of messages in the `Unacked` state increases. This acts as useful load backpressure when configured properly, though it can exhaust resources if misconfigured.

Suppose each consumer allows `prefetch=10` and 3 consumers are active; up to roughly 30 deliveries can await acknowledgement simultaneously within that scope. Actual numbers depend on container type and topology. If the executor only has 4 workers while its background work queue holds thousands of tasks, messages stay `Unacked` for a long time even before workers start processing them.

Operational principles:

- Choose **prefetch and concurrency** based on how many jobs can genuinely run, processing duration, and downstream DB/API capacity.
- Keep the **executor queue bounded**; when full, handle errors or slow down intake rather than silently dropping jobs.
- Monitor `messages_ready`, `messages_unacknowledged`, active worker counts, executor queue wait time, ACK latency, and retries.
- During graceful shutdown, stop accepting new jobs and give in-flight work a chance to finish within a configured deadline. If the channel/process closes with deliveries unACKed, be prepared for redelivery.
- For jobs taking many minutes or needing to survive restarts, consider persisting a command/job record, ACKing after durable persistence, and decoupling long-running workers from RabbitMQ listeners.

## 9. System Observability and Troubleshooting

In asynchronous processing, logs should minimally include **business ID/idempotency key**, queue, command type, receive timestamp, job start timestamp, commit timestamp, future result, ACK/NACK decision, and attempt count. `deliveryTag` is useful only within a channel's scope; do not use it in place of a business ID across redeliveries.

| Symptom | Possible cause | What to check |
|---|---|---|
| Job fails yet message vanishes from queue | `void` listener returned early and ACKed | `executor.execute` path, listener return type, ACK mode |
| `Unacked` grows endlessly | Hung future, forgotten ACK in `MANUAL`, or slow downstream | Thread dumps, timeouts, active tasks, channel state |
| Queue has messages continuously redelivered | `requeue=true` on recurring errors | Exception logs, redelivery count, retry threshold, DLX |
| Failed messages missing from DLQ | No DLX, wrong routing/binding, or already ACKed | Queue arguments/policies, bindings, and ACK/NACK outcomes |
| Duplicate records in DB | Commit succeeded but ACK lost, or concurrent retries | Unique keys, inbox/idempotency, transactions |
| Error occurs after "processing finished" log | Returned future represents only part of the async chain | `thenCompose`/`thenRun`, returned future value |
| Many requests rerun on app shutdown | Messages remained `Unacked` at shutdown | Drain duration, timeouts, idempotent recovery |

Combine RabbitMQ Management/Prometheus metrics with logs and distributed tracing to distinguish routing failures, consumer failures, business errors, and ACK delivery failures. The `Unacked` metric alone does not indicate whether work is progressing or stuck.

## 10. Hands-On Exercises

**Exercise 1 — Spot an early ACK.** Run the `void` listener from section 3 with `executor.execute`. Make `paymentService.process` sleep for a few seconds and then throw an exception. Observe that the job fails while the message disappears from unacknowledged state under regular `AUTO` mode. Explain why the worker exception does not propagate back to the returned listener.

**Exercise 2 — Complete before ACKing.** Replace the listener with one returning `CompletableFuture<Void>`. Have the job take 3 seconds and observe the message in `Unacked` while the job runs; once it completes successfully, the message is acknowledged. Verify the actual behavior on your project's Spring AMQP version.

**Exercise 3 — Failure and dead-letter.** Make `processAndCommit` throw an exception, configure a non-requeue rejection policy for permanent errors, and use the dead-letter topology from section 4. Verify the message lands in `payment.failed.queue` upon rejection; try removing the DLX and explain what changes.

**Exercise 4 — Out-of-order completion.** Send three messages with different processing times, such as 5 seconds, 1 second, and 3 seconds. Observe that they can complete/ACK out of receive order. Explain why `basicAck(multiple=true)` is dangerous when ACKing from multiple async callbacks.

**Exercise 5 — Commit before ACK.** Simulate a consumer crash after DB commit but before ACK. Allow the broker to redeliver and verify the idempotency key prevents duplicate processing. Then try removing deduplication to see the difference.

**Exercise 6 — Full executor.** Shrink the pool to one worker with a small queue capacity and raise message count/prefetch. Observe what happens when sending more jobs than can be accepted. Propose suitable prefetch, timeout, and bounded retry values for a test environment.

## 11. Self-Check Questions

1. Why does `AcknowledgeMode.AUTO` not guarantee waiting for a task launched via `executor.execute` inside a `void` listener?
2. When a listener returns `CompletableFuture`, under what condition is a successful ACK allowed? How does swallowing an error with `exceptionally` affect this?
3. Does ACKing after a DB commit completely eliminate the possibility of duplicate processing?
4. Does `basicNack(tag, false, false)` always move a message to a DLQ? What extra components are needed for a DLQ to work?
5. Why does a future timeout not mean the business operation has been cancelled?
6. When the work only requires saving a durable job record for another worker to process later, where should the ACK point be defined?

## Key Takeaways

- ACK must be tied to a **meaningful completion boundary**: either the work succeeded/committed, or durable handoff completed per the consumer's contract.
- `@RabbitListener` returning `CompletableFuture` is a clear way for Spring AMQP to recognize the result of async processing, provided your framework version and configuration support it.
- With `MANUAL`, ACK/NACK exactly once on the right channel and delivery tag; manage timeouts, I/O errors, and channel lifecycle.
- NACK/requeue, retries, and DLQs need dedicated policies. RabbitMQ does not turn processing errors into exactly-once; idempotency remains required on redelivery.
- For reliable async systems, combine properly timed ACKs with executor bounds, prefetch limits, bounded retries, dead-lettering, transactions, and observability.
