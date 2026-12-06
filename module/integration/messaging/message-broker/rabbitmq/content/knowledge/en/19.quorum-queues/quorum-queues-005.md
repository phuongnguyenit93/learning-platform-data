# Replica Distribution by Node and Failure Domain in RabbitMQ Quorum Queues

## 1. Why Can Three Replicas Still Fail to Survive a Single AZ Outage?

Suppose a RabbitMQ cluster has **5 nodes** spread across three Availability Zones (AZs). Order Service declares a quorum queue `orders.critical` with three members. Each member stores a replica of the Raft state of **the same queue**. Many teams hear "three replicas, tolerates one node failure" and infer "losing one AZ is also tolerated."

This reasoning is **not always true**. If two members are in AZ-A and the final member is in AZ-B, an AZ-A outage leaves the quorum queue with only **one out of three members**, unable to form a majority, and it will **stop serving operations that require quorum**. The RabbitMQ cluster may still have multiple live nodes, but **that specific queue does not have a majority**.

~~~mermaid
flowchart TB
    subgraph A["AZ-A failed"]
      N1["node-1<br/>orders.critical member 1"]
      N2["node-2<br/>orders.critical member 2"]
    end
    subgraph B["AZ-B"]
      N3["node-3<br/>orders.critical member 3"]
    end
    subgraph C["AZ-C"]
      N4["node-4<br/>does not host this queue"]
      N5["node-5<br/>does not host this queue"]
    end
    N1 --- N2
    N2 --- N3
    N3 -.-> N4
    N3 -.-> N5
~~~

Here **the cluster has 3 live nodes after AZ-A fails**, yet `orders.critical` alone has only **1/3 members** remaining. HA must be evaluated **per quorum queue**, rather than looking only at total cluster nodes.

This lesson belongs to the **Quorum queue** chapter in the module on building asynchronous messaging with RabbitMQ: exchange/queue/binding/routing, Java or Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-lettering, quorum queues, security, flow control, and cluster operations.

> **Principle:** Replica count determines how many node faults can be tolerated; **replica placement across failure domains** determines *which type of outage* can be survived. Leader balancing is a separate concern and does not automatically change the set of nodes storing data.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **RabbitMQ cluster nodes**, **quorum queue members**, **leader**, **followers**, and **failure domains**.
2. Calculate Raft majority for group sizes 1/3/5/7 and know when a queue loses quorum.
3. Design member placement across **nodes, VM hosts, racks, and AZs** to guard against correlated failures.
4. Explain why a 5/7-node cluster does not mean every queue has 5/7 replicas.
5. Understand how RabbitMQ chooses members **by default prior to version 4.4**.
6. Configure **availability-zone-aware member placement starting in RabbitMQ 4.4** using node tags and policy/configuration.
7. Distinguish `queue-leader-locator` from `member-placement-tag` and `rabbitmq-queues rebalance quorum`.
8. Inspect membership/leader via `rabbitmq-queues quorum_status` and diagnostic commands.
9. Change membership safely using `add_member`, `delete_member`, `grow`, `shrink`, and a migration plan.
10. Understand the limits of **Continuous Membership Reconciliation (CMR)** and why joining a node does not automatically create new replicas.
11. Build appropriate Java Client and Spring AMQP quorum queue declarations.
12. Choose the number of replicas based on availability targets, cross-AZ latency, I/O, and operations.
13. Test node/AZ failures, publisher confirms, and consumer recoveries in an isolated lab.
14. Establish monitoring, runbooks, and checklists to prevent majority loss during maintenance.

## 3. Three Structural Layers That Must Not Be Equated

| Concept | Example | Meaning |
| --- | --- | --- |
| **Cluster** | `rabbit@node-a`…`rabbit@node-e` | Group of broker nodes belonging to the same RabbitMQ cluster |
| **Quorum queue** | `orders.critical` | A logical queue |
| **Member/replica** | A Raft member on node-a | A Raft state replica of the logical queue |
| **Leader** | Queue member on node-b | Coordinates/writes and then replicates to followers |
| **Follower** | Queue members on node-a, node-c | Receives the Raft log and can stand for leader election |
| **Failure domain** | AZ-A, rack-2, physical host-7 | Group of resources that can fail together |
| **Client connection** | Java app connected to node-e | Entry point into the cluster, not required to be a node holding a replica |
| **Vhost** | `/orders` | Namespace/permissions scope, not a physical fault domain |

### 3.1. One Queue Is Not One Replica on Every Node

A cluster has 7 nodes, and a quorum queue uses `x-quorum-initial-group-size=3`. By default **only three nodes** store members of that queue; the remaining four nodes do not hold that queue's data. A node without a member can still accept a client connection and route operations to the leader via cluster routing.

### 3.2. One Node Holds Members of Many Queues

A RabbitMQ node typically hosts hundreds or thousands of members belonging to **different quorum queues**. "One member per queue per node" means **a specific queue** does not place two members on the same RabbitMQ node; it does **not** mean a node may only host one queue.

### 3.3. The Leader Is a Member, Not a Fourth Replica

For a three-member queue:

~~~text
orders.critical:
  member @ node-a = leader
  member @ node-b = follower
  member @ node-c = follower

Replication factor = 3, not 1 leader + 3 replicas.
~~~

Leader changes do not automatically add to or move the queue's membership.

## 4. Raft Majority: Condition to Continue Operating

RabbitMQ quorum queues use Raft consensus. Let `N` be the number of **configured members for the queue**. Majority is:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

The number of members that can simultaneously be unavailable under a simple failure model while preserving majority is:

\[
F_{\max} = N - Q = \left\lfloor \frac{N-1}{2} \right\rfloor
\]

| Members N | Majority Q | Max members that can be lost while still operating | Assessment |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | Lab/single-node, **no HA** |
| 2 | 2 | 0 | Does not help survive one node failure |
| 3 | 2 | 1 | Default and common HA choice |
| 4 | 3 | 1 | No better than 3 in node fault tolerance |
| 5 | 3 | 2 | Tolerates two node faults |
| 6 | 4 | 2 | No better than 5 in node fault tolerance |
| 7 | 4 | 3 | Requires weighing significant overhead |

### 4.1. Per-Queue Majority, Not Cluster Majority

A 5-node cluster has queue A members at {1,2,3} and queue B at {3,4,5}. If nodes 1 and 2 fail:

- Queue A: only member 3 remains → **1/3, unavailable**.
- Queue B: members 3,4,5 are all alive → **3/3, available**.
- Overall cluster: 3/5 nodes remain → **do not conclude both queues share the same state**.

Other metadata/distributed features have their own quorums, but the membership of **the specific quorum queue** determines whether operations on that queue can proceed.

### 4.2. When Majority Is Lost

RabbitMQ prioritizes data safety/consistency over accepting writes without consensus. If quorum is lost, publisher confirmations or consumer/queue operations requiring majority may stall/fail/become unavailable. Do **not** force clients to publish/ACK to "bypass Raft," and do not assume a queue is empty just because the UI does not return a Ready count.

You must restore the original majority per the runbook or a specialized recovery procedure with data assessment. **Do not delete/redeclare a queue that has lost quorum** as a routine remediation step.

## 5. Failure Domains: Multiple Nodes Do Not Imply Independence

A **failure domain** is a group of resources likely to go down at the same time due to the same root cause.

~~~mermaid
flowchart TB
    REG["Cloud Region / DC"]
    REG --> ZA["AZ-A"]
    REG --> ZB["AZ-B"]
    REG --> ZC["AZ-C"]
    ZA --> RA["Rack / switch A"]
    ZB --> RB["Rack / switch B"]
    ZC --> RC["Rack / switch C"]
    RA --> H1["Physical host A1"]
    RA --> H2["Physical host A2"]
    RB --> H3["Physical host B1"]
    RC --> H4["Physical host C1"]
    H1 --> P1["RabbitMQ node/pod 1"]
    H2 --> P2["RabbitMQ node/pod 2"]
    H3 --> P3["RabbitMQ node/pod 3"]
    H4 --> P4["RabbitMQ node/pod 4"]
~~~

| Failure domain | Example | A single outage takes out |
| --- | --- | --- |
| RabbitMQ process/node | Erlang VM crash | One broker node |
| VM/physical host | Host kernel/power/disk | All RabbitMQ processes on that host |
| Rack/ToR switch | Switch or rack power failure | Multiple hosts/nodes |
| Availability Zone | Power/network/site outage | All nodes in that AZ |
| Region | Cloud region outage | Multiple AZs in the same region |
| Shared dependency | DNS, credentials, KMS, storage control plane | Can impact multiple AZs even when replicas are spread |

**Three RabbitMQ pods on the same Kubernetes worker node** are three processes, yet share the same host failure domain. **Three pods on three workers in the same AZ** still share the same AZ failure domain. PVCs on the same shared storage backend can also create concentrated risk, even if the pods sit on different nodes.

### 5.1. Define Availability Targets Before Designing

- Want to survive **one RabbitMQ node crash**? Three members on three independent RabbitMQ nodes is the baseline.
- Want to survive **one dead physical host**? Ensure each member resides on a different host.
- Want to survive **losing one entire AZ**? Allocate members so that after losing **any single AZ**, a majority still remains.
- Want to survive **losing an entire region**? You may need multi-cluster DR, Federation/Shovel, outbox/replay, and separate RPO/RTO; do not by default stretch a single RabbitMQ cluster across a WAN with high latency/packet loss.

## 6. Good Case: Three Members Across Three AZs

~~~mermaid
flowchart LR
    subgraph A["AZ-A"]
      A1["node-A<br/>member / leader"]
    end
    subgraph B["AZ-B"]
      B1["node-B<br/>member / follower"]
    end
    subgraph C["AZ-C"]
      C1["node-C<br/>member / follower"]
    end
    A1 <-->|"Raft replication"| B1
    A1 <-->|"Raft replication"| C1
~~~

Any single AZ going down leaves the queue with **two out of three members**, enough for majority. If AZ-A (leader) dies, the two remaining followers can elect a new leader. If a follower AZ-B dies, leader AZ-A and follower AZ-C still form a majority.

### 6.1. Required Accompanying Conditions

- Network connectivity and latency between AZs are stable.
- Replicas have caught up and are all healthy before performing maintenance.
- Publishers use publisher confirms and retry `UNKNOWN` with a stable event ID.
- Consumers send manual ACK after business commit + idempotency.
- Do not perform additional node maintenance while quorum is already degraded at 2/3.
- Sufficient resource headroom exists in the two remaining AZs to carry the workload when one AZ fails.

### 6.2. Surviving One AZ Loss Does Not Mean Zero Brief Disruption

Leader failover, TCP reconnection, consumer registration, and queue operations may slow down or time out during leader re-election. HA means **being able to recover service with a majority**, not zero-millisecond interruption or exactly-once delivery.

## 7. Bad Case: Three Members Concentrated in One AZ

Suppose a 7-node cluster has all members of a queue placed on three nodes in AZ-A. Quorum 3/3 is healthy while each node runs individually, yet an **AZ-A outage takes out all members**. Nodes in AZ-B/AZ-C hold no copy to recover the queue.

| Layout of three members | Loss of AZ-A | Queue after outage |
| --- | --- | --- |
| A:1, B:1, C:1 | 2/3 remain | Has majority |
| A:2, B:1, C:0 | 1/3 remains | No majority |
| A:3, B:0, C:0 | 0/3 remain | No majority |
| A:1, B:2, C:0 | 1/3 remains | No majority |
| A:0, B:1, C:2 | 3/3 remain | Has majority if A fails, but **not** if C fails |

Therefore, advice like **"deploy the broker cluster across three AZs" is not enough**. You must check the **member distribution of each queue**.

## 8. Five-Member Group: Why Can a 2–2–1 Distribution Make Sense?

A queue with five members requires `Q=3`. Across three AZs, consider the distribution:

~~~text
AZ-A: 2 members
AZ-B: 2 members
AZ-C: 1 member

Lose AZ-A: 3/5 remain -> available
Lose AZ-B: 3/5 remain -> available
Lose AZ-C: 4/5 remain -> available
~~~

A 2–2–1 distribution survives the loss of **any single AZ**, provided members are hosted on separate RabbitMQ nodes within each AZ. It does **not** survive losing all of AZ-A **plus** an additional node in the other two AZs if the resulting online count drops below 3.

### 8.1. A Five-Member Layout That Does Not Survive AZ Loss

~~~text
AZ-A: 3
AZ-B: 1
AZ-C: 1
~~~

Loss of AZ-A ⇒ 2/5 remain, the queue loses majority. Replica count=5 allows losing **two members**, yet AZ-A holds **three correlated members**.

### 8.2. The General Placement Condition

Given member count `N`, majority `Q`, and `n_z` as the number of members in AZ `z`, to survive losing **any single AZ**:

\[
N - \max_z(n_z) \ge Q
\]

Or equivalently:

\[
\max_z(n_z) \le N - Q
\]

- For N=3, Q=2 ⇒ at most **1 member** per AZ; requires ≥3 AZs.
- For N=5, Q=3 ⇒ at most **2 members** per AZ; a 2/2/1 layout satisfies this.
- For N=7, Q=4 ⇒ at most **3 members** per AZ; a 3/2/2 layout satisfies this.

This check must be performed **against the actual members of each queue**, not merely the total node count in the cloud account.

## 9. Two AZs Do Not Guarantee Surviving Any AZ Loss

A 3-member queue across two AZs must have a 2/1 or 3/0 distribution. Losing the AZ holding the majority leaves the queue with at most one member. Similarly, 5 members across two AZs are usually 3/2 or 4/1, so one AZ still holds a majority.

~~~text
Two AZ:
  AZ-A: 2 quorum members
  AZ-B: 1 quorum member

If AZ-A fails => 1/3, unavailable.
If AZ-B fails => 2/3, available.
~~~

**Having RabbitMQ nodes in every AZ does not mean losing any AZ is safe.** For AZ-level tolerance of *any* single site, at least **three independent failure domains** is the practical design for a 3- or 5-member Raft group.

## 10. Choosing 3 or 5 Members?

| Criterion | Three members | Five members |
| --- | --- | --- |
| Majority | 2 | 3 |
| Tolerated node faults | 1 | 2 |
| AZ loss with proper placement | 3 AZs x 1 | 3 AZs as 2/2/1 |
| Disk footprint per queue | ~3 copies of log/state | ~5 copies of log/state |
| Network replication | 2 followers | 4 followers |
| Latency/quorum commits | Depends on RTT to the 2nd member | Depends on RTT/IO to the 3rd member |
| CPU/memory per queue | Lower | Higher |
| Suitable scenarios | Most queues needing HA | Critical events requiring tolerance of 2 node faults |
| Trade-offs | Less tolerance during maintenance | Extra resources and operational effort |

RabbitMQ docs recommend **a small odd number**; the default group size is 3, increasing to 5 when the failure model demands it and infrastructure/latency can handle it. Avoid picking 7 just because "more replicas is safer": increasing members increases logs, network fanout, and consensus overhead.

### 10.1. Why Is Four Members No Better Than Three for Availability?

N=4 requires Q=3, tolerating only **1 member loss** just like N=3 requiring Q=2. Thus four members add replication overhead without increasing tolerated node faults. The same holds for six versus five regarding node-failure count.

### 10.2. Replication Factor Is Not Database Backup Count

Raft replicas provide HA and data safety against **node failure**, yet do not protect against all logic errors: poison messages, accidental `queueDelete`, deleted topology, misconfigured expiry policies, lost credentials, or unroutable publishes. Backups/outbox/DR and change controls remain necessary.

## 11. Member Count at Declaration: `x-quorum-initial-group-size`

A new quorum queue defaults to **group size 3**, if the cluster has enough suitable nodes. To specify it in an AMQP 0-9-1 declaration:

~~~java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");
args.put("x-quorum-initial-group-size", 3);

channel.queueDeclare(
    "orders.critical",
    true,   // durable
    false,  // non-exclusive
    false,  // non-auto-delete
    args
);
~~~

This is a **code snippet**, not a complete Java class. Quorum queues require durability and do not support being exclusive as a temporary single-client queue.

### 11.1. Group Size Is Per Queue, Not for the Whole Cluster

With a 5-node cluster:

~~~text
Cluster members:     rabbit@a, rabbit@b, rabbit@c, rabbit@d, rabbit@e
Queue group size:    3
Queue members:       e.g., rabbit@a, rabbit@c, rabbit@e
Other cluster nodes: rabbit@b, rabbit@d (do not host this queue)
~~~

Choosing `group-size=5` means each new queue can have 5 members in a cluster meeting the criteria. You should not do so merely because the cluster has 5 nodes; you must calculate the footprint of **number of queues × number of members**.

### 11.2. Do Not Declare Queues While the Cluster Is Half-Formed

RabbitMQ docs note that when a cluster does not yet have enough online nodes, a queue declaration may not achieve the intended topology/replication. With group size 3, you should **wait for all three nodes to be ready** and check `quorum_status` before sending critical traffic. In environments with asynchronous provisioning, do not assume a queue has 3 members just because the code passed `x-quorum-initial-group-size=3`.

### 11.3. Do Not Change Group Size by Redeclaring

Once a queue exists, do not treat a second `queueDeclare` with a new group size as an operation to add members. RabbitMQ performs property equivalence checks and tracks optional x-arguments attached to declarations. **Membership of an existing queue** is managed via `rabbitmq-queues add_member`/`delete_member` or CMR (when enabled), not by changing a number in code and restarting the app.

## 12. Default Placement Before RabbitMQ 4.4: Not AZ-Aware

On RabbitMQ 4.3 and earlier, when a cluster has **more nodes than the group size**, the broker selects a set of members from suitable nodes, but **has no failure domain/AZ information** in its default algorithm.

Key rules to remember:

- The member set is chosen at declaration time; when group size is smaller than cluster size, nodes are picked by the broker's mechanism, not by the operator's cloud labels.
- Under default behavior, the node **to which the client declaring the queue is connected** is always included in the selected member set.
- Remaining nodes are chosen from the cluster, preferring online nodes.
- As a result, two or three members may end up in the same AZ even though the cluster spans multiple AZs.

~~~mermaid
flowchart TB
    APP["Migration job / RabbitAdmin<br/>always connects to rabbit@node-a"]
    APP --> N1["node-a (AZ-A)<br/>member of every newly declared queue"]
    N1 --> Q1["orders.1"]
    N1 --> Q2["orders.2"]
    N1 --> Q3["orders.3"]
    N1 --> Q4["orders.4"]
    N1 --> Q5["..."]
~~~

### 12.1. Why Can Migrations Over One Connection Create a Hotspot?

If a tool imports 500 quorum queues with group size 3 into a 7-node cluster using **a single connection to node-a**, node-a can become a member of **every queue**, even if leaders are balanced across other nodes. Node-a will bear disproportionate disk/log replication and queue membership overhead.

**Risk mitigation for older versions:** distribute declaration connections across multiple RabbitMQ nodes, audit placement after deployment, and use membership management to fix skewed queues. Do not confuse `queue-leader-locator=balanced` with member distribution.

### 12.2. Existing Queues Do Not Automatically "Jump" to Less Loaded Nodes

When a new node joins the cluster, existing quorum queues do not automatically increase their member count or migrate to the new node just because the cluster grew. An explicit operator action or **Continuous Membership Reconciliation** enabled with an appropriate target is required.

## 13. RabbitMQ 4.4+: Availability Zone-Aware Member Placement

Starting in **RabbitMQ 4.4**, the broker supports using **node tags** to place quorum queue members in a balanced way across failure domains. This feature addresses the weakness of older default placement where members of the same queue could pile into one AZ.

### 13.1. Defining a Zone Tag on Each RabbitMQ Node

In each node's `rabbitmq.conf`:

~~~ini
# rabbit@node-a (in AZ-A)
node_tags.az = az-a

# On rabbit@node-b, use:
# node_tags.az = az-b

# On rabbit@node-c, use:
# node_tags.az = az-c
~~~

This is a **per-node illustrative snippet**: do not put all three `node_tags.az` values in the same config; each node needs the exact value of the physical failure domain where it runs. When changing node tags/config, apply via an appropriate rollout/rolling restart procedure and verify the tags recognized by the broker.

### 13.2. Enabling Placement Tag via Cluster Configuration

~~~ini
# rabbitmq.conf (RabbitMQ 4.4+)
quorum_queue.member_placement_tag = az
~~~

The value `az` is the **key name** of the node tag, not a specific node's value like `az-a`.

### 13.3. Enabling via Queue Policy

~~~bash
rabbitmqctl set_policy lab-qq-az \
  '^lab[.]qq[.]' \
  '{"member-placement-tag":"az"}' \
  --apply-to queues \
  --priority 10
~~~

This example is solely for a lab vhost/broker and the `lab.qq.` queue regex prefix. In multi-vhost clusters, add `-p <vhost>` in the CLI-supported position, and do not apply broadly in production without auditing first.

### 13.4. Optional Argument at Queue Declaration

In RabbitMQ 4.4+, an optional argument can be used:

~~~java
Map<String, Object> arguments = new HashMap<>();
arguments.put("x-queue-type", "quorum");
arguments.put("x-quorum-initial-group-size", 3);
arguments.put("x-member-placement-tag", "az");
channel.queueDeclare(
    "lab.qq.orders.az-aware",
    true, false, false, arguments);
~~~

**Do not use `x-member-placement-tag` on older broker versions** and assume the tag will work; verify RabbitMQ 4.4+ and the actual node tags configuration.

### 13.5. Configuration Precedence in RabbitMQ 4.4

If multiple places declare the tag key:

~~~text
operator policy
    > user policy
    > x-member-placement-tag queue argument
    > quorum_queue.member_placement_tag rabbitmq.conf
~~~

This is the **precedence specific to member-placement-tag**; do not generalize it to all RabbitMQ policy properties.

### 13.6. Result with 7 Nodes / Three AZs

~~~text
AZ-A: node-a1, node-a2, node-a3
AZ-B: node-b1, node-b2
AZ-C: node-c1, node-c2

Queue x-quorum-initial-group-size=3
Desired:
  1 member in AZ-A
  1 member in AZ-B
  1 member in AZ-C
~~~

RabbitMQ 4.4 selects members distributed across tag values (when configuration/conditions are met). Within each AZ, the broker also employs a strategy to balance across nodes rather than piling every member onto one node.

### 13.7. Mandatory Caveats

- A node **missing a tag** is treated as its own separate group, not automatically assigned to a desired AZ.
- If no node has the configured tag, the broker **logs a warning and falls back to default placement**.
- When AZ-aware placement is in effect, the node the client connects to **is not necessarily** a member.
- `queue-leader-locator` still decides leader selection among the selected members.
- If there are not enough distinct AZs for the group size, do not expect every member to have its own AZ; audit the actual layout.
- Node tags are **operator-supplied metadata**. Wrong tags will still cause the scheduler to pick the wrong physical domain.
- Enabling a new tag/policy should not be assumed to automatically migrate all members of **existing queues**. Inspect and adjust membership as a migration.

## 14. Comparing Placement Before and After 4.4

| Aspect | RabbitMQ 4.3 or earlier | RabbitMQ 4.4+ with AZ-aware enabled |
| --- | --- | --- |
| Knows node AZ/rack | No built-in `member-placement-tag` like 4.4 | Yes via `node_tags.<key>` |
| Initial placement | Declaring node + chosen nodes | Distributed across tag values |
| Declaring client node always holds a member? | Under default placement, yes | **Not required** |
| Leader locator | `client-local`/`balanced` | Still applies **after member selection** |
| Auto-fixes all old queues? | No | **Should not be assumed** |
| Still need to check `quorum_status`? | Yes | **Still yes** |
| Automatically tolerates single AZ loss? | Not guaranteed | Can be designed properly if tags, N, and topology align |

RabbitMQ 4.4 is a newer version compared to many 4.3 or 4.2 clusters in operation. When reading deployment guides, explicitly note the **required version** instead of broadly claiming "RabbitMQ always spreads replicas across AZs automatically."

## 15. Leader Location ≠ Member Locations

Each quorum queue has **one leader** among its member set. Queue operations go through the leader and replicate to followers.

### 15.1. `queue-leader-locator`

Several ways to configure:

~~~bash
rabbitmqctl set_policy lab-qq-leaders \
  '^lab[.]qq[.]' \
  '{"queue-leader-locator":"balanced"}' \
  --apply-to queues \
  --priority 20
~~~

~~~ini
# rabbitmq.conf
queue_leader_locator = balanced
~~~

~~~java
args.put("x-queue-leader-locator", "balanced");
~~~

Common values:

- `client-local`: chooses the queue-creating client's node as leader **if applicable among the selected members**; this is the default leader-locator.
- `balanced`: attempts to balance the count of **quorum queue leaders** across nodes. Per RabbitMQ documentation, when total queues are below around **1000**, it picks the node with the fewest leaders; above the threshold, selection may become random to reduce computation cost.

### 15.2. What Problem Does Leader Balancing Solve?

A node hosting too many leaders can incur more publish/consume routing, Raft coordination, and disk/network work than other nodes. `balanced` or rebalance reduces that skew **within the existing member set**.

### 15.3. What Does It Not Solve?

- Does not move a member from AZ-A to AZ-C.
- Does not turn a 3-member queue into a 5-member queue.
- Does not ensure every queue has members in all three AZs.
- Does not change Kubernetes topology/affinity.
- Does not guarantee lower publisher confirm latency if inter-AZ network remains slow.

### 15.4. An Easy-to-Verify Example

~~~text
Queue orders.critical:
  members: node-a (AZ-A), node-b (AZ-A), node-c (AZ-B)
  leader : node-a

After rabbitmq-queues rebalance quorum:
  members: node-a (AZ-A), node-b (AZ-A), node-c (AZ-B)
  leader : may move to node-c

Losing AZ-A still leaves 1/3 -> NO QUORUM.
~~~

Changing the leader **does not** alter the majority calculation when AZ-A fails.

## 16. `rabbitmq-queues rebalance quorum` Differs from Member Migration

~~~bash
# Balance quorum queue leaders:
rabbitmq-queues rebalance quorum

# Select only a subset of queues, for example:
rabbitmq-queues rebalance quorum --queue-pattern "orders.*"
~~~

Effect: adjusts **leader distribution** across existing members. It **does not change which nodes hold members**.

To move a member off an old node onto a new node, you must use **membership management**:

~~~text
add new member -> verify synced/quorum
remove old member -> verify desired layout
~~~

Do not run rebalance and report that "replicas have been moved to three AZs." To verify, run `rabbitmq-queues quorum_status` on each queue.

### 16.1. When to Rebalance Leaders?

- After a cluster restart/rolling upgrade, if leaders clustered onto a few nodes.
- When certain nodes are overloaded on CPU/network even though disk replication members are balanced.
- After membership migration, if leader placement is skewed.
- Before/after maintenance when hotspots need reduction, inside a monitored maintenance window.

Rebalancing can trigger leader transitions that affect latency; do not run it continuously every few seconds without metrics proving a need.

## 17. Managing Members: `add_member`, `delete_member`, `grow`, `shrink`

RabbitMQ provides commands to modify group membership while a queue **currently has quorum**.

~~~bash
# Add a member for a queue on a target node:
rabbitmq-queues add_member \
  --vhost "/orders" "orders.critical" "rabbit@node-c"

# Remove a member from an old node after verification:
rabbitmq-queues delete_member \
  --vhost "/orders" "orders.critical" "rabbit@node-a"

# Grow multiple queues onto a new node:
rabbitmq-queues grow "rabbit@node-new" all \
  --vhost-pattern "/orders" --queue-pattern "orders.*"

# Remove members belonging to a node about to be decommissioned:
rabbitmq-queues shrink "rabbit@node-old"
~~~

**These are CLI examples per RabbitMQ docs.** Depending on version, syntax supports `-p` or `--vhost` and filter switches; check `rabbitmq-queues <command> --help` and dry-run/impact checks if available in field tooling. Do not copy commands into production without auditing actual node names and queue ownership.

### 17.1. Procedure to Replace One Member on a 3-Member Queue

Suppose:

~~~text
Before:
  node-a (AZ-A), node-b (AZ-B), node-c (AZ-B)
Desired:
  node-a (AZ-A), node-b (AZ-B), node-d (AZ-C)
~~~

A procedure **only when all current members are healthy and majority is available**:

1. Provision/start `node-d` in AZ-C with stable storage/identity and cluster membership.
2. Verify the source queue has majority and pending publisher confirms are not stuck.
3. Run `add_member ... rabbit@node-d`, monitoring log replication and member online/sync status.
4. Wait for the new member to catch up to the leader and verify the queue is healthy; do not rush to delete right when the command returns.
5. Run `delete_member ... rabbit@node-c`.
6. Re-read `quorum_status`: node-a, node-b, node-d remain across the three AZs.
7. Run a canary publisher confirm + consumer manual ACK (if appropriate).
8. Monitor p95/p99 latency, disk/network, leader elections, and source backlog.

### 17.2. Quorum During Membership Changes

Membership changes are treated as queue state changes and **require quorum**. During the temporary expansion from 3 to 4 members, the majority of a 4-member group is **3**, so do not assume it can tolerate two node faults. Plan changes when members are healthy and maintenance does not overlap.

### 17.3. Avoid `forget_cluster_node` Without Verification

When permanently removing a cluster node, RabbitMQ may attempt to clean up related quorum queue memberships. However, if that node holds a critical member, hasty decommissioning can break majority. **Safer pattern:** add the new node, grow/relocate queue members, verify majority, and only then remove the old node.

## 18. Continuous Membership Reconciliation (CMR)

CMR is a mechanism by which RabbitMQ can **periodically check and attempt to grow membership** toward a target size when enabled. It **complements** explicit member management rather than replacing the operator's duty to verify failure domain layout.

### 18.1. Example Configuration

~~~ini
# rabbitmq.conf - reviewed operational example
quorum_queue.continuous_membership_reconciliation.enabled = true
quorum_queue.continuous_membership_reconciliation.target_group_size = 3
~~~

Per RabbitMQ 4.4 documentation, `enabled` defaults to **false**. When enabled, the queue leader periodically compares the current group size with the target; if members are short and eligible nodes exist, RabbitMQ attempts to grow.

### 18.2. Cases CMR Does Not Handle Automatically as Many Assume

- A **temporary member/node crash** does not immediately trigger automatic membership replacement. The node is expected to return.
- A rolling upgrade is not a default trigger to add replacement members.
- A permanently dead node may require **explicit removal**, unless the operator opts into auto-remove settings and has evaluated the impact.
- CMR mainly helps a group reach target size; it does not guarantee old queues are re-laid out according to a new AZ policy without migration.
- Target size=3 does not turn a 5-node cluster into five-member queues.

### 18.3. Trigger Signals

RabbitMQ docs describe reconciliation on an interval (default roughly **60 minutes**) and events such as a **new node joining the cluster**, node removal, or policy changes. Do not interpret "continuous" as searching for another node every second when a member disconnects.

### 18.4. CMR and AZ-Aware Placement

In RabbitMQ 4.4+, `member-placement-tag` and CMR can be combined, yet you must still measure **effective members** and real failover. Even though CMR tries to grow to the target size, it is not a promise to always replace a failed member with a node in another AZ within a fixed timeframe.

## 19. Leader Election and Follower Catch-Up on Node Failure

~~~mermaid
sequenceDiagram
    participant A as Leader node-A AZ-A
    participant B as Follower node-B AZ-B
    participant C as Follower node-C AZ-C
    participant P as Publisher
    P->>A: Publish M1
    A->>B: Replicate Raft log
    A->>C: Replicate Raft log
    B-->>A: Follower persisted
    A-->>P: Publisher confirm when majority safe
    Note over A: node-A fails
    B-->>C: Raft election
    Note over B,C: Majority 2/3 still reachable
    C-->>P: New leader accepts operations after recovery
    Note over A: node-A returns later
    C->>A: Incremental log catch-up
~~~

When a leader is lost, a follower is elected as leader **if quorum remains and election conditions are valid**. A returning follower catches up its Raft log; **you should not treat restarting a follower as recreating the queue**.

### 19.1. Publisher Confirm and Safety

RabbitMQ quorum queues confirm to the publisher once the publication meets quorum replication/commit requirements. For unconfirmed publications, the client may not know whether the broker stored them; the producer must retry with **the same business event ID** and the consumer must be idempotent. Do **not** equate a "publisher confirm ACK" with all followers having persisted the data.

### 19.2. Failover Can Cause Duplicate Deliveries

A consumer that has committed business state whose RabbitMQ ACK is lost during a node/connection failure may receive the same logical event again. Use an inbox/unique key and ACK after DB commit; do not rely on the `redelivered` flag for business deduplication.

### 19.3. If Only One Out of Three Members Remains

There is no majority: no leader has authority to commit operations normally. Prioritize **restoring the previous members/data**; abnormal force-delete/recovery commands can compromise data safety and require a dedicated disaster recovery procedure.

## 20. Network Latency: Cross-AZ HA Has a Cost

A quorum queue must replicate its Raft log to a majority. Network **p99 RTT**, jitter/packet loss, disk fsync, and leader placement all affect publisher confirm latency.

Per recent RabbitMQ clustering documentation, rough reference guidelines:

| RTT between broker nodes | Assessment |
| --- | --- |
| Less than 1 ms | LAN-like, recommended |
| 1–10 ms | Typical for AZs within the same region, can be suitable |
| 10–100 ms | Can work when carefully designed/monitored; latency will increase |
| Above 100 ms or significant packet loss | Generally not recommended for stretching one cluster; consider Federation/Shovel |

These are **qualitative documentation guidelines**, not guaranteed SLOs for every workload. Measure p99/pmax RTT and stability over several days, not just average ping over a few minutes.

### 20.1. Why Does Distance Affect Confirms?

With three members, the leader needs replication to **at least one follower** to reach a 2/3 majority. If the remaining follower in another AZ has high RTT and slow disk I/O, confirm latency rises. Optimizing by packing members into the same AZ can cut RTT but destroys **AZ failure tolerance**.

### 20.2. Region-Level Disaster Recovery Is a Different Problem

Multi-AZ within the same region is usually suitable for HA. Multi-region WAN clusters can face excessive RTT/partitions and must be evaluated separately. Federation/Shovel across RabbitMQ clusters, transactional outbox, backups, and business reconciliation serve DR with different RPO/RTO and do not offer the same semantics as a single quorum queue Raft group.

## 21. Capacity Planning: Replication Has a Cost for Every Queue

Suppose each quorum queue holds an average of 2 GiB of log/state to retain and the cluster has 1,000 queues, each with 3 members. A rough calculation:

\[
storageLogicalReplicated \approx 1000 \times 2\ GiB \times 3
  = 6000\ GiB
\]

This is a **very rough logical estimate**, excluding RabbitMQ Raft WAL/segments, log compaction, indexes, snapshots, filesystem overhead, backups, queue backlog spikes, or replication rebalancing. Actual disk footprint must be measured with load tests/metrics.

### 21.1. Not Only Total Disk, but Also Per-Node Disk Distribution

If all queues place one member on node-a, node-a can run out of disk quickly while other nodes have plenty of space. Capacity planning must therefore measure:

- Total member count **per node**.
- Total leader count **per node**.
- Data bytes/backlog **per node**.
- Cross-AZ Raft replication/network traffic.
- WAL/disk IOPS and filesystem latency.
- CPU/memory and number of quorum queue members.
- Cross-AZ network egress cost if charged by the cloud provider.
- Spare capacity after one AZ is lost (must not only be sufficient when all three AZs are healthy).

### 21.2. Capacity Table Under Failure States

| State | 3-member/AZ distribution | What to check |
| --- | --- | --- |
| Normal | A:1, B:1, C:1 | RTT, throughput, leader hotspots |
| AZ-A lost | B:1, C:1 | 2/3 majority, ability to bear full workload |
| AZ-B also lost | C:1 | **No quorum**, do not start other maintenance |
| AZ-A recovers | A catches up | Replication lag/disk and leader stability |
| AZ-D added | Queue still has A,B,C members | Adding/moving members requires a membership operation |

### 21.3. Why Not Just Increase to 7 Members?

Seven members can survive 3 member faults, yet every publication generates more replication traffic, consumes more nodes/disk, and increases network/liveness anomaly risk. RabbitMQ recommends a small group size, typically 3 or 5; 7 requires justification based on the failure model and queue count, not just "the more the better."

## 22. Kubernetes: Spreading RabbitMQ Pods Across Real Failure Domains

With the RabbitMQ Cluster Operator, **pod node placement** is governed by the Kubernetes scheduler and storage constraints. RabbitMQ only knows which nodes members run on; cloud AZ labels **do not automatically become RabbitMQ node tags prior to 4.4**.

### 22.1. Anti-Affinity by Physical Host

An illustrative fragment of **PodTemplateSpec** (not a full manifest to apply verbatim):

~~~yaml
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app.kubernetes.io/name: rabbitmq
          topologyKey: kubernetes.io/hostname
~~~

Goal: prevent RabbitMQ pods from being scheduled onto the same Kubernetes worker host. `matchLabels` is only an example; cross-check the **actual labels generated by the operator** before applying. Overly strict rules can leave pods `Pending` if there are insufficient nodes.

### 22.2. Topology Spreading Across Availability Zones

Another conceptual configuration in PodTemplateSpec:

~~~yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app.kubernetes.io/name: rabbitmq
~~~

Requirements: nodes are accurately labeled with zones, the scheduler has sufficient capacity, StorageClass/PVC topology supports the corresponding AZs, and labels match actual pods. The config above illustrates **Kubernetes mechanics** only, not a complete `RabbitmqCluster` CRD.

### 22.3. Two Distinct Spread Layers

1. **Kubernetes pod spread:** where do the RabbitMQ broker pods run?
2. **RabbitMQ member spread:** on **which broker nodes** does each quorum queue hold its members?

If broker pods are spread A/B/C yet a queue still has members A/A/B, an AZ-A failover still breaks it. On RabbitMQ 4.4+, you can use `node_tags.az` + `member-placement-tag=az`; on older versions or existing queues, you must audit/migrate membership.

### 22.4. Storage/PVC Matters More Than Labels on Paper

- PersistentVolumes must have volume topology matching the hosting AZ/node.
- When a pod restarts, the PVC/data of **the same RabbitMQ node identity** must be mounted properly so the existing Raft member can catch up.
- Do not treat Kubernetes recreating a pod with empty storage as equivalent to restoring the old follower.
- A zone outage can prevent PVCs from attaching in another AZ; quorum recovers using **the surviving members** rather than "teleporting" volumes.
- PodDisruptionBudgets and operator preStop hooks help stop voluntary disruptions from breaking majority; manual quorum-critical preflight checks during maintenance remain necessary.

## 23. Diagnostic Command Runbook Before Changing Placement

### 23.1. Identify Version, Cluster Members, and Health

~~~bash
rabbitmq-diagnostics version
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics -q alarms

# List quorum queues/queue types in a vhost:
rabbitmqctl list_queues -p "/orders" \
  name type messages_ready messages_unacknowledged consumers
~~~

### 23.2. Check Members/Leader of a Specific Queue

~~~bash
rabbitmq-queues quorum_status \
  --vhost "/orders" "orders.critical"
~~~

Inspect output for:

- Current queue leader.
- Configured members.
- Online/offline members and replication/sync health per CLI version.
- Node names of each member.
- On RabbitMQ **4.4** with an effective placement tag, the **AZ** column in the member table.

If CLI output changes, see `rabbitmq-queues quorum_status --help`. Do not build a production parser tied solely to a screenshot or a single fixed text layout.

### 23.3. Checks Before Stopping a Node

~~~bash
# Run on the node scheduled for maintenance, or pass -n targetNode:
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Verify initial replica sync has finished before draining:
rabbitmq-diagnostics \
  check_if_new_quorum_queue_replicas_have_finished_initial_sync
~~~

Per RabbitMQ Upgrade/Grow-then-Shrink docs, `check_if_node_is_quorum_critical` returns non-zero when stopping the target node would cause queues/streams/internal components to lose online quorum. Relying solely on "3/5 nodes healthy" is insufficient, because a queue may only span 3 nodes and have already lost one.

### 23.4. Combining with Physical Inventory

The RabbitMQ CLI knows node names; the operator needs to map:

~~~text
Rabbit node            Cluster node       Physical host      AZ
rabbit@orders-rmq-0    orders-rmq-0       worker-a1          az-a
rabbit@orders-rmq-1    orders-rmq-1       worker-b1          az-b
rabbit@orders-rmq-2    orders-rmq-2       worker-c1          az-c
rabbit@orders-rmq-3    orders-rmq-3       worker-a2          az-a
rabbit@orders-rmq-4    orders-rmq-4       worker-b2          az-b
~~~

In Kubernetes you can cross-check `kubectl get pods -o wide` and the node label `topology.kubernetes.io/zone`; on VMs/bare metal, pull from the equivalent CMDB/inventory. This is an **illustrative table**, not node names from a live cluster.

## 24. Placement Audit Rules for All Queues

A queue is considered **AZ-tolerant compliant** when:

1. The member set is fetched from **the live broker**, not from stale config files.
2. Node names are mapped to physical AZs.
3. Configured member count is `N`, majority `Q`.
4. For every AZ, the member count in that AZ `n_z` satisfies `N - n_z >= Q`.
5. All required members are online/synced with no double faults prior to maintenance.
6. The queue has sufficient disk/IO headroom if one AZ is lost.
7. Publisher/consumer recovery and outbox/inbox exist per business requirements.

### 24.1. Audit Pseudocode

~~~text
for each quorum queue q:
    members = rabbitmq_quorum_status(q).configuredMembers
    n = size(members)
    majority = floor(n / 2) + 1
    countByAz = group_count(members, nodeToAz)

    for (az, count) in countByAz:
        survivors = n - count
        if survivors < majority:
            ALERT "AZ_AT_RISK", q.name, az, survivors, majority

    if any member lacks physical AZ mapping:
        ALERT "UNKNOWN_FAILURE_DOMAIN", q.name

    if onlineMembers < majority:
        ALERT "NO_ONLINE_QUORUM", q.name

    if leaderConcentrationHigh or replicationLagHigh:
        ALERT "CAPACITY_OR_RECOVERY_RISK", q.name
~~~

This is an **illustrative algorithm**, not a directly executable program. Auditing can be implemented in monitoring/IaC validation from the Management API and node inventory. The fact that a queue has not broken today **does not prove** its layout can survive an AZ outage tomorrow.

### 24.2. Beware of Incorrect Tags

If node-A physically runs in AZ-A yet carries `node_tags.az=az-b`, broker 4.4 may compute a balanced distribution **against wrong metadata**. An independent audit from cloud/Kubernetes topology remains essential.

## 25. Java Client: Lab to Declare and Test Publishing/Consuming on a Quorum Queue

This is a Java 11+ program using `com.rabbitmq:amqp-client`. It declares a uniquely named queue per run with `group size=3`, publishes a persistent message awaiting publisher confirms, and consumes it with manual ACK.

**Requirement:** A lab RabbitMQ cluster with **three ready nodes**, and a user/vhost with declare, publish, and consume permissions. If run on a single-node broker, the code does not create 3-node HA and the placement test is **invalid**.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

public final class QuorumReplicaPlacementLab {

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        String host = System.getenv().getOrDefault(
            "RABBITMQ_HOST", "localhost");
        String vhost = System.getenv().getOrDefault(
            "RABBITMQ_VHOST", "/");

        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(host);
        factory.setPort(5672);
        factory.setVirtualHost(vhost);
        factory.setUsername(user);
        factory.setPassword(password);

        String suffix = UUID.randomUUID().toString()
            .replace("-", "");
        String queue = "lab.qq.placement." + suffix;

        try (Connection connection =
                 factory.newConnection("qq-placement-lab");
             Channel channel = connection.createChannel()) {

            Map<String, Object> options = new HashMap<>();
            options.put("x-queue-type", "quorum");
            options.put("x-quorum-initial-group-size", 3);

            // Omit x-member-placement-tag in the demo
            // so it also runs on older versions. On broker 4.4+,
            // zone placement should be provisioned by the operator.
            channel.queueDeclare(
                queue, true, false, false, options);

            channel.confirmSelect();

            String eventId = "evt-" + suffix;
            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .deliveryMode(2)
                    .contentType("text/plain")
                    .build();

            channel.basicPublish(
                "", // default exchange: routing key is the queue name
                queue,
                true, // mandatory
                props,
                eventId.getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(10_000L);

            GetResponse received =
                channel.basicGet(queue, false);

            if (received == null) {
                throw new IllegalStateException(
                    "Queue empty after confirmed publish: " + queue);
            }

            String actual = new String(
                received.getBody(), StandardCharsets.UTF_8);

            if (!eventId.equals(actual)) {
                throw new IllegalStateException(
                    "Unexpected message body: " + actual);
            }

            channel.basicAck(
                received.getEnvelope().getDeliveryTag(),
                false);

            System.out.println(
                "PASS logical delivery; queue=" + queue);
            System.out.println(
                "Inspect members with:");
            System.out.println(
                "rabbitmq-queues quorum_status --vhost "
                + vhost + " " + queue);

            // Do not auto-delete the queue:
            // operator inspects membership/AZ via CLI
            // and then explicitly cleans up this lab resource.
        }
    }
}
~~~

### 25.1. What Does This Lab Prove and Not Prove?

Proves:

- Java Client declares a durable quorum queue with the desired group size.
- Publisher confirm succeeds when the broker accepts the publication.
- Consumer can manually ACK a delivery.
- The queue is retained for the operator to inspect member distribution.

**Does not automatically prove**:

- Members actually reside in three AZs — must check `quorum_status` + physical node mapping.
- Zero data loss on AZ failure — requires fault testing on a lab cluster.
- Broker can never duplicate messages — lost publisher confirms and lost consumer ACKs still create duplicate windows.
- Queue automatically increases replicas if nodes are added.

### 25.2. Why Not Auto-Cleanup?

If the application ran `queueDelete` immediately after `basicAck`, inspecting layout/failover would be difficult. The lab retains **one UUID-named queue** that it created; the learner verifies membership and then uses CLI/UI to delete **that specific queue** when finished. Never delete production queues or delete by wildcard.

## 26. Spring AMQP: Topology Declaring a Quorum Queue

Spring Boot with `spring-boot-starter-amqp`, Java 17+:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuorumOrdersTopology {

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(
            "lab.spring.orders.events", true, false);
    }

    @Bean
    Queue ordersQuorumQueue() {
        return QueueBuilder
            .durable("lab.spring.orders.critical")
            .quorum()
            .withArgument("x-quorum-initial-group-size", 3)
            // Optional on RabbitMQ 4.4+ only:
            // .withArgument("x-member-placement-tag", "az")
            .build();
    }

    @Bean
    Binding ordersBinding(
            Queue ordersQuorumQueue,
            DirectExchange ordersExchange) {
        return BindingBuilder
            .bind(ordersQuorumQueue)
            .to(ordersExchange)
            .with("order.created");
    }
}
~~~

### 26.1. Why Not Configure "Replica Hosts" in a Spring Listener?

RabbitMQ selects members based on broker topology, version, and placement configuration; Spring `QueueBuilder` only declares **type/group size/optional arguments**. There is no `@RabbitListener(replicaNodeNames = ...)` field for an application to hand-pick physical nodes.

`RabbitAdmin` can redeclare topology after a reconnect, yet it **does not** migrate an existing queue's members to another AZ by editing Java code. Membership/placement must be administered on the broker.

### 26.2. Spring Listener ACK After Commit

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class OrderCriticalConsumer {

    private final OrderHandler handler;

    public OrderCriticalConsumer(OrderHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(
        queues = "lab.spring.orders.critical",
        ackMode = "MANUAL",
        concurrency = "1"
    )
    public void onMessage(Message msg, Channel ch)
            throws IOException {

        long tag = msg.getMessageProperties().getDeliveryTag();
        String eventId = msg.getMessageProperties().getMessageId();

        // Handler implements inbox/event ID + DB COMMIT.
        // On error, delegate to a dedicated exception/retry policy.
        handler.applyIdempotently(eventId, msg.getBody());

        ch.basicAck(tag, false);
    }

    public interface OrderHandler {
        void applyIdempotently(String eventId, byte[] body);
    }
}
~~~

This is an **integration sketch**, not a complete error handler. With `MANUAL`, if the handler throws an exception, the container/application must have a clear strategy to settle the delivery; avoid leaving unacked messages indefinitely and avoid `basicNack(requeue=true)` creating a hot loop. Quorum replica placement **does not replace** retry budgets, dead-lettering, and inbox deduplication.

## 27. Java/Spring Connection Node Differs from Queue Leader

A client can connect to a node that does not hold a member of the quorum queue, because the RabbitMQ cluster routes operations to the appropriate leader.

~~~mermaid
flowchart LR
    APP["Spring Billing app"] --> ENTRY["rabbit@node-e<br/>connection endpoint"]
    ENTRY --> L["rabbit@node-b<br/>queue leader"]
    L --> F1["rabbit@node-a<br/>follower"]
    L --> F2["rabbit@node-c<br/>follower"]
~~~

### 27.1. Pitfalls to Avoid

- Do not hardcode the client to use only the node that happened to be leader at deploy time; the leader can change.
- Configure client endpoint discovery/a list of RabbitMQ nodes or a load balancer with health checks.
- If the connected node dies, Java Client/Spring recovery must reconnect to a healthy node; the client may re-publish an `UNKNOWN` outcome.
- Do not infer queue member placement from the connection endpoint under RabbitMQ 4.4+ AZ-aware placement.
- Prior to 4.4, the node used for declaration influences the member set **at queue creation time**, unlike later consumer connections.
- Observe latency across **client→connected node**, **connected node→leader**, and **leader→followers**.

## 28. Scaling Replicas Up/Down Is a Controlled Data Change

A membership change is not a harmless configuration tweak:

- Adding a member requires transferring/catching up the Raft log, generating network and disk load.
- Removing a member reduces data redundancy and changes the majority requirement.
- If transitioning 3→4→3, the 4-member phase still requires a majority of 3.
- If scaling 3→5, do it gradually, checking sync/health after each add.
- Never add/delete while the queue lacks majority.
- Do not run bulk operations while the cluster has severe resource alarms.
- Afterward verify **correct member AZs**, **online status**, **leader location**, and **publisher confirm latency**.

### 28.1. Does Changing Member Count Cause Business Duplicates?

Migration itself does not require application-level event replay, yet failovers/connection drops can produce **UNKNOWN publisher confirms** or **lost consumer ACKs**. Keep outbox/inbox/idempotency ready and retry publishes with a stable event ID; do not rely on Raft to guarantee exactly-once business effects.

## 29. Node Maintenance Procedure Without Breaking Quorum

Before draining/stopping a RabbitMQ node:

1. Identify the node name and the queues/streams for which it is a leader or member.
2. Check cluster and queue-specific health, ensuring no lost quorum currently exists.
3. Run `rabbitmq-diagnostics check_if_node_is_quorum_critical` on the **target node**.
4. Verify no initial replica sync is in progress, or wait for sync to finish.
5. If the node is a critical member, restore the other member or finish migration first.
6. Stop **only one node at a time** if the cluster/queue is designed to tolerate a single node loss.
7. Wait for the node to return healthy and follower catch-up to complete before maintaining the next node.
8. Monitor publisher confirms, consumer redeliveries, dead-letters, disk/memory, and leader elections.
9. If decommissioning is needed, add a replacement and remove old members per the runbook.
10. Rebalance leaders if needed after member topology stabilizes; do not mistake rebalance for migration.

### 29.1. Useful Commands for Rolling Upgrades

~~~bash
rabbitmq-diagnostics check_if_node_is_quorum_critical

rabbitmq-diagnostics \
  check_if_new_quorum_queue_replicas_have_finished_initial_sync

# Refer to the RabbitMQ upgrade guide for pre-stop orchestration:
rabbitmq-upgrade await_online_quorum_plus_one
~~~

The last command can be used by operators/automation during maintenance; it does not replace all other preflight checks. It does not guarantee AZ-level tolerance if membership placement was already wrong.

## 30. Lab A — Three Nodes, Three Members, Testing One Node Loss

**Objective:** Verify 2/3 majority and leader failover in a **disposable** RabbitMQ cluster.

### 30.1. Preparation

- Three RabbitMQ nodes joined into **the same cluster**, not three standalone containers.
- `rabbitmq-diagnostics cluster_status` reports all three nodes.
- Dedicated user/vhost and appropriate permissions.
- Lab queue with `x-quorum-initial-group-size=3` and all three members online.
- Java lab from section 25 has published/ACKed successfully.
- Each node has its own data directory, sufficient disk, and monitoring.

**Three containers on the same laptop are not three availability zones.** Such a lab only demonstrates **broker-node failure**, not AZ-level fault tolerance.

### 30.2. Steps

1. Declare the queue, run `rabbitmq-queues quorum_status`, and note the leader/followers.
2. Publish a few messages with unique `messageId`, waiting for publisher confirms.
3. Stop **one** broker node belonging to the group via lab orchestration.
4. If stopping the leader, wait for leader election and client recovery.
5. Verify the queue retains 2/3 online members and consumer/publisher eventually resume operating.
6. Restart the old node, wait for follower catch-up, and confirm 3/3 healthy.
7. Compare publish/consume latency before, during, and after failover.
8. **Do not stop a second node** while the queue is at 2/3.
9. Clean up only the lab's UUID queue after checks are complete.

### 30.3. Evaluation Sheet

| Observation | Before fault | While one node is lost | After recovery |
| --- | --- | --- | --- |
| Configured members | 3 | 3 | 3 |
| Online members | 3 | 2 | 3 |
| Majority | 2 | 2 | 2 |
| Leader | … | May change | … |
| Publisher confirm | Working | Possible brief interruption | Working |
| Consumer delivery | Working | Possible redelivery | Working |
| Follower sync | Healthy | One member offline | Healthy |

**PASS:** queue retains majority, clients recover, and data reconciles. Do not expect zero-millisecond failover or exactly-once delivery.

## 31. Lab B — Five-Node Cluster Where a Queue Has Only Three Members

**Objective:** Distinguish cluster size from group size.

~~~text
Cluster: rabbit@a1, rabbit@a2, rabbit@b1, rabbit@b2, rabbit@c1
AZ-A: a1,a2
AZ-B: b1,b2
AZ-C: c1

Queue N=3; a possible pre-4.4 placement:
  members = a1,a2,b1
  AZ-A loss => 1/3 remain, NO QUORUM
~~~

1. Create a disposable five-node cluster, or use a dedicated owned lab cluster.
2. On RabbitMQ 4.3 or earlier, declare several queues with group size 3.
3. Fetch `quorum_status` for each queue.
4. Map member node names to actual AZ labels.
5. Compute `N - max(n_z) >= Q` for each queue.
6. If any queue is A/A/B, record that it cannot survive AZ-A loss.
7. Propose A/B/C membership; use `add_member` to C, wait for sync, and `delete_member` on the redundant A member.
8. Re-read `quorum_status` and verify confirms.
9. Do not shut down an entire AZ without a recovery plan and approval from the lab cluster owner.

**Conclusion:** A five-node cluster does not automatically make every queue a five-member queue; the `balanced` leader locator does not fix member layout.

## 32. Lab C — RabbitMQ 4.4 AZ-Aware Placement

**Applies only to RabbitMQ 4.4+**, requiring node tags to be recognized by the broker.

~~~ini
# Example on node-A
node_tags.az = az-a

# On node-B: node_tags.az = az-b
# On node-C: node_tags.az = az-c
~~~

Enable with:

~~~ini
quorum_queue.member_placement_tag = az
~~~

Steps:

1. Confirm broker version 4.4+.
2. Each RabbitMQ node carries an `az` tag matching its physical failure domain.
3. Apply configuration through an appropriate rolling/maintenance process.
4. Create a **new** quorum queue with group size 3.
5. Read `rabbitmq-queues quorum_status` and the AZ column.
6. Verify each selected AZ has one member in a three-AZ topology.
7. Compare `client-local` vs. `balanced` leader locators: leader location may change, yet membership distribution must be checked separately.
8. Check a queue created before enabling the placement tag and do not assume it migrated automatically.
9. Test fallback/warnings when tags are missing in a separate lab.
10. Modify/delete only lab resources after recording results.

**Caveat:** Assigning different AZ tags to three containers on the same laptop only tests the **tag-based placement algorithm**, not physical AZ loss.

## 33. Lab D — Five-Member Group Across Three AZs

~~~text
AZ-A: node-a1, node-a2
AZ-B: node-b1, node-b2
AZ-C: node-c1

Group N=5, majority Q=3
Desired distribution: 2/2/1
~~~

| Simulated fault | Survivors | Quorum? |
| --- | ---: | --- |
| node-a1 dies | 4/5 | Yes |
| AZ-A (a1,a2) lost | 3/5 | Yes |
| AZ-B (b1,b2) lost | 3/5 | Yes |
| AZ-C (c1) lost | 4/5 | Yes |
| AZ-A and node-b1 lost | 2/5 | **No** |
| AZ-A + AZ-B lost | 1/5 | **No** |

If the lab has no data/quorum recovery plan after losing multiple nodes, only **calculate and simulate** without actually stopping three or four nodes. The key outcome is verifying the 2/2/1 layout, not breaking the cluster.

## 34. Lab E — Replacing a Member via Add–Sync–Remove

**Objective:** move a three-member queue from layout A/A/B to A/B/C without losing majority due to maintenance.

~~~text
Before: rabbit@a1 (AZ-A), rabbit@a2 (AZ-A), rabbit@b1 (AZ-B)
Target: rabbit@a1 (AZ-A), rabbit@b1 (AZ-B), rabbit@c1 (AZ-C)
~~~

1. Confirm the lab cluster is healthy and the queue has online quorum.
2. Run `rabbitmq-diagnostics check_if_node_is_quorum_critical` on the target maintenance node.
3. Check disk/IO and network headroom in AZ-C.
4. Add member `rabbit@c1` to the **lab queue** via `rabbitmq-queues add_member`.
5. Wait for follower initial sync to finish using `quorum_status` and diagnostics.
6. Verify the source queue continues serving publisher confirms.
7. Remove the redundant member `rabbit@a2` via `rabbitmq-queues delete_member`.
8. Re-read status: group size returns to 3, members spread A/B/C.
9. Measure leader location, failover/confirm latency, and disk catch-up.
10. Clean up only lab resources after reconciliation.

### 34.1. Do Not Remove the Old Member Just Because `add` Returned Success

During the transition from three to four members, the temporary majority is **3**. If the new member has not synced steadily or the source is already degraded, removing the old member can leave the queue without enough healthy followers. Every step requires health/sync gates and one-node-at-a-time preflight checks.

## 35. Monitoring: Track Both Membership and Failure Domains

`cluster_running_nodes=5` alone is insufficient. A single queue can lose majority while the cluster still has plenty of live broker nodes.

| Suggested metric/signal | Meaning | When to alert? |
| --- | --- | --- |
| `quorum_members_configured` | Group size N | Differs from target |
| `quorum_members_online` | Healthy online members | Less than majority |
| `quorum_members_by_az` | Queue members per AZ | An AZ loss drops surviving members below Q |
| `quorum_leaders_by_node` | Leader distribution | A node is overloaded |
| `quorum_members_by_node` | Storage/replication concentration | Hotspot/member skew |
| `quorum_replica_sync_pending` | Follower catching up | Unsafe maintenance |
| `quorum_leader_elections_total` | Leader churn | Network/CPU instability |
| `rabbitmq_running_nodes` | Cluster health | Node offline |
| `publisher_confirm_latency_seconds` | End-to-end acceptance | p95/p99 spike |
| `publisher_confirm_unknown_total` | Timeout / connection loss | Duplicate publication risk |
| `consumer_redeliveries_total` | Redelivered messages | Check inbox/ACK behavior |
| `queue_messages_ready/unacked` | Work backlog | Slow/dead consumers |
| `broker_disk_free_bytes` | Node capacity | Replica catch-up risk |
| `broker_memory_used_bytes` | Broker pressure | Resource alarms |
| `cross_az_rtt_p99_ms` | Inter-zone network | Consensus latency spike |
| `queue_unavailable_seconds` | Availability SLO | Majority loss |

**Metric names are examples for observability design** and do not assert that the RabbitMQ exporter provides every name out of the box. Several require combining RabbitMQ Management/Prometheus, `quorum_status`, Kubernetes/cloud AZ mapping, and application metrics.

### 35.1. Proactive AZ-Failure Risk Audit

~~~text
For each quorum queue:
    N = configured member count
    Q = floor(N / 2) + 1
    for each availability zone z:
        survivors = N - membersInZone(z)
        if survivors < Q:
            ALERT "QUEUE_NOT_TOLERANT_OF_AZ", q, z

    if any member has UNKNOWN physical AZ:
        ALERT "UNKNOWN_FAILURE_DOMAIN", q

    if onlineCount < Q:
        ALERT "QUEUE_NO_ONLINE_MAJORITY", q
~~~

The first alert flags **structural risk even when all nodes are healthy**. The last alert flags an **ongoing outage**. Both types must have distinct dashboards and response owners.

### 35.2. Structured Logs

~~~text
queue=orders.critical
vhost=/orders
groupSize=3
majority=2
leader=rabbit@orders-0
members=rabbit@orders-0,rabbit@orders-1,rabbit@orders-2
zones=az-a,az-b,az-c
onlineMembers=3
azFailureTolerance=PASS
quorumCriticalPreflight=PASS
~~~

Do not log `PASS` by assumption. Values must come from `quorum_status`, node-to-AZ inventory, and actual preflight results. Avoid credentials, Erlang cookies, PII, and sensitive message bodies.

### 35.3. Recommended Alerts

- Quorum queue lacks an online majority.
- Queue is currently healthy yet **cannot survive any single AZ outage** under current mapping.
- Prolonged replica sync lag/initial sync pending.
- Planned maintenance would break majority per the quorum-critical check.
- Excessive leader/member concentration on a single broker node.
- Publisher confirm p99 or unknown outcomes rising during migration.
- Disk/cross-AZ RTT p99 exceeding budget, leader election churn.
- Quorum queue has not reached target member count or AZ tag is missing/wrong.

## 36. Runbook for AZ Outage or Queue Without Quorum

### Step 1 — Determine Scope

Record RabbitMQ version, vhost, affected queues, node failures, and AZ mapping. A cluster can remain up while **a subset of queues** has lost quorum.

### Step 2 — Compute Per-Queue Majority

Read the configured member list, online members, and current leader from `quorum_status`, and compute Q. Do not look solely at total live RabbitMQ nodes.

### Step 3 — Separate Client Outage from Queue Outage

If clients cannot connect to the old node yet the queue still has majority, check DNS/load balancer, connection recovery, and endpoint lists before changing membership. The client may have been connected to a broker node that did not host a queue member.

### Step 4 — If Majority Remains

- Wait for/monitor Raft leader election if the leader was just lost.
- Let publishers reconnect; retry `UNKNOWN` confirms with a stable event ID.
- Consumers use inbox/idempotency to handle redeliveries.
- **Do not stop a second node** while a 3-member queue is at 2/3.
- Recover the old follower and wait for incremental catch-up.
- If a node is truly permanently lost, plan to add a replacement and perform explicit member removal.

### Step 5 — If Majority Is Lost

- Halt maintenance and other rollouts.
- Prioritize restoring the original members, volumes, and network connectivity.
- Do not attempt to bypass quorum on publish or delete/redeclare the queue.
- Trigger incident response per RTO/RPO; if data cannot be recovered, follow the DR runbook with approvals and backups/outbox reconciliation.
- Do not run any force/reset commands without a data safety evaluation procedure.

### Step 6 — Investigate Misplacement

Once the queue resumes service, recompute AZ risk. If layout is A/A/B when A/B/C is required, migrate **only when the cluster is healthy**, following add–sync–remove.

### Step 7 — Bounded Recovery

Follower catch-up can cause disk/network bursts. Throttle publishers if the broker hits resource alarms, and watch confirms/unacked, quorum replication, and publisher unknown retry rates.

### Step 8 — Business Reconciliation

Ambiguous publisher confirms can create duplicate publications; lost consumer ACKs can cause redeliveries. Reconcile event IDs, inbox/outbox, DLQs, and business state. Raft HA does not automatically produce exactly-once business processing.

### Step 9 — Postmortem

Document pre-incident member/AZ layout, failover sequence, why quorum was lost, tags/policies/versions, alerts that fired, actual RTO/RPO, and needed migrations and tests.

## 37. Troubleshooting by Symptom

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| 5-node cluster has 3 nodes left, one queue unavailable | That queue has only 1/3 members online | Inspect `quorum_status`, node mapping |
| 3-member queue dies when one AZ fails | 2+ members in the same AZ | Re-layout A/B/C |
| `balanced` enabled yet AZ skew persists | Only balances leaders | Member management / 4.4 zone tags |
| Ran `rebalance quorum` yet replicas stayed on same nodes | Command only moves leaders | `add_member/delete_member` |
| New node joined yet holds no queue members | Members do not auto-grow | Explicit grow/CMR if enabled |
| CMR enabled yet crashed node not replaced immediately | Node failure does not trigger reconciliation immediately by default | Recovery/member removal policy |
| Queues declared via one load-balanced node are skewed | Pre-4.4 member set includes declaring client node | Spread declaration connections/migrate |
| Version 4.3 ignores `member-placement-tag` | AZ-aware placement starts in 4.4 | Planned upgrade or manual membership management |
| Node tags missing, placement fell back to default | No effective AZ mapping | Fix `node_tags.az`/policy, audit |
| Tags look balanced yet actual AZs are not | Wrong metadata | Compare against infra/Kubernetes labels |
| `PRECONDITION_FAILED` when redeclaring queue | Queue type/arguments differ | Do not alter queues via redeclaration |
| Raft leader changes frequently | Network p99 jitter, node pressure | Cross-AZ RTT, CPU/disk, partitions |
| Publisher confirms slow after AZ spread | Consensus RTT/IO increased | Sizing, I/O, network; do not pack replicas just to lower latency |
| One follower fails to catch up | Full/unavailable disk, network fault | Member status, disk logs, recovery plan |
| Cannot add/delete member | Queue lacks majority or target unhealthy | Restore quorum, preflight |
| Unexpected leader hotspot | `client-local` leader locator, restarts | Balanced policy/rebalance after audit |
| K8s pods on same node/AZ | Missing spread/anti-affinity | Pod scheduling/topology/PVC |
| Stopping one node costs queue quorum | Queue already degraded/low member count | Quorum-critical preflight |
| Replicas consume disk too quickly | Large group size, backlog, log/compaction | Capacity planning, monitoring |
| One AZ fails, clients still time out despite 2/3 queue | Connection endpoint dead or reconnect lag | Client recovery/LB, leader election |
| 3 quorum members running inside the same VM | Separate containers sharing host failure | Different physical hosts/AZs |
| Duplicate messages after recovery | Publisher unknown/consumer ACK lost | Stable event ID, inbox/idempotency |

### 37.1. Diagnosing a Specific Queue

1. Read broker version/cluster node list.
2. Read `quorum_status`: leader, configured members, online members.
3. Map each member to physical AZ and host.
4. Compute majority and survival condition under each AZ loss.
5. Check whether any 4.4 tag/policy is effective.
6. Check leader/member hotspots, disk/RTT/replication.
7. Check queue group size, CMR config, and migration history.
8. If adjustment is needed, perform safe add–sync–remove inside a maintenance window.
9. Record verification of publisher confirms/consumer idempotency after changes.

## 38. Anti-Patterns in Quorum Queue Member Distribution

| Mistake | Consequence | Replacement |
| --- | --- | --- |
| "A five-node cluster means every queue has five members." | Queues have their own group size, typically 3 by default | Check `quorum_status` per queue |
| "Three replicas definitely survive losing one AZ." | Two members may share an AZ | Spread N=3 as 1/1/1 |
| "Two AZs suffice to survive losing any AZ." | One AZ holds majority | Use three independent fault domains |
| "Rebalancing leaders also rebalances replicas." | Membership does not change | Membership add–sync–remove |
| "Setting `queue-leader-locator=balanced` fixes AZ skew." | Only changes leader selection | 4.4 `member-placement-tag`/member migration |
| "A newly joined node automatically hosts replicas of all queues." | Existing queue membership does not auto-grow | Controlled grow/CMR |
| "CMR immediately replaces every crashed node." | Temporary node failure is not a typical immediate trigger | Restore/explicit removal policy |
| "`node_tags.az` is supported since 4.3." | AZ-aware placement was added in 4.4 | Version gate |
| "Reasonable-looking AZ tag must be correct." | Metadata may mismatch actual AZ | Cross-check cloud/K8s inventory |
| "Enabling a new policy automatically migrates old queues." | Old layout can persist | Audit `quorum_status`, migrate |
| "Increasing N from 3 to 4 survives two node failures." | 3/4 majority still tolerates one fault | Use N=5 if two faults are needed |
| "Three pods on the same host are independent." | Host failure takes out all three | Pod anti-affinity |
| "Spreading pods means queue members are also spread." | A queue uses a different member subset | Per-queue audit |
| "PVCs will auto-mount in another AZ if a site fails." | Storage has topology constraints | Capacity/recovery via surviving members |
| "Increasing to 7 replicas is always better." | Raft I/O/RTT/footprint increase | Failure model + benchmark |
| "Confirm ACK means all followers persisted." | Raft requires majority, not all members | Understand quorum commit |
| "Raft replication replaces database backups." | Logical deletes/retention mistakes remain dangerous | Outbox/backups/DR |
| "On majority loss, just delete and recreate the queue." | Permanent data loss possible | Restore old members first |
| "A 2/3 online queue can still take shutting down one more node." | It is right at exact majority | Quorum-critical check |
| "Perform maintenance on multiple nodes at once." | Easy to lose quorum | One-at-a-time, sync gates |
| "Cross-region WAN behaves like a LAN." | Consensus RTT and partition risks | Measure p99, consider Federation/Shovel |
| "Healthy cluster node count means every queue is healthy." | Per-queue membership differs | Per-queue majority status |
| "Publisher confirms are enough for business exactly-once." | UNKNOWN/ACK loss still occurs | Outbox/inbox/idempotency |

## 39. Review Questions

1. Distinguish a cluster node from a quorum queue member.
2. Is the leader an extra replica beyond the group size?
3. How many members does a queue have by default if the cluster has enough nodes?
4. Why doesn't a 7-node cluster give a queue 7 members by default?
5. What is the majority formula for an N-member Raft group?
6. Can N=3 continue serving with two online members?
7. How many member failures can N=5 tolerate at most?
8. Why is N=4 no better than N=3 in tolerated node faults?
9. What is a failure domain? Give examples of host, rack, and AZ.
10. Do three Kubernetes pods on one physical host have HA against host failure?
11. Does a 3-member queue laid out 2/1/0 survive the death of the AZ holding two members?
12. Does a 3-member queue laid out 1/1/1 survive the death of any single AZ?
13. What is the majority of a 5-member queue laid out 2/2/1?
14. Why can't a 5-member queue laid out 3/1/1 survive losing the AZ with three members?
15. Prove the condition `N - max(n_z) >= floor(N/2)+1`.
16. Do two AZs guarantee surviving the loss of any single AZ under Raft majority?
17. What does `x-quorum-initial-group-size` do?
18. Why shouldn't queues be declared before the cluster has formed enough nodes?
19. How does pre-RabbitMQ 4.4 default placement relate to the declaring connection's node?
20. By what mechanism does RabbitMQ 4.4 add AZ-aware placement?
21. How does `node_tags.az = az-b` differ from `quorum_queue.member_placement_tag = az`?
22. How does a `member-placement-tag` policy take precedence over a queue argument?
23. What behavior does broker 4.4 exhibit when tags are completely missing?
24. Does AZ-aware member placement force the declaring client node to be a member?
25. What does `queue-leader-locator=balanced` change?
26. Does `rabbitmq-queues rebalance quorum` move members?
27. Why is CMR not an instant replacement for a failed node?
28. Does a newly joined node automatically host members of existing queues?
29. Why is `check_if_node_is_quorum_critical` needed before stopping a broker?
30. In an N=3 → N=4 → N=3 migration, what is the majority at the intermediate step?
31. Why must you wait for follower initial sync before removing the old member?
32. If the leader dies while 2/3 members remain, what can happen?
33. Does a publisher confirm ACK mean all followers have the data?
34. Why can node/AZ failover lead to duplicate deliveries?
35. Can a RabbitMQ client connected to a node without a member use the queue?
36. How do Kubernetes pod spread and RabbitMQ member spread differ?
37. How does network RTT affect publisher confirm latency?
38. Can CMR and leader rebalancing replace topology auditing?
39. If majority is lost, why shouldn't the queue be deleted immediately?
40. When should multi-cluster DR be designed instead of stretching a single cluster across a WAN?

## 40. Pre-Production Checklist

### 40.1. HA Targets and Actual Distribution

- [ ] Clear SLA/RTO/RPO and failure tolerance target (node/host/rack/AZ/region).
- [ ] Aware that cluster size and quorum group size are two separate values.
- [ ] Selected N=3 or N=5 based on requirements and capacity, not 4/6 by intuition.
- [ ] Verified `Q=floor(N/2)+1` for every critical queue.
- [ ] Verified `N - max(n_z) >= Q` if surviving any single AZ loss is required.
- [ ] For N=3, ensured three independent failure domains (1/1/1).
- [ ] For N=5 across three AZs, evaluated a 2/2/1 layout.
- [ ] Reliable node-to-host-to-AZ inventory exists.
- [ ] Do not equate three broker pods on the same host/AZ with AZ-level HA.

### 40.2. RabbitMQ Placement and Membership

- [ ] Broker version explicitly recorded in IaC/runbooks.
- [ ] `member-placement-tag` used only on RabbitMQ 4.4+.
- [ ] Accurate node tags present on every RabbitMQ node.
- [ ] Effective policy/argument/config and precedence verified.
- [ ] Warnings/alerts exist if tags are missing/incorrect.
- [ ] Audited `quorum_status` of all critical queues, including existing queues.
- [ ] Do not assume `balanced` leader locator alters member placement.
- [ ] Do not treat leader rebalance as replica migration.
- [ ] New group sizes declared only when the cluster is formed/healthy.
- [ ] Do not redeclare queues as a method to increase group size.
- [ ] Membership migrations use add–sync–remove and require online quorum.
- [ ] If using CMR, target size, interval, auto-remove policy, and limits are defined.
- [ ] Safe recovery/removal runbook exists when a node dies permanently.

### 40.3. Infrastructure and Resources

- [ ] VMs/pods/physical hosts distributed across proper failure domains.
- [ ] Kubernetes topology spread/anti-affinity labels match actual pods.
- [ ] PV/PVC/StorageClass support topology/recovery.
- [ ] Disk/IOPS and network headroom available when one AZ is lost.
- [ ] Capacity allocated for follower catch-up/rebalancing and replicated backlog.
- [ ] Cross-AZ RTT p95/p99 and packet loss measured.
- [ ] Do not stretch a cluster over an unstable network without benchmarks/DR design.
- [ ] Inter-node/client traffic security, secrets, and vhost permissions in place.
- [ ] Backups/outbox/reconciliation exist independently of Raft replication.

### 40.4. Message and Business Correctness

- [ ] Publishers enable publisher confirms and handle ACK/NACK/UNKNOWN.
- [ ] Retrying `UNKNOWN` preserves a stable event ID and uses backoff.
- [ ] Consumers send manual ACK after business COMMIT.
- [ ] Inbox/idempotency exists to prevent duplicates.
- [ ] Transactional outbox exists when a producer both commits DB and publishes.
- [ ] DLQ/parking/retry budget/owner exist for failed events.
- [ ] Do not treat publisher confirm as business completion.

### 40.5. Maintenance and Testing

- [ ] Before maintenance, run quorum-critical health check on the exact target node.
- [ ] Wait for initial replica sync completion before removing the old member.
- [ ] Maintain one node at a time without breaking an already degraded majority.
- [ ] Verified monitoring for members, leaders, queue availability, disk, and RTT.
- [ ] Proactive alerts exist for queues unable to tolerate an AZ failure.
- [ ] Executed single-node failure/recovery lab with N=3.
- [ ] Tested 5-node cluster / N=3 queue and audited member placement.
- [ ] On RabbitMQ 4.4+, tested zone-aware tags and the AZ column.
- [ ] Evaluated N=5 with 2/2/1 layout and its limits.
- [ ] Practiced member add–sync–remove on lab resources.
- [ ] Runbooks exist for lost quorum, client reconnect, and business reconciliation.
- [ ] Never run destructive multi-node/AZ fault injection on production or shared clusters.

## 41. Conclusion: Placement Determines Which Failures a Queue Survives

~~~mermaid
flowchart TD
    GOAL["Goal: survive one AZ outage"] --> SIZE{"Member count?"}
    SIZE -->|"N=3"| THREE["One member in each AZ<br/>1 / 1 / 1"]
    SIZE -->|"N=5"| FIVE["Three AZs distributed<br/>2 / 2 / 1"]
    THREE --> V{"RabbitMQ version?"}
    FIVE --> V
    V -->|"4.4+"| TAG["Node tags + member-placement-tag"]
    V -->|"Before 4.4"| MAN["Audit and adjust membership manually"]
    TAG --> AUDIT["quorum_status + physical AZ map"]
    MAN --> AUDIT
    AUDIT --> CHECK{"Majority remains<br/>if any AZ is lost?"}
    CHECK -->|"Yes"| PASS["Eligible for HA topology<br/>proceed to benchmark/fault tests"]
    CHECK -->|"No"| FIX["Fix placement/failure domains"]
~~~

Key takeaways:

1. **Quorum belongs to each queue**, not just the cluster. An N=3 queue needs two online members; N=5 needs three.
2. **Replica placement across failure domains** determines whether a queue survives an AZ/rack failure; three members in one AZ is not AZ-level HA.
3. **Cluster size differs from queue group size**. A five-node cluster does not guarantee every queue spans all three AZs.
4. **Leader location differs from member placement**. `queue-leader-locator=balanced` and `rabbitmq-queues rebalance quorum` do not automatically fix AZ skew.
5. **RabbitMQ 4.4+** supports zone-aware member placement via node tags and `member-placement-tag`; auditing tags and existing queues remains necessary.
6. **Membership operations require quorum**, so run add–sync–remove while the cluster is healthy. CMR does not replace operator recovery for every node failure.
7. **Cross-AZ Raft replication carries latency and resource costs**; choose N=3/5 based on the failure model and benchmarking.
8. **Publisher confirms, consumer ACK, and outbox/inbox** remain required; Raft HA does not automatically ensure exactly-once business processing.
9. **Per-queue/per-AZ observability and quorum-critical preflight checks** are essential operational conditions.

A sound design does not merely say "the queue has three replicas," it proves: **upon losing any chosen failure domain, every critical business queue still retains a majority, data remains durable, and a safe recovery path exists**.

### Official References

- [RabbitMQ — Quorum Queues: Group Size, Membership, Leader and AZ Placement](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — 4.4 Release Highlights (2026-10-20): AZ-aware Member Placement](https://blog.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release)
- [RabbitMQ — Version 4.3 Quorum Queues](https://www.rabbitmq.com/docs/4.3/quorum-queues)
- [RabbitMQ — Version 4.2 Quorum Queues](https://www.rabbitmq.com/docs/4.2/quorum-queues)
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Cluster Formation](https://www.rabbitmq.com/docs/cluster-formation)
- [RabbitMQ — Production Deployment Checklist](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — Grow-then-Shrink Upgrade](https://www.rabbitmq.com/docs/grow-then-shrink-upgrade)
- [RabbitMQ — Upgrading and Quorum-Critical Checks](https://www.rabbitmq.com/docs/upgrade)
- [RabbitMQ — rabbitmq-queues CLI](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8)
- [RabbitMQ — rabbitmq-diagnostics CLI](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Kubernetes Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [Spring AMQP — Broker Configuration and QueueBuilder](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [RabbitMQ — Distributed RabbitMQ: Cluster, Federation and Shovel](https://www.rabbitmq.com/docs/distributed)
