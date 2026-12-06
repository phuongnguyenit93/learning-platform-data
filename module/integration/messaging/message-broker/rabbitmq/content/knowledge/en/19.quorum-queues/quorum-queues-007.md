# Leader Election, Leader Transfer, and the Impact of Stopping a Node

Suppose the Order Service publishes `OrderCreated` events to RabbitMQ. Queue `orders.events.qq` is declared as a **quorum queue** with three members (replicas) residing on three nodes A, B, and C. Node A is currently the **leader**; B and C are **followers**. An operator stops node A for OS patching. What happens to already publisher-confirmed messages, messages consumers are currently processing, and new publishes?

The answer is not simply "RabbitMQ has three nodes so no messages are lost." A quorum queue uses **Raft** to replicate state and elect a leader. When A stops, B and C must still form a **majority of members** to elect a new leader and keep operating. During leadership transition, publishers may experience latency, timeouts, or **`UNKNOWN`** publish outcomes; consumer connections may close and unACKed deliveries may be redelivered. If only one out of three members remains, the queue can no longer safely accept state changes.

This lesson belongs to the **Quorum queue** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, supporting building asynchronous messaging systems with RabbitMQ, exchanges, queues, bindings, routing, Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations. The focus is **leader election, leader transfer, node failure, and safe application recovery**, without mistaking RabbitMQ clustering for "zero-disruption / zero-duplicate" guarantees.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **RabbitMQ cluster node**, **quorum queue member**, **leader**, **follower**, **Raft term**, **quorum**, and **committed log entry**.
2. Compute the minimum active members needed for 1/3/5/7-member groups and explain why **majority is based on queue membership**, not total cluster nodes.
3. Describe **initial leader election upon queue creation**, **re-election when the leader is lost**, and follower **log catch-up** upon return.
4. Distinguish stopping a node hosting a **follower** from stopping a node hosting the **leader**, as well as a **network partition** splitting groups with/without majority.
5. Predict impacts on **producer confirms, mandatory returns, consumer delivery, manual ACK, redelivery, ordering, and business idempotency**.
6. Distinguish **leader placement/rebalance**, **membership add/remove**, **maintenance drain**, and **permanent node replacement**.
7. Use CLI/Management to inspect leader, members, online quorum, backlog, resource alarms, and safety checks before stopping a node.
8. Write RabbitMQ Java Client and Spring AMQP examples covering multi-node connections, queue declarations, confirms, and idempotent consumers.
9. Run labs simulating follower failure, leader failure, minority partition, and rolling maintenance **only on a test cluster**.

## 2. A Quorum Queue Is Not "The Entire Cluster"

To achieve HA, a quorum queue maintains its own **Raft member group**. A 5-node RabbitMQ cluster does not mean **every quorum queue has 5 replicas**. Under common configuration, a new quorum queue has **3 members**, distributed across different nodes.

```mermaid
flowchart TB
    subgraph CLUSTER["5-node RabbitMQ cluster"]
        A["Node A"]
        B["Node B"]
        C["Node C"]
        D["Node D"]
        E["Node E"]
    end
    subgraph Q["Quorum queue: orders.events.qq / 3 members"]
        L["Leader (A)"]
        F1["Follower (B)"]
        F2["Follower (C)"]
    end
    A --- L
    B --- F1
    C --- F2
    D -.->|"Not a member of this queue"| Q
    E -.->|"Not a member of this queue"| Q
    L <-->|"Raft log replication"| F1
    L <-->|"Raft log replication"| F2
```

In the diagram, D and E are **RabbitMQ cluster members**, yet **hold no copy of `orders.events.qq`**. If both A and B go down, **you cannot assume D/E automatically take over the queue**. Making D/E members of the queue requires valid **membership management** while the queue still has quorum. Some RabbitMQ releases support *Continuous Membership Reconciliation* (CMR) when configured; do not confuse it with automatically replicating every queue onto every new node.

### Three Concepts That Must Be Distinguished

| Concept | Scope | Question to answer |
| --- | --- | --- |
| **RabbitMQ cluster membership** | RabbitMQ nodes participating in the cluster | Which nodes are online and see each other? |
| **Quorum queue membership** | List of Raft members for *one queue* | On which nodes does queue Q store replicas? |
| **Quorum queue leader** | One member elected as leader of *one queue* | Which node coordinates state changes for Q? |

A RabbitMQ node can simultaneously be the leader of queue A, a follower of queue B, and **not a member** of queue C. There is no single "global queue leader" coordinating all quorum queues in the cluster.

### How Do Queue Operations Reach the Leader?

A producer may open a TCP connection to Node C while the leader sits on A. RabbitMQ **routes operations internally to the queue leader** across the cluster so the client need not pick the leader address directly to publish/consume. A consumer can likewise connect to a node not holding the leader. However:

- The node the client connects to **is still a failure point for that TCP connection**.
- If node C stops, producers/consumers connected to C must **reconnect/recover**, even though the queue leader on A did not change.
- If leader A stops while a client remains connected to B, operations may pause during leader election and then resume through the new leader.
- Therefore, **transparent cluster routing does not make a client connection immune to node failures**.

## 3. What Do the Raft Leader and Followers Do?

Raft is the consensus algorithm used inside quorum queues to synchronize state. Key concepts:

- **Leader:** the member receiving and coordinating queue state changes, writing log entries, and replicating them to followers.
- **Follower:** maintains a copy of log/state; responds to log entries and election messages.
- **Raft term:** a logical election/leadership epoch; a new election increments the term. Term is not a business message sequence number.
- **Committed entry:** a change that satisfied Raft consensus conditions; data is safely replicated per majority requirements.
- **Majority/quorum:** minimum number of members participating together to continue processing safely.
- **Membership configuration:** which members have voting rights in elections/replication for the queue.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant L as Node A / leader
    participant B as Node B / follower
    participant C as Node C / follower
    P->>L: basic.publish(Event E)
    L->>L: Append Raft log entry
    L->>B: Replicate entry E
    L->>C: Replicate entry E
    B-->>L: Follower acknowledgement
    Note over L,B: Leader + B = 2/3 majority
    L->>L: Commit entry per Raft semantics
    L-->>P: Publisher confirm ACK
    C-->>L: Catch up / acknowledgement later
```

This diagram simplifies storage/consensus details, yet shows it **does not require every follower to respond before the queue can commit**. With a 3-member group, **leader + one follower** suffice for majority. If C is slow/down, the queue can continue as long as A and B are healthy.

**Publisher confirm ACK** proves the broker confirmed the publish under queue semantics; it does **not** prove subscribers ran business logic, nor that the message will persist forever (TTL, ACK, delete/purge, limits, and failures exceeding fault tolerance can still alter lifecycle).

### Why Is Majority Needed?

Majority prevents two disconnected groups from **both committing conflicting histories**. Any two subsets each holding **more than half of the same membership configuration** cannot be completely disjoint: they must share at least one member in common. This underpins safety during leadership handoff.

## 4. Quorum Formula and Tolerated Node Faults

With `N` members in **one quorum queue**:

\[
\operatorname{majority}(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

Number of members that can become unavailable while the queue retains majority:

\[
\operatorname{toleratedUnavailable}(N)
=N-\operatorname{majority}(N)
=\left\lfloor\frac{N-1}{2}\right\rfloor
\]

| Queue members | Majority needed online | Max tolerated unavailable | Notes |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | No HA |
| 2 | 2 | 0 | Two members **cannot survive one node down** |
| 3 | 2 | 1 | Common HA configuration |
| 4 | 3 | 1 | Does not increase fault tolerance over group of 3 |
| 5 | 3 | 2 | Tolerates two unavailable members, higher cost |
| 7 | 4 | 3 | Higher storage/network/consensus cost; requires capacity planning |

In practice, quorum queues are designed primarily with odd group sizes like **3 or 5** to avoid the overhead of even-sized groups that add no fault-tolerance margin. In a 5-node RabbitMQ cluster, if queue Q only has 3 members, **Q still tolerates at most one member down** absent membership changes.

### Important Example: Three Nodes Yet Only One Left

```text
Queue Q members: A, B, C (majority=2)

T0: A=LEADER, B=FOLLOWER, C=FOLLOWER
T1: A down       -> B+C form majority, elect new leader
T2: B also down  -> only C online, NO quorum
T3: A returns    -> A+C form majority, queue can recover
```

At T2, C may still run the RabbitMQ service and other queues on node C may stay functional. **Yet queue Q cannot continue operating safely** because it lacks majority. **Never run force-reset/force-boot/delete/redeclare to "bring the queue back" without a recovery plan and data-loss assessment.**

## 5. Initial Leader Election vs. Re-Election on Failure

### 5.1. Initial Leader Placement

When a new quorum queue is declared, RabbitMQ selects a member set across usable nodes and picks the **initial leader** via the leader locator. Common settings:

- `queue-leader-locator=client-local`: prefers the node to which the queue-declaring client is connected (the default per current docs, provided that node is a member).
- `queue-leader-locator=balanced`: balances leader placement across cluster/queue load based on the release's strategy.

This can be set via **policy** `queue-leader-locator` or config `queue_leader_locator`; queue argument `x-queue-leader-locator` is also supported, though policies are more flexible. This is a **rule for initial leader selection**, **not a command forcing the leader onto that node for the queue's entire lifetime**.

### 5.2. Re-Election When Leader Is Lost

When the current leader becomes unreachable/inactive:

1. Followers detect leader unavailability via Raft failure detection.
2. An eligible member attempts to become leader for a new term.
3. Members exchange votes, verifying log and term state so ineligible members are not elected.
4. Only a candidate winning a **majority** can become leader.
5. The new leader resumes coordinating queue operations from the Raft-accepted log/state.
6. Followers returning after failure **catch up on missing log entries** rather than necessarily copying the whole queue every time.

**Never hardcode "B will always be the new leader."** Who wins depends on Raft election, log state, timing, and whether members can reach one another.

```mermaid
sequenceDiagram
    participant P as Publisher connected B
    participant A as A / old leader
    participant B as B / follower
    participant C as C / follower
    Note over A,C: Queue has 3 members; majority=2
    A--xB: Node A down / unresponsive
    B->>C: Request vote for new term
    C-->>B: Grant vote (eligible log/term)
    Note over B,C: B gets 2/3 votes and becomes leader
    P->>B: Retry publish attempt (same eventId)
    B->>C: Replicate new entry
    C-->>B: Acknowledge
    B-->>P: Confirm ACK
    Note over P,C: Old in-flight publish outcome may be UNKNOWN
```

### Do Not Promise Instant Leader Election

Distributed systems have failure detectors, network latency, schedulers, disk I/O, and election timeouts. Failures can create **a brief or extended unavailability window** before the new leader accepts operations. Documentation does not guarantee a hard SLA like "always elects within 1 second" for every infrastructure. Measure in a lab matching your storage/network/queue load and enforce client timeout/retry budgets.

### Raft Election Is Not Application Process Failover

RabbitMQ electing a new leader for queue Q **does not automatically migrate the TCP connection** of a Java/Spring publisher connected to the stopped node. The client library/container needs **automatic connection recovery, address lists, heartbeats, and reconnect/backoff**; the application also must handle unknown publisher confirm outcomes and consumer redeliveries.

## 6. Four Scenarios When a Node Stops

Suppose a queue has members `A, B, C` with A as leader.

| Scenario | Reachable queue members | Majority? | Leader election? | Impact |
| --- | --- | --- | --- | --- |
| **C (follower) stops** | A+B = 2/3 | Yes | Usually **unneeded**, A stays leader | Queue can continue; temporary loss of redundancy |
| **A (leader) stops** | B+C = 2/3 | Yes | **Yes**, B or C becomes leader | Pause during election; client recovery/`UNKNOWN` |
| **A and B stop together** | C = 1/3 | No | **Cannot elect a valid leader** | Queue unavailable for state changes |
| **B (follower) stops, then A stops** | C = 1/3 | No | Insufficient votes | Second maintenance step exceeded failure budget |

Critically: **losing a follower differs from losing a leader**, yet even while the queue keeps leader A after B stops, **the failure budget is exhausted**. Restore B or add a valid member before performing further maintenance.

### When a Follower Stops

```text
T0: A leader, B/C followers, quorum=2/3.
T1: C down.
T2: A sends entries to B; A+B=majority.
T3: Publishers can still receive confirms; throughput/latency
    depends on A/B resources and replication state.
T4: C comes back; C catches up its log with the leader per Raft.
```

There may be no visible queue failover **because the leader never left**. However, if a publisher/consumer **held an open connection to node C**, that client still loses its connection and must reconnect to a live node. These are two distinct impacts: **queue leadership** and **client connection endpoints**.

### When the Leader Stops

```text
T0: A leader, B/C followers.
T1: A down; in-flight operations may time out.
T2: B/C detect leader unavailability; election occurs.
T3: Suppose B wins; B+C form quorum.
T4: Producers retry per policy; consumers reconnect/recover.
T5: A returns: A does not automatically reclaim leadership;
    A rejoins as a follower and catches up.
```

**Do not assume the returning old leader immediately "fails back."** The current Raft term/leader determines roles; shuffling leadership just to put it back on A can trigger an unnecessary extra disruption.

## 7. Network Partitions: Cluster Running Yet a Queue Still Unusable

Suppose A cannot reach B/C due to a network partition:

```mermaid
flowchart TB
    subgraph MIN["Minority partition: 1/3 member"]
        A["A / disconnected old leader"]
    end
    subgraph MAJ["Majority partition: 2/3 members"]
        B["B"]
        C["C"]
        B <-->|"Raft votes & replication"| C
    end
    A -.->|"Partition: unreachable"| B
    A -.->|"Partition: unreachable"| C
    MAJ --> NEW["B or C elected leader"]
    MIN --> NO["Cannot safely commit state changes"]
```

For queue Q=`A,B,C`:

- The **B+C** side holds majority and can elect a leader.
- The **A** side lacks majority. A may remain alive with intact disks serving other functions, yet **cannot safely continue committing queue Q merely because it used to be leader**.
- Publishers connected to A might hold an open TCP connection while queue confirms/operations stall or fail once the broker detects the partition. **Do not treat TCP connected as proof the quorum queue is healthy**.
- Once the partition heals, members reconcile logs via Raft; **uncommitted** log entries on the minority side are not broker-safe confirmed messages.

### Why Are There No Split-Brain Commits?

Raft requires a majority of the same membership to commit. Both A (1/3) and B+C (2/3) **cannot simultaneously be majorities**. Hence the two sides cannot independently confirm conflicting message histories as committed under two valid leaders.

**Safety is prioritized over availability on the minority side.** This is intended design behavior, not a RabbitMQ bug to "fix" by forcing the minority node to accept publishes.

### 5 Members, 3+2 Partition

If a queue has members A–E, majority=3:

- The group of 3 can elect a leader and continue if connectivity and resources suffice.
- The group of 2 lacks majority to commit.
- Taking down one more member in the group of 3 without restoring connectivity eliminates majority.

Do not assume having 5 RabbitMQ **cluster** nodes means every queue survives a 3+2 partition; confirm that the queue **actually has 5 quorum members**, not the default 3.

## 8. Publisher Sends a Message Right During Leader Transition

A message E can fall into different states when A stops:

| Producer observation | Meaning | Action |
| --- | --- | --- |
| **Confirm ACK arrived at producer** | Broker confirmed the publish under quorum queue semantics | Record proof; do not assume subscribers processed it |
| **Confirm NACK** | Broker declined responsibility for the publish attempt | Retry with backoff/investigate error; keep event ID |
| **`basic.return` via `mandatory=true`** | Original publish routed to zero queues | Fix topology; never mark success just because confirm ACK arrived |
| **Confirm wait timeout** | Broker may have committed yet ACK was lost | **`UNKNOWN`**, never mark "definitely not sent" |
| **Connection/channel closed** | Outstanding publishes may have ambiguous outcomes | Reconnect and replay from outbox with the same event ID |
| **Publisher blocked** | Broker under resource alarm/backpressure | Reduce rate, handle blocked connection, retry appropriately |

### The UNKNOWN Window

```mermaid
sequenceDiagram
    participant P as Producer + Outbox
    participant A as A / Old leader
    participant C as C / Follower
    participant B as B / New leader
    participant S as Subscriber
    P->>A: publish(eventId=evt-1001)
    A->>C: Replicate & commit possible
    A--xP: Confirm ACK lost / TCP down
    Note over P: Outcome UNKNOWN
    B->>B: Elected with quorum
    P->>B: Retry SAME eventId (new attemptId)
    B->>C: Replicate retry attempt
    B-->>P: Confirm ACK
    B->>S: evt-1001 (possible duplicate)
    S->>S: Idempotent commit/dedup
```

If the first attempt actually committed, retrying can place another **message carrying the same business event** into the queue. Quorum queues do not automatically deduplicate business duplicates generated by two distinct publish attempts.

**Never mint a new event ID just to retry a publish**. Keep a stable `eventId`/`idempotencyKey`, varying `attemptId` if needed for auditing. Consumers must deduplicate by `(subscriber,eventId)` or a business operation key and only ACK after the business transaction.

### Confirm ACK Also Has Scope Limits

A quorum queue publisher confirm ACK means RabbitMQ **received and durably replicated per consensus** under queue semantics. It does not mean:

- Consumer email/HTTP/DB processing has finished.
- The message cannot later expire via TTL, hit quorum delivery limit, or be dropped/deleted/purged by policy.
- The entire cluster can lose **any arbitrary number of nodes** without losing data.
- Every fanout subscriber queue processed the event.
- The producer cannot introduce duplicates after an `UNKNOWN` outcome.

Separate **publisher confirmed**, **consumer committed**, and **business completed** metrics so RabbitMQ outcomes are never stretched beyond scope.

## 9. Consumer ACK During Leader Transition

A consumer may have received E, committed its DB, and sent `basic.ack` right as the connection via node A drops. At least two outcomes exist:

1. The broker already processed the ACK → message is settled from delivery state.
2. The ACK never reached the broker → message may be **redelivered** after recovery.

In both cases, the business DB already committed. If the consumer re-executes side effects without checking the event ID, **an order may be recorded twice, two emails sent, or two charges made**.

### Correct Defense: ACK After Idempotent Commit

```mermaid
flowchart TD
    DELIVER["basic.deliver(eventId)"] --> DB["Begin subscriber DB transaction"]
    DB --> KNOWN{"eventId already processed?"}
    KNOWN -->|"Yes, same payload/version"| DUP["Commit no-op"]
    KNOWN -->|"No"| APPLY["Apply business changes + insert processed_event"]
    APPLY --> COMMIT["Commit DB transaction"]
    DUP --> ACK["basic.ack"]
    COMMIT --> ACK
    ACK -.->|"Connection/leader fail; ACK UNKNOWN"| REDELIVER["Message may redeliver"]
    REDELIVER --> DELIVER
```

**Business idempotency** must live where side effects commit, such as a unique key in the subscriber database:

```sql
CREATE TABLE processed_events (
    subscriber_name TEXT NOT NULL,
    event_id        UUID NOT NULL,
    processed_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (subscriber_name, event_id)
);
```

Example transaction:

```text
BEGIN;
  INSERT processed_events(subscriber,eventId)
  ON CONFLICT DO NOTHING;
  IF inserted:
    UPDATE business_projection ...
COMMIT;

ONLY AFTER COMMIT:
  basic.ack(deliveryTag,false)
```

If the transaction rolls back, do not ACK the message as completed. If an HTTP side effect occurs **outside the DB**, a DB unique key alone is insufficient; pair with a provider idempotency key or consumer outbox/reconciliation.

### Other Constraints During Failover

- AMQP `deliveryTag` belongs to **one specific channel**. After reconnecting/recreating a channel, never ACK using an old tag.
- `redelivered=true` is neither a full retry counter nor proof side effects never ran.
- Consumer `prefetch` only bounds **unacked deliveries**; it does not stop duplicates/redeliveries after failover.
- Consumers reading from a dead node must **reconnect**; neither SAC nor competing consumer failover rescues callbacks that crashed mid-transaction.
- Requeueing/poison-message handling via quorum queue policies/delivery limits can affect observed ordering; if business requires strict per-aggregate ordering, add a sequence gate at the subscriber.

## 10. Ordering During Leader Transitions

Raft maintains a consistent history of committed queue state while quorum holds, yet that **does not mean business effects across multiple consumers commit in a fixed order**.

Scenario:

```text
Producer:
  publishes E1 then gets confirm ACK
  publishes E2 then gets confirm ACK

Queue:
  E1 then E2 in broker-accepted order.

Consumers:
  Consumer X receives E1, processes slowly.
  Consumer Y receives E2, commits DB earlier.

Result:
  Business side effects may be E2 before E1.
```

With multiple consumers, high prefetch, async logic, retries, or dead-lettering, business commit order can diverge from enqueue order. When strict per-aggregate ordering is needed:

- Producer/relay assigns a **per-aggregate `eventSequence`** and publishes sequentially per key.
- Route the same aggregate to the same **ordering lane/partition**.
- Use a single active consumer or controlled sequential execution per lane where suitable.
- **Consumer checks `expectedSequence` and `processed_event`** inside the DB transaction.
- When E3 arrives before E2, **do not apply E3**; store in a durable gap inbox or pause the lane until E2 replays.

**Leader election does not break Raft consensus guarantees**, yet retries, `UNKNOWN` outcomes, and consumer concurrency still expose duplicates or reordered processing to the **application**. Simply setting queue type `quorum` does not provide exactly-once or strict per-business-key execution.

## 11. Leader Rebalance Differs from Adding/Removing Members

Two administrative operations frequently get confused:

| Operation | What changes? | What does it NOT do? |
| --- | --- | --- |
| **Leader rebalance / transfer** | Redistributes the **leader** role among existing members | Does **not** add new nodes to the Raft group or raise replica count |
| **Add member / grow** | Adds a queue **replica** on a non-member node | Does not guarantee the leader moves to the new node |
| **Delete member / shrink** | Removes a member per consensus procedure | Not equivalent to killing a node unprepared |
| **Node maintenance drain** | Drains client connections, moves leaders off the node where possible, blocks new roles under maintenance | Does not grow group size or heal lost quorum |
| **Continuous Membership Reconciliation (CMR)** | When enabled/configured, can grow membership toward target size | Does not replace permanently lost member management in all cases |

For example, a queue has members A/B/C with leader A. Rebalancing the leader to B → **members remain A/B/C**. If C fails, shifting the leader from A to B **did not create a replica on node D**, so the queue still tolerates only one unavailable member.

### Why Rebalance Leaders?

After a rolling restart/upgrade, many queue leaders can pile onto one node, burdening that node with most of the work:

- Raft coordination and network replication.
- Publisher ingress and confirms.
- Delivery/ACK bookkeeping and queue state operations.
- CPU, RAM, disk I/O, and network traffic.

Spreading leaders more evenly reduces hotspots. However, rebalancing can cause **brief pauses** on some queues while leadership transfers; perform inside a monitored maintenance window rather than assuming "zero client impact."

### Rebalance Commands in the Lab

```bash
# INSPECT quorum queue status in the lab vhost first.
rabbitmq-queues quorum_status --vhost / "orders.events.qq"

# ONLY on a LAB CLUSTER or under change approval:
# Balance quorum queue leaders without changing members.
rabbitmq-queues rebalance quorum

# Some releases support filtering by pattern.
rabbitmq-queues rebalance quorum --queue-pattern "orders.*"
```

These commands vary in scope by filter and release; `rebalance quorum` is not a command to "force moving queue Q specifically to node B." To target exact placement and check supported flags, consult [Quorum Queues — Rebalancing Leaders](https://www.rabbitmq.com/docs/quorum-queues#rebalancing-members) for your running RabbitMQ version.

### Initial Leader Locator

```bash
# LAB-ONLY policy example, matching queues
# declared under the given pattern.
rabbitmqctl set_policy -p / lab_leader_locator \
  '^lab\.orders\.' \
  '{"queue-leader-locator":"balanced"}' \
  --apply-to queues
```

The leader-locator policy normally governs **initial leader placement at queue creation**, not automatic live leader migration for existing queues. And **`balanced` means balanced per RabbitMQ's placement algorithm**, not an invariant that every node holds an identical leader count at every instant.

## 12. Membership: When a New Node Joins, Do Queues Auto-Create Replicas?

Suppose a cluster has A/B/C and queue Q has members on A/B/C. The operator adds node D:

```text
RabbitMQ cluster: A, B, C, D
Queue Q members: A, B, C
Queue Q leader:  B

Node D joins cluster
  ≠ Q gains a replica on D automatically
  ≠ Q automatically grows from 3 to 4 members
  ≠ Q gains 2-node fault tolerance automatically
```

By default, adding a RabbitMQ cluster node **does not create replicas of existing quorum queues on that node**. Operators must use **membership commands** or properly configured CMR. If node B must retire permanently, the safe sequence is normally **adding a member on D first**, confirming D is synced/online, and then **removing B via supported membership commands** while the queue still has quorum.

### CLI Reference

```bash
# READ-ONLY inspection:
rabbitmq-queues quorum_status --vhost / "orders.events.qq"
rabbitmqctl list_queues -p / name type leader members online

# MEMBERSHIP-CHANGING commands: run only with a plan,
# while queue retains quorum, in authorized environments.
rabbitmq-queues add_member --vhost / "orders.events.qq" rabbit@nodeD
rabbitmq-queues delete_member --vhost / "orders.events.qq" rabbit@nodeB
```

This is not a checklist to run blindly back-to-back in production. Verify **actual node names, member counts, replication health, disk capacity, locality, and queue load** before each step. Adding a member causes Raft log and storage replication; deleting the wrong member lowers fault tolerance.

### Continuous Membership Reconciliation Is Not Magic

Modern releases support CMR if `target-group-size` or corresponding settings are enabled. Then the leader can attempt to grow the member group to the target size on eligible nodes. However:

- CMR **does not let a queue lacking majority commit membership changes**.
- Permanently lost nodes may still require operator removal/replacement per docs.
- You must inspect effective configuration and actual results, not merely observe a new node in the cluster.
- Replica catch-up consumes I/O/network and should not run unboundedly in parallel.

### Group Size and Placement

At queue creation, `x-quorum-initial-group-size` requests the initial member count (typically **3** by default). In a 5-node cluster, declaring a queue with `group size=3` leaves **two nodes without a copy of that queue**.

In RabbitMQ **4.4+**, **availability-zone-aware member placement** is available using node tags and `member-placement-tag` per docs, helping prevent all replicas from landing in one AZ when multiple nodes/zones exist. Never assume 3 Kubernetes pods automatically equal 3 independent failure domains: the scheduler might pack them onto the same worker node, storage zone, or rack.

## 13. Maintenance Mode: Shifting Leaders Before Stopping a Node

RabbitMQ provides maintenance mode to minimize disruption during upgrades:

1. Prevents the node from accepting **new client connections**.
2. Closes existing client connections so applications reconnect to other nodes.
3. Transfers queue leaders off the node **when possible and safe**.
4. Prevents the node from being elected leader while in maintenance.
5. Allows the operator to stop, upgrade, and restart the node.

### Recommended Rolling Restart Procedure

**Before maintenance:**

- Check `rabbitmqctl cluster_status`: are any members down/partitioned?
- Check **every quorum queue holding a replica on the target node** and its online member count.
- Check whether the node to stop is **quorum-critical**.
- Verify the cluster still has **at least one spare member above minimum quorum** for affected queues.
- Check disk space, Raft log health, lagging followers, resource alarms, and broker release upgrade compatibility.
- Ensure publishers/consumers have endpoint lists and auto-recovery, without hardcoding a single node.
- Assign monitoring for confirms, connection recovery, queue availability, and business backlog.

**During maintenance:**

```bash
# On the NODE TO STOP, check whether stopping it will cost
# any quorum queue/stream its majority.
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Only once authorized and the check PASSES:
# place this node into maintenance mode.
rabbitmq-upgrade drain

# Inspect node/cluster status after drain:
rabbitmqctl cluster_status

# Operator then stops/upgrades/restarts the node per runbook.
# Never stop the entire cluster unprompted.
```

Some releases provide `rabbitmq-upgrade await_online_quorum_plus_one` to block stopping a node until the cluster has safe margin, useful for automation/Operators. Verify release behavior and exit codes; **never ignore non-zero health checks**.

**After maintenance:**

1. Node restarts, rejoins cluster, and exits maintenance per release semantics.
2. Existing quorum queue members catch up their Raft logs.
3. Confirm queues retain majority, leader, and online followers; verify publisher confirms, delivery, and consumer ACKs.
4. If a drain was aborted **without restarting**, `rabbitmq-upgrade revive` can return the node to normal state per docs; do not run it unconditionally mid-maintenance.
5. Proceed to the next node only after queue health and replication have recovered.
6. Consider rebalancing leaders **after** rolling maintenance once the cluster stabilizes, rather than mid-maintenance during sensitive moments.

### Why Can Stopping a Second Node Cause an Outage?

Suppose Q has A/B/C, C is down due to a disk error, and majority relies solely on A+B. The operator stops B for an upgrade:

\[
\operatorname{onlineMembers}(Q)=1 < \operatorname{majority}(3)=2
\]

Queue Q **can no longer operate safely**. For a critical order workflow, publish attempts may time out/`UNKNOWN` and subscribers halt. Quorum-critical health checks exist specifically to catch this risk before an operator stops a node.

**Stopping one node at a time is necessary but not sufficient**: you must verify the system actually **regained online quorum** between stops, not merely that the previous container shows `Running`.

## 14. When a Node Returns: Does It Automatically Reclaim Old Leadership?

No. If B was elected leader while A was down, A returning resumes as a follower if the current election/term dictates. Raft lets a recovering replica rebuild its log by **resuming from persisted state**, without necessarily copying the entire queue on every restart.

If node A suffered total disk loss or was replaced with a fresh node:

- **Do not assume A "returned"** simply because a RabbitMQ process started under the same hostname.
- Distinguish temporary process loss from lost member data; restore/rejoin/membership replacement depends on release and backup strategy.
- Surviving majority members coordinate recovery/membership changes via consensus.
- If **majority is lost**, no valid leader exists to change membership; this is a severe incident requiring formal recovery procedures.

Never run `force_boot`, `reset`, `forget_cluster_node`, queue deletion, or manual Raft data directory copies just to "see a leader." Such actions can bypass consensus, lose previously confirmed data, or leave inconsistent cluster state. Consult version-specific disaster recovery docs, preserve evidence, and get risk approval.

## 15. Why Leader Placement Does Not Equal Availability-Zone Safety

Consider a 6-node cluster across 2 AZs:

```text
AZ-1: nodes A, B, C
AZ-2: nodes D, E, F

Queue Q group size = 3

Without member placement:
  Q members = A, B, C (all in AZ-1)
  If AZ-1 outage -> Q loses all 3 members.

With split layout:
  Q members = A, D, E (1 in AZ-1, 2 in AZ-2)
  If AZ-1 outage -> D+E retain majority.
  If AZ-2 outage -> only A left, Q loses quorum.
```

Having 3 replicas **does not automatically yield multi-AZ durability in every direction**. To survive losing any entire AZ symmetrically, evaluate AZ/failure domain count, group size, member placement, quorum majority, and network latency; there is no free option guaranteeing both low latency and surviving arbitrary partitions.

In RabbitMQ 4.4+, AZ node tags and placement policies can be configured. On earlier versions, design and audit node-to-member mappings operationally. **Never put one node in each of two AZs and assume symmetric HA**, since quorum majority still leans to one side.

### Can the Leader Be Placed Far from the Producer?

Yes. A producer connects to a nearby node while the queue leader sits in another AZ → RabbitMQ forwards operations to the leader; network latency and Raft replication to majority affect publish confirm latency. `queue-leader-locator=client-local` can optimize initial creation for some workloads, yet does not pin the leader in the same AZ forever or replace latency/capacity benchmarking.

## 16. Java Client: Declaring a Quorum Queue and Connecting to Multiple Nodes

This example targets a **lab cluster already running three nodes A/B/C** with configured vhost/permissions. It **does not build the RabbitMQ cluster**, it only declares a quorum queue and publishes a synthetic message.

```java
import com.rabbitmq.client.Address;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public final class QuorumFailoverPublisherLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setRequestedHeartbeat(20);
        factory.setConnectionTimeout(10_000);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);

        // Lab DNS: replace with actual test cluster endpoints.
        List<Address> addresses = List.of(
                new Address("rmq-a", 5672),
                new Address("rmq-b", 5672),
                new Address("rmq-c", 5672));

        String exchange = "orders.failover.lab.ex";
        String queue = "orders.failover.lab.qq";
        String key = "orders.created";
        String dlx = "orders.failover.lab.dlx";
        String failedQueue = "orders.failover.lab.failed";
        String eventId = "evt-" + UUID.randomUUID();

        try (Connection connection =
                     factory.newConnection(addresses);
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    exchange, BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(
                    dlx, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                    failedQueue, true, false, false, null);
            channel.queueBind(failedQueue, dlx, "failed");

            channel.queueDeclare(
                    queue,
                    true,  // durable
                    false, // non-exclusive
                    false, // non-auto-delete
                    Map.of(
                            "x-queue-type", "quorum",
                            "x-quorum-initial-group-size", 3,
                            "x-dead-letter-exchange", dlx,
                            "x-dead-letter-routing-key", "failed"));
            channel.queueBind(queue, exchange, key);

            channel.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(
                    (replyCode, replyText, ex, routingKey, props, body) ->
                            returned.set(true));

            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .contentType("application/json")
                            .contentEncoding("UTF-8")
                            .build();

            byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                    .getBytes(StandardCharsets.UTF_8);

            try {
                // Only one outstanding publish on the channel in this lab.
                channel.basicPublish(
                        exchange, key, true, properties, body);
                boolean ack = channel.waitForConfirms(10_000L);

                if (!ack) {
                    System.err.println("Publisher confirm NACK");
                } else if (returned.get()) {
                    System.err.println("Unroutable original publish");
                } else {
                    System.out.println(
                            "Confirmed by broker: " + eventId);
                }
            } catch (Exception publishFailure) {
                // IMPORTANT: timeout/connection failure alone is not
                // proof that the broker never received the message.
                System.err.println(
                        "Publish outcome UNKNOWN for " + eventId);
                // Production: keep event in outbox, reconnect and
                // retry SAME eventId with backoff as appropriate.
            }
        }
    }
}
```

### Reading the Example in Scope

- `x-queue-type=quorum` must be chosen **when declaring the queue**. An existing classic queue cannot be redeclared into quorum by changing arguments; a new queue or migration is needed.
- `x-quorum-initial-group-size=3` requests the initial group; actual results depend on cluster members/available nodes at declaration time. **Check `quorum_status`** rather than assuming "3" from code.
- The DLX and failed queue here are **lab topology** for consumer error paths; **default dead-lettering is not at-least-once**, so do not claim this failure path is unconditionally safe. For critical data, evaluate quorum source + at-least-once DLX, overflow policies, targets, and replay sources.
- Java Client has automatic recovery, yet **does not guarantee every publish attempt automatically replays** after connection loss. An application outbox/retry policy remains essential.
- `List<Address>` lets the client try multiple endpoints when creating/recovering connections. **Unrelated to leader placement**: connecting to node A does not prove A leads the queue.
- `mandatory=true` and the return listener validate **initial routing**, not whether every business consumer processed it.
- The snippet uses Java 11+ (`List.of`, `Map.of`), one event per channel so a single `AtomicBoolean` suffices for returns. **Never copy this single flag as shared correlation across hundreds of outstanding publishes**.
- Kill the leader node **mid-publish** to reproduce `UNKNOWN` only in a lab; production apps must handle exceptions from both connection/channel recovery and confirm callbacks properly.
- With TLS, configure hostname verification, certificates, and credentials via secret management. Never embed production passwords in code.

### Why Failover Does Not Free the App from Retries

If A stops after writing and committing E yet before the confirm reaches the client, the Java client can hit `IOException` or a timeout. Automatic recovery rebuilds the connection/channel, yet **cannot tell the app whether the prior E committed**. Never do this:

```java
// Anti-pattern:
try {
    publish(orderCreated);
} catch (IOException e) {
    // Minting a new eventId on resend => may spawn 2 business events.
    publish(new OrderCreated(UUID.randomUUID(), orderId));
}
```

Instead use a **producer outbox** storing a fixed event ID, publisher confirm correlation, `PENDING/CONFIRMED/UNKNOWN` states, and idempotent consumers.

## 17. Java Client: Consumer Manual ACK and Duplicate Prevention

Example business store contract:

```java
public interface IdempotentOrderStore {
    /**
     * Atomic transaction:
     * 1) If eventId already processed and payload valid: no-op.
     * 2) Otherwise: insert processed_event + update order projection.
     * Return only after DB transaction has COMMITTED.
     */
    void applyCommitted(String eventId, byte[] payload)
            throws Exception;
}
```

Wiring the consumer:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;

public final class AckAfterCommitConsumer {
    public static void subscribe(
            Channel channel,
            IdempotentOrderStore store) throws java.io.IOException {

        channel.basicQos(10);

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            String eventId = delivery.getProperties().getMessageId();
            if (eventId == null || eventId.isBlank()) {
                // Poison message: do not ACK blindly; verified that
                // source queue has safe DLX/quarantine in the lab.
                channel.basicNack(tag, false, false);
                return;
            }

            try {
                store.applyCommitted(eventId, delivery.getBody());
            } catch (Exception processingFailure) {
                // Example: source DLX configuration verified.
                // No infinite hot requeue. In production,
                // classify permanent/transient, delay, retry budget.
                channel.basicNack(tag, false, false);
                return;
            }
            // Do not place basicAck inside business try/catch; if ACK
            // fails after DB commit, never blindly NACK again.
            channel.basicAck(tag, false);
        };

        channel.basicConsume(
                "orders.failover.lab.qq",
                false, // manual ack
                callback,
                consumerTag -> {});
    }
}
```

**This illustrates the ACK boundary only, not a complete production consumer.** `basicNack(...,requeue=false)` is only safe for important messages if **DLX routing is properly configured and its transfer semantics are acceptable**. With a quorum source, at-least-once dead-lettering can be used when prerequisites hold; default dead-letter transfers carry a loss window. On systemic DB outage, do not NACK all traffic straight into the DLQ indefinitely; pause/alert/circuit-break instead. Never funnel all errors into a single retry branch.

### After Recovery, Is an Old ACK Tag Valid?

No. A delivery tag identifies **one delivery on one channel**. Once a connection/channel is replaced during recovery, old delivery tags are meaningless. Java Client may perform internal delivery-tag recovery tracking, yet the application **must never persist tags in the DB to ACK on a new channel**. Upon redelivery, receive the new tag and check the **event ID**/business state.

### What Happens to a Running Consumer When a Node Dies?

| Client connection endpoint | Queue leader | Stopped node | Impact |
| --- | --- | --- | --- |
| Consumer on A | Leader A | A | TCP drops; consumer reconnects; queue elects new leader |
| Consumer on C | Leader A | A | TCP to C may stay up; queue leadership shifts; delivery interruption occurs |
| Consumer on C | Leader A | C | TCP drops; queue leader A stays up; consumer reconnects |
| Consumer on B | Leader A | C | TCP stays up; queue holds A+B majority; no election needed |

Even when a client auto-reconnects, **business callbacks running in the old process** might still be calling HTTP/DB. Control stale work and enforce idempotency rather than treating queue leader failover as a distributed lock for side effects.

## 18. Spring AMQP: Quorum Topology and Publisher Confirms

Spring AMQP provides `QueueBuilder.quorum()` to declare queues with `x-queue-type=quorum`:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderQuorumTopology {

    @Bean
    DirectExchange orderEventsExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue orderEventsQuorumQueue() {
        return QueueBuilder.durable("orders.events.qq")
                .quorum()
                .deadLetterExchange("orders.events.dlx")
                .deadLetterRoutingKey("failed")
                .build();
    }

    @Bean
    DirectExchange orderEventsDlx() {
        return new DirectExchange("orders.events.dlx", true, false);
    }

    @Bean
    Queue orderEventsFailed() {
        return QueueBuilder.durable("orders.events.failed")
                .quorum()
                .build();
    }

    @Bean
    Binding failedBinding(
            @Qualifier("orderEventsFailed") Queue queue,
            @Qualifier("orderEventsDlx") DirectExchange dlx) {
        return BindingBuilder.bind(queue)
                .to(dlx)
                .with("failed");
    }

    @Bean
    Binding orderEventsBinding(
            @Qualifier("orderEventsQuorumQueue") Queue queue,
            @Qualifier("orderEventsExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("orders.created");
    }
}
```

This is a **greenfield/lab topology**. It includes a DLX and failed queue to demonstrate consumer NACK without requeue, yet **an existing DLX does not automatically guarantee at-least-once dead-letter transfer**: evaluate source quorum strategy/overflow and target quorum availability before production. If `orders.events` already exists as a topic exchange, redeclaring `direct` triggers `PRECONDITION_FAILED`. If `orders.events.qq` already exists as classic, `.quorum()` does not convert its type. Production should provision consistent topology via IaC/operators before services start.

Spring Boot multi-endpoint config (sample, version-dependent):

```yaml
spring:
  rabbitmq:
    addresses: rmq-a:5672,rmq-b:5672,rmq-c:5672
    connection-timeout: 10s
    requested-heartbeat: 20s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
```

In production, configure **TLS/secrets/vhost** via environment/secret stores, never anonymous/default credentials. Supported keys and units vary across Spring Boot releases; verify effective `ConnectionFactory` settings and runtime logs. A multi-node DNS or load balancer endpoint can also work if broker failover is configured, provided endpoint health is tested.

### Spring Publisher with Correlated Confirms

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

@Service
public final class OrderEventPublisher {
    private final RabbitTemplate template;

    public OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public boolean publishOne(String eventId, String json)
            throws Exception {
        CorrelationData correlation = new CorrelationData(eventId);

        template.convertAndSend(
                "orders.events",
                "orders.created",
                json.getBytes(StandardCharsets.UTF_8),
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setContentType(
                            "application/json");
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                correlation);

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(10, TimeUnit.SECONDS);

        // Confirm ACK + not returned => passed publisher checks.
        // Does not prove business processing.
        return confirm.isAck() && correlation.getReturned() == null;
    }
}
```

If `getFuture().get(...)` times out or the thread is interrupted during failover, **never mark the outbox CONFIRMED or delete the event**; the publish state is `UNKNOWN`. When `false` due to NACK/RETURNED, likewise do not advance the source outbox as succeeded. `CorrelationData.getReturned()` requires support from your Spring AMQP release plus publisher returns/mandatory config; always verify thoroughly with an invalid binding in the lab.

### Idempotent Spring Listener

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public final class OrderEventListener {
    private final IdempotentOrderStore store;

    public OrderEventListener(IdempotentOrderStore store) {
        this.store = store;
    }

    @RabbitListener(
            queues = "orders.events.qq",
            ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();

        try {
            store.applyCommitted(eventId, message.getBody());
        } catch (Exception failure) {
            // Only suitable if DLX/parking/retry are provisioned
            // and error classification allows it; never hot requeue.
            channel.basicNack(tag, false, false);
            return;
        }
        // ACK failure after commit -> outcome UNKNOWN, never blindly NACK.
        channel.basicAck(tag, false); // AFTER DB COMMIT.
    }
}
```

Like the Java Client snippet, this listener demonstrates **ACK after commit** only. With Spring's `AcknowledgeMode.AUTO`, the container automatically ACKs when the method returns normally or rejects/requeues on exception per error handler, unlike RabbitMQ client `autoAck=true`. Manual mode is used here to expose delivery tags, while production must handle **DB errors/quarantine, retry budgets, dead-letter strategy, and shutdown semantics** properly—never relying solely on `catch(Exception) -> nack(false)`.

## 19. Observing Leader/Followers and Live Quorum State

When a node stops, what matters is not merely how many nodes `rabbitmqctl cluster_status` reports, but **how many online members each critical queue still has and where its leader resides**.

### Read-Only Status Commands

```bash
# Cluster-wide state and reachable nodes:
rabbitmqctl cluster_status

# Detailed status of a single quorum queue in a vhost:
rabbitmq-queues quorum_status --vhost / "orders.events.qq"

# Overview of queues, types, leaders, and membership:
rabbitmqctl list_queues -p / \
  name type leader members online \
  messages_ready messages_unacknowledged

# Current node status:
rabbitmq-diagnostics status

# Catch if stopping this node breaks majority for any queue:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

`quorum_status` typically reports the leader, members, and per-replica status, distinguishing **live leader missing a follower** from **recently transitioned leader**. Column names/syntax in `list_queues` can vary by release, management plugin, and permissions; consult your deployed version's help if encountering "unsupported info key."

### Investigation Signal Matrix

| Signal / metric | Question to answer | Risk if abnormal |
| --- | --- | --- |
| **Queue leader** | Which node currently coordinates the queue? | Leader flapping / hotspot |
| **Queue members / online members** | Is majority satisfied? | Cannot safely continue publishes/consumes |
| **Leader changes / elections** | Multiple elections in a short window? | Flaky network, timeouts, overload |
| **Follower lag / Raft log replication** | Has a returned replica caught up? | Insufficient margin for next maintenance |
| **Node and cluster partitions** | Which nodes see each other? | Minority loses availability |
| **Publisher confirm NACK/UNKNOWN** | Does the producer know send outcomes? | Needs outbox/retry/dedup |
| **Publisher confirm p95/p99 latency** | Are replication/elections slowing down? | Publish SLO breach, timeouts |
| **Unconfirmed outstanding** | Growing unconfirmed publish backlog? | Client memory cap needed; beware retry storms |
| **Connections / reconnects** | Which endpoints did clients lose? | Consumers/publishers stuck targeting dead node |
| **Messages ready / unacknowledged** | Backlog / awaiting deliveries? | Stalled work or lost ACKs |
| **Redelivery rate** | Are consumers seeing many redeliveries? | Business duplicates if idempotency missing |
| **Consumer count / SAC state** | Active consumers on right partitions? | No handler or concurrent business commits |
| **Disk / memory alarm** | Is broker blocking publishers? | Failover compounded by resource overload |
| **Queue leader distribution** | Does one node hold too many leaders? | CPU/network hotspot; mass simultaneous elections on death |
| **Dead-letter forwarding errors** | Are rejected/expired messages reaching DLQ? | Default at-most-once DLX loss risk |

**Not every metric carries the same API/Prometheus label across all RabbitMQ releases.** Combine Management UI, Prometheus exporter, logs, and official CLI; applications need metrics keyed around `eventId`/outbox (never put high-cardinality IDs into time-series labels).

### Two Distinct Views of Health

```text
Cluster health:
  3/5 RabbitMQ nodes online (A, B, C; D/E down)

Queue Q1:
  members A,B,D; online A,B -> 2/3 majority -> can keep running

Queue Q2:
  members C,D,E; online C -> 1/3 -> NO quorum

=> "Cluster has 3/5 nodes online" does not prove
   "every queue is healthy."
```

Since only A/B/C are online, Q1 keeps majority via A+B, whereas Q2 has only C. To read a real outage accurately, **intersect online nodes with each queue's actual members**, never relying solely on cluster node counts.

## 20. Runbook: Lost Leader or Queue Without Quorum

### Case A — Leader A Down, B+C Healthy

1. Record outage timestamp, affected queues/vhosts, and online nodes.
2. Run `rabbitmq-queues quorum_status` to check **the new leader** and online members.
3. Inspect application reconnection, heartbeats, and TCP endpoints, not just RabbitMQ cluster health.
4. Check publisher confirm latency/`UNKNOWN` counts and outbox backlog; **never delete `UNKNOWN` events**.
5. Verify consumer reconnects, redeliveries, and business idempotency.
6. Recover A and watch follower catch-up; shifting the leader back to A is unnecessary.
7. Once stabilized, assess whether leader rebalancing is needed if load is heavily skewed.
8. Close the incident after business completion and queue health return to baseline.

### Case B — One Follower B Lost, Leader A Alive

1. Queue retains A+C=2/3 and can continue, yet has **zero remaining failure budget**.
2. **Freeze any planned stops on A or C**, including rolling upgrades.
3. Check whether B suffered a process crash, disk failure, network drop, or accidental drain.
4. If B returns with intact data, watch Raft log catch-up.
5. If B is permanently lost, plan member replacement while A+C still hold majority; verify the replacement node has disk capacity and a separate failure domain.
6. After membership updates and catch-up finish, re-verify `quorum_status` before resuming maintenance.

### Case C — Only One Member Remains in a Three-Member Group

1. Confirm **quorum queue membership** and inter-node networking (do not guess from a client TCP error).
2. Pause destabilizing actions: rolling upgrades, rebalances, queue delete/redeclare, forced membership edits.
3. Keep producer events in the **outbox/durable source**, enable backoff, and raise alerts.
4. Prioritize restoring **one previous member with valid data** or healing the network partition per release runbook.
5. Once two members communicate, Raft can re-establish majority, elect a leader, and resume.
6. Reconcile `UNKNOWN` publisher attempts; never assume them definitely lost or definitely sent.
7. If majority cannot be restored, execute the **disaster recovery plan** using backups and confirmed-data risk assessment; never force quorum or reset.

### Case D — 2+1 Network Partition

1. Use broker logs and `rabbitmqctl cluster_status` to identify network groups.
2. Determine which side holds majority **for each queue**.
3. Ensure LBs/DNS steer publishers/consumers toward nodes reaching majority; avoid tight reconnect loops into the minority.
4. Restore network connectivity and monitor elections/replication/log catch-up.
5. Reconcile message IDs and business effects to handle retries/duplicates.
6. Never treat minority nodes as "garbage to wipe" before gathering evidence and reviewing recovery.

### Case E — Repeated Leader Elections (Flapping)

1. Review Raft leader election/term change logs over time.
2. Inspect network RTT, packet loss, inter-AZ latency, CPU scheduling, disk saturation, and resource alarms.
3. Check cluster maintenance jobs, drain/revive automation, and recurring node restarts.
4. Verify quorum group size is not oversized for workload needs and members span healthy failure domains.
5. Enforce client connection/network retry backoff so elections do not trigger publish storms.
6. Fix root cause and confirm leader churn and p99 confirms return to baseline.

## 21. Post-Failover Data Verification: Confirmed, UNKNOWN, and Consumer Completion

An incident requires reconciling **three independent counters**:

| Cohort | Evidence source | Meaning |
| --- | --- | --- |
| **Business events committed** | Producer DB/outbox | How many business events were supposed to be sent |
| **Publish attempts confirmed** | Correlated confirms + returns | Attempts validly confirmed by the broker |
| **Business events applied** | Consumer processed-event ledger/DB | Distinct effects committed without duplicates |

If the producer DB shows 1,000 events, RabbitMQ confirmed 990, and 10 hit `UNKNOWN` during leader election, **do not conclude 10 events were lost**. They may already have committed with lost confirms; relay retries the same IDs and consumers deduplicate. Conversely, 1,000 publisher ACKs **do not prove 1,000 business effects** completed.

### Reference Producer State Machine

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PUBLISHING: Publish eventId
    PUBLISHING --> CONFIRMED: Ack and not returned
    PUBLISHING --> NACKED: Broker NACK
    PUBLISHING --> RETURNED: Mandatory return
    PUBLISHING --> UNKNOWN: Timeout / lost connection / election
    UNKNOWN --> PUBLISHING: Retry same eventId, new attemptId
    NACKED --> PUBLISHING: Backoff then retry
    RETURNED --> PENDING: Repair topology, retry
    CONFIRMED --> [*]
```

In this state machine, `CONFIRMED` marks **only the completion of the publish relay's obligation**, not business completion. Subscribers need their own applied state/ledger; source outbox retention must allow replay if consumers lose messages due to retention, dead-lettering, or queue operations.

## 22. Remaining Failure Modes Even with Quorum Queues

| Mistake | Why it is dangerous | Prevention |
| --- | --- | --- |
| "Three-node cluster means every queue has three replicas." | Per-queue group sizes/members differ | Check `quorum_status` before maintenance |
| "On node death, RabbitMQ elects a leader on any node." | Only **Raft group members** are eligible | Manage membership; check true majority |
| "Follower dies, so a new leader must be elected." | Leader may still be alive | Distinguish follower vs. leader failure |
| "Leader dies, one remaining follower is enough." | 1/3 is not majority | Need strictly more than half of members |
| "If a node is online, its queues are available." | An online node may sit in a minority partition | Monitor Raft quorum per queue |
| "Losing leader = losing confirmed data." | Quorum replication protects confirmed data under majority | Separate confirmed vs. `UNKNOWN` |
| "Publisher confirm ACK = consumer finished." | Confirms are broker-side | Consumer ACKs after transaction; business audit |
| "Client auto-recovery replays all publishes safely." | Outstanding messages have `UNKNOWN` outcomes | Transactional outbox and publisher retries |
| "Old channel ACKs can be reused after reconnect." | Delivery tags are scoped per channel | Never store/reuse old tags |
| "Single Active Consumer = exactly-once business." | Failover/side effects still have duplicate windows | Idempotency / sequence gates |
| "Leader rebalance raises replication factor." | Rebalancing does not alter membership | Use proper add-member/grow workflows |
| "Scaling cluster from 3 to 5 = every queue tolerates 2 faults." | A 3-member queue still has 2/3 majority | Audit group size and CMR |
| "`balanced` leader locator keeps leaders balanced post-failover." | Mainly applies at queue creation | Monitor and rebalance safely |
| "3 members on 3 pods survives 1 AZ outage." | Pods may share AZ/rack/storage | Spread across real failure domains |
| "Stopping one node at a time is always safe." | Previous node might not have caught up yet | Quorum-critical online checks between stops |
| "Use `NACK requeue=true` to wait out an election." | Triggers hot loops and duplicate callbacks | Backoff, pause, bounded retries |
| "DLX always forwards messages safely." | Default dead-lettering can be at-most-once | Verify at-least-once DLX/quorum prerequisites and targets |
| "Quorum queues need no capacity planning." | Replication/disk/log/majority incur real cost | Benchmark confirms, leader load, storage |
| "Force boot/reset is routine recovery for lost quorum." | Can break consensus and lose data | DR runbook, backups, explicit approval |

## 23. Health Checks and SLOs

An HA system should track:

- **Queue availability**: fraction of time majority exists and operations complete.
- **Leader failover recovery time**: time from old leader loss until queue publish/consume normalize.
- **Publisher confirm latency** p50/p95/p99; NACK/RETURNED/UNKNOWN rates.
- **Outbox oldest pending age** and unconfirmed business event ratio.
- **Consumer redelivery ratio** and duplicate business effects count (expected 0 with proper idempotency).
- **Online member count** and queues sitting at **minimum quorum** (quorum-critical).
- **Leader distribution**: leader counts and workload per node.
- **Disk/network/CPU budgets** for WAL/replication, especially during follower catch-up.
- **RPO via publisher confirms** and **RTO via business completion**; never treat election duration alone as total recovery time.

### Never Promise RTO Solely from Raft

User-visible recovery time sums multiple stages:

\[
T_{\text{business recovery}}
\approx T_{\text{detect}}
+T_{\text{elect}}
+T_{\text{reconnect}}
+T_{\text{retry}}
+T_{\text{consumer backlog}}
+T_{\text{business commit}}
\]

This is an approximate decomposition model, **not a guaranteed timing equation**; stages can overlap while retries and backpressure stretch duration. A fast Raft election can still accompany slow consumer reconnects or minutes-long downstream DB recovery.

## 24. When Should Throughput and Placement Matter More Than Failover Speed?

Quorum queues store metadata/logs/replication; replica count, leader placement, and network zones impact latency:

- A 5-member group tolerates two faults yet demands more replica storage/traffic than 3 members.
- Multi-AZ clusters with higher network RTT increase publisher confirm latency; avoid defaulting to max group size blindly.
- Co-locating many queue leaders on one node creates a CPU/network/disk hotspot; when that node fails, **many elections fire concurrently**.
- Catching-up followers burn I/O and network; pace maintenance so the cluster stays stable.
- Workloads can be sharded across multiple queues/partitions by aggregate to spread leader load while preserving routing/order contracts.
- Adding more consumers to one queue **cannot infinitely scale Raft write throughput** if leader/replication is the bottleneck.

**Never alter `x-quorum-initial-group-size` on an existing queue to change member count.** It is an initial declaration setting; adjust membership through supported API/CLI tools after assessing quorum and load capacity.

## 25. Lab Suite: Verifying Election and Failure Recovery

**General prerequisites:** use a test RabbitMQ cluster with 3 independent nodes on a private network, a lab vhost, dedicated credentials, management/CLI, and a synthetic producer/consumer carrying event IDs. Never execute stop, partition, drain, membership changes, queue deletion, or disk loss on production clusters. If containers/nodes hold shared user data, they are not safe for fault injection.

To make every lab measurable:

1. Record `queueName`, `queueType`, `members`, and `leader` prior to intervention.
2. Record `eventId`, `publishAttemptId`, publisher confirm outcome, and timestamp.
3. Record `consumerReceivedAt`, `redelivered`, `consumerAckAt`, and `businessCommitAt`.
4. Record online node and queue member counts after intervention.
5. Always keep a verified path to recover nodes and synthetic data.

### Lab A — Create a 3-Member Quorum Queue

1. Stand up lab cluster A/B/C properly joined and connected.
2. Declare a new queue `orders.failover.lab.qq` with `x-queue-type=quorum`, `x-quorum-initial-group-size=3`, using `QuorumFailoverPublisherLab` or equivalent IaC.
3. Run `rabbitmq-queues quorum_status --vhost / "orders.failover.lab.qq"`.
4. Verify three members reside on **three distinct RabbitMQ nodes** and identify the leader.
5. Publish 10 synthetic events with publisher confirms; consumers manually ACK after test commits.

**Checkpoint:** verified real group size and leader, not just `type=quorum`.

### Lab B — Stop a Follower Without Stopping the Leader

1. Note leader A and followers B/C of the lab queue; if the leader sits on another node, **adjust node names to match reality**.
2. In the lab environment, stop **one follower C** specifically.
3. Verify A+B keep a 2/3 majority.
4. Publish more synthetic events, measuring p99 confirms and consumer completion.
5. Restart C and observe C catching up.

**Checkpoint:** the queue continues **without needing a leader election**, yet clients connected directly to C may still need to reconnect.

### Lab C — Stop the Node Holding the Leader

1. Check `quorum_status` to confirm the current leader node.
2. Keep both followers healthy; stop only the leader in the lab cluster.
3. Observe the newly elected leader, term/logs, window without confirms/operations, and client reconnect counts.
4. Publish continuously against an event registry/outbox to measure ACK/NACK/`UNKNOWN`.
5. Restore the old leader and check its role upon return.

**Checkpoint:** **never expect the returning old leader to automatically reclaim leadership**, and never hardcode election duration.

### Lab D — Lose Quorum When Two Out of Three Members Go Down

1. While 3 members are healthy, log confirmed events.
2. Stop one lab member and observe the queue dropping to 2/3.
3. Run `rabbitmq-diagnostics check_if_node_is_quorum_critical` before planning the second stop; verify it warns against stopping.
4. **Only in a cluster authorized for deliberate fault injection**, stop a second member; observe the queue loses majority and publishes/consumes time out or fail to settle safely.
5. Restore a member to return to 2/3; reconcile confirmed/`UNKNOWN` events.

**Checkpoint:** one live RabbitMQ node **does not mean a 3-member quorum queue remains usable**.

### Lab E — 2+1 Network Partition

1. Build a lab with controlled network namespace/firewall isolation tooling.
2. Partition node A from B+C (never in production).
3. Observe B+C form majority and elect a leader; A cannot commit queue state.
4. Publish through connections to each side; compare confirms/`UNKNOWN`/latency.
5. Heal the network; verify members sync with zero conflicting committed histories.

**Checkpoint:** an open TCP connection to a minority node **never proves publishes are committed**.

### Lab F — Five-Node RabbitMQ Cluster, Queue with Only 3 Replicas

1. Build a 5-node cluster yet declare queue Q with group size 3.
2. Note its 3 members and the 2 nodes **not** holding Q.
3. Stop 2 members of Q in the lab (leaving 3 cluster nodes alive).
4. Observe Q lacks majority while other queues may remain operational.
5. Restore Q and compare against another queue declared with group size 5.

**Checkpoint:** counting cluster nodes **cannot determine per-queue fault tolerance**.

### Lab G — Rebalancing Leaders Without Changing Members

1. Record leader/member mappings for multiple lab quorum queues.
2. Lab-only: run `rabbitmq-queues rebalance quorum`.
3. Record post-rebalance mappings.
4. Compare queue leader distribution.
5. Verify **per-queue membership did not auto-expand or shift nodes** from rebalancing leaders.

**Checkpoint:** clearly distinguishes **leader placement** from **replica placement**.

### Lab H — Safe Maintenance Drain

1. Verify every queue with members on the target node retains **online quorum + one** per release checks.
2. Run the quorum-critical check.
3. In the lab, run `rabbitmq-upgrade drain` on that node, observing client connections and leaders migrating away where possible.
4. Stop/restart the node via lab orchestration.
5. Watch followers catch up, clients reconnect, and leader spread; move to the next node only once healthy.

**Checkpoint:** draining reduces disruption, yet **never replaces quorum checks**.

### Lab I — New Member ≠ New Leader

1. Cluster adds node D while queue Q remains A/B/C.
2. Use approved lab membership commands to add D as a replica of Q (see `rabbitmq-queues add_member`).
3. Monitor catch-up and member status.
4. Observe the leader **may still remain on A/B/C**.
5. Once stabilized, plan removing an old member if intended; do not expect `add_member` to auto-rebalance leaders.

**Checkpoint:** joining a cluster node does not automatically add a quorum queue member.

### Lab J — Publisher Confirm UNKNOWN During Leader Loss

1. Producer maintains a durable event registry/outbox and sends fixed event IDs.
2. Inject a leader failover mid-publish in the lab cluster.
3. Log attempts receiving ACK, NACK, RETURNED, or TIMEOUT/UNKNOWN.
4. Retry `UNKNOWN` attempts with **the same `eventId`** after recovery.
5. Prove consumer idempotency produces **one business effect** even if duplicate message instances enter the broker.

**Checkpoint:** automatic recovery **does not eliminate the `UNKNOWN` window**.

### Lab K — Consumer ACK Lost After DB Commit

1. Consumer writes `processed_events(eventId)` and updates projections in one DB transaction.
2. Immediately after commit, simulate closing the connection right before or during `basicAck`.
3. RabbitMQ may redeliver the event.
4. Consumer detects the unique event ID, skips repeating side effects, and ACKs the new delivery.
5. Contrast against an implementation lacking an idempotency ledger.

**Checkpoint:** publisher confirmation and consumer ACK remain two independent responsibilities.

### Lab L — Two Competing Consumers Needing Per-Aggregate Ordering

1. Publish E1, E2, E3 for the same `orderId`.
2. Let competing consumers run at differing speeds.
3. Measure **business DB commit** order, not just delivery order.
4. Test a single lane / Single Active Consumer and `prefetch=1`.
5. Add an `expectedSequence` DB gate to block commits if a prior E is missing.

**Checkpoint:** a quorum leader is neither an exactly-once nor a strict per-aggregate ordering engine.

### Lab M — Post-Restore Follower Verification

1. Generate synthetic backlog while all three members are healthy.
2. Stop follower C while A/B retain majority and publish additional events.
3. Restart C and monitor log synchronization/catch-up.
4. While C lags, **never stop A or B** until health checks clear safety.
5. Once C is online/caught up, verify confirmed events remain consumable.

**Checkpoint:** container status `Running` **does not prove the replica is caught up and ready to protect the queue**.

### Lab N — AZ-Aware Member Placement

1. Use a RabbitMQ 4.4+ lab with multiple AZs/failure domains and matching node tags.
2. Configure `member-placement-tag` policy per documentation.
3. Create new queues and inspect member AZ mappings via `quorum_status`.
4. Contrast with a lab lacking AZ-aware placement.
5. Never take down a production AZ; simulate failure domains inside the lab.

**Checkpoint:** both replica count and **replica placement** determine what infrastructure faults a queue survives.

### Lab O — Leader Hotspots and Post-Rolling-Restart Rebalance

1. Create many quorum queues with synthetic traffic in the lab cluster.
2. Record leader counts per node, CPU/disk/network, and p95/p99 publisher confirms.
3. Rolling restart nodes one by one **with health checks**.
4. Inspect post-restart leader spread for node hotspots.
5. Consider safe rebalancing, weighing performance gains against transition pauses.

**Checkpoint:** leader rebalancing is a capacity/placement tool, not proof of stronger data safety.

### Lab P — Recovery Runbook When a Queue Lacks Majority

1. In the lab, force a queue out of quorum via an authorized scenario.
2. Never run reset/force/delete commands for an instant "green fix."
3. Inventory online members, nodes with intact logs/volumes, and network faults.
4. Restore an original member to rebuild majority per guidance.
5. Reconcile published-confirmed, `UNKNOWN`, and subscriber-applied IDs.

**Checkpoint:** preserving data safety outweighs turning the dashboard green immediately.

## 26. Self-Check Questions

1. Does a five-node RabbitMQ cluster mean every quorum queue has five members?
2. A quorum queue has its own leader and followers; can one node serve as leader for multiple queues?
3. Must the node to which a publisher opens its TCP connection be the target queue's leader?
4. How does Raft term differ from publisher sequence number, consumer delivery tag, and business event ID?
5. When can a queue state change be considered committed under the majority model?
6. How many votes/acknowledgements does a three-member group need for majority?
7. Can a five-member group keep operating after losing two members?
8. Can a two-member group survive one node down and keep majority?
9. Why doesn't a four-member group expand the failure budget beyond a three-member group?
10. When a **follower** stops while leader and majority remain, must a new leader be elected?
11. If a client connects to follower C and C dies, is the client impacted even if leader A stays alive?
12. When leader A stops in group A/B/C, what condition allows B/C to elect a new leader?
13. Can you assume B always wins elections and always within 1 second?
14. When old leader A returns after B was elected, does A automatically reclaim leadership?
15. If two out of three members lose connectivity, can the lone remaining member commit messages?
16. What mechanism prevents split-brain commits in a 2+1 partition of a 3-member group?
17. Why does an open TCP connection to a minority node not prove producer publishes are confirmed?
18. Does a publish timing out right during leader failover prove it was lost or prove it succeeded?
19. When retrying an `UNKNOWN` event, why keep the same `eventId` and idempotency key?
20. What does publisher confirm ACK prove, and what does it **not** prove about consumers?
21. Consumer commits DB before ACK, leader dies, and the event redelivers: what design prevents duplicate side effects?
22. Why can't an old delivery tag be ACKed on a new channel after reconnect?
23. Does `prefetch=1` by itself guarantee exactly-once business processing?
24. Can Single Active Consumer eliminate duplicates caused by publisher resends?
25. If E2 is committed by another consumer before E1, will the quorum queue leader fix business ordering?
26. Can `x-queue-type` be changed from `classic` to `quorum` by redeclaring?
27. Does editing `x-quorum-initial-group-size` in code automatically change an existing queue's membership?
28. Does `queue-leader-locator=balanced` pick the initial leader or continuously pin balanced leaders for life?
29. Does `rabbitmq-queues rebalance quorum` move leaders or add/remove replicas?
30. Does adding a new RabbitMQ cluster node D automatically create a replica of queue Q on D?
31. Why do `add_member`/`delete_member` require existing queue quorum and capacity planning?
32. Does Continuous Membership Reconciliation automatically rescue a group lacking majority?
33. Why are three quorum members across three pods insufficient to prove surviving an availability zone outage?
34. Which node-tag placement option introduced in RabbitMQ 4.4 helps spread members across AZs?
35. What maintenance accident does `rabbitmq-diagnostics check_if_node_is_quorum_critical` help prevent?
36. How does `rabbitmq-upgrade drain` differ from stopping a node immediately?
37. Why not stop a second node right after the first node starts without waiting for catch-up?
38. When should leader rebalancing be considered after a rolling restart?
39. Can one quorum queue stay up during partial cluster node loss while another queue stops?
40. In a runbook, why must **producer outbox, broker confirms, and consumer business DB** be reconciled separately?
41. If a target quorum queue keeps majority yet the source dead-letter exchange misroutes, will replication rescue the message?
42. Is quorum group size 5 always superior to group size 3 for latency, network, and availability?
43. If client auto-recovery succeeds, do prior in-flight publish attempts automatically become `CONFIRMED`?
44. When losing quorum, why avoid hastily running force reset or deleting queues just to see nodes turn green?

## 27. Official References

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft leader/followers, membership, quorum majority, initial leader locator, leader rebalance, failure handling, data safety, and resource usage.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): network partitions, quorum status, leader election logs, and availability distinctions across replicated components.
- [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade): rolling upgrades, quorum-critical checks, maintenance mode, `rabbitmq-upgrade drain/revive`, and post-upgrade rebalance.
- [RabbitMQ — rabbitmq-queues CLI](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `quorum_status`, `add_member`, `delete_member`, `rebalance`, `grow`/`shrink`, and membership management.
- [RabbitMQ — rabbitmq-upgrade CLI](https://www.rabbitmq.com/docs/man/rabbitmq-upgrade.8): `drain`, `revive`, `await_online_quorum_plus_one`.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): quorum vs. classic, queue declaration, leader routing, durability, and client-node/queue-node relationships.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher ACK/NACK, consumer delivery ACK/NACK, and delivery tag scope.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection/queue failures, publisher confirms, recovery, redelivery, and idempotency.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): confirms, returned/unroutable messages, channels, and publishing strategies.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): automatic connection recovery, address lists, publishers, consumers, and channel recovery caveats.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): Management/Prometheus, queue health, resource alarms, cluster signals.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering, default at-most-once transfers, and quorum at-least-once strategy when eligible.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, publisher confirms/returns, and send semantics.
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): ACK modes, consumer concurrency, recovery, and callback lifecycle.

## 28. Key Takeaways

**Quorum queues run Raft: one leader and followers across each queue's dedicated member set.** When a follower stops, the queue can continue if majority remains; when **the leader stops**, surviving members must elect a new leader **with a majority of votes**. For a group of three, two members suffice to continue, whereas one does not. Live nodes elsewhere in a cluster **do not prove every queue retains quorum**, because some nodes hold no member of that queue and network partitions can split majority from minority.

**Leadership transition neither automatically destroys confirmed messages nor shields clients from brief disruption.** During elections, producers can see timeouts or `UNKNOWN` publisher confirms; client connections can drop; consumer ACKs can get lost and trigger redeliveries. Pair **publisher confirms + mandatory returns + a durable outbox**, multi-endpoint connection recovery, and **consumer ACKs after business commit with idempotency** to protect correctness through failovers. Never retry with a new event ID, and never reuse delivery tags from old channels.

**Operations must separate three actions:** automatic leader election after failure, **rebalancing/moving leaders** to spread load, and **adding/removing quorum members** to alter replica placement or failure budgets. Before stopping any node for maintenance, inspect `quorum_status` and **quorum-critical**, consider `rabbitmq-upgrade drain`, and afterward monitor node return, follower catch-up, and client/business recovery. Never stop another node merely because the previous container looks `Running`, and never force-reset when lacking majority.

Evaluate HA by **per-queue availability, online member counts, publisher confirmed/`UNKNOWN` rates, consumer business completion, and event ID recoverability**, not merely whether cluster nodes show "green." Raft safety provides a strong foundation for data replication, yet **application design governs business correctness under duplicates, retries, and real outages**.
