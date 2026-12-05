# Evaluating the Impact of TTL, Limits, and Policies on Stored Data

## 1. Real-World Scenario: Existing Backlog Before a Config Change

Suppose an ordering system uses **Spring AMQP** for asynchronous processing:

- Order Service emits messages via `RabbitTemplate` to an exchange.
- RabbitMQ routes messages through a binding into `orders.process.q`.
- Workers process each message with `@RabbitListener` and send acknowledgments.
- Workers fail for 30 minutes, accumulating **50,000 unprocessed jobs** in the queue.

Operations wants to protect the broker by applying a **5-minute TTL** and a **10,000-message limit**. This is not merely changing config thresholds: existing queued messages may expire, be evicted from the queue, or move to a dead-letter queue (DLQ). Rolling the policy back will not necessarily restore that data.

This lesson belongs to the **Queue Policies** chapter of the **SPRING_AMQP** module. The focus is **evaluating the impact of TTL, limits, and policies on already-stored data**, distinguishing which mechanisms apply to classic/quorum work queues vs. streams, and designing safe changes.

After this lesson, you will be able to:

1. Explain `message-ttl`, `expires`, `max-length`, `max-length-bytes`, `overflow`, dead-lettering, and stream retention.
2. Predict the impact of **adding, lowering, raising, or deleting a policy** on an existing backlog.
3. Distinguish **client arguments**, **regular policies**, and **operator policies**, along with precedence rules.
4. Use `RabbitTemplate`, `@RabbitListener`, and the RabbitMQ Management UI to verify results.
5. Plan rollbacks and data recovery when messages are dropped or stream retention expires.

## 2. Map of Data Lifecycle Management Mechanisms

| Mechanism | Target affected | Potential outcome | Can affect already-stored messages? |
| --- | --- | --- | --- |
| Per-message TTL (`expiration`) | One specific message | Message expires if it stays in the queue longer than allowed | Yes |
| Per-queue message TTL (`message-ttl`, `x-message-ttl`) | Messages in the queue | Messages expire, get dropped, or dead-letter | **Yes, including older backlog** |
| Queue expiration (`expires`, `x-expires`) | **Entire queue** unused long enough | Queue is deleted along with waiting messages | **Yes, can lose the whole backlog** |
| Queue length (`max-length`) | Count of **ready** messages in work queue | Drops old messages or rejects new publishes per `overflow` | Yes |
| Queue length bytes (`max-length-bytes`) | Total body bytes of ready messages | Bounds backlog by size | Yes |
| Overflow (`drop-head`, `reject-publish`) | Behavior at `max-length` | Chooses between sacrificing old messages or rejecting new ones | Yes |
| Dead-letter exchange (DLX) | Messages dead-lettered for supported reasons | Forwards messages to another exchange if topology permits | At the **time** of dead-lettering |
| Stream retention (`max-age`, `max-length-bytes` per stream features) | Data segments in a stream | Deletes older history; old offsets can no longer be replayed | Yes |

Three essential points:

- A **durable queue** does not mean messages live forever; policies can purge older messages.
- A **publisher confirm** does not prove a consumer processed the message; **consumer ack** and **publisher confirm** are distinct signals.
- **Rolling back a policy** changes limits going forward; it **does not resurrect** already-expired or dropped messages, or deleted stream segments.

## 3. Message TTL: What Happens When Time Runs Out?

### 3.1. Queue-Level TTL

RabbitMQ has two common ways to set TTL for messages in a queue:

- When the application declares the queue with argument `x-message-ttl`.
- When operations applies a regular policy with key `message-ttl`.

Both use **milliseconds**. For instance, `300000` equals 5 minutes.

Spring AMQP can declare it directly:

```java
@Bean
Queue temporaryQueue() {
    return QueueBuilder.durable("orders.temporary.q")
            .ttl(300_000)
            .build();
}
```

Or, if the queue does not declare conflicting arguments, operations applies a policy:

```bash
rabbitmqctl set_policy --apply-to queues short-ttl \
  '^orders\.temporary\.q$' \
  '{"message-ttl":300000}'
```

Messages waiting past TTL **are no longer eligible for normal delivery**. The broker can drop expired messages or dead-letter them if a DLX is configured.

**Expiring does not mean instantaneous millisecond-exact cleanup.** RabbitMQ may process expired messages at the head of the queue or during appropriate sweeps; when `Ready` counts, disk usage, or DLQ counts update depends on queue type and broker state.

### 3.2. Per-Message TTL

A producer can set the `expiration` property using a `MessagePostProcessor`:

```java
rabbitTemplate.convertAndSend(
        "orders.events",
        "orders.created",
        "order-1001",
        message -> {
            message.getMessageProperties().setExpiration("15000");
            return message;
        }
);
```

`"15000"` is a string representing **15,000 milliseconds** on the AMQP 0-9-1 message property. If the queue also has a 60-second TTL, the message must still obey the 15-second limit. If the message has a 2-minute TTL but the queue TTL is 30 seconds, the effective limit is 30 seconds.

| Per-message TTL | Queue TTL | Maximum lifetime under TTL |
| --- | --- | --- |
| 15 seconds | 60 seconds | 15 seconds |
| 2 minutes | 30 seconds | 30 seconds |
| Not set | 45 seconds | 45 seconds |

When an exchange routes one message into **two copies across two queues**, each queue can enforce a different TTL. Expiring in one queue does not expire the copy in the other queue.

### 3.3. Applying TTL to an Existing Backlog

Suppose at **10:10**, a queue holds these messages:

| ID | Enqueue time | Age at 10:10 |
| --- | --- | --- |
| `m1` | 10:00 | 10 minutes |
| `m2` | 10:04 | 6 minutes |
| `m3` | 10:08 | 2 minutes |
| `m4` | 10:09:30 | 30 seconds |

If at 10:10 you add policy `{"message-ttl":300000}`:

- `m1` and `m2` are already past 5 minutes and become eligible for expiration.
- `m3` and `m4` are not yet overdue.
- The backlog's lifetime does **not** reset from **10:10** as if every message had just been enqueued.

```text
10:00      10:04        10:08    10:09:30  10:10
  m1         m2           m3        m4       |
  |----------|------------|---------|--------|--> time
                                           Apply TTL = 5 min
                                           m1/m2 expired
```

When applying the policy, `Ready` counts might not drop the instant the command returns. If you must avoid losing important work, **measure backlog age before lowering TTL** and verify your dead-letter topology.

### 3.4. Does Raising or Removing TTL Restore Old Messages?

No. Messages already removed from the queue or moved to a DLQ **do not automatically return** when you raise TTL to 1 hour or clear the policy. Changes can only affect **messages still remaining**, still subject to per-message TTL or other policy/operator caps.

The same applies to rollbacks: **rolling back configuration is not restoring data**.

## 4. Queue Expiration: Deletes the Queue, Not Just Messages

`x-expires` (client argument) or `expires` (policy key) specifies how long a queue can remain **unused** before the broker deletes the queue itself. This is **queue expiration**, not message TTL.

Example policy:

```json
{"expires":600000}
```

600,000 ms = 10 minutes. RabbitMQ defines "unused" based on conditions like having no consumers and no specific access/redeclaration operations; simply having waiting messages **does not guarantee** the queue is considered in use.

If the queue is deleted, waiting messages inside it are lost with the queue. Afterward, producers can keep publishing to the exchange with no queue left to receive those messages.

| Requirement | Mechanism to consider |
| --- | --- |
| Jobs older than 10 minutes are no longer valid | `message-ttl` |
| Idle temporary queues auto-clean after 1 hour | `expires` |
| Historical events retained 7 days for replay | Stream retention |

Never set `expires` on a critical work queue whose consumers might pause for hours without evaluating the risk of deleting the queue and its backlog.

## 5. Max-Length and Max-Length-Bytes: Which Part of the Backlog Is Limited?

### 5.1. Ready vs. Unacked

Classic and quorum work queues distinguish:

- **Ready**: messages waiting in the broker to be delivered to consumers.
- **Unacked**: deliveries handed out to consumers awaiting acknowledgment.

Work-queue `max-length` counts **ready messages**; do not rely solely on Ready + Unacked totals to conclude a queue violated its limit. For example, if `max-length = 100`, Ready = 100, and Unacked = 50, a total of 150 does not mean the policy failed.

`max-length-bytes` bounds total body bytes of ready messages per broker accounting, which is helpful when payload sizes vary widely. A queue with 100 messages of 1 MB behaves very differently from 100 messages of 1 KB.

These logical caps do not replace monitoring disk, memory, metadata, and replication overhead.

### 5.2. Overflow = drop-head

With `drop-head`, when the queue is at its limit and a new message arrives, the broker can **evict older messages from the head of the queue** to make room.

```text
max-length = 3
READY before: [A, B, C]    A is oldest
Publish D
READY after:  [B, C, D]    A is dropped or dead-lettered
```

When lowering a policy from `max-length` 10,000 down to 3 on a queue **already holding data**, older messages risk being evicted as the broker enforces the limit. Exactly how and when the backlog shrinks depends on queue type and state; check both before and after new publishes arrive.

**Business pitfall:** older jobs are not automatically less important than newer ones. For payment charges, `drop-head` can drop unprocessed work.

### 5.3. Overflow = reject-publish

With `overflow=reject-publish`, the broker preserves waiting messages and **rejects new publishes** once the limit is reached.

```text
max-length = 3, overflow = reject-publish
READY: [A, B, C]
Publish D -> broker may reject D
READY: [A, B, C]
```

Producers must handle the rejection signal. With **publisher confirms** enabled, the broker can return a **nack** for publishes rejected by overflow. `RabbitTemplate.convertAndSend(...)` returning normally does not mean the publish was confirmed, so you need confirm tracking/callbacks and a retry/backoff/outbox strategy.

A single publish can route to multiple queues; evaluate what happens when **one queue is full while another has room**, instead of reasoning only about a single queue.

### 5.4. When Lowering the Byte Limit

A queue holding large payloads can hit `max-length-bytes` well before `max-length`. Lowering the limit from 1 GB to 100 MB puts existing backlog at risk of dropping/dead-lettering under `drop-head`; under `reject-publish`, new publishes can be rejected while the queue remains full.

Do not assume every `max-length` adjustment acts instantaneously on every message in the queue. Monitor Ready, Unacked, bytes, and publisher outcomes while the broker enforces the policy.

## 6. Dead-Letter Exchanges: Are Evicted Messages Saved?

A **dead-letter exchange (DLX)** receives messages dead-lettered due to conditions such as:

- TTL expiration.
- Consumer reject/nack with `requeue=false`.
- Queue exceeding limits where dead-lettering applies.
- Quorum-queue-specific triggers, such as exceeding the delivery limit.

```mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate"] --> E["lab.events"]
    E --> Q["lab.work.q<br/>TTL / max-length"]
    Q --> C["@RabbitListener"]
    Q -->|"expired / rejected / overflow"| DLX["lab.dlx"]
    DLX --> DLQ["lab.dead.q"]
```

Example regular policy for a work queue:

```json
{
  "message-ttl": 300000,
  "dead-letter-exchange": "lab.dlx",
  "dead-letter-routing-key": "lab.dead"
}
```

**A DLX is an exchange, not message storage.** Exchange `lab.dlx`, a matching binding, and a destination queue like `lab.dead.q` must exist. If any piece is missing or unroutable, do not assume evicted messages were preserved safely.

Dead-letter headers such as `x-death` help investigate causes and dead-letter counts. The DLQ itself needs sensible limits/retention; if a DLQ sets too short a TTL, messages needing investigation may vanish.

**Quorum queues** offer safer dead-letter strategies when configured properly, including at-least-once options; do not assume every dead-letter path on every queue type provides identical guarantees.

## 7. Regular Policies, Operator Policies, and Client Arguments

### 7.1. Differences in Control

| Approach | Example | Consequence |
| --- | --- | --- |
| Client argument at declaration | `QueueBuilder.durable("x").ttl(600000)` | Application embeds `x-message-ttl` in the queue declaration |
| Regular policy | `{"message-ttl":30000}` | Broker manages matching queues by name and dynamically updates supported keys |
| Operator policy | Operational guardrail limits | Enforces mandatory caps beyond application suggestions |

Typically, **client arguments take precedence over regular policies** for the same attribute; **operator policies** hold higher enforcement authority. For numeric caps, RabbitMQ generally applies the **lower value** between the operator cap and what the application/policy requested.

For example, if code declares `x-message-ttl=600000`, adding regular policy `message-ttl=30000` may not switch the queue to a 30-second TTL because the declared client argument wins.

That is why the lab below **does not hardcode TTL/max-length** onto the queue: so a regular policy controls them without conflicting arguments.

### 7.2. Regex and Priority Determine Which Queue Matches

Example:

```bash
rabbitmqctl set_policy --priority 10 --apply-to queues \
  lab-ttl '^lab\.work\.q$' '{"message-ttl":30000}'
```

- `^lab\.work\.q$` matches the exact queue name `lab.work.q`.
- `--priority 10` defines precedence among matching regular policies.
- `--apply-to queues` restricts the target object type.
- Policy JSON uses `message-ttl`, whereas queue arguments use `x-message-ttl`.

If multiple regular policies match a queue, do not assume their definitions are all merged. Check priorities and effective values. Avoid broad regexes like `.*` in production, as they can affect hundreds of queues at once.

### 7.3. Not Every Queue Argument Can Be Changed via Redeclare

Attributes like queue type must be defined when the queue is created. Changing `x-queue-type` from classic to quorum/stream by redeclaring the same name can fail with `PRECONDITION_FAILED` rather than migrating old data automatically.

Policy-supported changes can run on existing queues, yet **succeeding does not guarantee zero data loss**. Specifically, exporting RabbitMQ definitions only backs up topology and policies—**it is not a backup of queued message payloads**.

## 8. Impact Prediction Table When Changing Policies on Existing Data

| Change | Existing backlog | New messages | Does policy rollback restore data? |
| --- | --- | --- | --- |
| Lower `message-ttl` from 1 hour to 5 minutes | Messages older than 5 minutes may expire/dead-letter | Subject to shorter TTL | **No**, if messages were purged |
| Raise `message-ttl` | Surviving messages can live longer unless constrained by another stricter TTL | Can wait longer | Does not resurrect already-lost messages |
| Lower `max-length` with `drop-head` | Older messages at head risk drop/dead-letter | Newer messages can take their place | No |
| Switch to `reject-publish` | Preserves remaining backlog; does not restore dropped messages | May receive nack when queue is full | No |
| Lower `max-length-bytes` | Existing data may hit overflow bounds | Large messages are more likely rejected/dropped | No |
| Add DLX | Messages dead-lettered **after** config takes effect can route to DLQ | Does not directly alter message body | Does not recover previously deleted messages |
| Add short `expires` | Entire queue and backlog risk deletion when unused | Destination queue may vanish | No |
| Lower stream retention | Historical segments may be deleted; old offsets become unreadable | New events still append per stream behavior | No |

This table underscores that **policy evaluation must inspect what data currently sits in the broker**, not just read the new JSON.

## 9. Hands-On Lab with Spring Boot and RabbitMQ

The goal of this lab is to **create a backlog first, apply policies afterward**, and observe how messages change. Run against local RabbitMQ; never perform TTL/limit reduction tests on production data.

### 9.1. Starting RabbitMQ

```bash
docker run -d --name rabbitmq-policy-lab \
  -p 5672:5672 -p 15672:15672 rabbitmq:4-management
```

RabbitMQ Management UI: `http://localhost:15672`; default local credentials are typically `guest/guest`. If a broker is already running on these ports, reuse the existing broker instead of launching a second container.

The `rabbitmqctl` commands below use **Bash/Linux** syntax. On Windows PowerShell, JSON quoting differs; entering the same pattern and JSON via **Admin → Policies** in the Management UI is easier.

### 9.2. Adding the Spring AMQP Starter

In a Maven Spring Boot project (Java 17+):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Create `application.yml`:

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

lab:
  seed: false
  consume: false
```

`lab.seed` triggers test publishing; `lab.consume` enables the consumer. We **disable the listener by default** so the queue retains messages and allows testing policies against a backlog. Publisher confirms are enabled though this minimal demo does not yet process confirm callbacks; production systems must observe and handle rejected publishes.

### 9.3. Declaring the Exchange, Queue, and DLQ

Create `PolicyLabConfig.java`:

```java
package com.example.policylab;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PolicyLabConfig {

    public static final String EXCHANGE = "lab.events";
    public static final String QUEUE = "lab.work.q";
    public static final String ROUTING_KEY = "lab.event";
    public static final String DLX = "lab.dlx";
    public static final String DLQ = "lab.dead.q";
    public static final String DEAD_KEY = "lab.dead";

    @Bean
    DirectExchange mainExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    DirectExchange deadLetterExchange() {
        return new DirectExchange(DLX);
    }

    @Bean
    Queue mainQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Queue deadQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding mainBinding(
            @Qualifier("mainQueue") Queue queue,
            @Qualifier("mainExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(ROUTING_KEY);
    }

    @Bean
    Binding deadBinding(
            @Qualifier("deadQueue") Queue queue,
            @Qualifier("deadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(DEAD_KEY);
    }
}
```

`RabbitAdmin` (in a standard Spring Boot setup) declares these topology beans on the broker. The main queue has **no hardcoded TTL, max-length, or DLX**, leaving them to be controlled by regular policies. If a queue with the same name already exists with incompatible attributes, use a fresh topology or an appropriate migration.

### 9.4. Producer Sending 10 Messages and Config-Gated Listener

Create `PolicyLabPublisher.java`:

```java
package com.example.policylab;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class PolicyLabPublisher {

    private final RabbitTemplate rabbitTemplate;

    @Value("${lab.seed:false}")
    private boolean seed;

    public PolicyLabPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void onReady() {
        if (!seed) {
            return;
        }

        for (int i = 1; i <= 10; i++) {
            String id = "job-" + i;
            rabbitTemplate.convertAndSend(
                    PolicyLabConfig.EXCHANGE,
                    PolicyLabConfig.ROUTING_KEY,
                    id
            );
            System.out.println("[PUBLISH] " + id);
        }
    }
}
```

Create `PolicyLabConsumer.java`:

```java
package com.example.policylab;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PolicyLabConsumer {

    @RabbitListener(
        queues = PolicyLabConfig.QUEUE,
        autoStartup = "${lab.consume:false}"
    )
    public void onJob(String id) {
        System.out.println("[CONSUMER] " + id);
    }
}
```

Create `PolicyLabApplication.java`:

```java
package com.example.policylab;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class PolicyLabApplication {

    public static void main(String[] args) {
        SpringApplication.run(PolicyLabApplication.class, args);
    }
}
```

The application publishes only when `lab.seed=true`, and the listener starts only when `lab.consume=true`. Under `AUTO` ack mode, Spring AMQP acks once the listener method returns normally; if an error or connection loss occurs, the delivery may be redelivered.

Example launching the built JAR (replace `app.jar` with your actual filename):

```bash
java -jar app.jar --lab.seed=true --lab.consume=false
```

To run only the consumer without publishing more messages:

```bash
java -jar app.jar --lab.seed=false --lab.consume=true
```

### 9.5. Experiment A: Applying TTL After a Backlog Exists

1. Run the application in seed mode without consuming, confirm `lab.work.q` holds **10 Ready messages**, then stop the app while keeping RabbitMQ running.
2. Wait more than **5 seconds** since enqueueing.
3. Apply policy `message-ttl=5000` with DLX:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl set_policy \
  --apply-to queues lab-ttl \
  '^lab\.work\.q$' \
  '{"message-ttl":5000,"dead-letter-exchange":"lab.dlx","dead-letter-routing-key":"lab.dead"}'
```

Observe `lab.work.q` and `lab.dead.q` in the Management UI. Messages waiting over 5 seconds are eligible for expiration and can be dead-lettered as the broker sweeps them. Do not expect Ready and DLQ numbers to update instantaneously.

Verify via CLI:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl list_policies
docker exec rabbitmq-policy-lab rabbitmqctl list_queues \
  name messages_ready messages_unacknowledged consumers
```

Clear the policy:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl clear_policy lab-ttl
```

**Conclusion:** messages already in the queue **do not get their age reset from the time the policy is applied**. Clearing the policy after messages expire does not bring those messages back.

### 9.6. Experiment B: Lowering `max-length` to 3

Re-seed **10 Ready messages** for an isolated experiment; keep the consumer off and the TTL policy cleared. Create the policy:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl set_policy \
  --apply-to queues lab-overflow \
  '^lab\.work\.q$' \
  '{"max-length":3,"overflow":"drop-head","dead-letter-exchange":"lab.dlx","dead-letter-routing-key":"lab.dead"}'
```

Observe the main queue **right after applying the policy and after sending a new publish**. As the limit takes effect, the existing backlog risks being trimmed from the head of the queue. When 10 jobs were published sequentially with no consumer, verify that **the newest jobs** remain in the main queue while older jobs are dropped or dead-lettered depending on broker configuration.

Compare message IDs in the main queue and the DLQ. Merely seeing "Ready dropped from 10 to 3" **does not prove** all remaining messages were preserved in the DLQ.

### 9.7. Experiment C: Switching Overflow to `reject-publish`

Update the same policy:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl set_policy \
  --apply-to queues lab-overflow \
  '^lab\.work\.q$' \
  '{"max-length":3,"overflow":"reject-publish","dead-letter-exchange":"lab.dlx","dead-letter-routing-key":"lab.dead"}'
```

While the queue is full, send additional messages. Check whether new messages get **nacked via publisher confirms** and whether the existing queued messages are preserved. Do not rely solely on `[PUBLISH]` logs, because `convertAndSend` returning does not mean the broker accepted the message.

Production applications must handle confirms/returns properly, persist unaccepted messages, and retry with backoff when rejected.

Clear the policy after the experiment:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl clear_policy lab-overflow
```

### 9.8. Experiment D: Enabling the Consumer

Launch with `lab.seed=false` and `lab.consume=true`. Observe:

- `[CONSUMER]` logs for messages still in the main queue.
- Ready and Unacked changing with processing speed.
- Consumer acks occurring after the listener completes successfully.
- Expired or dropped messages **not reappearing** for the consumer.

**Lab note:** running seed multiple times appends extra messages; use distinct IDs per test batch and deliberately reset test queues so runs do not mix.

## 10. Stream Retention Differs from Work-Queue TTL

Streams store messages as an **append-only log**. Consumers read by **offset**; reading an entry does not delete it immediately. The broker purges old data according to stream **retention** thresholds, typically age (`max-age`) and size (`max-length-bytes`).

```text
Before lowering retention:
  offset    10   11   12   13   14   15
  record:  [A]  [B]  [C]  [D]  [E]  [F]
            ^
        Audit consumer is reading from 10

After old segments are deleted:
  offset                 13   14   15
  record:               [D]  [E]  [F]
  Audit consumer can no longer replay 10..12.
```

Lowering retention from **7 days to 1 day** on a populated stream can cause **lagging consumers** to lose history they have not processed yet. Raising retention back up **does not regenerate deleted segments**.

Retention is typically reclaimed per **segment**, so do not expect a record to be purged at the exact millisecond it passes its age threshold.

**Do not** use work-queue concepts like `x-message-ttl`, DLX, and per-message ack/deletion to model native streams. When you need offsets, replay, and retention, use the RabbitMQ Stream client or Spring Rabbit Stream's `RabbitStreamTemplate`/stream listeners as appropriate.

## 11. Impact Differences by Queue Type

| Question | Classic queue | Quorum queue | Stream |
| --- | --- | --- | --- |
| Message TTL expiration | Supports work-queue TTL | Supports quorum-appropriate TTL | Uses retention, not equivalent to work-queue TTL |
| Queue length limit | Yes, counts Ready | Yes, per quorum features/rules | Retention over log data, not traditional Ready drop-head |
| Dead-lettering | Supported per DLX config | Supported; includes safer strategies under specific conditions | Does not use DLX like work queues |
| After consumer finishes | Ack settles delivery and message can be removed | Similar to work queue | Offset advances, while records stay until retention expires |
| Can processed messages be replayed? | Not a native goal | Not a native goal | Yes, if offset remains within retention window |
| Risk when lowering limits | Old jobs expire/drop or queue deleted | Old jobs expire/drop, plus replication/delivery-limit specifics | Slow consumers lose historical offsets |

Policy selection must match the **actual queue type**. A configuration valid for classic queues may have different semantics or lack support on quorum queues or streams.

## 12. Production Policy Change Evaluation Process

### Before the Change

1. **Inventory stored data:** queue type, Ready/Unacked counts, oldest message age, publish/consume rates, message IDs, byte footprint, and DLQ state.
2. **Confirm SLAs:** can jobs safely expire after 5 minutes? Are older or newer messages more important? Is long-term replay needed?
3. **Inspect effective config:** arguments, matching policy regexes, priorities, operator policies, vhost, and broker version.
4. **Analyze backlog consequences:** if applying a TTL shorter than queue age, how many messages will expire? If lowering `max-length`, will the overflow mode drop or reject?
5. **Verify error paths:** is the DLX active, is the DLQ binding exact, does the DLQ have capacity/retention, and is there an investigation process?
6. **Rehearse with realistic data:** apply the policy on a test queue holding a backlog and compare before/after by message ID, not just queue depth.

### During the Change

1. Use narrow regexes such as `^orders\.process\.q$`, avoiding `.*`.
2. Change one intentional parameter group and log timestamp plus old and new values.
3. Monitor **publisher confirms, returns, queue Ready/Unacked, dead-letter rates, and disk/memory alarms**.
4. Watch both stored messages and new publishes; never treat CLI exit code 0 as proof that data is safe.
5. For streams, monitor **earliest retained offset**, consumer offset, and lag duration.
6. Halt rollout if drop/dead-letter/nack rates exceed acceptable bounds.

### After the Change

- Record counts of expired, overflowed, dead-lettered, and rejected messages alongside actual completed work.
- Verify `@RabbitListener` behavior, bounded retries, DLQs, idempotency, and related business transactions.
- Update alerts and runbooks to reflect the new thresholds.
- Keep a **data recovery plan** ready if needed. Reverting a policy **does not** restore purged messages; importing broker definitions restores topology only, never message payloads.

## 13. Self-Check Scenarios

### Scenario A — New TTL Makes Backlog "Disappear"

A queue holds 3 messages aged **12, 7, and 1 minute**. You add a 5-minute TTL policy with no stricter argument or policy. Expected outcome: the first two messages are past TTL and eligible for expiration/dead-lettering; the third is still within the limit. A drop in Ready alone does not prove the DLQ safely received both messages.

### Scenario B — Max-Length Drops Payment Commands

`payments.q` holds `[P1, P2, P3]`, with `max-length = 3` and `overflow = drop-head`. Publishing P4 can evict P1. For payment workflows, prefer controlled publish rejection, publisher confirms, an outbox, and idempotency rather than dropping older commands.

### Scenario C — Publish Rejected Yet API Logs Success

The queue is full with `overflow = reject-publish`. The app logs success right after `convertAndSend`. That log does not prove the message entered the queue: check publisher confirms, which may return a nack, and persist messages needing retry.

### Scenario D — Queue Vanishes by Itself

A queue sits unused long enough with `expires` set, yet still holds 200 jobs. The broker can delete both the queue and its backlog once unused conditions are met. **Message TTL** is the right mechanism if you only meant to bound job age.

### Scenario E — Regular Policy Updated, Yet TTL Unchanged

Code declares `x-message-ttl=600000`. Operations adds policy `message-ttl=30000`, yet TTL still follows the old argument. Check precedence; changing a regular policy does not necessarily beat a client-declared argument.

### Scenario F — Stream Loses History

An Audit consumer lags by 48 hours; retention is lowered from 7 days to 24 hours. Once old segments are deleted, Audit can no longer read records prior to the retained offset. Raising retention back up will not restore them—you need a separate data source for recovery.

## 14. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "TTL starts counting from when the policy was added." | For pre-existing messages, their enqueue age matters too. |
| "Once TTL expires, messages vanish from metrics instantly." | Expiration/cleanup may not occur instantaneously. |
| "Removing a TTL policy brings back expired messages." | Purged messages are not restored automatically. |
| "`expires` only deletes old messages." | `expires` can delete the **entire queue** when unused. |
| "Max-length counts Ready + Unacked." | Work-queue length limits primarily count **Ready** messages. |
| "Drop-head is harmless because the broker keeps newer messages." | Older unprocessed messages may matter more than newer ones. |
| "Reject-publish synchronously throws an exception on `convertAndSend`." | You must observe publisher confirms/nacks and handle outcomes. |
| "Having a DLX guarantees dropped messages reach the DLQ." | Requires matching exchange, routing/binding, destination queue, and dead-letter guarantees. |
| "Regular policies always override application settings." | Client arguments can take precedence; operator policies impose separate caps. |
| "Lowering stream retention affects only new events." | Stored history and lagging consumers can be affected. |
| "Re-importing definitions restores messages." | Definitions do not back up message payloads. |

## 15. Summary

Whenever evaluating changes to TTL, limits, and policies, always ask: **"What data is the broker currently holding, how old is it, and what will the new policy do to it?"**

- **Message TTL** can expire messages that were already enqueued beforehand.
- **Queue expiration** can delete the queue along with its backlog.
- **Max-length** and **overflow** determine whether you risk dropping old messages or rejecting new publishes.
- **DLX** provides the forwarding path on dead-lettering, requiring complete topology and monitoring.
- **Regular and operator policies** follow precedence, priority, and pattern-matching rules that must be verified.
- **Stream retention** governs the replayable history window, including for lagging consumers.

Whether using classic queues, quorum queues, or streams, a reliable asynchronous system combines **publisher confirms/returns, consumer acks/offsets, retries, dead-lettering, idempotency, transactions/outboxes, and observability**. Above all, **rolling back a policy only reverts configuration; lost data requires its own recovery source**.

### Official References

- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Policies and Operator Policies](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
