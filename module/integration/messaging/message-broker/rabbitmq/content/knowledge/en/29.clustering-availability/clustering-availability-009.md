# Stopping a Node, Losing a Leader, and Client-Observed Behavior in RabbitMQ

## Lesson Objectives

A multi-node RabbitMQ cluster can continue serving when a node stops, yet **not every component switches instantaneously and not every queue holds replicated data**. During failover, Java or Spring AMQP applications may experience dropped TCP connections, delayed publisher confirms, paused consumer deliveries, or redelivery of the same message.

This lesson belongs to the **Clustering and Availability** chapter of the RabbitMQ module on asynchronous messaging systems. The concepts connect directly to exchanges, queues, bindings, routing, publisher confirms, consumer acknowledgements, retries, dead-lettering, and quorum queues.

After this lesson, you will be able to:

1. Distinguish the **client connection node**, the **queue leader node**, **follower replicas**, and **majority (quorum)**.
2. Predict what happens when a follower node stops, a leader node stops, or enough nodes fail that a queue loses quorum.
3. Explain client-side behavior: closed connections, automatic reconnection, slow/nacked/timed-out publishes, paused consumer deliveries, redeliveries, and delivery tags.
4. Execute planned maintenance drills in staging using controlled steps and exact verification commands.
5. Build Java or Spring AMQP publishers/consumers that survive failover without corrupting business state.

> **Scope:** Examples depict a three-node RabbitMQ 4.x cluster. Exact behavior also depends on version, queue/stream type, quorum replica placement, connection setup, and the moment the node stops. "Auto-recovery" does not mean "exactly-once processing" or "zero interruption."

## 1. Three Distinct Roles in an AMQP Flow

Suppose an orders application uses vhost `orders-prod`, direct exchange `orders.events`, and quorum queue `orders.created.q` with three replicas across nodes A, B, C:

```text
                       Java/Spring AMQP Client
                 publisher             consumer
                     |                     |
             TCP/AMQP to B         TCP/AMQP to C
                     |                     |
    +----------------+---------------------+-------------------+
    |                  RabbitMQ cluster                       |
    |                                                           |
    |   Node A                 Node B                 Node C      |
    |   [leader of Q] <------> [follower of Q] <-----> [follower] |
    |       ^                         ^                    ^      |
    |       +----- Erlang distribution + replication -----+      |
    |                                                           |
    +-----------------------------------------------------------+
         Q = orders.created.q, quorum type, replicas A/B/C
```

**Common pitfall:** the publisher connects to **B** while the queue leader of `orders.created.q` sits on **A**. The consumer connects to **C**, yet quorum queue deliveries are still coordinated by the leader. Regular clients do not have to connect directly to whichever node hosts the leader: RabbitMQ routes operations across cluster nodes.

| Concept | Function | When that node stops |
| --- | --- | --- |
| **Connection node** | Holds the app's TCP socket, AMQP connection, and channels | If this node stops or closes listeners, the client must **reconnect** to another node |
| **Quorum queue leader** | Coordinates enqueue, delivery, and consensus operations for the queue | Followers can **elect a new leader** if a reachable replica majority remains |
| **Quorum queue follower** | Holds a replicated state/log copy and votes | Losing one follower typically has minimal client impact while leader and quorum hold |
| **Cluster metadata** | Exchanges, bindings, vhosts, users, queue definitions... | One node staying reachable does not guarantee every queue is ready to serve |
| **Client library** | Detects TCP/heartbeat failures and recovers connections/channels/consumers per config | Can recover connection plumbing, **cannot automatically resolve unconfirmed messages** |

In RabbitMQ, **each quorum queue is its own replica group**. Never substitute the number of live nodes in the *entire cluster* for the number of live replicas of a *specific queue*.

## 2. Leader Election and Quorum Queue Majority Conditions

Quorum queues use **Raft**-based consensus. For a group of `N` replicas, the minimum agreeing replicas is:

```text
majority(N) = floor(N / 2) + 1

N = 1 -> needs 1, tolerates 0 lost replicas
N = 3 -> needs 2, tolerates 1 lost replica
N = 5 -> needs 3, tolerates 2 lost replicas
```

A three-node cluster hosting a **three-replica quorum queue A/B/C** generally tolerates **one node failure** and keeps serving after electing a new leader if needed. Yet if a queue has only **one replica**, having three nodes in the cluster grants zero extra fault tolerance to that queue.

### 2.1. Stopping a Follower While Leader Remains Up

Example: leader on A, followers B and C, clients connected to A or C. When **B stops**:

- The queue continues accepting publishes and serving consumers because A and C hold majority (`2/3`).
- **No leader election is needed** while A stays leader and networking between A/C is healthy.
- Clients with TCP connections to B drop; clients on A/C do not lose their sockets.
- Messages confirmed via publisher confirms under quorum queue safety rules remain protected by quorum guarantees.
- When B returns, its replica catches up on missing logs. Performance is not guaranteed to remain identical while running on only two replicas.

### 2.2. Stopping the Leader With Majority Remaining: New Leader Can Be Elected

Example: leader A stops while B and C remain connected. Raft detects leader loss and runs an election. While no leader is active:

- **New publishes/writes may be delayed, temporarily rejected, or receive `basic.nack`** depending on timing and message path.
- **The quorum queue pauses delivering new messages to consumers** until the new leader is ready.
- Some consumer acknowledgements and publish operations can be buffered and forwarded once the new leader takes over; never assume every operation fails instantly on leader loss.
- Clients with TCP sockets on surviving **B or C** can **keep their TCP connection and channel intact**, though operations through the old leader are impacted.
- Clients with TCP sockets directly on **A** (the stopped node) lose their socket; they must recover connections on B/C and re-register consumers if supported by the client library.
- Once a new leader is elected, service resumes; typically taking a few seconds under normal conditions, though **with no fixed SLA**, depending on load, network, disk, and config.

```mermaid
sequenceDiagram
    participant P as Publisher (TCP to B)
    participant B as Node B (follower)
    participant A as Node A (leader)
    participant C as Node C (follower)
    participant U as Consumer (TCP to C)
    P->>B: basic.publish (message M)
    B->>A: Forward request to leader
    Note over A: Node A stops operating
    Note over B,C: Detect leader loss, elect new leader if quorum holds
    Note over U,C: Quorum queue consumer pauses receiving new deliveries
    C-->>B: B/C establish new leader
    B-->>P: delayed confirm / nack / timeout (depends on state of M)
    Note over P: If M lacks confirm: outcome may be unknown
    C-->>U: Resume deliveries; unacked messages may be redelivered
```

**Do not equate leader loss with AMQP connection loss.** An open connection on B may stay open when leader A fails; conversely, a connection on A must reopen on another node even if the queue leader already moved elsewhere.

### 2.3. Losing Quorum: Cannot "Elect a Leader at All Costs"

If only **one of three replicas A/B/C** remains online, the group lacks a majority (`1/3 < 2/3`). The quorum queue cannot continue consensus-dependent operations. Even if an application connects cleanly to a surviving RabbitMQ node, publishes/consumes on that queue stall or fail.

This behavior **prioritizes consistency and data safety**, not a bug to work around by letting the minority keep writing. Restore replicas/quorum or follow a prepared recovery procedure; never delete/reset nodes casually.

### 2.4. When the Old Node Returns

Replica A rejoins the group and catches up with the new leader's log. **Leadership does not automatically move back to A** just because A was leader before failing. During rolling upgrades or load shifts, leaders can become skewed; operators can evaluate rebalancing once the cluster stabilizes.

## 3. Comparing Behavior by Queue/Stream Type

| Resource | If node hosting leader or data stops | What clients observe | Data implications |
| --- | --- | --- | --- |
| **Classic queue (RabbitMQ 4.x)** | Classic queues have **no content replicas** by default; queue depends on its data-holding node | Queue may be unavailable until the node returns, even though AMQP connections to other nodes succeed | Cluster does not replicate classic messages; `durable` applies only to storage on that node |
| **Quorum queue, majority intact** | Raft elects a new leader if leader failed; follower loss may need no election | Delivery pauses, delayed confirms/nacks, then recovery; sockets stay or drop depending on entry node | **Confirmed** messages protected per quorum guarantees; unconfirmed messages have uncertain status |
| **Quorum queue, majority lost** | Cannot elect a leader or commit safely | Publishers/consumers cannot proceed with quorum operations even if some brokers keep AMQP ports open | Never force minority writes; restore quorum |
| **Stream, majority intact** | Stream leader re-elected; producer writes pause briefly | Producers see temporary delays/errors; consumers can read already-replicated data from reachable replicas | Offset/retention semantics differ from queues; inspect stream client behavior |
| **Temporary/exclusive/auto-delete queue** | Tied to connection/owner or deletion rules | May be deleted and require recreation after disconnect | Never rely on temporary queues for durable failover |

**Do not apply legacy HA classic mirrored queue assumptions to RabbitMQ 4.x:** classic queue mirroring was removed in RabbitMQ 4.0. When data safety during node loss matters, choose quorum queues or streams and verify actual member placement.

## 4. Publisher-Observed Behavior

### 4.1. Publisher Confirms Are the Trust Boundary

In AMQP 0-9-1, `basic.publish` returning **does not mean** the broker safely stored the message. Publishers must enable **publisher confirms** and track every message (or batch) until receiving an outcome.

With **quorum queues**, RabbitMQ emits a publisher confirm only after the message is accepted per majority replica replication/commit mechanics. When the leader dies mid-publish, three outcome categories emerge:

| Outcome seen by publisher | What can be concluded? | Reasonable action |
| --- | --- | --- |
| **`basic.ack` publisher confirm** received for M | Broker accepted responsibility for M per target queue semantics (for quorum: quorum reached) | Mark M as broker-accepted |
| **`basic.nack`** received for M | Broker could not handle M and declined responsibility | Keep M to retry per policy with backoff and idempotency |
| **Timeout, closed connection, lost confirm** | **Uncertain** whether M never arrived, arrived, or confirm was lost in transit | Keep M unconfirmed; safe retries can create duplicates, so use message ID + idempotent consumers |

Notably, **a message can commit in the queue yet the publisher misses its confirm** if the socket snaps right after the broker emits the confirm. Resending the message can deliver **two copies**. That is why at-least-once systems handle duplicates at the business layer.

If the publisher sets `mandatory = true`, `basic.return` indicates the message could not route to any queue; **the publisher confirm can still be an ack for an unroutable message**. Monitor both returns and confirms when business rules require messages to enter target queues.

### 4.2. Java Publisher Confirm Example

The example below illustrates a publisher using the **RabbitMQ Java Client** with pre-declared topology; assume `orders.created.q` is a quorum queue bound to `orders.events` via routing key `orders.created`.

```java
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

ConnectionFactory factory = new ConnectionFactory();
factory.setUsername("orders_app");
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
factory.setVirtualHost("orders-prod");
factory.setRequestedHeartbeat(20);
factory.setConnectionTimeout(10_000);

// Explicit for clarity; modern Java Client enables recovery by default.
factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(true);
factory.setNetworkRecoveryInterval(5_000);

Address[] nodes = {
    new Address("rmq-a.internal", 5672),
    new Address("rmq-b.internal", 5672),
    new Address("rmq-c.internal", 5672)
};

byte[] body = "{\"orderId\":\"order-1001\"}"
        .getBytes(StandardCharsets.UTF_8);

// Illustrates a single send on one channel; never share a channel
// concurrently across threads for publishing.
try (Connection connection = factory.newConnection(nodes);
     Channel channel = connection.createChannel()) {

    channel.confirmSelect();
    channel.basicPublish(
        "orders.events",
        "orders.created",
        MessageProperties.PERSISTENT_BASIC,
        body
    );

    // Treat as confirmed only when RabbitMQ returns confirm.
    // On timeout, nack, or connection loss: message status is uncertain.
    channel.waitForConfirmsOrDie(10_000);
}
```

**Example limitations:** message ID/payload are inline to focus on confirms. Production must persist event state in a **transactional outbox/durable store**, set a stable `messageId`, track confirms by publish sequence number, bound in-flight messages, handle backoff retries, and handle routing/returns. Never infer from a `waitForConfirmsOrDie` exception that the broker definitely did not persist the message. The example uses port 5672 for an internal lab; production should use TLS 5671 and verify broker identity per security policy.

### 4.3. Automatic Recovery Is Not a Message Spool

Modern RabbitMQ Java Client provides **automatic connection recovery and topology recovery**. It can reopen connections/channels, restore settings like confirm mode, and re-register consumers. However:

- It does not buffer messages published while the socket was broken to resend after recovery.
- It does not preserve business state of pending publisher confirms.
- It cannot reach healthy nodes if the app configured **only one address** for a dead node.
- It cannot fix auth/permission errors, deleted queues, incompatible topology, or lost quorum.
- **Initial connection failures** are not handled by automatic recovery the way an established connection drop is; apps need bounded bootstrap retries.

Provide multiple broker addresses or a properly health-checked load balancer. With `Address[]`, the client tries nodes sequentially; verify selection order and connection-recovery details for your exact library version.

## 5. Consumer-Observed Behavior and Acknowledgements

### 5.1. What Happens to In-Flight Messages?

Suppose a consumer reads `order-1001`, calls the payment system, and hasn't sent `basic.ack` when leader node A stops:

- If the **consumer's connection or channel also drops**, deliveries **not yet acked at the broker** return to the queue and can be delivered to another consumer once the queue operates.
- If the consumer keeps an open **connection to C** while the quorum queue elects a leader, new deliveries pause briefly. Some acknowledgements can buffer/forward to the new leader; leader loss does not always force consumer reconnection.
- A delivery whose business logic already succeeded while its ack was lost can reappear; consumers must be **idempotent** so payments, orders, or emails never double-execute.
- AMQP's `redeliver` flag is a helpful hint of redelivery, **not a substitute for an idempotency key**.

If a consumer uses `autoAck = true` (auto-acknowledging immediately on dispatch), messages can be marked done before business logic finishes. Use **manual acknowledgements** for critical work, acking only after business transactions commit.

### 5.2. Delivery Tags Are Valid Only on Their Originating Channel

AMQP delivery tags increment per channel and **are valid only on that exact channel**. After connection loss and recovery, a new channel is created; applications must never save an old channel's delivery tag and ack it on a new channel. Doing so raises `PRECONDITION_FAILED - unknown delivery tag` and closes the channel.

Handling rules:

1. Each delivery callback uses the exact channel and delivery tag from that delivery.
2. Commit the business transaction with a stable idempotency key before sending ack.
3. If the channel/connection died, **never attempt a "catch-up ack" on a new channel**; wait for redelivery.
4. On retryable errors, apply retry/delay/DLQ policies and delivery limits; avoid tight `nack(requeue=true)` loops overloading the broker.

### 5.3. Idempotent Consumer Illustration

One order-processing pattern stores a `processed_messages` table or uses a unique constraint on `eventId`. Both the business transaction and the processed marker must commit **together** inside the same business data store.

```text
onDelivery(event):
    eventId = event.messageId

    beginDatabaseTransaction()
        if processed_messages contains eventId:
            # Redelivered event; business logic already completed earlier
            commit()
            basicAck(deliveryTag)  # on the channel that received this message
            return

        updateOrderState(event)       # e.g. transition order state
        insert processed_messages(eventId)
    commit()

    basicAck(deliveryTag)

If connection/channel drops after DB commit but before basicAck:
    -> RabbitMQ can redeliver event
    -> unique constraint/processed_messages blocks duplicate business work
    -> consumer sends basicAck for the completed event
```

This **pseudocode** illustrates transaction ordering; `basicAck` is outside the database transaction. That gap between DB commit and ack is why idempotency matters. For payments or side effects outside the DB, combine idempotency keys/outboxes with proper transaction boundaries.

## 6. Planned Maintenance: Stopping a Node Under Control

When maintaining a node, the goal is minimizing client disruption and preserving quorum for every active queue/stream. RabbitMQ offers **maintenance mode** via `rabbitmq-upgrade drain` to close client listeners proactively, transfer quorum queue leaders where possible, and encourage clients to reconnect before the node stops.

### 6.1. Before Stopping: Check Quorum and Cluster State

Suppose three nodes:

- `rabbit@rmq-a` (scheduled for maintenance)
- `rabbit@rmq-b`
- `rabbit@rmq-c`

Read-only checks:

```bash
# Run in an environment with CLI access; target exact node name
rabbitmqctl -n rabbit@rmq-a cluster_status

# Quorum-queue member list, leader, and replica state
rabbitmq-queues -n rabbit@rmq-a \
  quorum_status --vhost orders-prod orders.created.q

# Warn if stopping A would break online quorum
rabbitmq-diagnostics -n rabbit@rmq-a \
  check_if_node_is_quorum_critical

# Inspect queues and consumers prior to maintenance
rabbitmqctl -n rabbit@rmq-a -p orders-prod \
  list_queues name type state messages_ready messages_unacknowledged consumers

# Connection status, alarms, and node listeners
rabbitmq-diagnostics -n rabbit@rmq-a alarms
rabbitmq-diagnostics -n rabbit@rmq-a listeners
```

**Stop gate:** if `check_if_node_is_quorum_critical` returns a non-zero exit code, identify which queue/stream or internal component would lose majority. **Do not proceed with stopping the node** until healthy replicas are restored and an operational plan is safe.

Also verify the remaining two nodes have sufficient CPU/RAM/disk/connection headroom, LB health checks pull the maintained node out of rotation, publishers/consumers handle reconnect, and producers enable publisher confirms.

### 6.2. Drain: Hand Off Responsibilities Before Stopping

In staging or an approved production runbook:

```bash
# State-changing step: put node A into maintenance mode
rabbitmq-upgrade -n rabbit@rmq-a drain

# Observe node A leaving client service and shifting queue leaders
rabbitmqctl -n rabbit@rmq-b cluster_status
rabbitmq-queues -n rabbit@rmq-b \
  quorum_status --vhost orders-prod orders.created.q
```

Effects of maintenance mode (per RabbitMQ docs):

- Pauses client connection listeners on the maintained node.
- **Closes existing client connections on that node**; applications must recover connections to other nodes.
- Transfers primary/leader replicas of quorum queues off that node when safely possible and prevents it from entering subsequent elections.
- Marks the node in maintenance mode; intended as a brief step prior to stop/restart, not a long-term state.

**Drain does not "migrate" client connections inside the same TCP socket.** Closed connections must be recreated by application reconnect/recovery logic. Even when leaders shift gracefully, in-flight messages still rely on publisher confirms and consumer acknowledgements.

### 6.3. Stopping and Restarting Each Node

After draining and confirming healthy quorum and client recovery on peers, stop the node via **the environment's service manager**. Example on systemd Linux:

```bash
# Run on node A's host after confirming prior steps
sudo systemctl stop rabbitmq-server

# After maintenance finishes and the system is ready
sudo systemctl start rabbitmq-server
```

Container/Kubernetes deployments should use rolling restarts, PodDisruptionBudgets, and appropriate preStop/Operator hooks. Never replace maintenance steps by deleting pods/volumes or resetting nodes.

Once node A returns:

```bash
rabbitmq-diagnostics -n rabbit@rmq-a status
rabbitmqctl -n rabbit@rmq-b cluster_status
rabbitmq-queues -n rabbit@rmq-b \
  quorum_status --vhost orders-prod orders.created.q
rabbitmq-diagnostics -n rabbit@rmq-b alarms
```

Wait for replicas to catch up, quorum/availability to be confirmed, and app publish/consume flows to stabilize **before maintaining the next node**. A restarted node exits maintenance mode automatically; to **cancel a planned drain without restarting**, run `rabbitmq-upgrade revive` per runbook.

After rolling maintenance, leaders may be unevenly distributed; `rabbitmq-queues rebalance all` is an impactful operation to run only when justified and inside a proper window—never run it believing leaders must return to their original node.

## 7. Safe Failover Experiments in Staging

Never inject failures into a production cluster serving live traffic. Practice on an **isolated staging cluster** with test data, three nodes, a three-replica quorum queue, and visibility into both broker and client telemetry.

### 7.1. Test Preparation

1. Declare exchange `orders.events`, quorum queue `orders.created.q` with three replicas, and binding key `orders.created`.
2. Producer attaches `messageId`/`eventId`, enables publisher confirms, and records pending states.
3. Consumer uses manual ack and an idempotent handler; intentionally add a multi-second processing delay to keep deliveries in flight.
4. Each client logs `connection_name`/remote node, reconnect count, confirm latency/nacks/timeouts, messageId, redeliveries, and processing latency.
5. Record leader/member state via `rabbitmq-queues quorum_status`; ensure `check_if_node_is_quorum_critical` passes before proceeding.

### 7.2. Three Mandatory Scenarios

| Scenario | Action in staging | What to observe |
| --- | --- | --- |
| **A. Stop a follower** | Stop a node not holding the queue leader (after checking quorum) | Leader stays unchanged; producers/consumers on other nodes continue; sockets on stopped node reconnect |
| **B. Stop the leader** | Stop the node holding the leader while two replicas stay online | Leader moves to B/C; confirms may delay/nack/timeout; delivery pauses then recovers; sockets on other nodes may stay open |
| **C. Lose majority** | Only in isolated lab: take two of three replicas down or safely simulate a partition | Quorum queue refuses quorum-dependent operations; clients must not equate "TCP/AMQP connected" with business success |

Scenario C requires a fully disposable environment. Never execute it by deleting quorum data, deleting PVCs, running `forget_cluster_node`, or resetting clusters holding real data.

### 7.3. Results to Collect

| Indicator | Before | During failover | After |
| --- | --- | --- | --- |
| Running nodes and partitions | Three healthy nodes | One node down or partitioned | Nodes recovered, no abnormal partitions |
| Quorum queue leader | A | A lost; briefly leaderless then B/C | Clear new leader, sufficient online members |
| Publisher confirms | Steady | May slow/nack/timeout | Recovered; pending resolved or safely retried |
| Consumer deliveries | Continuous | Paused while leaderless | Resumed; redeliveries/duplicates controlled |
| Connection recoveries | Stable | Incremented for clients on stopped node | Reconnected to healthy node |
| Business duplicate count | 0 duplicate side effects | **Delivery count** may rise, **duplicate business success** stays 0 | Zero duplicate side effects thanks to idempotency |

Never assert fixed figures upfront like "failover takes exactly 1 second" or "zero confirms lost." Real timings depend on your runtime environment's load, replica layout, network, storage, and client config.

## 8. Spring Boot / Spring AMQP Example

With Spring AMQP, clients run through `CachingConnectionFactory`, `RabbitTemplate`, and listener containers. Configure failover broker addresses plus publisher confirms/returns as appropriate.

Example `application.yml` (lab illustration; production needs TLS/secrets):

```yaml
spring:
  rabbitmq:
    addresses: rmq-a.internal:5672,rmq-b.internal:5672,rmq-c.internal:5672
    virtual-host: orders-prod
    username: orders_app
    password: ${RABBITMQ_PASSWORD}
    requested-heartbeat: 20s
    connection-timeout: 10s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 20
        concurrency: 2
```

These choices mean:

- `addresses` supplies the connection factory with alternate nodes if the active node stops.
- `publisher-confirm-type: correlated` attaches confirm callbacks per send; business code must still persist and manage unconfirmed messages across disconnects.
- `publisher-returns` + `mandatory` detects messages that failed to route to any queue despite exchange acceptance.
- `acknowledge-mode: manual` requires the app to ack after business processing succeeds.
- `prefetch` caps unacked messages per consumer, limiting in-flight work disrupted when a node fails.

**Version note:** specific properties and recovery mechanics depend on your Spring Boot/Spring AMQP version; verify versions and avoid **two recovery layers registering duplicate consumers**. With Spring-managed listener containers, let Spring manage connections and listener lifecycles; never add an extra manual reconnect loop spawning duplicate consumers on the same queue.

Example logic in a `@RabbitListener` using manual ack:

```java
@RabbitListener(queues = "orders.created.q")
public void receive(
        Message message,
        Channel channel) throws IOException {

    long tag = message.getMessageProperties().getDeliveryTag();
    String eventId = message.getMessageProperties().getMessageId();

    // Business method assumed to have transactional idempotency:
    // modifies order state at most once per eventId.
    orderService.processOnce(eventId, message.getBody());

    // Ack on the receiving channel after business commit.
    channel.basicAck(tag, false);
}
```

The snippet assumes proper imports for `Message`, `Channel`, `@RabbitListener`, and `IOException`, plus a genuinely idempotent `orderService` bean. Errors from `processOnce` must be classified for retry/DLQ per application policy; this snippet omits full error handling. **Never retain a delivery tag to ack on a new connection/channel after node failover.**

In production with TLS, configure AMQPS/SSL trust stores and hostname verification for all broker addresses rather than merely switching port 5672 to 5671 and skipping certificate checks.

## 9. Practical Diagnostic Scenarios

### 9.1. Client Reports Connection Loss While Quorum Queue Stays Available

**Symptom:** Java publisher drops socket to A; `quorum_status` shows the queue leader is on B and B/C hold quorum.

**Explanation:** the **client connection** node failed, not necessarily the queue. Fix client failover addresses/recovery, inspect heartbeats/reconnects, and reconcile pending confirms. Never reset the quorum queue.

### 9.2. Client Stays `connected` Yet Confirms Time Out and Consumers Receive Nothing

**Symptom:** client is connected to B, queue leader on A just died, B/C are in election or queue lacks quorum.

**Explanation:** an open TCP/AMQP connection does not guarantee the queue has a leader. Check `quorum_status`, online members, and election logs; distinguish a brief leader handoff from prolonged quorum loss.

### 9.3. Consumer Processes an Order Twice After Node Restart

**Symptom:** payment already recorded, yet the message arrives again after a disconnect prior to `basic.ack`.

**Explanation:** RabbitMQ never received/committed the final ack. Redelivery is expected with manual acknowledgements. Implement idempotency keys, unique constraints, and transactions/outboxes for side effects instead of disabling manual ack.

### 9.4. Publisher Receives Confirm While Consumer Hasn't Received Anything

**Symptom:** producer receives confirm `basic.ack`, yet the queue is mid-election or lacks healthy consumers.

**Explanation:** publisher confirm proves **the broker accepted responsibility per queue semantics**, **not** that a consumer received it or the business transaction succeeded. Keep tracking backlogs, deliveries, and consumer acks.

### 9.5. Cluster Has Three Running Nodes Yet Quorum Queue Lacks Quorum

**Symptom:** `cluster_status` lists A/B/C, while `quorum_status` shows only one online replica or an unexpected group size/membership.

**Explanation:** quorum is evaluated over **the queue's replica set**, not cluster node count. Inspect member placement and replica states; adjust membership safely only while quorum holds.

### 9.6. After Stopping Node A, Leader Remains on B When A Returns

**Symptom:** all nodes are healthy, yet leadership never automatically moves back to A.

**Explanation:** normal behavior. Former leaders have no automatic preference to reclaim leadership. Consider rebalancing only if real load skew exists.

## 10. Knowledge Check

**Q1.** A cluster has three nodes A/B/C and a three-replica quorum queue with leader on A. If A stops while B/C stay connected, will the queue recover?

> Yes. Two of three replicas form a majority to elect a new leader; there is a brief pause, and confirms/deliveries may be affected during handoff.

**Q2.** Publisher connects to B while the queue leader is on A. When A dies, must the TCP connection to B close?

> No. The connection on B can remain open; only operations requiring leader A pause until a new leader is ready.

**Q3.** `basic.publish` returns normally without publisher confirm yet; then the connection drops. Can the event be deleted from the outbox?

> No. Its outcome is uncertain. Retry safely with a stable message ID and ensure idempotent consumers.

**Q4.** A consumer's business transaction committed, then `basic.ack` was lost. Can RabbitMQ redeliver the message?

> Yes. Another consumer or the recovered consumer can receive it again. Idempotency prevents duplicate business effects.

**Q5.** A three-replica quorum queue has only A online, and clients can still open AMQP connections to A. Can normal enqueues continue?

> No. A lacks a majority to commit under Raft; an open socket does not mean the queue is available.

**Q6.** Does `rabbitmq-upgrade drain` keep all clients on their existing TCP connections?

> No. Maintenance mode intentionally closes client connections on that node so clients reconnect elsewhere; its goal is reducing impact on queue leaders and preparing for maintenance.

**Q7.** Does a durable classic queue in a three-node cluster move its data to another node if its hosting node fails?

> No. Classic queues in RabbitMQ 4.x have no data replicas; `durable` does not mean multi-node HA.

**Q8.** After a leader failover, if the producer got a publisher confirm, has the consumer finished processing?

> Not necessarily. Publisher confirm and consumer acknowledgement confirm two **different** stages.

## References

- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): Raft leader loss, election, message delivery, and publisher confirms during failover.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replicas, quorum, leader, and data guarantees.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection failures, publisher/consumer recovery, and redeliveries.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publishing across disconnects, confirms, and retries.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): semantics of ack, nack, and confirm.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): automatic connection/topology recovery and limitations.
- [RabbitMQ — Upgrade Guide / Maintenance Mode](https://www.rabbitmq.com/docs/upgrade): `drain`, `revive`, quorum-critical checks, and rolling maintenance.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): data storage scope of classic queues in RabbitMQ 4.x.
- [RabbitMQ — rabbitmq-queues CLI](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `quorum_status` and queue management.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): stream leader failover and differences from queues.

**Remember:** to evaluate the impact of stopping a node, answer in order: **which node each client connects to; where each queue's leader sits; which quorum replicas remain online; and which messages already received confirms/acks**. RabbitMQ HA guarantees must be paired with publisher confirms, consumer acknowledgements, idempotency, and maintenance runbooks that verify quorum.
