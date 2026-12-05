# Exclusive consumers and limits by queue type

In RabbitMQ, a queue can normally be subscribed to by multiple consumers to share work. However, some workflows require **only one consumer receiving messages at a time**: ordered state updates, sequential task coordination, or preventing multiple processes from handling the same stream simultaneously. AMQP 0-9-1 provides an **exclusive consumer** mechanism, yet this mechanism **does not behave the same across all queue types**.

This lesson belongs to the **Queue Types** chapter of `SPRING_AMQP`. We will use `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings to distinguish three concepts often loosely called "exclusive": **exclusive consumer**, **exclusive queue**, and **Single Active Consumer (SAC)**. We will then compare support across **classic**, **quorum**, and **stream** queues, and cover consumer handoff, retries, acknowledgements, and observability in RabbitMQ.

## 1. Problem statement: multiple replicas reading from one queue

Suppose an `OrderProjection` service consumes `order.created`, `order.paid`, and `order.cancelled` messages from queue `orders.projection.q`. When running two replicas of the service for high availability, by default both can register consumers on the same queue:

```mermaid
flowchart LR
    P["RabbitTemplate<br/>Publisher"] -->|"order.*"| E["Exchange<br/>orders.events"]
    E --> Q["Queue<br/>orders.projection.q"]
    Q -->|"Delivery A"| C1["Consumer A"]
    Q -->|"Delivery B"| C2["Consumer B"]
```

That is the **competing consumers** model: consumers split deliveries from **a single queue**. It is not a fanout delivering every message to every consumer. If projection logic requires sequential processing, dispatching across multiple consumers can make **processing completion order** differ from message arrival order.

Setting `concurrency = 1` on **one** Spring listener container only lowers the consumer count inside that container; **it does not stop another application replica** from subscribing to the same queue. To have the broker enforce single-consumer delivery, choose the mechanism that matches your queue type and failover needs.

## 2. Three easily confused concepts

| Concept | Where configured? | Meaning | Lifecycle |
|---|---|---|---|
| **Exclusive consumer** | `exclusive=true` flag on AMQP 0-9-1 `basic.consume` (Spring: `@RabbitListener(exclusive = true)`). | Requests **exclusive consumption** of a classic queue; other consumers cannot subscribe while it holds the lock. | Exclusivity ends when the consumer cancels or loses its connection. |
| **Exclusive queue** | `exclusive=true` property on `queue.declare` (Spring: `Queue(..., exclusive=true, ...)`). | Queue is scoped to the **connection that declared it**; other connections cannot access protected operations like consume/purge/delete. | Queue is deleted when the declaring connection closes/drops; suited for transient state. |
| **Single Active Consumer (SAC)** | Queue argument `x-single-active-consumer=true` for classic/quorum over AMQP 0-9-1. | **Multiple** consumers may register, but the broker delivers only to **one active consumer**; others stay on standby. | Broker promotes a standby consumer if the active consumer disconnects or cancels. |

The first two `exclusive` flags share a name yet belong to **two different protocol commands**. A queue can be non-exclusive while having an exclusive consumer; conversely, an exclusive queue is restricted by connection while still being its own queue entity. SAC is a third mechanism designed for **one active consumer with automatic failover to another**.

```mermaid
flowchart TB
    Q{Need only one consumer<br/>receiving at a time?}
    Q -->|"Yes, with standby failover"| SAC["Single Active Consumer<br/>classic / quorum queue"]
    Q -->|"Yes, no standby needed<br/>and using classic"| EX["Exclusive consumer<br/>basic.consume exclusive=true"]
    Q -->|"No; share load"| N["Competing consumers<br/>default"]
    SAC --> S["Standbys register upfront;<br/>broker picks one active"]
    EX --> X["Only one consumer registers;<br/>app must handle re-subscribing"]
```

## 3. How does an exclusive consumer work on a classic queue?

When a consumer sends `basic.consume` with `exclusive=true` to a **classic queue**, RabbitMQ accepts it only if **no consumer is currently registered** on that queue. Once accepted, any subsequent consumer registration on the same queue is rejected until the exclusive consumer cancels or disconnects.

```mermaid
sequenceDiagram
    participant A as Consumer A
    participant B as Consumer B
    participant Q as Classic queue
    A->>Q: basic.consume(exclusive=true)
    Q-->>A: Registration succeeded
    B->>Q: basic.consume(exclusive=true or false)
    Q-->>B: Registration rejected (exclusive consumer active)
    Q->>A: basic.deliver(message)
    A-->>Q: basic.ack(deliveryTag)
    A-->>Q: Cancel / connection lost
    Note over B,Q: B must retry registering or rely on container recovery
    B->>Q: basic.consume(exclusive=true)
    Q-->>B: Can succeed now
```

**Important characteristics:**

- Exclusivity restricts only **consumers subscribing to the queue**; it does not stop publishers from routing messages to the queue via exchanges/bindings.
- Exclusive consumer applies across the **entire queue**, not merely inside a single JVM or Spring application instance.
- A container registering an exclusive consumer must set **concurrency = 1**. You cannot configure multiple concurrent exclusive consumers inside that container.
- RabbitMQ **does not maintain a standby list** for exclusive consumers. When the active consumer disappears, the application or listener container must actively retry subscribing. Multiple replicas retrying can race; whichever registers first wins.
- An exclusive consumer **does not replace** consumer acknowledgements. Unacked messages can be redelivered after connection/channel loss, so business handling must still be idempotent.

If a **regular consumer** is already attached to a classic queue, a later consumer sending `exclusive=true` cannot seize control. This mechanism does not perform *preemption* or priority handoff; it simply gates consumer registration.

## 4. Limits across classic, quorum, and stream queues

| Capability | Classic queue | Quorum queue | Stream queue |
|---|---|---|---|
| Queue itself can be **exclusive** | **Yes**, typically temporary queues. | **No**. | **No**. |
| `basic.consume(exclusive=true)` for **exclusive consumer** | **Supported**. | **Not exclusive**: broker ignores the `exclusive` flag for quorum queues. | **Not usable as an exclusive consumer solution** over AMQP 0-9-1. |
| **SAC** with queue argument `x-single-active-consumer=true` and AMQP 0-9-1 | **Yes**. | **Yes**. | **No** via this AMQP 0-9-1 mechanism. |
| Dedicated SAC mechanism in stream protocol | Not applicable to stream style. | Not applicable to stream style. | **Yes**, via RabbitMQ Stream protocol using a shared consumer **name**. |
| Fundamental storage behavior | Traditional queue, not replicated like quorum. | Durable queue, replicated via quorum. | Durable, replicated log; consumers can replay by offset. |

### 4.1. Classic queue

Classic queues support both exclusive queues and exclusive consumers. For single-consumer-at-a-time processing with high availability, **SAC is usually better** because standby consumers stay pre-registered and the broker promotes one when needed. Classic queues lack quorum-style data replication, so choose the queue type based on durability requirements, not exclusivity alone.

### 4.2. Quorum queue

Quorum queues **do not support exclusive queues** because tying queue lifetime to a single connection contradicts durable, replicated queues. RabbitMQ also **ignores the `exclusive` flag on `basic.consume`** for quorum queues. Consequently, `@RabbitListener(exclusive=true)` may give the illusion of exclusivity while **not stopping other consumers from subscribing** to a quorum queue.

If you need only one consumer receiving messages at a time on a quorum queue, declare **Single Active Consumer** and run regular consumers (`exclusive=false`). Quorum queues can factor in consumer priority when selecting/switching the active consumer per RabbitMQ's rules; handoff still interacts with acknowledgement state of in-flight messages.

### 4.3. Stream queue

Streams store messages in a **non-destructive log** with offsets and replay capability. Consumption works differently from classic/quorum queues. Stream queues do not support exclusive queues; never assume `@RabbitListener(exclusive=true)` creates an exclusive lock on a stream.

RabbitMQ provides a **Stream-protocol-specific Single Active Consumer**: consumers sharing the same name within a group can have one active consumer while others wait, with offset-aware handoff via the stream client. This mechanism is **distinct from** `x-single-active-consumer=true` for classic/quorum over AMQP 0-9-1. If your system needs grouped stream processing, use the RabbitMQ Stream client (or matching Spring AMQP stream support) and configure SAC via the stream protocol/API.

**Compatibility conclusion:** Do not choose `exclusive=true` just because you want one consumer across every queue. **The queue type decides which mechanisms the broker actually supports.**

## 5. Configuring an exclusive consumer with Spring AMQP on a classic queue

In Spring Boot, include the AMQP 0-9-1 RabbitMQ starter matching your Boot version; the application needs a `ConnectionFactory`, broker access, and queue declaration permissions. The example uses `QueueBuilder` and `@RabbitListener`.

### 5.1. Declaring the classic queue, exchange, and binding

```java
package com.example.orders;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ExclusiveClassicTopology {

    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.exclusive.classic.q";
    public static final String KEY = "order.exclusive";

    @Bean
    public DirectExchange exclusiveOrdersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue exclusiveOrdersQueue() {
        return QueueBuilder.durable(QUEUE)
                .withArgument("x-queue-type", "classic")
                .build();
    }

    @Bean
    public Binding exclusiveOrdersBinding(
            Queue exclusiveOrdersQueue,
            DirectExchange exclusiveOrdersExchange) {
        return BindingBuilder.bind(exclusiveOrdersQueue)
                .to(exclusiveOrdersExchange)
                .with(KEY);
    }
}
```

`x-queue-type=classic` explicitly states the intended queue type even if the virtual host uses a different default queue type. **This is a durable, non-exclusive queue** (`exclusive=false` at the queue level). Exclusivity is requested at the **consumer**, not on the queue declaration.

With default Spring Boot configuration including `RabbitAdmin`, the `Queue`, `DirectExchange`, and `Binding` beans are declared on RabbitMQ once a connection is established. Defining Java beans alone does not prove the broker created the topology.

### 5.2. Registering an exclusive consumer with @RabbitListener

```java
package com.example.orders;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ExclusiveOrderConsumer {

    @RabbitListener(
            queues = ExclusiveClassicTopology.QUEUE,
            exclusive = true,
            concurrency = "1")
    public void onMessage(String payload) {
        // Illustrative example: replace with real processing service and business commit.
        System.out.println("Exclusive consumer received: " + payload);
    }
}
```

Spring AMQP translates `exclusive=true` into an exclusive consumer subscription on the classic queue. `concurrency="1"` keeps **one consumer inside the listener container**, meeting the constraint of this mode. Other application replicas attempting to subscribe to the same queue receive registration errors and their listener containers retry per configured recovery/backoff settings.

The publisher sends messages normally via the exchange:

```java
@Component
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void send(String json) {
        rabbitTemplate.convertAndSend(
                ExclusiveClassicTopology.EXCHANGE,
                ExclusiveClassicTopology.KEY,
                json);
    }
}
```

The publisher snippet requires imports for `org.springframework.stereotype.Component` and `org.springframework.amqp.rabbit.core.RabbitTemplate`. To test contention, run **two applications** with listeners targeting the same queue, each with an exclusive consumer. The first consumer to register receives deliveries; the other is rejected until it can retry successfully.

**Operational note:** two processes attempting to declare the same classic queue with differing arguments will hit an equivalence error (`PRECONDITION_FAILED`). The same queue name in the same virtual host cannot switch from classic to quorum merely by editing `x-queue-type` in Java and restarting; plan a proper queue migration.

## 6. When standby failover is needed: Single Active Consumer on classic or quorum

If the goal is **only one consumer receiving deliveries at any moment while other consumers stand ready to take over**, **SAC** is usually the better fit. SAC is a **queue** setting; consumers must register **non-exclusively** and multiple application replicas can run simultaneously.

### 6.1. Declaring a quorum queue with SAC via Spring beans

```java
package com.example.orders;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class QuorumSacTopology {

    public static final String EXCHANGE = "orders.sac.events";
    public static final String QUEUE = "orders.serial.quorum.q";
    public static final String KEY = "order.serial";

    @Bean
    public DirectExchange sacExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue sacQuorumQueue() {
        return QueueBuilder.durable(QUEUE)
                .withArgument("x-queue-type", "quorum")
                .withArgument("x-single-active-consumer", true)
                .build();
    }

    @Bean
    public Binding sacBinding(Queue sacQuorumQueue,
                              DirectExchange sacExchange) {
        return BindingBuilder.bind(sacQuorumQueue)
                .to(sacExchange)
                .with(KEY);
    }
}
```

For a **classic queue**, keep `x-single-active-consumer=true` and change `x-queue-type` to `classic`. Do not set `exclusive=true` on the queue or consumers in either SAC configuration.

**Important:** `x-single-active-consumer` is a **creation-time queue argument** and cannot be toggled by a dynamic RabbitMQ policy. If a queue already exists without SAC, redeclaring the same name with the new argument causes `PRECONDITION_FAILED`; changing it requires creating a new queue, migrating messages, and cutting over cleanly.

### 6.2. Regular consumers, letting the broker pick the active one

```java
package com.example.orders;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SerialOrderConsumer {

    @RabbitListener(
            queues = QuorumSacTopology.QUEUE,
            concurrency = "1")
    public void onMessage(String payload) {
        System.out.println("SAC consumer received: " + payload);
    }
}
```

Run two application replicas sharing `orders.serial.quorum.q`. Both consumers **subscribe successfully**, yet RabbitMQ marks **only one consumer active** and sends messages only to it. If the active consumer stops or disconnects, a registered standby consumer is promoted by the broker to continue receiving.

```mermaid
sequenceDiagram
    participant A as Consumer A
    participant B as Consumer B
    participant Q as Quorum queue (SAC)
    A->>Q: basic.consume(exclusive=false)
    B->>Q: basic.consume(exclusive=false)
    Q-->>A: active
    Q-->>B: standby
    Q->>A: basic.deliver(msg1)
    A-->>Q: basic.ack(msg1)
    A--xQ: Disconnects / cancels
    Q-->>B: Promoted to active
    Q->>B: basic.deliver(msg2 or redelivery)
```

SAC and exclusive consumer **must not be combined** on a classic queue: one allows only a single registered consumer, while the other expects multiple consumers for standby failover. On quorum queues, the `exclusive` flag on `basic.consume` is ignored anyway, so mixing them adds no extra guarantees.

SAC controls **dispatch**, not end-to-end exactly-once execution. If consumer A finishes a DB write and drops its connection before sending the ACK, the message may be redelivered to B. Include an `eventId`, **idempotent** handling, proper DB transactions, bounded retries, and a DLQ. If strict ordering is required, combine `prefetch=1`, one active consumer, controlled requeues, and never assume reprocessing leaves business order untouched.

## 7. How does an exclusive queue differ from an exclusive consumer?

At the **queue** level, `exclusive=true` binds access to the **declaring connection**; RabbitMQ deletes the queue when that connection closes. This fits reply/callback queues or single-client transient state, **not** leader election or standby failover for shared workloads.

Example creating a temporary classic queue with a per-process name:

```java
@Bean
Queue temporaryReplyQueue() {
    String name = "reply." + java.util.UUID.randomUUID();
    return new Queue(name, false, true, true);
    // false: durable; true: exclusive; true: autoDelete.
}
```

This example uses an **application-generated random name**, not a server-named queue. RabbitMQ also supports server-generated queue names, which is generally recommended for exclusive queues. The temporary queue above works only when the declaring connection itself consumes and manages the queue. If another connection tries to consume or run exclusive operations on it, the broker returns `RESOURCE_LOCKED`.

By contrast, `@RabbitListener(exclusive=true)` **does not cause the queue to be deleted** when the consumer stops, provided the queue was declared durable/non-exclusive like the classic example in section 5. A consumer disconnecting and a queue being deleted are two completely different events.

If you want a **shared, durable queue supporting failover across replicas**, declare a non-exclusive queue and use SAC on classic/quorum. Never declare `exclusive=true` on quorum or stream queues: those types are built for durable data and do not support the exclusive queue property.

## 8. Test scenarios and observability

| Scenario | Expected outcome | How to verify |
|---|---|---|
| **Classic**, two listeners both `exclusive=true`, concurrency = 1 | Only one listener registers and receives deliveries; the other is rejected and may retry. | Inspect listener container logs, RabbitMQ Management UI → queue → Consumers. |
| Classic already has a regular consumer; an exclusive consumer attempts to connect | The exclusive consumer cannot take over while the existing consumer remains subscribed. | Watch registration errors and active consumer count. |
| **Quorum**, two listeners set `exclusive=true` on a queue **without SAC** | The exclusive flag provides no exclusivity; multiple consumers still receive messages concurrently. | Check consumer count and delivery distribution on the quorum queue. |
| **Quorum or classic** with `x-single-active-consumer=true`, two regular listeners | Both consumers register; only one is active, the other is standby. | Observe `active` status in Management UI or CLI; stop active to see handoff. |
| Classic queue declared `exclusive=true`; attempt to consume from another connection | Access rejected per queue exclusivity. | Check for `RESOURCE_LOCKED` error; close owner connection to observe queue deletion. |
| **Stream**, attempt to enable SAC via AMQP 0-9-1 argument like quorum | Does not achieve stream SAC this way; requires stream protocol. | Inspect queue type and client/protocol choice. |

Inspection commands runnable on a RabbitMQ admin host for the target vhost (e.g., `/`):

```bash
rabbitmqctl -p / list_queues name type durable exclusive consumers
rabbitmqctl -p / list_consumers
```

Available fields and formatting can vary by RabbitMQ version. The RabbitMQ Management UI displays queue type, consumer count, consumer tags, and **active** status when SAC is enabled. Do not look only at `messages_ready=0`: if consumers ACK quickly, a busy queue can still appear empty.

### Troubleshooting during testing

- **No exclusivity observed on quorum:** check `x-queue-type=quorum`; consumer `exclusive=true` is not the right tool. Switch to SAC.
- **Spring complains about invalid concurrency:** exclusive consumers require concurrency = 1; check `@RabbitListener(concurrency="1")` and container factory settings.
- **Error declaring SAC:** a queue with the same name already exists without `x-single-active-consumer`, or existing arguments differ; compare arguments and migrate.
- **Standby consumer does not take over automatically:** confirm SAC is enabled on the queue; with only an exclusive consumer, the application must handle subscription retries itself.
- **Duplicate processing even with an exclusive consumer:** inspect the gap between business commit and ACK; apply idempotency, error classification, and retry/DLX.
- **Using a stream without SAC guarantees:** check the client/protocol; do not copy classic/quorum AMQP 0-9-1 settings directly to streams.

## 9. Hands-on exercises

**Exercise 1 — classic exclusive consumer.** Build the topology from section 5 and run two instances of `ExclusiveOrderConsumer`. Send five events with `RabbitTemplate`, comparing the successfully registered consumer, the rejected consumer, and processing logs. Stop the instance holding exclusivity and watch the other retry registration per recovery/backoff; note the gap during handoff.

**Exercise 2 — wrong test on quorum.** Create a quorum queue with `x-queue-type=quorum` **without** SAC; have two instances register with `@RabbitListener(exclusive=true)`. Predict and verify: the exclusive flag does not prevent both from receiving messages. Then create a **new** quorum queue with `x-single-active-consumer=true` and repeat with regular listeners.

**Exercise 3 — SAC failover.** Using the queue from section 6, run two active-capable consumers and record the active consumer name. Stop the active instance and observe the broker promoting the remaining consumer. Inject a processing failure right during delivery to verify redelivery can occur and that `eventId` is needed to prevent applying business effects twice.

**Exercise 4 — distinguishing exclusive queue.** Create a temporary queue via `temporaryReplyQueue`, attempt a second connection to consume from it, and observe the error. Close the declaring connection and verify the queue disappears. Contrast this with a classic **durable non-exclusive queue**, which survives after an exclusive consumer disconnects.

## 10. Self-assessment questions

1. **Does `@RabbitListener(concurrency="1")` guarantee only one consumer across all of RabbitMQ?** No. It only caps concurrency on the configured listener/container; other replicas can still connect.
2. **Does `@RabbitListener(exclusive=true)` guarantee exclusivity on a quorum queue?** No. RabbitMQ ignores the exclusive consumer flag on quorum queues; use SAC for a single active consumer.
3. **When an exclusive consumer disconnects, is a durable queue deleted?** Not merely because the consumer stopped. That differs from a queue declared with `exclusive=true`, whose lifecycle is tied to its declaring connection.
4. **Does SAC require multiple consumers to work?** Not required; a single consumer works fine. However, **automatic standby failover** only matters when other consumers are already registered.
5. **Can a stream use `x-single-active-consumer=true` from Spring `QueueBuilder` just like a quorum queue?** No. Stream SAC is a Stream-protocol mechanism configured via the stream client and consumer name.
6. **Does SAC or an exclusive consumer guarantee exactly-once processing?** No. You still must account for ACKs, redeliveries, idempotency, transactions, retry/dead-lettering, and publisher confirm states.

**Key takeaway:** **Consumer** `exclusive=true` truly restricts `basic.consume` only on **classic queues**; **queue** `exclusive=true` creates a temporary connection-bound queue; **Single Active Consumer** fits when you want one active consumer with failover on classic/quorum queues. For **streams**, use the corresponding **RabbitMQ Stream protocol** mechanism. When choosing a mechanism, always start from the queue type and operational requirements.

### References

- RabbitMQ — [Consumers: Exclusivity and Single Active Consumer](https://www.rabbitmq.com/docs/consumers).
- RabbitMQ — [Quorum Queues: Feature Matrix](https://www.rabbitmq.com/docs/quorum-queues).
- RabbitMQ — [Queues: Exclusive Queues](https://www.rabbitmq.com/docs/queues).
- RabbitMQ — [Streams: Single Active Consumer for streams](https://www.rabbitmq.com/docs/streams).
- Spring AMQP — [Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html).
