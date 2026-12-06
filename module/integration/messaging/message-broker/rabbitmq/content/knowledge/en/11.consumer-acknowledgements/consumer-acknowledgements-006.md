# `basic.reject`, `basic.nack`, and Rejecting One or Multiple Deliveries

**Chapter:** Consumer Acknowledgements  
**Module:** RabbitMQ — asynchronous messaging systems using exchanges, queues, bindings, and routing; practicing Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, and cluster operations.

A consumer receives an `OrderCreated` event and encounters an error: JSON lacks a required field, the database is temporarily unreachable, or a batch of ten pending deliveries must be halted because the application is shutting down. How should the consumer tell RabbitMQ? Should it **return one message**, **permanently reject it**, or **reject a batch of unacknowledged deliveries**?

In AMQP 0.9.1, two key methods are:

- **`basic.reject`:** rejects **strictly one delivery**.
- **`basic.nack`:** a RabbitMQ extension allowing rejection of **one delivery or multiple deliveries at once** via the `multiple` flag.

Both take a `requeue` flag to choose whether the message returns to the queue or leaves the source queue and **can be dead-lettered**. Though similar in many scenarios, **starting in RabbitMQ 4.3 they differ significantly for failure counters on quorum queues**: `basic.reject` signals a processing failure, whereas `basic.nack` signals the consumer did not process it and does not increment the delivery count under poison-message tracking. Thus, you cannot simply swap method names without checking queue type, broker version, and retry policy.

> **Core Objective:** choose accurately **which delivery** is rejected, **why it is rejected**, and **what the broker will do afterward**; while avoiding mistakenly ACKing/NACKing unfinished tasks or creating infinite requeue loops.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish consumer `basic.ack`, `basic.reject`, and `basic.nack` from publisher confirms.
2. Explain **per-channel delivery tag** scope and the consequences of acknowledging on another channel.
3. Determine the effect of `multiple=false` vs `multiple=true`; understand why `basic.reject` **lacks** a `multiple` parameter.
4. Combine `requeue=true/false` with DLX, backoff retries, and error-handling policies.
5. Identify the exact set of affected deliveries when prior tags were already ACKed or rejected.
6. Know the **RabbitMQ 4.3+** difference between `basic.reject` and `basic.nack` for `x-delivery-count`/`delivery-limit` on quorum queues.
7. Write a Java client using `basicGet` to verify rejecting one message and nacking multiple messages.
8. Use Spring AMQP with `@RabbitListener(ackMode="MANUAL")` and understand container error modes.
9. Design idempotency, monitor Ready/Unacked/DLQ, and prevent poison-message loops.
10. Choose the right acknowledgement mechanism for critical messages, work batches, and shutdown.

## 2. Context: A Message Has Been Delivered to the Consumer

RabbitMQ cannot know whether business logic succeeded in updating inventory, charging payment, or sending email just because a message left the Ready queue. With **manual consumer acknowledgements**, after delivery the message remains in the **Unacked** state until the broker receives a settlement operation or the channel/connection closes.

```mermaid
flowchart LR
    P["Publisher"] --> X{"Exchange / routing"}
    X --> Q[("Queue: Ready")]
    Q --> D["Consumer receives delivery"]
    D --> U["Unacked state"]
    U -->|"basic.ack"| OK["Complete delivery"]
    U -->|"basic.reject/nack<br/>requeue=true"| Q
    U -->|"basic.reject/nack<br/>requeue=false"| DL{"DLX if configured"}
    DL --> DLQ[("DLQ / quarantine")]
    DL -.->|"No valid target"| LOST["May be discarded"]
```

### 2.1. How Do Ready, Unacked, and ACK Differ?

| Concept | Meaning | What remains unproven |
|---|---|---|
| **Ready** | Message waiting to be delivered from queue | Whether consumer will succeed |
| **Unacked** | Broker delivered, awaiting completion/rejection confirmation | Whether handler is actually running or stuck |
| **Consumer ACK** | Consumer asks broker to finish delivery | Whether business transaction is bug-free |
| **Consumer reject/nack** | Consumer reports delivery failed or cannot continue as-is | Whether message actually reached the DLQ |
| **Publisher confirm ACK** | Broker confirms a publish attempt per confirm semantics | Whether consumer completed business work |

**Do not confuse:** `basic.nack` from **consumer → broker** for handling a delivery differs from `basic.nack` from **broker → publisher** in publisher-confirm mode. Same frame name, yet **different context and responsibility**.

### 2.2. Auto Acknowledgement and Manual Acknowledgement

A Java client can register a consumer using:

```java
// Broker treats delivery as acknowledged upon sending:
channel.basicConsume(queueName, true, callback, cancelCallback);

// Application decides ACK/REJECT/NACK:
channel.basicConsume(queueName, false, callback, cancelCallback);
```

If `autoAck=true`, the application cannot rely on manual reject/nack for that delivery as covered in this lesson. For work with side effects, normally use `autoAck=false` or a listener container managing ACK **after the handler succeeds**.

**Spring note:** Spring's `AcknowledgeMode.AUTO` is **not** broker `autoAck=true`. Spring AUTO typically uses manual acknowledgement at the protocol level while deciding to ACK or reject after the listener completes or throws an error.

## 3. Direct Comparison of basic.ack, basic.reject, and basic.nack

The Java client exposes three commands:

```java
channel.basicAck(deliveryTag, false);
channel.basicReject(deliveryTag, false);
channel.basicNack(deliveryTag, false, false);
```

| AMQP operation | Java client API | Default meaning with example parameters |
|---|---|---|
| `basic.ack` | `basicAck(tag, multiple)` | Confirm processed; message no longer needed in source queue |
| `basic.reject` | `basicReject(tag, requeue)` | Reject **one** delivery |
| `basic.nack` | `basicNack(tag, multiple, requeue)` | Reject **one or multiple** deliveries |
| `basic.qos` | `basicQos(prefetch)` | Cap Unacked deliveries; not an ACK/NACK |
| `basic.cancel` | `basicCancel(consumerTag)` | Unsubscribe consumer; does not auto-ACK unfinished deliveries |

The difference lies in **delivery count**:

- `basic.reject` **has no `multiple`**: one tag only.
- `basic.nack(..., false, ...)`: one tag only.
- `basic.nack(..., true, ...)`: all deliveries **currently Unacked** on the **same channel** with tag **≤ specified tag**.
- `basic.ack(..., true)` shares the same batch scope rule, yet **confirms success** rather than rejecting.

RabbitMQ added `basic.nack` as an AMQP 0.9.1 extension because `basic.reject` lacked batch rejection. Do not assume other AMQP 0.9.1 brokers support this extension identically to RabbitMQ.

### 3.1. Important Parameter Table

| Command | `multiple` | `requeue` | Effect |
|---|---:|---:|---|
| `basicAck(7, false)` | false | N/A | ACK only tag 7 |
| `basicAck(7, true)` | true | N/A | ACK Unacked tags ≤7 on channel |
| `basicReject(7, true)` | None | true | Reject tag 7, requeue |
| `basicReject(7, false)` | None | false | Reject tag 7, DLX if configured; discard if no route |
| `basicNack(7, false, true)` | false | true | NACK tag 7, requeue |
| `basicNack(7, false, false)` | false | false | NACK tag 7, dead-letter/discard |
| `basicNack(7, true, true)` | true | true | NACK **all Unacked tags ≤7** and requeue |
| `basicNack(7, true, false)` | true | false | NACK **all Unacked tags ≤7** and dead-letter/discard |

**Note:** `multiple` does not mean "reject all messages currently in the queue." It applies only to **delivered but unacknowledged deliveries on the same channel**.

## 4. What Is a Delivery Tag and What Is Its Scope?

Each time the broker delivers a message on a channel under AMQP 0.9.1, the delivery carries a `deliveryTag`. The tag is a monotonically increasing integer per channel used to identify which message is being ACKed/NACKed/rejected.

```text
Channel C1
  tag=1 -> E-101
  tag=2 -> E-102
  tag=3 -> E-103

Channel C2
  tag=1 -> E-201
  tag=2 -> E-202
```

`tag=1` on C1 and `tag=1` on C2 are **two different deliveries**. C1's consumer cannot use C2 to ACK/NACK C1's tags.

### 4.1. What Happens If the Wrong Channel Is Used?

Sending ACK/NACK for an invalid or no-longer-outstanding tag within that channel's scope can cause RabbitMQ to close the channel with `PRECONDITION_FAILED - unknown delivery tag`. That can cause other deliveries on the channel to be requeued.

Wrong example:

```java
// Message received on consumerChannelA:
long tag = delivery.getEnvelope().getDeliveryTag();

// Never use another channel to reject A's tag:
consumerChannelB.basicReject(tag, false); // WRONG
```

Correct pattern:

```java
Channel receivingChannel = consumerChannelA;
receivingChannel.basicReject(tag, false);
```

### 4.2. Delivery Tag Is Not an Event ID

`deliveryTag` only describes a delivery on a channel, not a business key:

- A requeued message can be redelivered with a **new tag**.
- After reconnect, the consumer uses a new channel with its own tag sequence.
- Publishers have application-defined `messageId`/`eventId`; RabbitMQ does not deduplicate by default.
- Publisher confirms delivery tags are **publish sequences** on the publishing channel, **different** from delivery tags on a consumer channel.

To prevent duplicate processing, use `eventId` or a business idempotency key, **never the delivery tag**.

## 5. Why Does basic.reject Reject Only One Delivery?

Java syntax:

```java
channel.basicReject(deliveryTag, requeue);
```

Suppose a consumer holds three Unacked deliveries:

```text
Unacked on C1: {tag=1:A, tag=2:B, tag=3:C}
```

If we execute:

```java
channel.basicReject(2, false);
```

logical outcome:

```text
B is rejected; will dead-letter or drop depending on DLX.
A and C REMAIN Unacked on channel C1.

Before: {1:A, 2:B, 3:C}
After:  {1:A,      3:C}
```

This is a **single-delivery** operation that does not affect preceding or following tags.

### 5.1. When Should You Use basic.reject?

- A message has an unrecoverable schema error, and you want to reject **that specific message** with `requeue=false`.
- A delivery cannot be handled by the current worker and you want to **requeue** via `requeue=true` with loop-prevention policies.
- You need to distinguish **processing failure** from **unprocessed** on RabbitMQ 4.3+ quorum queues so the delivery failure counter works as designed.

### 5.2. When Should You Not Reject Immediately?

If the message is valid and business logic succeeded, use **ACK**, not reject.

If the DB temporarily failed, immediate reject/requeue can redeliver within milliseconds and fail again; **bounded retry with backoff** or a designed retry/DLX pipeline is usually more appropriate.

If the business outcome is "insufficient stock," that may be a **normal** business result: record the status, emit an outcome event, and ACK. Do not force infinite retries on an immutable business condition like out-of-stock.

## 6. basic.nack: One or Multiple Deliveries

Java syntax:

```java
channel.basicNack(deliveryTag, multiple, requeue);
```

Meaning of the `multiple` flag:

- **`false`:** only the specified tag; same scope as `basicReject`.
- **`true`:** all **still-Unacked deliveries** with tag no greater than the specified tag **on the same channel**.

Example:

```mermaid
flowchart LR
    A["On C1 still Unacked<br/>1:A, 2:B, 3:C, 4:D, 5:E"] --> N{"basicNack(4,<br/>multiple=true,<br/>requeue=false)"}
    N --> OUT["A, B, C, D<br/>rejected"]
    N --> KEEP["E stays Unacked"]
```

### 6.1. Batch NACK Affects Only Unacknowledged Deliveries

Suppose you received tags 1 through 7, and already ACKed tag 2 and rejected tag 5:

```text
Received:         1:A, 2:B, 3:C, 4:D, 5:E, 6:F, 7:G
Previously ACKed:      2:B
Previously Rejected:                  5:E

Currently Unacked: {1:A, 3:C, 4:D, 6:F, 7:G}
```

Now:

```java
channel.basicNack(6, true, false);
```

Only tags **currently Unacked** and **≤6** are affected: **1, 3, 4, 6**. Tags 2 and 5 were already settled and are not "re-rejected"; tag 7 remains Unacked.

| Tag | State before command | After `basicNack(6,true,false)` |
|---:|---|---|
| 1 | Unacked | NACK, requeue=false |
| 2 | Already ACKed | Unchanged |
| 3 | Unacked | NACK, requeue=false |
| 4 | Unacked | NACK, requeue=false |
| 5 | Already rejected | Unchanged |
| 6 | Unacked | NACK, requeue=false |
| 7 | Unacked | **Remains Unacked** |

Never rely on an assumption that tags in the outstanding set are always contiguous; **track which deliveries remain unacknowledged**.

### 6.2. What Happens If Multiple Consumers Share the Same Channel?

The scope of `multiple=true` is the **channel**, not the consumer tag. If multiple consumers are registered on that channel, a bulk nack can impact deliveries belonging to **another consumer** on the same channel.

Therefore, cleaner designs usually follow:

- **One consumer processing sequentially per channel**, if batch ACK/NACK is needed.
- **Each worker/consumer with its own channel** when processing in parallel.
- If multiple async tasks run on one channel, default to `multiple=false` unless using a strict settlement coordinator.

### 6.3. Does Bulk Nack Guarantee Atomic DLQ Writes?

Do not treat `basicNack(tag,true,false)` as an "atomic transaction" guaranteeing every message is **durably stored** in the DLQ. It simply asks the broker to reject a channel-scoped set of deliveries. Dead-lettering depends on DLX configuration, routability, queue types, and failure modes. For quorum at-least-once dead-lettering, specific configuration requirements must be met.

### 6.4. When Is Bulk Nack Useful?

- A consumer processing a **sequential batch** finds that all remaining unfinished deliveries on the channel should be returned during shutdown.
- A pipeline determines a group of tasks is currently unprocessed and must be shifted to the DLQ per policy.
- Reducing network frames compared to calling `basicNack` individually per tag.

**However:** if the tag range includes messages that succeeded yet were not ACKed, bulk nack will cause them to redeliver. With non-idempotent side effects, this is very dangerous. Bulk nack only when **you know the exact state of every outstanding delivery in scope**.

## 7. requeue=true and requeue=false: Deciding a Message's Fate

Both `basicReject` and `basicNack` take a `requeue` flag:

| `requeue` | Broker is asked to | Operational outcome |
|---|---|---|
| **`true`** | Return delivery to queue so it can be redelivered | Another or same consumer may receive it; must avoid hot retry |
| **`false`** | Do not return message to source queue | If valid DLX/binding exists, dead-letter; otherwise discard |

### 7.1. requeue=true Does Not Guarantee Original Queue Position

RabbitMQ attempts to return the message to its **original position** if possible. With multiple consumers and interleaved deliveries/ACKs, restoring the exact position is not always feasible; the message may be placed near the head of the queue.

**Do not infer that requeue preserves strict FIFO processing order.** Another consumer may process a newer message before the requeued message.

### 7.2. requeue=true Can Create a Hot Loop

```mermaid
flowchart TD
    Q[("orders.work")] --> C["Consumer receives invalid JSON"]
    C -->|"basicReject(tag,true)<br/>or basicNack(tag,false,true)"| Q
    Q --> C
    C -.-> R["CPU / network / logs spike<br/>Queue congested"]
```

If the same payload is permanently missing `orderId`, it will **not fix itself** after requeue. When multiple consumers reject with `requeue=true`, the broker can redeliver very rapidly, burning CPU and bandwidth and adding latency to healthy messages.

A typical suitable policy:

- **Permanent data errors:** `requeue=false`; DLQ/quarantine for investigation.
- **Transient infrastructure errors:** retry **with delay/backoff and limits**, never infinite hot requeue.
- **Expected business rejections:** record business outcome and ACK.
- **Already processed (`eventId` duplicate):** skip duplicate side effect, ACK.
- **Unclassified errors:** bounded retry policy, telemetry, and stopping point; never infinite auto-requeue.

### 7.3. requeue=false Does Not Automatically Guarantee DLQ Presence

The source queue must have a properly configured DLX, the target exchange must exist, and a binding must lead to the retention queue. When RabbitMQ dead-letters, the message can carry an `x-death` header noting reason `rejected`.

However:

- `basicReject(tag,false)` **does not mean** the consumer publishes directly to the DLQ itself.
- DLX is internal broker routing; missing routes, permissions, or destination resources can prevent the message from being retained as desired.
- A full DLQ or missing triage workflow is also an operational risk.
- Do not assert "failed messages are durably saved in DLQ" solely from calling the method without verifying the destination and dead-letter semantics.

## 8. Crucial Version Point: Quorum Queues from RabbitMQ 4.3 Onward

**RabbitMQ 4.3 changed how processing failures are counted on quorum queues.** The [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack) and [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) docs specify the following difference:

| Requeue operation | RabbitMQ 4.3+ quorum queue | Meaning |
|---|---|---|
| `basicReject(tag, true)` | **Increments failed processing count** / delivery count under poison-message semantics | Can drive the message to `delivery-limit` |
| `basicNack(tag, false, true)` | **Does not increment delivery count** under new semantics | Consumer reports unprocessed; repeated nack will not hit poison limit |
| `basicNack(tag, true, true)` | **Does not increment delivery count** under new semantics | NACKs an unprocessed batch; each attempt not counted as business failure |
| `basicReject(tag, false)` | Removes from source / routes to DLX if present | Not requeued, so delivery-limit no longer keeps it at source |
| `basicNack(tag, false, false)` | Removes from source / routes to DLX if present | Not requeued, so delivery count is not used for subsequent decision |

**Prior to RabbitMQ 4.3**, requeues via `basic.nack` on quorum queues counted toward the delivery limit under older behavior. Do not apply a 4.2 runbook directly to 4.3 or 4.4 for poison-message protection.

### 8.1. x-delivery-count and x-acquired-count

In 4.3+:

- `x-delivery-count` reflects **failed processing attempts under queue rules**; `basic.reject` requeue is one operation that increments this count.
- `x-acquired-count` tracks how many times the broker assigned the message to a consumer; this can exceed how many times application code actually started processing.
- `basic.nack` requeue increments acquired count yet **does not increment delivery count** under the new rules.
- Both headers are **operational signals**, not idempotency keys or replacements for business retry stores.

If the application expects failing messages to auto-dead-letter after multiple failed attempts on 4.3+ quorum queues, **use `basic.reject(tag,true)` for genuine processing failures** when relying on `delivery-limit`. `basic.nack` is better suited when a message **was not processed**, such as a worker returning deliveries during shutdown.

### 8.2. Delivery Limit Is Not Retry Backoff

Quorum queues have a `delivery-limit` (default 20 in current releases). Once exceeded, RabbitMQ can dead-letter or drop the message per configuration.

**Capping failure attempts does not create delay.** If consumers rapidly reject/requeue, redeliveries can still generate load before reaching the limit. For transient errors needing backoff, design delayed retries such as TTL/DLX retry queues or an appropriate scheduler.

### 8.3. Note on Classic Queues

Classic queues do not share the same poison-message delivery limit mechanism as quorum queues. Do not rely on `basic.reject` as a default retry counter for classic queues; design a **dedicated retry policy** or external state store.

### 8.4. Do Not Swap Reject to Nack Just to "Standardize APIs"

Refactoring `basicReject(tag,true)` to `basicNack(tag,false,true)` can **alter poison-message handling** on 4.3+ quorum queues. When upgrading brokers or clients, re-test:

- `x-delivery-count`/`x-acquired-count`.
- Retry counts and intervals between retries.
- When messages hit `delivery-limit`.
- DLX/DLQ configuration and `delivery_limit` events.
- Correctness of idempotency during redeliveries.

## 9. DLX for Rejected or Non-Requeued Nacked Deliveries

A topology for the hands-on lab:

```mermaid
flowchart LR
    P["Publisher"] --> IN[("lab.ack.work")]
    IN --> C["Manual ack consumer"]
    C -->|"Successful ACK"| OK["Complete"]
    C -->|"Reject or Nack<br/>requeue=false"| X{"lab.ack.dlx<br/>direct"}
    X -->|"routingKey=failed"| DLQ[("lab.ack.dlq")]
    C -->|"Nack requeue=true"| IN
```

Key requirements:

1. Create the dead-letter exchange.
2. Create the DLQ and bind from DLX to DLQ.
3. Configure the source queue with `dead-letter-exchange` and `dead-letter-routing-key` via policy (recommended) or `x-dead-letter-*` arguments.
4. Ensure appropriate permissions/vhost and capacity for the DLQ to hold messages.
5. Verify via **source Ready/Unacked and DLQ message count**, not merely by logging that `basicReject` was called.

### 9.1. Broker Policy Example

For queue `orders.work` and direct DLX `orders.dlx`:

```bash
rabbitmqctl set_policy orders-dlx '^orders\.work$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"failed"}' \
  --apply-to queues --priority 10
```

RabbitMQ recommends configuring dead-lettering via **policy** because it can be adjusted without redeclaring the queue. The example uses Bash quoting; for PowerShell, use appropriate escaping or the Management UI.

### 9.2. DLX Does Not Distinguish "Reject" from "Nack" as a Business Code

When both `requeue=false` commands trigger dead-lettering, RabbitMQ may record `x-death.reason=rejected`. This header **does not tell you** whether the error was `INVALID_SCHEMA` or `DB_TIMEOUT`, nor which client method was called.

To classify root causes in detail, include `eventId`/`messageId` in logs/traces, stable `reason` metrics, and quarantine/retry workflows. Do not rely on mutating an application header on the message after the consumer receives it: a consumer cannot edit the broker's queued copy using ACK/NACK alone.

## 10. Java Lab: Reject One Delivery Then Nack Multiple Deliveries

Verification goals:

1. Publish **A, B, C** to a fresh source queue.
2. Receive all three deliveries on **one consumer channel**, leaving all three **Unacked**.
3. Call `basicReject(tagB, false)`: only B moves to DLQ.
4. Call `basicNack(tagC, true, true)`: requeues A and C since B was already rejected.
5. Fetch the two redelivered messages; ACK one, reject one.
6. Verify source Ready=0, DLQ Ready=2; do not assert a fixed redelivery order.

The lab uses a **classic queue** to focus on tag-scope semantics; quorum delivery counting is tested separately in Section 14.

### 10.1. Environment

Requires RabbitMQ AMQP 0.9.1 and Java 17+. Example **isolated lab** Docker broker:

```bash
docker run -d --name rabbitmq-ack-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

If ports are in use, change host ports and update the client. Do not spin up unmanaged brokers/containers on shared resources. `labuser/labpass` is only for isolated lab machines; production requires secrets, TLS, and least-privilege access.

Maven dependency:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

The dependency above is an illustrative version milestone; in real deployments use organization-supported releases and verify Java API and broker version compatibility.

### 10.2. Standalone Runnable Java Class

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

public final class RejectAndNackLab {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String runId = UUID.randomUUID()
                .toString().substring(0, 8);
        String dlxName = "lab.ack.dlx." + runId;

        try (Connection connection =
                     factory.newConnection("reject-nack-lab");
             Channel setup = connection.createChannel();
             Channel publisher = connection.createChannel();
             Channel consumer = connection.createChannel()) {

            // Isolated lab resources only, never real queues.
            setup.exchangeDeclare(
                    dlxName, BuiltinExchangeType.DIRECT, false);

            // Server-generated, non-durable, exclusive, auto-delete.
            String dlq = setup.queueDeclare(
                    "", false, true, true, null).getQueue();
            setup.queueBind(dlq, dlxName, "failed");

            Map<String, Object> arguments = new HashMap<>();
            arguments.put("x-queue-type", "classic");
            arguments.put("x-dead-letter-exchange", dlxName);
            arguments.put("x-dead-letter-routing-key", "failed");

            String source = setup.queueDeclare(
                    "", false, true, true, arguments).getQueue();

            publisher.confirmSelect();
            for (String id : new String[]{"A", "B", "C"}) {
                AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                                .messageId(id)
                                .contentType("text/plain")
                                .build();
                publisher.basicPublish(
                        "", source, properties,
                        id.getBytes(StandardCharsets.UTF_8));
            }
            publisher.waitForConfirmsOrDie(5000);

            // basicGet(..., false) = manual acknowledgement.
            // All three deliveries belong to the 'consumer' channel.
            GetResponse a = getRequired(consumer, source);
            GetResponse b = getRequired(consumer, source);
            GetResponse c = getRequired(consumer, source);

            long tagA = a.getEnvelope().getDeliveryTag();
            long tagB = b.getEnvelope().getDeliveryTag();
            long tagC = c.getEnvelope().getDeliveryTag();

            System.out.printf("tags: A=%d B=%d C=%d%n",
                    tagA, tagB, tagC);

            // Reject ONLY delivery B and DO NOT requeue.
            consumer.basicReject(tagB, false);

            // Reject all REMAINING Unacked deliveries with tag <= C.
            // Now only A and C remain, because B was already rejected.
            consumer.basicNack(tagC, true, true);

            // RPC on the same channel reads state after broker
            // has processed the preceding reject/nack frames.
            int ready = consumer.queueDeclarePassive(source)
                    .getMessageCount();
            int deadReady = consumer.queueDeclarePassive(dlq)
                    .getMessageCount();

            require(ready == 2,
                    "Source must have 2 requeued messages");
            require(deadReady == 1,
                    "DLQ must have exactly message B at this stage");
            System.out.println("After bulk NACK: ready=" + ready
                    + ", DLQ=" + deadReady);

            // Redelivery may not preserve original A/C order.
            GetResponse again1 = getRequired(consumer, source);
            GetResponse again2 = getRequired(consumer, source);

            System.out.println("Redelivery 1 id="
                    + again1.getProps().getMessageId()
                    + " flag="
                    + again1.getEnvelope().isRedeliver());
            System.out.println("Redelivery 2 id="
                    + again2.getProps().getMessageId()
                    + " flag="
                    + again2.getEnvelope().isRedeliver());

            // ACK one, reject one: finally no Ready left in source.
            consumer.basicAck(
                    again1.getEnvelope().getDeliveryTag(), false);
            consumer.basicReject(
                    again2.getEnvelope().getDeliveryTag(), false);

            int finalReady = consumer.queueDeclarePassive(source)
                    .getMessageCount();
            int finalDlqReady = consumer.queueDeclarePassive(dlq)
                    .getMessageCount();

            require(finalReady == 0,
                    "Source must have no Ready messages left");
            require(finalDlqReady == 2,
                    "DLQ must have 2 messages");
            System.out.println("PASS: source Ready="
                    + finalReady + ", DLQ Ready=" + finalDlqReady);

            // Both exclusive/auto-delete queues auto-clean when
            // connection closes. The named lab exchange stays;
            // delete it after verification if you want full cleanup.
            System.out.println("Lab DLX: " + dlxName);
        }
    }

    private static GetResponse getRequired(
            Channel channel, String queue) throws Exception {
        GetResponse response = channel.basicGet(queue, false);
        if (response == null) {
            throw new IllegalStateException(
                    "No message remaining in " + queue);
        }
        return response;
    }

    private static void require(boolean condition, String reason) {
        if (!condition) {
            throw new IllegalStateException(reason);
        }
    }
}
```

**Important points when reading the code:**

- `setup` declares topology; `publisher` sends with publisher confirms; `consumer` receives and ACKs/NACKs. **Never use publisher tags to settle consumer deliveries**.
- All of A/B/C use the **same receiving channel**, making `multiple=true` scope easy to observe.
- `basicReject(tagB,false)` settles B first; bulk NACK up to C affects only the still-Unacked **A and C**.
- `basicNack(tagC,true,true)` requeues A/C; **it cannot bring B back to life**.
- Upon retrieving the two messages again, they receive new delivery tags. Never reuse old `tagA`/`tagC`.
- Both server-named exclusive/auto-delete queues are **ephemeral lab resources**; the named DLX is a **non-durable** exchange that can remain until deleted or broker restart. Only delete the exchange for your own `runId` after the experiment.
- Source/DLQ are used within this connection's scope; if inspecting from Management UI, you can view queue stats without using another connection to consume an exclusive queue.
- Lab messages use `AMQP.BasicProperties.Builder` to set `messageId` explicitly; event IDs verify messages rather than replacing delivery tags.

**Intentional lab limitations:** the program neither calls a business database nor proves crash durability. `basicGet` is used for convenient tag-order verification, not as advice to replace push consumers with polling everywhere. In production, use `basicConsume` or `@RabbitListener` suited to the workload.

### 10.3. Expected Results Table

| Stage | Source Ready | Source Unacked | DLQ Ready |
|---|---:|---:|---:|
| After publishing A/B/C, before `basicGet` | 3 | 0 | 0 |
| After three `basicGet(autoAck=false)` | 0 | 3 | 0 |
| After `basicReject(B,false)` | 0 | 2 | 1 |
| After `basicNack(C,true,true)` | 2 | 0 | 1 |
| After fetching A/C again | 0 | 2 | 1 |
| After ACKing one and rejecting one | 0 | 0 | 2 |

**These are expected results in a lab with no other consumers, no TTL/overflow, and stable topology.** If re-running on an existing queue or using other queues/policies, re-measure the actual state.

### 10.4. Checking the redelivered Flag

After bulk nack with requeue, when the broker redelivers A/C, the `redelivered` flag is normally set to `true`. This indicates the message **was previously delivered**, not how many times it was processed successfully.

Do not use `redelivered=false` to conclude a logical event was never processed before: the publisher may retry and create a new message with the same `eventId`, whose initial delivery still has `redelivered=false`.

## 11. Using basicReject and basicNack in a Push Consumer Callback

In real applications, consumers receive messages via `basicConsume`. Example illustrating error classification:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;

final class ValidatingConsumer {
    private final OrderService service;
    private final OrderValidator validator;

    ValidatingConsumer(
            OrderService service, OrderValidator validator) {
        this.service = service;
        this.validator = validator;
    }

    void start(Channel channel) throws Exception {
        channel.basicQos(10);

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();

            try {
                OrderCreated order =
                        validator.parse(delivery.getBody());

                // Business method must commit side effect and
                // idempotency marker before ACK.
                service.processOnce(order);
                channel.basicAck(tag, false);

            } catch (InvalidPayloadException invalid) {
                // Permanently malformed payload; do not hot-retry.
                channel.basicReject(tag, false);

            } catch (TransientProcessingException transientError) {
                // Lab: move out of source queue for DLX pipeline handling.
                // Production: must separate backoff retry / DLQ.
                channel.basicNack(tag, false, false);
            }
        };

        channel.basicConsume(
                "orders.work", false, callback, consumerTag -> { });
    }
}
```

`OrderService`, `OrderValidator`, `OrderCreated`, and the two exception classes are **business components you must implement**. The code only illustrates where acknowledgement decisions occur. In production:

1. Ensure `processOnce` actually implements idempotency/transactions.
2. Only ACK after processing succeeds.
3. Data errors must never be requeued infinitely.
4. Transient errors need backoff/bounded retries, not permanent silent exile to a DLQ.
5. Catch and handle unexpected exceptions per policy; never `catch(Exception)` and ACK to drop work.
6. Ensure two threads never call ACK/NACK concurrently on a channel without a tested coordination mechanism.

### 11.1. Should You Use Bulk NACK in Asynchronous Callbacks?

Usually **no**, unless the consumer implements a **batch coordinator** that knows for certain every delivery before the tag watermark is still unprocessed.

Suppose delivery tag 10 is taking a long time, tag 11 finished but hasn't ACKed yet, and tag 12 failed. Calling `basicNack(12,true,false)` can **dead-letter 10 and 11 as well**, even though task 11 already applied its side effects. Therefore, with concurrent handlers, default to `multiple=false` and settle each delivery individually.

## 12. Spring AMQP: Manual Ack, Reject, and Nack

Spring offers two main approaches:

- **Container AUTO:** framework interprets a clean listener return to ACK, or classifies exceptions to decide reject/requeue.
- **Container MANUAL:** listener code directly uses `Channel.basicAck`, `basicReject`, and `basicNack`.

### 12.1. Listener with Manual Acknowledgement

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {
    private final OrderValidator validator;
    private final OrderService service;

    public OrderListener(
            OrderValidator validator, OrderService service) {
        this.validator = validator;
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.work",
            ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            OrderCreated event =
                    validator.parse(message.getBody());
            service.processOnce(event);
            channel.basicAck(tag, false);

        } catch (InvalidPayloadException invalid) {
            channel.basicReject(tag, false);

        } catch (TransientProcessingException transientError) {
            // Illustrates routing to DLX/retry pipeline;
            // do not requeue directly in an infinite loop.
            channel.basicNack(tag, false, false);
        }
    }
}
```

**Do not copy straight into production without a retry topology**: both error branches use `requeue=false`, meaning if the queue lacks a DLX, messages can be discarded. For transient DB errors, a configured and tested retry pipeline is required.

**Do not combine MANUAL ack with other code ACKing the same tag.** In manual mode, ACK/NACK/reject responsibility belongs to the listener/application. If an error happens before the method is invoked (converter, argument resolver), container exception handling must also be configured to avoid stuck messages or unintended requeues.

### 12.2. AUTO Listener with Exception Policies

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = "orders.work")
public void onEvent(OrderCreated event) {
    try {
        processBusiness(event);
    } catch (InvalidPayloadException invalid) {
        // Instructs container to reject without requeue when handling exception.
        throw new AmqpRejectAndDontRequeueException(
                "Invalid event", invalid);
    }
}
```

In Spring AMQP, `AmqpRejectAndDontRequeueException` can force non-requeue **regardless of `defaultRequeueRejected`**; `ImmediateRequeueAmqpException`/equivalent depending on version can be used when requeue is needed. However, final behavior depends on the error handler, retry interceptor, and Spring AMQP version.

**Difference from manual method:** the AUTO snippet does not call `basicReject` itself. The container issues the appropriate acknowledgement/reject based on method result and exception policy.

### 12.3. Environment-Specific Container Configuration

Example Spring Boot AMQP 0.9.1:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Secret from SPRING_RABBITMQ_PASSWORD
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

- `acknowledge-mode: manual` requires code to handle acknowledgements completely.
- `prefetch: 10` caps Unacked deliveries per consumer appropriately.
- `concurrency` and `max-concurrency` control consumer count for the **simple** container; **direct container** uses different properties.
- If the listener annotation already specifies `ackMode="MANUAL"`, ensure this config does not conflict with another listener factory.
- Never hardcode production passwords; use secrets/environment variables and appropriate TLS.

### 12.4. When Spring Uses Asynchronous Listener Returns

If a listener returns a `CompletableFuture` or other framework-supported async type, Spring can manage ACK/NACK once the future completes. Follow the acknowledge mode/exception handling from your Spring AMQP version's reference, and never ACK early while the async task is still running.

With listeners processing multiple work items concurrently, **do not use `multiple=true` just because multiple futures are returned**. Each delivery has its own tag and independent state.

## 13. Batch Processing: When to Choose Multiple basic.nack?

### 13.1. Sequential Batch, All Uncommitted

Suppose a consumer received a batch of tags 101–110, none ACKed yet, and **none have executed any durable side effects**. If the system is stopping or hits a shared environment error, the whole batch on that channel can be returned:

```java
long lastTag = 110;
channel.basicNack(lastTag, true, true);
```

This command requests requeuing **all outstanding tags ≤110** on the channel, not limited to 101–110 if older unacked deliveries remain. Therefore, if using this pattern, verify no earlier batches remain outstanding.

### 13.2. Some Messages Committed, Some Not

Suppose:

```text
Tag 201: DB committed, not yet ACKed
Tag 202: not started yet
Tag 203: currently processing
Tag 204: schema error
```

**Do not use** `basicNack(204,true,false)`, because it will reject committed tag 201 as well as unclassified tasks.

Safe approach:

```java
channel.basicAck(201, false);        // Finish 201.
channel.basicNack(202, false, true); // Return 202 (per policy).
// Wait for 203 to finish or handle safe shutdown.
channel.basicReject(204, false);     // Permanently invalid payload.
```

In asynchronous code, there must be a mechanism ensuring these calls do not race with running tasks. If coordination is impossible, closing the channel causes unacked deliveries to be requeued, though idempotency is still required for committed side effects whose ACKs were lost.

### 13.3. Does Bulk Rejection Affect Ordering?

Yes. Requeuing multiple deliveries can alter queue position and delivery scheduling when a queue has multiple consumers. Never promise global FIFO processing simply by NACKing tags in ascending order.

If ordering within an aggregate is a business requirement, consider key partitioning, single active consumer, or version checks during processing, rather than relying on a bulk nack to "roll back to a prior state."

## 14. Advanced Practice: Testing Delivery Limit on a Quorum Queue

**Perform only in an isolated lab**, on RabbitMQ **4.3+**. Requires quorum queue support and an appropriate cluster/app setup; a quorum queue does not automatically become HA in a single-node lab.

### 14.1. Scenario

Create a new quorum queue, e.g., `lab.quorum.poison`, with `delivery-limit=3` (via suitable policy) and a DLX. Publish a message with a clear `eventId`.

Using a manual ack consumer, compare two runs **on separate queues/messages**:

**Test A:**

```java
channel.basicReject(tag, true);
```

After each redelivery, read the relevant headers. With RabbitMQ 4.3+, rejected processing attempts increment the delivery count and once the limit is exceeded, the message goes to DLX or is dropped.

**Test B:**

```java
channel.basicNack(tag, false, true);
```

With RabbitMQ 4.3+, this does not increment the poison-message delivery count under the new semantics; do not rely on delivery-limit to automatically stop the NACK loop. Stop the experiment manually after a few redeliveries.

### 14.2. Notes on Measuring Counters

`x-acquired-count` shows how many times the broker assigned the message to a consumer, **without guaranteeing application callbacks ran each time**. `x-delivery-count` tracks the failure count used in delivery limits. Observe both alongside logs and DLQ status.

**On RabbitMQ 4.2 and earlier**, do not apply the same `basic.nack` conclusion as 4.3+: documentation explicitly notes the behavior changed in 4.3.

### 14.3. Why Not Turn Delivery-Limit into a Retry Scheduler?

Delivery limit is a **failure cap**, not a timer. When consumers quickly reject with `requeue=true`, the message can redeliver very fast, causing load before hitting the threshold. Use delay/backoff and dedicated observability for recoverable infrastructure failures.

## 15. Failure Scenarios and Diagnostics

| Symptom | Possible cause | How to verify/fix |
|---|---|---|
| `PRECONDITION_FAILED - unknown delivery tag` | ACK/NACK on wrong channel, tag already settled, or double-ack | Log channel identity and tag; settle each delivery once |
| After `basicReject(tag,false)` message doesn't appear in DLQ | Missing DLX, missing binding, or target failure | Check queue policy, exchange/binding, permissions, and DLQ metrics |
| NACKed one tag yet many messages disappeared from Unacked | Accidental `multiple=true` | Inspect `basicNack(tag,true,...)` calls and tags/channels |
| Multiple NACK does not affect messages on another channel | This is the **correct** semantics | Distinguish per-channel tags; handle each channel separately |
| Message loops and CPU/logs spike | `requeue=true` for permanent errors | Move fatal errors to DLQ, bounded retry/backoff |
| Quorum 4.3+ never expires poison message despite repeated nacks | `basic.nack` requeue does not increment delivery count | Use `basic.reject` for genuine processing errors if relying on delivery-limit |
| Message committed DB yet redelivered | Lost ACK or closed channel | Idempotency by eventId; ACK after commit |
| Very low Ready, high Unacked | Consumer holding too many deliveries or stuck | Check prefetch, concurrency, processing latency |
| Spring listener doesn't run yet messages keep failing | Converter/argument resolution fails before callback | Use raw Message or configure an appropriate error handler |
| Spring listener ACKed twice | Manual ack alongside framework/interceptor auto-ACK | Pick one layer to own acknowledgements |
| DLQ grows infinitely | Producer sending invalid data, broken retry, or missing DLQ triage | Alerting, root-cause classification, quotas/retention |
| Bulk NACK in multithreaded worker loses work | Some deliveries applied side effects before ACK | Use `multiple=false` and track state per tag |

### 15.1. Do Not Confuse Publisher Confirm NACK with Consumer NACK

When the broker sends `basic.nack` to a **publisher** in confirm mode, it reports that the broker could not process one or more publishes under confirm semantics; in the publisher context, `requeue` is not a consumer option.

When a **consumer** calls `basicNack(...)`, it acts on received deliveries from a queue. Therefore dashboards/metrics must distinguish:

```text
publisher_confirms_nack_total
consumer_negative_ack_total
consumer_requeue_total
dlx_rejected_total
```

Never lump both into one "nack count" and misdiagnose the source of errors.

## 16. Observability and Operations

A well-operated system should track:

| Metric/indicator | Question |
|---|---|
| `messages_ready` | Are messages waiting for delivery piling up? |
| `messages_unacknowledged` | Are deliveries being held unconfirmed too long? |
| `consumer_ack_rate` | Is business completion throughput dropping? |
| `consumer_reject_rate` / `consumer_nack_rate` | Are there many errors or unprocessed deliveries? |
| `redeliver_rate` | Are messages being redelivered frequently? |
| `dlq_ready`, `dlq_oldest_age` | Are failed messages sitting untriaged? |
| `x-delivery-count` / `x-acquired-count` on quorum | Is the poison-message policy behaving properly? |
| `consumer_count`, `prefetch` | Are there enough workers and reasonable in-flight limits? |
| `processing_latency_seconds` | Is a downstream bottleneck causing timeouts? |
| `consumer_ack_timeout`, channel closes | Are deliveries held too long or acking wrong tags? |

Read-only CLI commands to run on the target lab broker/vhost:

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers
rabbitmqctl list_channels connection number consumer_count \
  messages_unacknowledged
rabbitmqctl list_policies -p /
```

On Windows PowerShell, write on one line or use appropriate line-continuation syntax; the line breaks above are for Bash. If using Docker, the `docker exec rabbitmq-ack-lab` prefix is valid only for the created lab container.

**Observation should not mutate load:** "Get messages" in the Management UI can change delivery states depending on the selected ACK/requeue mode. For accurate inspection, prefer metrics/snapshots and application logs; never accidentally pull/ACK real business messages just to observe.

## 17. Exercises and Self-Check Questions

### Exercise A — Fill Out the Command Impact Table

Suppose a channel holds Unacked deliveries:

```text
Tag: 10:A, 11:B, 12:C, 13:D, 14:E
```

Predict which messages remain Unacked and which are affected after:

1. `basicReject(12,false)`.
2. `basicNack(14,true,true)`.
3. Another consumer on another channel receives one of the requeued messages.

**Answer:** step 1 settles only C. Step 2 requeues Unacked A, B, D, E with tags ≤14; **does not requeue C**. Step 3 yields a new delivery tag **on the new receiving channel**; never use the old tag to ACK.

### Exercise B — One Reject or Multiple Nack?

A worker received tags 101–110, and tags 102, 104, and 108 were already ACKed; all others remain unprocessed. If it calls:

```java
channel.basicNack(110, true, false);
```

Identify which tags are negatively ACKed. Why does calling `basicReject(110,false)` produce a different result?

**Answer:** 101, 103, 105, 106, 107, 109, 110 are bulk NACKed; 102, 104, 108 were already ACKed so they are unaffected. `basicReject(110,false)` acts only on tag 110.

### Exercise C — Classifying Three Errors

Given three messages:

- M1: missing `orderId`, JSON contract violation.
- M2: database timeout, valid message.
- M3: order expired and business rules decide to decline.

Choose ACK/reject/nack, requeue, and DLQ/retry policy for each case, and explain why.

**Hint:** M1 won't fix itself upon requeue; M2 needs retry with delay/backoff; M3 may be a normal business outcome requiring state commit and ACK.

### Exercise D — Comparing RabbitMQ 4.2 and 4.4

With a quorum queue having the same delivery-limit, suppose a consumer always calls `basicNack(tag,false,true)` on failed messages. Why can the poison-message limit outcome differ between the two versions? When must you switch to `basicReject(tag,true)`?

### Exercise E — Simulating Lost ACK

1. Publish a message and receive manually.
2. Consumer commits DB and closes connection **before ACK** in the lab.
3. Another consumer receives the message again.
4. Perform idempotency check.
5. ACK after verifying side effect already exists.

Explain why a queue does not "broadcast two copies" yet the same logical event can still run the handler twice.

### Exercise F — Verifying DLX

1. Configure a DLX for a test queue.
2. Reject a message with `requeue=false`.
3. Inspect DLQ Ready, `x-death`, and message ID.
4. Remove the DLX binding in a separate lab and repeat.
5. Explain why you cannot assume calling reject means data is durably stored in the DLQ.

### Exercise G — Designing Shutdown

There are five Unacked deliveries on a channel: two committed but unacked, one mid-DB-write, two not yet started. May you immediately call `basicNack(lastTag,true,true)`? Write a shutdown plan with accurate ACKs, stopping receipt, waiting on transactions, and idempotency when requeue is unavoidable.

## 18. Production Checklist

- [ ] Consumer uses manual ACK or explicitly managed Spring AUTO completion, never enabling broker autoAck arbitrarily.
- [ ] Distinguishes permanent data errors, transient infrastructure errors, and expected business outcomes.
- [ ] Chooses `basic.reject` when rejecting **one** delivery; `basic.nack` when genuinely needing one or many.
- [ ] `multiple=true` is applied only when knowing for sure all outstanding tags ≤ mark on the **same channel**.
- [ ] Never uses `multiple=true` out of habit in multithreaded processing.
- [ ] ACK/NACK/reject on the exact receiving channel, never double-acking or reusing old tags.
- [ ] `requeue=true` is governed by retry/backoff; no hot loops.
- [ ] `requeue=false` has DLX/DLQ configured, with permissions/bindings and capacity tested.
- [ ] For quorum queues 4.3+, verified `basic.reject` vs `basic.nack` behavior regarding delivery-limit.
- [ ] When upgrading from RabbitMQ 4.2, re-tested poison-message behavior.
- [ ] Has idempotency by eventId/consumer and commit before ACK.
- [ ] Publisher confirms are not confused with consumer ACK/NACK.
- [ ] Prefetch, concurrency, and ACK durations are tuned to downstream capacity.
- [ ] DLQ has retention/ACL, dashboards, and controlled triage/replay procedures.
- [ ] Logs include eventId, deliveryTag, channel/consumer identity, and error category without leaking sensitive payloads.
- [ ] Rehearsed crash after commit before ACK, requeue, channel close, and shutdown.
- [ ] Never deletes/purges production queues or volumes just to test reject/nack.

## 19. Summary and Official Documentation

**Five points to remember:**

1. **`basic.reject` rejects only one delivery; `basic.nack` can reject one or multiple deliveries** via the `multiple` parameter. Bulk NACK affects only **unacknowledged** tags on the **same channel** not exceeding the specified tag.
2. **`requeue=true` returns the message to the queue**, which can cause redeliveries and retry loops. **`requeue=false`** can dead-letter if a DLX is configured; otherwise the message may be discarded.
3. **Starting in RabbitMQ 4.3, quorum queues distinguish processing failures from unprocessed deliveries:** `basic.reject` requeue increments the delivery failure count; `basic.nack` requeue does not increment that counter. This directly affects `delivery-limit`.
4. **ACKing/NACKing the right tag is not enough for business exactly-once.** Losing connection between commit and ACK can still trigger redelivery; idempotency and proper error workflows are required.
5. **Real outcomes must be verified on the queue and DLQ.** Calling a reject method does not guarantee the message was durably saved elsewhere, and Unacked/Ready counts fluctuate with concurrency.

Refer to official documentation matching your deployed versions:

1. [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): differences between `basic.reject` and `basic.nack`, bulk NACK, requeue, and impact on quorum delivery count.
2. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, ACK/NACK semantics, multiple, per-channel scope, and publishers.
3. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering on reject/nack requeue=false, TTL, max length, and delivery-limit.
4. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): poison message handling, delivery count/acquired count, and changes from 4.3.
5. [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, acknowledgement timeout, and redelivery.
6. [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): limiting unacked deliveries.
7. [RabbitMQ — Java Client API Guide](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Channel` usage, consume callbacks, and channel thread safety.
8. [Spring AMQP — Resilience and Error Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): `AmqpRejectAndDontRequeueException`, error handlers, and requeue policy.
9. [Spring AMQP — Asynchronous Listener Returns](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): ACK/NACK when a listener completes asynchronously.
10. [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `@RabbitListener`, MANUAL/AUTO modes, and container configuration.

Accurately understanding **rejecting one delivery** and **nacking multiple deliveries** is an essential part of reliable RabbitMQ systems: it lets you return the right messages to the queue, drop invalid payloads, manage unprocessed batches, and avoid accidentally losing or duplicating business tasks.
