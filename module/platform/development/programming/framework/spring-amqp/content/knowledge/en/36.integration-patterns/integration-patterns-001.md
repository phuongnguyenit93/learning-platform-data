# Work Queues for Background Tasks and Distributing Work Among Consumers

## 1. The Problem: Not Making Users Wait for Heavy Tasks

In the **Integration Patterns** chapter of **SPRING_AMQP**, a common requirement is moving time-consuming processing off the HTTP request path. For example, after a user uploads an image, the system needs to generate thumbnails, scan metadata, record completion status, and notify the result. Image processing can take several seconds; if the HTTP API performs everything synchronously, response time increases and other requests easily become bottlenecked.

A **work queue** (*task queue*) solves this problem by representing a unit of work as a message, placing it into **a shared queue**, and letting **multiple competing consumers** pick up work. Each message is delivered by the broker to one consumer at a time, but when a consumer dies or fails to ack, the same message can be redelivered to another consumer. This is the **competing consumers** model, not broadcast.

```mermaid
flowchart LR
    A["Upload API"] -->|"RabbitTemplate.publish(job)"| E["Direct exchange"]
    E -->|"routing key: thumbnail.create"| Q["thumbnail.jobs.q"]
    Q --> W1["Worker A / @RabbitListener"]
    Q --> W2["Worker B / @RabbitListener"]
    Q --> W3["Worker C / @RabbitListener"]
    W1 --> S[("Artifact store + DB")]
    W2 --> S
    W3 --> S
    W1 -. "reject after retry" .-> DLQ["thumbnail.jobs.dlq"]
    W2 -. "reject after retry" .-> DLQ
    W3 -. "reject after retry" .-> DLQ
```

**Learning objectives:** after this lesson, you can design an exchange/queue/binding for a work queue, build a producer using `RabbitTemplate`, deploy multiple `@RabbitListener` workers, choose prefetch/concurrency/ack settings, classify retry–dead-letter handling, protect tasks from duplicate processing, and verify work distribution in a real environment.

## 2. How Does a Work Queue Differ from Publish–Subscribe and Request–Reply?

| Criterion | Work queue / competing consumers | Publish–subscribe | Request–reply |
|---|---|---|---|
| Goal | Split a **set of jobs** across multiple workers | Broadcast the same event to multiple independent processing groups | Send a request and retrieve the corresponding response |
| Typical topology | **One queue**, multiple consumers | One exchange, **one queue per group**, optionally multiple consumers per queue | Request queue + reply/correlation mechanism |
| A message is processed by | One worker at a time; may be redelivered | Each subscriber group receives a copy in its own queue | One responder processes the request and sends a reply |
| Scaling | Add consumers to the **shared queue** | Scale each subscriber group independently | Scale responders, manage reply timeouts |
| Result to caller | Usually `PENDING` status and queried later | No direct response required | Caller waits for reply within deadline |
| Example | Image resizing, sending reports, CSV export | `OrderPaid` to billing + analytics | Query inventory status and wait for result |

Suppose three workers are listening on `thumbnail.jobs.q`. A message `T-101` is **not tripled** to be delivered to all three workers. If you want the same event to trigger three different tasks — saving analytics, sending email, updating search — you need **three separate queues**, each with its own consumer group.

### 2.1. "One Worker Receives" Does Not Mean "Runs Exactly Once"

RabbitMQ distributes **deliveries** among consumers. A job can run **multiple times over time**:

```mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant Q as RabbitMQ queue
    participant A as Worker A
    participant D as Database
    participant B as Worker B
    P->>Q: Job T-101
    Q->>A: Deliver T-101
    A->>D: Commit result T-101
    Note over A,Q: Connection dies before ack
    Q->>B: Redeliver T-101
    B->>D: Check taskId already processed
    Note over B,D: Do not repeat side effects
    B-->>Q: Ack
```

Work queues in practice typically aim for **at-least-once delivery** with manual/automatic acknowledgement at the broker and idempotent consumers. **Never promise exactly-once execution**: the system can replay when an ack is lost, on a crash, or when a producer retries after a confirm timeout.

## 3. Contract of a Background Job

A job message should contain **the description of work to be done**, not entire large objects or mutable request state:

```json
{
  "taskId": "3b753f6b-9963-4975-a831-a8a9773693a7",
  "imageId": "img-2048",
  "sourceVersion": "v7",
  "width": 320,
  "height": 180,
  "requestedAt": "2026-11-26T03:00:00Z"
}
```

| Field | Purpose | Rule |
|---|---|---|
| `taskId` | Idempotency key and retry/redelivery tracing | Unique per **business task**, unchanged on resend |
| `imageId` | Input data reference | Internal ID, never take arbitrary URLs from users |
| `sourceVersion` | Pin the data version being processed | Protects output against mutated source data |
| `width, height` | Processing parameters | Validate bounds before enqueuing and at the consumer |
| `requestedAt` | Measure task age | Do not use as a unique ID; standardize on UTC timezone |

**Avoid putting** multi-MB binary images, access tokens, passwords, or personal information into the message when only `imageId` is needed. Large blobs should reside in access-controlled object storage; the message should only carry validated references. User tokens may expire before a worker processes the job, and a DLQ may retain failed messages longer than expected.

### 3.1. Distinguishing Acceptance Status from Completion Status

An HTTP API can return `202 Accepted` along with `taskId` **after durably persisting the work** according to the contract (for example, DB commit and outbox). The client queries:

```text
POST /images/img-2048/thumbnails
202 Accepted
{ "taskId": "3b753f6b-9963-4975-a831-a8a9773693a7", "status": "PENDING" }

GET /tasks/3b753f6b-9963-4975-a831-a8a9773693a7
{ "status": "COMPLETED", "artifactKey": "thumbnails/<taskId>.webp" }
```

This response is an **API contract illustration**, not proof that the command has already executed. `RabbitTemplate.convertAndSend` returning normally is **not enough** to declare that the job is durably stored or completed: you must check publisher confirms and DB/outbox state.

## 4. Topology: One Main Queue, Multiple Consumers, One DLQ

Spring AMQP lets you declare topology using `Queue`, `DirectExchange`, and `Binding` beans. A direct exchange fits when each job type has a specific routing key; fundamentally, multiple workers must subscribe to the **same queue name**.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ThumbnailTopology {
    public static final String EXCHANGE = "thumbnail.jobs.exchange";
    public static final String ROUTING_KEY = "thumbnail.create";
    public static final String QUEUE = "thumbnail.jobs.q";
    public static final String DLX = "thumbnail.jobs.dlx";
    public static final String DLQ = "thumbnail.jobs.dlq";
    public static final String DEAD_KEY = "thumbnail.failed";

    @Bean DirectExchange thumbnailExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean DirectExchange thumbnailDlx() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean Queue thumbnailQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean Queue thumbnailDlq() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean Binding thumbnailBinding(
            @Qualifier("thumbnailQueue") Queue queue,
            @Qualifier("thumbnailExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with(ROUTING_KEY);
    }

    @Bean Binding thumbnailDeadBinding(
            @Qualifier("thumbnailDlq") Queue queue,
            @Qualifier("thumbnailDlx") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with(DEAD_KEY);
    }
}
```

`RabbitAdmin` can auto-declare these beans when the application opens a connection, if configured and permitted. In production, topology should be treated as an **infrastructure contract**: restrict declaration permissions and change arguments through a managed process. If a queue already exists with different properties, RabbitMQ may reject redeclaration with `PRECONDITION_FAILED`; restarting pods cannot fix an incompatibility.

### 4.1. Durable, Persistent, and Quorum

- **Durable queue**: the queue definition survives a broker restart. It does not mean every message is automatically persisted durably.
- **Persistent message**: instructs the broker to persist the message according to the queue's durability policy. Spring AMQP sends persistent messages by default for many `RabbitTemplate` paths; the example below sets it explicitly.
- **Publisher confirms**: needed when the producer must know the broker has confirmed the publish; durable + persistent alone do not eliminate all failure windows.
- **Quorum queue**: consider when critical jobs require resilience against node loss; it has different features and limits from classic queues, including quorum queue delivery limits depending on the RabbitMQ version. Do not convert an existing queue type by redeclaring with incompatible arguments.
- **DLQ**: stores the final rejected/dead-lettered message according to policy; it is not a sanitized log copy. It must have retention, access control, and a replay runbook.

To create a new quorum queue, Spring AMQP provides `QueueBuilder.durable(QUEUE).quorum().build()` in supported versions. This is an **alternative** to the classic queue above—do not use both declarations for the same name. Quorum queues require appropriate cluster, disk, leader/replica, and delivery-limit policy design; consult the RabbitMQ documentation for your deployed broker version.

## 5. Spring Boot Configuration and Consumer Limits

For a Spring Boot project using AMQP 0.9.1:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Example `application.yml` for a worker service (values are for testing/staging only):

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 6
        prefetch: 1
        default-requeue-rejected: false
  lifecycle:
    timeout-per-shutdown-phase: 30s

server:
  shutdown: graceful
```

**Scope note:** If you declare a custom `SimpleRabbitListenerContainerFactory` and attach it via `@RabbitListener(containerFactory="...")`, some of Boot's `spring.rabbitmq.listener.simple.*` properties **do not automatically apply** to the custom factory. In that case, you must configure the factory explicitly or use a `SimpleRabbitListenerContainerFactoryConfigurer` compatible with your Boot version.

Explanation of key properties:

| Property | Effect | Initial choice |
|---|---|---|
| `acknowledge-mode: auto` | Container **acks after the listener method returns normally**; throwing an exception enters error/retry handling | Suitable for most synchronous workers |
| `concurrency: 2` | Two initial consumers per replica (simple container) | Based on CPU/DB and job duration |
| `max-concurrency: 6` | Allows scaling consumers within **one** replica as load rises | Does not replace horizontal scaling |
| `prefetch: 1` | At most one unacked delivery per consumer per configuration | Easy to observe for slow/uneven jobs; may reduce throughput |
| `default-requeue-rejected: false` | Errors rejected after container handling will **not be requeued** by default | Use only when clear retry/recoverer/DLQ is in place |
| `publisher-confirm-type: correlated` | Enables tracking broker ack/nack via `CorrelationData` | Required for critical jobs |
| `publisher-returns: true` + `mandatory: true` | Detects messages that reached an exchange but were not routed to any queue | Required for guaranteed publish paths |

In Spring AMQP, `AcknowledgeMode.AUTO` **does not mean RabbitMQ auto-acks immediately on delivery**. `NONE` mode is the one where the broker does not require application acks; if a worker dies mid-flight in that mode, the message can be lost from the queue. For critical jobs, avoid `NONE`.

**Production:** Never hardcode credentials. Use a secret manager, TLS, per-service vhost permissions, least-privilege credentials for workers, and appropriate publisher/consumer connection timeouts and retry policies.

## 6. Producer: Publishing a Job with a Stable taskId

A task should have **persisted state** so the API can query, retry, and reconcile it. To illustrate the protocol, the following example sends a JSON `String` via `RabbitTemplate` and tracks publisher confirms. The `com.fasterxml.jackson.*` imports here use **Jackson 2** (common with Spring Boot 3.x); Spring Boot 4 prefers **Jackson 3** under the `tools.jackson.*` package, so adjust imports/mapper beans according to your BOM version or intentionally configure Jackson 2 compatibility.

```java
import java.time.Instant;
import java.util.UUID;

public record ThumbnailJob(
        String taskId,
        String imageId,
        String sourceVersion,
        int width,
        int height,
        Instant requestedAt) {

    public ThumbnailJob {
        UUID.fromString(taskId); // Stable random ID for the task.
        if (imageId == null || imageId.isBlank()
                || sourceVersion == null || sourceVersion.isBlank()
                || width < 1 || width > 4096
                || height < 1 || height > 4096
                || requestedAt == null) {
            throw new IllegalArgumentException("INVALID_THUMBNAIL_JOB");
        }
    }
}
```

```java
import java.util.concurrent.CompletableFuture;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ThumbnailPublisher {
    private final RabbitTemplate template;
    private final ObjectMapper mapper;

    public ThumbnailPublisher(RabbitTemplate template, ObjectMapper mapper) {
        this.template = template;
        this.mapper = mapper;
    }

    public CompletableFuture<Boolean> publish(ThumbnailJob job)
            throws JsonProcessingException {
        String json = mapper.writeValueAsString(job);
        CorrelationData correlation = new CorrelationData(job.taskId());

        template.convertAndSend(
                ThumbnailTopology.EXCHANGE,
                ThumbnailTopology.ROUTING_KEY,
                json,
                message -> {
                    var props = message.getMessageProperties();
                    // Send JSON as String with SimpleMessageConverter:
                    // text/plain so consumer receives String and parses JSON explicitly.
                    props.setContentType("text/plain");
                    props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    props.setMessageId(job.taskId());
                    props.setHeader("jobType", "THUMBNAIL_CREATE");
                    return message;
                },
                correlation);

        return correlation.getFuture().thenApply(confirm ->
                confirm.isAck() && correlation.getReturned() == null);
    }
}
```

With `publisher-confirm-type=correlated`, `getFuture()` provides the broker's confirm result. When `publisher-returns` and `mandatory` are configured properly, `getReturned()` indicates that the message was returned because it could not be routed, even if the confirm was an ack. **`true` in this example only means the broker confirmed the publish and no return was observed — it does not mean the worker has completed the job.**

Usage:

```java
ThumbnailJob job = new ThumbnailJob(
        "3b753f6b-9963-4975-a831-a8a9773693a7",
        "img-2048", "v7", 320, 180, Instant.now());

thumbnailPublisher.publish(job).whenComplete((confirmed, failure) -> {
    if (failure != null) {
        // Log eventId + error code safely; outbox needs retry/reconciliation.
    } else if (!Boolean.TRUE.equals(confirmed)) {
        // Broker nacked or returned: do not mark as enqueued successfully.
    } else {
        // May mark OUTBOX_CONFIRMED, not JOB_COMPLETED.
    }
});
```

This snippet sits inside an application method; you must inject `thumbnailPublisher` and handle serialization exceptions in the caller. If `convertAndSend` throws an exception **before returning a future** (for example, connection unavailable), the caller must catch and handle it; there is no future to attach callbacks to. If the future times out, the outcome may be **UNKNOWN** because the broker might have stored the message while the confirm never reached the client.

### 6.1. Why Should You Have a Transactional Outbox?

If the API **commits the database** first and publishes afterward, it can crash right after the DB commit and **before** sending the job: no task exists in RabbitMQ. Conversely, if it publishes first and the DB rolls back, a worker may process a job whose backing data does not exist.

A **transactional outbox** closes the dropped-work window:

1. Within the same transaction as the thumbnail request, save `thumbnail_request` and `outbox_event(taskId,payload,status=PENDING)`.
2. A relay reads `PENDING` records and calls `ThumbnailPublisher.publish(...)`.
3. Confirm future succeeds and is not returned: mark outbox `CONFIRMED`.
4. On `false`/exception/timeout: keep status `PENDING/UNKNOWN` and retry with backoff **using the same `taskId`**.
5. If the relay crashes after broker confirm but before updating the DB, the job may be republished; the consumer must be **idempotent**.

```mermaid
sequenceDiagram
    participant H as HTTP API
    participant DB as Database
    participant O as Outbox relay
    participant R as RabbitMQ
    H->>DB: Commit request + outbox PENDING
    H-->>H: Return 202 + taskId
    O->>DB: Read PENDING
    O->>R: Publish job(taskId)
    R-->>O: Confirm ack / return / timeout
    O->>DB: Mark CONFIRMED if confirmed
    Note over O,R: Timeout or crash can cause duplicate retries
```

An outbox does not make the broker and database commit atomically: it ensures **work to be sent is not forgotten** after the business transaction commits; duplicates must still be tolerated by design.

## 7. Consumer: Multiple @RabbitListeners Competing on One Queue

Each worker replica deploys **the same listener**:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ThumbnailJobListener {
    private final ObjectMapper mapper;
    private final ThumbnailProcessor processor;

    public ThumbnailJobListener(
            ObjectMapper mapper, ThumbnailProcessor processor) {
        this.mapper = mapper;
        this.processor = processor;
    }

    @RabbitListener(
            id = "thumbnailJobConsumer",
            queues = ThumbnailTopology.QUEUE)
    public void onMessage(String json) {
        ThumbnailJob job;
        try {
            job = mapper.readValue(json, ThumbnailJob.class);
        } catch (JsonProcessingException | IllegalArgumentException invalid) {
            throw new AmqpRejectAndDontRequeueException(
                    "INVALID_THUMBNAIL_JOB");
        }

        // Synchronous: return normally only after business processing completes.
        processor.processOnce(job);
    }
}
```

This code uses `SimpleMessageConverter` with `String` and content type `text/plain` even though **the string body is JSON**, and then invokes `ObjectMapper` explicitly so learners can see the deserialization step. If you set content type `application/json` while still using the default `SimpleMessageConverter`, the receiving side typically gets `byte[]`, not `String`. In applications using a standard JSON contract, configure `JacksonJsonMessageConverter` according to your Spring AMQP version on both send and receive paths to use `application/json` and DTOs properly; in that case, **conversion errors can happen before the listener method is invoked**, so you must configure an error handler and DLQ appropriately.

If `processor.processOnce` throws an exception, `AcknowledgeMode.AUTO` does not ack as if the job succeeded. The container/retry advice/error handler decides whether to reject or requeue. **Do not spawn a `CompletableFuture` inside the listener and return immediately** while critical work is still running: the consumer may ack before the future completes. For true asynchronous listener processing, acknowledgement semantics must be configured according to the API in use.

### 7.1. One Shared Queue, Not One Queue per Worker

Suppose there are two worker replicas, each configured with `concurrency: 2`. The broker sees **four consumers** competing on `thumbnail.jobs.q`; this is a single work-queue group.

If each replica creates its own queue `thumbnail.jobs.q.node-1`, `thumbnail.jobs.q.node-2` and binds both to the exchange, a single publish can be **duplicated to both queues**. That is a broadcast-across-queues model, **not** sharing the same set of jobs among workers.

## 8. Idempotency of Background Tasks with Side Effects Outside the Database

Putting `taskId` in the message **does not automatically make processing idempotent**. For thumbnails, a worker might write to object storage and then crash before marking `COMPLETED` in the database. Upon redelivery, reprocessing must not produce incorrect side effects.

A safer design:

1. Inputs are immutable per `imageId + sourceVersion + width + height`.
2. The output object has a deterministic name derived from `taskId` (or a hash of input/version), e.g., `thumbnails/<taskId>.webp`.
3. Write the object using an **idempotent/atomic** operation guaranteed by the storage adapter (write to temp then publish/rename, or put-if-absent with checksum).
4. Record `COMPLETED` with a unique constraint on `task_id` and `artifact_key` in the DB; if the job is a duplicate, verify the same result and skip.
5. Ack only after the work the listener is responsible for has completed; if the ack is lost, another worker reads it again and takes the idempotency branch.

```java
public interface ThumbnailProcessor {
    void processOnce(ThumbnailJob job);
}

public interface ThumbnailObjectStore {
    // Real implementation must be safe when called again with the same outputKey.
    void renderAndPutIdempotently(
            String imageId, String sourceVersion,
            int width, int height, String outputKey);
}

public interface ThumbnailJobRepository {
    boolean isCompleted(String taskId, String expectedArtifactKey);
    void markCompletedOnce(String taskId, String artifactKey);
}
```

```java
import org.springframework.stereotype.Service;

@Service
public class DefaultThumbnailProcessor implements ThumbnailProcessor {
    private final ThumbnailObjectStore storage;
    private final ThumbnailJobRepository repository;

    public DefaultThumbnailProcessor(
            ThumbnailObjectStore storage, ThumbnailJobRepository repository) {
        this.storage = storage;
        this.repository = repository;
    }

    @Override
    public void processOnce(ThumbnailJob job) {
        String artifactKey = "thumbnails/" + job.taskId() + ".webp";
        if (repository.isCompleted(job.taskId(), artifactKey)) {
            return;
        }

        storage.renderAndPutIdempotently(
                job.imageId(), job.sourceVersion(),
                job.width(), job.height(), artifactKey);

        repository.markCompletedOnce(job.taskId(), artifactKey);
    }
}
```

**Important limitation of this illustrative code:** `isCompleted` is a fast-path optimization, **not a race-prevention lock**. Two copies with the same `taskId` can run concurrently on two consumers. `markCompletedOnce` must be implemented **atomically** via a unique constraint/transaction and payload-conflict checks; `renderAndPutIdempotently` must be safe when two calls race on the same output key. If the side effect is sending an email or charging a payment, you need an idempotency key on the target system, not just the local database.

### 8.1. A Suggested State Persistence Schema

```sql
CREATE TABLE thumbnail_jobs (
    task_id       UUID PRIMARY KEY,
    image_id      VARCHAR(120) NOT NULL,
    source_version VARCHAR(80) NOT NULL,
    artifact_key  VARCHAR(300),
    status        VARCHAR(20) NOT NULL,
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE processed_job_events (
    task_id       UUID PRIMARY KEY,
    artifact_key  VARCHAR(300) NOT NULL,
    completed_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

Illustrative PostgreSQL SQL. Any DB change marking completion should be committed consistently, checking for conflicts when the same ID has different parameters, rather than blindly using `ON CONFLICT DO NOTHING` and assuming success. With object storage, there is no automatic distributed transaction across the database and RabbitMQ; retry/reconciliation processes must cover this failure window.

## 9. Acknowledgement: When Is Work Considered Done?

With synchronous `@RabbitListener` and `acknowledge-mode: auto`:

| Scenario | What the container/broker may do | What the worker must ensure |
|---|---|---|
| Method completes normally | Container acks the message | DB/storage has committed the owned result |
| Method throws an error | Container handles the error per retry/requeue policy | Do not report false completion; classify errors |
| Worker dies before ack | Broker may requeue delivery after connection closes | Re-running the same `taskId` must be safe |
| Worker commits DB then loses ack | Broker may redeliver | Idempotency prevents duplicate side effects |
| Acknowledge mode `NONE` | Broker treats delivery as done early | **Not suitable** if redelivery on worker crash is needed |
| High prefetch | One consumer holds many unacked messages | Account for extra memory and distribution skew |

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant W as @RabbitListener Worker
    participant S as Storage
    participant D as DB
    Q->>W: Deliver job T-102
    W->>S: Render / put idempotently
    S-->>W: Artifact durable
    W->>D: Mark task completed
    D-->>W: Commit succeeds
    W-->>Q: Container acks after method return
```

**Never ack right when processing starts**. If a job takes 10 seconds and the worker dies at second 3, early ack can cause the queue to lose the job without producing any output. If manual ack is required, use `AcknowledgeMode.MANUAL`, `Channel.basicAck/basicNack`, and handle delivery tags on the **exact channel**; do not arbitrarily mix manual acks into an AUTO container.

## 10. Concurrency, Prefetch, and Is Work Distribution Fair?

RabbitMQ distributes deliveries among consumers that have available credit/prefetch. It does not guarantee an exact `N / number of workers` split, especially when jobs vary in duration or workers run at different speeds.

### 10.1. Impact of Prefetch

Suppose Worker A is processing a 20-second job, while Worker B processes each job in 200 ms. If prefetch is very large, A can hold a large batch of unacked deliveries; B sits idle while A still holds a backlog. With `prefetch=1`, the broker does not push a second job to consumer A before A acks its current job, giving B a chance to pick up more work.

However, `prefetch=1` **is not always optimal**. Spring AMQP since 2.0 has a relatively high default prefetch (250) to avoid underutilization on fast messages. Choose prefetch based on measured data:

| Task profile | Initial prefetch | Reason |
|---|---|---|
| Heavy tasks, variable duration, large payloads | 1–5 | Avoid hoarding deliveries on slow workers, reduce memory |
| Fast tasks, small I/O, steady duration | 10–100 or benchmark against default | Increase throughput, reduce dispatch round-trips |
| Jobs requiring strict ordering | Consider 1 **and one consumer per key/queue** | Prefetch 1 **does not guarantee ordering** with multiple consumers |
| Downstream DB/storage with connection limits | Low prefetch/concurrency per budget | Avoid overloading downstream systems |

These are ranges **to experiment with**, not universal optimal settings. Monitor `messages_unacknowledged`, throughput, CPU, connection pools, and p95/p99 latency before raising concurrency.

### 10.2. Effective Consumer Count

For example, running three replicas, each with `concurrency=2` and `max-concurrency=6`:

```text
Initial: 3 replicas x 2 consumers = 6 consumers
Theoretical cap if all three scale internally: 3 x 6 = 18 consumers
```

However, **more consumers does not always process faster**: each job can consume CPU, DB connections, object storage bandwidth, and memory. If the database pool only has 10 usable connections, scaling to 18 concurrent DB-hitting consumers can shift the queue from RabbitMQ to the DB pool and even increase retries.

For queues receiving only a few jobs per minute, keeping too many consumers also wastes resources. Base autoscaling on **backlog age + processing rate**, not queue length alone.

### 10.3. Ordering and Affinity

When multiple consumers process the same queue, jobs finish **out of enqueue order**. If `ImageUpdated(v7)` and `ImageUpdated(v8)` both update the "current thumbnail" artifact, v7 may finish after v8 and overwrite the newer result.

Solutions:

- Carry `sourceVersion` in the job; check the current version on commit so older versions cannot overwrite newer ones.
- Use **partitioning by business key** if sequential order per `imageId` is needed, with each partition/queue enforcing an appropriate single active consumer rule.
- Consider single active consumer (SAC) if queue-wide ordering is required, while accepting lower throughput; prefetch and redelivery must still be handled carefully.
- Design operations to be **commutative/idempotent** if possible, rather than relying on broker ordering assumptions.

**One queue with multiple consumers does not guarantee per-key ordering**. Strong guarantees require explicit routing, versioning, and commit contracts—not just tuning `prefetch`.

## 11. Retry, Poison Messages, and Dead-Lettering

A worker may fail because the input image does not exist, data fails schema validation, object storage is temporarily unavailable, or the DB times out. If every error requeues immediately, a poison message can loop forever, burning CPU and starving healthy jobs.

| Error type | Example | Action |
|---|---|---|
| **Permanent validation** | Negative width, unparseable payload, `sourceVersion` violates contract | Do not retry infinitely; reject/DLQ and record failure status |
| **Business terminal** | User cancelled the task, image deleted by policy | Record `CANCELLED`/`REJECTED`, typically ack as a valid outcome |
| **Transient infrastructure** | DB timeout, object storage 503 | Retry with bounded budget, backoff + jitter |
| **Resource overload** | Worker overloaded or storage throttling | Reduce concurrency; retry with delay, avoid hot loops |
| **Unknown outcome** | Object upload succeeded but connection died before response | Reconcile key/checksum; idempotent retry |

### 11.1. Configuring Retries with DLQ on Exhaustion

The following example illustrates a **dedicated listener container factory** using stateless retry for synchronous jobs. It can be attached via `@RabbitListener(containerFactory="thumbnailListenerFactory")` instead of the default factory:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ThumbnailRetryConfig {
    @Bean("thumbnailListenerFactory")
    SimpleRabbitListenerContainerFactory thumbnailListenerFactory(
            ConnectionFactory factory) {
        var listenerFactory = new SimpleRabbitListenerContainerFactory();
        listenerFactory.setConnectionFactory(factory);
        listenerFactory.setConcurrentConsumers(2);
        listenerFactory.setMaxConcurrentConsumers(6);
        listenerFactory.setPrefetchCount(1);
        listenerFactory.setDefaultRequeueRejected(false);
        listenerFactory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(3)
                        .backOffOptions(1000, 2.0, 4000)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build());
        return listenerFactory;
    }
}
```

In the corresponding listener, add the attribute:

```java
@RabbitListener(
        id = "thumbnailJobConsumer",
        queues = ThumbnailTopology.QUEUE,
        containerFactory = "thumbnailListenerFactory")
public void onMessage(String json) {
    // Decode and processor.processOnce as in the previous section.
}
```

This is an **alternative configuration** to the default listener in section 7—do not declare a second listener with the same ID. `RetryInterceptorBuilder.stateless().maxAttempts(...)` is the Spring AMQP 3.x API; in newer versions check the Javadoc because the API may use `maxRetries(...)` and express retry counts differently. Tests should verify the **actual total number of invocations**. Stateless retry fits when each attempt manages its own transaction; if the listener participates in an outer transaction that must roll back completely, study **stateful retry** and stable message IDs.

Critical point: `RejectAndDontRequeueRecoverer` throws `AmqpRejectAndDontRequeueException` when retries are exhausted. The container rejects the message **without requeuing**, and the broker dead-letters it **if** the queue has a properly configured DLX/DLQ. Conversely, a recoverer that only logs and **swallows the exception** can cause the message to be acked and never reach the DLQ. For permanent validation errors, classify them in the retry policy so you **do not waste all three attempts**; default Spring Retry may retry permanent exceptions unless a classifier is configured.

### 11.2. Do Not Let Retries "Hot-Loop" the Queue

Two main approaches:

- **In-listener retry** with short wait/backoff: simple, but holds the delivery/consumer and occupied resources.
- **Delayed retry** via retry queues with TTL + DLX or scheduler/outbox: frees the consumer to process other jobs, but requires tracking attempt counts, routing loops, and message ordering.

Never configure a TTL queue that loops messages back to the main queue **indefinitely**. Store attempts/age in metadata or a state store, bound processing lifetime, and route exhausted messages to a DLQ/quarantine. With quorum queues, the broker provides a delivery-limit mechanism depending on configuration/version, but it cannot replace business error classification.

### 11.3. A DLQ Is Not "Done"

A message in the DLQ means normal work **did not finish**. You need a runbook:

1. Classify the error and check whether the payload contains PII/secrets; **never dump raw bodies into logs**.
2. Fix the root cause (schema, permissions, source version, connectivity).
3. Decide to **replay, cancel, or repair state**; replay must preserve `taskId` or record a clear `retryOfTaskId` link.
4. Reconcile the DB/artifact store; verify no duplicates were created.
5. Track DLQ depth/age and alert if tasks wait longer than the SLO.

## 12. End-to-End Reliability: Distinguishing Four Moments

```mermaid
flowchart TD
    A["API receives request"] --> B["DB commits job + outbox"]
    B --> C["Broker confirms publish / not returned"]
    C --> D["RabbitMQ delivers to worker"]
    D --> E["Worker commits durable result"]
    E --> F["Consumer acks"]
    F --> G["API/query status COMPLETED"]
    C -. "not" .-> G
    D -. "not" .-> G
```

| Milestone | What can be concluded | What cannot be concluded yet |
|---|---|---|
| `DB outbox committed` | Processing intent is durably stored in the DB | RabbitMQ has received the job |
| `Publisher confirm ack` and not returned | Broker confirmed the publish on the tracked path | The job has finished running |
| `Delivery to worker` | Consumer received the message to process | Side effects have committed |
| `DB/artifact commit + ack` | Result is durable, delivery is settled | Duplicates can never happen anywhere in the system |

### 12.1. Failure Matrix

| Failure point | Consequence | Safeguard |
|---|---|---|
| API dies after DB commit, before publish | Job sits in outbox, not yet in queue | Relay reads `PENDING` again |
| Broker stores job but confirm is lost | Producer may resend | Preserve `taskId`, idempotent consumer |
| Worker dies before writing output | Unacked delivery may be redelivered | Bounded retries and deadlines |
| Worker writes object but dies before DB commit | Next attempt may rewrite | Deterministic output key, idempotent put, reconciliation |
| Worker commits DB then loses ack | Broker may redeliver | Unique task ID, no-op on duplicate |
| Malformed message | Poison message/loop | Validation, classification, and DLQ |
| Backlog grows faster than throughput | Missed SLO, rising disk usage | Backpressure, controlled autoscaling |
| New worker uses incompatible schema | Old jobs fail after rollout | Schema versioning and backward-compatible consumers |

At-least-once delivery + idempotent processing is usually the realistic target. **Exactly-once business effect** can only be claimed within a specifically guarded side-effect boundary—it cannot be inferred from a RabbitMQ queue or Spring `@RabbitListener` alone.

## 13. Operations: Measuring Performance and Load Control

The goal of a work queue is **completing jobs on time**, not "always keeping the queue at 0 messages." When incoming job rate exceeds processing capacity, the queue grows.

For example, if producers generate **120 jobs/s** while workers only complete **90 jobs/s**, the backlog grows by roughly **30 jobs/s** (ignoring retry/TTL). Adding consumers only helps if the bottleneck has expandable CPU/bandwidth/DB capacity. If downstream is throttling, adding workers can cause even more failures.

| Metric | Meaning | Alert when |
|---|---|---|
| `messages_ready` | Jobs not yet delivered | Growing continuously beyond budget |
| `messages_unacknowledged` | Deliveries handed out but not yet acked by workers | Held too long, rising when processing stalls |
| Consumer count | Number of consumers on the queue | Unexpectedly drops to 0 |
| Queue oldest message age | Age of the oldest unprocessed job | Exceeds SLO, even at low queue depth |
| Job duration p50/p95/p99 | Time to finish a task | Rises when DB/storage bottlenecks |
| Publish confirm nack/timeout/returned | Enqueue path has issues | Any abnormal level |
| Retry attempts + DLQ depth | Failed/poison jobs | Growing steadily or requeue looping |
| Idempotency duplicate count | Redeliveries/republishes blocked | Spikes suddenly after reconnects |
| Outbox pending/oldest age | Intents not yet confirmed by broker | Exceeds recovery threshold |
| Business completion lag | Time from accept to `COMPLETED` | Violates user SLO |

### 13.1. Scaling and Backpressure

- Choose **concurrency** based on CPU, DB connection pool, network, and artifact storage—not queue depth alone.
- Use **low prefetch** for long/variable jobs; increase based on measurements for small, high-throughput jobs.
- When queues fill up, the API must enforce quotas, reject/throttle (`429/503` where appropriate), or buffer durably; do not accumulate millions of futures in memory.
- On Kubernetes, consider autoscalers driven by queue depth/age (e.g., metric-integrated autoscalers), while capping max workers and preventing broker connection storms.
- During rolling deploys, stop accepting new work, wait for in-flight tasks within the grace period, and ack after commit; unacked deliveries can be redelivered by the broker.
- **Kubernetes readiness does not automatically pause `@RabbitListener`**. For consumer-only workers, health/readiness and listener lifecycle must be managed explicitly.

### 13.2. Security Considerations

Never log `getBody()`, arbitrary headers, tokens, or images/PII. Event logs should record **a validated random taskId, queue alias, job type, error code, and elapsedMs**. Messages in the DLQ, payloads in the broker management UI, and trace exports need access control and retention limits. Workers should use least-privilege credentials limited to consuming required queues and publishing results per contract.

## 14. Testing Work Queues: Do Not Just Call the Listener Directly

### 14.1. Unit Tests

With JUnit + Mockito, verify:

- `ThumbnailJob` rejects out-of-bounds width/height and invalid IDs.
- Producer selects the right exchange, routing key, message ID, and content type.
- Listener parses JSON and calls `ThumbnailProcessor.processOnce` exactly once per **single invocation**.
- Processor invokes storage/repository properly; a `taskId` already completed is a no-op; conflicts with the same ID and different payload are detected.
- Permanent failures and transient failures are classified properly.

Unit tests calling `listener.onMessage(json)` **bypass the broker**, so they do not prove routing, consumer competition, retry advice, or DLQ behavior.

### 14.2. Integration Tests with a Real RabbitMQ

Use Testcontainers RabbitMQ with Spring Boot `@ServiceConnection` or `@DynamicPropertySource` (depending on version) and dedicated test queues/exchanges. Key scenarios:

| Test | Action | Passing evidence |
|---|---|---|
| Routing | Publish `ThumbnailJob` to exchange/key | Job is received by one worker via the expected queue |
| Consumer competition | Start at least 2 consumers on the **same queue** and publish multiple jobs | Each `taskId` has only one completed state; do not assert an exact 50/50 split |
| Prefetch | Worker A is slow, Worker B is fast | Measure distribution/unacked, vary prefetch and compare |
| Consumer crash | Kill worker before ack | Job can redeliver and eventually completes idempotently |
| DB commit then lost ack | Block acknowledgement after commit | Redelivery creates no duplicate artifacts/business records |
| Poison message | Publish malformed JSON schema | After retry budget, the exact message enters DLQ without blocking the main queue |
| Publisher return | Use a routing key with no binding | Publisher does not falsely report enqueued even if broker confirms |
| Outbox | Crash relay after broker confirm before DB mark | Resending the same `taskId` does not repeat side effects |
| Rolling deploy | Stop one worker while jobs remain | System safely reprocesses and backlog drains |

**Never write assertions** like "Worker A receives exactly 5, Worker B receives exactly 5" when sending 10 jobs; RabbitMQ does not guarantee exact count fairness, especially when prefetch and job durations vary.

### 14.3. Waiting for Durable Conditions with Awaitility

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;

// Assumes integration test has real repository, publisher, and isolated broker.
String taskId = "3b753f6b-9963-4975-a831-a8a9773693a7";
publisher.publish(job);

await().atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() ->
                assertEquals("COMPLETED", repository.findStatus(taskId)));
```

This is an **illustrative assertion snippet** inside a test with `job`, `publisher`, and `repository` fixtures; it is not standalone JUnit code. Ensure the broker is isolated, queues/DLQs have no stale messages, and listeners are subscribed before publishing. `Thread.sleep(2000)` followed by an assertion is flaky; polling the real business outcome with a timeout is far better.

## 15. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Each worker creates a queue and binds the same key | A job can be **duplicated** to multiple queues | One shared queue for the competing-consumers group |
| Treating "one delivery to one consumer" as exactly-once | Duplicate side effects after lost ack/retry | Stable `taskId`, idempotency at DB/target |
| Using `acknowledge-mode: none` for critical jobs | Broker treats delivery as done before processing | `AUTO` or manual ack after commit |
| Acking before external side effects finish | Worker crash loses the job | Persist durable result before acking |
| Ignoring confirms and returns | Producer reports success even when broker didn't store/route | `CorrelationData` confirms + mandatory returns |
| Retrying validation errors infinitely | Poison-message hot loop starving workers | Retry classifier, budget, and DLQ |
| Recoverer logs and swallows errors | Message gets acked and never reaches DLQ | Choose proper recoverer, test against broker |
| Prefetch too high for long jobs | Slow worker hoards unacked jobs, skewed load | Start low, tune from measurements |
| Adding more workers than DB connections | Shifts bottleneck to DB, increases timeouts | Cap concurrency and size downstream pools |
| Assuming work queue guarantees per-key order | Old version overwrites newer version | Versioning/partitioning/SAC as required |
| Generating a new `taskId` on every retry | Deduplication mechanism stops working | Generate ID at job creation, keep across retries |
| Treating publisher confirm as job `COMPLETED` | Premature business success reporting | Separate `ENQUEUED`/`RUNNING`/`COMPLETED` |
| Ignoring DLQ/backlog and only checking Ready pods | Jobs silently fail over long periods | Metrics for queue age, DLQ, outbox, and business status |

## 16. Implementation Checklist

1. Have you verified the work queue is genuinely **one queue for multiple consumers**, not broadcast?
2. Does the task carry a unique `taskId`, schema version, validation, and reference to immutable source data?
3. Are exchange/queue/binding/DLX/DLQ provisioned consistently with a version/migration policy?
4. Have queue durability/persistence and quorum requirements been chosen according to data SLA?
5. Does the publisher use confirms/returns and an outbox if synchronized with a DB?
6. Does the worker ack after commit and never return success before critical work finishes?
7. Does idempotency guard against both redelivery **and** duplicate publishes, including external side effects?
8. Are retries bounded, distinguishing permanent vs. transient errors without requeue loops, and does the DLQ have access control/retention?
9. Have prefetch, concurrency, replica count, and connection pools been measured under realistic workloads?
10. Is there an ordering or versioning policy when multiple jobs share a business key?
11. Are queue age/ready/unacked, consumer count, confirms/returns, retries/DLQ, and business completion lag observed?
12. Have you tested broker down, worker crash before ack, commit then lost ack, publisher timeout, and rolling deployment?
13. Does the HTTP API return `202` only after durably recording intent per contract and allowing `taskId` queries?
14. When stopping a worker, do unacked tasks have a safe redelivery/reconciliation path without silent loss?

## 17. Exercises and Review Questions

1. An exchange has three queues, each with one consumer. Is this a work queue with three competing consumers? Why or why not?
2. If three workers subscribe to the same queue, is each worker guaranteed to receive exactly 1/3 of the jobs? How does prefetch affect this?
3. When does `AcknowledgeMode.AUTO` ack a message? How does it differ from `NONE`?
4. The producer receives a publisher confirm ack, but the routing key has no binding. How do you detect that the job **did not reach a queue**?
5. Why are durable queues and persistent messages insufficient to prevent job loss right after the API commits the database?
6. Worker A uploaded a thumbnail and crashed before updating the DB. Propose an output key/idempotency scheme so Worker B can retry safely.
7. One worker takes 2 seconds/job and another takes 200 ms/job. With prefetch 1, how can the work split differ from round-robin?
8. Given two jobs `ImageUpdated(v7)` and `ImageUpdated(v8)`, can you guarantee v8 finishes after v7 with multiple consumers? How do you prevent v7 from overwriting v8?
9. When stateless retry exhausts its budget, what is the difference between a recoverer that **swallows the exception** and `RejectAndDontRequeueRecoverer`?
10. Write an integration test against a real RabbitMQ instance to prove that reject-without-requeue routes the exact message to the DLQ, rather than merely verifying that the listener throws an exception.
11. If the broker is unavailable for 10 minutes, queued backlog shifts to the outbox while HTTP still returns `202`—under what conditions is this honest?
12. Propose a dashboard with five metrics sufficient to distinguish "broker recovered" from **"background tasks actually completed."**

## 18. Official References

- [RabbitMQ — Work Queues with Spring AMQP](https://www.rabbitmq.com/tutorials/tutorial-two-spring-amqp): competing consumers, acknowledgement, prefetch/fair dispatch, durability, and persistence.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `@RabbitListener` and the meaning of prefetch.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `concurrency`, `prefetchCount`, ack, requeue, and container properties.
- [Spring AMQP — Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): stateless/stateful retry, recoverer, `RejectAndDontRequeueRecoverer`.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/publisher-confirms-returns.html): `CorrelationData`, `mandatory`, and returned messages.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ack/nack/redelivery mechanisms and publish confirmations.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX and dead-lettering conditions.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): data replication and configurable delivery limits.
- [Spring Boot 4 — JSON](https://docs.spring.io/spring-boot/4.0/reference/features/json.html): Jackson 3/Jackson 2 changes and `JsonMapper` across version upgrades.

**Takeaway:** A **work queue** uses **one shared queue for multiple consumers** to distribute background tasks, allowing APIs to respond early and workers to scale independently. RabbitMQ distributes deliveries rather than guaranteeing single execution: you must use **publisher confirms/returns, post-commit acknowledgement, bounded retries, DLQs, stable `taskId`s, and idempotency**. Evaluate the system by **business completion time**, backlog age, and failure recovery—not merely by consumer count or published message count.
