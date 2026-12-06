# Distinguishing Multiple Nodes in One Cluster from Multiple Independent Clusters

As messaging systems grow, operations teams commonly weigh two options: **building one RabbitMQ cluster with multiple nodes** or **deploying multiple independent RabbitMQ clusters**. Both involve multiple servers, load balancers, and fault tolerance, yet **they are not equivalent**. Inside one cluster, nodes form **a single logical broker**, sharing metadata and cooperating to serve the same queues; by contrast, two independent clusters keep separate namespaces, metadata, queue state, and lifecycles. Exchanges or queues happening to share identical names **do not** share data.

Consider an Order service in Hanoi and an Analytics service in Singapore: putting all RabbitMQ nodes into **one cluster stretched across a WAN** invites latency and disconnects that stall metadata consensus or quorum queues. Deploying **two separate clusters** lets each region keep operating locally, while requiring **Federation, Shovel, or an application-level relay** to move data between regions; those links are typically asynchronous and never form atomic cross-cluster transactions.

This lesson belongs to the **Clustering and Availability** chapter of the RabbitMQ module, connecting exchanges/queues/bindings/routing, Java Client and Spring AMQP, publisher confirms, consumer acknowledgements, retries/DLQs, quorum queues, load limiting, security, and operations. The goal is not merely memorizing two definitions, but **choosing the right failure boundaries, client routing, and data guarantees** for each architecture.

> **Core rule:** Multiple nodes **within one cluster** scale connections and enable queue replication, yet **do not automatically replicate every message**. Multiple **independent clusters** isolate failure domains and span WANs cleanly, yet **do not automatically copy queues or fail over regions**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences among **RabbitMQ node**, **RabbitMQ cluster**, **queue replica**, and **independent cluster**.
2. Identify which data is shared inside a cluster vs. which data exists/replicates solely per **queue type**.
3. Distinguish **intra-cluster HA** from **disaster recovery/multi-region**, and avoid confusing load balancing with data replication.
4. Explain quorum queue leaders/followers, majority, node failures, redelivery, and effects on publisher confirms.
5. Understand why RabbitMQ 4.3+ uses Khepri/Raft for cluster metadata and **no longer includes** Mnesia partition strategies like `pause_minority`/`autoheal`.
6. Configure Java/Spring AMQP clients to connect across multiple nodes of **the same cluster** without assuming they sync with another cluster.
7. Compare Exchange/Queue Federation, Shovel, and application relays when bridging two independent clusters.
8. Design active-passive or active-active multi-region architectures with routing, idempotency, RPO/RTO, failover, and fault drills.
9. Use RabbitMQ CLI tools to verify whether two nodes share one cluster or belong to separate clusters.

## 2. Terminology: Node, Cluster, Queue, and Replica

| Concept | Meaning | Example |
|---|---|---|
| **Node** | A single RabbitMQ process running on a host/VM/pod with an Erlang node identity | `rabbit@mq-a` |
| **Cluster** | A group of nodes sharing cluster membership and metadata of **one logical broker** | `rabbit@mq-a`, `rabbit@mq-b`, `rabbit@mq-c` |
| **Virtual host** | Logical namespace for exchanges, queues, bindings, and users/permissions in a cluster | Vhost `/orders` |
| **Queue** | Logical resource receiving messages from exchanges via bindings | `orders.created.q` |
| **Queue leader** | Replica coordinating operations for a quorum queue/stream | Leader of `orders.created.q` on `mq-b` |
| **Queue followers** | Peer replicas of the same queue on other nodes participating in replication | Followers on `mq-a`, `mq-c` |
| **Independent cluster** | A separate cluster membership/metadata store, possibly reusing exchange/queue names | Clusters `region-1` and `region-2` |
| **Federation / Shovel** | Message movement/copying mechanism **between brokers/clusters** | Forwarding events from `region-1` to `region-2` |

**Never equate nodes with queue replicas.** Three nodes in a cluster do not necessarily hold three data copies of every queue. Conversely, a quorum queue with three members across three nodes is not "three independent queues": it is **three replicas of one logical queue**.

### Diagram A — Three Nodes in One Cluster

```mermaid
flowchart TB
    APP["Java / Spring AMQP clients"] --> LB["AMQP endpoint / load balancer"]
    subgraph C["RabbitMQ Cluster A: one logical broker"]
        N1["Node rabbit@mq-a"]
        N2["Node rabbit@mq-b"]
        N3["Node rabbit@mq-c"]
        N1 <-->|"Cluster membership + metadata"| N2
        N2 <-->|"Inter-node traffic"| N3
        N1 <-->|"Inter-node traffic"| N3
        Q["One quorum queue: orders.created.q"]
        Q --> R1["Follower replica on mq-a"]
        Q --> R2["Leader replica on mq-b"]
        Q --> R3["Follower replica on mq-c"]
    end
    LB --> N1
    LB --> N2
    LB --> N3
```

Cluster nodes share vhost/exchange/binding/queue definitions. When a client connects to `mq-a` while the leader sits on `mq-b`, RabbitMQ **forwards operations internally** to handle that queue. Clients do not manually publish copies to all three replicas.

### Diagram B — Two Independent Clusters

```mermaid
flowchart LR
    PA["Region A Publisher"] --> CA["Cluster A: mq-a1, mq-a2, mq-a3"]
    PB["Region B Publisher"] --> CB["Cluster B: mq-b1, mq-b2, mq-b3"]
    CA --> QA["Queue A: orders.events.q"]
    CB --> QB["Queue B: orders.events.q"]
    CA -.->|"Federation / Shovel / Application relay: must be configured"| CB
    CA -.->|"Network drop is not a cluster partition"| W["WAN link"]
    W -.-> CB
```

Two queues both named `orders.events.q` in A and B **do not share messages**, consumer ACK state, or a queue leader. Each cluster maintains separate users, permissions, runtime parameters, and policies even if provisioned by identical IaC.

## 3. Quick Comparison: Multi-Node Cluster vs. Independent Clusters

| Criterion | Multiple nodes **in one cluster** | Multiple **independent clusters** |
|---|---|---|
| Logical unit | **One logical broker** | Each cluster is a separate logical broker |
| Cluster membership | Nodes know peers, communicate via Erlang distribution/Raft | No shared membership |
| Exchange/queue namespace | Definitions shared cluster-wide | Separate namespace per cluster |
| Vhosts, users, permissions | Metadata distributed intra-cluster | Managed per cluster; can be synced via IaC |
| Queue data | Replicated only if queue type/replicas configured | Never automatically replicated across clusters |
| Client connecting to one node | Can access non-exclusive queues across the cluster | Can access only that cluster's queues |
| Queue leader/followers | Present within a replicated queue | Leaders are never elected across clusters |
| Recommended network latency | LAN-like, stable, low RTT | Can span WANs / geographic regions |
| Network partition | Affects metadata/queue consensus; Raft requires majority | Each cluster keeps running locally; cross-cluster links pause |
| Failover | Client reconnects to surviving node; queue leader can re-elect | Client/app switches cluster **explicitly**; data needs separate replication/DR |
| Federation/Shovel | Not needed for nodes to share metadata | Required to move/copy messages across clusters |
| Version upgrades | Cluster members must run compatible versions | Clusters upgrade independently within link compatibility |
| Operations | Single cluster to manage, shared failure domain | Isolated failure domains, extra provisioning/monitoring/sync effort |
| Use cases | HA within one region/well-connected AZs, connection scaling | Multi-region, data residency, migrations, DR, workload isolation |

**Never choose architecture by machine count alone.** Six VMs can form **one 6-node cluster** or **two 3-node clusters**; the two options differ completely in consistency, namespaces, quorums, client connections, and disaster recovery.

## 4. Within One Cluster, What Is Shared?

A RabbitMQ cluster distributes **metadata** such as:

- Vhosts, users/permissions, exchanges, and bindings.
- Queue/stream definitions, policies, and runtime parameters.
- Membership and administrative state needed to act as one logical broker.

In **RabbitMQ 4.3+**, the cluster metadata store is **Khepri** (Raft-based); Mnesia was removed. This matters when assessing majorities, metadata updates, and network partitions. On RabbitMQ 4.2 and earlier, metadata store and partition details **differ**, so consult version-matched docs.

**Message payloads and delivery state do not replicate automatically just because metadata is shared.**

| Queue type | Intra-cluster data state | What if hosting node fails? |
|---|---|---|
| **Classic queue** | Normally one node holds queue data; **no quorum replication** | If the data-holding node fails, the queue can become unavailable despite surviving peers; recover node/data per backup plan |
| **Quorum queue** | Leader + follower replicas across multiple nodes in **the same cluster**, Raft consensus | Can elect a new leader while a **majority of members** remains |
| **RabbitMQ stream / super stream** | Stream replicas and per-stream/partition leaders per stream semantics | Recoverability depends on member/replica majority and topology |
| **Exclusive/auto-delete queue** | Tied to connection/lifecycle, not safe replicated data across failover | Deleted when owning connection/node disappears |

### Common Misunderstanding Example

A cluster contains `mq-a`, `mq-b`, `mq-c`. A producer connects to `mq-a` and declares **classic queue** `email.q`. Clients on `mq-c` can publish/consume `email.q`, **yet that does not mean all three nodes hold copies of `email.q`'s data**. Metadata lets nodes see the queue and route internally; data locality/replication depends on **queue type**.

Conversely, declaring `email.q` with `x-queue-type=quorum` and three members across the three nodes lets two surviving members maintain majority if one fails. Before rollout, verify **actual queue member placement**—cluster node count alone does not prove replica counts.

## 5. A Cluster Has No Single Global "Master Node"

RabbitMQ cluster nodes are essentially **equal peers**; there is no fixed "master RabbitMQ server" all clients must go through. Instead, **each quorum queue or stream** has its **own leader** within that resource's replica group. Khepri metadata consensus also has its own Raft leader, independent of each quorum queue's leader.

```text
Cluster A: 3 nodes

orders.q       leader on mq-a; followers on mq-b/mq-c
payments.q     leader on mq-b; followers on mq-a/mq-c
audit.stream   leader on mq-c; replicas on respective nodes

No shared "cluster master" serves all queues.
```

Spreading queue leaders across nodes avoids hotspots. However, **load balancers distributing TCP connections** do not automatically balance queue leaders, move data replicas, or ensure producers land on leader nodes.

### Cluster-Wide Visibility vs. Data Locality

Clients can connect to any authorized node to access **non-exclusive queues** in the cluster, even when the leader/data resides elsewhere. Connecting to a non-leader node adds an **inter-node hop**, impacting latency/throughput. RabbitMQ Streams have dedicated client guidance for connecting directly to leaders/replicas; never mechanically apply AMQP 0-9-1 behavior to Stream Protocol.

## 6. Quorum Queues: Majority Governs Availability

Quorum queues use Raft consensus to replicate queue state among members. For an `N`-member group, majority requires at least:

\[
\text{majority} = \left\lfloor\frac{N}{2}\right\rfloor + 1
\]

| Queue members `N` | Majority needed | Max member losses keeping majority in simple failure |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

**This is the queue's member count, not necessarily total cluster nodes.** A 7-node cluster can hold a quorum queue with only 3 members. If two of those three members become unreachable, the queue loses majority **even though four other cluster nodes stay online**.

In RabbitMQ, quorum queues normally default to **at most three members** across eligible nodes; in a 5-node cluster, a queue may hold members on only three nodes. Adding a new node **does not automatically expand existing quorum queues** onto it; manage membership via quorum queue/CMR tooling for your version.

### What Happens When the Leader Dies

```mermaid
sequenceDiagram
    participant P as Publisher
    participant A as mq-a (former leader)
    participant B as mq-b (follower)
    participant C as mq-c (follower)
    P->>A: Publish M1
    A--xP: Node disconnects before confirm reaches client
    Note over P: Outcome of M1 may be UNKNOWN
    B->>C: Raft election / majority agrees on new leader
    Note over B,C: Brief interruption while leaderless
    P->>B: Reconnect or continue via surviving node
    B->>C: Replicate state via quorum
    B-->>P: Publisher confirm for publish M2
```

During leader election, the queue may pause accepting/delivering messages briefly. Once majority re-establishes a leader, service resumes. **Delivered but unacked messages may redeliver**; unconfirmed publishes may or may not have succeeded, so you need outboxes/producer retries and consumer idempotency.

**Quorum queues alone do not deliver "exactly-once business processing."** Raft replication and publisher confirms protect queue state under majority, yet do not prevent duplicates when consumers crash after DB commit before ACK.

### No Majority: Correct Failure Behavior Is Not Instant Data Loss

When majority disappears, a quorum queue cannot advance consensus-dependent state changes. Publishers/consumers experience timeouts/NACKs/interruptions. The proper response is **restoring majority from valid member data**, never deleting/resetting the queue or "promoting" an isolated cluster as a stand-in. Forced recovery risks data loss that operators must explicitly understand and approve.

## 7. Network Partitions: Key RabbitMQ 4.3+ Differences

**RabbitMQ 4.3+** introduces a critical change: Khepri is a Raft-based metadata store and **removes Mnesia along with partition-handling strategies** like `pause_minority`, `autoheal`, and `pause_if_all_down`. Never copy `cluster_partition_handling = pause_minority` from RabbitMQ 3.x/4.2 guides into 4.3+ unverified.

With Raft (Khepri metadata, quorum queues, stream coordinators), the **majority** side can elect leaders and keep making relevant updates; the **minority** side cannot make decisions needing majority. Availability during a partition also depends on where **each queue/stream**'s members and leaders sit, not merely total online cluster nodes.

| Incident | One 3-node cluster with 3-member quorum queue | Two independent 3-node clusters |
|---|---|---|
| `mq-a` dies | 2/3 retains majority, can elect new leader | Affects only the cluster owning the dead node |
| Link splits 2 nodes / 1 node | 2-node side keeps queue majority; 1-node side cannot write | If split occurs **between clusters**, each cluster keeps running internally |
| Lose two member-hosting nodes | 1/3 lacks majority | Impacted cluster pauses queue; peer cluster unaffected |
| Cross-region WAN breaks | If **one cluster spans WAN**, Raft/data/metadata suffer outages | Both clusters remain autonomous; Federation/Shovel links pause and backlogs build |

In 4.2 and earlier, docs still cover `pause_minority`/`autoheal` and Mnesia split-brain risks; that is **version-specific context**, not default guidance for 4.3+.

### CAP Is Not an On/Off Switch

RabbitMQ docs note that clustering favors consistency/partition tolerance, whereas Federation/Shovel emphasize loose coupling and availability across WAN breaks. Yet **no architecture can guarantee synchronous cross-region writes while staying writable everywhere during a network split**. If two regions write independently during a WAN outage, business reconciliation is needed once the link heals.

## 8. Why Never Stretch One Cluster Across a WAN?

A RabbitMQ cluster assumes reliable inter-node links with **LAN-like latency**. Metadata synchronization, queue leader elections, consensus/replication, and Erlang distribution rely on inter-node networking. WAN links bring high RTT, jitter, packet loss, link cuts, and wider failure zones.

| Approach | When Region A ↔ Region B link breaks | Primary risk |
|---|---|---|
| One cluster stretched across 2 regions | Metadata/queue Raft groups may lose majority or suffer high latency depending on member layout | Apps may fail to publish/consume even while local nodes live |
| One cluster in Region A + one in Region B | Each cluster keeps local majority and runs autonomously | Messages crossing A↔B delay; DR must account for sync lag |
| 3-node cluster across 3 AZs in **same region** with LAN-like links | Can tolerate 1 AZ loss with 3-member queues across 3 AZs | AZ placement, quorum, and network infra still require testing |

**Conclusion:** across regions/WANs, prefer **independent clusters linked via Federation, Shovel, or application relays**, rather than stretching one cluster—unless infrastructure proves network latency/reliability meets RabbitMQ thresholds. Multi-AZ within one stable region can fit **a single cluster**.

### Cluster Networking Is Not the App's AMQP Endpoint

Node-to-node links require Erlang distribution, hostname resolution, shared **Erlang cookie**, internal ports, and inter-node TLS/firewalls if enabled. AMQP 0-9-1 clients connect to port 5672 or 5671 using user/vhost credentials; **they never need the Erlang cookie**.

The Erlang cookie is a secret letting nodes/CLIs trust one another; **only nodes meant for the same cluster should share a cookie**. Never share cookies across independent clusters or hand them to publisher/consumer service accounts. RabbitMQ docs note common internal ports like `4369` (EPMD) and `25672` (Erlang distribution) by default; never expose these publicly.

## 9. Clients Connecting to Multiple Nodes of the Same Cluster

Within one cluster, Java Clients can use an **address list** or a **load balancer**. An address list supplies **candidate endpoints to open an AMQP connection**, never a directive to send each message to multiple replicas.

```mermaid
flowchart LR
    P["Order Publisher"] -->|"connect / reconnect"| L["mq-a:5672, mq-b:5672, mq-c:5672"]
    L --> N["One node in Cluster A"]
    N --> EX["exchange orders.events"]
    EX --> Q["quorum queue orders.created.q"]
    Q --> R["intra-cluster replication"]
```

**Never mix Cluster B addresses into Cluster A's failover list** as if they were peers of A:

```text
Right: Cluster A connection factory
  mq-a:5672, mq-b:5672, mq-c:5672

Wrong when expecting shared RabbitMQ data:
  mq-a:5672 from Cluster A + mq-b1:5672 from Cluster B

Because if initial connect picks Cluster B, the producer publishes to a
same-named exchange inside a DIFFERENT logical broker.
```

### Java AMQP 0-9-1 Client: Endpoint List

Self-contained example using **RabbitMQ Java Client**:

```java
package example.cluster;

import com.rabbitmq.client.Address;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;

public final class ClusterPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        factory.setVirtualHost("/");
        factory.setRequestedHeartbeat(30);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);

        // All addresses MUST belong to the exact same logical cluster.
        List<Address> sameCluster = List.of(
                new Address("mq-a", 5672),
                new Address("mq-b", 5672),
                new Address("mq-c", 5672));

        try (Connection conn = factory.newConnection(sameCluster);
             Channel channel = conn.createChannel()) {
            channel.exchangeDeclare(
                    "orders.events", BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                    "orders.created.q", true, false, false,
                    Map.of("x-queue-type", "quorum"));
            channel.queueBind(
                    "orders.created.q",
                    "orders.events",
                    "orders.created.v1");

            channel.confirmSelect();
            String eventId = UUID.randomUUID().toString();
            byte[] body = ("order=O-1001,eventId=" + eventId)
                    .getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .deliveryMode(2) // Persistent.
                            .messageId(eventId)
                            .contentType("text/plain")
                            .build();

            channel.basicPublish(
                    "orders.events", "orders.created.v1",
                    true, properties, body); // mandatory=true.

            // Demo waits for broker confirm; does not yet track basic.return.
            channel.waitForConfirmsOrDie(10_000);
            System.out.println("Broker confirmed eventId=" + eventId);
        }
    }
}
```

**Example preconditions:** compatible Java Client dependency, DNS/network/ACL configured on brokers, and cluster **already formed**. Declarations require `configure/write/read` permissions; in production **provision topology separately** and run runtime services with least-privilege accounts.

**Reliability limits:** `waitForConfirmsOrDie` confirms broker handling, yet with `mandatory=true` you must register a **ReturnListener**/watch `basic.return` to know whether the message routed to a queue. Timeouts/disconnects prior to confirm leave state **UNKNOWN**, not proven lost. For critical sends, pair **transactional outbox + publisher confirms + returns + consumer idempotency** rather than merely logging.

### Auto Recovery Does Not Guarantee Message Resends

In Java Client:

- Automatic recovery reconnects and restores channels/consumers/topology under supported conditions.
- **Initial connection failures** require separate application retry logic; automatic recovery does not trigger if a connection was never established.
- Publishes attempted while disconnected **are not buffered/replayed** by Java Client.
- Consumers can receive **redeliveries** after node failure/reconnect. Delivery tags are channel-scoped; never use them as idempotency keys.
- Use a separate connection factory/endpoint list for Cluster B **if the app intentionally performs DR failover to B**.

**Practical warning:** connecting to a surviving node does not guarantee a quorum queue retains majority. A node's AMQP listener can accept TCP even while a **specific queue** fails to elect a leader.

## 10. Spring Boot/Spring AMQP: One Connection Factory per Cluster

For **Spring Boot 3.5**, use `spring-boot-starter-amqp` for RabbitMQ AMQP 0-9-1. Multi-address example for **Cluster A**:

```yaml
spring:
  rabbitmq:
    addresses: "amqp://mq-a:5672,amqp://mq-b:5672,amqp://mq-c:5672"
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: "/"
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
```

`addresses` specifies **alternate AMQP nodes within the same cluster**. When `addresses` is set, standalone `host` and `port` are ignored per Spring Boot docs. Production should use `amqps://`, verify CA/hostname, manage secrets, and enforce vhost permissions. If infrastructure offers a **properly health-checked TLS load balancer**, apps can target the LB endpoint instead of listing nodes.

**Never feed a single `RabbitTemplate` a mixed endpoint list of Cluster A and Cluster B** expecting both clusters to sync messages/queues. For disaster recovery:

- Separate **primary/secondary** configurations and connection factories.
- Coordinate application traffic routing; failover must be **orchestrated**, not random server selection.
- Pre-provision exchanges, queues, bindings, credentials, and policies on each cluster **before failover**.
- Account for backlogs/outboxes and event replay; switching client endpoints does not carry existing queued messages across.

Spring `@RabbitListener` sends a container ACK after the handler finishes when `acknowledge-mode=auto`; that settles **one delivery** on the connected cluster, never on a second cluster.

## 11. Two Independent Clusters: Zero "Free" Sync

Suppose you have:

```text
Cluster A (region-a):
  vhost /
  exchange orders.events (topic)
  queue orders.created.q (quorum)
  message IDs: evt-1, evt-2, evt-3

Cluster B (region-b):
  vhost /
  exchange orders.events (topic)
  queue orders.created.q (quorum)
  message IDs: (empty)
```

RabbitMQ will not detect matching exchange/queue names and copy `evt-1..evt-3` from A to B. **A publisher confirm ACK in A is not a confirm in B**, and **a consumer ACK in A never ACKs anything in B**. The quorum leader of `orders.created.q` in A shares no Raft log with the quorum leader of `orders.created.q` in B.

Moving traffic to B requires an **explicit** mechanism:

1. **Federated exchanges** to forward event streams from Cluster A's exchange to Cluster B's exchange.
2. **Federated queues** for work queues that move messages to clusters with active consumers per Federation semantics.
3. **Shovel** to consume from a queue in A and republish to a target exchange/queue in B.
4. **Application-level relay/dual-write** (often paired with outbox) when business rules, schema mapping, routing, security, or per-tenant routing apply.

Cross-cluster links are normally asynchronous and can lag or pause on WAN faults. **No tool turns two independent brokers into a single atomic shared queue** with unified ACKs and transactions.

## 12. Federation Exchange: Copying Event Streams Across Clusters

Federation defines **upstream** (source) and **downstream** (receiver). Exchange federation forwards message streams from an upstream exchange to a downstream exchange based on routing/bindings and link availability.

```mermaid
flowchart LR
    A["Region A Publisher"] --> EA["Exchange orders.events in Cluster A"]
    EA --> QA["Local analytics A queue"]
    EA -.->|"Federation link: async"| EB["Exchange orders.events in Cluster B"]
    EB --> QB["Notification B queue"]
    EB --> QC["Analytics B queue"]
```

**Key points:**

- Federation is an AMQP link between **two independent brokers/clusters**, not Erlang cluster membership; works over WAN/TLS.
- It generally **forwards selectively based on downstream bindings**, rather than blindly copying every message regardless of interest. Messages lacking matching downstream subscriptions may not forward.
- Each cluster owns its own vhosts, users, permissions, exchange policies, and queue lifecycles.
- Monitor link state/lag and test backlog recovery when links drop; **never** assume old events are retained and replayed indefinitely.
- Two-way A→B and B→A is not automatically safe active-active just by enabling two links; verify loop prevention, routing, deduplication, and business data ownership.

### Conceptual Setup Flow

1. Enable `rabbitmq_federation` on the downstream cluster (and management integration if UI visibility is desired).
2. Create a dedicated upstream vhost user with read/consume permissions needed for the link; enforce TLS and cert validation.
3. Define an upstream parameter on downstream containing the secret-protected upstream AMQP URI, exchange name, and retry settings.
4. Create a **user policy** on the downstream exchange with `federation-upstream` or an upstream set.
5. Create expected downstream queues/bindings to receive forwarded events.
6. Verify link operation and that events actually arrive at B, including after disconnect/recovery drills.

Illustrative policy definition (applied downstream, containing no passwords):

```json
{
  "name": "federate-orders-events",
  "pattern": "^orders[.]events$",
  "apply-to": "exchanges",
  "definition": {
    "federation-upstream": "region-a"
  }
}
```

**Note:** the policy **does not create the upstream parameter** named `region-a` or grant link credentials; those must be provisioned separately. Never place real credentials in CLI history or committed config examples.

## 13. Queue Federation Differs from Exchange Federation

Exchange federation typically **copies event streams** to consumer groups in another cluster. **Queue federation** uses different work-queue semantics: it moves messages from an upstream queue to a downstream queue when downstream consumers demand work and local upstream consumer rules allow.

| Feature | Federated exchange | Federated queue |
|---|---|---|
| Linked object | Upstream/downstream exchanges | Upstream/downstream queues |
| Primary behavior | Forwards/copies message stream matching bindings | **Moves messages** between queues when upstream lacks matching local consumers |
| Message copies | Can exist in each downstream queue separately | Do not assume both clusters retain full copies of one logical message |
| Use cases | Cross-region pub/sub, analytics, event fanout | Distributing work across locations with available consumers |
| Caveats | Downstream bindings, loops, duplicate events | Consumer locality, lag, `basic.get` does not pull remote messages |

Federated queues do not replicate every message into **two independent DR backups**. If B must **always** hold a complete copy of all events for replay, pick an appropriate stream/event-log/replication design and verify RPO rather than relying on queue federation.

## 14. Shovel: Consume from Source and Republish to Target

**RabbitMQ Shovel** connects to a source queue, **consumes** messages, and republishes them to a target broker/exchange. Operating at a lower level than Federation, Shovel fits explicit queue-to-exchange/queue transport:

```mermaid
flowchart LR
    PA["Producer"] --> EA["Exchange A"]
    EA --> SQ["Queue transfer.outbox.q (Cluster A)"]
    SQ --> SH["Shovel worker"]
    SH -->|"Republish, await confirm per ack mode"| EB["Exchange B (Cluster B)"]
    EB --> DQ["Queue B"]
    EB --> AU["Audit queue B"]
```

Typical Shovel flow:

1. Consume message from A's **source queue**.
2. Republish message to B's **target exchange**.
3. ACK source queue per configured **ack mode** (e.g., on publish confirm).
4. Retry/reconnect if link to B breaks, per Shovel semantics.

If source ACK happens before B confirms publish, data loss can occur. If B confirms and Shovel crashes before source ACK, **duplicate forwards** can happen on recovery. Pick ack modes carefully and make consumers on B **idempotent**.

**Shovel is not a RabbitMQ cluster "quorum replica."** Republished messages become **new publishes in Cluster B** with independent confirmations and lifecycles—never a shared Raft log or atomic cross-cluster transaction.

## 15. Federation vs. Shovel vs. Application Relay?

| Criterion | Federation | Shovel | Application relay/outbox |
|---|---|---|---|
| Goal | Link exchanges/queues via RabbitMQ semantics | Consume a queue, republish to explicit destination | Business-aware routing/transforms/reconciliation |
| Coding effort | Minimal; plugins/policies | Minimal; plugins and parameters | Requires building/maintaining service code |
| Forwarding trigger | Exchange federation via bindings; queue federation via consumers | Messages present in source queue | Driven by application logic |
| Payload/schema transforms | Limited | Limited | Flexible validation and schema mapping |
| Delivery semantics | Async; test lag/duplicates | Depends on ack mode; duplicate risk | Driven by outbox/idempotency |
| Permission scope | Dedicated AMQP federation links | AMQP read source / write destination | App credentials per cluster |
| Risks | Topology/loop setup | Wrong ack mode, source queue stalls | Dual-write bugs, outbox lag, code complexity |

**No single tool wins everywhere.** For cross-region **event pub/sub**, exchange federation is usually most natural. For **draining one queue's backlog** or controlled cutover migrations, Shovel fits well. For **transactional business outboxes, schema transformations, or tenant routing**, an application-tier relay gives full control.

## 16. Active-Passive and Active-Active Between Two Clusters

### Active-Passive (DR)

Cluster A runs production; Cluster B is pre-provisioned to take over if A suffers disaster. Before failover:

- B must already have vhosts, exchanges, queues, bindings, users/permissions, policies, and TLS certificates.
- Appropriate replication/event forwarding or source replay is needed if **B must hold pre-disaster business data**.
- Applications need a controlled **endpoint traffic switch** (service discovery, DNS, LB, feature flags, or orchestrator).
- Account for A's outbox backlog, broker-ACKed events not yet forwarded to B, and completed consumer side effects.
- Failback from B to A is a **separate procedure**; never re-enable producers on A assuming state syncs automatically.

### Active-Active (Two Regions Accepting Writes)

Both clusters process local workloads simultaneously; each region keeps running during WAN breaks. Trade-offs:

- The same order/payment across regions can receive concurrent updates without **single-writer ownership**.
- Bidirectional federation/relays risk **duplicates, loops, ordering races**, or stale events overwriting newer state.
- Regions observe **eventually consistent** data—never cross-region ACID transactions.
- Define strict ownership boundaries: region/tenant/aggregate partitioning, fencing tokens, event IDs, version/conflict resolution, and DLQ/reconciliation.

**Safer example:** Tenant A writes only in Cluster A and Tenant B writes only in Cluster B, while events forward cross-region for analytics. Moving a tenant between regions uses a locking/fencing migration and reconciliation runbook rather than letting both regions freely mutate the same payment.

### Never Compare Availability by Summing Total Nodes

Two three-node clusters do not form one "six-node quorum." Each cluster keeps its own metadata consensus, and **each quorum queue inside each cluster** keeps its own leader and members. Severing link A↔B never makes a queue in A elect a leader on a node in B.

## 17. RPO, RTO, and Failover Limits

- **RPO (Recovery Point Objective):** acceptable data loss or unsynchronized time window when a disaster hits.
- **RTO (Recovery Time Objective):** target duration to restore service after a disaster.

Example:

```text
09:00:00  Publisher A sends event evt-101, broker A confirms ACK
09:00:01  Federation/Shovel has not forwarded evt-101 to B yet
09:00:02  Cluster A suffers total permanent loss
09:01:00  Application switches endpoints to B

Conclusion:
  B may NOT contain evt-101.
  Switching endpoints in 60 seconds does NOT mean RPO=0.
  Outboxes, event stores, replay, or backups are required
  to meet committed business RPOs.
```

**Publisher confirm on A speaks only for A**, never guaranteeing end-to-end persistence on B. Achieving RPO=0 across two regions under every failure requires revisiting consistency/latency/availability trade-offs; asynchronous replication cannot promise zero data loss alone.

During application failover, account for **in-flight messages**:

1. Message processed on A while consumer ACK didn't arrive → may redeliver after recovery/replay.
2. Publisher sent to A and timed out → **UNKNOWN** state, may retry to B.
3. Shovel forwarded to B before ACKing source A → may forward again.
4. Consumers on both A and B touch an external side effect → need cross-region idempotency keys/business locks.
5. If B lacks provisioned topology metadata, failover apps hit `NOT_FOUND`, `NO_ROUTE`, or `ACCESS_REFUSED`.

**Low RTO** comes from automated routing and pre-provisioned B, while **low RPO** demands proper replication/replay/durable sources—two independent goals verified via DR drills.

## 18. Docker Compose Lab: One 3-Node Cluster and One Standalone Broker

The lab goal is **directly observing** that:

1. Nodes `mq-a`, `mq-b`, `mq-c` after `join_cluster` belong to **the same cluster**.
2. Node `mq-independent` is **a separate standalone RabbitMQ** (a 1-node cluster for demo), even using the exact same image.
3. Queues and metadata declared on Cluster A appear across A's nodes, **never appearing automatically** on the independent broker.
4. When one node of A fails, a three-member quorum queue continues with majority, unaffected by the second broker.

To keep local resource usage light, we run one 3-node cluster and one 1-node broker. This is **not** a production DR pattern with HA on both clusters. In production, plan three or five nodes per cluster, AZ replica placement, backups, and automation.

### 18.1. Lab Compose File

Create a **separate** lab folder (outside production repos) and save as `compose.yaml`. Image `rabbitmq:4.3-management` targets RabbitMQ 4.3; confirm tags matching your registry/environment before running. Docker needs enough RAM for four brokers.

```yaml
services:
  mq-a:
    image: rabbitmq:4.3-management
    hostname: mq-a
    environment: &cluster_a_env
      RABBITMQ_ERLANG_COOKIE: "ClusterACookieForLocalLabOnly12345"
      RABBITMQ_DEFAULT_USER: "lab_user"
      RABBITMQ_DEFAULT_PASS: "lab_password_only"
    ports:
      - "127.0.0.1:5673:5672"
      - "127.0.0.1:15673:15672"
    volumes:
      - mq_a_data:/var/lib/rabbitmq

  mq-b:
    image: rabbitmq:4.3-management
    hostname: mq-b
    environment: *cluster_a_env
    ports:
      - "127.0.0.1:5674:5672"
    volumes:
      - mq_b_data:/var/lib/rabbitmq

  mq-c:
    image: rabbitmq:4.3-management
    hostname: mq-c
    environment: *cluster_a_env
    ports:
      - "127.0.0.1:5675:5672"
    volumes:
      - mq_c_data:/var/lib/rabbitmq

  mq-independent:
    image: rabbitmq:4.3-management
    hostname: mq-independent
    environment:
      RABBITMQ_ERLANG_COOKIE: "IndependentCookieLocalLabOnly56789"
      RABBITMQ_DEFAULT_USER: "lab_user"
      RABBITMQ_DEFAULT_PASS: "lab_password_only"
    ports:
      - "127.0.0.1:5676:5672"
      - "127.0.0.1:15676:15672"
    volumes:
      - mq_independent_data:/var/lib/rabbitmq

volumes:
  mq_a_data:
  mq_b_data:
  mq_c_data:
  mq_independent_data:
```

**Security note:** these cookies and passwords are strictly illustrative strings for local brokers holding zero real data. Never reuse static secrets in shared environments or expose Erlang distribution ports publicly. Nodes in one cluster share a cookie for inter-node auth; **sharing a cookie alone does not form membership**—you still need join/peer discovery. The standalone broker uses its own cookie reflecting a separate trust boundary.

**Named volumes** persist node data across `docker compose down`, so restarting the lab may retain prior metadata/queues. To reset from scratch—only once verified as a **disposable lab**, fully stopped, with no data to keep—run `docker compose down -v` to delete volumes for **that lab project**; this wipes all RabbitMQ data in those volumes, never run it on production.

### 18.2. Start and Join Cluster A

```bash
docker compose up -d

# Observe each node starts as a standalone broker.
docker compose exec mq-a rabbitmq-diagnostics cluster_status
docker compose exec mq-independent rabbitmq-diagnostics cluster_status

# RabbitMQ 4.1+ join_cluster prepares internally;
# no manual stop_app/reset needed before joining.
# Run ONLY on fresh nodes b/c holding no real data.
docker compose exec mq-b rabbitmqctl join_cluster rabbit@mq-a
docker compose exec mq-c rabbitmqctl join_cluster rabbit@mq-a

# After joining, verify all three running nodes in Cluster A.
docker compose exec mq-a rabbitmq-diagnostics cluster_status
docker compose exec mq-b rabbitmq-diagnostics cluster_status
docker compose exec mq-c rabbitmq-diagnostics cluster_status

# The standalone broker sees only itself.
docker compose exec mq-independent rabbitmq-diagnostics cluster_status
```

**Never run `join_cluster` on a node holding production data.** It resets/adopts the target cluster's state, replacing the joining node's metadata/queues. RabbitMQ 4.1+ removes the need for manual `stop_app`/`reset`, yet **that does not make joining harmless**. In Kubernetes/production, use peer discovery/operators and dedicated runbooks.

Expected Cluster A output:

```text
Cluster A:
  rabbit@mq-a
  rabbit@mq-b
  rabbit@mq-c

Independent broker:
  rabbit@mq-independent
```

If joining fails, inspect Docker network DNS, hostname/Erlang node name, cookies, Erlang distribution ports, version compatibility, permissions, and logs. Never create queues and randomly run `reset` to "fix" errors.

### 18.3. Create Queues and Verify Namespaces

1. Open Cluster A Management UI at `http://127.0.0.1:15673` and log in with `lab_user / lab_password_only`.
2. Create durable topic exchange `orders.events`.
3. Create durable **quorum** queue `orders.created.q`; bind from the exchange with routing key `orders.created.v1`.
4. Publish a message via Management UI or Java Client with persistence/ID properties.
5. Check queue details on A, then run CLI from **mq-a, mq-b, mq-c** confirming all see the same queue definition.
6. Open the standalone broker at `http://127.0.0.1:15676`. Queue `orders.created.q` **does not appear**, unless you explicitly created it there.

```bash
docker compose exec mq-a rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

docker compose exec mq-b rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

docker compose exec mq-c rabbitmq-queues quorum_status -p / \
  orders.created.q

docker compose exec mq-independent rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers
```

**Always read `quorum_status` for the real leader and followers.** Never guess that the entry node holds the leader for existing queues or after rebalancing/failover.

### 18.4. What If You Create the Same Queue Name on the Standalone Broker?

You can declare `orders.events` and `orders.created.q` on the standalone broker. You now have:

```text
Cluster A:
  orders.created.q (already holds eventId evt-101)

Independent broker:
  orders.created.q (empty)

Same name ≠ same queue.
```

Publishing `evt-102` to the standalone broker **never makes it appear in Cluster A**. Data crosses only when Federation/Shovel/relays are configured or a producer explicitly writes to both. Never use "both UIs show a queue with the same name" as proof of HA replication.

## 19. Testing Failover on Cluster A and Independence of Broker B

### Test A — One Quorum Queue Member Fails

After confirming the quorum queue has three members across all three nodes:

```bash
# Pick one node of A to stop in the LAB. Read quorum_status first.
docker compose stop mq-b

docker compose exec mq-a rabbitmq-diagnostics cluster_status
docker compose exec mq-a rabbitmq-queues quorum_status -p / \
  orders.created.q

# Restore the member.
docker compose start mq-b
docker compose exec mq-a rabbitmq-diagnostics cluster_status
```

With **2/3 members active** and healthy networking, the queue continues serving after any needed leader election/recovery. Clients connected to `mq-b` lose connections and must reconnect elsewhere; clients on surviving `mq-a` may keep connections open even if the queue leader moves. **Never equate queue availability with connection continuity.**

### Test B — Standalone Broker Stops

```bash
docker compose stop mq-independent
docker compose exec mq-a rabbitmq-diagnostics cluster_status
docker compose start mq-independent
```

Cluster A retains its own membership and quorum queue data; stopping the standalone broker does not cost A a member. If a Federation/Shovel link pointed to the standalone broker, that link errors/retries while broker B is down, yet **never merges the two clusters into one Raft group**.

### Test C — Losing Queue Majority

Run only in an isolated lab after confirming zero data worth preserving:

1. Inspect `quorum_status` to identify all three members.
2. Stop **two member-hosting nodes** so the queue drops to 1/3 with no majority.
3. Observe publishes/consumes to the queue stall or time out; check logs and queue status.
4. Restart both nodes and confirm majority and leader recover.
5. Retry any unconfirmed publishes with stable event IDs and verify deduplication.

**Never run majority-loss drills, `reset`, or `forget_cluster_node` in production.** Those severely impact data and access; run them strictly on disposable clusters.

### Test D — Severing a Cross-Cluster Link

Once a **Federation or Shovel link** is configured in the test environment:

1. Publish to Cluster A and verify B receives it while the link works.
2. Sever the WAN/proxy link between A and B while **keeping Cluster A's internal network intact**.
3. Confirm local queues in A keep operating while A holds majority.
4. Observe link status/lag/backlogs; B only processes pre-existing or locally produced data.
5. Restore the link and inspect message counts, event IDs, duplicate handling, replay, and DLQs.

Test expectations depend on link type: exchange federation forwards per bindings, whereas Shovel moves from a source queue; **they do not have identical copy behavior**.

## 20. Producer Confirms, Consumer ACKs, and Post-Failover Guarantees

Multiple nodes in a cluster or multiple independent clusters **do not alter the meaning** of AMQP confirmations:

| Signal | Guarantee scope | What cannot be inferred |
|---|---|---|
| Publisher confirm ACK | Broker/queue in connected cluster accepted publish per queue semantics | Cluster B received it; consumer finished processing |
| Mandatory return | Unroutable to any queue on current exchange | Received by queues in another cluster |
| Consumer ACK | One delivery on that queue settled | Business side effect completed in another region |
| Quorum majority | Queue replica group has consensus to advance | Zero data loss across total multi-region disasters |
| Federation/Shovel delivery | Cross-cluster message crossed link per plugin semantics | Atomic transaction spanning both brokers |

### Safety Rules

1. **Publishers:** persist business events/outboxes durably, enable confirms and returns; confirm timeouts mean **UNKNOWN**.
2. **Consumers:** commit side effects then ACK, deduplicate by `eventId`/business key; accept redeliveries after leader failover.
3. **Cross-cluster relays:** ensure destination accepts before ACKing source per supported semantics; accept possible duplicate forwards.
4. **Topology:** provision B's exchanges/queues/bindings and permissions prior to failover.
5. **DR:** drill A/B recovery, reconcile inbox/outbox/queue lags, and measure actual RPO/RTO.

**Quorum queues are not backups.** If a cluster loses all physical infra and every queue replica, it cannot auto-recover from another cluster. Backups/restores, event stores, durable outboxes, and cross-cluster replication are complementary architectural choices.

## 21. Multi-Tier Operations and Observability

### Node and Cluster Level

```bash
# Run against the monitored cluster's nodes.
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics status
rabbitmq-diagnostics listeners

# Check replica membership / leader of a quorum queue.
rabbitmq-queues quorum_status -p / orders.created.q

# Check whether stopping a node is quorum-critical prior to maintenance.
rabbitmq-diagnostics check_if_node_is_quorum_critical

# When using RabbitMQ Streams and stream plugin:
rabbitmq-streams stream_status -p / orders.audit.stream
```

Commands depend on existing queues/streams and operator privileges. `check_if_node_is_quorum_critical` flags whether stopping a node strips majority from a queue/stream; combine with placement checks and app SLOs rather than relying on one output.

### Application and Business Level

| Metric / log group | Single multi-node cluster | Two independent clusters |
|---|---|---|
| Cluster membership, reachable nodes | One shared node set | Monitor each cluster separately |
| Quorum leaders/members, unavailable queues | Per queue inside one cluster | Per queue inside each cluster |
| Publisher confirm p95/p99, NACKs, returns | Per cluster/node/queue | Tag source/destination cluster |
| Queue Ready/Unacked, consumers, DLQ | Cluster-wide logical queue | Separate per-cluster backlogs—never sum blindly |
| Federation/Shovel links | Only if external links exist | **Mandatory** monitoring of link state, lag, and failures |
| RPO/RTO drills | Intra-cluster node failover times | Cross-region DR, replay, and failback |
| App outbox/inbox/eventId | Essential for idempotency | Even more critical with cross-cluster replay/duplicates |
| Security | Cookie/inter-node TLS + AMQP ACLs | Separate ACLs, certs, and auth backends per cluster/link |

### Meaningful Alerts

- Node unreachable or cluster membership deviates from baseline.
- Queue/stream lacks majority or flags quorum-critical prior to maintenance.
- Frequent quorum leader elections, rising confirm latency, abnormal NACKs/timeouts.
- Rising queue backlogs or DLQs after node failover or WAN link outage.
- Stopped/failed Federation link, stalled Shovel, or growing source backlog.
- Client reconnect storms, channel errors, expired TLS certs, or permission drift.
- **Duplicate** cross-cluster consumer side effects or end-to-end latency exceeding SLO.

**Never alert solely on "3/3 RabbitMQ nodes healthy."** A three-member quorum queue can lose majority when two members fail even while other cluster nodes run. Conversely, a healthy AMQP listener never proves queue leaders and consumers recovered.

## 22. Security and Permissions Across Clusters

**Within the same cluster:**

- Node-to-node Erlang distribution uses shared Erlang cookie, node names, DNS, and internal ports; protect the cookie as a secret.
- Each app still gets per-user/vhost `configure/write/read` permissions on exchanges/queues.
- Inter-node TLS (if enabled) must have valid certificates provisioned/rotated on all nodes.

**Between independent clusters:**

- Federation/Shovel connect over AMQP between upstream and downstream using **dedicated user credentials** and vhost permissions.
- Use `amqps`, verify CA/SAN/hostname, protect secrets; never share Erlang cookies across clusters.
- Never grant `.*` write/read when a link needs only one exchange/queue.
- Same-named queues do not auto-sync users/passwords/policies: manage via GitOps/IaC and detect drift.
- If regions enforce data residency, audit **transferred event payloads**: federation moves payloads/PII across regions, not merely metadata.

**Physical isolation still needs evaluation:** two "independent" clusters sharing one SAN, load balancer, network fabric, or secret store remain exposed to **common-mode failures**. "Two clusters" is not true DR if underlying infrastructure is shared.

## 23. Anti-Patterns to Avoid

| Anti-pattern | Why it is wrong | Alternative |
|---|---|---|
| "3 nodes means every classic queue has 3 copies" | Metadata replica ≠ queue data replica | Use quorum queues/streams and verify members |
| "When a node dies, all clients switch with zero lost publishes" | Disconnects and UNKNOWN publish outcomes occur | Recovery + confirms/outbox/idempotency |
| "Put nodes across 3 WAN regions into one cluster for HA" | Raft/metadata/internal links require LAN-like reliability | One cluster per region + cross-region Federation/Shovel/relay |
| "Same-named queues in two clusters are the same queue" | Completely separate metadata/state/ACKs | Explicit provisioning and data transfer |
| "Load balancers replicate data" | LBs only route TCP/connections | Quorum queue/stream replication |
| "Quorum 3 on a 7-node cluster grows to 7 replicas" | Queue members do not scale automatically with cluster size | Membership management/CMR per docs |
| "3 clusters form a combined 2/3 quorum majority" | Raft consensus never crosses cluster boundaries | Majority of **each replicated resource in its cluster** |
| "Use `pause_minority` on RabbitMQ 4.3+" | Legacy Mnesia partition strategies were removed | Follow Khepri/Raft semantics and version docs |
| "Enabling Federation backs up all queue history" | Federation forwards per links/bindings, not full snapshots | Event stores/backfills, backups, and DR drills |
| "Queue federation replicates every message to every region" | Moves work-queue items per consumer demand | Use exchange federation or dedicated replication |
| "Shovel guarantees exactly-once" | Source ACK and target publish are not an atomic transaction | Ack-on-confirm + eventId/idempotency |
| "Publisher confirm ACK in A proves B received it" | Confirm covers only one broker/cluster | Track cross-cluster relay/acks and RPO |
| "Auto-switch endpoint A→B whenever A times out" | B may lack latest data and risk duplicate side effects | Coordinated DR failover and reconciliation |
| "Process the same payment in two regions for higher availability" | Side effects can execute twice | Single-writer/fencing/idempotency keys |
| "Kill two nodes straight in production to test" | Breaks majority and takes down service | Resilience drills on isolated test clusters |

## 24. Architecture Decision Checklist

Before choosing **one multi-node cluster** vs. **multiple independent clusters**, answer:

1. Are nodes in **the same region** with LAN-like network reliability/latency, or separated across a WAN?
2. Is the goal **node/AZ HA**, **migration**, **DR**, **data residency**, or **workload scaling**?
3. What message/sec rate, backlog depth, stream replay vs. work-queue needs exist?
4. Which queue types (classic, quorum, stream), replica counts, and member/leader placements apply?
5. How do node loss, majority loss, and WAN partitions impact **specific queues**?
6. Will clients connect via node lists or LBs, with initial connect retries and recovery?
7. Are publisher confirms/returns, post-commit consumer ACKs, and idempotency implemented?
8. Must two clusters exchange **all messages** or only specific event streams?
9. Which semantics fit best: exchange federation, queue federation, Shovel, or application outbox/relay?
10. Are target RPO/RTO validated through actual DR drills?
11. Who owns IaC for exchanges/queues/bindings/users/policies on **each cluster**?
12. Who operates TLS, Erlang cookies, Federation links, monitoring, and failover/failback runbooks?

### Situational Recommendations

| Scenario | Recommended architecture | Why |
|---|---|---|
| Single-region e-commerce needing node/AZ fault tolerance | One 3-node cluster + 3-member quorum queues spread across AZs | Shared metadata, intra-region queue Raft replication |
| Enterprise with two distant regions wanting events in both | One cluster per region + exchange Federation or relay | Tolerates WAN cuts, async event routing |
| Migrating from legacy broker/cluster to a new cluster | Two independent clusters + Shovel/Federation per goal + cutover | Avoids mixing incompatible RabbitMQ versions in one cluster |
| Tenant requiring operational isolation / data residency | Dedicated clusters per domain/region + isolated users/vhosts/IaC | Isolates failure domains and policies |
| Shifting batch consumers from Region A to Region B | Queue Federation or Shovel tested for exact semantics | Controlled movement of work backlogs |
| Payments requiring strict single-writer per order across regions | Business-layer ownership/fencing + outbox/relay | Prevents two regions from applying duplicate side effects |

## 25. Self-Check Questions

1. Do three nodes in one cluster guarantee three message copies for every queue?
2. Which metadata is shared inside a RabbitMQ cluster?
3. Can an AMQP client connected to `mq-c` consume a non-exclusive queue whose leader is on `mq-a`?
4. How many members does a three-member quorum queue need to advance consensus operations?
5. Seven-node cluster, three-member quorum queue loses two members: do the remaining four nodes rescue the queue immediately?
6. Why is a load balancer not data replication?
7. Two clusters share exchange `orders.events` and vhost `/`; do messages published to A appear automatically in B?
8. In RabbitMQ 4.3+, what did Khepri replace and what changed regarding partition strategies?
9. Why shouldn't one cluster stretch across an unstable WAN?
10. How does federated exchange differ from federated queue?
11. What does Shovel do with a source queue and target exchange?
12. When Shovel publishes to B successfully yet fails before ACKing the source queue, what can occur?
13. What does a publisher confirm in A guarantee about queues in B?
14. Why shouldn't clients mix endpoints from two independent clusters into one failover connection factory?
15. If a node keeps its AMQP listener up while a queue lacks majority, will publishes to that queue succeed?
16. How does RPO differ from RTO? Does a 1-minute RTO imply RPO=0?
17. During cluster failover, why are `eventId`/idempotency and transactional outboxes required?
18. Does adding a new node to a cluster automatically expand all existing quorum queue memberships?
19. Why can two separate clusters sharing one SAN/TLS secret store still suffer common-mode failures?
20. Under active-active requirements, how do you reduce the risk of two regions mutating the same payment/order?

**Answer hints:** (1) No, classic queues usually hold data on one node; (2) vhosts/exchanges/bindings/users/permissions, queue definitions; (3) yes via inter-node routing; (4) two; (5) not automatically because the queue lacks majority; (6) LB only forwards TCP; (7) no; (8) Khepri/Raft metadata, removing Mnesia and pause_minority/autoheal; (9) metadata/queue consensus needs LAN-like reliability; (10) exchange forwards/copies event flows, queue federation moves per consumer demand; (11) consumes then republishes; (12) duplicates on recovery; (13) broker A accepted it, not B; (14) connects to a different namespace/dataset; (15) no; (16) RPO is acceptable data loss, RTO is recovery time; no; (17) retries/redeliveries and unknown outcomes; (18) no, requires member management/CMR; (19) shared infra/secret SPOF; (20) single-writer ownership, fencing, versioning, and idempotency.

## 26. Takeaways

- **One multi-node cluster = one logical RabbitMQ broker**: metadata is shared, nodes are peers, and **each quorum queue/stream** has its own leader.
- **Replicated metadata does not mean replicated queue data.** Classic queues keep local single-node data; quorum queues/streams have leaders, followers, and majorities.
- **Never stretch one cluster over an unstable WAN.** For multi-region setups, run independent clusters linked by Federation, Shovel, or application relays.
- **Two independent clusters keep separate namespaces, queue data, permissions, ACKs, and Raft groups.** Matching exchange/queue names do not sync data.
- **Quorum majority is per queue's members**; leader loss triggers elections, and in-flight deliveries/publishes may redeliver or become UNKNOWN.
- **RabbitMQ 4.3+ uses Khepri and drops Mnesia partition strategies**; consult version-matched docs before operating.
- **Exchange federation forwards event streams**, **queue federation moves work per consumers**, and **Shovel consumes→republishes**; none of the three is a shared distributed transaction.
- **Cross-cluster failover does not guarantee RPO=0.** You need outboxes, publisher confirms/returns, consumer idempotency, backups/replay, and DR drills.
- Good designs measure **cluster/queue health, member placement, link lag, failover duration, and business correctness**, not merely running node counts.

## References

- [RabbitMQ — Distributed RabbitMQ](https://www.rabbitmq.com/docs/distributed): clustering vs. Federation/Shovel, namespaces, and LAN/WAN expectations.
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): membership, metadata replication, Erlang cookies, node ports, peer discovery, and node lifecycle.
- [RabbitMQ — Clustering and Khepri](https://www.rabbitmq.com/docs/metadata-store/clustering): Raft metadata store, `join_cluster` in RabbitMQ 4.1+.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): RabbitMQ 4.3+ changes, majority, and leader elections during network partitions.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): cluster queue replication, failover, consumer redelivery, and confirms.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): `x-queue-type`, group size, members, leader/followers, and quorum semantics.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): stream replicas, data retention, and replay.
- [RabbitMQ — Stream Client Connections](https://www.rabbitmq.com/docs/stream-connections): data locality and client discovery/load balancer caveats.
- [RabbitMQ — Federation Plugin](https://www.rabbitmq.com/docs/federation): cross-cluster Federation, links, policies/upstreams, and WAN.
- [RabbitMQ — Federated Exchanges](https://www.rabbitmq.com/docs/federated-exchanges): binding-driven exchange forwarding.
- [RabbitMQ — Federated Queues](https://www.rabbitmq.com/docs/federated-queues): consumer-driven work queue movement, distinct from Shovel.
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel): cross-cluster consume/republish, ACK modes, and data movement.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): address lists, automatic recovery, confirms, and limitations.
- [Spring Boot 3.5 — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html): addresses, Spring AMQP, `RabbitTemplate`, and listener configuration.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): HA design, node counts, queue replication, data locality, and operations.
