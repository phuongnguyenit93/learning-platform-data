# Acknowledgement Timeout and How to Handle Long-Running Tasks

Consumers in RabbitMQ often receive messages faster than business logic can finish them. A message requesting report generation might take 40 minutes, video rendering might take two hours, or an external service call might hang without responding. In **manual acknowledgement** mode, RabbitMQ holds deliveries in the **unacknowledged** state until the consumer confirms them. The broker also enforces a **delivery acknowledgement timeout** so consumers cannot hold unacknowledged messages indefinitely on supported queues and versions.

If a task truly runs longer than this deadline, the broker can **reclaim the delivery and redeliver it**, while the old process **may still keep executing side effects**. Simply increasing the timeout, or ACKing right when receiving the message, does not automatically make long-running jobs safe.

This lesson sits in the **Consumer Acknowledgements** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The focus is on ACK deadlines, behavioral differences across RabbitMQ versions, designing long-running tasks with Java or Spring AMQP, and combining publisher confirms, consumer ACKs, retries/dead-lettering, quorum queues, load limits, security, and cluster operations.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain what **delivery acknowledgement timeout** is, why brokers impose it, and why a late ACK may no longer be valid.
- Distinguish **RabbitMQ 4.2 and earlier** from **RabbitMQ 4.3 and later** regarding queue types and how ACK expiration is handled.
- Distinguish ACK timeouts from **heartbeats**, connection timeouts, consumer callback deadlines, message TTL, and publisher confirm timeouts.
- Configure `consumer_timeout`, the `consumer-timeout` policy, and the `x-consumer-timeout` optional argument in proper millisecond units.
- Build consumers for slow tasks with **manual ACK, bounded prefetch, graceful shutdown, idempotency, leases/checkpoints, and recovery**.
- Choose between **holding unacked until done** and **persisting work to durable storage then ACKing early**.
- Diagnose cancelled consumers, `PRECONDITION_FAILED` errors, redeliveries, backlogs, and duplicate task executions.

## 2. Lifecycle of an Unacknowledged Delivery

A publisher sends a message via `basic.publish` to an exchange. The exchange uses bindings/routing keys to deliver the message to a queue. A consumer registered with `autoAck=false` receives the message with a **delivery tag** and runs business logic. Only after the required outcome has committed does the consumer send `basic.ack` on the **exact channel containing that delivery tag**.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ queue
    participant C as Consumer
    participant DB as Business database
    P->>R: basic.publish via exchange/binding
    R->>C: basic.deliver(tag=41, autoAck=false)
    Note over R,C: Delivery is unacknowledged
    C->>DB: Execute task
    DB-->>C: COMMIT succeeded
    C-->>R: basic.ack(tag=41, multiple=false)
    Note over R: Ends responsibility for delivery 41
```

**Never ACK upon receiving the message** if the work must complete and no other durable persistence point exists yet. If the process dies after ACK yet before DB commit, the broker considers the delivery handled and will not automatically redeliver it. Conversely, if DB commit finishes yet ACK fails to reach the broker, the message can **redeliver**, so the consumer must be **idempotent**.

Common states:

| Moment | Queue-side state | If consumer loses connection |
| --- | --- | --- |
| Message not yet delivered | `messages_ready` | Another consumer can receive when able to serve |
| Message delivered, not yet ACKed | `messages_unacknowledged` | Can be requeued/redelivered per queue semantics |
| Broker received ACK | Delivery no longer awaiting ACK | Does not auto-redeliver due to consumer disconnect |
| Consumer ACKs on wrong channel/tag or after channel close | No valid ACK for the old delivery | May trigger protocol error; never use old tag on new channel |

**Delivery tag identifies a delivery on a single AMQP channel**, not a message ID across retries. Tag `41` on an old channel has no meaning for ACKing on a new channel. To recognize duplicate business events, use a stable `eventId`/`jobId` in payload/properties.

## 3. What Is Delivery Acknowledgement Timeout?

RabbitMQ uses **consumer delivery acknowledgement timeout** to detect consumers holding unacked messages for too long. This helps cap stuck deliveries, improve work recovery, and avoid retention/storage-reclamation issues when consumers never confirm. **The default documented by RabbitMQ is 30 minutes = 1,800,000 milliseconds.**

Imagine:

```text
T0:  RabbitMQ delivers M1, consumer starts generating report
T+25 min: M1 still unacknowledged
T+30 min: M1 still unacked; may hit broker limit
T+31 min: broker handles timeout per queue type, protocol, and version
T+35 min: old worker finishes report and tries to ACK
```

By the time the old worker attempts to ACK, the consumer may have been **cancelled** or the channel **closed**. Another consumer may already be reprocessing M1. Thus, **timeout is not an operation that aborts running code inside the JVM**.

### 3.1. Crucial Differences Across RabbitMQ Versions

**RabbitMQ behavior changed starting in version 4.3.** When operating clusters, verify the broker version and queue type before guessing root causes.

| Aspect | RabbitMQ 3.12–4.2 (traditional behavior) | RabbitMQ 4.3 and newer (new behavior) |
| --- | --- | --- |
| Scope of consumer ACK timeout | Evaluated on supported queues, including classic and quorum per version docs | **Supported only for quorum queues** in open-source RabbitMQ; classic queues and streams do not evaluate this timeout |
| AMQP 0-9-1 on timeout | Broker **closes the channel** with `406 PRECONDITION_FAILED`; unacked deliveries on that channel may be requeued | If client supports `consumer_cancel_notify`, broker sends **`basic.cancel` to the timed-out consumer** without closing the whole channel; otherwise falls back to closing channel with `PRECONDITION_FAILED` |
| Blast radius | Can impact **every consumer on the same channel**, not just the timed-out consumer | Can be isolated to the **timed-out consumer**, allowing other consumers on the channel to continue |
| After timeout | Unacked deliveries can be redelivered | Timed-out deliveries return to queue for redelivery |
| Default value | 30 minutes | 30 minutes |
| Per-queue timeout | Available since RabbitMQ 3.12 | Yes; adds per-consumer config in newer releases |

This is a **critical operational difference**. For instance, stating "every ACK timeout always closes the channel with 406" is no longer accurate on RabbitMQ 4.3+ with clients supporting consumer cancel notifications. Conversely, stating "timeout only cancels one consumer" is **incorrect for brokers 4.2 and earlier**, or 4.3+ clients lacking the required capability.

> Consult official docs: [Consumers — Delivery Acknowledgement Timeout](https://www.rabbitmq.com/docs/consumers), [RabbitMQ 4.1 Consumers](https://www.rabbitmq.com/docs/4.1/consumers), and [RabbitMQ 4.3 Highlights](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release). Match documentation to your **exact running release**; never apply one runbook blindly across all versions.

### 3.2. The Broker Cannot Know a Transaction Is "Almost Done"

RabbitMQ cannot observe progress inside a SQL statement or HTTP request in the consumer. Application logs like `progress=90%`, AMQP heartbeats, or updating a progress table **do not reset the ACK timer**. Never invent an "ACK heartbeat" by repeatedly calling `basic.ack` for the same tag: ACK is a **delivery-completing** operation, not a lease renewal.

If the app is healthy yet holds M1 unacked past the threshold, RabbitMQ can reclaim the consumer/delivery per version rules. At that point, the app must accept that **the delivery may already belong to another consumer**, even if the old thread has not stopped.

### 3.3. Timeouts Do Not Necessarily Fire to the Exact Millisecond

In older RabbitMQ releases like 4.1/4.2, ACK timeout checks ran **periodically**, documented as a one-minute interval. Thus configuring 30 minutes does not guarantee an error at exactly `T+30:00.000`. In newer releases, checking moved into the queue itself; continue treating it as a **protective guardrail**, not a millisecond-accurate business timer.

## 4. Do Not Confuse ACK Deadline with Other Timeouts

| Timeout/mechanism | Purpose | What it does NOT do |
| --- | --- | --- |
| **Consumer acknowledgement timeout** | Caps how long unacked deliveries are held per queue/version | Does not abort running DB/HTTP tasks |
| **AMQP heartbeat** | Detects dead connections | Does not reset ACK timer or prove processing finished |
| **Connection/socket timeout** | Limits connection handshake or specific network ops | Does not directly bound business callback duration |
| **Publisher confirm timeout** | Publisher waits for broker publish confirmation | Not consumer ACK; unaware whether consumer finished |
| **Message TTL / expiration** | Caps message age per queue and policy semantics | Not a processing-duration cap on an in-flight delivery and does not undo side effects |
| **Application deadline** | Cutoff defined by business contract | Does not auto-ACK/NACK or close AMQP channels |
| **HTTP/DB client timeout** | Prevents hanging forever on downstream calls | Does not sync delivery state with broker |
| **Kubernetes termination grace period** | Gives containers time for controlled shutdown | Does not ensure multi-hour jobs finish in time |

A sound design clearly specifies **who owns responsibility** at each layer. For example, a 20-second HTTP client timeout only stops the consumer from hanging on the HTTP call; it does not replace the queue's ACK deadline. Likewise, a consumer steadily sending AMQP heartbeats can still leave a message unacked for an hour.

## 5. Configuring the ACK Timeout in RabbitMQ

### 5.1. Node-Wide Configuration

In the broker's `rabbitmq.conf`:

```ini
# Value in milliseconds.
# 30 minutes:
consumer_timeout = 1800000

# Example increasing node-wide to 1 hour:
# consumer_timeout = 3600000
```

This setting applies to the scope and queue types supported by the **running RabbitMQ release**. Do not raise it cluster-wide just to serve one queue with very long jobs if other queues need early detection of hung workers. Node configuration changes must follow proper operational procedures; some changes require reload/restart per release guidance.

**Choose values based on SLAs and actual processing-time distributions**, rather than defaulting from 30 minutes straight to 24 hours. Too long a timeout leaves stuck deliveries holding resources and delays failure detection; too short a timeout causes redeliveries while healthy workers are still legitimately working.

### 5.2. Per-Queue Configuration via Policy

Since RabbitMQ 3.12, the `consumer-timeout` policy adjusts the deadline per queue. For quorum queues and current RabbitMQ versions, example:

```bash
rabbitmqctl set_policy -p / long_job_ack_timeout \
  "^longjobs\." '{"consumer-timeout":7200000}' \
  --apply-to quorum_queues
```

The command sets a **2-hour** deadline for matching quorum queues. The regex is illustrative—use real naming patterns; the policy applies within the target vhost, queue type, and operator permissions. Older releases had equivalent application for classic queues; **do not copy `--apply-to classic_queues` into RabbitMQ 4.3+ expecting to re-enable the removed mechanism**.

Policies work well when you want to tune values without hardcoding fixed optional arguments across every service. Before applying, check compatibility and precedence among queue arguments, policies, and operator policies if configured.

### 5.3. Configuring `x-consumer-timeout` on Queue Declaration

In the RabbitMQ Java Client, creating a **new quorum queue**:

```java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");
args.put("x-consumer-timeout", 7_200_000); // 2 hours, in ms.

channel.queueDeclare(
        "longjobs.render.v2", // Fresh queue name for lab
        true,                 // durable
        false,                // non-exclusive
        false,                // non-auto-delete
        args);
```

Queues already declared with **different arguments** can return `406 PRECONDITION_FAILED` if redeclared incompatibly. Therefore, never enable `x-consumer-timeout` directly by editing a bean sharing the name of an existing production queue holding data without topology reconciliation. If migrating, create a new queue and switch routing/consumers with a plan.

### 5.4. Per-Consumer Timeout from RabbitMQ 4.3

RabbitMQ 4.3 introduces a timeout precedence order for quorum queues:

1. **Consumer argument** `x-consumer-timeout` when registering the consumer (highest priority).
2. **Queue argument** `x-consumer-timeout` when declaring the queue.
3. **Queue policy** with key `consumer-timeout`.
4. **Global** `consumer_timeout` in `rabbitmq.conf` (default 1,800,000 ms).

This is a **version-specific** capability. If your Java Client/Spring AMQP version does not yet support passing matching consumer arguments, use queue arguments/policies after verifying compatibility. Never assume a RabbitMQ 4.3 consumer-level setting works on RabbitMQ 4.2.

## 6. When to Increase the Timeout vs When to Redesign the Task?

Raising the ACK deadline makes sense when **the task runs within a finite, measurable/bounded duration, is idempotent, and has recovery mechanics**. Yet for multi-hour jobs, keeping a delivery unacked for the entire job lifecycle is rarely the most effective choice.

| Pattern | When to ACK | Best suited for | Risks / trade-offs |
| --- | --- | --- | --- |
| **Hold delivery until job finishes** | After final result commits | Moderately long jobs not needing cross-process workflows | Long-held unacked; timeouts, crashes, redeliveries, worker resources |
| **Split job into small steps** | ACK each step after state commits and next step is safely emitted | Multi-stage reports, batch imports | Needs state machine, outbox, and inter-step deduplication |
| **Durable handoff to job store** | ACK after transaction persists job/payload ref in durable DB | Jobs running hours/days, needing tracking and resume across restarts | Must manage leases, retries, recovery, and job timeouts yourself |
| **Workflow engine/orchestrator** | ACK once workflow/task is durably recorded per contract | Multi-step, external waits, sagas, deadlines | Additional state infrastructure/management |
| **ACK right after enqueuing into in-memory thread pool** | Before durable state exists | **Not recommended** for important work | Process crash loses work despite RabbitMQ ACK |

A sign to revisit architecture: **maximum processing duration is unpredictable**, or a consumer must hold a connection/channel and delivery open for hours just waiting on an external API. In those cases treat RabbitMQ as a **work-initiation dispatcher**, while a durable state store tracks **execution progress**.

## 7. Option A — Hold Manual ACK Until Commit

### 7.1. Conditions Making This Approach Relatively Safe

Suppose an image-processing job takes 10–20 minutes, the queue has an appropriate ACK timeout (e.g., 60 minutes), and the consumer:

1. Receives the message with `autoAck=false`.
2. Validates schema, event ID, authorization, and size limits.
3. Processes work **synchronously or via a future the container genuinely awaits**.
4. Commits the result or saves required checkpoints to database/object storage.
5. Sends `basicAck` on the right channel only after commit succeeds.
6. On failure, classifies to NACK, delayed retry, or dead-letter. Never hot-requeues infinitely.

Here, timeout must exceed valid processing time **including acceptable tail latency**, yet remain finite. Monitor p95/p99/max ACK duration and jobs breaching thresholds.

### 7.2. Java Client: Worker Holding ACK Until After Commit

Illustrative example where `renderService.renderAndCommit` is a **synchronous** self-implemented method returning only after the result is durably saved. Code runs against a pre-provisioned queue with an appropriate timeout; it does not auto-create production queues.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.io.IOException;
import java.util.concurrent.CountDownLatch;

public class LongTaskConsumer {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // Production: configure vhost, TLS, credentials, and proper reconnect.

        RenderService renderService = new RenderService(); // Self-built business class.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.basicQos(1);  // Keep unacked delivery count small.
            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                try {
                    // Must use stable jobId/eventId to prevent duplicate processing.
                    renderService.renderAndCommit(delivery.getBody());
                    // Send ACK on receiving channel, after COMMIT.
                    channel.basicAck(tag, false);
                } catch (InvalidJobException invalid) {
                    // Safe only if queue has appropriate DLX/quarantine.
                    channel.basicNack(tag, false, false);
                } catch (TransientJobException transientFailure) {
                    // Do not hot-requeue in production; configure delayed retry.
                    channel.basicNack(tag, false, false);
                } catch (IOException channelError) {
                    // Channel may have closed due to timeout/connection loss.
                    // Never re-ACK on a new channel with the old tag.
                    System.err.println("ACK/NACK uncertain: " +
                            channelError.getClass().getSimpleName());
                }
            };

            channel.basicConsume(
                    "longjobs.render.v2", false, onDelivery,
                    consumerTag -> System.out.println("Consumer cancelled"));
            new CountDownLatch(1).await();
        }
    }
}
```

**Notes on the sample code:**

- `RenderService`, `InvalidJobException`, and `TransientJobException` are placeholder business classes/exceptions that learners must define and implement.
- With `requeue=false`, **messages can be discarded** if no DLX or retry mechanism exists. Production must proactively configure DLX/delayed retry, monitoring, and replay.
- If the callback throws an unexpected error, the application needs handling so **deliveries are not held unacked indefinitely**; closing the channel allows unacked deliveries to be redelivered.
- **Never reuse an old channel after it closes** and never re-ACK/NACK the same tag. If a callback keeps running after cancellation, never assume the broker still holds the delivery waiting for ACK.
- Never share a `Channel` arbitrarily across processing threads or issue multi-ACKs; this is a simple single-consumer, single-channel example.

### 7.3. Spring AMQP: Never ACK Before Work Truly Finishes

Spring AMQP's `AcknowledgeMode.AUTO` normally has the container send `basic.ack` **after the method completes cleanly**, unlike AMQP `autoAck=true`. For long tasks, ensure the method **only finishes once the final commit has happened**, or use an async completion mechanism properly supported by your Spring version.

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RenderListener {
    private final RenderService service;

    public RenderListener(RenderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "longjobs.render.v2", ackMode = "AUTO")
    public void handle(byte[] payload) {
        // Synchronous: do not return while job still runs on another thread.
        service.renderAndCommit(payload);
        // Only when method returns cleanly does container ACK per config.
    }
}
```

Never write the following without matching async completion management:

```java
@RabbitListener(queues = "longjobs.render.v2", ackMode = "AUTO")
public void unsafeHandle(byte[] payload) {
    executor.submit(() -> service.renderAndCommit(payload));
    // Method returns immediately: container can ACK before thread pool commits.
}
```

Using `@Async` or `CompletableFuture` also requires checking which return types your Spring AMQP version supports and how the container settles completion/errors. Never switch to asynchronous processing while still treating **method return** as **business completion** when that is no longer true.

### 7.4. Spring Manual ACK

When needing explicit error classification or exact ACK timing:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualRenderListener {
    private final RenderService service;

    public ManualRenderListener(RenderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "longjobs.render.v2", ackMode = "MANUAL")
    public void receive(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            service.renderAndCommit(message.getBody());
            channel.basicAck(tag, false);
        } catch (InvalidJobException invalid) {
            channel.basicNack(tag, false, false); // DLX if configured.
        } catch (TransientJobException temporary) {
            channel.basicNack(tag, false, false); // Delayed retry if designed.
        }
        // Production must also handle unexpected exceptions,
        // channel shutdowns, timeouts, and controlled shutdown.
    }
}
```

`MANUAL` mode is not automatically safer than `AUTO` if a developer forgets to ACK, double-ACKs, or ACKs too early. If job code outlasts the broker timeout, both modes still require an appropriate retention/reclamation design.

## 8. Option B — Durably Persist the Job, Then ACK Early

For work lasting one or more hours, waiting on external systems, or needing to survive multiple restarts, it is usually better to **separate "accepting the request" from "executing the job"**:

1. The RabbitMQ consumer receives a **small** message containing `jobId`, `eventId`, job type, and a payload reference (no credentials).
2. Inside a **database transaction**, insert the job into a `jobs` table or verify the job already exists by unique key.
3. **Only after durable commit**, the consumer sends ACK to RabbitMQ.
4. A separate worker claims `READY` jobs and executes them, updating checkpoints/progress, leases, and results.
5. If a worker crashes, the job store detects lease expiration and lets another worker resume/retry, with **fencing/idempotency** so two workers never commit conflicting side effects.

```mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| E["Exchange"]
    E --> Q["RabbitMQ job-request queue"]
    Q --> C["Receiver: validate + persist"]
    C -->|"DB transaction"| DB[("Durable jobs table")]
    C -.->|"basic.ack after COMMIT"| Q
    DB --> W1["Job worker A"]
    DB --> W2["Job worker B"]
    W1 -.->|"checkpoint / progress"| DB
    W2 -.->|"lease / retry"| DB
    DB --> RESULT["Result/report"]
```

Key point: **early ACK is safe only after another durable system has assumed responsibility for recovering the work**. ACKing right after pushing to a thread pool or an in-memory queue **is not enough**, because a process crash loses the work.

### 8.1. Concise Message Contract

```json
{
  "eventId": "evt-4d3e",
  "jobId": "job-8ab1",
  "jobType": "report.generate",
  "schemaVersion": 1,
  "payloadRef": "object://secure-bucket/report-input/job-8ab1",
  "requestedAt": "2026-11-28T04:00:00Z"
}
```

`payloadRef` is an illustrative reference; read permissions, encryption, retention, checksums, and ownership of object storage must be managed separately. Never put passwords, API keys, or long-lived token URLs inside message bodies or headers. Avoid dumping payloads into logs or uncontrolled DLQs.

### 8.2. Job Status Table (Illustrative)

```sql
CREATE TABLE jobs (
    job_id          VARCHAR(100) PRIMARY KEY,
    event_id        VARCHAR(100) NOT NULL UNIQUE,
    job_type        VARCHAR(120) NOT NULL,
    payload_ref     VARCHAR(500) NOT NULL,
    status          VARCHAR(32) NOT NULL,
    lease_owner     VARCHAR(100),
    lease_until     TIMESTAMP,
    fencing_epoch   BIGINT NOT NULL DEFAULT 0,
    progress_step   INTEGER NOT NULL DEFAULT 0,
    attempt_count   INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMP NOT NULL,
    updated_at      TIMESTAMP NOT NULL
);
```

Example states: `READY` → `RUNNING` → `SUCCEEDED`, or `RUNNING` → `RETRY_WAIT` → `RUNNING`, and `FAILED_PERMANENTLY` once the retry budget is spent. This is an **illustrative schema**; add indexes, transaction boundaries, concurrency control, retention, and database-specific types for your actual DB.

**Receive and acknowledgement sequence:**

```text
RabbitMQ delivers M(jobId)
  -> validate schema/authorization
  -> INSERT job if absent (idempotent by jobId/eventId)
  -> COMMIT DB transaction
  -> basic.ack of delivery M

Job worker, independent of AMQP delivery:
  -> claim READY job via transaction/lease + fencing_epoch
  -> process step by step, write durable checkpoints
  -> renew job store lease conditionally
  -> finish/commit result matching fencing_epoch
  -> on crash: job store permits recovery after lease expiry
```

The crucial distinction is that **job store leases can be renewed by custom logic**, whereas **RabbitMQ delivery acknowledgements cannot be renewed by partial or repeated ACKs**.

### 8.3. Why Are Leases and Fencing Needed?

If Worker A claims a job, loses DB connectivity briefly, and its lease expires, Worker B can claim that job. When A reconnects, **both may keep running**. A lease timestamp alone is insufficient to stop A from writing results after ownership transferred.

One solution is incrementing `fencing_epoch` every time a job is newly claimed and requiring every result commit to verify the **current epoch**. For instance, B holds epoch 8 while A holds epoch 7; the DB/target rejects commits carrying epoch 7. If the target is an external service without fencing support, use idempotency keys or another reconciliation mechanism.

**This is business-layer deduplication, not a built-in feature of RabbitMQ ACK.**

## 9. Splitting Long Work into Small Checkpointed Steps

A two-hour report might consist of: fetch data → normalize → compute → export file → publish. Instead of holding one delivery unacked for two hours, the application can spawn **sub-jobs**, each finishing quickly with its own state.

```mermaid
flowchart LR
    START["Generate report"] --> STEP1["Step 1: Fetch data"]
    STEP1 -->|"Checkpoint + outbox"| STEP2["Step 2: Transform"]
    STEP2 -->|"Checkpoint + outbox"| STEP3["Step 3: Aggregate"]
    STEP3 -->|"Checkpoint + outbox"| STEP4["Step 4: Publish result"]
    STEP4 --> DONE["Report ready"]
```

Each step can execute as follows:

1. Consumer receives `Step-N` with manual ACK.
2. Checks `jobId`, `stepId`, and state version; if already done, ACKs without repeating side effects.
3. Executes step, commits checkpoint, and writes an **outbox event requesting the next step in the same transaction**, when the data model allows.
4. ACKs the current step after commit.
5. Outbox publisher sends the next step with publisher confirms/mandatory returns and bounded retries.

**Never ACK Step N just because you called `basic.publish` for Step N+1**, unless there is evidence/policy guaranteeing the transition request was durably persisted. If ACK finishes and publish fails, the chain breaks. Transactional outbox or a workflow engine bridges this gap.

Small steps allow **moderate ACK timeouts**, error isolation, scoped retries, and checkpoints. The trade-off is needing a state machine, versioning, and inter-step idempotency.

## 10. Long-Running Tasks, Prefetch, and Resource Pressure

**Prefetch** limits delivered-but-unacked messages under RabbitMQ's AMQP 0-9-1 rules (typically per consumer when calling `basic.qos` with `global=false`). If a worker takes 45 minutes per job yet `prefetch=100`, the broker can deliver many messages and hold them unacked even though callbacks are not truly running them in parallel.

Example:

```java
channel.basicQos(1, false); // One unacked delivery per consumer.
channel.basicConsume("longjobs.render.v2", false, callback, cancelCallback);
```

| Prefetch | Behavior with long jobs | Risk |
| --- | --- | --- |
| `1` | Worker holds at most one delivery awaiting ACK | Lower throughput on high-I/O-latency work |
| `5` | Can hold five unacked messages even if processed sequentially | Later jobs wait in client, risking ACK timeout |
| `50` | Buffers many messages consumer-side | Higher memory, wait time, and redelivery blast on failover |
| `0` | Unbounded prefetch at protocol `basic.qos` layer | Particularly risky for long jobs, though queue types may impose own limits |

**Time-to-ACK** for a delivery can include **client-side queueing wait time**, not only business function execution time. With one thread and prefetch 10, the tenth message must wait behind nine earlier jobs before even starting. Thus increasing `consumer_timeout` without lowering prefetch only masks the problem.

Measure **unacked count, receive-to-start delay, processing duration, commit-to-ACK latency**, plus throughput and memory. Quorum queues have different limits from classic queues; newer releases also adjust prefetch and related semantics. Never pick prefetch from an unrepresentative benchmark.

## 11. Graceful Shutdown While Deliveries Are Still Processing

During deployments or scale-down, containers receive termination signals. If killed immediately, unacked deliveries can be redelivered—a situation consumers must support anyway. Yet controlled shutdown reduces wasted rework:

1. **Stop accepting new deliveries:** cancel/stop listeners via framework API; in Spring, use proper lifecycle/container stops rather than just flipping HTTP readiness.
2. **Stop claiming new jobs** from the job store or thread pool.
3. **Let in-flight tasks finish** within a reasonable shutdown budget.
4. **Commit checkpoints/results** and ACK completed deliveries on the still-open channel.
5. For jobs that cannot finish in time, save durable state, halt side effects safely, and let the broker redeliver or NACK per policy.
6. **Close channel/connection** after handling the shutdown budget; never try to ACK tags from a closed channel.

If a task runs for two hours while Kubernetes' termination grace period is one minute, **you cannot rely on graceful shutdown to finish the job**. That signals the need for checkpoints/leases and durable handoff.

### Consumer Cancellation Does Not Instantly Halt Threads

In RabbitMQ 4.3+, a consumer cancelled by the broker for ACK timeout can keep running its task inside the JVM if the framework/app does not cancel it. Never assume `basic.cancel` automatically rolled back every DB transaction in the worker. You need **cancellation tokens/cooperative interruption**, fencing/idempotency, and downstream timeouts so stale processes cannot commit after ownership moved on.

## 12. Classifying Errors: Timeout Is Not a Poison Message

| Scenario | Interpretation | Action |
| --- | --- | --- |
| Valid job takes 50 min, ACK timeout is 30 min | Configuration mismatch with processing time | Adjust per queue/version or split job into steps |
| Callback hangs on unresponsive API | Downstream failure or missing client timeout | Add timeouts/bounded retries, circuit breaker, stop/cancel |
| DB committed yet ACK failed because consumer cancelled | Business result may be done, delivery may redeliver | Idempotency and state check before redoing |
| Invalid JSON schema, unprocessable | Poison message; retrying same payload is futile | Reject without requeue, DLQ/quarantine if configured |
| Quorum queue lacks majority of members | Queue cannot serve right now | Fix cluster/quorum; adding consumers won't help |
| Missing publisher confirm | Unsure broker accepted publish | Outbox/retry with stable event ID; do not confuse with ACK timeout |
| Consumer holds 100 unacked yet processes one item | Prefetch/worker scheduling mismatch | Reduce prefetch/concurrency, split queues/workers |
| Long task making valid progress with checkpoints | Should use job store or multi-step workflow | ACK after handoff/step commit; recover via lease/checkpoint |

A timeout **does not automatically route messages to a DLQ** in every configuration. Timeout triggering cancel/channel close can cause deliveries to **requeue**. DLX, delivery limits, TTL, and delayed retries have distinct semantics per queue type/version; explicitly design when to retry, when to dead-letter, and when to alert operations.

In RabbitMQ 4.3 quorum queues, **return vs failed delivery** classification changed compared to earlier releases; do not infer every return/requeue increments the same poison-message delivery count. Read release-specific docs before using redelivery counts as criteria to drop messages.

## 13. Operations: Detecting Expired ACKs and Hung Tasks

The commands below inspect brokers and queues without reading message bodies:

```bash
# Version, node health, and general diagnostics.
rabbitmq-diagnostics status

# Queue info per vhost; inspect type and arguments.
rabbitmqctl list_queues -p / name type arguments messages_ready messages_unacknowledged consumers

# Consumer count, identity, and prefetch per running version CLI.
rabbitmqctl list_consumers -p /

# Connection and channel state when consumers are cancelled/closed.
rabbitmqctl list_connections name state channels
rabbitmqctl cluster_status
```

Always correlate RabbitMQ logs with application logs **along the same timeline**. For RabbitMQ 4.2 and earlier, look for `PRECONDITION_FAILED` messages mentioning consumer acknowledgement timeout and channel shutdowns. For RabbitMQ 4.3+, look for consumer cancellations and quorum queue timeout logs; if clients lack `consumer_cancel_notify`, channel closure fallbacks can still occur.

### Metrics to Watch

| Metric/signal | Possible cause |
| --- | --- |
| `messages_unacknowledged` stays high | Workers receiving more than capacity; hung jobs; ACKs not sent |
| `messages_ready` climbing | Ingress exceeds throughput, missing consumers, or queue unable to deliver |
| Consumer cancel rate / channel close rate | Timeouts, connection errors, protocol errors, or shutdowns |
| Delivery-to-ACK latency p50/p95/p99 and max | Choosing realistic timeouts, spotting tail latencies |
| Job progress age, last checkpoint time | Distinguishing progressing jobs from genuinely hung jobs |
| Redelivery rate, retry count, DLQ growth | Detecting duplicate jobs, poison messages, or retry loops |
| Quorum availability / leader changes | Separating broker faults from business job runtime |
| Pending job leases and rejected epochs | Detecting stale workers trying to commit after failover |

### Runbook When a Consumer Is Reclaimed for ACK Timeout

1. **Verify RabbitMQ version and queue type** (classic/quorum). Never apply a 4.1 guide blindly to 4.3+.
2. **Identify the real symptom:** did the broker send `basic.cancel`, close the channel with `PRECONDITION_FAILED`, or drop the connection? Record consumer tag, channel ID, queue/vhost, and delivery tag if available.
3. **Check effective timeout settings:** node `consumer_timeout`, policy, queue `x-consumer-timeout`, and consumer setting (if release supports it). Units are milliseconds.
4. **Measure delivery age:** receive time, processing start, last checkpoint, ACK attempt time, p99, and backlog depth.
5. **Inspect job logic:** is the consumer doing legitimate work, stuck on DB/HTTP, or hoarding messages via prefetch?
6. **Never re-ACK on old channel/tag:** once the channel closed or consumer cancelled, handle state and re-subscription/recovery via proper APIs.
7. **Reconcile side effects:** were DB/files already written? If the job redelivers, idempotency/fencing must block a second commit.
8. **Fix root cause:** bound downstream timeouts, lower prefetch, tune ACK deadline where justified, or move to durable handoff/checkpoints.
9. **Re-test:** worker stopping before commit, after commit before ACK, broker cancel on 4.3+, node failover, and competing workers.
10. **Monitor post-deploy:** ack latency, redeliveries, lease expirations, DLQ, and SLA breaches, not only queue depth.

**Never fix by arbitrarily disabling timeouts globally.** Doing so hides hung consumers, swells unacked backlogs, and delays recovery.

## 14. Practice Scenarios

### Scenario A — 45-Minute Report and RabbitMQ 4.2

A consumer holds M1 unacked for 45 minutes while the broker timeout is 30 minutes. Upon expiration, RabbitMQ 4.2 can close the channel with `PRECONDITION_FAILED`; unacked deliveries on the channel are requeued. Worker A's task may still write the file later while B re-receives M1. You need **checkpoints/idempotency**, adjusting the deadline if keeping it unacked, or designing a job store instead.

### Scenario B — Same Job on a RabbitMQ 4.3 Quorum Queue

Broker and client support `consumer_cancel_notify`. On timeout, the broker can **`basic.cancel` the timed-out consumer**, while other channels or consumers on that channel keep running. The message returns to the queue for redelivery. Can you keep using the old delivery tag to ACK on a cancelled subscription? How must code handle the still-running old thread?

### Scenario C — RabbitMQ 4.3 Classic Queue

A classic queue has node-level `consumer_timeout=1800000`, yet after 40 minutes no consumer timeout happens under that mechanism. Why? Point out the support scope change starting in 4.3 and propose an application-level health/deadline mechanism instead of relying on the broker timer.

### Scenario D — Prefetch 20, Each Job Takes 10 Minutes

A consumer receives 20 deliveries and processes them sequentially. The 10th job may wait a long time before starting. Even though each job takes only 10 minutes, several messages can exceed ACK timeout. Solutions include lowering prefetch, bounding concurrency properly, or splitting the workflow; raising the broker timeout alone keeps unnecessary unacked volume.

### Scenario E — `@Async` Returning Immediately

A Spring listener runs `ackMode=AUTO` yet only calls `executor.submit(...)` and returns. The container can ACK before the job is saved to storage. If the JVM crashes, work can be lost. Switch to waiting synchronously/using framework-supported async completion, or persist the job durably before ACKing.

### Scenario F — Two Workers After Lease Expiry

Worker A is rendering, and the job lease expires because A lost DB connectivity. Worker B claims the job with `fencing_epoch=9`; A comes back with epoch 8 and tries to commit. The DB/object-storage writer must reject epoch 8 or apply idempotency/reconciliation, rather than trusting that RabbitMQ's single active consumer will stop A.

### Scenario G — Sharding a Job into Steps

A 120-minute import splits into 12 steps of 10 minutes each. In what order will you save checkpoints, outbox for the next step, and ACK so you don't lose the next step when the DB commits successfully yet the publisher loses connection?

### Scenario H — Graceful Shutdown in Kubernetes

A pod has a 45-second termination grace period while jobs run 30 minutes. What must you do before the pod dies? If you only increase ACK timeout to 3 hours, what mechanism is still missing to resume jobs safely after deployment?

## 15. Self-Check Questions

1. Which resource does delivery acknowledgement timeout protect, and from what moment in a message's lifecycle does it count?
2. How many minutes is `consumer_timeout=1800000`? Is it a network/heartbeat timeout or publisher confirm timeout?
3. Why can RabbitMQ 4.2 close an entire channel when one consumer times out on ACK, whereas RabbitMQ 4.3 can cancel only that consumer?
4. Starting in RabbitMQ 4.3, does this ACK timeout mechanism still apply to classic queues? Which queue type is supported?
5. What is the precedence order among the four timeout configuration levels in RabbitMQ 4.3?
6. If a consumer sends AMQP heartbeats steadily without ACKing a message, is the ACK deadline refreshed?
7. Why can you not "renew an ACK" by calling `basicAck` repeatedly for the same delivery tag?
8. Why can a worker continue committing to the DB even after the broker cancelled its consumer?
9. Does prefetch 20 increase ACK wait time for the last message if a worker processes sequentially?
10. What is dangerous about a Spring `AUTO` listener merely enqueuing work into an in-memory thread pool and returning?
11. When is ACKing right after receiving a message considered safe? Which durable store assumed responsibility for the work?
12. How does a job store lease differ from RabbitMQ ACK timeout? Why is a fencing epoch needed?
13. Why does splitting a job into steps still require a transactional outbox at step-transition boundaries?
14. If a worker commits yet its ACK to the broker is lost, how do you avoid duplicate side effects on redelivery?
15. Which different stages do producer confirms, consumer ACKs, quorum replication, DLX, and retries handle?

## 16. Official References

- [RabbitMQ — Consumers / Delivery Acknowledgement Timeout](https://www.rabbitmq.com/docs/consumers): queue type scope, default deadline, and node/queue configuration.
- [RabbitMQ 4.1 — Consumers](https://www.rabbitmq.com/docs/4.1/consumers): traditional channel-closing behavior on ACK expiration and periodic checks.
- [RabbitMQ 4.3 Highlights](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release): timeout changes for quorum queues, consumer cancel notifications, and per-consumer configuration.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, manual ACK, prefetch, redelivery, and independence between consumer ACK and publisher confirms.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, failover, timeouts, and version-specific delivery handling.

## 17. Key Takeaway

**Delivery acknowledgement timeout caps how long a consumer holds an unacked message; it is neither a business processing deadline nor an automatic thread-abort mechanism.** RabbitMQ 4.2 and earlier can close the channel with `PRECONDITION_FAILED` when a consumer times out; **starting in RabbitMQ 4.3, this timeout is supported for quorum queues** and AMQP 0-9-1 normally sends a consumer-specific `basic.cancel` if the client supports consumer cancel notifications, otherwise the broker may close the channel.

For bounded-duration tasks, manual ACK after commit, small prefetch, measured timeouts, and idempotent consumers can fit well. **For multi-hour tasks, consider durable handoff, step splitting, checkpoints, leases/fencing, and workflow orchestration** instead of holding a delivery unacked indefinitely. Publisher confirms protect the sending side, consumer ACKs protect the receiving side, while **idempotency and durable state persistence** are the foundation for handling jobs safely when redelivered after timeout or failover.
