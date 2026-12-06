# Testing Cluster Node Loss and Verifying Data Guarantee Limits

> **Chapter:** Testing  
> **Scope:** RabbitMQ clusters with Java/Spring AMQP; testing loss of follower, leader, majority of replicas, network partitions, producer/consumer connections, and storage; verifying data guarantees via publisher confirms, ACKs, ledgers, retries, and idempotency.

## 1. Problem: Does "Cluster Still Up" Mean "Zero Message Loss"?

An order system runs RabbitMQ across three nodes. Operations shuts down one node, the application keeps sending/receiving messages, and the team declares "the system is fault-tolerant with zero data loss." That conclusion omits critical facts:

- Which node hosted the queue, and is the queue **classic** or **quorum**?
- Does the queue actually have **three replicas**, or does the cluster merely have three nodes?
- Was the killed node the **leader** or a **follower** of the exact queue under test?
- Are messages that received **publisher confirm ACK** still processed after the node dies?
- Are publish attempts that **never received a confirm** mistakenly treated as lost?
- If a consumer updated the database without ACKing, is the message redelivered?
- When the cluster has only one of three replicas left, should it keep accepting writes or stop to preserve consistency?
- What happens if two replica volumes are permanently lost?

A proper test must distinguish **data safety**, **availability**, **delivery semantics**, and **business correctness**. Evidence is needed across multiple layers, not just seeing a message show up in the RabbitMQ Management UI.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain quorum/majority and the fault-tolerance bounds of quorum queues.
2. Establish pre-test preconditions with a three-node cluster, exact queue member count, and proper topology.
3. Design experiments for losing a follower, losing a leader, losing majority nodes, network partitions, and restarts.
4. Classify publishes as `CONFIRMED`, `RETURNED`, `NACKED`, or `IN_DOUBT` instead of guessing outcomes.
5. Reconcile messages using durable event IDs and verify consumer idempotency under redelivery.
6. Distinguish temporary cluster recovery from permanent loss of majority storage.
7. Define pass/fail criteria, measure recovery time, and accurately state the boundaries of test conclusions.

## 2. Four Concepts That Must Stay Separate

| Goal | Question | Appropriate evidence |
| --- | --- | --- |
| **Durability / data safety** | Do broker-confirmed messages survive faults within stated commitments? | Publisher confirms, member status, set of processed/stored event IDs |
| **Availability** | Does the broker keep serving requests when nodes drop? | Publish/ACK success rate, downtime, leader election duration |
| **At-least-once delivery** | Can deliveries reappear after faults? | Consumer redeliveries, message IDs, and retry logs |
| **Business idempotency** | Does reprocessing the same event trigger business effects twice? | Unique event IDs and database transactions |

A quorum queue can **sacrifice availability to preserve safety** when lacking a majority of replicas. This is intentional behavior: do not interpret a "publish timeout when 2/3 members are down" test as proof that older data was lost.

**Never merge three distinct acknowledgements:**

- **Publisher confirm:** the broker signals it accepted responsibility for the publish per the queue's mechanics.
- **Consumer acknowledgement:** the consumer reports the delivery was handled; RabbitMQ can remove it from the queue.
- **Database COMMIT:** business state was durably written to the database.

There is no default atomic transaction between broker and database. Thus, DB COMMIT can succeed while consumer ACK is lost; RabbitMQ may redeliver the message.

```mermaid
sequenceDiagram
    participant P as Java Publisher
    participant R as RabbitMQ Quorum Queue
    participant C as Consumer
    participant D as Database
    P->>R: Publish eventId=evt-101
    Note over R: Replicate/commit by majority
    R-->>P: Publisher confirm ACK
    R->>C: Deliver evt-101
    C->>D: Apply business transaction
    D-->>C: COMMIT
    C-->>R: Consumer ACK
```

## 3. The Fault Model Must Be Explicitly Declared

"Survives losing one node" means nothing unless you know **which node**, **whether disk survives**, and **how replicas are placed**.

| Fault | What happens | What to verify |
| --- | --- | --- |
| Graceful stop of one node | RabbitMQ application stops, data volume intact | Membership, reconnect, queue availability |
| Kill process/container | Node dies abruptly | Leader election, in-flight confirms, redelivery |
| Producer disconnect | Client loses channel/socket | Publish `IN_DOUBT`, retry same ID |
| Consumer disconnect | Unacked deliveries remain on broker | Redelivery, no duplicate business effect |
| Network partition | Nodes stay alive yet cannot talk | Majority/minority, only one side commits |
| Disk alarm or slow I/O | Flow control/latency rises | Confirm latency and backpressure |
| Loss of one replica volume | Copy on disk is lost | Recovery from remaining healthy majority |
| Loss of majority replica volumes | Insufficient copies remain | Outside single-replica fault tolerance guarantee |
| Queue TTL/overflow/reject | Messages may be dropped per policy | Do not confuse policy discards with replication loss |

**Key point:** killing a container and restarting it **with the same volume** is not equivalent to permanently losing a disk. Never use results from the first fault to make commitments about the second.

## 4. Quorum Queues and the Majority Condition

Quorum queues use a **Raft-like** consensus protocol, with one leader and followers per queue. The leader handles writes, and replicas coordinate to commit data by majority. When the leader becomes unavailable while a majority of members remain connected, the queue can elect a new leader and continue operating.

```mermaid
flowchart LR
    P[Publisher] --> A[Node A: queue leader]
    A <-->|Replicate| B[Node B: follower]
    A <-->|Replicate| C[Node C: follower]
    B <-->|Members communicate| C
    A --> D[Consumer delivery]
```

With **3 queue replicas**:

- Majority is `floor(3 / 2) + 1 = 2`.
- Losing **1 replica** leaves 2/3, still enough for majority.
- Losing **2 replicas** leaves 1/3, lacking majority to commit normal new writes.
- When a node returns, members may need to catch up; recovery time depends on cluster and workload.
- If **a majority of copies is permanently lost**, you cannot assume the queue recovers safely on its own.

| Actual queue member count | Majority | How many members can fail while keeping majority? |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

**Attention:** a five-node cluster does not mean a queue has five replicas. Every quorum queue has its **own membership**. Adding nodes to a cluster does not automatically add replicas to existing queues. Inspect the membership of **the exact queue** before injecting faults.

### Classic Queues Differ from Quorum Queues

Standard classic queues do not automatically replicate via consensus across multiple nodes. A durable classic queue can become unavailable when its hosting node goes down; if its volume is permanently lost, data is at risk. Never test a classic queue and interpret results using quorum queue majority guarantees. Nor should historic classic mirrored queues be treated as equivalent to modern quorum queues.

## 5. Minimum Test Environment

To test failover of a three-replica quorum queue, you need a **real RabbitMQ cluster with at least three nodes**, not a single `RabbitMQContainer`.

| Component | Example |
| --- | --- |
| RabbitMQ nodes | `rabbit@rmq1`, `rabbit@rmq2`, `rabbit@rmq3` |
| Vhost | `/it_failover` |
| Exchange | `it.failover.events` |
| Queue | `it.failover.orders.q`, type `quorum`, three members |
| Routing key | `orders.created` |
| Producer | Spring Boot/Java client with correlated publisher confirms |
| Consumer | Spring `@RabbitListener`, ACK after business COMMIT |
| Ledger | PostgreSQL/test storage **outside the faulted cluster** |
| Fault controller | Docker/Kubernetes/chaos test tooling dedicated to the lab |

Nodes must belong to the same cluster, each with its own storage, proper hostnames/Erlang cookie, and enough resources to run stably before testing. In Kubernetes, distinguish Pods from PVCs: deleting a Pod differs completely from deleting volume data.

**Never run fault injection on production or a test cluster shared with other teams.** You must have permission to stop/start and restore the dedicated environment. Tests deliberately cause outages, timeouts, and can cause data loss when exceeding the fault model.

### Mandatory Preflight Conditions

1. Verify all three nodes are cluster members and communicating.
2. Queue type is `quorum`, with **three online members** properly placed.
3. Identify which node is currently the queue's **leader**.
4. No leftover memory/disk alarms or network partitions from earlier tests.
5. Correct bindings, credentials, permissions, and vhost exist.
6. Publisher confirms and consumer acknowledgements are properly enabled.
7. Evidence ledger and idempotency store are ready, not stored on volumes subject to loss tests.
8. A cleanup plan exists to restore the cluster to healthy state before the next test.

## 6. Declaring a Quorum Queue with Spring AMQP

Lab-specific topology example (Spring Boot/Spring AMQP):

```java
package com.example.failover.config;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FailoverTopology {

    public static final String EXCHANGE = "it.failover.events";
    public static final String QUEUE = "it.failover.orders.q";
    public static final String KEY = "orders.created";

    @Bean
    DirectExchange eventExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue quorumWorkQueue() {
        return QueueBuilder.durable(QUEUE)
                .withArgument("x-queue-type", "quorum")
                .withArgument("x-quorum-initial-group-size", 3)
                .build();
    }

    @Bean
    Binding eventsBinding(
            @Qualifier("quorumWorkQueue") Queue queue,
            @Qualifier("eventExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(KEY);
    }
}
```

**Important:** `x-quorum-initial-group-size` is an initialization argument subject to broker/version support; **it is not proof the queue already has three online replicas**. Declare only after the cluster has the needed nodes, then inspect membership. If a queue with the same name already exists with another type/argument, redeclaring may fail with `PRECONDITION_FAILED`; never convert a classic queue to quorum merely by editing code.

Example application configuration:

```yaml
spring:
  rabbitmq:
    addresses: rmq1:5672,rmq2:5672,rmq3:5672
    virtual-host: /it_failover
    username: it_user
    password: test-secret-from-ci
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 10
        acknowledge-mode: auto
        default-requeue-rejected: false
```

The hostnames above only work when clients are on a network able to resolve them; if clients run outside the container network, use the actual exposed endpoints. The password above is a placeholder; never commit real credentials. `spring.rabbitmq.addresses` provides endpoints for clients to **reconnect**, not to form clusters or replicas.

With `default-requeue-rejected: false`, unhandled listener errors can trigger reject without requeue. Without a DLX/DLQ, failed messages can be discarded. When testing failover, use valid payloads or set up a dedicated DLQ so data/schema errors are not mistaken for replication faults.

## 7. Inspecting Cluster, Leader, and Replica State

Example commands run **in the test RabbitMQ environment**:

```bash
# Node status in cluster.
rabbitmqctl cluster_status

# Queue info in test vhost.
rabbitmqctl list_queues -p /it_failover name type state messages_ready messages_unacknowledged

# Leader/member/online state of quorum queue.
rabbitmq-queues quorum_status -p /it_failover it.failover.orders.q
```

Field names, syntax, and formatting can differ across RabbitMQ versions; consult `--help`, Management API, or Prometheus exporter when needed. **Never infer the leader from container order**, nor infer a quorum queue has three replicas solely from `cluster_status`.

Save observation snapshots before/after faults:

- Queue type, vhost, queue name, and routing.
- Leader and online replica members.
- `messages_ready`, `messages_unacknowledged`, consumer count.
- Network partitions, memory/disk alarms.
- RabbitMQ version, fault timestamp, leader-change timestamp.
- Publisher confirm/return/NACK rates and consumer ACK/redelivery rates.

If a queue is still recovering from a previous test, **never start a new test and draw conclusions from contaminated state**.

## 8. Ledger: Keeping Evidence Outside RabbitMQ

A common yet flawed test publishes 1,000 messages, sees queue size equal 0, and concludes zero data was lost. Queue ready can be 0 because consumers ACKed, messages are unacked/in DLQ, or messages were discarded by retention policies.

A **durable event ledger** must store at least:

```text
event_id
payload_hash
publish_attempt_id
attempt_started_at
attempt_completed_at
publish_outcome
business_processed_at
business_effect_count
fault_run_id
```

Every logical event has a stable `eventId`. Each publish call can have a distinct `publishAttemptId` to track publisher confirms independently.

| Outcome | Evidence | Interpretation |
| --- | --- | --- |
| `CONFIRMED_ROUTED` | Confirm ACK, no mandatory return | Broker confirmed publish with valid routing in test |
| `RETURNED` | Mandatory return for attempt | Not routed to target queue |
| `NACKED` | Publisher confirm NACK | Broker did not ACK responsibility for publish |
| `IN_DOUBT` | Timeout/disconnect, no definitive outcome | May or may not have committed; needs reconciliation |
| `BUSINESS_COMMITTED` | Database committed side effect | Business work completed, does not imply broker ACK arrived |
| `DUPLICATE_DELIVERY` | Consumer saw the same event ID again | Must be safely handled via idempotency |

**Never calculate "messages lost = attempts sent − confirms received"**. `IN_DOUBT` attempts cannot automatically be treated as lost. Conversely, `RabbitTemplate.send(...)` returning does not mean the broker sent a confirm.

### Reconciliation Principle

Let `C` be the set of event IDs confirmed/routed **prior to the fault**. Once the cluster stabilizes, consumers recover, and a reasonable wait elapses:

```text
For every id in C:
  business ledger has COMMITTED id
  OR the message still resides in a valid storage path,
  such as the verified main queue/retry queue/DLQ.

Do not require the listener to have been invoked strictly once.
Require each business event not to produce multiple side effects.
```

If an event is discarded due to TTL, overflow, or reject without DLQ, **explicitly document the policy**. That is a valid configured failure outcome, not to be lumped in with failover data loss.

## 9. Java Publisher Waiting for Correlated Confirms

Example using `RabbitTemplate`, `CorrelationData`, and `MessageProperties`:

```java
package com.example.failover.messaging;

import com.example.failover.config.FailoverTopology;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class EvidencePublisher {

    public enum Outcome { CONFIRMED_ROUTED, NACKED, RETURNED, IN_DOUBT }

    private final RabbitTemplate template;

    public EvidencePublisher(RabbitTemplate template) {
        this.template = template;
    }

    public Outcome publish(String eventId, String json)
            throws InterruptedException {

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding(StandardCharsets.UTF_8.name());
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
                json.getBytes(StandardCharsets.UTF_8), props);

        // Fixed business ID, distinct confirm ID per publish attempt.
        CorrelationData attempt = new CorrelationData(
                eventId + ":" + UUID.randomUUID());

        try {
            template.send(
                    FailoverTopology.EXCHANGE,
                    FailoverTopology.KEY,
                    message,
                    attempt);

            CorrelationData.Confirm confirm =
                    attempt.getFuture().get(10, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                return Outcome.NACKED;
            }
            if (attempt.getReturned() != null) {
                return Outcome.RETURNED;
            }
            return Outcome.CONFIRMED_ROUTED;
        } catch (TimeoutException | ExecutionException | AmqpException ex) {
            // Do not conclude the broker lost the message.
            return Outcome.IN_DOUBT;
        }
    }
}
```

For this example to work meaningfully, enable `publisher-confirm-type=correlated`, `publisher-returns=true`, and `mandatory=true`; the exchange/binding must exist. `template.send` may fail due to connection drops; in some scenarios the broker already committed while the confirm never arrived. On timeout/connection errors, record `IN_DOUBT` before deciding to retry.

The example uses a future with a timeout for clarity. High-throughput producers should design async confirms and **bound in-flight publishes** rather than blocking per thread. On `InterruptedException`, callers must restore the interrupt flag while keeping the inconclusive attempt recorded in the ledger written **prior to publishing**.

**Message ID differs from confirm correlation ID:** `messageId` represents the logical event and stays constant across retries. `CorrelationData` is created fresh per publish attempt to avoid mixing pending confirms. Publisher confirm ACK **does not prove the consumer finished processing**.

## 10. Java Consumer with Idempotency

A consumer can receive the same event multiple times, especially if a worker commits the DB yet the ACK fails to reach RabbitMQ. Therefore the consumer needs a durable idempotency key.

```java
package com.example.failover.messaging;

import com.example.failover.config.FailoverTopology;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class EvidenceConsumer {

    private final EventApplicationService service;

    public EvidenceConsumer(EventApplicationService service) {
        this.service = service;
    }

    @RabbitListener(queues = FailoverTopology.QUEUE)
    public void handle(Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }

        String json = new String(
                message.getBody(), StandardCharsets.UTF_8);

        // Business transaction must commit before method returns.
        service.applyOnce(eventId, json);
    }
}
```

Illustrative PostgreSQL table:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Handling inside **the same database transaction**:

```java
@Transactional
public void applyOnce(String eventId, String jsonPayload) {
    int inserted = jdbcTemplate.update(
            "INSERT INTO processed_events (consumer_name, event_id) " +
            "VALUES (?, ?) ON CONFLICT DO NOTHING",
            "orders-it-consumer", eventId);

    if (inserted == 0) {
        // Duplicate delivery: do not repeat side effects.
        return;
    }

    orderRepository.applyChange(jsonPayload);
}
```

`EventApplicationService`, `jdbcTemplate`, and `orderRepository` are application-defined classes/dependencies; this snippet illustrates the idea and requires Spring transaction imports and a configured transaction manager. When calling external APIs outside the database, add API-level idempotency keys or outbox/sagas; a DB transaction cannot roll back side effects already executed in another service.

Spring `AcknowledgeMode.AUTO` ACKs after the listener succeeds, which **differs** from AMQP broker auto-ack. If the consumer throws, retry/NACK/DLQ depends on container settings. If the listener offloads work to an executor and returns immediately, `AUTO` may ACK before work finishes; that is an anti-pattern when tests require proving real completion.

## 11. Failover Test Matrix

Assume prior to each test that the queue is quorum with **3 online members**, no alarms exist, and traffic targets only the test topology.

| Scenario | Majority intact? | Availability expectation | Data safety expectation |
| --- | --- | --- | --- |
| Lose follower | Yes, 2/3 | Continues operating, possible brief blip | Confirmed IDs still reconcile |
| Lose leader | Yes, 2/3 | Election and reconnect then recovery | Confirmed IDs still reconcile |
| Lose two members | **No**, 1/3 | Cannot commit normal new publishes | Old messages may await quorum recovery; do not assume lost |
| Leader isolated in minority | Majority on other two nodes | Majority can elect new leader; minority cannot commit independently | No divergent commit histories created |
| Publisher disconnect | Depends on broker state | Client may time out | Attempts missing confirm are `IN_DOUBT` |
| Consumer dies after DB COMMIT before ACK | Quorum can stay healthy | Delivery may be redelivered | Side effect runs only once |
| Permanently lose two replica volumes | No | Availability not guaranteed | **Outside single-replica fault tolerance** |

Do not expect "zero timeouts whatsoever" when killing the leader; networks/sockets can drop right during leader transition. The target is **safety**, optionally paired with environment-specific recovery-time SLOs.

## 12. Scenario A: Kill a Follower

**Goal:** verify the queue keeps majority when one follower stops abruptly.

1. Use `rabbitmq-queues quorum_status` to identify the leader and followers of the queue under test.
2. Snapshot online members, queue depth, consumer count, and confirm latency.
3. Publish a baseline batch of event IDs; record outcomes in the ledger.
4. Kill **only a confirmed follower**, never guessing a node by default naming order.
5. While the follower is down, run bounded publishing/consuming and record confirms.
6. Verify the remaining two members hold quorum, recording latency and reconnect counts.
7. Start the old follower with its **old volume**, wait for the member to come back online and catch up.
8. Reconcile every confirmed ID against the business ledger and message storage paths.

Illustrative commands **strictly for a Docker lab with named containers**:

```bash
# Must verify rmq2 is actually a follower before killing.
docker kill --signal=KILL rmq2

# Restore container with original data volume.
docker start rmq2
```

If orchestration spawns a fresh container when the process dies, verify the original volume reattached properly; stopping/starting a container does not prove storage remained intact if infrastructure provisions a blank volume. Tests must also verify **the fault actually occurred**; if the kill command failed, report inconclusive rather than PASS.

### Assertions

- The queue keeps serving while the two required replicas remain up.
- No confirmed event ID disappears from storage/consumption within the fault scope.
- Zero duplicate business side effects, even if duplicate deliveries occur.
- The old node recovers **membership/queue health**, not merely container `Up` status.

## 13. Scenario B: Kill the Leader and Verify Leader Election

Unlike the follower test, this must fault **the exact leader node of the queue**.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant A as Node A: old leader
    participant B as Node B
    participant C as Node C
    P->>A: Publish evt-200
    A->>B: Replicate entry
    A->>C: Replicate entry
    Note over A: Crash old leader
    B<->>C: Elect new leader with majority
    P->>B: Reconnect and continue
    B-->>P: Publisher confirms when committed
```

Steps:

1. Identify the current leader right before fault injection; if leadership just moved, update the target.
2. Start a steady producer recording IDs before every publish.
3. Kill the leader while some publish attempts are awaiting confirms.
4. Observe connection drops, failures/timeouts, election, and leader change.
5. Wait until two healthy members remain and the queue accepts new publishes.
6. Restore the old node and wait for stabilization.
7. Take the set of IDs confirmed before the fault and reconcile consumer/business state.
8. For `IN_DOUBT` attempts, consult the ledger and retry with **the same event ID** if needed.

### Why Can `IN_DOUBT` Lead to Duplicates?

```text
T0 Producer sends evt-250
T1 Leader receives evt-250
T2 Quorum commits evt-250
T3 Leader dies before confirm reaches publisher
T4 Producer sees timeout, unsure whether broker committed
T5 Producer retries evt-250 with same eventId
T6 Consumer may receive two deliveries for the same logical event
```

There is no way to deduce "the broker never received the message" solely from the publisher missing an ACK. Retrying is necessary to recover from uncertainty, so consumers must be idempotent.

### Wrong Assertions

- "Zero publish timeouts when leader dies": not a guarantee.
- "Zero duplicate deliveries": RabbitMQ can redeliver.
- "Node B always becomes the new leader": election does not promise a specific node.
- "Every publish attempt must be confirmed": in-flight attempts right during cluster/client faults can fail or go `IN_DOUBT`.

## 14. Scenario C: Lose Majority of Replicas

Stopping two nodes of a three-member queue leaves **1/3**. This intentionally exceeds single-replica fault tolerance.

```mermaid
flowchart LR
    Q[Quorum queue: 3 members] --> A[Node A down]
    Q --> B[Node B down]
    Q --> C[Node C online]
    C --> N[Only 1 of 3: no majority]
    N --> S[Cannot normally commit new writes]
```

Procedure:

1. Snapshot all events confirmed while the queue was healthy.
2. Gracefully stop two members, preserving volumes.
3. Attempt to publish with a bounded timeout; record outcomes without expecting successful new commits while lacking majority.
4. Verify the remaining broker process may still be online **yet the queue lacks quorum**.
5. Restore at least one member with intact data.
6. Wait for majority, leader election, and queue health.
7. Reconcile the older set of confirmed IDs.

**Crucial point:** a queue unable to accept writes while lacking majority does not prove old data was lost. Conversely, if two replicas lose **both their volumes permanently**, this is no longer a transient single-member outage that quorum queues are designed to survive. Never run force-recovery or member-deletion commands just to "make tests pass"; those can alter data history and belong to risk-assessed disaster recovery procedures.

## 15. Scenario D: Network Partition

A network partition can leave nodes **running** yet unable to exchange data. With three members, split into:

- One side with **2/3 majority**.
- One side with **1/3 minority**.

```mermaid
flowchart TB
    subgraph Majority["Majority side"]
      A[Node A]
      B[Node B]
      A <-->|Connected| B
    end
    subgraph Minority["Minority side"]
      C[Node C]
    end
    A -.->|Partitioned| C
    B -.->|Partitioned| C
    Majority --> Commit[Can elect leader and commit]
    Minority --> Wait[Cannot independently commit]
```

Consensus expects that **no two independent sides** simultaneously confirm conflicting write histories. The majority side can maintain an active leader; the minority side cannot independently commit new entries under quorum requirements.

You can use chaos tooling, network proxies, or network policies dedicated to the test environment to create a time-bounded partition. Include an **automatic fault-removal** safeguard after the test so the cluster is not left partitioned. A successful `rabbitmq-diagnostics ping` on the minority node only shows that process is alive, **not that the queue has quorum**.

### What to Observe

1. Which side held the leader before the fault?
2. Which node was the client connected to? Did the client retry to other endpoints?
3. Where and when did confirm ACKs occur?
4. After healing the network partition, do replica states converge properly?
5. Are any confirmed message IDs unreconcilable after recovery?

## 16. Scenario E: Consumer Crash Between DB COMMIT and ACK

This experiment proves **the boundary of at-least-once**, not quorum faults.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant A as Consumer A
    participant D as Database
    participant B as Consumer B
    Q->>A: Deliver evt-900
    A->>D: Update + processed_events insert
    D-->>A: COMMIT
    Note over A,Q: Crash A before broker ACK
    Q->>B: Redeliver evt-900
    B->>D: Check unique eventId
    D-->>B: Already processed
    B-->>Q: ACK without duplicate side effect
```

Use a controlled hook/barrier in the test application to stop the consumer **after the transaction COMMITs** yet before the container ACKs, rather than relying on random `Thread.sleep` delays.

**PASS when:** the message may redeliver, yet the business ledger for `evt-900` shows **one** effect; the new consumer identifies the duplicate and ACKs properly. Do not require total listener invocations to be one.

If the listener uses `AcknowledgeMode.NONE` (broker auto-ack) or returns before async work actually finishes, the test no longer verifies the ACK boundary targeted here.

## 17. DLX, Retry, TTL, and Overflow Can Alter Outcomes

A quorum queue survives leader loss within majority bounds, yet messages can still **be dropped per retention/reject policies**. Thus distinguish these states:

| Message state | Interpretation |
| --- | --- |
| Ready in main queue | Not yet delivered to consumer |
| Unacked | Delivered, awaiting consumer ACK |
| Business committed | Check ledger; broker ACK may not have arrived |
| In retry queue or DLQ | Retained along an intentional error path |
| Expired TTL/overflow or rejected without DLX | May have been discarded per policy |
| Publish `IN_DOUBT` | Uncertain whether broker committed |

**Dead-lettering does not automatically carry the same guarantees as publishing directly to a quorum queue.** Some RabbitMQ versions/configurations support at-least-once dead-lettering for quorum queues when matching conditions are met; never assume the default DLX path guarantees zero loss if the target queue is unavailable.

Quorum queues have delivery count/limit mechanics for poison messages; default behavior can shift between versions. If a test depends on exact retry counts, configure explicit policies and verify against the version instead of relying on defaults.

A test measuring post-failover data survival **should not combine a 5-second TTL with a 30-second wait**: messages disappearing due to TTL are not evidence of replication loss.

## 18. Recovery Time Differs from Data Guarantees

Upon leader loss, the system needs time to detect the failure, elect a new leader, let clients reconnect, re-register listeners, and drain backlog. That duration varies with network RTT, disk I/O, CPU, member count, load, version, and client settings.

| Metric | Monitoring target |
| --- | --- |
| Publisher confirm p50/p95/p99 | How slow broker ACKs become |
| Confirm timeout/NACK/return totals | Attempts lacking successful outcome |
| Queue ready/unacked | Backlog and deliveries awaiting ACK |
| Queue leader/members online | Whether election/recovery actually occurred |
| Consumer ACK rate | Completion processing speed |
| Redelivery count | How often messages return to consumers |
| Business idempotency hits | Duplicates occurred yet side effects blocked |
| Oldest pending age | Delay relative to SLA |
| Memory/disk alarms | Resource pressure skewing tests |

Metric names are descriptive; depending on RabbitMQ Prometheus exporter, Management API, and Spring Boot Actuator/Micrometer, some require custom instrumentation. Do not assume every table name exists verbatim by default.

### Proper Throughput

```text
Business throughput =
  first-time COMMITTED event IDs / measurement duration

Do not count duplicate deliveries as new business successes.
Do not count IN_DOUBT publish attempts as broker-confirmed.
```

Use **bounded eventually assertions** rather than fixed sleeps. For instance, "wait up to 90 seconds for the queue to become healthy" is a **test deadline**, not a guarantee that RabbitMQ always recovers in under 90 seconds in every environment.

## 19. Building a Repeatable Test Harness

A solid harness consists of four components:

```mermaid
flowchart LR
    T[JUnit Orchestrator] --> P[Producer + Confirm Ledger]
    T --> F[Fault Controller]
    T --> V[Verifier]
    P --> Q[(Three-node Quorum Queue)]
    F --> N[Stop / Kill / Partition]
    Q --> C[Idempotent Consumer]
    C --> DB[(Evidence DB)]
    V --> DB
    V --> Q
    V --> P
```

The Java test skeleton below **is pseudocode**, because interfaces `ClusterProbe`, `FaultController`, `EventGenerator`, and `EvidenceLedger` must be implemented by your project's test infrastructure:

```java
@Test
void confirmedMessagesSurviveLeaderLoss() {
    clusterProbe.awaitQuorumHealthy(3, Duration.ofSeconds(60));

    String leader = clusterProbe.currentLeader("it.failover.orders.q");

    Set<String> sentBefore = generator.publishBatch(500);
    ledger.awaitSettled(sentBefore, Duration.ofSeconds(30));
    Set<String> confirmedBefore =
            ledger.confirmedRoutedIds(sentBefore);

    try {
        faults.killNode(leader);
        clusterProbe.awaitWritableQuorum(Duration.ofSeconds(90));

        Set<String> sentAfter = generator.publishBatch(500);
        ledger.awaitSettled(sentAfter, Duration.ofSeconds(60));
    } finally {
        faults.restoreNode(leader);
    }

    clusterProbe.awaitQuorumHealthy(3, Duration.ofMinutes(3));
    ledger.reconcileAndRetryInDoubt();

    assertTrue(ledger.awaitAllAccountedFor(
            confirmedBefore, Duration.ofMinutes(2)));
    assertTrue(ledger.hasNoDuplicateBusinessEffects());
}
```

These interfaces are not part of Spring AMQP; this is a **test structure sketch**, not a standalone Java file. Example timeouts should be tuned to real SLOs and CI environments.

### Criteria for a Trustworthy Failover Test

- **Precondition:** exact queue type, leader, and online member count.
- **Fault ownership:** affect only nodes dedicated to the test.
- **Fault verification:** confirm the target node actually went down and leadership moved; otherwise the test is **INCONCLUSIVE**, not PASS.
- **Independent ledger:** message state does not depend on the storage being killed.
- **Bounded waiting:** no unbounded sleeps; enforce timeouts and timelines.
- **Recovery:** bring nodes back, verify member catch-up/queue health.
- **Reconciliation:** compare confirmed IDs against business state/retry/DLQ.
- **Separate assertions:** report safety and availability independently.
- **Cleanup:** even when assertions fail, clear faults in `finally` or test teardown.

Never stop a replica and merely assert the HTTP Management API returns 200: that endpoint does not prove the queue kept majority, elected a new leader, and preserved messages.

## 20. Defining PASS, FAIL, and INCONCLUSIVE

| Test | PASS if | FAIL/INCONCLUSIVE if |
| --- | --- | --- |
| Kill follower | Quorum holds, confirmed IDs reconcile, no duplicate effects | Confirmed ID lost or fault never happened |
| Kill leader | New leader/quorum elected, continues serving, confirmed IDs intact | Confirmed message vanished inexplicably or failed to kill actual leader |
| Lose 2/3 | No false successful commits for new writes lacking majority | Invalid commit confirms observed or fault misapplied |
| Disconnect publisher | `IN_DOUBT` attempts recorded/reconciled, retried with same ID | Timeout treated as lost or unverified success |
| Crash consumer | Redelivery causes no repeated business state | Double business side effects occurred |
| Node restored | Membership healthy, backlog resumes processing | Container Up yet queue still misses member |
| Retry/DLQ | Every event has a tracked terminal outcome | Silent discards/loops violating policy |

A test that fails to trigger the intended fault should be marked **INCONCLUSIVE**, never success. For example, if you intended to kill the leader, yet leadership moved right before the kill and you actually killed a follower: explicitly report that the leader-failover objective was not met.

## 21. Boundaries Against Overclaiming

### 21.1. Process Loss Differs from Storage Loss

| Fault | Storage state | Guarantee you can claim |
| --- | --- | --- |
| Kill/start same container and volume | Intact | Node failover/recovery |
| Lose one volume while 2/3 members hold data | One replica lost | Majority can still protect confirmed data |
| Permanently lose two volumes | Majority of replicas lost | Outside single-replica fault tolerance limit |
| Delete then recreate queue with same name | Fresh resource created | Not recovery of old queue data |
| Restore from backup | Depends on backup timestamp | Verifies backup RPO/RTO, distinct from quorum failover |

In Kubernetes, `kubectl delete pod` does not carry the same consequences as `kubectl delete pvc`. Do not conflate these two operations in one test and call them the same fault. For disaster recovery, verified snapshots/backups and runbooks are required.

### 21.2. Confirms Do Not Protect Against All Failures

Publisher confirms on quorum queues apply within the scope of **replication/quorum and surviving member data**. They cannot protect against operators deleting queues, TTL/overflow policies configured to drop messages, data corruption across a majority of replicas, or failure scenarios exceeding the designed fault tolerance.

### 21.3. At-Least-Once Is Not Exactly-Once

A message can be redelivered if an ACK fails to arrive; a producer can also resend after a confirm timeout. **RabbitMQ does not deduplicate solely because message IDs match.** Business idempotency must be implemented and tested separately.

### 21.4. Vhosts Do Not Isolate All Resources

A test vhost isolates queues/exchanges/bindings and permissions, yet multiple vhosts on the same cluster share CPU, disk, memory, and broker-level alarms. Serious chaos tests must use a dedicated cluster, not just a separate vhost on a shared broker.

## 22. Common Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Single `RabbitMQContainer` called a three-node cluster | No real failover | Provision three-node cluster, three-member queue |
| Three-node cluster assumed to mean every queue has three replicas | Misjudges majority | Check `quorum_status` per queue |
| Killing an arbitrary node and calling it leader failover | May only kill a follower | Measure leader right before fault |
| Checking only `RabbitTemplate.send` didn't throw | Lacks publisher confirm | Wait for correlated confirms, record ledger |
| Confirm timeout = message definitely lost | Unknown whether broker committed | `IN_DOUBT` and retry same event ID |
| Queue ready = 0 means zero loss | Messages may be unacked/DLQ/discarded | Reconcile ledger and all paths |
| Consumer ACK = atomic DB commit | Crash window exists | Commit before ACK and idempotency |
| Counting duplicate delivery as a safety error | At-least-once permits duplicates | Assert one business effect per event |
| Demanding writability when 2/3 down | Violates majority quorum | Evaluate safety and availability separately |
| Deleting volumes to simulate restarts | Changes fault model, can lose data | Separate process failures from disk loss |
| Force-recovering lost quorum automatically | Risk of data loss | Strictly controlled DR procedures only |
| Ignoring TTL/DLX/overflow | Confuses policy discards with replication loss | Isolate retention tests from failover tests |
| Checking node Up without checking members | Queue may not have caught up | Measure real quorum health |
| Fixed sleeps to measure election | Flaky on CI | Bounded polling and timelines |
| Not verifying the fault occurred | False PASS possible | Fault verification and INCONCLUSIVE |
| Testing on a cluster shared with other teams | Disrupts other teams' work | Dedicated lab cluster |
| Assuming DLX always stores safely | Default dead-letter may not be at-least-once | Verify dead-letter strategy/policies |
| Retrying with a new event ID | Causes duplicate side effects | Keep business ID stable across retries |

## 23. Comprehensive Lab Exercise

**Scenario:** An order application publishes 1,000 `orders.created` events; RabbitMQ has three nodes and a quorum queue with three replicas. The consumer uses Spring AMQP, and the database has a `processed_events` table. The team must prove the system survives losing **one node** under stated conditions and explain the boundary when losing **two nodes**.

### Part A — Build the System

1. Create a three-node cluster in the lab with dedicated vhost and topology.
2. Verify the queue actually has three members and identify the current leader.
3. Enable correlated confirms, returns, mandatory; every event has a unique ID.
4. Create a producer ledger outside RabbitMQ and an idempotency table in the database.
5. Enable consumer ACKs after business COMMIT; set up queue/cluster metrics observation.

### Part B — Baseline

1. Send `evt-0001` through `evt-1000`.
2. Wait for confirms with timeouts; record each outcome.
3. Reconcile confirmed IDs with the business ledger.
4. Record baseline latency, throughput, consumer ACK rate, and queue depth.

### Part C — Follower Loss

1. Identify a genuine follower.
2. Kill the follower and continue publishing/consuming.
3. Verify majority remains, recording confirm/timeout counts.
4. Start the follower with its original volume and wait for the member to come online.
5. Reconcile confirmed IDs; verify zero duplicate business effects.

### Part D — Leader Loss

1. Restore all three cluster members and identify the new leader.
2. Start steady publisher load, then kill the exact leader.
3. Record timeline of disconnects, leader election, reconnect, and confirm resumption.
4. Retry `IN_DOUBT` attempts with the same `eventId`.
5. Verify the pre-fault confirmed set either has outcomes or remains in valid storage paths.

### Part E — Majority Loss

1. Return the cluster to healthy state.
2. Stop two members, leaving 1/3.
3. Attempt publishes with bounded timeouts; do not expect new successful commits while lacking majority.
4. Restore members holding data and verify queue recovery.
5. Explicitly state that permanent loss of two volumes lies outside single-member fault tolerance.

### Part F — Crash After Commit Before ACK

1. Use a test hook to stop a consumer after database COMMIT.
2. Let the message redeliver to another consumer.
3. Verify that event ID still produces only one business effect.
4. Record redelivery as normal at-least-once behavior.

### Part G — Result Report

Report includes cluster/queue membership, leader before/after, injected faults, confirmed/returned/nacked/in-doubt counts, business-committed event IDs, duplicate deliveries, downtime, confirm p95/p99, backlog, retries/DLQ, separate safety and availability conclusions, and untested boundaries.

### Passing Criteria

The lab succeeds when you demonstrate **ledger reconciliation of confirmed messages**, **recovery while majority holds**, **write unavailability when majority is lost**, **idempotent consumers under redelivery**, and **reporting strictly scoped to the fault model**. Claims like "tests passed so zero data can ever be lost" are rejected.

## 24. Self-Check Questions

1. Does a three-node cluster automatically mean every quorum queue has three replicas?
2. How many reachable members does a three-replica quorum queue need to commit?
3. Why does losing 2/3 replicas cause loss of availability without proving confirmed messages were lost?
4. How do publisher confirms and consumer ACKs differ?
5. Why is `RabbitTemplate.send` returning insufficient to prove durability?
6. What is an `IN_DOUBT` message? Why can't it be assumed lost?
7. Why should `messageId` stay stable while `CorrelationData` can be fresh on each publish attempt?
8. Can killing a follower prove leader failover?
9. Why inspect the queue leader right before fault injection?
10. Why is `messages_ready=0` insufficient to conclude the queue finished processing everything?
11. If the database commits before ACK and the consumer dies, what error could happen?
12. How does consumer idempotency solve duplicate deliveries?
13. Do DLX/DLQ paths always guarantee at-least-once?
14. How does stopping/starting a pod with an old volume differ from permanently deleting a PVC?
15. When should an experiment report `INCONCLUSIVE` instead of `PASS`?
16. After a successful leader-loss test, can you promise zero data loss under all forms of storage failure?

## 25. Takeaway

Testing RabbitMQ cluster node loss is about verifying **conditional guarantees**, not merely seeing whether the broker still listens on TCP. For quorum queues, verify **the exact queue type, leader, and online replica count**; with a majority intact, the queue can recover from losing one member, whereas without majority it cannot commit normally.

**Publisher confirms do not mean the consumer finished**, and **consumer ACKs do not create exactly-once processing**. Publish attempts missing confirms may already be committed by the broker and must be recorded as `IN_DOUBT`; retrying with a stable business ID and an idempotent consumer is required to handle duplicates.

A high-quality test requires an **external ledger**, fault preconditions, fault verification, bounded polling, cluster restoration, per-event-ID reconciliation, and separate reporting of **safety**, **availability**, and **business correctness**. Conclusions hold only within the tested faults, topologies, and configurations.

## References

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Network Partitions](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — CLI Tools](https://www.rabbitmq.com/docs/cli)
- [Spring AMQP — Message Sending, Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring Boot — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
