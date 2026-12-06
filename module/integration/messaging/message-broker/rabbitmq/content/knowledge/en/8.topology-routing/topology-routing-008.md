# Overlapping Routing Paths and Verifying Received Copy Counts

**Chapter:** Topology and Routing  
**Scope:** RabbitMQ AMQP 0.9.1; exchanges, queues, bindings, and exchange-to-exchange bindings; hands-on with Java client or Spring AMQP, combined with publisher confirms, consumer acknowledgements, retries, dead-lettering, load limits, and duplicate-handling controls.

An `OrderCreated` event flowing through RabbitMQ may match **two bindings on the same queue**, while also traversing **two exchange-to-exchange (E2E) branches** that converge into that same queue. A very practical question arises: *will RabbitMQ place one or multiple copies of the message into the queue?* A harder second question: *if a consumer prints the same `eventId` twice, was it definitely caused by two overlapping bindings?*

In RabbitMQ AMQP 0.9.1, **a single publish is routed to each distinct destination queue at most once**, even when multiple bindings or E2E paths match. However, **each distinct destination queue receives its own copy**, and **separate publish calls**—even re-sending the same event—remain separate sends. Moreover, a consumer may receive a redelivery after connection loss or a missing ACK. Separating these three concepts prevents misdiagnosing why a system records orders, sends emails, or updates inventory multiple times.

> **Core Principle:** count **publish attempts**, **destination queues**, **deliveries**, and **business side effects** separately. "One copy per queue for a single routing pass" is not an application-level exactly-once guarantee.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish **a publisher publishing multiple times**, **one publish reaching multiple queues**, **one queue with multiple matching bindings**, and **one delivery being redelivered**.
- Determine the actual set of destination queues for direct, topic, fanout exchanges, and exchange-to-exchange paths.
- Explain why multiple matching bindings on **the same queue** do not create multiple copies from one publish.
- Analyze "diamond" E2E topologies and cyclic routing paths.
- Verify copy counts using **`messageId`/`eventId`**, Ready/Unacked state, binding inspection, and controlled consumers.
- Implement the Java AMQP 0.9.1 lab and equivalent topology in Spring AMQP.
- Identify duplicate processing caused by **publisher retries**, **consumer redeliveries**, **retry/DLX/replay**, or **multiple distinct subscriber applications**.
- Design idempotency, publisher confirms, acknowledgements, and observability sufficient to separate routing bugs from application bugs.

## 2. Definitions: Copies, Paths, and Deliveries Are Three Different Things

Suppose a publisher emits an event with `eventId=E-101` to a topic exchange. Two queues receive the event: `inventory.work` and `audit.events`.

```mermaid
flowchart LR
    P["Publisher<br/>1 basic.publish<br/>eventId=E-101"] --> X{"Topic exchange"}
    X -->|"order.created"| A[("inventory.work<br/>1 copy")]
    X -->|"order.*"| B[("audit.events<br/>1 copy")]
    A --> C1["Inventory consumer"]
    B --> C2["Audit consumer"]
```

Upon successful routing, **two different queues** each receive **one logical copy** of the event. Total queue copies is **2**, even though the publisher called `basic.publish` **once**.

Conversely, if one queue has two matching bindings:

```text
Exchange: orders.events (topic)
Queue: audit.events

Binding 1: order.*
Binding 2: order.created

Publish with routing key: order.created
```

Both bindings match, yet `audit.events` **gets only one copy for this publish**. RabbitMQ does not insert two messages into the same queue merely because two bindings matched.

### 2.1. Vocabulary for Accurate Counting

| Concept | Unit counted | Example | Always equal? |
|---|---|---|---|
| **Logical event** | `eventId` / business | One order was created | No. One event can be published again |
| **Publish attempt** | One `basic.publish` call | Sending `E-101` to exchange | No. Same event can have multiple attempts |
| **Matched binding** | One matching routing rule | `order.*` and `order.created` | No. Multiple bindings can target one queue |
| **Distinct destination queue** | Concrete queue name | `inventory.work`, `audit.events` | Counts destination queues, not paths |
| **Queued copy** | One message from one publish placed in a queue | One copy in `audit.events` | Not necessarily equal to matched bindings |
| **Delivery** | One broker delivery to a consumer | `basic.deliver` / `basic.get-ok` | One queued copy can be redelivered |
| **Business side effect** | DB write / email / charge | One order processing row | App must deduplicate to achieve once-only business effect as needed |

**Core truth:** multiple paths to the same queue do not multiply copies of **a single publish**; however, sending the same event twice can create two separate messages, and redelivery can make a consumer see **one message** multiple times.

### 2.2. RabbitMQ Routing Rule

For a successful publish, RabbitMQ determines the **set of distinct destination queues** based on topology and routing key. A queue may be reached via multiple paths, yet within a single routing pass it receives only one copy.

This rule is documented in [RabbitMQ — Exchange-to-Exchange Bindings](https://www.rabbitmq.com/docs/e2e) and [AMQP 0.9.1 Compatibility and Conformance](https://www.rabbitmq.com/docs/specification).

**Do not reverse-infer:** the rule above **does not mean** RabbitMQ automatically deduplicates by `messageId` or body. RabbitMQ does not treat two separate publish calls with the same `messageId` as one event by default.

## 3. Case 1 — Multiple Matching Bindings on the Same Queue

Use topic exchange `lab.routing.events` and queue `lab.routing.audit`.

```mermaid
flowchart LR
    P["Publish 1 message<br/>order.created"] --> X{"Topic exchange<br/>lab.routing.events"}
    X -->|"binding: order.*"| Q[("lab.routing.audit")]
    X -->|"binding: order.created"| Q
```

Topic exchanges support wildcards:

- `*` matches **exactly one** routing key segment.
- `#` matches **zero or more** segments.
- Segments are separated by dots `.`.

With routing key `order.created`:

| Binding to the same audit queue | Matches? | Additional copies |
|---|---|---:|
| `order.*` | Yes | Audit queue receives **1 total**, not +1 separately |
| `order.created` | Yes | Does not add a second copy |
| `order.#` (if also declared) | Yes | Still does not add a third copy |

Result: **1 message in `lab.routing.audit`** for one publish of `order.created`, assuming the queue was previously empty, no consumers are running, and no other publishes occurred.

The key point is that RabbitMQ routes by **destination queue**, not by "each matching binding = enqueue once".

### 3.1. Does Re-Declaring the Exact Same Binding Cause Duplicates?

If a program re-declares the same binding with the same exchange, queue, routing key, and arguments, RabbitMQ does not treat that as a request to send another message or a "second subscription" giving the queue two copies. The bind operation creates/ensures a routing relationship; it **does not publish messages**.

However, an application might start **two separate consumers** after declaring topology. Two consumers do not turn one queued copy into two copies; they normally act as **competing consumers** on the same queue.

### 3.2. When a New Binding Increases System-Wide Copies

Suppose initially the exchange only has the audit queue. You add queue `lab.routing.email` and bind key `order.created`.

```mermaid
flowchart LR
    P["1 publish<br/>order.created"] --> X{"Topic exchange"}
    X -->|"order.* and order.created"| A[("audit<br/>1 copy")]
    X -->|"order.created"| B[("email<br/>1 copy")]
```

Now total copies across queues **increase from 1 to 2**, because the number of **distinct destination queues increased**. This matches the publish-subscribe pattern, where each service needs its own copy of an event.

Do not confuse "two bindings to the same queue" with "two queues binding the same key".

## 4. Case 2 — Multiple Queues Receiving One Message

With a direct exchange `orders.direct`, two queues can bind the same key `order.created`:

```text
orders.direct ── order.created ──> orders.inventory
             └─ order.created ──> orders.notification

Publish once, routingKey=order.created
  → orders.inventory:    1 copy
  → orders.notification: 1 copy
```

This is **selective broadcast by binding key**, not a duplication bug. Independent queues can have different consumers, backlog ages, TTLs, retries, and DLQs.

**Business example:** after an order is created, the warehouse must reserve stock and the notification service must send an email. Both receive the same event. When each consumer ACKs successfully, that represents each **subscription** processing its own queue's message; not one app accidentally "processing the event twice".

### 4.1. Fanout Does Not Mean One Queue Gets Multiple Copies

A fanout exchange ignores the routing key and routes messages to all bound queues. If queue `audit` and queue `notification` both bind the fanout exchange, each queue receives one copy. Even if the topology has multiple fanout/E2E paths converging back to `audit`, RabbitMQ still deduplicates paths to each destination queue for **the same publish**.

### 4.2. Two Consumers on One Queue Are Not Two Independent Subscriptions

```mermaid
flowchart LR
    X{"orders.events"} --> Q[("orders.work<br/>1 copy")]
    Q --> C1["Consumer A"]
    Q --> C2["Consumer B"]
```

Normally each delivery goes to **one consumer at a time**; consumers on the same queue compete for work to raise throughput. If A disconnects before ACK, the message may be **redelivered** to B. That does not mean the exchange originally created two copies.

To ensure **both inventory and notification receive the event**, you need **two separate queues**. To split tasks for a single workload, multiple consumers on **one queue** is appropriate.

## 5. Case 3 — Converging Exchange-to-Exchange Paths

RabbitMQ supports **exchange → exchange** (E2E) bindings as an AMQP 0.9.1 extension. This is a RabbitMQ routing extension, not the publisher emitting extra messages.

Consider this topology:

- Source exchange `lab.routing.primary` of type **topic**.
- Branch exchange `lab.routing.branch` of type **fanout**.
- Queue `lab.routing.audit` binds directly to primary **twice** and also binds to branch.
- Queue `lab.routing.fulfillment` binds directly to primary.
- Queue `lab.routing.metrics` binds to branch.
- Primary binds to branch with key `order.created`.

```mermaid
flowchart LR
    P["Publisher<br/>1 publish<br/>order.created"] --> E{"Topic<br/>primary"}
    E -->|"order.*"| A[("audit")]
    E -->|"order.created"| A
    E -->|"order.created"| F[("fulfillment")]
    E -->|"E2E: order.created"| B{"Fanout<br/>branch"}
    B -->|"fanout"| A
    B -->|"fanout"| M[("metrics")]
```

**The same `audit` queue is reached via three paths**: direct binding pattern `order.*`, direct binding `order.created`, and a path through the fanout branch. During the single publish, `audit` **receives only one message**.

Outcome table:

| Routing key | Queue audit | Queue fulfillment | Queue metrics | Total queue copies |
|---|---:|---:|---:|---:|
| `order.created` | 1 | 1 | 1 | **3** |
| `order.cancelled` | 1 (via `order.*`) | 0 | 0 | **1** |
| `order.created.v2` | 0 | 0 | 0 | **0** |
| `other.created` | 0 | 0 | 0 | **0** |

The table assumes all three queues are initially empty, no consumers are running, no alternate exchange or other bindings exist, and each row represents **a single separate publish**.

### 5.1. E2E Is Routing, Not Republishing

An E2E binding lets messages flow from a source exchange to a destination exchange. RabbitMQ evaluates them as part of **one overall routing pass**. Per the [RabbitMQ E2E documentation](https://www.rabbitmq.com/docs/e2e), the broker deduplicates paths and detects cycles during routing; each destination queue receives at most one copy of that publish.

**Operational consequence:** the *incoming publish* metric on the destination exchange in an E2E path may not increment the way direct client publishes to that exchange do. Check **destination queue publish/deliver metrics** and the binding graph, instead of using only an intermediate exchange's ingress count to conclude whether messages arrived.

### 5.2. Can E2E Bindings Form Cycles?

Topologically, exchange links can form a loop. RabbitMQ detects and breaks cycles during routing to prevent infinite forwarding of the same message. However, **you should never build cycles intentionally**:

- Makes topologies hard to read and modify.
- Increases route-evaluation complexity.
- Hides unintended bindings during deployment.
- Easily misleads operators about where messages originated.

This lab uses a **converging diamond**; no cycle is needed to verify per-queue deduplication.

## 6. The Exact Counting Formula: Based on the Set of Destination Queues

For a publish $p$, let:

- $B(p)$: matching bindings and E2E paths for the message.
- $Q(p)$: **the set of distinct destination queues** reachable via those paths.

Assuming every destination queue accepts the publish, no topology changes occur mid-flight, and no overflow/TTL intervenes:

\[
\text{Queued copies of publish } p = |Q(p)|
\]

**Not:**

\[
\text{Queued copies} = \text{Number of matching bindings}
\]

For example, if one message has five matching paths that all converge onto two distinct queues, **the number of copies placed in queues is 2**, not 5.

This formula counts **per publish**, and does not apply directly to counting deliveries or business executions when retries happen.

### 6.1. Do Not Treat Total Ready as the Sole Proof

`messages_ready` in the Management UI changes when:

- Consumers receive messages → Ready drops, Unacked may rise.
- Consumers ACK → Unacked drops.
- Messages expire via TTL, are purged, overflow, or dead-letter.
- Publishers send multiple messages back-to-back.
- Unacked messages are requeued after connection loss.
- The same queue already held messages from earlier tests.

Therefore, to **prove 1 publish → 1 copy/queue**:

1. Use **fresh, uniquely named queues per test run** or verify queues are empty.
2. **Run no consumers** during the Ready-counting step.
3. Use **one publisher channel** to send **one message with a unique `messageId`**.
4. Wait for publisher confirm and check mandatory return if applicable.
5. Read Ready on each queue, then **read the contents and `messageId`** to verify.
6. Record the actual topology and binding counts rather than guessing from an intended diagram.

## 7. Java Lab: Building a Diamond Topology and Verifying Copy Counts

This lab uses the **RabbitMQ Java client for AMQP 0.9.1**. The program creates exchanges/queues with a random suffix for **each run**, avoiding old queue data. It publishes two events and verifies:

- `order.created` appears **once in each of audit, fulfillment, and metrics**, even though audit has three routing paths.
- `order.cancelled` appears **once in audit** and does not enter the other two queues.
- Both events carry publisher-assigned `messageId`s for correlation.
- No asynchronous consumers run during the routing phase, preventing Ready counts from shifting.

### 7.1. Test Environment

Use RabbitMQ running at `localhost:5672` and a compatible Java client. Standalone Docker lab broker (only if ports are free):

```bash
docker run -d --name rabbitmq-routing-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Account `labuser/labpass` is only for an isolated lab machine. If another broker occupies these ports, change host ports and update the client; do not collide container names or interfere with shared brokers.

Maven dependency for plain Java:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

In real projects, verify recent client versions and support policies; do not assume RabbitMQ Server 4.x requires `amqp-client` 4.x.

### 7.2. Complete Program

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

public final class DuplicateRoutesLab {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String runId = UUID.randomUUID()
                .toString().replace("-", "").substring(0, 10);

        String base = "lab.routing." + runId;
        String primary = base + ".primary";
        String branch = base + ".branch";
        String audit = base + ".audit";
        String fulfillment = base + ".fulfillment";
        String metrics = base + ".metrics";

        String createdId = UUID.randomUUID().toString();
        String cancelledId = UUID.randomUUID().toString();

        try (Connection connection = factory.newConnection(
                     "duplicate-routes-lab-" + runId);
             Channel channel = connection.createChannel()) {

            // Both exchanges are durable. E2E is routing, not republishing.
            channel.exchangeDeclare(primary, "topic", true);
            channel.exchangeDeclare(branch, "fanout", true);

            channel.queueDeclare(audit, true, false, false, null);
            channel.queueDeclare(fulfillment, true, false, false, null);
            channel.queueDeclare(metrics, true, false, false, null);

            // Two overlapping bindings from primary to the SAME audit queue.
            channel.queueBind(audit, primary, "order.*");
            channel.queueBind(audit, primary, "order.created");

            // Fulfillment queue receives only one routing key.
            channel.queueBind(
                    fulfillment, primary, "order.created");

            // Fanout branch also leads to audit and metrics.
            channel.queueBind(audit, branch, "");
            channel.queueBind(metrics, branch, "");

            // exchangeBind(destination, source, routingKey).
            // With topic source, key order.created matches exact messages.
            channel.exchangeBind(
                    branch, primary, "order.created");

            AtomicInteger returnCount = new AtomicInteger();
            channel.addReturnListener(returned -> {
                returnCount.incrementAndGet();
                System.err.println("UNROUTABLE: "
                        + returned.getRoutingKey());
            });

            channel.confirmSelect();

            publish(channel, primary, "order.created", createdId);
            publish(channel, primary, "order.cancelled", cancelledId);

            // Publisher confirm ACK is not consumer ACK.
            // Because each publish waited for confirm, checking queues
            // afterward is sounder than calling basicPublish and sleeping.
            if (returnCount.get() != 0) {
                throw new IllegalStateException(
                        "Unrouted message detected");
            }

            // No consumers => every message stays in Ready.
            expectReady(channel, audit, 2);
            expectReady(channel, fulfillment, 1);
            expectReady(channel, metrics, 1);

            // Read/ACK the exact messages to inspect IDs,
            // rather than relying solely on queue depth.
            List<String> auditIds = drain(channel, audit, 2);
            List<String> fulfillmentIds =
                    drain(channel, fulfillment, 1);
            List<String> metricsIds = drain(channel, metrics, 1);

            requireCopies(auditIds, createdId, 1);
            requireCopies(auditIds, cancelledId, 1);
            requireCopies(fulfillmentIds, createdId, 1);
            requireCopies(metricsIds, createdId, 1);

            expectReady(channel, audit, 0);
            expectReady(channel, fulfillment, 0);
            expectReady(channel, metrics, 0);

            System.out.println("PASS: audit=2, fulfillment=1, metrics=1");
            System.out.println("Lab topology prefix: " + base);
            System.out.println(
                    "Delete only resources with this prefix after finishing.");
        }
    }

    private static void publish(
            Channel channel, String exchange, String routingKey,
            String eventId) throws Exception {

        String eventType = "order.created".equals(routingKey)
                ? "OrderCreated" : "OrderCancelled";
        String body = "{\"eventId\":\"" + eventId
                + "\",\"eventType\":\"" + eventType + "\"}";

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .build();

        channel.basicPublish(
                exchange,
                routingKey,
                true,  // mandatory: detect if no queue receives
                properties,
                body.getBytes(StandardCharsets.UTF_8));

        channel.waitForConfirmsOrDie(5000);
        System.out.println("PUBLISHED: " + routingKey
                + " id=" + eventId);
    }

    private static void expectReady(
            Channel channel, String queue, int expected)
            throws Exception {

        AMQP.Queue.DeclareOk result =
                channel.queueDeclarePassive(queue);
        int actual = result.getMessageCount();

        if (actual != expected) {
            throw new IllegalStateException(
                    queue + ": Ready=" + actual
                    + ", expected=" + expected);
        }
    }

    private static List<String> drain(
            Channel channel, String queue, int count)
            throws Exception {

        List<String> messageIds = new ArrayList<>();

        for (int i = 0; i < count; i++) {
            GetResponse delivery = channel.basicGet(queue, false);
            if (delivery == null) {
                throw new IllegalStateException(
                        "Queue missing message: " + queue);
            }

            String messageId =
                    delivery.getProps().getMessageId();
            messageIds.add(messageId);

            System.out.println("CONSUMED: " + queue
                    + " id=" + messageId
                    + " redelivered="
                    + delivery.getEnvelope().isRedeliver());

            channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
        }

        return messageIds;
    }

    private static void requireCopies(
            List<String> ids, String eventId, int expected) {

        int actual = Collections.frequency(ids, eventId);
        if (actual != expected) {
            throw new IllegalStateException(
                    "eventId=" + eventId
                    + " has " + actual
                    + " copies, expected=" + expected);
        }
    }
}
```

**Notable details:**

1. `exchangeBind(branch, primary, "order.created")` takes parameters in order **destination, source, routing key**. Reversing them reverses the routing direction.
2. `audit` has **two direct bindings** and **one indirect path** via branch. Even so, `order.created` appears **only once** in audit.
3. `queueDeclarePassive(...).getMessageCount()` reads the Ready message count at call time. The lab uses fresh queues and no consumers for predictable counts.
4. `basicGet(queue, false)` pulls deliveries without auto-ACK; `basicAck` is called on **the same channel** after reading. In real apps, ACK only after side effects commit.
5. `Collections.frequency` counts **occurrences of `messageId`**, preserving duplicate counts unlike converting to a `Set` too early.
6. `eventId`/`messageId` is set by the publisher; RabbitMQ does not generate them as deduplication keys.
7. The program only verifies queue delivery in a stable lab; it **does not prove** crash persistence, business exactly-once, or high-load performance.

**Intentional limitation:** the message body is mock JSON for learning routing, not a full `OrderCreated` contract. When integrating business flows, enforce `eventType`, schema version, validation, and idempotency per the actual event contract.

### 7.3. Expected Output

Publish/consume log ordering may vary depending on how you extend the lab, but the final two lines should read:

```text
PUBLISHED: order.created id=<created-event-id>
PUBLISHED: order.cancelled id=<cancelled-event-id>
CONSUMED: <prefix>.audit id=<created-event-id> redelivered=false
CONSUMED: <prefix>.audit id=<cancelled-event-id> redelivered=false
CONSUMED: <prefix>.fulfillment id=<created-event-id> redelivered=false
CONSUMED: <prefix>.metrics id=<created-event-id> redelivered=false
PASS: audit=2, fulfillment=1, metrics=1
Lab topology prefix: lab.routing.<run-id>
```

Seeing the same `created-event-id` across **three different queues** is the **correct** routing outcome. Inside `audit`, that ID appears **once**, despite three matching paths.

### 7.4. Why Use a Random Prefix?

Queues holding data from earlier runs raise `Ready` counts and skew tests. The program creates run-specific suffixes for isolation.

After finishing, the durable exchanges/queues created **may remain on the broker**; pick the exact printed prefix and delete **only these lab resources** via Management UI/CLI. Never run `docker compose down -v` on a shared broker, as that wipes data from other labs.

To minimize leftover resources in long-running labs, you can make the isolated topology non-durable with proper lifecycle cleanup, understanding that affects restart verification.

## 8. Independent Verification in RabbitMQ Management UI and CLI

Before running consumers or calling `basicGet` to drain messages, you can open the RabbitMQ Management UI:

- **Exchanges:** inspect the topic source, fanout branch, direct bindings, and E2E binding.
- **Queues and Streams:** check Ready, Unacked, and consumer count for audit/fulfillment/metrics.
- **Bindings:** check both **source** and **destination** of the E2E binding, not only exchange names.
- **Get messages:** inspect payloads/`messageId`s if needed; remember this is a consume action and can ACK/requeue depending on UI options.

**Read-only** commands on the lab broker:

```bash
rabbitmqctl list_exchanges -p / name type
rabbitmqctl list_bindings -p / \
  source_name source_kind destination_name destination_kind routing_key
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers
```

If the broker runs inside a container, prepend `docker exec rabbitmq-routing-lab` before `rabbitmqctl`. Backslashes `\` above are for Bash line continuation; in PowerShell, write commands on one line or use PowerShell's line continuation.

### 8.1. Inspect the Graph Instead of Counting Binding Rows

With the standard topology in Section 7, the bindings relevant to `created` reaching audit are:

- Source `primary` → destination queue `audit`, key `order.*`.
- Source `primary` → destination queue `audit`, key `order.created`.
- Source `primary` → destination exchange `branch`, key `order.created`.
- Source `branch` → destination queue `audit`, routing key ignored by fanout.
- Source `primary` → destination queue `fulfillment`, key `order.created`.
- Source `branch` → destination queue `metrics`.

**Multiple binding rows mentioning audit do not mean multiple messages will be placed in audit**. Count distinct destination queues, then verify `messageId`s.

### 8.2. Separate "Counting Ready" from "Reading Sample Messages"

A reliable measurement sequence:

```text
(1) No consumers, fresh queues
(2) Read Ready before publish: 0 / 0 / 0
(3) Publish once: order.created, id=E1
(4) Wait for publisher confirm
(5) Read Ready: audit=1, fulfillment=1, metrics=1
(6) Publish once: order.cancelled, id=E2
(7) Read Ready: audit=2, fulfillment=1, metrics=1
(8) Consume each queue, record eventId and redelivered
(9) Ack, re-read Ready/Unacked
```

If at step 5 Ready counts look wrong, **do not jump to assuming RabbitMQ violated deduplication**. Check whether another consumer is draining messages, verify vhost name, live bindings, route patterns, and publish errors. Queue depth is a snapshot, not a historical table of all publishes.

## 9. Spring AMQP: Declaring a Topology with Converging Paths

With Spring Rabbit AMQP 0.9.1, you can define the same topology via `@Bean`s. The sample below clearly separates **overlapping paths** and **three distinct destination queues**.

### 9.1. Exchange and Queue Beans

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DuplicateRoutingTopology {

    @Bean
    TopicExchange primaryExchange() {
        return new TopicExchange(
                "lab.routing.primary", true, false);
    }

    @Bean
    FanoutExchange branchExchange() {
        return new FanoutExchange(
                "lab.routing.branch", true, false);
    }

    @Bean
    Queue auditQueue() {
        return QueueBuilder.durable(
                "lab.routing.audit").build();
    }

    @Bean
    Queue fulfillmentQueue() {
        return QueueBuilder.durable(
                "lab.routing.fulfillment").build();
    }

    @Bean
    Queue metricsQueue() {
        return QueueBuilder.durable(
                "lab.routing.metrics").build();
    }

    @Bean
    Binding auditWildcard(
            @Qualifier("auditQueue") Queue queue,
            TopicExchange primaryExchange) {

        return BindingBuilder.bind(queue)
                .to(primaryExchange).with("order.*");
    }

    @Bean
    Binding auditExact(
            @Qualifier("auditQueue") Queue queue,
            TopicExchange primaryExchange) {

        return BindingBuilder.bind(queue)
                .to(primaryExchange).with("order.created");
    }

    @Bean
    Binding fulfillmentExact(
            @Qualifier("fulfillmentQueue") Queue queue,
            TopicExchange primaryExchange) {

        return BindingBuilder.bind(queue)
                .to(primaryExchange).with("order.created");
    }

    @Bean
    Binding auditFromBranch(
            @Qualifier("auditQueue") Queue queue,
            FanoutExchange branchExchange) {

        return BindingBuilder.bind(queue).to(branchExchange);
    }

    @Bean
    Binding metricsFromBranch(
            @Qualifier("metricsQueue") Queue queue,
            FanoutExchange branchExchange) {

        return BindingBuilder.bind(queue).to(branchExchange);
    }

    @Bean
    Binding primaryToBranch() {
        // In Spring: destination, destinationType,
        // source, routingKey, arguments.
        return new Binding(
                "lab.routing.branch",
                Binding.DestinationType.EXCHANGE,
                "lab.routing.primary",
                "order.created",
                null);
    }
}
```

Spring AMQP's `RabbitAdmin` can declare these beans on the broker when the application connects with proper permissions. RabbitMQ enables E2E bindings via an AMQP 0.9.1 extension; both broker and client must support it.

**Note to keep labs from overlapping with the Java exercise:** the Spring example uses **fixed names**, whereas Section 7's Java code uses a random suffix. They are **two separate tests**; do not expect Spring to bind to the suffixed names generated by Java. Before verifying Spring, run in a separate vhost or clean up **only** the Spring lab topology per allowed procedures.

### 9.2. Spring Publisher

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
public class RoutingPublisher {
    private final RabbitTemplate template;

    public RoutingPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CorrelationData sendCreated() {
        String eventId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(eventId);

        template.convertAndSend(
                "lab.routing.primary",
                "order.created",
                eventId,
                message -> {
                    message.getMessageProperties()
                            .setMessageId(eventId);
                    return message;
                },
                correlation);

        return correlation;
    }
}
```

Spring Boot configuration matching AMQP 0.9.1:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Load password via SPRING_RABBITMQ_PASSWORD
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

The sample publisher sends **one** message with one `eventId`. To genuinely confirm the broker processed the publish, the app must await/handle the correlated confirm result and handle returns if unrouted. `convertAndSend` returning does not mean consumers ACKed or business logic committed.

Starter names vary by Spring Boot version: some Boot 3.x lines use `spring-boot-starter-amqp`, while Boot 4.2 for AMQP 0.9.1 uses `spring-boot-starter-rabbitmq`. Check the documentation for your exact project version. Never swap an AMQP 0.9.1 starter for an AMQP 1.0 starter while expecting `RabbitTemplate` APIs to remain unchanged.

### 9.3. Three Consumers Receiving Three Independent Subscriptions

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RoutingObservers {

    @RabbitListener(queues = "lab.routing.audit")
    public void onAudit(String eventId) {
        System.out.println("audit: " + eventId);
    }

    @RabbitListener(queues = "lab.routing.fulfillment")
    public void onFulfillment(String eventId) {
        System.out.println("fulfillment: " + eventId);
    }

    @RabbitListener(queues = "lab.routing.metrics")
    public void onMetrics(String eventId) {
        System.out.println("metrics: " + eventId);
    }
}
```

One publish of `order.created` can produce three log lines with the **same `eventId`**, **each from a different queue**. These are three independent subscription applications/streams, not the same message enqueued three times in the audit queue.

To measure **Ready**, pause listeners before publishing; if they are running, messages may be consumed/ACKed so fast that queues always show Ready=0.

**In production:** never treat printing a log line as completing business work. Listeners need error handling, idempotency, and ACKs only after committing side effects per container semantics.

## 10. Real Duplicate Source: Same Logical Event Published Multiple Times

Suppose a publisher uses an outbox to emit `E-101` over an unstable network:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue audit
    P->>B: publish(E-101) attempt 1
    B->>Q: Route E-101, 1 copy
    B--xP: Confirm ACK lost on network
    Note over P: Unclear whether broker received it
    P->>B: publish(E-101) attempt 2 (retry)
    B->>Q: Route E-101, 1 NEW copy
    B-->>P: Confirm ACK
    Note over Q: Audit has 2 messages carrying E-101
```

These are **two publish calls**, so **two separate messages can sit in the audit queue**, even though each publish produced only one copy per queue.

**RabbitMQ does not deduplicate by default** across two publish calls sharing `messageId`, `correlationId`, or JSON contents. Preventing duplicate processing requires consumer-side idempotency and publish tracking.

### 10.1. Publisher Confirms Do Not Create Exactly-Once

Publisher confirms report whether the broker processed a publish under the corresponding confirmation mechanism, yet in failure modes the publisher might miss the confirm. To prevent losing events, publishers retry; to prevent repeated side effects, consumers must be idempotent.

A common design:

1. Write business state and an **outbox event** in the same database transaction.
2. Relay publishes the message with a stable `eventId`.
3. Track publisher confirms/returns; mark the outbox entry sent only upon appropriate confirmation.
4. If confirm outcome is uncertain, re-send with the **same `eventId`**.
5. Consumer records `eventId` as processed in the same transaction as its business side effect.

### 10.2. Two Different Producers Emitting the Same Event

If two services both emit `OrderCreated` for the same order without an ownership contract, a queue can receive two nearly identical messages. That is an **event contract and architectural bug**, unrelated to overlapping bindings. To diagnose, check `producer service`, `eventId`, `orderId`, and outbox records.

## 11. Real Duplicate Source: Consumer Redelivery After Missing ACK

A message already in a queue can be delivered again if the consumer fails to ACK before the channel/connection drops, or explicitly NACKs with requeue.

```mermaid
sequenceDiagram
    participant Q as Queue
    participant C1 as Consumer A
    participant DB as Database
    participant C2 as Consumer B

    Q->>C1: Deliver E-101, redelivered=false
    C1->>DB: Write business side effect
    DB-->>C1: Commit succeeded
    C1--xQ: ACK fails to reach broker / connection lost
    Note over Q: Broker may requeue unacked delivery
    Q->>C2: Deliver E-101, redelivered=true
    C2->>DB: Check idempotency before writing
    DB-->>C2: Event already processed
    C2-->>Q: ACK (no repeated side effect)
```

**Distinction:** in this example there were not two publishes or two simultaneous queued copies. One queued message was delivered **twice at two different times**.

Useful diagnostic signals:

| Signal | Helps distinguish? | Limitation |
|---|---|---|
| Identical `eventId` | Identifies the same logical event | Can appear across multiple queues/attempts |
| Identical `messageId` | Matches publisher-assigned ID | RabbitMQ does not enforce uniqueness |
| `redelivered=true` | Broker marks deliveries previously delivered and requeued | Does not distinguish all business errors or publish retries |
| `deliveryTag` | Identifies delivery **within one channel** | Not a system-wide message ID |
| `consumerTag` | Consumer receiving the delivery | Does not reveal whether publisher retried |
| `exchange`/`routingKey` | Helps trace topology | Does not prove which intermediate exchanges a message traversed |
| `x-death` | Useful for certain dead-letter flows | Not a full history of all publishes/requeues |

**Never use `deliveryTag` to deduplicate business events**. Tags are channel-scoped and can change when a message is redelivered.

### 11.1. When Does RabbitMQ Set `redelivered`?

The broker sets `redelivered` when a message is delivered again after having been previously delivered and requeued. It is a helpful clue, yet **does not replace idempotency**:

- A publisher retry creates a new message that can have `redelivered=false` even though `eventId` appeared in an earlier message.
- Two queues receive the same event independently, and each queue's initial delivery has `redelivered=false`.
- Never build logic that "checks duplicates only when `redelivered=true`"; the system must still handle re-published events.

### 11.2. Multiple Consumers Do Not Make a Queue Multiply Messages

One queue with three consumers distributes different messages across the three consumers. If one consumer drops mid-work, its unacked delivery can be handed over to a surviving consumer.

Thus, a log snippet:

```text
consumer-A received E-101
consumer-B received E-101
```

does not prove the exchange enqueued two copies. Inspect ACK timestamps, connection resets, `redelivered`, `eventId`, and publish attempt counts.

## 12. Handling Duplicates at the Business Layer: Per-Subscription Idempotency

A valid event may need processing by **multiple services**: inventory, notification, audit. If you use `eventId` alone for **system-wide** deduplication, notification could be marked "already processed" simply because inventory ran first.

**The deduplication unit must be scoped by consumer/subscription and logical event**, e.g.:

```text
Unique key = (consumer_name, event_id)

(inventory-reserver, E-101)      → 1 stock reservation side effect
(notification-emailer, E-101)    → 1 email sending side effect
(audit-recorder, E-101)          → 1 business log write
```

In multi-tenant or multi-step workflow systems, the key may also need `tenantId` or step name; do not add arbitrary fields without defining semantics.

### 12.1. Database Example with a Unique Constraint

Illustration of a table tracking processed events:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Processing flow:

1. Start transaction.
2. Attempt to insert `(consumer_name, event_id)` into `processed_events`.
3. If the key already exists: event was already processed per policy, skip side effects; commit/ACK delivery.
4. If insert succeeds: apply business updates **in the same transaction**.
5. Commit transaction; then ACK to the broker.
6. If the transaction fails, **do not send a success ACK**; retry per policy.

Design database transactions and lock contention handling to suit your DBMS. For side effects outside the database transaction (e.g., sending emails or calling payment APIs), add outbox patterns, idempotency keys at target APIs, or state-tracking workflows.

### 12.2. Readable Pseudo-Code Pattern

```java
void handle(OrderCreated event) {
    transactionTemplate.executeWithoutResult(tx -> {
        boolean firstTime = processedEventRepository
                .insertIfAbsent("inventory-reserver", event.eventId());

        if (firstTime) {
            inventoryRepository.reserveStock(event.orderId(),
                    event.items());
        }
    });

    // After transaction commits and side effects are durable:
    // ACK the delivery on the exact channel that received it.
}
```

`insertIfAbsent` is an illustrative business API, not a standard method of a specific repository framework. Implement it using a real unique constraint and transaction control.

**Never ACK before commit**: crashing between ACK and commit loses work. **Never mark processed and commit separately before applying side effects**: crashing after marking yet before processing causes the event to be skipped erroneously.

### 12.3. Idempotency Does Not Mean "No Retries"

When publishers/consumers operate over networks, retries are normal. Idempotency is not meant to forbid retries, but to **make retries safe**: the same event may arrive multiple times while business side effects remain controlled.

## 13. RabbitMQ Mechanisms That Can Make Logs Look Like Extra Copies

### 13.1. Dead-Letter Exchanges and Retry Queues

A message enters a source queue, then gets rejected without requeue, expires via TTL, or meets another dead-letter condition. The broker routes the message via DLX to an error queue or retry queue.

When operations replay messages from a DLQ back to the original exchange, a **new publish** occurs. That differs from overlapping bindings during the initial publish.

```mermaid
flowchart LR
    P["Publisher"] --> E{"orders.events"}
    E --> WORK[("orders.work")]
    WORK --> C["Consumer"]
    C -->|"reject/retry policy"| DLX{"orders.dlx"}
    DLX --> ERR[("orders.dlq")]
    ERR -->|"Intentional replay"| E
```

Replaying before checking whether an event was already processed can trigger duplicate business side effects. Certain quorum queue at-least-once dead-lettering configurations can also produce duplicates at the destination in failure modes, because the broker retries forwarding until delivery to the target is confirmed.

### 13.2. Alternate Exchanges

An Alternate Exchange (AE) is used when a primary exchange **cannot route a message to any queue**. If primary already routed the message to the audit queue via one binding, primary's AE is not a mechanism for "sending an extra backup copy".

If a message reaches a parking queue via AE, that is its **final matching destination queue**, not evidence of two copies inside the audit queue.

### 13.3. A Consumer Publishing a New Message

A consumer can receive `OrderCreated` and then emit `InventoryReserved`. If both events carry the same `orderId`, logs sharing an order ID do not mean RabbitMQ duplicated `OrderCreated`. Track **event type** and individual `eventId`s.

### 13.4. Spring Retry Interceptor

Spring AMQP can retry a listener in-process before the container decides whether to ACK/NACK. A single delivery can cause the **business handler method to execute multiple times**. That is **framework-level retry**, not RabbitMQ enqueuing extra messages per binding.

Measure retry attempts, error handling, and transactions instead of counting only queue Ready depth.

## 14. Distinguishing Routing Duplicates from Publish and Delivery Duplicates

| Observation | Likely explanation | Worthwhile verification |
|---|---|---|
| One publish, two bindings to same queue, Ready grows by 1 | **Expected** routing behavior | Binding graph, queue Ready, `messageId` |
| One publish, three queues Ready each grow by 1 | Three subscriptions each received one copy | Check all three destination queues and `eventId` |
| Same queue holds 2 messages with same `eventId`, both `redelivered=false` | Two publish attempts or replay/publisher duplicate | Outbox, publisher logs, sequence/confirms |
| One queued message seen by consumer A then B, B sees `redelivered=true` | Redelivery after lost ACK, requeue, or connection drop | Consumer logs, delivery tags, connection events |
| `basic.return` due to mandatory | No queue received after routing | Inspect exchange/bindings/AE and returns |
| Publisher confirms ACK yet destination queue Ready doesn't grow | Consumer ACKing fast, routed elsewhere, or dropped by TTL/overflow | Before/after snapshots, routing graph, consumer/DLQ metrics |
| Fanout event processed by two consumers on two distinct queues | Pub/sub **working as designed** | Queue name + consumer name + `eventId` |
| Listener code runs again with no new publish | Spring retry interceptor or redelivery | Retry logs, application context, redelivery flag |
| Intermediate E2E ingress metric doesn't increment | E2E is a routing extension, not republishing | Queue metrics, source exchange, bindings |

**Diagnostic priority:** find the count of **publish attempts**, the set of **destination queues**, the **delivery attempts**, and the count of **side effects**. Never combine a single "messages received" count across all consumers to claim the broker duplicated messages.

## 15. Edge Cases to Watch Carefully When Counting

### 15.1. Multi-Segment Routing Keys

With a topic source:

| Routing key | `order.*` | `order.#` | `order.created` |
|---|---|---|---|
| `order.created` | Match | Match | Match |
| `order.cancelled` | Match | Match | No |
| `order.created.v2` | No | Match | No |
| `order` | No | Match | No |
| `customer.created` | No | No | No |

If all three bindings point to **the same queue**, a single publish of `order.created` still produces **one queued copy** there.

### 15.2. Fanout Ignores Routing Keys

If `branch` is fanout, binding keys on `branch → queue` do not filter by routing key. In the example, **the E2E binding from topic `primary` to `branch`** is where `order.created` is filtered.

Changing `primary` to fanout while expecting filtering will change routing outcomes. Always verify the **type of every exchange along the path**, not just keys written on bindings.

### 15.3. Multiple Queues with the Same Name in Different Vhosts?

RabbitMQ isolates namespaces by **vhost**. Queue `orders.work` in `/app-a` is a different resource from `orders.work` in `/app-b`. A publisher connection belongs to one specific vhost and does not route across vhosts by default. Always record the vhost when reconciling topology.

### 15.4. Message TTL, Queue Max-Length, and Overflow

If a queue has TTL/length limits, a message can be dropped or dead-lettered before you read Ready. To verify routing deduplication, start with **fresh lab queues without TTL/overflow**, then introduce policies in advanced tests.

### 15.5. Message Ordering Across Queues

A single publish routed into multiple queues does not mean consumers on those queues will **process simultaneously** or at the same pace. When multiple publisher channels send concurrently, arrival order can interleave; redeliveries can also affect observed order.

Never treat "audit log arrived before fulfillment" as evidence that the event was emitted multiple times.

### 15.6. Identical Body Content Is Insufficient for Counting Events

Two orders can produce JSON messages matching on several fields, or a buggy producer might resend an old payload. Use stable `eventId`, `messageId`/`correlationId`, and publish traces to distinguish them; **never deduplicate by body hash** unless business semantics explicitly allow it.

## 16. Step-by-Step Comprehensive Lab

**Context:** an `order.created` event goes through a topic exchange, the audit queue has multiple bindings, plus an E2E branch also pointing back to audit. The team needs to verify true copy counts, causes of duplicate processing, and how to keep a single side effect per subscription.

### Task A — Predict Before Running

Based on Section 5's diagram, fill in the table:

| Publish attempt | Routing key | Queue audit | Queue fulfillment | Queue metrics |
|---|---|---|---|---|
| P1 | `order.created` | ? | ? | ? |
| P2 | `order.cancelled` | ? | ? | ? |
| P3 | `order.created.v2` | ? | ? | ? |

**Answers:** P1 = 1/1/1, P2 = 1/0/0, P3 = 0/0/0 assuming no other bindings. Because P3 routes to no queue, a publisher with `mandatory=true` can receive `basic.return`.

### Task B — Run Verification Without Consumers

1. Run the Java lab in Section 7.
2. Record the prefix and each publish's `messageId`.
3. Inspect Ready counts across all three queues before draining (temporarily pause `drain` if you want to view in the UI).
4. Run the consume step and print `messageId` for each queue.
5. Total the queued copies from the two publishes.

**Expectation:** total is **4 queued copies**: audit=2, fulfillment=1, metrics=1, despite more than four binding lines. This is the sum across two **separate publish attempts**.

### Task C — Test Multiple Bindings on the Same Queue

1. Use a fresh audit queue, add binding `order.#` alongside `order.*` and `order.created`.
2. Publish `order.created` **once** with a new `messageId`.
3. Check Ready and `messageId`.
4. Explain why matching binding count grew yet Ready increased by only 1.

### Task D — Test Multiple Publisher Attempts

1. Use a fresh queue and a single-channel publisher.
2. Publish **twice** with the same body and **same `eventId`**, calling `basicPublish` twice.
3. Inspect Ready/IDs in the audit queue.
4. Confirm there is no default `messageId` deduplication.
5. Add idempotent handling in the consumer and verify the business side effect happens once per `(subscription, eventId)` key.

**Passing criterion:** two publishes can create two messages in one queue; the consumer application must recognize the same logical event to avoid repeating side effects.

### Task E — Test Redelivery Instead of Republishing

1. Create a dedicated queue with one message and a manual-acknowledgement consumer.
2. Consumer A receives the message, logs `messageId` and `redelivered`, and **does not ACK**.
3. Disconnect connection A in the lab so the broker requeues the delivery.
4. Consumer B receives the message again and logs the `redelivered` flag.
5. Compare with the two publishes in Task D.

**Passing criterion:** redelivery occurs even when published **only once**; do not misattribute this symptom to multiple bindings.

### Task F — Verify Publisher Confirm and Mandatory Return

1. Publish a routing key with a destination queue and await confirm.
2. Publish a routing key matching no binding with `mandatory=true` and a return callback registered.
3. Compare confirm ACK and `basic.return`.
4. Explain why confirm ACK does not prove the message entered the expected queue, and why `basic.return` does not indicate consumer processing.

### Task G — Clean Up Lab Topology

Once you have captured the binding graph and verified message IDs, delete **only the queues/exchanges carrying this run's lab prefix**. Never purge the whole vhost or delete Docker volumes on a shared learning environment. Re-list bindings/queues after cleanup.

## 17. Self-Check Questions

1. A topic queue has three bindings all matching `order.created`. How many copies does one publish place into that queue?
2. An event is routed to four distinct queues. What is the maximum total queued copies assuming all accept the message?
3. Does an E2E binding issue a new `basicPublish` call from the application?
4. If a diamond topology converges into the same queue, does RabbitMQ multiply copies by the number of paths?
5. Do two consumers reading the same queue each receive an independent copy of every message?
6. Why can `redelivered=true` occur when the publisher sent only once?
7. If a publisher retries after losing a confirm, does RabbitMQ deduplicate by `messageId` by default?
8. Why use `Collections.frequency` or ID counting instead of converting all `messageId`s to a `Set` immediately when verifying copy counts?
9. Why track `publish attempts`, `queue copies`, `delivery attempts`, and `business side effects` as four distinct metrics?
10. Why should idempotency be scoped to `(consumer_name, eventId)` in a multi-subscription system?
11. When the same `eventId` appears in three queues, is that a bug or intentional? What should you check?
12. If RabbitMQ Management UI shows Ready=0, can you conclude the message never entered that queue? Why or why not?
13. When a queue has TTL or `drop-head`, how can copy verification via queue depth mislead you?
14. Why is log ordering across consumers not direct evidence of routing path counts?

## 18. Operations and Testing Checklist

- [ ] Distinguished one publish attempt from one logical event.
- [ ] Captured **actual** exchange/queue/binding diagram, including E2E and vhost.
- [ ] Counted **distinct** destination queues instead of counting matching bindings.
- [ ] Verified **one queued copy/queue/publish** under stable lab conditions.
- [ ] When counting Ready, stopped consumers and used fresh queues.
- [ ] Messages carry producer-managed `eventId`/`messageId`, without assuming RabbitMQ auto-generates dedup keys.
- [ ] Publisher enables confirms and monitors returns when route assurance is needed.
- [ ] Consumer manually ACKs on the exact receiving channel and only after business commit.
- [ ] Network errors handled with retries and idempotency deduplication.
- [ ] Distinguished new messages from republishing vs. redeliveries of old messages.
- [ ] When using fanout or multiple queues, each subscription has its own idempotency scope.
- [ ] Queue TTL, max-length, DLX, and retry policies do not distort verification methods.
- [ ] Logs/metrics safely capture queue name, consumer identity, `eventId`, publish attempt, and redelivery flag.
- [ ] Avoided logging sensitive payloads or using data-dependent IDs as high-cardinality metric labels.
- [ ] When observing E2E, checked queue metrics instead of relying only on destination exchange ingress metrics.
- [ ] Prepared safe replay procedures and load limits if DLQs accumulate.
- [ ] Cleaned up only lab resources without touching shared queues/volumes.

## 19. Summary and Official Documentation

**Four key conclusions:**

1. **One publish → at most one queued copy per distinct destination queue**, regardless of how many bindings match or how many E2E paths converge on that queue. RabbitMQ deduplicates **during the routing pass of that single publish**.
2. **One publish → can produce multiple queued copies across multiple destination queues**. That is how events are delivered to independent subscriptions, not a message-duplication bug.
3. **One logical event → can be re-published or redelivered** after network errors, lost confirms, lost ACKs, retry/DLQ, and replays. Routing rules do not guarantee business exactly-once.
4. **Verification requires numbers:** record destination queues, binding graph, `messageId`/`eventId`, Ready/Unacked, publish confirms, delivery `redelivered` flags, and database side effects. Per-subscription idempotency is the final guard against duplicate processing.

Official RabbitMQ and Spring AMQP documentation:

1. [RabbitMQ — Exchange-to-Exchange Bindings](https://www.rabbitmq.com/docs/e2e): multiple routing paths, cycle elimination, and each queue receiving one copy per publish.
2. [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct/topic/fanout, bindings, default exchange, and E2E.
3. [RabbitMQ — AMQP 0.9.1 Compatibility and Conformance](https://www.rabbitmq.com/docs/specification): not delivering the same message multiple times to a queue simply for multiple matching bindings.
4. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): publisher retries, ambiguous confirms, redelivery, and idempotency.
5. [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): competing consumers, delivery metadata, and the `redelivered` flag.
6. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACK, publisher confirms, and redelivery scenarios.
7. [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): Ready/Unacked, FIFO, ordering, and queue limits.
8. [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_bindings`, `list_queues`, and inspecting topology.
9. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): publisher, consumer, E2E bindings, and channel lifecycle.
10. [Spring AMQP — Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): declaring exchanges/queues/bindings via beans.
11. [Spring AMQP — Listener/Template Reference](https://docs.spring.io/spring-amqp/reference/): consumers, `RabbitTemplate`, and publisher confirms.

Understanding how to **distinguish overlapping routing paths from genuinely duplicate publishes/deliveries** lets you design accurate RabbitMQ topologies, interpret system behavior correctly, and build safe consumers capable of handling retries, dead-lettering, and millions of asynchronous events.
