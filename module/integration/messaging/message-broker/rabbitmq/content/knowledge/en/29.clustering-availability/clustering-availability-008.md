# Network Partitions and the Trade-Off Between Consistency and Availability

## Learning Objectives

A multi-node RabbitMQ cluster cannot automatically serve every request seamlessly when network links between nodes break. A **network partition** occurs when nodes remain running yet cannot reach some other nodes. This is especially hazardous because each side may still accept AMQP connections from publishers/consumers while lacking enough members to commit distributed state.

This lesson belongs to the **Clustering and Availability** chapter of the RabbitMQ module, building on exchanges, queues, bindings, routing, publisher confirms, consumer acknowledgements, and quorum queues. After this lesson, you will be able to:

1. Distinguish inter-node network faults between **broker nodes**, **client → broker** connection errors, crashed nodes, and whole-cluster outages.
2. Explain the trade-off between **consistency** and **availability** during a partition under the CAP theorem.
3. Calculate **quorum majority** for Raft and distinguish **Khepri metadata** quorum from each **quorum queue/stream**'s quorum.
4. Predict behavior when a leader or follower is isolated: leader election, publishing, confirms, consumer delivery, and redelivery.
5. Recognize the major change from **RabbitMQ 4.3+: Khepri is mandatory, and legacy Mnesia partition-handling modes were removed**.
6. Design producers/consumers with reconnects, deadlines, outboxes, publisher confirms, and idempotency.
7. Detect, monitor, simulate network partitions on a lab cluster of at least 3 nodes, and recover safely.
8. Select appropriate topologies, replica placements, failure domains, and SLOs instead of blindly sacrificing data safety.

> **Scope:** RabbitMQ AMQP 0-9-1 clusters with quorum queues and Raft components; notes on classic queues/Streams are included for comparison. Exact mechanisms and admin commands depend on **RabbitMQ version**. This lesson clearly separates RabbitMQ **4.3+** from **4.2 and earlier Mnesia** clusters—never apply legacy recovery steps to Khepri.

## 1. What Is a Network Partition?

Suppose a cluster has three brokers:

```text
          Before failure:
       rabbit@node-a
           /   \
          /     \
 rabbit@node-b -- rabbit@node-c

          After failure:
 rabbit@node-a       rabbit@node-b -- rabbit@node-c
   (1 node)                   (2 nodes)
      |                           |
 publisher A                publisher B
   TCP still works            TCP still works
      X ------ inter-node link ------ X
```

After the fault, **node-a cannot communicate with node-b/node-c**. Applications connecting directly to node-a can still open TCP sockets and observe the RabbitMQ process running. Yet if node-a lacks a **majority of Raft members** for the target resource, consensus-dependent operations cannot complete on node-a.

This differs completely from a consumer losing network access to the broker while **brokers communicate normally**.

| Scenario | Broken link | Main consequence | How to inspect |
| --- | --- | --- | --- |
| Client loses TCP | App ↔ broker | Client timeouts/reconnects; confirm or ACK may be lost | App logs, connection metrics, client heartbeats |
| Broker network partition | Broker A ↔ broker B/C | Raft leader election, lost quorum in some subgroups | `cluster_status` from multiple nodes, Raft logs, queue members |
| Broker process dies | One node stops | Remaining side may keep majority | Node readiness, `cluster_status`, queue quorum |
| Broker suspended / VM paused | Node temporarily stops communicating | May be detected as a partition | Host/hypervisor events, Raft election logs |
| Full cluster power outage | All nodes stop | No transaction service until enough nodes boot | Recovery runbook, disk/metadata health |
| Asymmetric / slow link | One-way or high-latency comms | Timeouts, false suspicion, election churn | TCP/network telemetry, packet loss, latency |

A client can connect to **a node not holding the queue leader**; the broker forwards operations to the leader if connectivity and Raft state permit. Thus an AMQP connection's `isOpen()` returning `true` **does not guarantee** a specific queue is available.

## 2. CAP Trade-Off: Both Sides Cannot Stay Fully Available for Everything

CAP states that during a genuine **network partition**, a distributed system cannot simultaneously guarantee:

- **Consistency (C):** operations observe a single consistent history (in Raft/Khepri/quorum queues, updates require consensus to maintain an accepted history).
- **Availability (A):** every valid request receives a non-error response from any surviving node, even an isolated one.
- **Partition tolerance (P):** the system must cope with nodes becoming unreachable from one another.

In practice, you cannot "turn off P" via a broker flag. Once the network splits, RabbitMQ must choose how to handle operations that cannot be confirmed by quorum.

**Raft prevents both sides from committing conflicting histories**, accepting that any side lacking a majority may pause publishing/acking or metadata updates. This trades **reduced availability for certain operations to preserve consistency and data safety**, not shutting down the entire RabbitMQ process immediately.

```mermaid
flowchart TD
    A["Network partition occurs"] --> B{"Does Raft component have<br/>a reachable majority?"}
    B -->|"Yes"| C["Leader can be elected / retained"]
    C --> D["Publish/ACK/metadata updates<br/>can continue per queue conditions"]
    B -->|"No"| E["Insufficient votes to commit"]
    E --> F["Wait, timeout, NACK, or error<br/>depending on operation and client"]
    F --> G["Do not pretend write succeeded"]
```

### CAP Is Not a Single On/Off Switch for Every RabbitMQ Operation

Do not lump everything under "cluster is CP" assuming **every API** freezes on the minority side. In RabbitMQ 4.3+, **Khepri metadata**, **quorum queues**, and **stream coordinators** all use Raft yet have **distinct member groups and read/write paths**:

- Some Khepri metadata reads can be served from **local cache** (not necessarily linearizable/latest), whereas metadata updates require majority.
- Quorum queue deliveries go through the **leader**; without a reachable leader, consumers receive no new deliveries.
- Streams may allow consumers to read **already-replicated data on a reachable replica** under certain conditions even during leader election.
- **Classic queues** lack quorum-style majority replication; never infer from Khepri's state that classic messages are replicated.

When designing SLAs, ask **which API**, **which queue type**, **which member set**, and whether **"success" means broker confirm or committed consumer business processing**.

## 3. Majority and Why 3 Members Is Better Than 2

Raft commits progress only with an **absolute majority** of group members:

\[
\operatorname{majority}(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

| Raft members `N` | Majority required | Lost members tolerated while keeping majority | Partition example |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | One node down → no service |
| 2 | 2 | 0 | 1–1 → **neither side can commit** |
| 3 | 2 | 1 | 2–1 → side of 2 can continue |
| 4 | 3 | 1 | 2–2 → neither side has majority |
| 5 | 3 | 2 | 3–2 → side of 3 can continue |
| 7 | 4 | 3 | 4–3 → side of 4 can continue |

**Odd** member counts are generally better than the next even count: growing from 3 to 4 adds no failure tolerance; growing from 3 to 5 raises tolerated failures from 1 to 2 at the price of extra replication traffic and storage.

**Important:** a 5-node RabbitMQ cluster **does not mean every quorum queue has 5 replicas**. Each quorum queue has its own **member set**; e.g., in cluster A–E, if `orders.critical.q` only has members A/C/E, that queue's majority is **2/3**, not **3/5**.

### Two Independent Raft Quorum Layers

In RabbitMQ 4.3+:

1. **Khepri metadata store:** replicates users, vhosts, queues, exchanges, bindings, policies, and cluster membership using majority across **RabbitMQ cluster members**.
2. **Each quorum queue:** stores its own messages/state across a set of **quorum queue members**; majority is computed over that set, which may be a subset of the cluster.

Example in a 5-node cluster:

```text
Cluster: A B C D E
Khepri members: A B C D E        -> majority = 3

Queue orders.critical.q members:
          A       D E            -> majority = 2

Network split:
  side 1 = A B C (3 nodes)
  side 2 = D E   (2 nodes)

Khepri: side 1 reaches majority (3/5).
Queue: side 1 only sees A (1/3);
       side 2 sees D E (2/3).

=> Metadata updates can succeed on side 1.
=> Quorum queue can continue on side 2
   if client access, leader, and other conditions allow.
=> Never equate "cluster majority" with "queue majority."
```

Therefore a dashboard reading "3/5 cluster nodes alive" is not enough to prove critical queues are available. Measure **member availability and leader status for each quorum queue**.

## 4. Comparing RabbitMQ 4.3+ with Legacy Mnesia Clusters

This is an especially important version difference. Many older RabbitMQ articles still advise:

```ini
# LEGACY CONFIG ONLY; DO NOT USE TO PROTECT RABBITMQ 4.3+.
cluster_partition_handling = pause_minority
# or:
cluster_partition_handling = autoheal
# or:
cluster_partition_handling = pause_if_all_down
```

As of **RabbitMQ 4.3.0**, Mnesia **has been removed**, Khepri is the sole metadata store, and those partition-handling strategies **have been removed**. Old `cluster_partition_handling` keys may still parse for config compatibility, yet **have zero effect** in RabbitMQ 4.3+. Never add them to new runbooks claiming partition safety is configured.

| Characteristic | RabbitMQ 4.2 or earlier with Mnesia | RabbitMQ 4.3+ |
| --- | --- | --- |
| Metadata store | Mnesia; Khepri optionally available depending on cluster/version | **Khepri only** |
| Metadata partition handling | Mnesia strategies `ignore`, `pause_minority`, `autoheal`, `pause_if_all_down` | Khepri uses **Raft majority** and catches up logs upon recovery |
| `cluster_partition_handling` | Meaningful **only when actually running Mnesia** | **No effect**; remove from config |
| Metadata conflict recovery | Might require picking a "trusted partition" and manual Mnesia recovery | Raft prevents conflicting histories from committing on both sides |
| Quorum queues | Already used Raft regardless of Mnesia | Continues using Raft |
| Docs to consult | Documentation for **your exact RabbitMQ branch** | Current `/docs/partitions` and Khepri docs |

### What Did Legacy Strategies Solve?

- `ignore`: Mnesia cluster takes no automatic shutdown action on partition; risks metadata split-brain and tough reconciliation.
- `pause_minority`: pauses the minority side to curb split-brain during a split; reduces availability there.
- `autoheal`: picks a "winning" partition upon healing and restarts the other side; risks losing changes on the losing side.
- `pause_if_all_down`: pauses when specified nodes become unreachable; depends on topology and node list config.

These modes targeted **Mnesia-era metadata partition recovery**. They **never replicated classic queues** and do not replace Raft majority for quorum queues. For RabbitMQ 4.3+ or 4.4, focus on **Khepri + quorum queue Raft**, rather than hunting for `autoheal` as an "availability mode."

**Upgrade note:** RabbitMQ upgrade docs specify valid upgrade paths per branch; reaching 4.3 requires upgrading from **4.2** and preparing metadata/Khepri properly. Never swap just the image version on an active Mnesia cluster and run `reset` when startup fails.

## 5. When a Quorum Queue's Leader Is Isolated

Suppose quorum queue `orders.critical.q` has members A, B, C, initial leader on A. The network splits A from (B,C):

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant A as Node A / old leader
    participant B as Node B
    participant C as Node C
    participant U as Consumer
    Note over A,C: Network split A | B,C
    P->>A: Publish eventId=E42
    Note over A: Lacks quorum, cannot confirm success
    B->>C: B/C detect old leader lost
    B->>C: Raft leader election
    Note over B,C: New leader on 2/3 side
    P->>B: Reconnect / controlled publish
    B->>C: Replicate Raft log
    C-->>B: Majority ACK
    B-->>P: Publisher confirm ACK
    B-->>U: Deliver / redeliver as needed
```

### Key Facts

1. While no new leader exists, publishes/deliveries/acks may **wait, time out, or NACK**. RabbitMQ 4.3+ docs note that many in-flight publishes during leader transitions can be queued and forwarded to the new leader, though success is not guaranteed in every timing case.
2. Side **B,C** holds the queue's majority and can elect a leader and proceed under operational conditions.
3. Side **A** lacks majority and **cannot commit a conflicting new history** for the queue.
4. When A reconnects, the Raft follower receives missing log entries from the leader; this is not a manual merge of two "independent queues" by picking winners.
5. Unacked deliveries already sent to consumers during leader change may **redeliver**. Business logic can run again even when the broker handled the partition cleanly.

**Never assume:** getting an exception/timeout at the publisher means event E42 definitely never entered the broker. The broker may have committed it while the confirm was lost on the network. That is why producers need **outbox + stable event IDs** and consumers need **idempotency**.

## 6. When a Follower Is Isolated or a Non-Member Node Fails

### Isolated Follower

Suppose leader A and follower B communicate while follower C is isolated:

```text
A (leader) <----> B (follower)      C (isolated follower)
    \________ 2/3 quorum ________/
```

- A/B still have majority to **replicate and confirm** publishes.
- C cannot serve operations requiring a reachable leader; when connectivity returns, C **catches up** missing logs.
- Queue state on C lags behind A/B during the partition; **never treat an isolated follower's data as truth to overwrite the leader**.
- While C hasn't caught up, leadership normally shouldn't shift to C until fully synchronized.

### Node Holding No Member of the Queue

In a 5-node cluster where a queue only has members A/B/C, isolating node E may leave **that queue's** availability untouched if A/B/C stay healthy. However:

- Clients connected to E may need to **reconnect** to another node.
- Overall cluster capacity shrinks and Khepri still needs **cluster-wide majority**.
- If node E hosts members of **other queues**, those queues may be impacted.

Never apply a single blanket "cluster UP/DOWN" label to every queue.

## 7. Khepri Metadata and the Difference Between Reads and Writes

From RabbitMQ 4.3+, **Khepri** stores and replicates metadata including vhosts, exchanges, queue definitions, bindings, users, policies, and cluster state using Raft across **cluster nodes**.

When only a minority remains:

- Creating/deleting exchanges or queues, declaring bindings, or modifying policies and membership **may hang until timeout or fail**, because metadata updates need majority.
- Some metadata read APIs return from **local cache** and may not reflect the very latest updates.
- Client handshakes/authentication and metadata-dependent operations can be affected differently depending on cache/path/version.
- A queue holding its own majority should still not be operated assuming all **topology metadata** operations will succeed while Khepri lacks majority.

```mermaid
flowchart TD
    A["RPC to RabbitMQ node"] --> B{"Operation type"}
    B -->|"Declare exchange / binding / policy"| K["Khepri Raft<br/>cluster majority"]
    B -->|"Publish / consume quorum queue"| Q["Queue Raft<br/>queue-member majority"]
    B -->|"Read metadata cache"| R["May serve local cached read<br/>per consistency path"]
    K --> O["Commit or timeout"]
    Q --> P["Confirm / delivery / ACK or stall/error"]
```

**Remember:** "Queue has quorum" and "Khepri has majority" are **two distinct conditions**. Production designs must account for both whenever workflows dynamically declare/redeclare queues, create consumer queues, alter bindings, or add/remove cluster members.

## 8. How Classic Queues, Quorum Queues, and Streams Differ

| Data type | Replication capability | Behavior under network partition | Best suited for |
| --- | --- | --- | --- |
| **Classic queue** (RabbitMQ 4.x) | No **classic mirrored queues**; classic queues do not replicate like quorum | Queue lives on its owning node; if unreachable, cannot automatically fail over to a replica | Temporary queues or workloads not needing replicated data safety |
| **Quorum queue** | Raft across queue members | Majority side continues after leader election; minority commits no new state | Orders, payments, critical tasks needing durability |
| **Streams** | Replicated stream data coordinated with Raft/stream coordinators | Separate leader/replica models for producers and consumers; consumers can read replicated data from reachable replicas | Event logs, replay, long retention, throughput |
| **Khepri metadata** | Raft across cluster nodes | Metadata updates need majority; some cached reads may continue | Managing queues/exchanges/bindings/permissions |

**RabbitMQ 4.0 removed classic queue mirroring.** Old articles recommending `ha-mode` / mirrored classic queues to "solve" network partitions describe legacy mechanics, not modern replicated queues.

For critical business data, RabbitMQ recommends quorum queues. However, quorum queues add disk/network/latency overhead and do not fit ephemeral queues or massive backlogs. Pick queue types based on data criticality, throughput, retention, and recovery objectives.

## 9. Publishers: Report Success Only After Appropriate Confirms

Losing connectivity during a publish yields at least three scenarios:

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant N as Broker node
    participant Q as Quorum queue
    P->>N: basic.publish(E1001)
    N->>Q: Forward to leader / replicate
    alt Confirm ACK reaches publisher
        Q-->>N: Raft quorum accepted
        N-->>P: basic.ack
        Note over P: CONFIRMED
    else Broker NACK
        N-->>P: basic.nack
        Note over P: NACKED / retry policy
    else ACK lost due to partition or timeout
        Q-->>N: May or may not have committed
        N--xP: confirm response never arrives
        Note over P: UNKNOWN, do not delete outbox
    end
```

For **quorum queues**, a publisher confirm ACK fires only once the publish is replicated to the queue's majority and considered safe per queue semantics, assuming the required majority is not permanently lost. That **does not** mean the consumer finished processing, and when a message routes to multiple queues, consider all target queues and returns.

**Publisher returns** remain essential when `mandatory=true`: an unroutable publish can trigger `basic.return` followed by `basic.ack`. ACK alone does not prove it reached the intended business queue.

### States Producers Should Persist

| Confirm | Return | Decision | Action |
| --- | --- | --- | --- |
| ACK | No return | `CONFIRMED` per routing contract | Mark outbox entry complete |
| ACK | Return received | `UNROUTABLE` | Fix routing/bindings; retain event for investigation |
| NACK | Any | `NACKED` | Retry with backoff if cause is transient |
| Timeout / connection drop before confirm | Uncertain | `UNKNOWN` | Keep in outbox, reconcile, and retry with same `eventId` |
| Missing exchange / permission failure | Not a normal return | `CONFIG_ERROR` or uncertain depending on error | Stop hot retries; inspect topology/ACL |

**Confirmed-message durability carries assumptions:** queue type/replication configured properly, majority not permanently lost, and cluster able to recover. Never promise "zero loss in every failure" or treat publisher ACK as proof of exactly-once processing.

### Spring Boot Publisher: Confirmed, Returned, and Timeout

For Spring Boot **3.x/4.0–4.1**, use `spring-boot-starter-amqp`; for Spring Boot **4.2+**, use `spring-boot-starter-rabbitmq` for RabbitMQ AMQP 0-9-1.

```yaml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES:rabbit1:5672,rabbit2:5672,rabbit3:5672}
    username: ${RABBITMQ_USERNAME:orders_pub}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: /orders
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`addresses` lists candidate client endpoints; environment-appropriate hostnames/TLS/credentials are still needed. With AMQPS URIs or other TLS setups, check Spring Boot docs on precedence of `addresses`, username/password, TLS, and related properties. Never commit real passwords in YAML or print them in logs.

Example handling a single publish attempt:

```java
package com.example.orders;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class PartitionAwarePublisher {
    private final RabbitTemplate rabbit;

    public PartitionAwarePublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public enum Result { CONFIRMED, UNROUTABLE, NACKED, UNKNOWN }

    public Result publishOnce(String eventId, String json) {
        String attemptId = eventId + ":" + UUID.randomUUID();
        var correlation = new CorrelationData(attemptId);
        var properties = new MessageProperties();
        properties.setMessageId(eventId);
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        var message = new Message(
                json.getBytes(StandardCharsets.UTF_8), properties);

        try {
            rabbit.send(
                    "orders.events",
                    "orders.created",
                    message,
                    correlation);

            var confirm = correlation.getFuture()
                    .get(5, TimeUnit.SECONDS);
            if (!confirm.isAck()) {
                return Result.NACKED;
            }
            if (correlation.getReturn() != null) {
                return Result.UNROUTABLE;
            }
            return Result.CONFIRMED;
        }
        catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return Result.UNKNOWN;
        }
        catch (TimeoutException e) {
            return Result.UNKNOWN;
        }
        catch (Exception e) {
            // Network/channel exceptions can happen after the broker
            // already wrote the message. Classify conservatively.
            return Result.UNKNOWN;
        }
    }
}
```

This is a **synchronous educational example**, not a high-throughput publisher worker. Production code should wrap this in a **transactional outbox**, persist attempt states, handle late callbacks, and avoid blocking long DB operations inside callback threads. Retry with the same **business event ID**, using a fresh `CorrelationData` per attempt.

If a timeout occurs before confirm, the broker may still have written the message. Retrying can create physical duplicates; consumers need **inbox/idempotency**. Especially when a partition changes leaders, producers must never treat "no ACK seen" as "definitely failed."

## 10. Consumers: Leader Failover and Redelivery Are Not Exactly-Once

A quorum queue can redeliver unacked messages when leadership shifts or consumer channels drop. For example:

```mermaid
sequenceDiagram
    autonumber
    participant Q as Quorum queue
    participant C as Billing consumer
    participant DB as Billing DB
    Q->>C: OrderCreated(eventId=E1001)
    C->>DB: Commit invoice + inbox(E1001)
    C--xQ: ACK lost due to network partition
    Note over Q: Leader election / redelivery
    Q->>C: E1001 again
    C->>DB: Inbox already contains E1001 -> skip duplicate write
    C->>Q: ACK new delivery
```

**Correctness** is not "the handler ran only once," but "the same event ID causes no duplicate side effects." You need:

1. A stable `eventId` preserved across publish retries.
2. An inbox table with a unique constraint on `eventId` or business idempotency key.
3. Saving the inbox record + side effect inside **the same database transaction**.
4. ACKing only **after** the business transaction commits.
5. Returning cleanly/idempotently on duplicate `eventId` and ACKing the new delivery.
6. Bounded retries, DLQs, and monitoring of `redelivered` / `delivery-limit` for poison messages; avoid infinite requeue loops.

A delivery tag is bound to an **AMQP consumer channel**, not an event ID. After reconnect or leader election, a new tag does not signify a new event.

### Spring AMQP Listener and Transaction Boundary

```java
package com.example.billing;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {
    private final BillingService service;

    public BillingListener(BillingService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.critical.q")
    public void onOrderCreated(String payload) {
        // service.processOnce() must use a DB transaction and
        // idempotency key before returning cleanly.
        service.processOnce(payload);
        // Spring container in AUTO ACK mode (default)
        // sends ACK once the handler completes cleanly.
    }
}
```

`BillingService` is an application business bean to implement. If using `@Transactional` on the service, ensure transactions actually engage via Spring proxying. Never swallow exceptions and return normally when the DB didn't commit. Consumer ACK does not prove a publisher received a reply or an external API ran exactly once.

## 11. Detecting Partitions: Do Not Rely Only on "Node Is Alive"

Run these commands via a **broker node CLI** with appropriate privileges:

```bash
# Cluster overview and reachable running nodes.
rabbitmq-diagnostics cluster_status

# Leader/follower/replica status of a quorum queue.
rabbitmq-queues quorum_status -p /orders orders.critical.q

# Pre-check before stopping a critical node.
rabbitmq-diagnostics check_if_node_is_quorum_critical

# RabbitMQ app status and node version.
rabbitmq-diagnostics status
```

To query a specific node from a host holding valid Erlang cookie and access, many RabbitMQ CLIs support `-n rabbit@node-name`. Never inspect just one node and assume the whole cluster agrees: inspect **all sides of a partition** and compare views across nodes.

**What signals mean:**

| Signal | What it proves | What it does NOT prove |
| --- | --- | --- |
| `cluster_status` shows 3 running nodes | That node sees certain peers | All quorum queues have majority |
| `quorum_status` shows leader and reachable majority | That queue can make Raft progress | Consumers cleared all backlogs |
| `check_if_node_is_quorum_critical` warns | Stopping this node risks dropping a quorum queue/stream below majority | Entire cluster will die or all queues fail |
| TCP port 5672 open | Listener socket exists on node | Quorum queue publish/ACK will always succeed |
| Management UI opens | Management API responds | Metadata writes or Raft commits are healthy |
| Publisher confirm latency climbs | Producer waits longer on broker | All messages will ultimately fail |
| High `redelivered` count | Repeated deliveries occurring | Producer originally sent duplicates |

### Recommended Dashboards

- Node-to-node connectivity; leader elections and Raft timeouts.
- **Per quorum queue**: leader/member health, online majority, ready/unacked, publish/confirm rates.
- **Khepri**: metadata update ability, cluster membership, and Raft errors.
- Client connections/reconnects, publish timeouts, NACKs, and returns.
- Outbox `UNKNOWN`/pending backlog, oldest pending age, retry rate.
- Consumer redeliveries, DLQs, idempotency hit rate, processing latency, and backlog drain time.
- Disk/memory alarms and network saturation, which also stall confirms even without partitions.

Prioritize alerts around **business impact and critical queue majorities**, rather than just "node missed ping" or "process running."

## 12. Runbook When a Network Partition Occurs

Incident response aims first to **protect data safety**, identify **the serving majority**, then restore connectivity and allow Raft members to catch up. Never convert a minority side into an isolated new cluster just to let clients keep publishing temporarily.

### Phase A — Identify and Limit Blast Radius

1. Determine which nodes/AZs/racks lost connectivity; check network telemetry, logs, and `cluster_status` **across multiple nodes**.
2. Verify RabbitMQ version: **4.3+ Khepri** vs. **legacy Mnesia**. Never follow legacy runbooks on the wrong metadata store.
3. Check Khepri quorum and **each critical business queue**'s quorum rather than counting running nodes.
4. Check producers: are confirms NACKing/timing out/`UNKNOWN`? Are `basic.return` topology errors firing?
5. Check consumers: leader elections, stalled deliveries, redeliveries, and DLQs.
6. Communicate degraded state; temporarily **throttle publish/retry rates** to avoid retry storms or unbounded backlog growth.

### Phase B — Stabilize the Majority Side

- Route client connections to **reachable nodes** (host list, health-checked load balancer).
- **Never manually create dual active "masters/leaders"** forcing the minority side to accept writes.
- Keep source events in the outbox; never delete `UNKNOWN` records.
- Avoid changing queue types, deleting bindings, or creating new topology while metadata Raft is unstable.
- Watch disk/memory alarms; even a majority cluster blocks publishes when resources exhaust.

### Phase C — Restore Networking and Verify Data

1. Restore inter-node connectivity, DNS/name resolution, and port rules.
2. Observe Raft members recognizing the leader and catching up logs; per 4.3+ docs, returning members receive missing log entries without picking a "winning Mnesia partition."
3. Verify `quorum_status`, publisher confirms, and consumer deliveries genuinely resume.
4. Reconcile **business event IDs** across outbox/inbox instead of guessing from packet or confirm counts.
5. Where producers retried after timeouts, expect **physical duplicate deliveries**; confirm idempotent side effects.
6. Handle error queues/DLQs/poison messages per separate runbooks; verify queue lag and SLOs post-recovery.
7. Document root cause, partition duration, leadership transitions, UNKNOWN event counts, and backlog drain cost.

### Actions NEVER to Perform "As a Quick Fix"

- Never run `rabbitmqctl reset`, `force_reset`, `forget_cluster_node`, or delete queues during an incident with unknown data impact. These can wipe state and require dedicated runbooks.
- Never pick "the node with more messages in the UI" as truth to override Raft majority.
- Never upgrade, swap metadata backends, or manually edit cookies mid-partition.
- Never add `autoheal`/`pause_minority` to fix a 4.3+ cluster; those keys have no effect.
- Never equate client reconnection with all queues being available or finished processing.

In severe incidents where multiple replicas are permanently destroyed leaving an unrecoverable quorum loss, RabbitMQ documents specialized recovery steps. Those procedures can lose data and require **accountable operational approval, backups, and reconciliation**—never automate them as a routine error branch.

## 13. Designing Availability Before a Partition Strikes

### 13.1. Place Replicas Across Failure Domains

In a three-availability-zone (AZ) environment, a common design is:

```text
AZ-1: rabbit@node-a (quorum member A)
AZ-2: rabbit@node-b (quorum member B)
AZ-3: rabbit@node-c (quorum member C)

Quorum queue N=3, majority=2.
One AZ lost -> the other two AZs can continue.
```

If two replicas share a rack/AZ, having 3 nominal replicas will not survive losing that rack/AZ as intended. Inspect **quorum queue member placement**, not only node placement.

With **two AZs** and a 3-node cluster split 2+1, losing the **2-node** AZ loses majority even though the 1-node AZ remains up. Tolerating any single AZ outage requires a third failure domain/site or a different architecture—a `load balancer` provides no magic workaround.

### 13.2. Never Stretch a Cluster Across WAN as Cross-Region Replication

RabbitMQ clustering assumes **reliable inter-node links with low LAN-like latency**. Stretching a cluster over WAN or the public Internet increases partition risk, leader churn, and confirm latency.

To move events across distant regions, consider **Federation** or **Shovel** alongside queues/outboxes, idempotency, and eventual consistency across clusters. Federation/Shovel do not create "one cross-region Raft quorum" with synchronous guarantees; they are integration patterns with their own duplicate and lag handling.

### 13.3. Clients Must Know More Than One Endpoint

A RabbitMQ cluster is not a virtual IP automatically made HA for all clients by the broker. Java/Spring clients need **multiple broker addresses** or a load balancer with meaningful health checks and failover config.

Java Client illustration:

```java
package com.example.orders;

import com.rabbitmq.client.Address;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.List;

public final class MultiNodeConnectionExample {
    public static Connection connect(ConnectionFactory factory)
            throws Exception {
        factory.setUsername("orders_pub");
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        factory.setVirtualHost("/orders");

        return factory.newConnection(List.of(
                new Address("rabbit1.internal", 5672),
                new Address("rabbit2.internal", 5672),
                new Address("rabbit3.internal", 5672)));
    }
}
```

The example returns a `Connection` that **the caller must close** when done; in production, manage connection factories/pools and recovery at the application tier. Over TLS, configure truststores and hostname verification properly; never hardcode passwords.

**Reconnect is not automatic message replay.** If a publish lacked confirm before the connection dropped, the app must drive retries from outbox/attempt state; automatic connection recovery does not ensure in-flight publishes happened exactly once.

### 13.4. Backpressure and Timeouts

When majority is down, firing publishes at full rate with tight retries exhausts CPU/memory. Enforce:

- Caps on unconfirmed in-flight publishes and outbox backlog depth.
- Meaningful deadlines on requests/publishes without **treating timeouts as "not sent."**
- Exponential backoff with jitter, bounded attempts, and bounded concurrent publishers.
- Circuit breakers scoped per queue/operation group rather than broker ping alone.
- Alerts when oldest outbox age or SLO lag crosses thresholds.
- Bounded consumer prefetch and concurrency so fewer unacked deliveries hang during failover.

## 14. Hands-On: Simulating a Network Partition in a 3-Node Cluster

> **Run only in a lab** with dedicated brokers/volumes; never run fault injection in production. This section describes scenario steps rather than blanket host firewall rules: blocking the wrong interface can disrupt unrelated apps or infrastructure.

### 14.1. Preparing the Lab Cluster

1. Create **3 RabbitMQ nodes with identical version and Erlang cookie**, stable DNS/node names, and working inter-node networking.
2. Use RabbitMQ 4.3+ for Khepri scenarios; on legacy 4.2, explicitly record metadata backend and actual partition-handling policy.
3. Form the cluster via peer discovery or `rabbitmqctl join_cluster` per your version's docs. On newer RabbitMQ, `reset` is not needed just to join under default workflows.
4. Check `rabbitmq-diagnostics cluster_status` from A/B/C ensuring all 3 see peers.
5. Create dedicated exchanges/queues/bindings in a **lab vhost**; never touch another app's vhost.
6. Create a **quorum** queue with members A/B/C, verified via `rabbitmq-queues quorum_status`; never guess from cluster node count.
7. Configure publisher confirms, manual/managed consumer acknowledgements, and eventId/idempotency.

Spring AMQP quorum queue declaration example:

```java
package com.example.orders;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PartitionLabTopology {
    @Bean
    DirectExchange labOrdersExchange() {
        return new DirectExchange("lab.orders.events", true, false);
    }

    @Bean
    Queue labOrdersQuorumQueue() {
        return QueueBuilder.durable("lab.orders.critical.q")
                .withArgument("x-queue-type", "quorum")
                .withArgument("x-quorum-initial-group-size", 3)
                .build();
    }

    @Bean
    Binding labOrdersBinding(
            Queue labOrdersQuorumQueue,
            DirectExchange labOrdersExchange) {
        return BindingBuilder.bind(labOrdersQuorumQueue)
                .to(labOrdersExchange).with("orders.created");
    }
}
```

**Important note:** `x-quorum-initial-group-size=3` applies only at queue creation time, requires enough eligible cluster nodes, and **is not a button that adds replicas to an existing queue**. If a queue already exists with another member count, use quorum membership management—never try redeclaring to change type/replicas.

### 14.2. Simulating Partition A | B,C

Use **Docker network rules / inter-node Toxiproxy / lab network emulation tools** to drop **broker ↔ broker** traffic between A and B/C while keeping B↔C open. Target RabbitMQ's inter-node ports (Erlang distribution and cluster ports) and verify the test genuinely splits **node-to-node** traffic rather than merely blocking the publisher's AMQP port 5672.

```text
                 FAULT INJECTION
    rabbit@node-a     X      rabbit@node-b -- rabbit@node-c
         |                             |
       client A                     client B/C

Expected when queue members = A/B/C:
  - B,C hold majority (2/3): leader retained/elected.
  - A is minority (1/3): cannot confirm new writes for the queue.
  - Publishes to A may time out/NACK/error; never assert
    one single exception type across all timings.
  - Publishes to B/C can receive ACKs upon Raft commit.
```

### 14.3. Conditional Test Suite and Expected Outcomes

| Test | Fault injection | What to assert | What NOT to assert |
| --- | --- | --- | --- |
| A | No partition | Publisher confirm ACK, consumer receives E1 | All three replicas respond identically |
| B | Lose follower C | A/B hold quorum; confirmed E2 can continue | Confirm latency unchanged |
| C | Isolate leader A | B/C elect leader; E3 published after failover | Election finishes in an exact fixed ms |
| D | Publish to minority side A | No new **successful quorum confirmation** for the queue | `basicPublish` throws immediately |
| E | Connection lost after publish | Outbox keeps E4 `UNKNOWN` without confirm | E4 definitely never reached broker |
| F | Consumer commits DB then loses ACK | Redelivery may occur; zero duplicate side effects | Consumer handler never runs twice |
| G | Heal network | A catches up Raft logs; `quorum_status` healthy | Manual log edits needed on A |
| H | 1–1–1 partition | Neither node holds 2/3 queue majority | Any single node still commits |
| I | 5-node cluster, 3-replica queue | Independently verify metadata and queue quorums | Assuming 3/5 suffices for every queue |
| J | Quorum-critical node check | CLI accurately warns on unsafe node shutdown | Command predicts all network faults |

### 14.4. State-Machine Unit Test for Outcomes

Use JUnit to verify logic **never discards an event when confirm hasn't arrived**, rather than trying to time a network fault to the millisecond:

```java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class PublishDecisionTest {
    enum Outcome { ACK_NO_RETURN, ACK_RETURN, NACK, TIMEOUT }
    enum State { SENT, UNROUTABLE, RETRY, UNKNOWN }

    static State decide(Outcome outcome) {
        return switch (outcome) {
            case ACK_NO_RETURN -> State.SENT;
            case ACK_RETURN -> State.UNROUTABLE;
            case NACK -> State.RETRY;
            case TIMEOUT -> State.UNKNOWN;
        };
    }

    @Test
    void timeoutDoesNotMeanBrokerRejectedTheMessage() {
        assertEquals(State.UNKNOWN, decide(Outcome.TIMEOUT));
        assertEquals(State.UNROUTABLE, decide(Outcome.ACK_RETURN));
        assertEquals(State.SENT, decide(Outcome.ACK_NO_RETURN));
    }
}
```

This **unit** test verifies deterministic decision logic. Testing **broker behavior** requires a **real multi-node cluster** with fault injection and quorum inspection—never treat three unclustered standalone containers as a 3-node RabbitMQ cluster.

### 14.5. Safe Lab Recovery

1. Remove all inter-node fault injection; verify pings, DNS, and reachability.
2. Wait for leader/member catch-up via bounded polling and `quorum_status`.
3. Pause test load or throttle backoff while stabilizing.
4. Check **distinct** processed event IDs, retries, and duplicates—not merely total delivered counts.
5. Verify the application can publish/consume a **new event** post-recovery.
6. Clean up test resources and archive logs/timings; never reset real data.

## 15. Common Troubleshooting Table

| Symptom | Likely cause | Inspection / action |
| --- | --- | --- |
| Node accepts TCP yet publishes hang | Node is on minority side of quorum queue, cannot reach leader | `quorum_status`, reconnect to reachable node, avoid hot retries |
| Metadata writes fail despite "3 nodes up" | Khepri leader/majority unreachable from caller's view | `cluster_status` from multiple nodes, Khepri logs, network paths |
| 5-node healthy cluster, yet one queue unavailable | Queue has only 3 members and 2 are down | Check **queue member set**, not cluster size |
| Publisher timeouts during failover | Delayed confirm or lost response | Keep outbox `UNKNOWN`; retry with idempotency |
| Consumer reprocesses message after leader change | Unacked delivery requeued/redelivered | Unique `eventId` inbox; ACK after DB commit |
| Routing error yet producer gets ACK | Mandatory return paired with confirm ACK | Inspect `CorrelationData.getReturn()` / routing contract |
| Seeing legacy "split-brain" Mnesia articles | Applying Mnesia concepts to 4.3 Khepri | Verify version and read branch-matched docs |
| `cluster_partition_handling=pause_minority` has no effect | RabbitMQ 4.3+ removed legacy modes | Remove old key; follow Raft/Khepri docs |
| 2-node queue fails on single node outage | Majority of 2 is 2 | Move to 3 members across proper failure domains |
| Old queue lacks replica after adding node | Adding cluster members doesn't auto-expand every queue | Quorum membership management; verify member list |
| Many NACKs when queue fills | Overflow/reject-publish, disk/memory alarms | Check queue policies/alerts, backpressure/outbox |
| Running `reset` mid-partition loses data | Destructive state wipe to force rejoin | Stop intervention; recover per authorized runbook/backups |
| Broker over WAN flaps, leaders churn | High RTT, packet loss, unstable inter-node links | Fix network or split into separate clusters + Federation/Shovel |
| New connection succeeds yet requests time out | Client reconnected to node isolated from leader or lacking Khepri quorum | Check queue availability and metadata, not just AMQP socket |

## 16. Production Deployment Checklist

- [ ] Identify exact RabbitMQ branch: **4.3+ Khepri**, or legacy 4.2/Mnesia; never mix runbooks.
- [ ] Do not rely on `cluster_partition_handling` in RabbitMQ 4.3+.
- [ ] Critical queues use quorum queues with **member counts and placement** surviving defined failure domains.
- [ ] Never equate cluster/Khepri majority with **individual quorum queue** majority.
- [ ] Monitor independent leader/member health for each critical queue.
- [ ] Producers use correlated publisher confirms, mandatory returns, and durable outboxes.
- [ ] Confirm timeouts map to **UNKNOWN**; retries keep eventId while using a fresh attemptId.
- [ ] Consumers ACK after processing; inbox/idempotency prevents duplicate side effects on redelivery.
- [ ] Clients use multiple endpoints or properly health-checked LBs; secure SSL, credentials, and vhosts.
- [ ] Implement exponential backoff/jitter, bounded in-flight, circuit breakers, and outbox-lag alerts.
- [ ] Monitor Khepri Raft logs, leader elections, quorum queue status, and disk/memory alarms.
- [ ] Never automatically reset/force_reset/delete queues during lost-quorum incidents.
- [ ] Maintain version-specific network recovery runbooks and post-partition reconciliation steps.
- [ ] Test real A | B,C splits, leader loss, lost quorum, reconnects, and redeliveries in a lab cluster.
- [ ] Distinguish single-broker tests from network partition tests across joined cluster nodes.
- [ ] Record RTO/RPO, failover time, backlog drain time, duplicate rates, and business SLOs.

## Self-Check Questions

1. How does a network partition between brokers differ from a publisher losing TCP to a broker?
2. Why does an AMQP client connecting to node-a not prove it can publish to a quorum queue?
3. With three Raft members A/B/C, when A is isolated, which side can commit and why?
4. What are the majorities for queues with 2, 3, 4, and 5 members?
5. In a 5-node cluster with queue replicas A/D/E, how do Khepri and queue quorums differ under an ABC | DE partition?
6. What does CAP say about consistency and availability under a partition? Why is there no switch to "enable both C and A" for every operation?
7. What did RabbitMQ 4.3 change regarding the metadata store and `cluster_partition_handling`?
8. Why shouldn't Mnesia's `autoheal`/`pause_minority` be used to "fix" a RabbitMQ 4.3+ cluster?
9. What happens to publishes during a Raft leader election? Does a publisher timeout mean the broker didn't receive the message?
10. What do quorum queue publisher confirms prove? Do they prove the consumer finished business work?
11. Why might a consumer receive an event again after leader failover even though it already committed the database?
12. Why can a cluster with 5 "healthy" nodes still have an unavailable quorum queue?
13. Which commands inspect cluster nodes, quorum status, and quorum-critical nodes?
14. How does blocking inter-node connectivity differ from blocking only client TCP port 5672 in a test?
15. Why aren't `rabbitmqctl reset`/`force_reset` safe default partition remedies?
16. When should you use multiple clusters with Federation/Shovel instead of stretching one RabbitMQ cluster across a WAN?

## References

- [RabbitMQ — Clustering and Network Partitions (4.3+)](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Network Partitions (4.2 legacy Mnesia scenarios)](https://www.rabbitmq.com/docs/4.2/partitions)
- [RabbitMQ — RabbitMQ 4.3 Highlights: Khepri and partition handling removal](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release)
- [RabbitMQ — Metadata Store (Khepri)](https://www.rabbitmq.com/docs/metadata-store)
- [RabbitMQ — How Khepri Approaches Failure Recovery](https://www.rabbitmq.com/docs/metadata-store/failure-recovery)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — RabbitMQ Queues CLI: quorum_status](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8)
- [RabbitMQ — rabbitmq-diagnostics CLI](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Federation Plugin](https://www.rabbitmq.com/docs/federation)
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel)
- [Spring Boot — AMQP 0-9-1 RabbitMQ Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
