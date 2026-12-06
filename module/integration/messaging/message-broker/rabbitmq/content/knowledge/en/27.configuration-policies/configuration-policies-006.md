# Configuring TTL, DLX, and Queue Limits Using Policies

## Learning Objectives

In asynchronous messaging systems with RabbitMQ, producers send events through an **exchange**, the broker routes them via **bindings/routing keys** into a **queue**, and consumers process and ACK/NACK them. However, when consumers stop or traffic spikes, queues can accumulate millions of messages; when messages become stale or fail processing, you must decide whether to discard, dead-letter, retain for investigation, or replay them.

The **Configuration and Policies** chapter introduces managing queue behavior via **RabbitMQ policies** instead of hard-coding every parameter into Java/Spring AMQP code. This lesson focuses on three parameter groups:

1. **TTL**: `message-ttl` (how long messages remain in a queue) and `expires` (idle time before an unused queue is deleted).
2. **DLX (Dead Letter Exchange)**: `dead-letter-exchange` and `dead-letter-routing-key`, where expired or rejected messages are routed.
3. **Queue limits**: `max-length`, `max-length-bytes`, and `overflow` to bound backlogs and control behavior when a queue is full.

After completing this lesson, you can:

- Use `rabbitmqctl set_policy` and the Management UI/API to declare, inspect, and update policies by vhost/regex.
- Accurately explain message expiration timing, dead-letter behavior, and the difference between message count limits and total body byte limits.
- Understand the differences among **regular policies**, **client `x-arguments`**, and **operator policies**, as well as precedence/priority.
- Define Spring Boot topology using `Queue`/`DirectExchange`/`Binding` without hard-coding TTL/DLX/length; test policies on a lab RabbitMQ instance.
- Plan safe policy rollouts and rollbacks, avoiding accidental backlog deletion, dropped events, or DLQ loops.

> **Scope:** RabbitMQ AMQP 0-9-1, classic/quorum queues, and Java/Spring AMQP. Policy keys follow RabbitMQ 4.x documentation; support varies by **queue type**. RabbitMQ Streams have their own retention mechanisms, distinct from classic/quorum queue TTL. For Spring Boot 3.x and 4.0–4.1 use `spring-boot-starter-amqp`; from Spring Boot 4.2 onward use `spring-boot-starter-rabbitmq` for AMQP 0-9-1.

## 1. What Is a Policy and What Problem Does It Solve?

A RabbitMQ **policy** is a JSON configuration applied to a set of queues/exchanges matching a **resource name regex within a virtual host**. Policies can be updated while the broker is running and apply to existing or future queues depending on the key and queue type.

```mermaid
flowchart LR
    P["Order publisher"] -->|"order.created"| E{{"orders.events<br/>direct exchange"}}
    E --> Q[("lab.orders.work.q")]
    Q --> C["Billing consumer"]
    POL["Regular policy<br/>message-ttl<br/>dead-letter-exchange<br/>max-length<br/>overflow"] -.-> Q
    Q -->|"expired / reject / overflow"| D{{"lab.orders.dlx"}}
    D -->|"orders.failed"| DLQ[("lab.orders.dead.q")]
    OPS["Operator policy<br/>resource guardrails"] -.-> Q
```

For example, a Spring Boot app declaring `lab.orders.work.q` does not need a redeployment just to raise `message-ttl` from 60 seconds to 90 seconds if that parameter is **controlled exclusively by a policy**. Updating the policy triggers RabbitMQ to reapply the configuration to queues matching the regex.

### Why Not Put Everything in Code via `x-arguments`?

```java
// Coupling operational configuration tightly into code:
Queue queue = QueueBuilder.durable("lab.orders.work.q")
        .ttl(60_000)
        .deadLetterExchange("lab.orders.dlx")
        .deadLetterRoutingKey("orders.failed")
        .maxLength(1_000)
        .build();
```

The snippet above shows creating a queue with `x-message-ttl`, `x-dead-letter-exchange`, and `x-max-length`. That works in small apps, but becomes inconvenient when policies must change without redeploying or when altering existing queues. If a queue already exists with incompatible declaration parameters, redeclaring can be rejected with `PRECONDITION_FAILED`.

**Preferred approach in this lesson:** application code manages **queue/exchange/binding names**, while TTL, DLX, backlog limits, and overflow live in managed policies. Parameters fixed at declaration time, such as **queue type** (`x-queue-type`) or classic queue priority levels (`x-max-priority`), must still be decided when creating the queue; never use a policy to switch a queue type from classic to quorum.

## 2. Structure and Scope of a Policy

A policy has five core attributes:

| Component | Meaning | Example |
| --- | --- | --- |
| `name` | Policy name within the vhost | `lab-orders-guard` |
| `pattern` | Regex matching queue/exchange names | `^lab\.orders\.work\.q$` |
| `definition` | JSON of policy parameters | `{"message-ttl":60000}` |
| `priority` | Precedence when multiple regular policies match | `10` |
| `apply-to` | Target resource type: queues, exchanges, classic/quorum/streams... | `queues` |

**Note:** policies belong to **one vhost**. Two same-named queues in different vhosts do not share a policy by default. In examples, commands run on the default `/` vhost; other environments must add `-p <vhost>`, such as `-p /orders-lab`, to admin commands.

### Writing Intentional Regexes

| Pattern | Matches | Risk |
| --- | --- | --- |
| `.*` | Nearly all queue names within `apply-to` scope | May apply TTL/DLX to unrelated queues |
| `^lab\.orders\.` | Queues starting with `lab.orders.` | May also catch the domain's DLQs/retry queues |
| `^lab\.orders\.work\.q$` | Only `lab.orders.work.q` | Suitable for targeting one specific queue |
| `^lab\.orders\.(created\|cancelled)\.q$` | Two specific domain queues | Suitable for multiple queues with an agreed contract |

An unescaped `.` in regex is a wildcard matching **any single character**, so `^lab.orders` can match more than intended. Use `\.` to match a literal dot.

### How Many Regular Policies Apply to One Queue?

RabbitMQ selects **at most one regular policy** per queue/exchange when multiple policies match. The policy with the **higher priority** wins; if priorities tie, selection can be non-deterministic. RabbitMQ **does not automatically combine** a TTL policy and a DLX policy just because both match the queue.

Therefore, to get **TTL + DLX + max-length + overflow** together on one queue, the simplest approach is to **put all four parameter groups into one policy**. Operator policies are a separate configuration tier processed under operator merging rules, not a second regular policy to tack on arbitrarily.

## 3. TTL: Message TTL vs. Queue Expiration

### 3.1. Message TTL — `message-ttl`

`message-ttl` limits how long a message is kept **in a queue**, in **milliseconds**. Example:

```json
{
  "message-ttl": 60000
}
```

This is **60 seconds**, not 60 seconds after a consumer receives the message. If a publish is routed to two queues, each queue can have a different TTL, and the message can expire in queue A while remaining in queue B.

- The value is a **non-negative integer** in milliseconds; `0` means the message expires almost immediately upon reaching the queue unless delivered to a consumer right away.
- TTL applies to **queued messages**. A consumer already processing a delivered message does not have its ACK "revoked" by RabbitMQ merely because the queue TTL elapsed.
- RabbitMQ guarantees expired messages are not delivered as valid messages after expiry; however, **resource cleanup and dead-lettering** may not happen at the exact millisecond, especially when an expired message sits behind others.
- Requeue/redelivery **does not reset** the message's TTL as if it were newly published.
- Updating a TTL policy on a queue with an existing backlog can cause older messages to **expire immediately under the new value**, causing a sudden drop in queue depth.

With per-message TTL (`expiration` set by the publisher), if a per-queue TTL also exists, the shorter effective deadline applies. Per-message `expiration` is a **string representation of milliseconds** in AMQP 0-9-1 properties; it is not the policy key `message-ttl`.

### 3.2. Queue TTL — `expires`

`expires` determines how long a **queue can remain unused** before RabbitMQ deletes the **entire queue**:

```json
{
  "expires": 1800000
}
```

`1800000` is **30 minutes**. A queue is considered unused when it has no consumers, has not been recently redeclared, and has had no `basic.get` within that period. The queue may be deleted once the period elapses, without a strict millisecond deletion guarantee.

**Critical warning:** when an **entire queue expires**, remaining messages inside it **are not dead-lettered** by the queue-deletion event. Queue TTL is therefore never a way to "move remaining backlog to the DLQ"!

Queue expiration suits **temporary queues**, such as RPC reply queues whose requester disappeared. Never casually apply `expires` to durable business queues that apps expect to persist across maintenance or long downtime, or the queue and its entire backlog may be deleted.

| Property | `message-ttl` | `expires` |
| --- | --- | --- |
| What expires | Individual messages in the queue | **The queue itself** |
| Unit | Milliseconds | Milliseconds |
| Value `0` | Expires immediately if not delivered at once | **Invalid**: must be greater than 0 |
| Triggers dead-lettering? | Possibly, if the queue has a DLX and valid routing | **No**, when the whole queue is deleted |
| Use case | Expiring orders, retry delays, time-bounded real-time data | Temporary reply queues or short-lived queues |

### 3.3. Setting Message TTL via Policy

Standalone example applying to one chosen queue:

```bash
rabbitmqctl set_policy lab-orders-ttl \
  '^lab\.orders\.work\.q$' \
  '{"message-ttl":60000}' \
  --apply-to queues --priority 10
```

This is an isolated syntax example. **When you also need DLX and queue limits on the same queue**, use the **combined policy** in section 6 instead of creating three overlapping regular policies with different priorities.

### 3.4. TTL and Dead-Letter Timing

```mermaid
flowchart TD
    P["Publish OrderCreated"] --> Q[("Queue<br/>message-ttl=60s")]
    Q --> C{"Consumer receives<br/>before TTL expires?"}
    C -->|"Yes"| W["Process + ACK/NACK"]
    C -->|"No"| X["Expired"]
    X --> D{"Has valid DLX and<br/>binding?"}
    D -->|"Yes"| DLQ[("Dead-letter queue")]
    D -->|"No"| DROP["Message is not retained"]
```

TTL **does not** replace retry/backoff or processing guarantees. Messages can expire if producers publish while consumers are offline; if business logic requires processing every order, a short TTL just to keep queue depth low will lose important events.

## 4. DLX: Routing Dead Messages Elsewhere

A **Dead Letter Exchange** is an ordinary exchange used by the broker to **republish** messages from a source queue when one of these events occurs:

1. A consumer calls `basicReject(tag, false)` or `basicNack(tag, false, false)`.
2. A message in the queue **expires due to TTL**.
3. The queue exceeds **max-length/max-length-bytes** and the broker evicts a message per the overflow policy.
4. A **quorum queue** exceeds `delivery-limit` (when configured/supported).

Conversely, a **successful consumer ACK** does not dead-letter, `basicNack(tag, false, true)` requests a **requeue** rather than sending to the DLX, and a **queue deleted due to `expires`** does not dead-letter its backlog. <https://www.rabbitmq.com/docs/dlx>

### 4.1. Two Important DLX Keys

```json
{
  "dead-letter-exchange": "lab.orders.dlx",
  "dead-letter-routing-key": "orders.failed"
}
```

- `dead-letter-exchange` is the **name of an exchange in the same vhost** used when dead-lettering.
- `dead-letter-routing-key` is the **new routing key** used by the broker when republishing. If omitted, messages keep their original routing keys per RabbitMQ rules.
- DLX **does not automatically create** the target queue. The exchange, queue, and binding must exist for messages to land somewhere.

Direct DLX example:

```text
Publisher --order.created--> lab.orders.events
                                   |
                                   v
                            lab.orders.work.q
                               |  |  |
                     TTL expired |  | basic.nack(requeue=false)
                            overflow |
                               |  |  |
                               v  v  v
                              lab.orders.dlx
                                 |
                       orders.failed binding
                                 |
                                 v
                            lab.orders.dead.q
```

### 4.2. What Happens If the DLX Is Missing or Misrouted?

If a queue specifies `dead-letter-exchange` but that target exchange does not exist when dead-lettering happens, the message can be lost. If the DLX exists but **no binding matches `orders.failed`**, the message can also be dropped. An initial publisher ACK **does not guarantee** that this internal republish succeeds.

Therefore, verify the **entire path**:

- Does the DLX exist with the correct exchange type?
- Has the DLQ been created and bound with the right routing key?
- Does the broker have permission and capacity to route to the destination?
- Does the DLQ itself have another TTL/max-length that could drop messages before investigation?

**Permissions at queue declaration:** RabbitMQ verifies `configure` on the queue, `read` on the queue, and `write` on the DLX for the user declaring a queue with DLX, per RabbitMQ's authorization model. Platform teams should grant intentional permissions rather than opening vhost-wide wildcard regexes just to bypass deployment errors.

### 4.3. Do Not Assume DLX Alone Guarantees "Zero Data Loss"

Dead-lettering is an internal publish. Under default settings, the broker may forward messages **without waiting for internal publisher confirms**, so destination failures can lose messages. Quorum queues support **at-least-once dead-lettering** when enabled and properly configured; evaluate limits, throughput, destination availability, resources, and operator policies before enabling. <https://www.rabbitmq.com/docs/dlx>

For financial/order data that cannot be lost, a DLQ is only part of the architecture; you still need producer outbox, publisher confirms, consumer idempotency, backlog monitoring, and replay/reconciliation procedures.

### 4.4. Avoiding Dead-Letter Loops

If queue A's DLX routes back to A itself or forms an uncontrolled A → B → A cycle, messages can loop or be dropped by RabbitMQ during cycles without explicit rejection. Always diagram the flow before combining TTL + DLX for retries:

```text
Consumer NACK requeue=false
    -> retry.exchange
    -> retry.queue (message-ttl=10s)
    -> original.exchange
    -> work.queue
```

If you design retries this way, enforce **bounded retry attempts**, backoff, idempotency, a final DLQ, and stable routing. Newer RabbitMQ quorum queues provide native delayed retry capabilities; avoid building an infinite dead-letter loop just to "wait 10 seconds and retry."

### 4.5. Tracing Causes via `x-death`

RabbitMQ appends an `x-death` header to AMQP 0-9-1 messages upon dead-lettering, recording source queue, reason (`expired`, `rejected`, `maxlen`, `delivery_limit` depending on case), and count. Inspect this header in Java/Spring AMQP:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = "lab.orders.dead.q")
public void inspectDeadLetter(Message message) {
    Object xDeath = message.getMessageProperties()
            .getHeaders().get("x-death");
    System.out.println("dead-letter history = " + xDeath);
}
```

This snippet illustrates observing metadata. In production, avoid logging full message bodies or sensitive headers; `x-death` also does not replace an application-controlled **business retry counter** for every workflow.

## 5. Queue Limits: `max-length`, `max-length-bytes`, and `overflow`

When consumers are down or slower than the publish rate, queues accumulate backlogs. RabbitMQ lets you set:

| Policy Key | Type | Example | Meaning |
| --- | --- | --- | --- |
| `max-length` | Non-negative integer | `1000` | Maximum message count per queue counting rules |
| `max-length-bytes` | Non-negative integer | `10485760` | Maximum total **body** bytes of messages counted toward length |
| `overflow` | String | `drop-head` | When exceeded, evicts oldest messages from the head of the queue |
| `overflow` | String | `reject-publish` | Rejects new messages when full, potentially sending publisher confirm NACK |
| `overflow` | String | `reject-publish-dlx` | Rejects new publishes **and** dead-letters rejected messages per queue support |

If both `max-length` and `max-length-bytes` are set, **whichever limit is hit first takes effect**. `max-length-bytes` measures **body bytes** only, excluding full metadata, index, replication, or other disk overhead.

**Common misconception:** classic queue length limits primarily count **ready** messages, not **unacked** messages currently held by consumers. For quorum queues, delayed/retry messages and messages pending at-least-once dead-lettering can also count; check documentation for your queue type. Never treat `max-length` as a ceiling on total broker RAM or disk usage.

### 5.1. Default Overflow: `drop-head`

```json
{
  "max-length": 1000,
  "overflow": "drop-head"
}
```

When full, the broker favors keeping **newer messages** and discards the **oldest** messages at the head of the queue. With a valid DLX, evicted messages can be dead-lettered; otherwise the old backlog is lost.

**Never use `drop-head` for workflows requiring complete business processing** just to "stop the queue from growing." Dropping old orders while a Billing consumer is offline causes silent business data loss.

### 5.2. Overflow `reject-publish`

```json
{
  "max-length": 1000,
  "overflow": "reject-publish"
}
```

When full, the broker rejects new publishes to that queue. With **publisher confirms** enabled, the broker can send `basic.nack` to the publisher. Producers must treat NACK as a failed publish, **keep the event in an outbox**, and retry with backoff/alerting—never discard a message just because `convertAndSend` returned normally.

If one message routes to **multiple queues** and **one queue rejects**, the broker can NACK the publisher even though the other queues **accepted the message**. Thus, retrying with the same event ID can create duplicates on the queues that already accepted it; consumers need idempotency. <https://www.rabbitmq.com/docs/maxlength>

### 5.3. Overflow `reject-publish-dlx`

`reject-publish-dlx` adds dead-lettering for newly rejected messages. This does not automatically guarantee the DLQ receives them: DLX/binding/target queue must exist, and dead-lettering reliability still depends on queue type and config. If the DLQ is also full or policies conflict, messages can still be lost.

**Do not treat `reject-publish-dlx` as a universal zero-loss solution.** For critical backlogs, test this behavior on your exact broker version and queue type, monitoring both producer NACKs and DLQ contents.

### 5.4. Queue Limits Are Not Prefetch or Cluster-Wide Limits

| Mechanism | What It Controls | What It Does Not Control |
| --- | --- | --- |
| `max-length` | Backlog messages counted toward queue length | Total **unacked** deliveries |
| `max-length-bytes` | Total body bytes in counted backlog | Actual cluster RAM/disk usage |
| `prefetch` | In-flight consumer deliveries per QoS | Total queue depth when consumers die |
| Broker disk/memory alarms | Back-pressure when broker resources cross thresholds | Application-level retry/idempotency logic |
| Publisher confirms | Tells producer broker ACK/NACKed the publish | Whether consumer finished business work |

Accordingly, choose queue length limits based on **message rate**, average size, consumer SLA, maintenance windows, replica count, and provisioned disk—never blindly pick `1000`.

## 6. End-to-End Example: One Policy for TTL + DLX + Queue Limit

Lab scenario:

```text
Default vhost:          /
Source exchange:        lab.orders.events        (direct)
Source queue:           lab.orders.work.q        (durable)
Source binding key:     order.created

Dead-letter exchange:   lab.orders.dlx           (direct)
Dead-letter queue:      lab.orders.dead.q        (durable)
Dead-letter binding:    orders.failed

Source queue policy:
    message-ttl          60000 ms (60 seconds)
    dead-letter-exchange lab.orders.dlx
    dead-letter-routing-key orders.failed
    max-length           1000 messages
    max-length-bytes     10485760 bytes (~10 MiB body)
    overflow             reject-publish
```

### 6.1. Creating the Combined Policy via `rabbitmqctl`

The following commands use **Bash/Linux inside a RabbitMQ node/container with CLI and admin rights**, on default vhost `/`:

```bash
rabbitmqctl set_policy lab-orders-guard \
  '^lab\.orders\.work\.q$' \
  '{"message-ttl":60000,"dead-letter-exchange":"lab.orders.dlx","dead-letter-routing-key":"orders.failed","max-length":1000,"max-length-bytes":10485760,"overflow":"reject-publish"}' \
  --apply-to queues \
  --priority 10

rabbitmqctl list_policies
```

A policy can exist **before the queue is created**. Once `lab.orders.work.q` appears, the broker applies the policy if regex and vhost match. However, the target DLX/queue/binding must still be provisioned before dead-lettering occurs.

**Quoting warning:** Bash wraps JSON strings in single quotes. In PowerShell/CMD, escaping rules differ. For example, running `rabbitmqctl.bat` via PowerShell requires escaping JSON according to RabbitMQ docs, such as:

```powershell
rabbitmqctl.bat set_policy lab-orders-guard "^lab\.orders\.work\.q$" "{""message-ttl"":60000,""dead-letter-exchange"":""lab.orders.dlx"",""dead-letter-routing-key"":""orders.failed"",""max-length"":1000,""max-length-bytes"":10485760,""overflow"":""reject-publish""}" --apply-to queues --priority 10
```

In Docker lab environments, the simplest and least error-prone option is running `rabbitmqctl` **inside the Linux container** via Bash/sh; on Windows, verify the stored policy with `list_policies` afterward.

### 6.2. Declaring Topology in Spring AMQP Without Hard-Coding TTL/DLX/Limits

For Spring Boot 3.x/4.0–4.1:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

For Spring Boot 4.2+:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Do not explicitly specify the starter version when the project uses the matching Spring Boot BOM.

```java
package com.example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderMessagingTopology {
    public static final String EVENTS_EXCHANGE = "lab.orders.events";
    public static final String WORK_QUEUE = "lab.orders.work.q";
    public static final String EVENTS_KEY = "order.created";

    public static final String DLX = "lab.orders.dlx";
    public static final String DEAD_QUEUE = "lab.orders.dead.q";
    public static final String DEAD_KEY = "orders.failed";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EVENTS_EXCHANGE, true, false);
    }

    @Bean
    DirectExchange ordersDeadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    // DO NOT declare x-message-ttl, x-dead-letter-exchange,
    // x-max-length, or x-overflow in queue arguments.
    @Bean
    Queue ordersWorkQueue() {
        return QueueBuilder.durable(WORK_QUEUE).build();
    }

    @Bean
    Queue ordersDeadQueue() {
        return QueueBuilder.durable(DEAD_QUEUE).build();
    }

    @Bean
    Binding ordersBinding(
            Queue ordersWorkQueue, DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersWorkQueue)
                .to(ordersExchange).with(EVENTS_KEY);
    }

    @Bean
    Binding deadLetterBinding(
            Queue ordersDeadQueue,
            DirectExchange ordersDeadLetterExchange) {
        return BindingBuilder.bind(ordersDeadQueue)
                .to(ordersDeadLetterExchange).with(DEAD_KEY);
    }
}
```

**Why apply the policy only to the source queue?** Regex `^lab\.orders\.work\.q$` does not match `lab.orders.dead.q`, so the **DLQ does not accidentally inherit a 60-second message TTL or `reject-publish` overflow**. If you want limits on the DLQ, design a separate policy with appropriate retention and data-loss safeguards instead of copying the source TTL to an investigation queue.

When Spring `RabbitAdmin` is auto-configured and the app has permissions, the exchange/queue/binding beans are declared automatically. In production, topology provisioning can be delegated to platform/IaC so runtime permissions stay tighter; policies remain managed by broker administrators.

### 6.3. Publishing a Test Event

```java
package com.example.messaging;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String eventId, String json) {
        rabbitTemplate.convertAndSend(
                OrderMessagingTopology.EVENTS_EXCHANGE,
                OrderMessagingTopology.EVENTS_KEY,
                json,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return message;
                });
    }
}
```

This is an API example, not a complete reliability guarantee: enable **correlated publisher confirms** and **mandatory/returns** if business logic needs broker acceptance/routing feedback. Under `overflow=reject-publish`, publishers can receive **confirm NACKs**; `convertAndSend(...)` returning normally does **not** mean the queue accepted the message.

### 6.4. Spring Boot `application.yml`

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: /
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

These Spring Boot properties configure **client connectivity and confirmation behavior**. There is no `spring.rabbitmq.message-ttl` property that automatically replaces RabbitMQ broker policies; TTL/DLX/length are configured via the **RabbitMQ management plane** (`rabbitmqctl`, HTTP API, Management UI, or IaC).

In production, never use `guest` over non-loopback networks and never store real credentials in source.

## 7. Verifying Whether the Policy Truly Applied

`rabbitmqctl set_policy` succeeding only confirms the broker saved the policy. Verify the **specific queue** is using the effective definition:

```bash
# User-defined regular policies in the default vhost.
rabbitmqctl list_policies

# Operator policies (if any).
rabbitmqctl list_operator_policies

# Queue names, matched policies, and effective definitions.
rabbitmqctl list_queues \
  name durable arguments policy operator_policy effective_policy_definition

# Measure backlog and consumption state.
rabbitmqctl list_queues \
  name messages messages_ready messages_unacknowledged
```

`arguments` and `effective_policy_definition` must be read **together**: `arguments` shows client declarations, while policy reflects broker-applied rules. A queue may show the expected policy name while client `x-arguments` or an operator policy changes the actual behavior.

In the RabbitMQ Management UI, inspect **Admin → Policies** and the policy/effective policy fields on the Queue page. With the HTTP Management API, check `GET /api/policies/{vhost}` and `GET /api/queues/{vhost}/{name}`; encode `/` as `%2F` when calling directly. Appropriate API/management permissions are required.

### Notes on Updating/Deleting Policies

```bash
# Update an existing policy by name, keeping the same scope:
rabbitmqctl set_policy lab-orders-guard \
  '^lab\.orders\.work\.q$' \
  '{"message-ttl":90000,"dead-letter-exchange":"lab.orders.dlx","dead-letter-routing-key":"orders.failed","max-length":1000,"max-length-bytes":10485760,"overflow":"reject-publish"}' \
  --apply-to queues --priority 10

# Delete only on a lab broker or per an approved runbook:
rabbitmqctl clear_policy lab-orders-guard
```

**Rollback warning:** `clear_policy` does not return to the "previous safe state" if a lower-priority policy begins matching the queue. When lowering `message-ttl`, existing messages can expire too; rolling back to a larger TTL **cannot recover** already expired/dropped messages. To roll back cleanly, save the **old definition and priority** and inspect backlog/DLQ before changing.

## 8. Client `x-arguments`, Regular Policies, and Operator Policies

### 8.1. Client `x-arguments` vs. Regular Policies

RabbitMQ supports both:

```text
Queue declare (AMQP client):
    x-message-ttl: 30000
    x-dead-letter-exchange: "legacy.dlx"

Regular policy:
    message-ttl: 60000
    dead-letter-exchange: "lab.orders.dlx"
```

**General rule:** for keys such as DLX, **client-specified `x-arguments` typically take precedence over regular policies**. For numeric limits, RabbitMQ has rules picking the stricter value (such as `max-length`), and operator policies can enforce caps. Thus, **never write code assuming a single precedence rule for every key**; check the specific key/queue type, inspect effective policy, and test directly.

If a legacy queue hard-coded `x-dead-letter-exchange=legacy.dlx`, adding a policy `dead-letter-exchange=lab.orders.dlx` will **not switch the DLX automatically**. Plan a migration from legacy `x-arguments` to policies safely if the queue has a backlog.

### 8.2. Operator Policies: Resource Guardrails

Broker operators can set an **operator policy** to cap resource usage even when app teams configure larger regular policies.

```bash
# Example on default / vhost in a lab broker: matches only source queue, not DLQ.
rabbitmqctl set_operator_policy lab-orders-ops \
  '^lab\.orders\.work\.q$' \
  '{"max-length":500,"max-length-bytes":5242880}' \
  --apply-to queues --priority 10

rabbitmqctl list_operator_policies
```

If the regular policy sets `max-length=1000` while the operator policy caps it at `500`, the effective value is **500**. For numeric keys supported by operator policies on that resource type, the broker generally enforces the **stricter** value as a guardrail. Operator policies support only specific parameters—they are **not the place to set `dead-letter-exchange`**.

| Control Tier | Typical Owner | Purpose |
| --- | --- | --- |
| Client `x-arguments` | Application developers | Declaration-bound queue configs, including immutable parameters |
| Regular policy | Authorized app/platform team | Runtime-changeable TTL, DLX, queue limits, routing/behavior |
| Operator policy | Broker operations team | Safety ceilings preventing one tenant from exhausting resources |

**Never set an operator policy too low just to "protect disk"** if it causes critical events to be dropped or rejected en masse. Limits must be sized alongside back-pressure, publisher retries, storage capacity, and processing SLAs.

### 8.3. Policies Cannot Replace Every Queue Declaration Argument

| Property | Updatable via Regular Policy? | Notes |
| --- | --- | --- |
| `message-ttl` | Yes | Can affect existing backlog |
| `expires` | Yes | Deletes unused queues; use caution on durable queues |
| `dead-letter-exchange` | Yes | Verify DLX/permissions/bindings |
| `dead-letter-routing-key` | Yes | Changing routing can lose dead-letters if unbound |
| `max-length` / `max-length-bytes` | Yes | Lowering limits may drop or reject publishes |
| `overflow` | Yes, on supporting queue types | Verify exact behavior |
| `x-queue-type` (`classic`/`quorum`) | **No** | Requires new queue/migration to switch type |
| `x-max-priority` on classic queue | **No** | Fixed at queue declaration |

## 9. Special Edge Cases of TTL, DLX, and Queue Limits

### 9.1. TTL Is Not a Precision Delay Mechanism for Every Workflow

Some systems use retry queues with TTL and a DLX looping back to the work queue. While easy to grasp, this carries risks: expired messages may not be cleaned up immediately if sitting behind other messages, retries can loop, and an unconfirmed DLX hop can lose messages.

For workflows needing accurate delays, compare against application/outbox retry schedules, schedulers, or delayed-retry features suited to your queue type/broker; **never assume TTL is a millisecond-accurate timer**.

### 9.2. DLQs Need Retention Too, Without Arbitrarily Deleting Errors

DLQs typically hold data for investigation. Giving them the same `message-ttl=60000` as the work queue can erase failures before operators can inspect them. Longer retention policies can be configured per business and security rules, provided someone owns replay/quarantine and alerting as DLQs approach capacity.

### 9.3. Quorum Queues Differ in Dead-Lettering and Length

Quorum queues use Raft, support `delivery-limit`, and implement dedicated dead-letter/retry mechanisms. **Unacked** messages are excluded from length; however, delayed messages and messages pending at-least-once dead-lettering may be counted differently than in classic queues. Never test overflow on a classic queue and assume a quorum queue behaves identically when full.

An existing classic queue cannot be turned into quorum via a policy or redeclaration with `x-queue-type=quorum`. Create a new queue, move bindings, drain the backlog, and ensure idempotent consumers.

### 9.4. TTL Does Not Tell Producers to Stop Retrying

When `OrderCreated(eventId=E1001)` expires and moves to DLX, the publisher neither learns about it nor compensates business state. If the producer still has an outbox record and retries, the same event ID can arrive again. Consumers and DLQ replay workers need **idempotency** (unique event ID/inbox) to avoid duplicate side effects.

### 9.5. Watch Out When Limits Are Hit

`overflow=reject-publish` is not automatic retry back-pressure. Publishers must enable confirms, handle NACKs, and implement bounded retries/backoff/outbox. Otherwise, queue limits simply shift data-loss risk from the broker to the producer.

If a publish fans out to multiple queues and only one queue is full and rejects, the producer receives a NACK and may retry the whole publish; queues that accepted the first attempt will receive duplicate messages. Consumers cannot treat a single publish attempt as exactly-once delivery.

## 10. Safe Policy Rollout Workflow

A runtime policy change can **immediately** impact multiple queues holding backlogs. Use a staged workflow:

1. **Inventory:** list vhosts, queue names, queue types, `x-arguments`, existing policies, owners, queue depths, and declaration permissions.
2. **Define goals:** choose TTL (is expiration/message loss acceptable?), target DLX, DLQ retention, max-length/back-pressure.
3. **Verify regex:** make patterns as narrow as possible; check which queues match and which do not. Avoid `.*` in production without impact review.
4. **Build DLX first:** provision the exchange, DLQ, bindings, and permissions, and test the dead-letter path. Never set `dead-letter-exchange` expecting the broker to auto-create the destination queue.
5. **Check client `x-arguments`:** if the same key is hard-coded, plan a migration; policies may not override it.
6. **Test in lab/staging:** verify expiration, NACKs, limits, queue type, and producer/consumer behavior.
7. **Roll out per vhost/queue:** use targeted regex policies and watch metrics before expanding. Store JSON configs/policy versions in IaC.
8. **Monitor:** track expired, dead-lettered, dropped/rejected counts, publisher confirms, DLQ backlog, consumer latency, and disk/memory alarms.
9. **Conditional rollback:** keep the old config; remember expired/dropped messages do not return when raising TTL back up.
10. **Add alerts/runbooks:** who handles the DLQ, when to replay, when to pause publishing, and how to backfill if data was lost.

### Impact Matrix When Changing Policies

| Change | Possible Immediate Impact | Prerequisite Action |
| --- | --- | --- |
| Lower `message-ttl` | Older messages expire, dead-letter, or get discarded | Check backlog age, DLQ/bindings, business sign-off |
| Set `expires` on a queue long without consumers | Queue and its backlog may be deleted | Confirm queue data is no longer needed |
| Change `dead-letter-routing-key` | Future failed messages go to a different DLQ or fail routing | Create new binding and test before switching |
| Lower `max-length` | `drop-head` or `reject-publish` depending on overflow | Confirm consumers/producers handle it |
| Switch `overflow` to `reject-publish` | Publishers may receive NACKs | Enable confirms, outbox, and backoff |
| Add operator policy | Stricter limits on matching queues | Evaluate disk, backlog, and SLO impact |
| Delete high-priority policy | A lower-priority policy may take over | Inspect all matching policies/priorities |

## 11. Practice and Testing with a RabbitMQ Lab

Set up a lab broker or Testcontainers RabbitMQ; never intentionally trigger drops/rejects in production. For TTL or length tests, **pause consumers** so backlogs actually form instead of being consumed before observation.

### Exercise 1 — 2-Second Message TTL

1. Create a policy `^lab\.ttl\.work\.q$` with `{"message-ttl":2000}`.
2. Create the queue with no consumer; publish a persistent message.
3. After more than 2 seconds, try `basic.get` and observe message expiration.
4. Attach a valid DLX/DLQ and repeat; verify the message lands in the DLQ, without asserting the broker sweeps at millisecond 2000.

### Exercise 2 — Queue `expires`

1. Create a temporary queue `lab.rpc.temp.q` with no consumers.
2. Apply policy `{"expires":10000}` to that queue, avoiding `0`.
3. Do not call `basic.get` or redeclare repeatedly; wait for the idle period to pass.
4. Verify the queue is deleted; explain why **messages inside a deleted queue are not dead-lettered by DLX**.

### Exercise 3 — DLX from Consumer Reject

1. Create work queue, DLX, DLQ, and binding `orders.failed`.
2. Set `dead-letter-exchange` / `dead-letter-routing-key` policy on the work queue.
3. Consume with manual ACK and call `basicNack(tag, false, false)`.
4. Verify the message arrives in the DLQ and inspect `x-death.reason`.

### Exercise 4 — Overflow `drop-head`

1. Use a new queue `lab.limit.drop.q` with policy `{"max-length":2,"overflow":"drop-head"}`.
2. Stop consumers and publish `E1`, `E2`, `E3`.
3. Verify the oldest message is evicted from the source queue; if a valid DLX exists, it may be dead-lettered.
4. Explain why consumers **do not receive all of E1, E2, E3** from the source queue.

### Exercise 5 — Overflow `reject-publish` and Confirms

1. Use a new queue `lab.limit.reject.q` with `{"max-length":2,"overflow":"reject-publish"}`.
2. Stop consumers, fill the backlog, and enable publisher confirms on the channel.
3. Publish another message; verify `basic.nack` from the broker (and outbox state if applicable).
4. Create two queues receiving the same publish where only one is full; examine the risk of **partial acceptance and duplicates on retry**.

### Exercise 6 — Precedence: `x-arguments` vs. Policy

1. Create a queue with `x-dead-letter-exchange` pointing to one test DLX.
2. Set a policy matching that queue with `dead-letter-exchange` pointing to a different DLX.
3. Observe the actual dead-letter path. Explain why migration is required rather than expecting a policy to override hard-coding.

### Exercise 7 — Policy Priority

1. Create two regular policies matching `lab.priority.q`: one priority 1, one priority 5.
2. Check `list_queues ... policy effective_policy_definition` to verify the higher-priority policy takes effect.
3. Delete the priority-5 policy and verify the priority-1 policy takes over.
4. Explain why two policies matching the same queue must never share the same priority.

### Exercise 8 — Operator Guardrails

1. Set regular policy `max-length=1000` on a lab queue.
2. Set operator policy `max-length=50` on the same queue.
3. Observe the effective limit and test a 51-message backlog with consumers stopped.
4. Assess the overflow impact on publishers and data safety.

### Exercise 9 — Changing TTL on a Queue with Existing Backlog

1. Publish 100 messages under an initially very long TTL policy.
2. After a while, lower `message-ttl` below the age of part of the backlog.
3. Measure expired message count, DLQ, and cleanup delay.
4. Do not assert "all messages must dead-letter at the exact instant the policy changes"; RabbitMQ does not guarantee that.

### Exercise 10 — DLQ Retention and Replay

1. Route a failed message into `lab.orders.dead.q` and record `eventId` and `x-death`.
2. Write a replay process using a confirmed publisher keeping the same event ID.
3. Verify idempotent consumption and only ACK/remove the DLQ record after confirming replay outcome per agreed criteria.
4. Analyze the risk if the DLQ also has a small length limit or very short TTL.

### Expected Results Table

| Test | Expected | Do Not Infer |
| --- | --- | --- |
| TTL + DLX | Expired messages can route to a valid DLQ | Broker dead-letters at the exact millisecond |
| Queue `expires` | Idle queue is deleted after the configured time | Remaining backlog moves to DLQ automatically |
| Consumer NACK false | Message can enter DLQ if routing is valid | NACK false always creates a DLQ |
| `drop-head` limit | Oldest messages evicted when full | Critical messages cannot be lost |
| `reject-publish` limit | Publisher can receive NACK | Other queues did not receive the message |
| Policy priority | Higher-priority regular policy is selected | Multiple regular policies stack |
| Operator policy | Stricter numeric guardrail applies | Operator policy is merely advisory |

## 12. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `set_policy` succeeded, queue unchanged | Regex mismatch, wrong vhost, wrong `apply-to`, client `x-args` override | Check queue name, `list_policies`, effective policy, and arguments |
| TTL "long enough" yet messages still appear in queue metrics | Expired messages not yet swept due to queue position, especially per-message TTL | Do not rely on instant cleanup; test delivery and DLX |
| Queue vanished along with entire backlog | Used `expires` instead of `message-ttl` | Use queue expiry only when deleting the whole queue is acceptable |
| NACK false yet DLQ stays empty | Missing DLX/binding, wrong exchange, insufficient permissions, dead-letter publish failure | Inspect DLX path and logs; never treat DLX as guaranteed durability |
| Queue full yet publisher "sent successfully" | Checked only `convertAndSend`, ignored confirms/NACKs | Enable publisher confirms, add outbox/retry |
| `max-length` enabled yet RAM/disk keeps growing | Unacked messages, metadata, replication, or overhead excluded from body bytes | Monitor unacked, disk/memory alarms, prefetch, and queue type |
| DLQ purged after one minute | Source policy `.*` also matched DLQ | Narrow regex, give DLQ its own policy |
| TTL and DLX policies don't both apply | Two overlapping regular policies; only one is chosen | Combine keys into one policy or design clean priority/patterns |
| `PRECONDITION_FAILED` on queue redeclaration | Incompatible immutable `x-arguments` or queue type | Controlled migration; avoid modifying in place |
| Quorum behaves differently from classic | Limits/delay/DLX/overflow implemented differently | Test on exact queue type and broker version |
| Deleting policy caused unexpected behavior | Lower-priority policy started matching | Record existing policy list before rollout/rollback |
| Dead-letter loop or message loss | DLX routes back to source queue without bound | Design bounded retries, final DLQ, monitor `x-death` |

## 13. Operational Checklist

- [ ] Every policy has **owner, vhost, pattern, priority, `apply-to`**, and JSON stored in IaC.
- [ ] Clearly distinguish `message-ttl` from `expires`; use queue expiry only when deleting the whole queue is safe.
- [ ] Put all needed keys for **a queue** into the selected policy; do not expect regular policies to merge.
- [ ] DLX, DLQ, and bindings are provisioned, authorized, and tested before policy activation.
- [ ] Regex does not accidentally match DLQs, retry queues, or other services' queues.
- [ ] Check client `x-arguments` and operator policies before declaring new settings effective.
- [ ] Size `max-length`/`max-length-bytes` by backlog SLA and real resources, not arbitrary counts.
- [ ] Pick `overflow` knowingly: `drop-head` can drop old messages; `reject-publish` requires handling NACKs.
- [ ] Producers use confirms/returns/outbox; consumers use ACKs, retries, idempotency, and replay capability.
- [ ] Monitor expired, dead-lettered, rejected publishes, ready/unacked, queue depth, and broker disk alarms.
- [ ] Test policy edits on queues with existing backlogs and maintain rollback plans not relying on recovering dropped messages.
- [ ] Test classic and quorum queues separately if the project uses both.

## Self-Check Questions

1. Which fields match a RabbitMQ policy? Why scope by vhost and specific regexes?
2. A queue matches both a priority-1 TTL regular policy and a priority-10 DLX regular policy. Does RabbitMQ apply both?
3. What does `message-ttl=60000` limit? Does it automatically cancel business processing inside a consumer after 60 seconds?
4. How does `expires=60000` differ from `message-ttl=60000`? When a queue expires, are remaining messages dead-lettered?
5. Which events trigger DLX? Does `basicNack(tag, false, true)` send directly to DLX?
6. If the DLX exists but has no matching binding, why does the DLQ still receive nothing?
7. Does `max-length` count unacked deliveries on a classic queue? Does `max-length-bytes` measure total memory/disk usage?
8. What is the difference among `drop-head`, `reject-publish`, and `reject-publish-dlx`?
9. If a publisher fans out to two queues and one is full and rejects publishes, why can retrying the whole message create duplicates?
10. A client declared `x-dead-letter-exchange=old.dlx`; will setting a regular policy `dead-letter-exchange=new.dlx` definitely change the target?
11. With operator policy `max-length=500` and regular policy `max-length=1000`, what is the typical effective limit?
12. Why shouldn't a 60-second TTL policy with regex `.*` apply to all DLQs in a vhost?
13. What should be measured and verified before lowering message TTL on a queue holding 10,000 queued messages?
14. Why aren't DLX/TTL/queue limits enough to replace publisher confirms, outbox, and consumer idempotency?

## References

- [RabbitMQ — Policies and Operator Policies](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Queue Length Limit and Overflow](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Queues: optional arguments, queue type, and lifecycle](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — rabbitmqctl: set_policy, list_policies, and list_queues](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [Spring AMQP — RabbitAdmin and configuring broker topology](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring Boot — AMQP 0-9-1 and RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
