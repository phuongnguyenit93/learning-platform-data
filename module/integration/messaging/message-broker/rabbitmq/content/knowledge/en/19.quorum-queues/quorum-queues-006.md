# Publisher Confirms in Relation to Data Replication in RabbitMQ Quorum Queues

In an asynchronous messaging system, a publisher calling `basicPublish` successfully **does not mean** the data has been safely stored by RabbitMQ. Bytes written to a TCP socket might not have reached the broker yet; a leader might have received a message without replicating it to replicas in time; or the message may already be safe in the queue while **the publisher fails to receive the confirm** due to a lost connection. These distinctions matter especially for a **quorum queue**, which uses a consensus mechanism to replicate and maintain state across RabbitMQ nodes.

This lesson belongs to the **Quorum queue** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module: building asynchronous messaging systems using exchanges, queues, bindings, routing, and Java/Spring AMQP; combining publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations. The direct topic is **"Publisher confirms in relation to data replication"**: when a message is confirmed, how quorum reaches consensus, what happens when a leader/follower dies or the network partitions, and how the application must handle `ACK`, `NACK`, or `UNKNOWN` confirms.

> **Key takeaway:** For a message routed to a **quorum queue**, RabbitMQ issues a successful publisher confirm only once the message has been **replicated to and confirmed by a quorum (majority) of the queue's members**, becoming safe data under the quorum queue's failure model. A confirm does **not** mean every replica has caught up, the consumer has processed the business logic, or catastrophic data-destroying conditions are guarded against. When the publisher receives no confirm, the outcome may be **unknown**—never conclude on your own that the message never entered the queue.

## 1. Objectives and Shared Terminology

After this lesson, the reader will be able to:

1. Explain **leader, follower, Raft log, commit, and majority/quorum** at the individual quorum queue level.
2. Describe the **publisher confirm ACK** milestone relative to **leader receipt, replica log writes, and majority confirmation**.
3. Distinguish publisher `basic.ack`/`basic.nack`, consumer `basic.ack`/`basic.nack`, `basic.return`, and application ACK.
4. Calculate quorum for 3/5/7-member groups and explain the **data safety vs. availability trade-off upon losing majority**.
5. Analyze failure windows: leader death **before/after** commit, lost confirms over the network, lagging followers, or partitions.
6. Use Java client/Spring AMQP to publish with **confirms**, detect **unroutable** messages, preserve a **stable event ID**, and continue with outbox/idempotency when the outcome is unknown.
7. Monitor confirm latency, replication/quorum health, and flow control, and execute chaos tests **only in an isolated lab**.

### Terminology Table

| Term | Meaning in this lesson |
| --- | --- |
| **Quorum queue** | A RabbitMQ queue replicated via a Raft-based consensus algorithm, with a leader and members |
| **Member/replica** | A copy of the queue on a RabbitMQ node; **not** a consumer |
| **Leader** | The member coordinating queue operations and replication/commits |
| **Follower** | A member receiving Raft log entries and participating in quorum |
| **Group size** | The configured number of members for **that queue** (e.g., 3), not necessarily equal to total cluster nodes |
| **Majority/quorum** | Minimum votes/replicas required for queue consensus: \(\lfloor n/2\rfloor+1\) |
| **Commit** | A log operation confirmed by a majority under consensus; preserved across failovers under Raft assumptions |
| **Publisher confirm** | Broker response sent **to the publishing channel** for one or more publish sequence numbers |
| **Consumer acknowledgement** | Consumer confirming a **delivery on the consuming channel**, independent of publisher confirms |
| **Unknown publish outcome** | Client receives no definitive ACK/NACK conclusion due to timeout, disconnect, or failover |

**Scope limit:** the semantics here apply to **RabbitMQ AMQP 0-9-1 publisher confirms** and quorum queues. Certain policies, CLI fields, retry/delivery-limit features, and metrics vary across RabbitMQ versions; check your running version during deployment.

## 2. Across Which Nodes Does a Quorum Queue Replicate?

Suppose a cluster has three RabbitMQ nodes: `rabbit@a`, `rabbit@b`, `rabbit@c`. Queue `orders.critical` is declared as a **quorum queue** with three members, one member on each node:

```mermaid
flowchart TB
    P["Order Publisher"] -->|"AMQP basic.publish"| EX["orders.events<br/>direct exchange"]
    EX -->|"order.created"| L["rabbit@a<br/>orders.critical LEADER<br/>Raft log"]
    L -->|"replicate log entry"| F1["rabbit@b<br/>FOLLOWER"]
    L -->|"replicate log entry"| F2["rabbit@c<br/>FOLLOWER"]
    F1 -->|"replication ACK"| L
    F2 -->|"replication ACK"| L
    L -->|"quorum committed → publisher confirm"| P
```

**A quorum queue is not three independent queues.** It is **one logical queue** stored across multiple members to survive node failures. The exchange decides routing to the logical queue; RabbitMQ automatically handles leader election, replication, and follower membership. Publishers do not need to send the message three times and should **not** manually publish one copy to each node to "increase durability."

### 2.1. Queue Members Differ from Cluster Members

A RabbitMQ cluster may have **5 nodes**, while queue `orders.critical` has only **3 members**. Then that queue's quorum is still **2/3**, **not 3/5**. The two cluster nodes not holding a replica of that queue do not count toward that queue's majority.

Conversely, a queue with 5 members on a cluster of at least 5 nodes needs **3/5** to reach majority. Losing a node outside a queue's membership generally does not shrink that queue's quorum, though it can affect connections or other queues.

### 2.2. Members Do Not Auto-Scale Merely by Adding a Node

Adding a new RabbitMQ node to the cluster **does not automatically ensure** existing quorum queues gain a member on that node. Administrators must manage membership via version-supported procedures (such as `rabbitmq-queues add_member`, `grow`, `shrink`) or configured membership reconciliation mechanisms. **These are operational commands that change cluster data, not production exercises.**

### 2.3. Quorum Queues Require Durability

Quorum queues are durable and do not support standard exclusive/temporary queue models. When declared over AMQP 0-9-1, `x-queue-type=quorum` is a queue argument set at creation time; an existing classic queue cannot be converted to quorum simply by redeclaring or updating a policy.

RabbitMQ stores messages in a quorum queue on disk according to this queue type's semantics, even if an AMQP message is marked non-persistent. However, business systems should **explicitly publish persistent messages (`deliveryMode=2`)** for consistency when messages are routed to other queue types, dead-lettered to destination queues, or enter other processing paths.

## 3. How Big Is the Majority and How Many Faults Are Tolerated?

With \(n\) members:

\[
q=\left\lfloor \frac{n}{2} \right\rfloor+1
\]

Where \(q\) is the minimum number of members needed for a majority. The number of members that can be lost while retaining majority (provided remaining members can communicate and operate normally) is \(n-q\).

| Members of **one queue** | Required majority | Tolerated member failures | Model |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | Cannot tolerate losing the node holding the member |
| 2 | 2 | 0 | Losing one node breaks queue majority |
| 3 | 2 | 1 | Common HA configuration |
| 4 | 3 | 1 | Does not increase tolerated faults over 3 |
| 5 | 3 | 2 | Suitable when tolerating two member losses is needed |
| 6 | 4 | 2 | Does not increase tolerated faults over 5 |
| 7 | 4 | 3 | Trades off against substantially higher replication cost |

**Why choose odd numbers?** Going from 3 to 4 members still tolerates at most **1 member failure**, while increasing replication/storage overhead. Going to 5 tolerates **2 member failures**, at a higher cost. Odd numbers are not an "automatic HA talisman"; actual safety also depends on failure domains, disks, network latency, quorum availability, and operations.

### 3.1. Majority Does Not Mean "Every Replica"

In a three-member queue A/B/C, leader A and B have confirmed while C lags. Once **A+B form a majority**, the broker can confirm the publish; it **does not wait for C** to catch up before confirming. C is still synchronized by replication as it recovers/progresses.

This maintains better throughput than requiring **100% replica ACKs before every publish**, while allowing a new leader to be elected from the group holding committed entries under Raft safety rules.

### 3.2. When Majority Is Lost

If a three-member queue has only A active/reachable in a partition, A **cannot unilaterally commit a new log entry** under majority consensus, even if it still receives TCP traffic via a RabbitMQ node. The publisher will not receive a successful confirm for a message without quorum commit; publishing may **block, time out, or fail** depending on stage, version, and cluster state.

Quorum queues prefer **not confirming data without majority** over continuing to accept writes with split-brain risk. This is a fundamental **consistency/data safety vs. availability** trade-off.

## 4. Publish Flow from TCP to Quorum Publisher Confirm

Detailed path diagram for a 3-member queue:

```mermaid
sequenceDiagram
    participant P as Java publisher
    participant E as RabbitMQ exchange
    participant L as Leader A
    participant F1 as Follower B
    participant F2 as Follower C
    P->>P: channel.confirmSelect()
    P->>E: basic.publish(eventId=evt-42, persistent)
    E->>L: Route to orders.critical
    L->>L: Append/persist Raft log entry
    par Replicate to B
        L->>F1: Append log entry
        F1-->>L: Accepted/confirmed
    and Replicate to C
        L->>F2: Append log entry
        Note over F2: C may lag/not respond immediately
    end
    Note over L: Leader + B = 2/3 → quorum commit
    L-->>P: Publisher basic.ack(seqNo)
    Note over P: BROKER_CONFIRMED; not yet business completed
    L-->>P: No consumer ACK at this step
```

The diagram **does not assert a fixed RPC sequence across all versions**; the leader can batch/pipeline Raft entries, log writes/fsyncs, and confirms. The crucial semantic is that **quorum has accepted/confirmed the message before the broker sends the publisher ACK back to the client**.

### 4.1. Milestones That Must Not Be Equated

| Milestone | Event | What can the publisher conclude? |
| --- | --- | --- |
| A | Code calls `basicPublish` and the method returns | Publish entered the client/network path; **no broker guarantee yet** |
| B | Broker receives protocol frames | Broker saw the request; **not necessarily routed yet** |
| C | Exchange selects one/many queues | Target route exists; **not necessarily safe in queue** |
| D | Leader writes/accepts log entry | One copy on leader; **insufficient for quorum** |
| E | Majority of replicas accept/confirm Raft entry | Quorum commit/data-safe under queue semantics |
| F | Broker emits `basic.ack` publisher confirm | Broker confirmed the publish sequence succeeded |
| G | Client **actually receives** confirm ACK | App has `BROKER_CONFIRMED` proof for that publish |
| H | Consumer receives, processes, commits business state, and `basicAck`s delivery | Business progresses; **independent of publisher confirm** |

**A message can reach E/F without reaching G** if the client connection drops after commit; that is **`UNKNOWN` on the publisher side**. If the producer resends without keeping `eventId`, duplicate business effects can occur.

### 4.2. How Do Disk and fsync Relate?

Quorum queues use on-disk logs and consensus; RabbitMQ technical documentation describes a message as publisher-confirmed after being **written and fsynced on a quorum of nodes**. However, application developers should not guess timings of individual `fsync` calls or infer from a WAL log line that a specific publish was confirmed. The API contract observed by the publisher is **`basic.ack` confirm after quorum acceptance**, while lagging members, batching, segment compaction, and WAL flushing are managed by the broker.

This differs from requiring "written to disk on **all** replicas": majority suffices for confirm. It also differs from "written to leader RAM" or "TCP `send()` succeeded."

### 4.3. Confirmed Messages Can Still Leave the Queue for Valid Reasons

`BROKER_CONFIRMED` does not promise the message will **stay in the queue forever**. A message can:

- Be received by a consumer, **ACKed**, and removed by the broker after processing.
- Reach **message TTL**, be dead-lettered, or dropped per policy.
- Be evicted under configured queue length/overflow/delivery-limit semantics.
- Be purged by an operator or lost via queue deletion.
- Suffer a **failure beyond fault-tolerance assumptions** (e.g., permanent loss/destruction of all required replicas, wiping all disks/backups).

Publisher confirms speak to **accepted/safe at publish time**, not unconditional retention or business completion regardless of subsequent policies and actions.

## 5. How Publisher ACK Differs from Consumer ACK and Other ACKs

The word **ACK** appears in many places without sharing a single meaning:

| ACK/response | Direction | Meaning |
| --- | --- | --- |
| AMQP publisher `basic.ack` in confirm mode | Broker → publishing channel | Publish sequence was processed by the broker per destination queue semantics |
| AMQP publisher `basic.nack` in confirm mode | Broker → publishing channel | Broker could not confirm that publish as successful |
| AMQP `basic.return` | Broker → publishing channel | A `mandatory=true` message **routed to zero queues** |
| AMQP consumer `basic.ack` | Consuming channel → broker | Consumer confirms the corresponding delivery has been processed/responsibility safely transferred |
| AMQP consumer `basic.nack`/`basic.reject` | Consuming channel → broker | Delivery rejected; requeued or dead-lettered depending on flags/policy |
| HTTP 200/202 from business API | Application/service → caller | Carries only the semantics defined by the API contract; might mean accepted only |
| DB COMMIT | Database → application | Internal transaction committed; does **not** automatically cover brokers/external gateways |

**Do not call consumer `basicAck` the "receiver's publisher confirm."** Publisher confirms and consumer acknowledgements are **independent**; one side using `basic.ack` does not prove the other side succeeded.

### 5.1. Can a Consumer Receive Before the Publisher Sees Confirm?

Races and network delays can occur: the broker has already committed and dispatched the delivery, while the publisher ACK has not yet arrived or was lost. Therefore publishers need **stable logical event IDs**, and consumers need **idempotency**. Do not rely on wall-clock log timestamps from publisher and consumer on two different machines to judge data safety.

### 5.2. Confirms Are Per Publishing Channel, Not Consumer Channel

The publisher enables:

```java
channel.confirmSelect();
```

Thereafter the broker confirms publish sequence numbers on **this channel**. When a channel/connection closes and a new channel is opened, sequence numbers, outstanding maps, and confirm mode must be managed **under the new generation**. Do not carry old sequence numbers into confirms on a new channel.

## 6. Exchange Routing: Quorum Confirms Do Not Replace `mandatory` and Topology Checks

An easy point to miss: RabbitMQ can **emit a publisher confirm ACK for a message routed to zero queues**. If the publisher does not enable `mandatory`, the exchange can drop an unroutable message per normal semantics while the publisher still receives `basic.ack` because the broker processed the request.

```mermaid
flowchart TD
    P["Publisher confirm mode"] --> EX["orders.events exchange"]
    EX --> MATCH{"Matching binding exists?"}
    MATCH -->|No| NR["No receiving queue"]
    NR -->|"mandatory=true"| RET["basic.return then basic.ack"]
    NR -->|"mandatory=false"| ACK["basic.ack<br/>may have been dropped"]
    MATCH -->|Yes| Q["Quorum queue"]
    Q --> MAJ["Majority accepted/committed"]
    MAJ --> OK["basic.ack publisher confirm"]
```

### 6.1. `mandatory=true` + ReturnCallback

In AMQP 0-9-1, `mandatory=true` asks the broker to return the message if it **cannot route to any queue**. Typically, `basic.return` arrives before the publisher `basic.ack` for the same publish. Thus the success condition should include:

```text
PUBLISH_SUCCESS = broker_confirm_ACK
                  AND no_basic_return_for_this_publish
                  AND expected_topology_contract_satisfied
```

The final condition matters: `mandatory` only catches **completely unroutable** messages; if the exchange routes to **one wrong queue** while missing a required queue, there is no `basic.return`. You need **topology contract tests**, binding verification, and app-level completion metrics.

### 6.2. One Exchange Routing to Multiple Queues

Suppose `OrderPaid` routes simultaneously to:

```text
orders.events (topic)
   ├── billing.work (quorum, 3 members)
   └── audit.events (quorum, 5 members)
```

Under publisher confirm semantics, for a message routed to multiple queues, the broker confirms only once **all target queues have accepted** the message per their respective requirements. Billing needs **2/3** and Audit needs **3/5**, yet these are **two separate consensus groups**.

**There is no shared 5/8 Raft majority** spanning both queues. Nor should a single confirm be treated as a **distributed atomic transaction** making all queues commit/rollback together. If one queue has received/committed while another is slow or fails and the publisher lacks confirm, a retry can produce a duplicate in the queue that already received it; consumer groups must be idempotent.

### 6.3. `mandatory` Does Not Ensure Delivery to Every Intended Consumer Group

If an event needs **Billing + Audit**, yet the Audit binding is missing while Billing still receives it, `mandatory=true` **will not catch the missing Audit binding**. Maintain pre-rollout topology checklists/verification and business metrics for each consumer group.

## 7. What Quorum Confirms Protect Against and What They Do Not

| Statement | True/False | Explanation |
| --- | --- | --- |
| "`basicPublish` returning means replication succeeded." | **False** | Only confirms observe broker acceptance |
| "Quorum publisher ACK means every replica received it." | **False** | Majority, not all members |
| "A 3-member queue needs at least 2 members to agree." | **True** | Quorum `2/3` |
| "A 5-member queue needs 3/5." | **True** | Quorum `3/5` |
| "A 5-node cluster means every quorum queue needs 3 nodes." | **False** | Majority is calculated per **queue membership** |
| "Follower C lags while leader + B committed, so confirm can succeed." | **True** | Majority suffices |
| "Without quorum, a lone leader can still safely confirm writes." | **False** | Cannot commit new writes without majority |
| "Quorum ACK means the consumer finished processing." | **False** | Consumer ACK is a separate mechanism |
| "Quorum ACK means a message can never expire via TTL/purge." | **False** | Retention/queue lifecycle still applies |
| "Publisher timeout guarantees the message missed the queue." | **False** | Confirm may simply have been lost |
| "No `basic.return` proves routing to all intended queues." | **False** | `mandatory` only checks completely unroutable |
| "Quorum queues auto-deduplicate by `messageId`." | **False** | App-level dedup/idempotent consumer is required |
| "Two queues receiving one event commit atomically on one confirm." | **False** | Confirm reflects acceptance, not multi-queue distributed transactions |
| "Quorum confirmed survives minority member faults per fault model." | **Conditionally true** | Majority must remain without permanent total data loss/violated assumptions |

**Correct mental model:** publisher confirm is the **broker data safety boundary**; business consistency additionally requires **outbox, controlled retries, consumer acknowledgements, and idempotency**.

## 8. Scenarios: Leader Failure Before, During, and After Replication

To reason cleanly about leader failover, divide publishing across the **quorum commit boundary** and the **publisher confirm-receipt boundary**.

```mermaid
flowchart TD
    A["Publisher basic.publish(evt-42)"] --> B["Leader receives entry"]
    B --> C{"Entry committed<br/>by majority?"}
    C -->|No| D["Leader lost / partitioned"]
    D --> E["Uncommitted entry may not exist<br/>after leader election"]
    E --> U["Publisher outcome UNKNOWN<br/>if no ACK/NACK received"]
    C -->|Yes| F["Quorum committed"]
    F --> G{"Did publisher receive confirm ACK?"}
    G -->|Yes| H["BROKER_CONFIRMED"]
    G -->|No, connection lost| I["Publisher UNKNOWN<br/>yet message may already be safe"]
    U --> R["Outbox replay same eventId<br/>idempotent consumer"]
    I --> R
```

### 8.1. Leader Dies Before Majority Commit

1. Publisher sends `evt-42`; RabbitMQ leader A writes/receives the log entry.
2. No quorum confirmation exists yet (e.g., only A holds the entry, B/C do not).
3. A crashes; B/C elect a new leader.
4. The uncommitted entry **may not be retained** on the new leader under Raft log reconciliation.
5. Publisher has no reliable **positive confirm** for that publish attempt.

If the publisher hits a channel/connection error or timeout, the proper action is **managing the unknown outcome and retrying with a stable `eventId`**. Do not assert "the message was definitely lost," as network/leader timing can differ from what the app observed.

### 8.2. Leader Dies After Majority Commit but Before Publisher Receives Confirm

1. Leader A and follower B confirm the entry, reaching **2/3**.
2. The message is committed in the consensus group.
3. Leader A dies before `basic.ack` reaches the publisher, or the ACK was sent and lost in TCP.
4. B/C elect a new leader; the committed entry is preserved under Raft/quorum assumptions.
5. Publisher observes **timeout/disconnect**, even though the queue safely accepted the message.
6. When the outbox relay replays, **a duplicate message may appear**—that is not loss of committed data.

**Implication:** "did not see confirm" **differs from** "broker did not commit." If the producer randomizes `messageId` on each retry, consumer event deduplication may fail to catch the replay.

### 8.3. Leader Dies After Publisher Receives Confirm

Once the publisher has received a confirm ACK following quorum commit, losing **one member** of a 3-member group leaves 2 members—enough quorum to elect a new leader and continue processing under the fault model. The message remains in the queue or has already been properly consumer-ACKed/deleted.

**Do not infer:** "whenever two cluster nodes remain, the queue survives." Those two remaining nodes must be **reachable queue members**, without lost disks/corrupted storage, without a minority network partition, and with the cluster/queue still satisfying Raft operating conditions.

### 8.4. Leader Re-Election Duration

When a leader fails, there may be a period during which:

- Routing/publishing slows while locating the new leader.
- In-flight confirms arrive late or publishes receive `basic.nack` in certain situations.
- Clients experience timeouts or connection/channel recovery.
- Consumer registration/delivery is interrupted.

Do not promise a specific SLA like "failover definitely completes in N milliseconds" solely from architecture docs. Measure on your actual topology, network, version, and workload.

## 9. Network Partitions: Protecting Safety by Stopping Commits on the Minority

Consider a three-member quorum queue A/B/C:

```text
Before partition:
  A (leader)  <--> B (follower) <--> C (follower)

After partition:
  [A]               [B --- C]
  minority          majority 2/3
```

If A is isolated while B/C remain connected, A **has no authority to commit new writes on its own**. B/C can elect a new leader when conditions hold. Publishers connected to A or routed through a node forwarding to A may see in-flight confirms hang/lag/time out during the transition.

### 9.1. Distinguish Two Types of "Quorum"

1. **Cluster membership**: list of RabbitMQ nodes in the same cluster.
2. **Queue Raft membership**: actual list of members of a **logical quorum queue**.

Majority rules for publish confirmation here **depend on queue Raft membership**. A cluster may still have many live nodes while a specific queue loses majority if the nodes holding that queue's members are affected.

### 9.2. Asymmetric Failures

For queue A/B/C, losing **leader A** differs in disruption from losing **follower C**:

- Losing follower C while A+B remain majority → publishes can still confirm, though replication backlog/redundancy drops.
- Losing leader A while B+C retain majority → requires leader election, possibly causing a pause/confirm interruption.
- Losing B and C, leaving only A → **no majority remains**, cannot safely confirm writes.
- A still connected to B while C is cut off → A+B hold majority; lagging C will catch up upon return.

**Conclusion:** a single follower failure need not block confirms; losing majority removes the ability to confirm new writes.

### 9.3. Do Not "Fix" a Minority by Arbitrarily Changing Cluster Strategy

Never delete/redeclare a quorum queue, force-reset replicas, switch queue types, add nodes bypassing consistency rules, or run data-destroying scripts to regain throughput. Membership/downtime/failover actions require runbooks and backups, especially when holding unlosable events.

## 10. When the Publisher Sees ACK, NACK, RETURN, or Nothing

This is the **core decision matrix** for a business application publisher:

| Client observation | Direct meaning | Safe handling |
| --- | --- | --- |
| `basic.ack` publisher confirm, no return, valid topology | Broker successfully processed publish to target queues; quorum queues achieved majority acceptance | Mark outbox `BROKER_CONFIRMED`; track business completion separately |
| `basic.ack` **and** `basic.return` | Routed to zero queues with `mandatory=true` | **Do not** mark delivered; fix binding/topology, controlled retry |
| `basic.nack` publisher confirm | Broker could not confirm publish success | Retry per policy, stable event ID, inspect channel/broker |
| Connection/channel lost before confirm | No trustworthy broker conclusion at client | `PUBLISH_UNKNOWN`, keep outbox and replay idempotently |
| Confirm wait timeout | Broker may have committed yet confirm did not arrive | `PUBLISH_UNKNOWN`, do not delete outbox, do not assume publish failed |
| `basicPublish` throws before complete frame write | Client-side failure; broker outcome may still be uncertain depending on failure point | Keep record, recover via new channel/generation and idempotency |
| Broker sends `connection.blocked` | Resource alarm slowing/blocking publisher | Pause/rate-limit publishing, bounded in-flight, do not open unlimited connections |
| Confirm ACK received yet downstream reports unprocessed | Broker accepted ≠ consumer completed | Investigate consumer/inbox/DLQ/business state; do not blindly resend duplicates |

### 10.1. Why Do We Need `PUBLISH_UNKNOWN`?

In distributed networks, a client can send bytes and then lose the socket before receiving a reply. A publisher timeout alone cannot distinguish these two worlds:

```text
World A: Broker has not committed → replay needed.
World B: Broker already committed → replay may create a duplicate.
```

The right pattern is **at-least-once publishing with stable IDs and idempotent consumption**. If business rules forbid duplicate side effects, use operation-key uniqueness/transactions and dedicated outcome state rather than trying to "guess World A or B."

### 10.2. `basic.nack` Does Not Mean "Lacking Quorum Immediately Returns NACK"

Publisher `basic.nack` generally indicates the broker cannot process the publish. Yet when a queue loses quorum, a publisher may **wait**, see **rising latency**, hit a **client timeout**, or experience **channel/connection failure** during leader failover; there is no guarantee that lacking majority always produces an instant NACK. Systems must enforce **deadlines/timeouts and an in-flight budget**.

### 10.3. When Confirm ACK Arrives Late

If a client times out at 10 seconds and marks the publish `UNKNOWN`, a confirm ACK can still arrive later on the same channel/generation. Outbox state needs **idempotent transitions**:

```text
PENDING -> IN_FLIGHT -> CONFIRMED
                   \-> UNKNOWN
UNKNOWN -> CONFIRMED  (if a valid confirm arrives for that attempt)
UNKNOWN -> RETRY_READY (if replay is still needed)
```

Never let a stale callback from an old channel generation **mark as succeeded** a new publish attempt sharing the same sequence number on a different channel. Correlation requires **attempt ID + channel generation + publish sequence number**.

## 11. Cluster Durability Does Not Replace Backups, Retention, and Idempotency

A quorum queue improves safety under minority member failures, yet does not eliminate all risks:

- Deliberate or accidental **queue deletion/purge** still removes the corresponding messages.
- **TTL, overflow, delivery limit, and DLX policies** can cause messages to leave the queue; quorum does not "disable" them.
- **Consumer ACK** removes messages per semantics; if a consumer ACKs before business commit, business work can still be lost.
- **Permanent majority loss**, simultaneous multiple disk failures, or outages exceeding the fault model can cause severe disruption/data loss.
- **Losing an entire failure domain** if all members share an AZ/rack/storage; high replica count does not replace independent placement.
- **Business bugs** such as double charging or wrong invoices still happen even when every message is confirmed.
- **DR/backup/site loss** is a separate problem; intra-cluster replication is not a recovery guarantee against whole-cluster destruction.

**Exact phrasing:** a quorum queue `publisher confirm ACK` is **evidence the broker recorded the publish at quorum data safety level**, under supported system assumptions. It is **not** proof of surviving any disaster or `BUSINESS_COMPLETED`.

## 12. Configuring the Quorum Queue Properly Before Benchmarking Confirms

Example lab vhost: `/quorum-lab` with queue `orders.critical` and exchange `orders.events`.

```text
RabbitMQ cluster (lab):
  rabbit@a
  rabbit@b
  rabbit@c

Logical queue:
  vhost = /quorum-lab
  name  = orders.critical
  type  = quorum
  durable=true
  exclusive=false
  autoDelete=false
  members: 3 (initialized across 3 nodes)
  majority: 2/3

Routing:
  orders.events (direct)
  binding "order.created" -> orders.critical
```

**Never run quorum-loss experiments on a production cluster.** You need a test environment with at least three truly independent RabbitMQ nodes to simulate a 3-member quorum losing one member. A quorum queue declared on a **single-node broker** is still type quorum, yet cannot survive losing that node.

### 12.1. Java: Creating the Exchange and Queue

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public class DeclareQuorumLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost("localhost"); // point to a node/endpoint of the lab cluster
        cf.setVirtualHost("/quorum-lab");
        cf.setUsername(System.getenv("RABBITMQ_USER"));
        cf.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection conn = cf.newConnection("qq-declaration-lab");
             Channel ch = conn.createChannel()) {
            ch.exchangeDeclare(
                    "orders.events", BuiltinExchangeType.DIRECT, true);

            ch.queueDeclare(
                    "orders.critical",
                    true,  // durable
                    false, // not exclusive
                    false, // not auto-delete
                    Map.of(
                            "x-queue-type", "quorum",
                            "x-quorum-initial-group-size", 3));

            ch.queueBind(
                    "orders.critical", "orders.events", "order.created");
        }
    }
}
```

`x-queue-type=quorum` and initial group size apply **when declaring a new queue**, not as an API to convert an existing queue's type/membership. On a cluster lacking enough nodes to host 3 members under version rules, the declaration might not yield the intended topology; **read `quorum_status`** to verify actual members rather than assuming from Java arguments sent.

### 12.2. Why Not Redeclare the Same Queue Name with a Different Type?

If `orders.critical` currently exists as classic, calling `queueDeclare` with the same name and `x-queue-type=quorum` can trigger **PRECONDITION_FAILED/406**, closing the channel. RabbitMQ does not automatically convert millions of classic messages into quorum because a client changed arguments. Migration requires:

1. Designing a new queue or a migration workflow supported by your version.
2. Provisioning exchanges/bindings, consumers, and publisher routing in a controlled manner.
3. Reconciling backlog, confirms, and duplicates/idempotency.
4. Having a rollback plan and owner approval for cutover.

Never use `queueDelete` in production to "clear a 406 error" without handling existing data.

### 12.3. Queue Type and Replication Group Size Do Not Guarantee Routing

A quorum queue with 3 healthy replicas yet **no binding** to exchange `orders.events` will never receive `order.created`. `mandatory=true` and topology contract tests are orthogonal to Raft replication.

## 13. Java Client: Publish Persistent, Wait for Confirm, and Handle `basic.return`

Start with the simplest pattern: **only one outstanding publish at a time** on a publishing channel. This lacks optimal throughput, yet clearly separates the three outcomes `ACK`, `RETURN`, and `UNKNOWN`.

### 13.1. Java 17+ Code for the Lab

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.ReturnListener;
import java.io.IOException;
import java.time.Instant;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class SingleConfirmedQuorumPublish {
    private static final String EXCHANGE = "orders.events";
    private static final String ROUTING_KEY = "order.created";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/quorum-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection conn = factory.newConnection("qq-confirm-demo");
             Channel channel = conn.createChannel()) {

            // Enable once on the publishing channel.
            channel.confirmSelect();

            publishOne(channel, "evt-42", """
                {"eventId":"evt-42","type":"OrderCreated","orderId":"42"}
                """);
        }
    }

    private static void publishOne(
            Channel channel, String eventId, String payload)
            throws IOException, InterruptedException, TimeoutException {

        // LAB: one outstanding publish on a single channel owner thread.
        AtomicBoolean returned = new AtomicBoolean(false);

        ReturnListener onReturn = (
                replyCode, replyText, exchange, routingKey,
                properties, body) -> {
            returned.set(true);
            System.err.printf(
                    "RETURN eventId=%s replyCode=%d reason=%s%n",
                    eventId, replyCode, replyText);
        };

        channel.addReturnListener(onReturn);
        try {
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2) // persistent
                            .contentType("application/json")
                            .timestamp(java.util.Date.from(Instant.now()))
                            .build();

            channel.basicPublish(
                    EXCHANGE,
                    ROUTING_KEY,
                    true, // mandatory: return if no queue receives it
                    properties,
                    payload.getBytes(StandardCharsets.UTF_8));

            // Wait for broker publisher confirm; for a quorum queue,
            // a successful ACK requires quorum acceptance.
            channel.waitForConfirmsOrDie(10_000);

            if (returned.get()) {
                throw new IOException(
                        "Publisher ACK but message unroutable: " + eventId);
            }
            System.out.println(
                    "BROKER_CONFIRMED eventId=" + eventId);
        } finally {
            channel.removeReturnListener(onReturn);
        }
    }
}
```

**Code meant for lab use, not high-throughput publishing:**

- Queue/exchange/binding must be provisioned beforehand (section 12); `confirmSelect()` **does not create** queues.
- `waitForConfirmsOrDie(10_000)` waits up to 10 seconds and can throw on NACK or timeout; **timeout does not guarantee the message was lost**.
- The return callback can execute on another thread; `AtomicBoolean` makes `returned=true` visible when a return arrives. RabbitMQ sends `basic.return` before the publisher confirm for an unroutable publish. This example allows only **one outstanding message**; do not apply this shared flag directly to concurrent messages.
- In caller `catch` blocks, record `PUBLISH_UNKNOWN` or a separate conclusion if NACK/RETURN is clearly known; **retain the outbox event** to retry/reconcile rather than deleting it immediately on exception.
- If the connection closes before confirm, the new channel must re-enable confirm mode and reset publishing sequence tracking.
- `mandatory=true` checks completely unroutable publishes only; it does not replace topology contract tests or proof of business completion.

### 13.2. Expected Observations

```text
CASE 1: valid exchange + queue + binding, quorum retains majority
  -> BROKER_CONFIRMED eventId=evt-42

CASE 2: exchange exists yet binding does not match, mandatory=true
  -> RETURN eventId=evt-42 replyCode=312 reason=NO_ROUTE
  -> broker can still emit publisher ACK
  -> App treats as UNROUTABLE, not success

CASE 3: leader election / lost quorum in progress
  -> delayed confirm, timeout, or exception depending on scenario
  -> UNKNOWN outcome; do not assume the message never reached the broker
```

**Do not use the example above to benchmark production throughput**: waiting for confirm per publish incurs at least one network/quorum round-trip per message. For high message volumes, batch or async confirms are needed.

## 14. Java: Asynchronous Publisher Confirms to Maintain Throughput

Publisher confirms are sent **asynchronously** by the broker. A client can publish multiple in-flight messages and receive `basic.ack`/`basic.nack` per sequence or with `multiple=true`.

```mermaid
sequenceDiagram
    participant P as Java publisher
    participant Q as Quorum queue
    P->>Q: publish seq=101 event=evt-A
    P->>Q: publish seq=102 event=evt-B
    P->>Q: publish seq=103 event=evt-C
    Q-->>P: basic.ack(tag=102,multiple=true)
    Note over P: Mark 101 and 102 confirmed
    Q-->>P: basic.ack(tag=103,multiple=false)
    Note over P: Mark 103 confirmed
```

### 14.1. Why Map `publishSeqNo → outbox event`?

A `basic.ack(deliveryTag=102,multiple=true)` **does not** acknowledge consumer delivery tag 102. It confirms **publisher sequence number 102 and all smaller/equal outstanding sequence numbers on that publishing channel**. The client needs an accurate map:

```text
channel generation=14:
  seq 101 -> outbox event evt-A, publishAttemptId=att-1001
  seq 102 -> outbox event evt-B, publishAttemptId=att-1002
  seq 103 -> outbox event evt-C, publishAttemptId=att-1003
```

With `multiple=true`, you must process **every outstanding entry <= deliveryTag**. If you only remove the entry matching that exact tag, confirmed records stay in the outbox and the relay will resend needlessly. Conversely, removing all entries when `multiple=false` falsely marks unconfirmed messages as confirmed.

### 14.2. Illustrative Java Code for ACK/NACK Tracking

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConfirmCallback;
import java.io.IOException;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;

record PendingPublish(
        String eventId, String publishAttemptId, long generation) {}

final class AsyncConfirmTracker {
    private final Channel channel; // publishing owned by a single thread
    private final long generation;
    private final ConcurrentNavigableMap<Long, PendingPublish> pending =
            new ConcurrentSkipListMap<>();

    AsyncConfirmTracker(Channel channel, long generation)
            throws IOException {
        this.channel = channel;
        this.generation = generation;
        channel.confirmSelect();

        ConfirmCallback ack = (deliveryTag, multiple) ->
                takeAndDispatch(deliveryTag, multiple, true);
        ConfirmCallback nack = (deliveryTag, multiple) ->
                takeAndDispatch(deliveryTag, multiple, false);
        channel.addConfirmListener(ack, nack);
    }

    long registerBeforePublish(String eventId, String attemptId) {
        // Call from the sole publishing owner thread.
        long seq = channel.getNextPublishSeqNo();
        pending.put(seq,
                new PendingPublish(eventId, attemptId, generation));
        return seq;
    }

    void failLocalBeforeConfirmed(long seq) {
        PendingPublish record = pending.remove(seq);
        if (record != null) {
            // Enqueue PUBLISH_UNKNOWN or specific error investigation to
            // a bounded work queue; do not assume no publish occurred.
            enqueueResult(record, false, "LOCAL_ERROR_UNKNOWN");
        }
    }

    private void takeAndDispatch(
            long deliveryTag, boolean multiple, boolean acked) {
        if (!multiple) {
            PendingPublish item = pending.remove(deliveryTag);
            if (item != null) {
                enqueueResult(item, acked,
                        acked ? "BROKER_ACK" : "BROKER_NACK");
            }
            return;
        }
        for (var entry : pending.headMap(deliveryTag, true).entrySet()) {
            PendingPublish item = entry.getValue();
            // remove(key, expected): only the race-winning callback handles it.
            if (pending.remove(entry.getKey(), item)) {
                enqueueResult(item, acked,
                        acked ? "BROKER_ACK" : "BROKER_NACK");
            }
        }
    }

    private void enqueueResult(
            PendingPublish item, boolean acked, String reason) {
        // Application hook: hand off result to a BOUNDED queue executor,
        // then DB transition by (eventId, attemptId, generation).
        // DO NOT run basicPublish/blocking DB calls inside callback here.
    }
}
```

**Intentional limitations of this snippet:** `registerBeforePublish` and `channel.basicPublish` must be called on **the exact same publishing owner thread** without interleaving from other publishers; `failLocalBeforeConfirmed` should only transition state to `UNKNOWN`/recovery on error with proper correlation. This code does not yet implement actual `basicPublish`, mandatory return correlation, channel-close reconciliation, semaphore/byte budgets, or a durable outbox; it illustrates **confirm sequence mapping**.

**Subtle detail:** `remove(seq, expected)` only ensures one callback winning a race processes an entry; it does **not** by itself guarantee that result events are durably stored, that the callback executor has capacity, or that shutdown drains all outstanding entries. If a callback is dropped, recovery must move unverified records to `PUBLISH_UNKNOWN` so the outbox relay can reprocess them. Do not bring this abbreviated snippet straight into a financial system without testing confirm ranges, channel closes, and concurrent callbacks.

### 14.3. `basic.return` Lacks a Simple Publisher Sequence Number

When multiple publishes are outstanding, `basic.return` carries information about the **returned message**, not a confirm `deliveryTag` of the same kind. Correlate via **messageId/publishAttemptId**, for example by storing a per-attempt `x-app-publish-attempt-id` header or using Spring `CorrelationData`. Never share **one channel-wide `AtomicBoolean returned`** across multiple messages, because A's return would misclassify B as unroutable.

### 14.4. Callbacks Are No Place for Retry Publishing or Blocking I/O

In the RabbitMQ Java client, confirm callbacks typically run on the **client I/O thread/executor**. Do not perform blocking channel RPCs, long DB transactions, or direct re-publishes inside callbacks due to deadlock/throttling/confirm-stall risks. Enqueue results to a **bounded work queue**, update state in the outbox repository, and let a separate publisher worker handle attempts needing retry.

### 14.5. In-Flight Budget to Avoid Exhausting RAM

Each outstanding publish needs correlation metadata, payload/reference, and timeout tracking. If the leader loses quorum and confirms stall, the pending map grows unboundedly if the publisher keeps pushing messages into the socket. Set:

```text
maxOutstandingMessages = 2000   (lab example, not RabbitMQ default)
maxOutstandingBytes    = 32 MiB (lab example)
publishConfirmTimeout  = 10 s   (depends on RTT/quorum SLO)
```

When hitting the budget, the publisher **stops admitting new work** or holds it in the durable outbox; never silently drop committed events. Confirm batching and correlation maps improve throughput, yet do not replace capacity planning.

## 15. Spring AMQP: Correlated Confirms + Returns

Spring AMQP `RabbitTemplate` lets you attach a `CorrelationData` to each publish and exposes `CompletableFuture<CorrelationData.Confirm>` to read ACK/NACK. You should configure **correlated publisher confirms** and **returns**, and enable `mandatory`.

### 15.1. Configuring `CachingConnectionFactory`

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuorumPublishConfig {
    @Bean
    CachingConnectionFactory quorumConnectionFactory() {
        CachingConnectionFactory cf =
                new CachingConnectionFactory("localhost");
        cf.setVirtualHost("/quorum-lab");
        cf.setUsername(System.getenv("RABBITMQ_USER"));
        cf.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        cf.setPublisherConfirmType(
                CachingConnectionFactory.ConfirmType.CORRELATED);
        cf.setPublisherReturns(true);
        return cf;
    }

    @Bean
    RabbitTemplate quorumRabbitTemplate(
            CachingConnectionFactory quorumConnectionFactory) {
        RabbitTemplate template =
                new RabbitTemplate(quorumConnectionFactory);
        template.setMandatory(true);
        return template;
    }
}
```

In a Spring Boot project, you can use Spring Boot **configuration properties** instead of manually defining factories if you do not want to override auto-configuration. Just keep these conditions: confirm type `CORRELATED`, `publisherReturns=true`, and `RabbitTemplate.mandatory=true`. Verify the exact Spring AMQP version used by your application.

### 15.2. Sending with a Stable ID, Reading Both Confirm and Return

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.UUID;

public final class ConfirmedOrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ConfirmedOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(OutboxEvent event) throws Exception {
        MessageProperties props = new MessageProperties();
        props.setMessageId(event.eventId());
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        // Per-publish-attempt Correlation ID (distinct from stable event ID).
        CorrelationData correlation = new CorrelationData(
                event.eventId() + ":" + UUID.randomUUID());

        rabbitTemplate.send(
                "orders.events",
                "order.created",
                new Message(event.payload(), props),
                correlation);

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(10, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                    "Publisher NACK for " + event.eventId()
                    + " cause=" + confirm.getReason());
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                    "Unroutable eventId=" + event.eventId()
                    + " reply=" + correlation.getReturned().getReplyText());
        }

        // Allowed to transition outbox row to BROKER_CONFIRMED
        // after verifying the right attempt/generation in repository.
    }

    public record OutboxEvent(String eventId, byte[] payload) {}
}
```

Here `event.eventId()` comes from a **previously persisted transactional outbox**, while `UUID.randomUUID()` only creates a **publish attempt correlation ID**, leaving the logical event ID unchanged. `CorrelationData.getReturned()` uses Spring AMQP 2.3.3+ API; check actual API/Javadoc on other versions.

**Exception handling contract:** timing out on `get(10, TimeUnit.SECONDS)` or hitting a connection failure in `send()` can leave state in `PUBLISH_UNKNOWN`. Do not mark the outbox failed-final and delete it; retain the event, enforce retry/backoff policy, and resend the same `eventId` if needed. `Confirm.isAck()` does not verify consumer completion.

### 15.3. Ensuring `getReturned()` Is Visible at the Right Time

When correlated confirms and returns are configured, Spring AMQP links returned messages to `CorrelationData`; per current documentation, the returned message is populated **before the confirm future completes**. This lets code inspect:

```text
confirm.isAck() == true
correlation.getReturned() != null
```

and conclude **broker ACKed yet message was unroutable**. If you forget `setPublisherReturns(true)` or `setMandatory(true)`, `getReturned()` can be `null` even when the routing key matches no queue; code would falsely report success.

### 15.4. `RabbitAdmin` / Topology Ownership

`RabbitTemplate.send` does not prove the queue exists and has sufficient quorum. Platform/`RabbitAdmin` must declare and verify the exact exchange, quorum queue arguments, bindings, and vhost **before publishers run**. Switching from classic to quorum requires migration; a Spring `Queue` bean changing name/type cannot convert an old queue in place.

### 15.5. Do Not Equate `CorrelationData` with Business ID

One stable domain event:

```text
eventId = evt-42
publish attempt 1 correlationId = evt-42:att-1
publish attempt 2 correlationId = evt-42:att-2
```

**Business idempotency uses `eventId` or an operation ID**, not a correlation ID that changes per attempt. Track attempt ID/generation so late callbacks do not update state wrongly.

## 16. Transactional Outbox: Bridging the Gap Between DB Commit and Quorum Confirm

An Order API system typically has **two independent actions**:

1. Write `order.status=CREATED` to PostgreSQL.
2. Publish `OrderCreated` to a RabbitMQ quorum queue for Billing/Inventory processing.

If you do:

```text
BEGIN database transaction
INSERT order
COMMIT
basicPublish(OrderCreated)
```

and the process crashes **after DB commit yet before publish**, the Order exists while consumers never receive the event. Conversely, publishing before DB commit and then rolling back causes downstream to receive an event for a non-existent Order.

**Transactional outbox** resolves this by saving business state and the **intent to publish** in **the same DB transaction**, then running a separate relay using publisher confirms.

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as PostgreSQL
    participant R as Outbox relay
    participant MQ as RabbitMQ quorum queue
    API->>DB: BEGIN
    API->>DB: INSERT order + outbox(evt-42)
    API->>DB: COMMIT
    R->>DB: Claim outbox evt-42, generation=17
    DB-->>R: Stable eventId + payload
    R->>MQ: publish(messageId=evt-42)
    MQ->>MQ: Leader + quorum members accept
    MQ-->>R: publisher confirm ACK
    R->>DB: Mark BROKER_CONFIRMED if generation=17
```

### 16.1. Illustrative Outbox Schema

```sql
CREATE TABLE order_outbox (
    event_id          UUID PRIMARY KEY,
    event_type        VARCHAR(120) NOT NULL,
    aggregate_id      VARCHAR(120) NOT NULL,
    payload_json      JSONB NOT NULL,
    status            VARCHAR(32) NOT NULL DEFAULT 'PENDING',
    publish_attempts  INTEGER NOT NULL DEFAULT 0,
    next_retry_at     TIMESTAMPTZ,
    lease_owner       VARCHAR(100),
    lease_until       TIMESTAMPTZ,
    generation        BIGINT NOT NULL DEFAULT 0,
    confirmed_at      TIMESTAMPTZ,
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

This is an illustrative PostgreSQL schema; add retention, schema migrations, indexes, payload size policies, and access controls. Crucially, **`event_id` is generated once inside the business transaction**, never regenerated per publish attempt.

### 16.2. Outbox State Machine

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PUBLISHING: Lease/claim + generation
    PUBLISHING --> BROKER_CONFIRMED: ACK + no RETURN
    PUBLISHING --> RETRY_READY: Definitive NACK / unroutable (after fix)
    PUBLISHING --> PUBLISH_UNKNOWN: Timeout/disconnect
    PUBLISH_UNKNOWN --> BROKER_CONFIRMED: Late valid confirm
    PUBLISH_UNKNOWN --> RETRY_READY: Recovery/replay policy
    RETRY_READY --> PUBLISHING: Backoff, budget remains
    BROKER_CONFIRMED --> [*]
```

`PUBLISH_UNKNOWN` is a **publisher-side state**, not proof that the message was lost. Retrying from it can create duplicates, so **consumers must be idempotent**.

### 16.3. Quorum Confirms Still Do Not Yield Exactly-Once Between DB and Broker

This window still exists:

```text
T0  Relay publishes evt-42.
T1  Quorum queue commits evt-42.
T2  Broker emits confirm ACK.
T3  Relay crashes before marking outbox CONFIRMED.
T4  New relay sees unconfirmed outbox → publishes evt-42 again.
```

**Outbox + quorum publisher confirms** provide a solid path so **committed intents to publish are not dropped**, yet **do not stop a publisher retry from putting the same event into the broker twice**. Consumers must enforce a unique `(consumerGroup,eventId)` or business operation key inside their transaction.

### 16.4. Claim Generation Stops Old Callbacks from Updating New Attempts

If worker A claims `evt-42,generation=17`, its lease expires, and worker B claims `generation=18`, a late confirm callback from A **must not blindly overwrite B's state** if conditions changed. In the DB:

```sql
UPDATE order_outbox
SET status = 'BROKER_CONFIRMED',
    confirmed_at = now(),
    updated_at = now()
WHERE event_id = :event_id
  AND generation = :generation
  AND status IN ('PUBLISHING', 'PUBLISH_UNKNOWN');
```

`UPDATE 0 rows` means the callback no longer owns the active state; trigger reconciliation/correlation rather than overwriting. A publish confirmed in an old generation can still serve as evidence of broker acceptance, yet **cross-generation state transitions** must be governed by the repository, not arbitrary callbacks.

### 16.5. Consumers Still Need Idempotency

Example Invoice consumer:

```sql
BEGIN;

INSERT INTO processed_events(consumer_group, event_id)
VALUES ('invoice-service', :event_id)
ON CONFLICT (consumer_group, event_id) DO NOTHING;

-- Only if the marker row was inserted:
--   check invoice business key;
--   INSERT/UPDATE invoice in the SAME transaction.

COMMIT;
-- Consumer ACKs RabbitMQ delivery after COMMIT.
```

If an invoice side effect spans another gateway/database, you also need **per-operation** outbox/inbox/idempotency. **Never use quorum replication as a substitute for idempotent side effects.**

## 17. Confirm Latency: The Cost of Majority Replication

Because the publisher waits for the leader and a majority of replicas to write/confirm the Raft log, the path incurs additional **network hops, disk I/O, quorum negotiation, and potential batching** compared to writing to an unreplicated queue. You cannot take local TCP latency and assume it represents confirm time.

### 17.1. Latency Components

```text
publisher → broker TCP
  + exchange routing
  + leader log append/WAL
  + replication to enough followers for majority
  + disk persistence/fsync/batching per RabbitMQ
  + Raft commit/confirm generation
  + broker → publisher TCP
```

This is a **logical diagram of latency contributors**, not a simple sum of sequential steps inside RabbitMQ code. Steps can run concurrently/pipelined; latency is affected by throughput, queue depth, disks, network RTT, batch sizes, resource alarms, and network partitions.

### 17.2. Does a Slow Follower Always Slow Confirms?

**Not necessarily.** With 3 members, if leader A and follower B form a majority, a lagging C may stay **outside the critical path** of confirms for those messages. However, if B fails, the leader may need C for majority; if C is slow or unavailable, confirm latency can climb or progress can stall.

With 5 members, the leader needs **two** other members, not all four followers. Placement/network optimization must consider **latency to an available majority**, not merely the fastest single replica.

### 17.3. Confirm Throughput and Bandwidth

If a publisher publishes **synchronously message by message**:

```text
publish #1 → wait confirm
publish #2 → wait confirm
publish #3 → wait confirm
```

Throughput is capped by round-trip/confirm latency, even when the broker could process many messages in parallel. With async confirms:

```text
publish #1, #2, #3, ... #N
wait/correlate batch confirmations
```

This leverages batching and pipelined replication, yet requires capping **outstanding message count/bytes** and applying backpressure.

### 17.4. Estimating Pending Confirms with Little's Law

In a relatively steady state:

\[
L \approx \lambda \times W
\]

- \(L\): average number of publishes awaiting confirmation.
- \(\lambda\): successful publish rate (messages/second).
- \(W\): average confirm latency (seconds).

Illustrative example if \(\lambda=1\,000\) msg/s and \(W=0.1\) s:

```text
Average outstanding ≈ 100 messages.
```

Do not size a semaphore to just `100`, since p99 latency can be much higher during failover. Enforce **count/byte quotas**, track percentiles, and apply admission/backpressure instead of promising unlimited throughput when quorum fails.

### 17.5. Batch vs. Async vs. Individual

| Strategy | Pros | Risks/trade-offs |
| --- | --- | --- |
| Wait confirm after **each message** | Simple code, easy to learn | Low throughput; every publish waits for a round-trip/quorum |
| Publish **in batches**, await batch confirm | Fewer round-trips | On timeout, hard to tell precisely which entries confirmed |
| **Async confirms**, correlate per sequence | Optimal pipelining/throughput and observability | Higher complexity; must handle `multiple`, NACK, RETURN, disconnect, bounded pending |

Publishing channels/threads should not grow without bound: broker, disk, and replication have limits. Benchmark with realistic workloads, message sizes, topology, network/AZ placement, and failovers.

## 18. Flow Control: Reacting When Quorum Is Lost and Confirms Pile Up

A quorum queue with a healthy majority confirms steadily; when the leader dies or disk lags, **confirm latency stretches** and the publisher's pending map grows. If the publisher keeps admitting unlimited requests, the app can OOM even though messages remain unconfirmed by the broker.

### 18.1. Bounded In-Flight + Durable Outbox

```mermaid
flowchart TD
    I["API/Business transaction"] --> DB["Durable DB outbox"]
    DB --> G{"In-flight budget<br/>has capacity?"}
    G -->|Yes| PUB["Publisher channel"]
    PUB --> Q["Quorum queue"]
    Q -->|"ACK"| DONE["Mark confirmed + release permit"]
    Q -->|"NACK / timeout / blocked"| BACK["Pending/unknown + backoff<br/>release/reconcile permit"]
    G -->|No| HOLD["Keep outbox backlog<br/>throttle admission"]
    HOLD --> G
```

In-flight publishes should be bounded by both **count and bytes**, since two thousand 1 KiB messages differ vastly from two thousand 5 MiB messages. For large payloads, prefer **storing large objects in object storage** and passing only a reference/checksum over RabbitMQ where architecture permits.

### 18.2. Broker `connection.blocked`

RabbitMQ blocks publishing connections when hitting memory/disk alarms. This is **not** a cue to "open more connections to bypass limits." Pause admission, retain messages in the durable outbox, avoid spawning unbounded futures/threads, and resume with ramp-up/jitter once the broker unblocks.

**If the same connection both publishes and consumes**, a blocked publisher and consumer ACKs can create awkward waiting dependencies. Consider separating the **publishing connection** from the **consuming connection** for services playing both roles, with clear shutdown/recovery policies.

### 18.3. Timeouts Are Circuit Breaker Signals, Not Proof of Message Loss

When confirms slow down:

- Increment `PUBLISH_UNKNOWN`/SLO breach counters.
- Pause/slow publishing when `UNKNOWN`/in-flight counts exceed budget.
- Do not delete outbox rows or mint new `eventId`s.
- Preserve distinct error reasons (`leader_election`, `quorum_unavailable`, `return`, `nack`, `connection_blocked`) when backed by evidence.
- On recovery, replay with a stable ID and consumer deduplication.

### 18.4. Retry Storms Also Strain Replication

When outbox relays across multiple services all time out during a cluster outage, they can resend simultaneously the moment quorum returns. Apply **capped exponential backoff with jitter**, cap aggregate publish rates, and prioritize business workloads. Even a data-safe quorum queue cannot absorb infinite recovery traffic.

## 19. Consumer Manual ACK and Message Lifespan After Confirm

Publisher confirms and consumer acknowledgements must be used **together without conflating them**:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as Quorum queue
    participant C as Consumer
    participant DB as Business database
    P->>Q: publish persistent(evt-42)
    Q->>Q: quorum replication + commit
    Q-->>P: publisher confirm ACK
    Q-->>C: basic.deliver evt-42
    C->>DB: Transaction + idempotent business effect
    DB-->>C: COMMIT OK
    C->>Q: consumer basic.ack deliveryTag
```

### 19.1. Why Is Manual Consumer ACK Still Mandatory?

If a consumer uses automatic acknowledgement (broker considers a delivery settled upon send) and the process crashes before DB commit, the message may **not be redelivered**, even though it was previously publisher-confirmed and safely replicated. Quorum does not fix **premature ACKs**.

With manual acknowledgements, unacked deliveries can be **redelivered** if the consumer/channel drops. In return, a consumer may see a message twice if **commit succeeds yet the ACK is lost**. Hence:

```text
Business DB transaction + unique(eventId) → COMMIT
Consumer basicAck → can be lost
Redelivery → unique marker detects prior processing
```

### 19.2. Quorum Delivery Limit Is Not Business Execution Count

Quorum queues include safeguards against repeated delivery failures/poison messages. Yet **broker delivery/acquired counters** and `x-death` **do not equal** the number of times a handler created side effects. In RabbitMQ 4.3+, `basic.nack`/`basic.reject` semantics relative to delivery-limit differ from some earlier versions, so **do not rely on an outdated assumption** to size retry budgets.

Applications need their own `maxBusinessAttempts`, deadlines, idempotency, and DLQ/quarantine owner. **Never spin in an infinite hot `nack(requeue=true)` loop**; never treat publisher confirms as poison-consumer protection.

### 19.3. Quorum Publisher Confirm Differs from Quorum At-Least-Once Dead-Lettering

These are two **distinct mechanisms**:

1. **Inbound publisher confirm:** producer sends a message to a quorum queue; broker confirms once accepted by quorum.
2. **At-least-once dead-lettering:** a source quorum queue dead-letters a message; an **internal dead-letter consumer/republisher** can keep the message on the source until target queue(s) confirm internally, when configuration/version conditions are met.

Do not receive an inbound publisher ACK and claim that a message will later transfer safely via a DLX configured on the source. Internal dead-lettering has its own topology, policy, routing, and target availability.

### 19.4. Conditions for At-Least-Once DLX

Quorum at-least-once dead-lettering carries requirements such as a quorum source queue, `at-least-once` strategy, `reject-publish` overflow, and a properly configured DLX per version. If the DLX or target fails to route/confirm, the source may hold pending dead letters, raising memory/storage pressure; internal retries can create **duplicates at the target**. Do not casually switch the policy to `at-most-once`, as pending unconfirmed dead letters at the target can be lost.

This is a **different data preservation boundary** from the original producer's publisher confirm; monitor both if end-to-end recovery is required.

## 20. Inspecting Leader, Followers, and Replication Status

Never infer "the queue has 3 members" from the cluster name or queue arguments in source code. **Verify actual live state** via RabbitMQ Management, CLI, or HTTP API. A running node does not prove the queue member on that node is keeping up with the leader.

### 20.1. RabbitMQ Management UI

In Management UI, select the proper vhost and queue `orders.critical`:

1. Verify **Type** is `quorum`, not `classic`.
2. Inspect members/leader/online status (displayed fields vary by version).
3. Check `messages_ready`, `messages_unacknowledged`, consumers, and total message count.
4. Watch publish ingress, consumer deliver/ack rates, and resource alarms.
5. Cross-check with application metrics for confirm `ACK`/`NACK`/timeout; queue depth **does not replace** confirm statistics.
6. If the cluster spans multiple nodes/AZs, verify member placement; avoid placing all three members in one failure domain.
7. When a queue has a target DLX, inspect target queues separately; inbound publisher ACK tells you nothing about subsequent internal DLX transfers.

A queue showing `messages_ready=0` could mean messages were already consumer-ACKed, TTL-expired, dropped per policy, or never routed due to missing bindings; **never deduce from `ready=0` whether publisher confirms succeeded or failed**.

### 20.2. Read-Only CLI for Incidents

The following commands only observe without altering topology:

```bash
# Cluster membership / running nodes overview.
rabbitmq-diagnostics cluster_status

# Warn if a node may be critical to quorum.
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Member/leader/follower state for a specific queue.
rabbitmq-queues quorum_status --vhost /quorum-lab orders.critical

# Queue types and message counts.
rabbitmqctl list_queues -p /quorum-lab \
  name type messages_ready messages_unacknowledged consumers

# Actual exchanges and bindings.
rabbitmqctl list_exchanges -p /quorum-lab name type durable
rabbitmqctl list_bindings -p /quorum-lab \
  source_name destination_name destination_kind routing_key

# Resource alarms.
rabbitmq-diagnostics alarms
```

Examples use `\` line continuation for POSIX shells; on Windows PowerShell enter the command on one line or use the appropriate backtick. Some output/field flags change across RabbitMQ versions, so consult `rabbitmq-queues help` and `rabbitmqctl help` as needed.

**Do not run** `rabbitmqctl stop_app`, `rabbitmq-queues delete_member`, `grow`, `shrink`, `rebalance`, `queueDelete`, or `purge` on production merely to "test if confirms stop." Those operations impact availability/data and require a maintenance/chaos lab plan and approval.

### 20.3. HTTP Management API

The vhost `/quorum-lab` must be URL-encoded:

```http
GET /api/queues/%2Fquorum-lab/orders.critical
GET /api/exchanges/%2Fquorum-lab/orders.events
GET /api/bindings/%2Fquorum-lab
GET /api/nodes
GET /api/overview
```

Management API endpoints return queue/replica/node metadata and metrics appropriate to the version. Use HTTPS, least-privilege identities, and never expose credentials. API metadata does not provide **per-event end-to-end confirmation** the way application outbox/correlation logs do.

### 20.4. `quorum_status` Does Not Replace Publisher Confirm Tracking

Even if `quorum_status` shows every member healthy, a specific publish can still:

- Target the wrong exchange or routing key.
- Be returned via `basic.return` because no queue matched.
- Hit a publish timeout on a particular connection.
- Still lack publisher confirm while in-flight.
- Have been confirmed and already consumer-ACKed so queue depth is 0.

Proving `eventId=evt-42` was accepted by the broker requires a **correlated publisher confirm record** (with no return) or equivalent proof, not just a snapshot of cluster health.

## 21. Metrics and SLOs: Measuring Quorum Replication Through Publisher Confirms

RabbitMQ exposes broker metrics for queues, nodes, and replication, while the application should emit **publisher-level metrics** since RabbitMQ does not know the identity of a **business outbox event** in your system.

### 21.1. Suggested Publisher Metrics

| Metric | Meaning | Usage |
| --- | --- | --- |
| `publish_confirm_ack_total` | Count of publish attempts receiving ACK | Track broker confirmations |
| `publish_confirm_nack_total` | Count of NACKed publishes | Alert on broker/queue errors |
| `publish_return_total` | Count of mandatory returns | Detect unroutable/topology drift |
| `publish_confirm_latency_seconds` | Duration publish → confirm | Monitor p50/p95/p99 during follower lag/failover |
| `publish_confirm_timeout_total` | Count of timed-out attempts | UNKNOWN; do not equate to broker loss |
| `publish_confirm_inflight` | Count of awaiting publish attempts | Backpressure/in-flight cap |
| `publish_confirm_inflight_bytes` | Total published bytes awaiting confirm | Protect RAM/network |
| `outbox_pending_count` | Events not yet broker confirmed | Publish-intent durability |
| `outbox_oldest_pending_seconds` | Age of oldest unconfirmed event | End-to-end publish SLO |
| `outbox_publish_unknown_count` | Attempts with unknown outcome | Replay/duplicate risk |
| `publisher_connection_blocked_seconds` | Time publisher spent blocked | Capacity/resource alarms |
| `publisher_channel_recovery_total` | Count of channel/generation changes | Correlation safety |

These metric names are **application suggestions**, not claims that RabbitMQ ships every one verbatim. Keep labels bounded to small sets like `exchange`, `consumer/workload`, `reason`, and queue contract; **never put `eventId` in metric labels** to avoid high cardinality.

### 21.2. Suggested Broker/Cluster Metrics

| Group | Signals or states to observe | Why it matters |
| --- | --- | --- |
| Quorum availability | Online members, available majority, leader state | Can new writes commit? |
| Raft replication | Follower lag, log/snapshot/replica health per supported metrics | Slow follower can jeopardize majority after a node fault |
| Broker resources | Free disk, memory alarm, file descriptors, socket counts | Alarms block/throttle publishing |
| Storage/WAL | Disk IO latency, WAL/segment growth, compaction | Fsync latency and disk capacity |
| Network | Inter-node RTT, loss, partitions, TCP reconnects | Quorum confirm/election latency |
| Queue | Ready/unacked, ingress/delivery rates | Backlog and consumer health |
| Internal DLX | Pending dead letters, target unavailable (when supported) | Internal replication ≠ initial publisher confirm |
| Consumers | Ack/reject rates, redeliveries, processing latency | Business completion/retry failures |

Do not invent broker metric names across versions; use the Management/Prometheus exporter matching your version and add application instrumentation where per-message telemetry is unavailable.

### 21.3. A Coherent SLO Story

```text
API accepted + order/outbox DB COMMIT     → "ACCEPTED"
Publisher confirm ACK from quorum queue  → "BROKER_CONFIRMED"
Consumer business effect DB COMMIT       → "BUSINESS_COMPLETED"
```

With a downstream payment gateway, you may also need `PROVIDER_ACCEPTED`, `CAPTURED`, and `SETTLED`. Never overload a single `SUCCESS` status across all three boundaries.

### 21.4. Valuable Alerts

- Sharp p99 confirm jump during follower lag/leader election.
- `publish_confirm_inflight` near budget for several minutes.
- Rising `publish_confirm_timeout_total` and outbox pending age breaching SLO.
- Mandatory returns > 0 after a topology deploy.
- A critical quorum queue loses majority/leader availability.
- Inter-node partition or member placement concentrated in a single AZ.
- Disk/memory alarms or surging WAL/disk latency.
- High broker ACKs alongside falling business completion (downstream issue, not broker quorum).

**Never auto-force-delete/redeclare queues** on alert; first responses are throttling admission, preserving the durable outbox, and investigating root cause.

## 22. Runbook: Publisher Receives No Confirm from a Quorum Queue

When an application throws `waitForConfirmsOrDie` timeouts or correlated confirm futures expire, **do not hastily resend the same event with a new ID**. Follow the path from application out to broker and back.

### Step 1 — Capture Publish Attempt Correlation

Locate `eventId`, outbox row, `publishAttemptId`, channel generation, publisher sequence number, exchange, routing key, vhost, message size, send timestamp, timeout, mandatory return, and confirm outcome. Avoid logging sensitive payloads.

```text
eventId          = evt-order-42
publishAttemptId = pub-019
generation       = 7
publishSeqNo     = 1042
exchange         = orders.events
routingKey       = order.created
vhost            = /quorum-lab
confirmOutcome   = UNKNOWN_TIMEOUT
```

### Step 2 — Check Topology Before Suspecting Quorum Loss

- Does the exchange exist with the right type/vhost?
- Is `orders.critical` a **quorum** queue with binding `order.created`?
- Are `mandatory=true` and returns working?
- Could an unintended queue still match, masking a missing required queue from `mandatory`?
- Did queue type/args change in a rollout causing a 406 channel error?

If `basic.return` appeared, the problem may be **routing**, not quorum replication.

### Step 3 — Inspect Queue Membership and Majority

Run read-only:

```bash
rabbitmq-queues quorum_status --vhost /quorum-lab orders.critical
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

From the output, identify the **exact queue members** and needed majority. If a 3-member queue has only one online member or it cannot reach the other two, the queue cannot commit new entries. A 3-member queue in a 5-node cluster **does not** need 3/5 of the whole cluster.

### Step 4 — Check Resources and Network

- Free disk, memory/disk alarms, and publisher `connection.blocked`?
- Network partitions, elevated RTT, or packet loss between queue members?
- Slow CPU, scheduler/IO latency, or disk writes/fsyncs?
- Leader elections or follower catch-up in broker logs?
- Excessive outstanding publishes or oversized payloads?

Do not blindly increase connection pools or prefetch when disk/network/majority is the bottleneck.

### Step 5 — Protect Data While Confirm Outcome Is Unknown

1. Never mark outbox `BROKER_CONFIRMED` just because `basicPublish()` returned.
2. Never mark outbox `FAILED_FINAL` or delete the message on confirm timeout.
3. Set `PUBLISH_UNKNOWN` with an owner/retry deadline.
4. Throttle/pause publish rate when exceeding in-flight/quotas.
5. Once the cluster recovers, **replay the same `eventId`** from outbox (with backoff+jitter).
6. Keep consumers idempotent because the first publish **may already have committed**.
7. If multiple queues received the event, account for duplicate effects in consumer groups that already got it.

### Step 6 — Verify Recovery

Re-check publisher confirms, returns, outbox oldest pending age, quorum status, broker resource alarms, consumer processing, and business state. **Low queue depth or zero app exceptions is not enough**, as the outbox may still hold `UNKNOWN` entries or consumers may not have completed business work.

### Step 7 — Postmortem

Document:

- Root cause: leader failure, minority partition, disk alarm, slow follower, topology mismatch, client callback bug, or in-flight overflow?
- Which event milestones were reached: sent, broker confirmed, business completed?
- Were there duplicate publishes/effects, and did idempotency hold?
- Do quorum size and member placement match SLA and failure domains?
- Do timeouts, in-flight budgets, and backoff fit p99 and failover duration?
- What regression test prevents recurrence?

## 23. Runbook: Leader Failover After Publisher Received ACK

If a business owner reports "confirmed messages vanished after RabbitMQ node A died," analysis must separate **broker message loss** from **messages already ACKed, expired, or dead-lettered**.

1. Collect proof of the publisher confirm ACK for the exact publish attempt and **no return**.
2. Verify the publish routed to the **intended queue**; `mandatory` does not validate every binding.
3. Verify the queue type was quorum, plus its members and replica availability at incident time.
4. Inspect consumer ACKs, unacked/redelivered counts, and business processed markers.
5. Check message TTL, queue overflow, delivery limits, DLX targets, and purge/delete/config changes.
6. Check Raft leader-election/partition logs, disk corruption, and snapshot/compaction health if applicable.
7. Reconcile event IDs between the transactional outbox and downstream inbox/business DB.
8. If an event was **successfully processed by the consumer**, do not treat `ready=0` as data loss.
9. If unprocessed and gone from the broker, open a **data integrity** incident; replay only via idempotent procedures from the source of truth rather than guessing.
10. Never corrupt quorum membership or restore an old replica against runbooks, as doing so can worsen the outage.

### Two Questions to Close the Incident

**What guarantee did the broker give?** Was there a publisher confirm ACK for the right event/route, and did quorum remain within the fault model afterward?

**Did business processing complete?** Is there a unique inbox marker/committed business effect, or is the event sitting in outbox/DLQ/`UNKNOWN` awaiting processing?

Both questions must be answered with **independent evidence**, never solely from one queue-depth metric.

## 24. Scenario and Publisher Confirm Outcome Matrix

| Scenario | Replication/routing state | What publisher observes | Application decision |
| --- | --- | --- | --- |
| 3 members, leader A + follower B committed | Reached 2/3 majority | ACK can arrive | `BROKER_CONFIRMED` |
| 3 members, A+B committed, C lags | Majority already reached | ACK **need not wait for C** | Monitor C lag; do not treat as failed publish |
| 3 members, follower C lost, A+B healthy | Still 2/3 | Confirms can keep succeeding | Degraded HA; prioritize restoring C |
| Leader A dies, B+C retain majority | Election then resume | Confirm delayed/NACK/timeout depending on stage | Preserve outbox, handle unknown |
| Leader A dies before quorum commit | Entry not yet safe | No reliable ACK | Replay same event ID after recovery |
| Leader A dies after commit before client ACK | Entry safe, response lost | Client sees UNKNOWN | Idempotent replay may duplicate |
| 3 members, only one online | No majority | Wait/timeout/fail | Pause admission; do not promise success |
| Partition A vs. B+C | Minority cannot commit | Publishes via A may time out | Switch connection/leader per supported recovery |
| Slow follower disk outside required majority | Another majority healthy | ACK can still arrive | Monitor lag/capacity |
| Slow disk/IO across majority | Replication/commit slow | Confirm latency rises | Rate-limit, check disk/network |
| Disk/memory alarm | Publishing blocked/throttled | In-flight rises, timeouts | Durable outbox, backpressure |
| Exchange has no matching queue, `mandatory=false` | Replicated to zero queues | ACK can still arrive | Do not treat ACK as delivered |
| Exchange has no matching queue, `mandatory=true` | Unroutable | RETURN then ACK | Report `UNROUTABLE`, fix topology |
| Exchange routes to Billing yet misses Audit | Billing can confirm, Audit misses | ACK can arrive, **no return** | Topology contract test; do not assume "all groups got it" |
| Exchange routes to two quorum queues, one lacks majority | Only one target committed | Confirm may stall/unknown | Replay may duplicate at already-committed target |
| Consumer ACKs early before DB commit | Broker may remove message | Publisher already got ACK | Fix consumer transaction/ACK order |
| Consumer commits DB then ACK lost | Broker may redeliver | Publisher already got ACK | Consumer deduplicates by `eventId` |
| TTL expires after confirm | Message leaves queue validly | Publisher already got ACK | Do not call it replication data loss |
| Queue purged/deleted after ACK | Data removed by operator action | Publisher already got ACK | Audit and ownership; do not blame quorum commit |
| DLX missing target after consumer reject | Internal DLX may drop dead letter per strategy | Initial publish ACKed | Inspect DLX strategy/target |
| Publish ACK lost yet record safe | Message may remain and get processed | Client sees UNKNOWN | Same event ID, outbox + idempotency |

### Three-State Rule on the Publisher

```text
BROKER_CONFIRMED:
  positive confirm + no mandatory return + expected route contract

PUBLISH_FAILED_TO_ROUTE / DEFINITIVE_NACK:
  return or NACK with evidence; fix root cause and retry boundedly

PUBLISH_UNKNOWN:
  timeout, connection close, ambiguous write
  → retain outbox; retry stable eventId; deduplicate at consumer
```

Never merge `PUBLISH_UNKNOWN` and `DEFINITIVE_NACK`: **when the outcome is unknown, the data may already be replicated**, whereas NACK means the broker reported it could not confirm the publish as successful. In both cases, retries must tolerate duplicates at any downstream stage that might already have received the message.

## 25. Lab Suite: Quorum Publisher Confirms and Replication

**Mandatory environment:** a development/test RabbitMQ cluster with **three real nodes**, vhost `/quorum-lab`, synthetic queue/quorum messages only, and approved operator access. Exercises intentionally making a leader/follower unavailable, partitioning the network, or injecting errors **must run only on an isolated test cluster**—never disrupt production or shared clusters. Record `eventId`, publish attempt, membership, confirm outcome, and queue/business result for every exercise.

### Exercise 1 — Inspect Actual Quorum Membership After Declaration

1. Prepare test cluster A/B/C and vhost `/quorum-lab`.
2. Run Java `DeclareQuorumLab` from section 12.
3. Run `rabbitmq-queues quorum_status --vhost /quorum-lab orders.critical`.
4. Record the actual leader, followers, and members.
5. Verify `x-queue-type=quorum`, durable, and binding `order.created`.
6. Compute the required quorum.

**PASS:** actual membership is 3 members matching the environment, majority=2, not assumed from the cluster name.

### Exercise 2 — Publisher ACK Succeeds with Sufficient Quorum

1. Use Java `SingleConfirmedQuorumPublish` to publish event `lab-02`.
2. Set `deliveryMode=2`, `mandatory=true`, and enable `confirmSelect`.
3. Observe `BROKER_CONFIRMED`.
4. Verify the message reached the queue (pause consumer before the test or record processed ID).
5. Keep publisher confirm ACK logs separate from consumer business ACK logs.

**PASS:** broker confirms before the app considers the publish safe; never claim business completed before consumer commit.

### Exercise 3 — `basicPublish()` Returns Without Confirm

1. Create a simple publisher that only calls `basicPublish()` and returns **without enabling confirms**.
2. Compare against a publisher using `confirmSelect()` and waiting.
3. Simulate a connection failure before confirm in the lab cluster.
4. Record state `PUBLISH_UNKNOWN`, never `BROKER_CONFIRMED`.
5. Verify readiness/business status is never promoted solely because the publish call returned.

**PASS:** understands Java call success does not prove majority replication.

### Exercise 4 — `mandatory=true` Catches a Missing Binding

1. On a **dedicated lab** exchange/queue lacking a `test.unknown` binding, publish `lab-04`.
2. Enable confirm mode, `mandatory=true`, and a return listener.
3. Observe `basic.return` followed by publisher confirm ACK per broker protocol.
4. Verify the app **does not** mark the event as delivered.
5. Add the lab binding, publish another event, and verify routing and ACK.

**PASS:** ACK is never mistaken for "entered quorum queue" when the exchange routed to zero queues.

### Exercise 5 — `mandatory` Misses One Missing Queue Out of Two

1. Create `billing.lab` and `audit.lab` quorum queues behind a fanout/topic exchange.
2. Bind Billing only, **intentionally omitting Audit**.
3. Publish `lab-05` with `mandatory=true`.
4. Observe publisher ACK with no `basic.return` because Billing received it.
5. Verify the Audit queue did not receive the event.
6. Add the binding and run a topology contract test.

**PASS:** understands `mandatory` checks "no queue received," not "every intended group received."

### Exercise 6 — One Follower Stops, Majority Remains

1. Healthy 3-member test cluster A/B/C.
2. Identify the leader via `quorum_status`.
3. Only in an **isolated test cluster**, temporarily make **one follower** unavailable (without wiping data/disk).
4. Ensure the leader and remaining follower stay connected (2/3).
5. Publish events with confirms, recording latency/outcomes.
6. Restore the follower and observe replication catch-up in metrics.

**PASS:** publisher confirms can continue while majority holds; latency/redundancy may shift.

### Exercise 7 — Stop Leader, Let B/C Re-Elect

1. On test cluster A/B/C, identify the current leader.
2. Publish a stream `lab-07-*` using async confirms, maintaining the seq map.
3. Stop the test leader via approved chaos harness without disrupting B/C.
4. Observe leader election, confirm ACK/NACK/timeout, and channel recovery.
5. Restore the old leader and check business event IDs and `quorum_status`.
6. Replay inconclusive outbox events using **the same eventId**.

**PASS:** never assumes all in-flight publishes failed; handles `UNKNOWN` and duplicates.

### Exercise 8 — Lose Majority

1. 3-member test cluster; note counts/leader/`quorum_status`.
2. In the isolated test environment, make **two members unable to participate in majority**.
3. Publisher sends a **very small number** of synthetic messages with a finite confirm timeout.
4. Observe inability to guarantee ACKs for new writes without majority; app transitions to `PUBLISH_UNKNOWN` or error accordingly.
5. Verify **no unbounded in-flight growth** and durable outbox retention.
6. Restore the two members and verify re-election/replication plus idempotent replay.

**PASS:** without majority, new writes cannot be safely confirmed; never attempt destructive force reconfiguration.

### Exercise 9 — Late ACK After Publisher Timeout

1. On a test broker, introduce artificial latency on the network path or mock consumer confirm timing to simulate **the app missing the response before timeout**.
2. Relay marks `UNKNOWN` after timeout while preserving the outbox row.
3. If the late ACK matches the same channel generation, the repository may reconcile the attempt.
4. If a new generation was already created, stale callbacks must not overwrite it.
5. Replay the same ID and verify consumer deduplication if duplicated.

**PASS:** timeouts do not yield false negatives claiming "broker definitely never committed."

### Exercise 10 — `multiple=true` Settles Multiple Publish Sequences

1. Enable `channel.confirmSelect()` and async listeners.
2. Publish `evt-10a`, `evt-10b`, `evt-10c` on one channel owner thread.
3. Record each `getNextPublishSeqNo()` before publishing.
4. Unit-test `ACK(seq=2,multiple=true)` using a mock tracker.
5. Verify the first two entries resolve while the third stays pending.
6. Test `NACK(seq=3,multiple=false)` and a different generation.

**PASS:** no entries missed or wrongly settled across channel generations.

### Exercise 11 — Publish to Multiple Quorum Queues

1. Create two quorum queues `billing.lab` (3 members) and `audit.lab` (3 members) on the test cluster.
2. Bind the same event to both.
3. Publish with confirms and record the event ID.
4. Simulate one queue lacking majority **only if the lab has sufficiently isolated topology to do so safely**; otherwise mock.
5. Observe confirm behavior when one queue has not accepted the message.
6. Replay the same event ID; verify the consumer that already processed it causes no duplicate effect.

**PASS:** multi-queue confirm is not treated as an atomic distributed commit across two queues.

### Exercise 12 — Difference Between Publisher Confirm and Consumer ACK

1. Publish `lab-12` to a quorum queue and get publisher ACK.
2. Let a consumer receive with manual acknowledgement.
3. Write the business effect to DB, and right after commit **close the connection before sending consumer ACK**.
4. Let the broker redeliver the event to a new consumer.
5. Verify the processed marker/unique business key prevents a duplicate effect.
6. ACK the new delivery on the proper channel.

**PASS:** even with a valid publisher ACK, consumer redelivery can still occur.

### Exercise 13 — Premature Consumer ACK

1. On a lab queue, have the consumer call ACK **before DB commit**.
2. Simulate a crash right after ACK.
3. Observe the broker may not redeliver the message even though the publisher received confirm.
4. Fix code to **commit before ACK**.
5. Repeat the chaos test to confirm zero lost business effects.

**PASS:** understands quorum replication cannot rescue premature ACK mistakes.

### Exercise 14 — Disk/Resource Alarm and Bounded Publisher

1. Use a controlled mock for `connection.blocked` or a test cluster with **safe** alarm thresholds (never fill production disks).
2. Cap in-flight publish attempts at 100 and enforce an outbox backlog quota.
3. When blocked/confirms slow, stop admitting into the RAM queue and retain the durable outbox.
4. Verify timeouts record `UNKNOWN` without dropping events.
5. On recovery, ramp up with backoff/jitter and verify queue/broker metrics.

**PASS:** never spawns unbounded connections/futures to bypass alarms.

### Exercise 15 — Spring AMQP CorrelationData and Returns

1. Enable `publisherConfirmType=CORRELATED`, `publisherReturns=true`.
2. Set `RabbitTemplate.mandatory=true`.
3. Send an event over a valid binding; check future `isAck()==true` and returned `null`.
4. Send over an unmatched routing key; inspect returned metadata and confirm behavior.
5. Trigger a mock/lab timeout; verify outbox transitions to `UNKNOWN`.
6. Keep `messageId=eventId` stable, varying only per-attempt `CorrelationData` ID.

**PASS:** never reports success when unroutable or when the future is inconclusive.

### Exercise 16 — Outbox Relay Crashes After Broker Commit Before DB Status Update

1. Create order + outbox `evt-16` inside one PostgreSQL transaction.
2. Relay publishes and receives publisher confirm ACK.
3. **Intentionally crash the relay before updating outbox status**.
4. A new relay claims the row after lease timeout and republishes the same ID.
5. Consumer uses a `(consumerGroup,eventId)` marker inside its transaction.
6. Verify exactly one business effect and the outbox eventually reaches `BROKER_CONFIRMED`.

**PASS:** quorum confirms + outbox guarantee recoverable publishing, yet consumers must still be idempotent.

### Exercise 17 — TTL/DLX After Publisher ACK

1. Create a test source quorum queue with appropriate TTL/DLX.
2. Publish a persistent message and receive publisher ACK.
3. Let TTL expire in the lab and observe the message being dead-lettered/routed per policy.
4. Verify source `ready=0` is not proof that initial replication failed.
5. Compare at-most-once and at-least-once DLX semantics on the test version when supported.

**PASS:** initial publisher confirm **differs** from subsequent internal DLX target confirmation.

### Exercise 18 — Verifying Failover Across Failure Domains

1. List the nodes/AZs/racks/disks hosting queue members in the lab.
2. Model 3 members spread across 3 failure domains (if the lab supports it).
3. Compare a "single node failure" assumption against a "single AZ failure."
4. Assess surviving quorum if members sharing an AZ are lost.
5. Document the placement checklist and actual membership management workflow.
6. Never run destructive AZ network chaos in production.

**PASS:** understands 3 replicas in one failure domain are **not** equivalent to 3 independent domains.

### Final Lab Sign-Off Table

| Category | Evidence of passing |
| --- | --- |
| Quorum arithmetic | Distinguishes 2/3, 3/5, queue members vs. cluster nodes |
| Publish ACK | Only after quorum accepted; does not await all followers |
| Routing | Both mandatory returns and binding contracts checked |
| Leader failure | Before/after commit handled properly with `UNKNOWN` |
| Minority partition | No false positives claiming "quorum confirmed" |
| Async mapping | ACK/NACK/`multiple` accurate per seq/generation |
| Java/Spring | Confirm/return/timeout properly distinguished |
| Outbox | Stable IDs, duplicate-safe retries |
| Consumer | Commits business state before manual ACK |
| TTL/DLX | Never confuses publisher confirm with dead-letter confirm |
| Backpressure | Bounded in-flight count/bytes, circuit/retry budgets |
| Operations | Zero destructive production commands |

## 26. Case Study: "Publisher Timed Out So We Resent" and Duplicate Fallout

An Order Processing system has three RabbitMQ nodes A/B/C, quorum queue `orders.critical` with three members, routed from `orders.events` by key `order.created`. Order API publisher enables `confirmSelect`, yet **if no ACK arrives within 3 seconds**, it mints a new `eventId` and republishes. The Inventory consumer deduplicates only by `eventId`, lacking a unique reservation operation key.

### 26.1. Illustrative Incident Timeline

```text
10:00:00.000  Order DB commits order-42 + outbox event evt-A.
10:00:00.010  Publisher sends evt-A via orders.events.
10:00:00.020  Leader A receives and replicates to B and C.
10:00:00.050  A+B reach 2/3; message evt-A is committed.
10:00:00.060  A dies before publisher receives confirm ACK.
10:00:03.010  Publisher hits 3s timeout → wrongly concludes "evt-A was lost".
10:00:03.015  Publisher generates eventId=evt-B for the same OrderCreated.
10:00:03.030  B/C have elected a new leader; evt-B is committed.
10:00:04.000  Inventory processes evt-A, creating reservation RES-1.
10:00:04.100  Inventory processes evt-B, thinking it is another event, creating RES-2.
10:01:00.000  Order API sees a healthy queue, yet inventory was reserved twice.
```

The timeline is a **simulation**, not a guarantee of RabbitMQ election/confirm timings. The critical point is that **evt-A was already quorum-committed**, yet the publisher **did not see the confirm**, triggering a retry that failed to preserve logical identity.

### 26.2. Layer-by-Layer Breakdown

| Layer | What actually happened? | Correct conclusion |
| --- | --- | --- |
| Publisher | Saw no confirm after 3 seconds | `PUBLISH_UNKNOWN`, not confirmed lost |
| Broker quorum | A+B committed `evt-A` | Raft quorum preserved data across leader failover per fault model |
| Recovery | B/C held majority and elected leader | Resumed serving committed entries |
| Publisher retry | Minted `evt-B` for the same logical event | Broken identity; risked duplicate business request |
| Inventory consumer | Deduplicated by `eventId`; `evt-A` ≠ `evt-B` | Could not prevent double reservation |
| Business invariants | Lacked unique `(orderId, RESERVE, reservationRequestId)` | Two reservations were allowed |

**Never blame this incident as "quorum queue duplicated the message."** RabbitMQ accepted **two publishes** with two distinct event IDs as sent by the publisher. Quorum replication does not make the broker infer they represent **the same inventory reservation request**.

### 26.3. Correct Design

```mermaid
flowchart TB
    API["CreateOrder(order-42)"] --> T["DB transaction<br/>order + outbox(evt-42)"]
    T --> RELAY["Outbox relay"]
    RELAY -->|"publish(evt-42)"| Q["orders.critical<br/>3-member quorum"]
    Q --> MAJ["Majority commit"]
    MAJ -. "Confirm ACK lost" .-> RELAY
    RELAY -->|"UNKNOWN -> retry SAME evt-42"| Q
    Q --> CON["Inventory consumer"]
    CON --> DEDUP["Unique consumerGroup+evt-42"]
    DEDUP --> OP["Unique reservation business key"]
    OP --> ONCE["Only one reservation effect"]
```

**How to fix:**

1. **Outbox creates the event ID once inside the transaction**: `evt-42` stays invariant across leader failovers and publisher retries.
2. Confirm timeout transitions to `PUBLISH_UNKNOWN` and retains the outbox record without changing its ID.
3. Upon broker recovery, the relay resends **the exact same `messageId`/`eventId`**.
4. Inventory consumer uses a **unique event-dedup key** inside the same transaction as its business effect.
5. Add a **reservation operation ID** and business uniqueness to prevent two logical events with different IDs from reserving stock twice.
6. Check `mandatory`/returns and topology contracts so confirms never come from an unintended route.
7. Cap concurrent publishes and retry rates; avoid a storm right after election.
8. Monitor `confirm_latency`, `PUBLISH_UNKNOWN`, outbox age, and duplicated business request counts.

### 26.4. Post-Fix Verification

| Fault injection | Expectation |
| --- | --- |
| Leader dies after quorum commit before confirm delivery | Outbox `UNKNOWN`, retry same ID, one reservation |
| Leader dies before quorum commit | Relay replays same ID, eventually one reservation |
| Late confirm arrives from old channel | Stale generation does not overwrite current state |
| One follower lags while two members retain majority | Confirms can still succeed |
| Missing binding, `mandatory=true` | Return → not marked delivered |
| Two queues routed same event, one target slow | Never interpret timeout as rolling back all queues |
| Consumer DB commits then ACK lost | Redelivery deduplicated, effect not repeated |
| DLQ replay after failover | Stable `eventId` and reservation key guard business state |

### 26.5. Lessons Learned

**Quorum confirms and idempotency solve two complementary problems.** Quorum confirm tells the publisher the broker stored the message **safely inside the consensus group**; idempotency protects the business when the producer or broker **resends/redelivers** the same logical event. Lacking a confirm response means **state is uncertain**, never license to mint a brand-new business operation.

## 27. Review Questions and Reasoning Exercises

1. Does `basicPublish` returning without an exception prove the leader committed the message to the quorum queue?
2. Why are publisher confirms more important than merely setting `deliveryMode=2` and `durable=true`?
3. For a 3-member quorum queue, how many members are required for a majority?
4. For 5 members, how many? How many member losses are tolerated at most while remaining reachable?
5. A cluster has 7 nodes, yet a queue has only 3 members. What is that queue's quorum?
6. Leader A and follower B have confirmed an entry while C lags. Can the publisher be ACKed?
7. When only one member of a three-member queue is online, can it safely commit new writes on its own?
8. If the leader dies before a message achieves majority commit, is the message guaranteed to exist on the new leader?
9. If the leader dies **after** quorum commit yet before the publisher receives ACK, what state does the publisher see?
10. Why must `PUBLISH_UNKNOWN` retry using **the same `eventId`**?
11. How does publisher confirm `basic.nack` differ from consumer `basic.nack(requeue=true)`?
12. What problem does `basic.return` solve? Why can `basic.ack` still follow `basic.return`?
13. Does `mandatory=true` prove a message reached **every** intended business queue?
14. An exchange routes to a 3-member quorum queue and a 5-member quorum queue. Is there a combined 5/8 Raft majority across both queues?
15. If target Billing committed while Audit has not confirmed, publisher times out and replays. Does Billing need idempotency?
16. What scope does a publisher confirm `deliveryTag` belong to? Is it a business ID?
17. What does `multiple=true` with tag 102 mean if outstanding sequences are 100, 101, 102, 103?
18. When a new publisher channel is created after reconnect, can sequence IDs from the old channel be reused for correlation?
19. Why should you never republish directly inside a Java confirm callback thread?
20. Why not share a single `AtomicBoolean returned` across multiple outstanding publishes?
21. What configuration does Spring AMQP's `getReturned()` require to be reliable?
22. Should a `RabbitTemplate` future ACK + non-null returned message be treated as publish success?
23. Can a quorum queue confirm after a **majority**, or must every replica write first?
24. Why might a lagging follower barely impact confirms while another follower stays healthy?
25. What happens when a minority partition tries to accept publish writes?
26. How do quorum member count and cluster node count differ?
27. Does adding a new RabbitMQ node to the cluster automatically grow members for all quorum queues?
28. Why don't 4 members increase tolerated faults compared to 3?
29. Why does publisher confirm latency depend on network RTT, disk, and replication?
30. How does Little's Law help estimate outstanding confirms?
31. If `publish_confirm_inflight` climbs indefinitely during majority loss, how should the publisher respond?
32. Should `connection.blocked` be worked around by opening additional connections?
33. Which two failure windows do the outbox transaction and broker confirms protect?
34. Can an outbox relay crash **after ACK** yet **before DB status update** cause duplicates?
35. Should consumer manual ACK be sent before or after business transaction commit?
36. Does a publisher ACK prove the consumer ACKed and business processing completed?
37. How does quorum publisher confirm differ from quorum queue at-least-once dead-lettering?
38. A message was publisher-confirmed yet source `ready=0`: give at least three causes other than quorum data loss.
39. When leader election occurs, should an unconfirmed publish be considered definitely failed or unknown?
40. In a postmortem, what evidence distinguishes broker loss, route mismatch, consumer ACK, and business duplicates?

### Focused Answer Key Hints

1. **No**, only confirmation on the client path.
2. Confirms provide proof the broker processed/persisted per queue semantics.
3. **2/3**.
4. **3/5**, tolerating up to two member failures while connected.
5. **2/3**, not 4/7.
6. **Yes**, because of majority.
7. **No**, lacking majority.
8. **No**, uncommitted entries may be discarded during log reconciliation.
9. **UNKNOWN**, though the message may still be safe.
10. So the consumer recognizes replays/duplicates for the same logical event.
11. Publisher reports on publish; consumer reports on delivery/requeue.
12. Returns an unroutable mandatory message; broker still ACKs since it processed the publish.
13. No, it only checks that zero queues matched.
14. No, each queue has its own quorum group.
15. Yes, because replay can produce a duplicate in Billing.
16. Publishing channel sequence, not a business ID.
17. Confirms all outstanding `<=102`; 103 stays pending.
18. No, correlate under the new channel generation.
19. To avoid blocking I/O callbacks or deadlocking.
20. Return correlation must be per-message/attempt.
21. `CORRELATED` confirm type, publisher returns enabled, `mandatory=true`.
22. No, **`UNROUTABLE`**.
23. Majority suffices.
24. Leader + healthy follower satisfy quorum.
25. Cannot safely commit new writes; clients may time out/fail.
26. Majority is calculated per queue members.
27. No; requires membership management.
28. Quorum 3/4 still tolerates only 1 failure.
29. Committing requires leader, replication, and disk/network.
30. Outstanding ≈ throughput × average confirm latency.
31. Bound pending map, pause admission, rely on durable outbox/recovery.
32. No; broker resource alarms must not be bypassed by opening more connections.
33. DB commit before publish; broker outcome before marking DB confirmed.
34. Yes, via relay replay.
35. **After** commit/durable handoff.
36. No.
37. One is inbound publisher → queue; the other is source DLX → target queue(s).
38. Consumer ACK, TTL expiry, DLX/drop per policy, purge/delete.
39. Unknown when lacking a definitive conclusion.
40. Event ID, attempt ID, confirms/returns, quorum status, routing, policies, consumer ACK, and business DB state.

## 28. Production Deployment Checklist

| Question | Acceptance criterion |
| --- | --- |
| Queue type verified as quorum? | `x-queue-type=quorum`, verified live on broker |
| Quorum queue declared durable/non-exclusive properly? | Yes, matching queue type constraints |
| Checked **actual group size/members** instead of counting cluster nodes? | Yes, leader/followers inspected |
| Group size 3/5 meets failure tolerance? | Majority calculation and failover test performed |
| Members spread across independent failure domains? | Node/AZ/storage placement reviewed |
| Aware adding cluster nodes does not auto-grow queue members? | Membership ownership/procedure in place |
| Publisher enables `confirmSelect` on every publishing channel? | Yes, automatically re-enabled after channel recovery |
| Spring AMQP uses `CORRELATED` confirms properly? | Yes, publisher confirm future/callback handled |
| Messages durable/persistent per contract? | Yes, considering DLX/other queue types |
| Publisher sets `mandatory=true` and handles returns? | Yes, never marks success when unroutable |
| Binding/topology contracts tested automatically? | Yes, catches missing consumer groups/queues |
| Distinguishes ACK, NACK, RETURN, UNKNOWN? | Clear outcome model and state transitions |
| `BROKER_CONFIRMED` written only on valid positive confirm for attempt? | Correlation + generation enforced |
| Timeouts not treated as definitely uncommitted? | `PUBLISH_UNKNOWN` state implemented |
| Same logical event keeps stable `eventId`/`messageId` across retries? | Transactional outbox in place |
| Outbox event created inside business DB transaction? | Yes, no DB-commit-before-publish gap |
| Stale callbacks cannot overwrite newer workers? | Generation/fencing and unique attempt ID enforced |
| Java async confirms handle `multiple=true` properly? | Unit tests cover ACK/NACK ranges |
| Return callbacks correlated per message? | Yes, no global boolean for multiple in-flight messages |
| No publishing/DB blocking inside client I/O callbacks? | Bounded executor/worker handoff used |
| In-flight count and byte limits enforced? | Yes, tested under quorum loss/latency spikes |
| Confirm timeout, retry budget, and backoff+jitter configured? | Yes, tuned to SLO/failover |
| Backpressure on `connection.blocked` or resource alarms? | Yes, never opens unlimited connections |
| Confirm p50/p95/p99 and NACK/RETURN/UNKNOWN monitored? | Application metrics and alerts active |
| Quorum members/leader/majority monitored? | Management/CLI/API metrics active |
| Disk/WAL/fsync/network RTT/AZ placement checked? | Capacity dashboard present |
| Lab tested single follower failure? | Yes, 2/3 majority retained, confirms continue when conditions hold |
| Lab tested leader election? | Yes, in-flight unknown and duplicates handled |
| Lab tested lost majority? | Yes, isolated test only, no force-reconfigure |
| Understands confirm does not wait for all replicas? | Follower lag test done |
| Understands publisher confirms await acceptance by all target queues? | Yes, without assuming distributed atomic commit |
| Distinguishes publisher confirm from consumer ACK? | Yes, separate states tracked |
| Consumer sends manual ACK after business commit? | DB transaction + idempotency marker present |
| Consumer handles duplicates after outbox relay crash? | Unique event/business operation key present |
| DLX/retry/TTL/delivery-limit analyzed post-publisher ACK? | Yes, initial confirm not confused with retention |
| Verified correctness of DLQ re-drive long after confirm? | Retention and business invariants checked |
| Runbooks exist for stuck publishes/leader failover/missing bindings? | Operator ownership and escalation defined |
| Backup/DR strategy exists outside queue replication? | Yes, quorum not treated as whole-cluster backup |
| vhost/TLS/certs/RBAC secured without logging sensitive bodies? | Least privilege, cluster operations audited |
| Regression test for "confirm ACK lost then producer retries"? | Yes, still yields one business effect |
| SLO separates `ACCEPTED`, `BROKER_CONFIRMED`, `BUSINESS_COMPLETED`? | API/business monitoring reflects true semantics |

### Code Review Checklist for Publishers

Before approving a critical change, reviewers should ask:

1. Is the **producer → exchange → queues** path covered by binding tests?
2. When does the system mark **broker confirmed** — on `basicPublish` return or confirm ACK?
3. On **confirm timeout after quorum commit**, does the retry reuse **the same event ID**?
4. When a source exchange routes to **multiple queues**, are publisher confirm success and business completion distinguished?
5. On leader failover, can pending correlation bleed across into a **new channel generation**?
6. If quorum is lost for 5 minutes, are pending maps, threads, and bytes bounded?
7. If **publisher ACK is lost** yet consumers processed it, does a business unique constraint prevent double side effects?
8. Are both `mandatory` returns **and** topology contracts checked so misrouted publishes aren't falsely marked succeeded?
9. Do dashboards/alerts exist for `PUBLISH_UNKNOWN` and oldest outbox age?
10. Have chaos tests on a **dedicated cluster** proved recovery without deleting unprocessed data?

Failing to answer any of these questions means the application lacks sufficient end-to-end data safety evidence for critical workloads.

## 29. Summary

**Publisher confirms are the application-facing interface for data safety at the RabbitMQ layer.** With a quorum queue, a publish is confirmed as successful only once the message has been **accepted/confirmed by a majority (quorum) of the queue's members** via consensus. A 3-member queue needs **2/3**, and a 5-member queue needs **3/5**; it neither waits for every follower to catch up nor counts every node in the cluster.

When a leader fails **before** quorum commit, the entry may not be preserved. When a leader fails **after** commit yet the publisher ACK is lost, the data may remain safe while the client observes **`PUBLISH_UNKNOWN`**. Thus timeouts can never prove message loss; **transactional outbox, stable event IDs, and idempotent consumers** are essential. When majority is lost, quorum queues choose **not to confirm unsafe writes**, trading availability to preserve safety under the failure model.

For proper implementation, publishers need `confirmSelect` or Spring correlated confirms, handling of **ACK/NACK/RETURN/UNKNOWN**, `mandatory=true` plus topology verification, correlation by channel generation, bounded in-flight budgets, and backpressure. **Consumer ACKs, DB commits, dead-letter transfers, and business completion are separate boundaries** — none can be replaced by a single publisher ACK.

**Proof of a sound system** comes from combining: healthy queue majorities; publisher confirms accurately correlated to outbox events; no lost publish intent on crash; idempotent consumer handling of all replays; and business completion or durable error/reconciliation tracking. Quorum replication protects the broker against certain node faults, yet cannot fix broken routing, premature ACKs, duplicate side effects, or missing backups/DR.

### References

- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft-based replication, majority, confirm semantics, group size, durability, membership, dead-lettering.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm timing per queue type, mandatory returns, multiple flags, independent consumer ACK.
- [RabbitMQ – Publishers](https://www.rabbitmq.com/docs/publishers): publisher data safety, confirm strategies, backpressure, and client responsibilities.
- [RabbitMQ – Reliable Publishing with Publisher Confirms (Java Tutorial 7)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): sync/batch/async confirms, sequence maps, and callback pitfalls.
- [RabbitMQ – Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): Raft leader election, minority/majority behavior, diagnostics.
- [RabbitMQ – How Are the Messages Stored? Not in Memory!](https://www.rabbitmq.com/blog/2025/01/17/how-are-the-messages-stored): quorum message persistence and majority fsync.
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability): recovery, lost confirms, client responsibilities.
- [RabbitMQ – Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms and connection blocking.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): durability, queue types, message lifecycle.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing and internal republish limits.
- [RabbitMQ – Monitoring](https://www.rabbitmq.com/docs/monitoring): broker/queue/node monitoring and health.
- [RabbitMQ – `rabbitmq-queues` Manual](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `quorum_status` and quorum membership operations.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel confirm APIs, connections, consumer acknowledgements.
- [Spring AMQP – RabbitTemplate and Publisher Confirms](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated publisher confirms, returns, correlation futures.
- [Spring AMQP – CorrelationData Javadoc](https://docs.spring.io/spring-amqp/docs/4.0.0-M1/api/org/springframework/amqp/rabbit/connection/CorrelationData.html): `getFuture()`, `getReturned()`, and confirm correlation.
- [PostgreSQL – INSERT/ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): transaction-safe dedup marker for consumers.
