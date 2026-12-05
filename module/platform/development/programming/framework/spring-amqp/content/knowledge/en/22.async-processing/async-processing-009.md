# Cancelling Tasks, Stopping the Application, and Handling Incomplete Deliveries

## 1. The Problem in Asynchronous Processing Systems

Applications using **Spring AMQP** and **RabbitMQ** commonly receive work via `@RabbitListener`, process it in the service layer, and then acknowledge the message. For example, a reporting system receives request `report-42` from queue `reports.work.q`; generating the report may take 30 seconds. During processing, three situations can happen:

- A user clicks **Cancel report**.
- The system prepares to **deploy a new version** and needs to stop the application gracefully.
- A pod/container is stopped abruptly while a delivery is being processed and **not yet ACKed**.

These situations are related yet not synonymous. *Cancelling a business task* decides whether that report continues being generated. *Stopping a listener* halts receiving new work from RabbitMQ. *ACKing/NACKing a delivery* tells the broker what to do with the delivered message.

The goal of this lesson in the **Asynchronous Processing** chapter of the `SPRING_AMQP` module is to properly understand the message lifecycle, decide how to handle incomplete work on shutdown, configure listeners, and establish safety rules against repeated errors, retries, or lost connections.

> Scope: Examples apply Spring AMQP with `RabbitTemplate`, `@RabbitListener`, queues, exchanges, bindings, and acknowledgements; the illustrated APIs suit Spring AMQP 3.x and newer versions supporting `forceStop`. Some API names and lifecycle mechanics vary by version, so check your running version when integrating.

## 2. Distinguishing Three Levels of Cancellation

| Action | Scope | What happens to the message? | What to watch out for |
| --- | --- | --- | --- |
| Cancel a business job | One `jobId`, e.g. `report-42` | Depends on design: once `CANCELLED` is persisted, you can ACK; if reprocessing is wanted, leave unACKed or NACK cleanly | Must persist cancellation state durably; do not just cancel a `Future` |
| Cancel a `CompletableFuture`/Java task | One task in an executor | RabbitMQ does not automatically know about this Java action; if the framework tracks the async result, failed completion can lead to NACK | `cancel(true)` does not guarantee underlying work stops immediately |
| Stop a consumer/listener container | One or more consumers | Stops receiving new deliveries; already-received/prefetched deliveries are processed or returned per shutdown config | `stop()` does not undo business mutations that already occurred |
| Close channel/connection with unacked items | Unacknowledged deliveries on that channel | Broker returns unACKed messages to a redeliverable state | May redeliver; idempotency is required |

Key point: **RabbitMQ manages the delivery lifecycle, while the application manages the business lifecycle**. Tie the two lifecycles together with one rule: send ACK only after the work finishes **and the required state has been persisted successfully**.

## 3. Lifecycle of a Delivery: Ready → Unacked → Terminal

When a message is in the `Ready` state in a queue, the broker has not yet delivered it to a consumer. When the broker delivers it with acknowledgements enabled, the message transitions to `Unacked` (awaiting consumer confirmation).

```mermaid
flowchart TD
    R["Ready in queue"] -->|"basic.deliver"| U["Unacked on channel"]
    U -->|"basicAck"| A["Acknowledged: removed from queue"]
    U -->|"basicNack(requeue=true)"| R
    U -->|"Channel/connection closes before ACK"| R
    U -->|"basicReject(false) or basicNack(false,false)"| D{"Queue has DLX?"}
    D -->|"Yes + valid routing"| DLQ["Dead-letter queue"]
    D -->|"No"| DROP["Message is discarded"]
```

**ACK** here means *consumer acknowledgement*. It differs from **publisher confirm** (where the broker confirms a publish). ACKing a delivery settles only that message; it does not automatically provide a shared transaction with a database, external API, or new message published via `RabbitTemplate`.

### Acknowledgement Modes in Spring AMQP

| Mode | Who acknowledges the delivery? | Risk during async processing |
| --- | --- | --- |
| `AcknowledgeMode.NONE` | Broker treats message as acknowledged immediately upon delivery | App crash after receipt can lose work; unsuitable for jobs needing reliable retries |
| `AcknowledgeMode.AUTO` | Listener container ACKs when the listener call finishes normally; errors follow container policy | If the listener just calls `executor.submit(...)` and returns immediately, the container may ACK **before the job actually finishes** |
| `AcknowledgeMode.MANUAL` | Application calls `Channel.basicAck`, `basicNack`, `basicReject`; or framework manages it when listener returns a supported async result | More precise control, yet each delivery must be confirmed exactly once |

Never call `basicAck()` and `basicNack()` twice for the same delivery. `deliveryTag` is meaningful **only on the channel that received that delivery**, not as a system-wide ID. Keep `multiple=false` when acknowledging an individual message, especially with concurrent work.

## 4. Choosing What Happens When a User Cancels a Job

Design cancellation around the **desired business outcome**, rather than starting from the `Future.cancel()` API:

| Intent | Business state | Appropriate ACK/NACK |
| --- | --- | --- |
| User genuinely cancels the report and no longer wants it run | Durably record `CANCEL_REQUESTED` → `CANCELLED`, release resources per policy | After persisting `CANCELLED`, ACK to remove the message |
| Pause processing for deployment, resume later | Job remains `PENDING`/`RETRYABLE`; partial progress controlled | NACK with `requeue=true` or let broker redeliver on channel close; avoid hot loops |
| Permanent data error | Record error and route to manual resolution | Reject/NACK with `requeue=false`; DLX moves it to DLQ if configured |
| Transient dependency failure | Record failure count; schedule retry | Prefer delayed retry, capped attempts, DLQ after exhausting retries |
| Task already persisted success result but ACK wasn't sent | Completion state already saved | When redelivered, detect existing result and ACK without re-running side effects |

Cancelling a task does not mean you always want `basicNack(requeue=true)`. If a job was **permanently** cancelled, requeuing can make consumers re-run it endlessly. Conversely, ACKing before persisting the cancellation decision can forfeit recovery if the application dies.

### Cooperative Cancellation

Java has no safe way to force a thread calling an arbitrary API to stop and roll back all effects. The common design pattern:

1. API receives the cancellation request and writes `CANCEL_REQUESTED` in the database by `jobId`.
2. Worker checks cancellation status at **safe stopping checkpoints**: before starting a step, before writing a side effect, or between chunks.
3. If cancelled, the worker stops at an allowed boundary, records `CANCELLED`, and ACKs the message after commit.
4. If an irreversible step already completed, the worker must explicitly record that outcome and run compensation if business rules require it.

Do not rely on an in-memory `AtomicBoolean` to store long-lived cancellation requests: when the app restarts, that flag vanishes. Use a database or durable state store; the lookup key should be `jobId`/business key, not `deliveryTag`.

## 5. Example Listener Configuration for Long-Running Processing

Assume the application already has `spring-boot-starter-amqp`, a RabbitMQ broker, and queue `reports.work.q` (declared/bound in the app's AMQP configuration).

Create a listener factory to configure acknowledgement, prefetch, and stop wait times. The example below uses **`SimpleRabbitListenerContainerFactory`**:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ReportListenerConfiguration {

    @Bean("reportListenerFactory")
    public SimpleRabbitListenerContainerFactory reportListenerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(3);

        // Customize container properties after the factory creates it.
        factory.setContainerCustomizer(container -> {
            container.setShutdownTimeout(30_000L);
            container.setForceCloseChannel(true);

            // Stop after the currently executing message; unstarted prefetched messages are requeued.
            // Requires Spring AMQP >= 2.4.14 or >= 3.0.6.
            container.setForceStop(true);
        });
        return factory;
    }
}
```

**Explanation of settings:**

- `MANUAL` allows controlling ACK/NACK timing.
- `concurrentConsumers(2)` runs two consumers in parallel. Each consumer has its own channel.
- `prefetchCount(3)` limits unACKed deliveries granted by the broker per consumer in this example; up to roughly six `unacked` deliveries can be held across the two consumers.
- `shutdownTimeout(30_000)` gives the container up to 30 seconds to wait for in-flight work when stopping (not a per-business-step timeout).
- `forceCloseChannel(true)` allows closing channels when shutdown exceeds the timeout; unACKed deliveries will be requeued by the broker.
- `forceStop(true)` stops after the current task and requeues prefetched-but-unstarted deliveries, rather than draining all prefetched items before stopping.

If you want consumers to **drain all prefetched messages**, leave `forceStop(false)` (the default). Choose based on system goals: lower shutdown latency vs. finishing already-received backlog.

### Configuring Spring Boot Shutdown Time

Container shutdown timeout must be evaluated alongside Spring's lifecycle timeout, orchestrator stop grace period, and actual task durations:

```yaml
spring:
  lifecycle:
    timeout-per-shutdown-phase: 45s
```

This is a **wait limit for a lifecycle phase**, not a promise that every job finishes within 45 seconds. In Kubernetes or supervised environments, the grace period after sending SIGTERM must also be long enough for Spring to close the context and stop listeners gracefully. If the process is killed forcibly (e.g. SIGKILL), Java cleanup is not guaranteed to run.

## 6. Consumer Example: Complete or Cancel, Then ACK

Assume `reportId` is the message body. `ReportJobService` persists job state to a database and executes business work in steps. The `executeWithCheckpoints(...)` method **must persist the final outcome before returning**; during execution, it checks for cancellation requests at safe checkpoints.

```java
public enum ReportOutcome {
    COMPLETED,
    CANCELLED
}

public interface ReportJobService {

    // Contract:
    // - Executed steps must be idempotent by reportId.
    // - Check CANCEL_REQUESTED at checkpoints.
    // - Durably persist COMPLETED or CANCELLED before returning.
    ReportOutcome executeWithCheckpoints(String reportId)
            throws InterruptedException;
}
```

Next, the listener processes each delivery:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ReportJobListener {
    private final ReportJobService jobs;

    public ReportJobListener(ReportJobService jobs) {
        this.jobs = jobs;
    }

    @RabbitListener(
            id = "reportJobWorker",
            queues = "reports.work.q",
            containerFactory = "reportListenerFactory")
    public void receive(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String reportId =
                new String(message.getBody(), StandardCharsets.UTF_8);

        try {
            ReportOutcome outcome =
                    jobs.executeWithCheckpoints(reportId);

            // Both COMPLETED and CANCELLED have been durably persisted.
            // If DONE/CANCELLED is received again, the service returns quickly
            // without producing duplicate business side effects.
            channel.basicAck(tag, false);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();

            // Task can still resume after restart.
            // If the channel is already closed, the broker will still requeue the unACKed delivery.
            channel.basicNack(tag, false, true);
        } catch (InvalidReportRequest nonRetryable) {
            // Example custom business exception.
            // If the queue has a DLX, the message goes to dead-letter.
            channel.basicReject(tag, false);
        } catch (TemporaryReportFailure retryable) {
            // Simple fallback only; avoid hot requeue on prolonged failures.
            // Production should publish to a TTL/DLX retry queue with confirms.
            channel.basicNack(tag, false, true);
        }
    }

    static class InvalidReportRequest extends RuntimeException {}
    static class TemporaryReportFailure extends RuntimeException {}
}
```

The example illustrates a **business contract** rather than database implementation. `ReportJobService` and the cancellation issuer must be implemented in the application. The service layer should execute steps like:

```text
1. Read reportId, job state, and cancellation request in the database.
2. If COMPLETED/CANCELLED: return final state, do not re-run.
3. If CANCEL_REQUESTED:
   - stop before the next side effect;
   - update to CANCELLED in a transaction;
   - return CANCELLED.
4. If proceeding:
   - run a step with an idempotency key (reportId + step);
   - persist step-completion checkpoint;
   - re-check CANCEL_REQUESTED;
   - when all steps finish, persist COMPLETED;
   - return COMPLETED.
5. Only after that result does the listener ACK the delivery.
```

**Note:** `Thread.interrupt()` does not turn an un-cancellable API into a rollbackable operation. Additionally, the channel may close concurrently with NACK/ACK during shutdown; if `basicNack` cannot be sent, the delivery remains unACKed on the broker and will be requeued when the channel/connection closes. Never try to open a new channel to ACK with an old delivery tag.

The `basicNack(tag, false, true)` in the temporary-failure branch illustrates the broker mechanism. If a service fails over a long period, use delayed retries, attempt limits, and a DLQ to prevent consumers from repeatedly receiving the same message; **publishing to a retry queue and then ACKing the original** requires publisher confirms and idempotent handling because those two actions are not atomic.

## 7. Controlled Listener Stop via `RabbitListenerEndpointRegistry`

Listeners declared with `@RabbitListener` can be accessed via **`RabbitListenerEndpointRegistry`** by `id`. Spring also invokes lifecycle stop when closing the application context. To proactively stop a group of workers before maintenance, you can build a control service:

```java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Service;

@Service
public class ReportListenerControl {
    private final RabbitListenerEndpointRegistry registry;

    public ReportListenerControl(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void pauseConsumption() {
        MessageListenerContainer container =
                registry.getListenerContainer("reportJobWorker");
        if (container == null) {
            throw new IllegalStateException("Listener not registered");
        }
        container.stop();
    }

    public void resumeConsumption() {
        MessageListenerContainer container =
                registry.getListenerContainer("reportJobWorker");
        if (container == null) {
            throw new IllegalStateException("Listener not registered");
        }
        container.start();
    }
}
```

`pauseConsumption()` **stops receiving messages**; it does not delete queues, set jobs to `CANCELLED`, or call a business cancellation API on the user's behalf. `Ready` messages remain on the broker. `resumeConsumption()` is appropriate only while the application is running and ready to process again.

When a container stops normally, it cancels the consumer with the broker and waits for already-received deliveries per configuration. `forceStop(true)` stops after the currently executing record, while `shutdownTimeout` bounds wait time. If the timeout expires and `forceCloseChannel(true)` is set, the broker gets a chance to redeliver unconfirmed deliveries.

### Graceful Shutdown Flow

```mermaid
sequenceDiagram
    participant O as Orchestrator (SIGTERM)
    participant S as Spring Application
    participant L as Listener Container
    participant B as RabbitMQ
    participant W as Job Service
    O->>S: Stop request
    S->>L: stop()
    L->>B: Cancel consumer; stop receiving new ones
    Note over L,W: Wait for in-flight job up to shutdownTimeout
    alt Job completes within limit
        W->>L: COMPLETED or CANCELLED persisted
        L->>B: basicAck
    else Job incomplete when channel closes
        L--xB: Close channel/connection
        B->>B: Requeue unACKed delivery
    end
    L-->>S: Stopped
    S-->>O: Process exits
```

When deployed across multiple instances, a new instance may receive messages requeued from an old instance. This is normal for **at-least-once** processing. Therefore, state and checkpoints must live in a shared store, not only in the old instance's RAM.

## 8. Listener Returning `CompletableFuture`: Who ACKs?

A common mistake is writing:

```java
@RabbitListener(queues = "reports.work.q")
public void wrong(String reportId) {
    executor.execute(() -> doWork(reportId));
    // Method returned even though doWork() is still running!
}
```

In `AUTO` mode, the container can ACK as soon as `wrong(...)` returns normally. If the process dies afterward, work has not finished yet the message is already removed from the queue.

Spring AMQP supports listeners **returning `CompletableFuture<?>` or `Mono<?>`** so the framework knows processing is not yet complete. When using async returns, the listener container must be in **`AcknowledgeMode.MANUAL`**; the framework ACKs/NACKs when the async result completes, instead of ACKing right when the Java call returns. Newer Spring AMQP branches auto-set MANUAL when detecting an async return, yet explicit configuration still helps readability and control.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public class AsyncReportListener {
    private final Executor executor;
    private final ReportJobService jobs;

    public AsyncReportListener(
            @Qualifier("reportWorkExecutor") Executor executor,
            ReportJobService jobs) {
        this.executor = executor;
        this.jobs = jobs;
    }

    @RabbitListener(
            id = "asyncReportWorker",
            queues = "reports.async.q",
            containerFactory = "reportListenerFactory")
    public CompletableFuture<Void> receive(String reportId) {
        try {
            return CompletableFuture.runAsync(() -> {
                try {
                    jobs.executeWithCheckpoints(reportId);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(
                            "Report processing interrupted", interrupted);
                }
            }, executor);
        } catch (RuntimeException schedulingFailure) {
            // Even task-creation failures must be reported through the Future:
            // framework decides NACK, avoiding premature ACK.
            return CompletableFuture.failedFuture(schedulingFailure);
        }
    }
}
```

This example requires an `Executor` bean named `reportWorkExecutor` with bounded threads and task queue. When a real application uses a shared executor, manage its lifecycle and do not allow unbounded Futures to run. Do **not** run `ReportJobListener` (section 6) and `AsyncReportListener` concurrently on the same queue; this example uses a separate queue `reports.async.q` to illustrate an alternative way of managing acknowledgements.

With async returns:

- Future **completes successfully** → framework ACKs; if the listener returns a value, it can send a reply per request/reply configuration.
- Future **completes with an error** → framework handles NACK/requeue per exception, `defaultRequeueRejected`, and error handler. By default, normal exceptions may **requeue**; `AmqpRejectAndDontRequeueException` selects no-requeue to route to the DLQ if the queue has a DLX.
- If an error happens **before the Future is returned**, catch the error and return an appropriately failed Future; avoid mixing the async lifecycle with the listener invocation lifecycle.
- **Do not manually call `channel.basicAck()`** in this style of listener when the framework manages completion; mixing both can send duplicate ACKs.

`CompletableFuture.cancel(true)` transitions the Future to cancelled state, yet per `CompletableFuture` semantics, `mayInterruptIfRunning` **does not guarantee interrupting the background work**. A task may keep calling the database or an API even after the Future failed/cancelled, while the framework may let the broker redeliver the message. That easily causes **two workers executing the same job simultaneously**. Thus, designing business cancellation via durable state and checkpoints remains essential even when using Futures.

### Which Model Should You Choose?

| Model | Advantage | Responsibility |
| --- | --- | --- |
| Synchronous `@RabbitListener`, `AUTO` | Simple; framework confirms after method finishes | Never fire-and-forget to an executor |
| Synchronous `@RabbitListener`, `MANUAL` | Controls ACK, reject, and retries | Manually ACK/NACK exactly once, keeping channel in scope |
| `@RabbitListener` returning `CompletableFuture`/`Mono` | Tracks real completion after method return | Configure MANUAL, manage executor, async errors, cancellation, and idempotency |

## 9. Incomplete Tasks When the App Dies: Real-World Scenarios

Suppose `report-42` was received and is `Unacked`. The worker creates a file and updates the database, while the container is killed at different points:

| Time of death | What does the broker see? | What to do on recovery? |
| --- | --- | --- |
| Before receiving delivery | Message is still `Ready` | Another consumer picks it up normally |
| Right after `basic.deliver`, before doing work | Delivery is unACKed; requeues when channel drops | New worker starts processing |
| Created file but hasn't persisted state | Delivery is unACKed, may requeue | Check file/business lock and resume safely without creating duplicates |
| Persisted `COMPLETED` but ACK failed | May redeliver | Read `COMPLETED` state, skip side effects, and ACK |
| ACK already received by broker | Message removed from queue | Do not expect redelivery; business work must be durable before ACK |
| User requested cancel, state only in RAM | RAM state lost on crash | Cannot tell it was cancelled; persist cancel requests in durable storage |

This is why we call it **at-least-once**: messages can be redelivered and business side effects must guard against duplicates. The broker's `redelivered` flag hints that a message was delivered before, yet it does not replace idempotency keys and durable state checks.

### Idempotency and Checkpoint Strategy

A minimal design with a `report_jobs` table:

```text
report_jobs(
  report_id PRIMARY KEY,
  state: PENDING | RUNNING | CANCEL_REQUESTED | CANCELLED | COMPLETED | FAILED,
  completed_step,
  version,
  updated_at
)
```

When `report-42` is redelivered, the worker inspects `state`:

- `COMPLETED` or `CANCELLED`: ACK immediately after verifying committed state.
- `PENDING`, `RUNNING`, `CANCEL_REQUESTED`: inspect checkpoints and resume or finalize per cancellation request.
- Final `FAILED`: handle according to DLQ/reconciliation policy.

With multiple instances, you need a **time-bounded claim/lock mechanism** or conditional updates on `version`, so two workers do not execute the same critical step concurrently. Checking `state=RUNNING` alone is insufficient if an old instance died leaving that state behind.

If creating external files or calling APIs that do not share a transaction with the database, use deterministic filenames, idempotency keys, or compensation steps. When needing to publish follow-up messages after a database update, consider a transactional outbox and publisher confirms; RabbitMQ ACKs do not automatically participate in a distributed transaction.

## 10. Hands-On Scenarios and How to Observe

Create a durable `reports.work.q` queue and have the producer send a persistent message with body `report-42`. You can test sending via `RabbitTemplate`:

```java
rabbitTemplate.convertAndSend("", "reports.work.q", "report-42");
```

For illustration, this snippet uses the **default exchange** with a routing key matching the queue name; the queue must be declared beforehand. For critical messages, enable publisher confirms and set delivery mode to persistent.

Walk through these scenarios via logs or the RabbitMQ Management UI:

1. **Normal completion:** service saves `COMPLETED`, listener ACKs; `Unacked` drops and the message leaves the queue.
2. **Business cancellation:** write `CANCEL_REQUESTED` while the job runs; service catches it at a checkpoint, writes `CANCELLED`, and listener ACKs. No infinite message loop occurs.
3. **Stopping container with `forceStop(true)`:** call `pauseConsumption()` while a backlog exists; the currently executing message finishes if within timeout, while unstarted prefetched messages return to the queue.
4. **Killing the app mid-processing:** terminate the process while a message is unACKed; once the broker detects the closed connection, the message can return to `Ready` for another consumer. Do not assume redelivery is instantaneous.
5. **ACK completed and process dies afterward:** the message does not come back; business state must have been persisted prior to ACK.
6. **Repeated transient failures:** observe how `basicNack(requeue=true)` can create a tight redelivery loop; replace it with a TTL/DLX retry queue and retry cap.

Metrics to monitor: `messages_ready`, `messages_unacknowledged`, consumer count, ACK/NACK rate, redelivery rate, per-job processing time, shutdown duration, jobs stuck in `RUNNING` too long, and DLQ message counts. Logs should include `jobId`, `messageId` (if present), `redelivered`, queue name, and state-commit outcomes. Do not use `deliveryTag` as a system-wide tracking key since tags are channel-scoped.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `AUTO` listener calls `executor.submit(...)` and returns | ACKs before task actually finishes; crash loses work | Wait in the listener or return an async type so the framework ACKs on completion |
| `CompletableFuture.cancel(true)` assuming broker drops message | Task may keep running; failed Future causes requeue | Separate business cancellation from delivery state; check durable checkpoints |
| ACK immediately on message receipt | No redelivery if processing fails afterward | ACK only after successful commit or persisted cancellation |
| Infinite `basicNack(requeue=true)` | Hot retry loop, CPU spike, dependency overload | Delayed retries, attempt cap, DLQ |
| Storing cancel flag only in RAM | Restart loses cancellation request | Persist cancellation state by `jobId` in database |
| Assuming container stop cancels all running jobs | Side effects may continue or old workers linger | Configure `shutdownTimeout`, `forceStop`, business timeouts, and idempotency keys |
| Creating another channel to ACK an old delivery | Delivery tag does not belong to the new channel; wrong ACK causes channel error | ACK/NACK on the receiving channel or let the broker requeue when the channel closes |
| Attempting to ACK from an async callback after channel closed | ACK never reaches broker, callback errors | Let framework manage ACK on async completion; bound task lifecycle and shutdown |
| Relying solely on RabbitMQ to roll back the database | Broker does not know whether the business transaction committed | Checkpoints, deduplication, outbox/compensation where needed |

## 12. Self-Check Questions

1. When a user permanently cancels a job, why should you usually ACK after persisting `CANCELLED` rather than `basicNack(requeue=true)`?
2. For a `void` `@RabbitListener` that submits work to an executor and returns, why can `AUTO` ACK lose work?
3. When a channel closes with `Unacked` deliveries remaining, what does the broker do? Does that guarantee business work did not run?
4. How do `forceStop(true)` and `shutdownTimeout` affect **prefetched deliveries**?
5. Why is `CompletableFuture.cancel(true)` not a safe cancellation contract for operations with side effects?
6. When the database already saved `COMPLETED` yet the ACK was lost, what must a new consumer do to avoid generating two reports?
7. During deployment, what is the difference between stopping a container and deleting a queue?
8. Design an application shutdown flow with a 30-second limit, 2 consumers, prefetch 3, and a job taking 90 seconds: where can redelivery and concurrent execution happen?

**Key takeaway:** Cancelling a job is a **business decision with durable state**; stopping an application is **listener lifecycle coordination**; ACK/NACK is a **RabbitMQ delivery protocol rule**. When a channel closes on an unACKed job, the broker can redeliver the message, so reliable systems must place ACKs after persisting results, support checkpointed cancellation, and process idempotently.

### References

- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): managing listener containers, `RabbitListenerEndpointRegistry`, `forceStop`.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `acknowledgeMode`, `prefetchCount`, `shutdownTimeout`, `forceCloseChannel`.
- [Spring AMQP — Asynchronous `@RabbitListener` Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): `CompletableFuture`, `Mono`, async acknowledgement, and behavior on failed completion.
