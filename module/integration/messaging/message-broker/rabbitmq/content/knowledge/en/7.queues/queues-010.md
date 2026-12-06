# Queue Length Limits, Byte Capacity, and Overflow Behavior

**Chapter:** Queues  
**Module:** RabbitMQ — asynchronous messaging, exchange/queue/binding/routing, Java and Spring AMQP; connected with publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

A queue decouples **publisher send rate** from **consumer processing rate**. When a system receives 1,000 messages per second yet processes only 700 messages per second, the unprocessed remainder accumulates. Without limits and monitoring, a queue can consume massive disk space, slow down processing, or push the broker into resource exhaustion. Yet setting a limit without picking the right overflow behavior can also discard **valuable older messages**, reject **new messages**, or push data into a dead-letter queue nobody monitors.

This lesson explains how RabbitMQ applies **`max-length`**, **`max-length-bytes`**, and **`overflow`**, how to choose **`drop-head`**, **`reject-publish`**, or **`reject-publish-dlx`**, and how to combine queue limits with publisher confirms, consumer acknowledgements, dead-lettering, and load control.

> **Version scope:** Examples are based on RabbitMQ 4.4 and AMQP 0-9-1. Limits and overflow options differ between **classic queues** and **quorum queues**; verify against documentation for your exact release before applying to real systems. All capacity thresholds in this lesson are **hypothetical practice values**, not universal defaults or production recommendations.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish queue depth, Ready, Unacked, message count, total message body bytes, and actual disk usage.
2. Calculate backlog growth rate and estimate when a queue hits its limit when producers outpace consumers.
3. Explain `max-length`, `max-length-bytes`, and limit precedence between policies and queue arguments.
4. Describe the three behaviors `drop-head`, `reject-publish`, and `reject-publish-dlx`, and know which queue types support each.
5. Distinguish publisher confirm ACK/NACK, mandatory returns, consumer acknowledgements, dead-lettering, and broker resource alarms.
6. Configure limits via RabbitMQ policies, Java client, and Spring AMQP, and read back the **effective** configuration.
7. Run a lab exceeding limits, observe remaining messages, and handle publisher NACKs.
8. Propose limits alongside alerts, prefetch, retries, DLQs, and scaling strategies fitting business requirements.

## 2. Why Do Queues Need Limits?

Suppose a consumer takes 5 ms/message on average to process emails before external wait times. If publisher rate rises sustainably above processing capacity, messages queue up.

```mermaid
flowchart LR
    P["Publisher<br/>1,200 msg/s"] --> X{"Exchange"}
    X --> Q[("Queue<br/>backlog growing")]
    Q --> C["Consumer<br/>800 msg/s"]
    Q -.-> OBS["Monitor Ready, Unacked,<br/>message bytes, backlog age"]
    OBS --> DEC{"Near threshold?"}
    DEC -->|"Yes"| FLOW["Limit / throttle load / scale processing"]
```

In this example:

```text
Incoming message rate = 1,200 messages/sec
Processing rate       =   800 messages/sec
Backlog growth rate   =   400 messages/sec

After 60 seconds: 400 × 60 = 24,000 messages accumulated (approx.)
```

Assuming no lost messages, no retries, and steady rates, the time for backlog from 0 to hit **10,000 messages** is about `10,000 / 400 = 25 seconds`.

If the average body size is **2 KiB**, 24,000 bodies alone total about **46.9 MiB**:

```text
24,000 × 2,048 bytes = 49,152,000 bytes ≈ 46.9 MiB
```

**This is not the broker's actual disk usage.** Storage usage is also affected by message properties, metadata, indexes, segment logs, the number of queues receiving the message, quorum queue replication, and file compaction. Queue limits are a **backlog management** measure, not a substitute for measuring resources.

### 2.1. A Queue Is Not an Unbounded Buffer

Do not rely on an assumption that "the broker has enough RAM/disk for every message." A sustained traffic spike can cause:

- Wait latency exceeding SLAs even though the publish API returns quickly.
- Messages expiring via TTL before consumers reach them.
- Retries amplifying load and worsening backlogs.
- Disk/memory alarms triggering flow control or blocking publishers.
- Heavy disk writes/replication across the cluster, especially with quorum queues.
- Slow post-incident recovery if backlogs and logs grow huge.

Proper design must answer **at most how much work to hold, for how long, and what to do with excess load**.

### 2.2. Classify Messages Before Choosing Overflow

Choosing correctly depends on message value:

| Business Case | Are Old Messages Still Needed? | Design Direction |
|---|---|---|
| Temperature readings every 500 ms | Maybe only the latest state matters | Can drop stale data under an explicit policy |
| Inventory/order state changes | Usually must be kept completely or rebuilt from source logs | Avoid silent `drop-head` |
| Periodic report generation jobs | Need to cap queued jobs and wait privileges | Reject new requests or throttle enqueuing |
| Non-critical marketing notifications | May be dropped after some duration | TTL, quotas, DLQ, or sampling per product rules |
| Payment requests | Losing messages corrupts business state | Requires reliability design and safe retry capability |

**Never pick `drop-head` for critical business events** just to make Ready metrics look cleaner. When a queue overloads, decide explicitly which messages may be dropped and how senders learn the outcome.

## 3. Reading Queue Metrics Accurately

RabbitMQ typically reports three core counts:

- **Ready (`messages_ready`):** messages waiting to be delivered to a consumer.
- **Unacked (`messages_unacknowledged`):** messages delivered without consumer acknowledgement yet.
- **Total (`messages` in summary metrics):** usually Ready + Unacked at snapshot time; numbers can shift between polls.

```text
Queue: orders.work
  Ready   = 1,000
  Unacked =    50
  Total   = 1,050

One consumer acks 10 deliveries:
  Ready   = 1,000 (assuming no other activity)
  Unacked =    40
  Total   = 1,040
```

### 3.1. Which Messages Count Toward Length Limits?

Per RabbitMQ 4.4 queue length limit documentation:

- For **classic queues**, `max-length` and `max-length-bytes` count **Ready** messages.
- For **quorum queues**, in addition to Ready messages, they count delayed messages (including delayed retries) and messages **pending at-least-once dead-lettering**.
- **Unacked deliveries** already handed to consumers do not count toward the queue length limit in either queue type.

For example, a classic queue has `max-length=100`, `Ready=98`, `Unacked=40`. Total unfinished messages from the application's view is 138, yet **the queue has not exceeded max-length just because of 40 Unacked**.

```mermaid
flowchart TB
    Q["Classic queue"]
    Q --> R["Ready = 98<br/>counted toward max-length"]
    Q --> U["Unacked = 40<br/>not counted toward max-length"]
    R --> LIM{"max-length = 100"}
    U -.-> NOTE["Monitor separately<br/>and bound via prefetch/concurrency"]
```

Therefore, **queue length limits do not cap total in-progress/unfinished work across the entire system**. If consumers hold thousands of unacked deliveries, tune `basic.qos`/prefetch, consumer count, and processing time.

### 3.2. Message Count vs. Byte Count

Two queues can both hold 100 messages while body sizes differ drastically:

| Queue | Messages | Avg Body | Approx. Total Body |
|---|---:|---:|---:|
| `telemetry.small` | 100 | 0.5 KiB | 50 KiB |
| `report.large` | 100 | 100 KiB | 9.77 MiB |

Hence RabbitMQ allows limiting both **message count** and **total body bytes**. `max-length-bytes` considers only **body length**, excluding message properties, metadata, replication, or storage overhead. When monitoring, check `message_bytes_ready` and related metrics; do not divide raw disk usage backward expecting it to equal `max-length-bytes`.

## 4. Two Primary Limits: `max-length` and `max-length-bytes`

| **Policy** Key | Queue Argument on **Declare** | Unit | Meaning |
|---|---|---|---|
| `max-length` | `x-max-length` | Messages | Max number of messages counted toward queue length limit |
| `max-length-bytes` | `x-max-length-bytes` | Bytes | Total body bytes of messages counted toward the limit |
| `overflow` | `x-overflow` | String | How the broker behaves when either limit is reached/exceeded |

### 4.1. `max-length`: Message Count Limit

Example `max-length=3` on an empty queue with no consumers:

```text
Publish A → Ready: [A]
Publish B → Ready: [A, B]
Publish C → Ready: [A, B, C]
Publish D → queue is full

Outcome for D depends on overflow:
  drop-head       → [B, C, D]
  reject-publish  → [A, B, C]; D is rejected
```

This is a sequential model for explanation. Under live load, concurrent publishers/consumers and in-flight messages can cause observed metrics to vary transiently, especially on quorum queues.

### 4.2. `max-length-bytes`: Body Bytes Limit

Example setting `max-length-bytes=6` (6 bytes for illustration, not a real threshold):

```text
Message A: 2-byte body
Message B: 3-byte body
Message C: 4-byte body

After A+B: 2+3 = 5 bytes
If publishing C: 2+3+4 = 9 bytes > 6 bytes

drop-head: drops A; if still 7 bytes > 6, also drops B;
           keeps C with 4-byte body.
reject-publish: keeps A+B, rejects C.
```

In practice, use reasonable thresholds like 1 MiB or 10 MiB to observe without flooding messages. **Max bytes is not disk usage**; quorum queue storage also adds replicas and logs.

### 4.3. When Both Limits Are Specified

```json
{
  "max-length": 1000,
  "max-length-bytes": 1048576,
  "overflow": "reject-publish"
}
```

Whichever limit is hit first governs handling of the next message.

- With 1,000 messages of 100 bytes each: the **count** limit hits first.
- With only 400 messages of 4 KiB bodies each: total body is ~1.56 MiB, so the **byte** limit hits first.
- There is no rule guaranteeing "1,000 messages always equals 1 MiB" because body sizes vary.

**Note on single oversized messages:** a single body larger than the queue's byte limit is also subject to the overflow policy and broker behavior; never assume a message gets accepted and truncated. Set per-message size checks on producers, consumer schema validation, and broker `max_message_size` if required.

## 5. Three Overflow Policies When a Queue Is Full

The `overflow` setting decides what happens when a queue reaches its limit:

| Value | Affected Message | What Publishers Normally Observe | Best When |
|---|---|---|---|
| **`drop-head` (default when length limit set)** | Drops the **oldest** message at the head to make room for the new one; can dead-letter if DLX exists | New publish can receive confirm ACK; not a signal that "old messages were kept" | Stale data may be discarded under an explicit policy |
| **`reject-publish`** | Keeps old messages, **rejects new publishes** to the full queue | With confirms, broker sends **`basic.nack`** for the rejected publish | Critical tasks where producers must slow down / retry safely |
| **`reject-publish-dlx`** | Rejects new message and attempts to **dead-letter the rejected message** | Publisher receives `basic.nack`; also monitor DLX path | **Classic queue** cases needing to capture newly rejected messages via broker mechanics |

Quorum queues support **`drop-head`** and **`reject-publish`**, but **do not support `reject-publish-dlx`**. If designing quorum queues needing safe dead-lettering, see Section 10.

### 5.1. `drop-head`: Evict Old Messages

```mermaid
flowchart LR
    P["Publish D"] --> Q[("Full queue<br/>A, B, C")]
    Q -->|"drop-head"| OLD["Drop A"]
    Q --> NEW[("Queue afterward<br/>B, C, D")]
    OLD -.->|"DLX if configured<br/>and routable"| DLQ[("Dead-letter queue")]
```

With `max-length=3` and no consumer, publishing `A, B, C, D` leaves `B, C, D` Ready. If the source queue has a dead-letter exchange and matching binding, older messages evicted due to queue length can be dead-lettered.

Distinctions to keep clear:

- **Eviction due to overflow** is an **intentional broker action per policy**, even if messages were sent with persistent delivery mode.
- The publisher that earlier received a confirm for `A` **receives no mandatory follow-up notice** when `A` is later evicted. Confirm only covers acceptance/processing at publish time.
- If no DLX is configured, or routing/writing to the target fails, **never assume data landed safely in a DLQ**.
- With multiple consumers or message priorities, "head of the queue" follows internal structures and queue type rules; do not assume you can always reconstruct global business ordering.

This model suits **latest telemetry** where stale snapshots can be dropped, yet is dangerous for payment commands or state-changing events that must all execute.

### 5.2. `reject-publish`: Keep Old Messages, Reject New Ones

```mermaid
flowchart LR
    P["Publish D"] --> Q[("Full queue<br/>A, B, C")]
    Q -->|"reject-publish"| N["Publisher receives<br/>basic.nack if confirms on"]
    Q --> KEEP[("Queue keeps<br/>A, B, C")]
```

When receiving a NACK because a queue is full, the application should:

1. Identify the message and **rejection reason** via confirm/metrics/logs per observability setup.
2. Pause or throttle sending using backoff/jitter; **do not spin-retry tightly**.
3. If business data must not be lost, store events in a **transactional outbox** or durable store before publishing, marking them sent only upon proper confirmation.
4. When retrying the same task, keep `eventId`/idempotency keys stable so downstream deduplicates safely.
5. Emit metrics for NACKs, queue depth, wait time, and trigger alerts.

**A NACK is not an automatic RabbitMQ retry command for the publisher.** The publisher/application layer decides handling policy. NACKs can also stem from other causes; never conclude "queue full" without checking config and broker state.

### 5.3. `reject-publish-dlx`: Reject Yet Forward to DLX

For **classic queues**, RabbitMQ supports `reject-publish-dlx`: besides rejecting the new message, the broker also sends the rejected message down the **dead-letter** path if a DLX is configured and routable.

```mermaid
flowchart LR
    P["Publish D"] --> Q[("Full classic queue<br/>A, B, C")]
    Q -->|"reject-publish-dlx"| NO["Publisher receives<br/>confirm NACK"]
    Q -.->|"Dead-letter D"| DX{"DLX"}
    DX --> PARK[("Overflow DLQ")]
```

The publisher still sees a **NACK**, meaning publishing to the target queue was rejected. The message can appear in another dead-letter queue per configuration, yet the application must not blindly assume every NACK was durably saved in a DLQ.

**Quorum queues do not support this overflow value.** For critical workloads needing safety, `reject-publish` + outbox/retry keeps the event source easier to control, while the queue's DLX handles deliveries already accepted into the queue that hit reject/TTL/delivery limit.

### 5.4. One Publish Routed to Multiple Queues

A message can route via a fanout/topic exchange to **multiple queues**. If one queue is full with `reject-publish` while another still has room, RabbitMQ can **NACK the publisher because at least one queue rejected**, while the remaining queues **still accept the message**.

```mermaid
flowchart LR
    P["Publisher: event E"] --> X{"Fanout exchange"}
    X --> Q1[("Queue A: full<br/>reject-publish")]
    X --> Q2[("Queue B: has room")]
    Q1 -.-> N["Confirm NACK"]
    Q2 --> OK["E may already be stored in B"]
```

**There is no atomic rollback across all target queues for a single publish.** If the publisher retries `E` due to the NACK, queue B may receive a **second copy**. This is a major reason consumers must support **idempotency**, especially in fanout or event-driven architectures.

Also do not confuse an overflow publish NACK with `basic.return` when `mandatory=true` finds no route: a queue being routed to and rejecting due to being full is a **capacity** event, not a "missing binding" error.

## 6. Prefer Policies Over Hardcoded Limits

RabbitMQ supports configuring limits in two ways:

- **Policy:** managed by the broker, matched to queues by name/type, changeable while apps run; **recommended** for tunable settings like limits and overflow.
- **Client x-arguments:** supplied at queue declaration, e.g., `x-max-length`, `x-max-length-bytes`, `x-overflow`. Fine for self-contained labs, yet changing them may require topology migration if the queue already exists.

### 6.1. Example Configuring a Queue via Policy

Suppose vhost is `/` and queue name is `lab.limit.orders`:

```bash
rabbitmqctl set_policy lab-limit-orders '^lab\.limit\.orders$' \
  '{"max-length":1000,"max-length-bytes":1048576,"overflow":"reject-publish"}' \
  --apply-to queues --priority 10
```

Explanation:

- `^lab\.limit\.orders$` is a regex matching **the exact queue name**. Dots are escaped so they do not match arbitrary characters.
- `max-length:1000` caps the number of messages counted toward length.
- `max-length-bytes:1048576` caps total body bytes at **1 MiB**.
- `overflow:reject-publish` protects existing queued messages by rejecting new publishes.
- `--apply-to queues` targets matching queues; policies are vhost-scoped.
- `--priority 10` decides which policy wins when multiple policies match; it does not resolve every conflict with x-arguments or operator policies.

The command above uses **Bash** quoting. In Windows PowerShell 5.x, JSON arguments require different escaping; you can configure via **Management UI → Admin → Policies** with the exact fields above, or follow PowerShell examples in official RabbitMQ docs.

Read back configuration:

```bash
rabbitmqctl list_policies -p /
rabbitmqctl list_queues -p / name arguments policy messages_ready message_bytes_ready messages_unacknowledged
```

Besides CLI, open the queue in the Management UI to inspect **effective policy** and arguments. If a queue fails to match the regex or is overridden by another policy, merely seeing a policy name exist is not enough.

### 6.2. Configuring via `x-arguments` in Java

For new queues, the Java AMQP 0-9-1 client supports:

```java
import com.rabbitmq.client.Channel;
import java.util.HashMap;
import java.util.Map;

public final class LimitedQueueDeclaration {
    public static void declare(Channel channel) throws Exception {
        Map<String, Object> args = new HashMap<>();
        args.put("x-max-length", 1000);
        args.put("x-max-length-bytes", 1_048_576);
        args.put("x-overflow", "reject-publish");

        channel.queueDeclare(
                "lab.limit.orders", true, false, false, args);
    }
}
```

**Do not redeclare the same queue in another application with different arguments** expecting policies to "auto-sync" them. Differing x-arguments can trigger `406 PRECONDITION_FAILED` and close the channel due to inequivalence. In production, prefer policies for tunable limits and reserve fixed queue arguments for truly immutable settings.

### 6.3. Which Value Takes Effect on Overlapping Configs?

RabbitMQ has **regular policies**, **operator policies**, and **client arguments**. For `max-length`/`max-length-bytes` limits, when the same key is set in multiple places, the Queue Length Limit documentation states the **smaller value** between policy and arguments takes effect; operator policies can enforce stricter ceilings.

Example:

| Configuration | Illustrative Effective Result |
|---|---|
| Policy `max-length=1000`, argument `x-max-length=200` | **200** |
| Policy `max-length=1000`, argument `x-max-length=2000` | **1000** |
| Policy `max-length=1000`, operator policy cap `500` | **500** (unless a lower limit exists) |
| Only policy `max-length=1000`, no argument | **1000** |

**Do not generalize the "smallest value wins" rule to every argument type.** For `overflow` (a string), precedence depends on config source and queue type: operator policies can dictate behavior, and quorum queues have their own precedence rules for `x-overflow`. To avoid ambiguity, configure overflow in **one agreed place** and verify effective policy/arguments directly.

### 6.4. When Are Operator Policies Used?

An **operator policy** is a platform-level resource protection guardrail. For instance, a platform team caps certain queues so applications cannot create unbounded backlogs via x-arguments. This helps when multiple teams share a broker.

However, **operator policies do not solve business requirements**. If an application requires zero message loss, developers must know the cap to design retries, idempotency, backpressure, and rejection handling. Protecting the broker without informing senders turns an operational safeguard into silent data loss.

## 7. Three Questions to Ask Before Choosing Overflow Behavior

### 7.1. Which Messages May Be Dropped?

If data is the **latest state snapshot**, dropping stale messages can make sense when fresh updates keep arriving. If each message is an **unrecreatable business command**, avoid `drop-head`.

### 7.2. Who Takes Responsibility When New Messages Are Rejected?

With `reject-publish`, the publisher must handle **negative confirms** and retain the event to retry per policy. If an HTTP endpoint already returned "accepted" before the event was durably persisted anywhere, requests risk being lost.

**Transactional outbox** solves this for critical events: save the business record and outbox row in the same DB transaction, publish via a background relay, and mark sent only upon verified confirm. Outbox and consumer idempotency must go hand in hand for at-least-once delivery.

### 7.3. Can Limits Cause Cascading Impact?

In fanout designs, one full queue can trigger publisher NACKs even while sibling queues succeeded. In retry/DLQ pipelines, retry queues or DLQs also have limits; if they fill up, error-handling paths can break. Design **limits across the full queue chain**, not just the first queue.

## 8. Hands-On Lab: Comparing `drop-head` and `reject-publish`

**Requirements:** RabbitMQ AMQP 0-9-1 running in an **isolated lab**, suitable Java/JDK, and queue declaration permissions. Never run delete or policy-change experiments on real business queues. Examples assume classic queues and **no consumers** while inspecting Ready.

### 8.1. Prepare RabbitMQ

If you do not yet have a lab RabbitMQ, run an image with Management UI locally:

```bash
docker run -d --name rabbitmq-queue-limit-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Verify:

```bash
docker exec rabbitmq-queue-limit-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-queue-limit-lab rabbitmq-diagnostics -q server_version
```

Management UI: `http://127.0.0.1:15672` with `labuser`/`labpass`.

If ports are occupied, adjust the **host ports** and update the client. Using simple default credentials is appropriate only on an isolated lab host; production requires proper secrets, least privilege, and TLS where applicable.

### 8.2. Declare Two Queues and Policies

Create two **classic**, **durable** queues with no consumers:

- `lab.limit.drop`
- `lab.limit.reject`

You can create them in Management UI under Queues and Streams, or the Java code in Section 8.3 will create them when run. **Do not set limit x-arguments on the queues in this example**, since we are practicing broker policies.

Create policies via CLI inside the container. To avoid JSON quoting issues across shells with `docker exec`, run commands inside a **container shell** or create policies directly in Management UI. Linux/Bash syntax:

```bash
rabbitmqctl set_policy lab-limit-drop '^lab\.limit\.drop$' \
  '{"max-length":3,"overflow":"drop-head"}' \
  --apply-to queues --priority 10

rabbitmqctl set_policy lab-limit-reject '^lab\.limit\.reject$' \
  '{"max-length":3,"overflow":"reject-publish"}' \
  --apply-to queues --priority 10
```

Both policies have distinct names and regexes, so they do not overlap. Check in UI or:

```bash
rabbitmqctl list_policies -p /
rabbitmqctl list_queues -p / name policy arguments messages_ready
```

### 8.3. Java Publisher with Per-Message Confirm

For a plain Maven Java project:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

The program below publishes four messages to each queue via the **default exchange**. With no consumers, queues retain Ready messages for comparison. Each publish waits for publisher confirm to detect NACKs rather than blindly trusting `basicPublish(...)` returning without exception.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public final class QueueLimitOverflowLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        try (Connection connection =
                     factory.newConnection("queue-limit-lab");
             Channel channel = connection.createChannel()) {

            // Lab uses policies: do not hardcode max-length in arguments.
            channel.queueDeclare("lab.limit.drop",
                    true, false, false, null);
            channel.queueDeclare("lab.limit.reject",
                    true, false, false, null);

            channel.confirmSelect();

            sendFour(channel, "lab.limit.drop");
            sendFour(channel, "lab.limit.reject");
        }
    }

    private static void sendFour(Channel channel, String queue)
            throws Exception {
        for (int i = 1; i <= 4; i++) {
            String body = queue + "/message-" + i;

            channel.basicPublish(
                    "", queue,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    body.getBytes(StandardCharsets.UTF_8));

            try {
                channel.waitForConfirmsOrDie(5000);
                System.out.println("CONFIRMED: " + body);
            } catch (Exception notConfirmed) {
                // Do not conclude from NACK/timeout that broker definitely
                // never received the message in every scenario.
                System.out.println("NOT CONFIRMED: " + body
                        + " - " + notConfirmed.getClass().getSimpleName());
            }
        }
    }
}
```

**Important when rerunning:** use a **fresh lab/vhost or empty queues** to compare exactly four messages. If queues retain Ready messages from a prior run, counts will differ. Never purge someone else's queue. With concurrent publishers on multiple channels, results may not match the simple ordering of this example.

**Code simplifications:** `waitForConfirmsOrDie` only checks confirm/nack/timeout at channel scope; the catch block only **logs** rather than persisting unconfirmed messages. Production apps must classify errors, keep source records, retry with backoff, and apply idempotency. Never include PII in demo message bodies/logs.

### 8.4. Expected Results

| Queue | Limit | Overflow | Confirmed Publishes | Ready Messages After Test |
|---|---:|---|---|---|
| `lab.limit.drop` | 3 | `drop-head` | Usually all 4 receive confirm ACK | `message-2`, `message-3`, `message-4` |
| `lab.limit.reject` | 3 | `reject-publish` | First 3 ACK; 4th receives NACK | `message-1`, `message-2`, `message-3` |

Notice `drop-head` keeps the three **most recent** messages, whereas `reject-publish` keeps the three messages **that entered the queue first**. That is the key difference between the two behaviors.

Read back:

```bash
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged message_bytes_ready policy arguments
```

If consumers read the queue during the test, Ready drops. If policies were not applied, all four messages stay. If conflicting queue arguments exist, check effective values before concluding.

### 8.5. Testing Dead-Lettering on Overflow

**Advanced classic-queue-only exercise:**

1. Create direct exchange `lab.limit.dlx` and durable queue `lab.limit.overflow.dlq`.
2. Bind the DLQ to `lab.limit.dlx` with key `overflow`.
3. On a **dedicated** classic source queue like `lab.limit.reject.dlx`, configure policy:
   - `max-length = 3`
   - `overflow = reject-publish-dlx`
   - `dead-letter-exchange = lab.limit.dlx`
   - `dead-letter-routing-key = overflow`
4. Without consumers, publish four messages with confirms.
5. Verify the source queue holds the first three messages and the DLQ receives the fourth if DLX/binding succeeded; the publisher still observes a NACK for the rejected publish.

Policy example (run strictly in lab):

```bash
rabbitmqctl set_policy lab-limit-overflow-dlx '^lab\.limit\.reject\.dlx$' \
  '{"max-length":3,"overflow":"reject-publish-dlx","dead-letter-exchange":"lab.limit.dlx","dead-letter-routing-key":"overflow"}' \
  --apply-to classic_queues --priority 10
```

Here `--apply-to classic_queues` intentionally limits scope because quorum queues **do not support `reject-publish-dlx`**. Dead-lettering outcomes depend on the DLQ, topology, and resource state; **never assume every message always reaches the DLQ across all failure modes**.

### 8.6. Comparing Behavior with a Delivered, Unacked Message

Separate experiment on a fresh queue:

1. Set `max-length=3`, publish three messages.
2. Run a manual-acknowledgement consumer, receive one message, and **do not ACK**.
3. Observe Ready drops and Unacked increases.
4. Publish one more message and inspect Ready/Unacked.
5. Stop the consumer before ACK and observe redelivery/requeue.

**Conclusion:** Unacked messages are not counted directly in queue length limits. Depending on redelivery timing, the queue may regain a message upon requeue; monitor Ready, Unacked, ACK counts, and consumer state. **Never use `max-length` to cap the number of in-flight deliveries being processed.**

## 9. Spring AMQP Integration Example

In Spring, `RabbitTemplate` publishes and `@RabbitListener` consumes; queue declarations can be managed via `Queue`/`RabbitAdmin` beans. The example below leaves limits in **broker policies** so they can be tuned without changing Java code.

### 9.1. Declaring a Named Queue

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QueueCapacityConfig {

    @Bean
    Queue boundedOrderQueue() {
        // Length/overflow limits governed by RabbitMQ policy.
        return QueueBuilder.durable("orders.work").build();
    }
}
```

Operations can apply a policy to `^orders\.work$`. Omit `x-max-length` in Java if you want dynamic updates via policy, avoiding overlapping configurations.

**Version note:** the AMQP 0-9-1 dependency must match Spring Boot. Boot 3.x typically uses `spring-boot-starter-amqp`; in Boot 4.2, the starter for Spring Rabbit AMQP 0-9-1 is `spring-boot-starter-rabbitmq`. Use your matching parent/BOM to manage versions.

### 9.2. Publisher Configuration with Confirms

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Load password via environment variable SPRING_RABBITMQ_PASSWORD
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

- `publisher-confirm-type: correlated` enables receiving correlated publish ACK/NACK callbacks.
- `publisher-returns` and `mandatory` help detect **unroutable** publishes; **they do not replace confirm NACKs on full queues**.
- `prefetch` and `concurrency` bound in-flight deliveries at consumers; they **do not increase `max-length`**.
- Passwords should come only from secrets/environment variables; never commit production credentials.

### 9.3. Publisher Handling Negative Confirms

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
public class OrderWorkPublisher {
    private final RabbitTemplate template;

    public OrderWorkPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CorrelationData enqueue(String payload) {
        String id = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(id);

        template.convertAndSend(
                "", "orders.work", payload, correlation);

        // CorrelationData lets callers track async confirms;
        // returning does not mean durably stored or business-processed.
        return correlation;
    }
}
```

Handle `CorrelationData`/`ConfirmCallback` results matching your Spring AMQP version; in real applications, tie confirms to an **outbox event ID** to update status and retry unsent rows. If using `ConfirmCallback`, configure it centrally on `RabbitTemplate` so multiple components do not overwrite each other's callbacks.

When a queue is full with `reject-publish`, RabbitMQ returns **publisher confirm NACK** for rejected messages; handle NACKs with retry/backoff policies. If a message routed to multiple queues and only one rejected, others may still keep copies; consumers must be idempotent.

### 9.4. Consumer Bounding In-Flight Deliveries

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderWorkConsumer {
    private final OrderService orderService;

    public OrderWorkConsumer(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(queues = "orders.work")
    public void onOrderWork(String payload) {
        orderService.processOnce(payload);
        // Listener succeeds: container AUTO acks per config.
        // processOnce must persist state and guard against duplicate execution.
    }
}
```

`OrderService` and `processOnce(...)` represent application business logic. This listener illustrates the relationship among **concurrency**, **prefetch**, **processing duration**, and **backlog**, not a complete retry framework. When a listener fails, requeue/DLQ behavior depends on error handlers and container config.

## 10. Differences When Using Quorum Queues

Quorum queues are designed to durably store/replicate data using Raft consensus. Quorum queues still support `max-length`, `max-length-bytes`, and overflow, with these important differences:

| Aspect | Classic Queue | Quorum Queue |
|---|---|---|
| `max-length` | Yes | Yes |
| `max-length-bytes` | Yes | Yes |
| `drop-head` | Yes | Yes |
| `reject-publish` | Yes | Yes |
| `reject-publish-dlx` | **Yes** | **Not supported** |
| Messages counted toward limit | Ready | Ready **plus** delayed messages / at-least-once DLX pending per quorum rules |
| Consumer Unacked | Not counted | Not counted |
| Strictness on `reject-publish` cap | Consider concurrency/routing | **Can briefly overshoot** due to in-flight messages; not an absolute hard cap |
| At-least-once dead-lettering | Not via quorum model | Yes when configured properly; requires `reject-publish` |

### 10.1. Why Can `reject-publish` Overshoot on Quorum Queues?

A quorum queue must notify publishing channels that the queue hit its threshold. While notifications propagate, messages already in flight over the network or processed concurrently may push the actual count slightly past `max-length` before every publisher stops.

**Do not treat `max-length=1000` as a mathematical guarantee that a quorum queue will never hold 1,001 messages.** If an absolute quota is required, enforce admission limits at the application ingress or business layer as well.

### 10.2. At-Least-Once Dead-Lettering and Overflow

For quorum queues, RabbitMQ supports **at-least-once dead-lettering** when properly configured. A key prerequisite is **`overflow=reject-publish`**; `drop-head` is incompatible with that guarantee and can degrade dead-lettering to at-most-once.

In at-least-once mode, messages awaiting safe transfer to the DLX/destination queue can remain held in the source quorum queue and **count toward queue limits**. If the DLX is missing, unroutable, or the destination queue does not confirm, pending messages can accumulate and cause the source queue to **reject new publishes**.

```mermaid
flowchart LR
    P["Publisher"] --> Q[("Source quorum queue")]
    Q -->|"Needs dead-lettering"| DLX{"DLX"}
    DLX --> DEST[("Target DLQ")]
    DEST -.->|"Unconfirmed / unavailable"| HOLD["Source keeps pending message<br/>counted toward queue limit"]
    HOLD -.-> REJECT["May hit max-length<br/>→ reject-publish"]
```

This is an **intentional trade-off** between data safety and accepting further load. Do not switch from `reject-publish` to `drop-head` on a source quorum queue with pending at-least-once dead-lettering without evaluating the risk of losing pending messages.

**Important distinction:** `reject-publish-dlx` is a classic queue overflow mode; **at-least-once dead-lettering** is a safe dead-letter forwarding mechanism on quorum queues. They are not two names for the same feature.

### 10.3. On What Criteria Should You Pick Quorum vs. Classic?

Do not choose quorum merely to enforce queue limits. Both support basic length limits. Quorum fits when messages require high durability/replication and you accept storage, network, and quorum-availability costs; classic can fit simple labs, workloads not needing replication, or classic-specific features.

A **single-node lab** does not demonstrate quorum queue high availability. Testing node fault tolerance requires a multi-node cluster, proper member placement, and structured node-failure tests.

## 11. How Queue Limits Differ from TTL, `max_message_size`, and Disk Alarms

These mechanisms **do not replace each other**:

| Mechanism | What Does It Limit? | When Does It Take Effect? |
|---|---|---|
| **`max-length`** | Number of messages counted toward queue length | When queue backlog reaches threshold |
| **`max-length-bytes`** | Total **body** bytes of counted messages | When body backlog gets large |
| **Message TTL (`message-ttl` or `expiration`)** | How long a message may wait in a queue per semantics | When message expires; can dead-letter if configured |
| **Queue TTL (`expires`)** | How long a queue stays unused per broker rules before deletion | Not a message-count limit |
| **Broker `max_message_size`** | Size of a **single** publishable message | Oversized messages can be rejected before entering a queue |
| **`prefetch`** | Unacked deliveries sent to a consumer | Caps consumer in-flight work |
| **Disk/memory alarms** | Broker/node resources | Can block or throttle publishers globally, not just one queue |
| **Application rate limit / admission control** | Request rate or accepted jobs | Sheds/manages load before reaching the broker |

For example, a message sitting 3 hours with a 30-minute TTL expires before hitting a large length limit. Conversely, a queue with `max-length=100` where each body is 10 MiB still grows massive without a byte limit.

### 11.1. Backpressure Does Not Happen Automatically Just Because `max-length` Is Set

If overflow is `drop-head`, publishers keep getting confirm ACKs and keep sending while older messages vanish. The system **never slows down**.

If overflow is `reject-publish`, publishers get NACK signals, yet you still need **code handling NACKs** to actually throttle upstream. If publishers ignore NACKs, this turns into silent work loss.

Broker disk/memory flow control is a broader safeguard that can slow multiple publishers. Do not confuse "connection blocked" with NACKs from one full queue.

### 11.2. Body Byte Limits Are Not a Disk Budget

One message routed into three queues consumes storage across **three separate queues**, and quorum queues replicate logs across nodes. A queue capped at 1 MiB of bodies does not mean its disk footprint is at most 1 MiB. Also monitor disk usage, WAL/segments, memory, replication overhead, and unacked/delayed messages.

## 12. Monitoring and Alerting

A system needs at minimum:

| Metric / Signal | Question to Answer |
|---|---|
| `messages_ready` | Is the waiting backlog growing? |
| `messages_unacknowledged` | Are consumers holding too many unacked deliveries? |
| `message_bytes_ready` | Is body backlog approaching the byte limit? |
| `publish rate` and `ack/deliver rate` | Does incoming rate exceed processing rate sustainably? |
| `publisher confirm nack/timeout rate` | Are publishers being rejected or losing publish results? |
| `dead-letter rate`, DLQ Ready, DLQ age | Are messages being dropped or routed to failure queues? |
| `queue policy/arguments` | Are limits actually applied to the intended queues and types? |
| `disk_free, memory alarm, connection flow` | Is the broker hitting global resource pressure? |
| `consumer count, processing latency, prefetch` | Do consumers have capacity, or are they stalled downstream or over-prefetched? |
| **Oldest message age / end-to-end latency** | Is work missing SLAs even when queue depth looks modest? |

To inspect a queue:

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged message_bytes_ready \
  consumers arguments policy
```

If RabbitMQ runs in a container:

```bash
docker exec rabbitmq-queue-limit-lab \
  rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged message_bytes_ready \
  consumers arguments policy
```

These commands use Bash line continuations; write them on one line in PowerShell. Cross-check CLI with Management UI or metric exporters. Because metrics change continuously, **never infer a publish vanished from a single Ready snapshot**: consumers might have ACKed it, or TTL/DLX/overflow might have acted on it.

### 12.1. Example Alert Rules

Suppose business policy tolerates at most 10,000 Ready messages and wait times under 2 minutes. An **illustrative** alert setup:

- **Warning:** Ready reaches 70–80% of threshold for several minutes, or message age climbs steadily.
- **Critical:** Ready nears max limit, NACKs spike, or wait time breaches SLA.
- **Incident:** DLQ grows rapidly, publisher retries fail, disk alarm fires, or consumers disconnect.
- **Recovery:** Ready and message age drop, publisher confirms stabilize, no new overflow rejections.

Final thresholds must match real payloads, throughput, recovery speed, and product SLOs. A queue with 1,000 Ready taking 10 seconds per message can be worse than 10,000 Ready taking 1 ms each.

## 13. Capacity Planning and Cluster Operations

### 13.1. Estimating Backlog and Time to Hit Limits

Notation:

- `λ_in`: incoming rate (messages/sec).
- `λ_out`: sustainable processing/ACK rate (messages/sec).
- `B_0`: initial Ready backlog.
- `L`: policy message limit.

Assuming steady rates, no retries/TTL/drops, and `λ_in > λ_out`:

```text
Backlog after t seconds ≈ B0 + (λ_in - λ_out) × t

Approximate time to reach L:
t_full ≈ (L - B0) / (λ_in - λ_out)
```

Example `B0=2,000`, `L=10,000`, `λ_in=900/s`, `λ_out=500/s`:

```text
Growth rate = 400/s
Remaining headroom = 8,000 messages
t_full ≈ 8,000 / 400 = 20 seconds
```

**This is a planning estimate**, not an exact per-publish formula due to in-flight messages, unacked deliveries, delayed retries, byte limits, quorum overshoot, and dynamic rates. Always build in safety margins.

If publish rate drops to 200/s while consumers keep processing 500/s, net backlog drains at ~300/s. Time to drain backlog `B` is roughly `B/300`, though new messages, retries, and DLQs can shift this.

### 13.2. Order of Actions When Queues Frequently Fill Up

1. **Identify the bottleneck:** are consumers failing, stalled on DB/HTTP, CPU-starved, or blocked by prefetch/locks?
2. **Check publish anomalies:** buggy producer loops, valid traffic bursts, retry storms, missing rate limits?
3. **Protect critical data:** outbox/publisher confirms/idempotency before changing overflow modes.
4. **Throttle upstream:** bounded ingress, admission control, rate limits, backoff/jitter, and circuit breakers.
5. **Scale consumption:** add consumers if downstream can absorb load; tune prefetch by measurement.
6. **Tune limits:** set `max-length` and `max-length-bytes` to tolerable backlog bounds; never raise limits just to hide broken consumers.
7. **Monitor DLQs and replay:** keep error queues from overflowing, looping, or losing forensic data.

### 13.3. Clusters and Quorum

In clusters:

- Quorum queues replicate, so large backlogs impact multiple nodes.
- Adding nodes does not automatically scale **one specific queue's** throughput linearly; consumer/queue partitioning and workload shape decide that.
- Disk alarms, flow control, and limits on one queue can affect multiple producers.
- Rolling upgrades, policy updates, and queue type changes must follow supported procedures; never assume a policy can turn a classic queue into a quorum queue.

**Never delete queues or volumes to clear production backlogs** without an explicit data-loss/backup approval procedure.

## 14. Configuration Pitfalls and Diagnostics

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Queue exceeds expected Ready limit | Policy didn't match, checking wrong queue/vhost, or quorum overshoot/lag | Inspect effective policy/arguments, queue type, Ready count |
| Messages missing despite confirm ACKs | `drop-head` evicted older messages after confirm; or TTL/consumer logic | Inspect overflow, DLQ, delivery rates, business audit |
| Publisher gets NACK when queue is full | `reject-publish` or `reject-publish-dlx` triggered | Check policy, depth, broker logs, and confirms |
| Publisher gets NACK yet one consumer still processed the event | Message routed to **multiple queues**, only one rejected | Inspect binding graph and idempotency |
| Enabling `reject-publish-dlx` on quorum does not work | Quorum does not support this overflow mode | Check queue type; switch to `reject-publish` and suitable retry/DLX design |
| Policy changed yet behavior didn't match expectation | Conflict with x-arguments/operator policy or queue unmatched | Inspect arguments, policy, operator policy, and effective values |
| Updating `x-max-length` causes `PRECONDITION_FAILED` | Queue already exists with inequivalent arguments | Keep topology intact; adjust via policy or controlled migration |
| Low Ready yet very high Unacked | Consumers holding unacked deliveries; length limit excludes Unacked | Check prefetch, consumer count, processing latency |
| DLQ does not receive overflowed messages | Wrong DLX/binding, missing permissions, or target failed/full | Check DLX, routing key, source/target queues, and logs |
| Broker blocked even though individual queues look under limit | Node/connection disk/memory alarms or flow control | Check resources, alarms, ingress/egress rates |
| Quorum source fills up because DLX target is unavailable | Pending at-least-once dead-lettered messages count toward limit | Check strategy config, DLX target confirms, and pending count |
| Set `max-length-bytes=1048576` yet disk exceeds 1 MiB | Limit counts only bodies, excluding metadata, replicas, segments | Measure actual disk/queue storage and replication |

### 14.1. Distinguishing Publisher "Reject" from Consumer "Reject"

- `reject-publish`: **queue rejects a new publish** due to overflow; publisher receives confirm NACK if using confirms.
- `basic.reject`/`basic.nack(requeue=false)`: **consumer rejects a received delivery**, potentially dead-lettering per queue policy.

Similar names, **different stages**. Never have consumers call `basic.reject` to "signal the publisher the queue is full"; publishers observe capacity via confirms and dedicated telemetry.

### 14.2. Do Not Confuse with Mandatory Returns

`mandatory=true` requests returning a message when **no target queue matched routing**. When a message routes to a queue that is full and rejects via overflow, look for **confirm NACK**. Never treat the absence of `basic.return` as proof that every target queue accepted the message.

## 15. End-of-Lesson Exercises

### Exercise 1 — Choosing Overflow by Business Need

For each message category, choose overflow behavior, durable source strategy, and full-queue handling:

| Scenario | Suggested Design Direction |
|---|---|
| Sensor snapshots emitted 20 times/sec, only latest value matters | `drop-head` can fit if dropping stale readings is explicitly accepted |
| Every message is a debit/inventory-hold command | `reject-publish` + publisher confirm + outbox/idempotency; never silently drop old messages |
| High-volume, low-importance debug logs | Cap by bytes/TTL, sampling, and documented drop policy |
| Malformed messages needing investigation | Bounded DLQ/quarantine with triage process; never use overflow as a schema error handler |
| Quorum queue with at-least-once DLX | Use `reject-publish`, monitor pending dead-letters and target DLX |

### Exercise 2 — Predicting Behavior at the Limit

A classic queue with no consumers has `max-length=3`; publish `A, B, C, D, E`.

1. With `drop-head`, which messages stay in the queue? Do publisher confirms tell you older messages were dropped?
2. With `reject-publish`, which messages stay in the queue? How should the publisher handle D/E?
3. With `reject-publish-dlx` and a valid DLX, what do the source queue and DLQ contain at the end?
4. If a fanout exchange routes D to two queues where only one is full with `reject-publish`, can the publisher receive a NACK while the other queue kept D?
5. If a consumer holds two Unacked messages, do they count toward a classic queue's `max-length`?

**Hints:** `drop-head` keeps the three newest; `reject-publish` keeps the first three accepted; `reject-publish-dlx` exists only on classic queues and needs DLX verification.

### Exercise 3 — Setting Capacity Thresholds

A queue receives 600 msg/s, consumers process 450 msg/s, average body is 1 KiB. Compute:

1. Backlog growth rate.
2. Accumulated messages and body bytes after 2 minutes.
3. Approximate time to hit `max-length=9000` starting from empty.
4. If `max-length-bytes=4 MiB` is set alongside it, which limit hits first assuming fixed 1 KiB bodies?
5. At what threshold would you alert to leave room to throttle before publishers get NACKs?

**Approximate check answers:** grows at `150 msg/s`; after 120 seconds, `18,000 messages` and `17.58 MiB` of bodies; hits 9,000 messages in about `60 seconds`. A 4 MiB body limit corresponds to `4096 messages × 1 KiB`, hitting first around `27.3 seconds`. Real numbers must be measured because payloads vary, consumers hold in-flight deliveries, and limits depend on queue type.

### Exercise 4 — Production Incident Scenario

Over 10 minutes, Ready rises from 1,000 to 80,000; NACKs begin appearing while a DLQ also nears full.

Build a response plan covering:

1. Checking active consumer count, processing duration, DB pools, and downstream errors.
2. Checking whether publish/retry sources changed after a recent release.
3. Reading effective limits, queue types, overflow settings, and active policies/operator policies.
4. Stopping retry storms while preserving ability to reprocess necessary data.
5. Maintaining observability, DLQ triage, and business stakeholder updates.
6. Measuring backlog drain and time back within SLA.

Never "quick-fix" by switching a transactional queue to `drop-head` without evaluating the consequences.

## 16. Production Adoption Checklist

- [ ] Classify which messages may be dropped and which must be kept/retried.
- [ ] Measure publish rates, ack rates, Ready/Unacked backlog, and body bytes.
- [ ] Set `max-length` and `max-length-bytes` based on processing capacity and storage budget.
- [ ] Choose `overflow` matching business rules and **queue type** (classic/quorum).
- [ ] Use policies for tunable limits; understand interactions with x-arguments/operator policies.
- [ ] Read back effective policy/arguments after deployment.
- [ ] Enable publisher confirms; distinguish ACK, NACK, timeout, and mandatory returns.
- [ ] On NACK, implement retry/backoff/jitter, outbox or durable source, and idempotency.
- [ ] With `drop-head`, explicitly document acceptance of stale-message loss and monitor dead-lettering if used.
- [ ] With `reject-publish-dlx`, restrict to classic queues and test the DLX target.
- [ ] With quorum at-least-once dead-lettering, configure `reject-publish` and monitor pending counts.
- [ ] Give consumers sensible prefetch/concurrency; never hold unbounded Unacked deliveries.
- [ ] Alert on queues nearing limits, rising NACKs, disk/memory alarms, and DLQs.
- [ ] Rehearse broker restarts, full queues, failing dead-letter targets, and duplicate publisher retries.
- [ ] Manage vhost/policy permissions, TLS, and secrets properly; never test destructive deletes in production.

## 17. Summary and Official References

**Key takeaways:**

- `max-length` caps **message count** and `max-length-bytes` caps **total body bytes** counted toward queue length; do not mistake them for total disk usage or Unacked counts.
- **`drop-head`** evicts older messages for newer ones; **`reject-publish`** keeps older messages and NACKs new publishes; **`reject-publish-dlx`** also forwards rejected new messages via DLX, **supported only on classic queues**.
- A single publish can be accepted by one queue and rejected by another, so a publisher NACK **does not guarantee no queue received the message**. Idempotency remains mandatory on retry.
- **Queue limits do not replace backpressure, outbox, confirms, consumer acks, prefetch, DLQs, and capacity planning.**
- On quorum queues, limits can be slightly exceeded due to in-flight publishes, and pending at-least-once dead-letter messages count toward the budget.

Consult documentation matching your exact release:

1. [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): max-length, max-length-bytes, overflow, policies, x-arguments, ready/unacked.
2. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): limits, supported overflow modes, overshoot, at-least-once dead-lettering.
3. [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): policies and operator policies, priorities, scopes, and conflict rules.
4. [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): max message size, queue limits, and node-level limits.
5. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter triggers and routing requirements.
6. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK, publisher confirms, and guarantee boundaries.
7. [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): flow control, mandatory returns, and publish behavior.
8. [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue metrics and alerts.
9. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): publishing, confirms, channel management.
10. [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `@RabbitListener`, publisher confirms, and connection management.

Designing bounded queues properly means **defining upfront what happens when processing capacity falls behind load**. For critical messages, the system must detect rejections, keep events in a reliable source, and reprocess safely; when messages may be dropped, the data-loss policy must be explicit and observable.
