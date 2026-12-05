# RabbitMQ Clusters, Quorum, and Node Disconnect Impact

A Spring Boot application sending `OrderCreated` via `RabbitTemplate` and processing it with `@RabbitListener` may run fine on a single-node RabbitMQ broker. In production, however, what happens if the node hosting a **queue leader** shuts down, two nodes lose network connectivity, or the app still holds an open TCP connection while the **queue lacks quorum** to accept messages?

The answer depends on **cluster membership**, **queue type**, the **actual replica count of each quorum queue**, the **majority side during a partition**, and **in-flight confirmations at producers and consumers**. A live broker node does not mean every queue it knows about is available.

This lesson belongs to the **Deployment and Operations** chapter of the **SPRING_AMQP** module. We connect RabbitMQ cluster and quorum queue theory with exchange–queue–binding config, `RabbitTemplate`, `@RabbitListener`, publisher confirms/returns, ACK/NACK, retries, DLQs, transactions, observability, and maintenance runbooks. Focus: **building fault-tolerant asynchronous systems that know when safe conditions no longer hold**.

**Version scope:** Quorum queues use Raft in modern RabbitMQ. Starting in RabbitMQ 4.3, cluster metadata storage and delivery-count rules changed compared to earlier releases. Spring code examples target Java 17+, Spring Boot 3.x, and Spring AMQP 3.x; version-sensitive parameters must be checked against your running broker.

## 1. What Does a Cluster Mean—and What Does It Not Mean?

A **RabbitMQ cluster** is a set of RabbitMQ nodes sharing metadata and managing resources as one logical system: virtual hosts, exchanges, queues, bindings, permissions, and routing. A typical AMQP 0-9-1 client **opens one connection to one node at a time**; that node forwards operations to the queue leader residing on another node if needed.

```text
          Spring Boot publisher / consumer applications
                            |
                    DNS / load balancer
                            |
          +-----------------+-----------------+
          |                 |                 |
          v                 v                 v
      RabbitMQ A        RabbitMQ B        RabbitMQ C
          |                 |                 |
          +-----------------+-----------------+
                   RabbitMQ cluster
          metadata, exchanges, queues, routing

     Each AMQP client connection attaches to one specific node.
```

However, **a cluster does not automatically replicate every queue's message data onto every node**.

| Resource | Characteristics | What to Check When a Node Fails |
|---|---|---|
| **Classic queue** | Standard queue; assumes no cross-node replicas | Is the hosting node alive, and how is data protected? |
| **Quorum queue** | Replicated queue using **Raft**, with leader and follower members | Does the queue have a **majority of members** online and connected? |
| **Stream** | Append-only log with retention/replay and configurable replication | Replica/leader/offset semantics differ from ACK queues |
| **Cluster metadata** | Metadata stored/replicated via version-dependent mechanisms | Metadata quorum/cluster health can impact operations, declarations, and membership |

Quorum queues fit critical business events requiring high data safety and single-node fault tolerance, at the cost of extra I/O, network, and disk for replication. Never pick them on name alone while ignoring throughput, latency, retention, message size, and actual queue requirements.

### 1.1. Three States to Distinguish

1. **Node alive:** the RabbitMQ process is running or its port is open.
2. **Cluster peers reachable:** nodes can communicate and relevant consensus mechanisms can make progress.
3. **Quorum queue available:** that **specific queue** has a leader and the majority of members needed to serve operations.

A node answering a health check **does not prove** the Orders queue has quorum. Conversely, when node X dies, queues with no members on X can keep operating normally. Monitoring must therefore track **per-queue quorum**, not merely count RabbitMQ processes.

## 2. Quorum Queues: Leader, Followers, and Majority

### 2.1. The Raft Model

A quorum queue places members (*replicas*) on distinct RabbitMQ nodes. One member is elected **leader**, while the remaining members act as **followers**. Appending queue state requires Raft consensus.

```text
                  Quorum queue: orders.created.qq

             Node A          Node B          Node C
             LEADER          FOLLOWER        FOLLOWER
                |                |                |
 publish ------>|-- replicate -->|                |
                |-- replicate ------------------->|
                |<-- Raft log / acknowledgments --|
                |
                +-- quorum commit
                +-- publisher confirm
```

A client can connect to B even when the leader sits on A. The broker routes traffic internally to the queue leader; **never hardcode clients to connect directly to the leader**, because leadership can move after a fault.

Publisher confirms tell the application the broker committed the publish per queue semantics. Once confirmed by a quorum queue, RabbitMQ provides data safety provided **a majority of nodes holding queue members are not permanently lost**. **Unconfirmed** messages carry no such guarantee.

### 2.2. The Quorum Formula

For a queue with \(N\) members, quorum is the minimum majority count:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

| Members of **one queue** | Required for quorum | Member failures tolerated while keeping quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

**With 3 members, you need 2; with 5, you need 3.** Odd numbers are generally superior to even ones: a four-member queue tolerates only one failure, no better than a three-member queue in basic cases.

Understand that **N is the queue's member count, not the total nodes in the cluster**. For instance, a 5-node cluster A/B/C/D/E may host a queue with 3 members on A/B/C. If A and B go offline together, the queue retains only C = 1/3 and loses quorum **even though 3/5 cluster nodes remain online**.

### 2.3. Why a Two-Node Cluster Cannot Tolerate One Failure

Two members require 2/2 for a majority. Losing one stalls the queue. To survive a single-node failure, 3 members across 3 nodes in independent failure domains is standard.

Increasing queue group size from 3 to 5 raises fault tolerance to two members, at higher replication, disk, network, and confirm-latency cost. Decide based on SLO/RPO/RTO, member placement, and benchmarks—not "bigger replica count is always better."

## 3. Node Failures: Vastly Different Scenarios

Assume cluster A/B/C and quorum queue `orders.created.qq` with 3 members—one per node—with initial leader on A.

### 3.1. Losing Follower C

```text
A (leader) <--------> B (follower)       X C (follower)
        \_____________/
            quorum 2/3
```

The queue keeps **2/3** and continues publishing, confirming, and delivering. However, redundancy is depleted: if A or B also fails before C recovers, the queue loses quorum.

Monitor online members, publisher confirm RTT, disk/network, ready/unacked counts, and when C catches up on the replicated log upon return. **Never** run a rolling restart on another node while the queue sits at bare majority.

### 3.2. Losing Leader A

```text
Before: A=LEADER; B,C=FOLLOWERS
         |
         X A disconnected
         |
       B + C = 2/3
         |
     Raft election
         |
   B or C becomes LEADER
         |
   publishing / deliveries resume
```

Because B/C still form a majority, they elect a new leader. During the leaderless gap:

- Publishes may stall, time out, or return NACKs depending on timing and connection paths.
- The queue temporarily pauses dispatching **new deliveries** to consumers.
- Already-delivered unacked messages may be requeued and redelivered after election.
- Spring clients connected to A must reconnect to B/C; clients on B/C still see brief disruption on operations targeting that queue.

Leader elections typically complete in seconds during normal operation, **not on a fixed hard deadline**. Under heavy load, high network latency, or degraded nodes, elections can take longer.

### 3.3. Losing A and B, Only C Remains

```text
A: OFFLINE       B: OFFLINE        C: ONLINE
   X               X                  |
                                      |
                                     1/3
                           < quorum required 2/3
                                      |
                             QUEUE UNAVAILABLE
```

Without a majority, the quorum queue cannot process normal writes or deliveries. C's management endpoint may still respond, yet the queue lacks majority. Publishers time out or get NACKs, consumers stop receiving deliveries, and outbox pending counts grow.

**Never recreate the queue on C or force a minority replica standalone** as a "quick fix": doing so risks data loss or complicates recovery. Restore enough members or execute a verified disaster recovery runbook with backups and explicit RPO/RTO acceptance.

### 3.4. Network Partition: A | B,C

```text
       Partition 1                            Partition 2
       +-----------+             X            +-----------+
       | A         |--------------------------| B --- C   |
       | 1/3       |                          | 2/3       |
       +-----------+                          +-----------+
       MINORITY                               MAJORITY
       lacks quorum                           elects/keeps leader
                                              and continues safely
```

Even if A previously held leadership, A cannot continue accepting queue writes without a majority. B/C can keep serving once a valid leader exists.

**Important version note:** Starting in **RabbitMQ 4.3**, cluster partition docs changed: the Raft-based Khepri metadata store is the sole option, and legacy Mnesia `cluster_partition_handling` keys are accepted **but have no effect**. Older RabbitMQ clusters behave differently. Always read documentation for your **exact running version**—never copy 3.x partition settings expecting them to work in 4.3.

### 3.5. Losing a Node That Holds No Queue Members

A 5-node cluster may place a 3-member queue on A/B/C. If D fails, that queue's quorum stays healthy, yet AMQP clients **connected to D** lose their connections and must reconnect. Other queues, streams, or metadata may still be affected. This is why **queue membership**, **client connectivity**, and **cluster health** must be tracked separately.

## 4. Operational Failure Classification Table

| Incident | Likely Queue State | Spring App Impact |
|---|---|---|
| Client loses TCP to one node while cluster/queue stays healthy | Queue keeps serving | Outstanding publisher confirms unknown; listeners reconnect |
| Follower lost, quorum intact | Queue can keep serving | Possible latency uptick, zero remaining redundancy |
| Leader lost, followers keep majority | Brief election pause then recovery | Delayed confirms/NACKs/timeouts; delivery pause/redelivery |
| Two of three queue members offline | Queue loses quorum | Publishing/consuming stalls; app needs backoff/outbox |
| App connects to a minority node | Node may be online yet queue refuses service | TCP connect OK does not prove publish/consume OK |
| New node joins cluster | Existing queues do not auto-gain replicas | Do not assume replication factor grew automatically |
| Consumer commits DB before broker receives ACK | Message may redeliver | Duplicate side effects unless idempotent |

## 5. Publisher Confirms and Uncertain Outcomes

### 5.1. Broker ACK Differs from Consumer ACK

```text
Spring publisher           RabbitMQ quorum queue       Spring consumer
     |                              |                        |
     |--- publish ----------------->| replicate/commit       |
     |<-- publisher confirm ACK ----|                        |
     |                              |--- delivery ---------->|
     |                              |                     DB commit
     |                              |<-- consumer ACK --------|
```

A publisher confirm indicates the broker accepted the publish under queue semantics; it **does not confirm the consumer committed to its database**. If leadership fails over between these steps, a publisher-confirmed message can still redeliver if the consumer ACK never reached the broker.

| Publisher Signal | Interpretation | Action |
|---|---|---|
| Confirm ACK + no return | Broker confirmed publish routed per contract | Mark publish completed, not business completed |
| Confirm ACK + mandatory return | Exchange accepted publish but no queue route matched | Fix routing/topology; never mark delivered |
| Negative confirm | Broker/client reported non-confirmation | Retry with classification/backoff, keeping event ID |
| Confirm future timeout | **UNKNOWN**: broker may or may not have stored it | Persist intent durably; retry idempotently |
| Connection lost before confirm | UNKNOWN; RAM futures/callbacks may vanish on crash | Reconcile via outbox upon recovery |

**Never treat a timeout as a NACK.** If the broker persisted the message while the publisher ACK dropped on the wire, a producer retry can emit a second copy. Consumers must deduplicate by an immutable `eventId`.

### 5.2. Spring Boot with Multiple Endpoints of One Cluster

```yaml
spring:
  rabbitmq:
    addresses: rabbit-a.internal:5672,rabbit-b.internal:5672,rabbit-c.internal:5672
    username: orders-app
    password: REPLACE_FROM_SECRET_MANAGER
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

These endpoints belong to **the same RabbitMQ cluster**. The address list aids endpoint selection and connection recovery; it does **not** mean one `convertAndSend` fans out three copies to three independent brokers.

In production, configure authentication, TLS, and secret rotation properly. If connecting via a load balancer instead of multiple addresses, load balancer health checks must skip unhealthy nodes—keeping in mind a TCP-healthy node can still be unable to serve a specific quorum queue.

Spring AMQP manages connection/channel recovery, and `RabbitAdmin` can redeclare eligible topology beans once connectivity returns. **Client recovery cannot restore majority to a queue that lost quorum**.

### 5.3. Example Waiting on Correlated Publisher Confirm

```java
@Service
public class OrderEventPublisher {
    private final RabbitTemplate template;

    public OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void send(OrderCreated event) throws Exception {
        CorrelationData correlation = new CorrelationData(
                UUID.randomUUID().toString());

        template.convertAndSend(
                "orders.events",
                "orders.created",
                event.toJson(),
                message -> {
                    MessageProperties props = message.getMessageProperties();
                    props.setMessageId(event.eventId().toString());
                    props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                    props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                correlation);

        CorrelationData.Confirm result =
                correlation.getFuture().get(10, TimeUnit.SECONDS);

        if (!result.isAck()) {
            throw new IllegalStateException(
                    "NACK: " + result.getReason());
        }
        if (correlation.getReturn() != null) {
            throw new IllegalStateException(
                    "Message returned because no route matched");
        }
    }
}
```

Primary imports belong to `org.springframework.amqp.rabbit.core.RabbitTemplate`, `org.springframework.amqp.rabbit.connection.CorrelationData`, `org.springframework.amqp.core.MessageProperties`, `org.springframework.amqp.core.MessageDeliveryMode`, `java.util.UUID`, `java.util.concurrent.TimeUnit`, and `org.springframework.stereotype.Service`. `OrderCreated` is an illustrative DTO exposing `eventId()` and `toJson()`.

This code illustrates outcome classification, **not a complete outbox/relay**. At high throughput, handle confirms asynchronously via `getFuture().whenComplete(...)` with a cap on pending confirms to prevent OOM during failover. On timeouts, record **UNKNOWN** rather than discarding event intent.

## 6. Declaring Quorum Queues from Spring AMQP

### 6.1. Queue Type Must Be Set on the Queue Itself

```java
@Configuration
public class OrderTopology {

    @Bean
    Declarables orderMessagingTopology() {
        DirectExchange events = new DirectExchange("orders.events");
        DirectExchange deadExchange = new DirectExchange("orders.dlx");

        Queue work = QueueBuilder.durable("orders.created.qq")
                .withArgument("x-queue-type", "quorum")
                .withArgument("x-quorum-initial-group-size", 3)
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("orders.failed")
                .build();

        Queue dead = QueueBuilder.durable("orders.created.dead")
                .withArgument("x-queue-type", "quorum")
                .build();

        Binding workBinding = BindingBuilder.bind(work)
                .to(events).with("orders.created");
        Binding deadBinding = BindingBuilder.bind(dead)
                .to(deadExchange).with("orders.failed");

        return new Declarables(
                events, work, deadExchange, dead,
                workBinding, deadBinding);
    }
}
```

Imports come from `org.springframework.amqp.core.*` and `org.springframework.context.annotation.*`.

**Checks to perform:**

- `x-queue-type=quorum` selects the queue type; `x-quorum-initial-group-size=3` sets the initial target group size, not a guarantee that three replicas stay healthy forever.
- Declare queues after cluster/node setup is ready and verify **actual members, leader, and online state** via CLI/Management.
- Quorum queues are for durable topologies; never use them to replace transient exclusive/auto-delete RPC reply-to queues.
- Never convert an **existing classic queue** to quorum by redeclaring the same name with new arguments. RabbitMQ will reject with inequivalent args; execute an explicit migration/cutover.
- `RabbitAdmin` declares queues/exchanges/bindings; it **does not** alter membership or heal partitions when quorum is lost.
- Quorum queues have policies for delivery limits, dead-letter-strategy, overflow, TTL, and max-length that must match your workload.

### 6.2. Routing and Where the Leader Lives

A publisher connected to node B sends to the exchange, and RabbitMQ routes internally to the queue leader on A. Never hardcode a leader node in publisher/consumer configs; leadership **can shift after any election**.

If a newly created queue only receives two members during a partial outage, never treat "declare OK" as achieving three-replica HA. Inspect online membership and reconcile once the cluster stabilizes.

## 7. Consumer ACK, Retries, and Reprocessed Events

### 7.1. Scenario: DB Commit Followed by Lost ACK

```text
RabbitMQ leader A                     Spring consumer
       |                                    |
       |---- deliver event E -------------->|
       |                                    | DB transaction
       |                                    | COMMIT OK
       X  node A disconnects                |
       |                              ACK may not arrive
       |                                    |
    B/C elect leader                       |
       |---- redeliver E ------------------>|
       |                                    | detects E already applied
       |<------------- ACK -----------------|
```

Quorum replication **does not create database exactly-once processing**. Whenever the broker has not recorded a completed ACK, the message may redeliver. Consumers must therefore be **idempotent**, even when publishers use confirms.

### 7.2. Idempotent Consumer in PostgreSQL

```sql
CREATE TABLE processed_order_events (
    consumer_name varchar(100) NOT NULL,
    event_id uuid NOT NULL,
    processed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Service applying domain logic and marker in the same transaction:

```java
@Service
public class OrderProjectionService {
    private final JdbcTemplate jdbc;

    public OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(OrderCreated event) {
        int inserted = jdbc.update("""
            INSERT INTO processed_order_events (consumer_name, event_id)
            VALUES ('orders-projection', ?)
            ON CONFLICT DO NOTHING
            """, event.eventId());

        if (inserted == 0) {
            return; // This event already committed earlier.
        }

        jdbc.update("""
            INSERT INTO order_projection (order_id, state)
            VALUES (?, 'CREATED')
            ON CONFLICT (order_id)
            DO UPDATE SET state = EXCLUDED.state
            """, event.orderId());
    }
}
```

Listener:

```java
@Component
public class OrderCreatedListener {
    private final OrderProjectionService projection;
    private final ObjectMapper mapper;

    public OrderCreatedListener(
            OrderProjectionService projection, ObjectMapper mapper) {
        this.projection = projection;
        this.mapper = mapper;
    }

    @RabbitListener(queues = "orders.created.qq")
    public void handle(Message message) throws Exception {
        OrderCreated event =
                mapper.readValue(message.getBody(), OrderCreated.class);
        projection.applyOnce(event);
    }
}
```

Key imports: `org.springframework.amqp.rabbit.annotation.RabbitListener`, `org.springframework.amqp.core.Message`, `org.springframework.jdbc.core.JdbcTemplate`, `org.springframework.transaction.annotation.Transactional`, `org.springframework.stereotype.Service`, `org.springframework.stereotype.Component`, and `com.fasterxml.jackson.databind.ObjectMapper`.

Calling `projection.applyOnce` through Spring's proxy completes the DB transaction before the listener returns normally; `AcknowledgeMode.AUTO` sends ACK afterward. RabbitMQ's ACK **is not atomic with the DB commit**, so the marker needs a unique constraint written alongside the business effect.

This projection example uses a simple snapshot update. When handling sequences like `OrderPaid` and `OrderCancelled`, you still need `aggregateVersion` and state-transition checks; event ID deduplication alone does not fix out-of-order business events.

### 7.3. Listener Factory and Recovery

```java
@Bean("ordersListenerFactory")
SimpleRabbitListenerContainerFactory ordersListenerFactory(
        ConnectionFactory cf) {
    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(cf);
    factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
    factory.setConcurrentConsumers(2);
    factory.setMaxConcurrentConsumers(4);
    factory.setPrefetchCount(10);
    factory.setDefaultRequeueRejected(false);
    return factory;
}
```

`@RabbitListener(queues="orders.created.qq", containerFactory="ordersListenerFactory")` selects this factory. Parameters are illustrative. `defaultRequeueRejected(false)` requires a proper DLX/handler to avoid losing failed messages. Transient DB errors need bounded retries/backoff, while poison messages need controlled quarantine.

During node failover, multiple unacked deliveries held by `prefetch` can redeliver. Excessive prefetch inflates in-flight counts and memory without helping a queue keep quorum. Monitor `messages_unacknowledged`, consumer count, retry rates, DB transaction latency, and duplicate events.

## 8. Poison Messages, Delivery Limits, and DLX: RabbitMQ 4.3 Notes

Quorum queues support delivery limits to stop failing events from looping indefinitely:

- From **RabbitMQ 4.0**, the default quorum queue delivery limit is **20**.
- From **RabbitMQ 4.3**, `delivery-count` changed relative to 4.2 and earlier: `basic.nack(requeue=true)` **no longer increments `delivery-count`**, whereas `basic.reject` and certain channel/session closures with unacked deliveries count as failures.
- RabbitMQ 4.3 introduces `x-acquired-count` to track how many times the broker delivered a message; never assume `x-delivery-count` counts every delivery in all scenarios.
- When exceeding the delivery limit, the broker can **drop** the message without a valid dead-letter setup. Verify DLX/DLQ and retention policies.
- Because of version differences, never assume "`nack requeue` repeatedly will automatically route to DLQ at 20" on RabbitMQ 4.3.

**Quorum queues do not enable at-least-once dead-lettering by default.** Quorum queues support **at-least-once dead-lettering** when configured with `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, and a dead-letter exchange/target. The default remains **at-most-once** dead-lettering, which can drop messages if the target is unavailable.

With at-least-once dead-lettering enabled, the source quorum queue retains dead-lettered messages until the target confirms. This improves safety at higher resource cost and can cause source queue backpressure if the DLQ loses quorum or misroutes. After recovery, target messages can still duplicate; DLQ/replay consumers also need idempotency.

**Never guess DLQ configuration.** Verify exact policies, source/target queue types, overflow settings, and impact if the target loses majority.

## 9. Quorum Membership Is Distinct from Cluster Node Count

Adding a new RabbitMQ node does not automatically add replicas to existing quorum queues. For example:

```text
Cluster before: A B C
orders.created.qq: A, B, C (3 members)

Cluster after:  A B C D E
orders.created.qq: A, B, C (still 3 members unless reconciled)
```

Some RabbitMQ versions support **Continuous Membership Reconciliation (CMR)** when enabled/configured, yet you must never assume CMR is active or automatically replaces a temporarily down node. When permanently decommissioning a node, membership changes usually require deliberate action.

### 9.1. CLI Commands for Inspection

```bash
# Cluster status from the node running the command:
rabbitmq-diagnostics cluster_status

# Queue leader, followers, and replica status:
rabbitmq-queues quorum_status -p / orders.created.qq

# Check if stopping this node would cause any queue/stream to lose majority:
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Backlog and consumer counts in vhost:
rabbitmqctl list_queues -p / name type messages_ready messages_unacknowledged consumers
```

CLI commands and output fields must be verified against your RabbitMQ version, user permissions, vhost, and target node. During a partition, **one node's view may not reflect the entire cluster**; cross-check logs across multiple nodes.

### 9.2. Membership Management Commands: Use Only with a Change Plan

```bash
# Example membership changes (DO NOT run casually in production):
rabbitmq-queues add_member -p / orders.created.qq rabbit@node-d
rabbitmq-queues delete_member -p / orders.created.qq rabbit@node-c

# Rebalance LEADERS; does NOT change replica membership:
rabbitmq-queues rebalance quorum
```

Membership edits are Raft state changes requiring an active quorum to commit. You cannot magically "add a new node" once a queue has lost majority. Wait for the new member to catch up and confirm online member counts before decommissioning the old member.

**Leader rebalancing ≠ member reallocation.** Rebalancing redistributes leadership to relieve hot spots; it does not add queue replicas onto other nodes.

### 9.3. Placement Across Availability Zones

Three members on three VMs sharing one physical host **cannot** survive a host failure. To tolerate an availability zone outage, place members across genuinely independent failure domains.

Newer RabbitMQ versions support node-tag/AZ placement, inspectable via `quorum_status`. On Kubernetes, use the Cluster Operator/StatefulSets, persistent volumes, pod anti-affinity/topology spread, and `PodDisruptionBudget`s. Avoid spanning a single Raft cluster across flaky WAN links without weighing Raft latency and data-safety trade-offs.

## 10. Maintenance Runbook: Before, During, and After Stopping a Node

Execute only during an approved change window with authorized operators and a known rollback plan.

### 10.1. Before Maintenance

1. Identify the **target node**, cluster version, business-critical queues, and currently online members.
2. Run `cluster_status`, `quorum_status`, and `check_if_node_is_quorum_critical` as appropriate.
3. Confirm no other follower/node is offline such that stopping one more causes quorum loss.
4. Capture baseline queue ready/unacked, consumer ACK rates, publisher confirm p95/p99, outbox pending age, and broker disk/memory alarms.
5. Confirm clients have alternative endpoints to reconnect; check load balancer health checks and TLS/DNS.
6. Verify backup/DR procedures and designate an incident owner.
7. **Abort** if the node reports quorum-critical or any queue is already degraded to an unsafe state.

### 10.2. During Maintenance

- Stop/restart **one node at a time**; never roll nodes concurrently in a way that drops multiple members.
- Watch leader elections, connection reconnects, publisher NACKs/timeouts, consumer redeliveries, and queue backlogs.
- Maintain outbox relay backpressure while RabbitMQ is briefly disrupted; avoid high-rate infinite retries.
- Once the node returns, wait for members to catch up and redundancy to recover before moving to the next node.
- Never bundle queue deletion, group size edits, or `force_boot` into routine restarts outside an explicit change plan.

### 10.3. After Maintenance

- Queues have active leaders and full designed majority/replicas.
- Publisher and consumer clients reconnected and throughput is progressing.
- Publisher confirms/returns are healthy; timeouts and DLQ depth are not spiking.
- Outbox/retry backlogs are draining back to normal; event IDs reconcile with business effects.
- Document failover duration, confirmed/unknown publish attempts, redeliveries, and any anomalies for follow-up.

**"Node back up" does not mean "fully recovered."** A freshly restarted member may still be catching up on its replicated log. Verify redundancy and queue health before touching another node.

## 11. Severe Quorum Loss: Recovery Principles

When two of three members are lost and one cannot be restored immediately, prioritize **preserving data and isolating impact**:

1. Inspect nodes, network, disks, Erlang cookie/cluster membership, logs, and incident timeline.
2. Identify which members hold queue data and can be **restored intact**.
3. Never delete or redeclare the queue as another type just to "silence" publisher errors.
4. Never run `reset`, `force_boot`, or `forget_cluster_node` impulsively; doing so can destroy recovery paths or lose data.
5. Bring back enough original members whenever possible and confirm they catch up.
6. If majority is permanently lost, execute the **official disaster recovery** runbook for your broker version using backups/snapshots and business systems of record.
7. Post-recovery, reconcile outbox state, confirmed/unknown publish attempts, consumer processed-event ledgers, aggregate versions, and business state.
8. Explicitly document verified data, uncertain outcomes, and any data loss. Never infer from `messages_ready=0` that everything was processed.

Quorum queues raise data safety, yet **do not replace backups**. When a majority of nodes holding queue members is permanently lost, never assume all previously confirmed messages can be recovered from a minority replica alone.

## 12. Observability: Monitor Both Quorum and Business State

| Area | Metrics / Data | What It Explains |
|---|---|---|
| Cluster | Reachable peers, nodes down, partition/election logs | Node-level connectivity loss |
| Quorum queue | Leader ID, online member count, configured group size | Does the queue have a majority? |
| Availability | Quorum-critical nodes | Which nodes must not undergo maintenance |
| Publisher | ACK/NACK/return/timeout counts and confirm latency | Is the broker confirming publishes? |
| Consumer | Active listeners, deliveries, ACK rates, redeliveries | Are consumers making progress? |
| Queue | Ready, unacknowledged, DLQ depth | Backlogs and unacked deliveries |
| Storage | Disk/memory alarms, log replication/catch-up, I/O | Is replication bottlenecked? |
| App recovery | Spring connection recovery and listener restarts | Can clients reconnect and re-subscribe? |
| Business | Oldest outbox age, end-to-end event age, duplicate IDs | Real user/order impact |

Configure tiered **alerts**:

- **Critical:** a business-critical quorum queue loses majority.
- **Warning:** a 3-member queue drops to 2 online—still serving, zero fault tolerance left.
- **Critical:** publisher confirm timeouts + outbox age breach SLA.
- **Warning:** repeated leader elections, flapping quorum replicas, or recurring network partitions.
- **Critical:** consumer ACK rate nears 0 while ready count and event age climb.
- **Warning:** rising DLQ/retries or delivery limits dropping/dead-lettering under wrong policies.
- **Critical:** disk/memory alarms or insufficient storage for failover/catch-up.

Never monitor `rabbitmq_up` or online node counts alone. A healthy node may sit in a minority partition; a quorum queue lacking majority can stop serving messages while the Management UI still loads.

## 13. Chaos Tests in the Lab: Prove Failover Instead of Guessing

These experiments are strictly for **isolated test clusters** with rollback capability. Never stop or partition production nodes "just to test."

### 13.1. Lab Setup

Provision nodes A/B/C, a 3-member quorum queue, and the Section 6 exchange/binding. Producers emit unique event IDs from an outbox; consumers commit idempotently to the database. Before injecting faults, verify via `quorum_status` that all replicas are online and record baseline throughput and confirm latency.

### Experiment 1 — Stop a Follower

Stop one follower in the lab while keeping the leader and remaining follower online. Confirm the queue keeps 2/3 quorum and keeps processing. Observe lost redundancy, confirm RTT, and ACK rates; restore the node and verify catch-up.

### Experiment 2 — Stop the Leader

Stop the identified leader while keeping both followers connected. Observe the new leader election, delivery/confirm pause, publish timeouts/NACKs, and redeliveries. Once the queue resumes, reconcile event IDs and DB state.

### Experiment 3 — Partition A | B,C

Introduce a network split in the lab without deleting members. Verify the majority side elects a leader and continues; verify the minority side refuses quorum writes. A client connected to A is not enough to prove the queue works.

### Experiment 4 — Lose Two Members

Stop/isolate two members of the queue in the lab. Observe queue unavailability, `UNKNOWN`/NACK publisher outcomes, and stalled consumers. The app must not drop outbox intents or trigger retry storms. Restore enough members and reconcile.

### Experiment 5 — Disconnect Only the Publisher

Keep the broker cluster healthy while severing the publisher's connection to its active node. Spring reconnects to another endpoint; publishes awaiting confirms become `UNKNOWN`. Retry with the same `eventId` and a new `attemptId`; deduplicate at the consumer.

### Experiment 6 — Consumer Commits Before ACK

Let the listener commit to DB, then drop its connection before the broker receives the ACK. Upon redelivery, the unique marker blocks a second business write; inspect ACK rates, duplicate counts, and queue unacked counts.

### Experiment 7 — Adding a Node Does Not Grow Group Size Automatically

Add node D and verify the queue still holds only A/B/C when reconciliation is not configured. Distinguish cluster membership from queue membership. If practicing `add_member`, follow a change plan and confirm catch-up.

### Experiment 8 — Rolling Maintenance Gate

Simulate follower C offline and attempt to stop B. `check_if_node_is_quorum_critical` or the checklist must block any step that causes quorum loss. Proceed only after C recovers.

### Experiment 9 — DLX Target Unavailable

Send a poison message with DLX configured and take the target quorum queue below majority in the lab. Observe at-most-once vs. at-least-once dead-lettering where supported: source backpressure, internal retries, and duplicates when the target recovers.

### Experiment 10 — Delivery Limit Version Differences

Compare `basic.nack` requeue behavior between RabbitMQ 4.2 and 4.3 using matching lab setups/version docs. Confirm `delivery-count` does not increment on nack-requeue in 4.3, and avoid mistakenly relying on delivery limits to break nack loops.

**Success criteria:** Understand quorum by queue membership, observe leader elections and majority loss, never equate timeouts with guaranteed failures, tolerate consumer redeliveries, and ensure runbooks block maintenance that breaks majority.

## 14. Practical Incident Diagnostic Table

| Symptom | Hypothesis to Test | Verification Step |
|---|---|---|
| RabbitMQ port open yet publishes time out | Queue lost quorum, leader electing, or broker alarm | `quorum_status`, election logs, disk alarms |
| One node offline, queue still accepts messages | Majority remains | Online members and leader state |
| Leader lost, deliveries pause briefly | Leader election in progress | Logs, leader changes, confirm latency |
| Confirm succeeded yet consumer wrote twice | Old consumer ACK lost; redelivered | Processed-event ledger, `redelivered` |
| Cluster has 3/5 nodes yet queue fails | Two of the queue's three members are down | Member placement and quorum status |
| App reconnects yet messages still fail | Quorum queue unavailable | Per-queue quorum, not TCP alone |
| Large outbox backlog during outage | Relay lacks confirms; backpressure/retries | Confirm timeouts, pending age |
| Added new node yet queue no safer | Membership not expanded | CMR / member group size |
| DLQ grows after reconnect | Redelivery/poison handling | Delivery-count version, retry policy |
| Node back online yet readiness stays poor | Member catch-up or metadata/resource lag | Replica state, I/O, alarms |

**Never raise `concurrentConsumers` as a "fix for lost quorum."** Concurrency only affects throughput while a queue is healthy; it cannot give Raft a majority.

## 15. Production Go-Live Checklist

- [ ] Cluster and quorum queue members are spread across failure domains/AZs matching RPO/RTO.
- [ ] Verified live queues are type `quorum` with a leader and expected online members.
- [ ] Producers configure correlated confirms, returns, and `UNKNOWN` handling.
- [ ] Critical event intents use a transactional outbox or durable store.
- [ ] Consumers are idempotent inside a DB transaction using stable event IDs across retries.
- [ ] Retries, poison messages, delivery limits, and DLX match your RabbitMQ version.
- [ ] Never assume quorum DLX defaults to at-least-once.
- [ ] Spring apps configure cluster endpoints/load balancers and proper reconnect policies.
- [ ] Monitoring separates node health, queue quorum, publisher confirms, consumer ACKs, and business lag.
- [ ] Runbooks include `cluster_status`, `quorum_status`, and `check_if_node_is_quorum_critical`.
- [ ] Rolling upgrades block stopping another node before redundancy recovers.
- [ ] Tested leader loss, follower loss, network partitions, client reconnects, and lost ACKs.
- [ ] Backup/DR plans and post-outage event reconciliation procedures exist.

## 16. Common Misconceptions

- **"A three-node cluster means every queue has three replicas."** False; verify queue type and membership.
- **"As long as 3/5 nodes are online, all queues stay up."** False; **each queue's** quorum depends on its own members.
- **"Losing the leader loses all confirmed messages."** False; the surviving majority elects a new leader and recovers.
- **"Queue leader failovers are completely invisible to publishers/consumers."** Brief election pauses, confirm delays, and redeliveries can occur.
- **"Connecting to a node guarantees publishing succeeds."** False; the queue may sit in a minority or be unavailable.
- **"A publisher confirm ACK proves the consumer committed."** False; producer confirms and consumer ACKs are separate boundaries.
- **"A timeout means the broker never saved the message."** False; outcome is unknown—idempotency is required.
- **"Quorum queues guarantee exactly-once."** False; deliveries can still repeat.
- **"Adding node D automatically replicates all queues onto D."** Not by default; requires membership management/CMR.
- **"Rebalancing leaders adds replicas."** False; leader placement differs from member sets.
- **"Dead-lettering from quorum queues is at-least-once by default."** False; depends on policy.
- **"Delivery limits in 4.3 work identically to 4.2 for `basic.nack`."** False; check version docs.
- **"On quorum loss, just reset/delete the queue to recover quickly."** Destroys data; follow official runbooks.

## 17. Self-Check Questions

1. How does cluster membership differ from quorum queue membership?
2. How many members are needed for quorum on a 3-member queue? What about a 5-member queue?
3. How can a 5-node cluster with 3 nodes online still have an unavailable queue?
4. How does losing a follower differ in immediate impact from losing the leader?
5. When A is partitioned from B/C, which side can continue serving an A/B/C queue?
6. Which two steps do publisher confirm ACK and consumer ACK represent?
7. Why can an event already committed to the DB still redeliver during leader failover?
8. What does `spring.rabbitmq.addresses` help with, and what quorum loss can it never fix?
9. Does adding a new node to the cluster automatically create new replicas for all queues?
10. What checks should run before stopping a node for rolling maintenance?
11. Why should you not rely on `basic.nack(requeue=true)` to trip delivery limits on RabbitMQ 4.3?
12. When can at-least-once dead-lettering put backpressure on a source queue?
13. On permanent quorum loss, why rely on DR/backups instead of redeclaring the queue?
14. Why do publisher confirms still require an outbox and consumer idempotency?
15. Which metrics distinguish cluster failures, queue quorum loss, and business processing bottlenecks?

**Suggested Answers:** (1) Cluster nodes vs. replica members of a specific queue differ. (2) 2/3, 3/5. (3) Two of the queue's three members may be down. (4) Leader loss triggers election; follower loss continues if quorum holds. (5) The B/C majority. (6) Broker confirms publish; consumer confirms delivery. (7) Consumer ACK never reached the broker. (8) Reconnects to another node; cannot restore queue majority. (9) Not by default. (10) `check_if_node_is_quorum_critical` and `quorum_status`. (11) It no longer increments `delivery-count` as before. (12) Target fails to confirm or misroutes, so source retains dead letters. (13) Prevents data loss and controlled recovery preserves evidence. (14) Unknown publish outcomes and duplicate redeliveries. (15) Members/leader, confirms, ACK rates, queue depth, and outbox age.

## 18. Summary

A **RabbitMQ cluster** coordinates multiple nodes, yet availability for critical message flows hinges on **queue type and the actual members of each quorum queue**. With three members, a queue needs two nodes for majority; losing a follower shrinks redundancy; losing the leader while keeping majority triggers an election; losing majority halts the queue even if one node remains up.

On the **Spring AMQP** side, configure cluster endpoints, correlated publisher confirms/returns, safe retries for `UNKNOWN` outcomes, an outbox so publish intents are never lost, and idempotent consumers to absorb redeliveries. Operationally, track `quorum_status`, quorum-critical nodes, leader elections, ready/unacked queues, confirm latency, disk/network health, and business event age—and never take another node down for maintenance when a queue sits at bare majority.

**High availability is not just "three live RabbitMQ processes"; it means queues actually hold quorum, applications handle ACKs/timeouts properly, and data can be reconciled after any incident.**

### References

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft, members, majority, publisher confirms, delivery limits, dead-lettering, and membership.
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): node counts, client connections, and failover.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): leader election, majority/minority, RabbitMQ 4.3 notes.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering safety and policies.
- [RabbitMQ — Cluster Formation](https://www.rabbitmq.com/docs/cluster-formation): peer discovery and Kubernetes.
- [RabbitMQ — Quorum Status Monitoring](https://www.rabbitmq.com/kubernetes/operator/quorum-status): quorum-critical nodes and rolling operations.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory` and recovery.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms, returns, and publish reliability.
