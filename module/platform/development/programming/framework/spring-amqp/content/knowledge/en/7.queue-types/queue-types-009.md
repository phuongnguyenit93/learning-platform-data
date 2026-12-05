# Do not equate a classic durable queue with a replicated queue

## 1. Why can a durable queue still lose availability?

Suppose a Spring Boot application uses **Spring AMQP** to process orders:

1. `RabbitTemplate` publishes an `OrderCreated` event to RabbitMQ.
2. An exchange routes the event via routing key and binding into queue `orders.created.q`.
3. `@RabbitListener` receives the event, persists data, and acknowledges processing.

The development team declares `orders.created.q` with `durable=true`. When RabbitMQ restarts on **the same node with disk data intact**, the queue recovers. From that result, they conclude: "The queue is durable and the cluster has three nodes, so losing one node won't affect us."

**That conclusion is wrong.** `durable` answers *"will the queue survive a node restart?"* **Replication** answers *"when the node holding the queue's data stops working, do other nodes have eligible copies to keep serving it?"*

In **RabbitMQ 4.x**, **classic queues do not replicate their contents across nodes**. If you want a replicated queue that continues operating when a node goes down, evaluate a **quorum queue** with multiple replicas on an appropriate cluster. Choosing a queue type is an architectural decision, independent of whether the producer uses `RabbitTemplate` or the consumer uses `@RabbitListener`.

This lesson belongs to the **Queue Types** chapter and focuses on distinguishing **classic durable queues** from **replicated queues** so durable persistence is never conflated with high availability. At the end are Spring AMQP examples, a failure analysis table, observability tips, and a hands-on lab.

## 2. Four concepts to keep separate

| Concept | Guarantee / meaning | Does NOT mean |
| --- | --- | --- |
| **Durable queue** | Queue definition is persisted and can recover after a broker/node restart when underlying data remains intact. | Queue data has been replicated to another node. |
| **Persistent message** | Producer marks a message for persistent storage, suited for classic durable queues. | Message is safely persisted by the broker before a publisher confirm arrives. |
| **Replicated queue** | Multiple members across different nodes jointly maintain queue state per the queue type's protocol. | Every failure is zero-disruption, or records can recover after losing a majority of replicas. |
| **Publisher confirm** | Broker confirms the outcome of a publish per the target queue's guarantees. | Consumer has executed business logic or sent a consumer acknowledgement. |

Three diagnostic questions when reading a configuration:

- **What type is the queue?** Classic, quorum, or another model like stream?
- **Which nodes host the queue's members?** Are there genuinely multiple replicas?
- **How does the app verify publish outcomes and delivery handling?** Are publisher confirms, consumer acks, and idempotency implemented?

A system can run three RabbitMQ nodes in one cluster while still using a **classic queue hosted on a single node**. Cluster node count **does not automatically turn a classic queue into a replicated queue**.

## 3. Classic durable queue: persistent local storage, no message replicas

### 3.1. What `durable=true` actually does

With AMQP 0-9-1, Spring AMQP typically declares a classic queue as follows:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;

@Bean
Queue classicOrdersQueue() {
    return QueueBuilder.durable("orders.classic.q")
            .withArgument("x-queue-type", "classic")
            .build();
}
~~~

Two separate elements are here:

- `durable("orders.classic.q")` requests a **durable queue definition**; the queue does not vanish on a normal restart.
- `x-queue-type=classic` chooses a **classic queue**, which **does not replicate data** in RabbitMQ 4.x.

For queued messages in a classic queue to survive a restart, the producer must also set **delivery mode = persistent** and track **publisher confirms**. For example, on message properties:

~~~java
import org.springframework.amqp.core.MessageDeliveryMode;

rabbitTemplate.convertAndSend(
        "orders.events",
        "orders.classic",
        orderEvent,
        message -> {
            message.getMessageProperties()
                    .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
            return message;
        }
);
~~~

This snippet is an illustrative method body assuming `rabbitTemplate` and `orderEvent` exist. Delivery mode and publisher confirm are **two different things**: `PERSISTENT` requests persistence; a **confirm** is the broker's signal that the publish was handled under the target queue's semantics. If the connection drops before the confirm arrives, the publish outcome is **indeterminate**, not automatically failed.

### 3.2. A classic queue inside a cluster

Suppose the cluster has three nodes:

~~~text
RabbitMQ cluster

Node A                         Node B              Node C
+--------------------+         +-------------+      +-------------+
| orders.classic.q   |         | metadata    |      | metadata    |
| Queue data / index |         | cluster     |      | cluster     |
| Persistent messages|         |             |      |             |
+--------------------+         +-------------+      +-------------+

                          No replica of classic queue
                          data on B, C
~~~

Cluster metadata (such as queue, exchange, and binding definitions) is distributed across the cluster under RabbitMQ's metadata model. Yet **having queue metadata** does not mean **messages inside the classic queue are replicated**.

When **Node A** hosts the classic queue's contents and goes down:

- Nodes B and C can keep accepting connections and serving other queues.
- `orders.classic.q` **does not keep serving normally merely because B and C are alive**.
- If A restarts with disk data intact, the classic durable queue and properly persisted/confirmed messages can recover.
- If A suffers permanent disk loss without an external backup/recovery mechanism, B and C cannot conjure lost messages out of metadata.

An accurate statement: **a classic durable queue helps survive a restart that preserves data on its owning node; it does not provide queue-level high availability when that node disappears**.

### 3.3. Classic mirrored queues are history

RabbitMQ once offered **classic mirrored queues** in older releases, replicating classic queues via mirroring policies. That feature was deprecated and **completely removed in RabbitMQ 4.0**.

Therefore, on RabbitMQ **4.x**, do not follow old guides mentioning `ha-mode` / `ha-params` policies to assume classic queues are replicated. When replicated queues are needed, modern RabbitMQ documentation directs you to **quorum queues**; for log-style replay and multiple subscribers, consider **streams**.

## 4. Quorum queue: durable queue replicated via Raft

### 4.1. Leader, followers, and majority membership

A **quorum queue** is both durable and replicated. It uses **Raft consensus** to agree on state across **members** of the same queue:

~~~mermaid
flowchart LR
    P["Spring AMQP producer"]
    A["RabbitMQ node A: leader<br/>orders.quorum.q"]
    B["RabbitMQ node B: follower<br/>orders.quorum.q"]
    C["RabbitMQ node C: follower<br/>orders.quorum.q"]
    L["Spring AMQP @RabbitListener"]
    P -->|"publish"| A
    A <-->|"Raft replication"| B
    A <-->|"Raft replication"| C
    A -->|"delivery"| L
~~~

This diagram shows the replication concept; it does not force producers or consumers to connect directly to the leader. In a RabbitMQ cluster, clients can typically connect to any node, and the broker routes operations to the node hosting the leader.

With three replicas **A, B, C**, at least **two replicas** must participate to form a majority:

\[
\text{Minimum members for majority}
=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

| Quorum queue member count | Required majority | Members that can be lost while keeping majority |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

A **quorum queue on a single-node RabbitMQ** can still be created in a test environment, yet it has only **one member** and **no node fault tolerance**. Verifying single-node failover requires at least **three members on three distinct nodes**. Odd member counts like **3 or 5** are usually sensible because they align with majority rules while avoiding unnecessary replication cost.

### 4.2. When is a publish confirmed?

When the producer enables **publisher confirms** against a **quorum queue**, the broker sends the confirm once the message is accepted by a quorum of replicas and deemed safe under the queue's consensus rules. For a three-member queue, that reflects **majority** semantics rather than requiring every single replica to respond first.

Quorum queues persist messages durably by design rather than relying on whether a producer sets transient or persistent delivery mode like classic queues. Even so, in an app routing across multiple queue types, setting an appropriate delivery mode alongside publisher confirms remains a clear, consistent habit.

**Critical boundary:** RabbitMQ offers no safety guarantee for **unconfirmed** messages. A producer losing connection before receiving a confirm must treat the result as **indeterminate**: the message might already be in the queue, or it might not have arrived. Retries must keep a **stable event ID**, and consumers must handle duplicates.

### 4.3. What happens without a majority?

Quorum queues prioritize data consistency. If only **one of three** members remains reachable, there is no majority to elect a leader and commit new entries; the queue **cannot proceed with normal consensus operations**.

Hence, "replicated" **does not mean** "every node can operate independently and keep accepting messages." The minority side must not elect itself leader, preventing two sides from committing incompatible state histories.

## 5. Same failure, different outcomes across the two queue types

Suppose a system runs cluster A–B–C, with a classic queue stored on A and a quorum queue with leader on A and followers on B and C.

| Scenario | Classic durable queue on A | Quorum queue with members A, B, C |
| --- | --- | --- |
| A restarts cleanly, disk intact | Unavailable while A is down; queue and properly persisted messages can recover when A returns. | While A is down, B/C keep majority and can elect a new leader; when A returns, it catches up via Raft. |
| A loses power, B/C remain up | Classic queue on A is unavailable until A recovers. | B/C can keep serving after leader election, provided connection and quorum conditions hold. |
| A suffers permanent disk loss | Messages stored only on A risk permanent loss unless backed up elsewhere. | The remaining two replicas keep serving messages confirmed by quorum. |
| B stops, A stays up | Classic queue on A continues operating. | A/C keep majority and can continue operating. |
| Both A and B fail, only C remains | Classic queue on A is unavailable. | C is a minority: cannot make quorum progress on its own. |
| Producer configured to connect only to A, and A stops | Producer loses connection regardless of classic/quorum. | Quorum queue stays alive on B/C, yet producer needs failover/reconnect to surviving nodes. |

**Condition note:** The scenarios above assume replicas are spread across distinct nodes, the cluster is healthy, and data was broker-confirmed per appropriate policies. Never describe failover as "zero-latency": leader election, client reconnect, and retries normally introduce a short pause.

### Distinguishing three levels of fault tolerance

| Mechanism | What problem does it solve best? |
| --- | --- |
| **Durability** | A node restarts and recovers locally persisted data. |
| **Replication + quorum** | Some nodes fail while a surviving majority of replicas keeps managing the queue, avoiding single-copy dependence. |
| **Multi-region Backup/DR** | Recovering from cluster-wide outages, accidental deletion, or major disasters; in-cluster replication does not replace backups and DR plans. |

## 6. Comparing classic durable and quorum queues for design choices

| Criterion | Classic durable queue (RabbitMQ 4.x) | Quorum queue |
| --- | --- | --- |
| Definition & data | Durable when properly declared; persistent messages stored on the queue's hosting node. | Always durable; messages stored and replicated across members. |
| Queue data replication | **No**. | **Yes**, Raft-based. |
| Behavior when hosting node is lost | Queue is unavailable while that node is down. | Can continue while a **majority** of members remains and a leader is elected. |
| Nodes needed for node-failure tolerance | No queue-level HA even on multi-node clusters. | Typically **3 or 5 members across distinct nodes**. |
| Temporary/exclusive queues | Supported per broker features and settings. | Not suitable; quorum queues do not support non-durable/exclusive/auto-delete. |
| Publisher confirm semantics | For persistent messages on durable queues, confirm ties to durable write on target node. | Confirm ties to acceptance by quorum replicas. |
| Specialized features | Suits many common needs, including temporary queues, classic priorities, and familiar policies. | Built-in handling for repeated redeliveries depending on version; supports safer dead-letter options when configured. |
| Cost | Single queue data copy; generally lower replication overhead. | Extra CPU, disk, network, replica management, and leader elections. |
| Best fit | Regenerable queues, lower-criticality messages, or cost/simplicity priority. | Critical business work queues needing data protection across node failures. |

Never infer replication from a queue name like `orders.durable.q` or from `durable=true`. Inspect **`type`**, **member** count, leader/follower nodes, and their health.

## 7. Declaring classic and quorum queues with Spring AMQP

Queue type is a **RabbitMQ broker** choice and does not require replacing `RabbitTemplate` with an AMQP 1.0 client. The examples below continue using **Spring AMQP + RabbitMQ AMQP 0-9-1**.

### 7.1. Dependency and connection

With **Spring Boot 3.x**, standard dependency:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
~~~

Example `application.yml` for a test environment:

~~~yaml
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
~~~

`guest/guest` works only for local RabbitMQ and is typically restricted to loopback connections. In real clusters, use dedicated users/vhosts/secrets, TLS connections, and configure a node list or load-balanced endpoint capable of routing to surviving nodes. **The YAML above does not create a three-node cluster**: deploy a real RabbitMQ cluster to test failover properly.

### 7.2. Explicitly declaring both queue types

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QueueTypeTopology {

    public static final String EXCHANGE = "orders.events";
    public static final String CLASSIC_QUEUE = "orders.classic.q";
    public static final String QUORUM_QUEUE = "orders.quorum.q";
    public static final String CLASSIC_KEY = "orders.classic";
    public static final String QUORUM_KEY = "orders.quorum";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue classicQueue() {
        return QueueBuilder.durable(CLASSIC_QUEUE)
                .withArgument("x-queue-type", "classic")
                .build();
    }

    @Bean
    Queue quorumQueue() {
        return QueueBuilder.durable(QUORUM_QUEUE)
                .withArgument("x-queue-type", "quorum")
                .build();
    }

    @Bean
    Binding classicBinding(
            @Qualifier("classicQueue") Queue queue,
            DirectExchange ordersExchange) {
        return BindingBuilder.bind(queue).to(ordersExchange)
                .with(CLASSIC_KEY);
    }

    @Bean
    Binding quorumBinding(
            @Qualifier("quorumQueue") Queue queue,
            DirectExchange ordersExchange) {
        return BindingBuilder.bind(queue).to(ordersExchange)
                .with(QUORUM_KEY);
    }
}
~~~

When `RabbitAdmin` declares the Spring topology beans, the two queues have **different names** while sharing an exchange. Producers pass `CLASSIC_KEY` or `QUORUM_KEY` to target each queue.

**Why set `x-queue-type` explicitly?** RabbitMQ allows configuring a **default queue type** per virtual host; omitting `x-queue-type` means you should not assume every environment defaults to classic. Explicit queue types also improve code readability and migration audits.

Quorum queues need replicas across multiple nodes for fault tolerance. Simply creating `quorumQueue()` against a single-node RabbitMQ **does not turn it into an HA cluster**. When declaring a quorum queue on a healthy three-node cluster, the broker typically initializes up to three members by default; inspect the actual status in the Management UI/CLI.

If your system specifies an explicit group size:

~~~java
@Bean
Queue quorumOrdersThreeMembers() {
    return QueueBuilder.durable("orders.quorum.three.q")
            .withArgument("x-queue-type", "quorum")
            .withArgument("x-quorum-initial-group-size", 3)
            .build();
}
~~~

This example works when **at least three nodes** are available to host members. `x-quorum-initial-group-size=3` only sets the **desired initial size**; verify the actual running replica count. Altering group size or membership on an existing queue requires operational commands rather than merely editing an argument in code.

### 7.3. Publishing and tracking publisher confirms

~~~java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrdersPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishToQuorum(String eventId) {
        CorrelationData correlation = new CorrelationData(eventId);

        rabbitTemplate.convertAndSend(
                QueueTypeTopology.EXCHANGE,
                QueueTypeTopology.QUORUM_KEY,
                eventId,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                correlation
        );

        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                // Indeterminate outcome: log and reconcile.
                return;
            }
            if (confirm.isAck()) {
                // Broker confirmed publish; does not mean consumer processed it.
            } else {
                // Broker NACK; record reason and handle per policy.
            }
        });
    }
}
~~~

With `mandatory=true`, if a message has no matching target queue, RabbitMQ can **return the message** even though the publisher confirm is an ACK. Combine `RabbitTemplate.ReturnsCallback` or returned-message info on `CorrelationData` (depending on version) when your application must confirm **routing succeeded**.

For the classic durable queue, the publish sample can use `QueueTypeTopology.CLASSIC_KEY`. The key distinction lies in **which target queue guarantees the broker's confirm represents**; you cannot create replication by changing a routing key name.

### 7.4. Consumers still subscribe by queue name

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class QuorumOrdersListener {

    @RabbitListener(queues = QueueTypeTopology.QUORUM_QUEUE)
    public void consume(String eventId) {
        // In a real application:
        // 1. Check eventId via unique constraint.
        // 2. Write business changes and processed marker in the same DB transaction.
        // 3. Return from the method only after processing succeeds.
        System.out.println("Processing order event: " + eventId);
    }
}
~~~

In **Spring listener container** `acknowledge-mode: auto`, the container sends a consumer ACK after the method returns normally. This is **not** broker auto-ack before processing. If the method throws an exception, reject/requeue handling depends on the container, exception type, retry setup, and configuration.

Quorum queues protect message data against node failures, yet **they do not guarantee business side effects execute only once**. If a listener commits to the database and then loses connection before the ACK reaches the broker, the message can be **redelivered**. Thus you still need an **idempotent consumer** keyed by `eventId`.

## 8. Publisher confirm, consumer ACK, and replication are three independent layers

~~~mermaid
sequenceDiagram
    autonumber
    participant P as RabbitTemplate
    participant L as Quorum leader A
    participant F as Follower B
    participant C as @RabbitListener
    P->>L: Publish eventId=evt-1001
    L->>F: Raft replication
    F-->>L: Replica acknowledges
    L-->>P: Publisher confirm ACK once quorum reached
    L->>C: Delivery
    C->>C: Write business state, deduplicate
    C-->>L: Consumer ACK
~~~

| Layer | Who confirms? | What does the signal mean? |
| --- | --- | --- |
| **Publisher confirm** | Broker → producer | Publish was processed by the broker under the queue's guarantees; for quorum queues, that includes majority replica agreement. |
| **Consumer acknowledgement** | Consumer/container → broker | Delivery was acknowledged by the consumer after processing per policy. |
| **DB transaction/idempotency** | Business application | Final data mutations are consistent and safe under message redelivery. |

Common scenarios:

- **Producer has not received confirm**: unclear whether publish succeeded; record uncertain state, reconcile, and retry safely.
- **Publisher confirm ACK received but consumer does not run**: inspect routing/bindings, returned messages, ready/unacknowledged counts, consumer count, and listener logs.
- **Consumer committed DB but lost ACK**: message may be redelivered; deduplication is required.
- **Replicated queue loses two of three members**: no quorum remains to continue processing, even though producer and consumer code are still healthy.

These layers work together to deliver **reliable asynchronous processing**; no single layer can substitute for the others.

## 9. Retry, dead-letter, and transactions with quorum queues

Quorum queues include helpful features for messages redelivered repeatedly, though you must check policies for your **running RabbitMQ version**:

- **Delivery limit / poison message handling**: caps failed redeliveries, reducing the risk of an endlessly requeued bad message. RabbitMQ 4.x defaults and counting details depend on version; verify on your target system.
- **Dead-letter exchange (DLX)**: routes rejected or limit-exceeded messages for investigation when properly configured. Quorum queues support different dead-letter strategies, including **at-least-once** mode when broker configuration requirements are met.
- **Retry with backoff**: avoid endless `basicNack(requeue=true)` in listeners, which creates tight CPU-burning loops. Combine bounded Spring retries, DLX, TTL/delays, or version-supported broker mechanisms.
- **DB and broker do not share one transaction**: a DB commit does not automatically commit a RabbitMQ publish. When events must never be dropped after a DB write, consider a **transactional outbox**.

**Never assume** quorum queues make messages "exactly once." After failover, unacked messages can be redelivered; the application must track business keys/event IDs and enforce duplicate protection.

For example, with event `evt-1001`: a consumer creates a payment record and drops its connection. Upon redelivery, the listener must detect that the event already finished. A processed-events table with a unique constraint, updated in the same transaction as the business mutation, helps preserve correctness.

## 10. You cannot convert classic to quorum just by changing a flag

Queue type is set **when the queue is declared**. If `orders.classic.q` already exists with `x-queue-type=classic`, changing Spring code to:

~~~java
QueueBuilder.durable("orders.classic.q")
        .withArgument("x-queue-type", "quorum")
        .build();
~~~

**Does not turn the existing queue into a quorum queue.** The broker will report inequivalent declaration parameters, typically `PRECONDITION_FAILED`. Some versions offer settings relaxing queue-type checks during redeclaration, yet even then that **does not convert the contents and storage engine** of an existing queue.

### Controlled migration steps

1. **Inventory** queue name, vhost, type, ready/unacknowledged counts, producers/consumers, bindings, and retry/DLX policies.
2. **Create a new quorum queue** with a new name (e.g., `orders.quorum.q`) and dedicated topology; verify member count, leader, and followers.
3. **Prepare producers/consumers** for the new path, verifying feature compatibility, publisher confirms, consumer acks, and idempotency.
4. **Shift traffic in a controlled way**, deciding when producers stop sending to the old queue; account for potential business duplicates if dual-publishing.
5. **Drain or safely migrate the backlog** from the old queue; reconcile message counts/IDs and business state.
6. **Test failover** with multiple healthy members and verify clients reconnect to surviving nodes; only then decommission the old queue.

Never delete a production queue without reconciling data merely to silence `PRECONDITION_FAILED`. And do not assume giving the new queue the same routing key is enough: check **target queues**, **vhosts**, **bindings**, and **old in-flight data**.

## 11. Observing queue types and running replicas

### 11.1. RabbitMQ Management UI

When inspecting a queue, distinguish:

| Field / metric | What to verify |
| --- | --- |
| **Type** | `classic` or `quorum`? Never infer from name or `durable`. |
| **Durable** | Does the queue survive restarts? This is not a replication factor. |
| **Leader / members** | For quorum queues, which node is leader? Are followers spread across distinct nodes? |
| **Members online** | Is a majority of members healthy so progress can continue? |
| **Messages ready** | How many messages are waiting for consumers? |
| **Messages unacknowledged** | How many deliveries have not yet been ACKed by consumers? |
| **Publish confirm latency / errors** | Are producers receiving steady confirms, or experiencing timeouts/NACKs? |
| **DLQ / redelivery** | Are failing messages landing in a DLQ or redelivering excessively? |

### 11.2. Example CLI commands on a RabbitMQ host

~~~bash
# List queues, queue types, durable flags, and arguments in vhost "/".
rabbitmqctl list_queues -p / name type durable arguments

# Inspect leader/members of a quorum queue.
rabbitmq-queues quorum_status -p / orders.quorum.q

# View RabbitMQ nodes in the cluster.
rabbitmq-diagnostics cluster_status

# Check whether stopping the current node would break quorum.
rabbitmq-diagnostics check_if_node_is_quorum_critical
~~~

Run these commands in an environment with RabbitMQ admin privileges. CLI options can vary across RabbitMQ releases; check `--help` on your target host. Even if the CLI shows `durable=true`, only seeing **type=quorum** alongside actual healthy members proves the queue is replicated.

Also watch **disk free space, memory alarms, network partitions, and member sync speed**. When the broker or network is under pressure, failover can take longer and publisher confirms may slow down.

## 12. Hands-on lab: three nodes and two queues

This lab requires a **three-node RabbitMQ cluster A, B, C in a development environment**, sharing one vhost and appropriate credentials. Never perform node-stop drills in production.

| Step | Action | What to verify |
| --- | --- | --- |
| 1 | Declare `orders.classic.q` and `orders.quorum.q` using the Spring config in section 7. | Management UI displays two **distinct types**; both show `durable=true`. |
| 2 | Check membership of `orders.quorum.q`. | **3 members across 3 distinct nodes**; note which node is currently leader. |
| 3 | Publish messages with `eventId` to each queue with publisher confirms enabled. | Confirms arrive and consumers receive/ACK; log correlation IDs. |
| 4 | Stop consumers and publish more messages to each queue. | Ready counts rise; pausing consumers does not make durable queues disappear. |
| 5 | Identify the node hosting the classic queue and the quorum leader node; stop that node in test. | The classic queue on that node becomes unavailable. The quorum queue keeps B/C majority and can elect a new leader. |
| 6 | Fail over producers/consumers to surviving nodes if the old connection dropped. | Quorum queue publish/consume resumes after recovery; note leader election delay. |
| 7 | Restart the stopped node with disk data intact. | Classic queue can recover; quorum member rejoins and syncs. |
| 8 | In an isolated lab, test losing two quorum members. | With 1/3 left, quorum is lost; the quorum queue cannot accept/commit normally. |
| 9 | Verify duplicate-event handling after reconnects and redeliveries. | Listeners use event IDs to avoid applying side effects twice. |

**Mandatory check before declaring the experiment a success:** Are producers actually configured with **more than one node or a failover endpoint**? A quorum queue surviving on the broker does no good if the application only knows the address of the dead node.

### Result log template

~~~text
RabbitMQ version:
Cluster nodes:
Classic queue: name / type / host node / durable:
Quorum queue: name / type / leader / followers / members online:
Event ID:
Publisher confirm before failure:
Node stopped:
Classic queue behavior:
Quorum queue behavior:
Publisher reconnect / confirm after failover:
Consumer ack / redelivery after failover:
Outstanding messages and final business state:
~~~

Record timestamps and message counts before and after each fault. To assess data safety accurately, check **confirmed messages**, rather than glancing at a single snapshot queue count.

## 13. Self-check questions

**Question 1.** Queue `orders.q` has `durable=true` and `x-queue-type=classic` on a three-node cluster. When the node hosting its data stops, will the two remaining nodes automatically serve messages in that queue?

**Answer:** No. Classic queues in RabbitMQ 4.x do not replicate messages; having multiple nodes in a cluster does not make a classic queue replicated.

**Question 2.** Can a classic durable queue recover after its node restarts?

**Answer:** Yes, if persisted data on that node remains intact; actual message recovery also depends on delivery mode, publisher confirms, and disk state at failure time.

**Question 3.** A quorum queue has three replicas A/B/C. A is lost while B/C can communicate. Can the queue keep operating?

**Answer:** Yes, because B/C hold a **2/3 majority** and can elect a new leader; clients still need connectivity to available nodes.

**Question 4.** A three-replica quorum queue has only C remaining. Should it keep accepting new writes on C to maximize availability?

**Answer:** No. C alone is **1/3**, lacking a majority; Raft consensus does not allow a minority to commit safely.

**Question 5.** A producer receives a confirm ACK for a message sent to a quorum queue. Does that mean the listener already updated the database?

**Answer:** No. Publisher confirm reflects broker-side publish handling under quorum semantics; consumer acknowledgement and business transactions are separate stages.

**Question 6.** To turn a classic queue into a quorum queue, can you simply add `x-queue-type=quorum` to the declaration with the same name?

**Answer:** No. Queue types cannot be converted in place by redeclaring; execute a controlled topology and backlog migration.

## 14. References

- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): classic queues, storage traits, and lack of classic queue replication since RabbitMQ 4.0.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft, replication, quorum majority, features, and limits.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue durability, queue types, clusters, and lifecycle.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): differences between clustering, queue replication, recovery, and node failures.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): confirmation semantics across publishing and consuming.
- [RabbitMQ — Classic Queue Mirroring (legacy)](https://www.rabbitmq.com/docs/3.13/ha): historical docs for the feature removed in RabbitMQ 4.0.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `QueueBuilder`, `RabbitTemplate`, `@RabbitListener`, and confirm/error handling.

In a **Spring AMQP** architecture with RabbitMQ, a **classic queue with `durable=true`** can recover on a node whose data remains intact, yet **that does not mean the queue is replicated across nodes**. **Quorum queues** add replication and resilience to node failures while a majority of members survives. Reliable asynchronous systems combine queue-type selection with publisher confirms, consumer acknowledgements, proper routing, retries/dead-lettering, idempotency, application transactions, and replica health monitoring.
