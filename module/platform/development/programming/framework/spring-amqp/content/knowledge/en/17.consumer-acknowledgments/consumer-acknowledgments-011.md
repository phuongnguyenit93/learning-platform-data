# Consumer Acknowledgement Timeout and Long Processing Times

## 1. A consumer is still running yet RabbitMQ already redelivered the work

With **Spring AMQP**, a producer can send messages via `RabbitTemplate.convertAndSend(...)`; RabbitMQ routes through an **exchange**, **routing key**, and **binding** into a **queue**; and a consumer uses `@RabbitListener` to process and acknowledge (ACK). When a listener method takes several minutes, learners often assume RabbitMQ will wait indefinitely as long as the Java process stays alive. That is **not always true**.

RabbitMQ enforces a **consumer delivery acknowledgement timeout** (often called **consumer timeout** or **ACK timeout**). When an ACK-required delivery is held beyond the broker-configured deadline, the broker can close the channel with a **`PRECONDITION_FAILED`** error. Any unacked deliveries tied to that channel can be returned to the queue for delivery to another consumer. Meanwhile, the original Java thread executing business work may still be running or attempting to commit to the database.

Hypothetical example:

~~~text
09:00  RabbitMQ delivers event evt-1001 to Consumer A.
09:00  Spring @RabbitListener starts generating a large report.
09:30  Delivery is still unacked; broker timeout threshold is exceeded.
09:31  Broker runs timeout sweep and closes A's channel.
09:31  Unacked message can be requeued/redelivered to Consumer B.
09:32  A finishes writing data, yet ACKing on the old channel is no longer valid.
09:33  B may now be processing the exact same evt-1001 again.
~~~

These timestamps are illustrative. Timeout enforcement timing can lag behind the configured threshold because the broker sweeps periodically. The real problem is that **one event can be executed concurrently or sequentially multiple times after channel closure**, not merely "the listener is slow so raise the timeout."

**Key point:**

> ACK timeout is a **RabbitMQ-side consumer protection policy**, not a Spring-imposed Java method execution limit. Upon expiration, the broker can close the channel and redeliver **unacknowledged deliveries**. Therefore, coordinate timeouts, prefetch, transactions, idempotency, and long-running job patterns together.

This lesson belongs to the **Consumer Acknowledgments** chapter of the **Spring AMQP** module; it focuses on consumption timeouts, handling long-running jobs, RabbitMQ/Spring settings, reliable architectural alternatives, and observing failures.

## 2. Distinguishing six commonly confused "timeouts"

Not every timeout relates to consumer ACKs:

| Mechanism | Set / monitored by | What is bounded? | What happens when exceeded? |
| --- | --- | --- | --- |
| **Consumer delivery acknowledgement timeout** | RabbitMQ broker | How long a delivery can await ACK per broker policy. | Broker closes channel and requeues unacked deliveries per queue/channel state. |
| **AMQP heartbeat timeout** | Client and broker | Detects connections no longer exchanging timely heartbeats/traffic. | Connection is treated as dead and closed. |
| **Connection timeout** | RabbitMQ client / Spring config | Time allowed to establish TCP/AMQP connection. | Producer/consumer fails to open connection in time. |
| **Business/DB/API timeout** | Application and downstream services | Bounds queries, HTTP calls, or transactions. | Exception in listener, rollback/retry per app code. |
| **Publisher confirm timeout** | Producer app, if a deadline is set | Wait time for broker confirmation of a publish. | Producer doesn't know publish outcome; must reconcile/retry safely. |
| **Message TTL** | RabbitMQ queue/message policy | How long a message may sit in a queue before expiring. | Can expire/dead-letter; **not** a consumer ACK deadline. |

**Common trap:** a consumer runs a 40-minute job while the connection exchanges heartbeats steadily. Heartbeats only show the connection is alive—they **do not renew the ACK deadline** for an already-delivered message. If consumer timeout is 30 minutes, the channel still closes despite healthy heartbeats.

Conversely, a fast listener may still fail to ACK in time if code uses **manual ACK**, batch ACKs, long-held transactions, or forgets to acknowledge. The broker cannot tell Java logic "finished"; it only knows **whether the ACK frame reached the channel**.

## 3. Ready, Unacknowledged, ACK, and Redelivery

### 3.1. Message lifecycle with acknowledgements

~~~mermaid
flowchart TD
    P["RabbitTemplate publish"]
    X["Exchange + binding"]
    Q["Queue: READY"]
    U["Delivery: UNACKNOWLEDGED"]
    L["@RabbitListener processing"]
    DB["Database / side effect"]
    ACK["Consumer ACK"]
    TIME{"Exceeded consumer ACK timeout?"}
    CLOSE["Broker closes channel<br/>PRECONDITION_FAILED"]
    RE["Requeue / redelivery<br/>of unacked deliveries"]
    DL["Reject / dead-letter<br/>per policy"]
    P --> X --> Q --> U --> L --> DB --> ACK
    U --> TIME
    TIME -- "Yes" --> CLOSE --> RE --> Q
    L -. "Reject without requeue" .-> DL
~~~

Conceptual diagram, not an exact frame schedule for every listener variant. ACK and timeout can **race**: if the broker hasn't processed the ACK before closing the channel, the client must never assume the message was settled.

| Term | Meaning |
| --- | --- |
| **Messages Ready** | Messages in the queue ready for delivery. |
| **Messages Unacknowledged** | Deliveries sent for which the broker hasn't received final ACK/NACK settlement. |
| **Consumer ACK** | Consumer confirms one or more deliveries on a channel. |
| **Consumer NACK/Reject** | Consumer refuses a delivery, optionally requesting requeue or dead-lettering per config. |
| **Redelivery** | RabbitMQ can resend unacked messages after connection/channel loss or requeue. |
| **Delivery tag** | Per-channel delivery identifier for ACK/NACK, not a logical event ID. |

**Ready dropping does not mean work completed.** With `prefetch=20`, the broker can push 20 deliveries to a consumer even though the listener processes sequentially; all 20 start ticking toward the broker's ACK deadline, including deliveries whose method invocation hasn't even begun.

### 3.2. Channel closure affects other deliveries too

When the broker closes a channel due to an acknowledgement timeout, the blast radius isn't limited to **the first slow message**. **All remaining unacknowledged deliveries on that channel** must be returned for redelivery, amplifying workload and duplicate risk. When a consumer shares a channel across multiple deliveries, the impact spans beyond a single job.

This is why you must evaluate **prefetch** alongside processing duration, rather than looking only at one job's runtime.

## 4. How does RabbitMQ consumer acknowledgement timeout work?

### 4.1. Broker sweeps deliveries awaiting ACK too long

In RabbitMQ, this mechanism protects the broker against consumers taking messages yet **never acknowledging them for too long**, especially when unacked deliveries pin queue resources or stall progress. The broker checks timeouts periodically; modern RabbitMQ documentation describes sweeps roughly **every minute**, so channel closure can happen **after** the nominal deadline rather than to the exact millisecond.

When triggered, a common broker log entry looks like:

~~~text
PRECONDITION_FAILED - delivery acknowledgement on channel ... timed out.
Timeout value used: 1800000 ms.
~~~

Exact wording varies by version and context. The broker may log consumer/channel, delivery tag, and elapsed wait; the Spring AMQP client may report `ShutdownSignalException`, channel shutdown, or related exceptions. **Read both RabbitMQ broker logs and client logs from the same timestamp**, rather than guessing from a wrapper exception alone.

### 4.2. Default values and configuration scope

In many recent RabbitMQ releases, the published default threshold is **30 minutes (1,800,000 ms)** unless overridden. However, **defaults, where overrides apply, and supported queue types vary across RabbitMQ versions**. Check your running broker's configuration before choosing production limits.

**Broker-wide** configuration example in `rabbitmq.conf`:

~~~ini
# RabbitMQ broker configuration; unit: milliseconds.
consumer_timeout = 1800000
~~~

Example **5-minute** threshold for a lab (use only where adjustment is permitted):

~~~ini
consumer_timeout = 300000
~~~

**Never set 10 seconds expecting the broker to close channels at exact 10 seconds.** RabbitMQ sweeps periodically, and ultra-low values are unsuitable or unsupported in many versions; docs recommend not going below a few minutes. Conversely, overly huge thresholds mask hung consumers and leave unacked messages stranded.

Some versions support **per-queue** timeouts via the `consumer-timeout` policy or `x-consumer-timeout` queue argument. Applicable syntax and support across **classic/quorum queues** depend on RabbitMQ version; never assume identical behavior across all RabbitMQ environments.

### 4.3. There is no "ACK heartbeat" to extend a delivery

In AMQP 0-9-1, a message ACK **confirms delivery completion**, not "I'm still working, give me 5 more minutes." **AMQP connection heartbeats**, progress logs, or writing `lastProgressAt` to a DB **never extend the consumer acknowledgement timeout**.

Never call `basicAck` before work finishes just to dodge a timeout—unless you explicitly designed a **durable work handoff** to another system where ACK accurately means responsibility was accepted.

## 5. The ACK clock starts before the listener method finishes

A common misconception is that the timer begins when code calls `processOrder()`. In reality, RabbitMQ tracks **unacknowledged deliveries**, meaning wait time includes:

- Time after the broker delivered the message while it sits buffered in the client/container due to prefetch.
- Time the `@RabbitListener` method runs.
- Time spent in synchronous retries inside the method/advice.
- Time waiting on DB commits, outbound HTTP calls, or locks.
- Time ACKs are delayed by batch acknowledgement.

### 5.1. Example where prefetch brings queued messages near timeout before running

Suppose:

~~~text
RabbitMQ consumer timeout: 30 minutes
prefetch: 4
consumer concurrency: 1
each message takes 10 minutes to process
container processes deliveries sequentially:

T0: broker delivers m1, m2, m3, m4 (all unacked).
T0–T10: processes m1 -> ACK.
T10–T20: processes m2 -> ACK.
T20–T30: processes m3 -> ACK.
T30+: m4 barely starts or is about to start processing.
~~~

**m4 has already been delivered for roughly 30 minutes even though m4's method barely started**. Exactly when the broker closes the channel depends on version, sweep interval, and ACK timing, yet this shows why `prefetch=4` is dangerous for 10-minute jobs.

Lowering to `prefetch=1` stops the consumer from pre-buffering three extra messages; the broker pushes the next job only after the previous one ACKs. That **cuts down deliveries ticking on the clock**, yet still **cannot save a single job that itself exceeds the timeout**.

### 5.2. Estimation for budgeting

A rough formula for a sequentially processing consumer:

\[
\text{Wait time of the } k\text{-th delivery}
\approx \sum_{i=1}^{k-1} t_i + t_k + t_{\text{ACK}}
\]

Here `t_i` is the processing duration of each earlier delivery and `t_ACK` is the delay until the broker receives ACK. When prefetch is large enough to deliver `k` messages upfront, the **time waiting behind preceding jobs** becomes substantial.

This is only an **estimation model**: when RabbitMQ dispatches deliveries, concurrency, client buffering, prefetch policies, ACK batching, and queue types all alter actual outcomes. Never treat this sum as an exact prediction of when the broker closes the channel.

## 6. Spring AUTO, MANUAL, and NONE: when is ACK actually sent?

### 6.1. Comparing modes

| `AcknowledgeMode` | When is ACK sent? | Relationship to consumer timeout |
| --- | --- | --- |
| **AUTO** | Spring listener container typically ACKs after method completes **successfully**, per batching/transaction settings. | Slow methods or transactions can exceed broker ACK timeout. |
| **MANUAL** | App code or delegated component calls `basicAck/basicNack/basicReject`. | Forgetting ACK, late ACK, or un-ACKed background work keeps deliveries unacked. |
| **NONE** | Broker consumes in auto-ack mode; waits for no manual ACK post-processing. | Lacks the same unacked/timeout ACK behavior as AUTO/MANUAL, yet risks losing messages on failure. |

`spring.rabbitmq.listener.simple.acknowledge-mode: auto` is **Spring container AUTO**, not AMQP's `autoAck=true`. With AUTO, if a method throws an exception, the container decides reject/requeue per error handling; with NONE, the broker considers the delivery accepted on dispatch without waiting for method success.

### 6.2. Why does MANUAL carry higher risk on long jobs?

With MANUAL enabled, a single forgotten `basicAck` leaves a delivery unacked even after business work finished. Once unacked hits prefetch, the broker stops delivering more; once consumer timeout fires, the broker closes the channel. Frequent causes:

- A `return` branch skips ACK/NACK.
- Catching an exception only to log, without notifying the broker.
- Offloading to `CompletableFuture.runAsync(...)` and returning while nobody handles ACK.
- Using a raw `Channel` after the thread/channel closed.
- Double ACKing or ACKing a delivery tag on the wrong channel.

Manual ACK is useful when complex control is required, yet unless explicitly needed, **AUTO with clear transaction boundaries** is simpler and safer operationally.

### 6.3. Async listeners don't automatically extend the deadline

Spring AMQP supports several **asynchronous return types** on `@RabbitListener` with version-appropriate ACK coordination. When using `CompletableFuture`, `Mono`, or another async API, read your Spring AMQP version's contract and verify **ACK happens only when the real task completes**. Never assume returning a future immediately means the broker received an ACK.

If the future takes 45 minutes while the broker timeout is 30 minutes, timeout risk remains. Switching to an async API only frees the listener thread—**it never extends the ACK deadline**.

## 7. Spring Boot configuration to regulate delivery hold times

Example for **Spring Boot 3.x / Spring AMQP 3.x**, Java 17+, RabbitMQ AMQP 0-9-1:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
~~~

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    requested-heartbeat: 30s
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 1
        concurrency: 2
        max-concurrency: 4
~~~

Here:

- `prefetch=1` minimizes messages held per consumer prior to ACK, suited for **testing** long tasks.
- `concurrency=2` starts two consumers; `max-concurrency=4` lets the Simple container scale under load if scaling conditions are met.
- `acknowledge-mode=auto` makes the container ACK after the listener succeeds.
- `requested-heartbeat=30s` adjusts **AMQP heartbeat** only—it does not extend the ACK timeout.

**There is no universal Spring Boot property `spring.rabbitmq.listener.simple.consumer-timeout` to change RabbitMQ's broker ACK timeout.** Acknowledgement timeout is controlled on the broker; configure it in `rabbitmq.conf` or via policies/queue arguments supported by your RabbitMQ version.

`guest/guest` is strictly for local RabbitMQ demos; production requires dedicated users/vhosts, least-privilege permissions, TLS, and secret management.

### 7.1. Simple vs. Direct listener containers

Spring AMQP offers `SimpleMessageListenerContainer` and `DirectMessageListenerContainer`. They differ in threading model, consumer management, and concurrency settings.

In Spring Boot, Direct container example:

~~~yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        acknowledge-mode: auto
        prefetch: 1
        consumers-per-queue: 2
~~~

This is an **alternative** to the Simple block above—do not combine both expecting them to merge. Whether choosing Simple or Direct, if a consumer ACKs later than broker policy allows, the channel still closes. Switching container types will not fix overly long jobs.

### 7.2. Does raising concurrency solve timeouts?

If many messages wait in the queue and individual jobs are independent, adding consumers cuts how long messages wait **before dispatch**. However:

- It will not shrink a single 40-minute job below a 30-minute timeout.
- It adds load on DBs, CPUs, downstreams, and increases potential unacked volume.
- With large prefetch, each consumer still holds many deliveries ticking toward ACK timeout.
- For jobs needing ordering, raising concurrency can scramble completion order relative to publish order.

Tune **prefetch, concurrency, and business execution** as three separate levers driven by metrics instead of cranking everything up at once.

## 8. Declaring exchange, queue, and test consumer

### 8.1. Minimal topology

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LongJobTopology {
    public static final String EXCHANGE = "jobs.events";
    public static final String QUEUE = "jobs.requested.q";
    public static final String ROUTING_KEY = "job.requested";

    @Bean
    DirectExchange jobsExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue jobsQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding jobsBinding(Queue jobsQueue, DirectExchange jobsExchange) {
        return BindingBuilder.bind(jobsQueue)
                .to(jobsExchange)
                .with(ROUTING_KEY);
    }
}
~~~

When `RabbitAdmin` is configured properly, Spring declares queues, exchanges, and bindings. A durable queue ensures **the queue definition** survives restarts under supported conditions; message durability also depends on delivery mode, confirms, queue type, replication, and failure modes.

### 8.2. Producer sending a stable `jobId`

~~~java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class LongJobPublisher {
    private final RabbitTemplate rabbitTemplate;

    public LongJobPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String jobId) {
        rabbitTemplate.convertAndSend(
                LongJobTopology.EXCHANGE,
                LongJobTopology.ROUTING_KEY,
                jobId,
                message -> {
                    message.getMessageProperties().setMessageId(jobId);
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                }
        );
    }
}
~~~

Keep **`jobId` unchanged** when retrying the same logical job. To confirm the broker accepted and routed the message, combine **publisher confirms** and **mandatory returns**; `convertAndSend` returning without throwing never proves a consumer processed it.

### 8.3. Illustrative slow listener

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SlowJobListener {

    @RabbitListener(queues = LongJobTopology.QUEUE)
    public void handle(String jobId) throws InterruptedException {
        // FOR LAB ONLY: simulates a long-running task.
        Thread.sleep(6 * 60 * 1_000L);
        System.out.println("Finished job " + jobId);
    }
}
~~~

If broker/queue timeout is set around 5 minutes in a supporting test setup, a listener sleeping 6 minutes can trigger broker channel closure **before the container ACKs**. Exact timeout detection is not accurate to the second, so verify outcomes via **broker logs, channel status, and redelivery** rather than a single exception.

**Never use `Thread.sleep` for real job processing**; this snippet is strictly for simulation. For genuinely long work, follow the architectures in sections 10–11.

## 9. Per-queue timeout configuration: only where version supports it

Some RabbitMQ releases support the `x-consumer-timeout` queue argument. Illustrative Spring example:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;

// Use ONLY as a replacement for jobsQueue() in section 8 in compatible labs.
@Bean
Queue jobsQueueWithTimeout() {
    return QueueBuilder.durable(LongJobTopology.QUEUE)
            .withArgument("x-consumer-timeout", 300_000)
            .build();
}
~~~

**Never register two `Queue` beans with the same name and different arguments simultaneously.** This is an **alternative** to section 8's queue definition and applies only when your RabbitMQ version and queue type support the argument. Some environments allow setting timeouts via policies, which is cleaner across many queues. Certain versions restrict policy support by queue type.

If the queue already exists with different arguments, declaring an inequivalent queue triggers **`406 PRECONDITION_FAILED`**. Never delete a production queue holding messages just to change its timeout; plan policy updates or migrations with backups.

The following is a global broker config, **not something to put in Spring Boot's `application.yml`**:

~~~ini
# rabbitmq.conf - change per broker operational policy
consumer_timeout = 300000
~~~

**Rule:** change the timeout **where RabbitMQ actually reads it** and verify effective config/logs on the broker; never assume editing Java YAML alters broker thresholds.

## 10. Three ways to handle long-running tasks

### 10.1. Approach A: optimize the job to finish and ACK within the threshold

If normal work takes seconds yet occasionally stretches into minutes:

- Hunt bottlenecks in DB queries, downstream HTTP, lock contention, or file I/O.
- Set explicit timeouts on every dependency to avoid indefinite hangs.
- Lower prefetch to minimize pre-delivered messages waiting to start.
- Consider raising concurrency if CPU/DB have headroom and jobs are independent.
- Split oversized jobs into smaller steps with separate event IDs if domain semantics allow.

Pros: keeps the simple "ACK only after listener finishes" contract. Cons: if a job is inherently longer than safe limits, micro-tuning won't solve it.

### 10.2. Approach B: raise consumer timeout in a controlled way

Raising the timeout can fit if:

- The job genuinely needs the message kept unacked during processing.
- Maximum runtime is known and bounded.
- Your broker, queue type, and cluster tolerate extended unacked durations.
- Monitoring exists for hung jobs, memory, and consumer crashes.

However, **raising timeout doesn't make jobs run faster**, doesn't prevent redelivery on connection loss, and leaves messages stuck longer if a consumer truly hangs. Never set huge thresholds or disable protections without equivalent monitoring and recovery.

When raising the deadline, base it on **delivery-to-ACK duration**—including prefetch wait, retries, DB commit, and headroom—not just average method execution time.

### 10.3. Approach C: ACK after durably handing off the job

For jobs taking tens of minutes or hours, a better architecture is **having the listener receive the request and persist it into a durable inbox/job table**. Once the DB transaction commits, the listener returns so the container ACKs; a separate background worker runs the long job and updates status.

~~~mermaid
sequenceDiagram
    autonumber
    participant P as RabbitTemplate Producer
    participant Q as RabbitMQ Queue
    participant L as Intake @RabbitListener
    participant DB as Job Inbox DB
    participant W as Background Job Worker
    P->>Q: publish jobId
    Q->>L: deliver jobId
    L->>DB: transaction insert-if-absent(jobId, PENDING)
    DB-->>L: COMMIT
    L-->>Q: Consumer ACK via Spring AUTO
    W->>DB: Claim PENDING job
    W->>W: Run long work, save checkpoints
    W->>DB: DONE / RETRYABLE / FAILED
~~~

The crux: **ACK here means "durably accepted responsibility into the persistent work store,"** **not** "final business execution completed." This is safe only if:

1. The internal database/store commits **durably** before the listener returns normally.
2. Job workers have crash recovery for `PENDING/RUNNING` jobs, such as table leases and timeouts.
3. `jobId` is unique and inserts are idempotent so redeliveries never spawn two logical jobs.
4. Job workers implement their own retry/backoff, terminal failure states, and alerting.
5. Users/APIs distinguish **ACCEPTED** from **COMPLETED**.

**Never substitute this with calling `executor.submit(...)` and ACKing immediately.** An in-memory thread pool/queue loses all queued jobs on JVM death while RabbitMQ already deleted the ACKed deliveries.

## 11. Spring example: persisting to a job inbox before ACK

### 11.1. Listener keeping delivery hold time short

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class JobIntakeListener {
    private final JobInboxService jobInbox;

    public JobIntakeListener(JobInboxService jobInbox) {
        this.jobInbox = jobInbox;
    }

    @RabbitListener(queues = LongJobTopology.QUEUE)
    public void accept(String jobId) {
        // Must COMMIT durably before returning normally.
        jobInbox.persistIfAbsent(jobId);
        // With Spring container AUTO, ACK occurs after success.
    }
}
~~~

### 11.2. Transaction and deduplication lock

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class JobInboxService {
    private final JobRepository repository;

    public JobInboxService(JobRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void persistIfAbsent(String jobId) {
        // Repository must run INSERT ... ON CONFLICT DO NOTHING
        // or an equivalent atomic unique-constraint check.
        repository.insertPendingIfAbsent(jobId);
    }
}
~~~

`JobRepository` is a database-layer abstraction left unimplemented here because SQL/ORM choices vary by project. Example PostgreSQL schema:

~~~sql
CREATE TABLE jobs (
    job_id       VARCHAR(100) PRIMARY KEY,
    status       VARCHAR(30) NOT NULL,
    attempts     INTEGER NOT NULL DEFAULT 0,
    lease_until  TIMESTAMPTZ,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Pseudocode SQL used by repository inside transaction:
INSERT INTO jobs(job_id, status)
VALUES (:job_id, 'PENDING')
ON CONFLICT (job_id) DO NOTHING;
~~~

Once the unique `job_id` row is persisted (or confirmed already present), `JobIntakeListener` returns and the AUTO container ACKs. If the DB fails before commit, the method throws and the container **does not ACK as successful**.

To avoid losing work, a separate worker polls `PENDING` jobs, claims them via transaction/lease, executes them, and marks them `DONE`. Recovery must reclaim `RUNNING` jobs if a worker dies, rather than holding jobs solely in executor RAM.

**Note:** do not enable `SlowJobListener` and `JobIntakeListener` simultaneously on the same queue in a lab when evaluating one model; both will compete for messages.

### 11.3. Short ACK window while business runtime stays long

With the inbox design:

~~~text
RabbitMQ delivery -> DB insert/commit -> ACK (typically fast)
                               |
                               v
                     Job worker executes long task
                               |
                           DONE/FAILED
~~~

This **shifts the responsibility boundary** rather than "cheating" the broker timeout. The system needs an explicit contract that ACK means the request was durably persisted for later completion. If a caller needs a synchronous "finished" signal, poll job status instead of inferring completion from consumer ACK.

## 12. Manual ACK: acknowledge after commit, never twice

When direct control is needed, define a `SimpleRabbitListenerContainerFactory` with `AcknowledgeMode.MANUAL`:

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ManualAckConfig {
    @Bean
    SimpleRabbitListenerContainerFactory jobsManualAckFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(1);
        factory.setConcurrentConsumers(1);
        return factory;
    }
}
~~~

Lab-only listener example:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class ManualJobIntakeListener {
    private final JobInboxService jobInbox;

    public ManualJobIntakeListener(JobInboxService jobInbox) {
        this.jobInbox = jobInbox;
    }

    @RabbitListener(
            queues = LongJobTopology.QUEUE,
            containerFactory = "jobsManualAckFactory")
    public void accept(
            String jobId,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
            throws IOException {

        try {
            jobInbox.persistIfAbsent(jobId); // Transaction COMMITTED on return.
        } catch (RuntimeException dbFailure) {
            // Lab choice only. Production needs retry/backoff,
            // never infinite requeue on permanent errors.
            channel.basicNack(deliveryTag, false, true);
            return;
        }

        channel.basicAck(deliveryTag, false);
    }
}
~~~

**Do not enable sample listeners simultaneously** on the same queue when testing individual ACK modes. In the code above, if `basicAck` fails because the channel already closed, never resend ACK on a different channel with the old delivery tag.

Rules to obey:

- `deliveryTag` is meaningful **only on the current channel**; distinct from `jobId/messageId`.
- `basicAck(deliveryTag, false)` ACKs one delivery; `multiple=true` can ACK multiple deliveries and requires extreme care under async processing.
- Never ACK or NACK the same delivery **twice**; RabbitMQ can return `PRECONDITION_FAILED - unknown delivery tag` and close the channel.
- If ACK is lost due to a dropped connection, the message can redeliver. `JobInboxService.persistIfAbsent` must be idempotent.
- A database transaction is not automatically atomic with a RabbitMQ ACK; commit-then-ACK still leaves a redelivery window.

Unless special manual control is required, **AUTO with a clear transactional service** carries lower operational risk.

## 13. Why high prefetch and batch ACK can trigger timeouts sooner

### 13.1. Prefetch holds multiple deliveries concurrently

With high prefetch, the broker pushes many messages before the method handles each one. Messages waiting inside the client/container are already ticking toward the ACK deadline. Thus, even a job that hasn't started running yet can trigger a channel timeout.

Lowering prefetch **reduces unstarted deliveries sitting outside the queue** and shrinks the requeue blast radius if a channel closes. Still, prefetch=1 won't help if a single job exceeds the timeout by itself.

### 13.2. Batch acknowledgement delays ACK

On certain containers, `batchSize` or `messagesPerAck` batches ACKs together:

~~~text
Method processes m1 successfully.
Container waits for more messages to send a batch ACK.
m1 remains Unacknowledged until the broker receives the ACK.
~~~

If jobs run long or traffic is sparse, delayed ACKs interact with consumer timeouts. Do not confuse **ACK batching** with batch-payload listeners; the two have different semantics. In Spring AMQP, batch settings can cause the framework to adjust prefetch to satisfy batch counts; inspect the live factory rather than reading YAML alone.

### 13.3. In-listener retries stretch a single delivery

Suppose a DB query times out after 4 minutes and the listener retries three times with backoff within the same delivery. Total hold time exceeds 12 minutes even though a single attempt normally finishes under 5 minutes.

| Retry style | Source delivery stays unacked? | Consequence |
| --- | --- | --- |
| Synchronous retry in method/advice | Usually **yes**, until listener exits/ACKs/NACKs. | Extends unacked hold time; risks hitting timeout. |
| NACK `requeue=true` | Old delivery ends; broker can redeliver. | Risks tight hot loop on permanent errors. |
| Reject without requeue + DLX | Old delivery ends; message goes to DLQ/retry topology. | Requires valid DLX/binding and monitoring. |
| Durable handoff to job table then ACK | Delivery ACKs right after inbox commit. | Job worker needs its own timeouts/retries/checkpoints and idempotency. |

**Never use infinite RabbitMQ immediate requeue as a substitute for handling timeouts.** Consumers get overwhelmed by the same poison message and repeatedly trigger channel errors.

## 14. When the channel closes: how errors impact Spring

### 14.1. Do not equate broker errors with listener exceptions

When RabbitMQ detects a timeout and closes the channel:

- Broker logs record `PRECONDITION_FAILED` with **delivery acknowledgement timed out**.
- The Java client sees channel shutdown; the listener container logs warnings, handles recovery/cancellation, and recreates the consumer/channel per connection/config state.
- Unacked deliveries on that channel can requeue/redeliver.
- The running Java method is not automatically interrupted immediately. When it finishes later, ACKing on the old channel fails.

**Never assume that just because Spring recreates the consumer, the old message ran exactly once.** Maintain idempotency and monitor DB state.

### 14.2. Different `PRECONDITION_FAILED` errors are not the same

| Broker error | Cause |
| --- | --- |
| `PRECONDITION_FAILED - delivery acknowledgement ... timed out` | An unacked delivery exceeded the consumer timeout. |
| `PRECONDITION_FAILED - unknown delivery tag` | App ACKed/NACKed an invalid delivery tag on the channel (e.g., double ACK or wrong channel). |
| `PRECONDITION_FAILED - inequivalent arg ...` | App redeclared a queue/exchange with mismatched properties/arguments. |

All three can close the channel, yet each needs **a different fix**. Never raise consumer timeout to treat double ACKs or mismatched queue declarations.

### 14.3. Should you increase the network heartbeat?

**No**, if the root cause is consumer acknowledgement timeout. Heartbeats and ACKs operate at different layers. Heartbeats check whether the connection is alive; they give the broker no proof that business processing finished.

If the network is actually dropping, then heartbeat/connection recovery is the right focus; yet raising heartbeats too high delays detecting dead connections. Identify **the exact error in broker logs** before changing settings.

## 15. Production observability and alerting

### 15.1. Metrics to watch

| Metric | Question answered |
| --- | --- |
| `messages_ready` | How many messages await dispatch? |
| `messages_unacknowledged` | How many deliveries await consumer ACK? |
| Consumer count | How many consumers are active; are they flapping/reconnecting? |
| Delivery/ACK rate | Are deliveries getting acknowledged steadily? |
| Redelivery rate | Are messages resending due to errors or consumer restarts? |
| `listener_processing_duration` p50/p95/p99 | Is method runtime approaching the timeout? |
| **Delivery-to-ACK latency** (if instrumented) | Covers prefetch wait, retries, commit, and ACK. |
| Channel shutdown reason | Any `PRECONDITION_FAILED` from ACK timeout? |
| DLQ depth | Are poison messages or failed jobs piling up for triage? |
| Job inbox pending/running age | In handoff architectures, are jobs stuck after RabbitMQ already ACKed? |
| DB pool, CPU, heap/GC, downstream latency | Where does long processing time originate? |

**Note:** `listener_processing_duration` measures only method execution; the broker starts its clock from **delivery**, especially with large prefetch. Never assume method duration equals delivery-to-ACK latency. To alert near the threshold, instrument receipt/dispatch and ACK timing per container capabilities and correlate against broker metrics.

### 15.2. RabbitMQ Management UI and CLI

In Management UI, watch queue **Ready**, **Unacked**, **Total**, consumers, and rates. Inspect connections/channels to spot consumers reconnecting repeatedly. Example admin commands:

~~~bash
# How many messages are ready/unacked on queues?
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# View consumer details and QoS parameters per broker version.
rabbitmqctl list_consumers -p /

# Check connection state and channel counts.
rabbitmqctl list_connections -p / name state channels
~~~

Run these only where you hold RabbitMQ admin permissions. Column syntax varies across versions; use `rabbitmqctl help <command>` and broker logs to confirm exact ACK timeouts. Never poll the CLI continuously from Java instances as production telemetry; integrate Management API/Prometheus and Micrometer instead.

### 15.3. Classifying situations by symptoms

| Symptom | Suspected cause | Remediation |
| --- | --- | --- |
| High Unacked, low ACK rate | Slow listener, retries, missed manual ACK, or batch ACK. | Measure processing/DB latency, audit ACK path and prefetch. |
| Broker logs show acknowledgement timed out | Delivery held past broker deadline. | Check effective timeout, delivery-to-ACK latency, and prefetch count. |
| Consumer reconnects repeatedly, duplicate jobs | Channel closing, unacked requeuing. | Identify shutdown reason and verify idempotency. |
| Job takes longer than timeout even with prefetch=1 | Single task exceeds limit. | Split job, hand off to durable inbox, or raise timeout carefully. |
| Changed heartbeat yet ACK timeout persists | Wrong layer configured. | Fix job/ACK policy or broker consumer timeout. |
| Method completes yet Unacked never drops | Batch/manual ACK unsent, channel lost, or ACK failed. | Check container mode, ACK logs, and channel shutdowns. |
| Low Ready, very high Unacked | Many deliveries pushed ahead, awaiting processing. | Lower prefetch, measure true backlog and completion rate. |
| Inbox ACKed yet job stuck `RUNNING` | Internal worker hung; RabbitMQ no longer tracks that job. | Add leases/recovery/checkpoints and job-table alerts. |

## 16. Verifiable hands-on lab

Run on local RabbitMQ or a dedicated test environment—never alter timeouts or kill consumers in production.

| Step | Action | Expected observation |
| --- | --- | --- |
| 1 | Declare `jobs.events`, `jobs.requested.q`, and binding; start AUTO consumer. | Queue/consumer exist; short messages process and ACK normally. |
| 2 | Record the effective consumer timeout on the broker. | Know exact active limit and config source; don't guess from Spring YAML. |
| 3 | Set a ~5-minute lab timeout using a method supported by your RabbitMQ version. | Broker logs/config confirm threshold; never use a few-second timeout. |
| 4 | Use section 8's slow listener and publish a job. | Once delivery exceeds threshold, observe channel shutdown with `PRECONDITION_FAILED` and redelivery. |
| 5 | Compare `prefetch=1` vs. `prefetch=4` across several long jobs. | Unacked counts and wait times for trailing deliveries differ. |
| 6 | Enable manual ACK in an alternate listener; intentionally skip ACK on a test message. | Unacked stays held, consumer stalls at prefetch, then broker closes channel at deadline. |
| 7 | Compare RabbitMQ logs and Spring logs at matching timestamps. | Distinguish ACK timeout from `unknown delivery tag` and connection heartbeat loss. |
| 8 | Implement inbox pattern `JobIntakeListener` + DB transaction + standalone worker. | RabbitMQ ACKs right after inbox commit; long job continues tracked in DB. |
| 9 | Kill the job worker after the listener already ACKed. | `PENDING`/`RUNNING` job recovers via DB lease; not lost when RAM clears. |
| 10 | Republish the same `jobId` so consumer receives a duplicate. | Unique `jobId` enforces idempotency; never creates two logical jobs. |
| 11 | Simulate DB timeout before inbox commit. | Listener does not ACK as success; delivery follows retry/requeue/DLQ policy. |

### Result logging template

~~~text
Spring Boot / Spring AMQP version:
RabbitMQ version / queue type:
Actual broker consumer_timeout:
Queue-level timeout/policy supported?:
Listener container: SIMPLE / DIRECT
ACK mode: AUTO / MANUAL / NONE
Configured prefetch / active consumers:
Job processing time p50/p95/p99:
Delivery-to-ACK latency (if measured):
Messages Ready / Unacknowledged:
Channel shutdown reason:
Redelivery count / rate:
DB transaction status:
Event/job ID preserved across retry?:
Idempotency outcome:
Inbox persisted before ACK?:
Job recovery after worker crash?:
DLQ depth:
~~~

**Must note:** the broker sweeps timeouts periodically, so a test job barely crossing the threshold may not close the channel immediately. Rely on broker logs, effective timeout values, ACK progress, and redelivery state rather than extrapolating from method finish times alone.

## 17. Common misconceptions

**"An active connection heartbeat means deliveries cannot time out."** False. Heartbeats and acknowledgement timeouts are two separate mechanisms.

**"Spring AUTO ACKs as soon as `@RabbitListener` starts."** False. The container normally ACKs after the method completes successfully per ACK configuration.

**"Prefetch=1 guarantees zero ACK timeouts."** False. A single job running longer than the timeout still trips it.

**"Prefetch=10 means only one delivery's ACK clock is ticking."** False. Multiple deliveries have already been pushed and remain unacked, including those waiting client-side.

**"Only the timed-out message is affected when the channel closes."** False. All other unacked deliveries on that channel can also be returned for redelivery.

**"Raising consumer timeout is the only way to run multi-hour jobs."** False. Split jobs or persist durably to an inbox/job table before ACKing, letting a dedicated worker manage duration and recovery.

**"ACKing right after `executor.submit` guarantees jobs aren't lost."** False. An in-memory executor vanishes on process crash; only ACK early after a **durable handoff**.

**"Consumer timeout works just like TTL."** False. TTL and ACK timeout govern completely different message states and deadlines.

**"ACKing first then updating the DB is still exactly-once."** False. ACKing before DB commit loses messages if the DB fails; committing before ACK risks redelivery and requires idempotency.

**"Publisher confirms verify the consumer ACKed."** False. Publisher confirms cover broker publish acceptance only, not consumer completion.

**"Seeing `PRECONDITION_FAILED` always means consumer timeout."** False. Unknown delivery tags or inequivalent queue argument redeclarations also trigger `PRECONDITION_FAILED`.

## 18. Self-check questions

**Question 1.** A consumer runs a 40-minute job while the broker consumer timeout is 30 minutes. Do steady heartbeats stop the channel from closing?

**Answer:** No. Heartbeats verify connection liveness, whereas consumer ACK timeout tracks unacknowledged deliveries.

**Question 2.** Why can `prefetch=4` hurt the fourth message even if its method hasn't run yet?

**Answer:** The broker pushed all four deliveries upfront; the fourth sits unacked waiting behind earlier jobs, so its delivery-to-ACK time includes all that queue wait.

**Question 3.** When a channel closes due to ACK timeout, can you simply ACK the old delivery on a new channel using the old delivery tag?

**Answer:** No. Delivery tags are **channel-scoped**. The consumer must handle the broker's redelivered message with its new tag and enforce idempotency.

**Question 4.** Why won't raising `spring.rabbitmq.requested-heartbeat` fix consumer ACK timeout errors?

**Answer:** Because heartbeat timeout and acknowledgement timeout are separate mechanisms. You must adjust delivery hold time, processing architecture, or broker timeout settings.

**Question 5.** If the inbox commits a job and the listener ACKs while a worker spends 2 hours running the job, is this design valid?

**Answer:** It can be valid **if** ACK denotes durable handoff, workers implement leases/crash recovery, and duplicates are deduplicated by job ID. Never rely on an in-memory executor alone.

**Question 6.** Is Spring `AcknowledgeMode.NONE` a safe way to avoid consumer timeouts?

**Answer:** No. The broker stops waiting for ACKs, meaning messages count as consumed before processing finishes and increasing data-loss risk on failure.

**Question 7.** Broker logs report `PRECONDITION_FAILED - unknown delivery tag`. Should you raise the timeout right away?

**Answer:** No. Investigate double ACKs, cross-channel ACKs, or wrong delivery tags. This is not an acknowledgement-timeout error.

**Question 8.** The consumer committed the DB yet the ACK was lost; RabbitMQ redelivers the same event. What mechanism is needed?

**Answer:** A stable logical event ID, a transaction recording processed state / unique constraint, and an idempotent listener; tuning prefetch or timeouts alone never produces exactly-once side effects.

## 19. References

- [RabbitMQ — Consumers / Delivery Acknowledgement Timeout](https://www.rabbitmq.com/docs/consumers#acknowledgement-timeout): timeout mechanics, channel errors, settings, and version notes.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer ACK/NACK, delivery tags, differences from publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): `basic.qos`, per-consumer limits, and Unacked impact.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): when messages dead-letter and DLX/DLQ policies.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): Simple/Direct containers, prefetch, batching, and ack modes.
- [Spring AMQP — Annotation-driven Listener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener`, method invocation, and async processing support.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): error handling, reject/requeue, and retry options.
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): transaction boundaries and interactions with acknowledgements.

**Key takeaway:** RabbitMQ enforces **consumer delivery acknowledgement timeouts** to close channels when deliveries await ACK too long; unacked messages can be **redelivered** even while older Java tasks still run. Distinguish this timeout from **heartbeats, connection timeouts, TTL, and publisher confirms**. With **Spring AMQP**, choose `AUTO`/`MANUAL` ACKs carefully, lower prefetch for long jobs, measure delivery-to-ACK time, avoid hot retries, and enforce **idempotency**. For genuinely long tasks, prefer **durably handing off to an inbox/job table before ACK** and letting leased/recoverable workers continue, or raise the broker timeout carefully after assessing risks. Combine exchanges/queues/bindings, publisher confirms, retry/dead-lettering, transactions, and monitoring to build reliable asynchronous systems.
