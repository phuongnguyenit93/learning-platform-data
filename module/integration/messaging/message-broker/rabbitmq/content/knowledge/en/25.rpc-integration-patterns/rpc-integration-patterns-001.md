# Work queue for background tasks and worker distribution

> **Chapter:** RPC and integration patterns  
> **Scope:** Designing work queues with RabbitMQ, producers and multiple Java/Spring AMQP workers; background task distribution, concurrency/prefetch tuning, acknowledgements, error handling, dead-lettering, idempotency, and monitoring.

## 1. What problem does a work queue solve?

Suppose an e-commerce site receives a request to generate a sales report. Querying, aggregating, and exporting the file can take anywhere from a few seconds to several minutes. If the HTTP request has to wait for the entire process, users easily hit timeouts, and the web server's resources are tied up by heavy work.

One solution is a **work queue**: the web tier records a job request, sends a message to RabbitMQ, and immediately responds that the request has been accepted. One or more separate workers receive messages from the queue and execute the work in the background.

```mermaid
flowchart LR
    U[User] -->|POST /reports| API[API Service]
    API --> DB[(Job Database)]
    API -->|publish jobId| X{Exchange}
    X --> Q[(report.jobs.q)]
    Q --> W1[Worker instance A]
    Q --> W2[Worker instance B]
    Q --> W3[Worker instance C]
    W1 --> S[(Result Storage)]
    W2 --> S
    W3 --> S
    API -->|202 Accepted + jobId| U
    U -->|GET /reports/jobs/jobId| API
```

Here, **one job in a queue is delivered to one consumer at a time** under the competing consumers mechanism; it is **not** broadcast to every worker. When a worker receives and successfully ACKs a message, the broker removes that delivery from the queue. If a worker dies before ACK, RabbitMQ can redeliver the message to a surviving worker.

Work queues are especially well suited for image processing, batch email sending, report exports, data synchronization, on-demand calculations, file processing, or operational tasks that can complete asynchronously.

### Learning objectives

After this lesson, learners can:

- Distinguish a work queue from publish/subscribe, RPC, and a task scheduler.
- Design a producer → exchange → queue → multiple workers flow, knowing what each component is responsible for.
- Declare a work queue in Spring Boot using `Queue`, `DirectExchange`, `Binding`, and `@RabbitListener`.
- Configure **manual acknowledgement at the broker level or AUTO at the Spring level**, durable queues, persistent messages, prefetch, and concurrency.
- Design retries, DLX/DLQ, and idempotency for transient errors, permanent errors, worker crashes, and duplicate messages.
- Measure backlog, ACK rate, processing latency, and business resource limits before increasing the number of workers.

## 2. How is a work queue different from other integration patterns?

| Pattern | Purpose | Message distribution | Typical response |
| --- | --- | --- | --- |
| **Work queue** | Distribute background work | One queue; workers compete for deliveries | Job ID; status lookup or result event |
| Publish/subscribe | Broadcast the same event to multiple services | Multiple queues, each service has its own queue | No direct reply needed |
| Request/reply (RPC over RabbitMQ) | Send a request and wait for a correlated result | Request queue + reply destination/correlation ID | Reply message carrying correlation ID |
| Scheduled/delayed job | Process after a scheduled time or delay | Scheduler, TTL/DLX, delayed exchange, or dedicated mechanism | Job runs after the scheduled time |

**Core point:** A work queue enables **load sharing**, but it does not guarantee an immediate result. If the API needs to return the report content, the practical approach is to return a `jobId` along with a `PENDING` status, allowing the client to poll or receive a notification when the job finishes.

You should not turn every HTTP call into an RPC waiting for a worker to finish if the processing time does not have a short upper bound: doing so loses many benefits of background processing, and request timeouts and waiting threads can increase.

### Competing consumers vs. broadcast

```mermaid
flowchart TB
    subgraph Work_Queue["Work queue: one shared queue"]
      Q1[(tasks.q)] --> C1[Worker A]
      Q1 --> C2[Worker B]
      Q1 --> C3[Worker C]
    end
    subgraph Fanout["Pub/Sub: each service has its own queue"]
      E{events.exchange} --> QA[(shipping.q)]
      E --> QB[(notifications.q)]
      QA --> WA[Shipping]
      QB --> WB[Notifications]
    end
```

With a work queue, workers compete for **different deliveries** from the same queue. RabbitMQ does not guarantee that a message is **processed only once across all failures**: when an ACK is lost or a consumer crashes after completing the business side effect, the message may be redelivered. Therefore, idempotency is required.

## 3. Role of each component

A basic work queue design consists of:

1. **Producer/submitter:** records the processing request, generates a unique `jobId`, builds the payload, and publishes.
2. **Exchange:** receives messages and routes them to queues based on bindings.
3. **Queue:** stores jobs not yet ACKed by workers, subject to broker limits and policies.
4. **Worker/consumer:** receives messages, executes business logic, and responds with ACK/NACK.
5. **Job store/result store:** stores job status and results; if the business needs to track jobs across restarts, this store should be durable.
6. **DLX/DLQ:** holds messages that cannot be processed according to the error policy.
7. **Metrics/alerting:** monitors backlog, processing time, errors, retries, and active workers.

These components can live in one or multiple applications. Production systems usually deploy the API and workers independently to scale according to two different load profiles.

### State flow of a job

```mermaid
stateDiagram-v2
    [*] --> PENDING: API records job
    PENDING --> QUEUED: Publish confirmed
    QUEUED --> RUNNING: Worker starts processing
    RUNNING --> SUCCEEDED: Result completed, ACK
    RUNNING --> RETRY_WAIT: Transient error
    RETRY_WAIT --> QUEUED: Scheduled retry
    RUNNING --> FAILED: Permanent error / retries exhausted
    FAILED --> [*]: Inspection / controlled replay
    SUCCEEDED --> [*]: Retention / cleanup
```

These are **business states stored in the job store**, not states automatically provided by RabbitMQ. RabbitMQ typically reports whether a message is `ready` or `unacked`, but it does not inherently know whether the report export finished, whether a download URL exists, or whether the business result has committed.

## 4. Characteristics of worker distribution

RabbitMQ can distribute waiting messages to consumers that are able to receive them. When everything is relatively uniform, tutorials often illustrate alternating distribution between two workers. However, **you should not treat round-robin as a guarantee of balanced processing time**.

For example:

| Job | Worker A | Worker B |
| --- | --- | --- |
| Job #1: runs 5 seconds | Receives job #1 | — |
| Job #2: runs 100 ms | — | Receives job #2 |
| Job #3: runs 100 ms | May have been pre-allocated if prefetch credit remains | Can receive when credit remains |

Factors that determine actual distribution include:

- Whether the consumer is registered and active.
- Whether message-receiving credit remains under **prefetch/QoS**.
- The number of unACKed messages the consumer has already received.
- When the ACK reaches the broker.
- Queue type, priority, consumer priority, throttling policies, and connection state.
- Processing time per job and the number of running workers/pods.

A queue with three consumers does not mean three copies of each message are processed in parallel. Under normal operation, one message should only be processed by one worker at a time; **redelivery can cause the same business job to be attempted multiple times**.

## 5. Getting started with RabbitMQ in Spring Boot

With Spring Boot 3.x, use `spring-boot-starter-amqp`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

For the worker to start, RabbitMQ needs the exchange, queue, and binding. The example uses these resource names:

| Resource | Name |
| --- | --- |
| Work direct exchange | `app.jobs.exchange` |
| Work queue | `app.report.jobs.q` |
| Routing key | `report.generate` |
| Dead-letter exchange | `app.jobs.dlx` |
| Dead-letter queue | `app.report.jobs.dlq` |
| Dead-letter routing key | `report.failed` |

Example `application.yml` for local:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 6
        prefetch: 1
        acknowledge-mode: auto
        default-requeue-rejected: false
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Key points to understand before running:

- `guest/guest` usually works only from localhost by default in RabbitMQ; production requires dedicated accounts and permissions.
- `acknowledge-mode: auto` in **Spring AMQP** means the container **ACKs after the listener succeeds**; it is not broker `autoAck=true`.
- `default-requeue-rejected: false` ensures unhandled errors are rejected without requeuing, allowing them to go to the DLQ if DLX is configured properly. **Do not enable this arbitrarily** without an error-handling path.
- `publisher-confirm-type: correlated`, `publisher-returns: true`, and `mandatory: true` enable mechanisms to collect broker feedback; the application must handle them, as durability is not guaranteed merely by enabling flags.

## 6. Declaring topology with Spring beans

The following configuration creates a durable work queue and a basic dead-letter path. In this example, the exchange types are all direct to make routing keys straightforward.

```java
package com.example.jobs.config;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class WorkQueueTopology {

    public static final String WORK_EXCHANGE = "app.jobs.exchange";
    public static final String WORK_QUEUE = "app.report.jobs.q";
    public static final String WORK_KEY = "report.generate";

    public static final String DLX = "app.jobs.dlx";
    public static final String DLQ = "app.report.jobs.dlq";
    public static final String DEAD_KEY = "report.failed";

    @Bean
    public DirectExchange jobsExchange() {
        return new DirectExchange(WORK_EXCHANGE, true, false);
    }

    @Bean
    public Queue reportJobsQueue() {
        return QueueBuilder.durable(WORK_QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    public Binding reportJobsBinding(
            @Qualifier("reportJobsQueue") Queue queue,
            @Qualifier("jobsExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(WORK_KEY);
    }

    @Bean
    public DirectExchange jobsDeadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    public Queue reportJobsDeadLetterQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    public Binding reportJobsDeadLetterBinding(
            @Qualifier("reportJobsDeadLetterQueue") Queue queue,
            @Qualifier("jobsDeadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(DEAD_KEY);
    }
}
```

In a typical Spring Boot setup, `RabbitAdmin` declares these `Queue`, `Exchange`, and `Binding` beans when the connection is established and auto-declaration is enabled. If resources with the same names already exist on the broker with different properties, the declaration can be rejected (`PRECONDITION_FAILED`). In particular, for an existing queue, adding `x-arguments` for DLX requires considering mutability; RabbitMQ **policies** are usually better suited for flexible operational DLX configuration.

A **durable** queue survives restarts according to the broker's storage mechanism, but messages still need appropriate delivery mode, publisher confirms, and storage policies to meet reliability goals. For replication/HA needs, consider quorum queues when designing topology; do not expect to convert an existing classic queue into a quorum queue simply by editing a bean.

## 7. Producer: creating a job and sending it to the work queue

In this learning example, the message payload is only a **`jobId`**; large inputs and job outputs are placed in a database or object storage. This avoids passing large files through the broker and lets workers access the same data source.

```java
package com.example.jobs.messaging;

import com.example.jobs.config.WorkQueueTopology;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ReportJobPublisher {

    private final RabbitTemplate rabbitTemplate;

    public ReportJobPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishExistingJob(String jobId) {
        rabbitTemplate.convertAndSend(
                WorkQueueTopology.WORK_EXCHANGE,
                WorkQueueTopology.WORK_KEY,
                jobId,
                message -> {
                    message.getMessageProperties().setMessageId(jobId);
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    message.getMessageProperties().setHeader(
                            "jobType", "report.generate");
                    return message;
                });
    }
}
```

**Important:** the method name `publishExistingJob` serves as a reminder that **the job has already been durably persisted in the job store before publishing**. This snippet only illustrates calling `RabbitTemplate`; it is not a lossless sending workflow. Normal return of `convertAndSend` does not prove the broker received, routed, and stored the message.

If the API creates a job record in the database and then publishes directly, there is a failure window between `COMMIT` and publish. When a job is critical, use the **transactional outbox** pattern:

1. In the **same database transaction**, write the `PENDING` job and an outbox event containing `jobId`.
2. An outbox worker sends the message to RabbitMQ, waits for the publisher confirm, and checks for returned messages.
3. Mark the outbox event as sent only when there is appropriate evidence; if unconfirmed, keep it for retry.
4. If republishing due to a lost confirm, use the **same `jobId`**; the consumer must deduplicate.

```mermaid
sequenceDiagram
    participant U as HTTP Client
    participant A as API + Database
    participant O as Outbox Publisher
    participant R as RabbitMQ
    U->>A: POST /reports
    A->>A: COMMIT job + outbox record
    A-->>U: 202 Accepted, jobId
    O->>A: Read PENDING outbox
    O->>R: basic.publish jobId
    R-->>O: publisher confirm
    O->>A: Mark outbox SENT
```

For HTTP requests, `202 Accepted` is usually appropriate when the system **has durably recorded the request** but the job result is not yet ready. The API should return `jobId`, a status lookup URL, and authorize who is permitted to view the job.

### Example API response

```json
{
  "jobId": "job-8b33",
  "status": "PENDING",
  "statusUrl": "/reports/jobs/job-8b33"
}
```

The response above describes an API contract; RabbitMQ does not automatically create a `GET /reports/jobs/...` endpoint. That endpoint must be implemented by the application backed by the job store.

## 8. Worker with `@RabbitListener` and ACK after completion

Spring AMQP provides a listener container to manage connections, consumers, ACKs, error handling, and concurrency. With Spring `AcknowledgeMode.AUTO` and a **synchronous** listener, the ACK is sent when the method finishes successfully.

```java
package com.example.jobs.messaging;

import com.example.jobs.config.WorkQueueTopology;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ReportJobWorker {

    private final ReportJobService reportJobService;

    public ReportJobWorker(ReportJobService reportJobService) {
        this.reportJobService = reportJobService;
    }

    @RabbitListener(queues = WorkQueueTopology.WORK_QUEUE)
    public void handle(String jobId) {
        reportJobService.process(jobId);
        // Completes normally -> listener container can ACK delivery.
        // Throws exception -> container applies configured error handling.
    }
}
```

`ReportJobService` is an application-implemented service responsible for fetching input by job ID, controlling state, performing the work, and writing results. It must ensure that reprocessing the same job ID does not cause incorrect side effects.

**Do not swallow exceptions and return normally** if the job has not actually finished processing. Doing so allows the container to ACK the message, preventing the broker from redelivering even though the business operation failed.

### What happens when a worker crashes?

1. The broker delivers `job-8b33` to worker A and waits for an ACK.
2. A is halfway through processing; A's process dies or its connection closes.
3. RabbitMQ detects that the connection/channel is gone and returns the unACKed message to a deliverable state (depending on queue state).
4. Worker B can receive `job-8b33` and reprocess it.
5. If A already committed the result before ACK, but the ACK was lost, B may still receive it again; **idempotency** must handle this case.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant A as Worker A
    participant B as Worker B
    participant D as Job Database
    Q->>A: delivery job-8b33
    A->>D: process + commit result
    Note over A,Q: A dies before ACK reaches broker
    Q->>B: redelivery job-8b33
    B->>D: Check if job-8b33 already completed?
    D-->>B: SUCCEEDED
    B-->>Q: ACK, do not repeat side effect
```

An unACKed message being redelivered when a consumer/channel disappears **does not mean** the first processing attempt definitely did not finish. That is why critical work queues usually choose **at-least-once + idempotent worker**.

## 9. ACK and NACK: choosing the right timing

RabbitMQ uses consumer acknowledgements to decide when a delivery has been processed or needs redelivery. In Spring AMQP, there are three main modes:

| `AcknowledgeMode` in Spring | Meaning | Consequence |
| --- | --- | --- |
| `AUTO` | Container ACKs after listener succeeds | Suitable for typical synchronous processing |
| `MANUAL` | Code calls `basicAck` / `basicNack` | Explicit control over delivery settlement |
| `NONE` | Uses broker auto-ack | Messages can be lost if worker dies right after broker delivery |

Spring `AUTO` **is not** synonymous with AMQP `autoAck=true`. For reliable background jobs, `AUTO` or `MANUAL` is usually more suitable than `NONE`.

### When to use MANUAL ACK?

If a worker needs to orchestrate error handling itself, you can configure `@RabbitListener(ackMode = "MANUAL")` or set the mode on the container factory:

```java
package com.example.jobs.messaging;

import com.example.jobs.config.WorkQueueTopology;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManuallyAcknowledgedWorker {

    private final ReportJobService service;

    public ManuallyAcknowledgedWorker(ReportJobService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = WorkQueueTopology.WORK_QUEUE,
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel) throws IOException {
        long deliveryTag = message.getMessageProperties().getDeliveryTag();
        String jobId = new String(
                message.getBody(),
                java.nio.charset.StandardCharsets.UTF_8);

        try {
            service.process(jobId);
        } catch (Exception businessError) {
            // Must have DLX/DLQ or appropriate error retention policy.
            channel.basicNack(deliveryTag, false, false);
            return;
        }
        // I/O errors during ACK are handled at the channel/connection layer;
        // avoid treating an ACK error as a business error and sending NACK again.
        channel.basicAck(deliveryTag, false);
    }
}
```

This is an **alternative to the AUTO listener in section 8**. Do not run both listeners simultaneously on the same queue in the lab if you want to clearly observe the behavior of one ACK mode. The MANUAL example above sends all exceptions to reject without requeue for illustration; production needs to classify transient errors, schedule retries, and ensure failed messages reach the DLQ as designed.

The parameters:

- `basicAck(deliveryTag, false)`: ACKs the delivery with the given tag on that specific channel.
- `basicNack(deliveryTag, false, true)`: rejects and allows the broker to requeue; if used in an unbounded loop, it easily creates a poison-message loop.
- `basicNack(deliveryTag, false, false)`: rejects without requeue; the broker can dead-letter the message if the queue has a DLX.
- `deliveryTag` is meaningful **only within the scope of the channel that received the delivery**, not as a business job ID.

**Do not ACK as soon as a message arrives.** With AUTO, do not hand the job off to an executor and return immediately if the work is not finished: the container may ACK before the real result is produced. Asynchronous processing requires completion/ACK tracking appropriate to the Spring AMQP version and must not use a channel across the wrong threads.

## 10. Durable queues, persistent messages, and publisher confirms

These three mechanisms are often lumped together, but they have distinct meanings:

| Mechanism | What does it protect? | What does it NOT guarantee? |
| --- | --- | --- |
| `durable=true` on queue | Queue metadata survives restarts per broker storage rules | Does not automatically make every message persistent |
| `deliveryMode=PERSISTENT` on message | Requests persistent storage on suitable queues | That the producer definitely reached the broker |
| Publisher confirms | Broker confirms taking responsibility per queue type and publish path | That the worker completed the business logic |
| Consumer ACK after commit | Broker is notified that delivery processing finished | Does not prevent duplicates if ACK is lost |

To prevent losing critical jobs across producer, broker, and worker failure windows, you need to design **both the publishing path and the receiving path**. For the case where "the broker stored the message, but the publisher confirm was lost", the producer should retain the event/job in the outbox and retry with the same job ID; this can create duplicates and must be handled in the worker.

When using `mandatory=true`, the publisher must observe `basic.return`: a message without a destination queue can still receive a publisher confirm from the broker. Never mark a job as "enqueued in work queue" merely because publish did not throw an exception.

## 11. Prefetch and fair dispatch between workers

With multiple workers, a common problem is the broker pre-delivering too many messages to a slow worker. **Prefetch** limits how many unACKed deliveries the broker can issue to each consumer.

```mermaid
sequenceDiagram
    participant Q as report.jobs.q
    participant A as Worker A (prefetch=1)
    participant B as Worker B (prefetch=1)
    Q->>A: job-1
    Q->>B: job-2
    Note over A: Busy on heavy job
    B-->>Q: ACK job-2
    Q->>B: job-3
    B-->>Q: ACK job-3
    Q->>B: job-4
    Note over A: A is still busy with job-1
```

With `prefetch=1` and manual acknowledgement, each consumer receives at most one unACKed delivery (under typical per-consumer QoS). The fast worker finishes and ACKs early, so it can receive more jobs while the slow worker is still working on the old job. This is commonly referred to as **fair dispatch** in tutorials.

Spring Boot configuration:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 3
        max-concurrency: 6
        prefetch: 1
        acknowledge-mode: auto
```

| Workload | Starting prefetch to test | Why |
| --- | ---: | --- |
| Heavy jobs with highly variable duration | 1–3 | Reduces jobs stuck behind a slow worker |
| Moderate I/O jobs | 5–20 | Balances fewer round-trips against unacked count |
| Very short, high-rate jobs | 20–100, measure in practice | Broker can pre-buffer to boost throughput |

These values are only **starting points for testing**, not absolute optimal settings. Increasing prefetch on a synchronous listener does not make a single consumer run multiple invocations in parallel; it mainly increases the number of pre-buffered deliveries and unacked messages.

### Estimating unACKed messages

If there are `C` consumers and `P` prefetch per consumer, the approximate unacked limit is:

```text
max_unacked ≈ C × P
```

For example, 4 worker consumers with prefetch 20 can hold about 80 unACKed deliveries. This does not mean 80 CPU tasks are running; with synchronous listeners, the number of actively executing invocations is usually around four.

When deploying multiple pods and multiple listener containers, multiply the consumer count across the entire deployment. Monitor both `messages_ready` and `messages_unacknowledged`: low ready count combined with high unacked count may mean many messages are currently held by workers, not that the backlog has been processed.

## 12. Concurrency and scaling out workers

There are two ways to scale work queue capacity:

1. **Increase consumers within one instance** via `concurrency`/`max-concurrency` or a custom listener factory.
2. **Increase the number of instances/pods** consuming the same queue.

Example Simple listener container configuration:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 8
        prefetch: 2
```

In `SimpleMessageListenerContainer`, the consumer count can scale between the initial value and the maximum based on operating conditions. Individual listeners can override this with `@RabbitListener(concurrency = "3-5")`. `DirectMessageListenerContainer` has its own `consumersPerQueue` model; do not assume all listener containers share the same scaling mechanism.

### Calculating capacity from processing time

A simple estimate from target throughput:

```text
consumer_count ≈ arrival_rate × mean_processing_time
```

For example, if a queue receives an average of 40 jobs/s and each job takes 0.15 seconds, the system needs roughly `40 × 0.15 = 6` concurrent workers under steady-state conditions with no other bottlenecks. You should reserve headroom for bursts, p95/p99 latency, retries, and high-load job durations.

However, if every job calls an API that only supports **4 concurrent requests**, scaling up to 20 consumers will not make the API faster; it can increase `429` responses, timeouts, and retry loops. Concurrency must align with downstream limits:

- Worker CPU, memory, and GC.
- Database connection pool.
- Dependent API rate limits and concurrent request limits.
- Storage write operations and I/O limits.
- RabbitMQ consumer/channel/connection counts.
- Retry budget and processing rate for failed jobs.

### Business-level limiting with a semaphore

If multiple listeners share the same downstream API, you can use a shared semaphore within the JVM:

```java
package com.example.jobs.service;

import java.util.concurrent.Semaphore;
import org.springframework.stereotype.Component;

@Component
public class ReportCapacityGuard {

    private final Semaphore permits = new Semaphore(4, true);

    public void run(CheckedAction action) throws Exception {
        permits.acquire();
        try {
            action.execute();
        } finally {
            permits.release();
        }
    }

    @FunctionalInterface
    public interface CheckedAction {
        void execute() throws Exception;
    }
}
```

A consumer calling `capacityGuard.run(() -> reportService.generate(jobId))` will not enter the heavy section while four permits are in use. A semaphore inside one pod **is not a cluster-wide limit**; three pods with four permits each can still generate 12 concurrent tasks. If the downstream system only allows four requests cluster-wide, you need to partition quota per pod or use a centralized rate/concurrency limiter.

Also distinguish **rate limit** (jobs/second) from **concurrency limit** (jobs running simultaneously): a semaphore only controls simultaneous execution, not requests/second quotas.

## 13. Mid-job worker crashes and state persistence responsibility

Suppose worker A is assigned `job-21`, generates the report file successfully, and writes the URL to the database, but dies before ACK. RabbitMQ redelivers the message to worker B. If B always creates a new file, it might produce two files, two notification emails, or double-count report metrics.

To avoid this, every job needs a stable ID, and workers should enforce **idempotency** at the state store:

| Business state | What the receiving worker should do |
| --- | --- |
| `PENDING` | Attempt to claim the job via transaction/lease |
| `RUNNING` with a valid lease from another worker | Do not process in parallel; choose an appropriate delay/retry mechanism |
| `RUNNING` with an expired lease | Can take over after checking prior results |
| `SUCCEEDED` | Do not repeat side effects; ACK duplicate message |
| `FAILED_RETRYABLE` | Handle under controlled retry schedule |
| `FAILED_FINAL` | Route to investigation/replay flow per policy |

Do not simply check `status != SUCCEEDED` with a plain SELECT and then run the task: two workers can read the same state and execute simultaneously. When preventing parallel execution, use an **atomic claim** (row lock, unique constraint, expiring lease, or appropriate distributed lock). For long-running jobs, the lease may need renewal and a fencing/version mechanism so an old worker cannot commit results after a new worker has taken over.

### SQL pattern for single-transaction business writes

```sql
-- Each logical job has a unique ID.
CREATE TABLE jobs (
    job_id VARCHAR(80) PRIMARY KEY,
    status VARCHAR(24) NOT NULL,
    result_url TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Example atomic update for a short job.
BEGIN;

-- Lock the job row while processing business state in the transaction.
SELECT status
FROM jobs
WHERE job_id = :job_id
FOR UPDATE;

-- If status = 'SUCCEEDED', skip side effects and COMMIT.
-- If not yet succeeded, perform business updates inside the transaction.

UPDATE jobs
SET status = 'SUCCEEDED', updated_at = now()
WHERE job_id = :job_id
  AND status <> 'SUCCEEDED';

COMMIT;
-- Listener only returns normally after the transaction completes.
```

This is a **transaction boundary pattern**, not a complete SQL workflow for jobs lasting several minutes. Do not hold a database transaction open for minutes just to generate a report: claim with a short lease, execute the job outside the transaction, and then commit the result conditioned on `lease_owner`/version still being valid.

For side effects outside the database (sending email, calling payment APIs, uploading files), add an idempotency key, deterministic output filenames based on job ID, or an outbox, because a DB transaction cannot automatically roll back actions in external systems.

## 14. Retry and DLQ for failed jobs

You must separate **transient errors** from **errors that cannot be fixed by retrying the same payload**.

| Error | Handling approach |
| --- | --- |
| Downstream timeout/`503` | Bounded retry with backoff; limit concurrent requests |
| Invalid data/nonexistent job ID | Record error, DLQ/quarantine; avoid infinite retries |
| Insufficient permissions | Fix credentials/permissions then replay in a controlled way |
| Worker crash | Broker can redeliver unACKed deliveries; idempotent worker |
| Job exceeds SLA time | Cancel/timeout per business rules, store clear status |
| Duplicate job | Skip side effects if already completed, ACK |

If a Spring listener has `default-requeue-rejected=true` and exceptions keep escaping, a poison message can be requeued and fail endlessly. Do not treat low prefetch as a retry limit mechanism: prefetch only limits **simultaneously unACKed** messages, not how many times the same message is redelivered over time.

### Leveraging DLX

In the topology configuration in section 6, the work queue has:

```java
QueueBuilder.durable(WORK_QUEUE)
        .deadLetterExchange(DLX)
        .deadLetterRoutingKey(DEAD_KEY)
        .build();
```

When the listener/recoverer decides to reject with `requeue=false`, the broker can dead-letter the message to `app.jobs.dlx` and then into `app.report.jobs.dlq`. For real-world safety, check exchanges, bindings, permissions, queue types, and broker policies.

**A DLQ does not automatically retry with delay.** It is a holding place for failed messages for analysis or controlled replay. For transient errors, you can use Spring Retry (short-lived stateless/stateful), retry queues with TTL/DLX, delayed messaging mechanisms, or a scheduler with persistent `nextAttemptAt`. The design should include:

- Maximum retry count or retry deadline.
- Exponential backoff and jitter to avoid all workers retrying simultaneously.
- Enough error details for investigation without exposing secrets/PII.
- Alerting and a replay mechanism with permission checks, deduplication, and rate limiting.
- No unobservable infinite dead-letter/republish loops.

### Boundaries of Spring Retry

The retry interceptor for `@RabbitListener` retries **consumer processing**; it does not resolve messages that were never successfully published by the producer. Spring's stateful retry typically uses an application-side retry context cache to recognize messages across redeliveries, so it needs a stable `messageId` or an equivalent message key generator. The default cache is not a durable retry counter across pods/restarts. For jobs requiring a system-wide retry budget, store `attempt_count` and `next_attempt_at` durably or use a broker/application mechanism designed for that goal.

## 15. Work queues do not guarantee completion order

A queue may preserve enqueue order under certain conditions, but with multiple consumers, **job completion times can invert**:

```text
Arriving at queue: generate-report(A), update-report(A)
Worker 1:          generate-report(A) -> runs 5 seconds
Worker 2:          update-report(A)   -> runs 200 ms
Result:            update-report(A) may complete before generate-report(A)
```

If jobs for the same resource strictly require ordering, consider:

- Partitioning queues by business key (`customerId`, `orderId`) so the same key goes through one sequential processing stream.
- Storing a sequence/version and rejecting stale jobs if a newer state has already been applied.
- Reducing concurrency for workflows that truly require sequential execution.
- Using `x-single-active-consumer` when you want one active consumer at a time for the **entire queue**; note the throughput limitation and that it does not solve all business ordering requirements under redelivery.

Although queue types and settings may support ordering under specific conditions, **do not infer business effect ordering solely from broker delivery order**, especially when retries, priority messages, or multiple workers exist.

## 16. When should you split into multiple work queues?

A shared queue works well when jobs are relatively similar, sharing the same SLA, resource limits, and retry policy. If everything is lumped into one queue, a long-running job type can occupy many consumers and cause small jobs to wait a long time (**head-of-line blocking**).

For example:

| Queue | Task type | Recommended policy |
| --- | --- | --- |
| `report.jobs.q` | Report exports taking several minutes | Small prefetch, moderate concurrency, long timeout |
| `image.jobs.q` | Image resizing | Concurrency sized to CPU, storage retries |
| `email.jobs.q` | Sending emails | Rate limit per provider, DLQ |
| `critical.jobs.q` | Tasks with short SLA | Dedicated resource pool, monitor oldest message age |

Splitting queues allows scaling workers to match the actual load of each job type, setting tailored rate limits/TTL/DLX, and preventing long jobs from blocking urgent tasks. However, more queues require clear management of topology, permissions, metrics, and deployment policies.

**Do not create a separate queue per job ID by default**: this typically creates a huge number of queues, is hard to operate, and does not fit normal worker pool needs. Organize queues by job type or across a finite number of partitions.

## 17. Backpressure: preventing overload from producer to downstream

RabbitMQ decouples request intake rate from work execution rate. This helps absorb traffic spikes, but **a backlog cannot grow indefinitely**.

```mermaid
flowchart TD
    A[API submit rate] --> Q[(Work queue backlog)]
    Q --> C[Prefetch / Consumer concurrency]
    C --> B[Business service]
    B --> D[(Database connection pool)]
    B --> H[External API rate quota]
    D --> ACK[ACK on completion]
    H --> ACK
    L[Job admission control / Rate limiter] -.-> A
    M[Metrics + Alerting] -.-> Q
    M -.-> B
```

Protection layers to consider:

| Layer | Measure | Purpose |
| --- | --- | --- |
| API ingress | Quota per user/tenant, controlled rejection on overload | Stop accepting jobs beyond committed capacity |
| Job store | Unique `jobId`, status, retention, outbox | Replayability and progress observability |
| RabbitMQ queue | Durable/quorum, length limits, clear overflow policy | Manage broker resources |
| Consumer | Prefetch, concurrency, timeout | Cap in-flight deliveries |
| Business workflow | Semaphore, DB pool, rate limiter | Protect dependent systems |
| Failure path | DLQ, backoff, max attempts | Avoid retry storms |
| Operations | Dashboards, alerts on backlog age | Detect SLA breaches |

Understand the impact of queue max-length, TTL, and overflow: some policies **can drop messages**. If jobs must not be lost, decide upfront how to handle rejected publishes, overflows, or expired jobs; the outbox/job store and resubmission mechanism must align with business guarantees.

## 18. Monitoring the worker pool

The key metrics are not just "how many messages remain in the queue", but **how long jobs have been waiting and the successful completion rate**.

| Metric | Question answered |
| --- | --- |
| `messages_ready` | How many jobs are waiting to be delivered? |
| `messages_unacknowledged` | How many deliveries have been issued but not ACKed? |
| `publish_rate`, `deliver_rate`, `ack_rate` | How fast is work arriving, being delivered, and completing? |
| `redeliver_rate` | Are many messages being redelivered? |
| `consumer_count` | How many consumers are active? |
| `job_wait_duration` p50/p95/p99 | How long do jobs wait before a worker starts? |
| `job_processing_duration` p50/p95/p99 | How long does the task actually take? |
| `oldest_pending_job_age` | Is the oldest unfinished job breaching SLA? |
| `retry_count` and `dlq_depth` | Is the error/poison message rate rising? |
| `worker_cpu`, `memory`, `db_pool_wait` | Where is the resource bottleneck? |
| `downstream_429_5xx` | Is scaling workers overloading downstream services? |

You can use RabbitMQ Management/Prometheus exporter alongside Spring Boot Actuator/Micrometer; several business metrics (`job_wait_duration`, `oldest_pending_job_age`) must be instrumented by the application itself. Do not assume every illustrative metric name is a default RabbitMQ metric name.

**Analysis examples:**

- High `ready`, low `unacked`, low worker CPU: consumers may be missing or connection/routing is not working.
- High `unacked`, low ACK rate, high DB pool wait: bottleneck is likely in the database; adding consumers will not fix it.
- High `redeliver_rate`, growing DLQ: may indicate poison messages or a retry policy causing a storm.
- Decreasing `ready` while pending job age stays high: jobs may be "stuck" in a worker or the job store is not being updated.

Every job log should carry `jobId`, queue, attempt, worker instance, start/end times, and error status; do not log full sensitive payloads or temporary presigned URLs.

## 19. Complete hands-on scenario

**Context:** the reporting service receives jobs lasting 0.5 to 10 seconds. Two worker instances listen on `app.report.jobs.q`. Job IDs are stored in the database and sent to the queue; jobs produce a file download URL.

### Phase A: demonstrating competing consumers

1. Start RabbitMQ and the Spring Boot application using the topology from section 6.
2. Run two worker instances, for example on two different application ports listening to the same queue.
3. Set prefetch to 1 and give each instance one consumer for easy observation.
4. Submit 20 jobs with unique `jobId` values.
5. Log the jobId and handling instance; verify **a normal job is successfully processed by only one worker**.

The total number of jobs completed across workers must equal the number of valid jobs; do not expect an exact 10/10 split because distribution depends on speed and credit.

### Phase B: testing worker crash

1. Configure worker A to process a job with a 10-second delay.
2. After A has received the message but before it ACKs, kill process A.
3. Observe `messages_unacknowledged` and the message being received by another worker once the broker detects the closed connection.
4. Confirm worker B uses the same `jobId`, updates the state properly, and ACKs.
5. Repeat the scenario where A already committed the result before crashing prior to ACK; verify B **does not recreate duplicate results**.

### Phase C: testing prefetch and throughput

1. Set `prefetch=1` and record ready, unacked, ACK rate, and latency.
2. Change to `prefetch=20` while keeping one consumer/instance; observe whether higher unacked corresponds to more tasks running concurrently.
3. Increase concurrency from 1 to 4 consumers/instance; measure CPU, DB pool wait, and API errors.
4. Choose settings based on **successful** throughput, p95 latency, and downstream quotas.

### Phase D: error handling

1. Submit a job missing required data.
2. Have the worker throw an exception instead of ACKing as successful.
3. With `default-requeue-rejected=false` and valid DLX topology, verify the message moves to `app.report.jobs.dlq`.
4. Introduce a transient error, configure bounded retry with backoff; verify the job can succeed on a subsequent attempt.
5. Try replaying a failed job after fixing the data and verify duplicates are avoided.

### Phase E: reliable submission

1. Write the job and outbox event in the same database transaction.
2. Simulate RabbitMQ being temporarily down when the API accepts a job.
3. Restore the broker; verify the outbox worker publishes the job with the original ID.
4. Simulate a lost publisher confirm; verify republishing with the same `jobId` does not create two business results.

### Completion criteria

- API returns `202 + jobId` and status persists across restarts.
- Each valid job has one correct final result, even if the delivery is received again.
- Multiple workers share load from **one queue**, and when one worker dies an unACKed message can be redelivered.
- Prefetch and concurrency are explained using ready/unacked/ACK rate metrics.
- Failed messages do not create infinite requeue loops; DLQ and replay are controlled.
- The broker does not need to store large payloads; input data and outputs reside in appropriate durable storage.

## 20. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sharing one queue while expecting every worker to receive each event | Other subscribers miss events | Use separate queues per subscriber if the goal is pub/sub |
| ACKing before the job completes | Jobs can be lost if a worker dies | AUTO after synchronous work or MANUAL ACK at the right time |
| Listener submits to an executor and returns under AUTO | ACK occurs before the actual job finishes | Use proper async completion/ACK lifecycle mechanisms |
| Not using a stable message ID or job ID | Hard to deduplicate on redelivery | Persist jobId before publish and pass it intact |
| Assuming durable queue means messages cannot be lost | Producer still has failure windows | Persistent messages, publisher confirms, outbox |
| Thinking high prefetch means more parallel jobs | More unacked messages without higher throughput | Increase concurrency within capacity and measure |
| Continuous retries with `requeue=true` | Poison-message loop, downstream overload | Backoff, max attempts, DLQ |
| Scaling pods without accounting for API/DB quotas | Connection exhaustion, many `429`s | Enforce limits across the whole deployment |
| Holding a database transaction open across a long job | Long locks, timeouts, reduced throughput | Short lease/claim and version-checked result commit |
| Assuming a FIFO queue guarantees completion order | Multiple workers can finish out of order | Serialize by business key / version check |
| Using one queue for jobs with different SLAs | Heavy jobs delay light jobs | Split queues by workload/SLA |
| Not monitoring job age | Jobs can be stuck even when queue ready is low | Measure oldest pending age and job processing latency |
| Equating a work queue with an RPC waiting for response | HTTP requests hang on long jobs | Return 202 + jobId; separate status/result |

## 21. Self-check questions

1. Why does a queue with four workers normally not process each message four times?
2. When do you need multiple queues bound to one exchange instead of multiple workers listening on one queue?
3. How does Spring AMQP's `AcknowledgeMode.AUTO` differ from AMQP auto-ack?
4. A worker wrote the result to the DB and crashed before ACK. What must the worker receiving the redelivery do?
5. How does `prefetch=1` help balance long and short tasks? Does it always maximize throughput?
6. If two pods each have five consumers and prefetch 8, roughly what is the theoretical maximum unacked count?
7. Why do jobs created in the DB with unpublished messages need a transactional outbox?
8. When can a message rejected with `requeue=false` enter a DLQ? When is it at risk of being dropped?
9. Why does a queue with multiple consumers not guarantee business completion order?
10. When `ready` messages are low but `unacked` and DB pool wait are high, what should you check before adding workers?
11. When should you return `202 Accepted` and a `jobId` instead of waiting for an RPC response?
12. Why is an in-pod semaphore not a cluster-wide processing limit?

## 22. Key takeaways

A **work queue** is an integration pattern that **decouples request acceptance from background processing** and **shares load across multiple workers** via competing consumers. With a single queue, each delivery normally goes to one consumer, but messages can be redelivered when unACKed; workers must handle duplicates safely.

To operate RabbitMQ/Java/Spring AMQP reliably, combine **durable queues and persistent messages**, publisher confirms and outbox storage when needed, **ACK after business completion**, prefetch/concurrency sized to capacity, bounded retries, DLX/DLQ, and stable job IDs for idempotency. With multiple workers, the goal is not only speed, but also resilience when workers crash, keeping backlogs within SLA, and protecting dependent databases/APIs.

## References

- [RabbitMQ tutorial — Work Queues (Java)](https://www.rabbitmq.com/tutorials/tutorial-two-java)
- [RabbitMQ tutorial — Work Queues (Spring AMQP)](https://www.rabbitmq.com/tutorials/tutorial-two-spring-amqp)
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring Boot — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
