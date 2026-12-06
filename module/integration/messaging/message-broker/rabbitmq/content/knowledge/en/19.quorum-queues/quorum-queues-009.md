# Adding/Removing Members and Rebalancing Leaders of a RabbitMQ Quorum Queue

## 1. Operational Problem: Does Scaling Out the Cluster Automatically Make a Queue Safer?

An operations team runs a RabbitMQ cluster with three nodes: `rabbit@a`, `rabbit@b`, and `rabbit@c`. Queue `billing.orders.qq` is a **quorum queue**, consisting of one **leader** and two **followers**. The DevOps team needs to perform three changes:

1. Expand the cluster by adding `rabbit@d` and `rabbit@e` so a critical quorum queue can tolerate losing two members.
2. Replace node `rabbit@b` with `rabbit@d` because host B is about to be decommissioned.
3. After an upgrade, most quorum queue leaders have concentrated on A, overloading CPU/disk; the leader role must be distributed more evenly.

These requests sound similar, yet involve **three different concepts**:

- **Adding a node to a RabbitMQ cluster:** the new node joins cluster metadata and networking.
- **Adding/removing members of a quorum queue:** modifies the list of Raft replicas storing that queue's log.
- **Rebalancing leaders:** shifts the leader role among **existing members** to spread load.

Confusing these three activities leads to dangerous outcomes: the cluster grows from three to five nodes while the queue still has only three members; an operator removes a member before adding its replacement replica; or someone runs `rebalance quorum` thinking replicas moved to another availability zone.

This lesson belongs to the **Quorum queue** chapter, directly covering **"Adding/removing members and rebalancing leaders"** in the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The module scope spans building asynchronous messaging systems with RabbitMQ, exchanges, queues, bindings, routing, Java/Spring AMQP, publisher confirms, consumer ACKs, retry/dead-lettering, quorum queues, load limiting, security, and cluster operations.

### Learning Objectives

After this lesson, you will be able to:

1. Define `cluster membership`, `quorum queue membership`, `leader`, and `follower`.
2. Compute quorum thresholds before, during, and after changing replica counts.
3. Inspect member/leader status prior to issuing mutating commands.
4. Distinguish `add_member` from `grow`, and `delete_member` from `shrink`.
5. Design a safe add/remove sequence when scaling 3 → 5 members or replacing nodes A/B/C → A/C/D.
6. Explain why membership changes require **a majority of current members** and why lost quorum cannot be fixed simply by adding a new member.
7. Run `rabbitmq-queues rebalance quorum` with bounded scope, understanding it **does not alter membership**.
8. Distinguish leader locators from runtime leader rebalancing, and inspect the impact of leader transfers.
9. Understand Continuous Membership Reconciliation (CMR), its limits, triggers, and target group size.
10. Choose appropriate placement across failure domains/AZs and account for RabbitMQ 4.4 changes.
11. Write Java/Spring AMQP examples that declare quorum queues and keep publisher confirms/consumer acknowledgements safe during leader moves.
12. Design labs, approval checklists, rollbacks, monitoring, exercises, and incident runbooks.

> **Version scope:** Commands in this document follow the current quorum queue management guide and `rabbitmq-queues` manual for RabbitMQ 4.4 (late 2026). Certain flags and member placement options vary across releases. Check `rabbitmq-diagnostics server_version`, `rabbitmq-queues help`, and docs matching **your running broker** before modifying production.

## 2. Three Entities That Must Strictly Be Distinguished

### 2.1. Cluster Nodes Do Not Equal Quorum Queue Members

```mermaid
flowchart TB
    CL["RabbitMQ Cluster<br/>A · B · C · D · E"]
    CL --> Q1["billing.orders.qq<br/>members A,B,C<br/>leader A"]
    CL --> Q2["payments.retry.qq<br/>members C,D,E<br/>leader E"]
    CL --> Q3["audit.critical.qq<br/>members A,B,C,D,E<br/>leader C"]
```

Within the same five-node cluster:

- `billing.orders.qq` has **3 members**: tolerates losing at most one member if the remaining two are healthy.
- `payments.retry.qq` has a **different set of 3 members**: tolerates losing at most one member within group C/D/E.
- `audit.critical.qq` has **5 members**: tolerates losing at most two members, provided the remaining three can reach consensus.

Seeing 3/5 cluster nodes alive does not prove every queue retains quorum; you must inspect **each queue's member list**.

### 2.2. One Leader and Followers per Queue

Quorum queues use Raft:

- **Leader:** processes queue state changes and coordinates log replication.
- **Follower:** retains a Raft log replica and participates in consensus; eligible to become leader when valid.
- **Member:** one of the Raft replicas configured for the queue; each member resides on a separate RabbitMQ node.
- **Quorum/majority:** minimum number of members needed together to commit state changes.

```text
billing.orders.qq
  A = leader
  B = follower
  C = follower

Add cluster nodes D, E:
  A = leader
  B = follower
  C = follower

D and E are not members until explicitly added/grown or
configured reconciliation completes.
```

### 2.3. Leader Rebalancing Is Not Member Placement

| Activity | Changes nodes holding replicas? | Changes leader? | Purpose |
| --- | --- | --- | --- |
| `add_member` | **Yes**, for one queue | Not necessarily | Expands a queue's member group |
| `delete_member` | **Yes**, for one queue | Possibly, if removing current leader | Removes a selected member |
| `grow` | **Yes**, across selected queues and target node | Not necessarily | Bulk-adds replicas |
| `shrink` | **Yes**, removes members residing on target node | Possibly | Node decommissioning |
| `rebalance quorum` | **No** | **Yes**, within existing members | Spreads leader roles evenly |
| `queue-leader-locator` | Not directly | Picks **initial** leader on declaration | Distributes leaders for new queues |
| `CMR` | Yes, toward target group size when eligible | Not primary goal | Automatically tries to replenish members |

**Key invariant:** After `rebalance quorum`, if Q had members A/B/C, Q **still** has members A/B/C. It never moves C to D and never expands replica count.

### 2.4. Declaration Settings vs. Managing an Existing Queue

- `x-queue-type=quorum`: sets queue type at declaration; cannot convert an existing classic queue into quorum merely by redeclaring the same name.
- `x-quorum-initial-group-size=3`: initial member count, **not a dynamic membership knob**.
- `x-quorum-target-group-size`: specifies CMR target when enabled; does not automatically grow queues unless prerequisites are met.
- `queue-leader-locator`: influences initial leader selection; does not replace tools to rebalance existing leaders.

## 3. Majority Formula and Risks in Intermediate States

Let `N` be the **actual configured member count of a quorum queue**; required majority is:

\[
Q(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

Number of members that can be lost while retaining quorum (assuming remaining members are healthy and connected):

\[
F(N)=N-Q(N)
\]

| N members | Required Q | Fault tolerance F | Notes |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | No redundancy |
| 2 | 2 | 0 | Requires both online |
| 3 | 2 | 1 | Common HA sweet spot |
| 4 | 3 | 1 | Growing from 3 to 4 does **not** raise fault tolerance |
| 5 | 3 | 2 | Raises fault tolerance to two members |
| 6 | 4 | 2 | Extra replica without raising F |
| 7 | 4 | 3 | Higher overhead, requires benchmarking |

### 3.1. Scaling 3 → 5 Cannot "Skip" the Intermediate Quorum

```text
Step 0: configured A,B,C       N=3, quorum=2
Step 1: add D → A,B,C,D        N=4, quorum=3
Step 2: add E → A,B,C,D,E      N=5, quorum=3

Final: tolerates losing up to two healthy members.

Yet during Step 1:
  a 4-member group requires 3
  → "adding D" does not immediately make things safer.
```

**Do not count N alone:** new member D must sync logs sufficiently to participate reliably in consensus/elections. Never treat `add_member` returning success as proof of 4 healthy replicas, especially when disk/network are slow.

### 3.2. Shrinking 5 → 3 Also Has an Intermediate State

```text
Step 0: A,B,C,D,E    5 members, quorum=3
Step 1: remove E     4 members, quorum=3
Step 2: remove D     3 members, quorum=2
```

While sitting at four members, if one of the three healthy members runs into trouble, the queue drops to 2/4 and loses quorum.

Never run two consecutive delete commands without **verifying healthy members, leader, and replication** after the first step.

### 3.3. One-for-One Node Replacement

Initially Q is on A/B/C, and we need to replace B with D:

```text
Safer ordering:
  A,B,C → A,B,C,D → A,C,D
    N=3     N=4      N=3
   Q=2      Q=3      Q=2

Avoid:
  A,B,C → A,C → A,C,D
    N=3    N=2   N=3
   Q=2     Q=2   Q=2
```

Both flows pass through a phase without extra fault tolerance. However, **adding D before removing B** avoids deliberately shrinking to a two-member group, which tolerates zero member faults.

**Prerequisites before removing B:** D is present, healthy/caught up, majority holds, and B does not hold sole unrecoverable state.

### 3.4. "Adding a Member" Cannot Rescue a Queue Without Quorum

Queue A/B/C has only A reachable; B and C are lost:

- Configured N = 3.
- Required quorum = 2.
- Only one existing member healthy.
- **Insufficient consensus to commit any membership change.**

You cannot simply run `add_member ... rabbit@d` and claim "now A+D is 2 members, queue rescued." Membership changes themselves require quorum. Restore connectivity or data for at least one existing member, or execute an approved disaster recovery plan.

## 4. Safety Invariants When Changing Membership

Before any member-change command, verify:

1. **Exact queue/vhost:** identical queue names in two vhosts are two distinct resources.
2. **Valid quorum type:** commands target quorum queues; do not apply assumptions to classic queues.
3. **Actual current group:** snapshot members, leader, online nodes, and placements rather than inferring from cluster size.
4. **Sufficient majority before reconfiguring:** the group must be able to accept the membership change.
5. **No quorum loss in the next step:** calculate N/Q against real post-step state.
6. **New member is healthy/caught up:** do not treat pending replication as a ready replica.
7. **Never change two critical nodes concurrently:** especially on 3-member queues.
8. **Never delete or force-reset volumes:** corrupting cluster identity or Raft data can prevent recovery.
9. **Monitor publisher confirms and consumer ACKs:** leader elections/connection drops can trigger `UNKNOWN`/redeliveries.
10. **Have a halt/rollback procedure:** if adding a member fails, never proceed to delete the old node.
11. **Evaluate failure domains:** three replicas in the same rack/AZ do not survive rack/AZ outages.
12. **Permissions and approvals:** membership administration requires separate privileges from ordinary publish/consume accounts.

### 4.1. Distinguish Safety from Liveness

- **Safety:** never produces two conflicting queue histories; Raft protects committed entries while majority assumptions hold.
- **Liveness:** a leader stays up, publishes/consumes proceed, and clients make progress.

Adding an unstable member, aggressive leader rebalancing, or resource alarms can trigger **brief pauses** even while data consistency remains intact.

### 4.2. Never Chase Zero Downtime by Dropping Publisher Confirms

During leader/member changes, a publish might be accepted by the broker while the confirm fails to reach the publisher. Its state is **`UNKNOWN`**, not definitely failed.

Proper handling:

```text
Business DB transaction → stable outbox eventId
  → publish with publisher confirms
  → ACK + valid routing → mark SENT
  → NACK/timeout/connection lost → retry with backoff and same eventId
  → idempotent downstream consumer
```

Never mark outbox `SENT` prematurely or mint new logical event IDs to mask retries.

## 5. Preflight: Inspect Live State Before Making Changes

These are **read-only commands**; run them on lab or production clusters per access permissions without modifying queue membership.

```bash
# Server version — check syntax for the exact running release.
rabbitmq-diagnostics server_version

# Nodes in the RabbitMQ cluster.
rabbitmq-diagnostics cluster_status

# Most important: leader + member list for the specific queue.
rabbitmq-queues quorum_status -p / billing.orders.qq

# Is maintaining the current node safe?
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Queue metadata / Ready / Unacked / consumers.
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

# Application routing / bindings.
rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key

# Version-specific syntax help.
rabbitmq-queues help
```

### 5.1. Pre-Change Snapshot

Record as a runbook table (no extra files needed for this lesson):

| Field | Example | Why needed |
| --- | --- | --- |
| Broker version | 4.4.x | Know exact capabilities |
| Vhost | `/` | Avoid modifying wrong queue of same name |
| Queue name | `billing.orders.qq` | Target of change |
| Queue type | quorum | Validation |
| Configured members | A/B/C | Compute N/Q |
| Online members | A/B/C | Detect degraded state |
| Leader | A | Assess transfer risk |
| AZ/rack of each member | A:az1 B:az2 C:az3 | Failure domain |
| Queue Ready/Unacked | 20/5 | Traffic baseline |
| Confirm p95/p99 | measured | Detect spikes |
| Current outbox source | Order DB | Recovery after `UNKNOWN` |
| Queue leaders per node | measured | Evaluate rebalancing |

### 5.2. Why Is `quorum_status` More Crucial Than `cluster_status` Alone?

A cluster can have four out of five nodes up while queue Q resides only on A/B/C, with A and B both broken. Then Q retains just 1/3 even though the cluster has 3/5 online.

### 5.3. Quorum-Critical Node Check

`rabbitmq-diagnostics check_if_node_is_quorum_critical` indicates whether stopping **the checked node** would strip any quorum queue/stream of majority. It is a helpful preflight gate before rolling restarts, yet does not replace checking disks, Khepri metadata, node membership, or AZ distribution.

### 5.4. Check Permissions and Target Command

`rabbitmq-queues` commands are **administrative** commands and should never run under runtime application credentials lacking operational authority. On Windows native installs, use `rabbitmq-queues.bat`; bash examples assume CLI access and network reachability to admin nodes.

## 6. Declaring a New Quorum Queue with the Right Group Size

### 6.1. Declaration Arguments

```java
Map<String, Object> args = Map.of(
    "x-queue-type", "quorum",
    "x-quorum-initial-group-size", 3
);

channel.queueDeclare(
    "billing.orders.qq",
    true,   // durable
    false,  // exclusive=false
    false,  // autoDelete=false
    args);
```

This sets the **initial group size** at declaration. For existing queues:

- Redeclaring with `x-quorum-initial-group-size=5` does not add members.
- Changing `x-queue-type` from classic to quorum on the same queue name triggers `PRECONDITION_FAILED`.
- To add/remove replicas, use **member management** or configured CMR.
- RabbitMQ's default initial group size is typically 3; the cluster must have suitable nodes/members in practice.

### 6.2. Members Cannot Exceed Available Host Nodes

A quorum queue never places two members on the same RabbitMQ node. To have 5 members, you need **at least 5 cluster nodes** and valid placement conditions. In a 5-node cluster, declaring a 3-member queue normally uses only three nodes, not all five automatically.

### 6.3. Target Policy Settings Differ from Initial Size

| Setting | Purpose | When applied |
| --- | --- | --- |
| `x-queue-type` | Selects quorum queue | At declaration |
| `x-quorum-initial-group-size` | Initial member count | At declaration |
| `quorum_queue.continuous_membership_reconciliation.enabled` | Enables CMR | Broker config |
| `target-group-size` (policy) | Target group size for CMR | While CMR runs |
| `x-quorum-target-group-size` | Per-queue CMR target | Queue argument; does not auto-alter active membership |
| `queue-leader-locator` | Initial leader selection rule | Policy/config |
| `member-placement-tag` (4.4+) | Places members by node tag/AZ | Placement policy |

## 7. Adding One Member: `rabbitmq-queues add_member`

### 7.1. Official Syntax

```bash
rabbitmq-queues add_member [-p <vhost>] <queue-name> <node>
```

Example **run only in a modifiable lab cluster**:

```bash
rabbitmq-queues add_member \
  -p / billing.orders.qq rabbit@d
```

Goal: add a replica of `billing.orders.qq` onto node D, provided D belongs to the cluster, does not already host a member of Q, and queue/cluster conditions hold.

### 7.2. Required Preconditions

- Queue Q currently holds **majority** and has a working leader.
- Target node D is **already joined to the cluster**, reachable, and has sufficient disk/memory/network.
- D **is not already a member of Q** and hits no placement conflicts.
- ACL/permissions and CLI version support the command.
- Sufficient capacity exists to transfer/catch up the Raft log.
- Transition redundancy is intact with no concurrent maintenance on other members.

### 7.3. Step-by-Step Procedure for One Queue

```text
Preflight:
  Q members A/B/C, leader A, all healthy
  D online, not hosting Q

Action:
  rabbitmq-queues add_member -p / Q rabbit@d

Verify:
  rabbitmq-queues quorum_status -p / Q
  Members show A/B/C/D
  Check role, health, catch-up
  Publisher confirms continue progressing

Decision:
  Do not remove B until D is proven ready
```

**`add_member` outcomes differ from `rebalance leader`.** D typically starts as a follower while A stays leader. Seeing D appear in the list is just one step; verify replication readiness and post-change majority.

### 7.4. Scaling 3 → 5: Two Commands, Two Checkpoints

```bash
# In lab, after snapshot and approval.
rabbitmq-queues add_member -p / billing.orders.qq rabbit@d

# VERIFY quorum_status and member D.
rabbitmq-queues quorum_status -p / billing.orders.qq

# Only once healthy:
rabbitmq-queues add_member -p / billing.orders.qq rabbit@e

# VERIFY 5 members, leader, health.
rabbitmq-queues quorum_status -p / billing.orders.qq
```

The end state requires **5 real members**, not merely 5 cluster nodes. If D or E has not finished replicating, never claim the queue survives two faults yet.

## 8. Removing One Member: `rabbitmq-queues delete_member`

### 8.1. Official Syntax

```bash
rabbitmq-queues delete_member [-p <vhost>] <queue-name> <node>
```

Example **for lab/approved maintenance only**:

```bash
rabbitmq-queues delete_member \
  -p / billing.orders.qq rabbit@b
```

Goal: modify **this specific queue's membership** to remove B from its Raft group. This command **does not** remove RabbitMQ node B from the cluster.

### 8.2. Cases to Distinguish

- **B is a healthy follower:** reduces group size if majority stays intact, yet lowers redundancy.
- **B is leader:** removal can trigger a leader election/transfer, impacting confirm latency. Schedule with traffic monitoring and headroom.
- **B is temporarily offline:** do not automatically delete membership; normally recover B first.
- **B is permanently lost:** remove only per approved recovery/decommission workflow, still requiring Q's majority to commit the change.
- **B hosts multiple queues:** `delete_member` targets one queue; `shrink B` touches many queues with wider blast radius.

### 8.3. Ordering When Replacing a Node

With Q initially A/B/C, replacing B with D:

```text
Step 1: Q=A,B,C, leader=A, quorum=2
Step 2: add D → Q=A,B,C,D, quorum=3
Step 3: verify D healthy/caught up
Step 4: delete B → Q=A,C,D, quorum=2
Step 5: verify Q and publish/consume
```

**Never run `delete_member B` before D is added**, especially if either A or C is degraded.

### 8.4. If Delete Fails

Never go ahead and shut down B assuming "the command was sent." Check:

1. CLI exit code and error message.
2. Latest `quorum_status`.
3. Does the queue retain leader and majority?
4. Is another operation or catch-up in progress?
5. Is another worker or CMR touching membership concurrently?
6. Are outbox confirm `UNKNOWN` counts spiking?

When a membership mutation lacks a definitive outcome, **re-read live state** before retrying so you do not fire sequential mutations against stale assumptions.

## 9. Bulk-Adding Replicas: `rabbitmq-queues grow`

### 9.1. Syntax and Two Crucial Selectors

RabbitMQ CLI documentation defines:

```bash
rabbitmq-queues grow <node> <all | even> \
  [--vhost-pattern <regex>] [--queue-pattern <regex>]
```

Two selectors:

- `all`: targets **every quorum queue matching filters** to attempt adding a member on the target node.
- `even`: targets only quorum queues **currently holding an even number of replicas**. It does NOT mean "half the queues arbitrarily" or "queues with even indices."

An official scoped example:

```bash
# LAB: Add a replica on D for all quorum queues
# starting with billing. in vhost integration-lab.
rabbitmq-queues grow rabbit@d all \
  --vhost-pattern "^integration-lab$" \
  --queue-pattern "^billing[.]"

# LAB: Target only quorum queues with an even member count.
rabbitmq-queues grow rabbit@d even \
  --vhost-pattern "^integration-lab$" \
  --queue-pattern "^billing[.]"
```

This is a **state-mutating command**. Never run in production without inventorying every queue matching the regex and securing approval. Check your exact RabbitMQ version's syntax via `rabbitmq-queues help`.

### 9.2. When to Use `grow all`?

Suppose 20 queues currently hold 3 members across A/B/C and node D just joined. Running `grow rabbit@d all` attempts to add a member on D for eligible queues, shifting most from 3→4.

**That alone does not raise fault tolerance**, since 4 members still require 3. If your goal is 5 members, continue growing onto E once D is healthy, or configure CMR targeting 5 appropriately.

Another hazard: matching thousands of queues forces heavy log replication across disk and network I/O. Batch carefully by vhost/queue-pattern and measure before proceeding.

### 9.3. How Is `grow even` Useful?

For example, Q1 has 4 members, Q2 has 3, Q3 has 2:

| Queue | Initial | `grow ... even` if target doesn't host queue yet | Result |
| --- | ---: | --- | --- |
| Q1 | 4 | Attempts add to reach 5 | Odd group; tolerance rises from 1 to 2 |
| Q2 | 3 | **Skipped** | Stays 3 |
| Q3 | 2 | Attempts add to reach 3 | Odd group; tolerance rises from 0 to 1 |

The keyword **`even`** refers strictly to current group size and does not guarantee every addition succeeds; majority, target node, disk, and networking must all be healthy.

### 9.4. Pre-Bulk-Grow Checklist

1. Identify exact vhosts, queue names, member lists, and data footprints of matched queues.
2. Calculate quorum thresholds before and after each step.
3. Ensure the target node holds sufficient disk for extra Raft logs and ongoing writes.
4. Ensure inter-node connectivity and bandwidth cover catch-up traffic.
5. Verify no rolling upgrades, rebalances, or unexpected CMR runs are touching the same group.
6. Run in bounded batches, logging commands and exit codes.
7. Verify actual member counts per queue, not merely "queues processed."
8. Monitor publisher confirm p99, disk latency, network egress, and election counts.
9. Halt immediately on quorum loss or resource alarms.

## 10. Bulk-Removing Replicas: `rabbitmq-queues shrink`

### 10.1. Syntax

```bash
rabbitmq-queues shrink <node> [--errors-only]
```

Example (lab or approved maintenance):

```bash
rabbitmq-queues shrink rabbit@b
```

`shrink` attempts to **remove quorum queue members residing on node B**. It affects multiple queues rather than a single one, and does not shut down machine B or remove it from the cluster immediately.

### 10.2. Why Is `shrink` Riskier Than a Single `delete_member`?

| Criterion | `delete_member` | `shrink` |
| --- | --- | --- |
| Scope | One queue + node | Many queues on that node |
| Ease of scope preview | Inspect one specific queue | Must inventory **every queue with a member on that node** |
| Quorum risk | Single group | Many groups, possibly at varying degradation |
| Best fit | Targeted fixes | Planned node decommission/drain |
| Verification needed | One queue | Every impacted queue |

If node B hosts 200 quorum queue members, a single `shrink` can reduce membership on **all 200 queues**, trigger leader transitions, and reduce fault tolerance during transition.

### 10.3. Safe Host Replacement Flow

Suppose cluster A/B/C holds 100 queues, each with 3 members. Goal: replace B with D:

```text
1. Join D into the RabbitMQ cluster.
2. Inventory every queue containing member B.
3. Grow member D (scoped per plan).
4. Verify per-queue that D is healthy and replicated.
5. Verify all impacted queues still retain majority.
6. Shrink B inside the maintenance window.
7. Verify all queues post-shrink and check business SLOs.
8. Decommission B per cluster workflow.
```

Never treat `grow D` succeeding on 95/100 queues as license to `shrink B` across all 100 queues. Those remaining 5 queues could lose redundancy or hit partial shrink errors.

### 10.4. If `shrink` Reports Partial Success

- Never run `forget_cluster_node` immediately.
- Log which queues still retain member B versus which swapped.
- Inspect `quorum_status` on the failing queues.
- Check causes: missing majority, lagging catch-up, target metadata, permissions, resource alarms.
- Remediate and re-run scoped cleanly, or use `delete_member` per queue.
- Never wipe B's persistent volume before verification completes.

### 10.5. `forget_cluster_node` Is Not a Replica Migration Tool

`forget_cluster_node` manages **cluster node membership**, unlike quorum queue `delete_member`/`shrink`. When permanently removing a node, RabbitMQ may try to clean up related queue memberships, yet doing so is not equivalent to **grow replacement → verify → shrink old**. Never abuse it as a quick fix for a queue that lost quorum.

## 11. Runbook: Replacing a RabbitMQ Node Without Losing Quorum

### 11.1. Objective

- Start: Q on A/B/C, leader A.
- Node B is scheduled for infrastructure retirement.
- Node D is provisioned and ready.
- End: Q on A/C/D, keeping 3 members and 1-member fault tolerance.

### 11.2. Flow Diagram

```mermaid
flowchart TD
    S["Q members A/B/C<br/>3/3 healthy"] --> J["Join D into cluster"]
    J --> PRE{"D healthy + Q majority?<br/>Storage/network sufficient?"}
    PRE -->|"No"| STOP["HALT change<br/>do not shrink B"]
    PRE -->|"Yes"| ADD["add_member D<br/>Q=A/B/C/D"]
    ADD --> SYNC{"Quorum status and D catch-up<br/>confirm latency OK?"}
    SYNC -->|"No"| STOP
    SYNC -->|"Yes"| REM["delete_member B<br/>Q=A/C/D"]
    REM --> POST{"A/C/D healthy?<br/>leader+confirms OK?"}
    POST -->|"Yes"| DONE["Node replacement done<br/>audit and monitor"]
    POST -->|"No"| REC["Recover per live state<br/>never wipe data hastily"]
```

### 11.3. Illustrative Commands for Q in a Lab Vhost

```bash
# Step 1 — Read-only preflight.
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p integration-lab billing.orders.qq

# Step 2 — D was joined to the cluster beforehand by an admin.
# Do not script automatic cluster joins blindly in this lesson.

# Step 3 — Add D only while group retains majority.
rabbitmq-queues add_member \
  -p integration-lab billing.orders.qq rabbit@d

# Step 4 — Readback/verify member and health.
rabbitmq-queues quorum_status -p integration-lab billing.orders.qq

# Step 5 — Only once D is healthy, remove B.
rabbitmq-queues delete_member \
  -p integration-lab billing.orders.qq rabbit@b

# Step 6 — Final verification.
rabbitmq-queues quorum_status -p integration-lab billing.orders.qq
```

**Do not paste the whole block into a production terminal.** Mutating steps must execute one at a time after preflight, considering queue data, worker ownership, and approval plans.

### 11.4. Expected State Progression

| Stage | Configured members | Q majority | Possible leader | Availability |
| --- | --- | ---: | --- | --- |
| Before | A/B/C | 2 | A | Healthy if 3 members reachable |
| After add D | A/B/C/D | 3 | A or other valid leader | Healthy only if ≥3 members truly ready |
| After delete B | A/C/D | 2 | A/C/D | Healthy if ≥2 members reachable |
| After D restart/rejoin | A/C/D | 2 | Eligible member | D must catch up if offline |

Never assume add/delete always keeps the same leader. If B was leader, deleting B triggers a leader change, brief pause, and `UNKNOWN` confirms.

### 11.5. If D Fails to Catch Up or Add Fails

- **Do not delete B**.
- Inspect D's disk space, node name, inter-node network, and log replication.
- Cross-check `quorum_status` and broker logs.
- If aborting, stabilize Q in its healthy state.
- If `add` mutated membership yet D is unhealthy, recompute N/Q and roll back or recover carefully; never blindly send `delete D` when lacking majority.

### 11.6. Rollback After Deleting B

If Q now sits on A/C/D and D hits trouble, options after verifying majority include:

- Restore D if it is only a transient network/disk glitch.
- If B still belongs to the cluster, consider adding B back while Q still holds majority, verify health, and then remove the faulty node.
- If quorum is lost, **normal add/remove commands cannot succeed**.
- Never spoof node identities or casually copy volumes between hosts.

**Rollback is never just "blindly running the reverse command."** Base every move on live membership and committed state.

## 12. Quorum Loss: Why Can't `add_member` Revive It Directly?

### 12.1. Example: 3 Members, Only One Remaining

```text
Q members: A/B/C
Online reachable: A
Offline/unreachable: B,C
Required majority: 2

Operator tries:
  rabbitmq-queues add_member Q rabbit@d

Expected result:
  Cannot normally commit the membership change
  because the current group lacks majority.
```

You cannot arbitrarily redefine quorum as "A+D makes two members" when D **was never validly added via consensus**.

### 12.2. Proper Procedure on Majority Loss

1. Distinguish a network partition from permanent node/storage loss.
2. Freeze membership changes and rolling upgrades.
3. Restore networking or at least one lost member with its intact Raft data.
4. Inspect leader election and `quorum_status` post-recovery.
5. Consider add/grow/delete/shrink only once majority operates again.
6. If majority cannot recover due to permanent data loss, trigger dedicated DR runbooks and assess RPO/RTO.
7. Reconcile producer outbox and downstream inbox; never assume unconfirmed publishes were safe.

### 12.3. Why Not `reset`/Wipe Volumes to "Refresh the Node"?

Doing so can destroy committed Raft logs and change cluster identity, making confirmed messages unrecoverable. This directly affects business data; handle only via disaster recovery runbooks after evaluating backups and downstream state.

## 13. Leader Locator: Selecting the **Initial** Leader

### 13.1. Two Common Strategies

RabbitMQ supports two initial leader strategies:

- `client-local` (default in 4.4 docs): prefers the node used by the client declaring the queue, provided that node is an eligible member.
- `balanced`: selects a member on the node currently holding fewer quorum leaders (within the release's algorithm/thresholds).

Configurable via:

1. Policy `queue-leader-locator` (recommended when supported).
2. `rabbitmq.conf` via `queue_leader_locator`.
3. Queue argument `x-queue-leader-locator` at declaration time.

### 13.2. Example Configuration

```ini
# rabbitmq.conf (example configuration when provisioning)
queue_leader_locator = balanced
```

Policy example (verify CLI syntax/version):

```bash
rabbitmqctl set_policy leader-balance \
  "^billing[.]" \
  '{"queue-leader-locator":"balanced"}' \
  --apply-to queues
```

**Never apply sample policies to production before auditing matched queues and policy priorities.**

### 13.3. Initial Leader Locator Does NOT Move All Existing Leaders

Changing the policy today will not make hundreds of running quorum queues instantly transfer their leaders to quieter nodes. Initial leader policy governs newly created queues, whereas **rebalancing existing leaders** requires `rebalance quorum`.

### 13.4. The Leader Need Not Sit Closest to the Application

`client-local` can save one hop in certain topologies yet creates **hotspots** if all services declare queues through one gateway node. `balanced` spreads leader counts, yet does not balance **byte throughput/CPU/disk**: one heavy queue can consume more resources than hundreds of idle ones.

Choose using real measurements, not counts alone.

## 14. Rebalancing Leaders: `rabbitmq-queues rebalance quorum`

### 14.1. Current Commands

```bash
# Lab or approved maintenance only.
rabbitmq-queues rebalance quorum

# Restrict by queue name (regex).
rabbitmq-queues rebalance quorum \
  --queue-pattern "^billing[.]"

# Restrict by vhost (regex).
rabbitmq-queues rebalance quorum \
  --vhost-pattern "^integration-lab$"

# Can be combined when CLI version supports both.
rabbitmq-queues rebalance quorum \
  --vhost-pattern "^integration-lab$" \
  --queue-pattern "^billing[.]"
```

### 14.2. What Changes?

Example before:

```text
Cluster nodes: A/B/C

Q1 members A/B/C — leader A
Q2 members A/B/C — leader A
Q3 members A/B/C — leader A
Q4 members A/B/C — leader B
Q5 members A/B/C — leader A
```

After rebalancing, the target is a more balanced leader spread:

```text
Q1 members A/B/C — leader A
Q2 members A/B/C — leader B
Q3 members A/B/C — leader C
Q4 members A/B/C — leader B
Q5 members A/B/C — leader A
```

**Note:** the table illustrates the balancing goal only, without promising RabbitMQ picks those exact leaders for every queue.

### 14.3. What Does NOT Change?

After `rebalance quorum`:

- `Q1` still has members A/B/C.
- No replica of Q1 is created on node D.
- No replica of Q1 is removed from node A.
- Quorum tolerance does not jump from one fault to two faults.
- Same-AZ placement skew is not fixed.
- Cluster node count does not grow.
- Queues currently **lacking majority** are not rescued.
- Publishers/consumers do not gain exactly-once business semantics.

### 14.4. Rebalancing Can Have Immediate Runtime Impact

Leader transfers/elections change which node coordinates queue state transitions. Meanwhile:

- Publisher confirms can lag or go `UNKNOWN`.
- Consumer deliveries can briefly pause.
- Some consumer connections/channels may trigger client recovery.
- Unacked deliveries can redeliver on connection/leader failover.
- Network/CPU/disk loads shift across nodes.
- Rebalancing too many queues simultaneously can cause significant spikes.

Therefore rebalance with bounded scope (vhost/queue regex), inside maintenance windows when necessary, monitoring p99 confirm latency and business queue lag.

### 14.5. Never Use Rebalance to "Evict a Member from a Node"

If B is about to be decommissioned and Q is on A/B/C, rebalancing Q's leader to A **does not remove member B**. When B shuts down, Q still loses one replica. To put Q on A/C/D, you must **add D → verify → delete B**, or run a planned grow/shrink.

## 15. Evaluating Leader Distribution by Workload Rather Than Raw Counts

### 15.1. Leader Count Is a Coarse Metric

Suppose:

| Node | Quorum leaders | Total ingress MB/s (hypothetical) | CPU (hypothetical) |
| --- | ---: | ---: | ---: |
| A | 30 | 300 | 90% |
| B | 30 | 20 | 35% |
| C | 30 | 20 | 37% |

All three nodes hold **equal leader counts**, yet A is overloaded because it leads heavy queues. Monitor:

- Publish ingress bytes/s per queue/leader.
- p95/p99 confirm latency.
- Raft replication/network bandwidth.
- Disk write IOPS/fsync latency.
- Consumer delivery/ACK rates.
- Queue backlog and message sizes.
- GC/CPU/memory alarms.

### 15.2. When Should You Rebalance?

- After many queue leaders concentrate on one node following deploys/upgrades/restarts.
- After a node recovers and catches up.
- When leader distribution is markedly skewed and saturating a node.
- After reviewing workloads/AZ topology to avoid triggering unnecessary cross-zone traffic.

### 15.3. When Should You NOT Rebalance?

- When queues lack majority or multiple members are catching up.
- While the broker has severe disk/memory alarms.
- While recovering from a major outage or executing DR.
- During ongoing rolling upgrades or other membership changes.
- If applications lack safe publisher confirms and consumer idempotency.
- Without monitoring and rollback thresholds.

### 15.4. RabbitMQ 4.4 and Traffic-Aware Auto Leader Migration Plugins

RabbitMQ 4.4 release notes mention a **leader migration plugin** in **Tanzu RabbitMQ** capable of considering ingress traffic to move leaders closer to publish sources. This is a **distribution/product-specific capability**—never assume every RabbitMQ OSS instance includes or enables it.

Standard `rebalance quorum` focuses on **distributing leaders across nodes**, without inherently optimizing traffic locality, cross-AZ costs, or workload-weighted CPU.

## 16. CMR: Continuous Membership Reconciliation

### 16.1. What Does CMR Do?

CMR lets RabbitMQ **periodically/via triggers attempt to grow quorum queue members** toward a configured `target_group_size` when:

- CMR is enabled.
- The queue has fewer members **than target**.
- Eligible nodes not yet hosting a member exist.
- The queue retains leader/majority to commit membership changes.
- Infrastructure has sufficient capacity for replication and storage.

CMR **does not replace** manual membership management across every outage, particularly for permanently lost nodes.

### 16.2. Sample CMR Config

```ini
# rabbitmq.conf: illustrative example only; review before applying.
quorum_queue.continuous_membership_reconciliation.enabled = true
quorum_queue.continuous_membership_reconciliation.target_group_size = 3

# Default: false; never enable automatically without a runbook.
quorum_queue.continuous_membership_reconciliation.auto_remove = false

# Default check interval: 60 minutes.
quorum_queue.continuous_membership_reconciliation.interval = 3600000

# Delay after trigger event, in milliseconds.
quorum_queue.continuous_membership_reconciliation.trigger_interval = 10000
```

Current documentation defaults: `enabled=false`, `auto_remove=false`, 60-minute interval, and 10-second trigger delay. Never equate **target size** with the broker actually reaching that member count; re-verify from `quorum_status`.

### 16.3. Overriding Target via Policy or Queue Argument

CMR accepts target size from:

- Broker config: `quorum_queue.continuous_membership_reconciliation.target_group_size`.
- RabbitMQ policy key: `target-group-size`.
- Queue argument: `x-quorum-target-group-size`.

`x-quorum-initial-group-size` and `x-quorum-target-group-size` differ: one sets member count at **initial creation**, while the other guides reconciliation when enabled.

Policy example (lab only after validating JSON/priority/version):

```bash
rabbitmqctl set_policy qq-target-size \
  "^billing[.]" \
  '{"target-group-size":5}' \
  --apply-to quorum_queues
```

### 16.4. Easy-to-Miss Limits of CMR Triggers

Per 4.4 documentation:

- CMR checks every **60 minutes** by default.
- It can be triggered on **new node joins**, **permanent node removals**, or relevant policy changes.
- **Temporary node/member failures do not trigger membership reconciliation automatically**.
- Rolling upgrades typically **do not trigger** because the node is expected back.
- Permanent node loss requires explicit removal or opted-in `auto_remove`, rather than auto-deleting by default.

**Key insight:** When CMR is enabled and Q is on A/B/C with B offline, the group **still has 3 configured members**; B going offline does not shrink configured count to 2 and instantly add D. Distinguish configured members from online/reachable members.

### 16.5. CMR Cannot Rescue Lost Majority

If Q A/B/C is down to A, CMR cannot pull D/E into a consensus-less group to revive it. You must restore majority or follow approved DR workflows.

### 16.6. CMR and Manual Actions Must Coordinate

If an operator is migrating Q from A/B/C to A/C/D while CMR enforces target=5, reconciliation may try adding extra members. Therefore:

- Inspect active broker/policy targets first.
- Coordinate or temporarily adjust automation per approved runbooks.
- Prevent uncoordinated concurrent controllers from editing the same queue's membership.
- Always verify live membership once the cluster settles.

## 17. Placement by Availability Zone, Rack, and Failure Domain

### 17.1. Placing Members Properly Is Essential for Meaningful HA

A 3-member queue A/B/C where all three sit in one AZ:

```text
AZ-1: A, B, C (all 3 members of Q)
AZ-2: D, E (no Q members)

AZ-1 fails:
  Cluster retains D/E online
  Yet Q drops to 0/3 members
  → NO QUORUM.
```

Far better if three members spread evenly:

```text
AZ-1: A (Q member)
AZ-2: B (Q member)
AZ-3: C (Q member)

One AZ fails:
  Q retains 2/3 members
  can continue serving after leader election if needed.
```

Never count cluster nodes per AZ and assume per-queue placement is valid. **Inspect actual members**.

### 17.2. RabbitMQ 4.4: AZ-Aware Member Placement

Starting in RabbitMQ 4.4, official docs support node tags and specifying a tag to spread quorum members:

```ini
# On each node, az matches its real AZ.
node_tags.az = az1

# Enable placement by the "az" node tag where supported.
quorum_queue.member_placement_tag = az
```

Also selectable via policy `member-placement-tag` or queue argument `x-member-placement-tag`, following 4.4 precedence rules.

**Notes:**

- Node tags guide placement metadata and do not automatically create/move replicas of existing queues.
- If insufficient distinct nodes/tags exist, placement may not achieve full spread; watch warnings and verify live membership.
- With placement tags enabled, `quorum_status` can display each member's AZ.
- A 5-member group across only 3 AZs requires calculating per-AZ member density; never promise surviving arbitrary AZ failures simply for "using five replicas."

### 17.3. Adding D to A/B/C Does Not Automatically Improve AZ Placement

If A/B/C span three AZs yet D shares an AZ with A, the intermediate 4-member group puts two members in one AZ. Losing that AZ leaves Q at 2/4, **without majority**.

Evaluate **AZ member distribution and intermediate group sizes**, not solely the end state. Moving 3→5 demands analyzing full-AZ loss risk at every transition step.

### 17.4. Leader Placement Differs from Member Placement

- **Member placement:** selects which nodes host data replicas.
- **Leader locator:** chooses which member initially holds leadership.
- **Leader rebalance:** shifts leadership among existing members.
- **CMR/grow:** tries adding members onto newly eligible nodes.

Running `rebalance quorum` does not move a replica from AZ1 to AZ3. Moving replicas requires planned add/grow → verify → delete/shrink while respecting majority mechanics.

### 17.5. AZ-Aware Placement Does Not Promise Zero Downtime

Application teams must understand:

- Losing one AZ while majority remains allows Raft to keep/elect a leader.
- Election can take a brief moment.
- In-flight publisher confirms can go `UNKNOWN`.
- Client load balancers and DNS must reconnect to healthy nodes.
- Consumers can redeliver unACKed deliveries.

Quorum protects queue state, while **outbox, publisher confirms, idempotent consumers, and retry/backoff** protect the end-to-end business workflow.

## 18. Java AMQP 0-9-1: Declaring Queues Without Managing Raft Membership

### 18.1. Limits of AMQP Clients

The RabbitMQ Java client can:

- Declare queues with `x-queue-type=quorum`.
- Set initial group size at queue creation.
- Publish with publisher confirms and mandatory returns.
- Consume and ACK/NACK deliveries.
- Reconnect when leaders or gateways move.

However, **AMQP 0-9-1 exposes no standard method for `rabbitmq-queues add_member/delete_member/grow/shrink/rebalance`**. Those are administrative broker operations via CLI/management/automation and belong outside application message handlers.

### 18.2. Declaring a Quorum Queue in Java

```java
import com.rabbitmq.client.Channel;

import java.io.IOException;
import java.util.Map;

public final class QuorumQueueDeclaration {

    private QuorumQueueDeclaration() {}

    public static void ensureTopology(Channel admin)
            throws IOException {

        // Only when service has configure permissions and owns
        // topology provisioning (typically in lab environments).
        admin.exchangeDeclare(
            "billing.events", "topic", true);

        Map<String, Object> arguments = Map.of(
            "x-queue-type", "quorum",
            "x-quorum-initial-group-size", 3
        );

        admin.queueDeclare(
            "billing.orders.qq",
            true,   // durable
            false,  // non-exclusive
            false,  // non-auto-delete
            arguments);

        admin.queueBind(
            "billing.orders.qq",
            "billing.events",
            "order.paid");
    }
}
```

Verify actual group size after declaration. For **existing queues**, redeclaring does not resize membership, and mismatched queue types/arguments close the channel with `PRECONDITION_FAILED`.

### 18.3. Java Publisher Using Confirms Without Treating UNKNOWN as Success

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeoutException;

public final class QuorumPublishOnce {

    private QuorumPublishOnce() {}

    // Intentionally publishes only 1 inflight message.
    // Example does NOT handle basic.return itself; caller must
    // correlate returns before marking SENT.
    public static void publishAndWaitConfirm(
            Channel channel,
            UUID stableEventId,
            String jsonPayload)
            throws IOException, InterruptedException, TimeoutException {

        channel.confirmSelect();

        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId(stableEventId.toString())
                .contentType("application/json")
                .deliveryMode(2) // persistent
                .build();

        channel.basicPublish(
            "billing.events",
            "order.paid",
            true, // mandatory: requires return listener
            props,
            jsonPayload.getBytes(StandardCharsets.UTF_8));

        channel.waitForConfirmsOrDie(10_000L);

        // Here we only know publisher confirms ACKed.
        // Must also check matching mandatory/basic.return:
        // ACK + returned NO_ROUTE != delivered-to-target.
        //
        // On wait timeout, broker may already have committed;
        // never mint a new eventId on retry.
    }
}
```

**Common design bug:** rotating `stableEventId` per publish attempt blinds consumers to duplicate physical copies of the same logical event. Use a **transactional outbox** to preserve stable event IDs.

### 18.4. Java Consumer Using Manual ACK After Business Commit

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

public final class QuorumConsumerWorker {

    @FunctionalInterface
    public interface BusinessHandler {
        // Returns AFTER DB transaction COMMITS.
        // Idempotent by eventId, never by delivery tag.
        void processAndCommit(byte[] body) throws Exception;
    }

    public static String register(
            Channel channel, BusinessHandler handler)
            throws IOException {

        channel.basicQos(8); // per-consumer prefetch

        return channel.basicConsume(
            "billing.orders.qq",
            false, // manual consumer ACK
            (consumerTag, delivery) -> {
                long tag =
                    delivery.getEnvelope().getDeliveryTag();

                try {
                    handler.processAndCommit(delivery.getBody());
                } catch (Exception dbOrBusinessFailure) {
                    // Educational: permanent reject branch.
                    // REQUIRES proper DLX/DLQ if retention is needed.
                    // Transient failures should use delayed retries.
                    channel.basicNack(tag, false, false);
                    return;
                }

                // ACK only post-COMMIT; never catch ACK I/O
                // and NACK the same tag if ACK outcome is UNKNOWN.
                channel.basicAck(tag, false);
            },
            cancelled ->
                System.out.println("Cancelled " + cancelled));
    }
}
```

**When leaders shift:** if a consumer committed to DB yet its ACK failed to reach the broker, the message can redeliver. Business handlers must use `eventId` + unique constraints / transactional inbox to enforce **one business effect**.

### 18.5. Do Not Use the Java Client to "Move the Leader to My Node"

If an app connects to node D, it does not pull Q's leader onto D. The broker routes operations to the queue leader. Leader selection/transfer belongs to RabbitMQ—there is no `channel.setQueueLeader("rabbit@d")` in standard AMQP.

## 19. Spring AMQP: Topology and Publisher Confirms During Rebalancing

### 19.1. Reference Spring Boot Properties

```yaml
spring:
  rabbitmq:
    addresses: rabbit-a:5672,rabbit-b:5672,rabbit-c:5672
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
        max-concurrency: 4
        prefetch: 8
        default-requeue-rejected: false
```

Inject credentials here from a secret manager. This is an **illustrative config**: if using specific failover hosts, TLS, or HA services, verify host resolution, DNS/ports, and container settings on your Spring Boot version.

### 19.2. Defining a Quorum Queue with `QueueBuilder`

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingQuorumTopology {

    @Bean
    public DirectExchange billingExchange() {
        return new DirectExchange(
            "billing.events", true, false);
    }

    @Bean
    public Queue billingOrdersQueue() {
        return QueueBuilder.durable("billing.orders.qq")
                           .quorum()
                           .build();
    }

    @Bean
    public Binding billingOrdersBinding(
            Queue billingOrdersQueue,
            DirectExchange billingExchange) {

        return BindingBuilder
            .bind(billingOrdersQueue)
            .to(billingExchange)
            .with("order.paid");
    }
}
```

`QueueBuilder.quorum()` declares the corresponding queue type without altering existing queue members. Provision topology upfront via IaC/admin tools so runtime consumer permissions stay least-privilege. Never treat `@Bean` declarations as a mechanism to resize group size.

### 19.3. Spring Publisher Using Correlated Confirm/Return

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class BillingPublisherWithConfirm {
    private final RabbitTemplate template;

    public BillingPublisherWithConfirm(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(
            UUID stableEventId,
            String payloadJson) throws Exception {

        MessageProperties props = new MessageProperties();
        props.setMessageId(stableEventId.toString());
        props.setContentType(
            MessageProperties.CONTENT_TYPE_JSON);
        props.setDeliveryMode(
            MessageDeliveryMode.PERSISTENT);

        Message msg = new Message(
            payloadJson.getBytes(StandardCharsets.UTF_8),
            props);

        CorrelationData correlation =
            new CorrelationData(stableEventId.toString());

        template.send(
            "billing.events", "order.paid",
            msg, correlation);

        CorrelationData.Confirm confirm =
            correlation.getFuture().get(10, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "NACK for " + stableEventId);
        }

        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                "NO_ROUTE for " + stableEventId);
        }

        // Confirmed + not returned (with mandatory) alone
        // proves broker accepted/routed.
        // Mark outbox SENT inside a separate DB transaction.
    }
}
```

Both `publisher-confirm-type=correlated`, `publisher-returns=true`, and `mandatory=true` must be active. If `getFuture().get` times out, it is **`UNKNOWN`**—the quorum queue may have committed it; retry with the same `eventId` against idempotent consumers.

If an exchange routes to an audit queue yet lacks the Billing binding, `mandatory` will not return. Add topology validation covering every required business target.

### 19.4. Spring Consumer Returns Only After Commit

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingEventListener {
    private final BillingTransactionalService service;

    public BillingEventListener(
            BillingTransactionalService service) {
        this.service = service;
    }

    @RabbitListener(queues = "billing.orders.qq")
    public void onOrderPaid(String json) {
        service.processAndCommitIdempotently(json);
        // Spring AUTO ACK fires after listener succeeds.
    }
}
```

`BillingTransactionalService` is a project-supplied service performing business work and dedup marking inside **one DB transaction** committed prior to returning. Spring `AcknowledgeMode.AUTO` differs from RabbitMQ broker `autoAck=true`.

With `default-requeue-rejected=false`, ensure a valid DLX/DLQ handles permanent errors rather than dropping them. Transient SQL/HTTP faults need bounded retries with backoff, never hot requeue loops.

### 19.5. Spring Does Not Auto-Rebalance Queue Leaders

Spring `RabbitAdmin`/`QueueBuilder` handles AMQP declarations; it neither replaces `rabbitmq-queues rebalance quorum` nor CMR. Mixing broker admin privileges into listener services widens blast radius and violates separation of duties.

## 20. Controlled Change Workflow: Preflight → Mutate → Verify → Rollback

### 20.1. Concrete Change Request

Example plan:

```text
Change ID: QQ-MOVE-2026-001
Target: billing.orders.qq
Vhost: integration-lab
Before members: A, B, C
Before leader: A
After members: A, C, D
Change type: add_member D; delete_member B
Window: staging lab first, production after approval
Dependencies: D ready, disk/network healthy, A/C reachable
Risk: transient confirm UNKNOWN, redelivery, temporary N=4
Abort triggers: quorum lost, broker disk alarm, p99 spike,
                unexpected leader flapping, D not catching up
Rollback: observe live membership, restore healthy majority
Business guard: outbox eventId + idempotent Billing
```

Every change needs **verifiable targets and end states**, not vague instructions like "rebalance the broker."

### 20.2. Operator Gate Pseudocode

```text
READ server_version and cluster_status
READ quorum_status(Q)

ASSERT Q.type == quorum
ASSERT Q.members == expectedBefore
ASSERT Q.leader healthy
ASSERT count(reachable, eligible members) >= majority(Q)
ASSERT targetNode healthy + has disk/network
ASSERT no parallel membership/upgrade operation
ASSERT app outbox/confirm and consumer dedupe ready

EXECUTE exactly one mutation (add D)
READ quorum_status(Q) again
VERIFY new member + health + progress

IF any condition fails:
    STOP; do not delete B
ELSE:
    EXECUTE delete B
    READ quorum_status(Q)
    VERIFY target membership, leader, client and business SLO
```

This pseudocode illustrates **safety gates**, not production automation with full API error handling. Multi-queue moves require orchestration and per-queue tracking.

### 20.3. What to Log in Change Tickets

- Exact CLI commands/flags, nodes, vhost, and queues.
- Approvers and operators.
- Before/after members, leaders, and AZs.
- Start/end timestamps, exit codes, warnings, and errors.
- Replication and leader election observations.
- Publisher confirm/return p99 and `UNKNOWN` counts.
- Consumer redelivery and ACK rates.
- Business totals (invoices/orders, DLQ).
- Abort or rollback actions taken, if any.

### 20.4. Enforce Time and Scope Caps

Never fire `grow all` across thousands of queues unboundedly. Batch by small vhost/regex subsets and check health between rounds. When rebalancing leaders, test a subset first, watch p99, and steer recovery from live state rather than **blindly forcing leadership back onto an old node during quorum loss**.

## 21. Hands-On Lab: 3 → 5 Members, Then Leader Rebalance

### 21.1. Lab Environment

Minimum requirements:

- A **five-node** RabbitMQ cluster A/B/C/D/E with separate disks/volumes.
- Vhost `integration-lab` and queue `billing.orders.qq` declared with **3 members** A/B/C.
- Publisher with confirms, mandatory returns, and stable `eventId`.
- Consumer with manual ACK or Spring AUTO post-DB-commit + deduplication.
- Operator credentials authorized to run `rabbitmq-queues`.
- Metrics/logs covering leader/member state, confirms, and queue/consumer throughput.

Never use production queues or live customer data. Membership changes and node stops here belong strictly in isolated lab clusters or under approved change requests.

### 21.2. Lab A — Initial Snapshot

```bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status \
  -p integration-lab billing.orders.qq

rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Record configured members, leader, roles, AZs, online state, and baseline confirm latency. Verify Q holds **three actual members**.

### 21.3. Lab B — Add D (3 → 4)

```bash
# MUTATING: execute post-preflight.
rabbitmq-queues add_member \
  -p integration-lab billing.orders.qq rabbit@d

# READ-ONLY verification.
rabbitmq-queues quorum_status \
  -p integration-lab billing.orders.qq
```

Questions for learners:

- From 2, what does the majority threshold change to? **3**.
- If only A/B/C stay healthy, does Q hold majority? **Yes, 3/4**.
- If B drops while A/C/D are up yet D hasn't caught up, should you declare it healthy? **No**.
- Can both A and B be taken down simultaneously? **No, leaves 2/4**.

### 21.4. Lab C — Add E (4 → 5)

```bash
# Only proceed once D is healthy.
rabbitmq-queues add_member \
  -p integration-lab billing.orders.qq rabbit@e

rabbitmq-queues quorum_status \
  -p integration-lab billing.orders.qq
```

Once the 5-member group is healthy, threshold is **3/5**, tolerating up to **2 offline members** under proper conditions. Never treat E as ready merely because it was added; check catch-up, leader, and availability.

### 21.5. Lab D — Rebalance Leaders Without Changing Member Count

If additional test queues exist to balance:

```bash
# MUTATING: scoped inside lab vhost, avoiding production queues.
rabbitmq-queues rebalance quorum \
  --vhost-pattern "^integration-lab$" \
  --queue-pattern "^billing[.]"
```

Read back each queue:

```bash
rabbitmq-queues quorum_status \
  -p integration-lab billing.orders.qq
```

Assertions:

- Q's member set remains A/B/C/D/E.
- The leader may shift to another member.
- Quorum threshold stays 3.
- Producer confirms recover (despite brief pauses/`UNKNOWN`).
- Consumer DB effects do not duplicate even on redelivery.

### 21.6. Lab E — Remove Two Members (5 → 4 → 3)

```bash
# MUTATING: returning toward A/C/D.
rabbitmq-queues delete_member \
  -p integration-lab billing.orders.qq rabbit@e

rabbitmq-queues quorum_status \
  -p integration-lab billing.orders.qq

# Continue only while the 4-member group stays healthy.
rabbitmq-queues delete_member \
  -p integration-lab billing.orders.qq rabbit@b

rabbitmq-queues quorum_status \
  -p integration-lab billing.orders.qq
```

Expected end state: members A/C/D, group 3, quorum=2. Halt removals if any member drops offline or leadership turns unstable.

### 21.7. Lab F — Verifying "Cluster Size ≠ Members"

Post-Lab E:

```text
Cluster nodes: A, B, C, D, E (5 nodes)
Queue members: A, C, D      (3 members)

Lose B and E:
  Queue loses zero members.

Lose A and C:
  Queue retains only D (1/3) → NO QUORUM.
```

Goal: confirm node counts in `cluster_status` never suffice to predict queue availability.

### 21.8. Cleanup and Concluding the Lab

- Verify Q is healthy with exact target member counts.
- Gracefully stop demo publishers/consumers.
- Delete test queues only once data is unneeded and verified to be lab-only.
- Document discrepancies between observed and expected timings under network/resource load.
- Never copy "lab cleanup" commands directly into production scripts.

## 22. Failure Matrix and Interpreting Membership/Leader Outcomes

| Case | Symptom | What to inspect | Action |
| --- | --- | --- | --- |
| Cluster join D succeeds yet Q remains A/B/C | Q does not hold member D yet | `quorum_status` for Q | `add_member`/CMR per plan |
| `add_member D` fails | CLI non-zero/timeout | Current majority, D health, capacity | Halt, fix cause, read back |
| `add_member D` succeeds yet D lags | Replication unsettled | D role/catch-up, disk/network | Wait; never delete B yet |
| 3→4 with one old member offline | Group of 4 needs 3; risk of losing majority | 3 online? D healthy? | Halt if short |
| 4→5 succeeds, one node offline | Q may retain 4/5 | Reachable member count | Restore node, inspect durability |
| `delete_member B` while B leads | Election/confirm pause occurs | Leader shift, confirm `UNKNOWN` | Monitor, retry same `eventId` |
| `delete_member` targeting wrong vhost | Wrong queue modified | Queue+vhost snapshot | Halt, audit, restore per state |
| `shrink B` touches many queues | Multiple groups degraded | Inventory of B's queues | Halt batch, verify each queue |
| Grown 95/100 queues, shrinking old target | 5 queues lack replacements | Per-queue status | Never run full shrink yet |
| `grow ... even` skips 3-member queue | Does not match selector | Pre-command member count | Use intended selector |
| `rebalance quorum` leaves B hosting Q | Expected semantics: only leader shifts | Before/after member lists | Use add/grow/delete/shrink to relocate members |
| `rebalance` changes no leaders | Already balanced or no better host | Current leaders/candidate members | Not inherently an error |
| `rebalance` causes confirm p99 spike | Brief pause on leader transfer | Elections + broker latency | Narrow scope, revert plan if severe |
| Node D runs out of disk during grow | Slow/failed catch-up | Disk alarms, I/O, logs | Halt additions, fix storage |
| Members A/B/C lost majority pre-change | Add/delete cannot commit | Reachable members | Restore quorum; never force metadata |
| CMR enabled yet Q remains 3 members | Target/trigger/candidates unmet | Enabled flag, target, candidates | Adjust config, read logs and status |
| CMR skips replacing offline B | Transient outage doesn't trigger | Config/event triggers | Restore B or handle explicitly |
| CMR `auto_remove` turned on broadly | Permanently lost members vanish | Auto-remove settings/policies | Review DR and failure edge cases |
| Policy `target=5` on 3-node cluster | Not enough distinct nodes | Cluster inventory | Never expect 5 replicas |
| AZ placement tags wrong | Replicas clustered in one zone | `quorum_status` AZ, node tags | Fix tags, manage layout carefully |
| `leader-locator=balanced` still skewed | Leader count ≠ byte traffic | Per-queue ingress bytes | Analyze traffic workloads |
| Client gateway D dies while Q keeps majority | Clients disconnect, queue alive | Q status + network path | Client reconnect / HA endpoint |
| Publish confirm timeout on leader shift | Publish outcome `UNKNOWN` | `eventId`/outbox, confirm logs | Retry same `eventId`, idempotent consumer |
| Consumer ACK lost during transfer | Message redelivers | DB `processed_events` | Dedupe, ACK new delivery |
| Disk/memory alarm mid-rebalance | Blocks publishers | Broker alarms/metrics | Halt changes, clear resources |
| Node hostname changed during VM replace | Stale member stays in metadata | Live node identity | Run replacement workflow; never copy volumes |
| Rebalanced leader into AZ far from producer | Higher RTT/cross-AZ traffic | Latency/network cost | Decide from metrics, scope/tune |
| Operator hastily runs `forget_cluster_node` | Risk of corrupting memberships/data | Queue Raft state/backups | Use DR/decommission runbooks |
| Returning node crash-loops | Endless election/catch-up | Pod probes/logs/disk | Fix readiness/liveness probes |
| 4-member Q loses two nodes | 2/4 < quorum 3 | Configured vs. healthy | Restore at least one member |
| Existing `classic` queue redeclared quorum | `PRECONDITION_FAILED` | `x-queue-type`/queue state | Migrate cleanly rather than redeclaring |
| Hundreds of queue leaders on one node | CPU/disk hotspot | Leaders/node, traffic/size | Scoped leader rebalance |

### 22.1. Classify Every Fault by Layer

**Queue layer:** missing majority in a specific member set, leader elections, log replication/catch-up.

**Cluster layer:** node join/leave, cluster metadata, DNS/Erlang distribution, disk/memory alarms.

**Application layer:** wrong routing key, publisher NACK/`UNKNOWN`, failed consumer ACK, DB transactions, idempotency.

Symptoms often look identical (timeouts, rising Ready, slow consumers), yet **remediations differ completely**. Never run membership commands to fix a missing binding.

## 23. Monitoring and Operational Runbooks

### 23.1. Monitor Across Four Layers

| Layer | Metric or check | Purpose |
| --- | --- | --- |
| Cluster | Online nodes, network partitions, disk/memory alarms | Detect infra failures |
| Per quorum queue | Configured/healthy members, leader, Raft state | Track majority |
| Publisher/consumer | Confirm ACK/NACK/`UNKNOWN`, `NO_ROUTE` returns, redelivery, Unacked | Track AMQP traffic impact |
| Business | Outbox oldest pending, inbox dedup, DB commits, DLQ age | Verify business integrity |

Never rely solely on **up node count** or **leaders per node** to judge data safety.

### 23.2. Operator/Application-Designed Metrics Suggestions

These names suggest custom dashboards/exporters rather than guaranteeing RabbitMQ built-in names.

| Suggested metric | Meaning | When to alert |
| --- | --- | --- |
| `quorum_configured_members` | N members of Q | Differs outside change plan |
| `quorum_healthy_members` | Currently healthy/reachable members | Below majority |
| `quorum_majority_required` | `floor(N/2)+1` | Reference threshold |
| `quorum_margin` | `healthy - required` | `=0`: degraded, one more fault loses quorum |
| `quorum_member_changes_total` | Completed add/delete ops | Unexpected change outside maintenance |
| `quorum_replica_catchup_lag` | Replica lag | Unusually slow D catch-up |
| `quorum_leader_transfers_total` | Leader change count | Flapping post-rebalance |
| `quorum_leaders_per_node` | Leader count/node | Concentration |
| `quorum_ingress_bytes_per_leader` | Traffic load per leader | Skew despite equal counts |
| `publisher_confirm_latency_p99` | Publish-to-confirm latency | Abnormal spike during change |
| `publisher_confirm_unknown_total` | Timeouts / disconnects | Duplicate/resend risk |
| `publisher_return_no_route_total` | Routing failures | Bindings need repair |
| `consumer_redelivery_total` | Broker redeliveries | Verify dedup |
| `queue_messages_ready` | Awaiting delivery | Worker backlog |
| `queue_messages_unacked` | Delivered yet unACKed | Stuck consumer |
| `business_duplicate_suppressed_total` | Duplicates no-oped | Confirm/recovery spike |
| `outbox_oldest_pending_seconds` | Age of unsent event | Publish pipeline breaching SLO |
| `dlq_oldest_age_seconds` | Age of errored message | Retention/replay |

### 23.3. Quorum Margin Example

```text
Queue Q, N=3:
  healthy=3, required=2 → margin=1
  healthy=2, required=2 → margin=0, DEGRADED
  healthy=1, required=2 → margin=-1, NO QUORUM

Queue Q, N=5:
  healthy=5, required=3 → margin=2
  healthy=3, required=3 → margin=0, DEGRADED
  healthy=2, required=3 → margin=-1, NO QUORUM
```

Count **eligible, healthy, communicating members**, not merely Kubernetes `Running` pods. A partitioned node may show online in Kubernetes while unable to join Raft majority.

### 23.4. Pre-Mutation Preflight Runbook

1. Check CLI/broker versions and target node.
2. Save list of impacted queues and vhosts.
3. Capture each queue's leader, members, and online status.
4. Compute majority before, during, and after change.
5. Verify AZs/failure domains and disk capacity.
6. Confirm no queue is already quorum-critical or flapping elections.
7. Check active alerts, resource alarms, and outbox backlog.
8. Agree on abort triggers and rollback criteria.
9. Run **one scoped command at a time**.
10. Read back and wait for replication/catch-up before moving on.
11. Watch app publisher confirms and business completion.
12. Update the change ticket/report.

### 23.5. When `add_member` Hangs or Errors

```bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p integration-lab billing.orders.qq
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Check:

- Did majority hold prior to the command?
- Has D joined the cluster?
- Are D's disk and networking stable?
- Did D already host a member of Q?
- Is CMR or another controller touching it simultaneously?
- Did a leader election hit mid-command?
- Are resource alarms active on source or target nodes?

**Never proceed to `delete_member`** until `add` confirms succeeded and the new member is healthy.

### 23.6. When Leader Rebalance Finishes Yet the App Times Out

Distinguish:

- **Publisher confirm `UNKNOWN`:** broker may have committed. Outbox resends same `eventId`.
- **`NO_ROUTE`:** missing binding/topology, unrelated to leader placement.
- **DB outage:** consumers fail to commit and delay ACKs.
- **Disk/memory alarms:** queue holds quorum yet publishers get blocked.
- **Connection reset:** client targeted a node entering maintenance and must reconnect.

Never disable confirms or raise retries unboundedly. Keep bounded in-flight counts and backoff while checking broker logs and health.

### 23.7. When Shrinking a Node Causes Queue Majority Loss

1. **Halt all further mutations** and rolling restarts immediately.
2. Inspect every affected queue to see which members still hold logs and recovery state.
3. Restore the node/member/network wherever possible.
4. Inspect committed member sets; never assume shrink finished uniformly across all queues.
5. Resume membership corrections only after live majority is healthy.
6. If unrecoverable, run controlled DR reconciling publisher confirms/outbox and consumer DBs.
7. Write a postmortem addressing missing preflight checks or overly wide batch scope, updating checklists.

### 23.8. Proving Post-Change Success via Observable State

A change finishes only when:

- Configured members equal target.
- Member/node placements match target (if required).
- Leader is healthy and not flapping.
- Quorum margin meets approved tolerance.
- Queue Ready/Unacked settle into acceptable bounds.
- Publisher confirm p99 and `UNKNOWN` stop degrading.
- Consumer ACKs and business DB commits advance normally.
- Zero duplicate business effects escape contracts.
- Retry/DLQ and pending outbox stay nominal.
- The maintenance ticket documents before/after snapshots, errors, and open items.

## 24. Critical Anti-Patterns

| Anti-pattern | Consequence | Right approach |
| --- | --- | --- |
| "5-node cluster ⇒ every queue has 5 members." | Misjudges fault tolerance | Check `quorum_status` per queue |
| "Joining D auto-grows every queue." | Queues stay on A/B/C | Explicit add/grow or properly configured CMR |
| "Rebalancing leaders moves replicas to another AZ." | Membership stays fixed | Member placement + add/grow/shrink |
| "Add D succeeded ⇒ D is already caught up." | May still lag and be unready | Verify state and replication |
| "3→4 already survives two member faults." | 4 needs 3, still tolerates 1 | Reach 5 healthy members to tolerate 2 |
| "Delete B first, add D later for speed." | Temporary 2-member group tolerates zero faults | Add D, verify, then delete B |
| "Two online nodes in a 4-member group suffice." | 2/4 lacks majority | Needs 3/4 |
| "On quorum loss, add D to rescue it." | Membership changes cannot commit | Restore majority or run DR |
| "Run `shrink B` globally without inventory." | Can degrade multiple queues unexpectedly | Audit every affected queue first |
| "`grow ... even` picks half the queues." | Wrong selector meaning | `even` = queues with even member count |
| "Equal leader counts ⇒ equal CPU load." | Queue workloads differ widely | Track traffic/disk/CPU |
| "`balanced` policy auto-moves existing leaders." | Existing leaders stay skewed | Scoped `rebalance quorum` |
| "Rebalance while quorum is degraded." | Risks further pauses/unavailability | Recover quorum first |
| "CMR replaces a member on quick reboot." | Transient failures don't trigger | Restore node or manage explicitly |
| "Enable CMR `auto_remove` everywhere." | Risks unexpected removals during maintenance/DR | Review failure conditions before opt-in |
| "AZ tags mean existing queues already moved." | Old placements persist | Verify live members |
| "Leader locator = member placement tag." | Picking leader ≠ placing data replicas | Distinguish the two settings |
| "Quorum gives exactly-once invoicing." | Consumer redeliveries can still duplicate | Transactional inbox/idempotency |
| "Publisher confirm ACK = consumer finished." | Leaves business SLO unmeasured | Measure downstream commits |
| "Confirm timeout = broker definitely missed it." | Resends duplicates without dedupe | Mark `UNKNOWN`, keep stable `eventId` |
| "ACK before DB commit for speed." | Crashes drop business effects | Commit then ACK |
| "Live client socket means queue is healthy." | Gateway can sit on minority partition | Check per-queue majority |
| "Placing leader on lowest-CPU node is optimal." | Disk/network/AZ costs may suffer | End-to-end load/latency analysis |
| "Delete persistent volumes to fix Raft membership." | Destroys committed data | Managed membership/DR |
| "Single script chaining add/delete/shrink blindly." | Later steps act on false assumptions | Readback gates and abort conditions |
| "Pack all replicas into one rack." | Single rack failure wipes majority | Spread across failure domains |
| "Always maximize replica count." | Higher replication cost and tail latency | Capacity-plan 3 or 5 as needed |
| "Edit `x-quorum-initial-group-size` to resize queue." | Does not change existing membership | Use CLI or CMR |
| "Treat `forget_cluster_node` like controlled shrink." | Wide blast radius, risky recovery | Grow replacement → verify → shrink |
| "Skip change tickets for small edits." | Hard to trace partial failures | Audit state and metrics |

## 25. Worked Scenario Exercises

**Q1.** A RabbitMQ cluster has five nodes A/B/C/D/E. Queue Q holds members A/B/C only. If D and E fail, does Q lose quorum?

**Answer:** Not simply from D/E failing: neither hosts a member of Q. Provided A/B/C stay healthy, Q retains 3/3 members.

**Q2.** Still in the five-node cluster, A and B die while C/D/E stay online. Does Q keep quorum?

**Answer:** No. Q drops to 1/3 against a 2/3 requirement. Having 3/5 cluster nodes up does not save Q.

**Q3.** How many votes does a 3-member group need? How many does a 5-member group need?

**Answer:** **2/3** and **3/5**, respectively, via `floor(N/2)+1`.

**Q4.** Queue Q has 3 members A/B/C. Does adding D to make 4 raise fault tolerance from one to two?

**Answer:** No. A 4-member group requires a majority of 3, still tolerating at most one unavailable member.

**Q5.** When does a 3 → 5 transition achieve tolerance for two member losses?

**Answer:** Only once configured membership reaches 5 with all members healthy/replicated; majority is 3/5. Never conclude this right after dispatching the second add without verifying.

**Q6.** Why add member D before removing member B during host replacement?

**Answer:** To avoid dropping Q (A/B/C) into a 2-member group (A/C) with zero fault tolerance. Best practice is add D → verify D → delete B.

**Q7.** After adding D, what is the quorum of A/B/C/D?

**Answer:** **3/4**. Three members must participate in consensus.

**Q8.** D was added yet lags in catch-up—should the operator shut down B immediately?

**Answer:** No. Verify D is healthy and remaining members guarantee majority; otherwise halt.

**Q9.** Which command adds a replica of one queue onto node D?

**Answer:** `rabbitmq-queues add_member -p <vhost> <queue> rabbit@d`, after checking existing queue majority and verifying D is a healthy cluster node.

**Q10.** Which command removes a replica of one queue from node B?

**Answer:** `rabbitmq-queues delete_member -p <vhost> <queue> rabbit@b`. It does not eject node B from the cluster.

**Q11.** How does `rabbitmq-queues grow rabbit@d all` differ from `add_member`?

**Answer:** `grow` targets a filtered set of quorum queues, whereas `add_member` targets one specific queue; both alter membership.

**Q12.** In `grow rabbit@d even`, what does "even" mean?

**Answer:** Selects quorum queues currently holding an **even number of replicas**, not half the queues at random.

**Q13.** Q1 has 3 members, Q2 has 4, Q3 has 2. Which ones does `grow ... even` select if eligible?

**Answer:** Q2 and Q3; Q1 is skipped because its member count is odd.

**Q14.** Why does `shrink rabbit@b` carry a wide blast radius?

**Answer:** It removes members across **every quorum queue** hosted on B rather than one queue. Inventory upfront and verify per queue.

**Q15.** `shrink B` succeeded on 97/100 queues with three failing. Should B be removed from the cluster now?

**Answer:** No. Those three queues may still rely on B; inspect and resolve failures prior to decommissioning.

**Q16.** Q is down to one of three members and the operator wants to add D. Can `add_member` save Q?

**Answer:** Not via ordinary membership mutation: the group lacks majority to commit changes. Recover majority or run DR first.

**Q17.** Does `rabbitmq-queues rebalance quorum` move replicas from A to D?

**Answer:** No. It redistributes **leader roles** across current members without modifying the replica node list.

**Q18.** Before rebalance, Q had A/B/C with leader A. After rebalance, C becomes leader. Is B still a member of Q?

**Answer:** Yes. Q's membership stays A/B/C.

**Q19.** Which command scopes rebalance solely to queues starting with `billing.`?

**Answer:** `rabbitmq-queues rebalance quorum --queue-pattern "^billing[.]"`, paired with `--vhost-pattern` to narrow scope further.

**Q20.** Why is running rebalance across thousands of queues during peak traffic risky?

**Answer:** Leader transfers cause brief pauses, confirm p99 spikes, shifted load, elevated `UNKNOWN` counts, and consumer recovery; scope narrowly and monitor.

**Q21.** Does switching policy `queue-leader-locator=balanced` immediately move existing leaders across queues?

**Answer:** No. The locator governs **initial leader** selection at queue creation; existing leaders require separate rebalancing.

**Q22.** If A and B host equal leader counts yet A sees 10× more ingress, are resources balanced?

**Answer:** No. Measure ingress bytes, CPU, disk I/O, confirm p99, network, and queue depth rather than leader counts alone.

**Q23.** How do `x-quorum-initial-group-size` and `x-quorum-target-group-size` differ in purpose?

**Answer:** Initial size applies at declaration time; target size guides CMR when enabled and will not resize existing queues unless CMR prerequisites hold.

**Q24.** Is CMR enabled by default per 4.4 docs?

**Answer:** `quorum_queue.continuous_membership_reconciliation.enabled=false` by default; opt in intentionally with an appropriate target.

**Q25.** Does CMR trigger simply because a follower restarts during a rolling upgrade?

**Answer:** Not under default triggers; transient member restarts/outages are not treated as permanent removals because the node is expected back.

**Q26.** Can CMR immediately transform queue A/B/C (missing 2 members) into a healthy A/D/E group?

**Answer:** No, because membership changes require live majority; never treat CMR as bypassing Raft quorum.

**Q27.** In which RabbitMQ version was AZ-aware member placement introduced per current docs?

**Answer:** RabbitMQ **4.4**, using node tags and placement tags to spread quorum members across failure domains.

**Q28.** Does enabling `quorum_queue.member_placement_tag=az` automatically relocate existing queue members into new AZs?

**Answer:** Never assume so. Audit actual per-queue membership and migrate manually via add/remove where needed.

**Q29.** Does a 3-member queue across three separate nodes sharing one AZ survive losing that AZ?

**Answer:** No. A single AZ outage eliminates all three members; spread placement across AZs.

**Q30.** Q sits at 2/3 and node B is quorum-critical. Should B be restarted for maintenance?

**Answer:** Not without restoring redundancy first or approving an outage; losing B drops Q to 1/3.

**Q31.** After leader rebalance, publish confirm times out for E-500 even though the broker recorded it. Should the app republish under a new `eventId`?

**Answer:** No. Outcome is `UNKNOWN`; retry the same stable `eventId`/outbox entry against an idempotent consumer.

**Q32.** Does a publisher confirm ACK prove the consumer committed to the Billing DB?

**Answer:** No. Confirms certify broker acceptance/routing per contract, while consumers commit DB and ACK deliveries separately.

**Q33.** If a consumer commits DB yet its ACK is lost during leader transfer, what is needed?

**Answer:** Messages can redeliver. Consumers need a unique dedup key on `eventId`, no-op duplicates, and ACK the new delivery.

**Q34.** Why doesn't `prefetch=8` imply the queue needs 8 members?

**Answer:** Prefetch caps unACKed deliveries per consumer; quorum group size is the number of Raft replicas holding the queue.

**Q35.** If leader rebalancing drops A's CPU yet sends cross-AZ egress soaring, was the optimization definitely a win?

**Answer:** Not necessarily. Measure end-to-end latency, network egress cost, disk writes, and business SLAs; equal leader counts never guarantee balanced total cost.

**Q36.** If a delete command times out, can you immediately resend the exact same command?

**Answer:** **Re-read `quorum_status` first** to verify whether membership already changed instead of stacking mutations on stale snapshots.

**Q37.** Node D joined the cluster yet hosts zero queue replicas; is that a RabbitMQ bug?

**Answer:** Not by default. Quorum queue membership is explicitly managed and does not auto-expand on cluster join absent add/grow/CMR.

**Q38.** Why not use `forget_cluster_node` as a total substitute for grow → shrink?

**Answer:** It mutates cluster-level node membership and impacts many groups/data without guaranteeing replacement replicas caught up cleanly via preflight gates.

**Q39.** A 4-member queue has three nodes up yet the newest member lags. Can you call it "healthy 3/4" just because processes run?

**Answer:** No. Verify consensus readiness, log catch-up, and leadership—never just process status.

**Q40.** What proves a membership/rebalance change completed safely?

**Answer:** Target member set and valid leader achieved, healthy majority, zero alarms/leader flapping, publisher confirms and consumer ACKs recovered, accurate business effects, and logged ticket evidence.

## 26. Production Checklist and Acceptance Criteria

### 26.1. Before Changing Membership

- [ ] Identified exact queue/vhost, `type=quorum`, and broker version?
- [ ] Read live `quorum_status` and actual members/leader?
- [ ] Understood cluster nodes ≠ queue members?
- [ ] Computed majority before, after, and at **every intermediate step**?
- [ ] Verified Q retains majority before mutating membership?
- [ ] Checked replica lag, disk/network headroom, and flow control?
- [ ] Target node joined cluster with sufficient storage/CPU/permissions?
- [ ] Members span proper AZs/racks/failure domains even during intermediate states?
- [ ] Checked whether any queue is degraded or quorum-critical already?
- [ ] Checked whether CMR or another automation controller touches the same queue?
- [ ] Scoped commands strictly, especially `grow`/`shrink`?
- [ ] Verified backups/DR/outbox/idempotency cover failure windows?
- [ ] Change ticket specifies `expectedBefore`/`expectedAfter` and approver?
- [ ] Abort triggers and live-state rollback steps agreed upon?

### 26.2. During Execution

- [ ] Execute strictly one membership mutation per preflight?
- [ ] After `add_member`, re-read status and verified new member is healthy/caught up?
- [ ] Never `delete_member` old member before replacement meets criteria?
- [ ] Never mutate a group lacking majority?
- [ ] Never run cluster-wide `shrink` or `rebalance` unscoped?
- [ ] Checked exit codes, warnings, and post-command state after each call?
- [ ] Recorded `UNKNOWN` on confirm timeouts rather than marking `SENT` prematurely?
- [ ] Bounded publisher in-flight/retries/backoff to prevent retry storms?
- [ ] Tracked leader spread, CPU, disk, network, and confirm p99?
- [ ] Monitored consumer redelivery/ACKs and duplicate suppression?
- [ ] On quorum loss, halted mutations immediately and ran recovery runbooks?
- [ ] Never wiped volumes, reset Raft, or altered node identities rashly?

### 26.3. After Changes

- [ ] Member sets match plans across every impacted queue?
- [ ] If targeting 5 members, achieved 5 healthy replicas, not just 5 cluster nodes?
- [ ] If replacing B→D, B removed and D healthy in Q's membership?
- [ ] Quorum margin matches fault-tolerance goals?
- [ ] Current leader healthy and stable (not flapping)?
- [ ] `rebalance quorum` never conflated with moving replicas?
- [ ] Out-of-scope queues remain healthy?
- [ ] Publisher confirm p95/p99 returned to baseline/SLO?
- [ ] Consumer ACKs, DB commits, and DLQ/outbox backlogs look normal?
- [ ] CMR does not unexpectedly revert/alter planned membership?
- [ ] AZ placement and leader distribution align with topology?
- [ ] Change ticket includes before/after snapshots, errors, and recovery notes?
- [ ] Node decommission / volume retirement handled separately afterward?

## 27. Summary: Three Change Types, Three Distinct Goals

**Adding/removing members** manages a quorum queue's replicated data footprint. **Rebalancing leaders** distributes coordination workload among existing members. **Joining/leaving a RabbitMQ cluster** manages infrastructure nodes without automatically reshaping every queue group.

Core principles:

1. **Always calculate majority over queue members.** Size 3 needs 2, size 4 needs 3, size 5 needs 3. Intermediate states might not raise fault tolerance.
2. **Replacing a node: add replacement → verify → remove old.** Avoid shrinking 3 down to 2 deliberately whenever possible.
3. **`add_member`/`delete_member` act per queue; `grow`/`shrink` span multiple queues.** Understand `grow ... even` accurately.
4. **`rebalance quorum` alters leader distribution only, never replica lists.** Leader locators only pick initial placement.
5. **Membership changes require majority.** When quorum is lost, restore members/network or execute DR rather than trying to "add a node to rescue" a consensus-less group.
6. **CMR is conditional and off by default.** Transient outages do not trigger it; CMR does not replace all manual operations.
7. **4.4 AZ-aware placement needs live membership audits.** Node tags never replace proper data migrations.
8. **Leader transfers can trigger `UNKNOWN` confirms and redeliveries.** Keep stable `eventId`s via outbox and ACK idempotently after DB commit.
9. **Measure workload, not leader counts alone.** Good leader spread pairs p99 confirm latency, disk/network, and business SLAs.
10. **Preflight and readback are mandatory.** Never take a CLI exit code alone as proof every queue stabilized.

### Action Selection Flow

```mermaid
flowchart TD
    GOAL{"Goal of change?"}
    GOAL -->|"Add replica to one queue"| ADD["add_member<br/>verify catch-up"]
    GOAL -->|"Remove replica from one queue"| DEL["delete_member<br/>verify majority"]
    GOAL -->|"Expand multiple queues"| GROW["grow all/even<br/>scope + verify"]
    GOAL -->|"Decommission node"| SHRINK["grow replacement first<br/>shrink old after"]
    GOAL -->|"Spread leaders"| REB["rebalance quorum<br/>members unchanged"]
    GOAL -->|"Auto-grow members"| CMR["CMR: enabled+target<br/>needs majority"]
    ADD --> SAFE["Quorum status + confirms<br/>consumer business SLO"]
    DEL --> SAFE
    GROW --> SAFE
    SHRINK --> SAFE
    REB --> SAFE
    CMR --> SAFE
```

**Synthesis question:** After migrating a queue from A/B/C to A/C/D, can you prove it retains **the right members, quorum margin, placement, and valid leader**, while neither dropping `OrderPaid` nor issuing duplicate invoices when publisher confirms or consumer ACKs get lost? Until you can, the membership change plan is not production-ready.

### Official References

- [RabbitMQ 4.4 — Quorum Queues: Group Size, Membership, Leader Location, Rebalancing, CMR](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — rabbitmq-queues Manual: add_member, delete_member, grow, shrink, rebalance](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8)
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Network Partitions](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Cluster Upgrade and Maintenance](https://www.rabbitmq.com/docs/upgrade)
- [RabbitMQ — Quorum Queue Data Safety and Reliability](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Publisher Routing and Mandatory Returns](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Queue Leader Location](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — RabbitMQ 4.4 Release Highlights: AZ-aware Placement](https://www.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Production Checklist](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — RabbitTemplate Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Resilience and Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
