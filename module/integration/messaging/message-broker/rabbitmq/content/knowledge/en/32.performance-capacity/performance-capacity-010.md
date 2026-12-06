# Distributing Queues, Leaders, and Load Across Nodes in RabbitMQ

## 1. Objectives and Context

This lesson belongs to the **Performance and Capacity** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. In asynchronous messaging systems using exchanges, queues, bindings, routing, Java Client, or Spring AMQP, throughput capacity depends on far more than RabbitMQ node count. You must also account for message paths, queue leader locations, replicas, queue types, publisher confirms, consumer acknowledgements, prefetch, retries, dead-lettering, network, CPU, RAM, and disk.

Suppose you run a three-node RabbitMQ cluster:

- `rabbit@node-a`, `rabbit@node-b`, `rabbit@node-c`, each with identical CPU, RAM, disk, and network.
- The Orders service publishes 15,000 events/second to exchange `shop.events`.
- There are 300 queues: 240 quorum queues and 60 classic queues.
- Producers and consumers connect through a load balancer roughly evenly across A, B, and C.
- An earlier deployment job declared most queues while connected to Node A.
- Dashboards show equal connection counts across all three nodes, yet Node A suffers high CPU, high disk writes, and climbing publisher confirm latency.

**Question:** Why is Node A overloaded when connections are balanced? Should you add nodes, rebalance leaders, change replica membership, or split a hot queue?

Those are four **distinct** operations acting on different constraints. Diagnosing the wrong one can raise cluster cost without improving throughput—or even generate extra replication traffic.

### After This Lesson, You Will Be Able To

1. Distinguish **client entry node**, **queue/stream leader**, **follower/replica**, **cluster metadata**, and **consumer node**.
2. Understand classic queue, quorum queue, and stream placement: what is replicated vs. stored as a single copy.
3. Choose appropriately between `queue_leader_locator=client-local` and `balanced`, and recognize their limits.
4. Distinguish **leader rebalancing** from **changing replica membership** and **adding cluster nodes**.
5. Inspect real cluster state via `rabbitmqctl`, `rabbitmq-queues`, `rabbitmq-streams`, Prometheus, and Management UI.
6. Build a capacity model covering message size, throughput, replication factor, retention/backlog, consumer service time, and peak headroom.
7. Design objective benchmarks instead of guessing from queue counts or average CPU.
8. Identify **hot queues**, skewed leaders, skewed followers, network hops, slow disks, retry storms, and consumer bottlenecks.
9. Write safe load-balancing runbooks that never accidentally break quorum or queue availability.
10. Use Java/Spring AMQP to provision topology cleanly, track confirms/acks, and benchmark performance.

> **Version scope:** Content targets mainly RabbitMQ 4.3+ and notes **AZ-aware quorum queue member placement** introduced in RabbitMQ 4.4. For older releases—especially RabbitMQ 3.x and classic queue mirroring—consult version-specific docs; never apply legacy `ha-mode` mirroring advice to RabbitMQ 4.x.

## 2. Five Distribution Layers: Never Lump Them Together

```mermaid
flowchart TB
    P1["Order Publisher #1"] -->|"AMQP connection"| A["Node A - client entry"]
    P2["Order Publisher #2"] -->|"AMQP connection"| B["Node B - client entry"]
    C["Node C - client entry"] --> CA["Consumer"]
    A -->|"route operations"| QB["Queue Q leader on B"]
    B --> QB
    QB -->|"replicate Raft log"| QA["Queue Q follower on A"]
    QB -->|"replicate Raft log"| QC["Queue Q follower on C"]
    QC -->|"deliver/ack per topology"| CA
    M["Cluster Khepri metadata"] -.-> A
    M -.-> B
    M -.-> C
```

This diagram is a conceptual model. Real deployments are richer, and a single node simultaneously acts as client entry point, leader of Queue X, and follower of Queue Y. With quorum queues, certain deliveries may be served from eligible replicas, while critical state mutations still obey leader/quorum semantics.

### 2.1. Terms Often Confused

| Concept | What It Actually Means | What Balancing It Solves |
| --- | --- | --- |
| **Client connection distribution** | TCP/AMQP connections and channels hitting each node | Socket, TLS, auth, channel/consumer process, and ingress traffic costs |
| **Queue leader distribution** | Node currently serving as leader for each queue or stream | Write coordination, ordering, Raft coordination, and part of routing/delivery |
| **Replica/member placement** | Nodes storing data copies for a quorum queue or stream | Disk/storage footprint, replication traffic, fault tolerance |
| **Consumer placement** | Which nodes host consumer connections and which replicas dispatch | Dispatch latency, inter-node traffic, consumer-side CPU/network |
| **Metadata distribution** | Definitions/vhosts/users/policies and cluster membership | Cluster management/availability, **not** full queue message payloads |
| **Load distribution** | CPU, Erlang schedulers, disk IOPS, fsync latency, RAM, network, queues, confirm/ack rates | Which node is actually bottlenecked—never infer from counts alone |

**Balancing counts does not guarantee balancing work.** One hot queue at 20,000 messages/second outweighs 500 idle cold queues. A node holding many followers still writes data to disk even if it hosts few leaders.

### 2.2. A RabbitMQ Cluster Does Not Auto-Partition Every Queue's Data

- **Classic queue 4.x:** the leader holds the sole queue data copy; peers know the queue definition yet hold no message payload copies.
- **Quorum queue:** a Raft group with a leader and follower members. Each queue has its own membership and majority, commonly defaulting to at most three members when enough nodes exist.
- **Stream:** append-only log with leader/writer and followers; each stream or super-stream partition has its own replica set.
- **Khepri 4.3+:** cluster metadata Raft store, independent of individual quorum queue Raft groups.

Adding a fourth node **does not automatically give every quorum queue a fourth member**. Membership is normally managed explicitly; **Continuous Membership Reconciliation (CMR)** can attempt to backfill missing members when enabled/configured, but never assume every cluster enables it.

## 3. Why Leader Location Affects Throughput

### 3.1. Classic Queue: One Node Holds Message Data

```text
Node A                         Node B
Publisher A --- AMQP --->      classic.queue leader + disk
  |                 inter-node route
  +---------------------------------->

Node C
Consumer C  <--- inter-node delivery --- Node B
```

Even when producers connect to A and consumers connect to C, a classic queue residing on B must still process on B. If B has slow disk I/O or a hot queue, shifting client connections to A/C **does not necessarily improve** that queue's throughput.

Durable classic queues and persistent messages recover when the owning node restarts with its disk intact—they **do not replicate messages to A/C**. `queue_leader_locator` governs initial placement, yet no data follower exists to take over automatically if B loses its disk.

### 3.2. Quorum Queue: Leader Writes, Followers Still Consume Resources

```mermaid
sequenceDiagram
    participant P as Publisher on Node A
    participant L as Queue Q leader on Node B
    participant F1 as Queue Q follower on A
    participant F2 as Queue Q follower on C
    P->>L: Publish operation
    L->>F1: Replicate Raft log
    L->>F2: Replicate Raft log
    F1-->>L: Replication progress
    F2-->>L: Replication progress
    L-->>P: Publisher confirm per queue commit semantics
```

The quorum leader handles Raft state changes and coordinates replication. Followers also spend CPU, network, and disk writing logs and catching up. Thus **rebalancing leaders alone** can trim peak CPU on an overloaded node without **reducing total replicated bytes** or automatically moving followers elsewhere.

In a three-node cluster, a three-member quorum queue **already stores data on all three nodes**. Even if leadership shifts from A to B, all three nodes still bear replication disk footprints for that queue.

### 3.3. Stream: Leaders, Follower Reads, and Data Locality

Stream leaders accept writes and replicate to follower replicas. Under the RabbitMQ Stream Protocol:

- Publishers should connect directly to the stream leader's node to avoid extra inter-node hops.
- Consumers can read from **either leader or follower replicas**, so spreading readers across replicas offloads the leader.
- Stream client libraries perform metadata/topology discovery to connect to the proper node directly.
- A load balancer returning random broker nodes can break locality; if a node hosts no member of the stream, **stream consumers may fail to consume** via that node.
- Super streams split into multiple partitions; **each partition** gets its own leader/replica group, scaling parallelism beyond a single stream.

Never confuse stream protocol connections with AMQP 0-9-1 classic/quorum connections: AMQP operations are routed internally from entry nodes to the appropriate queue leader/replica.

### 3.4. One Hot Queue Cannot "Share CPU Across Nodes" Just by Adding Nodes

Example:

```text
Cluster: nodes A, B, C, D, E
  - 1 quorum queue: payments.hot (3 members on A/B/C)
  - 100 consumers spread across 5 nodes
  - 1 main exchange pushing 25,000 messages/second into payments.hot

Node A is queue leader; B/C are followers.
D/E are only client entrypoints, holding no members of payments.hot.
```

Adding Node F or extra connections on D/E scales socket/caller capacity, yet **never splits a single queue leader into multiple concurrent leaders**.

If a single queue hits a write bottleneck, controlled options include:

1. Tuning message size, publish batching, confirms, consumer latency, and storage/network.
2. Verifying whether the **queue is the bottleneck** or consumers/DB are.
3. Sharding work across **multiple queues/partitions** by hashed business key (`orderId`, `tenantId`) if per-key ordering suffices instead of global ordering.
4. For append-only event logs and replay, considering super streams/partitioned streams.
5. Balancing leaders/replicas of those **new partitions** across nodes.

**Never downgrade a quorum queue to a classic queue just for throughput** if data needs HA: that alters durability and fault tolerance rather than performing a harmless optimization.

## 4. `queue_leader_locator`: Choosing the Leader at Queue Creation

### 4.1. Two Primary Strategies

RabbitMQ provides setting `queue_leader_locator`, policy key `queue-leader-locator`, and optional queue argument `x-queue-leader-locator`.

| Value | Initial Selection | Best Suited When | Important Caveats |
| --- | --- | --- | --- |
| `client-local` | Prefers the node the declaring client is connected to | Short-lived queues or balanced declaring connections | If IaC/provisioning connects only to A, leaders pile up on A |
| `balanced` | Picks the node with fewest queue leaders; falls back to random above large queue counts | Provisioning many queues from unbalanced admin connections | Balances **leader count**, not CPU or byte load; adds network hops |

Per RabbitMQ clustering docs, below roughly **1,000 queues in the cluster** (default threshold), `balanced` tries to pick the node with fewest queues/leaders; above that, it may **pick randomly** to avoid exact-counting overhead. This is a heuristic, **not a real-time CPU or disk IOPS optimizer**.

`client-local` is normally the **default**. If client/provisioning connections arrive evenly via a load balancer, default works well. If Terraform/IaC connects to a single fixed node, setting `balanced` avoids initial skew.

### 4.2. Cluster-Wide Configuration in `rabbitmq.conf`

```ini
# Applies to initial leader selection for newly declared queues.
queue_leader_locator = balanced
```

Node-local config must be rolled out consistently across the cluster via config management. Changing the file **does not immediately move existing leaders** or alter members of existing quorum queues.

### 4.3. Configuration via Policy

```bash
# Lab: applies to queues whose names start with shop.orders.
# Policy change operation: run only with proper approval.
rabbitmqctl set_policy -p /shop \
  orders-leader-placement '^shop\.orders\.' \
  '{"queue-leader-locator":"balanced"}' \
  --apply-to queues

# Verify policy:
rabbitmqctl list_policies -p /shop
```

Policies cleanly target queues by vhost/pattern without hardcoding operational arguments inside applications. A policy **does not guarantee immediate leader movement** on existing queues; check version/queue-type behavior and run leader rebalancing separately if needed.

### 4.4. Specifying via Java Client on Declaration

```java
import com.rabbitmq.client.Channel;
import java.util.HashMap;
import java.util.Map;

Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");
args.put("x-quorum-initial-group-size", 3);
args.put("x-queue-leader-locator", "balanced");

channel.queueDeclare(
    "shop.orders.priority",
    true,  // durable
    false, // exclusive
    false, // autoDelete
    args
);
```

This assumes an open `channel`. `x-queue-leader-locator` is optional; RabbitMQ docs favor policies/config because applications generally **should not hardcode ops placement choices in code**. Queue type is immutable at declaration and cannot be changed in place by redeclaring.

### 4.5. Spring AMQP Declaring Quorum and Leader Locator

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class QueuePlacementConfiguration {

    @Bean
    Queue ordersCriticalQueue() {
        return QueueBuilder
            .durable("shop.orders.critical")
            .quorum()
            .withArgument("x-quorum-initial-group-size", 3)
            // Suitable for lab; prefer operational policies in production.
            .withArgument("x-queue-leader-locator", "balanced")
            .build();
    }
}
```

A `Queue` bean describes topology while `RabbitAdmin` declares it on startup. If runtime apps use read-only consumer accounts, pre-provision queues via IaC rather than granting `configure=.*` to runtime users just so Spring can auto-declare.

### 4.6. Raft Leader Election Does Not Strictly Obey Initial Hints Forever

For quorum queues and streams, `queue_leader_locator` is an **initial placement hint**; Raft leader election has non-deterministic timing. Members are placed on suggested nodes where possible, yet the eventual leader can shift, especially after restarts or failovers.

**Never write tests asserting "the leader must always be Node B".** Assert average balance, majority health, workload metrics, and SLAs instead.

### 4.7. Deprecated Settings to Avoid

`queue_master_locator`, `queue-master-locator`, and `x-queue-master-locator` are legacy classic-queue settings that are now **deprecated**. In RabbitMQ 4.x, never use `ha-mode`/`ha-sync-mode` to mirror classic queues; classic queue mirroring has been removed.

## 5. Member Placement: Who Stores Data and Survives Node Failures?

### 5.1. Quorum Queue Group Size Does Not Equal Cluster Size

Suppose a five-node cluster A/B/C/D/E:

```text
Quorum queue Q1 -> A B C (leader A, followers B/C)
Quorum queue Q2 -> B D E (leader E, followers B/D)
Quorum queue Q3 -> A C D (leader D, followers A/C)

Each queue has 3 members, majority=2.
Node E holds Q2's member yet zero message copies for Q1 or Q3.
```

**A five-node cluster does not mean every queue has five replicas.** With three members, a queue tolerates **one** member failure. Five members tolerate two failures at higher disk, network, and consensus cost.

| Queue Replica Group Size | Majority | Max Tolerable Losses | Notes |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | Zero HA despite quorum queue type |
| 2 | 2 | 0 | Zero fault-tolerance gain over 1 |
| 3 | 2 | 1 | Common practical choice |
| 4 | 3 | 1 | Higher overhead without beating 3 in fault tolerance |
| 5 | 3 | 2 | Used when SLAs/failure domains demand it |

Formula: `majority(N) = floor(N/2) + 1`. Count **queue members**, not total cluster nodes.

### 5.2. Adding a Node Does Not Auto-Assign Members

`rabbitmqctl join_cluster` joins a node to cluster metadata. It **does not automatically copy existing quorum queues and streams** onto the new node. Adjust quorum membership via `rabbitmq-queues`; streams use their own CLI.

```bash
# Read-only:
rabbitmq-queues quorum_status --vhost /shop shop.orders.critical

# WRITE OPERATIONS — lab or approved change window only:
rabbitmq-queues add_member -p /shop \
  shop.orders.critical rabbit@node-d

rabbitmq-queues delete_member -p /shop \
  shop.orders.critical rabbit@node-a

# Add members across multiple quorum queues via selectors:
rabbitmq-queues grow rabbit@node-d all \
  --vhost-pattern '^/shop$' \
  --queue-pattern '^shop\.orders\.'
```

An **active majority** is required to change membership. After `add_member`, the new replica must sync logs before being considered healthy. Never remove an old member while the new one is still lagging, and never expand 3 → 4 just because a node looks idle without weighing overhead and quorum math.

`grow` syntax above is illustrative; verify exact vhost regexes and CLI flags on your release, and avoid blindly applying it to every production queue.

### 5.3. Continuous Membership Reconciliation (CMR)

RabbitMQ offers **Continuous Membership Reconciliation**, where leaders periodically compare current membership against target group size and try to add missing members on eligible nodes.

**Do not mistake CMR for a cluster-wide auto load balancer:**

- It adds members when **replica count drops below target**, rather than migrating healthy replicas whenever CPU skews.
- It does not handle every decommission scale-down automatically.
- Verify configuration/version support and monitor status to know whether it is active.
- Does not apply identically to streams; stream replicas have dedicated management tooling.

### 5.4. AZ-Aware Placement Starting in RabbitMQ 4.4

Before RabbitMQ 4.4, default replica placement could assign members **without AZ awareness**. On a five-node cluster (two in AZ1, two in AZ2, one in AZ3), picking three members might put two in AZ1: losing AZ1 leaves the queue at 1/3 (no majority).

RabbitMQ 4.4 introduces **AZ-aware quorum queue member placement** via node tags:

```ini
# Set each node's az value to match infrastructure:
node_tags.az = az1

# Apply the same tag key across nodes:
quorum_queue.member_placement_tag = az
```

On AZ2 nodes change `az1` to `az2`, and on AZ3 nodes to `az3`. When supported/configured, RabbitMQ spreads members across tag values to maximize AZ resilience. Policy key `member-placement-tag` and queue argument `x-member-placement-tag` are also supported.

**Important:**

- AZ-aware placement governs **member selection at declaration**; it does not auto-migrate legacy replicas.
- Misconfigured tags or nodes sharing a physical failure domain defeat the fault tolerance.
- Inspect AZ info via `rabbitmq-queues quorum_status` on supported releases.
- Do not copy 4.4 settings onto 4.3 clusters without checking version compatibility.
- Three members on three separate VMs **do not survive AZ loss** if all three VMs sit in the same AZ.

### 5.5. Separate Stream Replica Management

```bash
# Read-only:
rabbitmq-streams stream_status -p /shop shop.audit.stream

# WRITE OPERATIONS — follow runbook/version docs:
rabbitmq-streams add_replica -p /shop \
  shop.audit.stream rabbit@node-d

rabbitmq-streams delete_replica -p /shop \
  shop.audit.stream rabbit@node-a
```

Streams use `x-initial-cluster-size` on declaration, with append-only/retention storage and I/O profiles distinct from quorum work queues. Never run `rabbitmq-queues add_member` on a stream; use `rabbitmq-streams`.

## 6. Rebalancing Leaders: Shifting Roles Without Copying Data

### 6.1. Why Do Leaders Skew?

- A provisioning job declared 200 queues while connected to Node A under `client-local`.
- Nodes B/C were offline when queues were created.
- Past Raft elections temporarily concentrated leaders on one node.
- After rolling upgrades, nodes returned healthy while leaders stayed concentrated.
- Scaling out Nodes D/E did not move existing queue leaders onto them.
- Queue/stream members reside on a narrow subset of nodes, leaving other nodes with no eligible leader candidates.

### 6.2. `rabbitmq-queues rebalance`

```bash
# WRITE OPERATIONS: lab/change-window only,
# rebalance quorum queue leaders:
rabbitmq-queues rebalance quorum

# Scope by vhost/queue pattern to shrink blast radius:
rabbitmq-queues rebalance quorum \
  --vhost-pattern '^/shop$' \
  --queue-pattern '^shop\.orders\.'

# Other queue types supported by CLI:
rabbitmq-queues rebalance all
rabbitmq-queues rebalance stream
rabbitmq-queues rebalance classic
```

**Leader rebalancing never adds new members to quorum queues/streams.** If Queue Q has replicas only on A/B/C, rebalancing cannot put Q's leader on Node D until D becomes a member of Q.

`rebalance classic` carries very different semantics/disruption from `rebalance quorum`: because classic queues lack replicated followers, moving them touches availability and data locality—check release docs and impact before running. Never assume every queue type shares Raft's clean leader handoff.

### 6.3. Before/After Comparison Must Go Beyond Leader Counts

| Metric | Before | After | Notes |
| --- | ---: | ---: | --- |
| Quorum leader count on A | 160 | 85 | More balanced numerically |
| On B | 40 | 78 | B assumes more leaders |
| On C | 40 | 77 | C assumes more leaders |
| A CPU p95 | 90% | 75% | Possible improvement; measure under real load |
| A disk write throughput | 180 MB/s | 160 MB/s | Followers still write, so drops are modest |
| Confirm p95 | 300 ms | 120 ms | Purely hypothetical benchmark outcome |
| Business throughput | 8,000/s | 9,200/s | Measure end-to-end rather than guessing from counts |

All figures above are **strictly illustrative**. In reality, CPU may **not drop** if Node A still hosts follower members for all hot queues, or if one giant queue remains led by A after rebalancing.

### 6.4. Safe Pre-Rebalance Procedure

1. Determine whether the hot node suffers from CPU/disk/network saturation or merely high connection counts.
2. Verify cluster/quorum/stream health; never rebalance while lacking majority or under unresolved disk alarms.
3. Baseline leader counts **plus** hot queue throughput/bytes, confirm latency, Ready/Unacked, and client errors.
4. Inspect replica membership: do target nodes actually host members eligible to take leadership?
5. Scope via vhost/queue patterns rather than jumping straight to `rebalance all`.
6. Avoid running rolling restarts, CMR/grow/shrink, or consumer scaling simultaneously.
7. Execute inside a change window with a rollback plan, canarying a subset first if possible.
8. Watch elections, producer confirms, consumer reconnects/redeliveries, and queue latencies.
9. Let metrics stabilize; compare before/after under matching traffic profiles.
10. If hot spots persist, partition workloads or scale storage/capacity instead of repeatedly rebalancing.

**Never run commands solely to force "identical leader counts per node".** Optimize for SLOs, headroom, and fault tolerance.

## 7. Client Connection Distribution Differs from Leader Distribution

### 7.1. AMQP 0-9-1 Clients Can Connect to Any Node

RabbitMQ lets AMQP clients connect to one node and access queues whose leaders live on peers, forwarding operations over the inter-node network. That enables load balancing across client connections at the cost of **extra network hops and Erlang routing**.

Example:

```text
Publisher -> LB -> Node C
                |
                +--> Node A: queue Q leader
                               |
                               +--> Node B/C: Q followers
```

Knowing leader locality can trim hops, yet never pin fixed node affinity as a single point of failure when HA is required. Once Q's leader fails over to another node, hardcoded affinity becomes remote routing anyway.

### 7.2. A Load Balancer Does Not Rebalance Queue Leaders

A round-robin LB spreads **client connections**—it never calls `rabbitmq-queues rebalance`, never moves queue processes, and never alters replica sets. If an IaC job bypasses the LB using one fixed hostname, queue leaders will still skew.

To reduce skew:

- Use `queue_leader_locator=balanced` for eligible queues.
- Supply multi-endpoint lists or load balancers for client connections.
- Consider pinning latency-sensitive clients near queue leaders **only with proper failover fallback**.
- Ensure DNS/node names/TLS SANs support reconnecting to peer nodes.
- Benchmark inter-node network and CPU when cross-node deliveries rise.

### 7.3. Multiple Spring Boot `addresses` Is Not Sharding

```yaml
spring:
  rabbitmq:
    addresses: rabbit-a.internal:5671,rabbit-b.internal:5671,rabbit-c.internal:5671
    virtual-host: /shop
    ssl:
      enabled: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 8
        prefetch: 32
```

`addresses` gives Spring Boot failover/connection endpoints. **It does not create three queue shards**, move queue leaders, or partition streams. Listener concurrency raises parallel consumers/in-flight processing, yet if the queue leader/disk/DB bottlenecks, raising concurrency will not lift throughput.

In production, keep least-privilege service credentials, AMQPS verification, publisher confirms, and consumer ACKs/idempotency. Never scale consumers to mask missing publisher routing or confirm failures.

### 7.4. Exclusive and Temporary Queues

`exclusive` queues (usually auto-delete/server-named) bind to the declaring client connection and are placed **client-locally** regardless of `queue_leader_locator`. Their lifecycle differs from long-lived durable/quorum queues; do not expect policy changes to rebalance exclusive queues.

Excessive temporary queues generate metadata churn and CPU load, particularly during reconnect storms. Prefer RPC Direct Reply-To or reusable reply queues rather than unbounded temporary queues.

## 8. Measuring Actual Load Before Moving Queues

### 8.1. What to Pull from RabbitMQ CLI

Commands below are **read-only** unless explicitly noted elsewhere. Run with proper administrative rights:

```bash
# Inspect cluster membership and online nodes.
rabbitmq-diagnostics cluster_status

# Queue counts/types/backlogs/consumer states per vhost.
rabbitmqctl list_queues -p /shop \
  name type durable messages_ready messages_unacknowledged consumers state

# List queues whose LEADER resides on the queried node:
rabbitmqctl -n rabbit@node-a list_queues -p /shop --local \
  name type messages_ready messages_unacknowledged consumers

# Check whether a node can enter maintenance without breaking quorum.
rabbitmq-diagnostics -n rabbit@node-a \
  check_if_node_is_quorum_critical

# Detailed Raft members/leader and health of a quorum queue:
rabbitmq-queues quorum_status -p /shop shop.orders.critical

# Stream leader/replicas/catch-up:
rabbitmq-streams stream_status -p /shop shop.audit.stream

# Client connections terminating on the inspected node:
rabbitmqctl -n rabbit@node-a list_connections \
  name peer_host user state
```

**Notes:**

- `list_queues --local` filters by **queue leader location**, omitting follower replicas on that node. Count followers via `quorum_status`/`stream_status` or management metrics.
- `messages_ready` excludes `messages_unacknowledged`; both represent backlog.
- `quorum_status`/`stream_status` prove actual per-object membership and leader.
- `check_if_node_is_quorum_critical` assesses quorum safety—it **does not prove** a classic queue on that node has a standby replica.
- Target the intended node via `-n`; outputs depend on permissions, cluster health, and version.
- Build summary tables by aggregating read-only outputs from every node, rather than extrapolating from Node A's local listing to B/C.

### 8.2. Management Dashboards Help, Yet Are Incomplete

RabbitMQ Management UI/HTTP API exposes queues, leaders/nodes, policies, consumers, and rates. Still:

- Per-node queue/leader counts show only **numerical skew**.
- If 2–3 hot queues carry most traffic, a tiny handful of leaders can drive most CPU/disk/network.
- **VM-average CPU charts** can hide one saturated Erlang scheduler/process.
- Shrinking queue depth can result from NACK/requeue or TTL/retention rather than business success.
- A quorum queue led by B still drives disk writes and network on followers A and C.

To spot hot queues, measure **rates (msg/s, bytes/s), message sizes, consumer ack latency, disk read/write, and resource alarms**—never queue counts alone.

### 8.3. Prometheus: Per-Node and Per-Queue Broker Metrics

The `rabbitmq_prometheus` plugin normally exposes `/metrics` on port `15692`. At scale, prefer `/metrics/detailed` filtered to specific families:

```bash
# Read-only; protect port via network policy/firewall:
curl --fail --silent --show-error \
  'http://rabbit-a.internal:15692/metrics'

# Scoped queue metrics by vhost and family:
curl --fail --silent --show-error \
  'http://rabbit-a.internal:15692/metrics/detailed?vhost=/shop&family=queue_coarse_metrics&family=queue_consumer_count&family=queue_delivery_metrics'
```

Some environments require URL-encoding the vhost in query parameters. `/metrics/detailed` supports `family`, `vhost`, and a regex `queue` filter. Avoid collecting full per-object metrics across tens of thousands of queues or the exporter/Prometheus itself can bottleneck.

Commonly documented RabbitMQ Prometheus metrics:

| Metric / Family | Inspect By | Meaning |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Queue and node | Ready backlog |
| `rabbitmq_detailed_queue_messages_unacked` | Queue and node | Unacked deliveries |
| `rabbitmq_detailed_queue_messages` | Queue and node | Total queue depth |
| `rabbitmq_detailed_queue_process_reductions_total` | Queue leader/process | Erlang reductions, a proxy for logical CPU activity |
| `queue_delivery_metrics` | Queue | Delivery/ack/redelivery counters |
| `node_metrics`, `node_persister_metrics` | Node | Memory/process limits, file descriptors, I/O |
| Node exporter system metrics | Node | CPU, disks, filesystem bytes, network throughput |
| `rabbitmq_detailed_queue_consumers` or `queue_consumer_count` family | Queue | Consumer registrations |

**Verify exact series names and labels** from your exporter: prefixes differ between `/metrics` (`rabbitmq_`) and `/metrics/detailed` (`rabbitmq_detailed_`). Never sum the same logical queue multiple times across scraped nodes/replicas; understand metric ownership and deduplication rules before aggregating.

### 8.4. Balanced on Paper, Skewed in Resource Usage

Suppose three nodes each hold 80 quorum queue leaders:

| Illustrative Metric | Node A | Node B | Node C |
| --- | ---: | ---: | ---: |
| Leader count | 80 | 80 | 80 |
| Heavy-traffic hot leaders | 10 | 1 | 0 |
| CPU p95 | 92% | 48% | 45% |
| Disk write (MB/s) | 190 | 110 | 105 |
| Erlang scheduler run queue | 12 | 2 | 2 |
| Publisher confirm p95 (ms) | 280 | 50 | 52 |

**Do not conclude** "leaders are balanced so Node A must have an OS bug." Check which 10 hot queues sit on A, follower placement and data locality, message sizes, persistent writes, GC, compaction, I/O queues, and inter-node traffic. Moving a few **hot leaders** can help, whereas if traffic concentrates in **one single queue**, partitioning is required.

### 8.5. Distinguishing Follower Disk Pressure from Leader Pressure

A node hosting many quorum followers can still exhibit:

- Very high disk write throughput despite hosting few queue leaders.
- Low free disk from backlogs/retention and Raft log/segment footprints.
- Temporary network receive / disk write spikes during replica catch-up after rejoining.
- Slow publisher confirms if slow followers stall quorum commits.
- Memory/disk alarms blocking publishers even with few client connections.

If Node A hits disk pressure from holding many followers, **moving leaders to B/C will not reduce follower count on A**. Review capacity/retention, adjust member placement, or upgrade storage while maintaining quorum throughout.

## 9. Capacity Model: Sizing by Bytes and Peak Load

### 9.1. Minimum Variables

Definitions:

- `λ`: messages/second published into the workload.
- `S`: average payload size (bytes); also track p95/p99 sizes.
- `F`: queue/stream replica count (1 classic, commonly 3 quorum).
- `R`: planned retention/backlog window in seconds.
- `P`: partitions/queues splitting the workload, if sharded.
- `μ`: real processing throughput per consumer (messages/second).
- `C`: concurrent consumer instances/threads.
- `H`: target headroom (e.g., 30%, must be validated).
- `A`: destination queues matched per exchange publish (fanout amplification).

**Formulas below are early estimates**, never substitutes for benchmarks. RabbitMQ stores metadata, indexes, Raft logs, segments, timestamps, `x-death`, and overhead; write amplification and compaction vary across classic, quorum, and stream.

### 9.2. Estimating Ingress and Replication Bandwidth

For **one target queue**:

\[
B_{\mathrm{ingress}} \approx \lambda S
\]

With a replicated queue of `F` members, an ideal lower bound on total payload bytes **written across all replicas** is:

\[
B_{\mathrm{replicated\ storage}} \gtrsim F\lambda S
\]

And outbound payload from the leader to `F-1` followers has an ideal lower bound:

\[
B_{\mathrm{leader\ outbound}} \gtrsim (F-1)\lambda S
\]

These are **not exact network formulas**: Raft, TCP, TLS, AMQP, compaction, retries, writes, and compression/batching add overhead or alter real traffic profiles.

**Example:** 10,000 messages/second × 2 kB/message (2,000 bytes decimal):

- Payload ingress ≈ **20 MB/s**.
- 3-replica quorum queue ⇒ total written payload ≈ **60 MB/s** across replicas, *before* overhead.
- Leader transmits at least ~**40 MB/s** of payload to two followers, *before* protocol overhead.
- If the event fans out to **two** such quorum queues, copies and I/O scale accordingly—never treat exchange fanout as free.

### 9.3. Estimating Backlog Capacity

If consumers stop for one hour while producers keep sending at the rate above:

\[
D_{\mathrm{logical}} \approx \lambda S R
\]

With `λ=10,000/s`, `S=2,000 bytes`, `R=3,600s`:

- Logical payload backlog ≈ **72 GB** for one queue.
- Across three replicas, aggregate payload ≈ **216 GB** across the replica group.
- Excludes log segments, per-message overhead, indexes, reclaim lag, disk safety margin, WAL/compaction, DLQs, and other queues.
- **Never** divide 216 GB across five cluster nodes if the queue only sits on A/B/C; D and E store none of that queue's data.

With 100 GB free disk per node, a 72 GB/replica backlog is **not necessarily safe** once overhead and disk watermarks apply. Budget safety margins per node disk, never from cluster totals alone.

### 9.4. Estimating Consumer Capacity

Under the simple assumption of independent consumers averaging `T` seconds/message:

\[
\mu \approx \frac{1}{T},\quad
\mathrm{service\ capacity} \approx C\mu
\]

For T=50ms ⇒ one consumer ideally handles ~20 msg/s. With C=100 consumers ⇒ 2,000 msg/s ideal; at 2,500 msg/s ingress, backlog grows at least ~500 msg/s before I/O, DB locks, and batching.

Requiring 30% headroom (running below ~70% measured capacity):

\[
C_{\mathrm{planned}} \gtrsim \frac{\lambda T}{0.7}
\]

At λ=2,500/s and T=0.05s, the ideal model needs at least `ceil(178.6) = 179` concurrent consumer slots. In practice, CPU, DB pools, connection limits, and queue throughput may cap sooner. **Never raise consumer concurrency straight to 179 without benchmarking.**

### 9.5. Little's Law Explains Unacked Counts

In near-steady state:

\[
L = \lambda W
\]

Where `L` is mean items inside a stage, `λ` is stage throughput, and `W` is mean residence time in that stage.

At 1,000 messages/s with 0.2 seconds mean consumer in-flight time, expect ~**200 in-flight deliveries** on average. If Unacked stays stuck at 10,000, inspect excessive prefetch, slow DBs, hung consumers, broken manual ACKs, or network recovery issues.

Little's Law holds for steady systems with consistent boundaries. Never apply it directly during an active outage and treat the number as a hard capacity limit.

### 9.6. Planning N-1 Node-Loss Headroom

In a three-node cluster designed to tolerate one node failure, **two surviving nodes must carry critical workloads**:

- Quorum groups must preserve majority.
- Leaders from the failed node fail over to survivors, concentrating CPU/disk/network.
- Clients reconnect, adding TLS/connection/channel spikes.
- Rejoining followers later catch up, temporarily raising I/O.
- Any classic queue led by the lost node becomes unavailable even with 2/3 peers up.

A cluster idling at **90% CPU across all three nodes** cannot reliably meet SLOs when one node fails. Size headroom for **N-1 capacity**, not healthy traffic alone.

## 10. Partitioning and Sharding When One Hot Queue Hits Its Ceiling

### 10.1. One Queue Leader Is a Processing Boundary

A queue/stream partition has one leader coordinating writes. Adding cluster nodes never lets one logical queue spin up multiple concurrent write leaders. Once a hot leader or disk/consensus path saturates, **add logical partitions/queues** when business semantics allow.

```mermaid
flowchart LR
    P["Publisher"] --> HASH["Partition key = stable hash(orderId) mod P"]
    HASH --> Q0["orders.p0 -> leader A"]
    HASH --> Q1["orders.p1 -> leader B"]
    HASH --> Q2["orders.p2 -> leader C"]
    Q0 --> C0["Consumers group p0"]
    Q1 --> C1["Consumers group p1"]
    Q2 --> C2["Consumers group p2"]
```

For classic/quorum queues, applications or exchanges/bindings route messages into `orders.p0`...`orders.pN`. For RabbitMQ Streams, use **super streams** to partition by key.

### 10.2. Ordering and Duplicate Trade-Offs

| Choice | Benefit | Cost |
| --- | --- | --- |
| Single queue | Simpler per-queue ordering | Single leader write path; can run hot |
| N queues by `orderId` hash | Spreads leaders, scales workers | Ordering holds only per key/partition; key rebalancing is hard |
| N queues round-robin/random | Even spread across partitions | Breaks per-entity ordering |
| Super stream | Partitioned logs with key-based retention/replay | Requires stream protocol clients and partition offset management |
| N queues via fanout | Delivers copies to multiple services | **Never** reduces total load; multiplies writes |
| One queue with many consumers | Parallelizes consumer logic | Adds zero extra queue leaders; prefetch/DB can bottleneck |

**When scaling partitions from P to P'**, `hash(key) mod P` remaps keys and can break ordering without a cutover plan. Use consistent hashing or versioned routing/migration matching business constraints.

### 10.3. Size Partition Count from Benchmarks, Not CPU Count

Suppose production-like testing shows one hot quorum queue sustains **1,000 messages/s** within target p95 at replication factor 3. To serve 10,000 msg/s total with 30% headroom:

\[
P_{\mathrm{planned}}\geq
\left\lceil \frac{10,000}{1,000\times 0.7}\right\rceil
=15
\]

This is an **initial partition estimate**, not a guarantee that 15 queues hit 10,000/s. Partitions may share disks/networks, follower nodes, DB bottlenecks, or skewed keys. Benchmark the whole cluster, checking p95 and N-1 behavior.

### 10.4. A Hot Key Stays Hot Even After Sharding

If 60% of events carry `tenantId=VIP`, hashing by `tenantId` dumps 60% into **one partition**. You should:

- Inspect key distributions and top-K hot keys (preserving privacy—never log raw tenant IDs).
- Pick a finer partition key—e.g., `orderId` instead of `tenantId`—when business ordering permits.
- Isolate ultra-hot tenants onto dedicated queues/streams with explicit owners.
- Apply rate limiting/fairness so one tenant cannot starve shared worker pools.
- Never leak tenant data in routing keys or violate tenant isolation boundaries.

## 11. Designing Comparable Benchmarks

### 11.1. Three Distinct Questions

1. **Producer ceiling:** how many publishes/s can the broker confirm given target persistence/replication?
2. **Consumer ceiling:** how many messages/s can listeners process and ack while DB/HTTP dependencies meet SLOs?
3. **End-to-end sustainable throughput:** with ingress and egress running together, at what rate does backlog stay flat with p95/p99 and errors within target?

Measuring producers alone inflates backlogs/disk; measuring consumers alone on a pre-filled queue omits live replication and confirm overhead. Evaluate all three perspectives.

### 11.2. Keeping Conditions Equivalent

| Variable | Hold Fixed During A/B Tests | Why |
| --- | --- | --- |
| RabbitMQ/Erlang version | Exact release | Raft/queue semantics vary across releases |
| Queue type | Isolate classic vs. quorum vs. stream | Durability and replica costs differ |
| Replication factor | Planned 1/3/5 | Changes disk/network and fault tolerance |
| Message size distribution | Mean and p95/p99, not just one fixed byte size | Large payloads alter throughput |
| Durable/persistent + confirms | Match production | Never extrapolate fire-and-forget to confirmed traffic |
| Listener ack/prefetch | Match production; vary one at a time | Affects in-flight/latency/backpressure |
| Consumer workload | Real DB/HTTP or realistic profile stubs | DB may be the real bottleneck |
| Client entry distribution | LB vs. direct hosts, same TLS config | Network hops/locality |
| Queue/partition count | Test sweep P=1/3/9/15 | Spot scaling gains and diminishing returns |
| Leader/member locations | Record explicitly before each run | Avoid comparing differing placements |
| Resource limits | CPU, memory, disk, NIC, network latency | Pinpoints true saturation |
| Duration/warm-up | Long enough for steady state, compaction/retention | Avoids burst/OS cache artifacts |

### 11.3. Sample Benchmark Matrix

| Scenario | Queue Distribution | What to Measure |
| --- | --- | --- |
| B01 | 1 quorum queue, 3 members | Single-leader baseline |
| B02 | 30 quorum queues, balanced leaders | Aggregate throughput and headroom |
| B03 | 30 quorum queues, all leaders on Node A | Impact of leader skew |
| B04 | B02 + each producer connects to leader node | Network locality vs. failover strategy |
| B05 | B02 + round-robin LB | Cross-node hop overhead |
| B06 | B02 + 4× message size | I/O and network sensitivity |
| B07 | B02 + group size 5 | Replication overhead vs. N-1/N-2 benefit |
| B08 | B02 + Node A offline | Failover / N-1 capacity |
| B09 | B02 + follower catch-up | Network/disk repair load |
| B10 | B02 + elevated DB latency | Consumer bottleneck and Unacked |
| B11 | B02 + retry storm | Retry/DLX/requeue amplification |
| B12 | 1 stream vs. super stream P=6 | Stream partition scaling/data locality |
| B13 | B02 + changed placement at equal leader counts | Hotness skew |
| B14 | B02 + active CMR/`grow`/`add_member` | Membership reconfiguration overhead |

**Run fault injections strictly in test clusters.** Never pull disks or partition networks in production just for benchmark charts.

### 11.4. Test Artifacts to Record

```text
Run ID: B02-2026-11-28
RabbitMQ version: 4.x (record exact patch)
Cluster: 3 nodes / hardware / zones
Queue type: quorum; members=3
Queues: 30; leaders A=10 B=10 C=10
Publishers: 12; consumers: 60
Payload: mean=2kB, p95=5kB
Publisher confirms: enabled (track nack/return/UNKNOWN)
Consumer acks: after DB commit
Input rate: ... msg/s
Acked business rate: ... unique events/s
Confirm p50/p95/p99: ...
End-to-end event age p95/p99: ...
Disk write MB/s per node: ...
CPU p95 per node: ...
Network bytes/s and inter-node traffic: ...
Ready/Unacked/DLQ, retry, redelivery: ...
Peak disk and RAM: ...
SLO pass/fail: ...
```

Never treat template values here as completed runs. Populate every `...` strictly from real measurements.

### 11.5. Prove the Bottleneck Before Optimizing

- High leader-node CPU while followers/disk/network have headroom → rebalance hot leaders or shard.
- High disk latency on followers → moving/adding leaders won't fix storage; raise IOPS or review backlog/retention and replica placement.
- High end-to-end latency while RabbitMQ queues stay healthy → consumer DB/network is likely the bottleneck.
- Huge connection counts with few queues → balance client ingress and tune channels/heartbeats/TLS.
- High confirm latency despite balanced queue counts → inspect quorum members, fsync/storage latency, catch-up replication, and network.
- Growing queue depth with high retries/redeliveries → fix business errors and retry/DLX policies before adding nodes.

## 12. Runbook: Safely Rebalancing Leaders and Members

### 12.1. Decision Tree Before Running Commands

```mermaid
flowchart TD
    START["One node CPU/disk/network high"] --> P{"What is imbalanced?"}
    P -- "Connections/channels" --> C["Adjust LB/client endpoints and connection pools"]
    P -- "Leader count / hot leaders" --> L{"Do target nodes hold queue members?"}
    L -- Yes --> RB["Canary rebalance leader subset"]
    L -- No --> MEM["Evaluate grow/add_member/placement and quorum"]
    P -- "Follower disk/replica skew" --> MEM
    P -- "Single hot queue" --> PART["Design partitioning/super stream and ordering"]
    P -- "Consumer DB/HTTP bottleneck" --> APP["Optimize dependencies/prefetch/concurrency"]
    P -- "Disk/network out of headroom" --> RES["Scale storage/network capacity, review retention"]
    RB --> V["Measure SLA + quorum + confirms + redeliveries"]
    MEM --> V
    PART --> V
    APP --> V
    RES --> V
    C --> V
```

Never treat `rebalance all` as a blanket fix for every symptom.

### 12.2. Gate 0 — Preflight

1. Record cluster/node versions, expected nodes, vhosts, queue types, and leaders.
2. Check `rabbitmq-diagnostics cluster_status`, network health, and disk/memory alarms.
3. For every quorum queue/stream in scope, verify **online majority** and synced followers.
4. Run `rabbitmq-diagnostics check_if_node_is_quorum_critical` before any node-stopping operations.
5. Baseline CPU, IOPS, network bytes/s, leader counts, member counts, confirm p95, Ready/Unacked, and app SLOs.
6. Confirm **no concurrent maintenance, upgrades, or rebalances** are running.
7. Define a canary vhost/queue pattern and abort criteria on NACKs/timeouts/quorum loss.
8. Ensure producers track confirms/mandatory returns and consumers use ACKs/idempotency; never run disk-filling benchmarks in production.
9. Verify change authorization and stakeholder notifications.
10. Never convert `classic↔quorum↔stream` in place as a load-balancing trick; queue-type migration is a separate project.

### 12.3. Gate 1 — Rebalance a Subset of Leaders

```bash
# SAMPLE CHANGE—run only once preflight gates pass:
rabbitmq-queues rebalance quorum \
  --vhost-pattern '^/shop$' \
  --queue-pattern '^shop\.orders\.'

# Afterward: read-only per-queue verification.
rabbitmq-queues quorum_status -p /shop shop.orders.critical
rabbitmq-diagnostics cluster_status
```

Monitor:

- Leader locations before/after, and hot leaders per node.
- Brief elections/unavailability, consumer redeliveries, and confirm timeouts.
- Zero unexpected NACKs/returns or abnormal Ready/Unacked growth.
- Whether CPU/disk/network p95 shift under the **same workload profile**.
- SLO compliance and zero disk/memory alarms.

If leader counts balance without CPU dropping, inspect follower pressure or a single hot queue.

### 12.4. Gate 2 — Replacing Replica Members When Truly Needed

Runbook to decommission Node A on Queue Q (`A/B/C`) onto replacement Node D:

1. Verify Q is `3/3` healthy beforehand.
2. **Add** D via `rabbitmq-queues add_member` per release documentation.
3. Wait for D to sync logs/replica state; never delete A while D is still catching up.
4. At group size 4, majority=3; keep enough members online throughout.
5. **Remove** A via `rabbitmq-queues delete_member` per plan.
6. Verify Q returns to `B/C/D` with `2/3` majority, healthy leader, and flowing confirms.
7. Repeat selectively for affected queues rather than blindly iterating the entire cluster.
8. Decommission Node A only once no critical state/replicas/streams remain.

**Exact steps vary by API, release, availability, and failure state.** Membership changes require Raft consensus so **majority must be online**; if a queue has already lost quorum, do not expect `add_member` alone to fix it without recovering prior members.

### 12.5. Gate 3 — Post-Change Verification

| Gate | Action on Failure |
| --- | --- |
| New leader actively serving | Halt changes; check queue status, elections, logs |
| Majority of members online | Restore replicas/network before proceeding |
| Confirm latency within error budget | Throttle load/changes; inspect Raft, disk, network |
| Consumer redeliveries/DB side effects controlled | Inspect ACKs, retries, idempotency |
| Storage free > watermark/headroom | Stop replica growth; expand disks/review retention |
| CPU/run queue/network p95 improved or steady | Investigate hot queues or follower bottlenecks |
| App event SLA unaffected | Execute rollback plan; never "rebalance again hoping for luck" |

To roll back a leader rebalance, there is no guaranteed "restore exact prior leader" button because Raft elections have randomness. Rollback aims to **restore SLOs and quorums**, not force a leader onto a specific node via risky commands.

## 13. Coordinating Spring AMQP: Concurrency, Prefetch, and Routing

### 13.1. Container Concurrency Does Not Alter Queue Membership

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderListenerTuning {

    @Bean
    SimpleRabbitListenerContainerFactory orderListenerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory f =
            new SimpleRabbitListenerContainerFactory();

        f.setConnectionFactory(connectionFactory);
        f.setConcurrentConsumers(4);
        f.setMaxConcurrentConsumers(8);
        f.setPrefetchCount(32);
        return f;
    }
}
```

`concurrentConsumers` increases Simple container consumer subscriptions/worker threads; `prefetchCount` caps unacked deliveries per RabbitMQ consumer/channel semantics. Neither **creates extra queue replicas** nor splits one queue leader into multiple leaders.

**Choose prefetch carefully:**

- Too low bottlenecks consumer throughput on network RTT.
- Too high piles up Unacked messages, eats RAM, and triggers massive redeliveries on consumer crashes.
- RabbitMQ quorum queues enforce prefetch caps to protect Raft logs—never try to set it unboundedly high.
- With Spring `AcknowledgeMode.AUTO`, the container ACKs after listener completion per config; never confuse it with broker `autoAck=true`.
- DB connection pools, CPU, and downstream HTTP concurrency are often the real limits; size consumers within them.

### 13.2. One Listener Reading Multiple Shard Queues

Example with three pre-provisioned shards:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ShardedOrderConsumer {

    private final OrderProcessor processor;

    public ShardedOrderConsumer(OrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        id = "orders-shards",
        queues = {"shop.orders.p0", "shop.orders.p1", "shop.orders.p2"},
        containerFactory = "orderListenerFactory"
    )
    public void handle(String eventJson) {
        processor.commitIdempotently(eventJson);
    }
}
```

`OrderProcessor` is a project-supplied business dependency. This merely demonstrates subscribing to multiple queues; it **guarantees neither one thread per queue** nor global ordering across queues. If per-key ordering is mandatory, design routing and consumer concurrency accordingly.

One listener spanning multiple queues can introduce fairness imbalances; consider separate listeners/containers per workload to isolate hot and cold shards.

### 13.3. Publishers Must Route Shards Consistently

Illustrative pseudo-routing—**never change `shardCount` in production without a migration plan**:

```java
int partition = Math.floorMod(orderId.hashCode(), shardCount);
String routingKey = "orders.p" + partition;

rabbitTemplate.convertAndSend(
    "shop.orders.shards",
    routingKey,
    eventJson
);
```

Requirements:

- Exchange `shop.orders.shards` binds properly to every shard queue.
- Every event ID stays immutable across retries, backed by publisher confirms/returns.
- Events sharing an `orderId` use identical partition keys whenever per-order ordering is required.
- Raising `shardCount` alters hash mappings; execute versioned routing/cutovers cleanly.
- Never put `orderId` into Prometheus labels or log unauthorized PII.

### 13.4. Retries and DLQs Impact Capacity

A poison message hot-requeued 100 times triggers 100 listener calls for one event. Retries/delays/DLXs also add queues, replicas, and disk usage. In benchmarks:

- Measure **unique event IDs committed/s**, not raw deliveries/s.
- Track retry, redelivery, and DLQ ingress/age.
- Budget disk for DLQs and delay queues, including replica footprints if quorum-backed.
- Never scale concurrency just to burn CPU in unbacked retry loops.
- Post-failover/rebalance, lost ACKs trigger redeliveries; idempotency is mandatory for critical side effects.

## 14. Reproducible Lab Exercises

### 14.1. Setup

Use a **test cluster completely isolated from production**:

- Three nodes A/B/C with persistent disks and healthy inter-node ports.
- Vhost `/shop`, separating provisioning and runtime test accounts.
- 30 quorum queues `lab.orders.p00`...`lab.orders.p29`, group size 3 where nodes permit.
- Exchange `lab.orders.shards` bound to the shard queues.
- Java/Spring publisher with confirms/returns; consumer ACKs post-DB commit (or a controlled synthetic service with deterministic timing/IDs).
- Prometheus/metric exports for CPU, disk, network, queue process reductions, Ready/Unacked, confirms, and business throughput.
- Unique event IDs; zero PII payloads; never delete queues carrying live business data.

### 14.2. Lab A — `client-local` Causes Leader Skew

1. Record baseline `cluster_status` and per-node resource usage.
2. Connect a provisioning client exclusively to Node A.
3. Set `queue_leader_locator=client-local` in the lab.
4. Declare 30 new queues without redeclaring old names/types.
5. Inspect per-node `list_queues --local` and `quorum_status`.
6. Publish/consume at fixed input rate; measure per-node CPU and confirm latency.
7. Capture skew evidence rather than looking only at connection counts.
8. Document why declaration affinity concentrates initial leaders while followers sit across peers.

**Pass:** distinguish leader skew from connection distribution.

### 14.3. Lab B — Choosing `balanced` for New Declarations

1. Use **fresh queue names** for Test B.
2. Configure `queue_leader_locator=balanced` via scoped config/policy.
3. Declare through a single connection to Node A just as in Lab A.
4. Inspect per-node leader counts and compare against Lab A.
5. Note that Raft elections may deviate slightly from the initial heuristic.
6. Measure CPU/disk/network/latency and assess whether gains are meaningful.

**Pass:** recognize `balanced` guides initial placement rather than runtime CPU balancing.

### 14.4. Lab C — Rebalancing Leaders of Existing Quorum Queues

1. Pick a set of `3/3` healthy test queues.
2. Record leader counts and detailed per-queue traffic.
3. Run `rabbitmq-queues rebalance quorum --queue-pattern ...` scoped narrowly.
4. Verify leader distribution shifted while `quorum_status` shows **the exact same member sets**.
5. Measure publisher confirms, redeliveries, and listener continuity.
6. Reconcile every confirmed event ID and side effect.

**Pass:** leader rebalancing never creates or adds queue members.

### 14.5. Lab D — Adding a Node Does Not Auto-Move Queue Replicas

1. Join Node D to the test cluster per environment runbook.
2. Verify `cluster_status` lists D in cluster metadata.
3. Inspect `quorum_status` on older queues, confirming D **did not automatically become a member** unless CMR is enabled.
4. Run `add_member` or `grow` on one lab queue with healthy majority.
5. Observe replica catch-up and temporary disk/network rise.
6. Re-run `quorum_status` to verify D joined that queue.
7. Optionally shrink back to 3 replicas per runbook rather than leaving 4 members unintentionally.

**Pass:** distinguish cluster membership from queue replication membership.

### 14.6. Lab E — Hot Queue and Sharding

1. Load a single queue; record sustainable throughput and p95 confirms.
2. Split the same total load across 3/9 shards using a stable partition key.
3. Spread queue leaders across nodes while keeping replica factor fixed.
4. Measure per-node CPU/disk/network, total business completions/s, and p95 event age.
5. Inject one hot key carrying 60% of traffic; observe partition skew despite more shards.
6. Test dedicated queue isolation or a finer partition key and document ordering trade-offs.

**Pass:** know when leader rebalancing is insufficient and workload partitioning is required.

### 14.7. Lab F — N-1 Node Failover and Follower Catch-Up

1. Verify metadata and queue quorums are healthy.
2. Record confirmed event IDs and DB commits.
3. Stop one node hosting leaders of several lab quorum queues while keeping majority.
4. Observe leader election, confirm latency, and client reconnects.
5. Verify surviving nodes retain enough CPU/disk/network headroom.
6. Restart the stopped node; observe follower catch-up and network/disk spike.
7. Reconcile event IDs, skipped duplicates, and zero double-applies.
8. Never stop a second node before followers finish catching up.

**Pass:** capacity plans explicitly cover failover and recovery overhead.

### 14.8. Lab G — Stream Data Locality

1. Provision a test stream/super stream with verified replica sets.
2. Inspect `rabbitmq-streams stream_status` / stream metadata.
3. Connect a Stream Protocol publisher directly to the leader node; measure throughput/latency.
4. Route a client through a non-leader entry node; observe extra hops/behavior.
5. Configure stream readers to prefer follower replicas where client/infra support it.
6. If behind an LB, inspect advertised hosts, topology discovery, and client address resolvers.
7. Note that **stream consumers must reach nodes hosting stream members**, unlike AMQP 0-9-1 cross-node routing.

**Pass:** understand how stream topology locality affects performance and availability.

## 15. Distribution and Performance Test Matrix

| ID | Scenario | Expected Outcome / Evidence Needed |
| --- | --- | --- |
| P01 | 3 nodes, 300 connections/node, leaders concentrated on A | Balanced connections do not mean balanced CPU/disk |
| P02 | 30 queues declared via A with `client-local` | Leader skew emerges |
| P03 | 30 new queues with `balanced` | Initial leaders spread better per heuristic |
| P04 | Total queues exceed ~1,000 threshold | `balanced` may choose randomly instead of exact counting |
| P05 | `x-queue-leader-locator` differs from global config | Verify precedence and resulting leaders on your release |
| P06 | `rebalance quorum` on healthy group | Leaders move; replica members stay unchanged |
| P07 | Node D joins 3-node cluster | Existing queues gain no D replicas unless CMR is enabled |
| P08 | `add_member` on `3/3` healthy queue | New member catches up; disk/network climb |
| P09 | `add_member` on queue lacking majority | Membership change cannot commit normally |
| P10 | Replica group 3→4 | Extra resource cost while still tolerating only 1 loss |
| P11 | Replica group 3→5 | Tolerates 2 member losses at higher overhead |
| P12 | AZ1 holds 2/3 members and AZ1 fails | Queue loses majority |
| P13 | RabbitMQ 4.4 AZ-aware placement with valid tags | Members spread across AZs; verify via status |
| P14 | Many quorum followers on A, leaders on B/C | Node A still sees heavy disk writes |
| P15 | One hot queue carries 80% of traffic | Equal leader counts fail to cure the hot spot |
| P16 | Sharding to N queues with per-key ordering | Throughput climbs if queue was bottleneck and headroom exists |
| P17 | Add shards while DB pool is saturated | Business completions/s fail to scale |
| P18 | Round-robin LB on client connections | Balances entry connections without moving queue leaders |
| P19 | Stream reader picks node without stream member | May fail to consume over Stream Protocol |
| P20 | Stream publisher connects to leader node | Avoids extra hop; still test failover |
| P21 | Raise prefetch 16→1,024 | Unacked climbs; throughput may stay flat |
| P22 | DB commits, ACK lost during failover | Redelivery occurs; side effects stay idempotent |
| P23 | Producer loses confirm during rebalance/election | UNKNOWN outcome; outbox retries safely |
| P24 | Replica catch-up post-restart | Temporary disk/network pressure |
| P25 | One node offline in 3-node cluster | Metadata/quorum keep majority, yet N-1 capacity must suffice |
| P26 | Classic queue leader node dies | Queue unavailable even with healthy cluster peers |
| P27 | Large DLQ/TTL backlog | Disk footprint/retention must be budgeted per queue |
| P28 | Fanout one event to three quorum queues | Increases write amplification rather than reducing load |
| P29 | Excessive per-object metrics | Prometheus exporter can overload; use detailed filters |
| P30 | Low CPU with high confirm latency | Check disk fsync, replication/network/quorum, flow control |
| P31 | High CPU with low Ready | Inspect retries, connections, metadata churn, or followers |
| P32 | `rebalance classic` treated like quorum | Check distinct downtime/semantics; never assume safe live migration |
| P33 | Raising partition count P→P' | Hash routing changes; verify ordering/cutover |
| P34 | Concurrent manual `grow` and CMR | Avoid races/over-replication; monitor target group size |
| P35 | Benchmark without confirms | Cannot compare against production confirmed publishes |

Run tests in an isolated cluster; never inject faults in production just for performance charts.

## 16. Troubleshooting: From Symptom to Action

| Symptom | Likely Root Cause | What to Check | Remediation |
| --- | --- | --- | --- |
| Node A high CPU, few connections | Concentrated hot leaders or followers | Local leaders, queue reductions, disk I/O | Rebalance subset, shard, or upgrade storage |
| Balanced connections, skewed confirm p95 | Leader skew, network hops, slow replica | Queue leaders/members, inter-node network | Balance leaders, fix network/storage |
| Balanced leaders, Node A disk full | Follower/backlog skew | Per-node member footprints, Ready/retention | Adjust membership/storage/retention |
| Added Node D, yet D stays idle | No replicas, leaders, or clients routed to D | `quorum_status`, connections | Balance connections, manage members/leaders |
| Rebalance had no effect | Single hot queue leader or members only on A/B | Top-K queue throughput, members | Shard/partition, review placement |
| Quorum queue loses leader post-rebalance | Lost majority, unhealthy node/network | `quorum_status`, logs | Restore members, halt changes |
| Publisher timeouts/NACKs during rebalance | Elections, alarms, disk, network | Confirms, queue and node metrics | Canary, throttle, pause changes |
| High consumer count, low throughput | DB/HTTP/CPU, prefetch, ack latency | Listener timers, DB pool, Unacked | Fix the true bottleneck |
| Ready rising, Unacked=0 | Zero consumers or routing/ACL issue | `list_consumers`, listener logs | Restore consumers/auth |
| Ready=0, huge Unacked | Slow in-flight/DB, oversized prefetch | DB waits, consumer stats | Lower in-flight / fix DB |
| Redeliveries spiking | Hot requeue loop / poison event | `x-death`, logs, retry rates | Retry backoff, DLQ/idempotency |
| Stream client fails to connect | Stream member locality / LB metadata | `stream_status`, advertised hosts | Stream client resolver/topology |
| Slow rejoining node, disk/network saturated | Follower catch-up / full sync | Replica lag, network/IOPS | Headroom, staged recovery |
| Queue count climbs with reconnects | Auto-generated temp queue churn | Queue creation rate, client RPC pattern | Reuse / Direct Reply-To / limits |
| AZ outage breaks queue quorum | All/most replicas placed in one AZ | Tags + quorum status | 4.4 AZ-aware placement, migration plan |
| Empty Prometheus panels | Wrong scrape family/label/exporter | `/metrics/detailed` sample | Fix query; don't assume queue is empty |
| Classic leader unavailable despite healthy cluster | Single-copy classic queue | `list_queues --offline`, node disk | Recover node/data; use HA queues for critical data |
| Node memory alarm with low Ready | Unacked, large payloads, metadata/connections | Memory breakdown, prefetch | Tuning/limits, capacity |

## 17. Pre-Production Checklist

- [ ] Maintained inventory of queue types (classic/quorum/stream) and SLAs per vhost/owner.
- [ ] Separated client entry nodes, queue leaders, replica members, and metadata in architecture docs.
- [ ] Never estimated capacity solely from node count or total queue count.
- [ ] Selected `queue_leader_locator` deliberately based on queue-declaration patterns.
- [ ] Eliminated legacy `queue_master_locator`/`ha-mode` assumptions on RabbitMQ 4.x.
- [ ] Sized replica group size (3/5) to SLAs; verified majority and failure domains.
- [ ] For RabbitMQ 4.4 AZ-aware placement, configured and verified node tags/policies directly.
- [ ] Planned how new nodes receive queue members/leaders or client connections prior to scale-out.
- [ ] Did not expect leader rebalancing to add or copy follower data.
- [ ] Gated all `add_member`/`grow`/`shrink` actions behind quorum checks, catch-up validation, and rollback plans.
- [ ] Monitored per-node CPU/Erlang schedulers, disk IOPS/latency, network, and storage.
- [ ] Monitored Ready/Unacked, consumer rate, redeliveries, DLQ, and message size distributions.
- [ ] Measured publisher confirm p95/p99, NACK/return/UNKNOWN, and pending outbox.
- [ ] Measured unique committed business events/s instead of conflating delivery attempts with useful throughput.
- [ ] Capacity models include fanout, replication factors, retention/backlogs, DLQs, and network overhead.
- [ ] Benchmarked with realistic message sizes, queue types, ack/confirm settings, and workloads.
- [ ] Executed N-1 failover, follower catch-up, and offline-node headroom tests.
- [ ] Planned partitioning, routing keys, ordering, and cutovers if a single hot queue bottlenecks.
- [ ] Tuned Spring listener concurrency/prefetch from benchmarks and DB capacity.
- [ ] Configured stream clients to be topology-aware across LBs and follower reads.
- [ ] Secured metrics endpoints off the public internet and avoided high-cardinality labels.
- [ ] Prepared change approvals/runbooks for rebalancing and member updates.
- [ ] Verified outcomes via app SLOs rather than before/after leader counts alone.

## 18. Self-Check Questions

1. **Are connection distribution and queue leader distribution the same?** — No; a load balancer only distributes client entry connections.
2. **How many message-data copies does a RabbitMQ 4.x classic queue keep?** — One copy on the owning leader/node.
3. **Can quorum queue members span multiple nodes?** — Yes; each queue has its own leader + followers and membership.
4. **Does a five-node cluster mean quorum queues default to five members?** — No; commonly defaults to at most three when nodes permit.
5. **Where does `client-local` place the initial leader?** — Prefers the node to which the declaring client connects.
6. **Does `balanced` guarantee equal CPU load?** — No; it balances heuristically by queue/leader count, not byte or CPU workload.
7. **At very large queue counts, what can `balanced` do?** — Fall back to random selection to avoid exact-counting overhead.
8. **Can a queue locator pin a Raft leader to one node permanently?** — No; Raft elections have dynamic/non-deterministic behavior.
9. **Command to rebalance quorum leaders?** — `rabbitmq-queues rebalance quorum`.
10. **Does `rebalance quorum` change the replica set?** — No.
11. **Does joining a new node automatically move older queues onto it?** — No; requires member management or reconciliation.
12. **Does `rabbitmq-queues add_member` require an active quorum?** — Yes; membership changes require consensus.
13. **How many member failures do group sizes 3 and 4 tolerate?** — Both tolerate one.
14. **Does CMR balance CPU in real time?** — No; when enabled, it grows under-replicated groups toward target size.
15. **What placement feature did RabbitMQ 4.4 add?** — AZ-aware quorum member placement via node tags/policies.
16. **Can three replicas inside one AZ survive losing that AZ?** — No.
17. **Does adding 100 consumer threads to one queue create 100 queue leaders?** — No.
18. **Can one hot queue carrying 90% of traffic still bottleneck after rebalancing leader counts?** — Yes.
19. **Can one queue leader accept parallel writes across three leaders simultaneously?** — No; a queue/partition has one leader at a time.
20. **When should sharding be considered?** — When a single queue leader/partition bottlenecks and business accepts per-key ordering.
21. **Does changing P in `hash(key) mod P` affect ordering?** — Yes, it remaps keys; a cutover plan is required.
22. **Which node should a stream consumer connect to?** — A node hosting a replica of that stream via topology discovery.
23. **Which node should a stream publisher connect to in order to avoid hops?** — The stream's leader.
24. **Moving a leader from A to B automatically cuts disk writes on follower A?** — Not necessarily; A still keeps its replica.
25. **Why does `Ready=0` not prove a queue is idle?** — `Unacked` can be high.
26. **Does fanning out an event to multiple quorum queues save storage?** — No; each queue carries its own replication footprint.
27. **What must be measured alongside msg/s?** — Message size, p95 confirm, business success, CPU/disk/network, backlog, redeliveries.
28. **Why can a benchmark without publisher confirms mislead production?** — It omits confirmation cost and data-safety contracts.
29. **What does N-1 planning mean?** — Surviving nodes retain sufficient quorum and capacity when one node fails.
30. **If a node has low CPU yet high confirm p95, what should you inspect?** — Disk latency, replication/network/quorum, flow control.
31. **Should you run `rebalance all` while a cluster lacks quorum?** — No.
32. **When can a new node hold many followers yet few leaders?** — Member placement/`grow` added replicas while leaders haven't rebalanced.
33. **What does `rabbitmqctl list_queues --local` report?** — Queues whose leader resides on the queried node.
34. **Do queue process reductions replace exact CPU percentage?** — No; they indicate Erlang scheduler work and must be correlated with host CPU/I/O.
35. **Is the ultimate goal equal leader counts or business SLOs?** — Business SLOs, headroom, and fault tolerance.

## 19. Summary

**Queue, leader, and load distribution in RabbitMQ are three related yet distinct problems.**

- **Queue definitions** replicate across cluster metadata, while message data placement follows queue type.
- **Classic queues** keep a single copy on their leader in RabbitMQ 4.x; **quorum queues/streams** maintain leaders and replica members with CPU/disk/network replication costs.
- **Client connections** balance via LBs/multi-endpoint lists, yet queue leaders do not move automatically with connections.
- **`queue_leader_locator=balanced`** helps initial placement for new queues; it neither balances workload CPU nor moves old leaders.
- **`rabbitmq-queues rebalance quorum`** shifts leadership across existing members; **`add_member/grow/shrink`** modify replica membership.
- **RabbitMQ 4.4** adds configurable AZ-aware quorum placement to prevent members from clustering in one failure domain.
- A **single hot queue** does not self-shard when nodes are added; use partitioned queues or super streams when business semantics allow.

Tune systematically by measuring **per-queue counts and hotness**, CPU/Erlang schedulers, storage/network latency, catch-up replication, publisher confirms, consumer ACKs, backlogs/Unacked, retries/DLQ, and business throughput. Build a **capacity model with N-1 headroom**, test in canary, and only then apply leader, member, or partitioning changes.

## References

- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): client routing, queue/stream leaders, `queue_leader_locator`, default `client-local` and `balanced`.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue types, leader locations, exclusive queue placement, and replicated data.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft leaders/members, default initial group size, leader rebalancing, CMR, AZ-aware placement.
- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): stream replication, super stream partitioning, and retention/storage.
- [RabbitMQ — Stream Client Connections](https://www.rabbitmq.com/docs/stream-connections): stream leader/locality, follower readers, topology discovery, and load balancers.
- [RabbitMQ — rabbitmq-queues CLI](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `rebalance`, `grow`, `shrink`, `add_member`, and `quorum_status`.
- [RabbitMQ — rabbitmqctl CLI](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_queues --local`, queue types, messages, and connections.
- [RabbitMQ — rabbitmq-streams CLI](https://www.rabbitmq.com/docs/man/rabbitmq-streams.8): stream status, replica membership, and super stream operations.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): CPU, RAM, disk, network, sizing, and N-1 deployment considerations.
- [RabbitMQ — Monitoring with Prometheus](https://www.rabbitmq.com/docs/prometheus): broker node/queue metrics, `/metrics/detailed`, and monitoring costs.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer QoS, in-flight deliveries, and performance.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): publisher confirms, prefetch, ack semantics, and safety.
- [RabbitMQ — Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade): maintenance/drain, quorum health, and leader rebalancing.
- [RabbitMQ 4.4 Release — AZ-Aware Placement](https://blog.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release): node tags and quorum member placement across availability zones.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `QueueBuilder`, listener container concurrency, and prefetch.
- [Spring Boot — AMQP Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): RabbitMQ connection endpoints, listener and publisher configuration.