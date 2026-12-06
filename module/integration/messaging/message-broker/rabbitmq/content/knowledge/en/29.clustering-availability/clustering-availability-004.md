# Cluster Initialization, Adding Nodes, and Planned Node Removal

## 1. The RabbitMQ Cluster Operations Problem

Suppose `Order Service` publishes order events through RabbitMQ while `Inventory Service` consumes from a queue and updates stock. When the system runs on a single broker, server failures, OS upgrades, or hardware replacements can halt message flow. A **RabbitMQ cluster** lets multiple RabbitMQ nodes collaborate, share metadata, and provide the foundation for replicable queue/stream types, thereby improving availability when properly designed.

However, having three RabbitMQ nodes listed in the same cluster **does not mean every message is copied to all three nodes**. Creating a cluster, adding a node, or removing a node only manages **membership**; protecting data also requires considering queue type, replica placement, leaders, quorum, persistence, publisher confirms, consumer acknowledgements, and how applications connect.

This lesson belongs to the **Clustering and Availability** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Its learning scope covers building asynchronous messaging systems using exchanges, queues, bindings, routing, Java Client or Spring AMQP; publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

After this lesson, you will be able to:

1. Distinguish **membership**, **quorum queue replicas**, **leaders**, **client endpoints**, and message durability.
2. Prepare DNS, Erlang cookies, storage, networking, and versions before bootstrapping a cluster.
3. Initialize a cluster from fresh nodes, add nodes intentionally, and verify membership.
4. Relocate/rebalance data-serving roles before removing a node to avoid losing quorum and disrupting producers/consumers.
5. Understand the difference between **planned removal** and **forgetting a dead node**, plus dangerous CLI operations to avoid.
6. Write verification, rollback, and failure-testing runbooks in a test cluster without harming production data.

## 2. What Does a Cluster Help With—and What Doesn't It?

A RabbitMQ cluster has multiple nodes, each running its own broker process. Nodes coordinate to manage shared cluster information like users, vhosts, exchanges, queues, and bindings, whereas **message contents and availability of each queue** depend on the queue type and where data members live.

| Concept | Role | Common misconception |
| --- | --- | --- |
| **Cluster node** | A RabbitMQ process with its own `rabbit@hostname` and Erlang identity. | A newly joined node does not automatically hold copies of every queue. |
| **Cluster membership** | Nodes recognized as members of the same cluster. | Not synonymous with data replication. |
| **Metadata** | Exchange/queue/binding definitions, users/vhosts, and coordination info. | Sharing metadata does not replicate messages in classic queues. |
| **Classic queue** | Traditional AMQP queue whose data typically belongs to one node. | Do not assume 3 brokers equals 3 classic queue copies. |
| **Quorum queue** | Multi-member queue using Raft consensus; requires a majority of available members. | Even in a 3-node cluster, a quorum queue might have different configuration/placement than expected. |
| **Stream** | Log-based storage structure with its own replica/leader mechanics. | Stream members do not automatically match quorum queue members. |
| **Client connection** | A TCP/TLS connection to one node/endpoint. | A cluster does not transparently migrate an active TCP connection to another node if that node dies. |

For example: in cluster `rabbit@mq-1`, `rabbit@mq-2`, `rabbit@mq-3`, a quorum queue has three voting members across the three nodes. When one member dies, **the remaining two members** still form a majority (2/3) to continue serving, provided leader election, resources, and connections are healthy. If only one member remains, the queue loses majority; **you cannot expect the queue to continue normal writes**.

For a classic queue placed on a failed node, membership of the remaining nodes **does not automatically ensure** that queue remains available. Modern RabbitMQ releases removed legacy classic mirrored queues; use quorum queues/streams and sound architecture instead of outdated mirrored-queue examples.

### Cluster and Replica Diagram

```mermaid
flowchart TB
    P[Spring AMQP / Java publisher] --> LB[Client endpoint / load balancer]
    C[Java / Spring consumer] --> LB
    LB --> N1[Node mq-1]
    LB --> N2[Node mq-2]
    LB --> N3[Node mq-3]
    N1 --- N2
    N2 --- N3
    N3 --- N1
    Q1[(Quorum queue member on mq-1)] --- Q2[(Member on mq-2)]
    Q2 --- Q3[(Member on mq-3)]
    N1 -. hosts .-> Q1
    N2 -. hosts .-> Q2
    N3 -. hosts .-> Q3
```

`LB` is a client-side endpoint, **not a component RabbitMQ automatically provides for every deployment**. In Kubernetes, cloud, or internal networks, your organization must design the Service, DNS, load balancer, or endpoint list enabling clients to reconnect to other nodes.

## 3. Two Kinds of Scaling: Adding Nodes vs. Adding Data Replicas

When scaling from 3 nodes to 4:

1. The fourth node must join successfully and appear in membership.
2. The broker must run and communicate cleanly with existing nodes.
3. Any quorum queue/stream needing the new node must be **reviewed for replica membership, leader placement, and balancing policy**.
4. Applications may need DNS/load balancer/client address updates to utilize the new node.

None of these steps can be inferred from another. **Adding a node does not necessarily add replicas**, and adding replicas does not prove publishers/consumers reconnect cleanly through the new node.

| Operation | Primary effect | Additional checks required |
| --- | --- | --- |
| `join_cluster` | Registers a node into cluster membership per the version's workflow. | Cluster membership, alarms, and node status. |
| Add quorum queue member | Increases/moves replicas for a **specific queue**. | Replica catch-up, voting majority, leader/placement. |
| Rebalance leaders | Distributes leader workload across nodes. | CPU, disk I/O, network load, and queue stability. |
| Add endpoint to load balancer | Gives clients a connection path to the new node. | Health checks, TLS certs, DNS, auth/vhost, and retry logic. |
| `forget_cluster_node` / reset member | Modifies membership per scenario. | Data needing migration and per-queue quorum. |

## 4. Prerequisites Before Creating a Cluster

A stable cluster depends at least as much on OS, DNS, networking, and storage as on CLI commands. Prepare:

- **Compatible RabbitMQ/Erlang/OTP:** use identical RabbitMQ versions or a mixed-version combination supported by official upgrade procedures. Never introduce an arbitrary version into a production cluster.
- **Stable hostnames and nodenames:** e.g., `rabbit@mq-1`, `rabbit@mq-2`, `rabbit@mq-3`. Each name must match DNS or hostname resolution used by Erlang distribution; enforce uniform shortnames or longnames (`--longnames` when needed) across all nodes.
- **Consistent, protected Erlang cookie:** nodes identify/authenticate via the Erlang distribution secret. This is **different** from the Java client's AMQP password.
- **Inter-node networking:** common defaults include EPMD TCP `4369` and Erlang distribution TCP `25672` (values vary by node configuration/ports). Verify firewalls, DNS, routing, and inter-node TLS if applicable.
- **Separate client ports:** AMQP is typically `5672`, AMQP TLS `5671`; Management HTTP `15672` if the plugin is enabled. Opening AMQP ports does not substitute for Erlang distribution ports.
- **Independent persistent storage:** each node needs its own writable data directory/volume with sufficient capacity matched to the pod/VM lifecycle. **Never mount a shared data directory across two RabbitMQ processes.**
- **System time and resources:** check NTP/time sync, CPU/RAM/disk limits, resource alarms, ulimits, network latency, and disk I/O capacity.
- **Node count and failure-domain plan:** prefer at least three failure domains for quorum queues when single-node/zone fault tolerance is needed; place replicas according to real risk.

### Sample Startup Variables per Node

Across three fresh, independent environments, example settings might be:

```text
# Node mq-1
RABBITMQ_NODENAME=rabbit@mq-1

# Node mq-2
RABBITMQ_NODENAME=rabbit@mq-2

# Node mq-3
RABBITMQ_NODENAME=rabbit@mq-3
```

Nodes share **the same Erlang cookie**, but never put cookie values into examples, Git, or logs. Provision cookies via a secret manager/volume with strict file permissions. Each node must keep **independent data**. Never alter `RABBITMQ_NODENAME` on a broker holding existing data, as it may prevent the node from recognizing its old state.

### Pre-Join Checks

On each test node, check:

```bash
rabbitmq-diagnostics ping
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Commands must target the right node per your runtime environment; from another host, you may need to specify the nodename and matching Erlang cookie. If `ping` or `status` fails, **do not fix it by wiping the data directory or blindly running reset**. Check hostname resolution, Erlang cookie, ports, node versions, and broker logs first.

## 5. Two Ways to Form a Cluster

### 5.1. Manual Cluster Formation

In a lab environment, a straightforward flow is:

1. Start `mq-1` as a fresh node and verify `cluster_status` shows only itself.
2. Start `mq-2` and `mq-3` with prepared nodenames, storage, Erlang cookie, and networking.
3. On each joining node, run the join command per the procedure **of your RabbitMQ version**.
4. On all three nodes, verify cluster membership and running nodes.

On newer RabbitMQ versions supporting direct join workflows, run the illustrative command **on a fresh node containing no business data**:

```bash
# Run on mq-2 once mq-1 is ready.
rabbitmqctl join_cluster rabbit@mq-1

# Run on mq-3 once mq-1 or another peer is active.
rabbitmqctl join_cluster rabbit@mq-1
```

**Version compatibility note:** Cluster-joining workflows have changed across RabbitMQ generations. Some older releases required stopping the RabbitMQ application and resetting local state before `join_cluster`; newer releases streamline joining. Never copy join/reset steps from older documentation onto a modern production node. Check `rabbitmqctl help join_cluster` and version-matched cluster-formation docs, and confirm the target node is **fresh/has no data to keep**.

Legacy example **strictly for an empty lab node**, when your version's docs explicitly specify it:

```bash
# THESE COMMANDS CAN WIPE LOCAL STATE: use only on an empty test node.
rabbitmqctl stop_app
rabbitmqctl reset
rabbitmqctl join_cluster rabbit@mq-1
rabbitmqctl start_app
```

`rabbitmqctl reset` is **destructive** to a node's local data/metadata. Never use it to "troubleshoot join errors" on a node holding production queues or messages. Once a node is in a cluster, never reset it without evaluating quorum queue/stream replicas and availability impact.

### 5.2. Automatic Cluster Formation / Peer Discovery

In Docker/Kubernetes or dynamic node infrastructure, RabbitMQ can use **peer discovery** via a mechanism supported by your version/deployment, such as a static node list or an appropriate plugin/operator. With a static list, `rabbitmq.conf` can look like:

```ini
# Illustrative sample: applies only to RabbitMQ versions supporting this backend.
cluster_formation.peer_discovery_backend = classic_config
cluster_formation.classic_config.nodes.1 = rabbit@mq-1
cluster_formation.classic_config.nodes.2 = rabbit@mq-2
cluster_formation.classic_config.nodes.3 = rabbit@mq-3
```

Auto discovery **does not mean the broker automatically rebalances replicas of existing queues**. Service discovery plugins or the RabbitMQ Cluster Operator have their own bootstrap, readiness, storage, and membership-lifecycle rules; if using an operator, **prefer the declarative configuration it supports** rather than mixing ad-hoc manual join commands.

Within a given lab, pick either **manual join or auto discovery** as the single coordinator. Mixing both without a clear plan risks boot-time races or unexpected cluster membership.

## 6. Verifying the Cluster After Bootstrap

Never treat `join_cluster succeeded` as proof the entire cluster is ready. After forming the cluster, verify membership, running nodes, CLI consistency, and application health.

```bash
# On at least one cluster node.
rabbitmqctl cluster_status

# Check node responsiveness and basic alarms/metadata.
rabbitmq-diagnostics ping
rabbitmq-diagnostics status

# Inspect AMQP/TLS/Management listeners on each node.
rabbitmq-diagnostics listeners
```

`cluster_status` output typically distinguishes **cluster member nodes** from **running nodes** (exact labels/formatting depend on RabbitMQ version). If `rabbit@mq-3` appears in membership but not as running, the node may be offline or degraded; never consider the cluster healthy just because its name remains in metadata.

### Multi-Layer Health Checks

| Layer | Question | Verification method |
| --- | --- | --- |
| Process | Is the broker process running? | `rabbitmq-diagnostics ping` / service status. |
| Cluster | Which nodes are members? Which are running? | `rabbitmqctl cluster_status` across multiple nodes. |
| Network | Do peers communicate stably? | DNS, Erlang distribution ports, logs/partition alarms. |
| Metadata | Are exchange, vhost, queue definitions accurate? | Management API/CLI on target vhost. |
| Data availability | Do quorum queues have enough voting members and a leader? | Queue type, membership/leader/quorum status. |
| Client | Do publishers and consumers reach the right endpoints? | Connection/channel logs, AMQP handshake, auth/vhost. |
| Business | Do events route, process, and ACK properly? | Publish with new event ID, confirm, observe consumer/DB. |

### Checking Quorum Queues Instead of Just Node Counts

On compatible broker versions, `rabbitmq-queues` provides commands to inspect and manage quorum queues. Before executing any membership-changing command, check the subcommands your version supports:

```bash
rabbitmq-queues help
rabbitmq-queues help quorum_status

# Observation example; syntax/vhost options may vary by RabbitMQ version.
rabbitmq-queues quorum_status -p orders orders.created.q
```

If CLI syntax differs on your version, check its `help` output or use the Management API to inspect `orders.created.q` in vhost `orders`. Identify **the leader, followers/voting members, online membership, and replication health** before planned maintenance. Never run a replica-changing command just because it is named `add_member` or `delete_member` without understanding the consequences.

A three-member quorum queue needs a majority of `⌊3/2⌋ + 1 = 2` to make decisions. Keeping three voting members while only one node is online leaves the queue without quorum. When planning to retire a node permanently, plan how to preserve an appropriate member count afterwards—never just count cluster nodes.

## 7. Adding a Node to a Running Cluster

Suppose a production cluster has `mq-1` and `mq-2`, and you want to add `mq-3` to increase capacity and enable three-member quorum queues. Treat this as a **change request with pre/post conditions**, not a single CLI line.

### Step 1 — Assess the Cluster Before Changes

Record:

- Existing nodes, versions, enabled feature flags, and critical plugins.
- `cluster_status`, network partitions, alarms, memory/disk, CPU, and storage usage.
- Types of critical queues; for quorum queues, members/leaders/quorums and replication lag.
- Publisher/consumer connections, queue backlogs, DLQs, publisher confirm latency.
- Backup/restore policies, upgrade/rollback plans, and owning operator.

**Never use node expansion to cure an active disk alarm or network partition** before diagnosing root cause. When a cluster has lost quorum or faces a data incident, prioritize recovery playbooks and act on verified state.

### Step 2 — Prepare a Fresh Node with No Data to Keep

Provision `mq-3` with consistent naming conventions, supported RabbitMQ/Erlang versions, the cluster's Erlang cookie, a **dedicated** data volume, sufficient RAM/disk, and internal firewall rules. Verify bidirectional DNS, inter-node TLS if used, and clock synchronization.

The new node is **not a standalone broker bringing live data to merge**. Joining a cluster does not "merge messages of two brokers," and reset/join steps can wipe local state. If data from an existing standalone broker must be migrated, build a dedicated **migration/republishing workflow** instead of abusing `join_cluster` to import messages.

### Step 3 — Perform the Join per Version

On `mq-3`, use the cluster formation workflow matching your RabbitMQ version/deployment. On versions supporting direct join:

```bash
# Only on fresh mq-3, with no local data to preserve.
rabbitmqctl join_cluster rabbit@mq-1
```

In environments using the RabbitMQ Cluster Operator, scale via the operator's desired state instead of manually scaling pods and running ad-hoc join commands. If errors cite cookie, node name, feature flags, or versions, **stop** and fix the root cause; never reset existing member nodes holding data.

### Step 4 — Verify Membership and Runtime

Inspect from both the new node and at least one existing node:

```bash
rabbitmqctl cluster_status
rabbitmq-diagnostics ping
rabbitmq-diagnostics listeners
```

`rabbit@mq-3` must appear with proper membership/running status. Test the Management API or an AMQP connection with a test user/vhost to verify auth, TLS, runtime plugins, and ports. Never confuse "node joined" with "node marked healthy in the load balancer."

### Step 5 — Distribute Replicas/Leaders as Needed

After joining, identify which quorum queues/streams need replicas placed on `mq-3`. RabbitMQ versions offer different tools and strategies to add/remove or balance members. Before proceeding, inspect `rabbitmq-queues help`, current version docs, and the rule **never lose majority during changes**.

For existing quorum queues, **never assume they automatically place a replica on mq-3**. Check the actual voting-member list. When adding a replica, mark the step complete only once the replica reaches a healthy state, catches up on data, and leader/quorum are healthy. Avoid concurrent membership changes on the same queue.

### Step 6 — Bring the New Node into Client Connection Paths

If using a load balancer, update backends/health checks and watch traffic. If Java Client/Spring Boot uses an address list, update configuration and rolling-restart affected instances. **Adding a node does not automatically move existing live TCP connections to it.** Test reconnection when a test endpoint becomes unavailable, verifying publisher confirms/idempotency during failover.

### Step 7 — Observe Post-Change

Monitor over an appropriate window: queue backlogs, `messages_unacknowledged`, CPU/disk/network, quorum queue health, leader distribution, cluster partitions, per-node connections, and application metrics. Close the change only once the new node delivers its intended value (e.g., replica/endpoint capacity), not merely on "join succeeded."

## 8. Planned Node Removal: Start with Data and Clients

Suppose you want to **replace `mq-3` with `mq-4`** or scale down after maintenance. Removal should follow this order:

1. Add replacement capacity if needed.
2. Ensure queue/stream data no longer depends on the target node per availability goals.
3. Shift traffic and drain the node.
4. Re-verify connections/replicas/quorums.
5. Only then remove membership or shut down infrastructure.

```mermaid
flowchart TD
    A[Check cluster + quorum health] --> B{Target node holds critical replicas/leaders?}
    B -->|Yes| C[Add or move replicas to replacement node]
    C --> D[Wait for catch-up + verify majority]
    B -->|No| D
    D --> E[Shift leaders/connections using supported mechanisms]
    E --> F[Drain, stop accepting new connections]
    F --> G{Replicas, clients, and data safe?}
    G -->|No| H[Abort change, investigate/rollback]
    G -->|Yes| I[Remove membership per version-appropriate workflow]
    I --> J[Verify cluster + business flow + cleanup]
```

### 8.1. Do Not Blindly Shrink a 3-Node Cluster to 2 Nodes

If the goal is to **tolerate one node failure** with quorum queues, three members across three failure domains is usually the smallest practical layout. Shrinking to two members while requiring a majority means losing just one member loses queue majority (2/2). Even if two cluster nodes remain, re-evaluate **every queue's fault tolerance**.

Downsizing must never be decided solely on idle CPU. Evaluate RTO/RPO targets, availability SLAs, replication factors, storage costs, failure domains, and the ability to survive maintenance plus an unexpected failure.

### 8.2. Actions Required Before Removal

| Resource on target node | Risk of abrupt stop | Preparation step |
| --- | --- | --- |
| Quorum queue voting member | Can drop online members below majority or reduce fault tolerance. | Move/add member via version-supported procedure, wait for healthy replication, then remove. |
| Quorum queue leader | Leader election/failover causes temporary pauses or overloads another node. | Move/balance leaders via supported tools; monitor confirm/latency. |
| Classic queue local data | Queue may become unreachable or lose data when the node disappears. | Controlled queue/message migration; **never assume the cluster replicates classic queues**. |
| Stream replica/leader | Impacts stream durability/availability. | Use stream-specific placement tooling to keep replicas and leader healthy. |
| AMQP connections | Clients drop connections, unacked consumer redeliveries, ambiguous confirm outcomes. | Update LB/backend, drain, planned shutdown, client reconnect and idempotency. |
| Management/metrics/plugin endpoints | Dashboards and monitoring may lose a target. | Update scrape targets, cluster dashboards, routing, and access checks. |

If the broker holds queues with legacy policies or data, checking `cluster_status` alone is **insufficient** to clear a node for removal. Inventory by queue type, leader, replica membership, and actual usage.

## 9. Maintenance/Drain Differs from Removing Cluster Membership

**Draining** prepares a node for a temporary stop; **removing membership** alters the cluster member list. The two actions serve different goals:

| Action | Goal | Afterwards |
| --- | --- | --- |
| Put node into maintenance/drain mode if supported by version | Reduce new workload and/or transfer leaders/connections per version capabilities. | Node **remains** a cluster member; can return after maintenance. |
| Stop RabbitMQ application/process on the node | Halt serving on the node for maintenance/inspection. | Cluster may see the node offline, while membership persists. |
| Remove/reset/forget membership | Remove the node from the cluster per appropriate procedure. | Requires inspecting all quorums/data/metadata and cleanup. |

Some versions offer CLI maintenance helpers such as:

```bash
# View help only; does not alter state.
rabbitmq-upgrade help drain
rabbitmq-upgrade help revive
```

If your version/packaging supports drain commands, follow the documentation for **that exact version** and verify actual leader/client movement. **Drain alone does not prove** every quorum queue member, stream replica, or classic queue dataset has been moved. A drained node still cannot be deleted if it remains a required data member.

### Closing Client Connections Intentionally

Before maintenance:

1. Remove the node from the load balancer or DNS/backend pool to **stop accepting new connections**.
2. Allow publishers to finish awaiting confirms and drain pending messages where architecture permits.
3. Wait for or evaluate consumers holding `unacked` deliveries; if connections are severed, plan for redelivery.
4. Watch clients reconnect to surviving nodes; check TLS/permissions and channel/connection counts.
5. Include a logical `eventId`/idempotency key on all messages to prevent duplicate processing on reconnect.

Waiting for `ready=0` **does not prove** zero in-flight work, since `unacked` messages may still remain. Never declare a node "drained" simply because some dashboard shows zero ready messages.

## 10. Removing an Active Node vs. Removing an Unreachable Node

These are **two different cases**; never use commands meant for a "dead node" to bypass proper decommissioning of a healthy node.

### 10.1. Planned Removal of a Live Node

After **moving replicas/leaders and client traffic off the node**, checking cluster health, and obtaining decommission approval, detach the node per your RabbitMQ version's procedure.

In many CLI-based RabbitMQ workflows, running `reset` on **the node being removed** clears its local runtime/metadata state and detaches it from the cluster. The illustrative sequence below is **strictly for a lab node whose data has already been migrated or need not be kept**:

```bash
# Run ONLY on mq-3 being removed from the cluster.
# Queue/stream replicas, clients, and backups verified beforehand.
rabbitmqctl stop_app
rabbitmqctl reset

# Inspect cluster_status from mq-1/mq-2 afterwards.
# For permanent decommission, stop the service/VM per infrastructure playbook.
```

**Critical warning:** `rabbitmqctl reset` **destroys state on the target node**. Never apply it as a default step before evaluating **every quorum queue, classic queue, stream, and cluster metadata**. Exact steps vary by RabbitMQ version and may be managed by a Cluster Operator. With an operator/StatefulSet, scale down/decommission via the operator's supported mechanism; never run `reset` manually expecting desired state not to recreate the node.

After detaching, verify:

```bash
# Run on a healthy remaining member such as mq-1.
rabbitmqctl cluster_status
rabbitmq-diagnostics status
```

The target node no longer appears in membership, running member counts match expectations, no new partitions or resource alarms appear, and all critical queues still satisfy availability policies.

### 10.2. Already-Offline Node: `forget_cluster_node` Is a Separate Recovery Path

If `mq-3` is permanently down and will never return, surviving nodes may still list it in membership. RabbitMQ provides `rabbitmqctl forget_cluster_node` to **forget an offline cluster member**, following the procedure appropriate to the current version and metadata store.

```bash
# SYNTAX illustration only for a permanently offline test node.
# Run from a surviving node in the same cluster; NEVER run before assessing data/quorum.
rabbitmqctl forget_cluster_node rabbit@mq-3
```

This command **does not resurrect data that existed only on the dead node**. Nor does it magically turn a majority-less quorum queue healthy. A cluster lacking quorum may need a dedicated recovery playbook; running `forget_cluster_node` carelessly can worsen the state or cause data loss.

If the offline node **might return**, clearly decide whether to restore or decommission it. Never run forget on the live cluster while later booting the old node with untouched metadata/volumes; the node risks starting with a divergent view of the cluster. Follow your version's playbook.

### 10.3. Comparing the Two Paths

| Question | Live node, planned removal | Dead, unrecoverable node |
| --- | --- | --- |
| Can replicas be moved beforehand? | Should be done, verifying catch-up and majority. | Depends on surviving members and queue availability. |
| Can traffic be drained? | Yes, via LB/appropriate CLI maintenance. | No; connections to the dead node are already lost. |
| Typical membership command | Detach/reset **on the removed node itself**, if required by version/playbook. | `forget_cluster_node` from a surviving node, after data assessment. |
| Major risk | Local data loss, quorum loss, reconnect storms. | Missing majority, unreplicated data, stale metadata. |
| Post-action goal | Cluster stays healthy, remaining/new nodes serve workload. | Restore operations per playbook without promising recovery of unreplicated data. |

## 11. Example: Replacing `mq-1, mq-2, mq-3` with `mq-1, mq-2, mq-4`

Suppose quorum queue `orders.created.q` has three members:

| Stage | Expected queue members | What to verify |
| --- | --- | --- |
| Initial | `mq-1`, `mq-2`, `mq-3` | All three online, healthy leader, stable publish confirms and consumption. |
| Add node | Cluster gains `mq-4`; queue **may still have only the old three members**. | `mq-4` joined/running, not yet protecting the queue until it holds an actual replica. |
| Prepare migration | Place data/replica onto `mq-4` using version-supported tools. | New replica caught up and voting-member config preserves majority. |
| Remove `mq-3` from queue membership | Queue now has members `mq-1`, `mq-2`, `mq-4`. | Three healthy members, valid leader, never lost majority during swap. |
| Shift clients and drain | No new connections open to `mq-3`; existing sessions wind down safely. | Logs, `unacked`, confirms, retry/DLQ within limits. |
| Remove `mq-3` from cluster | Cluster contains only `mq-1`, `mq-2`, `mq-4`. | Accurate membership; data/flows of all critical queues remain intact. |

**The order of swapping quorum queue members depends on version and queue state.** When adding and removing members, identify current tooling (such as quorum queue management subcommands in `rabbitmq-queues`), verify replica synchronization, and avoid concurrent membership mutations when quorum is tight.

Never run a command sequence that "removes `mq-3` first and adds `mq-4` later" simply because the fourth node joined the cluster. When the old node still holds data and the new node has not caught up, doing so can degrade availability or cause data loss.

### Distinguishing 3 Nodes from 3 Voting Members

A quorum queue computes majority over **its own voting members**, not total RabbitMQ cluster nodes. A four-node cluster with a three-member quorum queue still needs 2/3 votes for that queue; a five-node cluster whose queue spans only three members works the same way.

If a queue's membership is shrunk from 3 to 2 members, majority of 2 is 2—losing single-member fault tolerance. Hence node replacement normally aims to **preserve an odd replication factor like 3 or 5** where resources/failure domains allow, rather than merely checking that the queue responds immediately afterward.

## 12. What Must Java/Spring AMQP Applications Do When Nodes Change?

### 12.1. Spring Boot: Multiple Broker Addresses

A Spring Boot deployment can configure a list of AMQP endpoints:

```yaml
# Spring Boot application.yml, not rabbitmq.conf.
spring:
  rabbitmq:
    addresses: "mq-1:5672,mq-2:5672,mq-4:5672"
    virtual-host: orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    connection-timeout: 5s
    requested-heartbeat: 30s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`addresses` gives the client candidate endpoints **when opening or recovering a connection**; it does not mean a live connection attaches to all three nodes at once. When retiring `mq-3`, ensure every app instance receives the updated endpoint list or the LB stops sending clients to the old node.

`RABBITMQ_USERNAME`/`RABBITMQ_PASSWORD` are **application secrets**, not the Erlang cookie. If the broker enforces TLS, configure `amqps`/TLS and appropriate certificates on clients; never fall back to plaintext `5672` when policy mandates TLS.

### 12.2. Raw Java Client: Multiple Addresses and Recovery

Java Client 5.x skeleton example:

```java
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.List;

ConnectionFactory factory = new ConnectionFactory();
factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
factory.setVirtualHost("orders");
factory.setAutomaticRecoveryEnabled(true);

List<Address> endpoints = List.of(
        new Address("mq-1", 5672),
        new Address("mq-2", 5672),
        new Address("mq-4", 5672)
);

Connection connection = factory.newConnection(endpoints);
// In a real application, manage channels properly and close resources
// with the service lifecycle; configure TLS/credentials/timeouts as needed.
```

This snippet only illustrates **address lists + automatic connection recovery**, not a production-complete publisher/consumer. Production requires thread-safe channel handling, SSL contexts, confirms, consumer acks, lifecycle hooks, and failure handling. Automatic recovery **does not replay all unconfirmed publishes**, does not compensate for duplicate business effects, and does not guarantee zero downtime.

### 12.3. Failover Is Not Exactly-Once

| Failover scenario | Consequence | Safeguard |
| --- | --- | --- |
| Publisher sends but loses connection before confirm | Unknown whether broker accepted the message. | Stable logical event ID, outbox/confirm, and consumer idempotency. |
| Consumer finishes work but node/connection drops before ACK | Delivery may be redelivered if queue stays available. | Transactions + deduplication/processed-event ID. |
| Quorum queue leader changes | Publish/consume may pause briefly during election. | Bounded client retry/backoff, monitoring, avoid sudden load spikes. |
| LB routes to node missing vhost/permissions/plugin | Client gets auth/protocol errors. | Verify runtime config across all endpoints and use proper health checks. |
| Queue lacks enough voting members | Client reconnects to broker, yet queue operations fail. | Restore quorum; never mistake AMQP connection health for queue availability. |

RabbitMQ also separates exchange/queue topology from **data durability**: durable queues and persistent deliveries are not enough for exactly-once; publisher confirms and idempotency are essential parts of a reliable design.

## 13. Security and Internal Cluster Networking Operations

As node count grows, the attack surface grows too. Maintain these principles:

- **Erlang cookie** must be managed as an infrastructure secret; nodes/CLIs need the right cookie, never committed to Git, CI logs, or shell examples.
- Restrict **EPMD/distribution ports** to the cluster's network; never expose Erlang distribution to the Internet. With inter-node TLS, configure and verify certificates per architecture.
- Use **TLS for AMQP clients** across protected networks; verify hostname checks when LBs/DNS endpoints change.
- Give each application its own AMQP account and **least-privilege** vhost permissions; never share `guest`/administrator accounts.
- Maintain separate data volumes per node, backup/restore policies, and disk-loss recovery plans.
- Never upgrade RabbitMQ/Erlang/feature flags asynchronously outside supported upgrade windows; verify plugin compatibility.
- Never "force a fresh cluster" or wipe local metadata to bypass a **network partition** without analyzing consistency and data.

Stretching a cluster across high-latency regions degrades quorum queue performance and availability because consensus requires majority coordination. Typically keep members in low-latency failure domains and use cross-site mechanisms (such as Shovel/Federation/architectural event replication) instead of stretching a single RabbitMQ cluster over a WAN by default.

## 14. Test Matrix on an Isolated Test Cluster

A good runbook specifies **preconditions**, **actions**, **post-evidence**, and **stop/rollback criteria**. Only run node-kill, membership-change, network-partition, or data-migration drills in a **dedicated test cluster**, never in production or on shared brokers.

| Case | Setup / action | Expected condition |
| --- | --- | --- |
| **T1 — Bootstrap** | Start `mq-1`, then join `mq-2` and `mq-3`. | `cluster_status` lists all 3 running nodes with no abnormal alarms/partitions. |
| **T2 — Shared topology** | Provision exchange, queues, and bindings on test vhost. | Nodes observe consistent metadata per broker mechanics; AMQP clients route properly. |
| **T3 — Quorum queue** | Create a 3-member quorum queue across 3 nodes. | Verify leader and voting members; publish/consume with confirmations. |
| **T4 — Lose one member** | In test cluster, stop one node hosting a quorum queue member. | With 2/3 online and healthy cluster, queue resumes after failover; clients reconnect. |
| **T5 — Lose majority** | Only in isolated test, simulate a second member unavailable. | Verify the system **does not** assume the queue remains writable; observe bounded timeouts/failures. |
| **T6 — Add node** | Start `mq-4` and join cluster. | `mq-4` appears running; does not automatically hold replicas for existing queues. |
| **T7 — Replica relocation** | Using version-supported tooling, add/move replica off `mq-3`. | Replica on `mq-4` catches up, majority and leader healthy, critical queues remain available. |
| **T8 — Planned decommission** | Shift LB/clients, drain `mq-3`, then remove membership after checks. | `cluster_status` shows `mq-1`, `mq-2`, `mq-4`; business flow continues. |
| **T9 — Client reconnect** | Stop the test client's active endpoint. | App tries another endpoint without permanent stall; redeliveries are idempotent. |
| **T10 — Unknown confirm outcome** | Sever publisher connection with confirm in flight in test. | Outcome is not treated as "unpublished"; retry via logical event ID/outbox. |
| **T11 — Classic queue** | Create classic queue on test node, evaluate when node stops. | Clearly demonstrate lack of replication from cluster membership alone. |
| **T12 — Rollback** | When new node is unhealthy, halt membership change and restore LB/listeners per runbook. | Never use `reset`/`forget_cluster_node` as a default rollback step. |

### Never Use `Thread.sleep` to Prove Failover

In Java integration tests, use Awaitility or a timeout-bounded wait to observe the **end condition** (e.g., quorum queue resumes confirming publishes after stopping a test node, or the consumer persists the processed event in the DB). Never claim "failover finished" simply after waiting a fixed number of seconds.

Illustrative business assertion after test infrastructure intentionally changes state:

```java
String eventId = java.util.UUID.randomUUID().toString();
publisher.publish(eventId);

org.awaitility.Awaitility.await()
        .atMost(java.time.Duration.ofSeconds(30))
        .pollInterval(java.time.Duration.ofMillis(200))
        .untilAsserted(() ->
                org.assertj.core.api.Assertions.assertThat(
                        processedEventRepository.existsByEventId(eventId)
                ).isTrue());
```

`publisher` and `processedEventRepository` are illustrative practice components, not RabbitMQ APIs. This assertion measures **recorded business outcome**; checking publisher confirms or queue leader election requires **separate** corresponding checks.

## 15. Diagnosis: Multi-Node Cluster Still Failing

| Symptom | Common cause | How to inspect |
| --- | --- | --- |
| `join_cluster` node name error | DNS/hostname resolution, inconsistent shortname vs. longname. | `RABBITMQ_NODENAME`, peer hostnames, DNS from all nodes, CLI help. |
| `join_cluster` auth/comm error | Mismatched Erlang cookie, distribution port `25672`/EPMD `4369` blocked. | Safely inspect cookie, firewall, node logs, and Erlang distribution. |
| New node in membership but not running | Process not started or crashed, startup config/plugin failure. | `cluster_status`, `rabbitmq-diagnostics ping`, and that node's startup logs. |
| Node joined but data not "evenly spread" | Joining only alters membership; existing queue replicas not moved. | Inspect queue types, leaders, and voting members. |
| Quorum queue unavailable despite open broker port | Queue lost majority or leader election/replication error. | Quorum status, online members, network partitions, disk alarms. |
| Queue stops working after removing a node | Removed a needed member or failed to migrate replicas first. | Check queue placement, replica status, and decommission order. |
| Client still tries connecting to removed node | LB/DNS/address list/connection cache stale. | Per-instance endpoint lists, connection logs, and DNS TTL. |
| `PRECONDITION_FAILED` after node move | Declaring queue type/arguments different from existing topology. | Compare durable/type/DLX; perform controlled queue migration. |
| Duplicate events after failover | Consumer ACK lost before broker or publisher retried after confirm timeout. | Message ID, idempotency store, confirm/ACK logs, transaction boundary. |
| New node slows cluster down | Skewed leader placement, slow disk, or high network latency. | Per-node CPU/disk/network, queue leaders, replication lag, alarms. |
| CLI cannot see other node while HTTP UI opens | Management listener up, Erlang cluster connectivity broken. | `cluster_status`, distribution ports, partitions, and cookie. |
| Node "loses data" after restart | Nodename or data directory/volume changed; state not mounted properly. | Check identity/storage paths; never wipe volumes or re-bootstrap. |
| `forget_cluster_node` fails or causes risk | Target not properly offline, quorum/metadata impacted, different version workflow. | Stop action, gather state, follow current version's playbook. |
| Quorum queue path fails during maintenance | LB health check tests only broker TCP, not queue readiness. | End-to-end publish/consume, quorum status, publisher confirms. |

### Effective Investigation Order

1. **Confirm exact cluster, node, and version**; avoid running CLI commands against the wrong environment.
2. **Check membership and running nodes** via `rabbitmqctl cluster_status`.
3. Check **inter-node networking**: DNS, nodenames, Erlang cookie, EPMD/distribution ports.
4. Check **queue types and leaders/members** of affected queues, not just running node counts.
5. Check broker alarms, disk/CPU/memory, replication, and recent startup/connection errors.
6. Check client endpoints, TLS, auth/vhosts, confirms/acks/retries, and business outcomes.
7. Decide when to pause/rollback. **Never** run `reset` or `forget_cluster_node` repeatedly hoping errors disappear.

## 16. Pre- and Post-Change Checklist for Production Nodes

### Before Changes

- [ ] Approval, owner, maintenance window, version-specific documentation, and rollback plan ready.
- [ ] Recorded baseline `cluster_status`, queue inventory, leaders/replicas, alarms, connections, and publish/consume rates.
- [ ] Verified hostnames, short/long node names, Erlang cookie, compatible RabbitMQ/Erlang versions, and feature flags.
- [ ] Inter-node ports/naming/TLS/firewalls verified on **the actual network**.
- [ ] Separate storage per node, sufficient space, backup/restore policy verified.
- [ ] Quorum/stream replicas and classic queue data evaluated **per critical queue**.

### While Adding a Node

- [ ] New node brings no data state from another cluster that must be preserved.
- [ ] Join performed via the proper workflow for the RabbitMQ version or operator; never reset another production node.
- [ ] New node is running and visible in membership from multiple observation points.
- [ ] Replicas/leaders needing relocation have been placed and verified healthy.
- [ ] Clients/LB/DNS updated appropriately with reconnect and business-flow verification.

### Before and After Removing a Node

- [ ] Target node holds no needed queue/stream members or unmigrated local data without a safe plan.
- [ ] Majority of all critical quorum queues preserved at every step.
- [ ] New client connections routed elsewhere and open sessions have a drain/terminate plan.
- [ ] `unacked` messages and pending publisher confirms handled via idempotency/retry.
- [ ] Distinguish planned removal from offline recovery; never substitute `forget_cluster_node` for data evaluation.
- [ ] Post-change membership matches target; no abnormal partitions/alarms.
- [ ] Tested with new event IDs and verified business outcome; DLQ, backlog, confirms, and consumer ACKs within thresholds.
- [ ] Monitoring, dashboards, metrics targets, backups, secrets, DNS/LB, and old node infrastructure updated.

## 17. Self-Check Questions

1. Does a cluster with three RabbitMQ nodes guarantee every classic queue has three copies? Why?
2. Distinguish cluster membership from quorum queue voting members and leader.
3. Why does successfully adding `mq-4` not prove it holds a replica of `orders.created.q`?
4. What requirements around nodename, DNS, Erlang cookie, firewalls, and storage must be met before joining a cluster?
5. How does `RABBITMQ_ERLANG_COOKIE` relate to `spring.rabbitmq.password`?
6. When a quorum queue has three voting members, what is the minimum available to hold majority? If shrunk to two voting members, what changes?
7. Why shouldn't `rabbitmqctl reset` be run on a production node without inventorying its data?
8. What scenario does `rabbitmqctl forget_cluster_node` normally belong to, and why shouldn't it be used to "cure" every network partition?
9. Does draining a node mean it has been removed from the cluster? Why is draining insufficient if the node still holds needed replicas?
10. Before deleting `mq-3` in `mq-1, mq-2, mq-3`, what must happen for `mq-4` to truly take over its data role?
11. Why can an AMQP client reconnecting to another node still fail to publish when a quorum queue lacks majority?
12. In Spring Boot, what does `spring.rabbitmq.addresses` help with when a node goes down? Does it migrate an active connection automatically?
13. When a publisher loses connection before confirm, can you conclude the broker didn't receive the message? What safeguard fits?
14. When a consumer loses connection before ACK, why should the handler be idempotent?
15. Why can stretching three cluster nodes across a high-latency WAN hurt quorum queues?
16. If `cluster_status` reports all nodes running yet the workflow still fails, which other layers must be checked?

## 18. Practice Exercises

**Exercise A — Build a test cluster:** create three nodes `mq-1`, `mq-2`, `mq-3` with dedicated data volumes, securely provisioned cookie, and working DNS. Use manual join or version-supported automatic peer discovery. Save `cluster_status` from each node and verify matching running membership.

**Exercise B — Quorum queue and failover:** in a test vhost, provision a three-member quorum queue, send persistent messages with distinct `eventId`s, and verify publisher confirms/consumer outcomes. Stop **one test node**; await results with a bounded timeout; note leader election and potential redeliveries. Restore the node and verify healthy state. Never intentionally break majority on a system holding real data.

**Exercise C — Planned node replacement:** add `mq-4`, check membership; use version-appropriate tooling to migrate the quorum queue replica off `mq-3` and wait for catch-up; update client addresses or LB; drain the node, remove membership per runbook, and verify the cluster leaves `mq-1, mq-2, mq-4`. Record evidence that **data placement was handled before membership removal**.

**Exercise D — Recovery decision table:** analyze two scenarios: (1) `mq-3` is healthy and slated for decommission; (2) `mq-3` lost its data/cannot boot. Write two separate runbooks noting when `reset` applies, when `forget_cluster_node` may be considered, stop thresholds on quorum loss, and data-protection steps.

In all exercises, never include Erlang cookies, AMQP passwords, or private keys in reports; log only node names, versions, health signals, and synthetic message IDs.

**Completion criteria:** learners can initialize a RabbitMQ cluster in a lab, add nodes and verify membership, understand that **new nodes do not automatically inherit all replicas**, design procedures to move queue/stream data and client traffic before removing nodes without losing quorum queue majority, and distinguish planned removal from offline-node recovery. Verification must rely on RabbitMQ diagnostics, publisher confirms, consumer acknowledgements, and Java/Spring AMQP business outcomes rather than merely "node running" status.
