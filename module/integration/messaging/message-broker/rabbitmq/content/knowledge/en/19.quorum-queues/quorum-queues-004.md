# Declaring Quorum Queues and Choosing the Number of Replicas in RabbitMQ

## 1. Scenario: Why Can a Queue in a Cluster Still Be Unsafe?

A Java application sends `OrderPaid` events to the RabbitMQ exchange `orders.events.x` with routing key `order.paid`; a Spring AMQP consumer reads from `orders.paid.q`, updates the database, and ACKs. The operations team deployed a **five-node RabbitMQ cluster** and assumed messages automatically have five replicas. However, **a five-node cluster does not mean every queue has five replicas**: queue type, quorum member count chosen at creation, and member placement determine fault tolerance.

For critical business workflows, a **quorum queue** is a queue type that uses the Raft consensus algorithm to maintain a **replicated log** across multiple members: one leader and followers. The broker can commit changes requiring quorum only when a **majority of members** participate. This differs from a classic queue with a single data copy, and also differs from simply adding nodes to a cluster and assuming every queue is replicated across them.

```mermaid
flowchart LR
    P["Java publisher<br/>persistent message + confirms"] --> X{"orders.events.x<br/>direct/topic exchange"}
    X -->|"order.paid"| L[("Quorum member: LEADER<br/>node-a")]
    L <-->|"Raft replication"| F1[("FOLLOWER<br/>node-b")]
    L <-->|"Raft replication"| F2[("FOLLOWER<br/>node-c")]
    L -->|"When quorum confirms commit"| PC["Publisher confirm ACK"]
    L --> C["Spring AMQP consumer<br/>manual/business ACK"]
    C --> DB[("Business database")]
```

**Diagram note:** The publisher sends to an **exchange**; RabbitMQ routes the message to the queue and does not require clients to use a different API to target the leader directly. The diagram simplifies internal flows to explain replication. Publisher confirms and consumer ACKs **are different**: confirms indicate the broker accepted the publish per queue semantics, while consumer ACKs indicate a delivery was processed; neither proves a business database commit if the application ACKs at the wrong time.

### Learning Objectives

Learners will be able to:

1. Declare a quorum queue using `x-queue-type=quorum` in RabbitMQ Java Client, Spring AMQP, or Management UI.
2. Distinguish **cluster size**, **initial quorum group size**, **actual members**, **online members**, leader, and followers.
3. Calculate quorum majority, tolerated member failures, and evaluate node/availability zone (AZ) outage incidents.
4. Choose **three or five members** based on availability, storage, latency, and failure-domain needs rather than blindly raising replica counts.
5. Understand that `x-quorum-initial-group-size` only controls **initial size**; ongoing membership requires dedicated operational commands.
6. Combine publisher confirms, mandatory returns, durable/persistent messages, post-commit consumer ACKs, and idempotency.
7. Test failover, inspect quorum status, manage membership during scaling/node replacement, and recognize majority-loss risks.

This lesson belongs to the **Quorum queue** chapter in the RabbitMQ integration module, supporting Java/Spring AMQP asynchronous messaging systems with exchanges, queues, bindings, routing, retries, dead-lettering, load limiting, security, and cluster operations.

## 2. What a Quorum Queue Is — and Is Not

### 2.1. A Queue with a Replicated Log

A quorum queue consists of multiple **members**; each member is placed on a **different RabbitMQ node**. In Raft, the leader receives and coordinates operations, maintains the log, and replicates to followers. Committing requires agreement from a majority of members consistent with the log state.

Quorum queues are designed to provide **data safety and availability when some nodes fail**, at a trade-off: reads and writes incur extra disk, network, and consensus overhead. They typically fit critical business events, but are not the right choice for every queue type or workload.

| Property | Classic Queue | Quorum Queue | Stream |
|---|---|---|---|
| Typical purpose | General work queue, flexible workloads | Work queue prioritizing replicated data safety | Append-only log, replay/large history |
| Replication | No default Raft replication like quorum | **Raft replicated members** | Replicated stream with dedicated retention/offsets |
| Acknowledgement | Consumer ACK and publisher confirms | Yes, **crucial to obtain data-safety semantics** | Offset/consumer model different from classic queues |
| Queue lifecycle | Can be transient/exclusive depending on config | **Durable, non-exclusive**, not for temporary queues | Durable log/stream semantics |
| Survives single-node failure | Depends on queue/storage/architecture | **Yes, while majority of members remains** | Depends on stream replica config/leader |
| Cost | Can be lower for a single copy | Higher storage/network/consensus cost | Optimized for long history/replay |
| DB transactions | Not automatically atomic with DB | **Not automatically atomic with DB** | Not automatically atomic with DB |

Classic **mirrored queues** in RabbitMQ 3.x were an older mechanism distinct from quorum queues; they were removed in RabbitMQ 4.0. Never describe adding replicas to a quorum queue as re-enabling classic mirroring.

### 2.2. Quorum Is Not a "Messages Can Never Be Lost" Mode

Suppose an app runs:

```java
channel.basicPublish(exchange, key, null, bytes);
// No publisher confirms, no evaluation of publish outcome.
```

If the connection drops, the publisher cannot assert the broker received or committed the message. Having three or five queue members **does not compensate** for missing publisher confirms on the client. Similarly, if a consumer uses auto-ack and crashes before writing to the database, a quorum queue **cannot redeliver** a message the broker already considers ACKed.

A safer chain:

```text
Publisher: durable topology + persistent message
  → publish with confirm mode + mandatory returns
  → wait/correlate broker confirm, retry UNKNOWN with same event ID

Quorum queue:
  → leader/followers, majority commit
  → deliver to consumer

Consumer:
  → business transaction + idempotent inbox
  → COMMIT
  → basic.ack on matching delivery/channel
```

**Exactly-once business effects** do not appear just from changing the queue type. Publisher retries and consumer redeliveries can still create duplicates. Use event IDs, business operation keys, transactional inbox/outbox, and domain reconciliation.

### 2.3. When to Consider Another Queue Type

Quorum queues are a poor fit when:

- The queue only lives a few seconds tied to a connection lifecycle (`exclusive`/temporary).
- The application creates/deletes thousands of queues per minute, causing excessive metadata/member churn.
- Ultra-low latency matters more than replicated data safety and the business accepts message loss.
- Very long log retention or offset-based replay across many readers is needed; **RabbitMQ streams** may fit better.
- You only run a single RabbitMQ node: a one-member quorum queue **does not automatically give high availability**, even though its queue type is quorum.

Queue type decisions must be driven by **semantics and SLAs**, not merely by the words "quorum" or "durable."

## 3. Replica Count, Majority, and Tolerated Failures

### 3.1. Majority Formula

With `N` **configured members in the same quorum queue**, the minimum members needed for a majority is:

\[
Q = \left\lfloor\frac{N}{2}\right\rfloor+1.
\]

The number of members that can go down **simultaneously** while retaining majority is:

\[
F = N-Q = \left\lfloor\frac{N-1}{2}\right\rfloor.
\]

This represents **member/node failures** assuming remaining members can communicate with each other, leader election completes, and no other resource failures occur. It is **not** an arbitrary cluster-wide failure count or a per-message latency promise.

| Members `N` | Majority `Q` | Max `F` Members Lost While Keeping Quorum | Practical Assessment |
|---:|---:|---:|---|
| 1 | 1 | 0 | No HA; still a one-member quorum queue |
| 2 | 2 | 0 | Costs two copies yet tolerates zero member failures |
| 3 | 2 | 1 | **Good practical default for many workloads** |
| 4 | 3 | 1 | Tolerates no more faults than N=3 while costing an extra member |
| 5 | 3 | 2 | Suitable when tolerating two independent failures is required |
| 6 | 4 | 2 | Does not increase fault budget over N=5 |
| 7 | 4 | 3 | High cost; consider only when truly necessary |

**Reason for preferring odd numbers:** `N=3` and `N=4` both tolerate at most **one** member failure; `N=5` and `N=6` both tolerate **two**. Adding an even member raises cost without increasing tolerated failures. That does not make even numbers mathematically invalid; they are simply usually inefficient for fault tolerance.

### 3.2. Three Members Differ from Three Nodes in the Cluster

```text
Cluster: node-a, node-b, node-c, node-d, node-e
Queue q-orders: 3 members = node-a, node-c, node-e
Queue q-payments: 5 members = node-a..node-e
```

If `node-b` stops, `q-orders` loses **zero** members; `q-payments` loses one member. If `node-c` and `node-e` stop together, `q-orders` drops to one of three → **loses quorum**, while `q-payments` still has three of five → **keeps quorum** if the remaining members can communicate.

Thus a dashboard reading **cluster: 4/5 nodes online** is not enough to evaluate each queue. Check **each queue's actual member list, online members, and leader**.

### 3.3. Quorum Prioritizes Safety First and Rejects Writes Without Majority

When most members cannot communicate due to node failures or network partitions:

```mermaid
flowchart TD
    L["Quorum queue: 3 members"] --> P{"Are >= 2 members<br/>communicating for majority?"}
    P -->|Yes| W["Valid leader, continue writes/confirms<br/>after election and catch-up"]
    P -->|No| S["Cannot commit writes requiring quorum<br/>and queue may be unavailable"]
    S --> R["Restore node/network or<br/>appropriate recovery runbook"]
```

You cannot fix a missing majority by arbitrarily creating a leader on the minority side and continuing commits; doing so defeats split-brain protection. Quorum queues favor **consistency/data safety over always accepting writes** during partitions.

### 3.4. Fault Tolerance Does Not Guarantee Surviving an Entire Availability Zone

Suppose `q-orders` has three members, all running on three VMs in the **same AZ**. An AZ outage wipes out all three members; despite `N=3`, the queue **does not survive**.

To survive an AZ outage with three members, ensure those three members actually reside in **independent failure domains** as needed, e.g., one member per AZ. RabbitMQ cannot turn three VMs sharing the same power supply into three separate failure domains.

## 4. Choosing Three or Five Members Based on Real Requirements

### 4.1. Questions Before Choosing Group Size

Before setting `x-quorum-initial-group-size`, answer:

1. **How many simultaneous member failures** must be tolerated before losing write quorum?
2. Across **how many AZs/racks/physical hosts** do nodes live, and which failures are correlated?
3. What are the availability/latency SLOs and tolerated write unavailability during maintenance?
4. What are publish/s rates, p95/p99 message sizes, total queue backlog bytes, and retention?
5. How many nodes does the cluster have, and is capacity sufficient for one member/node and balanced leaders?
6. Does inter-node networking have stable RTT/bandwidth for log replication?
7. Does the team have runbooks for grow/shrink membership, leader failover, disks, backups, and incident response?

### 4.2. Practical Decision Table

| Condition | Usually Sensible Starting Choice | Must Verify |
|---|---|---|
| Single-node lab | 1 member **just to learn the API** | No HA, not valid failover evidence |
| Three-node cluster / tolerate one node failure | **3 members** | Leader/followers spread across three nodes; majority=2 |
| Five-node cluster / queue only needs 1-failure tolerance | **3 members** may suffice | Placement prevents one domain failure from taking 2/3 |
| Must tolerate two independent member failures | **5 members** | Five nodes/failure domains and sufficient capacity exist |
| Four/six-node cluster | Typically choose **3 or 5 members** per SLA | Do not assume group size must equal cluster size |
| Must survive losing an entire AZ | Choose member count **and placement** across AZs | Any single AZ outage must leave a majority |
| Thousands of small, low-latency queues | Check classic/stream/workload design | Cost of quorum replica/leader count |
| Critical financial/inventory events | 3/5 + confirms/ACK/idempotency | Quorum does not replace DB transactions |

**Three is not a universal rule.** A three-node cluster in a single rack still carries shared risk; a poorly placed five-node cluster can lose quorum on one AZ outage. Replica count and physical topology must be designed together.

### 4.3. Three-AZ Distribution Example

Hypothetical example: a six-node cluster, two nodes per AZ.

```mermaid
flowchart LR
    subgraph AZ1["AZ-1"]
      A1["node-a1"]
      A2["node-a2"]
    end
    subgraph AZ2["AZ-2"]
      B1["node-b1"]
      B2["node-b2"]
    end
    subgraph AZ3["AZ-3"]
      C1["node-c1"]
      C2["node-c2"]
    end
    Q["q-orders (3 members)"] -.-> A1
    Q -.-> B1
    Q -.-> C1
```

With one-member-per-AZ placement, losing one AZ leaves **two of three** members and allows electing a new leader. If three members accidentally land on `node-a1, node-a2, node-b1`, losing AZ-1 leaves only one of three → **loses quorum**, even though AZ-2 and AZ-3 remain up.

Do not assume one-member-per-AZ placement simply because the cluster runs on Kubernetes or pods have node anti-affinity. Verify **actual membership**; in RabbitMQ versions supporting **AZ-aware member placement**, configure node tags/policies and still verify after declaration.

### 4.4. Why Not Increase Every Queue to Seven Members?

With large payloads, growing group size from 3 to 7 multiplies replication traffic, queue member processes, disk footprint, network overhead, and tail latency risk. Adding members **does not double consumer read speed** and can make recovery/catch-up much heavier.

RabbitMQ docs recommend small/odd group sizes for most use cases and warn about overhead at very large member counts. If an application needs heavy multi-reader replay or massive backlogs, revisit **queue-per-task vs. stream/log architecture** rather than inflating quorum replicas.

## 5. Two Optional Arguments That Govern Initial Declaration

### 5.1. `x-queue-type = quorum`

To create a quorum queue via AMQP 0-9-1, declare the queue with argument:

```text
x-queue-type = quorum
```

This sets the **queue type at declaration time**. You cannot turn an existing classic queue holding data into a quorum queue simply by calling `queueDeclare` again or changing a policy. If a queue of the same name already exists with incompatible type/arguments, declaring may receive `PRECONDITION_FAILED` and close the channel.

**DQT note — Default Queue Type:** Some deployments configure a default queue type per vhost, and modern RabbitMQ versions enforce property-equivalence checks when `x-queue-type` is omitted/different. For learning materials and applications needing explicit topology, **declare the type explicitly** and verify it on the broker; do not rely on a default that might change across vhosts or after migrations.

### 5.2. `x-quorum-initial-group-size = 3 | 5`

This argument specifies the **initial number of members** the broker uses when forming the quorum group:

```text
x-quorum-initial-group-size = 3
```

The value is a positive integer not exceeding the number of configured nodes in the cluster. Common optimal choices are **3 or 5**. Each member is placed on a **distinct RabbitMQ node** — never two replicas of the same quorum queue on one node.

When a cluster lacks enough nodes or online nodes at declaration time, group creation follows RabbitMQ version limits and cluster state. Never assume "passing parameter 5" guarantees **all five replicas are immediately online and synchronized**. Declare once the cluster is stable, then run `quorum_status` to verify.

### 5.3. Default Group Size Has Changed Across Versions

A common source of confusion:

| Documentation Scope | When `x-quorum-initial-group-size` Is Omitted |
|---|---|
| RabbitMQ 3.13 docs (historical) | Documented default **up to 5 replicas** |
| RabbitMQ 4.1/4.2 and modern 4.x docs | Documented default **3 members** |
| Any real deployment | **Check version, config, and actual membership**; never rely on memory |

Therefore, **specify 3 or 5 explicitly** for topologies needing controlled replication. If an app relies on defaults, document in the runbook that actual membership must be verified post-deploy.

References: [Current RabbitMQ Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) and [3.13 Quorum Queues docs](https://www.rabbitmq.com/docs/3.13/quorum-queues).

### 5.4. Properties That Must Match Quorum Queues

Quorum queues are durable and **do not support** exclusive/transient/auto-delete semantics used by temporary queues. When declaring via Java Client:

```java
channel.queueDeclare(
    "orders.paid.qq",
    true,   // durable
    false,  // exclusive
    false,  // autoDelete
    Map.of(
        "x-queue-type", "quorum",
        "x-quorum-initial-group-size", 3
    )
);
```

Setting `exclusive=true` or `autoDelete=true` while expecting a replicated queue tied to a connection lifecycle is a queue-type design mistake. Server-named queues, temporary RPC reply-to queues, and per-request callback replies typically require a different architecture.

### 5.5. Initial Group Size Differs from Later Membership

Once a queue exists:

- `x-quorum-initial-group-size` is **not** a "resize" knob on subsequent redeclarations.
- Adding a node to the cluster **does not automatically** place replicas of existing quorum queues on the new node.
- Changing member count uses **membership management operations** provided by RabbitMQ, requiring existing quorum.
- After adding/deleting members, verify leader/followers, online/catch-up, and quorum status — not just the configured count.

**Warning:** Never run `queueDelete` and recreate with a new group size on a queue holding business data. Deleting a queue is destructive and can drop unprocessed events.

## 6. Declaring via Management UI and Topology Contract

### 6.1. Lab Environment

Assume a **three-node** cluster with a lab vhost `/qq-lab`:

```text
rabbit@lab-a
rabbit@lab-b
rabbit@lab-c
```

Names are illustrative. Ensure all nodes are healthy, joined in the cluster, and the user has `configure`, `write`, and `read` permissions. RabbitMQ Management UI is typically at `http://localhost:15672` when enabled, though real deployments may use HTTPS and custom endpoints.

### 6.2. Steps to Declare the Queue

1. Navigate to the lab vhost and **Queues and Streams** / **Add a new queue** (UI labels vary by version).
2. Enter name `lab.qq.orders.paid`, **Durable**.
3. Select **Type: Quorum** from the queue type dropdown.
4. Where the UI accepts optional arguments, add `x-quorum-initial-group-size` as **integer = 3**.
5. Create the queue and verify type `quorum` and topology arguments on its detail page.
6. Inspect **leader and membership/replica status** on the queue page; if the UI lacks detail, use `rabbitmq-queues quorum_status`.
7. Declare direct exchange `lab.qq.orders.x` and binding `order.paid → lab.qq.orders.paid`.

**Creating a queue does not automatically bind it to a custom exchange.** Publishing to `lab.qq.orders.x` without a binding produces `basic.return` with `mandatory=true`, or silently drops unroutable messages when mandatory is off.

### 6.3. Corresponding Topology

```mermaid
flowchart LR
    P["Producer"] -->|"routing key: order.paid"| X{"lab.qq.orders.x<br/>direct"}
    X -->|"binding order.paid"| Q[("lab.qq.orders.paid<br/>type=quorum<br/>members=3")]
    Q --> C["Consumer manual ACK"]
    C --> DB[("Business database")]
```

Exchanges can be `direct`, `topic`, or `fanout` per the routing contract. **Quorum queue is a queue type**, not a new exchange type; routing is still governed by exchanges and bindings.

### 6.4. Inspecting via CLI on the Lab Cluster

```bash
# List queues with broker/version-supported fields.
rabbitmqctl list_queues -p /qq-lab name type durable messages_ready

# Quorum status of the specific queue.
rabbitmq-queues quorum_status --vhost /qq-lab lab.qq.orders.paid
```

Compare **actual members, leader, online/offline, and Raft status** against expectations. `rabbitmq-queues` is an administrative CLI run locally or from a privileged ops environment, not something a Java consumer runs at production startup.

If output diverges from expectations, never blindly delete the queue or force-promote a minority member. Check node list/cluster status, RabbitMQ version, bootstrap conditions, logs, and membership operations before intervening.

## 7. Java RabbitMQ Client: Declaration and Publisher Confirms Example

### 7.1. Dependencies and Setup

Written for **Java 17+, RabbitMQ Java Client 5.x**. Prepare a three-node cluster, lab vhost, and `RABBITMQ_URI` environment variable (credentials externalized from code).

For Java Client, `ConnectionFactory.setUri` takes a URI like:

```text
amqp://<user>:<password>@rabbitmq-lab.example:5672/%2Fqq-lab
```

This is a **placeholder**, not real credentials. For real deployments, prefer TLS `amqps`, CA/hostname verification, and secret managers; never commit passwords to Git or logs.

### 7.2. Complete Java Program (Single-Message Lab)

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class QuorumQueueDeclareLab {
    static final String EXCHANGE = "lab.qq.orders.x";
    static final String QUEUE = "lab.qq.orders.paid";
    static final String ROUTING = "order.paid";

    static void topology(Channel admin) throws Exception {
        admin.exchangeDeclare(
            EXCHANGE, BuiltinExchangeType.DIRECT, true
        );

        admin.queueDeclare(
            QUEUE,
            true, false, false, // durable, non-exclusive, no auto-delete
            Map.of(
                "x-queue-type", "quorum",
                "x-quorum-initial-group-size", 3
            )
        );
        admin.queueBind(QUEUE, EXCHANGE, ROUTING);
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_URI");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);
        // Lab: disable automatic recovery to observe failure windows.
        factory.setAutomaticRecoveryEnabled(false);

        try (Connection conn =
                 factory.newConnection("quorum-declare-lab");
             Channel admin = conn.createChannel();
             Channel publisher = conn.createChannel();
             Channel consumer = conn.createChannel()) {

            topology(admin);

            publisher.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);
            // Lab publishes only one message in-flight.
            publisher.addReturnListener(
                ret -> returned.set(true)
            );

            CountDownLatch done = new CountDownLatch(1);
            consumer.basicQos(5); // per-consumer QoS
            String consumerTag = consumer.basicConsume(
                QUEUE, false, // consumer manual acknowledgements
                (tag, delivery) -> {
                    long deliveryTag =
                        delivery.getEnvelope().getDeliveryTag();
                    String payload = new String(
                        delivery.getBody(),
                        StandardCharsets.UTF_8
                    );
                    try {
                        // LAB: simulate business success.
                        // Production: DB transaction + inbox,
                        // COMMIT before basicAck.
                        System.out.println("RECEIVED " + payload);
                        consumer.basicAck(deliveryTag, false);
                        done.countDown();
                    } catch (Exception failure) {
                        // Do not ACK when business outcome is uncertain.
                        // Production needs supervisor/bounded retry.
                        System.err.println(
                            "Consumer processing error: " + failure
                        );
                    }
                },
                tag -> { }
            );

            String eventId = "evt-" + UUID.randomUUID();
            String body = "OrderPaid|" + eventId;
            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("text/plain")
                    .deliveryMode(2) // persistent message
                    .build();

            returned.set(false);
            publisher.basicPublish(
                EXCHANGE, ROUTING, true, props,
                body.getBytes(StandardCharsets.UTF_8)
            );
            publisher.waitForConfirmsOrDie(10_000);
            if (returned.get()) {
                throw new IllegalStateException(
                    "Publish confirmed but unroutable to any queue"
                );
            }
            System.out.println("CONFIRMED " + eventId);

            if (!done.await(20, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Timed out waiting for consumer; check quorum/route"
                );
            }
            consumer.basicCancel(consumerTag);
            System.out.println("SUCCESS: one delivery was ACKed");
        }
    }
}
```

### 7.3. Why Does the Code Explicitly Check Both Confirms and Returns?

A publisher confirm ACK indicates the broker handled the publish per the semantics of the routed queues. For a quorum queue, confirmation is issued once a **majority of replicas have accepted/confirmed** the message to the leader. However, if the exchange **routes to no queue**, the broker can still confirm the publish; with `mandatory=true`, it emits `basic.return` before the confirm.

Therefore:

```text
confirm ACK + no basic.return => broker accepted publish and routed
confirm ACK + basic.return    => UNROUTABLE, do not treat as business success
confirm NACK                  => broker rejected publish
confirm timeout / conn lost   => UNKNOWN, reconcile/retry with same eventId
```

`AtomicBoolean returned` works only for **a single in-flight message awaiting confirm at a time** in this lab. With concurrent async in-flight publishes, track sequence numbers, publish attempt IDs or `CorrelationData`, and correlate return and confirm callbacks properly. Never share one global boolean across thousands of messages on a channel.

### 7.4. Consumer ACK After Business Commit

In the demo callback, the work is `println`, so immediate ACK only verifies **wiring**. Production must do:

```java
// Business service PSEUDOCODE:
var result = inboxService.applyOnce(event); // DB COMMIT done
channel.basicAck(deliveryTag, false);        // after COMMIT
```

If the consumer's database commits and then the ACK is lost over the network, RabbitMQ may redeliver the message. **Quorum queues do not eliminate duplicate deliveries**. Use a transactional inbox keyed on `eventId`, unique business operation IDs, and idempotent logic; never use `redelivered` as proof of DB state.

## 8. Spring AMQP: Declaring Quorum Queues and Initial Member Count

### 8.1. Configuring a Queue with `QueueBuilder`

Spring AMQP supports `QueueBuilder.durable(...).quorum()`. Combine `.withArgument` to set the group size explicitly:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuorumOrderTopology {
    public static final String EXCHANGE = "lab.qq.orders.x";
    public static final String QUEUE = "lab.qq.orders.paid";
    public static final String KEY = "order.paid";

    @Bean
    public Declarables quorumDeclarables() {
        DirectExchange exchange =
            new DirectExchange(EXCHANGE, true, false);

        Queue queue = QueueBuilder.durable(QUEUE)
            .quorum()
            .withArgument("x-quorum-initial-group-size", 3)
            .build();

        return new Declarables(
            exchange,
            queue,
            BindingBuilder.bind(queue).to(exchange).with(KEY)
        );
    }
}
```

This Java code requires the Spring AMQP dependency and `RabbitAdmin`/topology provisioning per your application. If a classic queue with the same name or incompatible arguments already exists, Spring will encounter a declaration failure. **Do not enable auto-redeclaration hoping it converts classic to quorum without migration.**

### 8.2. Publisher Confirms and Returns in Spring Boot

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2
```

Here, `acknowledge-mode: auto` is **Spring container AUTO**: the container ACKs after the listener executes successfully. It is **not** AMQP `autoAck=true` (where the broker ACKs upon delivery).

For the publisher:

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class QuorumOrderPublisher {
    private final RabbitTemplate template;

    public QuorumOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void send(byte[] payload, String eventId)
        throws Exception {
        CorrelationData correlation =
            new CorrelationData(UUID.randomUUID().toString());

        template.convertAndSend(
            QuorumOrderTopology.EXCHANGE,
            QuorumOrderTopology.KEY,
            payload,
            msg -> {
                msg.getMessageProperties().setMessageId(eventId);
                msg.getMessageProperties().setDeliveryMode(
                    org.springframework.amqp.core.MessageDeliveryMode.PERSISTENT
                );
                return msg;
            },
            correlation
        );

        CorrelationData.Confirm confirm =
            correlation.getFuture().get(10, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Broker NACK: " + confirm.getReason()
            );
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                "No queue routed: mandatory return"
            );
        }
    }
}
```

Here, `CorrelationData` carries a **publish attempt ID**, while `eventId` remains constant across retries. If the publisher confirm times out, do not conclude the message missed the broker; an **UNKNOWN state** requires retrying/reconciling with the same business event ID and downstream idempotency. Do not call `getFuture().get` for long waits directly on an AMQP consumer channel holding many Unacked messages without bounded concurrency design.

### 8.3. Listener Synchronized with a Transactional Service

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class QuorumOrderListener {
    private final OrderBusinessService business;

    public QuorumOrderListener(OrderBusinessService business) {
        this.business = business;
    }

    @RabbitListener(queues = QuorumOrderTopology.QUEUE)
    public void handle(Message msg) {
        String eventId =
            msg.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing event ID");
        }
        String body = new String(
            msg.getBody(), StandardCharsets.UTF_8
        );
        // @Transactional app service:
        // INSERT inbox + UPDATE business + COMMIT before returning.
        business.applyOnce(eventId, body);
        // Spring container AUTO ACKs when listener returns normally.
    }
}
```

`OrderBusinessService` is an **application service you must implement**, not a built-in RabbitMQ/Spring class. It needs schema validation, business operation ID/tenant ownership verification, transactional inbox, DB commit, and bounded retries. With `AcknowledgeMode.MANUAL`, the listener must explicitly call `basicAck` **after commit** instead of relying on AUTO.

### 8.4. `prefetch` Is Not Replica Count

Three independent concepts:

```text
quorum group size = 3       → number of members replicating the queue
Spring concurrency = 2     → number of registered listener consumers
prefetch = 10              → max unacked deliveries per consumer
```

A three-member queue **does not** require three consumers, nor does it mean three messages automatically execute concurrently. Consumers can connect to any suitable node while the broker leader coordinates the queue internally.

## 9. Leader, Followers, and Cluster Member Placement

### 9.1. What Is Chosen at Declaration Time?

When the cluster node count is **greater than** the group size, RabbitMQ chooses a **subset of nodes** to host members. In versions without AZ-aware placement enabled, default selection is not topology-aware: multiple members can land in the same AZ even when the cluster spans multiple AZs.

The leader is one of the quorum queue's members; applications cannot "pin the leader" by connecting TCP directly to a preferred node. Initial leader placement can be influenced by **queue leader locator**:

- `client-local`: prefers the node to which the declaring client is connected (default in many versions).
- `balanced`: attempts to spread initial leaders across nodes according to version-specific logic.

Configure via broker config/policy where available and verify actual distribution. **Leader locator only influences initial leader selection**; it does not keep the leader from moving on failover, nor does it control member placement.

### 9.2. Leader Locator Policy Example

```bash
# Illustrative on LAB VHOST ONLY; verify policy precedence/version.
rabbitmqctl set_policy -p /qq-lab qq-leaders '^lab[.]qq[.]' \
  '{"queue-leader-locator":"balanced"}' --apply-to queues
```

If all deployment clients connect through `node-a`, `client-local` can pile quorum queue leaders onto `node-a`, causing CPU/disk/network hotspots. `balanced` helps for newly declared queues, but **does not move existing leaders**; `rabbitmq-queues rebalance` serves that role and requires an operational runbook.

### 9.3. Availability-Zone-Aware Placement in Supported Versions

Starting in RabbitMQ **4.4**, **member placement via node tags** helps distribute members across zones. For example, each node carries a tag matching its AZ:

```text
# rabbitmq.conf on AZ-1 nodes:
node_tags.az = az1

# AZ-2:
node_tags.az = az2

# AZ-3:
node_tags.az = az3
```

To use the `az` tag as the placement dimension, current documentation describes setting:

```text
quorum_queue.member_placement_tag = az
```

or the corresponding `member-placement-tag` policy:

```bash
# Only on RabbitMQ versions supporting this feature.
rabbitmqctl set_policy -p /qq-lab qq-az '^lab[.]qq[.]' \
  '{"member-placement-tag":"az"}' --apply-to queues
```

**Verify version, full node tagging, policy priority, and actual membership.** If tags are missing on nodes or misconfigured, the broker can fall back to default placement; never assume adding a policy guarantees cross-AZ HA. On older versions, manage topology/placement through explicit member management and infrastructure placement.

### 9.4. Leader Distribution and Member Distribution Are Two Different Problems

| Issue | Signal | Tool / Remediation |
|---|---|---|
| Leader hotspot | Many queue leaders on one node | Queue leader locator, `rabbitmq-queues rebalance` |
| Members in same AZ | Losing one AZ loses quorum | AZ-aware placement if supported, controlled `add_member`/`delete_member` |
| Quorum group smaller than SLA | 3 members tolerate 1 fault, need 2 faults | Expand group to 5 via membership operations |
| New node holds zero replicas | Cluster grew, yet queue members stayed constant | `add_member` / `grow` |
| Offline/lagging replica | Member behind or down | Restore node/replication, watch `quorum_status` |

**Rebalancing leaders does not change which nodes host replicas.** If a queue's members all sit in the same failure domain, moving the leader within that set **does not** fix placement.

## 10. Managing Member Count After Queue Creation

### 10.1. RabbitMQ CLI Commands for Membership

Per [RabbitMQ quorum queue docs](https://www.rabbitmq.com/docs/quorum-queues) and [rabbitmq-queues manual](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8):

```bash
# Inspect current queue:
rabbitmq-queues quorum_status --vhost /qq-lab lab.qq.orders.paid

# Add ONE member on a node already in the cluster:
rabbitmq-queues add_member --vhost /qq-lab \
  lab.qq.orders.paid rabbit@lab-d

# Remove ONE member off a node being migrated away from:
rabbitmq-queues delete_member --vhost /qq-lab \
  lab.qq.orders.paid rabbit@lab-d

# Add members to multiple queues within filtered scope:
rabbitmq-queues grow rabbit@lab-d all \
  --vhost-pattern '^/qq-lab$' \
  --queue-pattern '^lab[.]qq[.]'

# Rebalance leaders after observing load/topology:
rabbitmq-queues rebalance
```

These commands are **runbook examples**; do not run them in production without a change plan and authorization. Node names must match Erlang node names; adding/removing members requires **available quorum** because membership changes are Raft state transitions.

### 10.2. Controlled Scaling from Three to Five Members

Suppose the queue currently has:

```text
current group = [node-a, node-b, node-c] (3/3 online)
target group  = [node-a, node-b, node-c, node-d, node-e] (5 members)
```

Procedure:

1. Join `node-d` and `node-e` to the **cluster** via your clustering procedure, verifying healthy network/disk/alarms.
2. Verify `quorum_status` shows the queue has **3 healthy members and a stable leader**.
3. `add_member ... node-d`; wait for replica creation/catch-up and verify membership.
4. `add_member ... node-e`; continue waiting/verifying leader and online members.
5. Once **5 healthy members** exist, verify majority=3 and fault budget=2 in authorized tests.
6. Update dashboards, capacity runbooks, AZ placement, and maintenance plans.

**During the intermediate 4-member state**, majority is 3: it still tolerates only one failure, same as 3 members. Do not stop another node to "test 5-member two-fault tolerance" until the five-member group is complete and synced per broker status.

### 10.3. When Replacing an Old Node

If `node-b` is being permanently retired:

1. Check current member group and quorum health.
2. Prepare new node `node-d`, verifying it joined the cluster in the appropriate failure domain.
3. Add the new member while quorum remains intact; wait for catch-up.
4. Only then remove the member on the old node and re-verify quorum status.
5. Finally decommission the old node per maintenance schedule.

This is far safer than "shut down the old node first and hope the queue makes a replica on the new node." **Adding a cluster node does not auto-add a queue member**; `forget_cluster_node` affects membership yet should not be the default migration method when planned replacement is possible.

### 10.4. When Quorum Is Already Lost

If a three-member queue has only one online member left:

- Do not use `add_member`/leader rebalance as a default way to "invent a new majority" without quorum.
- Prioritize recovering the old nodes/network so a **majority of existing members** can communicate.
- Inspect Raft logs, disks, cluster alarms, node objects, and version.
- For permanent member loss, execute an **authorized disaster recovery procedure** assessing data loss/split-brain; never force-reset blindly.

Restoring "a queue answering requests" by bypassing safety checks can sacrifice confirmed data or create diverging state branches. Runbooks must prioritize **data safety** over reopening traffic quickly during Raft partition incidents.

## 11. What Happens When a Leader or Follower Fails?

### 11.1. Follower Failure While Majority Remains

Example three-member queue:

```text
node-a: LEADER   ONLINE
node-b: FOLLOWER ONLINE
node-c: FOLLOWER OFFLINE
```

Two of three remain online and connected; **majority holds**. The queue can continue processing quorum writes; the missing replica must catch up once `node-c` returns. This **does not** mean three up-to-date copies exist right now; while one member is offline, **remaining safety margin is zero**.

If `node-b` also fails before `node-c` returns, only one of three remains → quorum lost. Thus an offline-member alert on a three-member queue is an **actionable event**, not "still running, ignore it."

### 11.2. Leader Failure While Two Followers Remain

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant A as Node A - Leader
    participant B as Node B - Follower
    participant C as Node C - Follower
    P->>A: Publish message
    A->>B: Replicate log
    A->>C: Replicate log
    Note over A: A fails
    B->>C: Raft election while quorum holds
    C-->>B: Vote / election response
    Note over B,C: One member becomes valid leader
    P->>B: Retry/recover publish when connection restores
```

During leader failover, publishing/consuming may **pause briefly**; clients need retries and connection recovery with backoff. If a publisher loses a confirm during failover, the broker may or may not have committed the message. The publisher state is **UNKNOWN** — never assume the message was lost.

Producers should retain a **stable `eventId`** across attempts, and consumers must be idempotent. Quorum replication protects confirmed data **provided a majority of data-bearing members are not permanently lost**, but does not make an unconfirmed publish guaranteed safe.

### 11.3. Network Partition: Minority Cannot Commit on Behalf of Majority

Suppose a partition:

```text
Partition A: node-a (1 member)
Partition B: node-b, node-c (2 members)
```

Partition A has only 1/3 and cannot commit quorum changes; side B can elect a leader if no valid leader exists there. A client connected to `node-a` still holds a TCP connection to a broker node, yet that **does not** mean the queue has a leader serving publishes/consumes.

At the application layer:

- Set timeouts on publisher confirms and classify UNKNOWN.
- Monitor queue leader/majority, cluster partitions, and consumer cancellations.
- Never ACK consumers before the business transaction commits.
- Never force-reset to recreate a same-named queue on a minority/split cluster.

### 11.4. Quorum Does Not Equal Zero Downtime

Availability depends on leader election time, client reconnects, networking, queue catch-up, disk I/O, broker alarms, exchange routing health, and application readiness. **Having a surviving majority is only a necessary condition**, not a promise of 0 ms interruption or zero publish timeouts.

When designing SLOs:

```text
RPO of confirmed publishes (within quorum assumptions)
  differs from
RTO for leader election, reconnects, and producer/consumer recovery
```

Quorum queues prioritize committed data. If a payment system needs fast failover, measure actual end-to-end recovery across clients, brokers, DNS/load balancers, and transaction retries.

## 12. How Member Count Affects Capacity, Latency, and Operations

### 12.1. Replicating Data and Logs Increases Footprint

A simple **lower-bound** estimate:

\[
Storage_{payload}\approx BacklogBytes\times NumberOfMembers.
\]

For example, a queue holding **2 GiB of pending payload**:

- Three members require roughly **6 GiB of replicated payload**.
- Five members require roughly **10 GiB of replicated payload**.

This is **not** actual disk usage: quorum queues also store log/metadata, indexes, replication state, segment files, compaction overhead, WAL/journals, broker/OS overhead, and unacked/dead-letter state. Measure on staging and reserve disk headroom for catch-up.

### 12.2. Replication Traffic Scales with Followers

A three-member queue has two followers; a five-member queue has four followers. The leader must send more log entries over the network, and followers must process/persist them. This increases CPU, disk throughput, network bandwidth, and latency — especially with high cross-AZ RTT.

Contributing factors:

- Actual message rate and bytes/s, not just message count.
- p50/p95/p99 message sizes.
- Batch publishing and in-flight confirms.
- Raft quorum commit latency, disk sync, and queue leader location.
- Consumer ACK/NACK/redelivery rates, backlog, and TTL/dead-letter workload.
- Total **quorum queues × members per queue**, not just broker node count.

### 12.3. Adding Replicas Does Not Scale Single-Queue Throughput

If one queue must process 100,000 events/s (hypothetical), growing from 3 to 5 **does not** give five leaders consuming data in parallel; a single queue still has one leader coordinating log state.

To scale:

- Shard workloads across **multiple queues/shards with consistent routing keys** if business ordering permits.
- Distribute queue leaders evenly to avoid overloading CPU/disk on one node.
- Tune producer batching/confirm windows, consumer concurrency/prefetch, and database capacity.
- For high append-only/replay throughput, compare RabbitMQ streams.
- Measure end-to-end p95/p99 latency and business commit rate rather than broker CPU alone.

### 12.4. Trade-Off Table

| Design | Resilience to Member Failures | Cost | Best Fit |
|---|---|---|---|
| 1 member | Tolerates zero node failures | Lower | Single-node lab, not HA |
| 3 members | Tolerates one member failure | Moderate | Most production workloads |
| 5 members | Tolerates two member failures | Higher: extra replicas/traffic | SLAs requiring two-failure tolerance |
| 7 members | Tolerates three member failures | Very high, heavier recovery/catch-up | Only when SLA/tests prove necessary |

**Never use more replicas to compensate for missing backups or audits.** Corrupted/invalid data and accidental deletes replicate across all members too. Quorum replication **does not replace** backups, outboxes, monitoring, database transactions, or access control.

### 12.5. Failure Domains and Cross-AZ Cost

Placing one member per AZ across three AZs survives an AZ outage, yet lengthens cross-zone network paths compared to colocation in one AZ. Design must balance:

```text
Availability goal
  ↔ latency budget
  ↔ network cost/bandwidth
  ↔ member placement and majority survival
```

A cluster spread across **two AZs** cannot automatically survive losing whichever AZ goes down if that AZ holds a majority of members. For instance, three members split 2+1: losing the two-member AZ leaves one of three, breaking quorum. Surviving either AZ outage requires changing the **failure domain / quorum architecture**, not merely increasing group size across two AZs.

## 13. Quorum Queues and Other Related Policies

### 13.1. Delivery Limit Guards Against Poison Messages, Not Replica Count

In RabbitMQ **4.0+**, docs specify a **default quorum delivery limit of 20**; 3.x may have no equivalent default limit. Counting delivery attempts differs across RabbitMQ versions/protocols and `basic.nack`/`basic.reject`/connection-loss behaviors, so verify your version.

Policy example:

```bash
# LAB QUEUES ONLY; verify target queue type/version.
rabbitmqctl set_policy -p /qq-lab qq-delivery '^lab[.]qq[.]' \
  '{"delivery-limit":10}' --apply-to quorum_queues
```

This limit **does not** replace business `maxAttempts` if a handler calls DB/APIs multiple times in **one delivery**, or if events circulate through DLX/republish or operator redrives. For payments, still use an operation ledger and provider reconciliation.

### 13.2. DLX on Quorum Queues and At-Least-Once Dead-Lettering

Quorum queues can dead-letter messages on reject, expiry, delivery-limit, or queue-length policies as configured. To avoid silently dropping poison messages, configure a **terminal DLQ** with an appropriate binding and retention.

```mermaid
flowchart LR
    Q[("Quorum work queue")] -->|"reject / delivery-limit"| DX{"Dead-letter exchange"}
    DX --> D[("Terminal DLQ")]
    D --> R["Manual review / bounded replay"]
```

**Default dead-letter republishing does not guarantee at-least-once** if the target fails to accept. RabbitMQ supports **at-least-once dead-lettering on quorum sources** when prerequisites hold, typically:

- Source queue type `quorum`.
- `dead-letter-strategy=at-least-once`.
- `overflow=reject-publish` (instead of `drop-head`).
- Valid `dead-letter-exchange` and routing.
- Supporting RabbitMQ version/feature flags/target topology.

```bash
# LAB OPTION; DO NOT apply blindly to production clusters.
rabbitmqctl set_policy -p /qq-lab qq-reliable-dlx \
  '^lab[.]qq[.]orders[.]paid$' \
  '{"dead-letter-exchange":"lab.qq.dead.x", "dead-letter-strategy":"at-least-once", "overflow":"reject-publish"}' \
  --apply-to quorum_queues
```

If the DLX target is missing or lacks quorum, the source can hold **pending dead letters**, raising queue resource usage. **Duplicates** can occur on internal republish. Thus **at-least-once DLX does not equal exactly-once**. Verify targets, metrics, limits, and runbooks when changing policies.

### 13.3. Queue Length Limits and Storage Alarms

Queue length / bytes limits can trigger overflow or reject new publishes. When publishers send critical events, distinguish:

```text
Broker has quorum, yet disk alarm active
  → Publishers may be blocked/throttled

Queue full and overflow=reject-publish
  → Broker rejects new publishes per semantics

DLX target unavailable
  → Dead-letter pipeline affected
```

**Healthy member count does not prevent disks from filling up.** A replicated queue cluster can become unavailable/blocked if all nodes approach full disk. When sizing group count, leave headroom for backlogs, replica catch-up, and pending dead letters.

### 13.4. Global QoS Must Not Be Used with Quorum Queues

Quorum queues **do not support channel-wide global QoS prefetch** via `basicQos(prefetch, true)`. Use **per-consumer prefetch**, e.g.:

```java
channel.basicQos(20);       // per-consumer, non-global
// channel.basicQos(20, true); // DO NOT use for quorum queues
```

Some clients/frameworks expose `globalQos`/prefetch settings; verify they do not turn on global QoS when consuming from quorum queues. Queue replica count and QoS prefetch are independent.

### 13.5. Single Active Consumer When Ordering Is Needed

If business logic needs **one active consumer at a time** on a queue:

```java
channel.queueDeclare(
    "lab.qq.serial.work", true, false, false,
    Map.of(
        "x-queue-type", "quorum",
        "x-quorum-initial-group-size", 3,
        "x-single-active-consumer", true
    )
);
```

`x-single-active-consumer` keeps one consumer active and others on standby, yet does not solve every business ordering case when:

- Consumers requeue/retry via another queue.
- Publishers emit multiple events for an aggregate out of version order.
- Consumers run asynchronous tasks and commit out of order.
- Publisher duplicates/redeliveries occur after connection failures.

Therefore, enforce an **`aggregateVersion`/business guard** where ordering matters. Never confuse "single leader of a quorum queue" with "single active business consumer."

### 13.6. Only Certain Optional Arguments Can Be Changed via Policy

Policy keys such as TTL, delivery-limit, dead-letter exchange, queue length, and overflow can be managed via RabbitMQ policies depending on queue type/version. However, **queue type** and **initial group size** are declaration decisions — not keys for user policies to convert classic to quorum or resize membership automatically.

To change member count on a queue holding data, use `add_member`/`delete_member` and verify cluster state; to change queue type, plan a **topology/message migration** instead of redeclaring in place.

## 14. Migrating from Classic to Quorum Queues with Data

### 14.1. Why Not Redeclare with the Same Name?

An existing `classic` queue is a resource holding data, consumers, and bindings. Running:

```java
// WRONG if the name belongs to an existing classic queue:
channel.queueDeclare(
    "orders.paid.q", true, false, false,
    Map.of("x-queue-type", "quorum")
);
```

is not a migration command; the broker may return `PRECONDITION_FAILED`. Changing queue type requires a **new queue** and a **traffic/message cutover plan**. Never delete the old queue to redeclare immediately unless data obligations are verified clear and authorized.

### 14.2. High-Level Migration Workflow

```mermaid
flowchart TD
    A[("Old classic queue")] --> C["Assess backlog / consumers / bindings"]
    C --> N[("New quorum queue<br/>new name, explicit group size")]
    N --> V["Verify members, quorum, DLX, confirms"]
    V --> P["Shift publishers/routing in a controlled way"]
    P --> D["Drain/migrate old messages<br/>bounded confirms + ACK"]
    D --> S["Switch consumers to new queue"]
    S --> M["Reconcile duplicates/gaps/business state"]
    M --> END["Decommission old queue only after sign-off"]
```

This is a conceptual sequence; exact cutover ordering of producers, consumers, and drain depends on **ordering, downtime, dual-delivery, and downtime budget** goals. If strict FIFO/business order is required, pause sources or cut over by aggregate/version to prevent old and new queues processing concurrently out of order.

### 14.3. Moving Messages Requires a Safe Handoff

A worker migrating messages from classic to quorum must never do:

```text
ACK old delivery
  → publish to new quorum queue
```

Crashing after the old ACK and before the new publish loses the message. A safer pattern:

```text
Read old delivery (manual ACK)
  → publish message to new exchange/queue
  → publisher confirms + mandatory return check
  → ACK old delivery
```

This pattern has a **crash window that can duplicate** if the new publish succeeds and the old ACK is lost. Therefore, preserve `eventId`/business operation IDs and downstream idempotency. At large scale, use Shovel/Stream migration tools or an application cutover with bounded rates and monitoring; never assume RabbitMQ provides an atomic move across queue types.

### 14.4. What to Reconcile Before Deleting the Old Queue

- Total events/operation IDs sent, confirmed, consumed, redelivered, parked.
- Old Ready/Unacked/DLQ depth and message age.
- New quorum group membership, majority/leader health, publish confirm latency.
- Consumer business commits/inbox duplicates and ordering gaps.
- Bindings, policies, TTL/delivery-limit, queue length, DLX, and permissions properly applied.
- Rollback plan: if falling back to the old queue, can publisher routing and consumer subscriptions revert without losing or duplicating operations?

A classic queue screen showing `Ready=0` **does not prove** all business effects finished. There may still be Unacked messages, DLQ items, downstream work, or messages lost during a faulty handoff.

## 15. Production Design: Security, Operational Permissions, and Membership Changes

### 15.1. Separating Application and Operator Roles

Consumers usually only need **read** access on a queue and channel acknowledgements. Publishers usually only need **write** access to an exchange. Topology provisioning needs **configure** rights on exchanges/queues/bindings. Cluster/quorum membership administration is a **far more privileged** operational capability than normal messaging.

| Component | Required Permissions / Duties | Must Not Do |
|---|---|---|
| Java publisher | Publish to allowed exchange/vhost, confirms, mandatory returns | Create/delete quorum members per publish |
| Spring consumer | Consume queue, validate tenant, ACK after DB commit | Call `queueDelete` on application errors |
| Deployment topology job | Declare version-controlled exchanges/queues/bindings | Auto-redeclare classic as quorum while data exists |
| SRE/cluster operator | `quorum_status`, maintenance, member add/remove, alarms | Force-reset minority or shrink without verifying majority |
| DLQ reviewer | Review, controlled audited replay | Bulk replay without preserving event IDs/idempotency |

Applications should use environment/vhost-specific credentials, TLS, secret rotation, and least-privilege permissions. Never grant membership admin rights to every application pod just because it declares a queue once.

### 15.2. Membership Changes Are Risk-Bearing Operations

Before every `add_member`, `delete_member`, `grow`, or `shrink`:

1. Inspect queue `quorum_status`, actual members, leader, and online/catch-up status.
2. Check node alarms, free disk, CPU, inter-node connectivity, and AZ/rack placement.
3. Compute majority **before, during, and after the change**. Never take multiple nodes down simultaneously.
4. Confirm whether the intent is higher fault tolerance or relocating placement to another node.
5. Verify backups/outbox/idempotency and the business recovery plan.
6. Execute step-by-step while watching metrics, leader elections, and publisher confirm latency.
7. Verify final member count and failure domains, recording audit change ID and rollback plan.

Never schedule "drain nodes A and B simultaneously" when both are **2 of 3** members of critical queues. Other cluster nodes may keep running while affected queues lose quorum.

### 15.3. Before Restarting a Node, Verify Whether It Is Quorum-Critical

RabbitMQ provides a health check tool:

```bash
# Run in managed broker environment before maintenance.
rabbitmq-queues check_if_node_is_quorum_critical
```

It reports whether the inspected node is critical. If the node is the last live member keeping queues at majority, stopping it can cause those queues to lose quorum. Also check per-queue membership and any already-offline nodes; never treat a single exit code as a complete maintenance plan.

### 15.4. PII, Tenants, and Message Identity

Quorum replication creates **multiple copies of sensitive data** across nodes and mounted disks. Use platform encryption at rest, TLS for client/broker and inter-node traffic, strict OS/filesystem permissions, encrypted backups, and clear retention policies.

RabbitMQ routing delivers messages to the right queue, yet **does not authenticate business tenant ownership**. Consumers must validate tenant identity/authorization and use business operation IDs to prevent duplicate side effects on retries. Never log credentials, JWTs, payment card data, or full message bodies just to debug failover.

## 16. Controlled Practice: Verifying Three and Five Members Yourself

### 16.1. Lab Rules

Run only on a **dedicated lab RabbitMQ cluster** where stopping nodes is permitted. Never perform fault injection on production or shared brokers. Prepare:

- Three healthy nodes `rabbit@lab-a`, `rabbit@lab-b`, `rabbit@lab-c`; add `rabbit@lab-d/e` for five-member exercises.
- Dedicated vhost `/qq-lab` and appropriately scoped user.
- Management UI, `rabbitmq-queues`/diagnostics CLI, and Java/Spring AMQP clients.
- An event publisher using confirms and returns; a consumer using manual ACK after lab work.
- Verification tracking message IDs and business state, not just `Ready`.

Before stopping/starting nodes, verify the cluster is fully synced and **back up test configs/data as needed**. Never use force reset or forget-node casually to "simulate" an outage.

### 16.2. Test A — Declare a Three-Member Quorum Queue

1. Ensure the cluster has three healthy nodes.
2. Run Java `QuorumQueueDeclareLab` or use Management UI to create `lab.qq.orders.paid` with `x-queue-type=quorum`, `x-quorum-initial-group-size=3`.
3. Run:

```bash
rabbitmq-queues quorum_status --vhost /qq-lab lab.qq.orders.paid
```

4. Verify queue type, one leader, two followers, and members on three distinct nodes.
5. Publish a persistent message with publisher confirms and consume with manual ACK.

**Expected:** The queue has three members, majority=2. If actual group size is not three or a member is offline, **do not report the HA test as passed** just because one message was consumed.

### 16.3. Test B — Declare a Single-Member Quorum Queue for Comparison

On the lab cluster, create a **brand-new queue** `lab.qq.single`:

```java
channel.queueDeclare(
    "lab.qq.single", true, false, false,
    Map.of(
        "x-queue-type", "quorum",
        "x-quorum-initial-group-size", 1
    )
);
```

After verifying one member, stop **the exact node hosting that member** in the lab. The queue has zero online members left for quorum; there is zero HA merely from having type `quorum`. Restore the node and inspect quorum status.

**Expected:** `N=1` tolerates `F=0`. This is a counterexample to "switching to quorum queues always protects against node failure."

### 16.4. Test C — Losing One Follower of a Three-Member Queue

1. Check leader and followers via `quorum_status`.
2. In the lab, stop **one follower**.
3. Ensure the remaining two members are healthy and connected.
4. Publish new messages with confirms and consume/ACK them.
5. Observe online members, confirm latency, and queue health.
6. Restore the follower and watch it catch up before the next test.

**Expected:** Majority=2 holds, so the queue continues operating. However, while the follower is offline, tolerance for **any further fault is exhausted**. Catch-up duration depends on backlog/logs and I/O.

### 16.5. Test D — Losing the Leader While Two Followers Remain

1. Before the test, have the publisher send a stream of publishes with event IDs and confirms (bounded in-flight).
2. Stop the **current leader** of the three-member queue in the lab.
3. Observe the election of a new leader between the remaining two members.
4. Observe connection recovery, publisher confirm timeouts/UNKNOWNs, and consumer cancellations/re-registrations.
5. Retry UNKNOWN publishes with the **same event IDs** and verify consumer idempotency.

**Expected:** A brief failover interruption may occur; once a valid new leader is elected and the queue stabilizes, publishing/consuming recover. Do not claim all in-flight publishes either committed or rolled back; classify strictly by actual confirms.

### 16.6. Test E — Losing Majority in a Three-Member Queue

Only when permitted on the lab cluster:

1. Stop two nodes **hosting two members** of the queue.
2. Keep one member online.
3. Attempt to publish with a short confirm timeout and backoff; observe failures/UNKNOWNs.
4. Never use force reset or try to elect a minority leader.
5. Restore enough members, wait for quorum/leader health, then let applications recover.

**Expected:** One of three **lacks a majority**, so the queue cannot commit quorum writes. Never treat an open TCP connection to the lone surviving node as proof the queue is available.

### 16.7. Test F — Five Members Surviving Two Independent Failures

1. Expand the lab cluster to at least five nodes.
2. Create a **new queue** `lab.qq.five` with `x-quorum-initial-group-size=5`, or grow a three-member queue per runbook.
3. Verify five members across five nodes.
4. In the lab, stop one and then a second member sequentially, checking remaining healthy members each time.
5. Verify publisher confirms, leader, and consumer recovery.
6. Fully restore before running another test.

**Expected:** 3/5 members retain a majority, so the queue continues after failover. Down to 2/5 loses quorum. **Never intentionally stop three production nodes** to prove the math.

### 16.8. Test G — Five-Node Cluster, Yet Queue Has Only Three Members

1. Build a healthy five-node cluster.
2. Create a **new queue** with `x-quorum-initial-group-size=3`.
3. Inspect `quorum_status`: the queue has **three** members, and the remaining **two** cluster nodes do not automatically hold a replica.
4. Stop a node **not hosting a member**, and compare against stopping a **member node**.

**Expected:** Stopping a non-member node does not remove a quorum member of the queue. **Cluster node count ≠ queue member count**. Hosting node sets can differ across queues.

### 16.9. Test H — Adding a New Node Does Not Auto-Grow Membership

1. Create a three-member queue on a three-node cluster.
2. Join `node-d` to the cluster.
3. Inspect `quorum_status` **before** `add_member`.
4. Run in the lab:

```bash
rabbitmq-queues add_member --vhost /qq-lab \
  lab.qq.orders.paid rabbit@lab-d
```

5. Observe the queue becomes four members with new quorum=3; consider also adding `node-e` to reach five members.
6. Do not conclude four members already tolerate two failures; four still tolerate only **one**.

**Expected:** Adding a cluster node does not auto-replicate the queue; membership changes must be managed.

### 16.10. Test I — Poor AZ Placement of Quorum Members

Simulate a cluster spanning three AZs where a three-member queue sits **two in one AZ, one in another**. Calculate on paper:

```text
AZ-1 = 2 members
AZ-2 = 1 member
AZ-3 = 0 members
```

Losing AZ-1 leaves one of three → loses quorum. If your RabbitMQ version supports AZ-aware placement, configure node tags and `member-placement-tag`, create a **new lab queue**, and verify one member per AZ.

**Expected:** Same group size yet **different** AZ-loss tolerance due to placement. Never assume pod anti-affinity automatically guarantees proper member distribution.

### 16.11. Test J — Changing `x-queue-type` or Initial Size via Redeclare

1. Create `lab.qq.declare.test` as a quorum queue with size=3.
2. On a **separate lab connection/channel**, try redeclaring the same name as classic or with incompatible arguments.
3. Observe `PRECONDITION_FAILED` when the broker enforces property equivalence.
4. Open a **new channel** and verify the original queue remains intact with its original type/membership.

**Expected:** Redeclaring neither migrates nor resizes. In versions with DQT/property-equivalence relaxations, behavior when omitting type may vary, yet **actual type never changes in-place**. Verify using Management UI/CLI.

### 16.12. Results Recording Table

| Test | What to Verify | Expected Result |
|---|---|---|
| A | Declare 3 members, route/confirm/ACK | Majority=2, type=quorum |
| B | Declare 1 member, lose hosting node | No HA |
| C | Lose follower of 3 | 2/3 remain, continues if healthy |
| D | Lose leader of 3 | Elects leader, brief recovery gap/UNKNOWN |
| E | Lose two members of 3 | 1/3 remain → loses quorum |
| F | 5 members lose two | 3/5 remain → keeps quorum |
| G | Cluster 5, queue 3 | Two nodes hold no queue replica |
| H | Join node then `add_member` | Membership does not auto-grow |
| I | Members concentrated in one AZ | Can lose quorum on AZ outage |
| J | Redeclare different type/size | Not a migration path |

**Observation principle:** Combine `quorum_status` with publisher confirm outcomes, queue metrics, and business idempotency results. A chart showing `messages_ready=0` could mean consumers succeeded, the queue is unavailable, messages were dead-lettered, or they never routed; never rely on queue depth alone as HA proof.

## 17. Observability and Runbooks for Quorum Queues on a Cluster

### 17.1. Monitoring Cluster and Queue Simultaneously

| Layer | Signals / States to Monitor | Reason |
|---|---|---|
| Cluster | Nodes online, network partitions, alarms | A queue may lack majority even while other nodes stay up |
| Queue membership | Actual members, online members, leader, Raft status | Determine majority and member-hosting node failures |
| Replication | Follower catch-up/lag, leader transitions | Detect slow recovery after node loss |
| Storage | Free disk, I/O, queue bytes, log state | Replication and backlogs have heavy storage cost |
| Flow control | `connection.blocked`, publisher confirm latency | Broker resource pressure slows/causes UNKNOWNs |
| Consumers | Ready, Unacked, delivery/ACK/NACK/redelivery | Distinguish queued messages from business processing |
| Failures | Delivery-limit exceeded, dead-letter count, terminal DLQ age | Poison messages and data-loss risks |
| Application | Business commit latency, inbox duplicates, outbox pending | Prove end-to-end correctness |
| Topology | Queue type, group size, per-AZ placement, bindings | Ensure deployed topology matches runbook |

Exact Prometheus/exporter metric names vary across RabbitMQ versions and plugins. Never assume a metric named `quorum_member_online` exists out of the box everywhere; use appropriate Management API/CLI and dashboards. Distinguish **configured members** from **online/caught-up members**.

### 17.2. Simple Risk Identification Table

| Queue | Configured | Online | Majority | Can Continue Quorum Writes? |
|---|---:|---:|---:|---|
| `q-pay` | 3 | 3 | 2 | Yes |
| `q-pay` | 3 | 2 | 2 | Yes if both members communicate and leader is valid |
| `q-pay` | 3 | 1 | 2 | No |
| `q-audit` | 5 | 4 | 3 | Yes if reachable |
| `q-audit` | 5 | 3 | 3 | Yes if reachable |
| `q-audit` | 5 | 2 | 3 | No |

"Yes" rows represent **theoretical quorum conditions**, not guarantees against disk alarms, consumer timeouts, or config/routing errors. If members are online yet partitioned apart, raw `online=N` alone cannot prove commit ability.

### 17.3. Runbook When a Member Goes Offline

1. Identify queue name/vhost and hosting nodes from `quorum_status`.
2. Compute **remaining online / configured** and majority; flag any queue now at `F=0` remaining budget.
3. Inspect node logs, DNS, inter-node Erlang distribution connectivity, TLS/certs if enabled, and disk/memory alarms.
4. If majority remains: hold off risky maintenance, avoid stopping other nodes, and restore the offline member.
5. Watch follower catch-up, leader health, and publisher confirm latency once the node returns.
6. Verify publisher-confirmed events and business processing metrics, not just that the queue leader is online.
7. If the node failed permanently, plan **member replacement** per Section 10 while quorum remains available.

Never delete an offline member casually if doing so reduces safety or discards log data needed for recovery. Check version/tooling and business recovery obligations first.

### 17.4. Runbook When Majority Is Lost

1. **Halt destructive actions:** no purging/deleting/resetting the queue, no forcing a minority leader.
2. Check which nodes are missing and whether they can be restarted or network repaired.
3. Prioritize restoring the old majority so consensus can resume.
4. Keep publisher outbox `PENDING/UNKNOWN`; never blindly ACK or drop events on timeout.
5. Pause/rate-limit application retries to avoid a publish storm when quorum returns.
6. If data-bearing nodes are permanently lost, follow approved disaster recovery, assess data loss and invariants, and consult version-specific RabbitMQ docs.
7. Post-recovery, reconcile publisher confirms, consumer commits, duplicates, and DLQs — not just queue length.

If the cluster elects a new leader while producer apps keep hitting an unrecovered old endpoint, operations will still fail; verify client load balancing, heartbeats, reconnection, and channel recovery. Queue health and app health are **two separate measurements**.

### 17.5. Runbook Before Stopping a Node for Maintenance

```text
PRE-CHECK:
  - which quorum members does the node to restart host?
  - is any queue currently at minimum online majority?
  - can remaining members communicate and stay healthy?
  - is disk/log replication catch-up headroom sufficient?
  - do publishers/consumers have retry/backoff/idempotency?

MAINTENANCE:
  - operate on one node at a time per plan
  - monitor leader changes, confirms, queue status
  - halt rollout if any queue approaches losing majority

POST-CHECK:
  - node/member online, catch-up complete
  - queue leader and bindings operational
  - producer confirms and consumer business commits recovered
  - no unexpected DLQ/duplicate spikes
```

For a three-member quorum queue, if one member is already offline, restarting **another member** drops the queue to one of three. Maintenance controllers must never decide based purely on generic `clusterNodesHealthy >= 2` without knowing queue memberships on those nodes.

### 17.6. Runbook to Move 3 → 5 Members for a New SLA

1. Justify why the new SLA requires tolerating **two independent faults**, not just because "five sounds better."
2. Verify the cluster has **five nodes** across proper physical topology, disks, and bandwidth.
3. Estimate additional storage/traffic/lag and list target queues to expand.
4. Use `add_member` one node at a time or tightly scoped `grow`.
5. After each step, verify quorum status and app latency.
6. Ensure the group reaches five healthy members with valid placement before updating operational expectations.
7. Never change `x-quorum-initial-group-size` in source expecting an existing queue to expand automatically.

### 17.7. Event Logging Without Exposing Sensitive Data

Logs should capture queue/vhost, node, membership change ID, leader switch timestamp, publisher attempt ID, suitably masked event ID, confirm outcome, and business operation reference. **Never log full message payloads** containing personal or payment data to public dashboards just to measure quorum.

Avoid high-cardinality metric labels holding individual eventIds or userIds; use access-controlled structured logs/traces alongside low-cardinality aggregated metrics like service, queue group, node/AZ, and failure category.

## 18. Common Misconceptions

| Misconception | Accurate Distinction |
|---|---|
| "Five-node cluster means every queue has five replicas." | Quorum group size is **per queue**; it may still be three members |
| "`durable=true` means the queue replicates across nodes." | Durable ≠ Raft replication; must set `x-queue-type=quorum` |
| "A one-member quorum queue provides high availability." | N=1 tolerates 0 member failures |
| "Two replicas tolerate one node failure." | N=2 requires majority=2; losing one loses quorum |
| "Four replicas tolerate two failures." | N=4 requires majority=3; tolerates only one failure |
| "Seven replicas are always better than three in every way." | Fault budget grows, but replication/storage/latency/catch-up costs grow too |
| "Replica = broker node = AZ." | Multiple nodes can share an AZ/rack; place across failure domains |
| "Cluster has three healthy nodes, so queues cannot lose quorum." | Specific queue members may be offline or in another partition |
| "Joining a new cluster node auto-gives queues a new replica." | Membership requires `add_member`/`grow` or configured reconciliation |
| "Changing `x-quorum-initial-group-size` in Java and redeploying resizes the queue." | Argument is for **initial declare**, does not resize existing members |
| "Change `x-queue-type` from classic to quorum via policy." | Queue type is fixed at creation; requires a new queue and migration |
| "Rebalancing leaders moves members across AZs." | Leader placement and member placement are two separate concerns |
| "Publisher `basicPublish` returning means message is safe." | Requires publisher confirms and checking returns/routing |
| "Confirm ACK means the consumer committed the database." | Confirm is broker publish; consumer/business ACK is independent |
| "Quorum queues never redeliver messages." | Lost ACKs/consumer crashes still cause redeliveries |
| "Losing one follower with N=3 needs no alert." | Still runs, yet zero spare failure budget remains |
| "When quorum is lost, just force a leader on the surviving node." | Breaks consistency; requires restoring quorum / disaster recovery plan |
| "Quorum queues support exclusive/transient RPC temp queues like classic." | Quorum is durable, non-exclusive, not for temporary queues |
| "`basicQos(prefetch,true)` always works." | Global QoS is not supported on quorum queues |
| "Quorum replicates data so no DLQ is needed." | Poison messages, retry budgets, and dead-letter safety are still needed |
| "More replicas linearly increases consumer speed." | One queue still has one leader/consensus; throughput does not scale linearly with members |
| "Quorum queue means surviving any AZ outage." | Must verify **members per AZ** and surviving majority |

### 18.1. Three Quick Self-Check Questions Before Production

1. If nodes A and B stop simultaneously, **which specific quorum queues** will lose majority? Answer from member lists, not cluster node count.
2. When a publisher times out during leader failover, how does the app preserve `eventId` and where do consumers block duplicates?
3. If an existing classic queue holds 10 million messages, what migration path will you use and how will you control ACKs, confirms, and ordering before deleting the old queue?

If you cannot answer with concrete topology, code, and runbooks, changing group size to five has not yet proven the system is safe.

## 19. Self-Assessment: Scenarios, Answers, and Architecture Exercises

### 19.1. Questions with Answers

**Q1.** A quorum queue has `N=3` members. How many must be online and communicating to commit?

**A:** **Two**. Majority `floor(3/2)+1 = 2`. Losing one member still lets the queue operate if remaining members can elect/maintain a leader and suffer no resource failures.

**Q2.** A queue has `N=5` members. If two fail, can writes continue? What if three fail?

**A:** Losing two leaves **3/5**, meeting majority=3. Losing three leaves **2/5**, short of majority. This is a theoretical fault count, not a guarantee against latency spikes or disk alarms.

**Q3.** A cluster has seven nodes; a client declares `x-quorum-initial-group-size=3`. Do all seven nodes store message replicas?

**A:** No. The queue aims for three members across three nodes (subject to state/version/placement); the other four nodes do not automatically host a member for **this queue**.

**Q4.** A queue has two members. One stops; does the survivor have quorum?

**A:** No. Majority of N=2 is 2. That is why N=3 is chosen for single-node fault tolerance instead of two replicas.

**Q5.** In RabbitMQ 3.13, is the documented default initial replica count the same as in RabbitMQ 4.1?

**A:** No. 3.13 docs stated a default of up to five, while modern 4.x docs specify three members. **Never rely on defaults across versions**; set explicit group size and verify actual membership.

**Q6.** An existing classic queue is named `orders.paid.q`. Updating code to `x-queue-type=quorum` and redeploying migrates data automatically?

**A:** No. Queue type does not change in place via redeclare or policy. You need a new queue, controlled routing/consumer handoff, publish confirms/ACKs, and business reconciliation.

**Q7.** Adding `node-d` to a three-node cluster automatically grows a three-member queue to four?

**A:** Not by default. Membership is managed explicitly via `rabbitmq-queues add_member`/`grow` or configured reconciliation, verified afterwards with `quorum_status`.

**Q8.** A three-member queue is placed `AZ-1:2`, `AZ-2:1`. If AZ-1 fails, does quorum survive?

**A:** No. Only one member survives; majority requires two. Both replica count and **failure-domain placement** determine HA.

**Q9.** Leader node A fails while two followers remain connected. Can publishers see confirm timeouts even though the queue recovers?

**A:** Yes. Leader election/reconnect introduces a pause. For publishes lacking confirms, the outcome is **UNKNOWN**; retry with the same event ID and downstream idempotency.

**Q10.** Publisher receives a confirm ACK on the exchange, yet the message gets `basic.return(NO_ROUTE)`. Did the message enter a quorum queue?

**A:** No. Publish ACK does not imply a queue route existed; mandatory return signals unroutable. Check bindings/vhost/routing and never mark outbox successful for contracts requiring queue delivery.

**Q11.** A consumer uses AMQP autoAck and the database fails right after delivery. Will the quorum queue redeliver to rescue the work?

**A:** You cannot rely on that. AutoAck tells the broker the delivery is settled immediately; use manual ACK or Spring AUTO handler success semantics and ACK only after DB commit.

**Q12.** A queue has N=5 with all members online, yet disks are full across nodes. Are publisher confirms guaranteed fast?

**A:** No. Disk/memory alarms, flow control, and storage latency can still block/slow publishes. Replica count does not replace resource capacity.

**Q13.** Why avoid placing queue leaders for all `orders-*` queues on the same node?

**A:** Concentrating leaders creates CPU/disk/network hotspots. Use leader locator `balanced`, controlled leader rebalancing, multiple queues/shards, and monitor actual distribution.

**Q14.** Does `rabbitmq-queues rebalance` redistribute quorum members across multiple AZs?

**A:** No. Leader rebalancing **differs** from membership placement. You need node tags/AZ-aware placement (on supported versions) or controlled member management.

**Q15.** When a quorum group scales from 3 to 4, can it tolerate two failures yet?

**A:** Not yet. N=4 has majority=3, tolerating only one failure. Only at N=5 with all members healthy is the theoretical fault budget two.

**Q16.** Does quorum at-least-once dead-lettering eliminate the need for idempotency?

**A:** No. Internal republishing can create duplicates and consumers can still redeliver. DLX targets need routing/quorum/resources, and business effects still need an inbox/operation ledger.

**Q17.** Should you use `channel.basicQos(50, true)` on a quorum queue consumer?

**A:** No. Global channel-wide QoS is unsupported by quorum queues. Use per-consumer prefetch `channel.basicQos(50)` and size against Unacked/DB capacity.

**Q18.** Do three RabbitMQ pods in the same AZ let an N=3 quorum queue survive losing the entire AZ?

**A:** No. All three members fail within the same failure domain. Surviving an AZ outage requires placing/distributing a majority across surviving failure domains.

**Q19.** The quorum queue is durable and publishers enable confirms; has `OrderPaid` been applied exactly once in the database?

**A:** Not yet. Confirms apply to broker publishing; consumers must commit the DB and ACK, using an idempotent inbox against redeliveries with sound transaction boundaries.

**Q20.** Why can't `x-quorum-initial-group-size` be treated as an auto-scaling replica count?

**A:** It sets the **initial group** at declaration time, not a runtime membership controller. Subsequent changes use membership operations requiring available quorum, catch-up, and proper node placement.

### 19.2. Design Exercise: Payment System Across Three AZs

Suppose a company runs a **six-node** RabbitMQ cluster:

```text
AZ-1: rabbit@az1a, rabbit@az1b
AZ-2: rabbit@az2a, rabbit@az2b
AZ-3: rabbit@az3a, rabbit@az3b
```

Two queues:

```text
payments.capture.requested.qq
orders.notifications.qq
```

Requirements:

- `PaymentCaptureRequested` events must not be lost on a node failure, and majority must survive losing one AZ.
- `OrderNotification` events tolerate higher delay and can expire past a business deadline.
- Publishers use Java/Spring AMQP; consumers apply PostgreSQL business transactions.
- Producers use outbox; consumers use inbox and operation IDs.
- Rolling node maintenance must be possible without critical queues losing quorum.
- Storage and cross-AZ traffic must be estimated — budgets are not infinite.

**Design questions:**

1. Choose N=3 or N=5 for each queue? Why? Explain node/AZ failure SLAs and cost.
2. How should members be placed across AZs so losing one AZ preserves majority?
3. How do you apply `x-quorum-initial-group-size` and version-aware AZ placement policies?
4. How do you declare exchanges, queues, bindings, publisher confirms/returns, and consumer ACKs?
5. If leader failover happens mid-publish, where do you handle `UNKNOWN` and prevent double capture on retry?
6. When scaling the cluster to eight nodes, does member count grow automatically? What is your grow/rebalance plan?
7. How should DLX/terminal DLQs and `delivery-limit` be configured for poison messages?
8. What dashboard proves the queue has majority, publisher confirms succeeded, and business operations did not repeat?

**Hint:** Across three independent AZs, **three members spread one per AZ** tolerate one AZ loss (2/3 left). Five members spread **2+2+1** across three AZs also survive losing one AZ (tolerating up to two member losses), though cost must be measured. Across only two AZs, simply adding members cannot survive arbitrary AZ outages. Business payments still need provider idempotency keys, transactional outbox/inbox, and reconciliation, since Raft does not cover external HTTP payment side effects.

### 19.3. Critique Exercise: Fixing a Broken Configuration

```java
// ANTI-PATTERN: trying to create a temporary replicated queue.
channel.queueDeclare(
    "temp.reply.q",
    false,   // non-durable
    true,    // exclusive
    true,    // autoDelete
    Map.of(
        "x-queue-type", "quorum",
        "x-quorum-initial-group-size", 2
    )
);
```

Identify four problems:

- Quorum queues do not support **non-durable/exclusive/auto-delete temporary queues**.
- Two members require majority=2, tolerating zero member failures.
- Temporary reply queues have a different lifecycle and fit classic/direct-reply-to when the business allows.
- ACKs, publisher confirms, and message identity are still needed for critical data; changing group size alone does not solve system reliability.

**Fix for a critical work queue:** use `durable=true, exclusive=false, autoDelete=false, x-queue-type=quorum, x-quorum-initial-group-size=3` when enough cluster nodes exist; use durable managed queue names, proper bindings, and verify actual membership. For temporary replies, use a proper reply channel instead of forcing quorum where it does not fit.

## 20. Implementation Checklist, References, and Conclusion

### 20.1. Quorum Queue Declaration Checklist

- [ ] Know the deployment's exact **RabbitMQ version** and default queue type/group size.
- [ ] Declare `x-queue-type=quorum` when creating a new queue; never assume properties of an old classic queue.
- [ ] Set `durable=true`, `exclusive=false`, `autoDelete=false` with a sustainably managed queue name.
- [ ] Set `x-quorum-initial-group-size` explicitly, usually 3 or 5 per fault-tolerance SLA.
- [ ] Cluster has enough nodes and actual members sit **one member per RabbitMQ node**.
- [ ] Distinguish **configured cluster nodes** from **actual/online quorum queue members**.
- [ ] Calculate majority `floor(N/2)+1` and remaining fault budget for the current group.
- [ ] Verify **members per AZ/rack/host**, not merely replica count.
- [ ] If using AZ-aware placement, verify version/node tags/policy and confirm actual membership.
- [ ] Exchange type, queue binding, routing key/vhost, and queue permissions match publish/consume contracts.
- [ ] Never claim "converted classic to quorum" solely via redeclare/policy.

### 20.2. Publish/Consume Correctness Checklist

- [ ] Publisher sends **persistent messages** on durable topology per contract.
- [ ] Publisher enables confirms and handles `basic.return` when `mandatory=true` and routing must be verified.
- [ ] Confirm timeouts/connection losses are classified **UNKNOWN** and retried with the same event ID; never invent a new business operation ID.
- [ ] Consumer uses manual ACK or Spring AUTO after handler success, **never** AMQP `autoAck` on critical events.
- [ ] ACK only after DB transaction commit; transactional inbox/business operation ledger guards against redelivery.
- [ ] Consumer prefetch follows per-consumer semantics; global QoS is disabled for quorum queues.
- [ ] Retry/delivery limits and DLX/terminal queue exist if messages cannot be processed.
- [ ] If using quorum at-least-once dead-lettering, strategy, overflow, target routing/quorum, and resource impacts are verified.
- [ ] When business ordering is needed, single active consumer/`aggregateVersion` or key-ordering strategy is in place.

### 20.3. Replica/Cluster Operations Checklist

- [ ] `rabbitmq-queues quorum_status` displays expected members, leader, and online status.
- [ ] Dashboards track **quorum members/leader/lag**, not just cluster nodes up/down.
- [ ] Queue leaders are balanced reasonably without crowding hot queues onto one node.
- [ ] Disk/network headroom covers log replication, backlogs, and catch-up.
- [ ] Team knows what `add_member`, `delete_member`, `grow`, `shrink`, and `rebalance` each do.
- [ ] Never try to resize an existing group by redeclaring the initial-size argument.
- [ ] Every membership change executes **while quorum is available**, step-by-step with readback.
- [ ] Node replacement procedure exists: add new member, wait for sync, then remove old member.
- [ ] Preflight **quorum-critical check** runs before restarting nodes.
- [ ] When majority is lost, prioritize restoring nodes/network over force resets that cause split-brain/data loss.
- [ ] Tested follower failure, leader failure, partition, and recovery on an **isolated lab cluster**.
- [ ] Classic → quorum migration plan exists controlling old/new publishers, ACKs, confirms, duplicates, and ordering.
- [ ] Cluster maintenance, TLS/secrets, node permissions, and audits are appropriately enforced.

### 20.4. Final Pre-Rollout Decision Template

Record a **quorum queue design record**:

| Decision Field | Example Entry |
|---|---|
| Queue and vhost | `payments.capture.q` in vhost `/payments` |
| Queue type | `quorum` |
| Broker version | Actual production release |
| Initial members | `3` or `5`, with justification |
| Availability requirement | Survive one node, two nodes, or one AZ outage |
| Member placement | Intended and actual node/AZ list |
| Majority | `2/3` or `3/5` |
| Leader placement | Locator policy and observed distribution |
| Persistent/confirm contract | `deliveryMode=2`, confirms, mandatory returns |
| Consumer contract | ACK after DB commit, idempotent inbox |
| Backlog/capacity | Peak messages/s, bytes/s, queue depth, disk headroom |
| Retry/DLX | Delivery-limit, terminal queue, dead-letter strategy |
| Maintenance runbook | Grow/shrink/replacement and quorum-critical checks |
| Validation | Test scenarios, dates, owner, `quorum_status` evidence |

**Example final assessment:** "Queue has N=3 with three members in three independent AZs and majority=2; the design tolerates losing one AZ provided the remaining AZs communicate and no broker resource errors occur." This conditional statement is far better than "we turned on quorum so it is HA."

### 20.5. Official Documentation to Verify by Version

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft consensus, declaring, group size, placement, membership, leader, data safety, limitations, and operational notes.
- [RabbitMQ — Quorum Queues 3.13](https://www.rabbitmq.com/docs/3.13/quorum-queues): historical **default replication factor** comparison against 4.x.
- [RabbitMQ — Quorum Queues 4.1](https://www.rabbitmq.com/docs/4.1/quorum-queues): quorum group size, cluster members, default 3, and limits.
- [RabbitMQ — rabbitmq-queues Command Manual](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `quorum_status`, `add_member`, `delete_member`, `grow`, `shrink`, `rebalance`.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher ACK/NACK, mandatory returns, consumer acknowledgements, and failure windows.
- [RabbitMQ — Cluster Formation](https://www.rabbitmq.com/docs/cluster-formation): joining clusters, node discovery, formation, and recovery considerations.
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): distinguishing cluster membership from queue replication.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): failures, network partitions, publisher/consumer recovery.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): leader locator, delivery-limit/DLX policies, and precedence.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing and at-most-once/at-least-once safety.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): single active consumer, prefetch/concurrency semantics.
- [RabbitMQ — Limits](https://www.rabbitmq.com/docs/limits): queue length limits, delivery limit version changes, and resource management.
- [Spring AMQP — Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `QueueBuilder.quorum()`, topology declarations, and bindings.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publisher confirms, returns, and `CorrelationData`.

**Version note:** RabbitMQ changed behaviors across 3.13, 4.0, 4.1, 4.3, and 4.4 — notably default group size, delivery-limit behavior, delayed retry, and AZ-aware placement. All parameters in this guide must be checked against your **running broker version** and its documentation before rollout or migration. This guide does not assume a specific production cluster release.

### 20.6. Concluding Decision Diagram

```mermaid
flowchart TD
    REQ["Availability / data safety requirements"] --> F["Choose tolerated member failures"]
    F --> N{"Tolerate one or two faults?"}
    N -->|"1 member"| THREE["N=3, majority=2"]
    N -->|"2 members"| FIVE["N=5, majority=3"]
    THREE --> PL["Verify actual AZ/node member placement"]
    FIVE --> PL
    PL --> CAP["Measure network, disk, leader load, replication/catch-up"]
    CAP --> DECL["Declare x-queue-type=quorum<br/>explicit initial-group-size"]
    DECL --> VERIFY["Verify quorum_status, leader, online members"]
    VERIFY --> SAFE["Publisher confirms/returns<br/>Consumer ACK after commit + idempotency"]
    SAFE --> RUN["Failover lab, runbook, alerts, membership maintenance"]
```

### 20.7. Conclusion

**Declaring a quorum queue** is more than adding `x-queue-type=quorum` to `queueDeclare`. You must decide **actual member count, member placement across failure domains, Raft majority, and replication cost**. For many business systems, **3 members** is a sound starting point to survive one node failure; **5 members** suits SLAs requiring survival of two independent faults with sufficient cluster capacity. Even counts usually add cost without increasing fault budget, and large group sizes do not make a single queue process faster.

**Cluster node count is not per-queue replica count.** Initial group size applies only at declaration time; afterwards, manage members with operational tooling while quorum holds. Always inspect actual membership and placement — especially to survive AZ outages — and build leader-failover and maintenance runbooks to avoid accidentally breaking majority.

Finally, **quorum replication protects message state inside the broker**; it does not replace publisher confirms, properly timed consumer acknowledgements, transactional inbox/outbox, and idempotency of business side effects. Combining these layers lets Java/Spring AMQP applications running on RabbitMQ **demonstrate real data safety and fault tolerance**, instead of merely trusting a "replicated queue" label.
