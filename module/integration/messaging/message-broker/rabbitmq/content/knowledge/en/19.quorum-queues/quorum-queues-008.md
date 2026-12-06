# Majority Loss and the Difference Between Data Existing and Still Being Able to Serve

> **Chapter:** Quorum queue  
> **Lesson:** Majority loss and the difference between data existing and still being able to serve  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` — building asynchronous messaging systems with RabbitMQ, understanding exchanges, queues, bindings, routing, and send/receive mechanics in Java or Spring AMQP; practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

## 1. Opening Question: The Data Is Still on Disk, Why Won't the Queue Accept or Deliver Messages?

A RabbitMQ cluster has three nodes: `rabbit@qq1`, `rabbit@qq2`, and `rabbit@qq3`. Quorum queue `lab.quorum.008.orders.q` holds one **Raft member** on each node. An operator hits an outage: two nodes lose power, `qq1` stays up, and its RabbitMQ data directory still sits intact on disk. Yet publishers fail to receive normal confirms, consumers receive no new messages, and several queue inspection commands hang or report unavailable.

**Common fallacy:** "One copy of the queue still sits on disk, so it can still serve messages." With quorum queues, these are **two separate properties**:

- **Data persistence / existence:** one or more members still hold Raft log files, snapshots, or queue state fragments on disk.
- **Data safety and queue availability:** the system can establish **a valid leader backed by a majority of replicas**, carry out consensus-backed operations, and return trustworthy confirmations.

A replica can hold data yet **lack authority** to keep processing. This is by design: rather than letting both halves of a network split accept conflicting writes, quorum queues choose **consistency and data safety** whenever forced to choose between serving and refusing writes.

### 1.1 Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Raft group/member, leader, follower, quorum, committed log**, and replica data directories on disk.
2. Calculate majority for 1, 2, 3, 5, and 7 members, and understand why odd sizes like 3 or 5 usually make sense.
3. Explain why **quorum is evaluated against each queue's own membership**, not total online cluster nodes.
4. Interpret three scenarios: losing one follower, losing the leader while retaining majority, and losing majority.
5. Explain why a minority member holding disk data **must not self-elect as leader and keep serving**.
6. Contrast the safety of **publisher-confirmed** messages with timed-out, NACKed, or unconfirmed publishes.
7. Distinguish Ready, Unacked, disk persistence, leader election, and consumer redeliveries during cluster partitions.
8. Use Management UI, `rabbitmqctl`, `rabbitmq-diagnostics`, and `rabbitmq-queues quorum_status` to diagnose status **per queue**.
9. Design a safe three-node lab to observe single-member disruption and quorum loss without destructive production actions.
10. Execute a recovery runbook in proper sequence: protect data, verify quorum, restore members/networking, then reconcile publish/consume/outbox state.
11. Build fault-tolerant Java or Spring AMQP apps: publisher confirms, manual consumer ACKs, retries with stable event IDs, and consumer idempotency.
12. Explain the boundaries of backups, force recovery, partition handling, and why **existing files do not allow manual data merging**.

**Acceptance criterion:** For a three-member queue, losing **one** member still lets the queue operate via two members and leader election if needed; leaving **one** member stops normal quorum operations **even though disk files remain**. Once a member returns and majority recovers, the queue resumes without deleting or redeclaring. Learners must not treat a publish timeout as proof a message never existed or ACK messages prior to business commit.

## 2. The Raft Group of a Quorum Queue

A **quorum queue** is implemented by a group of replicas using the **Raft consensus** algorithm. One member acts as **leader**, and the remaining members act as **followers**. The leader coordinates queue state changes, replicates log entries to followers, and confirms quorum-dependent operations only per Raft commitments.

```mermaid
flowchart LR
    P["Publisher\nbasic.publish"] --> L["Leader member\nrabbit@qq1"]
    L <-->|"Raft replication"| F2["Follower member\nrabbit@qq2"]
    L <-->|"Raft replication"| F3["Follower member\nrabbit@qq3"]
    L --> C["Consumer\nDelivery + ACK"]
    F2 -.-> V["Committed operation\nquorum acknowledgement"]
    L -.-> V
```

**Distinguishing key terms:**

| Concept | Meaning | What NOT to infer |
|---|---|---|
| **RabbitMQ node** | An Erlang/RabbitMQ process in the cluster. | Every queue has a replica on this node. |
| **Quorum queue** | A queue with its **own Raft member set**. | Every queue in the cluster shares one quorum. |
| **Member / replica** | One Raft member of the queue, bound to a RabbitMQ node. | A single disk file can act as leader alone. |
| **Leader** | The member currently elected by Raft to coordinate the queue. | Leader is always pinned or any follower can self-promote. |
| **Follower** | Member tracking the leader and receiving log/commit state. | Can serve quorum queue deliveries independently if leader vanishes. |
| **Quorum / majority** | Strictly more than half of the **queue's configured voting members**. | More than half of total cluster nodes in `cluster_status`. |
| **Raft log** | Sequence of replicated operations/state changes. | Every entry sitting on disk has already committed. |
| **Commit index / committed prefix** | Prefix of the log satisfying Raft consensus conditions. | A lagging follower necessarily holds all committed state. |
| **Snapshot/segment files** | Durable persistence of part of a replica's state. | Copying a lone minority member's files yields safe recovery. |

### 2.1 Majority Formula

For `N` voting members of a quorum queue:

\[
\operatorname{quorum}(N)=\left\lfloor \frac{N}{2}\right\rfloor+1
\]

Assuming no membership change and that surviving members can communicate with each other, the maximum number of unavailable members while keeping quorum is:

\[
\operatorname{toleratedFailures}(N)=N-\operatorname{quorum}(N)
\]

| N (queue members) | Needed online **and reachable** | Max tolerated failures | Notes |
|---:|---:|---:|---|
| 1 | 1 | 0 | Has quorum while node is up, **no HA**. |
| 2 | 2 | 0 | Losing one member breaks quorum; no availability advantage over 1. |
| 3 | 2 | 1 | Standard choice, tolerates one member/node failure. |
| 4 | 3 | 1 | Same failure tolerance as 3 at higher replica cost. |
| 5 | 3 | 2 | Tolerates two member failures; higher write/replication overhead. |
| 6 | 4 | 2 | Same failure tolerance as 5. |
| 7 | 4 | 3 | Higher cost/quorum latency; use only with clear justification. |

**Calculate from real membership:** in a 7-node cluster, a 3-member queue needs **2/3 members of that queue**. If 4 non-member nodes die, the quorum queue keeps serving; if two of its three members die, it loses quorum even though five other cluster nodes stay online.

### 2.2 Member Sets Do Not Grow Automatically When Nodes Join

Adding a node to a RabbitMQ cluster **does not automatically** add a member to existing quorum queues. A queue declared with `x-quorum-initial-group-size=3` may still reside solely on its original three nodes inside a five- or seven-node cluster; membership must be managed according to version and configuration (add/grow commands or continuous membership reconciliation when enabled).

**Do not confuse cluster node count with queue replicas** in the Management UI. To inspect leader, followers, and online members accurately, run `rabbitmq-queues quorum_status` or check the corresponding UI table.

### 2.3 "Has Disk Files" Does Not Mean "Has the Full Committed Log"

A disconnected follower might stop at log offset 200 while the leader and the other follower commit up through offset 250. Both members hold valid-looking data on disk yet diverge in log state. Promoting the isolated follower unilaterally as a new leader blinds it to those 50 committed entries; letting it accept writes independently breaks consistency or loses acknowledged data.

**Raft forbids** a minority member from confirming majority-required changes on its own. When reconnected, it must catch up valid log/state from the new leader under Raft rules rather than "hand-merging" two write histories.

## 3. Data Safety, Durability, and Availability: Three Separate Measures

- **Local durability/persistence:** data has been durably written to disk on a member via RabbitMQ's storage engine.
- **Raft group data safety:** operations confirmed/committed under Raft are not arbitrarily dropped by subsequent valid leaders, provided majority remains recoverable without destroying committed replicas.
- **Availability:** the queue has a leader/quorum plus functioning connectivity and resources to **serve RabbitMQ operations** right now.

A queue can have **durability without availability**. Conversely, it can be **available** while a follower is offline, at the price of zero remaining redundancy and elevated risk of a subsequent outage.

| Situation | Data on disk? | Member majority? | Can serve normally? | Next step |
|---|---|---|---|---|
| 3/3 members healthy, leader holds quorum | Yes | Yes | Yes | Monitor latency, backups/metrics. |
| 1 of 3 followers lost; 2 reachable | Yes on two or all three disks | Yes | Normally yes | Restore follower; freeze further member stops. |
| Leader lost among 3; two followers reachable | Yes | Yes | **Brief pause** during election, then resumes | Wait for election; clients retry idempotently. |
| Only 1/3 member reachable, disk intact | Possibly yes | **No** | **No** for Raft queue ops | Restore network/nodes; never force-promote minority. |
| 5 members split 3+2 | Both sides may hold disk data | 3-side has majority | 3-side can serve; 2-side cannot | Heal partition, reconcile in-flight state. |
| 3 members split 1+1+1 | All three may hold data | **Neither side** | No | Restore connectivity so ≥2 members see one another. |
| 2/3 members suffer **permanent** disk loss | One member may keep files | **Cannot restore current quorum** | Queue may stay permanently unavailable | Version DR docs, backups/outbox; destructive replace only after loss review. |
| 3/3 online yet disk alarm/flow control | Yes | Yes | May block/throttle | Resolve disk/RAM/flow control; quorum doesn't cure resource exhaustion. |

**Crucial:** "having majority" is the prerequisite for consensus, **not sufficient** to promise normal command latency. Node disk alarms, partition strategies, connection drops, CPU/disk load, routing issues, and client timeouts also govern real-world serviceability.

### 3.1 Safety of Publisher-Confirmed Messages

RabbitMQ describes quorum queue data safety as follows: a message that received a **broker publisher-confirm ACK** under quorum semantics is protected against failures/partitions so long as a majority of required members is not permanently destroyed.

Key nuances:

- **Publisher-confirmed ≠ consumer processed:** the message may sit Ready or Unacked without any committed business transaction yet.
- **Publisher confirm timeout ≠ not enqueued:** if the publisher disconnects after broker commit yet before receiving the confirm → outcome **`UNKNOWN`**, retries can produce duplicates.
- **Unconfirmed messages lack the same guarantee:** they may still sit in an in-flight buffer uncommitted across the Raft majority.
- **Permanent majority loss** or destructive manipulation of members/logs can step outside the safe-data boundary.
- **Replication is not a backup:** authorized queue purge/delete, buggy consumer ACKs, or TTL/retention expiration still remove logical messages across all three replicas.

### 3.2 Levels of "Data Still Exists" to Distinguish

```text
Level A: a node retains the data directory / Raft log files
    -> proves local artifacts exist, NOT that the queue is available

Level B: a node holds some log entries with unknown commit index
    -> may contain uncommitted entries, CANNOT self-promote

Level C: quorum committed the message and publisher got confirm
    -> Raft safety holds unless majority is permanently lost/destroyed

Level D: leader + majority reachable with healthy resources and routing
    -> queue can continue serving valid operations

Level E: consumer transaction committed and broker settled the ACK
    -> business logic complete per app contract; never infer solely from disk
```

**Do not infer Levels D and E from C:** confirmed data may sit safe while the queue is **temporarily unavailable** due to lost majority, and the business DB has not been updated yet.

## 4. 2+1 Network Partition in a Three-Member Group

```mermaid
flowchart LR
    subgraph MAJ["Majority side: 2/3"]
        A["qq1\nFollower or Leader"]
        B["qq2\nFollower or Leader"]
        A <--> B
    end
    subgraph MIN["Minority side: 1/3"]
        C["qq3\nReplica with disk"]
    end
    A -.-|"Network partition"| C
    B -.-|"Network partition"| C
```

When the network splits 2+1:

1. **The two-member side** can elect or keep a valid leader and continue Raft operations once election/routing stabilize.
2. **The one-member side** may hold disk data/logs yet **lacks enough votes**, so it cannot independently accept writes or serve queue deliveries.
3. If the **old leader sits on the one-member side**, the two-member side must elect a new leader, creating a **brief service gap**.
4. Publishers connected to the isolated node may encounter delays, channel/connection closures, NACKs, or timeouts depending on router/client/broker state.
5. Quorum queue consumers cannot keep pulling **new deliveries** from the minority merely because it has a local copy. Unacked/in-flight deliveries must be reconciled across the leadership change.
6. Once the network heals, the minority member **catches up** from the recognized leader/quorum; prior uncommitted entries must never shortcut safety.

### 4.1 The Majority Side Is Not Always Where the Publisher Connects

A publisher can hold an open TCP connection to `qq3` in the minority. `qq3` might still accept AMQP connections or appear `Running` under some partition strategies, yet **queue operations needing leader/majority** cannot complete normally. **TCP up ≠ queue healthy**.

To keep publishing, clients must connect/route to a node able to reach leader/majority; use multiple addresses, recovery/backoff, and publisher confirms. Still, **moving a TCP connection cannot fix a queue that itself lost quorum**.

### 4.2 Under a 1+1+1 Split

Each node holds replicas on disk and looks `Running`/healthy locally, yet **no two members can talk**. Neither a valid leader nor Raft writes can commit. Rather than anointing three independent leaders to "boost availability," the system chooses **temporary unavailability** to preserve consistency.

### 4.3 Whole-Cluster Partitions and Quorum Queues Are Two Layers

**Check versions carefully:** in **RabbitMQ 4.2 and earlier**, clustering documentation covered node-level network partition strategies like `ignore`, `pause_minority`, `pause_if_all_down`, and `autoheal` (depending on version/config). **Starting in RabbitMQ 4.3**, RabbitMQ adopted Khepri as metadata store and **removed legacy partition handling strategies**; core replicated components rely on Raft. Regardless of version, **each quorum queue maintains its own Raft group majority requirement**.

For example, a 3-member queue in a 5-node cluster can still lose quorum if two of its three **queue members** cannot reach each other, even while three or four cluster nodes appear `Running`. Conversely, a non-member node losing network may disconnect its local clients without breaking queue quorum.

**Never apply legacy partition handling configs/CLI from older releases to RabbitMQ 4.3+.** Even on older brokers, never flip strategies mid-production incident without assessing impacts on cluster metadata, classic queues, replicated queues/streams, and client routing. Consult [Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions) for your exact version.

## 5. Lost Leader, Lost Follower, and Lost Quorum: Timeline Comparison

### 5.1 Follower Lost While Majority Remains

```mermaid
sequenceDiagram
    participant P as Publisher
    participant L as Leader qq1
    participant F2 as Follower qq2
    participant F3 as Follower qq3 (down)
    P->>L: publish E1
    L->>F2: replicate E1
    F2-->>L: accepted
    Note over L,F2: 2/3 quorum achieved
    L-->>P: publisher confirm ACK
    Note over F3: remains offline, disk artifacts retained
    F3-->>L: rejoins and catches up later
```

The queue keeps confirming writes across the remaining two members. Yet **only minimum quorum remains**, so losing one more member renders the queue unavailable. Trigger a quorum-critical alert and halt further rolling restarts until the downed member recovers.

### 5.2 Leader Lost While Two Followers Remain

```mermaid
sequenceDiagram
    participant P as Publisher
    participant L as Old Leader qq1 (down)
    participant F2 as Follower qq2
    participant F3 as Follower qq3
    P->>L: publish E2 (in flight)
    Note over P,L: Connection lost / confirm UNKNOWN
    F2->>F3: elect new leader with majority
    F3-->>F2: votes/leader elected
    Note over F2,F3: Resume queue operations
    P->>F2: reconnect and publish retry E2
    Note over P,F2: Use stable eventId; may duplicate
```

Publishers can experience delayed confirms, NACKs, or client timeouts during election. Because **it is unknown** whether E2 committed before disconnect, keep the same event ID when retrying. Consumers may also see unACKed deliveries redelivered after failover.

### 5.3 Only One Member Online

```text
qq1: running, quorum member, disk data exists
qq2: stopped/unreachable
qq3: stopped/unreachable

Expected:
  quorum(3) = 2
  reachable members = 1
  quorum queue unavailable
  no valid leader elected from one vote
  no normal publisher confirm/delivery progress for this queue

Operator:
  DO NOT force-promote qq1 blindly
  DO NOT delete/reset other member data
  Restore qq2 or qq3/network to regain 2/3
```

**Do not try to solve this simply by raising AMQP timeouts forever.** Longer timeouts weather brief elections, yet cannot conjure a second voting member. You must restore quorum before normal publishing and consuming resume.

## 6. Scenario Table: Multi-Node Cluster, Per-Queue Raft Groups

Suppose a cluster has five RabbitMQ nodes A, B, C, D, E:

| Queue | Members | Online/reachable | Required quorum | Conclusion |
|---|---|---|---:|---|
| `orders.q` | A,B,C | A,B | 2 | Can serve after election if needed. |
| `payments.q` | A,D,E | A,E | 2 | Can serve if A↔E are reachable. |
| `reports.q` | B,C,D | B | 2 | **No quorum**, even though A and E stay online in cluster. |
| `audit.q` | A,B,C,D,E | A,B,C | 3 | Has majority, can serve. |
| `alerts.q` | D | D | 1 | Has quorum while D lives, **no HA**. |

**Assumptions:** "Online/reachable" members can communicate within their partition, face no disk/memory alarms, and have elected a leader.

**Takeaway:** seeing 4/5 nodes `Running` in `rabbitmq-diagnostics cluster_status` never proves **every** quorum queue is healthy. Map online nodes against **each queue's actual members** and verify inter-member reachability.

### 6.1 Three-Member Quorum Queue in a Seven-Node Cluster

If a queue's members are only A, B, C and both A and B fail, the queue becomes unavailable — even with five live nodes D, E, F, G, C in the cluster. The cluster does not silently copy Raft logs to D/E to spin up a new leader; membership changes follow Raft and generally need current quorum.

### 6.2 Failure-Domain Design Is Essential

To survive an entire availability zone outage:

- Place members across **distinct failure domains** where infrastructure and RabbitMQ version support appropriate placement.
- Never stack three RabbitMQ nodes onto one VM/host/disk failure domain and treat them as three independent copies.
- With 3 members across 3 zones, losing one zone leaves 2/3 able to serve if networking and other conditions hold.
- With 5 members, evaluate AZ distribution by asking **how many members a single zone loss wipes out**, not just total members.
- Larger quorum sizes raise network/disk/synchronization costs; do not assume 7 beats 3 for every queue.

## 7. What Does "Data Still Exists" Mean in Raft Logs and Snapshots?

Quorum queues persist logs and state on each member's disk. Crucial technical distinctions:

1. A member may hold **log entries not yet majority-committed**. Disk presence alone does not turn an entry into durable Raft-acknowledged state.
2. A follower can **lag** behind the leader, missing recent committed entries. Raft prevents it from winning leadership if ineligible.
3. A valid new leader must win election based on **term, log freshness, and majority**, not whichever disk file carries the newest mtime.
4. When a follower reconnects, it **streams missing log entries** and syncs with the leader; in many cases it avoids full-queue copying unlike legacy mirrored classic queues.
5. Files **copied while the process is running** lack snapshot/metadata consistency and may fail restore; use RabbitMQ-supported, tested backup/recovery procedures.
6. Logs and committed state evolve via retention, length limits, consumer ACKs, and compaction/snapshots. "File exists" never proves "a specific message is still Ready."
7. If a publisher received confirm ACK for E1 and a consumer already processed and ACKed it, do not expect E1 back from disk merely because Raft segments/snapshots retain historical traces.

### 7.1 Data Safety Does Not Pin Messages Forever

A quorum queue is not an immutable append-only archive holding every event permanently. Messages leave upon consumer ACK, TTL expiry, dead-lettering, authorized purge/delete, or length/overflow policies. Replication safeguards **valid queue state transitions**, without overriding legitimate deletes or application actions.

### 7.2 Recovering from One Minority Replica Risks Data Loss

If 2/3 members are permanently lost leaving only the third member's disk, you **cannot prove** that lone member holds every confirmed message or latest ACK state. Attempting an unsupported "force recover / force new leader" risks dropping committed operations and violating Raft safety. After permanent majority loss, follow DR backed by backups, outboxes, and sources of truth rather than treating surviving fragments as complete recovery proof.

## 8. Publisher Confirms and Consumer Acknowledgements During Majority Loss

### 8.1 Publisher Confirms Confirm Raft Replication, Not Business Work

For quorum queues, publisher confirm ACK reflects broker acceptance under queue replication/commit semantics. RabbitMQ recommends **always enabling publisher confirms** so callers distinguish broker-confirmed attempts from uncertain ones.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant L as Leader
    participant F as Follower
    P->>L: basic.publish E1
    L->>F: replicate E1
    F-->>L: acknowledge entry
    Note over L,F: 2/3 majority commit
    L--xP: confirm ACK lost
    Note over P: UNKNOWN: not "unwritten"
    P->>L: retry E1 with same eventId
    Note over L: Possible duplicate
```

| Publisher observes | Valid conclusion | Correct handling |
|---|---|---|
| Publisher `basic.ack` | Broker confirmed publish per quorum queue rules. | Mark confirmed; **do not** infer consumer committed. |
| Publisher `basic.nack` | Broker refused to confirm that publish. | Controlled retry keeping same event ID + consumer idempotency. |
| Confirm timeout | **`UNKNOWN`** — broker may have committed before reply dropped. | Retain event ID, reconcile outbox, retry idempotently. |
| Connection/channel closes before confirm | Outstanding publish outcomes are **`UNKNOWN`**. | Never reuse old channel publish sequence numbers; retry with original IDs. |
| `basic.return(NO_ROUTE)` with `mandatory=true` | Failed to route to any target queue per topology. | Fix exchange/binding/route; never treat publisher ACK as delivery success. |
| `basicPublish` returns without exception | Client queued the send locally. | Insufficient to claim majority commit. |

**Note:** during leader elections, confirms can be delayed, NACKed, or time out depending on the failure window. During prolonged majority loss, raising timeouts adds zero votes. Never "resend with a fresh UUID just in case"—if the first publish committed, a new UUID can double business execution.

### 8.2 Consumer ACKs and Duplicates After Leader Failover

A consumer receives E1, commits its DB transaction, and sends ACK right as the leader dies before settling it. The new leader can **redeliver E1**. This is normal at-least-once behavior, not Raft data loss.

```text
Old leader: deliver E1 (tag=17 on channel A)
Consumer: INSERT inbox(E1) + UPDATE DB -> COMMIT
Consumer: basicAck(tag=17) -> connection reset / outcome unknown
New leader: redeliver E1 (new tag on new channel)
Consumer: INSERT inbox(E1) -> unique conflict, verify matching payload
Consumer: SKIP business update, ACK new tag
```

- Delivery tags **only have meaning on one channel**. Never use tags as idempotency keys.
- `redelivered=true` only signals broker redelivery, not whether business work ran.
- A producer can also **publish the same logical event twice as new messages**, leaving `redelivered=false` on duplicates.
- Store a stable `eventId` and unique inbox marker inside **the same DB transaction** as business changes; ACK only after COMMIT.
- Never use `autoAck=true` for important workloads. Spring `AcknowledgeMode.AUTO` (container ACKs after listener completes) **differs** from AMQP client no-ack `autoAck`.

### 8.3 Without a Reachable Leader, Consumers Cannot "Read from the Minority"

Quorum queue deliveries come through the **leader**. While no leader is elected or the minority cannot reach the leader, `basicGet`/consumer registration stalls or times out; minority followers do not serve queue reads as a fallback archive. Even if the Management UI still responds on a minority node, queue deliveries are not available there.

**Applications need:** connection recovery targeting nodes reaching majority, bounded backoff/jitter, publisher confirms, `UNKNOWN` handling, and idempotent consumers. Avoid hammering the broker with thousands of reconnects or `basicGet` calls per second during an outage.

### 8.4 Four Boundaries Stay Separate

| Boundary | Signal received | Does NOT guarantee |
|---|---|---|
| Raft quorum / publisher confirm | Broker safely stored message per semantics. | App DB updated. |
| Consumer delivery | Consumer received payload. | Side effects committed. |
| Database COMMIT | Business writes persisted inside DB transaction. | RabbitMQ settled consumer ACK. |
| Consumer ACK | Broker can retire delivery. | External HTTP API had exactly-once effect. |

A publisher outbox prevents losing events between DB commit and publish; a consumer inbox prevents redeliveries from repeating business effects. **Quorum queues replace neither pattern.**

## 9. Observability: Node `Running` Differs from Queue Available

### 9.1 Three Health Layers

```text
NODE:
  RabbitMQ process live, disk/RAM alarms, inter-node connectivity

QUORUM QUEUE:
  leader, voting members, online/reachable quorum,
  Raft election/lag, queue availability

APPLICATION:
  publisher confirm ACK/NACK/UNKNOWN, consumer redelivery,
  DB commit, business SLO and downstream service health
```

**Dashboard trap:** a TCP health check or Management API endpoint on a RabbitMQ node can return 200 while `orders.q` has lost majority and cannot serve. Inspect **each queue individually** and verify member placement.

### 9.2 Read-Only CLI: From Cluster Down to One Queue

```bash
# Node reachability / cluster membership:
rabbitmq-diagnostics cluster_status

# Queue list, types, and backlog per vhost:
rabbitmqctl list_queues -p / \
  name type state messages_ready \
  messages_unacknowledged messages consumers

# Queue leaders unresponsive within timeout:
rabbitmqctl list_unresponsive_queues \
  --queue-timeout 5000 name type state

# Queues whose leader is offline:
rabbitmqctl list_queues -p / --offline name type state

# Leader/followers and quorum health of ONE queue:
rabbitmq-queues quorum_status --vhost / \
  lab.quorum.008.orders.q
```

**Reading `quorum_status`:** verify leader, member list, online status, and Raft log/term/commit details if supported by version. Compute majority from **the queue's members**, not `Running` node count in `cluster_status`. During partitions, CLI calls on one node may time out; inspect from another node/zone without taking destructive steps.

### 9.3 Preflight Before Stopping a Node for Maintenance

```bash
# Run on the node planned for stop/restart:
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Some releases also support:
rabbitmq-queues check_if_node_is_quorum_critical
```

If this warns quorum-critical or exits non-zero, **do not stop the node** merely because two other nodes exist in the cluster. A specific queue may have already lost a follower and depend on this node for majority.

Health checks capture a point-in-time snapshot; passing preflight does not freeze network/node conditions while shutting down. During rolling upgrades, re-verify **between every node** and wait for returning followers to catch up.

### 9.4 Management UI and HTTP API

In Management UI → **Queues and Streams**, pick the vhost and open `lab.quorum.008.orders.q`; verify `type=quorum`, leader/members (per UI version), Ready, Unacked, consumers, publish/confirm/deliver/ack rates, and node alarms.

Vhost `/` encodes as `%2F` in the HTTP API:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.quorum.008.orders.q"
```

Example **illustrative payload**, not live output:

```json
{
  "name": "lab.quorum.008.orders.q",
  "vhost": "/",
  "type": "quorum",
  "messages_ready": 3,
  "messages_unacknowledged": 0,
  "consumers": 1
}
```

`Ready=0` does not prove events were processed: they might be Unacked, rejected/dead-lettered, or never confirmed. A healthy Management node can co-exist with unavailable queues, so check leader/members and end-to-end outcomes.

### 9.5 Interpreting Logs and Symptoms

| Signal | Interpretation |
|---|---|
| Raft leader election started / leader changed | Confirms and deliveries may pause briefly; does not prove data loss. |
| Replica offline / rejoin | Quorum may hold, yet fault tolerance dropped; needs catch-up. |
| No quorum / unavailable | Queue cannot serve normal ops; restore members/network. |
| Connection reset / client timeout | Outcome of in-flight publishes/ACKs is uncertain (`UNKNOWN`). |
| Disk alarm, memory alarm, flow control | Queue may hold majority yet be throttled/blocked. |
| `406 PRECONDITION_FAILED` on queue declare | Incompatible x-arguments/type, not missing majority. |
| DLQ spike from delivery limit / expiry | Does not mean message corruption; inspect `x-death`/logs. |

RabbitMQ 4.3+ changed cluster metadata and removed legacy partition handling strategies; consult **version-accurate documentation** rather than blindly applying 4.2 settings like `pause_minority`/`autoheal`.

## 10. HA Design: Right Membership and Failure Domains

### 10.1 Initial Replica Count

RabbitMQ quorum queues commonly use **three members**, configurable via `x-quorum-initial-group-size` at creation:

```java
Map<String, Object> args = Map.of(
    "x-queue-type", "quorum",
    "x-quorum-initial-group-size", 3
);

channel.queueDeclare(
    "lab.quorum.008.orders.q",
    true, false, false, args);
```

A **two-member** queue needs 2/2 majority; losing one stops it. A **four-member** queue needs 3/4 and still tolerates just one failure, so it brings no automatic advantage over three. If business truly requires surviving two simultaneous node faults, evaluate a five-member group (3/5 majority) with adequate network/disk/CPU capacity.

**Never redeclare an existing queue with a changed `x-quorum-initial-group-size` to resize membership**: x-arguments belong to creation time; use supported membership management tools and Raft workflows instead to avoid `406 PRECONDITION_FAILED`.

### 10.2 Place Replicas Across Independent Failure Domains

Three members across three containers sharing one physical host, disk, or availability zone fail to survive host/AZ outages. Evaluate:

- Node, VM, host, rack, ToR switch, power domain, and AZ.
- Storage layer: are volumes genuinely independent or backed by one SAN?
- Where do members of **each quorum queue** live?
- How many voting members does losing one AZ take out?
- Could leader concentration make one node a bottleneck?
- Do client load balancers test real service health or only TCP ports?
- On RabbitMQ 4.3+, Khepri metadata quorum availability is an independent dependency alongside queue majorities.

**Example:** if three nodes sit in one AZ that loses power, all 3/3 replicas go offline. Raft preserves consistency within its permitted fault model rather than replacing multi-region DR.

### 10.3 Modify Membership Only While Quorum Exists

Commands usable when **majority holds** and change approval exists:

```bash
# Syntax illustration; DO NOT execute casually:
# rabbitmq-queues add_member --vhost / orders.q rabbit@new-node
# rabbitmq-queues delete_member --vhost / orders.q rabbit@old-node
# rabbitmq-queues grow rabbit@new-node all
# rabbitmq-queues shrink rabbit@old-node
```

Raft membership changes must themselves commit under consensus. **Once majority is lost, you cannot simply add a blank node via `add_member` to "replace lost votes" routinely.** Prioritize restoring original members or connectivity. Continuous membership reconciliation may be enabled per version, yet cannot rescue a Raft group already lacking majority.

### 10.4 Rolling Maintenance and Quorum-Critical Checks

A healthy 3/3 quorum group survives stopping one node. Once one stops, the group sits at **2/3**, making both remaining nodes quorum-critical. Never stop a second node before the first returns and catches up.

```text
Plan:
  3/3 healthy
  check quorum-critical on qq3 -> safe per current snapshot
  stop qq3 -> group 2/3, degraded yet available
  check quorum-critical on qq2 -> FAIL: stopping breaks majority
  start qq3 -> wait until 3/3 online + follower caught up
  re-check -> only then plan stopping qq2
```

Node maintenance also involves metadata dependencies, client connections, consumers, streams, and other queues with distinct member sets. **A single passing check does not replace per-queue/failure-domain awareness.**

### 10.5 Never Trade Data Safety Away by Deleting Members

If 2/3 members suffer permanent destruction, a lone remaining disk **does not guarantee a complete confirmed log**. Force-boot, reset, or force-deleting the queue may restore empty service at the cost of lost messages/ACKs; obtain business owner approval, audit evidence, backups/outbox replay plans, and version-specific recovery steps.

## 11. Safe Runbook When a Queue Loses Quorum

### 11.1 Step-by-Step Diagnosis

```mermaid
flowchart TD
    A["Publish confirm timeout / consumer stalled"] --> B["Record node, vhost, queue, version"]
    B --> C["cluster_status + logs"]
    C --> D["quorum_status THIS queue"]
    D --> E{"Online reachable majority?"}
    E -->|"Yes"| F["Election/disk alarm/network routing\ncheck client timeouts"]
    E -->|"No"| G["Protect replica data\nrestore nodes/inter-node network"]
    G --> H{"Can quorum recover?"}
    H -->|"Yes"| I["Elect leader/catch up\nverify confirms + deliveries"]
    H -->|"Permanent loss"| J["DR/data-loss assessment\nbackup/outbox and owner approval"]
    F --> I
    I --> K["Reconcile UNKNOWN publishes\nidempotent consumer replay"]
```

1. Record exact RabbitMQ version, vhost, queue name/type, Raft members, host/AZ, and outage start timestamp.
2. Capture publisher confirm latency, NACKs, pending confirms, consumer redeliveries, and timeouts; **never equate timeouts to message loss**.
3. Check `Running` nodes/partitions via `cluster_status` and Raft election logs.
4. Run `rabbitmq-queues quorum_status` to count **reachable voting members**, not generic cluster node counts.
5. Check disk/RAM alarms, inter-node packet loss, and leader routing.
6. If majority is lost, protect volumes/logs and restore networking or original nodes **with intact data**.
7. Once quorum returns, allow leader election and follower catch-up; verify live confirms and deliveries.
8. Reconcile publisher `UNKNOWN` events from outbox using stable IDs and safe retries.
9. Consumers ACK after business transactions and deduplicate redeliveries via idempotent inbox.
10. Reconcile Ready/Unacked counts, DLQs, producer outboxes, and business DBs to spot unprocessed gaps.

### 11.2 Actions FORBIDDEN During Production Incidents

- Never run `rabbitmqctl reset`, `forget_cluster_node`, or delete Docker volumes on members holding unreconciled data.
- Never run `queue.purge` or `queue.delete` merely to turn dashboards "green."
- Never copy Raft directories from one minority member onto two empty nodes and declare a valid majority.
- Never force-promote a follower just because its disk files show a "recent" timestamp.
- Never let rolling restart automation continue while a group sits at 2/3.
- Never hand-edit Raft commit indexes/logs or manipulate WAL/segment files manually.
- Never deploy legacy partition handling flags onto RabbitMQ 4.3+; those settings were removed.
- Never treat publisher confirm ACK as proof the consumer DB transaction committed.
- Never open unlimited connections or tight retry loops during outages.

### 11.3 When One Follower Is Temporarily Down

While majority remains, prioritize **restoring the follower and letting it catch up**. Never delete/recreate the queue simply because one member went offline. Once it returns, watch replication/disk I/O and verify 3/3 recovery before future maintenance.

### 11.4 When Leader Is Lost Yet Quorum Remains

Await election; clients must absorb confirm delays/NACKs/`UNKNOWN` and reconnect to nodes reaching the new leader. Unacked deliveries may requeue and redeliver. Reconcile DB/idempotency rather than applying duplicate business effects.

### 11.5 When Majority Cannot Be Restored

If two disks of a three-member quorum queue fail unrecoverably, the queue may remain **permanently unavailable**. Execute RabbitMQ-documented DR, backup restores, and outbox/source-of-truth reconciliation. **Force delete/recreate** is a last resort risking message/ACK state loss requiring business-owner sign-off and audit. No magic command rescues all confirmed records from a single surviving replica.

### 11.6 If Majority Holds Yet the App Still Times Out

| Possibility | How to check |
|---|---|
| Leader election incomplete | `quorum_status`, Raft election logs, latency. |
| Publisher connected to node unable to reach leader | Inter-node network, LB routing, connection recovery. |
| Free disk / memory alarms | Node health, `connection.blocked` notifications. |
| Exchange/binding fails to route to queue | Management topology, mandatory `basic.return`. |
| Queue length / overflow limits | Queue arguments/policies, confirm outcomes, Ready depth. |
| Consumer blocked on external DB | Unacked counts, prefetch, DB pool, transaction latency. |
| Queue type mismatch on redeclare | Channel `406 PRECONDITION_FAILED`; not a quorum outage. |

**Operational principle:** pinpoint **which layer** stopped serving instead of restarting clusters or bumping timeouts blindly.

## 12. Three-Node Lab: Simulating One Member Loss and Majority Loss

### 12.1 Objectives and Safety Guardrails

This lab requires **three RabbitMQ nodes in a test cluster**, each with its **own data volume**. All `stop/start` commands target only the learner-created containers `lab-qq008-1`, `lab-qq008-2`, and `lab-qq008-3`.

**NEVER** run `docker stop` or `rabbitmqctl join_cluster` on clusters serving shared data or production. `join_cluster` on a node holding data can **wipe/reset that node's local metadata**; only join **brand-new empty** nodes created for the lab.

**Prerequisites:** Docker Engine/Compose, Java 17, Maven, sufficient RAM/disk for three containers. These code blocks are instructions for the learner's isolated lab environment.

### 12.2 Sample Docker Compose for the Test Cluster

Create `compose.yml` **in a dedicated lab directory** on your practice machine, outside module sources:

```yaml
name: quorum008lab
services:
  qq1:
    image: rabbitmq:4.3-management
    container_name: lab-qq008-1
    hostname: qq1
    environment:
      RABBITMQ_NODENAME: rabbit@qq1
      RABBITMQ_ERLANG_COOKIE: "qq008-only-local-training-cookie"
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: labpass
    ports:
      - "127.0.0.1:5678:5672"
      - "127.0.0.1:15682:15672"
    volumes:
      - qq1_data:/var/lib/rabbitmq

  qq2:
    image: rabbitmq:4.3-management
    container_name: lab-qq008-2
    hostname: qq2
    environment:
      RABBITMQ_NODENAME: rabbit@qq2
      RABBITMQ_ERLANG_COOKIE: "qq008-only-local-training-cookie"
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: labpass
    volumes:
      - qq2_data:/var/lib/rabbitmq

  qq3:
    image: rabbitmq:4.3-management
    container_name: lab-qq008-3
    hostname: qq3
    environment:
      RABBITMQ_NODENAME: rabbit@qq3
      RABBITMQ_ERLANG_COOKIE: "qq008-only-local-training-cookie"
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: labpass
    volumes:
      - qq3_data:/var/lib/rabbitmq

volumes:
  qq1_data:
  qq2_data:
  qq3_data:
```

**Warning:** these credentials/cookie are strictly for **localhost labs and dummy data**; never reuse them in production. Containers **do not form a cluster** merely by sharing a Compose network—you must join the two additional nodes to `qq1`. Expose AMQP/Management ports on loopback only.

If the 4.3 tag is unavailable in your environment, pick **one supported RabbitMQ version** across all three nodes and align cluster-join and partition docs **with that exact release**. Versions 4.2 and older still have legacy partition strategies; 4.3+ removed them.

### 12.3 Start Up and Form the Cluster

```bash
# Run only inside the LAB folder holding compose.yml.
docker compose up -d

# Wait until all three RabbitMQ nodes are healthy.
docker exec lab-qq008-1 rabbitmq-diagnostics ping
docker exec lab-qq008-2 rabbitmq-diagnostics ping
docker exec lab-qq008-3 rabbitmq-diagnostics ping

# RabbitMQ 4.1+:
# Join only NEW nodes WITHOUT BUSINESS DATA.
docker exec lab-qq008-2 \
  rabbitmqctl join_cluster rabbit@qq1

docker exec lab-qq008-3 \
  rabbitmqctl join_cluster rabbit@qq1

# Verify all three belong to one cluster:
docker exec lab-qq008-1 \
  rabbitmq-diagnostics cluster_status
```

**Inspect output:** the cluster lists `rabbit@qq1`, `rabbit@qq2`, and `rabbit@qq3`, all reachable. If joining fails on cookie/DNS mismatch, fix test container config **before creating queues**. Do not repeatedly run `join_cluster` on nodes already holding data.

**Windows PowerShell:**

```powershell
docker compose up -d

docker exec lab-qq008-1 rabbitmq-diagnostics ping
docker exec lab-qq008-2 rabbitmq-diagnostics ping
docker exec lab-qq008-3 rabbitmq-diagnostics ping

docker exec lab-qq008-2 rabbitmqctl join_cluster rabbit@qq1
docker exec lab-qq008-3 rabbitmqctl join_cluster rabbit@qq1

docker exec lab-qq008-1 rabbitmq-diagnostics cluster_status
```

Management UI: `http://127.0.0.1:15682`, user `lab`, password `labpass`. Java AMQP endpoint: `127.0.0.1:5678`. **Stop if three nodes are not joined into one cluster**; declaring queues on a lone node defeats the 3/3 lab.

### 12.4 Declare the Three-Member Queue

Run Java Client `setup` from Sections 13–15 (**preferred since it provisions the full DLX/DLQ topology**), or declare in Management UI with **matching properties**:

```text
Queue name: lab.quorum.008.orders.q
Type:       Quorum
Durable:    true
Initial group size: 3
Vhost:      /
DLX argument x-dead-letter-exchange: lab.quorum.008.dead.x
Routing argument x-dead-letter-routing-key: invalid
```

If declaring via UI, first create direct exchange `lab.quorum.008.dead.x`, classic durable queue `lab.quorum.008.dead.q`, and binding key `invalid`; if skipping the DLX lab, use a separate vhost/prefix and update code consistently without redeclaring the same queue with differing arguments. Verify via CLI:

```bash
docker exec lab-qq008-1 \
  rabbitmq-queues quorum_status --vhost / \
  lab.quorum.008.orders.q
```

**Prerequisite:** output shows three members across `qq1`/`qq2`/`qq3` with leader and followers online. If membership differs, **halt before fault injection**.

### 12.5 Scenario A: 3/3 Healthy

1. Run Java `publish evt-qq008-A`, awaiting publisher confirm.
2. Run `quorum_status` confirming 3/3 online.
3. Run `inspect` to observe Ready count and `consume-once` to ACK after the inbox transaction.
4. Log event ID, publisher confirm outcome, business inbox row, and timestamp.

**PASS:** publish confirmed and event processed, while understanding **publisher confirm preceded consumer processing**.

### 12.6 Scenario B: Stop One Follower, 2/3 Remain

Check the leader with `quorum_status`. If `qq3` is a follower, stop `qq3`. If `qq3` currently leads, the test remains valid yet includes a leader election window—record that observation.

```bash
# ONLY dedicated lab container:
docker stop lab-qq008-3

docker exec lab-qq008-1 \
  rabbitmq-queues quorum_status --vhost / \
  lab.quorum.008.orders.q

# On both surviving nodes, run quorum-critical checks:
docker exec lab-qq008-1 \
  rabbitmq-diagnostics check_if_node_is_quorum_critical

docker exec lab-qq008-2 \
  rabbitmq-diagnostics check_if_node_is_quorum_critical
```

The two surviving members still form a 2/3 quorum, though a brief pause occurs if the leader stopped. Try `publish evt-qq008-B` **once the leader stabilizes** and check confirm. **Never promise zero downtime or unchanged latency**; watch election and disk/network load.

**Never stop a second node in production** just to verify health checks; perform the next step **strictly in the isolated lab**.

### 12.7 Scenario C: Stop a Second Member, Leaving Only 1/3

In dedicated test containers with `qq3` already stopped:

```bash
docker stop lab-qq008-2

# qq1 still runs and retains its own volume.
docker exec lab-qq008-1 rabbitmq-diagnostics ping

# Depending on RabbitMQ version, quorum_status may return
# unavailable/error or time out; never force-edit data.
docker exec lab-qq008-1 \
  rabbitmq-queues quorum_status --vhost / \
  lab.quorum.008.orders.q
```

**Observation:** `rabbitmq-diagnostics ping` on `qq1` succeeds while the queue cannot hold a 2/3 leader/quorum. CLI/Management queries needing metadata quorum may also time out in RabbitMQ 4.3+; that does not mean disk data vanished.

**Do not hammer with endless publishes** to "see if it survives." If trying one publish, expect timeout/NACK/connection error/`UNKNOWN` and record it without claiming the message is definitely absent.

### 12.8 Scenario D: Restoring Quorum Without Wiping Volumes

```bash
# Restore the second member:
docker start lab-qq008-2

# Allow node rejoin, Raft election/metadata, and queue catch-up.
docker exec lab-qq008-1 \
  rabbitmq-diagnostics cluster_status

docker exec lab-qq008-1 \
  rabbitmq-queues quorum_status --vhost / \
  lab.quorum.008.orders.q

# Once 2/3 majority is active and stable:
docker start lab-qq008-3

# Observe 3/3 and catch-up:
docker exec lab-qq008-1 \
  rabbitmq-queues quorum_status --vhost / \
  lab.quorum.008.orders.q
```

Once majority recovers, resume with a **new event ID** or retry unconfirmed events using **the same ID**, relying on the consumer inbox to block duplicate effects. No `queueDelete` or redeclare is needed to "unstick" it.

### 12.9 Expected Outcomes per Stage

| Step | Online members | 3-member quorum | Publisher/consumer | Data on volumes |
|---|---:|---:|---|---|
| Before failure | 3/3 | Yes | Normal service. | Present across three synced nodes. |
| Stop qq3 | 2/3 | Yes | Continues after election if needed. | qq3 volume intact yet follower behind. |
| Stop qq2 too | 1/3 | **No** | No normal queue progress/confirms. | Volumes intact; that is **not** availability. |
| Restart qq2 | 2/3 | Restored | Election/replication, then serves. | Committed state from quorum, catch-up. |
| Restart qq3 | 3/3 | Yes | Redundancy restored. | Follower streams missing log entries. |

### 12.10 Cleanup Only Once Certain These Are Your Lab Resources

```bash
# Stop lab containers while KEEPING volumes for further recovery drills:
docker compose down
```

**Never** pass `docker compose down -v` thoughtlessly; `-v` wipes test cluster data volumes and erases recovery evidence. If the lab owner later wants to purge **strictly lab data**, verify project name, backups, and scope first.

## 13. Maven Project: Producer Confirms and Durable Consumer Inbox

### 13.1 Structure

```text
quorum-majority-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── QuorumMajorityLab.java
```

This program uses a **three-member** RabbitMQ quorum queue and a file-backed H2 DB to illustrate transactional inbox handling. H2 **only mocks business side effects** locally; RabbitMQ queue data lives inside the **dedicated volumes of the three containers**.

### 13.2 `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>demo</groupId>
  <artifactId>quorum-majority-lab</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>com.rabbitmq</groupId>
      <artifactId>amqp-client</artifactId>
      <version>5.25.0</version>
    </dependency>
    <dependency>
      <groupId>com.fasterxml.jackson.core</groupId>
      <artifactId>jackson-databind</artifactId>
      <version>2.19.2</version>
    </dependency>
    <dependency>
      <groupId>com.h2database</groupId>
      <artifactId>h2</artifactId>
      <version>2.3.232</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.5.1</version>
      </plugin>
    </plugins>
  </build>
</project>
```

These dependencies demonstrate API usage without claiming latest releases or security audit clearance. Production builds require pinned supported versions, BOMs, CVE scans, and integration testing against your RabbitMQ release.

## 14. Java 17: Topology Setup, Publish Confirm, and ACK After COMMIT

**File assembly:** concatenate the three Java blocks in `14.1`, `14.2`, and `14.3` in order into **one file** `src/main/java/demo/QuorumMajorityLab.java`. The first block opens the class; the last closes it. Never repeat `package` between blocks.

### 14.1 Imports, Config, Topology, and Publish

```java
package demo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.HexFormat;
import java.util.Map;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class QuorumMajorityLab {

    private static final String WORK =
            "lab.quorum.008.orders.q";
    private static final String DLX =
            "lab.quorum.008.dead.x";
    private static final String DEAD =
            "lab.quorum.008.dead.q";
    private static final String DEAD_KEY = "invalid";
    private static final String DB_URL =
            "jdbc:h2:file:./lab-quorum-008-inbox";

    private static final ObjectMapper JSON =
            new ObjectMapper();

    private static final String HANDLER =
            "lab-quorum-order-worker";

    private record Event(String eventId, String orderId) {}

    private static final class InvalidEvent
            extends RuntimeException {
        InvalidEvent(String errorCode) {
            super(errorCode);
        }
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank()
                ? fallback : value;
    }

    private static ConnectionFactory factory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5678")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "lab"));
        cf.setPassword(env("RABBITMQ_PASS", "labpass"));
        cf.setConnectionTimeout(3_000);
        cf.setHandshakeTimeout(3_000);
        cf.setRequestedHeartbeat(10);
        // Single-command CLI process; recovery triggered explicitly by learner.
        cf.setAutomaticRecoveryEnabled(false);
        return cf;
    }

    private static java.sql.Connection database()
            throws SQLException {
        return DriverManager.getConnection(
                DB_URL, "sa", "");
    }

    private static void setup(Channel ch)
            throws Exception {

        // Quarantine topology: supports reject(false)
        // for malformed messages.
        ch.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);
        ch.queueDeclare(
                DEAD, true, false, false,
                Map.of("x-queue-type", "classic"));
        ch.queueBind(DEAD, DLX, DEAD_KEY);

        // Source QUORUM 3 members, durable, non-exclusive.
        ch.queueDeclare(
                WORK, true, false, false,
                Map.of(
                    "x-queue-type", "quorum",
                    "x-quorum-initial-group-size", 3,
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", DEAD_KEY
                ));

        try (java.sql.Connection db = database();
             Statement st = db.createStatement()) {

            st.execute("""
                CREATE TABLE IF NOT EXISTS inbox_events(
                    handler_name VARCHAR(80) NOT NULL,
                    event_id VARCHAR(100) NOT NULL,
                    payload_hash VARCHAR(64) NOT NULL,
                    PRIMARY KEY(handler_name, event_id)
                )
                """);

            st.execute("""
                CREATE TABLE IF NOT EXISTS business_jobs(
                    handler_name VARCHAR(80) NOT NULL,
                    event_id VARCHAR(100) NOT NULL,
                    order_id VARCHAR(100) NOT NULL,
                    PRIMARY KEY(handler_name, event_id)
                )
                """);
        }

        System.out.println(
                "Setup OK; inspect Raft members with quorum_status.");
    }

    private static void validateId(
            String label, String id) {
        if (id == null
                || !id.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException(
                    label + " must be 1..100 safe chars");
        }
    }

    private static String sha256(byte[] bytes)
            throws Exception {
        return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(bytes));
    }

    private static void publish(
            com.rabbitmq.client.Connection broker,
            String eventId, String orderId)
            throws Exception {

        validateId("eventId", eventId);
        validateId("orderId", orderId);

        String json = """
            {"eventId":"%s","eventType":"order.created",
             "schemaVersion":1,"orderId":"%s"}
            """.formatted(eventId, orderId).trim();

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .type("order.created")
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .build();

        try (Channel ch = broker.createChannel()) {
            ch.confirmSelect();
            AtomicBoolean returned =
                    new AtomicBoolean(false);

            ch.addReturnListener(
                    (code, text, exchange,
                     routingKey, p, body) -> {
                returned.set(true);
                System.err.println(
                        "BASIC.RETURN " + text);
            });

            try {
                ch.basicPublish(
                        "", WORK, true, props,
                        json.getBytes(StandardCharsets.UTF_8));

                boolean allAcked =
                        ch.waitForConfirms(5_000);

                if (!allAcked) {
                    System.err.println(
                            "PUBLISH NACK eventId=" + eventId);
                    return;
                }

                if (returned.get()) {
                    System.err.println(
                            "PUBLISH UNROUTABLE eventId=" + eventId);
                    return;
                }

                System.out.println(
                        "PUBLISH CONFIRMED eventId=" + eventId);

            } catch (TimeoutException timeout) {
                System.err.println(
                        "PUBLISH OUTCOME UNKNOWN (timeout) eventId="
                        + eventId);
                throw timeout;

            } catch (IOException network) {
                System.err.println(
                        "PUBLISH OUTCOME UNKNOWN (connection) eventId="
                        + eventId);
                throw network;

            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                System.err.println(
                        "PUBLISH OUTCOME UNKNOWN (interrupted) eventId="
                        + eventId);
                throw interrupted;
            }
        }
    }
```

**Distinction:** NACK signals explicit broker non-confirmation, whereas timeout/connection loss means **`UNKNOWN` outcome**, which does not prove the broker failed to commit. Retry using the same `eventId`; the demo purposely avoids endless automatic retries during quorum loss.

**Important:** the client defaults to `127.0.0.1:5678`, mapped to Compose node `qq1`. When `qq1` is stopped, real applications switch host/port via multiple addresses or load balancers. This lab focuses on quorum membership and does not demonstrate automatic client endpoint failover.

### 14.2 Event Validation and Durable Inbox Transaction

```java
    private static Event parse(
            byte[] raw, String messageId) {

        final JsonNode node;

        try {
            node = JSON.readTree(raw);
        } catch (JsonProcessingException malformed) {
            throw new InvalidEvent("INVALID_JSON");
        } catch (Exception other) {
            throw new InvalidEvent("INVALID_PAYLOAD");
        }

        if (node == null || !node.isObject()
                || node.path("schemaVersion").asInt(-1) != 1
                || !"order.created".equals(
                        node.path("eventType").asText())) {
            throw new InvalidEvent("UNSUPPORTED_CONTRACT");
        }

        String eventId =
                node.path("eventId").asText("");
        String orderId =
                node.path("orderId").asText("");

        if (!eventId.matches("[A-Za-z0-9._-]{1,100}")
                || !orderId.matches("[A-Za-z0-9._-]{1,100}")
                || !eventId.equals(messageId)) {
            throw new InvalidEvent(
                    "INVALID_ID_OR_MESSAGE_ID_MISMATCH");
        }

        return new Event(eventId, orderId);
    }

    private static boolean persistOnce(
            Event event, byte[] raw)
            throws Exception {

        String hash = sha256(raw);

        try (java.sql.Connection db = database()) {
            db.setAutoCommit(false);

            try {
                try (PreparedStatement inbox =
                        db.prepareStatement("""
                        INSERT INTO inbox_events(
                            handler_name,event_id,payload_hash
                        ) VALUES (?,?,?)
                        """)) {
                    inbox.setString(1, HANDLER);
                    inbox.setString(2, event.eventId());
                    inbox.setString(3, hash);
                    inbox.executeUpdate();
                }

                try (PreparedStatement job =
                        db.prepareStatement("""
                        INSERT INTO business_jobs(
                            handler_name,event_id,order_id
                        ) VALUES (?,?,?)
                        """)) {
                    job.setString(1, HANDLER);
                    job.setString(2, event.eventId());
                    job.setString(3, event.orderId());
                    job.executeUpdate();
                }

                db.commit();
                return true;

            } catch (SQLException sql) {
                db.rollback();

                if (!"23505".equals(sql.getSQLState())) {
                    throw sql;
                }

                // Verify BOTH marker and business side effect:
                try (PreparedStatement query =
                        db.prepareStatement("""
                        SELECT i.payload_hash, j.order_id
                        FROM inbox_events i
                        JOIN business_jobs j
                          ON j.handler_name=i.handler_name
                         AND j.event_id=i.event_id
                        WHERE i.handler_name=? AND i.event_id=?
                        """)) {

                    query.setString(1, HANDLER);
                    query.setString(2, event.eventId());

                    try (ResultSet rs = query.executeQuery()) {
                        if (!rs.next()) {
                            throw new SQLException(
                                    "Unique conflict but no committed "
                                    + "inbox/business pair", "40001");
                        }

                        if (!hash.equals(rs.getString(1))
                                || !event.orderId().equals(
                                    rs.getString(2))) {
                            throw new InvalidEvent(
                                    "EVENT_ID_COLLISION");
                        }

                        return false;
                    }
                }

            } catch (RuntimeException runtime) {
                db.rollback();
                throw runtime;
            }
        }
    }
```

**Rationale:** `inbox_events` and `business_jobs` share one transaction, so post-failover redeliveries **never spawn duplicate jobs** for the same event ID and payload. On same ID with conflicting payload, never silently deduplicate—log/quarantine to investigate the producer. The file-backed H2 database persists across separate runs so Java restarts keep inbox markers.

### 14.3 Consumer Manual ACK, State Inspection, and Main

```java
    private static void consumeOnce(
            Channel ch, boolean holdBeforeAck)
            throws Exception {

        // Run only when queue has majority/leader serving.
        GetResponse delivery =
                ch.basicGet(WORK, false);

        if (delivery == null) {
            System.out.println(
                    "No Ready message. Check Unacked separately.");
            return;
        }

        long tag = delivery.getEnvelope().getDeliveryTag();
        String messageId =
                delivery.getProps().getMessageId();

        System.out.println(
                "DELIVERY messageId=" + messageId
                + " redelivered="
                + delivery.getEnvelope().isRedeliver());

        try {
            Event event = parse(
                    delivery.getBody(), messageId);

            boolean newEffect = persistOnce(
                    event, delivery.getBody());

            System.out.println(
                    "DB COMMIT/dedupe OK, business effect new="
                    + newEffect);

            if (holdBeforeAck) {
                System.out.println(
                    "AFTER DB COMMIT, BEFORE RabbitMQ ACK.");
                System.out.println(
                    "Ctrl+C now for crash simulation; "
                    + "or press Enter to ACK.");

                int input = System.in.read();

                if (input < 0) {
                    throw new IOException(
                            "No interactive stdin; leave unacked");
                }
            }

            ch.basicAck(tag, false);
            System.out.println("CONSUMER ACK after DB commit.");

        } catch (InvalidEvent bad) {
            System.err.println(
                    "PERMANENT messageId=" + messageId
                    + " errorCode=" + bad.getMessage());

            // Broker DLX routes to lab classic DLQ.
            ch.basicReject(tag, false);

        } catch (SQLException dbFailure) {
            System.err.println(
                    "DB error/outcome UNKNOWN sqlState="
                    + dbFailure.getSQLState());

            // Lab performs ONE receive, no hot retry loop.
            ch.basicNack(tag, false, true);
            System.err.println(
                    "NACK requeue=true once; "
                    + "production needs backoff/budget.");
        }
    }

    private static void inspect(Channel ch)
            throws Exception {

        for (String q : new String[] {WORK, DEAD}) {
            AMQP.Queue.DeclareOk info =
                    ch.queueDeclarePassive(q);

            System.out.printf(
                    "%s Ready=%d consumers=%d%n",
                    q,
                    info.getMessageCount(),
                    info.getConsumerCount());
        }

        try (java.sql.Connection db = database();
             Statement st = db.createStatement();
             ResultSet rs = st.executeQuery("""
                    SELECT i.event_id, i.payload_hash,
                           j.order_id
                    FROM inbox_events i
                    JOIN business_jobs j
                      ON j.handler_name=i.handler_name
                     AND j.event_id=i.event_id
                    ORDER BY i.event_id
                    """)) {

            while (rs.next()) {
                System.out.printf(
                        "BUSINESS eventId=%s orderId=%s hash=%s%n",
                        rs.getString(1),
                        rs.getString(3),
                        rs.getString(2));
            }
        }

        System.out.println(
                "Passive queueDeclare count is READY, not TOTAL. "
                + "Use Management UI/CLI for Unacked.");
    }

    private static void usage() {
        System.out.println("""
          Usage:
            QuorumMajorityLab setup
            QuorumMajorityLab publish <eventId> <orderId>
            QuorumMajorityLab consume-once
            QuorumMajorityLab consume-hold
            QuorumMajorityLab inspect
          """);
    }

    public static void main(String[] args)
            throws Exception {

        if (args.length == 0 || args.length > 3) {
            usage();
            return;
        }

        String mode = args[0];

        if ((mode.equals("publish") && args.length != 3)
                || (!mode.equals("publish")
                    && args.length != 1)) {
            usage();
            return;
        }

        try (com.rabbitmq.client.Connection broker =
                     factory().newConnection();
             Channel ch = broker.createChannel()) {

            switch (mode) {
                case "setup" -> setup(ch);
                case "publish" ->
                    publish(broker, args[1], args[2]);
                case "consume-once" ->
                    consumeOnce(ch, false);
                case "consume-hold" ->
                    consumeOnce(ch, true);
                case "inspect" -> inspect(ch);
                default -> usage();
            }
        }
    }
}
```

### 14.4 What the Lab Does NOT Automatically Prove

- **Not a load test or full HA client:** the Java app connects to `qq1` via its host-mapped port and does not fail over to `qq2`/`qq3` if `qq1` stops.
- **Does not prove safety for all in-flight messages:** only publisher-confirmed events meet safety guarantees; `UNKNOWN` publishes require outbox reconciliation/retry with the same event ID.
- **No transactional outbox:** the demo publishes an already chosen event ID rather than binding it atomically to a publisher DB transaction.
- **Local H2 on a laptop** illustrates deduplication only, not a multi-node production database.
- **No real retry scheduler/backoff:** code fetches one delivery per invocation and NACK-requeues once on DB errors.
- **No quorum at-least-once DLX:** the quorum source forwards dead letters to a classic DLQ using default semantics; if DLX/binding/target fails, dead letters risk loss. Production needing stronger guarantees must check `dead-letter-strategy=at-least-once` and `overflow=reject-publish`.
- **No pre-executed Maven/Java log assumed:** compile, run, and observe directly in your own test environment.
- **Do not treat the source queue as an archive:** after consumer ACK, `Ready=0` is expected even if replica files remain on disk.

## 15. Java Lab Walkthrough, Expectations, and Verification

### 15.1 Setup After the 3-Node Cluster Forms

Run from the `quorum-majority-lab` Maven directory:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args=setup

docker exec lab-qq008-1 \
  rabbitmq-queues quorum_status --vhost / \
  lab.quorum.008.orders.q
```

If the queue already exists with mismatched x-arguments (e.g., created in UI **missing DLX arguments**), the program hits `406 PRECONDITION_FAILED`. Never delete production queues; pick a fresh test vhost/name or ensure matching topology declarations first.

### 15.2 Confirmed Publish While 3/3 Healthy

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args="publish evt-qq008-001 order-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args=inspect
```

Expected:

```text
PUBLISH CONFIRMED eventId=evt-qq008-001
lab.quorum.008.orders.q Ready=1
```

If other backlog or consumers exist, `Ready` need not equal 1. Confirm ACK means broker acceptance per quorum semantics, **not** that a business job was created.

### 15.3 Deduplication After DB COMMIT

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args=consume-once
```

Expected:

```text
DELIVERY messageId=evt-qq008-001 redelivered=false
DB COMMIT/dedupe OK, business effect new=true
CONSUMER ACK after DB commit.
```

Republish **the same event ID and order ID** and consume again:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args="publish evt-qq008-001 order-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args=consume-once
```

Expect `business effect new=false`; H2 still holds **one** business job for `evt-qq008-001`.

### 15.4 Crash After COMMIT Before ACK

To demonstrate redelivery from consumer crash (without breaking the broker):

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args="publish evt-qq008-hold-001 order-hold-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args=consume-hold
```

Once the console prints:

```text
DB COMMIT/dedupe OK, business effect new=true
AFTER DB COMMIT, BEFORE RabbitMQ ACK.
Ctrl+C now for crash simulation; or press Enter to ACK.
```

**Press Ctrl+C** while the program waits instead of Enter. Once the broker detects the closed connection/channel, the unACKed delivery returns to Ready; consume again:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args=consume-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args=inspect
```

Expect `redelivered=true` and `business effect new=false`; no second job appears. Under non-interactive terminals, `System.in.read()` may throw before ACK—which similarly forces redelivery, though verify Ready/Unacked explicitly.

### 15.5 Confirmed Message Survives One Failure

Send another event and **do not consume it immediately**:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args="publish evt-qq008-survive-001 order-survive-001"
```

Verify `PUBLISH CONFIRMED`. Then run `docker stop lab-qq008-3` while both other nodes stay healthy, check `quorum_status`, and once stable run `consume-once` to verify delivery processing. **Never** expect a specific consumption outcome while the whole cluster lacks quorum; consume only after verifying majority.

### 15.6 At 1/3 Remaining, Never Equate Publish Timeout to "Message Does Not Exist"

If after stopping `qq3` and `qq2` you try publishing `evt-qq008-uncertain-001`:

- Java may miss the confirm before timeout, get a NACK, or hit a connection/channel error.
- That proves **inability to confirm** that publish, **not** that the queue failed to commit the event.
- Never mint `evt-qq008-uncertain-002` for **the same logical event** on recovery retry.
- Once majority returns, verify `eventId` across inbox/broker/outbox and retry with the **stable `eventId`**; consumer idempotency stops duplicate side effects.

**To keep the lab safe and avoid hangs:** attempting a publish while quorum is unavailable is optional. Inspecting `quorum_status` and node logs already suffices to demonstrate the difference between node alive and queue unavailable.

### 15.7 Windows PowerShell Commands

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.QuorumMajorityLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.QuorumMajorityLab" "-Dexec.args=publish evt-qq008-001 order-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.QuorumMajorityLab" "-Dexec.args=consume-once"

mvn -q compile exec:java "-Dexec.mainClass=demo.QuorumMajorityLab" "-Dexec.args=inspect"

docker exec lab-qq008-1 rabbitmq-queues quorum_status --vhost / lab.quorum.008.orders.q
```

Do not use Bash `\` line continuations in PowerShell; keep each command on a single line. Lab AMQP defaults to `lab/labpass` on `127.0.0.1:5678`; production must inject credentials via environment/secret stores, never sample passwords.

### 15.8 Sign-Off Matrix

| Scenario | Raft majority | Publisher outcome | Consumer/DB outcome | What it proves |
|---|---|---|---|---|
| 3/3 healthy | Yes | CONFIRMED | Not yet consumed | Broker accepted; does not claim business done. |
| Stop 1 member | 2/3 remains | Can confirm after election | Can continue | One failure tolerated while two members communicate. |
| Stop 2 members | **1/3 insufficient** | Cannot ensure normal confirms | Deliveries may stall | Nodes/disks exist yet queue is unavailable. |
| Restart 1 member | 2/3 | Recovers after election | Can continue | No queue deletion needed to regain majority. |
| Restart all 3 | Yes | Normal | Business effects continue | Replicas catch up to leader. |
| Consumer crashes after COMMIT | Raft stays healthy | Event already confirmed | Redelivery deduped → ACK | At-least-once does not mean double business effect. |
| Publish timeout | Varies by failure window | UNKNOWN | Reconcile post-recovery | Cannot assume message was lost. |

## 16. Spring AMQP: Quorum Declaration and Failover Handling

Spring AMQP supplies `QueueBuilder`, `RabbitTemplate`, and listener containers. Yet **quorum majority does not do the application's work for publishers or consumers**: confirms, properly timed manual ACKs, and idempotent DB writes remain required.

### 16.1 Topology and Listener Factory

Use a **dedicated queue name** `lab.quorum.008.spring.q` so you do not redeclare the Java lab queue with differing x-arguments:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class QuorumSpringConfiguration {

    @Bean
    Queue springQuorumQueue() {
        return QueueBuilder
                .durable("lab.quorum.008.spring.q")
                .quorum()
                .build();
    }

    @Bean("quorumManualFactory")
    SimpleRabbitListenerContainerFactory consumerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory f =
                new SimpleRabbitListenerContainerFactory();

        f.setConnectionFactory(connectionFactory);
        f.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        f.setPrefetchCount(10);
        f.setConcurrentConsumers(2);
        return f;
    }
}
```

**Note:** default quorum queue group size is typically 3 if the cluster permits; additional queue arguments can be supplied at **initial creation**, while still verifying actual member placement. `prefetch=10` and `concurrency=2` are lab numbers; size them against DB/CPU/memory and recovery needs. Never configure **global QoS prefetch** on quorum queues; use per-consumer prefetch.

### 16.2 Listener Using a Transactional Service and Manual ACK

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

@Component
class QuorumOrderListener {

    private final OrderEventDecoder decoder;
    private final OrderInboxService service;

    QuorumOrderListener(
            OrderEventDecoder decoder,
            OrderInboxService service) {

        this.decoder = decoder;
        this.service = service;
    }

    @RabbitListener(
        queues="lab.quorum.008.spring.q",
        containerFactory="quorumManualFactory")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag =
                message.getMessageProperties().getDeliveryTag();

        try {
            OrderEvent event = decoder.validate(
                    message.getBody(),
                    message.getMessageProperties().getMessageId());

            // @Transactional lives on a SEPARATE BEAN:
            // inserts inbox + updates business in ONE DB transaction.
            service.processOnce(event);

            // DB COMMIT succeeded prior to basicAck.
            channel.basicAck(tag, false);

        } catch (PermanentOrderException bad) {
            // Requires DLX/quarantine topology to retain message.
            channel.basicReject(tag, false);

        } catch (DataAccessException transientDb) {
            // DEMO: single requeue; production needs
            // bounded retry/backoff/circuit breaker.
            channel.basicNack(tag, false, true);
        }
    }
}
```

`OrderEventDecoder`, `OrderEvent`, `OrderInboxService`, and `PermanentOrderException` are **application types to define**. This is a skeleton rather than a standalone Spring Boot project. Notably, since the Spring demo queue **declares no DLX**, `basicReject(tag,false)` will **drop the message**; provision DLX/DLQ via policies or queue arguments before rejecting permanently in production.

**Never place `@Transactional` on a self-invoked `this.processOnce()` assuming a Spring proxy wraps it.** Call a **separate service bean** backed by a proper transaction manager so COMMIT completes before the listener ACKs. Since DB commit/ACK outcome stays ambiguous across network resets, deduplication remains mandatory.

### 16.3 Publisher Confirms with `CorrelationData`

```java
import java.util.concurrent.TimeUnit;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

CachingConnectionFactory cf = new CachingConnectionFactory(
        "127.0.0.1", 5678);
cf.setUsername("lab");
cf.setPassword("labpass");
cf.setPublisherConfirmType(
        CachingConnectionFactory.ConfirmType.CORRELATED);
cf.setPublisherReturns(true);

RabbitTemplate template = new RabbitTemplate(cf);
template.setMandatory(true);

String eventId = "evt-spring-008-001";
CorrelationData correlation = new CorrelationData(eventId);

template.convertAndSend(
        "",
        "lab.quorum.008.spring.q",
        "{\"eventId\":\"evt-spring-008-001\"}",
        message -> {
            message.getMessageProperties()
                    .setMessageId(eventId);
            message.getMessageProperties()
                    .setDeliveryMode(
                        MessageDeliveryMode.PERSISTENT);
            return message;
        },
        correlation);

try {
    CorrelationData.Confirm confirm =
            correlation.getFuture().get(
                5, TimeUnit.SECONDS);

    if (confirm.isAck()
            && correlation.getReturned() == null) {
        System.out.println("BROKER CONFIRMED " + eventId);
    } else {
        System.err.println(
                "NACK or unroutable: " + eventId);
    }

} catch (Exception timeoutOrDisconnected) {
    // Cannot prove broker didn't commit: UNKNOWN.
    System.err.println(
            "UNKNOWN publish outcome: " + eventId);
}
```

This is an **illustrative API snippet** for Spring config/application code, not a full class. Production requires timeouts, error classification, bounded outstanding confirms, connection recovery, TLS/secrets, and a publisher outbox whenever events originate from DB transactions. `CorrelationData.getReturned()` catches mandatory returns; never treat a bare confirm ACK as proof of successful routing.

### 16.4 Connection Recovery Does Not Recover Truth About Outstanding Publishes

If a connection drops mid-confirm, the Spring/RabbitMQ client can establish a new connection/channel, yet **cannot tell** solely from reconnecting whether the prior publish majority-committed. Keep a stable event ID and payload, mark `UNKNOWN`, and perform idempotent retries.

**Do not confuse Spring `AcknowledgeMode.AUTO` with RabbitMQ `autoAck=true`:** Spring `AUTO` normally settles after the listener method returns cleanly, whereas Java Client `autoAck=true` settles immediately on delivery before DB commit.

## 17. Monitoring, SLOs, and Alerts When Approaching Quorum Loss

### 17.1 Recommended Metrics

| Metric / signal | Purpose |
|---|---|
| `queue_quorum_member_count` | Total configured voting members of **each queue**. |
| `queue_quorum_online_members` | Currently available/reachable members. |
| `queue_has_quorum` / `queue_leader_known` | Ability to serve operations requiring consensus. |
| `queue_leader_elections_total` | Leader churn rate. |
| `queue_replica_lag` | Slow followers, catch-up backlog, disk/net load. |
| `publisher_confirm_ack_total` / `nack_total` | Rate of broker confirmations or refusals. |
| `publisher_confirm_unknown_total` | Timeouts / outstanding publishes with uncertain outcome. |
| `publisher_confirm_latency_seconds` | Replication / quorum confirmation latency. |
| `consumer_redelivery_total` | Failover/crash/requeue rate and duplicate risk. |
| `consumer_ack_latency_seconds` | Time from delivery to DB commit + ACK. |
| `business_inbox_duplicate_suppressed_total` | Duplicate side effects stopped by consumer inbox. |
| `queue_messages_ready` / `unacked` | Backlog; does not substitute for quorum health. |
| `node_disk_alarm` / `node_memory_alarm` | Majority intact yet publishers flow-controlled/blocked. |
| `queue_quorum_critical_nodes` | Nodes whose removal would break queue majority. |
| `quorum_dlx_pending_total` | With at-least-once dead-lettering, pending transfers held on source. |

**These metric names are recommendations for dashboards and app exporters**, not claims that RabbitMQ ships every series identically out of the box. Verify exact names exposed by your Prometheus/Management plugin version and derive queue-health metrics from `quorum_status` if needed. Never use `eventId` as a Prometheus label due to high cardinality.

### 17.2 Split Alerts into Two Severities

- **Degraded / quorum-critical:** 3-member queue down to 2 online; still serving yet **cannot survive another failure**. Alert and freeze rolling restarts.
- **Unavailable / quorum lost:** online/reachable members drop below quorum or leader stays unresponsive. Page for critical outage and launch member/network recovery runbooks.
- **Rising confirm `UNKNOWN` while queue retains quorum:** likely network/client routing/disk pressure rather than Raft consensus itself.
- **Consumer redelivery spike after election:** not automatically a business duplicate if inbox works, yet warrants checking capacity and reconciliation.
- **Disk/free alarms:** can stop queue serviceability even with full majority; alert in parallel.

### 17.3 SLOs: Measure from the Application, Not Queue Metrics Alone

An SLO for `order.created` should cover:

1. Producer DB event commit → publisher confirm ACK latency.
2. Publisher `UNKNOWN`/NACK fraction over time.
3. Queue delivery / consumer ACK latency through elections/failovers.
4. Consumer DB transaction success rate and duplicate suppression.
5. Total end-to-end **business order accepted/processed** latency.
6. Alerts on oldest Ready/Unacked age and pending outbox age.

**Data persisting does not mean SLOs are met.** A queue keeping every byte safe while staying unavailable for 30 minutes still breaks workflows; track both **safety** and **availability/recovery time**.

### 17.4 Readiness Gates for Automation

A deployment controller must never see **cluster 3/3 Running** and stop two nodes concurrently based solely on node checks. A proper readiness gate checks:

- Every critical quorum queue retains a healthy majority.
- The node about to stop is **not quorum-critical** at preflight.
- Member placement and AZ distribution retain safety margin.
- Queue leaders/online members stabilized after the prior restart.
- Disk/RAM alarms are clear so the cluster is not fragile.
- Khepri metadata/cluster checks align with the running version.
- Producer confirms and consumer delivery rates have recovered.

**No check eliminates races completely**: conditions can shift right after preflight, so maintenance requires continuous health monitoring and rollback plans.

## 18. Quick Troubleshooting Matrix

| Symptom | Possible cause | Investigation / action |
|---|---|---|
| `rabbitmq-diagnostics ping` succeeds yet queue won't publish | Node alive yet queue lost leader/majority, or disk alarm active. | `quorum_status`, partition logs, disk alarms; never equate TCP health with queue health. |
| 3-member queue has 1 online yet WAL files remain | Minority disk persistence lacks 2/3 quorum. | Restore original member/network; never force-promote. |
| 5-node cluster has 4 Running yet queue unavailable | Queue has only 3 members; 2 of its members are offline. | Check per-queue member placement; stop counting cluster nodes. |
| 3-member queue lost a follower yet confirms continue | 2/3 majority remains active. | Alert quorum-critical; restore follower before next maintenance. |
| Stop leader, client confirm latency spikes briefly | Raft election + routing to new leader. | Retry/backoff, publisher confirms, measure election duration. |
| Publish confirm times out yet consumer later receives event | Confirm reply lost after majority commit. | Mark `UNKNOWN`; keep stable event ID / inbox dedupe. |
| Producer retry with new ID causes double side effect | Failed to keep logical event ID across retry. | Producer outbox/stable ID, consumer unique inbox. |
| Consumer sent ACK yet still receives redelivery after failover | ACK lost or unsettled before leadership change. | ACK after DB COMMIT, idempotent consumer; never use delivery tag as ID. |
| Minority node still shows working Management UI | Management plugin runs while Raft queue is unavailable. | Verify `quorum_status` from multiple nodes and app confirmations. |
| 1+1+1 partition stops both sides | Neither side reaches majority=2 in a 3-member group. | Restore inter-node connectivity; never force three leaders. |
| 3/3 Running yet publishers blocked | Disk/memory alarms, flow control, queue limits, latency. | Resource metrics, alarms, confirms, bindings. |
| Queue `Ready=0` yet business work unfinished | Messages Unacked, dead-lettered, unconfirmed, or ACKed early. | Reconcile DB/outbox/Unacked/DLQ instead of just Ready. |
| `rabbitmq-queues quorum_status` times out | Partition, metadata outage, heavy load, CLI routing. | Check logs/`cluster_status` from another member; never delete queue. |
| Stopping second node triggers outage in multi-node cluster | Stopped a quorum-critical member while group was at 2/3. | Readiness gates and sequential maintenance. |
| Sixth node joins cluster yet queue stays 3 members | Membership does not auto-grow. | Use supported member management/CMR **while quorum holds**. |
| `add_member` fails to rescue queue without majority | Membership changes also require consensus. | Recover original voting member or execute supported DR. |
| Queue exists as `classic`; redeclare quorum errors `406` | Immutable queue type / equivalence check. | Create new queue/migration; never delete production queue casually. |
| Default quorum size=3 on single-node lab | Queue lacks three real members across three nodes. | Build multi-node cluster first; verify `quorum_status`. |
| Docker restart wipes data | Ephemeral volumes, `down -v`, or changed hostname/nodename. | Inspect persistent volumes and node identity; avoid `-v`. |
| Deleted queue still has segment files on disk | Compaction/cleanup lags behind metadata removal. | Never assume "recoverable data"; consult backup/retention docs. |
| Dead letters lost while DLX target down | At-most-once DLX, broken binding/target, or missing policy. | Check DLX, quorum at-least-once prerequisites, target capacity. |
| `delivery_limit` climbs after consumer crashes | Quorum poison protection bounds failed deliveries. | Inspect RabbitMQ version, prefetch, and `x-death`; payload may not be corrupt. |
| 4.3 keeps NACK-requeueing without `delivery-limit` rising | 4.3 changed failed-delivery counting for `basic.nack(requeue=true)`. | Bounded app retries; distinguish `basic.reject` and native delayed retries. |
| Force recovery from 1/3 replica loses confirmed messages | Minority replica can lack recent committed log/ACKs. | Avoid force recovery; restore quorum first or run DR loss review. |
| Confirm ACK received yet consumer misses message during outage | Data safety does not mean current queue availability. | Restore quorum; then inspect delivery and consumer health. |
| Quorum healthy yet external API fails | Broker does not govern downstream DBs/APIs. | Circuit breakers, inbox/outbox, downstream SLOs. |

### 18.1 Decision Flow: "Data Exists" vs. "Can Still Serve?"

```mermaid
flowchart TD
    A["Replica files exist on disk"] --> B{"Raft queue majority reachable?"}
    B -->|"No"| C["Data fragments remain\nyet queue is UNAVAILABLE"]
    C --> D["Restore members/network\nor DR if permanently lost"]
    B -->|"Yes"| E{"Leader elected and resources healthy?"}
    E -->|"No"| F["Temporary election delay\nor disk/memory/routing issue"]
    E -->|"Yes"| G["Queue can SERVE operations"]
    G --> H{"Publisher confirm ACK?"}
    H -->|"No / timeout"| I["Outcome UNKNOWN\nstable ID + reconciliation"]
    H -->|"Yes"| J["Broker confirmed\nconsumer still must process"]
    J --> K["DB COMMIT, consumer ACK\nidempotent redelivery"]
```

## 19. Applied Exercises and PASS Criteria

### Exercise A — Majority Math

Compute quorum and maximum tolerated member failures keeping the queue available for `N=1,2,3,4,5,7`. Explain why a 4-member group cannot survive two failures.

**PASS:** matches `floor(N/2)+1` and the 3/5/7 table accurately without arguing "more replicas are always better."

### Exercise B — Five-Node Cluster, Three-Member Queue

Cluster nodes A,B,C,D,E are all `Running`. `orders.q` has members A,B,C; B and C lose connectivity, leaving A,D,E `Running`. `reports.q` has members A,D,E, all reachable to each other.

1. Which queue is available?
2. Why is cluster `Running=3/5` insufficient to draw conclusions?
3. If C reconnects with A, what changes?
4. Which CLI commands should be used?

**PASS:** identifies `orders.q` lacking majority and `reports.q` at 3/3; verifies per-queue membership.

### Exercise C — 2+1 Partition

A three-member queue has its initial leader on the single-member side while both followers reach each other.

1. Which side can elect a new leader?
2. Is there a brief availability gap during election?
3. Can the minority side continue delivering because it holds disk files?
4. Should an in-flight publish timeout be treated as definitely lost?
5. When the network heals, what must the minority member do?

**PASS:** majority side elects leader, temporary gap exists, minority does not serve, idempotent retries and catch-up apply.

### Exercise D — 1+1+1: All Three Disks Intact

Every node process is `Running` with Raft files on disk, yet no peer reaches any other node.

1. Is there quorum?
2. Why not let all three nodes become leaders?
3. What is the safe recovery path?
4. What do process/TCP health checks prove vs. fail to prove?

**PASS:** no majority, never self-promote, restore networking and check `quorum_status`.

### Exercise E — Publisher Confirm ACK Received Yet Consumer Has Not Processed

Publisher gets `basic.ack` for E1, then two members fail before any consumer pulls it.

1. Can E1 still be protected yet temporarily unservable?
2. Once enough members return, what happens at the consumer?
3. Why can't publisher confirm ACK set business status `PROCESSED`?
4. What happens to the guarantee if majority is permanently destroyed?

**PASS:** distinguishes data safety, availability, and business processing while stating the fault-model boundary.

### Exercise F — Lost Confirm and Duplicate

Publisher sends E2; broker majority-commits yet TCP resets before the publisher receives the confirm. Producer retries E2 under a new ID; consumer creates two business jobs.

1. Where is the primary design flaw?
2. How should the producer's event ID contract be fixed?
3. What primary key should the consumer inbox have?
4. How are duplicates caught when `redelivered=false` on the second publish?

**PASS:** preserves the same logical event ID across retries and deduplicates in DB without relying on `deliveryTag`/`redelivered`.

### Exercise G — Consumer ACK Lost

Consumer commits E3 to DB then dies before ACKing; the message redelivers after an election.

1. Did RabbitMQ lose E3?
2. Why must consumers ACK after COMMIT?
3. Can the redelivery reuse the first delivery's tag?
4. Write pseudocode for an event-ID inbox transaction.

**PASS:** explains at-least-once delivery, atomic inbox+effect transaction, and ACKing the new delivery after deduplication.

### Exercise H — Stopping a Second Node at 2/3

A rolling upgrade pipeline sees healthy cluster status and prepares to stop `qq2`, unaware `qq3` remained offline after an earlier step.

1. Which guardrail step is missing?
2. Which health command catches quorum-critical state?
3. Once `qq3` returns, what must be verified before continuing?
4. Why not run two node-upgrade jobs in parallel?

**PASS:** waits for 3/3 healthy and follower catch-up; requires per-queue and quorum-critical preflight checks.

### Exercise I — Data Remains Yet Quorum Cannot Recover

Two out of three members suffer permanent disk destruction; the lone surviving node holds a local volume.

1. Can you prove it retains all confirmed data?
2. Can you safely `add_member` two blank nodes immediately to restore service?
3. Which sources support DR/reconciliation?
4. When might force-delete/recreate be considered?
5. Outline approvals, auditing, and outbox replay.

**PASS:** never promises zero loss from a minority replica; treats destructive actions strictly as last resort.

### Exercise J — Building a Safe Lab

Deploy a **fresh** three-node Compose cluster and a 3-member quorum queue, then run:

- 3/3: publisher confirm and consume one message.
- 2/3: stop one follower, inspect `quorum_status`, and confirm once stable.
- 1/3: **lab-only** stop second member; contrast node ping against queue unavailability.
- Restore: start the second member then the last, verifying catch-up.
- Cross-check H2 inbox state against broker Ready/Unacked.

**PASS:** restores operations **without purging, deleting, or resetting nodes**, clearly explaining data existence vs. availability.

### Exercise K — DR on a Business-Critical Queue

A payment event was publisher-confirmed yet the queue lost majority while the external payment provider API reports `UNKNOWN`.

Design the handling sequence:

1. Restore quorum/network/broker metadata.
2. Never generate a fresh payment event ID merely because RabbitMQ went down.
3. Reconcile producer outbox/confirmed events and consumer inbox.
4. Query the provider using the idempotency key.
5. Decide retry/compensation/manual escalation per business contract.

**PASS:** combines Raft safety with **business idempotency/reconciliation** rather than assuming broker quorum alone prevents double charges.

### Acceptance Report Template

```text
Timestamp:
RabbitMQ version (4.2 / 4.3 / 4.4 / other):
Cluster nodes / running nodes:
Vhost and quorum queue:
Configured queue members + leader:
Members reachable before / after:
Required majority:
Raft leader election/logs:
Publisher eventId / messageId:
Publisher confirm ACK / NACK / UNKNOWN:
Consumer delivery/ACK/redelivered:
Business DB COMMIT / inbox marker:
Ready / Unacked / DLQ:
Disk/RAM alarms:
Quorum-critical check:
Simulated node/network failure:
Where local Raft files remained:
Queue actually available? evidence:
Recovery: catch-up/election duration:
Replay/duplicate reconciliation:
Any destructive actions? (must be none in lab):
PASS / FAIL / uncertainty:
```

## 20. Knowledge Self-Check

1. What is the majority of a three-member quorum queue?
2. What is the majority of five members?
3. Can two members survive one node fault and keep serving?
4. Can four members survive two failures?
5. How many votes does a seven-member group need to operate?
6. Is majority computed from cluster nodes or from the queue's own voting members?
7. Does a 7-node cluster guarantee every quorum queue has 7 replicas?
8. Why can a queue with Raft log files on disk still be unavailable?
9. Do WAL/snapshot files prove every entry inside them was committed?
10. Can a lagging follower promote itself to leader without majority?
11. Why does Raft forbid a minority branch from continuing writes?
12. In a 2+1 partition of a 3-member group, which side can elect a leader?
13. In a 1+1+1 partition of a 3-member group, does any side have quorum?
14. Does losing a follower at 2/3 always mean zero latency impact?
15. When the leader dies while 2 followers stay up, what happens?
16. What does a publisher confirm ACK certify?
17. Does a publisher confirm timeout prove the message never entered the queue?
18. Do `NACK` and `UNKNOWN` publish outcomes differ?
19. Why must publish retries keep the original event ID?
20. Can an Unacked consumer delivery redeliver across leader failover?
21. Can a delivery tag act as an idempotency key across channels?
22. Does `redelivered=false` prove the producer never sent a duplicate?
23. What happens if DB commits yet consumer ACK is lost?
24. How must the consumer inbox relate transactionally to business effects?
25. Does an up RabbitMQ TCP connection guarantee the queue has quorum?
26. Does a healthy Management UI node prove the quorum queue is serving?
27. Is `cluster_status` sufficient to verify majority for every queue?
28. Which CLI displays leader and members of a quorum queue?
29. Which CLI warns if stopping a node is quorum-critical?
30. Why not stop a second node when a 3-member queue sits at 2/3?
31. Does adding a cluster node automatically grow member counts of all queues?
32. Can `add_member` bypass recovery once majority is already lost?
33. Should `rabbitmqctl reset` be run on a member holding data during an outage?
34. Is a quorum queue a backup or immutable archive?
35. Why does force recovery from a minority replica risk losing confirmed data?
36. Can disk alarms halt queue serviceability even when majority holds?
37. Does RabbitMQ 4.3 still use legacy Mnesia partition handling strategies?
38. Does RabbitMQ 4.3 cluster metadata use Khepri?
39. What is the common default quorum group size?
40. Does adding a fourth member to a group of three raise tolerated failures to two?
41. Why is placement across AZs/hosts critical?
42. Does a publisher confirm prove the consumer committed its DB?
43. Is consumer ACK atomic with a database COMMIT?
44. Does a quorum queue guarantee at-least-once dead-lettering to a DLQ by default?
45. When does quorum at-least-once DLX improve safety, and can it produce duplicates?
46. Can lost quorum majority be "fixed" merely by raising client timeouts forever?
47. Does `Ready=0` prove all business effects completed?
48. After a leadership change, what must returning followers do?
49. When does data exist yet ability to serve does not?
50. What is the single most critical safety rule during majority loss?

**Answer hints:** (1) 2. (2) 3. (3) No. (4) No, majority 3/4. (5) 4. (6) Queue members. (7) No. (8) Lacks majority/leader or resource limits. (9) No, may contain uncommitted entries. (10) No. (11) To prevent conflicting committed histories. (12) Two-member side. (13) No. (14) No, replication/network/elections can add latency. (15) New leader elected across majority after a brief pause. (16) Broker Raft confirmed the publish per semantics. (17) No, `UNKNOWN`. (18) Yes. (19) Deduplicate same logical event. (20) Yes. (21) No, channel-scoped tag. (22) No. (23) Redelivery, requiring idempotency. (24) Same DB transaction. (25) No. (26) No. (27) No. (28) `rabbitmq-queues quorum_status`. (29) `rabbitmq-diagnostics check_if_node_is_quorum_critical` or `rabbitmq-queues check_if_node_is_quorum_critical` depending on version. (30) Drops to 1/3, losing quorum. (31) No, unless member management/reconciliation is enabled. (32) No, membership changes require quorum. (33) No. (34) No. (35) May lack recent committed state. (36) Yes. (37) No, removed in 4.3. (38) Yes. (39) 3. (40) No. (41) Prevents one failure domain from wiping out multiple members. (42) No. (43) No. (44) Not by default. (45) Quorum source + strategy/overflow prerequisites; duplicates remain possible. (46) No. (47) No. (48) Catch up with leader/committed log. (49) When local disks remain without reachable majority/leader. (50) Restore members/network and protect original data; never force-promote/delete/reset a minority replica.

## 21. References

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — Raft, majority, safety/availability, leader election, membership, replica placement, publisher confirms, poison/delayed retries.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions) — partition impacts, minority/majority behavior, Khepri changes, and partition handling since RabbitMQ 4.3.
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering) — node identities, inter-node connectivity, Erlang cookie, cluster joining, and caveats.
- [RabbitMQ — Clustering and Khepri](https://www.rabbitmq.com/docs/metadata-store/clustering) — Raft metadata store and manual cluster joining since RabbitMQ 4.1.
- [RabbitMQ — Reliability and Data Safety](https://www.rabbitmq.com/docs/reliability) — message loss/failure model and queue replication.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — publish confirms vs. consumer ACKs, redelivery, and unknown outcomes.
- [RabbitMQ — Rabbitmq-Queues CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8) — `quorum_status`, `add_member`/`delete_member`, quorum-critical health checks.
- [RabbitMQ — Rabbitmqctl CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8) — `list_queues`, `list_unresponsive_queues`, cluster/node commands.
- [RabbitMQ — Rabbitmq-Diagnostics CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8) — `cluster_status` and health checks.
- [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade) — rolling upgrades, node sequencing, and safety checks.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — broker metrics, alarms, operational visibility.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — at-most-once vs. quorum at-least-once dead-letter safety.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — publishing, confirms, manual ACK/NACK, channel recovery.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — Quorum `QueueBuilder`, listener modes, correlated publisher confirms.
- [Raft — The Raft Consensus Algorithm](https://raft.github.io/) — replicated log, election, and consensus model.
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — guarding DB effects against redeliveries.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox) — preserving logical events when publish outcomes are `UNKNOWN`.

> **Takeaway:** **A quorum queue can retain data on disk yet lose its ability to serve whenever it loses a majority of that queue's own voting members.** Three replicas need **two** reachable members to elect a leader and commit; a one-member minority cannot self-serve without risking consistency. Publisher confirms identify broker-confirmed operations, yet timeouts remain **`UNKNOWN`**; consumers can redeliver across failovers, requiring ACKs after DB COMMIT and idempotency. Upon majority loss, **restore members/network and protect original disks/logs** first—never reset, delete, or copy minority data to force a leader. Assess DR or destructive recovery only if majority **cannot** recover and data-loss risks are approved.
