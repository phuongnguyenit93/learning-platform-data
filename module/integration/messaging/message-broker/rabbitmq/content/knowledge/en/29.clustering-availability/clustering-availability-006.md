# Placing Replicas Across Failure Domains and Avoiding Correlated Replica Loss in RabbitMQ

A **5-node** RabbitMQ cluster does not mean any given quorum queue can survive the loss of an entire rack or availability zone (AZ). If all three replicas of a queue reside on three nodes **sharing the same power feed, switch, storage, or AZ**, a single shared failure can take all three off the network simultaneously. Conversely, three members located across three independent AZs can keep serving when **one** AZ fails, provided the remaining two members can still form a quorum.

Therefore, availability design must ask not only **"how many replicas exist?"** but also **"which independent failure domains hold them, and how many Raft votes are lost if one domain fails?"**.

This lesson belongs to the **Clustering and Availability** chapter of the RabbitMQ module. It focuses on quorum queues (Raft), placing members across nodes/racks/AZs, verifying actual distributions, and drilling single-failure-domain outages. Examples use RabbitMQ **AMQP 0-9-1**, `rabbitmq-queues`/`rabbitmqctl`, `rabbitmq.conf`, and Java or Spring AMQP. **RabbitMQ 4.4** introduces **availability-zone-aware member placement**; earlier versions require managing replica distribution differently. Never apply new configuration keys to older brokers without confirming support.

## 1. Learning Objectives

After this lesson, you will be able to:

- Define **failure domains** at process, node, VM/host, rack, power, network, AZ, and region levels.
- Calculate **quorum majority** for 3/5/7-member queues; distinguish single-node failures from correlated multi-node failures.
- Inspect queue leaders, followers, and **actual member lists** rather than guessing from cluster node counts.
- Explain why placing **3 replicas in one AZ** or **3 replicas across only 2 AZs** fails to tolerate losing an arbitrary AZ.
- Use node tags with `member-placement-tag` in RabbitMQ 4.4 to spread replicas preferentially across AZs.
- Distinguish **leader rebalancing** from **changing member placement**, and safely run add/remove/grow/shrink operations.
- Design Kubernetes/cloud scheduling and storage by fault domain, beyond mere node anti-affinity.
- Perform controlled fault injection, verify publisher confirms/consumer acks, and measure recovery time.
- Recognize quorum queue limits: quorum does not protect unconfirmed messages, nor does it replace backups or cross-region DR.

## 2. What Is a "Failure Domain"?

A **failure domain** is a group of resources that can fail together due to **a single shared root cause**. Two separate RabbitMQ processes are not two independent domains if they share the same server, disk, switch, or power source.

| Layer | Shared failure example | Appropriate distribution |
| --- | --- | --- |
| Process / container | App crash, OOM, Erlang VM restart | Multiple independent RabbitMQ nodes |
| VM or physical host | Host kernel panic, lost NIC/disk | Do not place two RabbitMQ nodes on the same host if tolerating host loss |
| Rack / power domain | Lost PDU, ToR switch, network cabling | Spread nodes across separate racks and power feeds |
| Availability Zone | AZ power/network/storage service outage | Spread **quorum queue members** across AZs |
| Region | Geographic outage or large control-plane failure | Suitable cross-region DR/backup/federation/shovel plan; do not treat a stretched cluster as default |
| Shared control plane | DNS, LB, IAM/PKI, image registry, secrets | Design recovery paths and decouple shared dependencies |
| Operational actions | Upgrading all pods at once, deleting wrong PV, cluster-wide misconfiguration | Rolling changes, PDBs, approvals, and rollbacks |

A **broad failure domain** can contain multiple narrower ones. Three VMs on three hosts inside `az-a` are independent at the host level, **not** independent at the AZ level.

### 2.1. Diagram: Three Replicas in One AZ

```mermaid
flowchart LR
    P["Producer"] --> LB["Client endpoint"]
    subgraph AZA["AZ-A — shared failure domain"]
      A["rabbit@a1<br/>Queue Q leader"]
      B["rabbit@a2<br/>Q follower"]
      C["rabbit@a3<br/>Q follower"]
    end
    LB --> A
    A <--> B
    A <--> C
    FAIL["AZ-A power/network outage"] -. "simultaneously" .-> A
    FAIL -.-> B
    FAIL -.-> C
```

If AZ-A fails, Q loses 3/3 members: no quorum remains. **Having more than one replica is insufficient** to guarantee availability against correlated failures.

### 2.2. Diagram: Three Replicas Across Three AZs

```mermaid
flowchart LR
    P["Producer/Consumer"] --> LB["Client endpoint / LB"]
    subgraph AZ1["AZ-A"]
      A["rabbit@a1<br/>Q leader"]
    end
    subgraph AZ2["AZ-B"]
      B["rabbit@b1<br/>Q follower"]
    end
    subgraph AZ3["AZ-C"]
      C["rabbit@c1<br/>Q follower"]
    end
    LB --> A
    A <--> B
    A <--> C
    B <-.-> C
```

If only AZ-A fails, the two followers in AZ-B and AZ-C hold **2/3 votes**, can elect a new leader, and continue serving after election/reconnection. If both AZ-A and AZ-B fail, only 1/3 remains: the queue cannot continue normal quorum reads/writes.

**Protecting against single-AZ loss** does not guarantee zero RPO/RTO, zero connection interruptions, or safety of messages lacking publisher confirms.

## 3. Quorum Queues Use Raft — Majority Is Per Queue

Each quorum queue is a member group (Raft group) with one **leader** and **followers**. The leader handles state operations; the Raft log/data are replicated to reach consensus. When the leader is lost, remaining members need a **majority** to elect the next leader and continue operating.

For `N` configured members:

```text
quorum(N) = floor(N / 2) + 1
Members that can be lost before losing quorum = N - quorum(N)
                                              = floor((N - 1) / 2)
```

| Member count N | Must remain online | Tolerated member losses | Notes |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | No node-level HA |
| 2 | 2 | 0 | Two members **cannot tolerate** losing one member |
| 3 | 2 | 1 | Common practical choice |
| 4 | 3 | 1 | No better than 3 for tolerated failures |
| 5 | 3 | 2 | Suitable when tolerating 2 member failures, at extra cost |
| 6 | 4 | 2 | No better than 5 for tolerated failures |
| 7 | 4 | 3 | Significant replication/consensus cost; avoid by default |

**Never confuse a "7-node cluster" with a "7-member queue."** If Q only has three members `rabbit@a1`, `rabbit@b1`, and `rabbit@c1`, it still needs **2/3**. The other four cluster nodes do not vote for Q. RabbitMQ quorum queues default to **at most three initial members** when enough eligible nodes exist; this does not grow to five when the cluster adds nodes.

**Never confuse "node online" with "synchronized replica actively participating in Raft."** A running node isolated from the majority casts no useful vote. Inspect queue status and the Raft leader, not merely whether a TCP endpoint answers.

## 4. Verifying Failure Domains via Vote Counting

To assess whether a queue survives **losing all of AZ-X**:

1. Retrieve the queue's actual member list.
2. Map each member to its real **AZ/rack/host**.
3. Count members located in AZ-X: `lost(X)`.
4. Compute remaining members: `remain(X) = N - lost(X)`.
5. The queue retains quorum if `remain(X) >= floor(N/2)+1`, **assuming remaining members can reach one another**.

### 4.1. Comparing Three-Member Layouts

| Member layout | Incident | Remaining | Quorum? |
| --- | --- | ---: | :---: |
| Q: 3 members in AZ-A | Lose AZ-A | 0/3 | No |
| Q: 2 in AZ-A, 1 in AZ-B | Lose AZ-A | 1/3 | No |
| Q: 2 in AZ-A, 1 in AZ-B | Lose AZ-B | 2/3 | Yes |
| Q: 1 in AZ-A, 1 in AZ-B, 1 in AZ-C | Lose **any single** AZ | 2/3 | **Yes** |
| Q: 1 per AZ-A/B/C | Lose **two** AZs | 1/3 | No |

Conclusion: **3 members across 2 AZs cannot survive losing an arbitrary AZ** when one AZ hosts two members. For a three-member queue to survive **any single AZ** failure, spread **1 member per AZ across at least 3 truly independent AZs**.

### 4.2. Five-Member Layouts

| Layout across AZs | Lose largest AZ | Remaining | Needed | Quorum? |
| --- | ---: | ---: | ---: | :---: |
| 5 / 0 / 0 | 5 | 0 | 3 | No |
| 3 / 2 / 0 | 3 | 2 | 3 | No |
| 2 / 2 / 1 | 2 | 3 | 3 | **Yes** |
| 1 / 1 / 1 / 1 / 1 | 1 | 4 | 3 | **Yes** |

**Failure-domain formula:** To survive losing **any single domain**, the maximum number of members in any single domain must not exceed `N - quorum(N)`. For N=3, max **1 member** per AZ; for N=5, max **2** per AZ. This is a necessary condition for single-domain loss, not a guarantee against multi-AZ incidents or other shared dependencies.

### 4.3. Quick Analysis Exercise

A cluster has 6 RabbitMQ nodes across 3 AZs, 2 nodes per AZ. A three-member quorum queue Q initially placed members on `a1`, `a2`, `b1`. Although the cluster includes `c1/c2`, Q **has no** member in AZ-C. Losing AZ-A drops Q to **1/3**, losing quorum. You must inspect and update **Q**'s membership, not merely add node C to the cluster.

## 5. Queue Type Determines Replication Capability

| Queue type | Typical placement | Tolerates node/AZ loss? |
| --- | --- | --- |
| **RabbitMQ 4.x classic queue** | One primary queue copy on one node | **Does not** replicate across the cluster; RabbitMQ 4.x removed classic mirrored queues |
| **Quorum queue** | Raft members across multiple RabbitMQ nodes | Yes, if a majority of **domain-appropriate members** remain |
| **RabbitMQ stream** | Leader/followers with dedicated replication topology | Has its own mechanism; verify placement/replication semantics per streams documentation |
| **Exclusive/temporary queue** | Tied to connection lifecycle and specific node | Unsuitable as a durable HA queue |

**A RabbitMQ cluster does not turn classic queues into replicated queues.** Exchange/queue metadata and definitions exist cluster-wide, yet **message contents** of a single-copy classic queue are not preserved if its hosting node is permanently lost. Choose queue types matching durability/HA requirements.

Never treat raising the quorum factor to 7 as a fix for poor topology. More members consume extra storage, network, and consensus resources; **proper failure-domain placement** matters more than sheer count.

## 6. Declaring Quorum Queues and Inspecting Member Lists

To inspect queues, create one **strictly on a lab cluster** with at least three RabbitMQ nodes. Java Client example using AMQP 0-9-1, durable queue, and arguments:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public final class QuorumPlacementLab {
    public static void main(String[] args) throws Exception {
        // Never hard-code production credentials.
        String uri = System.getenv("LAB_AMQP_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("LAB_AMQP_URI required");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection c = factory.newConnection("placement-lab");
             Channel ch = c.createChannel()) {
            ch.queueDeclare(
                    "lab.orders.ha",
                    true,  // durable
                    false, // non-exclusive
                    false, // non-auto-delete
                    Map.of(
                            "x-queue-type", "quorum",
                            "x-quorum-initial-group-size", 3));
            System.out.println("Declared lab.orders.ha");
        }
    }
}
```

Queue argument `x-quorum-initial-group-size=3` requests an **initial group** of three members if the cluster has enough eligible nodes; it **does not specify AZs** and **does not migrate members** to another AZ when new nodes join. In a cluster with exactly 3 nodes across 3 AZs, each node hosts one member. In a 6–7 node cluster, verify which nodes were chosen and review placement policy.

### 6.1. Inspecting the Cluster and Quorum Members

```bash
# On a lab RabbitMQ node with operator access.
rabbitmqctl cluster_status

# List queues and state on the lab vhost.
rabbitmqctl list_queues -p / name type state

# List queue members and leader using the dedicated tool:
rabbitmq-queues quorum_status --vhost / lab.orders.ha
```

`quorum_status` displays members, leader, followers, and operational state. In RabbitMQ **4.4** with AZ-aware member placement enabled, the member table also shows an **AZ column** to verify topology. Never infer AZs from `rabbit@host` names unless hostnames carry reliable infrastructure metadata; cross-check node tags against real inventory.

### 6.2. Publisher Confirms and Consumer Acks During Failover Tests

When needing evidence that a message was accepted under quorum queue durability, enable **publisher confirms** and check outcomes per batch/message. Consumers use **manual ack or container ack after processing**—never enable auto-ack and assume messages are safe.

```java
// Inside a Channel on a Java Client connection to the lab broker.
channel.confirmSelect();
channel.basicPublish(
        "", "lab.orders.ha",
        new com.rabbitmq.client.AMQP.BasicProperties.Builder()
                .deliveryMode(2) // persistent
                .messageId("lab-event-001")
                .build(),
        "hello".getBytes(java.nio.charset.StandardCharsets.UTF_8));
channel.waitForConfirmsOrDie(5_000);
```

A publisher confirm **is not** business confirmation from a consumer; and if a confirm is lost due to networking, the producer may not know whether the publish succeeded, so retrying with the **same event ID** can create duplicates. Idempotent consumer design remains necessary during failover tests.

## 7. AZ-Aware Member Placement in RabbitMQ 4.4

**This is the most important version-specific difference in this lesson.** Prior to RabbitMQ **4.4**, initial quorum queue member selection **was unaware of AZ/rack topology**. When a cluster had more nodes than the replication factor, one member went to the node the declaring client connected to; the remaining members were picked from other nodes, preferring active ones. Thus those members **could end up in the same AZ**.

Starting in **RabbitMQ 4.4**, RabbitMQ supports **availability-zone-aware member placement**: operators assign a **node tag** identifying the AZ on each RabbitMQ node, then configure a **placement tag key** so quorum queue members spread evenly across different AZs. This is especially valuable when clusters run multiple nodes per AZ.

### 7.1. Step 1 — Assign Zone Tags to **Each Node**

In `rabbitmq.conf` **on nodes in AZ-A**:

```ini
# rabbitmq.conf on nodes rabbit@a1, rabbit@a2, ...
node_tags.az = az-a
```

On nodes in AZ-B:

```ini
node_tags.az = az-b
```

On nodes in AZ-C:

```ini
node_tags.az = az-c
```

**Every node must carry a tag reflecting where it actually runs**, not a uniform cluster-wide value. Creating three containers on one host and assigning tags `az-a`/`az-b`/`az-c` will make RabbitMQ spread per tags **without creating three physical failure domains**.

Verify each node's real rack/AZ against cloud/inventory metadata and monitoring; never assume tags update automatically if VMs/pods move. Apply tag or config file updates per your broker version's change process and verify effective configuration.

### 7.2. Step 2 — Enable Member Placement by Key `az`

Per 4.4 docs, there are **three ways**:

**Option A: `rabbitmq.conf`**, default cluster-wide setting:

```ini
# Set on eligible nodes in a RabbitMQ 4.4 cluster.
quorum_queue.member_placement_tag = az
```

**Option B: queue policy** (recommended when targeting specific queue groups):

```bash
# Test on lab vhost only; regex matches queues starting with "lab.orders."
rabbitmqctl set_policy -p / qq-az-aware '^lab\.orders\.' \
  '{"member-placement-tag":"az"}' \
  --apply-to queues
```

**Option C: optional argument on queue declaration**:

```java
ch.queueDeclare(
        "lab.orders.az",
        true, false, false,
        Map.of(
                "x-queue-type", "quorum",
                "x-quorum-initial-group-size", 3,
                "x-member-placement-tag", "az"));
```

`x-member-placement-tag` is the **node tag key name**, `az`, **not** a specific zone value like `az-a`. RabbitMQ reads each node's `az` tag value to partition placement.

### 7.3. Precedence Order and Fallback Scenarios

Per RabbitMQ 4.4 documentation, when multiple sources are configured:

1. **Operator policy** takes precedence over user policy.
2. **Policy** takes precedence over optional queue argument `x-member-placement-tag`.
3. **Optional queue argument** takes precedence over `rabbitmq.conf` `quorum_queue.member_placement_tag`.

For stable operations, standardize on one mechanism with a clear owner so policies, operator policies, and queue arguments do not inadvertently compete.

Special cases:

- If **no node** has the requested tag key, the broker may log a warning and fall back to default **non-AZ-aware** placement.
- Nodes **missing the tag** may be treated as their own group and should not be assumed to represent a verified AZ.
- Running nodes are preferred when picking members; new member groups are chosen across eligible active nodes.
- With AZ-aware placement, **the node the declaring client connects to is not necessarily** chosen as a member of the new queue.
- `queue-leader-locator` still decides the **initial leader among selected members**; if `client-local` points to a non-member node, the broker picks a leader in a balanced way.
- Enabling a policy **does not mean existing queues immediately change membership**. Existing queues must be inspected and adjusted via member management procedures.

### 7.4. Example: 7 Nodes, 3 AZs, and Group Size 3

Suppose the cluster is:

| AZ | RabbitMQ nodes | Node count |
| --- | --- | ---: |
| AZ-A | `rabbit@a1`, `rabbit@a2`, `rabbit@a3` | 3 |
| AZ-B | `rabbit@b1`, `rabbit@b2` | 2 |
| AZ-C | `rabbit@c1`, `rabbit@c2` | 2 |

With `member-placement-tag=az` and 3-member quorum queues, **1 member/AZ** is the practical target. Different queues can be spread across different nodes **within each AZ** to avoid overloading any single node.

```mermaid
flowchart TB
  subgraph AZA["AZ-A — 3 RabbitMQ nodes"]
    A1["rabbit@a1<br/>Q1 member"]
    A2["rabbit@a2<br/>Q2 member"]
    A3["rabbit@a3"]
  end
  subgraph AZB["AZ-B — 2 nodes"]
    B1["rabbit@b1<br/>Q1 member"]
    B2["rabbit@b2<br/>Q2 member"]
  end
  subgraph AZC["AZ-C — 2 nodes"]
    C1["rabbit@c1<br/>Q1 member"]
    C2["rabbit@c2<br/>Q2 member"]
  end
  A1 <--> B1
  B1 <--> C1
  A2 <--> B2
  B2 <--> C2
```

The diagram shows **two independent queues** (`Q1`, `Q2`), not one 6-member queue. Each queue places 3 members across 3 AZs, while total workload still needs balancing across RabbitMQ nodes and disk/network domains.

### 7.5. What About RabbitMQ 4.3 and Earlier?

On brokers **without `member-placement-tag` support**:

- Design clusters with fitting rack/AZ topology and **measure actual member spread** after queue declaration.
- If a queue has a majority of members in one AZ, use **explicit member management** such as `add_member`/`delete_member` with a quorum-safe plan to redistribute them.
- Consider three-node clusters across three AZs for replication-factor-3 workloads; each 3-member queue gets one member per node (assuming declaration/member conditions hold).
- Use orchestration automation/inventory to catch bad placement; **never assume** Kubernetes pod anti-affinity controls RabbitMQ's member-selection algorithm.
- When upgrading to RabbitMQ 4.4, test the new policy on a lab cluster and plan migration of existing queues; never add unsupported keys on older versions.

## 8. Leader Placement Differs from Member Placement

Each quorum queue has one **leader** handling writes and state reads. If all queue leaders pile onto one node, that node can saturate CPU/disk/network even if follower members span multiple nodes.

RabbitMQ provides **queue leader locator** settings:

- `client-local`: prefers the node the declaring client is connected to, if it is an eligible member.
- `balanced`: picks leaders to minimize leader concentration on one node (exact behavior depends on total queue count and version).

Default configuration example:

```ini
# rabbitmq.conf — picks the leader, does NOT spread members across three AZs.
queue_leader_locator = balanced
```

If an **AZ placement policy already exists** as in section 7, **update that same policy** to carry both keys rather than creating two overlapping regex policies with the same priority. RabbitMQ applies only the highest-priority matching user policy per queue rather than merging multiple matching user policies:

```bash
rabbitmqctl set_policy -p / qq-az-aware '^lab\.orders\.' \
  '{"member-placement-tag":"az","queue-leader-locator":"balanced"}' \
  --apply-to quorum_queues
```

**Never confuse** `rabbitmq-queues rebalance quorum` with moving members across AZs:

```bash
# Moves/balances the LEADER role among existing members.
rabbitmq-queues rebalance quorum --queue-pattern '^lab\.'
```

`rebalance` **does not alter which nodes host a queue's members**. If all three members currently live in AZ-A, leader rebalancing might move the leader to another node **inside AZ-A** without making the queue survive losing AZ-A. Fixing that requires changing **membership**, not leader location.

## 9. Managing Members When Scaling or Replacing Nodes

When adding a new node to a RabbitMQ cluster, quorum queues **do not automatically move replicas onto it**. For existing queues, manage membership explicitly unless reconciliation is intentionally enabled and conditions are met.

`rabbitmq-queues` commands (RabbitMQ 4.x; check `--help` on your version):

```bash
# Inspect queue status and members:
rabbitmq-queues quorum_status --vhost / lab.orders.ha

# Add a member on a new node:
rabbitmq-queues add_member --vhost / lab.orders.ha rabbit@c1

# Remove a chosen member after securing quorum:
rabbitmq-queues delete_member --vhost / lab.orders.ha rabbit@a2

# Add members for eligible quorum queues onto a new node:
rabbitmq-queues grow rabbit@c1 all \
  --vhost-pattern '^/$' \
  --queue-pattern '^lab\.'

# Prepare to remove an old node from queue memberships (lab):
rabbitmq-queues shrink rabbit@a2
```

**Warning:** `add_member`/`delete_member`/`grow`/`shrink` **mutate consensus state**. They require the queue to currently have quorum and must be executed in an order that keeps it available. Never delete a member just because a node looks "redundant"; deleting the wrong member can cost the queue its majority.

### 9.1. Example: Fixing a 2–1 Layout to 1–1–1

Quorum queue Q has three members:

```text
AZ-A: rabbit@a1, rabbit@a2
AZ-B: rabbit@b1
AZ-C: (no member yet)
```

**Illustrative lab procedure** (executed when all nodes/members are healthy and no incident is active):

1. Check `rabbitmq-queues quorum_status ...`: Q has a leader, all 3 members healthy; note Q **cannot yet survive losing AZ-A**.
2. `add_member` on `rabbit@c1`, wait for the new member to sync, and verify actual state. While temporarily at 4 members, quorum requires **3/4**, so **do not perform maintenance on another AZ right now**.
3. Once all four members have caught up, `delete_member` on `rabbit@a2`, leaving `rabbit@a1` in AZ-A.
4. Re-verify Q has exactly 3 members: `a1`/`b1`/`c1`; verify leader/health/replication; test publish confirm and consume.
5. Re-run the per-AZ failure vote count: 2/3 remain if any single AZ fails.

This is an **illustrative strategy**, not a "run-all-at-once" production script. Before acting, take proper data/config backups, assess replication load and free disk, and abort immediately if the queue is unhealthy or remaining members lag/error.

### 9.2. Node Replacement: Add First, Remove Later

When replacing a healthy node with another:

- Provision the new node in the **target failure domain** and verify cluster membership/network/disk.
- Add quorum queue members on the new node in a quorum-safe manner.
- Wait for the new node to sync and verify health.
- Remove members on the old node per plan; only then decommission the old node.
- Consider leader balancing once membership stabilizes.

Never delete the old VM/PV/node first expecting RabbitMQ to spawn a replacement elsewhere instantly. While a queue has fewer members or sits below its target fault-tolerance threshold, losing one more node/AZ can destroy quorum.

## 10. Continuous Membership Reconciliation Does Not Replace AZ Checks

RabbitMQ provides **Continuous Membership Reconciliation (CMR)** to automatically attempt growing quorum queue member counts toward a **target group size** when conditions allow. Per current docs, CMR is **disabled by default** and can be enabled:

```ini
# rabbitmq.conf — deploy only after evaluating version/capacity.
quorum_queue.continuous_membership_reconciliation.enabled = true
quorum_queue.continuous_membership_reconciliation.target_group_size = 3
```

Beyond node config, RabbitMQ supports `target-group-size` via policy and `x-quorum-target-group-size` via queue argument to adjust targets. This **differs** from `x-quorum-initial-group-size`: one defines the **reconciliation target**, the other sets the **initial group at declaration time**.

Limits to understand:

- CMR complements member management; **it does not fully replace** operator interventions.
- A node/member failure **does not trigger** immediate member replacement by default, because the node may return.
- If a node fails permanently, a node/membership removal procedure or controlled auto-removal is still needed; never treat target size as a self-healing guarantee in every scenario.
- A **count target** of `target-group-size=3` does not prove **AZ placement** of those three members. Combine with placement policies and verify actual state.
- CMR runs periodically and consumes resources; do not treat it as an instant hot standby failover.

Evaluate CMR via node-add/remove and outage-recovery labs. If your cluster uses a Kubernetes Operator for node lifecycle, clarify who manages membership/CMR so two mechanisms do not fight over the same queue.

## 11. Infrastructure Must Be Truly Independent: Kubernetes, Cloud, and Storage

RabbitMQ applies AZ-aware placement accurately per node tags, but if a scheduler places nodes onto hosts sharing the same physical failure domain, **tags do not create availability**. Align RabbitMQ queue membership with underlying infrastructure.

### 11.1. Kubernetes Pod Scheduling

When running RabbitMQ on Kubernetes:

- Use a properly managed RabbitMQ Cluster Operator or StatefulSet; ensure every RabbitMQ pod keeps a stable identity.
- Use **pod anti-affinity** to avoid co-locating multiple RabbitMQ pods on the same `kubernetes.io/hostname`.
- Use **topology spread constraints** on `topology.kubernetes.io/zone` to spread pods across available AZs.
- Configure PodDisruptionBudgets (PDBs) to prevent too many pods from being voluntarily evicted at once.
- Consider `requiredDuringSchedulingIgnoredDuringExecution` when hard placement is required and you accept Pending pods if no valid host/AZ is free.
- Verify **storage classes, PV bindings, and AZs**: a PV bound in one AZ will not appear in another AZ when a pod reschedules.
- Set RabbitMQ node tags matching **each pod/node's actual AZ**, never hard-coding stale mappings as environments evolve.

**Conceptual scheduling snippet** for a managed RabbitMQ workload—**not a complete StatefulSet/Operator manifest**:

```yaml
spec:
  template:
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: rabbitmq
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: rabbitmq
              topologyKey: kubernetes.io/hostname
```

This YAML is only an **illustrative `PodSpec`/`spec.template.spec` snippet**. Actual RabbitMQ Cluster Operator CRDs differ in schema and injection points by version; place fields per Operator docs. If `app: rabbitmq` labels are missing on actual pods, topology spread/anti-affinity **will not take effect as expected**. Verify using `kubectl get pods -o wide` and node `zone` labels.

**Important:** Spreading pods across zones does not automatically spread queue members across zones. Kubernetes decides where **RabbitMQ processes** run; RabbitMQ decides which nodes host **each queue's members**. Both must be verified. For example, 6 pods spread evenly over 3 AZs can still produce a three-member quorum queue with 2 members in AZ-A and 1 in AZ-B under non-AZ-aware placement.

### 11.2. PVs/Disks Must Be Included in Failure Domains

Each RabbitMQ node needs its own data directory. **Never let multiple RabbitMQ nodes share one data directory.** Shared volumes are not a "shortcut" replacing Raft replication; they create both a single point of failure and corruption risk when multiple nodes write the same filesystem.

In the cloud, block volumes are typically zonal (pinned to one AZ). If AZ-A goes down, a replica living in AZ-A cannot be quickly remounted in AZ-B. Surviving AZ loss requires **already having other members in AZ-B/C**, rather than counting on moving a single volume on the fly.

Also evaluate disk throughput, fsync latency, backlogs, free space, and inter-AZ networking. Quorum replication is not free: cross-AZ replication can increase network traffic and publisher confirm latency. Benchmark under realistic load with fault injection and capacity headroom.

### 11.3. Avoid Invisible Shared Failure Domains

| Shared dependency | Why worry? | Mitigation |
| --- | --- | --- |
| Single load balancer | Brokers are healthy, yet clients cannot connect | HA LB, multi-address clients/DNS, test reconnects |
| DNS/service discovery | One control-plane outage prevents apps from finding brokers | Sensible TTL/retries, DNS monitoring |
| Accidentally revoked CA/secret | All clients fail authentication simultaneously | Rotation runbooks + rollback/cert overlap |
| Shared storage backend | Multiple nodes fail to fsync or mount together | Separate real storage domains, monitor I/O |
| Bad PDB or node upgrade | Multiple pods leave the cluster together | Sequential upgrades, halt on quorum loss, audit PDBs |
| Shared inter-AZ network fabric | Partition does not stay neatly inside one AZ | Monitor bidirectional connectivity and drill partitions |
| Shared registry/automation | Bad config rolls out to all nodes at once | Canaries, version pinning, approvals |

AZ-level replica placement solves **one layer** of risk; it does not replace game days, runbooks, monitoring, and disaster recovery.

## 12. What Happens During Quorum Loss and Network Partitions?

RabbitMQ quorum queues use Raft to prioritize consistency. When a leader is lost or the network splits, the side holding **a majority of the queue's members** can elect a new leader; the minority side **cannot** independently keep accepting writes as a leader.

```mermaid
flowchart TD
    N["Quorum queue Q: 3 members"] --> SPLIT["Network partition 2 : 1"]
    SPLIT --> MAJ["2-member side<br/>has quorum"]
    SPLIT --> MIN["1-member side<br/>no quorum"]
    MAJ --> E["Elect new leader<br/>after brief interruption"]
    E --> RW["Continue quorum reads/writes"]
    MIN --> STOP["Cannot confirm new operations<br/>requiring majority"]
```

During elections, publishes may time out/nack and consumers may drop connections or stall. Clients need **reconnect + bounded retries with backoff**, publisher confirms, idempotent message IDs, and proper consumer acknowledgements.

### 12.1. Losing One Node vs. Losing an Entire AZ

| Queue layout | Lose any single node | Lose an AZ holding two members |
| --- | --- | --- |
| 3 members: 1/1/1 AZ | 2/3 left, typically continues after failover | No AZ holds two members |
| 3 members: 2/1/0 AZ | 2/3 left | 1/3 left, quorum lost |
| 5 members: 2/2/1 AZ | 4/5 left | 3/5 left, quorum intact |
| 5 members: 3/2/0 AZ | 4/5 left | 2/5 left, quorum lost |

A "survives one node loss" SLA **is not equivalent** to a "survives any single AZ loss" SLA. Align explicitly on the **failure model** with operations before selecting replication factors and spread constraints.

### 12.2. When Majority Is Permanently Lost

If a majority of a quorum queue's members cannot be recovered, the queue can remain inoperable long-term. There is no simple switch to "mint a fresh quorum" while keeping all data-safety guarantees once majority data is gone. Depending on state, you must restore original nodes/PVs, recover from backups, or execute a destructive recovery (force delete/recreate) **with explicit data-loss assessment**.

**Never hastily run `force_reset`, delete PVCs, `forget_cluster_node`, or delete queues** while nodes might still come back. Those actions can cause irreversible membership/metadata changes or data loss. Escalate to operations, locate the last node holding committed logs, take backups/snapshots as recommended, and follow an approved runbook.

### 12.3. Quorum Queues Are Not Default Cross-Region DR

RabbitMQ clusters are built for reliable, low-latency inter-node communication. Stretching **a single Raft group across regions** over high-latency/partition-prone links hurts latency, throughput, leader elections, and operations. For **region-wide disaster recovery**, consider independent clusters, Shovel/Federation, or replay from source data/outbox aligned with RPO/RTO; that is a separate architecture, not an automatic substitute for intra-cluster replication.

## 13. Testing AZ Loss: Prepare, Inject, Verify, Recover

**Never shut down an entire AZ or delete production nodes just to test a lesson.** Practice on a 3-node lab cluster across three simulated or real independent domains. Three containers on a laptop can only simulate **node or process group loss**, not physical power/rack/AZ outages.

### 13.1. Preparation Before Fault Injection

1. Build a 3-node lab cluster `rabbit@a1`, `rabbit@b1`, `rabbit@c1` labeled with three failure domains; verify `cluster_status`.
2. Create 3-member quorum queue `lab.orders.ha` and verify `quorum_status` shows **one member per AZ**.
3. Enable publisher confirms; send several messages with fixed `messageId`s and save the **confirmed ID list**. Optionally pause consumers initially to observe backlog.
4. Ensure consumers use manual ack/idempotency and clients have multiple endpoints/HA LB to reconnect when the first node disappears.
5. Track time from fault injection until stable service returns, publish timeouts/nacks, whether all confirmed message IDs remain readable, and redelivery counts.
6. Check disk/memory/network health and **abort the lab if the queue already lacks quorum**.

### 13.2. Scenario A — Losing a Follower in AZ-B

1. Record queue members/leader and confirm `rabbit@b1` is currently a follower.
2. In the lab, stop that test node's process/pod; do not delete PV/data.
3. Wait for failure detection and confirm the remaining two members retain quorum.
4. Publish new messages with confirms, consume pre-existing confirmed messages, and verify no duplicate processing.
5. Restart the member, verify it catches up, and `quorum_status` returns to healthy.

Expected: Q continues at **2/3** once settled; publishers/consumers connected directly to the stopped node may see connection errors.

### 13.3. Scenario B — Losing the Leader in AZ-A

1. Confirm the current leader is `rabbit@a1` (never guess from node names).
2. Stop the leader node in the lab while keeping AZ-B and AZ-C able to communicate.
3. Observe the new leader election and publisher confirm delays/timeouts during the failover window.
4. Re-establish client connections/channels if needed and republish any events **that never received confirms** using the same event ID/idempotency key.
5. Consume messages confirmed prior to the failure, verify zero loss within quorum queue guarantees, then restart node A and verify catch-up.

Expected: a **measurable brief interruption**, not invisible switching. The 2/3 quorum resumes after leader election. Never claim zero message loss without reconciling the confirmed ID list.

### 13.4. Scenario C — Losing Two AZs or 1 : 2 Network Split

Run only on an isolated lab cluster where both nodes can be recovered:

1. Start with all 3 members completely healthy.
2. Isolate two members from the third or stop two members. The lone remaining member **has no majority**.
3. Verify new publishes **are not confirmed as successful** on the non-quorum side per consensus semantics; clients may time out, nack, or be rejected.
4. Restore connectivity/nodes, wait for quorum and leader recovery, and re-check committed messages.
5. **Never force-delete/recreate** Q to make the test pass; this simulates a temporary outage where old nodes must recover.

Expected: Q without majority prioritizes consistency and **does not accept normal writes** as when quorum exists. If an app claims "publish succeeded" only because `basicPublish` didn't throw, the test is invalid—check publisher confirms.

### 13.5. Sample Game Day Results Table

| Case | Reachable members | Quorum? | Publish confirms? | What to verify |
| --- | --- | :---: | --- | --- |
| Normal | 3/3 | Yes | Succeeds normally | Baseline latency, backlog, leader |
| One follower down | 2/3 | Yes | Can succeed | Zero loss of confirmed IDs, healthy majority |
| Leader down | 2/3 | Yes | Delayed during election, then recovers | New leader, client recovery, idempotency |
| Two members down | 1/3 | No | Must not expect new writes confirmed | No split-brain, no false acks |
| Member returns | 3/3 | Yes | Recovers | Catch-up, leader/member placement remains valid |

### 13.6. Defining RTO/RPO for Tests

- **RTO (Recovery Time Objective):** target time for the queue/application to resume serving after an incident. Measure from the client side, not just broker election start logs.
- **RPO (Recovery Point Objective):** acceptable data loss per SLA. With quorum queues, **confirmed** messages are protected while a majority retains data; unconfirmed messages or acked messages whose side effects haven't committed require separate analysis.
- **Client-visible errors:** counts of timeouts/connection resets/nacks during failover, and total stall duration with no consumer progress.

Never report only "3/3 nodes Running" after restart; verify **queue membership, quorum, confirmed message integrity, replay/idempotency, and end-to-end latency**.

## 14. Monitoring: Catching Weak Queue Placement Early

Operations should monitor **the health of every quorum queue**, not just total RabbitMQ nodes. A "green" 7-node cluster can still harbor a queue with only 2 active members or a 2/1/0 AZ split.

| Metric / signal | Why it matters | Suggested alert |
| --- | --- | --- |
| Configured member count per queue | Queue quorum size differs from cluster size | Any production queue with N below policy |
| Online/healthy member status | Does quorum actually have live votes? | Missing member or lagging member |
| Leader node and leader changes | Leader churn increases latency | Frequent elections, skewed leader concentration |
| Member spread per AZ/rack | Protects against correlated failures | One AZ holds more members than fault budget permits |
| Per-queue quorum availability | Raft serving condition | Quorum lost or one failure away from losing quorum |
| Publisher confirm latency/nacks/timeouts | Client-visible degradation | Latency spike following node failure |
| Consumer lag/backlog/ack rate | Is the queue actually progressing? | Ready messages climbing, ack rate dropping |
| Free disk, fsync I/O latency | Raft logs and quorum require disk | Disk alarms, latency spikes, follower lag |
| Inter-node RTT/partitions | Raft needs member communication | Packet loss or AZ-level partition |
| Reconciliation/grow errors | Membership not reaching target | Queue remains below target size after scaling |

**Do not assume every metric above exists as a single built-in Prometheus metric.** Several must be computed by combining `rabbitmq-queues quorum_status`, the RabbitMQ HTTP API/Prometheus plugin, and **inventory** mapping nodes → AZs. For example, "AZ placement compliant" is an automation-derived metric.

### 14.1. Automated Rule Check

For each queue Q:

```text
members(Q)         = set of RabbitMQ nodes hosting members
failure_domain(n)  = actual AZ/rack of node n
N                  = |members(Q)|
majority           = floor(N/2) + 1

for each domain D:
    lost_D   = count(n in members(Q) where failure_domain(n) = D)
    remain_D = N - lost_D
    assert remain_D >= majority    # Requirement: survive losing one domain
```

**Logically**, a placement test should verify not just "three distinct tags," but that **losing any single domain still preserves quorum**. If surviving **two simultaneous domain losses** is required, evaluate **pairs/combinations** of lost domains rather than one at a time; feasibility and cost change significantly.

Run this check in provisioning pipelines and periodically, especially after:

- Creating new queues or changing replication factors.
- Adding/removing/replacing RabbitMQ nodes.
- Restarting/redeploying/scaling clusters across AZs.
- Changing `member-placement-tag`, CMR targets, node tags, or placement policies.
- Maintenance/leader rebalancing and incident recovery.

## 15. Common Mistakes That Cause Correlated Replica Loss

### 15.1. Counting Only Cluster Nodes

**Wrong:** "The cluster has 5 nodes, so a three-member quorum queue tolerates losing two nodes."

**Right:** The queue has **three members**, so it tolerates losing only **one member**; two non-hosting nodes can fail without affecting Q, whereas losing two nodes hosting Q removes quorum.

### 15.2. Three Replicas on Three VMs in the Same AZ

**Wrong:** "Three independent VMs already tolerate an AZ failure."

**Right:** All three can fail together if their shared AZ or rack fails. Surviving a single AZ loss with N=3 requires **one member in each of three independent AZs**, plus healthy connectivity between the two surviving AZs.

### 15.3. Three Members Across Two AZs Looks "Balanced Enough"

**Wrong:** "Two members in AZ-A and one in AZ-B is good enough."

**Right:** Losing AZ-A leaves 1/3. You cannot guarantee surviving **any arbitrary AZ** outage with three members across two AZs. Meeting a single-AZ SLA requires fixing the failure-domain layout, not merely moving the leader.

### 15.4. Mistaking Leader Rebalancing for Member Rebalancing

**Wrong:** "We ran `rabbitmq-queues rebalance quorum`, so Q is definitely spread across three AZs."

**Right:** That command balances **leader roles** across existing members. It **does not move quorum queue members** to other AZs. Check `quorum_status` for real membership and use member management to relocate replicas.

### 15.5. Enabling AZ-Aware Policy Without Checking Cluster Version

**Wrong:** "`member-placement-tag` works on all RabbitMQ 4.x releases."

**Right:** AZ-aware member placement arrived **in RabbitMQ 4.4**. On 4.3 or earlier, use compatible approaches and inspect actual members with tooling.

**Follow-up mistake:** "Turning on the new policy immediately moves all existing queues across three AZs."

**Right:** Policy changes do not automatically migrate all existing queues; inspect and adjust member lists per queue.

### 15.6. Tagging Pods with AZ Labels Without Enforcing Scheduling

**Wrong:** "The pod has label `az-c`, so it must be running in AZ-C."

**Right:** Custom labels may not match reality. Cross-check Kubernetes Node topology labels, pod placement, PV zone affinity, and cloud inventory. RabbitMQ node tags only work if they reflect true physical failure domains.

### 15.7. Scaling the Cluster and Forgetting Replication Factor

**Wrong:** "Adding three RabbitMQ nodes automatically gives every quorum queue three more members."

**Right:** Adding cluster nodes does not automatically alter existing queues' memberships. Manage manually or via CMR (if enabled) toward targets, verifying both group size and AZ spread.

### 15.8. Deleting the Old Member Before Sync Finishes

**Wrong:** "`add_member` returned without error, so immediately delete the old member."

**Right:** Verify the new member caught up, quorum holds, disk/network are healthy, and no abnormal elections are occurring. Migrate queues in small batches and halt if health dips.

### 15.9. Misinterpreting Publisher Confirms

**Wrong:** "`basicPublish` returned with no exception, so quorum saved the message."

**Right:** You need publisher confirms; if a confirm is lost during a partition, publish status may be **unknown**, so producers must retry idempotently rather than guessing saved or lost. With exchange routing, ensuring messages enter a queue also requires handling mandatory returns/topology.

### 15.10. Sharing a Data Directory or Single Storage Backend

**Wrong:** "With Raft replication, RabbitMQ nodes can share one PV to save storage."

**Right:** Each RabbitMQ node needs an **isolated** data directory; shared data directories risk corruption. A shared storage system failing can also take down multiple nodes simultaneously, stripping independence from "multiple replicas."

## 16. Safe Deployment and Change Runbook

### Before Deploying a New Cluster

| Check | Criterion |
| --- | --- |
| Failure model | Agreed whether surviving **node, rack, or AZ** outages |
| RabbitMQ version | Confirmed whether AZ-aware placement is supported on the running broker |
| Cluster topology | Enough nodes, independent AZs/racks, and stable networking between them |
| Group size | Quorum queues use N=3 or N=5 per target; majority clearly known |
| Node tags | Accurately reflect current AZs with consistent naming |
| Placement policy | Applied to the right vhosts/queues without unexpected overlapping policies |
| Storage | Separate PV/disk per node, capacity/I/O headroom, zone affinity understood |
| Application | Multi-endpoint/LB, reconnect, confirms, ack, bounded retries, idempotency |
| Monitoring | Member → node → AZ table, quorum and disk/network alerts |
| Recovery | Runbooks for stop/restart, config rollback, backup/DR on majority loss |

### Before Maintaining a Node

1. Capture `rabbitmqctl cluster_status` and `rabbitmq-queues quorum_status` for affected queues.
2. Check whether **another member of the queue is already unavailable/lagging**. A three-member queue can lose only one member; if one is already down, do not take another down for maintenance.
3. Inspect queue leaders, app traffic, publisher confirm latency, and free disk.
4. Verify remaining nodes have sufficient capacity while the target node stops.
5. Perform rolling upgrades/drains **one failure domain at a time**, with a stabilization window before the next step.
6. Once the node returns, wait for member health/replication recovery before maintaining the next node.

**Mandatory stop gate:** If any critical queue loses quorum, losing one more member would exceed its fault budget, or publisher confirms spike in errors, **halt the rollout** and restore health before continuing. Never proceed just because most RabbitMQ pods still show "Running."

### After Adding/Replacing a Node

- Verify the new node joined the cluster properly and resides in the **target failure domain**.
- Add/move quorum members as needed; verify new replicas sync before deleting old members.
- Re-check **AZ spread**, as a layout valid before maintenance can become invalid after migration.
- Balance leaders **after** member placement meets requirements; never reverse those steps.
- Run end-to-end publish+confirm and consume/ack checks, verifying pre-existing message backlogs remain intact.
- Review DR/backups and update inventory/documentation.

### Sample Operations Change Ticket

```text
Change: Replace rabbit@a2 with rabbit@c2
Target queue: /lab.orders.ha
Current group: a1 (AZ-A), a2 (AZ-A), b1 (AZ-B)
Target group:  a1 (AZ-A), b1 (AZ-B), c2 (AZ-C)
Current quorum: 2/3
Temporary 4-member quorum: 3/4
Abort if: any member unhealthy, disk alarm, replication failure,
          confirm latency/error above runbook threshold
Actions: validate -> add_member -> wait healthy -> delete_member
         -> validate placement -> publish/consume test
Rollback: stop mutation; evaluate membership/health at checkpoint,
          restore known-good state with operator review
```

Fill latency/error thresholds in the template with **your own system's** baseline/SLO metrics rather than copying arbitrary numbers.

## 17. Self-Verification Practice Labs

### A. Failure-Domain Vote Counting

1. For N=3 members, tabulate `3/0/0`, `2/1/0`, and `1/1/1` across AZ-A/B/C.
2. Calculate majority and surviving members after losing **each AZ**.
3. Mark which layout satisfies "survive losing any single AZ."
4. Repeat for N=5 with layouts `3/2/0` and `2/2/1`.
5. Explain why a 5-member queue over 3 AZs survives a single AZ loss in `2/2/1` layout, yet incurs higher replication overhead than 3 members.

### B. Inspecting Actual Queue Placement

1. Create a lab cluster with more than three RabbitMQ nodes, placing multiple nodes in one AZ.
2. Run Java example `QuorumPlacementLab` with `x-quorum-initial-group-size=3`.
3. Record `rabbitmq-queues quorum_status` and map each member to AZ inventory.
4. Demonstrate **not every queue automatically lands 1/1/1** with default placement and multi-node/AZ topologies.
5. Recompute the fault budget per observed domains without relying on assumptions.

### C. Verifying RabbitMQ 4.4 AZ-Aware Member Placement

1. On a RabbitMQ **4.4+** lab, configure distinct `node_tags.az` values across AZ-A/B/C nodes.
2. Apply `member-placement-tag=az` policy for lab queue prefixes or `quorum_queue.member_placement_tag=az`.
3. Declare a **new** 3-member queue; inspect `quorum_status`, verifying the AZ column and member count per zone.
4. Create additional queues to inspect member distribution **within each AZ**.
5. Remove a node's tag **only in a test cluster** per config-change procedure, declare a new test queue, and observe fallback/warnings when tags are missing. Never do this during production hours.

### D. Controlled Membership Adjustment

1. Create 3-member queue Q laid out `2/1/0` across AZ-A/B/C in the lab (using manual placement if version allows).
2. Read `quorum_status` and explain why losing AZ-A makes Q unavailable.
3. Add a member on an AZ-C node, **wait for catch-up**, and verify temporary 4-member state.
4. Remove the redundant member in AZ-A and confirm Q is `1/1/1`.
5. Run `rabbitmq-queues rebalance quorum` and verify **only the leader** may change while membership stays intact.

### E. Single-Node and Two-Node Fault Injection

1. Publish a batch of messages with `messageId` and record publisher confirms.
2. Stop a follower, wait for queue availability, publish more, and verify all confirmed IDs remain readable.
3. Restore the follower; once healthy, stop the leader and observe election and publisher recovery time.
4. Restore everything, then on an isolated lab stop two members; confirm `1/3` lacks quorum.
5. Restore nodes and compare before/after: leader, member health, confirmed messages, duplicates/redeliveries, and latency.

**Pass criteria:** produce a per-queue placement table mapping every member to its AZ, demonstrate quorum survival on single-AZ loss for proper layouts, and show majority-loss boundaries. Measurements must rely on publisher confirms/consumer assertions, not merely "broker process Running."

## 18. Self-Check Questions

1. How does a failure domain differ from a RabbitMQ node? Are three nodes on one host three independent domains?
2. How many online members does a three-member quorum queue require to operate?
3. If a cluster has seven nodes but a queue has only three members, how many member losses can that queue tolerate?
4. Why does a `2/1` layout across two AZs fail to tolerate losing any single AZ?
5. Can a five-member `2/2/1` layout survive losing an entire AZ? Why?
6. Does adding a new node to the cluster automatically move existing queues' members onto it?
7. Was RabbitMQ prior to 4.4 AZ-aware when picking initial members?
8. In RabbitMQ 4.4, how do `node_tags.az` and `member-placement-tag` differ in role?
9. Is `x-member-placement-tag="az"` an **AZ name** or a **node tag key name**?
10. What happens if no node has the requested tag key?
11. Why does `queue-leader-locator=balanced` not guarantee one member per AZ?
12. Does `rabbitmq-queues rebalance quorum` move members to other nodes/AZs?
13. When fixing a `2/1/0` layout to `1/1/1`, why should you usually add the new member before deleting the old one?
14. During the temporary 4-member phase, how many votes are needed to operate?
15. Does CMR automatically replace every failed member after a few seconds?
16. Why must both pod anti-affinity and RabbitMQ AZ-aware member placement be verified?
17. Why is sharing a data directory across two RabbitMQ nodes wrong?
18. When the leader is lost while `2/3` remain, what behaviors might producers/consumers observe?
19. What does a publisher confirm prove, and what does it not prove?
20. Upon permanently losing `2/3` members, why shouldn't you force-recreate the queue before investigating data?
21. To protect against **two simultaneous AZ failures**, what else must the quorum vote check evaluate?
22. Why is stretching a single cluster across multiple regions not automatically an optimal DR strategy?

## References

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft, member placement, group size, AZ-aware placement from RabbitMQ 4.4, CMR, availability, and data safety.
- [RabbitMQ — rabbitmq-queues Manual](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `quorum_status`, `add_member`, `delete_member`, `grow`, `shrink`, `rebalance`.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): majority side, leader election, partition handling.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): cluster sizing, node counts, disk/network/placement, data directory isolation.
- [RabbitMQ — Cluster Formation and Peer Discovery](https://www.rabbitmq.com/docs/cluster-formation): cluster join, node startup, Kubernetes peer discovery.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): replica hosting semantics, classic vs. quorum queue vs. stream differences.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirms, message persistence, consumer ack/redelivery.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): confirms, reconnection, and avoiding lost events on retry.
- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): spreading pods across zones/hostnames.
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): pod affinity/anti-affinity.
- [Kubernetes — Pod Disruption Budgets](https://kubernetes.io/docs/tasks/run-application/configure-pdb/): limiting voluntary disruptions.

**Remember:** quorum queue availability is governed by **whether a majority of each queue's members remain online and reachable**, not cluster-wide node count. Place replicas across **truly independent failure domains**, verify with RabbitMQ 4.4 AZ-aware placement or explicit member management, and measure actual producer/consumer behavior during outages. **Leader balancing, cluster expansion, and Kubernetes pod spreading never replace verifying quorum member placement.**
