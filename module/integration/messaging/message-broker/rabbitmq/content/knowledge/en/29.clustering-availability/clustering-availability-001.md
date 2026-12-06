# How Cluster Metadata Sharing Differs from Queue Data Replication

## 1. Lesson Objectives

This lesson belongs to the **Clustering and Availability** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module: building asynchronous messaging systems with RabbitMQ; understanding exchanges, queues, bindings, and routing; sending and receiving via Java or Spring AMQP; practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

A common misconception is: **"Having three RabbitMQ nodes in the same cluster means every message automatically has three copies."** This is **false**. A cluster lets nodes share **metadata**, such as vhost, exchange, queue, binding, policy, user, and permission definitions. **Message contents and queue state** are replicated only if the **chosen queue/stream type has its own replication mechanism**.

Imagine an order-processing system:

- Three nodes: `rabbit@node1`, `rabbit@node2`, `rabbit@node3`.
- A `topic` exchange `shop.events`.
- A **classic** queue `orders.fast`.
- A **quorum** queue `orders.critical` with three members.
- A stream `orders.audit` with three replicas to store event history.

If `node2` shuts down unexpectedly, will all queues continue serving? **You cannot answer that knowing only that the cluster still has two nodes.** You need to identify **which queue, which node holds its leader, how many replicas it has, and which replicas remain online**.

### After this lesson, you will be able to

1. Accurately distinguish **metadata replication** from **message/queue state replication**.
2. Explain the meaning of a RabbitMQ **cluster**, **node**, **virtual host**, **queue leader**, **replica/member**, **quorum**, and **availability**.
3. Recognize that **classic queues** do not replicate message contents in RabbitMQ 4.x; **quorum queues** and **streams** have their own replica mechanisms.
4. Describe **Khepri** as the Raft-based metadata store starting in RabbitMQ 4.3 and why cluster majority differs from queue majority.
5. Analyze system behavior when a node stops, a queue leader fails, a node is network-partitioned, member majority is lost, or a client connection is severed.
6. Declare quorum queues via Java Client or Spring AMQP, observe leaders/members, and test failover.
7. Explain why **durable**, **persistent messages**, **publisher confirms**, and **consumer acks** do not replace a **replicated queue**.
8. Design topology, replica placement, client recovery, monitoring, and runbooks suited to HA and data-safety requirements.

> **Scope note:** Examples focus on RabbitMQ 4.3+ (where Khepri is the sole metadata store). Clusters running 4.2 or earlier may still use Mnesia, which has different partition-handling semantics. Do not copy Mnesia-era partition-handling configurations into RabbitMQ 4.3+.

## 2. Overview Diagram: Shared Metadata, Separate Message Storage

```mermaid
flowchart TB
    P["Publisher"] --> A["RabbitMQ node A"]
    C["Consumer"] --> B["RabbitMQ node B"]
    subgraph CL["3-node RabbitMQ cluster"]
        A
        B
        D["RabbitMQ node C"]
        M["Khepri metadata: vhosts, exchanges, bindings, queue definitions"]
        A <-->|"metadata Raft"| M
        B <-->|"metadata Raft"| M
        D <-->|"metadata Raft"| M
        QC["Classic queue: only one node stores message data"]
        QQ["Quorum queue: leader + follower + follower"]
        ST["Stream: leader + data replicas"]
        A --> QC
        A <-->|"replicated queue log"| QQ
        B <-->|"replicated queue log"| QQ
        D <-->|"replicated queue log"| QQ
        A <-->|"stream replication"| ST
        B <-->|"stream replication"| ST
        D <-->|"stream replication"| ST
    end
```

This diagram is a **conceptual model**, not a representation of metadata being stored in a single Khepri process. In practice, every node participates in the cluster's metadata store. Leader/replica placement for each queue/stream is decided independently, and nodes can host different queue types.

### 2.1. Two Things Synchronized for Two Different Reasons

| Object | Why synchronize it? | Who manages it? | How many copies? |
| --- | --- | --- | --- |
| **Cluster metadata** | Every node knows vhosts, exchanges, queues, bindings, users, policies, and routes | Metadata store (Khepri from 4.3) | Distributed/replicated across cluster nodes |
| **Messages in a classic queue** | Maintain ordering/reading/processing on a single queue | Classic queue process and storage on the node hosting the queue | **One copy**, not replicated to other nodes in 4.x |
| **Quorum queue messages and state** | Preserve messages, ordering, and processing state when a replica fails | Queue member group via Raft | Per **queue membership**, typically 3 by default when enough nodes exist |
| **Stream log/data** | Store and replay event history, replication/retention | Stream leader and replicas | Per each stream's **replication factor**/members |
| **Client connection/channel** | Maintain the client communication session | The node the client is connected to | Not replicated like queue data |
| **Unacked deliveries** | Track messages currently being processed by a consumer | Queue and channel/protocol lifecycle | No "in-flight callback copy" on another node |

Therefore, **metadata replication** lets a node know **that queue Q exists**; it does not mean that node holds **Q**'s data or can serve Q when the member holding the data is lost.

### 2.2. Queue Names Exist on Every Node; Queue Contents Do Not Necessarily Exist Everywhere

Suppose classic queue `orders.fast` resides on node B:

```text
             RabbitMQ cluster /shop
          +-----------------------------+
          | Node A    Node B    Node C  |
          | metadata metadata metadata |
          |                             |
          |           Queue             |
          |        orders.fast          |
          |        [M1, M2, M3]         |
          +-----------------------------+

Publisher --> Node A --> internal routing --> Node B queue
Consumer  --> Node C --> internal access  --> Node B queue
```

If node B is lost, A and C can still know from metadata that `orders.fast` exists; **that does not give them copies of M1–M3 to take over serving from B**.

This is the key to explaining the **"cluster is alive but the queue is unavailable"** scenario.

## 3. What Does a RabbitMQ Cluster Actually Provide?

### 3.1. A Cluster Is a Set of Broker Nodes Sharing Metadata

A RabbitMQ node is an Erlang runtime/broker instance with a node name (for example `rabbit@node1`). When joining a cluster, nodes exchange membership information and metadata. From an AMQP 0-9-1 perspective:

- A publisher can connect to node A and publish to an exchange declared in the cluster.
- Node A uses the topology to route the message to a queue whose leader/process lives on node B.
- A consumer can connect to node C and receive messages from the queue on B over inter-node communication.
- Administrators can query definitions/topology via any eligible running node.
- **However**, nodes A and C do not automatically keep copies of messages just because they route traffic to B.

This is a **distributed broker**, not "three independent brokers synchronizing every message with each other."

### 3.2. Cluster Nodes Are Peers; Leaders Are Per Component

There is no single **cluster-wide message leader** serving all queues. Distinguish among:

- **Khepri metadata leader:** the Raft leader serving metadata store consensus.
- **Quorum queue leader:** the leader of **a specific quorum queue**; another queue may have a different leader.
- **Stream leader:** the leader/writer of **a specific stream**; another stream has its own membership/leader.
- **Classic queue leader:** the node storing the sole copy of that queue (no followers).
- **Client entry node:** the node accepting the TCP/AMQP connection; not necessarily the leader of the queue the client uses.

One node may simultaneously serve client connections, act as leader for hundreds of queues, and act as follower for many others. Hence **balancing connections** and **balancing queue leaders** are two separate problems.

### 3.3. Peer Discovery and Networking Do Not Automatically Replicate Messages

To form a cluster, nodes need resolvable hostnames/node names, matching Erlang cookies, inter-node networking, and peer discovery. Common ports include:

| Port | Role |
| --- | --- |
| `5672` / `5671` | AMQP 0-9-1/1.0 client listener, non-TLS/TLS as configured |
| `4369` | Erlang EPMD between nodes |
| `25672` | Erlang distribution, inter-node cluster/CLI communication in default configuration |
| `6000–6500` | Stream replication in typical configuration |
| `5552` / `5551` | RabbitMQ Stream protocol client, non-TLS/TLS as configured |
| `15672` | Management UI/HTTP API if the plugin is enabled |

These are common defaults and can be changed. Opening port `25672` or successfully running `join_cluster` **only satisfies clustering prerequisites**; it does not indicate which queues have replicas.

### 3.4. Node-Local State Must Still Be Managed Separately

| Data | Shared like definitions? |
| --- | --- |
| Users, permissions, vhosts | Yes, in cluster metadata if using the internal backend |
| Exchanges, queues (names/types/arguments), bindings | Yes, in metadata |
| Policies and runtime parameters | Yes, in metadata according to scope |
| `rabbitmq.conf`, TLS certificates, Erlang cookie | **Not via definitions replication**; nodes must be provisioned |
| Plugins enabled on each node | **Not automatically identical via metadata alone**; must be managed in deployment |
| TCP connections and AMQP channels | No; clients reconnect when a node fails |
| Message data in classic queues | Not replicated to peers |
| Quorum/stream message state | Has dedicated replicas if membership is configured |
| Messages in a classic DLQ | Not replicated just because it is a DLQ |
| App database/outbox and consumer business state | Not RabbitMQ cluster data |

## 4. Metadata Replication: Khepri, Mnesia, and Consensus Scope

### 4.1. What Does Metadata Include?

The RabbitMQ metadata store holds data about:

- **Virtual hosts** and namespaces.
- **Users, tags, and permissions** for the internal authentication backend.
- **Exchanges, queue/stream definitions, bindings**, arguments, and queue types.
- **Policies** and operator policies.
- **Runtime parameters** and plugin metadata.
- **Cluster membership** and information needed for nodes to coordinate topology.

The metadata store **does not store message bodies**, classic queue message stores, quorum queue logs, or stream logs as payload copies.

### 4.2. Key Changes Across Versions

| RabbitMQ version | Metadata store | Notes |
| --- | --- | --- |
| 3.x and some 4.0/4.1 clusters | Mnesia commonly used; Khepri was introduced progressively | Mnesia-style partition handling applies to older releases |
| 4.2 | Khepri default for new clusters; upgraded clusters might still run Mnesia | Read the migration guide/feature flags for your release |
| **4.3+** | **Khepri is the only supported metadata store** | Uses Raft consensus; **Mnesia and old partition-handling settings have been removed** |

**Do not** copy `cluster_partition_handling = pause_minority`, `autoheal`, or `pause_if_all_down` from Mnesia runbooks into RabbitMQ 4.3+. Network partition handling follows the Raft model.

### 4.3. Khepri Reaches Consensus on Metadata Using Raft

In a three-node cluster A, B, C:

```mermaid
flowchart LR
    subgraph KM["Khepri metadata group"]
        A["Node A<br>metadata replica"]
        B["Node B<br>metadata replica"]
        C["Node C<br>metadata replica"]
        A <-->|"Raft"| B
        B <-->|"Raft"| C
        A <-->|"Raft"| C
    end
    U["Declare queue / Add binding / Change user"] --> A
```

Khepri requires a **majority of nodes** to commit metadata or cluster membership changes. If A dies, B+C still hold a `2/3` majority: metadata can continue to be updated under Raft rules, after election/recovery if needed. If only A remains, lacking a majority: **new metadata changes cannot be safely committed**.

Client operation availability during metadata quorum loss also depends on access paths and cache/authentication/topology state; **do not assume** all existing publish flows will continue working normally once metadata quorum is lost.

### 4.4. Metadata Majority Is Not Message Majority

These are two **independent Raft components**:

```text
5-node cluster: A B C D E

Khepri metadata group:
  A B C D E   -> requires at least 3/5 active nodes.

Quorum queue orders.critical:
  members = A B C   -> requires at least 2/3 queue members.

Suppose A and B fail:
  Metadata group: C D E = 3/5  => still has metadata majority.
  Queue group:    C     = 1/3  => loses queue majority.
=> Cluster metadata has quorum, while queue orders.critical lacks quorum.
```

Similarly, a queue's members might hold a majority on one side of a network partition while the cluster-wide metadata store lacks a majority of nodes; in that case, the system as a whole should not be declared fully available.

### 4.5. Metadata Replication Does Not Replace Payload Replication

A `queue.declare` places name/type/arguments into metadata. It **does not send existing messages** from the queue on node B to nodes A/C. For a classic queue, metadata replicas may still know the queue exists, but a leader cannot operate on a new node that lacks the queue's message store.

**Definitions Export/Import** also saves only metadata/schema. Do not use `definitions.json` to restore millions of old messages, stream segments, or in-flight consumer ack state.

## 5. Classic Queue: Only One Data Copy in RabbitMQ 4.x

### 5.1. "Durable" Is Not "Replicated"

A classic queue is declared as:

```java
channel.queueDeclare(
    "orders.fast",
    true,   // durable
    false,  // exclusive
    false,  // autoDelete
    null
);
```

`durable=true` means **the queue definition survives a node restart** per broker semantics. If a publisher sends a message with `deliveryMode=2` (persistent), the broker can recover the message from disk **on the node storing that data** after a normal node restart with its disk intact.

However:

**A durable classic queue is not replicated to other nodes just because it lives in a cluster.**

| Aspect | Durable classic queue, persistent message |
| --- | --- |
| Hosting node restarts with intact disk | Capable of recovering contents per durability semantics |
| Other nodes know the queue exists | Yes, from metadata |
| Other nodes hold a message copy | **No** in RabbitMQ 4.x |
| Leader/hosting node fails temporarily and returns | Queue may be temporarily unavailable until the node recovers |
| Hosting node and its disk are permanently lost | Messages remaining in that queue are at risk of loss; cluster peers have no replica to rescue them |
| Load balancer pointing to surviving nodes | **Does not solve missing data of a classic queue** |
| Classic queue mirroring | Removed as of RabbitMQ 4.0; do not use `ha-mode`/`ha-sync-mode` for HA |

Note that transient messages, expiry, queue policies, and consumer acks can affect what data remains after a restart. `durable` is not a guarantee that every unconfirmed publish is durable.

### 5.2. Classic Queue Node Failure Illustration

```mermaid
sequenceDiagram
    participant P as Publisher (node A)
    participant A as Node A
    participant B as Node B (classic queue)
    participant C as Node C
    P->>A: Publish orders.fast
    A->>B: Route message to queue leader
    B-->>A: Queue operation result
    Note over B: Disk/message store resides on B
    Note over B: Node B shuts down abruptly
    P->>A: Continue publish/consume on orders.fast
    A--xB: Cannot reach classic queue leader
    Note over A,C: A and C have metadata, not B's queue data
```

Recovery depends on whether node B and its data directory can be recovered. Do not assume "A promotes itself to leader and continues serving like a quorum queue."

### 5.3. When Is a Classic Queue Appropriate?

Classic queues can be appropriate for:

- Ephemeral, regenerable work, or backlogs whose loss is acceptable under the SLA.
- Queues needing classic-specific features, such as certain priority cases or exclusive/auto-delete behavior.
- Workloads optimizing latency and resource footprint with well-understood failure-domain trade-offs.

If **message loss is critical** (orders, payments, vital workflows), consider **quorum queues** or streams instead.

## 6. Quorum Queue: Per-Queue Data and State Replication

### 6.1. Fundamental Difference

A quorum queue is a durable, replicated queue built on **Raft**. Each queue has a **member group**: one leader and followers, placed on **different nodes**. The leader handles state changes (publish, delivery, ack, etc.) and coordinates replication. When the leader fails, the remaining members can elect a new leader **if a majority of members remain**.

```text
3-node RabbitMQ cluster

            Quorum queue: orders.critical
             ┌───────────────────────┐
Node A        │ LEADER                │   data log [M1,M2,M3]
             ├───────────────────────┤
Node B        │ FOLLOWER              │   replicated log [M1,M2,M3]
             ├───────────────────────┤
Node C        │ FOLLOWER              │   replicated log [M1,M2,M3]
             └───────────────────────┘

Node A fails -> B+C have 2/3 -> leader election -> queue can continue.
Nodes A and B fail -> C has 1/3 -> cannot commit new state.
```

All three copies are not necessarily at the exact same progress at **every instant**: a follower may be catching up. Raft uses majority and commit index to guarantee committed changes follow queue semantics.

### 6.2. Quorum Formula

For `N` members of a queue:

\[
\mathrm{majority}(N) = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

| Queue members | Majority required | Max member failures tolerated while keeping majority |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

**This table is for a single quorum group, not total cluster node count.** In a five-node cluster, a quorum queue with only three members still needs `2/3` for that queue, not `3/5` of the entire cluster for payload replication.

Typically **3 or 5 queue members** are chosen, because an even-sized group adds no fault tolerance over the preceding odd number.

### 6.3. How Many Members by Default?

When declaring a quorum queue in a sufficiently large cluster, RabbitMQ typically defaults to a **maximum group size of three members**. For example:

- 3-node cluster → a new quorum queue typically gets 3 members, one per node.
- 5-node cluster → a new quorum queue typically gets only 3 members; **the other 2 nodes do not hold data replicas for that queue**.
- 1-node cluster → a single-member quorum queue can be created, but **has no HA**.
- Group size can be configured at declaration time via `x-quorum-initial-group-size`; topology and active node count constrain actual placement.

**Adding a RabbitMQ node does not automatically add replicas to existing quorum queues.** Replica membership must be managed via broker/version mechanisms, such as `rabbitmq-queues add_member` or reconciliation if configured.

### 6.4. Publisher Confirms and Consensus

With quorum queues, publisher confirms are issued once a message has been replicated and committed to **quorum members** per the queue's guarantees. This is why critical producers should enable **publisher confirms**; calling `basicPublish` without an exception is not proof of safety.

**Semantic chain to distinguish:**

```text
Publisher sends basic.publish
     |
Exchange routes to quorum queue
     |
Queue leader appends and replicates
     |
Raft majority reaches consensus/commit
     |
Broker sends publisher confirm
     |
Consumer receives delivery
     |
DB transaction commits
     |
Consumer basicAck / Spring AUTO ack
```

- **Publisher confirm:** broker-side acknowledgement; with quorum queues it reflects majority commit. Does not prove the consumer processed the business logic.
- **Consumer ack:** confirms the delivery was handled; does not replace publisher confirm.
- **Manual ack / AUTO ack after success:** allows unacked deliveries to be redelivered if the connection drops.
- **Idempotency:** protects the database/side effects when a consumer commits and the ack is lost.
- **Returns + mandatory:** still needed if an exchange might not route to any queue; confirm `ack=true` alone does not prove a matching queue existed.

### 6.5. When a Quorum Queue Lacks a Majority

If a three-member quorum group drops to one member:

- It cannot elect a leader or commit new state under majority semantics.
- Related publishes/consumes may stall, error, or time out depending on the scenario and client.
- **Do not** force a minority replica to act as leader and accept writes just to chase `100% availability`; that sacrifices consistency.
- Restore enough members, repair the partition, or follow the disaster recovery procedure documented by RabbitMQ.
- When nodes restart, followers can catch up from the new leader.

**Raft provides safety when a majority exists, not miracles when majority is lost.**

## 7. Streams and Super Streams: Also Replicate Data, Different Semantics from Queues

RabbitMQ streams store an **append-only log** with retention and offset-based replay instead of deleting messages after consumer ack like a work queue. A stream has a **leader** and a set of **replicas** across different nodes.

```text
Classic queue:      message consumed/acked → removed from queue.
Quorum queue:       replicated state machine → ack updates queue state.
RabbitMQ stream:    append-only log → readers track offsets, data follows retention.
Super stream:       multiple stream partitions → each partition has its own replica set.
```

### 7.1. What Does Stream Replication Provide?

- A stream has a leader responsible for writes; replicas receive data and catch up.
- Requires a majority of members to maintain consensus/availability per stream mechanics.
- Publisher confirms are sent only after data is replicated to a quorum of stream replicas per RabbitMQ documentation.
- Streams use disk and retention; a message generally remains readable until retention evicts it, rather than disappearing because one consumer read it.
- **Fsync difference:** RabbitMQ documentation notes that streams do not proactively fsync data to storage before confirming in the same way quorum queues do. Therefore **do not claim stream confirms provide identical disk durability guarantees to quorum queue confirms** under all crash/power-loss scenarios.
- A super stream has multiple partitions; **each partition** has its own leader and replica group, rather than the entire super stream sharing a single leader.

### 7.2. Adding Nodes Does Not Automatically Add Stream Replicas

Like quorum queues, stream membership is managed per stream. Supporting tools include:

```bash
# Read-only observation example, does not modify data:
rabbitmq-streams stream_status -p /shop orders.audit

# Membership-changing operations ONLY in approved environments:
# rabbitmq-streams add_replica -p /shop orders.audit rabbit@node4
# rabbitmq-streams delete_replica -p /shop orders.audit rabbit@node1
```

A stream can be declared with `x-queue-type=stream` and `x-initial-cluster-size` to specify the initial replication factor; do not infer a stream's replica count from cluster node count.

### 7.3. Stream Routing Note

For standard AMQP queues, a client connects to **any node** and the broker routes internally to the queue leader. RabbitMQ streams are an exception regarding locality: **the stream client/protocol requires connecting to a node hosting a leader/follower of the stream** (libraries typically perform topology discovery). Do not assume a random load balancer guarantees stream clients can access every stream from any node.

## 8. Comprehensive Comparison: Classic Queue, Quorum Queue, and Stream

| Property | Classic queue (RabbitMQ 4.x) | Quorum queue | Stream |
| --- | --- | --- | --- |
| Metadata shared across cluster | Yes | Yes | Yes |
| Message data replicated | **No** | **Yes**, Raft per queue | **Yes**, stream replicas |
| Leader and followers | 1 leader, no followers | 1 leader + followers | 1 leader/writer + followers |
| New replicas after `join_cluster` | Unchanged | **Does not auto-increase** | **Does not auto-increase** |
| Tolerates queue leader loss with majority | No follower to take over | Yes, leader election | Yes, leader election |
| Re-read the same event multiple times | Gone after ack | Gone after ack | Yes, within retention window |
| Consumer progress | Delivery tags + ack/nack | Delivery tags + ack/nack | Offsets/checkpoints |
| Durability on permanent single-node disk loss | No queue replica to recover | Depends on remaining quorum members/disks | Depends on replicas/retention and commit semantics |
| Best suited for | Temporary work, acceptable backlog loss | Critical work queues needing HA/data safety | Audit/replay, event history, high-throughput logs |
| Change type in place | **No** | **No** | **No** |
| QoS/feature differences | Classic priority, exclusive... | Delivery limit, quorum-specific DLX/retry... | Stream retention/offsets and different protocol |

**Note:** `durable=true` and `deliveryMode=2` are useful, but they do not make a classic queue replicated. `x-queue-type` is an immutable property at declaration time; you cannot switch classic ↔ quorum ↔ stream via policy/import and expect the backlog to migrate automatically.

## 9. Two Independent Quorums: Failure Analysis Tables

### 9.1. Three-Node Cluster, Three-Member Queue

Suppose Khepri metadata and quorum queue `orders.critical` both span A/B/C:

| Scenario | Metadata majority | Queue majority | Outcome |
| --- | --- | --- | --- |
| All A, B, C active | 3/3 | 3/3 | Normal |
| A stops, B and C remain | 2/3 | 2/3 | Can continue after failover/election; clients connected to A must reconnect |
| A and B stop, C remains | 1/3 | 1/3 | Lacks quorum for both metadata and queue |
| Network split A / (B,C) | B+C is majority | B+C is majority | Majority side can continue; minority cannot commit depending on operation |
| Queue only has member A | Khepri still has 2/3 if A is lost | Queue 0/1 | Queue loses availability even though metadata majority remains |

Distinguish **node shutdown** from **losing a client connection to a node**. When a client connected to failed node A drops, its TCP connection on A is not copied to B; Java/Spring must **open a new connection/channel** or use automatic recovery against a surviving broker.

### 9.2. Five-Node Cluster, Three-Member Queue

Suppose A/B/C host the queue, while D/E are cluster peers that do not hold replicas for this queue.

| Remaining active nodes | Khepri majority 3/5 | Queue majority 2/3 | Interpretation |
| --- | --- | --- | --- |
| B,C,D,E | Yes | Yes | A lost; queue still has B,C |
| C,D,E | Yes | **No** | A+B lost; metadata still works, queue lacks quorum |
| A,B,D | Yes | Yes | Queue has A+B, metadata has 3 nodes |
| A,B (C,D,E lost) | No | Yes | Queue membership has majority, but metadata lacks majority; cluster cannot be considered fully available |
| D,E | No | No | Cannot serve the queue from two nodes that hold no replicas |

**Takeaway:** A queue's HA is determined by **that queue's membership**, not by counting green nodes on a dashboard.

### 9.3. Two-Node Clusters Are Unsuitable for Raft Fault Tolerance

Khepri metadata on two nodes requires `2/2`. Losing one node leaves no majority to write metadata. A two-member quorum queue also needs `2/2`; it cannot tolerate losing one member. **Three nodes** is the common minimum to tolerate one node failure via majority.

Do not place three replicas on the same physical machine and conclude it tolerates host loss: replicas must reside on separate nodes and appropriate failure domains.

## 10. From Metadata Topology to the Actual Message Path

### 10.1. Exchanges and Bindings Are Known Cluster-Wide

Suppose vhost `/shop` has topic exchange `shop.events` with two bindings:

```text
Exchange shop.events
  |
  +-- orders.fast      --> classic queue on Node A
  |
  +-- orders.critical  --> quorum queue, members A/B/C
```

With a matching routing key, the exchange can route a message to both queues. Exchange/binding definitions are shared in metadata, but:

- The copy in `orders.fast` resides on **the node hosting the classic queue**, not automatically sent to all other nodes.
- The copy in `orders.critical` is replicated **across the members of that quorum queue**.
- A publisher connected to node C can still publish, as the broker forwards operations to the right places in the cluster.
- If the classic queue loses availability, whether publishing/confirms succeed for events routed to both queues depends on publish semantics, target queues, and error responses: **do not assume that because the quorum queue is healthy, all publishes will succeed as before**.

Observe each target queue and publisher confirm/return results rather than only checking how many nodes are running on the dashboard.

### 10.2. One Publish Can Route to Multiple Queues with Different Safety Levels

With a fanout exchange:

```text
                  fanout exchange notifications
                         |
                 +-------+-------+
                 |               |
         classic queue     quorum queue
         marketing.mail    billing.audit
         (1 copy)          (3 members)
```

The publisher may receive a confirm per broker semantics for the routed queues, yet **each queue's long-term fault tolerance remains different**. Never think a confirm turns a classic queue into a replicated one.

If you need to guarantee every critical event is durably stored in an HA destination, design the **queue type of the receiving queue itself**; do not rely solely on publisher confirms or multiple client endpoints.

### 10.3. Queue Metadata Exists, but the Leader Node Is Unavailable

When a classic queue leader is lost, queue operations can time out or be rejected even though cluster metadata still lists the queue. When a quorum queue loses its leader while retaining a majority, a new leader can be elected and messaging resumes; during election, deliveries/publishes may pause briefly or require client recovery.

Operations should measure not only whether **the queue exists**, but also:

- Is the queue's leader online?
- How many members and in-sync/online replicas does the quorum/stream have?
- Does the queue have a majority?
- Is publisher confirm latency rising?
- Are consumers receiving messages and acking?
- Is message redelivery or outbox backlog growing?

## 11. Java Client: Declaring Classic and Quorum Queues for Their Intended Purpose

### 11.1. Preparation

The Java examples below assume:

- An **isolated test cluster** with three RabbitMQ nodes and vhost `/shop`.
- A user granted permissions to declare queues and bindings in `/shop`.
- AMQP listeners enabled on example hosts `rabbit1`, `rabbit2`, `rabbit3`.
- Java 17+ and a compatible `com.rabbitmq:amqp-client` library.
- No existing queue with the same name and a different queue type, as `x-queue-type` is immutable.

**Do not run queue creation/deletion commands in production just to experiment.**

### 11.2. Creating Classic and Quorum Queues with Java Client

```java
package example.cluster;

import com.rabbitmq.client.Address;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.List;
import java.util.Map;

public class QueueTypeDemo {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setVirtualHost("/shop");
        factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        // Demo without TLS. Production should enable TLS, hostname verification,
        // and secure network settings for each endpoint.
        List<Address> nodes = List.of(
            new Address("rabbit1", 5672),
            new Address("rabbit2", 5672),
            new Address("rabbit3", 5672)
        );

        try (Connection connection =
                 factory.newConnection(nodes, "cluster-queue-type-demo");
             Channel channel = connection.createChannel()) {

            // Both queues are durable, but their data replication levels differ.
            channel.queueDeclare(
                "lab.orders.classic", true, false, false, null
            );

            channel.queueDeclare(
                "lab.orders.quorum", true, false, false,
                Map.of(
                    "x-queue-type", "quorum",
                    "x-quorum-initial-group-size", 3
                )
            );

            // Exchange/binding metadata is shared across the cluster.
            channel.exchangeDeclare("lab.orders.exchange", "direct", true);

            channel.queueBind(
                "lab.orders.classic", "lab.orders.exchange", "classic"
            );

            channel.queueBind(
                "lab.orders.quorum", "lab.orders.exchange", "quorum"
            );

            System.out.println("Topology declared; inspect queue members");
        }
    }
}
```

Notes:

1. Each queue has its own name to avoid conflicts; **never change an existing queue's type by redeclaring it**.
2. `x-quorum-initial-group-size=3` requires enough eligible nodes to form three members as expected; after declaring, you must **inspect quorum status**, not blindly trust the desired configuration.
3. Creating a quorum queue in a three-node cluster does not prove failover has been tested. Perform a controlled replica stop and verify continued operation.
4. `ConnectionFactory.newConnection(List<Address>)` lets the Java Client choose an endpoint when establishing a connection. That **does not make a classic queue replicated**.
5. If the node the client is connected to is lost, the existing TCP connection drops. On reconnect, channels, consumer registrations, and publisher state must still be restored by the driver/library or application code.

### 11.3. Publishing Persistent Messages and Waiting for Confirms

```java
package example.cluster;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;

import java.nio.charset.StandardCharsets;

public class ConfirmedPublishExample {

    public void send(
            Connection connection, String eventId, String json)
            throws Exception {

        try (Channel channel = connection.createChannel()) {
            channel.confirmSelect();

            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .deliveryMode(2) // Persistent message (AMQP 0-9-1)
                    .contentType("application/json")
                    .messageId(eventId)
                    .build();

            channel.basicPublish(
                "lab.orders.exchange",
                "quorum",
                true, // mandatory, use returns to detect unroutable messages
                properties,
                json.getBytes(StandardCharsets.UTF_8)
            );

            // Channel-scoped publisher confirm used in this example.
            channel.waitForConfirmsOrDie(10_000);
            System.out.println("Broker confirmed eventId=" + eventId);
        }
    }
}
```

**Important:** `waitForConfirmsOrDie` checks publisher confirms, but if `mandatory=true` and the exchange has no matching binding, the broker can **return the message and still ack the publish**. Production code must register a `ReturnListener`/correlation tracking and **check returns**, never treating an ack alone as proof the message entered a business queue.

If the connection dies before confirm, the outcome may be **UNKNOWN** (the broker stored it, but the confirm was lost). Use an outbox for safe retries and idempotency on the consumer. Never try to read messages back from `definitions.json` as a recovery mechanism.

### 11.4. Manual Ack After DB Commit

```java
// Snippet inside a consumer callback, using the same channel that received the delivery.
// long tag = envelope.getDeliveryTag();
try {
    orderService.commitIdempotently(eventId, body);
    channel.basicAck(tag, false);
} catch (PermanentValidationException invalid) {
    // Requires a properly configured DLX/DLQ topology to retain failed payloads.
    channel.basicReject(tag, false);
} catch (RuntimeException transientFailure) {
    // Demo: requeue can cause a hot loop; production needs retry/backoff.
    channel.basicNack(tag, false, true);
}
```

`orderService` and `PermanentValidationException` are illustrative business components. This pattern underscores that quorum queue replication protects broker data, while **ack/idempotency** protects the business-processing boundary.

A crash after DB commit but before `basicAck` can produce a **valid redelivery**. Quorum queues alone do not provide exactly-once side effects.

## 12. Spring AMQP: Declaring Quorum Queues and Auto-Declare Limits

### 12.1. Spring Boot and `QueueBuilder.quorum()`

```java
package example.cluster;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ClusterTopology {

    @Bean
    DirectExchange orderExchange() {
        return new DirectExchange("lab.orders.exchange", true, false);
    }

    @Bean
    Queue durableClassicQueue() {
        return QueueBuilder
            .durable("lab.orders.classic")
            .build();
    }

    @Bean
    Queue replicatedQuorumQueue() {
        return QueueBuilder
            .durable("lab.orders.quorum")
            .quorum()
            .withArgument("x-quorum-initial-group-size", 3)
            .build();
    }

    @Bean
    Binding quorumBinding(Queue replicatedQuorumQueue,
                          DirectExchange orderExchange) {
        return BindingBuilder
            .bind(replicatedQuorumQueue)
            .to(orderExchange)
            .with("quorum");
    }
}
```

Bean definitions let RabbitAdmin declare **metadata** on the broker. `.quorum()` sets the queue type to quorum so RabbitMQ creates a **replica group** according to conditions at declaration time. Spring Boot does not replicate messages at the application layer; the broker handles replication.

### 12.2. Runtime Connection Configuration

```yaml
spring:
  rabbitmq:
    addresses: rabbit1:5672,rabbit2:5672,rabbit3:5672
    virtual-host: /shop
    username: lab-worker
    # password: secret injected via SPRING_RABBITMQ_PASSWORD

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

- `addresses` is merely a list of AMQP endpoints; **it does not guarantee HA for every queue**.
- `publisher-confirm-type=correlated` tracks results per `CorrelationData`; `publisher-returns + mandatory` detects unroutable messages.
- Spring AMQP's `AcknowledgeMode.AUTO` means the container acks after the listener succeeds (per configuration), not broker autoAck.
- Production should use TLS, a secret manager, and restricted runtime permissions. If topology is provisioned via IaC, you can disable Boot's auto-AmqpAdmin with `spring.rabbitmq.dynamic=false` and avoid defining a separate RabbitAdmin bean.
- Register listeners against already-ready queues; during leader failover, listeners may experience brief interruptions and must handle redeliveries.

### 12.3. Separating Topology and Runtime Permissions

When applications auto-create queues/bindings, the runtime identity may need `configure`, `write`, and `read` on the involved resources. In strict environments:

1. Provision vhosts/exchanges/classic/quorum/streams and bindings via a separate CI/IaC identity.
2. Verify quorum queues actually have members on the intended nodes.
3. Run the runtime publisher with write permission only on the exchange and the consumer with read permission only on the queue.
4. Test failover and permissions against **each entry node**.
5. Never grant `administrator` just to work around a `RabbitAdmin` wrong-type queue redeclaration error.

### 12.4. Spring Container Recovery Is Not Queue Replication

`@RabbitListener`, `SimpleMessageListenerContainer`, and `DirectMessageListenerContainer` provide consumer recovery when a connection is interrupted. This mechanism is **different** from having queue replicas:

```text
Client recovery:
  - Recreates TCP connection/channel/consumer subscription.
  - Cannot rescue classic queue payloads if the node holding the disk is permanently lost.

Queue replication:
  - Data lives across multiple members; leader election occurs if majority exists.
  - Cannot automatically migrate a client's TCP connection attached to a failed node.
```

End-to-end HA requires **both** appropriate broker data replication **and** client reconnection/recovery, plus confirmations and idempotency.

## 13. Using the CLI to Distinguish Cluster State from Replica State

The commands below are for **labs or read-only inspection in authorized environments**. Healthy cluster metadata alone does not prove every queue is healthy.

### 13.1. Viewing Cluster Nodes

```bash
# Cluster status and running nodes
rabbitmq-diagnostics cluster_status

# Or:
rabbitmqctl cluster_status

# Check before maintenance whether a node is quorum-critical
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

`check_if_node_is_quorum_critical` warns if stopping the node could cause a **quorum queue/stream** to lose majority, per the documentation. This check does not replace monitoring leaders, metadata quorum, and service load.

### 13.2. Inspecting Each Queue per Vhost

```bash
# Name, queue type, durability, Ready/Unacked counts (does not prove replication)
rabbitmqctl list_queues -p /shop \
  name type durable messages_ready messages_unacknowledged

# Leader, followers/members, and replication status of a quorum queue
rabbitmq-queues quorum_status --vhost /shop lab.orders.quorum

# Stream members/replication status
rabbitmq-streams stream_status -p /shop orders.audit
```

**Key distinction:** `list_queues` can show names and types as long as cluster metadata remains, whereas `quorum_status`/`stream_status` inspect replica members and the status of the **specific resource**. Also do not conclude "no messages" from `messages_ready=0`: messages may be `Unacked`.

### 13.3. Adding a Node Does Not Automatically Add Queue Members

In a cluster where a new node `rabbit@node4` has been added:

```bash
# Membership-changing operation, DO NOT run in production without review:
rabbitmq-queues add_member --vhost /shop \
  lab.orders.quorum rabbit@node4

# Re-check queue status after the membership change:
rabbitmq-queues quorum_status --vhost /shop lab.orders.quorum
```

Only add a member when current quorum is healthy and replica placement rules are respected. After adding, the new follower must synchronize data. Going from three members to four **does not increase tolerated node failures** (4 requires 3); prefer group sizes of 3 or 5 as appropriate.

`rabbitmq-queues rebalance quorum` only balances **queue leaders**; **it does not alter member lists**. To move replicas to a new node, use `add_member`/`delete_member`, `grow`/`shrink`, or reconciliation per operational policy.

### 13.4. Metadata Changes Also Require Quorum

On RabbitMQ 4.3+, operations like creating bindings/vhosts or adding nodes involve Khepri; a metadata majority must exist.

```bash
# Lab illustration only; do not run casually on a cluster with data.
# From RabbitMQ 4.1+, join_cluster no longer requires stopping/resetting the node first as in older guides:
rabbitmqctl join_cluster rabbit@node1

# After joining, verify cluster status and individual queue memberships.
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status --vhost /shop lab.orders.quorum
```

**Do not** use `reset`/`force_reset`/`forget_cluster_node` as "quick tests" on a production cluster. They can delete or alter state and membership; Khepri recovery must follow the official runbook for your release.

## 14. Failover Testing: What to Verify Beyond Green Nodes

### 14.1. Preparing a Three-Node Lab

Create a **test cluster completely isolated from production**, with non-sensitive data. Requirements:

- Nodes A/B/C joined into one cluster and all showing Running.
- Separate disks/data directories per node, consistent Erlang cookie, and inter-node networking.
- Vhost `/shop`, exchange `lab.orders.exchange`, classic queue `lab.orders.classic`, and quorum queue `lab.orders.quorum`.
- Quorum queue has **all three members** with healthy leader/followers per `quorum_status`.
- Client configured with endpoint list, publisher confirms/returns, and manual ack or Spring AUTO ack.
- Each message has a unique `eventId` to check processing counts and duplicates.
- No unintended second consumer active during tests measuring Ready/Unacked.

### 14.2. Lab A — Metadata Still Exists on Other Nodes

1. On node A, create the exchange, queues, and bindings using the provisioning user.
2. Connect to node B, run `list_queues` or query the Management API to confirm the same topology is visible.
3. Connect to node C and publish to the exchange; consume from the queues per protocol.
4. Confirm clients do not need to connect directly to the node hosting a queue leader for AMQP 0-9-1 classic/quorum operations.
5. Do not conclude "messages have been replicated" simply because the queue name appears on nodes B and C.

**Pass criterion:** ability to explain why metadata presence differs from message data presence.

### 14.3. Lab B — Classic Queue and Its Hosting Node Stopping

1. Identify the node holding `lab.orders.classic` (the queue leader).
2. Publish a batch of **persistent** messages and wait for broker confirms (if configured in the test policy).
3. Ensure not all messages are consumed/acked yet; record the event IDs.
4. Stop **only the classic queue leader node** per the lab runbook (leave other nodes untouched).
5. Connect to the broker via a surviving node; observe that the queue may still have **metadata but can no longer serve as before**.
6. Restart the classic queue node with its data directory intact; verify messages remain per durability semantics.
7. Explicitly note **never test destroying a production disk**; if the disk is permanently lost, cluster metadata cannot recreate the lost payloads.

**Pass criterion:** still seeing the queue definition does not mean peer nodes own the classic queue's messages.

### 14.4. Lab C — Quorum Queue Failover After Leader Failure

1. Read `rabbitmq-queues quorum_status` and confirm the queue has 3 healthy members.
2. Publish events `E-001..E-100` to the quorum queue, await publisher confirms, and save the confirmed ID list.
3. Choose the node currently acting as **leader** of the quorum queue to stop in the lab, keeping the other two followers online.
4. Observe the election and leader change; during election, publishers/consumers may experience pauses or timeouts.
5. Reconnect if the client's entry node was lost; do not assume TCP sockets migrate automatically.
6. Consume confirmed messages, acking **after** business-side idempotency/DB commit; redeliveries may occur, but no committed event IDs are lost within guarantees.
7. Restart the old node and observe follower catch-up.
8. Reconcile the `eventIds` list, duplicate delivery counts, and DB correctness.

**Pass criterion:** HA is proven by **message safety + continued processing after election**, not merely by a new leader name appearing.

### 14.5. Lab D — Losing Queue Majority

**Run only on a test cluster.**

1. For a 3-member quorum queue, intentionally shut down two queue members per the safe lab scenario.
2. Using a surviving endpoint, attempt appropriate publish/consume/declare operations.
3. Record that the queue cannot commit new state due to lack of majority (timeouts/unavailable depending on operation and client).
4. Check that cluster metadata quorum may also be lost if the cluster itself has only 3 nodes.
5. Restore enough members, wait for leader election/catch-up, and reconcile message IDs.
6. Never force a minority replica to "become leader" to keep accepting writes without official recovery guidance.

**Pass criterion:** understanding quorum as a safety condition, not an unconditional HA switch.

### 14.6. Lab E — Metadata Keeps Majority While the Queue Loses Majority

On a **5-node** cluster, create a **3-member quorum queue on A/B/C** (verify actual placement before testing), with D/E holding no queue replicas.

1. Keep C/D/E online and shut down A/B in the lab.
2. Khepri still has a `3/5` majority.
3. The queue has only C (`1/3`) and therefore **cannot commit queue writes**.
4. Try creating a small metadata object in the lab and verify `orders.critical` remains unavailable.
5. Restore A/B and verify the queue resumes once majority returns.

**Pass criterion:** clearly distinguish **metadata quorum as independent from queue quorum** via a concrete failure.

### 14.7. Lab F — Stream Replication and Offsets

1. Create stream `orders.audit` with an appropriate replication factor in the test cluster.
2. Publish event IDs and record offsets/confirms.
3. Inspect `rabbitmq-streams stream_status`.
4. Stop the stream leader while a majority of members remain.
5. Verify election, publisher recovery, and reader reconnect/topology discovery.
6. Read again from the saved offset and verify ordering within the stream/partition.
7. Record how stream retention/offset semantics **differ** from classic/quorum queue consumer acks.

**Pass criterion:** recognize that stream replication does not mean "work-queue ack," and stream client routing differs from regular AMQP queues.

## 15. Failure-Domain Test Matrix

| Test | Change / failure | Khepri metadata | Classic queue | Quorum queue | Stream |
| --- | --- | --- | --- | --- | --- |
| F01 | A single client TCP connection drops | Not directly affected | Data stays on queue node if healthy | Data stays in replica group | Stream data stays in replica group |
| F02 | Node acting only as client entrypoint fails | Cluster may retain majority | Queues on other nodes may remain up | Queues continue if majority holds | Stream continues if replica majority holds |
| F03 | Node holding classic queue leader fails | Cluster metadata may remain | **Queue unavailable** until node recovers | Other queues may continue | Other streams depend on membership |
| F04 | A quorum queue leader fails in a 3-member group | May retain majority | Unrelated | **Election with 2/3** | Unrelated for separate streams |
| F05 | Loss of 2/3 quorum members | Depends on cluster size | Unrelated | **No majority** | Unrelated |
| F06 | 5-node cluster has 3 up, queue down to 1/3 | Metadata majority may hold | Depends on classic data node | **Queue unavailable** | Depends on stream group |
| F07 | Adding a fourth node | Metadata membership may update | Does not add classic copy | **Does not auto-add member** | **Does not auto-add replica** |
| F08 | Rolling restart node by node | Raft metadata needs majority | Queue leader has downtime during restart | Can recover/elect | Can recover/elect |
| F09 | Consumer commits DB then disconnects before ack | Metadata cannot resolve | May redeliver | May redeliver | Stream reader can replay from offset |
| F10 | Publisher loses connection before confirm | Metadata does not determine publish success | Outcome UNKNOWN | Outcome UNKNOWN | Outcome UNKNOWN |
| F11 | Export then import definitions into a new cluster | Schema/topology recreated | **Does not restore messages** | **Does not restore queue log** | **Does not restore stream segments** |
| F12 | Network partition splits 1/2 in a 3-node cluster | Majority side has quorum | Classic queue depends on data-holding node | Majority replica side can continue | Majority replica side can continue |
| F13 | Classic queue node disk permanently lost | Metadata has no message bodies | **No queue replica to save data** | Depends on remaining members/quorum | Depends on remaining replicas |
| F14 | Cluster reports healthy, a queue has only 1 member | Metadata healthy | Single-copy classic is normal | **No real HA** when quorum member=1 | Single replica has no HA |
| F15 | Rebalancing leaders across nodes | Metadata updates state | Does not add copies | Only leader placement changes | Leader placement per stream tools |

**Never assume identical "pass/fail" behavior across all operations.** Publish, consume, declare, authentication, and status APIs can behave differently during partitions or recovery.

## 16. Operations: HA Requires Failure-Domain Placement

### 16.1. Three Nodes on One Host Do Not Tolerate Host Failure

Suppose A/B/C all run on one physical host sharing the same disk or power supply. RabbitMQ sees three nodes and the quorum queue sees three members, yet **a single host failure** can take down all three simultaneously.

For real fault tolerance:

- Place replicas on hosts/VMs in different failure domains.
- Spread across Availability Zones when network latency/stability permits and platform policy supports it.
- Do not place all replica data directories on a single shared storage failure point.
- Avoid overly slow inter-node network links that cause frequent Raft election/consensus timeouts.
- Measure fsync/storage/network latency to estimate publisher confirm p95/p99.
- Plan for AZ failure, node replacement, and anti-affinity when using Kubernetes.

### 16.2. Replica Placement Is Not Always Automatically AZ-Aware

In many RabbitMQ versions, default replica node selection **is unaware** of infrastructure topology. RabbitMQ 4.4 introduces **AZ-aware member placement** for quorum queues based on node tags and appropriate configuration. Unless a supported feature is configured, **do not assume** the broker automatically places each member in a separate AZ.

This lesson does not replace version-specific guidance on `member-placement-tag`; verify actual layout with `quorum_status`, node tags, and Kubernetes scheduler/affinity.

### 16.3. Leader Balancing Differs from Replica Balancing

| Operation | What does it change? | Do not mistake it for |
| --- | --- | --- |
| `rabbitmq-queues rebalance quorum` | Balances leader locations among existing members | Automatically adding members or backing up messages to new nodes |
| `rabbitmq-queues add_member` | Adds a replica to a specific queue | Merely renaming a leader |
| `rabbitmq-queues delete_member` | Removes a selected replica under quorum conditions | Immediately removing the node from the cluster |
| `rabbitmq-queues grow/shrink` | Manages members across a set of queues | Adding new nodes to the cluster |
| `rabbitmqctl join_cluster` | Joins a node into cluster metadata | Copying all queue data to the new node |
| `rabbitmq-streams add_replica` | Adds a member for a stream | Adding all streams/superstreams on the cluster |
| `rabbitmqctl forget_cluster_node` | Removes a node from cluster metadata/membership per procedure | A harmless "quick fix" command |

All membership changes require planning to preserve quorum during transition, taking appropriate backups, and monitoring in-sync status.

## 17. Observing the Cluster and Queue Data Replication

### 17.1. Key Metrics

| Metric / source | Purpose | Abnormal signal |
| --- | --- | --- |
| Cluster running/known nodes | Track peer membership | Expected node missing from running nodes |
| Khepri metadata quorum/leader health | Protect metadata updates | Update/declare timeouts, missing majority |
| Quorum queue online member count | Check truly online members | Online < majority |
| Queue/stream leader state | Know whether leader is available | Prolonged leader election, queue unavailable |
| In-sync replica lag / catch-up status | Protect message availability | Follower failing to catch up, lagging replica |
| Publisher confirm latency, nack, timeout | End-to-end publish quality | Confirm time spikes, UNKNOWN outcomes |
| Consumer unacked/redelivery rate | Measure crash/lost-ack impact | Redelivery spike after failover |
| Ready/Unacked/DLQ depth | Backlog and error handling | Queue piling up even when cluster nodes are healthy |
| Disk space/memory alarms | Broker resource safety | Publishers hit backpressure/blocked |
| Connection/channel reconnects | Client resilience | Continuous reconnects, wrong endpoint |
| Placement per node/AZ | Avoid single failure domain | All three members in one AZ |

Never use **"cluster nodes up = 3" alone** as an availability SLO. You need to know **which queues have a leader and majority**, because queues are what serve business workloads.

### 17.2. Illustrative Log

```text
cluster.member.down node=rabbit@node1
queue.leader.changed queue=orders.critical old=node1 new=node2
queue.replica.state queue=orders.critical members=3 online=2
publisher.confirm eventId=E-150 ack=true elapsedMs=42
consumer.redelivered eventId=E-140 redelivered=true
consumer.idempotency_skipped eventId=E-140
cluster.member.up node=rabbit@node1
queue.replica.caught_up queue=orders.critical node=node1
```

This is an **illustrative application/operational log**, not literal RabbitMQ output. Do not log passwords, Erlang cookies, sensitive message bodies, or PII.

### 17.3. Health Checks Must Be Multi-Layered

- **Liveness**: is the broker process running?
- **Readiness**: is the node eligible to serve the **type of client traffic** routed to it?
- **Cluster membership**: are expected peers online?
- **Queue/stream health**: do leaders/members have a majority?
- **Application end-to-end**: are publishes confirmed, consumes acked, and business transactions committed?

A node can pass liveness while a quorum queue still lacks a majority. A queue can have a majority while an application producer pointing to a dead hostname still fails to serve users.

## 18. Stopping Nodes, Rolling Upgrades, and Disaster Recovery

### 18.1. Before Maintaining a Node

1. Identify the RabbitMQ version, Khepri/Mnesia metadata backend, and quorum/stream memberships.
2. Run `rabbitmq-diagnostics cluster_status` and `check_if_node_is_quorum_critical`.
3. Verify all quorum queues/streams have enough replicas for majority and are not lagging badly in catch-up.
4. Account for **classic queues** whose leader is on the node to be stopped: those queues will suffer downtime even if enough cluster peers remain.
5. Ensure applications have multiple endpoints/recovery and are not pinned exclusively to the node under maintenance.
6. Enable/verify publisher confirms, mandatory returns, acks, idempotency, and outbox.
7. Budget downtime windows and assess impact on in-flight consumers.
8. Ensure a rollback/data-safety plan is ready; never reset nodes during normal maintenance.

### 18.2. After a Node Restarts

- Verify the node rejoins the metadata cluster properly instead of accidentally forming an isolated cluster.
- Observe that queues/streams retain leaders and majorities.
- Wait for followers to catch up before maintaining the next node.
- Reconcile UNKNOWN publisher events and the outbox.
- Watch consumer redeliveries/duplicate effects.
- Monitor queue readiness, DLQs, disk alarms, and memory alarms.
- Declare recovery complete only after business publish/consume tests pass.

### 18.3. Do Not Abuse Reset/Force Boot to Fix Missing Quorum

RabbitMQ 4.3+ uses Khepri, which has its own recovery procedures. Operations like `force_boot`/`force_reset` from legacy Mnesia docs **do not apply** or are not supported as before. Never compensate for lost majority by forcing a minority to accept writes without understanding data-safety risks.

If a cluster loses multiple nodes and cannot form a majority:

- Follow the official **Khepri metadata recovery runbook** for your release.
- Preserve data directories and system evidence.
- Identify which nodes still hold the actual message logs/quorum members.
- Do not recreate a queue with the same name and treat that as backlog recovery.
- Prefer recovering the original nodes and data-holding members when safe and feasible.
- If rebuilding is unavoidable, use outbox/DR/backups appropriately and reconcile message IDs.

### 18.4. Cluster Replication Is Still Not a Backup

Replication protects against certain **node or disk failures** while a majority remains active. It does not save you from:

- Accidental queue deletion or cluster-wide purge.
- TTL/retention policies expiring messages as designed.
- Validly published incorrect business events.
- An admin account deleting resources.
- Simultaneous destruction of the entire cluster/AZ.
- Producers publishing to the wrong exchange/routing key or consumers acking too early.
- Loss of the application database/outbox outside RabbitMQ.

Disaster recovery requires managing definitions, node data/stream logs via supported backup capabilities, snapshots/DR plans, outbox/inbox patterns, data consistency checks, and full-pipeline restore drills. **Never** treat definitions export as a backup of message payloads.

## 19. Misconceptions to Drop

| False statement | Reality |
| --- | --- |
| "We have 3 RabbitMQ nodes, so every queue has 3 copies" | Metadata is replicated; only quorum/stream have dedicated data replicas |
| "The cluster still has 2/3 nodes, so all queues are healthy" | A classic leader may be on the dead node; quorum queues have their own membership |
| "A durable queue means high availability" | Durable protects restarts on the node's own storage; it creates no extra replicas |
| "Persistent messages are never lost even if disk/node is destroyed" | A single-copy classic queue has no replica; durability does not survive disk loss |
| "Publisher confirm means the consumer processed it" | Confirms come from the broker; consumer ack/DB commit is a separate stage |
| "Quorum queues cannot deliver duplicate messages" | Lost acks or retries can cause redelivery; idempotent consumers are still required |
| "Since Khepri replicates metadata, quorum queues don't need Raft" | Metadata Raft and quorum queue Raft are two separate consensus groups |
| "Queue type can be changed via policy at any time" | Type is set at declaration time and cannot be changed in place via policy |
| "Adding a new node copies all queue data onto it" | Replica membership must be managed separately |
| "Rebalance quorum automatically creates followers on new nodes" | Rebalance only moves the leader role among existing members |
| "When a leader fails, client TCP connections migrate automatically" | Clients must reconnect/recover; the broker only handles queue leader election |
| "Stream readers use consumer ack like quorum queues" | Streams use offsets/retention and do not delete immediately upon read |
| "Stream confirms have identical fsync guarantees to quorum" | Disk durability/flush semantics differ |
| "A 2-node cluster can tolerate 1 node failure with Raft" | Majority of 2 is 2; it cannot tolerate a single member failure |
| "Three replicas on one VM equals HA" | One host failure can wipe out all three replicas |
| "Mnesia pause_minority works on RabbitMQ 4.3+" | Mnesia and legacy partition-handling strategies were removed |
| "Quorum queues replace backups" | Replication cannot recover from logical mistakes or total cluster loss |
| "Monitoring shows the queue name, so message data is on that node" | Metadata visibility differs from payload location/replication |

## 20. Architecture Evaluation Exercises

### 20.1. Case Study — Financial Orders

An application receives payment events and needs:

- No loss of broker-confirmed events when a single node fails.
- Consumers may receive redeliveries, but DB side effects must never duplicate.
- Ability to maintain nodes one by one without halting all payment message processing.
- A DLQ and visibility into failed events.

**Proposed design to analyze:** Cluster of at least three nodes in independent failure domains, quorum-type payment work queue with sufficient members, publisher confirms/returns, manual/Spring AUTO acknowledgements after DB commit, transactional outbox, inbox/idempotency, and properly configured DLX/DLQ.

Learner tasks:

1. Explain why using a durable classic queue in a three-node cluster **fails** the single-node-loss requirement.
2. Demonstrate that the quorum queue has `2/3` availability before/after stopping one node.
3. Try killing a consumer after DB commit before ack and confirm the payment is not applied twice.
4. Verify the DLQ also has a queue type/replication policy matching the criticality of failed data.
5. Present the consequences if 2/3 quorum members happen to sit in one AZ that fails.

### 20.2. Case Study — Audit Streaming

An application needs to retain audit events for multiple consumers to replay days later at high throughput. Compare:

- A classic queue: no replication in 4.x, events deleted upon ack.
- A quorum queue: replicated, but behaves as a work queue, not an append-only log for arbitrary multi-group replay.
- A stream/super stream: retention, offset-based replay, per-stream/partition replica sets; consider latency, fsync semantics, and storage/retention plans.

Task: build a table of requirements covering replay window, number of consumer groups, replication factor, disk budget, AZ placement, and backup/DR, then select the appropriate queue type.

### 20.3. Calculation Quiz

1. A quorum queue has 3 members: A/B/C. A dies. How many members are needed for the queue to continue? **2/3; B and C suffice**.
2. A cluster has 5 nodes A/B/C/D/E; a queue has members A/B/C. A+B die. Does Khepri still have a majority? **Yes, 3/5 (C,D,E)**. Does the queue still have a majority? **No, only 1/3 remains**.
3. A quorum queue has 5 members; what is the minimum needed to commit? **3**.
4. A two-node cluster uses Khepri; one node stops. Can metadata still be updated safely by majority? **No, only 1/2 remains**.
5. Does adding node D to a 3-node cluster automatically create queue replicas on D? **No**.
6. How many data copies does `durable=true` on a classic queue create? **One queue data copy on the leader node** in 4.x.
7. Two stream partitions, each with three replicas. How many independent stream leaders exist? **Each partition has its own leader**, totaling two distinct per-partition leaders (not necessarily on two different nodes).

## 21. Self-Check Questions

1. **What is the core difference between metadata replication and queue data replication?** Metadata describes topology/auth; data replication replicates queue/stream messages and state.
2. **In RabbitMQ 4.3+, which metadata store is supported?** Khepri.
3. **Does the Khepri metadata store contain message bodies?** No.
4. **How many data replicas does a classic queue have in RabbitMQ 4.x?** One; classic queue mirroring was removed.
5. **Does a `durable=true` queue guarantee survival against node loss?** No; durable and replicated are two different axes.
6. **How many member failures can a 3-member quorum queue tolerate?** One member.
7. **Do all quorum queues share the same leader?** No, each queue has its own leader and membership.
8. **Does a node joining a cluster automatically hold copies of all quorum queues/streams?** No.
9. **Khepri on 5 nodes keeps majority, but a 3-member queue loses 2; can the queue still serve?** No, the queue lacks a majority.
10. **What do publisher confirms provide for a quorum queue?** They tell the publisher the broker committed the message per quorum replication semantics.
11. **Does a consumer ack make the DB transaction and queue ack atomic?** No.
12. **Why might a consumer see duplicates after failover?** Acks or confirms can be lost; redelivery/retry is valid behavior.
13. **How do streams differ from quorum work queues in consumer progress?** Stream readers use offsets/retention instead of removing messages upon delivery ack.
14. **Should `pause_minority` be used on RabbitMQ 4.3+?** No, that belongs to legacy Mnesia/partition handling.
15. **Does `rabbitmq-queues rebalance quorum` move replicas to a new node?** No, it only rebalances leaders.
16. **Are three nodes on the same host enough to tolerate host failure?** No.
17. **What should be monitored besides `cluster_status`?** Queue/stream leaders, members, majorities, replica lag, confirms, redeliveries, and backlog.
18. **Why does a client connected to dead node A fail even though the quorum queue still serves via B/C?** TCP connections are not replicated; the client must reconnect.
19. **Does a definitions export contain quorum logs or stream segments?** No.
20. **When a classic queue leader node is permanently lost along with its disk, do peers have a copy of the messages?** No.
21. **Can a quorum queue with membership 2 tolerate a single node failure?** No, majority of 2 is 2.
22. **When using quorum queues/streams, are outbox and idempotency still needed?** Yes, broker replication does not cover DB commits or consumer side effects.

## 22. Pre-Production Cluster Checklist

- [ ] Know the broker release; RabbitMQ 4.3+ uses Khepri, never legacy Mnesia partition-handling configs.
- [ ] Distinguish metadata topology from actual message data for every queue type.
- [ ] Inventory all classic, quorum, and stream queues, vhosts, owners, and SLAs.
- [ ] Critical queues needing HA are declared with the proper type/quorum membership rather than merely `durable`.
- [ ] Replica groups have 3 or 5 members per fault-tolerance requirements; verify actual members.
- [ ] Replicas are spread across appropriate hosts/AZs/failure domains, never sharing the same disk/host.
- [ ] Do not assume adding a node automatically adds replicas; maintain a member reconciliation runbook.
- [ ] Leader placement/balancing is monitored separately from replica placement.
- [ ] Cluster inter-node DNS, Erlang cookie, TLS, network ports, and storage operate reliably.
- [ ] Alerts exist for Khepri quorum loss, quorum queue/stream majority loss, and disk alarms.
- [ ] Java/Spring clients have multiple endpoints, retry/reconnect, timeouts, and recovery observability.
- [ ] Publisher confirms and mandatory returns distinguish publish vs. route; outbox handles UNKNOWN outcomes.
- [ ] Consumers ack after transactions; idempotency handles redeliveries.
- [ ] Quorum/stream membership and status are checked prior to rolling node maintenance.
- [ ] DLQs for critical data also use an appropriate queue type/replication policy.
- [ ] Tested single-node loss, leader loss, majority loss, restarts, and follower catch-up.
- [ ] Do not run arbitrary force/reset/forget-node commands to fix partitions.
- [ ] Maintain a backup/DR plan independent of replication and definitions export.
- [ ] Produce an end-to-end report: message IDs, confirmations, consumer acks, DB state, and duplicate counts.

## 23. Summary

**A RabbitMQ cluster does not mean every message is replicated to all nodes.** A cluster shares **metadata** (vhosts, exchanges, queue definitions, bindings, users, and policies) via a metadata store; in RabbitMQ 4.3+ this is **Raft-based Khepri**.

**Queue data is a separate story:**

- **Classic queue (4.x):** one data copy on the node hosting the queue; `durable` only supports recovery from that node's own storage and creates no replicas.
- **Quorum queue:** leader and followers maintain replicated queue state via Raft, requiring a majority of **that queue's members**.
- **Stream/super stream:** a data log with its own replicas/retention/offsets; each stream or partition has its own membership/leader and different confirmation semantics from the work-queue model.

To achieve availability and reliability, you must account for **two independent quorums** (metadata vs. queue), understand **entry node vs. queue leader**, verify **actual replica placement**, use **publisher confirms, consumer acknowledgements, outbox, and idempotency**, and test failover. Never treat green node counts or a definitions file as proof of message replication.

## References

- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): cluster scope, leader placement, clients, and the difference between metadata and data.
- [RabbitMQ — Metadata Store](https://www.rabbitmq.com/docs/metadata-store): what Khepri stores and does not store, metadata Raft.
- [RabbitMQ — Clustering and Khepri](https://www.rabbitmq.com/docs/metadata-store/clustering): metadata members, majority, restarts, and cluster formation.
- [RabbitMQ — Khepri Everyday Operations](https://www.rabbitmq.com/docs/metadata-store/everyday-operations): quorum requirements for metadata edits and runtime limits.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): Khepri 4.3+, majority, and partition-detection tools.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): non-replicated classic queues, durability/storage.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft replication, publisher confirms, members, leader failover.
- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): stream leaders, replicas, data retention, stream client routing.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue types, leader routing, durability, and visibility.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): cluster queue content replication, confirms, acknowledgements, and recovery.
- [RabbitMQ — rabbitmq-queues CLI](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `quorum_status`, `add_member`, `rebalance`, members.
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): definitions vs. message data and recovery principles.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `QueueBuilder.quorum()`, container recovery, publisher confirms, and RabbitAdmin.
- [Spring Boot — RabbitMQ Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): RabbitMQ addresses, credentials, confirms/returns, listener config.
