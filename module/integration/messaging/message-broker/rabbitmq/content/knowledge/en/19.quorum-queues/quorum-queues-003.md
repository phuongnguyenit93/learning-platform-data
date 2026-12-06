# Member Majority and Availability Conditions of a RabbitMQ Quorum Queue

## 1. Problem: A Node Fails, Yet Orders Must Still Be Processed

An e-commerce platform uses RabbitMQ to deliver `OrderPaid` events from **Order Service** to **Billing Service**. The `orders.paid.qq` queue is configured as a **quorum queue**, with three members storing data replicas across three RabbitMQ nodes:

- `rabbit@a` — currently acting as **leader**.
- `rabbit@b` — **follower**.
- `rabbit@c` — **follower**.

When machine A stops working, can the system continue publishing and consuming? What if B also loses connectivity? If a client can still establish a TCP connection to C, does that prove the queue is still operational?

To answer these questions, you must understand **quorum (member majority)**, the **Raft** consensus mechanism, and distinguish the state of the **RabbitMQ cluster**, **a queue's replica group**, and **client connections**.

This lesson belongs to the **Quorum queue** chapter, topic **"Member Majority and Availability Conditions"** in the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The module covers building asynchronous messaging systems with exchanges, queues, bindings, routing, Java and Spring AMQP, publisher confirms, consumer acknowledgements, retries/DLX, quorum queues, flow control, security, and cluster operations.

### Learning Outcomes

After this lesson, you can:

1. Calculate the minimum online members required for groups of 1, 3, 5, and 7.
2. Distinguish **quorum queue members** from total RabbitMQ cluster nodes.
3. Explain leader, followers, Raft log, commit, and publisher confirms.
4. Predict outcomes for **follower loss**, **leader loss**, **network partition**, and **loss of majority**.
5. Identify conditions beyond majority required for real service: leader election, storage, network, permissions, metadata, and client recovery.
6. Choose replica group sizes, placement across failure domains, and rolling maintenance plans.
7. Write a Java publisher using confirms and a consumer using manual ACK safely during failover.
8. Declare a quorum queue with Java/Spring AMQP and inspect status via CLI and Management UI.
9. Design bounded failover experiments measuring publisher confirm latency, message loss, duplicates, and recovery time.
10. Avoid equating quorum durability with business exactly-once or absolute service availability.

> **Version context:** Majority/Raft concepts apply to quorum queues across releases. RabbitMQ 4.3+ uses Khepri for cluster metadata; RabbitMQ 4.4 adds configurable availability-zone-aware placement for quorum members. Always check your actual broker version before applying version-dependent parameters or operational practices.

## 2. Mental Model: One Queue Is One Independent Raft Group

### 2.1. Three Layers That Must Be Kept Separate

```mermaid
flowchart TB
    C["RabbitMQ cluster: 5 nodes<br/>rabbit@a, @b, @c, @d, @e"]
    C --> Q1["orders.paid.qq<br/>3 members: A, B, C"]
    C --> Q2["billing.retry.qq<br/>3 members: C, D, E"]
    C --> Q3["audit.events.qq<br/>5 members: A, B, C, D, E"]
    Q1 --> L1["Leader A<br/>Followers B,C"]
    Q2 --> L2["Leader D<br/>Followers C,E"]
    Q3 --> L3["Leader B<br/>Followers A,C,D,E"]
```

A RabbitMQ **cluster with five nodes** does not mean **every quorum queue has five replicas**. Each queue has its own **configured member group**, one leader, and followers. One queue may span 3 nodes, while another spans 5 nodes.

When node A dies:

- `orders.paid.qq` loses its leader and must elect a new leader from B/C.
- `billing.retry.qq` loses no members because its group is C/D/E.
- `audit.events.qq` loses one follower; if B remains leader and four reachable members remain, it continues serving.

Thus, calculating "cluster has 4/5 nodes up" is **insufficient** to know whether a specific queue continues operating.

### 2.2. A Quorum Queue Has One Leader at a Time

Operations that mutate queue state are processed through the **leader**, then log-replicated to followers. These changes include:

- Messages enqueued after publish and routing.
- Delivery state, consumer acknowledgements/requeues.
- Queue state updates requiring consensus.

Followers are not independent queues that publishers can arbitrarily write to directly. They participate in Raft log replication and can become leader if an election satisfies Raft conditions.

### 2.3. "Client Connected to Any Node" Does Not Mean the Queue Lives on That Node

An AMQP 0-9-1 client can connect to `rabbit@e` even if `orders.paid.qq` has members on A/B/C. RabbitMQ routes operations to the appropriate queue leader.

Consequently:

- **Clients do not need to connect directly to the leader**.
- **The queue does not need to have a member on the node the client connects to**.
- However, the node the client connects to must be able to communicate with the relevant leader/cluster.
- When the leader changes or a gateway node dies, clients must handle reconnection, channel recovery, and unconfirmed publishes.

```text
Publisher TCP connection → RabbitMQ node E
                           → queue leader A
                              ↘ follower B
                              ↘ follower C

Consumer TCP connection  → RabbitMQ node D
                           → leader A
                           → consumer deliveries
```

**Client connection up ≠ queue quorum healthy.** A load balancer also cannot cure a queue that has lost majority.

## 3. Majority Formula: How Many Members Are Enough?

Let:

- `N` = **configured number of members** of a quorum queue.
- `Q` = minimum majority votes required.
- `F` = maximum number of members that can fail while keeping a majority, assuming remaining members can communicate.

Formula:

\[
Q=\left\lfloor \frac{N}{2}\right\rfloor+1
\]

\[
F=N-Q
\]

**Do not** use `N/2` as the threshold for even N by dropping the floor+1 rule. Majority means **strictly more than half**.

### 3.1. Calculation Table

| Queue Members N | Majority Q Needed | Tolerable Loss F | Example State |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | One node dies → queue has zero online members |
| 2 | 2 | 0 | One node dies → only 1/2, insufficient |
| 3 | 2 | 1 | 2/3 remain → continues if leader exists |
| 4 | 3 | 1 | 2/4 remain → insufficient |
| 5 | 3 | 2 | 3/5 remain → continues if leader exists |
| 6 | 4 | 2 | 3/6 remain → insufficient |
| 7 | 4 | 3 | 4/7 remain → continues if leader exists |

**Note:** These numbers reflect *replica group* fault tolerance, not performance or network availability guarantees. A member that is "online" yet isolated or unable to keep up with Raft replication may not contribute to a working majority.

### 3.2. Why Choose 3 or 5 Members?

- **3 members:** requires 2, tolerates losing 1. Usually the best balance between cost and HA.
- **5 members:** requires 3, tolerates losing 2. Fits higher availability requirements when failure domains are adequately distributed.
- **2 members:** requires both, so it **cannot tolerate losing a single node**; not a good HA choice.
- **4 members:** requires 3, tolerating only 1 loss just like 3 members while costing an extra replica.
- **7 members:** tolerates losing 3, but increases replica count, I/O, and operational overhead; requires real benchmarking.

RabbitMQ recommends an **odd number of members**, with a typical default of **3**, and advises against raising member count indefinitely on the assumption that "more is always safer": replication and consensus have costs.

### 3.3. Do Not Confuse "Four Surviving Cluster Nodes" with "Two Surviving Members"

Suppose a 5-node cluster: A/B/C/D/E. Queue Q has only 3 members A/B/C.

- A and B go offline; C/D/E are online.
- The cluster has **3/5 nodes running**.
- Yet queue Q has only **1/3 members online**.
- Q **loses quorum**, even though the cluster node count looks like a "majority."

Conversely, if node D (which does not host Q) goes down, Q can continue without an election, although clients connected to D must reconnect.

### 3.4. Replica Placement and Failure Domains

Placing three replicas on three different nodes all inside **one availability zone** still leaves them vulnerable to failing together on a zone power outage.

```text
Bad:
  Member A → VM-1, AZ-1
  Member B → VM-2, AZ-1
  Member C → VM-3, AZ-1

Better:
  Member A → AZ-1
  Member B → AZ-2
  Member C → AZ-3
```

Starting in RabbitMQ 4.4, **AZ-aware member placement** can be configured via node tags and placement tags; older versions require inspecting/managing placement with separate tooling and procedures. Never assume members are in distinct AZs just from node naming conventions.

## 4. Raft Leader/Follower and Consistency

### 4.1. From Publisher to Majority-Committed Log

```mermaid
sequenceDiagram
    participant P as Publisher
    participant GW as Broker gateway
    participant A as Leader A
    participant B as Follower B
    participant C as Follower C
    P->>GW: basic.publish(OrderPaid)
    GW->>A: Route publish
    A->>A: Append Raft log entry
    A->>B: Replicate entry
    B-->>A: Replica ACK
    Note over A,B: 2/3 member majority
    A->>A: Entry committed
    A-->>GW: Publisher confirm outcome
    GW-->>P: basic.ack confirm
    A-->>C: Catch-up when C is ready
```

The diagram illustrates a valid path where A and B form a majority. Exact disk flush/sync ordering and protocol steps are managed by RabbitMQ; never build business logic assuming the exact packet sequence shown here.

**Publisher confirms** are the mechanism letting the client know a publish has been safely accepted by the quorum queue under queue semantics; merely calling `basicPublish` without waiting for a confirm gives no equivalent guarantee.

### 4.2. Majority Prevents Both Sides of a Partition from Writing Conflicting "Truths"

In a 3-member queue:

- Side A has only **1 member**.
- Side B+C has **2 members**.
- Only B+C achieves a majority; once a valid leader exists, only that side can continue state changes.
- Isolated A **cannot** act as an independent queue leader merely because it used to be leader.

This property protects **safety** against split-brain: the protocol prevents two disjoint groups from each holding a majority and committing two conflicting histories.

### 4.3. Majority May Exist While Service Still Pauses Briefly

When leader A is lost:

1. B/C detect the leader is unavailable.
2. There is an **election** window with no recognized leader.
3. During this window, publisher confirms may delay/NACK/UNKNOWN; new consumer deliveries may pause.
4. B or C is elected leader (meeting Raft conditions).
5. The queue resumes accepting/delivering, and followers catch up.

**Two online members do not mean zero interruption**. Majority is necessary for consensus recovery/continuation, but election, network, disk, and client recovery still cause a brief service pause.

### 4.4. A Lagging Follower Does Not Mean Confirmed Data Was Lost

If C goes offline briefly, A+B can still commit; when C returns, it synchronizes missing log entries from the leader. If C has just rejoined and has not yet caught up, do not assume it is ready to act as leader in every scenario.

Never manually reset/destroy C's data to "sync faster"; RabbitMQ/Raft handles log recovery. If a node is permanently lost, a dedicated membership replacement procedure is required.

## 5. Conditions for a Quorum Queue to Continue Serving

**"Having a majority" is a necessary consensus condition, not a complete checklist for applications to meet SLAs when publishing/consuming.**

For a queue to continue serving usefully, all of the following must hold simultaneously:

1. **A majority of queue members are online and able to communicate with one another.**
2. A **valid leader** exists or can be elected from eligible remaining members.
3. Leader and members have sufficient **storage, CPU, memory, and inter-node networking** to write/replicate log entries.
4. The gateway RabbitMQ node and client can **route requests** to the leader.
5. **Broker cluster metadata** and routing definitions are available per version semantics (RabbitMQ 4.3+ uses the Khepri Raft metadata store).
6. The publisher has **write permission**, the exchange exists, bindings match, and the queue has not been deleted.
7. No **resource alarms**, disk failures, flow control, or quotas are blocking or rejecting publishes.
8. Consumers are validly registered, have credit/prefetch, handlers are working, and ACKs follow proper semantics.
9. Clients handle **leader elections, disconnects, delayed/UNKNOWN publisher confirms, and consumer redeliveries**.
10. Monitoring tracks queue-level majority, not just pod readiness or HTTP 200 from the Management UI.

### 5.1. "Queue Has Majority" and "Application Is Working" Are Different Things

For example, 2/3 majority exists yet:

- Producer has wrong password/vhost permissions → cannot publish.
- Exchange exists but routing key does not match → message is unroutable.
- Quorum queue exceeds `max-length` with `reject-publish` → publishes may be rejected.
- Billing consumer is no longer active → queue receives messages, but business work stalls.
- Node has a disk alarm → publishers are blocked.
- Load balancer keeps sending clients to an unreachable node → client reconnect fails.

The conditions **for a queue to keep quorum** differ from the conditions **for the entire business flow to meet its SLA**.

### 5.2. "Reads" Also Require a Leader for Quorum Queue Deliveries

Do not assume a minority follower can "read old messages" and ACK them independently like a database read replica. In RabbitMQ, **quorum queue deliveries go through the leader**. When no leader is elected or majority is lost, consumers have no normal processing path like on the majority side.

Reading raw log files or backups for disaster recovery is a separate problem, not normal `basic.consume` API operation on a minority.

## 6. Scenario A: Losing One Follower of a 3-Member Queue

Initially:

```text
Q = orders.paid.qq
A = leader (online)
B = follower (online)
C = follower (offline)

Configured members = 3
Online reachable members = 2
Quorum threshold = 2
```

### 6.1. Expected Behavior

- A+B still form a majority; the queue continues enqueueing, confirming publishes, and delivering.
- No leader change is needed if A remains healthy.
- New log entries are replicated/committed with majority A+B.
- When C returns, it catches up on missing entries.
- The system **has lost its ability to tolerate another member failure**: if A or B fails before C recovers, the queue loses majority.

### 6.2. Risk Masked by a Green Dashboard

A 3-node cluster may show two nodes up and publisher ACKs continuing. Yet resilience has dropped to **zero headroom**. Alert on online member count relative to the quorum threshold, not only when the queue becomes completely unavailable.

### 6.3. Do Not Confuse "Follower Offline" with "Messages Deleted"

One offline member does not cause confirmed messages to vanish from the queue. While majority holds and the broker is operated properly, Raft protects committed state; the returning follower synchronizes what it missed.

## 7. Scenario B: Leader Fails While 2/3 Members Remain

Initially A is leader, B/C are followers, all three healthy. A fails:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant A as Leader A
    participant B as Follower B
    participant C as Follower C
    P->>A: publish in flight
    Note over A: A disconnects
    B->>C: Raft election
    C-->>B: Vote
    Note over B,C: 2/3 majority, B elected leader
    P->>B: Continue publishing after recovery
    B->>C: Replicate
    C-->>B: ACK log entry
    B-->>P: Publisher confirm
```

### 7.1. Guaranteed by Design

If B+C can communicate and satisfy election conditions:

- A new leader can be elected.
- Entries **quorum-committed** before A failed remain protected.
- Clients can publish/consume once the election stabilizes.
- Messages delivered but not yet consumer-ACKed can be **redelivered**.

### 7.2. What Must **Not** Be Assumed

- Election always happens with zero downtime.
- Publishers always receive a confirm ACK for in-flight publishes.
- Consumers never receive an event twice.
- Every old client socket recovers automatically without configuration.
- The new leader is necessarily whichever follower received the very last packet from A; Raft elects based on log/election validity.

### 7.3. Publisher Timeout May Be UNKNOWN

During leader failover:

```text
Publisher basicPublish(E-10)
Broker leader A receives it then disconnects
Publisher waits for confirm → timeout

State:
  UNKNOWN — message may or may not have committed.

Handling:
  store E-10 in outbox with stable eventId
  retry publish after reconnect/lease/backoff
  downstream consumers must be idempotent
```

Do not mark outbox SENT merely because the publish call returned, and do not assign a new event ID on each attempt.

## 8. Scenario C: 2–1 Network Partition

Suppose members A/B/C, leader A prior to the fault. The network splits:

```text
Partition P1: A (1 member)
Partition P2: B, C (2 members)

P1: 1/3 < quorum 2/3
P2: 2/3 >= quorum 2/3
```

### 8.1. If Leader A Is on the Minority Side

- A cannot continue committing queue state changes as a majority-backed leader.
- B/C can elect a new leader and continue after election.
- Clients connected to A may still hold open TCP sessions, but lack authority to complete normal queue consensus operations.
- Clients should reconnect to a reachable node on the majority side and retry publishes **after handling UNKNOWN confirms**.

### 8.2. If Leader A Is on the Majority Side

```text
P1: A, B (2 members)
P2: C (1 member)
```

- A+B continue serving the queue; follower C temporarily falls behind.
- Clients on minority node C may see their connection stay open, yet deliveries will pause or operations will wait/fail on timeout.
- Once the network heals, C fetches the missing Raft log entries.

### 8.3. Why This Is Not "Any Online Node Is Read-Only"

For quorum queues, deliveries and acknowledgements are tied to the leader/consensus. A minority does not serve as an independent read-only queue under standard RabbitMQ APIs.

**Applications should not switch to a separate minority processing path** just to "maintain availability" by duplicating logic outside the broker; doing so easily causes split business state.

## 9. Scenario D: Losing 2/3 Majority

```text
Configured members: A, B, C
A: online
B: offline
C: offline

Online reachable: 1
Required quorum: 2
Result: NO QUORUM
```

### 9.1. What Happens to Publishing and Consuming

- The queue lacks a majority to commit state changes.
- Publishers may wait, time out, or receive errors/NACKs depending on client/broker conditions.
- **Unconfirmed** publishes must not be treated as safe.
- Consumer registrations/deliveries do not proceed normally without a consensus-backed leader.
- ACKs/NACKs not yet recorded by quorum must be treated as **uncertain outcomes**.
- Restoring the necessary members is the priority to resume service.

### 9.2. Consistency Is Prioritized Over Accepting Writes at Any Cost

Allowing A alone to accept writes while B/C might also hold a diverging history could cause split-brain. Raft **accepts halting service** when majority is lost in order to preserve safety.

**Losing quorum is a temporary loss of availability, not automatic deletion of confirmed messages.** However, if a majority containing the required data cannot be restored, recovery becomes a severe incident requiring restore/recovery under an approved runbook.

### 9.3. Do Not "Force a Replica to Become Leader" via Metadata-Destroying Operations

During a quorum-loss incident:

- Do not rush to `reset`/`forget_cluster_node`/force-delete the queue.
- Do not delete volumes on members still holding data.
- Do not manually edit Raft logs/metadata or rename nodes as a quick "fix."
- First assess **which members still hold data and can recover**, check network/host/storage, and follow a verified procedure.

Force recreation can lose data; if the system processes orders or payments, determine **RPO/RTO, outbox sources, and reconciliation plans** before any destructive action.

## 10. Scenario E: Five-Node Cluster Where the Queue Has Only Three Members

Suppose the cluster has A/B/C/D/E, while queue `orders.paid.qq` contains **exactly A/B/C**.

| Cluster State | Queue Members Online | Quorum Queue Still Serving? | Explanation |
| --- | --- | --- | --- |
| A/B/C/D/E online | 3/3 | Yes | Full majority |
| A/B/D/E online (C offline) | 2/3 | Yes | A+B form majority |
| C/D/E online (A/B offline) | 1/3 | **No** | 3/5 cluster nodes online, yet queue lacks majority |
| B/C/D/E online (leader A offline) | 2/3 | Yes **after election** | B/C elect new leader |
| A/B/C online (D/E offline) | 3/3 | Queue retains majority | Clients on D/E must reconnect |
| D/E online, A/B/C offline | 0/3 | **No** | Two cluster nodes online, neither hosts Q |

If a 5-node cluster is healthy and you want a quorum queue to tolerate **any two node failures out of the 5 nodes**, you must ensure the **queue genuinely has 5 members** placed appropriately. Growing a cluster from 3 to 5 nodes **does not automatically add replicas to existing queues**.

### 10.1. Queue Group and Cluster Metadata Raft Are Two Scopes

In RabbitMQ 4.3+, the **Khepri metadata store** also uses Raft. It has a cluster-metadata-level majority requirement distinct from the majority of a specific quorum queue.

For an application to operate end-to-end, it may need:

- Cluster metadata available to route/manage resources.
- Queue member majority to process state changes.
- Client connectivity to a gateway node.
- Healthy business consumers/processors.

A queue with a majority may still face limits on certain administrative/routing actions if cluster metadata encounters an issue. Never collapse "3/5 nodes online" into a single calculation for every Raft group.

## 11. The Leader Is Not Necessarily on the Node the Client Connects To

### 11.1. Client Connecting to a Gateway That Is Not a Queue Member

```mermaid
flowchart LR
    P["Order Publisher"] --> LB["AMQP endpoints<br/>A/B/C/D/E"]
    LB --> D["RabbitMQ gateway D"]
    D --> A["Queue leader A"]
    A --> B["Follower B"]
    A --> C["Follower C"]
    A --> Q["orders.paid.qq<br/>logical queue"]
    E["Billing Consumer"] --> LB
```

Node D, though not a queue member, accepts connections and forwards requests to leader A. This frees clients from tracking per-queue leaders, while introducing two distinct failure modes:

1. **Gateway D fails:** client connection drops and must reconnect to A/B/C/E, even though the queue still has majority.
2. **Leader A fails:** client TCP to D may stay up, yet queue operations wait for election; publisher confirms delay and consumer deliveries pause.

### 11.2. A Load Balancer Cannot Fix Quorum Loss

If you place HAProxy or a Kubernetes Service in front of RabbitMQ, the load balancer can pick an online node. Yet if Q is missing 2/3 members, a healthy gateway cannot conjure a Raft majority.

Health checks must cover:

- Node/listener availability.
- Queue/stream member health.
- Leader/quorum status information.
- Application-level confirm/consume/commit progress.
- Separating the client-to-node network path from inter-node connectivity.

### 11.3. False Positives That Resemble Quorum Loss

- Publisher lacks write permission on the exchange.
- Queue declaration uses the wrong `x-queue-type` for an existing queue.
- Wrong routing key or missing binding.
- Application connection heartbeat/port/firewall error.
- Disk alarm, queue overflow, or consumer out of credit.
- Consumer handler error / dead-letter queue full.

Check these causes before concluding "Raft is broken."

## 12. Publisher Confirms: When Is There Evidence a Message Is Safe?

### 12.1. Quorum Queue Confirms Are Tied to Majority Replication

Per RabbitMQ documentation, a publisher confirm for a message is emitted after the message has been **successfully replicated to a quorum** and deemed safe under the queue's semantics.

Example:

```text
3-member queue: A leader, B/C followers
Publisher sends E-10

A appends message and B confirms replication
→ 2/3 reaches majority
→ RabbitMQ can publisher-confirm E-10

C may be offline/lagging;
E-10 is still quorum-committed.
```

With 5 members, a majority of **3/5** is typically required. Do not require all 5 members to confirm before emitting a publisher confirm, otherwise you lose minority fault tolerance.

### 12.2. Three States a Publisher Must Classify

| Outcome | Meaning | Correct Reaction |
| --- | --- | --- |
| Publisher confirm **ACK** + validly routed | Broker accepted per queue semantics | Safe to mark outbox SENT |
| Publisher confirm **NACK** | Broker could not successfully accept publish | Retry per budget, keeping ID |
| Timeout/connection lost/leader election | **UNKNOWN**: message may or may not have committed | Do not mark SENT; retry same `eventId` with idempotent consumer |

**Late ACKs** happen frequently during elections or flow control. If a publisher times out proactively after the broker committed, resending can create two **physical copies**. This is why you cannot deduce business exactly-once from queue replication alone.

### 12.3. Publisher Confirm vs. Consumer ACK

```mermaid
sequenceDiagram
    participant O as Order Publisher
    participant Q as Quorum Queue
    participant B as Billing Consumer
    participant DB as Billing DB
    O->>Q: Publish OrderPaid E-10
    Q->>Q: Majority replication
    Q-->>O: Publisher confirm ACK
    Q-->>B: Deliver E-10
    B->>DB: Idempotent COMMIT invoice
    DB-->>B: COMMIT OK
    B->>Q: Consumer basic.ack
```

A publisher confirm **does not mean Billing finished processing**. A consumer ACK **is not** a Raft publisher confirm. Use a stable `eventId` to guard against duplicates if the consumer receives E-10 again after failover.

### 12.4. Confirm ACK Can Still Happen on an Unroutable Message

If a `mandatory=true` publish hits an exchange that routes to no queue, the broker can emit `basic.return` followed by a publisher confirm ACK. **Confirm ACK does not replace routing verification.**

Example:

```text
orders.events exchange exists
routing_key=orders.paid
orders.paid.qq binding deleted

basic.publish mandatory=true
→ basic.return(NO_ROUTE)
→ basic.ack publisher confirm

If you only listen for ACK and mark SENT:
  the event may never have entered any queue.
```

When implementing an outbox, handle both **correlated returns and confirms**; add topology validation if events must reach a specific set of queues.

## 13. Consumer Acknowledgements, Failover, and Redelivery

### 13.1. Quorum Queues Do Not Provide Exactly-Once Business Effects

Suppose:

1. Queue delivers `E-10` to Billing Consumer A.
2. A writes the invoice to the DB and commits.
3. Leader failover/connection loss occurs before A's ACK is recorded.
4. Queue redelivers E-10 to Consumer B.

If B creates a new invoice without deduplication, the business effect repeats. **Quorum replication protects queue state; it does not create an atomic transaction with the Billing DB.**

### 13.2. Transactional Inbox

```sql
CREATE TABLE processed_events (
  consumer_name TEXT NOT NULL,
  event_id UUID NOT NULL,
  processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer_name, event_id)
);
```

Safe processing:

```text
Receive E-10
  BEGIN DB TRANSACTION
    INSERT processed_events(consumer,eventId)
      ON CONFLICT DO NOTHING

    if inserted=1:
      apply invoice/business side effect
    else:
      verify duplicate identity, no-op
  COMMIT

basicAck(deliveryTag,false) on SAME consumer channel
```

Within the same DB transaction, the marker and the business effect must commit or roll back together. ACK only after COMMIT; if the ACK is lost, the next delivery is a no-op.

### 13.3. Prefetch Is an Unacked Limit, Not Quorum Size

```java
consumerChannel.basicQos(10);  // per-consumer prefetch
```

- `prefetch=10` does not mean quorum requires 10 members.
- It is the cap of Unacked deliveries granted to the consumer.
- Large prefetch can raise throughput, yet holds more messages in the client during slow processing.
- With quorum queues, **global QoS prefetch** at the channel level is unsupported; use **per-consumer QoS**, i.e., `global=false`.

### 13.4. Failover Can Cause Duplicate Deliveries Even After a Successful Publisher Confirm

Never interpret it as:

```text
Publisher got ACK → RabbitMQ will deliver each message exactly once
```

More accurately:

```text
Publisher got ACK → broker accepted replicated message,
  subject to quorum durability semantics.

Consumer may receive the message again after failure
  if its previous delivery was not ACKed conclusively.

Business effect must be idempotent.
```

## 14. Declaring Quorum Queues and Choosing Group Size

### 14.1. Java Queue Declaration

```java
Map<String, Object> args = Map.of(
    "x-queue-type", "quorum",
    "x-quorum-initial-group-size", 3
);

channel.queueDeclare(
    "orders.paid.qq",
    true,   // durable
    false,  // non-exclusive
    false,  // non-auto-delete
    args);
```

Note:

- `x-queue-type=quorum` is set at declaration; you cannot turn an existing classic queue into quorum merely by redeclaring with the same name.
- `durable=true` and `exclusive=false` are appropriate for quorum queues.
- `x-quorum-initial-group-size=3` applies only at **membership initialization**; it does not resize an existing queue.
- On a ready 3-node cluster, this normally creates 3 members.
- On a single-node broker, you cannot learn **single-node failure tolerance** from a queue that only has one real member.
- Do not hardcode group sizes if the environment's cluster or topology cannot satisfy them; inspect membership after declaration.

### 14.2. Queue Group Size vs. Cluster Size

| Cluster Nodes | Declared/Configured Queue Members | Queue Fault Tolerance |
| ---: | ---: | --- |
| 3 | 3 | 1 member down |
| 5 | 3 | 1 member down **among those three members** |
| 5 | 5 | 2 members down |
| 7 | 3 | 1 member down |
| 7 | 5 | 2 members down |
| 3 | 2 | 0 members down |

Availability cannot be determined from cluster size alone. Any statement about fault tolerance must include `members configured, members reachable, leader state`.

### 14.3. Why Not Set All Quorum Queues to 7 Replicas?

More replicas increase:

- Disk I/O and storage replication.
- Inter-node network traffic.
- Raft log synchronization.
- Cost during membership changes and catch-up.
- Number of failure domains to manage.
- Tail latency when network/storage fluctuates.

Choose group size according to **RTO/RPO, desired fault tolerance, AZ topology, throughput, latency, and budget**, not just the quorum formula.

## 15. Membership Management: Adding a Cluster Node Does Not Add Queue Replicas

### 15.1. Membership Is State That Must Be Managed

Suppose queue Q has members A/B/C, and the cluster expands with D/E:

```text
Before:
  Cluster nodes: A,B,C
  Queue Q:       A,B,C

After joining D,E:
  Cluster nodes: A,B,C,D,E
  Queue Q:       A,B,C   ← DOES NOT AUTOMATICALLY become 5 members
```

To give Q more replicas, an operator must run **add_member/grow** operations or use enabled/configured Continuous Membership Reconciliation (CMR).

### 15.2. Illustrative Administrative Commands (Do Not Run Unapproved in Production)

```bash
# Inspect member roles and status of a specific queue.
rabbitmq-queues quorum_status -p / orders.paid.qq

# Add a specific member to the queue.
rabbitmq-queues add_member -p / orders.paid.qq rabbit@d

# Remove a member (after evaluating majority and data).
rabbitmq-queues delete_member -p / orders.paid.qq rabbit@c

# Grow quorum queues onto a new node, using filters.
rabbitmq-queues grow rabbit@d all

# Shrink quorum queues off a retiring node.
rabbitmq-queues shrink rabbit@c
```

`add_member/delete_member/grow/shrink` mutate the system; use only with planning/approval and status checks. Exact syntax/flags vary by version; run `rabbitmq-queues help` on the real broker.

### 15.3. Adding or Removing Members Also Requires Majority

A membership change is a state change requiring consensus. According to RabbitMQ, **adding or removing quorum members requires the queue to currently have an active quorum**.

If a queue lost 2/3 and lacks a majority:

- You cannot simply run `add_member rabbit@new` from the lone survivor to "rescue" the queue.
- You must restore quorum first, or execute an approved specialized disaster recovery procedure.
- Never use `delete_member` casually to wipe out a failed node without evaluating quorum.

### 15.4. Node Maintenance: Add/Grow First, Remove/Shrink Later

When replacing a host:

1. Check if the node scheduled to stop is **quorum-critical** for any queue.
2. Prepare the new host, network, and storage.
3. Where needed, add/grow replicas onto the new host **while the old majority is still intact**.
4. Wait for the new member to catch up and verify `quorum_status`.
5. Only then decommission/shrink the old node in a controlled manner.
6. Never stop multiple nodes simultaneously when the group size tolerates only one failure.

Replacing a host requires proper **member data/identity** management; do not rename nodes or delete persistent volumes as a shortcut.

### 15.5. Continuous Membership Reconciliation (CMR)

RabbitMQ offers CMR to help bring a quorum queue's member count toward a configured **target group size**. However:

- It does not mean "joining a node gives every queue a new member" in all configurations.
- Depending on the version, the feature may be **disabled by default**.
- CMR does not completely replace manual membership management, especially when a node is permanently lost.
- Changes still require majority and resources to synchronize data.
- Do not enable `auto-remove` without evaluating its impact on data and rolling maintenance.

Read and verify `rabbitmq.conf`, policies, and the running version before assuming CMR will restore membership for a given queue.

## 16. Placement Across Availability Zones and Impact on Majority Conditions

### 16.1. Three Replicas in One AZ Do Not Survive an AZ Outage

```text
AZ-1: A, B, C (all 3 replicas)
AZ-2: D, E (not members of Q)

AZ-1 fails:
  Cluster still has D/E
  Queue Q has 0/3 members left
  → NO QUORUM
```

### 16.2. Good Distribution Across Three AZs

```text
AZ-1: A (member)
AZ-2: B (member)
AZ-3: C (member)

One AZ fails:
  Online members = 2/3
  Can continue after leader election if needed
```

If a cluster has 5 nodes across 3 AZs, you still must know where each queue's members actually live. Evenly distributed cluster nodes **do not guarantee** evenly distributed queue members.

### 16.3. RabbitMQ 4.4: AZ-Aware Member Placement

Per RabbitMQ 4.4 documentation, node tags can be set:

```ini
# rabbitmq.conf on each node, for example:
node_tags.az = az1
quorum_queue.member_placement_tag = az
```

Other nodes carry tags `az2`, `az3`. When configured correctly, RabbitMQ selects members distributed across zone tag values.

**Limitations:**

- This is a version-dependent capability; do not assume RabbitMQ 4.2/4.3 supports the same option.
- If node tags are missing/wrong, placement can fall back to default.
- Verify membership via `rabbitmq-queues quorum_status` or Management UI.
- Zone placement does not replace checking network latency/cross-AZ bandwidth/disk/quotas.
- If all AZs share a failed common dependency, the queue may still miss its SLA.

### 16.4. AZ Placement vs. Leader Locator

- `member placement` determines **which nodes hold replicas**.
- `queue-leader-locator` determines **which node is preferred as initial leader**.
- `rabbitmq-queues rebalance quorum` rebalances leaders; it **does not move membership** onto other nodes.

Never run rebalance and claim the replica group now spans different AZs.

## 17. Rolling Maintenance and "Quorum-Critical" Warnings

### 17.1. Even a Small Change Can Accidentally Break Majority

Suppose a 3-member queue on A/B/C has C offline due to a disk fault. A+B is 2/3 and still running. If an operator restarts B for an upgrade:

```text
Before:
  A online
  B online
  C offline
  Q = 2/3 → Available

After restarting B:
  A online
  B offline
  C offline
  Q = 1/3 → NO QUORUM
```

**Proper rolling updates are not just "restart one node at a time"; they also require checking member health of all quorum queues before every step.**

### 17.2. Read-Only Status Commands Before Maintenance

```bash
# Overview of cluster members and node states.
rabbitmq-diagnostics cluster_status

# Queue members, roles, and leader status for a queue.
rabbitmq-queues quorum_status -p / orders.paid.qq

# Warns if stopping the inspected node will cause one or more
# quorum queues/streams to lose majority.
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Queue types and summary counts.
rabbitmqctl list_queues -p / name type messages_ready \
  messages_unacknowledged consumers
```

Run `check_if_node_is_quorum_critical` **on the node scheduled for maintenance** or targeting it via CLI; it detects whether that node is critical to the majority of at least one quorum queue or stream.

Do not treat a return code alone as a maintenance plan: also evaluate Khepri metadata, replica lag, disk I/O, client connection distribution, and node readiness.

### 17.3. Safe Rolling Procedure

1. Inventory queue groups and current members.
2. Verify all target quorum queues have fault tolerance margin.
3. Check whether the node is quorum-critical.
4. Drain/remove the node from the load balancer if the workflow requires it.
5. Stop one node (never stop multiple nodes in the same quorum group).
6. Wait for leader election, majority health, and publish confirms to recover.
7. Restart the node and verify rejoin/catch-up.
8. Wait for queue members to stabilize before stopping the next node.
9. Monitor consumer redeliveries/duplicates and backpressure.
10. Have a rollback/RTO threshold if election takes too long, quorum degrades, or business backlog climbs.

### 17.4. Misconfigured Pod Readiness Can Cause Cascades

In Kubernetes, restarting a pod too aggressively via readiness/liveness policies can destabilize leader elections and replication continuously. Separate **liveness (pod needs restart)** from **readiness (can accept client traffic)** and tune grace periods and probes per RabbitMQ recommendations.

Never auto-kill a broker pod because of high queue backlog; backlog is usually caused by slow consumers or downstream systems.

## 18. Java AMQP 0-9-1: Declaring a Quorum Queue and Publishing with Confirms

This code demonstrates **declaring the proper quorum type** and **never treating a publish as successful before receiving a confirm**. It assumes you already have a **working three-node cluster** and a vhost/user with configure/write permissions.

### 18.1. Preparation

Example Maven dependency (verify the version approved by your organization):

```xml
<dependency>
  <groupId>com.rabbitmq</groupId>
  <artifactId>amqp-client</artifactId>
  <version>5.25.0</version>
</dependency>
```

Never hardcode credentials in source code. Set `RMQ_USER` and `RMQ_PASSWORD` in your lab environment; hostnames `rabbit-a`/`rabbit-b`/`rabbit-c` must point to real nodes of your lab cluster. Adjust `Address` to match your network topology.

### 18.2. Complete Java Publisher

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicReference;

public final class QuorumPublisherConfirmLab {
    private static final String EXCHANGE = "orders.events";
    private static final String QUEUE = "orders.paid.qq";
    private static final String ROUTING_KEY = "orders.paid";

    public static void main(String[] args) throws Exception {
        String username = System.getenv("RMQ_USER");
        String password = System.getenv("RMQ_PASSWORD");
        if (username == null || password == null) {
            throw new IllegalStateException(
                "Set RMQ_USER and RMQ_PASSWORD for lab");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUsername(username);
        factory.setPassword(password);
        factory.setAutomaticRecoveryEnabled(true);

        List<Address> endpoints = List.of(
            new Address("rabbit-a", 5672),
            new Address("rabbit-b", 5672),
            new Address("rabbit-c", 5672)
        );

        try (Connection connection = factory.newConnection(
                 endpoints, "quorum-publisher-lab");
             Channel channel = connection.createChannel()) {

            // Provision topology only in the lab, not under a
            // production runtime user lacking configure rights.
            channel.exchangeDeclare(EXCHANGE, "direct", true);

            Map<String, Object> quorumArgs = Map.of(
                "x-queue-type", "quorum",
                "x-quorum-initial-group-size", 3
            );
            channel.queueDeclare(
                QUEUE, true, false, false, quorumArgs);
            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);

            channel.confirmSelect();

            // Because this demo has only ONE outstanding publish on
            // the channel, a shared AtomicReference is safe here
            // for correlation. DO NOT copy verbatim for batching.
            AtomicReference<String> returned =
                new AtomicReference<>();

            channel.addReturnListener(
                (replyCode, replyText, exchange, routingKey,
                 properties, body) -> returned.set(
                    replyCode + " " + replyText
                    + " exchange=" + exchange
                    + " routingKey=" + routingKey));

            String stableEventId = UUID.randomUUID().toString();
            String json = """
                {"eventId":"%s","eventType":"order.paid.v1","orderId":"ORD-LAB-1001"}
                """.formatted(stableEventId);

            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .messageId(stableEventId)
                    .contentType("application/json")
                    .deliveryMode(2) // persistent
                    .build();

            channel.basicPublish(
                EXCHANGE, ROUTING_KEY,
                true, // mandatory, requires return listener
                properties,
                json.getBytes(StandardCharsets.UTF_8));

            try {
                channel.waitForConfirmsOrDie(10_000L);

                if (returned.get() != null) {
                    // Confirm ACK arrived, yet routing failed.
                    throw new IllegalStateException(
                        "Unroutable eventId=" + stableEventId
                        + " reason=" + returned.get());
                }

                System.out.println(
                    "CONFIRMED_AND_ROUTED eventId="
                    + stableEventId);

            } catch (TimeoutException timeout) {
                // Broker may have committed, confirm just delayed.
                // Do not generate a new eventId when retrying.
                System.err.println(
                    "CONFIRM_TIMEOUT_UNKNOWN eventId="
                    + stableEventId);
                throw timeout;
            }
        }
    }
}
```

### 18.3. What the Code Does Not Prove

- A publisher connecting to an endpoint **does not** prove the queue has a majority; check member status and actual confirms.
- A `waitForConfirmsOrDie` timeout does not prove the broker never received the event.
- A single `returned` variable is safe only for **one** outstanding publish; batch/async publishers must map sequence numbers or per-event `CorrelationData`.
- During automatic channel/connection recovery, unconfirmed publishes **are not automatically replayed by the Java client like a business outbox**. The application still needs persistent event IDs and a retry policy.
- `mandatory=true` detects failure to route to **any queue at all**; it does not ensure the message reached **every business queue** in a complex topology.
- Queue type, group size, exchanges/bindings should be provisioned via IaC in production. If the queue already exists with different arguments, redeclaring can close the channel with `PRECONDITION_FAILED`.

### 18.4. Why This Program Does Not Create a Cluster

`factory.newConnection(List<Address>)` accepts **addresses of already-clustered RabbitMQ nodes**. It does not join nodes, configure Raft members, set AZ placement, or repair storage. Before running the lab, build the cluster infrastructure using RabbitMQ deployment documentation.

### 18.5. Conditions for Marking an Outbox Row SENT

In a production Order Service:

```text
Business DB transaction:
  commit order + outbox event with stable eventId

Relay:
  publish on confirm-enabled channel
  wait for correlated confirm ACK
  verify mandatory return / topology contract
  mark outbox SENT in a NEW DB transaction

If confirm UNKNOWN:
  keep outbox pending, retry with same eventId
  require idempotent consumer
```

RabbitMQ quorum queues + publisher confirms **do not** form a distributed atomic transaction with the Order DB.

## 19. Java Consumer: Manual ACK After Business Commit

A consumer relying on quorum reliability must **not use AMQP `autoAck=true`** for business operations requiring durability.

### 19.1. Business Handler Interface

```java
@FunctionalInterface
public interface BusinessHandler {
    // Must return AFTER DB effect and dedupe marker
    // are committed in the same transaction.
    void processAndCommitIdempotently(byte[] body) throws Exception;
}
```

Use a stable `eventId` from the payload/AMQP `messageId` for idempotency. Delivery tags are scoped to a channel, not a business ID.

### 19.2. Registering a Consumer with Manual ACK

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

public final class QuorumConsumerRegistration {

    public static String start(
            Channel consumerChannel,
            BusinessHandler handler) throws IOException {

        // Per-consumer QoS, do not use global=true.
        consumerChannel.basicQos(8);

        return consumerChannel.basicConsume(
            "orders.paid.qq",
            false, // autoAck=false
            (consumerTag, delivery) -> {
                long tag =
                    delivery.getEnvelope().getDeliveryTag();

                try {
                    handler.processAndCommitIdempotently(
                        delivery.getBody());
                } catch (Exception failure) {
                    // Demo: route failed message to reject path.
                    // MUST have proper DLX/DLQ topology;
                    // otherwise message may be discarded.
                    // Transient failures need delayed retry/
                    // backoff rather than a NACK/requeue storm.
                    consumerChannel.basicNack(
                        tag, false, false);
                    return;
                }

                // ACK only after business COMMIT.
                // Never ACK on a different channel after recovery.
                consumerChannel.basicAck(tag, false);
            },
            consumerTag ->
                System.out.println(
                    "Consumer cancelled: " + consumerTag));
    }
}
```

This is an **illustrative component**, not a standalone runnable consumer. `BusinessHandler` must be implemented and injected, and the `orders.paid.qq`/DLX topology must exist. If connection/channel errors occur after DB commit, the ACK may never reach the broker; idempotency is needed to handle redelivery.

### 19.3. Failure Matrix When Leader Changes During Consumption

| Moment of Leader Failover | DB Commit | Consumer ACK | What Application Should Do |
| --- | --- | --- | --- |
| Before consumer receives delivery | No | No | Wait/reconnect/consume again |
| After delivery, before DB commit | No | No | Roll back, redeliver after recovery |
| After DB commit, before ACK | Yes | Uncertain | Dedupe on redelivery, ACK |
| After ACK recorded by broker | Yes | Broker settled | Do not reprocess that physical delivery |
| ACK I/O timeout | Possibly yes | UNKNOWN | Do not ACK old tag on new channel; rely on idempotency |
| Delivery permanently rejected | No commit | NACK no-requeue | DLX/DLQ (if configured) and alerts |

### 19.4. Do Not Continuously NACK-Requeue During Quorum/DB Outages

```java
// Anti-pattern when all consumers see a DB outage:
channel.basicNack(tag, false, true);
```

This introduces no backoff; it can trigger a requeue/redelivery loop, spike disk/network load, and scramble ordering. Use bounded retries with delay/DLX/scheduler instead. Quorum queues provide delivery-limit/poison-message protection depending on version, but that is **not** a substitute for a business retry policy.

## 20. Spring Boot/Spring AMQP: Configuring Quorum and Publisher Confirms

### 20.1. Application Properties

```yaml
spring:
  rabbitmq:
    host: rabbit-gateway.internal
    port: 5672
    username: ${RMQ_USER}
    password: ${RMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 2
        prefetch: 8
        default-requeue-rejected: false
```

This is an illustrative config; with multiple nodes, the connection factory should use **failover addresses/HA endpoints**. `RMQ_USER` and `RMQ_PASSWORD` must come from secret management — never commit secrets to Git.

### 20.2. Declaring Topology with Spring AMQP

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuorumTopologyConfig {

    @Bean
    public DirectExchange orderEvents() {
        return new DirectExchange(
            "orders.events", true, false);
    }

    @Bean
    public Queue orderPaidQueue() {
        // Durable/non-exclusive quorum queue.
        // Default group size is typically 3; verify
        // actual membership on the real cluster.
        return QueueBuilder.durable("orders.paid.qq")
                           .quorum()
                           .build();
    }

    @Bean
    public Binding orderPaidBinding(
            Queue orderPaidQueue,
            DirectExchange orderEvents) {
        return BindingBuilder.bind(orderPaidQueue)
                             .to(orderEvents)
                             .with("orders.paid");
    }
}
```

**Never let the application redeclare an existing queue with a different type.** In production, prefer IaC/admin provisioning over runtime service auto-declaration. Spring containers and recovery also do not adjust quorum members for you.

### 20.3. Spring Publisher Sending and Checking Confirms/Returns

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class SpringQuorumPublisher {

    private final RabbitTemplate rabbitTemplate;

    public SpringQuorumPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishConfirmed(
            UUID stableEventId,
            String jsonPayload) throws Exception {

        MessageProperties props = new MessageProperties();
        props.setMessageId(stableEventId.toString());
        props.setContentType(
            MessageProperties.CONTENT_TYPE_JSON);
        props.setDeliveryMode(
            MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
            jsonPayload.getBytes(StandardCharsets.UTF_8),
            props);

        CorrelationData correlation =
            new CorrelationData(stableEventId.toString());

        rabbitTemplate.send(
            "orders.events", "orders.paid",
            message, correlation);

        CorrelationData.Confirm confirm =
            correlation.getFuture().get(10, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Publisher NACK for eventId=" + stableEventId);
        }

        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                "Unroutable eventId=" + stableEventId);
        }

        // Only at this point is there evidence of confirmed+routed.
        // Marking outbox SENT is a separate DB transaction;
        // crashing before marking can result in duplicate sends.
    }
}
```

When `getFuture().get` times out, the **outcome is UNKNOWN**; the message may already be quorum-committed. The outbox relay must preserve `eventId` and retry with backoff, and Billing must be idempotent.

Spring `CorrelationData.getReturned()` depends on properly configuring **correlated confirms, publisher returns, and mandatory**. Never rely on confirm ACK while ignoring returns.

### 20.4. Spring Listener ACKing After Service Transaction

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    private final BillingService service;

    public BillingListener(BillingService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.paid.qq")
    public void onOrderPaid(String json) {
        // A Spring @Transactional method on another bean:
        // inbox dedupe marker + invoice in the same DB transaction.
        service.processAndCommitIdempotently(json);
        // Container AUTO ACKs after listener returns OK.
    }
}
```

`BillingService` is application-defined; `processAndCommitIdempotently` must validate, use a stable event ID, and commit the DB before returning. Spring `AUTO` (container ACK after listener) **is not RabbitMQ broker `autoAck=true`**.

With `default-requeue-rejected=false`, exceptions typically reject without requeue; **a valid DLX/DLQ topology must exist**, otherwise messages may be discarded. Transient errors require their own retry/backoff and recovery policy.

## 21. Safe Lab: Measuring Continued Service of a Three-Member Queue

### 21.1. Required Resources

- A lab RabbitMQ cluster with **three genuine clustered nodes**, each with its own hostname/node name and persistent volume.
- Queue `orders.paid.qq` with **3 actual members**, verified via `rabbitmq-queues quorum_status`.
- A producer with publisher confirms, stable event IDs, recording Confirm ACK/NACK/UNKNOWN outcomes.
- A consumer using manual ACK after writing to a test database/inbox or deduplicated counters.
- Dashboards/logs to track queue Ready/Unacked, leader, online quorum, confirm p95/p99, and redeliveries.
- Do not run on production, do not use sensitive data, and cap message counts and test duration.

### 21.2. Test Matrix

| Test | Lab Action | Expectation | Evidence to Collect |
| --- | --- | --- | --- |
| **A — Baseline** | All three nodes healthy, publish/consume 100 events | Normal confirm, DB commit, ACK | 3/3 members, event counts |
| **B — Follower down** | Stop one follower | 2/3 queue can still continue | Confirm p99, unchanged leader |
| **C — Follower rejoins** | Restart follower | Log catch-up, 3/3 members | Member/lag status |
| **D — Leader down** | Stop current leader | Election, brief pause, service resumes on 2/3 | Leader identity, recovery time |
| **E — Publisher in-flight** | Publish close to leader failure | Confirm UNKNOWN/NACK may appear | Event IDs, confirmations, and dedup |
| **F — Consumer unacked** | Crash consumer after DB commit before ACK | Redelivery; business effect occurs only once | Inbox marker, duplicate count |
| **G — Lose second member** | In 3-member lab, stop another member while C is down | 1/3 queue cannot serve normally | Quorum status, confirm timeout |
| **H — Restore majority** | Restart one member, rejoin | Once 2/3 and leader return, service resumes | RTO, confirmed messages |
| **I — Non-member down** | In 5-node cluster, stop a node not hosting Q | Q keeps running; client gateway may drop | Client reconnect vs. quorum |
| **J — Network partition** | Isolate A from B/C in lab network | Majority B/C wins; A cannot continue alone | Absence of split-brain, leader change |
| **K — Disk/flow alarm** | Inject controlled resource limit | Queue has quorum yet publishes may still block | Alarm state, confirm latency |
| **L — Quorum AZ loss** | Simulate losing one AZ holding one replica | 2/3 remain operational if placement is proper | Member placement, queue status |

### 21.3. Practicing Without Faking Results

Start with **read-only** commands:

```bash
rabbitmq-diagnostics cluster_status

rabbitmq-queues quorum_status -p / orders.paid.qq

rabbitmq-diagnostics check_if_node_is_quorum_critical

rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers
```

Then, in an **isolated lab environment**, use the control mechanism prepared by the cluster team (container runtime, VM admin, Chaos Mesh, test firewall) to **stop one node in a controlled manner**. Record:

- Which node was leader/follower **before** each injection.
- Configured/online members **after** injection.
- Publisher confirm ACK/NACK/UNKNOWN per `eventId`.
- Consumer duplicates and DB business counts.
- Interruption duration and recovery once majority/leader return.

Do not include destructive node commands such as `force_reset` or volume deletion in the exercises: misusing those even on a shared staging cluster can destroy data.

### 21.4. Experiments Must Have Explicit Deadlines and Stop Conditions

Example bounds:

```text
max events / scenario: 200
max duration:         60 seconds
publisher confirms:   timeout 10 seconds
health checks:        every 2 seconds
test-only stop node:  at most 1 (follower/leader scenarios)
loss-of-majority:     only isolated disposable cluster
after test:           restore all members and verify quorum
```

Numbers are illustrative for a lab, not RabbitMQ defaults. When a node is down and majority is lost, do not build an infinite publish loop until the broker self-recovers; that can overflow client buffers and outboxes.

### 21.5. Lab Results Must Prove Both *Safety and Liveness*

- **Safety:** Quorum-confirmed events are not lost due to a supported single-member failure; business inbox creates zero duplicate invoices after redelivery.
- **Liveness:** Once majority and leader return, publish/consume resume within an observed recovery time.
- **No silent success:** Unconfirmed publishes are never recorded as accepted/sent.
- **No split-brain:** The minority does not process state changes as an independent queue.
- **Maintenance readiness:** Never take down a quorum-critical node unaddressed.

## 22. Real Quorum Monitoring: Node, Queue Member, Leader, and Business Outcomes

### 22.1. Four Observation Layers

| Layer | What to Monitor | If Data Is Missing |
| --- | --- | --- |
| **Cluster node** | Node up/down, peer connectivity, disk/memory alarms, inter-node network | Cannot identify infrastructure root cause |
| **Per-queue Raft** | Configured members, online members, leader, elections, membership changes | Cannot determine per-queue majority |
| **AMQP client** | Publisher confirm latency/timeout, NACK/returned; consumer reconnect/ACK/redelivery | Cannot see how the app is affected |
| **Business** | `eventId` applied, duplicates, committed invoices, outbox lag, DLQ age | Cannot prove business correctness |

A dashboard reading "3/5 cluster nodes up" **does not** replace inspecting each queue's quorum.

### 22.2. Commands to Read Configuration and Status

```bash
# Nodes in the cluster and reachable.
rabbitmq-diagnostics cluster_status

# Roles, leader, members of a quorum queue.
rabbitmq-queues quorum_status -p / orders.paid.qq

# Check whether current node is quorum-critical before maintenance.
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Queue types, Ready/Unacked message counts, consumer subscriptions.
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

# List consumers and active subscriptions.
rabbitmqctl list_consumers -p /

# Inspect channels, Unacked counts, and client connections.
rabbitmqctl list_channels \
  connection number consumer_count messages_unacknowledged

# Inspect bindings/routing.
rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key
```

Fields and outputs vary by RabbitMQ version/permissions; run `rabbitmqctl help` and `rabbitmq-queues help` on the running broker. With `quorum_status`, record **role, node name, member status, and leader** over multiple points in time rather than copying a single snapshot.

### 22.3. Application Metrics to Record

Metric names below are **instrumentation suggestions**, not guarantees that the RabbitMQ exporter provides these exact names:

| Metric | Meaning | Alert Condition |
| --- | --- | --- |
| `quorum_members_configured` | N of a queue | Unexpected change |
| `quorum_members_online` | Reachable and eligible members | Below quorum threshold |
| `quorum_margin` | Online - quorum required | Equals 0: losing 1 more member breaks quorum |
| `quorum_leader_changes_total` | Leader change count | Rising continuously: instability |
| `quorum_election_pause_seconds` | Duration without an active leader | Exceeds SLO |
| `quorum_replica_catchup_lag` | Replica log lag | Member failing to recover |
| `publisher_confirm_latency_p99` | From `basicPublish` to confirm | Spikes when disk/network slow |
| `publisher_confirm_unknown_total` | Timeouts/connection losses | Outbox risks resending duplicates |
| `publisher_nack_total` | Broker NACKs on publish | Needs publish outcome handling |
| `publisher_return_no_route_total` | Unroutable messages | Broken bindings/routing |
| `consumer_redelivery_total` | Redelivered messages | Failover/requeue or crashes |
| `consumer_unacked_age_seconds` | Delivery held too long | Handler/ACK timeout |
| `queue_messages_ready` | Backlog awaiting delivery | Slow consumer/downstream |
| `queue_messages_unacked` | Delivered but unacked backlog | Prefetch/slow handling |
| `outbox_oldest_pending_age_seconds` | Age of oldest unconfirmed publish event | Broker/relay outage |
| `billing_business_duplicate_total` | Duplicate eventIds suppressed | Recovery/republish rates |
| `billing_invoice_commit_total` | Invoices actually committed | Business completion SLO |
| `dlq_oldest_age_seconds` | Unresolved error backlog age | Retention/replay risk |

### 22.4. Quorum Margin Is a Very Intuitive Indicator

Example:

```text
Queue orders.paid.qq:
  Configured members = 3
  Online members     = 2
  Required majority  = 2

quorum_margin = 2 - 2 = 0

Meaning:
  The queue may still be accepting messages,
  but losing either of the two healthy members
  will strip the queue of quorum.
```

Do not alert only when online drops below threshold. Alert on **degraded quorum (`margin=0`)** so operators do not accidentally restart a remaining critical node.

### 22.5. Readiness vs. Majority

A node returning HTTP `/api/overview` or showing the Management UI does not prove:

- Queue members have caught up.
- The leader can commit messages.
- Publisher confirms meet target latency.
- Consumers are not losing ACKs.
- Billing committed the business transaction.

Maintain a synthetic publish/consume check **using a dedicated test queue and vhost** at a bounded rate alongside official production metrics; never inject test messages into live order queues unless a contract filters test events.

## 23. Runbook: Diagnosing "Queue Not Serving"

### 23.1. Triage in the First Few Minutes

When producers report confirm timeouts or consumers stop receiving:

1. Check connections/endpoints and broker logs: can clients actually connect?
2. Run `cluster_status`: are there down nodes or partitions?
3. Run `quorum_status` for the **affected queue**: member list, leader, online members?
4. Calculate `Q = floor(N/2)+1` using **the queue's configured N**.
5. Check whether a leader election is underway or majority has been lost for a sustained period.
6. Check disk/memory alarms, storage saturation, and inter-node networking.
7. Check publisher returns, channel exceptions, and permissions/routing.
8. Reconcile consumer ACKs/Unacked/DLQ and business commits.
9. Protect unconfirmed events with outbox/retry using the same ID; never mark SENT early.
10. If majority is missing, prioritize **restoring members/network/storage** over destructive actions.

### 23.2. Distinguishing Symptoms

| Symptom | Possible Cause | Verification | Action |
| --- | --- | --- | --- |
| 2/3 members healthy, leader still A, confirms normal | One follower offline | `quorum_status` | Restore follower; alert `margin=0` |
| 2/3 healthy but briefly leaderless | Leader just failed/election | Leader changes, logs | Wait bounded election, app retry |
| 1/3 members online | **Majority lost** | Queue online members vs. threshold | Restore node/network, throttle writes |
| 3/5 cluster nodes online, yet queue is 1/3 | Queue group is only A/B/C | Membership list | Do not rely on cluster count |
| Client TCP to node D succeeds, yet confirms time out | Queue leader unreachable/quorum lost | `quorum_status`, routed op | Diagnose queue, not just LB |
| Client disconnects when gateway node D fails | Gateway down, queue still healthy | Queue members still 3/3 | Reconnect client to healthy endpoints |
| Queue has majority, yet publishers are blocked | Disk/memory alarm | Broker alarms/logs | Resolve storage/resources, backpressure |
| Queue has majority, yet messages are unroutable | Missing exchange/binding | `basic.return`, bindings | Fix topology, retry same `eventId` |
| Queue Ready grows, consumer ACK/s=0 | Consumer failing/slow | Consumer count, Unacked, DB health | Fix application/downstream |
| High queue Unacked, redelivery spike | Consumer crash/ACK lost | Logs, delivery tags | Idempotent processing, retry budget |
| Leader flaps repeatedly | Network jitter/disk/CPU overload | Election logs, node metrics | Fix infrastructure, placement |
| Replica catch-up takes too long | Storage/network backlog | `quorum_status`, disk throughput | Monitor sync, do not restart more nodes |
| Cannot `add_member` while majority lost | Membership changes need consensus | `quorum_status` | Restore majority first |
| Confirm ACK received, yet Billing invoice missing | ACK ≠ business commit | Inbox/DLQ/routing/outbox | Reconciliation, audit |
| Upgraded only one node, yet queue stopped | Queue was already degraded pre-maintenance | Quorum-critical, preflight | Restore replica, roll back upgrade |
| AZ outage wiped out entire queue | Members colocated in same AZ | Placement mapping | Design AZ-aware membership |

### 23.3. While Majority Remains: Protect Remaining Capacity

- Pause non-essential topology/membership changes.
- Do not restart remaining quorum-critical nodes.
- Focus on recovering the disconnected follower and watching catch-up.
- Throttle publisher bursts if broker disk/network is strained; keep outbox pending.
- Verify publisher confirms and consumer commits keep progressing.
- Schedule further maintenance only after redundancy recovers.

### 23.4. When Majority Is Lost: Prioritize Recovery, Never Fake "Published"

- Halt/throttle producer retry storms using backoff, bounded in-flight, and outbox.
- Preserve **stable `eventId`** to resend once the queue recovers.
- Inspect remaining data-bearing members, network partitions, and VM/storage health.
- Restore enough members to re-establish a valid majority if possible.
- **Do not force-delete/reset/wipe queue data** just to turn "service green."
- If a majority of members suffered permanent loss, escalate to the disaster recovery procedure, verify backups/RPO/RTO, and reconcile against the business event source.
- Post-recovery, compare outbox events against publisher confirms/inbox business records; inspect lost/duplicate events and DLQs.

### 23.5. When Leader Elections Repeat

Leader flapping can result from:

- Rapidly fluctuating inter-node connectivity.
- Starved node CPU schedulers, VM pauses, or high disk I/O latency.
- Long suspend/resume stalls.
- Overly aggressive probes/automation restarting nodes repeatedly.
- Unbalanced leader placement overloading one node.

Never solve this solely by raising timeouts indefinitely. Measure p95/p99 network/disk, check node logs, and adjust resources/placement.

### 23.6. When an Operator Wants to Delete a "Broken" Member

First ask:

1. Is this a **temporary disconnect** or a **permanently lost node**?
2. Is there quorum to commit a membership change?
3. What critical Raft data does that member still hold?
4. Is there a new node with sufficient resources in an appropriate AZ to replace it?
5. After the change, how many members and what majority will remain?
6. Are there a rollback runbook and sign-off from the data-owning team?

Never run `forget_cluster_node` or `delete_member` casually; membership changes can affect multiple queue groups.

## 24. Impact of Resource Alarms, Flow Control, and Disk I/O

Even with a healthy 2/3 quorum, the broker can reject or block traffic due to:

- Disk free-space alarms.
- Memory high watermarks.
- Network congestion/partitions and inter-node latency.
- Insufficient fsync/storage throughput.
- Queue length/`max-length` policies.
- CPU saturation or too many queue leaders concentrated on one node.
- Consumer prefetch/credit limits or slow downstream processing.

### 24.1. Publisher Confirms Reflect System Pressure

Example:

```text
3-member queue has 3/3 online.
Slow broker disk → slow Raft log commits.
Publisher confirm p99: 20ms → 2500ms.
Application confirm timeout = 1000ms.

Application sees rising UNKNOWNs even though the queue still has majority.
Blindly retrying at full speed adds more load and duplicates.
```

Mitigation should focus on:

- Observing disk I/O, inter-member network, and Raft/confirm latency.
- Adjusting producer rate and bounded in-flight caps.
- Setting timeouts appropriate to realistic p99, with jitter/backoff and outbox.
- Never increasing publisher concurrency unboundedly to "outrun" a slow disk.
- Tracking Ready/Unacked queue metrics and business SLOs.

### 24.2. A Quorum Queue Is Not an In-Memory Cache

Quorum queues target **durable replicated storage**. Disks/volumes determine reliability and throughput; never use ephemeral storage for replicas meant to provide HA across node restarts.

### 24.3. Quorum Queues vs. Replicated Database Transactions

Raft guarantees consensus for **queue state**, not synchronized transactions with business DBs or external payment APIs. If a publisher confirm succeeds and the Billing DB transaction later fails, handle it with retries/DLX/compensation — you cannot "roll back a Raft commit alongside a SQL transaction."

## 25. Case Study Exercises and Answers

**Q1.** A quorum queue has 3 members. How many must be online and reachable to continue consensus?

**A:** **2/3**. Formula `floor(N/2)+1`.

**Q2.** A queue has 5 members, two offline. Does the queue still have a majority?

**A:** Yes, if the three remaining members can communicate and have a valid leader: `3/5`.

**Q3.** A queue has 4 members, two offline. Does the queue have a majority?

**A:** No. 3/4 is required; 2/4 is not more than half.

**Q4.** Why are odd group sizes usually more efficient than even ones?

**A:** For example, 3 and 4 members both tolerate at most one member loss, yet a group of 4 costs an extra replica. Odd groups better balance fault tolerance and cost.

**Q5.** A 5-node cluster has 3 nodes online, so every 3-member queue is still working, right?

**A:** No. A queue might have its members on the two dead nodes and one live node, leaving only 1/3; check per-queue membership.

**Q6.** One follower in a three-member queue fails while the leader stays healthy. Must the queue elect a new leader?

**A:** No. The existing leader can continue operating with the remaining follower, forming 2/3.

**Q7.** When a queue is at 2/3, what happens if one more member is lost?

**A:** Only 1/3 remains, losing majority. That is why 2/3 is a **degraded** state that requires alerting even while the queue still serves.

**Q8.** If the leader fails while two followers remain healthy, what happens?

**A:** The two followers can elect a new leader, experiencing a brief pause during election before resuming service. Publisher confirms may delay/NACK/UNKNOWN.

**Q9.** If the leader stays online but is isolated from both followers, can it keep accepting writes indefinitely?

**A:** No. It only holds 1/3, lacks a majority, and cannot commit queue state changes under Raft.

**Q10.** Partition A | B,C of a 3-member queue: which side can serve the queue?

**A:** Side **B,C** has 2/3 once it elects/maintains a valid leader. A is in the minority and cannot independently commit state changes.

**Q11.** Can both sides of a partition achieve a majority in a three-member group?

**A:** No, as long as they do not share members and the protocol holds. Any two majorities must intersect, preventing two independent groups from committing conflicting histories.

**Q12.** A client still has an active TCP connection to minority A. Does that mean publishes will succeed?

**A:** No. An open gateway connection does not replace quorum; operations may wait, time out, or fail.

**Q13.** In a 5-node cluster, node D does not host queue Q, yet all clients connect to D. If D dies, does Q lose majority?

**A:** No, because D is not a member of Q. However, client connections will drop and must reconnect.

**Q14.** A message is publisher-confirmed on a 3-member quorum. One follower fails permanently; the leader and other follower remain online. Is the message safe under quorum assumptions?

**A:** Being quorum-confirmed, the message is in committed state and a majority remains able to operate. Storage must still be preserved and remaining members must not be destroyed.

**Q15.** A publisher does not receive a confirm and then leader failover happens. Can you conclude the message never reached the broker?

**A:** No. The outcome is **UNKNOWN**. Retry with the same `eventId` and idempotent consumers.

**Q16.** Why does `basicPublish` returning not replace a `publisher confirm ACK`?

**A:** Returning from the Java API does not prove the broker replicated to quorum. Only publisher confirms report publish acceptance.

**Q17.** Does a confirm ACK automatically prove Billing created an invoice?

**A:** No. Billing still has to consume, commit DB, and ACK the delivery. Monitor business outcomes.

**Q18.** After leader election, a delivered message whose consumer ACK was lost may be redelivered?

**A:** Yes. Consumers must be idempotent by `eventId` and ACK after DB commit.

**Q19.** Does `prefetch=20` mean the queue needs 20 Raft members?

**A:** No. Prefetch caps Unacked deliveries for a consumer; quorum group size is the number of Raft replicas.

**Q20.** Can you enable global QoS on a quorum queue consumer channel?

**A:** Quorum queues do not support global QoS prefetch; use per-consumer prefetch.

**Q21.** Adding D/E to a cluster with a queue on A/B/C automatically makes Q 5 members?

**A:** Not by default. Requires `add_member`/`grow` or enabled/configured reconciliation, followed by verifying membership.

**Q22.** When Q is down to 1/3, can you run `add_member D` to raise Q to 2/4 and resume service?

**A:** Not that simply. Membership changes also require an active quorum; restore majority or use supported disaster recovery.

**Q23.** Does `rabbitmq-queues rebalance quorum` move Q's membership from A/B/C to C/D/E?

**A:** No. Rebalance moves leader placement; changing replica hosting nodes requires membership management.

**Q24.** Can three replicas on three nodes in the same AZ survive losing that AZ?

**A:** No. Sharing a failure domain loses 3/3; place members across multiple AZs and verify.

**Q25.** In RabbitMQ 4.4, what mechanism supports distributing members across AZs?

**A:** AZ-aware member placement using node tags and placement tag config/policy; verify broker version and member status.

**Q26.** C is offline while A/B are online at 2/3. Should you restart B immediately for an upgrade?

**A:** Not before restoring redundancy or having a safe plan. Restarting B leaves 1/3 and breaks majority. Run `check_if_node_is_quorum_critical`.

**Q27.** Quorum is at 3/3, yet publisher confirm p99 spikes sharply. Can that only be caused by losing Raft majority?

**A:** No. Disk I/O, network, memory/disk alarms, flow control, queue policies, or client bottlenecks can all cause slowness.

**Q28.** The queue has majority, yet consumers stop ACKing and Unacked rises. Is that a majority failure?

**A:** Not necessarily. Consumer handlers or downstream DBs may be slow/failing while prefetch holds deliveries. Inspect both app and broker.

**Q29.** Does a quorum queue guarantee one invoice per `OrderPaid` even if publisher/consumer retry multiple times?

**A:** Not automatically. You need stable `eventId`, transactional inbox/unique constraints, ACK after commit, and outbox for publishing.

**Q30.** Why should you avoid quickly resetting nodes or deleting and recreating the queue when majority is lost?

**A:** It can destroy committed Raft data, lose critical messages, or complicate recovery. Restore nodes/network, check RPO/RTO, and follow an approved DR/reconciliation plan.

**Q31.** A 5-member queue loses its leader and one follower. Does it still have quorum?

**A:** Potentially yes, if the remaining three members are online, connected, and elect a valid leader: 3/5 is a majority.

**Q32.** A quorum is at 2/3; adding a new node D and targeting 5 automatically gives 4/5 immediately?

**A:** No. Membership changes must commit and the new replica must synchronize; never assume all steps finished automatically. Read actual state via `quorum_status`.

## 26. Design and Operations Checklist

### 26.1. Before Creating the Queue

- [ ] Confirmed the queue genuinely needs replicated durability/HA, not a temporary RPC reply queue?
- [ ] Understood quorum queues have a leader/followers, consensus, and replication cost?
- [ ] Calculated `Q=floor(N/2)+1` based on **queue members**?
- [ ] Selected group size 3 or 5 per fault tolerance requirements and cost?
- [ ] Ensured the cluster has enough nodes to host members on distinct nodes?
- [ ] Identified failure domains (AZ/rack/power/network)?
- [ ] If using RabbitMQ 4.4, configured and verified AZ-aware placement?
- [ ] Selected quorum type at declaration; not redeclaring existing classic queues as quorum?
- [ ] Durable queue, durable exchange/binding, and persistent messages per contract?
- [ ] TLS, vhost permissions, users, and secrets properly managed?
- [ ] Broker nodes use durable storage and have a backup/DR plan?
- [ ] Benchmarked quorum throughput/latency for message size and member count?

### 26.2. Before Deploying Publisher and Consumer

- [ ] Publisher enables confirms and handles ACK/NACK/UNKNOWN?
- [ ] With `mandatory=true`, handles `basic.return`/unroutable messages?
- [ ] Publisher keeps a stable `eventId` across retries/outbox?
- [ ] Never marks outbox SENT just from `basicPublish` returning?
- [ ] Client has failover endpoints/reconnect/backoff, not a single hardcoded host?
- [ ] Bounded outstanding publishes/bytes; no retry storm when quorum is lost?
- [ ] Consumer uses manual ACK or Spring AUTO **after business commit**?
- [ ] Consumer is idempotent on `eventId` with a DB unique constraint?
- [ ] Distinguished `deliveryTag`/confirm sequence number from business `eventId`?
- [ ] Per-consumer prefetch is bounded; global QoS is not enabled for quorum queues?
- [ ] DLX/DLQ and retry/backoff configured; no infinite hot NACK requeue?
- [ ] Monitoring covers publisher confirms/returns and business commits?

### 26.3. Before Stopping or Replacing a Node

- [ ] Ran `cluster_status` and `quorum_status` for relevant queues?
- [ ] Checked whether the node is quorum-critical?
- [ ] Checked if any queue is already degraded at 2/3 or 3/5 right at threshold?
- [ ] Checked Raft leader placement and member catch-up?
- [ ] At most one member at risk of going offline per 3-member group at a time?
- [ ] If replacing a node, added/grown the new member and waited for sync before shrinking/removing old?
- [ ] Rollback plan exists if leader election/confirm latency exceeds thresholds?
- [ ] Kubernetes probes and graceful shutdown verified?
- [ ] CMR (if used) properly enabled/configured with limits understood?
- [ ] Dashboards track majority health, consumer redeliveries, and business outcomes?

### 26.4. During an Incident

- [ ] Distinguished gateway connectivity from queue majority?
- [ ] Distinguished temporary leader election from sustained loss of majority?
- [ ] Recorded all UNKNOWN publish confirms rather than treating them as definitely failed?
- [ ] Preserved outbox/retries with the same `eventId` without generating new business events?
- [ ] Halted maintenance on remaining quorum-critical nodes?
- [ ] Prioritized restoring members/network/disk over wiping Raft state?
- [ ] Refrained from force-deleting queues/resetting volumes before RPO/RTO assessment?
- [ ] Reconciled publisher confirms, DLQ, and business effects after recovery?
- [ ] Planned postmortem/chaos test to improve procedures?

## 27. Summary

**A quorum queue continues serving when the replica group of that specific queue has a reachable majority of members and maintains a valid leader — while infrastructure, clients, and required dependencies also remain healthy enough to carry out the work.**

Key takeaways:

1. **Majority is calculated on queue members, not cluster node count.** Group of 3 needs 2; group of 5 needs 3. A 5-node cluster with 3 nodes online can still contain a queue with only 1/3 members left.
2. **Raft protects safety through majority.** A minority cannot commit logs independently; when a leader fails while majority holds, followers can elect a new leader.
3. **Having a majority does not mean zero downtime.** Elections, inter-node networking, disks, flow control, and client recovery still pause publishing/consuming briefly.
4. **Publisher confirms tie to replicated commits.** Timeouts can be UNKNOWN, requiring retries with the same event ID and idempotent consumers.
5. **Consumer ACK differs from publisher confirm.** Quorum queues do not automatically guarantee exactly-once invoices/payments; business transactions and duplicate guards remain essential.
6. **Membership is explicitly managed.** Adding cluster nodes does not auto-add quorum replicas; CMR has conditions, and membership changes require quorum.
7. **Cross-AZ placement and maintenance preflight checks are vital.** Never restart a quorum-critical node or place all members in one failure domain.
8. **Losing majority is not a reason to delete data.** Restore quorum safely and run DR/reconciliation if needed.
9. **Measure safety, liveness, and business outcomes.** Never measure only nodes up or queue length.

### Visual Summary

```mermaid
flowchart TB
    P["Publisher<br/>stable eventId + confirms"] --> L["Quorum Queue Leader"]
    L --> R1["Follower 1"]
    L --> R2["Follower 2"]
    R1 --> M{"Majority online<br/>and valid leader?"}
    R2 --> M
    L --> M
    M -->|"Yes"| OK["Raft commit<br/>publisher confirm<br/>deliver + consumer ACK"]
    M -->|"No"| HOLD["Consensus stalled<br/>timeout / wait / recovery"]
    OK --> C["Idempotent consumer<br/>business DB commit"]
    HOLD --> REC["Restore member/network<br/>retry same eventId, backoff"]
```

**Final question:** If a 3-member queue in an ordering system is down to 2/3 healthy, do you have the visibility and procedures to know **which node must not be restarted**, which publishers currently have UNKNOWN confirms, and which business events need reconciliation after failover?

### Official References

- [RabbitMQ — Quorum Queues: Leader Election, Fault Tolerance, Data Safety, Availability, Membership](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Clustering and Network Partitions (4.3+)](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Queues and Routing](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Disk and Memory Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Production Checklist](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — Kubernetes Deployment Guide](https://www.rabbitmq.com/docs/kubernetes)
- [Spring AMQP — RabbitTemplate Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP — Resilience and Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
