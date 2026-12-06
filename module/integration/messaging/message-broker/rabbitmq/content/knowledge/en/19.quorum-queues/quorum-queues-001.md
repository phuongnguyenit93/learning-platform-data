# What Replication and Data Safety Problems Do Quorum Queues Solve?

## Learning Objectives

After this lesson, learners can:

1. Explain why a queue residing on only a single node is insufficient to prevent data loss when a node/disk fails; distinguish **durability**, **replication**, **availability**, and **business correctness**.
2. Describe a **RabbitMQ quorum queue** as a durable queue with multiple members (replicas) using **Raft**, with a **leader**, **followers**, a **replicated log**, **majority commit**, and **leader election**.
3. Calculate the minimum number of active members required: for a group of `N` members, **quorum = floor(N/2) + 1**, with a maximum tolerance of `floor((N−1)/2)` failed members under the standard failure model.
4. Distinguish between the **number of nodes in a RabbitMQ cluster** and the **number of members of a quorum queue**; explain why a five-node cluster does not automatically give every queue five replicas.
5. State precisely the data boundary protected when a **producer uses publisher confirms**, as well as the risks with **unconfirmed** messages, lost consumer ACKs, redeliveries, and duplicates.
6. Describe behavior during **leader down**, **loss of minority**, **loss of majority**, network partition, disk failure, and recovery; avoid confusing data safety with continuous service availability in all situations.
7. Declare a quorum queue using **Java AMQP 0-9-1** and **Spring AMQP**, using publisher confirms, `mandatory` returns, consumer manual ACK, and idempotency.
8. Evaluate choosing quorum queues versus classic queues and RabbitMQ Streams; recognize trade-offs in performance, storage cost, queue count, replication topology, and DLX/DLQ boundaries.
9. Plan hands-on practice, monitoring, safe cluster operations, and testing via fault injection **without causing production data loss**.

## 1. Starting Problem: An Order Was Received, but the Node Hosting the Queue Failed

The Order Service publishes `order.created.v1`; the Billing Service receives the event to issue an invoice. When using a queue placed on a single node, the application may encounter:

```mermaid
flowchart LR
    O["Order Service"] --> EX{"commerce.events<br/>exchange"}
    EX --> Q[("billing.jobs<br/>node A")]
    Q --> B["Billing Consumer"]
    X["Unrecoverable disk / node A<br/>failure"] -.-> Q
```

If messages are stored **exclusively on node A**, losing node A permanently can cause the data in the queue to be lost along with it. Even when the queue is declared **durable** and messages have `deliveryMode=2`, that only applies to the durable storage mechanism on **the disks currently holding the data**; it **does not create replicas on other nodes**.

A quorum queue is built to solve a specific problem: **a replicated work queue that can preserve its committed state history and replace its leader when some members fail**, provided that quorum and durability conditions still hold.

### 1.1. Four Concepts to Separate from the Start

| Term | Question It Answers | How Far Does a Quorum Queue Support It? |
|---|---|---|
| **Durability** | Is data written to persistent storage to survive restarts? | A quorum queue is durable; state is stored in a replicated Raft log |
| **Replication** | Are there multiple copies across different members? | Yes, according to the membership of **each queue**, not automatically across every cluster node |
| **Availability** | When a node fails, can the queue still accept/deliver messages? | Typically yes when a **majority of members** remain available and a new leader is elected |
| **Business correctness** | Is the invoice created exactly once and committed to the DB? | **Not solved automatically**: requires publisher confirms, manual ACK, and idempotency/outbox |

**Note:** A quorum queue is not a backup solution. Deleting a queue, misconfigured retention policies, leaked credentials, application bugs that ACK prematurely, or an incident that destroys data on a majority of replicas still require separate protection mechanisms.

### 1.2. Example of a Business-Critical Event

```json
{
  "eventId": "evt-order-9001-created",
  "eventType": "order.created.v1",
  "orderId": "order-9001",
  "schemaVersion": 1,
  "createdAt": "2026-11-28T08:00:00Z"
}
```

**When Order receives a publisher confirm ACK**, it can treat this publish attempt as accepted by the broker **according to the semantics of the queues it was routed to**, including quorum replication if the destination is a quorum queue. That **does not prove Billing has processed the event**, does not replace the invoice in the Billing DB, and does not rule out duplicate sends from the client if the confirm was lost before reaching the application.

## 2. What Is a Quorum Queue?

A **quorum queue** is a durable, replicated RabbitMQ queue type based on the **Raft** consensus algorithm. The queue has a set of **members**; each member resides on a different RabbitMQ node. Within that group, there is one **leader** and multiple **followers**. Queue state changes (accepting publishes, coordinating deliveries/ACKs, and related operations) are routed through the leader and synchronized to followers via Raft.

```mermaid
flowchart TB
    P["Publisher"] --> E{"Exchange"}
    E --> L[("Node A<br/>Quorum member<br/>LEADER")]
    L <-->|"Raft log replication"| F1[("Node B<br/>Quorum member<br/>FOLLOWER")]
    L <-->|"Raft log replication"| F2[("Node C<br/>Quorum member<br/>FOLLOWER")]
    L --> C["Billing Consumer"]
    A["Committed when a majority of members<br/>accept under Raft"] -.-> L
```

### 2.1. A Quorum Queue Is Not a RabbitMQ Cluster

A **RabbitMQ cluster** consists of interconnected broker nodes sharing metadata/topology depending on the version/configuration. A **quorum queue** is a logical queue with **its own membership** (for example, only on nodes A, B, and C), and other quorum queues can use different members (A, C, D or B, D, E).

Example of a five-node cluster:

```text
RabbitMQ cluster:  A  B  C  D  E   (5 nodes)

billing.jobs:     A  B  C         (3 members)
inventory.jobs:      B  C  D      (3 members)
shipping.jobs:    A        D  E   (3 members)

Each queue has its OWN leader and majority.
```

If node E fails, `billing.jobs` **does not lose any member**. If node A fails, `billing.jobs` still has B and C (2/3) so it can continue. If both B and C fail, `billing.jobs` is left with only A (1/3) and **loses quorum**, even though A, D, and E are still up in the cluster.

### 2.2. Why Does Raft Matter?

Raft is a distributed mechanism for maintaining a **consensus-agreed log order**. To consider a change committed, the group needs evidence that a **majority of members** have accepted the matching change. Any two majorities of the same group always intersect in at least one member, preventing two split sides from independently confirming conflicting histories.

In RabbitMQ:

- **Leader** coordinates queue operations.
- **Followers** replicate the Raft log and state.
- **Majority/quorum** is the key condition for commits/elections and data safety.
- **Leader election** allows an eligible follower to become the new leader after the old leader becomes unavailable.
- A returning follower can synchronize missing state from the leader and rejoin the group normally.

You do not need to implement Raft yourself in a Java/Spring application; RabbitMQ handles this. However, the application must still use **publisher confirms** and **manual acknowledgements** to connect properly with the broker's guarantee boundaries.

## 3. Majority Calculation and Fault Tolerance

With `N` members:

\[
\operatorname{quorum}(N) = \left\lfloor \frac{N}{2} \right\rfloor+1
\]

Under crash/unreachable stop-fault conditions and without data destruction on the remaining members, the number of members that can be simultaneously unavailable while the group still maintains quorum is:

\[
\operatorname{failures\_tolerated}(N) = N-\operatorname{quorum}(N)
\]

| Members per Queue | Minimum Quorum | Max Failed Members While Keeping Quorum | Notes |
|---:|---:|---:|---|
| 1 | 1 | 0 | No node redundancy |
| 2 | 2 | 0 | Cannot tolerate even one failed node |
| 3 | 2 | 1 | Common default choice, balanced safety/cost |
| 4 | 3 | 1 | No better than a 3-member group in tolerated failures |
| 5 | 3 | 2 | Trades extra resources to tolerate two failures |
| 6 | 4 | 2 | No better than a 5-member group in tolerated failures |
| 7 | 4 | 3 | Higher cost/latency; use only with specific justification |

### 3.1. Why Are Odd Numbers Typically Used?

A four-member group still requires 3 confirmations, so it only tolerates 1 failure — **no better than a group of three**, while requiring storage for an extra replica. Therefore, groups of **3 or 5** usually make more sense than 4 or 6. This is a **topology selection rule**, not a promise that every workload will run fast at higher member counts.

### 3.2. In a Three-Node Cluster

```text
Queue billing.jobs = [A, B, C]
Quorum = 2

A alive, B alive, C failed     → 2/3, HAS QUORUM
A failed, B alive, C alive     → 2/3, HAS QUORUM (requires election if A was leader)
A alive, B failed, C failed    → 1/3, LOST QUORUM
```

**Losing quorum primarily affects the ability to continue operating/committing**; it does not automatically mean previously confirmed messages have been lost. Conversely, having 2/3 nodes alive does not mean clients see no interruption: there is still election/reconnect time, and unconfirmed publishes must handle ambiguous outcomes.

### 3.3. Distinguishing Node Failure, Zone Failure, and Cluster-Wide Failure

Three members on three nodes in the same rack/availability zone can fail simultaneously due to a zone power/network outage. To guard against **common-mode failure**, evaluate **failure domains**:

- Three members on three nodes across **three independent zones** if infrastructure supports it and the SLO requires it.
- Ensure node disks/power/network do not share a single point of failure.
- Evaluate network partitions: the majority must be able to communicate; cross-zone traffic may increase latency.
- Depending on the RabbitMQ version, member placement is not availability-zone-aware by default; zone-based placement was added in newer versions (for example, starting in 4.4).

Do not call a topology "multi-zone HA" just because you see three containers running on **a single host**.

## 4. Path of a Safe Publish

### 4.1. Publishing to a Quorum Queue

```mermaid
sequenceDiagram
    participant P as Order Publisher
    participant X as Exchange
    participant L as Queue leader A
    participant F1 as Follower B
    participant F2 as Follower C
    P->>X: basic.publish(msgId=evt-9001)
    X->>L: Route to billing.jobs
    L->>F1: Replicate Raft log
    L->>F2: Replicate Raft log
    F1-->>L: Replica accepted
    Note over L,F1: 2/3 majority reached<br/>under commit condition
    L-->>P: Publisher confirm ACK
    Note over P: Publish confirmed by broker,<br/>not yet Billing DB commit
```

In practice there are batching, disk operations, and many messages in flight; the diagram is a **conceptual model**, not an exact packet-by-packet RabbitMQ trace.

### 4.2. Meaning of a Publisher Confirm ACK

For a **quorum queue**, RabbitMQ confirms a successful publish to the client under confirm semantics only when the message has been **safely accepted by a quorum of the queue's members**. If the same publish is routed to **multiple queues**, the confirm from the broker is tied to all routed queues accepting the message, not just one arbitrary queue.

However:

- The producer must **actually enable confirm mode** or Spring correlated confirms; calling `basicPublish` and returning normally **is not a broker ACK**.
- A confirm ACK when a message **is not routed to any queue** does not mean the message was stored: combine `mandatory=true` + `basic.return` to detect unroutable publishes.
- If a message is not confirmed due to timeout/disconnect, the broker **may or may not have received it**. The outcome is **UNKNOWN**, which may require retrying with the same event ID and idempotency.
- A publish ACK does not confirm that a consumer has received, processed, or committed the business data.
- Without quorum when a commit is needed ⇒ you cannot claim the new message was safely replicated.

### 4.3. Difference from Consumer ACK

| Confirmation | Direction | Meaning |
|---|---|---|
| Publisher confirm ACK | RabbitMQ → Order Publisher | Broker accepted the publish attempt under the destination queues' rules |
| Consumer `basic.ack` | Billing Consumer → RabbitMQ | Consumer confirms delivery processing is complete |
| Consumer `basic.nack`/`basic.reject` | Billing → RabbitMQ | Consumer rejects/requeues according to flags and policy |
| Business DB commit | Billing DB | Business side effects persisted with transaction/unique constraints |

**Quorum replication does not replace consumer transactions**. Consumer ACK before DB commit can cause the broker to drop responsibility for the message even if the DB subsequently rolls back.

### 4.4. When the Publisher Does Not Receive a Confirm

```text
Publisher publishes E
    ↓
Leader and follower commit E
    ↓
Broker emits ACK
    ↓
TCP connection drops before ACK reaches the application
    ↓
Application sees TIMEOUT/UNKNOWN
    ↓
Retrying publish of E may create a DUPLICATE
```

To protect the business:

- Keep `eventId`/`messageId` stable when retrying the same event.
- Use a transactional outbox so publish intent is not lost when a process crashes.
- Have consumers enforce a unique key `(consumer_group, event_id)` or appropriate business identity.
- Do not generate a new eventId just because an attempt timed out.

**Conclusion:** Quorum queues help protect confirmed messages under majority conditions, but **do not turn delivery into exactly-once**.

## 5. Leader Failover: When the Node Hosting the Leader Fails

Suppose `billing.jobs` has members A, B, and C; A is the leader. A message E has received a publisher confirm ACK after majority acceptance.

### 5.1. Before the Failure

```text
Member A: LEADER    log contains E
Member B: FOLLOWER  log contains E
Member C: FOLLOWER  may be catching up

Quorum = 2/3
Publisher E received confirm ACK
```

Even if C had not seen E at the exact moment the publisher received the ACK, the **quorum-committed history** does not depend on a single leader. A legitimately elected new leader must satisfy Raft's safety conditions so it cannot confirm a history conflicting with the committed prefix.

### 5.2. A Disconnects or Shuts Down

```mermaid
flowchart LR
    A[("A<br/>old leader<br/>DOWN")]
    B[("B<br/>follower → NEW LEADER")]
    C[("C<br/>follower")]
    B <-->|"Raft quorum 2/3 intact"| C
    P["Producer reconnect"] --> B
    R["Consumer recover"] --> B
```

While B and C can still communicate (2/3), Raft can elect a new leader. However:

- Clients may experience **a brief interruption** during failover.
- TCP connections to A may be lost; channels and consumers on those connections must recover.
- Publisher confirms for in-flight publishes may **arrive late, NACK, or never reach the client**.
- Unacked consumer deliveries may be **redelivered** upon recovery.
- Previously committed and confirmed data is designed to remain safe as long as quorum/replica preservation conditions hold.

RabbitMQ does not promise `0 ms downtime` during leader election. Applications need **reconnect/recovery, retry backoff, and idempotency**.

### 5.3. Consumer Processed the Message, but the ACK Was Lost

```mermaid
sequenceDiagram
    participant Q as Queue leader
    participant B as Billing consumer
    participant DB as Billing DB
    Q->>B: basic.deliver(E)
    B->>DB: INSERT invoice / processed_event
    DB-->>B: COMMIT
    B->>Q: basic.ack(tag)
    Note over Q: Leader failover / connection drop<br/>ACK outcome unknown
    Q->>B: Redeliver(E) after recovery
    B->>DB: INSERT processed_event (unique key)
    DB-->>B: duplicate detected
    B->>Q: basic.ack(newTag)
```

**Consumer ACK does not have a confirm packet equivalent to publisher confirms**. If a consumer commits a business transaction and then loses the ACK, duplicate delivery must be anticipated — even with quorum queues.

### 5.4. Returning Follower

When A recovers, the member can synchronize missing Raft log entries from the current leader instead of the application manually copying messages between queues. However, **catch-up time depends on backlog, disk/network, Raft log/snapshots, and version**. A node that has just rejoined has not necessarily finished catching up immediately.

### 5.5. Not Every Failure Supports Failover

A quorum queue with only 1/3 members remaining **cannot elect a safe writable leader**. Do not force a minority node to serve writes on its own, as doing so compromises data consistency.

**The right question:** Does the queue still have a majority of **its own membership**? Not "Does the RabbitMQ cluster still have 3/5 nodes running overall?"

## 6. Network Partitions and the Consistency–Availability Trade-Off

### 6.1. 2–1 Partition of a Three-Member Queue

```mermaid
flowchart LR
    subgraph MAJ["Partition A: 2 members"]
       A[("A")] <--> B[("B")]
    end
    subgraph MIN["Partition B: 1 member"]
       C[("C")]
    end
    MAJ -.->|"Interrupted communication"| MIN
```

Side A,B can maintain quorum. Side C lacks a majority and is not allowed to independently commit a new history. This reduces the risk of **split brain for the same quorum queue**, but means clients connected to the wrong node/partition may wait, fail, or need to reroute.

### 6.2. Partition Where Only One Member Is Reachable

If a client can only reach C and C cannot contact A or B, queue operations requiring quorum **cannot complete** even though the RabbitMQ process on C can still accept a TCP connection.

**Note:** A broker node process being "UP" does not mean all quorum queues on that node have a leader and quorum. Application health needs to evaluate **queue-level availability and publisher confirms**.

### 6.3. 2–2 Partition in a Four-Member Group

With 4 members, majority is 3: a 2–2 split leaves both sides without quorum. This illustrates why **increasing to an even number does not automatically improve fault tolerance**. A three-member group in a 2–1 partition still has a majority side.

### 6.4. Data Safety Is Not a Guarantee Against Ever Losing Data

Rule of thumb:

> A message that has been RabbitMQ publisher-confirmed on a quorum queue is designed to remain safe if a **majority of the queue's members are not permanently lost**, alongside the storage and broker system assumptions.

Cases outside the scope of that simple promise:

- Intentional or automated erroneous deletion of the queue/vhost.
- Simultaneous failure and data loss across all disks/replicas.
- Faulty backup/restore, unrecoverable data corruption, or operational errors.
- Messages not yet confirmed before a network failure.
- Consumer ACK before completing the business commit.
- Messages expired, dropped by policy/limit, or intentionally processed/rejected by a consumer.

**A queue that is safer against node failure does not mean data has infinite retention, cannot be deleted, and needs no backups.**

### 6.5. Choosing Between Safety and Availability

For critical order events, temporarily **rejecting writes when majority is lost** may be better than accepting writes on a minority and creating two conflicting histories. For best-effort telemetry, throughput/availability may matter more than replication, and classic/stream queues with an appropriate architecture may be better.

Write out **RPO/RTO/SLO by failure model** explicitly: for example, "tolerates one RabbitMQ node failure in a three-member group, with leader failover and client recovery" is a far more concrete requirement than "absolute RabbitMQ HA."

## 7. Classic Queue, Quorum Queue, and Stream: Solving Three Different Problems

| Criterion | Classic Queue | Quorum Queue | RabbitMQ Stream |
|---|---|---|---|
| Focus | General-purpose work queue | **Durable replicated work queue** | **Replicated append-only log/replay** |
| Message replication | No automatic quorum-style replication | Raft replication across members | Stream replicas/leader, stream storage |
| Consumer semantics | ACK removes broker responsibility for message | ACK removes broker responsibility with replicated state | Consumer offset/checkpoint; data persists per retention |
| Ordering | Queue order subject to concurrency/requeue | Ordered queue deliveries, still subject to redelivery/concurrency | Log offset for repeatable reads |
| Durability | Durable queue + persistent message | Durable queue, persisted Raft log | Log and retention policy |
| Across queue-hosting node failure | May lose availability/data if node/disk is lost | Majority allows leader failover | Depends on stream replication/offset and quorum |
| Cost | Typically lower for simple use cases | Disk/network/CPU latency due to consensus | Disk/retention/replication, optimized for log patterns |
| Suitable workloads | Short-lived/simple queues and work with low replication needs | Orders, payments, jobs requiring safe replication | Event history, multi-reader fan-out, long replay |

### 7.1. Durable Classic Is Not the Same as Quorum

A classic queue with `durable=true` and persistent messages can survive a restart **on the node owning the data**. However, if that node/disk is permanently lost, durable does not turn it into a replicated queue.

In modern RabbitMQ versions, the old **classic queue mirroring model has been removed**; do not follow old RabbitMQ 3.x `ha-mode` policy guides as a way to replicate classic queues in 4.x. If you need a replicated work queue, **quorum queue** is the official choice to evaluate.

### 7.2. Why Quorum Does Not Replace Stream

A work queue typically has semantics where **once a message is processed and ACKed, it leaves the active work set**. An event log/stream wants **multiple consumer groups to replay the same history within retention**, each with its own offset.

If the requirement is "ten consumer groups each able to replay 30 days of data," a stream may fit far better than holding a 30-day backlog in a quorum work queue. Conversely, a stream does not automatically perform per-work-delivery ACK/removal like a quorum queue.

### 7.3. When Is Quorum Worth the Cost?

Appropriate when:

- Messages represent high-value work where loss is costly or cannot be regenerated.
- The queue is long-lived with stable name/topology.
- There are 3 or 5 RabbitMQ nodes with adequate disk/network.
- Producers use publisher confirms, consumers use manual ACK, and business handlers are idempotent.
- The team has monitoring, backups, capacity planning, and failover runbooks.

Avoid choosing it merely because "quorum sounds safer" for **exclusive reply queues, temporary queue churn, test queues created/deleted constantly, ultra-low latency, or backlogs of many millions of messages** without measuring resources. RabbitMQ docs recommend streams for very large backlogs or replay fan-out cases.

### 7.4. Do Not Confuse Cluster Size with Queue Type

A three-node RabbitMQ cluster with a **single-member classic queue** is still not a replicated queue. Conversely, a **quorum queue with only one member** on a three-node cluster cannot tolerate a node failure either. The value comes from a **sufficiently large member group distributed across failure domains**, not merely from a queue type named "quorum."

## 8. Declaring a Quorum Queue: Choosing the Queue Type at Creation Time

### 8.1. Starting Prerequisites

To demonstrate data safety across the failure of **one member**, you need a lab RabbitMQ cluster with **at least three distinct nodes**, for example:

```text
rabbit@rmq-a    10.10.10.11
rabbit@rmq-b    10.10.10.12
rabbit@rmq-c    10.10.10.13

Vhost: rabbitmq_lab
Queue: lab.qq.orders
Expected members: 3
```

These are **illustrative internal addresses**, not a live running cluster. If you only have one local RabbitMQ broker, you can still test the AMQP API with a **single-member** quorum queue, but **you must not claim to have tested 3/3 replication/failover**.

### 8.2. AMQP 0-9-1: `x-queue-type=quorum`

```java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");
args.put("x-quorum-initial-group-size", 3);

channel.queueDeclare(
        "lab.qq.orders",
        true,     // durable: quorum requires durable
        false,    // exclusive: must be false
        false,    // autoDelete: must be false
        args
);
```

This is a **snippet** assuming `channel` is already initialized. For a three-member group, RabbitMQ selects suitable nodes in the cluster at declare time. When the actual cluster has only one node, `x-quorum-initial-group-size=3` **does not magically create three RabbitMQ nodes**; actual members must be verified via CLI/Management API.

### 8.3. RabbitMQ Java Client: Standalone Declaration Program

```java
import com.rabbitmq.client.Address;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.List;
import java.util.Map;

public class QuorumTopologyLab {
    public static final String EXCHANGE = "lab.qq.events";
    public static final String QUEUE = "lab.qq.orders";
    public static final String ROUTING_KEY = "order.created.v1";

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Set RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(30);
        factory.setAutomaticRecoveryEnabled(true);

        List<Address> endpoints = List.of(
                new Address("10.10.10.11", 5672),
                new Address("10.10.10.12", 5672),
                new Address("10.10.10.13", 5672)
        );

        try (Connection connection = factory.newConnection(endpoints);
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                    QUEUE,
                    true,
                    false,
                    false,
                    Map.of(
                        "x-queue-type", "quorum",
                        "x-quorum-initial-group-size", 3)
            );
            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);
            System.out.println(
                    "Declared " + QUEUE
                    + "; verify actual members with broker CLI");
        }
    }
}
```

**Explanation:**

- The `Address` list provides **broker endpoints the client can connect to**, **not** a command to place replicas directly on those IPs. RabbitMQ manages members itself; you must inspect actual membership.
- `exchangeDeclare(...,durable=true)` + `queueBind` define the routing topology; **an exchange does not replicate queue messages in place of Raft**.
- `durable=true`, `exclusive=false`, and `autoDelete=false` are properties of a long-lived quorum work queue.
- If a queue with the same name already exists as classic or with incompatible properties, `queueDeclare` may fail with `PRECONDITION_FAILED`. **Do not delete a queue containing data** just to run a lab.
- Enabling automatic connection recovery **does not automatically make the client resend all in-flight publishes with unknown outcomes**. The publisher must still manage confirms/retries.

### 8.4. Distinguishing Queue Type from Default Queue Type (DQT)

`x-queue-type` is an argument provided at declaration time. RabbitMQ also has a **default queue type** concept per vhost depending on version/configuration, but to avoid ambiguity in the lab, declare **`quorum` explicitly**.

Do not change the type of an existing queue via policy or by calling `queueDeclare` with a different type: a controlled **migration creating a new queue, shifting routing/backlog, reconciling, and decommissioning** is required.

### 8.5. Inspecting Membership on the Broker

From a shell with RabbitMQ CLI tools:

```bash
rabbitmqctl list_queues -p rabbitmq_lab \
  name type durable messages_ready messages_unacknowledged

rabbitmq-queues quorum_status -p rabbitmq_lab lab.qq.orders
```

`rabbitmq-queues quorum_status` reports queue members/leader/status depending on the RabbitMQ version; inspect the real output rather than assuming from `queueDeclare`. For containers or PowerShell, run the CLI in the appropriate privileged environment.

## 9. Java Client: Publishing with Confirms and Unroutable Checks

Simply publishing with:

```java
channel.basicPublish(EXCHANGE, ROUTING_KEY, props, payload);
```

**does not mean the message has been safely replicated.** Confirm mode and handling returned/unconfirmed publishes are required.

### 9.1. Example: One Publish, One Confirm Window

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public class QuorumConfirmedPublisher {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setRequestedHeartbeat(30);

        List<Address> nodes = List.of(
                new Address("10.10.10.11", 5672),
                new Address("10.10.10.12", 5672),
                new Address("10.10.10.13", 5672)
        );

        String eventId = "evt-" + UUID.randomUUID();
        String json = """
                {"eventId":"%s","eventType":"order.created.v1",
                 "orderId":"order-9001","schemaVersion":1}
                """.formatted(eventId);

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .contentEncoding("utf-8")
                        .deliveryMode(2) // persistent; useful if routed to classic
                        .build();

        try (Connection conn = factory.newConnection(nodes);
             Channel channel = conn.createChannel()) {
            // One outstanding publish on this channel.
            AtomicBoolean wasReturned = new AtomicBoolean(false);
            channel.addReturnListener(
                    (replyCode, replyText, exchange, key, props, body) -> {
                        wasReturned.set(true);
                        System.err.printf(
                                "RETURN: exchange=%s key=%s reason=%s%n",
                                exchange, key, replyText);
                    });
            channel.confirmSelect();

            channel.basicPublish(
                    QuorumTopologyLab.EXCHANGE,
                    QuorumTopologyLab.ROUTING_KEY,
                    true, // mandatory: unroutable -> basic.return
                    properties,
                    json.getBytes(StandardCharsets.UTF_8));

            try {
                channel.waitForConfirmsOrDie(10_000);
            } catch (TimeoutException timeout) {
                // Publish outcome UNKNOWN: broker may have received it.
                System.err.println(
                        "UNKNOWN confirm for eventId=" + eventId);
                throw timeout;
            }
            if (wasReturned.get()) {
                throw new IllegalStateException(
                        "Broker confirmed an unroutable publish");
            }

            System.out.println(
                    "CONFIRMED by broker eventId=" + eventId
                    + " (business consumer may not have processed it)");
        }
    }
}
```

### 9.2. Why Generate `eventId` Once?

In the sample code, the ID is generated once for a logical event. **If a retry is needed due to a publisher confirm timeout**, a production application must **persist the event ID/payload in a durable outbox** and resend with the same ID. Do not rerun from scratch and generate a new UUID for the same order as if it were a different business event.

### 9.3. Does a Confirm ACK Rule Out All Routing Errors?

No. `mandatory=true` detects when an exchange **routes to no queue at all**. If the exchange routes to an Analytics queue while the Billing queue binding is missing, the publish can still be ACKed by the broker and **not returned**.

Validate topology against **all consumer groups that must receive the event**, rather than checking confirm success alone.

### 9.4. Ordering of Return and ACK Callbacks

For an unroutable `mandatory` publish, RabbitMQ emits `basic.return` before the publisher confirm ACK. The synchronous example with **only one outstanding publish** keeps tracking simple; in a concurrent multi-message publisher, a single `AtomicBoolean` flag is insufficient to correlate returns/confirms to the right `messageId`. You need to:

- Track `channel.getNextPublishSeqNo()` before each publish.
- Use confirm/return callbacks with correlation.
- Bound the number of in-flight publishes.
- Handle `multiple=true` in async confirm callbacks.
- Never share a `Channel` arbitrarily across multiple publisher threads because `Channel` is not thread-safe for uncoordinated concurrent publishing.

### 9.5. When One Publish Routes to Two Quorum Queues

```text
Topic exchange
    ├─ billing.jobs  (quorum 3 members)
    └─ audit.jobs    (quorum 3 members)
```

Publisher confirms arrive when the broker has acceptance results from the routed queues per its semantics; **you cannot assume that Billing's quorum accepting means Audit's quorum accepted** if Audit currently lacks a majority. The application must manage timeouts/NACKs and availability across **all** critical destination queues.

### 9.6. Production Option: Transactional Outbox

```sql
CREATE TABLE outbox_events (
    event_id VARCHAR(160) PRIMARY KEY,
    exchange_name VARCHAR(160) NOT NULL,
    routing_key VARCHAR(160) NOT NULL,
    payload JSONB NOT NULL,
    state VARCHAR(24) NOT NULL
        CHECK (state IN ('PENDING','IN_FLIGHT','SENT','UNKNOWN')),
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    confirmed_at TIMESTAMPTZ
);
```

Execute `INSERT order` and `INSERT outbox_event` in the **same database transaction**, then have a relay publish with confirms and only mark `SENT` when confirmed by the broker with valid routing checks. If the relay crashes after confirm but before marking SENT, it may publish a duplicate; consumers must be idempotent.

## 10. Consumer ACK, Requeue, and Business Idempotency

### 10.1. "Message Replicated" Does Not Mean "Work Completed"

Even when `billing.jobs` has three members and an event has been publisher-confirmed:

```text
Quorum queue: E committed on majority
    ↓
Billing consumer receives E
    ↓
Billing Service starts DB transaction
    ↓
Service crashes or DB times out
    ↓
If not yet ACKed, RabbitMQ may redeliver E
```

This is **the goal of at-least-once consumption**: reducing the risk of losing processing opportunities while accepting duplicate deliveries. Business correctness must rely on DB state/unique keys.

### 10.2. Right and Wrong ACK Ordering

| Handling Approach | When Consumer Crashes | Outcome |
|---|---|---|
| `basicAck` before DB commit | Queue may consider message done even if DB rolls back | Possible loss of business work |
| DB commit then `basicAck` | ACK may be lost and event redelivered | Duplicate processing if code is not idempotent |
| DB commit with idempotency then `basicAck` | Redelivery checks unique event ID and no-ops | Preserves **non-duplicate business effect** |
| Catch all errors then ACK | Errors are swallowed, no retry | Anti-pattern |
| Repeated NACK `requeue=true` without backoff | Hot redelivery, CPU spike, poison loop | Anti-pattern; requires a retry budget |

### 10.3. Idempotent Billing DB

PostgreSQL example:

```sql
CREATE TABLE billing_processed_events (
    consumer_group TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE billing_invoices (
    invoice_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id TEXT NOT NULL UNIQUE,
    event_id TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

For an event `E`:

```sql
BEGIN;

INSERT INTO billing_processed_events (consumer_group, event_id)
VALUES ('billing', :event_id)
ON CONFLICT (consumer_group, event_id) DO NOTHING;

-- If INSERT conflicted: this event was already processed,
-- do not INSERT invoice a second time.

INSERT INTO billing_invoices(order_id,event_id)
VALUES (:order_id,:event_id);

COMMIT;
-- Only after COMMIT, send AMQP basic.ack.
```

This is **SQL illustrating a flow with application branching**, not to be copied verbatim without checking affected rows. If both inserts are not in the same transaction, you could record the processed marker without creating the invoice.

### 10.4. Publisher Duplicates Differ from Redelivery

A quorum queue can redeliver the same delivery after a lost ACK, but a producer can also send two **separate message instances** with the same eventId due to a confirm timeout. In that case, the message's `redelivered` property **is not necessarily true**, because the broker has never delivered the new copy before.

Do not use `redelivered=false` as proof that "the event has never been processed." Only a business unique key/inbox properly handles this class of duplicates.

### 10.5. When to Reject Without Requeue?

Malformed JSON payloads or invalid schemas can be **permanent errors**: consider `basicReject(tag,false)` to dead-letter if the source has a DLX/parking queue, or another error policy.

Transient DB errors should retry with **delay/backoff/limits**, not infinite NACK `requeue=true`. Quorum queues have poison-message/delivery-limit behavior depending on the RabbitMQ version and policy; exceeding the limit may dead-letter or drop the message if no DLX is configured. **Quorum data safety protection does not automatically create a DLQ.**

## 11. Spring Boot + Spring AMQP: Quorum Topology, Publisher, and Listener

The example has three independent parts: topology, reliable publish, and transaction-aware consumer.

### 11.1. Dependencies and Configuration

In a Spring Boot project, use:

- `spring-boot-starter-amqp` for `RabbitTemplate` and RabbitMQ listener containers.
- `spring-boot-starter-jdbc` and the PostgreSQL JDBC driver for business transactions.
- Jackson JSON/`ObjectMapper` (typically via Spring Boot JSON support).

```yaml
spring:
  rabbitmq:
    addresses: 10.10.10.11:5672,10.10.10.12:5672,10.10.10.13:5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
  datasource:
    url: ${BILLING_DB_URL}
    username: ${BILLING_DB_USER}
    password: ${BILLING_DB_PASSWORD}
```

The addresses are **lab cluster examples**. In production, use a load balancer/Service Discovery/addresses list with TLS and appropriate topology. Do not hardcode passwords. Verify `addresses`/TLS syntax for the Spring Boot version in use.

### 11.2. Spring AMQP Topology

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuorumAmqpTopology {
    public static final String EXCHANGE = "lab.qq.events";
    public static final String QUEUE = "lab.qq.orders";
    public static final String ROUTING_KEY = "order.created.v1";

    @Bean
    public Declarables quorumOrderTopology() {
        DirectExchange exchange =
                new DirectExchange(EXCHANGE, true, false);
        Queue queue = QueueBuilder.durable(QUEUE)
                .quorum() // x-queue-type=quorum
                .withArgument("x-quorum-initial-group-size", 3)
                .build();
        return new Declarables(
                exchange,
                queue,
                BindingBuilder.bind(queue)
                        .to(exchange).with(ROUTING_KEY));
    }
}
```

**Important:** `QueueBuilder.quorum()` selects the queue type at declaration time; the example also specifies `x-quorum-initial-group-size=3` consistent with the Java lab. **Do not** redeclare an existing classic queue with the same name as quorum. Even with the same queue type, the broker/version may still check property equivalence of arguments; use **a single topology owner** (IaC/Java/Spring) and keep declarations compatible rather than having two applications fight over queue configuration.

### 11.3. Publisher with Correlated Confirms

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class QuorumSpringPublisher {
    private final RabbitTemplate rabbit;

    public QuorumSpringPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void publish(String eventId, String json) throws Exception {
        // Keep eventId stable across retries for the same logical event.
        MessageProperties p = new MessageProperties();
        p.setMessageId(eventId);
        p.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        p.setContentEncoding(StandardCharsets.UTF_8.name());
        p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
                json.getBytes(StandardCharsets.UTF_8), p);
        CorrelationData cd = new CorrelationData(eventId);

        rabbit.send(
                QuorumAmqpTopology.EXCHANGE,
                QuorumAmqpTopology.ROUTING_KEY,
                message,
                cd);

        CorrelationData.Confirm result =
                cd.getFuture().get(10, TimeUnit.SECONDS);
        if (!result.isAck()) {
            throw new IllegalStateException(
                    "Broker NACK: " + result.getReason());
        }
        if (cd.getReturned() != null) {
            throw new IllegalStateException(
                    "Unroutable publish: " + cd.getReturned());
        }

        // Publisher confirmed; business consumer may not have processed it yet.
    }
}
```

**Boundary:** This example uses synchronous waiting for **one event**. Production requires batching/async confirms, timeout/UNKNOWN handling, and a transactional outbox. If `getFuture().get` times out, do not assume the message was definitely not received; keep the eventId and reconcile before retrying.

### 11.4. MANUAL ACK Container

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class QuorumConsumerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory quorumManualFactory(
            ConnectionFactory factory) {
        SimpleRabbitListenerContainerFactory container =
                new SimpleRabbitListenerContainerFactory();
        container.setConnectionFactory(factory);
        container.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        container.setPrefetchCount(5);
        container.setConcurrentConsumers(2);
        container.setMaxConcurrentConsumers(4);
        return container;
    }
}
```

**Spring's `AcknowledgeMode.AUTO` is not the same as AMQP `autoAck=true`**; a Spring AUTO container can ACK after the listener returns. The example below uses MANUAL so the commit/ACK boundary is explicit. Prefetch only limits outstanding deliveries; it is not the Raft quorum size and does not create an exactly-once business effect.

### 11.5. Billing Service: Idempotent Transaction Commit

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record OrderEvent(String eventId, String orderId, int schemaVersion) {}

@Service
class BillingOrderService {
    private final JdbcTemplate jdbc;

    BillingOrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean process(OrderEvent event) {
        int first = jdbc.update(
                """
                INSERT INTO billing_processed_events(
                    consumer_group, event_id)
                VALUES ('billing', ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """,
                event.eventId());

        if (first == 0) {
            return false; // Duplicate event; do not create invoice again
        }

        jdbc.update(
                """
                INSERT INTO billing_invoices(order_id, event_id)
                VALUES (?, ?)
                """,
                event.orderId(), event.eventId());

        // If inserting the invoice fails, the transaction rolls back the processed marker too.
        return true;
    }
}
```

**Do not self-invoke the service method via `this.process(...)`** when relying on Spring proxies for `@Transactional`; extract the service into a separate bean and invoke it through dependency injection as in the listener below.

### 11.6. Listener: Parse, Commit, Then ACK

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

@Component
class QuorumBillingListener {
    private final ObjectMapper mapper;
    private final BillingOrderService service;

    QuorumBillingListener(
            ObjectMapper mapper, BillingOrderService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
            queues = "lab.qq.orders",
            containerFactory = "quorumManualFactory")
    public void consume(Message m, Channel channel) throws Exception {
        long tag = m.getMessageProperties().getDeliveryTag();
        OrderEvent event;

        try {
            event = parse(m);
        } catch (IllegalArgumentException invalid) {
            // Permanent contract error: requires DLX/parking to retain.
            channel.basicReject(tag, false);
            return;
        }

        try {
            boolean applied = service.process(event);
            System.out.printf(
                    "Billing %s eventId=%s%n",
                    applied ? "APPLIED" : "DUPLICATE",
                    event.eventId());
        } catch (DataAccessException transientOrConflict) {
            // Lab: do not ACK; production needs transient vs permanent DB
            // classification, delay/backoff, and a retry budget.
            // Reject false is only safe if DLX/parking is configured.
            channel.basicReject(tag, false);
            return;
        }

        // Transaction committed or duplicate verified:
        channel.basicAck(tag, false);
    }

    private OrderEvent parse(Message message) {
        if (!MessageProperties.CONTENT_TYPE_JSON.equals(
                message.getMessageProperties().getContentType())) {
            throw new IllegalArgumentException("Expected JSON");
        }
        byte[] bytes = message.getBody();
        if (bytes.length == 0 || bytes.length > 64 * 1024) {
            throw new IllegalArgumentException("Body size invalid");
        }

        JsonNode json;
        try {
            json = mapper.readTree(bytes);
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException("Invalid JSON", ex);
        }

        if (json == null || !json.isObject()
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("orderId").isTextual()
                || json.path("orderId").asText().isBlank()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1) {
            throw new IllegalArgumentException("Contract mismatch");
        }
        String eventId = json.path("eventId").asText();
        if (!eventId.equals(
                message.getMessageProperties().getMessageId())) {
            throw new IllegalArgumentException(
                    "AMQP messageId and body eventId mismatch");
        }
        return new OrderEvent(
                eventId,
                json.path("orderId").asText(),
                json.path("schemaVersion").intValue());
    }
}
```

**Important lab note:** In Section 8, the `lab.qq.orders` queue does not yet have a DLX. Running this listener code and rejecting with `requeue=false` can cause the message to be **dropped from the queue** instead of routed to parking. Section 13 adds the DLX policy/destination queue before simulating malformed data. For valuable data, **do not execute the `reject(false)` branch without an appropriate error route**.

### 11.7. A DB Error Branch That Needs Finer Handling in Production

`DataAccessException` can represent many errors: DB connection loss, deadlock, unique constraint conflict because an order already has an invoice from a different event, or schema mismatch. You should not treat every DB exception as transient and hot-requeue it.

Production should:

1. Classify errors by SQLState/error code and business invariant.
2. Transient errors: retry with delay/backoff, cap, and deadline.
3. Permanent/contract errors: reject without requeue **only if a safe DLQ exists**.
4. If the DB commit succeeded but consumer ACK was lost: handle via unique constraints/idempotency.
5. If there are external side effects outside the DB (sending emails, calling payment APIs): use outbox/side-effect idempotency rather than expecting `@Transactional` to roll back HTTP calls.

## 12. Hands-On Three-Member Failover — What to Observe

**Run the lab only on an authorized test RabbitMQ cluster**, not on a production broker. Without a three-node cluster, learners can still practice the publish/consume APIs, but **cannot verify three-replica fault tolerance**.

### 12.1. Lab Assumptions

```text
RabbitMQ version: 4.x or a version supporting quorum queues
Vhost: rabbitmq_lab
Node names: rabbit@rmq-a, rabbit@rmq-b, rabbit@rmq-c
Queue name: lab.qq.orders
Queue type: quorum
Actual group size: 3
Consumer: stopped initially to keep messages in ready state
Publisher: confirms + mandatory enabled
```

**Sequence:** Before stopping a node, **verify via quorum status that all three members are present** and that no other application's data/connections share the cluster.

### 12.2. Step A — Create Queue and Verify

1. Provision a three-node cluster per your lab infrastructure (Docker Compose/Kubernetes/VMs prepared for the lab).
2. Create vhost `rabbitmq_lab` and principal `lab_student`, granting permissions to the lab queues/exchanges.
3. Run `QuorumTopologyLab` (or Spring topology; **do not have both provision simultaneously**).
4. Inspect:

```bash
rabbitmqctl list_queues -p rabbitmq_lab \
  name type durable messages_ready messages_unacknowledged

rabbitmq-queues quorum_status -p rabbitmq_lab lab.qq.orders
```

**PASS when:** type is quorum, membership consists of **three distinct RabbitMQ nodes**, there is a clear leader, and enough members are online. If there is only one member, **stop the failover lab**; do not treat a single-member quorum-type queue as 3-replica HA.

### 12.3. Step B — Publish E1 and Record the Receipt

With the consumer stopped, publish a message `E1`:

```text
Publisher:
  eventId = evt-qq-e1-001
  mandatory = true
  confirmSelect() or correlated confirms
  wait ACK + ensure no basic.return

Broker:
  billing.jobs holds message E1
  confirmed under quorum conditions
```

Record `eventId`, publish timestamp, publisher confirm result, queue member list, and `messages_ready`.

**Expected:** An event confirmed under quorum semantics can be recovered after a leader node failure, provided the remaining nodes retain a majority and data is not destroyed outside the failure assumptions.

### 12.4. Step C — Stop One Member, Specifically the Leader

Identify the current leader node from `rabbitmq-queues quorum_status`. In a Docker lab where container names are verified, an example command is:

```bash
# LAB ONLY; do not run without knowing which container holds the leader.
docker exec rmq-a rabbitmqctl stop_app
```

If the leader is not on `rmq-a`, substitute the verified container. Environments without containers or using an operator follow their own runbooks. `stop_app` **brings down the RabbitMQ application on that node**; it is not a "completely safe" command to test in production.

Next:

1. Verify a new leader is elected on B/C.
2. Observe the brief publisher/consumer interruption and recovery logs.
3. Publish `E2` using a **new publisher/recovered connection**; do not infer a broker ACK merely because `basicPublish` returned.
4. Ensure publish `E2` receives a confirm ACK while 2/3 members remain healthy.
5. Start the Billing consumer to read E1/E2 and reconcile business IDs.

**Expected:** 2/3 members retain quorum so the queue can resume service; confirmed event E1 is not lost solely because A went down. E2 requires a fresh confirm ACK before the producer marks it SENT.

### 12.5. Step D — Recover Node A

```bash
# LAB ONLY on verified container/node.
docker exec rmq-a rabbitmqctl start_app
```

Wait for the member status to show catching up/healthy on the broker. Do not treat "container RUNNING" as "queue member has caught up." Inspect `quorum_status`, storage warnings, and broker logs.

### 12.6. Step E — Loss of Majority (Advanced, Isolated Lab)

Only in a completely isolated environment with a snapshot/recovery plan:

```text
Quorum queue A,B,C
A and B unavailable
C alone
⇒ 1/3: NO QUORUM
```

In this state, **do not record "publish E3 is safe" just because a TCP socket is open**. The publisher may time out, NACK, or hang without a confirm depending on version/network/client. E3's outcome is **UNKNOWN**, with no replicated commit guarantee. After quorum recovers, **reconcile publisher/outbox and consumer idempotency** before retrying.

**Do not take down two production nodes just to prove the theory.** Use controlled network/node simulation in a lab or log/scenario analysis if no dedicated cluster is available.

### 12.7. Sample Observation Table

| Phase | Healthy Members | Quorum? | Expected Observation |
|---|---:|---|---|
| Before failure | 3/3 | Yes | E1 confirmed |
| Leader A fails | 2/3 | Yes | Election/recovery; E1 safe |
| New publish after election | 2/3 | Yes | E2 can be confirmed |
| A recovers | 3/3 | Yes | Member catch-up and health |
| Both A and B fail | 1/3 | No | Cannot safely commit new publishes |
| Majority recovers | 2+/3 | Yes | Queue resumes service, reconcile UNKNOWN |

**These are results to verify in the lab, not pre-executed measurements.** Actual logs may vary in election duration, client reconnects, in-flight messages, cluster version, and failure mode.

### 12.8. Extended Lab — Consumer Redelivery on Failover

A variation:

1. Start the manual-ACK consumer to receive E1.
2. In a transaction, commit a `billing_processed_events(eventId=E1)` row.
3. Simulate losing the consumer connection **before ACK** in the test environment.
4. Observe that E1 can be redelivered after recovery.
5. Verify `billing_invoices` has only **one invoice** thanks to unique keys.

**Takeaway:** Measure the business invariant rather than only counting deliveries. Broker-replicated data does not replace DB transactions.

## 13. Quorum Queues, Poison Messages, and Dead Lettering

A quorum queue protects messages that remain under its responsibility, but **does not fix consumer errors on its own**. Malformed JSON can be redelivered repeatedly; without a retry budget, the system wastes resources or starves valid work.

### 13.1. Reasons a Message Leaves the Source Queue

- Consumer `basicAck`: delivery completed by application decision.
- Consumer `basicReject(tag,false)` or `basicNack(tag,false,false)`: rejected without requeue, potentially dead-lettered if DLX is configured.
- Message TTL expired or queue length policy removed the message.
- Quorum queue exceeded delivery limit/poison handling policy.
- Operator purged/deleted the queue or changed a policy that dropped the message.

**Do not treat every "message is no longer ready" observation as Raft data loss**. It may have been ACKed, dead-lettered, expired, or currently unacked.

### 13.2. Configuring DLX via Policy (Recommended Administration)

In the lab:

```bash
# DLX exchange and target parking queue must be created/bound separately.
rabbitmqctl set_policy -p rabbitmq_lab lab-qq-dlx \
  '^lab[.]qq[.]orders$' \
  '{"dead-letter-exchange":"lab.qq.dlx","dead-letter-routing-key":"dead.order"}' \
  --apply-to queues
```

This is a **standard dead-letter policy**, **not yet enabling the at-least-once dead-letter strategy**. The `lab.qq.dlx` exchange and destination queue/binding `dead.order` must exist before relying on DLX. Avoid overly broad `.*` regex policies on vhosts shared by multiple applications.

Additional Spring topology example:

```java
DirectExchange dlx =
        new DirectExchange("lab.qq.dlx", true, false);
Queue parking = QueueBuilder
        .durable("lab.qq.parking")
        .build();
Binding parkingBinding =
        BindingBuilder.bind(parking).to(dlx).with("dead.order");
```

This is a **snippet**; when using it, declare the beans/declarables alongside your existing topology and import `Binding`, `BindingBuilder`, `DirectExchange`, `Queue`, and `QueueBuilder`. **Do not configure TTL to automatically loop parking back into work** without retry limits and ownership.

### 13.3. Default Quorum Dead-Lettering Is Still At-Most-Once

A common misconception:

> A Raft-replicated quorum source queue **does not mean** internal publishing through a DLX to a DLQ is confirmed at the target.

A quorum queue's default dead-letter strategy is **`at-most-once`**. If the DLX is missing, the binding is wrong, or the target is unavailable, a dead-lettered message can be lost in transit. Quorum does not automatically turn DLX into a distributed transaction.

### 13.4. Opt-In Quorum At-Least-Once DLX (Advanced)

When dead letters must be retained more safely, RabbitMQ supports a strategy **specifically for quorum source queues**, with prerequisites (check your broker version):

- Source queue type is `quorum`.
- `dead-letter-strategy=at-least-once`.
- `overflow=reject-publish`, not `drop-head`.
- Valid `dead-letter-exchange` and target routing exist.
- The `stream_queue` feature flag is enabled if required by the version.
- Sufficient capacity, since the source **holds pending dead letters** until target queues confirm.

```bash
# LAB ONLY; test this policy once DLX/binding/target are ready.
rabbitmqctl set_policy -p rabbitmq_lab lab-qq-safe-dlx \
  '^lab[.]qq[.]orders$' \
  '{"dead-letter-exchange":"lab.qq.dlx","dead-letter-routing-key":"dead.order","dead-letter-strategy":"at-least-once","overflow":"reject-publish","max-length":10000}' \
  --apply-to queues
```

**This replaces the policy above**; do not keep two policies with matching regexes at the same priority and guess which wins. If the queue has hardcoded corresponding `x-arguments`, the policy may **not override** them; verify the effective config.

**Operational warning:** Downgrading from at-least-once to at-most-once, or changing overflow to `drop-head` while the source still holds unconfirmed dead letters, can **delete those pending dead letters**. Never use this as a shortcut to "clear a full production queue."

### 13.5. Default Delivery Limit by Version

In modern RabbitMQ versions, quorum queues have a **poison-message delivery limit**, with RabbitMQ 4.0 changing the default to **20**. When a message hits the limit:

- If a valid DLX/target exists, it can be dead-lettered with reason `delivery_limit`.
- If no DLX exists, the message may be dropped — the queue does not keep it forever.
- Exactly what counts as a failed delivery/requeue depends on the RabbitMQ version and behavior; do not treat a single header count as a complete business retry budget.

**Always check the cluster's version and policies**. Do not document that "quorum queues retry forever," because that is no longer true under the default configuration from RabbitMQ 4.0 onward.

### 13.6. An Empty DLQ Can Be a Warning Sign

An empty DLQ does not automatically mean zero failed messages: the DLX might lack an exchange/binding, the target might be rejecting, or the app might be ACKing errors. Monitor the source queue, dead-letter metrics/errors, destination health, and business status together.

### 13.7. Transient Messages at the Source Still Require Thought for the Destination

According to RabbitMQ quorum-queue documentation, messages published to a **quorum source queue** are persisted to disk by the quorum mechanism regardless of whether the original delivery mode was `1` (transient) or `2` (persistent). However, when the broker **dead-letters** a message, **the original delivery mode is preserved**.

```text
Source = quorum queue
Original deliveryMode = 1 (transient)
DLX target = classic durable queue

⇒ Raft source persistence DOES NOT make a dead-lettered message
  persistent in a classic target queue.
```

If a message in a classic DLQ must survive a restart, the target must be durable and the original message must use persistent delivery mode; also evaluate **dead-letter hop safety** separately, because a quorum source defaults to **at-most-once DLX transfer**. A durable target cannot recover a dead-letter publish that never arrived.

## 14. Member Management: Adding a Cluster Node Does Not Automatically Add Replicas

A quorum queue has a **separately managed set of members**. When adding RabbitMQ node D to an existing cluster of A, B, C, the `billing.jobs` queue does not automatically grow from three to four members simply because node D joined the cluster.

### 14.1. Three Distinct Operations

| Operation | What Changes? | What Does Not Change? |
|---|---|---|
| Add a RabbitMQ node to the cluster | Cluster gains a broker node | Does not automatically add a member to all existing quorum queues |
| Add a **queue member** | Queue's membership/replication set changes | Does not automatically change business consumer semantics |
| **Rebalance leader** | Redistributes queue leaders across existing members | **Does not** change the count or placement of queue replicas |

### 14.2. Check Before Managing

```bash
rabbitmq-diagnostics cluster_status

rabbitmq-queues quorum_status -p rabbitmq_lab lab.qq.orders
```

Check:

- Which nodes are online/offline?
- Where is the current leader located?
- Which nodes hold the queue's members?
- Does the queue still have a majority?
- Does the node to be removed host critical members for many queues?
- Could disk pressure or catch-up lag risk losing majority during maintenance?

### 14.3. Member Management Commands

**These are reference commands; do not run them in production without a change plan**:

```bash
# Read first and verify exact vhost/queue/node names.
rabbitmq-queues add_member -p rabbitmq_lab lab.qq.orders rabbit@rmq-d

# Only when removing an old member is genuinely needed (after verifying majority).
rabbitmq-queues delete_member -p rabbitmq_lab lab.qq.orders rabbit@rmq-a

# Rebalance queue LEADERS (does not increase or move replicas).
rabbitmq-queues rebalance quorum
```

**Condition:** Membership changes are Raft state changes and require an active quorum. When replacing an old node, it is safer to **prepare the new node, add the member and wait for catch-up, and only then decommission the old node**, following the procedure supported by your version.

### 14.4. Do Not Confuse Increasing Group Size with Immediate Fault Tolerance Gain

If you have group A,B,C and add D, the four-member group has a majority of **3**, still tolerating only one member failure. Adding E to reach **5 members** raises majority fault tolerance to **2**, but only after the membership change and catch-up complete and actual topology is verified.

```text
3 members: quorum=2, tolerated=1
4 members: quorum=3, tolerated=1
5 members: quorum=3, tolerated=2
```

Do not add members indiscriminately: each extra member increases replication, storage, recovery cost, and operational complexity.

### 14.5. Leader Locator and Leader Balance

A node can become a hotspot when too many queues place their leader on that same node. RabbitMQ provides the `queue-leader-locator` policy/config to guide initial leader selection and a rebalance tool.

Note:

- **Leader placement** is not **membership placement**.
- Balancing leaders does not ensure members are spread across availability zones.
- A RabbitMQ node can be the leader for queue A, a follower for queue B, and not a member of queue C.
- Rebalancing can cause brief fluctuations/interruptions; measure on staging and run inside a change window.

### 14.6. Continuous Membership Reconciliation (CMR)

RabbitMQ supports **continuous membership reconciliation** in corresponding versions/configurations so quorum queues can adjust membership toward a target group size.

However, **do not rely on CMR as an instant patch for every node failure**:

- Not every temporary node outage immediately triggers member replacement.
- Adding/removing members still depends on quorum and cluster membership.
- Operator intervention is still required in various scenarios.
- You must verify version-specific config/behavior and measure actual membership rather than assuming from target group size.

### 14.7. Three-Member Maintenance Plan Without Breaking Quorum

For queue members A, B, C:

1. Verify all three are healthy and majority is intact.
2. Stop **one node** according to plan.
3. Observe 2/3 remaining and producer confirms resuming after failover.
4. Restart that node and **wait for catch-up/healthy status**.
5. Only then begin maintenance on the next node.

**Do not** restart A and B simultaneously thinking "the cluster has three nodes so it will probably survive." With only C (1/3) left, the quorum queue may become unavailable.

### 14.8. Changing Availability Zones or Cluster Topology

In versions supporting zone-based placement, operators can use node tags/placement policies to avoid **sharing a single fault domain**. However, setting a new rule **does not automatically move all existing queue members**. Explicit member management/migration and output verification are still required.

## 15. Monitoring Quorum Health and Confirmed Data

### 15.1. Monitor Two Layers: Broker + Business

A proper HA dashboard needs:

| Signal | What It Indicates | Inference to Avoid |
|---|---|---|
| Cluster node online/offline | Broker process is running | Does not prove every quorum queue has a majority |
| Quorum queue members online | How many replicas remain serving the queue | Do not look only at total cluster node count |
| Queue leader status/elections | Whether a leader exists / recently failed over | Leader change does not automatically mean confirmed data was lost |
| Publisher confirm latency | Commit/quorum cost, network/disk health | Does not reflect whether Billing has processed it |
| Publisher NACK/timeout/returns | Publish error or unknown outcome | Timeout ≠ message definitely lost |
| Ready/unacked/consumers | Backlog/in-flight deliveries | Ready=0 ≠ saga completed |
| Consumer redeliveries | ACK/connection/failure loop | Redelivery does not mean broker invented extra business events |
| Quorum delivery-limit events | Poison messages/excess failed deliveries | Need to check DLX/parking target |
| Disk/memory alarms, Raft log size | Capacity, write pressure, catch-up | Restarting does not fix a full disk |
| Business processed IDs/DB commit | Actual business outcome | Requires idempotency/tracing |

### 15.2. Useful CLI Commands in the Lab

```bash
rabbitmqctl list_queues -p rabbitmq_lab \
  name type durable consumers messages_ready messages_unacknowledged

rabbitmq-queues quorum_status -p rabbitmq_lab lab.qq.orders

rabbitmq-diagnostics cluster_status
```

For time-series monitoring, prefer the RabbitMQ Management API/Prometheus metrics and dashboards tailored to your actual RabbitMQ version. **Exact metric names vary by plugin/version**; do not assume suggested example names are always present by default.

### 15.3. Alerts Should Tie Directly to Risk

| Alert | Reason |
|---|---|
| Quorum queue **lost majority** | May be unable to accept/deliver messages, SLO breached |
| Queue at bare majority with another node scheduled for maintenance | Zero safety margin left for another failure |
| Rising leader elections | Network/disk/node instability, risk of confirm timeouts |
| Rising publisher confirm latency/NACK/UNKNOWN | Publish path no longer meets safety requirements |
| Growing Ready backlog / oldest message age | Consumer/DB slow or down |
| Rising redeliveries/delivery-limit hits | Poison loops, consumer crash/ACK issues |
| Source/DLQ storage nearing full | Risk of rejected publishes or policy-driven message drops |
| Business event "confirmed by broker" past deadline without being applied | Outbox/consumer/DB stuck, end-to-end reconciliation needed |

Do not rely on a single alert like "queue has > 1000 messages": a single stuck high-value order can still violate an SLO.

### 15.4. Finding the Right Queue During an Incident

For example, an error report says "Billing did not issue an invoice for order-9001." Investigate:

```text
1. Order outbox:
   eventId, sent/unknown, publisher confirm/return?

2. Routing:
   correct exchange, billing.jobs binding still matches?

3. Quorum:
   billing.jobs members A,B,C? leader? majority online?

4. Delivery:
   messages_ready/unacknowledged? consumer connected?

5. Billing:
   DB processed_event / invoice row? ACK redelivery logs?

6. DLQ:
   rejected/expired/delivery_limit, DLX target route?

7. Reconcile:
   Business outcome and recovery owner, not just broker status.
```

### 15.5. What Not to Do During an Incident

- Do not `purge` an important queue without classifying the messages first.
- Do not delete/redeclare a quorum queue to "reset Raft" if data remains.
- Do not force a minority to accept writes using unsupported workarounds.
- Do not disable publisher confirms to "speed things up" when disk/replication is slow.
- Do not downgrade dead-letter strategy to at-most-once while critical dead letters are pending without evaluating data loss.
- Do not run rolling restarts simultaneously across multiple members just because a few cluster nodes are UP.

## 16. Cost and Limits of Replication

### 16.1. Why Does Quorum Have Overhead?

Every publish/state change requires quorum log replication, and members write data/logs and execute Raft consensus. This adds:

- **Disk writes** across multiple nodes, snapshots, log compaction, and recovery.
- **Network traffic** between leader and followers.
- **CPU and memory** for Raft state, channels, and queues/consumers.
- **Latency** on publisher confirms, affected by slow nodes/disks/networks.
- Operational overhead in maintaining membership, leader distribution, upgrades, and incidents.

Therefore, claiming "quorum queues are faster than classic queues in every case" is false. Quorum **prioritizes majority safety/HA** and must be benchmarked under realistic workloads.

### 16.2. Storage Estimation for Intuition, Not Blind Sizing

Suppose:

```text
Average message body:      4 KiB
Backlog messages:          100,000
Group size:                3 members

Raw payload:
  100,000 × 4 KiB ≈ 390.6 MiB / logical queue

Counting one copy per member:
  ≈ 1,171.9 MiB raw payload across 3 members

EXCLUDING:
  Raft log, metadata, indexes, segments, overhead, free space,
  disk pressure, snapshots, and temporary recovery copies.
```

This is only a **low-level payload estimate**, not a RabbitMQ disk-utilization guarantee. For sizing, measure on the same version/disk with realistic message size distributions, producer rates, consumer ACK rates, and failure-recovery profiles.

### 16.3. Long Backlogs Are Not Free

A quorum queue holding many millions of messages can consume substantial disk and hurt recovery/latency. When you need **fan-out + repeatable reading + long retention**, RabbitMQ Stream is usually worth evaluating instead. Quorum suits **work items that are processed and ACKed**, not long-term data lakes.

### 16.4. Replication Does Not Replace Load Limiting

If producers send 5,000 msg/s while consumers process 3,000 msg/s:

\[
\Delta \text{backlog} \approx 5000-3000 = 2000\ \text{msg/s}
\]

As the backlog grows, all three replicas must store the growing state. You need:

- Backpressure/limits on in-flight publishes.
- Consumer prefetch/concurrency matched to DB capacity.
- Queue max-length/max-length-bytes with an overflow policy whose consequences are clear.
- Alerts on oldest message age and disk alarms.
- Retry backoff; prevent poison messages from disrupting consumers.

**Do not treat a queue length limit as an automatic "safety mechanism"**: `drop-head` can drop old messages and `reject-publish` can reject new ones; producers must handle NACKs/timeouts and outbox recovery.

### 16.5. 3, 5, or 7 Members?

Typically:

- **3 members:** sensible baseline to tolerate one member failure.
- **5 members:** consider when the business must tolerate two member failures and resources allow.
- **7 members:** high cost/latency/catch-up overhead, rarely needed; choose only after benchmarking and failure analysis.

RabbitMQ docs warn that throughput can degrade beyond a certain member count due to consensus/replication overhead. Never assume "more replicas = faster or absolute safety."

### 16.6. Durability Tests Should Match Actual RPO/RTO

Measure:

1. P50/P95/P99 publish ACK latency at 3/3 and 2/3 members.
2. Number of publishes with UNKNOWN/NACK outcomes during failover.
3. Election and reconnect durations.
4. Number of confirmed messages reconcilable after the failure.
5. Redeliveries/duplicate business effects after reconnect.
6. Disk/log catch-up after the node returns.

An RPO target of "zero loss of confirmed messages during one node crash in a three-member group" must be **tested with explicit failure assumptions**. RTO is the time until the queue and clients **actually** resume serving, not just when the broker reports the leader is UP.

## 17. Security and Protection Against Data-Destroying Operations

### 17.1. Replication Does Not Protect Against Erroneous Admin Actions

If someone with `configure`/admin permissions deletes `billing.jobs` or applies a policy that drops messages, Raft will not keep an "outside delete" copy to roll back to. Replication protects against **node failures within quorum assumptions**, not against:

- Role-based access control for configure/write/read.
- Approvals/change logs when deleting or altering queues.
- Retention/backups and practiced restore drills.
- Auditing for DLQ replay/compensation.
- Incident procedures and two-person authorization for critical data.

### 17.2. Application Permissions

Recommended:

| Component | Least-Privilege Permissions |
|---|---|
| Order publisher | Write to the specific exchange; no cluster admin needed |
| Billing consumer | Read from the specific queue + write to result exchange if needed |
| Topology/IaC deployer | Configure queues/exchanges/bindings within scoped vhost/pattern |
| SRE/cluster operator | Manage membership/policies under change control |
| DLQ reviewer | Read/audit per business need; cannot arbitrarily purge any queue |

### 17.3. Cluster Security

- TLS/client authentication over untrusted networks.
- Protect inter-node traffic/Erlang cookies and host/container permissions.
- Isolate vhosts and staging/production environments.
- Never publish credentials or customer PII directly in headers/logs.
- Prevent data exfiltration via DLQ dumps, raw message exports, and Management UI access.

**Security and replication address different risk layers**. A three-replica cluster can still lose data due to excessive admin privileges or buggy application code that ACKs erroneously.

## 18. How to Migrate from a Classic Queue to a Quorum Queue

### 18.1. Queue Type Is Not a Runtime Policy

If you currently have:

```text
Queue: billing.jobs
Type: classic
Backlog: 50,000 persistent messages
```

then changing Java/Spring to:

```java
channel.queueDeclare(
        "billing.jobs",
        true, false, false,
        Map.of("x-queue-type", "quorum")
);
```

**does not** convert the old queue to quorum in place. RabbitMQ may reject it with `PRECONDITION_FAILED` because queue properties are not equivalent. Deleting the old queue and redeclaring a new one **deletes the backlog** — it is not migration.

### 18.2. Reconciled Migration Plan

Suppose migrating `billing.jobs` (classic) to `billing.jobs.v2` (quorum):

1. Record existing exchanges/bindings, consumer groups, queue arguments, queue depth, and source policies.
2. Create the **newly named** quorum queue, verify 3/3 membership, and confirm compatible publisher/consumer configs.
3. Declare DLX/parking for the new queue and verify overflow/delivery-limit/retention for the broker version.
4. Plan the routing cutover: canary publisher, single test event, then controlled shift of new traffic to v2.
5. Drain or backfill the old backlog using **confirmed republish + ACK source after confirm**, avoiding dual-write data loss.
6. Keep `eventId` unchanged and ensure idempotency in the Billing DB; duplicates may occur during cutover.
7. Reconcile counts/IDs/DB outcomes across both queues, DLQ, and outbox.
8. Decommission the classic queue only after the backlog is cleared, zero unacked remain, and the owner approves.

**Do not** treat the target quorum queue as an "atomic message move destination" during client republishing. If the client publishes successfully and crashes before ACKing the classic source, the message can exist in both places — requiring consumer idempotency.

### 18.3. Comparing the Two Architectures During Cutover

```mermaid
flowchart TD
    E{"Main exchange"}
    E -->|"old route"| C[("billing.jobs<br/>classic")]
    E -->|"new route"| Q[("billing.jobs.v2<br/>quorum")]
    C --> OLD["Old Billing Consumer"]
    Q --> NEW["New Billing Consumer"]
    OLD --> DB[("Billing DB<br/>eventId unique")]
    NEW --> DB
```

**Do not** enable both old and new bindings simultaneously without controlling duplicates and business ordering. When an exchange routes one event to two queues, **both consumers can process the same business event**, causing duplicate side effects unless the DB guards against it.

### 18.4. Migrating Legacy Mirrored Classic Queues

If a legacy system runs RabbitMQ 3.x with classic mirrored queues, that architecture **is no longer a classic queue replication mechanism in RabbitMQ 4.x**. Upgrade paths must follow official version-specific migration guides (such as blue–green migration) and verify feature compatibility.

Do not use legacy `ha-mode` snippets as if they created quorum members in newer versions.

### 18.5. Safety Still Depends on Publisher and Consumer

Merely changing the queue type from classic→quorum while keeping:

```text
Publisher: basic.publish then immediately delete outbox row
Consumer: auto-ACK before DB commit
Business: no unique event ID
```

**will not** achieve end-to-end data safety. Fix application semantics alongside the migration.

## 19. Troubleshooting: Why Is Quorum Not as Safe as Expected?

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Queue type shows as classic | `x-queue-type=quorum` not declared or unexpected DQT | Management UI, `list_queues name type` |
| Queue type is quorum but has only 1 member | Too few cluster nodes at declaration or small initial group size | `quorum_status`, initial group size, member management |
| Cluster has 5 nodes, but queue loses quorum when 2 nodes go down | Members concentrated on the failed nodes; queue only has 3 members | Per-queue membership, not cluster size |
| `basicPublish` throws no exception, yet message is lost | Publisher confirms/`mandatory` not enabled | `confirmSelect`, returns, outbox |
| Publisher confirm timeout | Leader election, slow network/disk, partition | Record UNKNOWN, do not assume definitively failed |
| Producer ACK received, but Billing has no invoice | Consumer not running, DB error, routing mismatch or unapplied | Routing, ready/unacked, Billing processed IDs |
| `PRECONDITION_FAILED` when declaring queue | Existing queue has different type/arguments | Do not delete; migrate or unify declarations |
| Producer NACK/blocked after node loss | Lost quorum/disk alarm/queue limits | Quorum health, disk/memory, rejected publishes |
| Consumer redelivers after restart | Delivery not ACKed / ACK lost | DB idempotency, manual ACK after commit |
| Same order received twice with `redelivered=false` | Producer retried publish creating two physical copies | Stable `eventId`, unique inbox |
| Queue `messages_ready=0` while app is stuck | Delivery unacked or in DLQ, DB effect uncommitted | Ready/unacked/DLQ/business state |
| Poison message dropped after several attempts | Delivery limit, missing DLX | Broker version/policies, `x-death` reason |
| DLQ empty despite many rejects | Missing DLX/binding or default at-most-once transfer failed | Source policy, target route/availability |
| DLQ holds messages while source fills up | Quorum at-least-once DLX, target not confirming | Pending dead letters, source resource limits |
| Restarted member fails to catch up | Disk/network/log catch-up; member health | `quorum_status`/logs, avoid maintenance on other nodes |
| Leader rebalance finished, but replicas still not spread across zones | Rebalance only moves leaders, not membership | Zone-based member placement/migration |
| Added new RabbitMQ node, quorum queue still has 3 members | Membership does not auto-grow by default | `add_member`/`grow`/CMR config, actual members |
| Slow quorum writes | Disk fsync/replication, network RTT, majority health | P95/P99 confirms, disk, network, workload |
| Queue full and publishers rejected | `reject-publish`/resource alarms | Capacity/consumer throughput, outbox retry |
| Message lost after admin purge | Purge intentionally clears ready work | Audit/backup/permissions, not a Raft failure |

### 19.1. Minimum Diagnostic Order

```text
1. Identify the exact vhost and actual queue.
2. Inspect type, members, leader, and majority.
3. Check publish outcome: ACK/NACK/timeout/RETURN.
4. Check queue ready/unacked and consumer connections.
5. Check consumer ACK timing & DB processed_event.
6. Check DLX/parking/delivery-limit/TTL/overflow.
7. Check logs, disk/memory/network, election events.
8. Reconcile eventId & business state before retrying/replaying.
```

### 19.2. Do Not Confuse Catch-Up Lag with Confirmed Data Loss

After a node restart, a queue may need time to recover and synchronize. During that window, a Management screen may show the queue not yet ready or fluctuating ready counts. **Do not jump to the conclusion that data was lost** before inspecting quorum, Raft catch-up, actual publisher receipts, and broker logs.

### 19.3. Conversely: Do Not Treat a Confirm Timeout as an ACK

If a producer receives no confirm after 10 seconds, **never mark the outbox row SENT** just because the Management UI shows queue depth increasing. That depth could belong to other messages or an unreconciled copy.

Instead: store `UNKNOWN`, preserve the eventId, retry/reconcile under policy, and keep receivers idempotent.

## 20. Quorum Replication and Data Safety Test Matrix

**This is a test plan, not executed test results.** Tests that intentionally stop nodes or partition networks are permitted only on an isolated lab cluster with a snapshot/recovery plan.

| ID | Scenario | Evidence / Expectation |
|---|---|---|
| T1 | Declare quorum queue on 3-node cluster | Type quorum, 3 distinct members when sufficient nodes exist |
| T2 | Quorum group size 1 on 3-node cluster | Cannot tolerate 1 member failure; do not claim HA |
| T3 | Declare durable classic queue | Does not automatically create replicated members |
| T4 | Quorum 3 members, quorum threshold | 2/3 is majority |
| T5 | Quorum 5 members, quorum threshold | 3/5 is majority, tolerates 2 member faults |
| T6 | Quorum 4 members, quorum threshold | 3/4, tolerates only 1 fault |
| T7 | 5-node cluster, queue has only 3 members | Non-member nodes do not contribute to queue quorum |
| T8 | Three-member queue, follower C down | A,B form majority, can continue confirming writes |
| T9 | Three-member queue, leader A down | B,C elect leader, brief pause/reconnects may occur |
| T10 | Three-member queue, A and B down | C lacks majority; new publishes must not be assumed safe |
| T11 | 2–1 partition, producer on majority side | Can maintain leader/commit after stabilization |
| T12 | 2–1 partition, producer only sees minority | No majority; publishes may timeout/fail |
| T13 | 2–2 partition of 4-member group | Both sides lack majority |
| T14 | Publish E1, receive confirm ACK, then leader fails | E1 not lost from single leader failure while majority/disk intact |
| T15 | Publish E2, confirm ACK lost on network | Outcome UNKNOWN, retry may duplicate |
| T16 | Publish to exchange matching no queue, `mandatory=true` | `basic.return` even though confirm ACK may arrive |
| T17 | Publish routed to Analytics but not Billing | `basic.return` may not fire; must verify bindings |
| T18 | Publish one event to 2 target queues (quorum+classic) | Confirms do not mean only the quorum target received it |
| T19 | Publisher retries using new eventId for same order | Risk of business duplicate; must preserve event ID |
| T20 | Publisher outbox crashes before publish | PENDING row remains and relay resumes |
| T21 | Outbox relay crashes after confirm before SENT | May send duplicate; consumer is idempotent |
| T22 | Consumer DB commits then ACK is lost | Redelivery; unique event ID prevents duplicate invoice |
| T23 | Consumer ACKs before DB commit then crashes | Business work can be lost; test must catch design flaw |
| T24 | Consumer `autoAck=true`, handler fails after delivery | No proper retry guarantee |
| T25 | Consumer `reject(false)`, no DLX configured | Message may be dropped; no automatic DLQ |
| T26 | Quorum source default DLX strategy | At-most-once, not automatically confirmed into DLQ |
| T27 | Quorum at-least-once DLX with prerequisites, target unavailable | Source holds pending and may experience pressure |
| T28 | Quorum DLX at-least-once with `overflow=drop-head` | Does not take intended effect; falls back to at-most-once |
| T29 | Downgrade strategy at-least-once→at-most-once while pending exist | Risks deleting unconfirmed pending dead letters |
| T30 | Quorum poison message exceeds delivery limit | Dead-lettered/dropped per policy/version; does not retry forever |
| T31 | Add node D to 3-node cluster | Existing queue does not automatically gain 4 members |
| T32 | Rebalance leaders | Leader distribution may change, membership does not |
| T33 | Add member then stop a node before catch-up | Cannot assume 4-member topology healthy; monitor Raft state |
| T34 | Rolling restart one member at a time, waiting for catch-up | Does not lose quorum during planned maintenance |
| T35 | Restart two members simultaneously in 3-member group | Can lose quorum, interrupting the queue |
| T36 | Zone containing all 3 members fails | Quorum cannot survive common-mode failure |
| T37 | Three zones, one member per zone, one zone fails | 2/3 members remain if other zones are healthy |
| T38 | Very deep quorum queue backlog and disk nearly full | Requires quotas/alerts/backpressure, do not assume infinite replication |
| T39 | Queue purged/deleted by operator | Replication is not backup/undelete |
| T40 | Redeclare classic queue with same name as quorum | Property conflict, requires migration |
| T41 | Quorum queue declared with different arguments in Java vs Spring | Verify equivalence, unify topology ownership |
| T42 | 3 nodes online, but queue members on A,B,C with A,B down | Other cluster nodes do not rescue quorum automatically |
| T43 | Queue `ready=0`, `unacked>0` | Consumer still holds pending ACK, business may not be done |
| T44 | Queue `ready=0`, consumer ACKed but DB rolled back | Business effect can be lost, not a Raft bug |
| T45 | Message expired by TTL while quorum healthy | Expiration is policy, not replication data loss |
| T46 | Fast quorum publish but slow consumer | Backlog/disk grows across members |
| T47 | 5-member quorum survives two node crashes | 3/5 quorum remains, verify election/confirm |
| T48 | RabbitMQ node process up, but queue lacks majority | Queue-level unavailable, do not rely on overall cluster health |
| T49 | Consumer sees `redelivered=false` on duplicated business event | Publisher duplicated physical messages, check DB ID |
| T50 | Message publisher-confirmed, Billing result missing | Confirm is only broker data safety; inspect delivery/DB/outcome |

### 20.1. Four Invariants to Prove

1. **Data safety within the failure model:** Messages publisher-confirmed before an allowed member failure remain readable/reconcilable while majority holds.
2. **No split-brain writes:** A minority cannot independently commit a new history for the same quorum queue.
3. **At-least-once handling:** Unacked consumer deliveries may redeliver; business handlers must not produce duplicate side effects.
4. **Do not confuse transport with business:** Publisher ACK/empty queue does not prove Billing invoice committed.

### 20.2. Test Case Recording Template

```text
test_id
rabbitmq_version
queue_name / vhost
queue_type
member_nodes / leader / quorum_threshold
publisher_confirm_mode / mandatory
event_id / publish_attempts
fault_injection_point
expected_confirm / return / delivery
observed_member_health / leader_election
observed_message_ids / business_DB_rows
PASS / FAIL / INCONCLUSIVE
```

**Do not claim "50 tests PASS" simply because this document lists 50 test rows**. Execute them, capture outputs, and verify invariants in an appropriate environment during QA/lab steps.

## 21. Hands-On Exercises and Worked Scenarios

### Exercise 1 — Distinguishing Durability and Replication

An application declares a classic queue with `durable=true` and publishes persistent messages. The entire disk holding the queue on node A is permanently lost.

**Question:** Can the messages be recovered from node B simply because A and B belong to the same RabbitMQ cluster?

**Answer:** No. A durable classic queue does not automatically replicate its data to all cluster nodes. Evaluate backups, upstream outbox, or quorum queues if node fault tolerance is required.

### Exercise 2 — Calculating Majority for Three Members

`orders.q` has members A, B, C. B and C are alive; A was the old leader and failed.

**Answer:** Quorum requires 2, so B and C can elect a leader and serve after an election/recovery window. Previously confirmed messages are designed to remain safe under quorum data safety conditions.

### Exercise 3 — Five-Member Group

A queue has A, B, C, D, E. A and C fail.

**Answer:** Quorum is 3; B, D, and E provide 3/5 ⇒ can continue. If B also fails ⇒ 2/5 remain, losing quorum.

### Exercise 4 — Why Are 4 Members Usually No Better Than 3?

How many confirmations does a four-member group require, and how many failures can it tolerate?

**Answer:** Majority = 3, tolerating at most 1 failure — the same as a three-member group. It consumes extra resources without increasing simultaneous tolerated member failures.

### Exercise 5 — Five-Node Cluster, Three-Member Queue

Cluster A, B, C, D, E. `billing.jobs` has members A, B, C; A and B are down while D and E are up.

**Answer:** The queue has only 1/3 left and lacks a majority, even though three cluster nodes (C, D, E) are online. D/E do not automatically become members of the queue.

### Exercise 6 — Single-Node Local Cluster

You declare `x-queue-type=quorum` on a single-node local RabbitMQ and see it succeed.

**Question:** Do you have 3-replica HA yet?

**Answer:** No. A single-member quorum queue works functionally, but has zero fault tolerance if that node fails. Verify actual membership/cluster configuration.

### Exercise 7 — Publisher Missing Confirm Mode

Order Service calls `basicPublish` and the program throws no exception.

**Answer:** You do not yet know whether the message is safe under quorum. Enable publisher confirms, handle ACK/NACK/timeout/returns, and persist publish intent in an outbox for important workflows.

### Exercise 8 — Confirm ACK Received, but Billing Has No Invoice

Order received a confirm ACK from RabbitMQ for event E; Billing shows no invoice.

**Answer:** ACK means the broker accepted the publish, not that Billing committed. Check bindings, ready/unacked counts, consumer logs, DLQ, Billing DB processed IDs, and crash/retry windows.

### Exercise 9 — Confirm Lost After Broker Commit

A producer sends E; the broker commits and sends ACK, but the TCP connection drops before the producer receives it.

**Answer:** The producer's outcome is UNKNOWN; retrying may create a duplicate. Keep `eventId` unchanged and make consumers idempotent.

### Exercise 10 — Consumer ACK Lost

Billing creates an invoice and commits the DB, then the delivery ACK is lost during leader failover.

**Answer:** The broker may redeliver E. Use unique `eventId` and order business keys to ACK the duplicate without creating a second invoice.

### Exercise 11 — Consumer ACKs Too Early

Billing calls `basicAck` and then starts the DB transaction. The DB rolls back.

**Answer:** The opportunity to process the work may be lost because RabbitMQ was told the work finished. Quorum replication cannot rescue an already-ACKed message. Always commit before ACKing.

### Exercise 12 — Minority Partition

A and B can communicate; C is network-partitioned. A client connects to C.

**Answer:** Quorum is on the A,B side. C alone cannot independently confirm writes for the same quorum queue. The client may block/timeout/fail or need to reconnect to a serving node.

### Exercise 13 — Rebalancing Leaders

An operator runs `rabbitmq-queues rebalance quorum` and thinks every queue is now replicated onto a new node.

**Answer:** Incorrect. Rebalance adjusts leader placement; membership placement requires add/grow/shrink/migration or CMR depending on version/configuration.

### Exercise 14 — Replacing a Node During Maintenance

Queue A, B, C. An operator wants to replace node A with D.

**Suggested answer:** Check majority/health, prepare D, perform a controlled member migration/add/catch-up, and only then remove A using version-supported RabbitMQ tools. Do not remove A or stop B/C without confirming quorum remains intact.

### Exercise 15 — Three Containers on One Host

RabbitMQ has A, B, C on the same physical server. The server loses power.

**Answer:** All three members fail simultaneously. Quorum replication across containers **does not** protect against shared host failure. To tolerate host/zone failure, place members across independent failure domains.

### Exercise 16 — Poison Message After Retry Limit

Malformed JSON in a quorum queue is repeatedly rejected/requeued by consumers; there is no DLX.

**Answer:** Depending on version/policy, the message may be dropped once it exceeds the delivery limit (RabbitMQ 4.0 default 20). Configure DLX/parking, permanent/transient classification, and retry budgets; do not assume data safety retains poison messages forever.

### Exercise 17 — Does a Quorum DLQ Automatically Make Dead-Lettering Safe?

The source is quorum and the target DLQ is also quorum, but the source keeps the default dead-letter strategy.

**Answer:** No. Default native dead-letter transfer is still at-most-once; at-least-once DLX must be enabled on the quorum source with `reject-publish` and its prerequisites.

### Exercise 18 — Choosing Quorum vs. Stream for Event History

An application needs five consumer groups able to replay `order.created` over 30 days.

**Answer:** Consider RabbitMQ Stream/append-only log, as each group needs repeatable reads/offsets/retention. A quorum work queue is for jobs needing completion ACKs, not long-term multi-group history replay.

### Exercise 19 — Quorum Queues and Compliance Data

A system uses 5-member quorum queues and wants to "never lose a message," even if an admin deletes the queue.

**Answer:** No such guarantee exists. Replication protects confirmed data within the failure model, not against deletion/undelete. Enforce permission audits, backup/restore, and dedicated compliance/retention policies.

### Exercise 20 — Backlog Estimation

Producer 2,000 msg/s, consumer 1,500 msg/s, running for 10 minutes. Assume no TTL/drop/reject and steady rates.

**Answer:** Backlog grows by roughly `(2000−1500) × 600 = 300,000 messages`. With a three-member quorum queue, the same backlog increases disk/log replication pressure across multiple nodes. Improve consumer throughput or apply backpressure.

### Exercise 21 — Publisher Confirm ACK + Mandatory Return

Published to an existing exchange with no matching binding. The broker emits `basic.return` then confirm ACK.

**Answer:** Do not mark as delivered to the destination queue. Confirm ACK does not replace routing; a returned message is unroutable.

### Exercise 22 — Leader Failover Test Result

You stop leader A, see a 2-second publisher timeout then reconnect; E1 is still intact, but E2 was attempted twice.

**Answer:** This does not indicate a quorum defect. Confirmed E1 survived, and E2 may have duplicates due to an UNKNOWN outcome. Verify publisher receipts/correlation and consumer idempotency.

### Exercise 23 — When to Increase Group Size from 3 to 5?

The business requires tolerating two simultaneous member node failures, disk/network has been measured, and sufficient failure domains exist.

**Answer:** Evaluating a five-member group (quorum=3, tolerates 2 failures) is appropriate. Plan migration/catch-up, benchmarking, monitoring, and change control — do not just add RabbitMQ cluster nodes.

### Exercise 24 — Empty DLQ Despite Client Rejects

Consumers reject without requeue, and the queue has no DLX policy.

**Answer:** Messages may be dropped; the broker does not create a DLQ automatically. Configure DLX/target/binding and verify the actual dead-letter strategy/data safety before using it for critical workloads.

## 22. Quick Review Questions

**Q1.** What is the main difference between a quorum queue and a classic queue?

**A:** Quorum queues use **Raft replication + majority consensus** to protect durable work queues across certain member failures; classic queues do not replicate automatically under this model.

**Q2.** What does the Raft leader do?

**A:** Coordinates queue state changes, replicates the log to followers, and completes valid commits under consensus.

**Q3.** Does every RabbitMQ node in a cluster hold a copy of every quorum queue?

**A:** No. Each quorum queue has **its own membership**; queue member count does not automatically equal cluster node count.

**Q4.** What is the majority of a three-member group?

**A:** Two members.

**Q5.** What is the majority of a five-member group?

**A:** Three members.

**Q6.** Can a quorum group size of 2 tolerate one member failure?

**A:** No. 2/2 must be online to achieve majority.

**Q7.** How many member failures can a quorum group size of 4 tolerate?

**A:** One, because quorum=3.

**Q8.** Why do odd numbers usually make more sense?

**A:** Adding a fourth member does not increase fault tolerance compared to three; five members tolerate two faults, whereas four tolerate only one.

**Q9.** If the leader goes down while 2/3 members remain online, what happens?

**A:** A new leader can be elected and service resumes after election/recovery; clients may see a brief interruption.

**Q10.** What if only 1/3 members remain?

**A:** Quorum is lost; the queue cannot safely commit or elect a leader for new writes.

**Q11.** Does a publisher confirm ACK prove Billing committed the DB?

**A:** No. ACK is a broker publish outcome; business commit belongs to the consumer/DB.

**Q12.** Why does an unconfirmed message lack the same data safety guarantee?

**A:** It may still be in flight, buffered, not yet at the leader/majority, or have an ambiguous ACK; the producer must handle UNKNOWN/retry.

**Q13.** Does `basic.publish` throwing no exception mean the message is replicated?

**A:** No. You must enable publisher confirms and wait for the result.

**Q14.** What does `mandatory=true` help with?

**A:** When a publish routes to no queue, the broker returns `basic.return`; a confirm ACK on an unroutable publish does not mean successful storage.

**Q15.** Does a confirm timeout mean the publish definitely failed?

**A:** No. The outcome is UNKNOWN; the broker may have received it, and client retries can create duplicates.

**Q16.** Does a quorum queue guarantee exactly-once processing?

**A:** No. Lost ACKs, publisher retries, and consumer redeliveries can duplicate; idempotent business logic is required.

**Q17.** Should a consumer ACK before or after the DB commit?

**A:** After the commit or after the work is durably persisted enough to recover; typically after the local transaction commits.

**Q18.** Do duplicate physical messages always have `redelivered=true`?

**A:** No. When a publisher sends two new copies with the same eventId, each copy can be a first-time delivery.

**Q19.** Does `durable=true` automatically create replicas?

**A:** No. Durable is a storage property; replication requires an appropriate queue type and membership.

**Q20.** How does RabbitMQ Stream differ from a quorum queue?

**A:** A stream is an append-only log with retention/offsets and repeatable reads; a quorum queue is a replicated work queue with consumer ACKs to complete jobs.

**Q21.** Does a quorum source dead-letter at-least-once by default?

**A:** No. The default dead-letter strategy is at-most-once; at-least-once DLX must be enabled with its prerequisites.

**Q22.** Is `overflow=drop-head` compatible with at-least-once quorum DLX?

**A:** No. `reject-publish` and full configuration are required, otherwise it falls back to at-most-once.

**Q23.** Is an ACKed message kept in a quorum queue forever for replay?

**A:** No. A work queue is not an infinite event log; ACK completes delivery responsibility per queue semantics.

**Q24.** Does quorum protect against an admin `purge`?

**A:** No. Purge/delete are intentional operations; backups, RBAC, and approvals are required.

**Q25.** Does adding a new RabbitMQ node add a member to all existing quorum queues?

**A:** Not by default. Explicit member management or supported/configured CMR is required, followed by checking actual members.

**Q26.** Does `rabbitmq-queues rebalance quorum` increase the replica count?

**A:** No. It mainly rebalances leader placement without changing membership.

**Q27.** Can three members on the same host survive a host failure?

**A:** No. Evaluate failure domains and placement.

**Q28.** When can a quorum queue be said to be available for service?

**A:** When the queue has a leader and a majority of members able to operate under consensus; a RabbitMQ node process simply being UP is not enough.

**Q29.** How do you know a queue actually has three members?

**A:** Check `rabbitmq-queues quorum_status`/Management API rather than looking only at the initial group-size argument.

**Q30.** Can a classic queue be converted to quorum using a policy?

**A:** Queue type cannot be changed in place. A new queue, migration, and backlog reconciliation are required.

**Q31.** Why use a publish outbox even when using quorum queues?

**A:** An outbox solves the DB + RabbitMQ dual-write problem and preserves publish intent across crashes; quorum only protects messages once accepted/confirmed by the broker.

**Q32.** Why monitor ready/unacked alongside the business DB?

**A:** Because queue depth/ACKs alone do not prove business completion; you must check business processed events/invoice states.

## 23. Pre-Deployment Quorum Queue Design Checklist

### 23.1. Data Questions

- [ ] Is this a **work queue** needing ACKs to complete jobs, or a **log** needing offset-based replay?
- [ ] If an event is lost, what is the business consequence? Can it be rebuilt from an upstream event store/outbox?
- [ ] Is the failure model defined: node crash, disk loss, network partition, zone loss, admin delete?
- [ ] Are SLO/RPO/RTO defined, with "safe publish" conditioned on **publisher confirm ACK**?
- [ ] Do producers use confirms, returns, and outbox/UNKNOWN retries with stable event IDs?
- [ ] Do consumers ACK after DB commit, with unique idempotency/business keys?
- [ ] Are appropriate TTL, overflow, poison delivery-limit, and DLX policies in place?

### 23.2. Quorum and Topology Questions

- [ ] Does the cluster have enough **distinct nodes**, disks, and failure domains?
- [ ] Does every critical quorum queue truly have **3/5 members** as designed?
- [ ] Which nodes host the queue's members? Has `quorum_status` been verified?
- [ ] Is leader placement balanced?
- [ ] Are members spread across racks/AZs when common-mode fault tolerance is required?
- [ ] Do rolling upgrades/decommissions preserve majority?
- [ ] Are there runbooks for add/remove/grow/shrink and catch-up?
- [ ] Are there alerts for minority/leader elections/confirm timeouts/disk?

### 23.3. Application Questions

- [ ] Do Java/Spring use an explicit queue type with a single topology owner and no conflicting redeclarations?
- [ ] Are AMQP Channels protected from unsafe sharing across publisher threads?
- [ ] Does reconnect/recovery exist while the app still tracks in-flight publisher outcomes?
- [ ] Are manual ACK, prefetch, and concurrency sized for downstream DB/APIs?
- [ ] Are `redelivered`/delivery tags avoided as unique business identities?
- [ ] Are DLQ ownership and approved/idempotent replays in place if needed?
- [ ] Is there end-to-end tracing from `eventId` to the DB business effect?

### 23.4. Operational Questions

- [ ] Does the storage budget cover queue members, logs, snapshots, catch-up, and free space?
- [ ] Is there a dedicated dashboard for source queue health, not just cluster status?
- [ ] Has at least one leader-stop test and one publisher UNKNOWN test been run on staging?
- [ ] Are there alerts for lost majority or thin majority margin?
- [ ] Are configure/purge/delete permissions restricted, audited, and backed up?
- [ ] Have all DLX/overflow/membership changes been evaluated for pending messages?
- [ ] Is there a migration procedure instead of deleting classic queues with backlogs?

### 23.5. Acceptance Standard for a Critical Event

Example where Order Service must ensure order-creation events are not dropped:

```text
1. Order DB commits business state + outbox event E.
2. Relay publishes E (same eventId) with mandatory + confirms.
3. RabbitMQ quorum queue ACKs after quorum acceptance.
4. Outbox relay marks SENT, or UNKNOWN if confirm not received.
5. Billing consumer manual-ACKs after idempotent DB transaction.
6. On crash/lost ACK → retry same eventId, DB prevents duplicates.
7. If Billing fails to process → DLQ/alert/reconciliation per deadline.
8. Business owner verifies invoice state rather than queue depth alone.
```

**Only when these boundaries are connected** does quorum data safety translate into **end-to-end business correctness**.

## 24. Official References

Behaviors regarding queue types, Raft leader/member placement, delivery limits, DLX strategies, and recovery **depend on the RabbitMQ version**. At the time of writing, the RabbitMQ references follow the current [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) documentation branch (which may be updated over time). When deploying a fixed version, open the corresponding **versioned docs** and do not blindly apply parameters from another release.

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft/replication architecture, group size, fault tolerance, data safety, leader election, declaration, membership management, and safe dead-lettering conditions.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirm semantics with quorum queues, ACK/NACK, return ordering, consumer ACK, and in-flight outcomes.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): quorum failover during network partitions, leader election, client disconnect/recovery, and redelivery.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue types, durability, declaration/property equivalence, queue lifecycle, and ordering.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): durability/availability limits of classic queues and context for migrating off legacy classic replication.
- [RabbitMQ — Persistence Configuration](https://www.rabbitmq.com/docs/persistence-conf): Raft log persistence/quorum disk footprint and message size impact on throughput.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): publisher retries, consumer redelivery, failure handling, and data safety assumptions.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): `mandatory`, `basic.return`, routing, and publisher flow control.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter causes/metadata, default at-most-once transfer, and at-least-once for quorum sources when prerequisites are met.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`, overflow `drop-head`/`reject-publish`, and consequences for producers.
- [RabbitMQ — RabbitMQ Streams](https://www.rabbitmq.com/docs/streams): append-only log, retention/offsets, and differences from work queues.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `queueDeclare`, `confirmSelect`, `basicPublish`, manual ACK, recovery, and Channel usage.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): health/metrics, alarms, Prometheus/Management API.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, publisher confirms/returns, and template behavior.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): MANUAL/AUTO/NONE ACK modes, prefetch, and concurrency.
- [Spring AMQP — Configuring Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): managing declarations, QueueBuilder, declarables, and policies.
- [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html): local transaction/commit/rollback supporting idempotency.

### 24.1. Version Verification Before Using Code in Production

| Area | What to Verify |
|---|---|
| RabbitMQ version/feature flags | Quorum queue support, dead-letter strategy, delivery-limit default |
| Java Client version | API callbacks, recovery behavior, confirm/return ordering |
| Spring AMQP version | `QueueBuilder.quorum()`, correlated confirms/returned message, listener container options |
| Group size/membership | Actual member list, leader, and available quorum after declaration |
| Queue arguments/policies | Type, default queue type, DLX/overflow/limit precedence |
| Cluster topology | Nodes/AZs/disk durability, network partition policy, upgrades |
| Workload | Confirm latency under 3/3 vs 2/3, recovery/catch-up, disk, backlog |

**The Java/Spring snippets, CLI commands, and lab results in this article are illustrative documentation/test scenarios, not proof of compilation or execution on the learner's cluster**. Use only with synthetic data and verify CLI/versions before touching production.

## 25. Summary

**Quorum queues solve the problem of storing and replicating a work queue across multiple RabbitMQ nodes using Raft to protect confirmed data and maintain availability across certain member failures.** With three members, majority is two; one member failure still allows electing a new leader. With five members, majority is three; two failures can be tolerated. The necessary condition is always a **majority of the members belonging to that specific queue**, not the total running nodes across the cluster.

With publisher confirms, RabbitMQ ACKs only publishes accepted by the broker under quorum replication semantics. **No confirm does not mean the message never reached the broker, and a confirm ACK does not mean the consumer committed the business transaction.** During leader failover, lost consumer ACKs, or publisher retries after timeout, **redeliveries/duplicates** can occur. Thus producers need **outbox + stable event ID + confirms/returns**, and consumers need **manual ACK after DB commit + idempotency**.

Quorum does not automatically prevent data loss from **permanent loss of majority, queue purge/delete, misconfigured policies/TTL, or business handlers ACKing too early**; nor does it provide at-least-once dead-letter transfer to a DLQ by default. The practical value of quorum queues is realized only with **member placement across proper failure domains, capacity planning, monitoring, and quorum-preserving maintenance/recovery procedures**, combined with application data models and operations. The goal is **safety for confirmed messages within an explicit failure model**, not a promise of "never losing or duplicating any message."
