# Leader, Follower, and the Role of Raft Consensus

**Chapter:** Quorum queue  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — Building asynchronous messaging systems with RabbitMQ; covering exchanges, queues, bindings, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, load limiting, security, and cluster operations.

A payment system receives `PaymentRequested` events through RabbitMQ. When a broker node fails, we want publisher-confirmed messages to remain safe and surviving consumers to continue processing after failover. However, **a three-node RabbitMQ cluster does not automatically mean every queue has three data replicas**. You must choose the **quorum queue** type, which maintains replicas across multiple nodes, and properly understand its consensus mechanism.

Each quorum queue is **an independent Raft group**: it has one **leader** coordinating the order of state changes and **followers** holding log replicas. A published message is safely confirmed within the scope of a quorum queue when a **majority of its members** accept it under Raft rules. If the leader is lost while the group retains a majority, a follower is elected as the new leader. If the majority is lost, the queue **cannot continue committing** merely to appear "available": it prioritizes preventing two conflicting histories.

> **Remember:** A quorum queue's Raft solves **a single consistent committed log order** and **leader failover**. It does not know whether a consumer has committed its database, does not automatically deduplicate all messages, and does not turn every node in the RabbitMQ cluster into a member of every queue.

## 1. Learning Objectives

After this lesson, you can:

1. Explain `quorum queue`, member/replica, leader, follower, term, Raft log, election, commit index, and majority using RabbitMQ examples.
2. Distinguish **queue leader** from **cluster node**, client connection node, and **Khepri metadata leader** (RabbitMQ 4.3+).
3. Trace the path: publish → exchange routing → queue leader → replica log → quorum commit → publisher confirm.
4. Calculate majority and tolerated failures for 1, 2, 3, 4, 5, and 7 members.
5. Explain why the minority side of a network partition **cannot** independently elect a writable leader.
6. Distinguish confirmed messages from in-flight/unconfirmed entries when the leader changes.
7. Handle consumer redelivery and idempotency when an ACK is lost after a business commit.
8. Declare a quorum queue with the correct `x-queue-type` in Java AMQP and Spring AMQP.
9. Use `rabbitmq-queues quorum_status` and quorum-critical diagnostics in operations.
10. Understand leader placement, member placement, 4.4 AZ-aware placement, rebalancing, and continuous membership reconciliation.
11. Run a lab with publisher confirms, manual ACK, and controlled failover on a dedicated cluster.
12. Design a failure injection matrix and alerts for quorum loss, election churn, and disk/replica pressure.
13. Recognize limitations around throughput, message ordering, retries, DLQs, and queue migration.
14. Choose data protection levels based on the failure model and test evidence, not just node count.

## 2. Each Quorum Queue Is Its Own Raft Group

In a three-node RabbitMQ cluster, leaders can be distributed as follows:

```mermaid
flowchart TB
    subgraph Cluster["RabbitMQ cluster — 3 nodes"]
      subgraph A["Node rabbit@a"]
        OLA["orders.qq — Leader"]
        PFA["payments.qq — Follower"]
      end
      subgraph B["Node rabbit@b"]
        OFB["orders.qq — Follower"]
        PLB["payments.qq — Leader"]
      end
      subgraph C["Node rabbit@c"]
        OFC["orders.qq — Follower"]
        PFC["payments.qq — Follower"]
      end
    end
    OLA -. "Raft log" .- OFB
    OLA -. "Raft log" .- OFC
    PLB -. "Raft log" .- PFA
    PLB -. "Raft log" .- PFC
```

`orders.qq` and `payments.qq` are **two independent Raft groups**. Node A can hold the leader for `orders.qq` while serving only as a follower for `payments.qq`. There is no single "RabbitMQ queue leader" for the entire cluster.

### 2.1. Commonly Confused Entities

| Concept | What Is It Exactly? | What It Is Not |
|---|---|---|
| RabbitMQ cluster node | A broker node in the cluster | Not by default a replica of every quorum queue |
| Quorum queue member/replica | A log/state replica of **one queue** on a node | Not a consumer, channel, or independent queue |
| Raft leader of a queue | The member coordinating queue operation ordering and replication | Not the leader of the entire cluster |
| Raft follower | A member receiving logs, following commit order, and participating in elections | Not a client subscriber |
| Client-facing node | The node accepting the app's TCP/AMQP connection | Not necessarily hosting the leader of the target queue |
| Khepri metadata leader | Raft leader of the metadata subsystem in RabbitMQ 4.3+ | Not identical to the leader of `orders.qq` |

Example:

```text
rabbit@a:
  orders.qq   = leader
  billing.qq  = follower
  emails.qq   = follower

rabbit@b:
  orders.qq   = follower
  billing.qq  = leader
  emails.qq   = follower

rabbit@c:
  orders.qq   = follower
  billing.qq  = follower
  emails.qq   = leader
```

A RabbitMQ cluster can have **many quorum queues**, each with its own leader. Balancing leaders across nodes spreads CPU/disk/network load; membership placement and leader placement are two separate concerns.

### 2.2. Followers Cannot Write Independently

A follower receives and stores log entries from the leader. It can become the new leader after a valid election, but **cannot commit a diverging history branch** while the old leader still serves a majority. Queue state changes flow through the queue leader, per [RabbitMQ Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues).

### 2.3. Clients Can Connect to a Non-Leader Node

```mermaid
flowchart LR
    P["Java publisher"] -->|"AMQP TCP"| C["rabbit@c<br/>client-facing"]
    C -->|"route/forward"| A["rabbit@a<br/>orders.qq leader"]
    A -->|"replicate"| B["rabbit@b<br/>follower"]
    A -->|"replicate"| C
```

Applications do not need to know which node holds the leader in order to publish or consume from the queue. RabbitMQ forwards queue-related operations to the queue leader across nodes. Connecting to a non-leader can introduce an **extra network hop**, so connection balancing and leader location affect latency.

## 3. What Does Raft Do for the Queue?

Raft is a consensus algorithm that keeps a group of members agreed on **an ordered sequence of operations**, even when some nodes are unresponsive.

| Raft Function | Application in a Quorum Queue |
|---|---|
| **Leader election** | Elects the member authorized to coordinate queue operations |
| **Replicated log** | Copies the order of operations (enqueue, acknowledgement/state changes, etc.) to followers |
| **Majority commit** | Does not consider an entry safe when held by only one member without meeting Raft rules |
| **State machine replication** | Members apply committed operations in a consistent order |
| **Term** | Distinguishes authority across successive leaders/elections |
| **Recovery/catch-up** | Returning followers replicate missed changes and handle snapshots if needed |
| **Membership change** | Adds or removes voting members provided valid quorum exists |

### 3.1. Illustrative Replicated Log

```text
Queue orders.qq, term=12, A leader, B/C followers

Index   Operation
-------------------------------
101     enqueue OrderCreated(E1)
102     enqueue OrderPaid(E2)
103     ack E1
104     enqueue OrderCancelled(E3)

A: [101][102][103][104]   leader
B: [101][102][103][104]   follower
C: [101][102][103]        follower (lagging)
```

If 104 is accepted by A+B and determined committed by Raft, C lagging does not block the queue from progressing. Once C's connection stabilizes, it catches up via log replication. **This is a conceptual diagram**, not a claim that every AMQP action maps 1:1 to a raw log file entry.

### 3.2. Term and Leader Election

```text
Term 7: A is leader
A loses connectivity with B,C
B+C form majority → elect B as leader in term 8
A lacks majority, cannot commit new entries
A reconnects → learns new term and follows valid leader
```

A candidate needs a majority of votes and a sufficiently up-to-date log under Raft election rules. Not every follower — especially one missing committed entries — can win an election regardless of data state. A term does not correspond to publisher sequence numbers, delivery tags, or business `aggregateVersion`.

### 3.3. Majority Intersection Preserves History Safety

In a three-member group, every pair of two members intersects:

```text
A+B and B+C intersect at B
A+C and B+C intersect at C
A+B and A+C intersect at A
```

This is the basis for election/log consistency rules ensuring the next leader cannot overturn a **validly committed** history. Allowing both sides of a network partition to write independently would cause split-brain, making it impossible to reconcile a single shared history without sacrificing data.

### 3.4. Raft Is Not Business Deduplication

The same `eventId` can be published twice by a producer when the first confirm is lost. Two publish attempts can create **two queued copies** even though the Raft log for each attempt is completely consistent. Consumers require a separate durable dedup/transaction ID; Raft does not treat `messageId` as a unique constraint.

## 4. Majority and Tolerated Member Failures

With N voting members of **one quorum queue**, the minimum majority is:

\[
Q(N) = \left\lfloor N/2 \right\rfloor + 1
\]

The number of members that can be lost while still preserving majority is:

\[
F(N) = N - Q(N)
\]

| N members | Q required | F tolerated | Notes |
|---:|---:|---:|---|
| 1 | 1 | 0 | No HA |
| 2 | 2 | 0 | Losing 1 loses majority |
| 3 | 2 | 1 | **Common HA group** |
| 4 | 3 | 1 | No better than 3 for F |
| 5 | 3 | 2 | Extra redundancy, higher replication cost |
| 6 | 4 | 2 | No better than 5 for F |
| 7 | 4 | 3 | High cost, benchmark required |

A 3-member group is usually the sweet spot. RabbitMQ defaults to a **group size of 3 when enough cluster nodes exist**; you can choose another `x-quorum-initial-group-size` at queue declaration time. Queue member count does not equal cluster node count unless actively arranged.

### 4.1. Group of 3, 2–1 Partition

```mermaid
flowchart LR
    subgraph Side1["Network partition: majority 2/3"]
       B["B — follower/new leader"]
       C["C — follower"]
       B <-.-> C
    end
    A["A — old leader<br/>1/3 left"] -.-|"unreachable"| B
```

B+C can elect a leader if Raft log/vote conditions hold; A lacks a majority and **cannot confirm new writes**. Clients can still open TCP to A, but queue publish/consume operations cannot validly complete on the minority side.

### 4.2. Group of 3, Losing 2 Members

```text
A online, B down, C down
Online queue members = 1
Majority required = 2
=> queue cannot commit / serve normal progress
```

Do not force-delete/recreate a production quorum queue to "bypass Raft" while B/C data might still be recoverable. If 2/3 members are **permanently lost**, follow a formal disaster recovery/restore procedure based on verified logs/backups rather than assuming automatic recovery.

### 4.3. Cluster Node Count Does Not Replace Queue Members

A cluster has 7 nodes with D/E/F/G healthy, yet queue `orders.qq` only has members A/B/C. If B and C die, **D/E/F/G do not automatically become members** of `orders.qq`. Operators must manage membership, or explicitly configure continuous membership reconciliation where supported.

### 4.4. Why Are Odd Numbers Usually Recommended?

4 members need 3 to commit, tolerating 1 failure — the same as 3 members (which need 2). 6 members need 4, tolerating 2 failures — the same as 5 (which need 3). The fourth/sixth member adds disk/network cost without increasing F; even numbers are not invalid, just usually suboptimal.

## 5. Path of a Publish to a Quorum Queue

```mermaid
sequenceDiagram
    participant P as Publisher
    participant X as Exchange routing
    participant A as Leader A
    participant B as Follower B
    participant C as Follower C
    P->>X: basic.publish(E-101)
    X->>A: Route to orders.qq
    A->>A: Append log entry
    A->>B: Replicate entry
    A->>C: Replicate entry
    B-->>A: Accepted
    Note over A,B: A+B reach 2/3 majority
    A-->>P: Publisher confirm ACK
    C-->>A: Catch up later (if lagging)
```

RabbitMQ docs specify that publisher confirms are emitted only once a message entering a quorum queue is **accepted and confirmed to the leader by a quorum of replicas**. This is a queue *transport/data safety milestone*, **not a consumer business result**. See [Publisher Confirms](https://www.rabbitmq.com/docs/confirms).

### 5.1. Three ACKs Never to Confuse

| Signal | Direction | Meaning |
|---|---|---|
| Follower Raft replication acknowledgement | Follower → queue leader | Replica accepted the log entry under Raft |
| Publisher confirm ACK | RabbitMQ → publisher | Publish attempt accepted by broker per target queue(s)/routing semantics |
| Consumer `basicAck` | Consumer → RabbitMQ | Delivery processed per consumer contract |

Although all are called "ACK," **you cannot deduce "publisher ACK ⇒ consumer committed DB."**

### 5.2. Publisher Confirm Does Not Guarantee a Destination Queue

If an exchange exists but **no binding** matches the routing key, a publisher using `mandatory=true` may receive:

```text
basic.return(NO_ROUTE)
publisher confirm basic.ack
```

This ACK confirms the broker processed the attempt at the exchange; it does not mean a quorum queue received the message. With an alternate exchange, the message may route to a backup queue without returning, leaving the intended business queue empty. Use returns, topology tests, and destination audits.

### 5.3. Confirm Timeout: UNKNOWN State

```mermaid
sequenceDiagram
    participant P as Publisher
    participant A as Leader
    participant B as Follower
    P->>A: Publish E-201
    A->>B: Replicate E-201
    B-->>A: Accepted
    Note over A,B: E-201 may already be committed
    A--xP: Confirm lost due to connection failure
    P->>A: Retry E-201, keeping eventId
    Note over A: Two queued copies may exist
```

After a timeout/connection loss, the application **cannot be sure** whether RabbitMQ accepted the message. Use a transactional outbox or durable publish source to retry **with the same eventId**, accepting duplicates with consumer idempotency.

### 5.4. Unconfirmed Messages Do Not Have the Same Raft Protection as Confirmed Ones

If leader A only appended E-202 locally and died before reaching quorum, a new leader may not have E-202; uncommitted entries from the old leader can be overwritten. **Raft does not guarantee keeping unconfirmed publish contents**.

Therefore, separate:

- **Confirmed:** Protected under the data safety contract provided a majority of relevant replicas are not permanently lost and storage assumptions hold.
- **Unconfirmed/UNKNOWN:** May or may not have committed; do not assume FAILED — retry/deduplicate.
- **Unroutable:** May still receive a publisher confirm ACK even though no queue received it.
- **Consumed:** A stage after publish; requires its own consumer ACK/DB contract.

## 6. Consumer ACK and Failover: Redelivery Still Happens

### 6.1. Quorum Queues Do Not Know If the DB Committed

```java
// Wrong: RabbitMQ drops the delivery before the business commit.
channel.basicAck(deliveryTag, false);
paymentService.recordPayment(orderId, amount);
```

If the consumer crashes in between, the broker considers the message done even though the payment was never recorded. Better:

```java
paymentService.processOnce(eventId, orderId, amount);
// This method must commit the idempotency marker + business effect.
channel.basicAck(deliveryTag, false);
```

### 6.2. Consumer ACK Lost After Business COMMIT

```text
Consumer C:
  DB COMMIT processed_events(E-301) + update inventory
  send basicAck
  leader dies/connection closes before ACK observed

New leader:
  E-301 delivery may be considered Unacked
  message redelivered

Consumer C2:
  processed_events(E-301) already exists
  skip duplicate business effect
  basicAck
```

Redelivery/duplicates after election are part of at-least-once semantics. Use a unique key `(subscription,eventId)` in the same DB transaction as the business effect; do not expect a quorum queue to deduplicate queued copies sharing a `messageId`.

### 6.3. Prefetch and Concurrent Deliveries

`basicQos(20)` caps the number of Unacked deliveries per consumer; it **does not** spawn 20 business threads. Upon failover, that batch of in-flight deliveries may be redelivered, causing a duplicate burst if ACK outcomes were ambiguous.

Quorum queues **do not support channel-wide global QoS prefetch**. Use per-consumer prefetch; never use `basicQos(prefetch, true)` on a quorum queue.

### 6.4. Raft Ordering Is Not Universal Business Ordering

Raft preserves a single order of committed log operations within each queue. It **does not** guarantee:

- Global logical ordering across independent publishers by timestamp.
- Two competing consumers committing to the DB in delivery order.
- Retries/redeliveries never causing an older message to appear after a newer one.
- Multi-queue routing or dead-letter loops preserving order.
- `aggregateVersion=2` never being published before version 1 due to an application bug.

If business logic requires strict ordering per `orderId`/`accountId`, use sequence/version gates, partitioning, and idempotency independently of Raft.

## 7. Three Failure Types to Distinguish: Follower, Leader, and Majority

### 7.1. Losing One Follower in a Group of Three

```text
Before failure:
  A=leader, B=follower, C=follower
After failure:
  C down
  A+B = 2/3 majority

Expected:
  - queue continues accepting publishes/confirms
  - consumers still receive messages through leader A
  - reduced redundancy; C must be fixed before another fault occurs
```

Do not look at "the queue is still running" and treat the incident as minor. If B dies before C recovers, the queue **loses quorum**.

### 7.2. Losing the Leader in a Group of Three

```text
A leader loses connectivity
B,C healthy = 2/3 majority
→ election: B or C becomes valid leader
→ brief pause on some operations during election window
→ broker resumes confirming publishes and delivering messages
```

Observable events:

- Consumers may briefly stop receiving new messages.
- Publisher confirms may be delayed, NACK, or become UNKNOWN depending on each attempt.
- Clients connected to A may need to reconnect; clients on B/C can resume operations via the new leader.
- Unacked deliveries may be redelivered.
- When follower A returns, it catches up missing logs from the new leader and does not reclaim leadership merely because it held it before.

RabbitMQ 4.3+ network partition docs explain that operations may be held/forwarded after election or fail with timeouts; therefore, never claim "every publish during election immediately NACKs." <https://www.rabbitmq.com/docs/partitions>

### 7.3. Losing Two Members in a Group of Three

```text
A leader online
B,C disconnected
Only 1 of 3 members reachable
No majority
→ queue cannot safely commit changes
```

The broker has no valid mode to "keep writing on A and merge logs with B/C later." That would violate Raft safety. If B/C only suffer a transient network issue, restore connectivity so quorum returns. If both suffered permanent data loss, it is a specialized DR incident — do not force-delete the queue.

### 7.4. Losing a Node Outside Membership

A cluster has five nodes A–E; `orders.qq` only has members A, B, C. If D dies:

- Does not reduce online members of `orders.qq`.
- Does not directly cause the queue to lose quorum.
- Clients connected to D must still reconnect to a surviving node.
- Metadata store (Khepri) and other quorum queues have their own failure scopes to evaluate.

**Therefore:** evaluate incidents at the **per-queue membership** level, not merely by counting restarted cluster pods.

### 7.5. Follower Catch-Up

When C returns after B/A have processed additional messages:

```text
A leader: [log 100 ... 150]
B online: [log 100 ... 150]
C rejoin: [log 100 ... 107]
  → receives missing entries/snapshot per protocol
  → eventual catch-up
```

A lagging follower may be restricted from winning a leader election under Raft safety rules. Never treat "node running" as "member fully caught up." Avoid running maintenance on another member immediately after an old member restarts before proper log synchronization completes.

### 7.6. Process Crash vs. Network Partition

| Event | Node Still Exists on Host? | Disk Logs Intact? | What to Diagnose |
|---|---|---|---|
| RabbitMQ process restart | Depends on runtime | Usually yes if volume/data not deleted | Recovery duration, leader reelection |
| TCP partition | Yes | Yes | Majority reachability, election churn |
| VM pause/hypervisor migration | Yes, briefly frozen | Yes | Failure detector, clock/latency spikes |
| Disk/volume lost | Possibly | **Potentially lost** | Durable replica count, DR |
| Node added to cluster | Yes | No queue replicas yet | Membership placement/reconciliation |
| Non-member node down | No impact on queue replica count | Unrelated to that queue | Client reconnect, metadata/other queues |

RabbitMQ 4.3+ uses adaptive failure detection for replicated components; do not build runbooks around a fixed heartbeat number as if it were a guaranteed leader election time.

## 8. Queue Raft Group vs. Metadata Raft Group

Starting in RabbitMQ **4.3**, cluster metadata is managed by **Khepri**, a Raft-based metadata store; Mnesia and legacy partition strategies were removed in this modern release. A RabbitMQ cluster can contain multiple Raft groups:

```mermaid
flowchart TD
    C["RabbitMQ cluster nodes"] --> K["Khepri metadata Raft group<br/>exchange/queue definitions, bindings"]
    C --> Q1["Raft group orders.qq<br/>leader + followers"]
    C --> Q2["Raft group billing.qq<br/>leader + followers"]
    C --> Q3["Raft group notifications.qq<br/>leader + followers"]
```

The Khepri leader is **not** a "RabbitMQ cluster master" routing every message. A queue may have a valid elected leader while new declarations/bindings require metadata quorum; conversely, metadata may be healthy while one quorum queue has lost two of three members.

### 8.1. Four Layers When Debugging Timeouts

```text
Layer 1 — Client:
  TCP/TLS/authentication, DNS, retries, blocked connection

Layer 2 — Routing/metadata:
  exchange exists, binding key, alternate exchange,
  Khepri metadata quorum

Layer 3 — Queue Raft:
  orders.qq membership, queue leader, majority,
  follower lag, Raft log and disk availability

Layer 4 — Consumer/business:
  Ready vs Unacked, prefetch, consumer ACK,
  DB transaction, idempotency, DLQ/retry
```

Never conclude layer 3 is healthy just because `rabbitmq-diagnostics cluster_status` shows all cluster nodes up. You need `rabbitmq-queues quorum_status` for the specific affected queue.

### 8.2. Important Version Differences

Partition-handling settings like `pause_minority`/`autoheal` in legacy RabbitMQ/Mnesia docs are **not** how RabbitMQ 4.3+ Khepri manages partitions. When writing runbooks, specify the exact server version and consult the matching official documentation. <https://www.rabbitmq.com/docs/partitions>

## 9. Declaring a Quorum Queue and Understanding Group Size

### 9.1. Java AMQP 0.9.1

```java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");
args.put("x-quorum-initial-group-size", 3);

channel.queueDeclare(
        "orders.qq",
        true,   // durable
        false,  // exclusive
        false,  // autoDelete
        args);
```

This creates a 3-member queue **only when the cluster has enough eligible nodes under declaration conditions**. Verify actual membership with `quorum_status`; never assume three replicas are healthy solely from the config value.

### 9.2. Properties That Differ from Classic

| Property | Quorum Queue | Consequence |
|---|---|---|
| `x-queue-type` | `quorum` | Chosen at declare time, cannot be changed via policy |
| Durable | **Required** | Do not use transient queues |
| Exclusive | **Not supported** | Do not use for exclusive reply-to queues |
| Server-named queue | Not supported per docs | Use explicit, long-lived names |
| Replication | Across Raft members | Requires majority |
| Consumer ACK | Manual ACK supported | Does not protect DB transactions automatically |
| Publisher confirms | Supported | Must be enabled on the producer |
| Global prefetch | Not supported | Use per-consumer prefetch |
| Poison delivery limit | Supported | Does not replace a retry classifier |
| DLX/dead-letter strategy | Supported | Default vs. at-least-once must be designed |
| Single Active Consumer | Supported | Does not guarantee exactly-once effects |

Do not attempt to redeclare an existing classic queue as quorum under the same name:

```java
// May fail with PRECONDITION_FAILED if orders.work
// already exists under another queue type.
args.put("x-queue-type", "quorum");
channel.queueDeclare("orders.work", true, false, false, args);
```

Moving from classic to quorum requires a **controlled migration of topology/consumers/messages**, not just changing an argument.

### 9.3. Initial Group Size vs. Subsequent Reality

RabbitMQ defaults to group size **3**, placing up to three members on three different cluster nodes when available. 3 members is the practical minimum to survive one member failure. You can choose `x-quorum-initial-group-size=5` when five nodes exist and the workload truly requires surviving two failures.

**There are never two replicas of the same quorum queue on one RabbitMQ node**. Running three containers on the same host/disk only proves process-failure handling, **not** survival of a host or availability-zone outage.

### 9.4. Adding Cluster Nodes Does Not Automatically Increase Queue Membership

```text
Day 1: Cluster A,B,C
orders.qq members = {A,B,C}

Day 2: Add nodes D,E
Cluster nodes = {A,B,C,D,E}
orders.qq members still = {A,B,C}
```

To add D/E as members, you need membership operations approved by the Raft quorum or configured reconciliation. **Do not** raise an alert claiming "5-node cluster, 5-replica quorum queue" without checking `quorum_status`.

## 10. Managing Replicas and Leader Placement

### 10.1. Membership CLI

The commands below **modify topology** and should only be run on a lab cluster or in production with change approval:

```bash
# Add a replica of orders.qq on a new node:
rabbitmq-queues add_member --vhost "/" \
  "orders.qq" "rabbit@node-d"

# Remove a replica from membership:
rabbitmq-queues delete_member --vhost "/" \
  "orders.qq" "rabbit@node-c"

# Grow in bulk (check --help for your version):
rabbitmq-queues grow "rabbit@node-d" all

# Shrink replicas off a node scheduled to retire:
rabbitmq-queues shrink "rabbit@node-c"
```

Membership changes require a majority of the queue to commit. When replacing a node, prefer **adding the new node and new member → waiting for synchronization → only then decommissioning the old node**. Never reduce a healthy three-member queue down to one member just to save costs and still call it HA.

### 10.2. Leader Placement and Membership Placement Are Different

**Membership placement:** which nodes hold replicas of the queue.

**Leader placement:** among those members, which node currently holds the leader. Moving the leader does not necessarily move or add replicas.

RabbitMQ supports `queue-leader-locator`:

- `client-local`: prefers the node to which the declaring client is connected (default when applicable).
- `balanced`: tries to distribute leaders to reduce load concentration, subject to the current algorithm/limits.

Illustrative policy example:

```bash
rabbitmqctl set_policy --vhost "/" \
  qq-leader-balance '^orders\.' \
  '{"queue-leader-locator":"balanced"}' \
  --apply-to queues --priority 10
```

Leader locator selection primarily affects **queue declaration**; it is not a promise that leaders will automatically shift after every election or load spike.

### 10.3. Rebalancing Leaders Does Not Change Membership

```bash
# Rebalance leaders of quorum queues.
# HAS IMPACT: schedule after evaluating criticality.
rabbitmq-queues rebalance quorum

# Scope to a queue pattern if supported in your current version:
rabbitmq-queues rebalance quorum \
  --queue-pattern '^orders\.'
```

Rebalancing can trigger leadership transfers, temporarily increasing latency or causing brief interruptions. It **does not** turn non-member cluster nodes into new members; that is what `add_member/grow` is for.

### 10.4. RabbitMQ 4.4: AZ-Aware Member Placement

Starting in RabbitMQ **4.4**, quorum queue members can be placed according to an **availability-zone tag**. On each RabbitMQ node, declare the tag (different values matching real locations):

```ini
# Example node in AZ-1
node_tags.az = az1

# Use the "az" tag field to distribute queue members:
quorum_queue.member_placement_tag = az
```

Or via policy:

```bash
rabbitmqctl set_policy --vhost "/" qq-az-aware \
  '^orders\.' \
  '{"member-placement-tag":"az"}' \
  --apply-to queues --priority 20
```

For example, in a cluster spanning three AZs with enough healthy nodes per AZ, a 3-member quorum queue should receive one replica per AZ under AZ-aware placement. Default placement without AZ awareness could place **two replicas in the same AZ**; losing that AZ leaves 1/3 ⇒ loss of quorum even though the cluster still has nodes in other zones.

**Notes:**

- Node tags must reflect **real failure domains** (rack/AZ/DC), not arbitrary labels.
- If topology tags are missing or invalid, placement may fall back and miss the distribution goal.
- `quorum_status` can display AZ info when placement tags are active; verify per queue.
- "3 replicas on 3 pods on the same host" does not mean 3 independent AZs.
- Do not stretch replicas across large geographic distances without measuring RTT/latency/elections; HA and performance involve trade-offs.

### 10.5. Continuous Membership Reconciliation (CMR)

RabbitMQ includes **continuous membership reconciliation** to grow queue members toward a target when enabled/configured.

Illustrative config (apply only after evaluation):

```ini
quorum_queue.continuous_membership_reconciliation.enabled = true
quorum_queue.continuous_membership_reconciliation.target_group_size = 3
```

Per current documentation:

- CMR is **disabled by default**; do not assume it is enabled.
- It inspects the current group and looks for eligible new nodes to add members when below target.
- A **temporary node/member failure** does not immediately trigger reconciliation to replace the replica; permanent removal or deliberate auto-remove settings are needed.
- CMR **does not replace** member management when a node is permanently lost.
- Joining a new node to the cluster does not guarantee every queue gains a member there if CMR is disabled or conditions aren't met.

Read [Quorum Queues — Membership Management](https://www.rabbitmq.com/docs/quorum-queues) and verify version-appropriate settings before changing production.

## 11. Diagnosing Leader, Followers, and Quorum Health

### 11.1. Non-Destructive Read-Only Commands

```bash
# Cluster status and reachable nodes:
rabbitmq-diagnostics cluster_status

# Leadership/member state of ONE queue:
rabbitmq-queues quorum_status --vhost "/" "orders.qq"

# Status of queues in vhost:
rabbitmqctl list_queues --vhost "/" \
  name type durable messages_ready messages_unacknowledged

# Check whether the current node is critical for any majority,
# useful before stopping or rolling upgrades:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Flag syntax varies across CLI tools/versions; examples here follow current pages. Run `--help` if your cluster runs a different version. All commands require valid permissions in an authorized environment.

### 11.2. Quorum Status Is the Most Important Evidence

Possible output description (schematic):

```text
Queue: orders.qq
Leader: rabbit@a
Members:
  rabbit@a  leader    online
  rabbit@b  follower  online
  rabbit@c  follower  online

Majority required = 2 / total members = 3
```

**This is illustrative output, not verbatim output from a specific CLI version.** Real output may include commit/index/raft state or AZ columns depending on the RabbitMQ release.

### 11.3. `cluster_status` Alone Is Insufficient

`rabbitmq-diagnostics cluster_status` shows nodes/cluster connectivity, whereas quorum membership is a subset of cluster nodes. Combine:

1. Reachable node list.
2. `quorum_status` of the affected queue.
3. Queue leader and number of healthy/caught-up members.
4. Publisher confirms/returns/unknown outcomes.
5. Consumer Ready/Unacked and DB/downstream latency.
6. Disk/memory/network resource alarms.
7. Khepri metadata issues during declare/bind/policy operations.

### 11.4. Quorum-Critical Check Before Maintenance

A single node may be the **last required member** keeping numerous quorum queues at majority. Before stopping or rolling-upgrading, run `rabbitmq-diagnostics check_if_node_is_quorum_critical` on the target node and check broker/queue health.

**There is no rule that "stopping one node at a time is always safe"**: if another member is already down, stopping one more node can strip many queues of their majority.

### 11.5. Recording Evidence Before a Failover Lab

```text
queue: orders.qq
RabbitMQ version: 4.4.x
members: A, B, C
leader before: A
online members before: 3
publisher confirmed eventIds: E-01..E-20
consumer applied eventIds: E-01..E-10
inflight/unacked eventIds: E-11..E-12
planned fault: stop A (ONLY dedicated lab)
leader after: B/C
eventual remaining logical events: E-11..E-20
duplicates tolerated: yes, but effectCount per eventId == 1
```

You cannot verify reliability solely from a UI screenshot showing queue Ready=0: it could mean consumers ACKed, messages never entered the queue, messages are Unacked, or messages expired by TTL/policy.

## 12. Safety Differs from Availability, Durability, and Exactly-Once

| Statement | How Can It Be Stated? | Conditions Required |
|---|---|---|
| Queue still works when 1/3 members lost | Yes, if 2/3 stay connected and maintain quorum | Healthy group of 3 |
| Publisher-confirmed message protected from one member failure | Yes under the quorum data safety contract | Majority persisted/available, no data/queue deletion |
| Queue available when 2/3 members lost | **No** | Majority lost |
| `basicPublish` returning means committed | **No** | Must use confirms |
| Publisher confirm ACK means consumer finished processing | **No** | It is a transport receipt |
| RabbitMQ deduplicates messages with same `messageId` | **Not by default** | Consumer idempotency |
| Same queue preserves side-effect processing order | Not with multiple consumers/retries | Aggregate version gate/serial processing |
| 3-node cluster ⇒ all queues have 3 replicas | **No** | Check each queue's membership |
| 3 replicas on one host ⇒ survives host crash | **No** | Requires independent failure domains |
| WAL/replication ⇒ no backups needed | **No** | DR/retention, accidental deletes still possible |
| Quorum Raft ⇒ zero-latency failover | **No** | Election window can pause operations |
| Setting `durable=true` on classic makes it quorum | **No** | Requires queue type `quorum` at declaration |

### 12.1. Do Not Conflate Consistency and Delivery Guarantee Terms

Raft provides **consensus on queue state** within the supported failure model. At-least-once delivery depends on **consumer ACK** and **publisher retry**. Exactly-once business effects require **application idempotency/transactions**.

A system with a quorum queue where consumers ACK before DB COMMIT can still lose business effects. A system with strong consumer dedup where publishers omit confirms/outbox can still fail to publish a DB-committed event.

### 12.2. Testing Network Partitions Is Not Arbitrary Chaos in Production

Simulating network partitions or stopping a leader is **high-impact fault injection**. Perform it only on a dedicated lab cluster with owned resources; never kill production nodes, block inter-node traffic, or delete volumes carrying real traffic.

## 13. Consensus Performance and Cost

Raft is not free:

- The leader needs CPU/network to coordinate operations.
- Followers use disk and network to replicate.
- Quorum commits depend on enough members, RTT, and storage latency.
- Publisher confirm throughput is affected by batching/in-flight windows.
- Leader migration can introduce new connection forwarding hops.
- Large queues/backlogs/Unacked messages can cause WAL, segment, and compaction pressure.
- Many quorum queues create many Raft groups, adding scheduler/metadata overhead.
- Running replicas across distant AZs can raise confirm latency and election sensitivity.

### 13.1. Do Not Promise Linear Throughput with Replica Count

For a single queue:

```text
N=3, Q=2: replicated log writes and majority confirm.
N=5, Q=3: more replicas/acks, higher fault tolerance.
```

N=5 does not give one queue five parallel leaders; **there is still only one leader** at a time. If a workload needs higher throughput, consider sharding across multiple queues by business key and balancing leaders, or RabbitMQ Streams for append-only/replay workloads.

### 13.2. Quorum vs. Classic/Stream by Use Case

| Use Case | Suggestion |
|---|---|
| Critical work queue, multiple consumers, needing HA/data safety | Quorum queue |
| Temporary queue, short-lived exclusive/reply-to | Classic queue is better suited |
| Ultra-low latency without replicated queue safety needs | Evaluate classic |
| Large logs, multi-consumer replay, millions of backlogged messages | Look at RabbitMQ Streams |
| Strict business ordering across multiple consumer groups | Add version gates/partitioning, not just queue type |
| Command requiring exactly-once external payment | Idempotency/outbox/reconciliation; quorum is insufficient |

RabbitMQ 4.4 has optimized quorum queues across releases, so never claim every quorum queue is always slower than classic in all benchmarks. Still, **consensus, disk/network, and majority** introduce unavoidable trade-offs.

### 13.3. Do Not Tune Raft Internals Without Measurements

Settings like `quorum_queue.wal_*`, segment size, and replication batching in RabbitMQ 4.3+ are advanced configuration that affect memory/disk/latency. Before changing them:

1. Record baseline p50/p95/p99 publish confirm latency.
2. Record queue depth, Unacked, disk write latency, and WAL/segment sizes.
3. Load-test failure modes, not only the happy path.
4. Consult version-specific docs/support.
5. Test on staging and keep a rollback plan.

Reducing fsync/batch settings purely for nicer benchmarks can alter the data safety profile or increase storage overhead; not recommended in an introductory exercise.

## 14. Three-Node Lab: Observing Leader/Follower and Publisher Confirms

This lab uses **three independent RabbitMQ containers on one machine** to study election/quorum. It demonstrates broker process failover, **not** survival of losing a host, disk, rack, or AZ.

**Goal:** Create a quorum queue with exactly three members, publish 12 confirmed events, inspect leader/member status, stop the **lab-only** leader, then consume confirmed messages and observe redelivery of an Unacked message.

### 14.1. Prerequisites and Safety Limits

- Docker/Compose and enough resources to run three RabbitMQ nodes.
- RabbitMQ 4.4.x, Java 17+, and RabbitMQ Java AMQP 0-9-1 client 5.x.
- Local ports `5672`, `5673`, `5674`, and `15672` must be free. If occupied, adjust ports in Compose and Java environment variables.
- **Never run Docker stop, `join_cluster`, or member changes on production.**
- The lab uses sample user/pass, binding ports only to `127.0.0.1` without network exposure.
- Each container has a **separate** Docker volume; three containers on one host do not equal three failure domains.

### 14.2. Compose Simulating Three RabbitMQ Nodes

Save the following as `compose.yaml` **in a learner-owned lab directory**; do not save it into the source module authored by the Worker:

```yaml
name: quorum-raft-training

services:
  qq1:
    image: rabbitmq:4.4.1-management
    container_name: qq-raft-1
    hostname: qq1
    environment:
      RABBITMQ_ERLANG_COOKIE: "local-lab-cookie-change-me"
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: labpass
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - qq1data:/var/lib/rabbitmq

  qq2:
    image: rabbitmq:4.4.1-management
    container_name: qq-raft-2
    hostname: qq2
    environment:
      RABBITMQ_ERLANG_COOKIE: "local-lab-cookie-change-me"
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: labpass
    ports:
      - "127.0.0.1:5673:5672"
    volumes:
      - qq2data:/var/lib/rabbitmq

  qq3:
    image: rabbitmq:4.4.1-management
    container_name: qq-raft-3
    hostname: qq3
    environment:
      RABBITMQ_ERLANG_COOKIE: "local-lab-cookie-change-me"
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: labpass
    ports:
      - "127.0.0.1:5674:5672"
    volumes:
      - qq3data:/var/lib/rabbitmq

volumes:
  qq1data:
  qq2data:
  qq3data:
```

Start the containers **for the first time on an empty lab environment**:

```bash
docker compose up -d

docker exec qq-raft-1 rabbitmq-diagnostics ping
docker exec qq-raft-2 rabbitmq-diagnostics ping
docker exec qq-raft-3 rabbitmq-diagnostics ping
```

The three containers **start as three independent RabbitMQ nodes**, not yet a cluster. Join them via CLI while running:

```bash
# In RabbitMQ 4.1+, join_cluster performs preparation automatically,
# no manual stop_app/reset needed beforehand.
# Use ONLY on newly created lab nodes with no data to keep.
docker exec qq-raft-2 rabbitmqctl join_cluster rabbit@qq1
docker exec qq-raft-3 rabbitmqctl join_cluster rabbit@qq1

# Only proceed to group size=3 once rabbit@qq1, rabbit@qq2, rabbit@qq3 appear.
docker exec qq-raft-1 rabbitmq-diagnostics cluster_status
```

In RabbitMQ 4.1+, `join_cluster` handles the required membership preparation/reset; **do not run an extra `rabbitmqctl reset`**. Joining a cluster is an administrative action that can wipe data on the target node; perform it only on the two lab nodes **holding no data to preserve**. [RabbitMQ — Clustering and Khepri](https://www.rabbitmq.com/docs/metadata-store/clustering).

### 14.3. Check Before Publishing

Only when all cluster nodes are online:

```bash
docker exec qq-raft-1 rabbitmq-diagnostics cluster_status

# After the queue is created by Java:
docker exec qq-raft-1 rabbitmq-queues \
  quorum_status --vhost "/" "lab.qq.orders.<runId>"
```

If the cluster has only one node or nodes have not joined yet, **do not treat a Java declaration with group size=3 as proving three replicas exist**.

### 14.4. Maven Dependency and Execution Modes

```xml
<dependency>
  <groupId>com.rabbitmq</groupId>
  <artifactId>amqp-client</artifactId>
  <version>5.36.0</version>
</dependency>
```

The Java program below has three modes:

- `publish`: declare exchange + 3-member quorum queue, bind, and publish 12 confirmed messages.
- `leave-unacked`: receive one delivery and **intentionally close the channel without ACKing** to observe redelivery (lab only).
- `drain`: receive remaining messages, log `redelivered`, and ACK after simulated processing.

Use the same `LAB_RUN_ID` across runs to access **the same queue**. When switching connections to a surviving node after failover, change `LAB_PORT`; production consumer applications should use **client address rotation/reconnect** rather than hardcoding a single failed host.

### 14.5. Complete Java Code

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.TimeUnit;

public final class QuorumLeaderFollowerLab {

    private static final int NUMBER_OF_EVENTS = 12;

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: publish | leave-unacked | drain");
        }

        String mode = args[0];
        if (!Set.of("publish", "leave-unacked", "drain")
                .contains(mode)) {
            throw new IllegalArgumentException(
                    "Unsupported mode=" + mode);
        }

        String runId = env("LAB_RUN_ID", "raftdemo1");
        if (!runId.matches("[A-Za-z0-9_-]{1,20}")) {
            throw new IllegalArgumentException(
                    "LAB_RUN_ID must be 1..20 safe characters");
        }

        String queue = "lab.qq.orders." + runId;
        String exchange = "lab.qq.events." + runId;
        String key = "orders.created";

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("LAB_HOST", "localhost"));
        factory.setPort(Integer.parseInt(
                env("LAB_PORT", "5672")));
        factory.setUsername(env("LAB_USER", "labuser"));
        factory.setPassword(env("LAB_PASS", "labpass"));
        factory.setRequestedHeartbeat(15);
        factory.setAutomaticRecoveryEnabled(true);

        try (Connection connection =
                     factory.newConnection("qq-raft-" + mode + "-" + runId);
             Channel ch = connection.createChannel()) {

            switch (mode) {
                case "publish" ->
                        publishAll(ch, queue, exchange, key, runId);
                case "leave-unacked" ->
                        leaveOneUnacked(ch, queue);
                case "drain" ->
                        consumeAndAck(ch, queue);
                default ->
                        throw new IllegalStateException("Unreachable");
            }
        }
    }

    private static void publishAll(
            Channel ch, String queue, String exchange,
            String key, String runId) throws Exception {

        ch.exchangeDeclare(
                exchange, BuiltinExchangeType.DIRECT, true);

        Map<String, Object> args = new HashMap<>();
        args.put("x-queue-type", "quorum");
        args.put("x-quorum-initial-group-size", 3);

        // Must have 3 eligible cluster members, not merely
        // three unjoined containers.
        ch.queueDeclare(
                queue, true, false, false, args);
        ch.queueBind(queue, exchange, key);

        ch.confirmSelect();
        Set<String> returned = new HashSet<>();

        ch.addReturnListener(response -> {
            synchronized (returned) {
                returned.add(
                        response.getProperties().getMessageId());
            }
        });

        for (int i = 1; i <= NUMBER_OF_EVENTS; i++) {
            String eventId =
                    "E-" + runId + "-" + String.format("%03d", i);

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2) // Persistent
                            .contentType("text/plain")
                            .contentEncoding("UTF-8")
                            .timestamp(
                                    java.util.Date.from(Instant.now()))
                            .build();

            long start = System.nanoTime();

            ch.basicPublish(
                    exchange, key, true, props,
                    ("OrderCreated " + eventId)
                            .getBytes(StandardCharsets.UTF_8));

            // Synchronous per message for clarity
            // (not optimized for production throughput).
            ch.waitForConfirmsOrDie(10_000);

            synchronized (returned) {
                require(!returned.contains(eventId),
                        "Unroutable event " + eventId);
            }

            double elapsedMs =
                    (System.nanoTime() - start) / 1_000_000.0;

            System.out.printf(
                    "CONFIRMED id=%s latencyMs=%.2f%n",
                    eventId, elapsedMs);
        }

        System.out.println(
                "PASS: " + NUMBER_OF_EVENTS
                + " publisher confirms, queue=" + queue);
        System.out.println(
                "NOW INSPECT: rabbitmq-queues quorum_status");
    }

    private static void leaveOneUnacked(
            Channel ch, String queue) throws Exception {

        ch.queueDeclarePassive(queue);

        // autoAck = false on basicGet means the broker
        // DOES NOT auto-ACK the delivery.
        GetResponse delivery = ch.basicGet(queue, false);
        require(delivery != null,
                "No message ready for leave-unacked test");

        String eventId =
                delivery.getProps().getMessageId();

        System.out.println("RECEIVED_BUT_NOT_ACKED "
                + eventId
                + " tag=" + delivery.getEnvelope().getDeliveryTag());

        // Return to caller: try-with-resources closes the channel.
        // Broker can return the Unacked delivery back to the queue.
        // Do this only on a lab queue, never in production.
    }

    private static void consumeAndAck(
            Channel ch, String queue) throws Exception {

        ch.queueDeclarePassive(queue);
        ch.basicQos(8); // Per-consumer prefetch

        Set<String> seenInThisProcess = new HashSet<>();
        int deliveries = 0;
        int idlePolls = 0;

        while (idlePolls < 25) {
            GetResponse delivery = ch.basicGet(queue, false);

            if (delivery == null) {
                idlePolls++;
                Thread.sleep(100);
                continue;
            }

            idlePolls = 0;
            deliveries++;

            String eventId = delivery.getProps().getMessageId();
            require(eventId != null && !eventId.isBlank(),
                    "Missing eventId");

            // Simulation of business processing only.
            // Production needs a DB unique marker and COMMIT
            // before ACKing.
            boolean firstInThisProcess =
                    seenInThisProcess.add(eventId);

            System.out.printf(
                    "DELIVERY id=%s redelivered=%s firstSeen=%s%n",
                    eventId,
                    delivery.getEnvelope().isRedeliver(),
                    firstInThisProcess);

            ch.basicAck(
                    delivery.getEnvelope().getDeliveryTag(),
                    false);
        }

        System.out.printf(
                "DRAIN FINISHED deliveries=%d uniqueInProcess=%d%n",
                deliveries, seenInThisProcess.size());
        System.out.println(
                "In-memory dedup is NOT durable across restart.");
    }

    private static String env(
            String name, String fallback) {
        String v = System.getenv(name);
        return v == null || v.isBlank() ? fallback : v;
    }

    private static void require(boolean ok, String detail) {
        if (!ok) {
            throw new IllegalStateException(detail);
        }
    }
}
```

### 14.6. Running the Lab in Phases

On Linux/macOS/Git Bash, the following assumes the program has been built with the Java client dependency:

```bash
# Use a unique run ID so it does not collide with other learners.
export LAB_RUN_ID=raftdemo1
export LAB_HOST=127.0.0.1
export LAB_PORT=5672

# Phase 1: 3-node broker healthy.
java QuorumLeaderFollowerLab publish

# Phase 2: inspect leader and 3 members.
docker exec qq-raft-1 rabbitmq-queues \
  quorum_status --vhost "/" "lab.qq.orders.raftdemo1"

# Phase 3: fetch one delivery, intentionally leave unacked, then close channel.
java QuorumLeaderFollowerLab leave-unacked
```

Running `java QuorumLeaderFollowerLab` assumes classpath/dependencies are configured (e.g., via Maven exec plugin or IDE). In a normal Maven project, invoking `java` directly requires the proper classpath; the JDK does not include the client JAR.

### 14.7. Stopping the LAB Cluster Leader and Consuming

Check `quorum_status` to identify the current leader:

- If leader is `rabbit@qq1`, **in this lab only** run `docker stop qq-raft-1`.
- If leader is `rabbit@qq2`, in this lab only run `docker stop qq-raft-2`.
- If leader is `rabbit@qq3`, in this lab only run `docker stop qq-raft-3`.

**Do not blindly stop `qq-raft-1` if it is not the leader**, as that would test a follower failure instead. Example when leader is `qq1`:

```bash
# ONLY on dedicated lab, after confirming qq1 is leader.
docker stop qq-raft-1

# qq2/qq3 retain 2/3 majority; check the new leader:
docker exec qq-raft-2 rabbitmq-queues \
  quorum_status --vhost "/" "lab.qq.orders.raftdemo1"

# Connect to a surviving node to consume:
export LAB_PORT=5673
java QuorumLeaderFollowerLab drain

# Restore the stopped lab node:
docker start qq-raft-1

# Verify the follower has caught up:
docker exec qq-raft-2 rabbitmq-queues \
  quorum_status --vhost "/" "lab.qq.orders.raftdemo1"
```

**In PowerShell**, set environment variables using `$env:LAB_RUN_ID = "raftdemo1"`, `$env:LAB_PORT = "5673"`; do not copy bash `export` verbatim. The stop/start commands are manual lab exercises and must not be executed automatically by authoring workers.

### 14.8. Oracles to Record

| Milestone | Evidence |
|---|---|
| Cluster healthy | Three nodes reachable in `cluster_status` |
| Queue created | `quorum_status` shows three members on three nodes |
| Publisher safety | Every eventId has a publisher confirm ACK, no `basic.return` |
| Delivery Unacked | `leave-unacked` reads one eventId and does not ACK |
| Leader fail | `quorum_status` shows new leader after election, still 2/3 online |
| Data safety | All 12 confirmed eventIds eventually available/consumed; zero missing logical events |
| Redelivery | Previously unacked event may appear with `redelivered` indication |
| Recovery | Old leader rejoins as member, follower catches up |
| Business correctness | In production, only 1 DB side effect per logical eventId via idempotency |

**Warning:** The lab program does not include DB idempotency and does not assert message count = 12 after failover; strong data-safety proof requires a durable test harness storing eventIds/acks and properly timed fault injection. Local runs can fail due to setup, load, routing, or the queue not genuinely having 3 members.

### 14.9. Why Not Test Majority Loss on This Same Code?

Stopping **two nodes in a three-node group** can cause Khepri cluster metadata to lose majority and make the queue unavailable, causing client timeouts/hangs. Only perform that in an isolated lab with sufficient recovery time and full logs. **Never run `reset`/volume deletion when quorum is lost just to force a test PASS**; restart the nodes still holding data and inspect logs and health.

## 15. Spring AMQP: Quorum Declaration, Confirms, and Manual ACK

### 15.1. Declaring a Spring Queue with Explicit Queue Type

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuorumOrderTopology {

    @Bean
    Declarables quorumOrderResources() {
        DirectExchange events =
                new DirectExchange("orders.events", true, false);

        Queue quorum = QueueBuilder.durable("orders.qq")
                .quorum()
                .withArgument("x-quorum-initial-group-size", 3)
                .build();

        Binding binding = BindingBuilder
                .bind(quorum)
                .to(events)
                .with("order.created");

        return new Declarables(events, quorum, binding);
    }
}
```

**Check:** `QueueBuilder.quorum()` and fluent `withArgument` depend on the Spring AMQP version; if `.quorum()` is unavailable, use `.withArgument("x-queue-type","quorum")` where supported. This declares a **new queue**; do not reuse an existing classic queue's name.

### 15.2. Publisher Confirms and Returns

Spring Boot:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Read password from secret/environment
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Illustrative publisher:

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderQuorumPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderQuorumPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishOnce(String eventId, String payload)
            throws Exception {

        MessageProperties properties = new MessageProperties();
        properties.setMessageId(eventId);
        properties.setContentType("application/json");
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
                payload.getBytes(StandardCharsets.UTF_8),
                properties);

        CorrelationData correlation =
                new CorrelationData(eventId);

        rabbitTemplate.send(
                "orders.events", "order.created",
                message, correlation);

        CorrelationData.Confirm result =
                correlation.getFuture()
                        .get(10, TimeUnit.SECONDS);

        if (!result.isAck()) {
            throw new IllegalStateException(
                    "Publish NACK: " + result.getReason());
        }

        // Meaningful only when publisher returns and
        // mandatory routing are actually enabled.
        if (correlation.getReturn() != null) {
            throw new IllegalStateException(
                    "Unroutable publish, eventId=" + eventId);
        }

        // Transport confirmed, NO consumer result yet.
        // Caller must persist outbox first if recovery is needed
        // when confirm outcome is UNKNOWN.
    }
}
```

If `getFuture().get` times out or loses connection, do not assume the publish definitively failed; retry with the **same eventId** from a durable source. `getReturn()==null` does not prove delivery to the intended business queue if routed through an alternate exchange/queue or if returns are disabled.

### 15.3. Consumer Manual ACK

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderQuorumConsumer {

    private final OrderEventProcessor processor;

    public OrderQuorumConsumer(OrderEventProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
            queues = "orders.qq",
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties()
                .getDeliveryTag();

        try {
            // Inside: schema validation, idempotency
            // marker + business effect in same DB TX.
            processor.processOnce(message);

            channel.basicAck(tag, false);
        } catch (PermanentPayloadException fatal) {
            // Only send to DLQ if source queue has
            // verified DLX + binding/target.
            channel.basicReject(tag, false);
        } catch (TemporaryDependencyException transientFailure) {
            // WARNING: requeue=true can hot-loop.
            // Use only if quorum 4.3+ delayed retry policy
            // or a proper durable backoff design is configured.
            channel.basicReject(tag, true);
        }
    }
}
```

`OrderEventProcessor` and both exceptions in the snippet are **application classes** implemented by the developer, not RabbitMQ library classes.

**Do not treat `catch Exception → basicNack(true)` as a retry policy.** Data/permanent errors must be classified; 503 errors need bounded retries/delay; unknown external side effects must be reconciled before retrying.

### 15.4. Spring AUTO vs. Broker `autoAck`

In Spring `AcknowledgeMode.AUTO`, the container ACKs when the listener returns normally and delegates errors to an error handler. It is **not** equivalent to broker `autoAck=true`. A listener using `@Async` or an in-memory executor and returning early can cause the container to ACK **before** the business commit; asynchronous handling needs a durable inbox or explicit completion contract.

### 15.5. Connecting Producers and Consumers to Multiple Nodes

A production application should configure a list of node endpoints or a load balancer with health checks and retry semantics (e.g., `spring.rabbitmq.addresses` in Spring Boot per version/config). Clients reconnect to a healthy node when the node holding their TCP connection fails; RabbitMQ routes internally to the queue leader.

**Do not** configure all producers to connect directly to a hardcoded leader hostname; the leader can change after an election. Client node selection and transport recovery are distinct from internal broker Raft leader election.

## 16. Observing Failover in Java/Spring Applications

### 16.1. Why an Open Publisher Connection Does Not Prove the Queue Is Working

A client has a healthy TCP connection to node C, yet `orders.qq` has only A online out of A/B/C after a partition. The TCP connection stays up and `cluster_status` lists the local node, but **the quorum queue lacks a majority** so publish confirmations cannot proceed as expected.

There are three distinct health checks:

- **Node live:** socket/management health.
- **Queue available:** queue leader + majority reachable.
- **Application ready:** publisher confirms healthy and consumer/DB meeting SLO.

A `/health` check that merely pings a RabbitMQ port does not guarantee 2/3 quorum.

### 16.2. Protecting the Publisher During Long Elections

- Bounded in-flight publish window; avoid holding tens of thousands of messages in RAM unbounded.
- Correlated confirms; distinguish ACK, NACK, RETURN, UNKNOWN.
- Timeouts with backoff/jitter; avoid hammering retries while majority is lost.
- Transactional outbox for events committed with business state.
- Circuit breaker/flow control when queue, disk, or cluster is unavailable.
- Stable `eventId` so consumers can deduplicate.
- Dedicated metrics for confirm latency and inconclusive attempts.

### 16.3. Protecting the Consumer During Redelivery

- Manual ACK after DB commit/inbox handoff.
- Idempotency unique key `(subscription,eventId)` alongside the business effect.
- Do not infer from `redelivered=false` that a logical event is brand new; publisher retries can create fresh queued copies not yet redelivered.
- Bound prefetch/concurrency to avoid post-failover storms.
- For external payment APIs, enforce provider idempotency and reconciliation.
- Do not rely on delivery count as business ordering.

### 16.4. Example Consumer Inbox Transaction

```sql
CREATE TABLE processed_events (
    subscription VARCHAR(100) NOT NULL,
    event_id VARCHAR(150) NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (subscription, event_id)
);

-- Inside the same transaction as the business update:
BEGIN;

INSERT INTO processed_events(
    subscription, event_id, payload_hash
) VALUES (
    'order-consumer',
    :event_id,
    :payload_hash
)
ON CONFLICT DO NOTHING
RETURNING event_id;

-- ONLY IF INSERT succeeded:
-- UPDATE domain_table ...;

COMMIT;

-- ONLY AFTER COMMIT:
-- channel.basicAck(tag, false);
```

On insert conflict, check the payload hash/aggregate identity to distinguish a **benign duplicate** from an **eventId collision**; never ignore a message sharing an eventId with a different payload. When the business effect hits an API outside the DB, a local transaction alone does not make that API call exactly-once.

## 17. Fault Injection Matrix for Raft, Publisher, and Consumer

This table lists **test scenarios**, not executed results. Run each case only on a dedicated lab cluster with unique eventIds and evidence persisted outside the broker.

| ID | Scenario | Expected Behavior | Oracle |
|---|---|---|---|
| **R-00** | 3/3 members healthy | Leader + followers normal | `quorum_status` shows 3 members |
| **R-01** | One follower lost | 2/3 majority still processes | Publish/consume eventually progresses |
| **R-02** | Follower returns | Catches up on log | Member healthy/caught-up |
| **R-03** | Queue leader lost, followers healthy | New leader elected | Leader name changes, operations resume |
| **R-04** | Publish during election | Confirm may delay/NACK/UNKNOWN | Outbox retries same eventId |
| **R-05** | Confirmed before leader loss | Not lost within supported failure model | Confirmed ID set remains complete |
| **R-06** | Entry only on leader, not majority | Not guaranteed safe | May disappear after election |
| **R-07** | 2/3 members lost | No quorum left | Stall/timeout, no split-brain |
| **R-08** | 1–2 partition | Minority cannot commit | No two diverging committed histories |
| **R-09** | Network heals | Old member catches up | Log/queue state converges |
| **R-10** | Client on non-leader node | RabbitMQ routes to queue leader | Publish confirmed |
| **R-11** | Client on failed node | Needs reconnect | Reconnects to live endpoint |
| **R-12** | Consumer DB COMMIT, ACK lost | Redelivery may occur | Unique marker, `effectCount=1` |
| **R-13** | Consumer ACK before DB COMMIT, crash | Business effect may be lost | **Design FAIL** |
| **R-14** | Publisher retries after confirm UNKNOWN | Duplicate logical copies | Deduplicated by stable eventId |
| **R-15** | Mandatory publish without binding | `basic.return` then confirm ACK | Do not treat as received by business queue |
| **R-16** | Alternate exchange routes to backup | May not return | Check intended destination |
| **R-17** | 5-node cluster, queue has only 3 members | Remaining two nodes do not vote for queue | Count 3-member quorum accurately |
| **R-18** | Cluster node added | Queue membership does not auto-grow | Compare members before/after |
| **R-19** | `add_member` when quorum healthy | New replica receives log | Member/catch-up status |
| **R-20** | Leader rebalance | Leader may change | Membership unchanged |
| **R-21** | Loss of AZ holding 2/3 replicas | Queue loses quorum | Failure-domain audit |
| **R-22** | 4.4 AZ-aware across 3 AZs | 1 member per AZ when conditions hold | `quorum_status` AZ column |
| **R-23** | CMR disabled | No auto-grow | Config/status match |
| **R-24** | CMR enabled, follower temporarily down | Does not necessarily auto-replace | Understand triggers/`auto_remove` |
| **R-25** | Khepri metadata election | Metadata ops may be delayed | Metadata ≠ queue Raft |
| **R-26** | Disk alarm/slow WAL | Confirm latency spikes | Backpressure, bounded retries |
| **R-27** | Three containers on one physical host | Process failover OK, host failure unprotected | Do not call this multi-AZ HA |
| **R-28** | Redeclare classic queue as quorum | Property equivalence failure | Migration required |
| **R-29** | Enable channel global QoS | Quorum queue channel error | Per-consumer QoS |
| **R-30** | Continuous poison message redelivery | Policy/delivery-limit takes effect | Bounded retry + DLQ |
| **R-31** | Quorum at-least-once DLX, target unavailable | Pending/backpressure | Monitor dead-letter backlog |
| **R-32** | Publisher ACK, consumer offline | Queued message awaits processing | Do not conclude business success |
| **R-33** | Operator purges/deletes queue | Replication does not save accidental deletion | Backups/ACL/change process |

### 17.1. Placing the Fault in the Right Time Window

To test R-03:

```text
1. Quorum queue genuinely has 3 healthy members.
2. Publisher sends 20 eventIds, receives confirms, saves IDs outside broker.
3. Stop the exact node holding the leader (LAB ONLY).
4. Verify the two remaining members elect a new leader.
5. Consume/reconcile the set of 20 confirmed eventIds.
6. Restore the stopped node, wait for follower catch-up.
```

To test R-04, interrupt **after the publish attempt is sent but before the client receives the confirm**. Then retry the same eventId from the outbox and verify consumer side effects do not duplicate. Do not treat killing processes at random as proof of hitting the intended failure window.

### 17.2. Oracles to Keep Separate

```text
Logical event count:        1
Publisher attempts:         >= 1, possibly 2
Queue copies/deliveries:    >= 1, possibly more
Business effect count:      <= 1
```

Raft does not promise each eventId has only one queued copy. In a leader-failure test, what must hold is **zero loss of confirmed messages within supported data-safety conditions** and no conflicting committed logs; for business logic, durable dedup is needed to prevent duplicate effects.

### 17.3. Ready=0 Does Not Prove Data Safety

Queue `messages_ready=0` can happen because:

- Consumers successfully ACKed.
- Deliveries are currently Unacked.
- Publishers never routed messages to the queue.
- Messages expired by TTL, overflowed, or went to DLX.
- The queue lacks a healthy leader to accept new entries.
- Messages were consumed and archived elsewhere.

Tests must record eventIds, publisher confirms, observed deliveries, committed DB effects, and retention/DLQ state. In Raft tests, disable policies that delete messages for business reasons so TTL expiration isn't mistaken for log loss.

## 18. Production Observability and Alerting

### 18.1. Signals to Monitor

| Signal | Question |
|---|---|
| Queue leader node | Where is the leader, is it changing abnormally? |
| Members online/total | Does the queue still have a majority? |
| Follower lag | Is any replica lagging and needing catch-up? |
| Election frequency | Are network/disk issues causing leader churn? |
| Publisher confirm rate | How many publishes/s is the broker confirming? |
| Publisher confirm p95/p99 | Is quorum commit latency rising? |
| Publisher NACK/UNKNOWN | Are failover/connection issues happening? |
| `basic.return`/unroutable | Are exchange bindings missing or wrong? |
| Ready/Unacked | Backlog and consumer in-flight count? |
| Consumer redelivery rate | Crash/ACK loss/poison loops? |
| Quorum storage/WAL/segment pressure | Are disk/compaction bottlenecked? |
| Disk/memory alarms | Is the broker blocking publishers? |
| Client reconnect count | Is client networking stable? |
| Per-node queue leaders count | Are leaders concentrated on one node? |
| Per-AZ member distribution | Would one AZ failure lose majority? |
| DLQ oldest age/delivery-limit | Is error processing being triaged? |
| Business duplicates suppressed | Is idempotency working? |

Names in the table are **instrumentation signals**, not claims that the RabbitMQ Prometheus exporter ships those exact metric names by default. Combine UI, exporter metrics, read-only CLI, logs, and tracing. Never use `eventId` as a high-cardinality metric label.

### 18.2. Practical Alerts

1. **Lost quorum:** online members below majority, urgent page.
2. **Degraded quorum:** online equals bare majority, block maintenance on other members.
3. **Prolonged leaderless state:** election fails to finish within SLO.
4. **Rising confirm latency p99:** inspect Raft log/storage/network RTT.
5. **Election churn:** check packet loss, overload, disk stalls.
6. **Rising follower lag:** check I/O, inter-node links, node recovery.
7. **Rising publisher UNKNOWN:** outbox lag and duplicate attempts may climb.
8. **Rising post-failover redeliveries:** check consumer idempotency/ACKs.
9. **Topology change returns `NO_ROUTE`:** do not treat confirm ACK as routed into a queue.
10. **One AZ holds two members:** architectural risk alert prior to an outage.

### 18.3. Dashboard Split Across Four Layers

```text
[Cluster & Khepri]
  reachable nodes, metadata operations, resource alarms

[Queue Raft]
  per-queue leader, online/total members, election changes, lag

[Publisher transport]
  confirms, returns, unknown outcome, outbox pending age

[Consumer/business]
  Ready, Unacked, redelivery, DLQ, processed_events, DB latency
```

A dashboard showing only cluster CPU/RAM or queue Ready depth is insufficient to evaluate Raft availability or business correctness.

### 18.4. Illustrative Structured Log

```json
{
  "eventId": "E-201",
  "queue": "orders.qq",
  "queueType": "quorum",
  "leader": "rabbit@qq2",
  "membersTotal": 3,
  "membersOnline": 2,
  "publisherConfirm": "ACK",
  "publisherReturn": false,
  "consumerRedelivered": true,
  "idempotencyResult": "DUPLICATE_SUPPRESSED",
  "traceId": "tr-72c9"
}
```

This is a composite application log record, **not** a JSON payload RabbitMQ emits natively in full. Never log unprotected payloads containing tokens or payment details.

## 19. Runbook When a Queue Loses Its Leader or Majority

### Step 1 — Capture Exact Context and Incident Scope

```text
RabbitMQ version:
Vhost/queue:
Queue type:
Declared members:
Online/healthy members:
Leader before/after:
Publisher confirmed / unknown eventIds:
Unacked consumer deliveries:
Node/network/disk alarms:
```

Do not assume all quorum queues broke together; different Raft groups can have different members.

### Step 2 — Run Read-Only Diagnostics

```bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status --vhost "/" "orders.qq"
rabbitmq-diagnostics check_if_node_is_quorum_critical
rabbitmqctl list_queues --vhost "/" \
  name type messages_ready messages_unacknowledged
```

Inspect logs for elections, connectivity, disk, network, and client returns. Separate Khepri metadata issues from queue Raft issues.

### Step 3 — If a Follower Was Lost but Majority Remains

Preserve the active majority; halt rolling restarts on other nodes. Inspect disk/volumes, nodename/DNS/Erlang cookie, inter-node networking, and logs. Restore the follower with its original data and wait for catch-up before further maintenance.

### Step 4 — If the Leader Was Lost but Majority Remains

Observe the election; ensure clients on the failed node reconnect to surviving endpoints. Publishers preserve the outbox and resolve UNKNOWN confirmations using the same `eventId`; consumers prepare for redeliveries. Do not mutate membership simply because a queue takes a few seconds to elect a leader.

### Step 5 — If Majority Is Lost

Halt any changes that could cause further data loss. Prioritize restoring original members/volumes. Do not delete the queue, reset the broker, or run `forget_cluster_node` to force availability before analyzing data state and DR. If data across a majority is permanently lost, report that **normal Raft recovery is not possible** and escalate to an approved disaster recovery procedure.

### Step 6 — After Recovery

- Verify leader and healthy member count.
- Wait for follower catch-up; confirm alerts and confirm latency stabilize.
- Reconcile confirmed eventIds against consumer effects, backlog, and DLQ.
- Reconcile publisher UNKNOWNs; retry with the same `eventId` if needed.
- Verify redeliveries caused zero double business effects.
- Update the failure matrix/regression tests and review AZ placement/maintenance guards.

## 20. Common Anti-Patterns When Using Quorum Queues

| Misconception / Wrong Practice | Root Issue | How to Fix |
|---|---|---|
| "Three-node cluster ⇒ every queue has three replicas" | Queue membership is per-queue | Inspect `quorum_status` per queue |
| "A cluster has only one Raft leader" | Each queue has its own Raft group, Khepri has another | Distinguish roles |
| "Leader down ⇒ any follower writes independently" | Requires election/quorum/log safety | Wait for a valid leader |
| "Keep accepting writes without majority for zero downtime" | Split-brain risk | Restore quorum |
| "N=4 is definitely better than N=3" | Tolerates the same single member failure | Choose group size based on F |
| "Publisher ACK equals consumer ACK" | Two separate milestones | Use confirms and manual consumer ACK |
| "`basicPublish` returning means replicated" | No confirm enabled | Enable publisher confirms |
| "Confirm timeout means message definitely lost" | Outcome UNKNOWN | Outbox retry with same `eventId` |
| "RabbitMQ deduplicates by `messageId`" | Not by default | Consumer unique marker |
| "ACK before DB COMMIT is still safe thanks to Raft" | Raft does not know about DB | ACK after commit |
| "Leader rebalance gives the queue more replicas" | Membership is independent | `add_member`/CMR if needed |
| "Adding a node grows all queues automatically" | CMR is opt-in, membership is explicit | Inspect queue membership |
| "Three pods on one host equal three AZs" | Same failure domain | Proper AZ-aware placement |
| "Change classic→quorum by redeclaring" | Queue type is immutable | Migration plan |
| "Raft creates exactly-once business effects" | Redeliveries/duplicate publishes happen | Idempotency |
| "Stopping nodes one-by-one during upgrade is always safe" | Group may already be degraded | Quorum-critical check |
| "Khepri leader is the leader of `orders.qq`" | Two different Raft groups | Diagnose per layer |
| "With quorum we need no backups" | Operator deletion/catastrophic loss | Retention/DR |
| "Chaos test by stopping production nodes" | Service/data risk | Dedicated lab cluster |

## 21. Self-Check Exercises

### Exercise A — Identifying Roles

Cluster A/B/C has `orders.qq` leader A, followers B,C and `payments.qq` leader B, followers A,C.

1. How many leaders exist in the cluster? Can node A be both a leader and a follower?
2. If A dies, which queue needs an election and which only loses a follower?
3. Can a publisher connected to C send to `orders.qq`?

**Answer:** Two separate queue leaders; A holds different roles; `orders` requires election between B+C, while `payments` only loses a follower if B+C retain quorum; clients can connect to C and RabbitMQ routes to the leader.

### Exercise B — Majority

Calculate Q and F for N=1, 2, 3, 4, 5, 7 and explain why N=4 is usually no better than N=3 in tolerated failures.

### Exercise C — 1–2 Network Partition

A, the previous leader, is partitioned from B+C. Which side can elect? Can A while still running confirm new messages? If A appends an entry without a majority, is that message guaranteed to survive after reconnect?

### Exercise D — Confirmed and UNKNOWN

E1 receives a publisher ACK; E2 loses connection before confirm. The leader then dies.

- How does E1's safety differ from E2's?
- Can you say E2 was definitely lost?
- When retrying E2, how must IDs and dedup be handled?

### Exercise E — Mandatory Return

The exchange exists but lacks a binding. A publisher with `mandatory=true` receives `basic.return(NO_ROUTE)` followed by a publisher confirm ACK. Can the outbox event be marked as delivered to the intended queue? Why or why not?

### Exercise F — Consumer Redelivery

A consumer COMMITs an inventory reservation and then its ACK is lost. The new leader redelivers E-001. Write the unique `processed_events` schema and commit → ACK logic so inventory is not reserved twice. Why does `redelivered=false` fail to prove an `eventId` was never processed?

### Exercise G — Five Nodes, Three-Member Queue

Cluster A–E, but the queue is only on A/B/C. B and C die while D and E stay healthy: why is the queue unavailable? Can D/E be added immediately while quorum is already lost?

### Exercise H — AZ-Aware Placement

A cluster has A,B in AZ1; C in AZ2; D,E in AZ3. A three-member queue is placed on A,B,C. What happens if AZ1 fails? Propose a one-member-per-AZ placement and how to verify `quorum_status` after declaration on RabbitMQ 4.4.

### Exercise I — Rolling Maintenance

Queue A/B/C has A down, B leader, C follower. What happens if you stop B to upgrade? Which quorum-critical check command should be run first?

### Exercise J — Java Lab

Run `publish` for 12 events, `leave-unacked` on one delivery, stop the queue leader **in the lab only**, then `drain` from a healthy member. Record leader before/after, confirmed IDs, and the redelivery flag. Why is the `HashSet` in the Java lab not durable consumer idempotency?

### Exercise K — Leader Rebalance

A cluster has 20 quorum queues whose leaders are all concentrated on node A; members are spread across A/B/C. How can rebalancing help, does it change membership, and does it need a maintenance window? Does adding node D automatically create replicas on D?

### Exercise L — Layering Timeouts

A publisher experiences timeouts while `cluster_status` shows three nodes; the queue's `quorum_status` reports only 1/3 healthy. Distinguish node liveness, metadata quorum, queue leader/majority, and consumer business health.

### Exercise M — Quorum Ordering and DLX

E1 is retried via DLX and re-enters after E2. Is Raft log consistency broken? To enforce `aggregateVersion=1` before `2` in the business handler, what mechanism is needed outside Raft?

### Exercise N — Choosing the Replication Factor

A service sets an SLO of publisher confirm p99 ≤ 50 ms and must survive one AZ outage across three AZs. When do you choose N=3 vs. N=5? How do RTT and I/O influence the choice? Why not increase to N=7 just to have more replicas?

## 22. Implementation Checklist

- [ ] Understand each quorum queue is an independent Raft group; leader/followers are per queue.
- [ ] Queue type declared `quorum` from the start; never redeclare a classic queue with the same name.
- [ ] `durable=true`, `exclusive=false`, `autoDelete=false` suited for long-lived queues.
- [ ] Actual group size verified via `quorum_status`, not inferred from args.
- [ ] Majority Q and tolerated failures F calculated per queue.
- [ ] Members distributed across real failure domains/AZs.
- [ ] RabbitMQ 4.4 AZ-aware placement configured if appropriate.
- [ ] Leader placement and membership placement managed separately.
- [ ] Never assume adding a cluster node automatically creates a queue replica.
- [ ] CMR target/auto-remove/enablement understood before enabling.
- [ ] Membership changes performed only while healthy quorum is active.
- [ ] Check quorum-critical and degraded queues before stopping a node.
- [ ] Publishers use confirms; handle ACK/NACK/RETURN/UNKNOWN.
- [ ] Mandatory routing/alternate exchange verified.
- [ ] Durable outbox/source exists to retry unknowns with the same `eventId`.
- [ ] Consumers manual-ACK after DB commit/durable inbox handoff.
- [ ] Consumers are idempotent to handle redeliveries and duplicate publishes.
- [ ] Never use broker `autoAck` for critical business effects.
- [ ] Use per-consumer prefetch, never channel global QoS.
- [ ] Bounded retries, poison DLQ, and error classification tested.
- [ ] Never promise global FIFO or business exactly-once from Raft alone.
- [ ] Circuit breaker/backpressure in place during majority loss/flow control.
- [ ] Monitor leader changes, member health, lag, confirms, and storage alarms.
- [ ] Benchmark p50/p99 confirm latency and inter-node RTT.
- [ ] Avoid tuning internal Raft WAL/segments without benchmarks/support.
- [ ] DR/backups/retention and runbook exist for permanent majority loss.
- [ ] Never purge/reset/delete production queues or volumes on Raft errors.
- [ ] Chaos tests run only on dedicated, owned lab clusters.
- [ ] Tested confirmed vs. unconfirmed and DB COMMIT vs. consumer ACK loss.
- [ ] Verified RabbitMQ/Spring/Java client versions before using new features.

## 23. Summary and References

**Seven key takeaways:**

1. **Each quorum queue has one leader and followers belonging to its own Raft group.** The leader orders operations; followers replicate and vote in elections.
2. **Majority is calculated on queue members, not cluster node count.** Three members need two, five members need three; without majority, the queue cannot commit normally.
3. **Publisher confirm ACK is tied to quorum acceptance** for messages routed into the quorum queue. Unconfirmed messages may or may not have committed; on UNKNOWN, retry and deduplicate.
4. **Failover does not mean zero pause or zero duplicates.** Unacked deliveries can be redelivered; consumers need manual ACK after business COMMIT.
5. **Member placement differs from leader placement.** Adding a node does not auto-grow replicas; RabbitMQ 4.4 supports AZ-aware placement, and leader rebalancing has its own scope.
6. **Khepri metadata Raft differs from queue Raft.** From RabbitMQ 4.3 onward, diagnosing network partitions requires separating the metadata leader from each queue's leader.
7. **Raft does not replace application consistency.** Publisher outbox, confirms/returns, consumer inbox/idempotency, and business version checks are what complete end-to-end reliability.

Official and foundational references:

1. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft, majority, leader/follower, group size, placement, operations, and data safety.
2. [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): elections, minority/majority, redelivery, and Khepri from 4.3.
3. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): quorum confirmations, returns, consumer ACK, and unknown results.
4. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): replication/failover, clients, and recovery.
5. [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): manual cluster formation, node membership, and maintenance.
6. [RabbitMQ — Clustering and Khepri](https://www.rabbitmq.com/docs/metadata-store/clustering): metadata Raft store and `join_cluster` from 4.1.
7. [RabbitMQ — rabbitmq-queues CLI](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `quorum_status`, `add_member`, `delete_member`, `grow`, `shrink`, `rebalance`.
8. [RabbitMQ — rabbitmq-diagnostics CLI](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): `cluster_status`, `check_if_node_is_quorum_critical`.
9. [RabbitMQ 4.4 Release Highlights](https://www.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release): AZ-aware member placement.
10. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): confirms, manual ACK, and connection recovery.
11. [Spring AMQP — Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): queue declarations, bindings, and `QueueBuilder`.
12. [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms and returns.
13. [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): acknowledgements, prefetch, and container behavior.
14. [Raft Consensus](https://raft.github.io/): consensus model, log replication, leader election, and safety.

**Conclusion:** Raft enables a quorum queue to agree on log order, retain confirmed message state, and elect a new leader when a minority of members fail. Yet an event completes its real work only when **the publisher has a reliable publish outcome, the message routes to the right queue, and the consumer commits safely and ACKs after commit**, with idempotency protecting every retry. That is why leader/follower mechanics and Raft must be understood alongside confirms, ACKs, and business design — not just by seeing three running RabbitMQ containers.
