# Quorum queue, replication, and majority quorum requirements

In an asynchronous processing system, an order or payment message may have already been accepted into RabbitMQ but not yet processed by a consumer. If the broker node hosting the queue fails, what protects the message? How can another node continue serving the queue without accepting two conflicting write histories during a network partition?

A **quorum queue** is a RabbitMQ queue type designed for workloads where data must be **replicated across multiple nodes** and where a consensus mechanism is needed to decide which log entries are accepted. Quorum queues use the **Raft** algorithm, organizing replicas into members with a **leader** and **followers**; critical decisions must be accepted by a **majority (quorum)** of members.

This lesson belongs to the **Queue Types** chapter of the **SPRING_AMQP** module. You will connect how quorum queues operate with familiar Spring AMQP components: `RabbitTemplate`, `@RabbitListener`, `DirectExchange`, `Queue`, and `Binding`, as well as publisher confirms, consumer ACKs, retries, dead-lettering, transactions, and system monitoring.

After completing this lesson, you will be able to:

1. Explain how a quorum queue differs from a classic queue and why replication requires consensus.
2. Calculate the minimum number of members needed for a quorum and analyze the fault tolerance of 1-, 3-, and 5-replica groups.
3. Predict behavior when the leader is lost, a follower is lost, or the cluster experiences a network partition.
4. Declare a quorum queue in Spring Boot/Spring AMQP and route messages into it.
5. Distinguish between publisher confirm, quorum commit, and consumer acknowledgement.
6. Plan monitoring, replica scaling, recovery, and duplicate-processing prevention for critical systems.

## 1. The problem: durable queues that still depend on a single node

Consider a `Payment Service` publishing a `payment.completed` event. An `Invoice Service` consumes the message to issue an invoice. While the consumer is temporarily paused, the message waits in the queue.

If the queue only stores data on a single broker node, a disk failure or permanent loss of that node can cause data loss, even if the queue is declared `durable` and the message is marked `persistent`. Those two properties help survive clean or supported restarts, but **they do not automatically create copies of the data on other nodes**.

Quorum queues are designed to reduce this risk by maintaining multiple replicas of the same log across RabbitMQ nodes.

```mermaid
flowchart LR
    P["Payment Service<br/>RabbitTemplate"] --> X{"payments.events<br/>DirectExchange"}
    X -->|"payment.completed"| Q["payments.completed.q<br/>quorum queue"]
    subgraph R["Replica group of a quorum queue"]
        L["Node A<br/>Leader"]
        F1["Node B<br/>Follower"]
        F2["Node C<br/>Follower"]
        L <-->|"Raft replication"| F1
        L <-->|"Raft replication"| F2
    end
    Q -. "Implemented by" .-> R
    R --> C["Invoice Service<br/>@RabbitListener"]
```

This diagram represents **one queue with three replicas** across three RabbitMQ nodes. It does not represent three independent business queues. The exchange routes messages to the queue; inside the queue, the Raft mechanism governs how data is written and replicated.

**A quorum queue does not replace your database, outbox, backups, or idempotency.** It protects one stage of the messaging pipeline; the other stages still require dedicated design.

## 2. What is a quorum queue?

A quorum queue in RabbitMQ has the following key characteristics:

- **Replicated queue:** queue data is represented as a replicated log across multiple members residing on different RabbitMQ nodes.
- **One leader at a time while quorum holds:** the leader coordinates operations for the queue; followers replicate the log and participate in leader elections when needed.
- **Uses Raft for consensus:** a log entry is only considered committed under consensus once a majority of members accept it.
- **Leader failover:** if the leader is lost while the remaining members still form a quorum, the system can elect a new leader and continue serving after a brief interruption.
- **Safety-oriented:** when a majority is unavailable, the queue restricts operations requiring consensus so two partitioned sides cannot independently confirm incompatible write histories.

The queue is a logical entity; each replica is **a queue member on a broker node**, not a consumer and not a copy run by your application.

### 2.1. Classic queue vs. quorum queue

| Aspect | Classic queue | Quorum queue |
|---|---|---|
| Primary purpose | General-purpose queue with lower overhead for many workloads | Queue with replicated data and consensus-based failover |
| Data placement | One queue has one primary storage location in modern classic mode | Multiple replicas of the same queue across different nodes |
| Raft consensus | No | Yes |
| Loss of node holding data | Risk of queue unavailability or data loss if the node/disk fails | Can continue if a majority of members and supporting infrastructure remain |
| Cost | Typically more resource-efficient | Higher disk, network, and replication overhead |
| Throughput scaling | Depends on workload and job type | Adding replicas primarily increases fault tolerance, not single-queue throughput |
| Best fit | Routine tasks with lower data-protection requirements | Critical business messages requiring higher availability and data safety |

Choosing a quorum queue does not mean the system is always faster or that every message needs replication. For easily regenerable data or short-lived non-critical tasks, replication overhead may not be justified. Conversely, if losing a message has major business impact, consider quorum queues together with confirmation and recovery mechanisms.

## 3. Raft: leader, followers, and the replicated log

Quorum queues use the Raft consensus model. Conceptually, each member maintains a log; the leader receives queue operations, replicates log entries to followers, and only commits an entry once the majority condition is met.

A publish to a quorum queue can be visualized as follows:

```mermaid
sequenceDiagram
    participant P as Producer
    participant L as Queue leader (A)
    participant B as Follower (B)
    participant C as Follower (C)
    P->>L: Publish(message)
    L->>B: Replicate log entry
    L->>C: Replicate log entry
    B-->>L: Entry acknowledged
    Note over L,C: With a group of 3, leader + 1 follower = majority 2/3
    L->>L: Entry meets commit condition
    L-->>P: Publisher confirm per broker mechanism
    C-->>L: Catches up on log (may arrive later)
```

The diagram illustrates the **majority condition**; follower C is not required to respond before the broker confirms. Actual log persistence and confirmation ordering depend on the protocol, broker version, configuration, and cluster state.

Key terms to distinguish:

| Term | Meaning |
|---|---|
| **Member/replica** | A member of a quorum queue holding a log copy on a RabbitMQ node |
| **Leader** | The member currently coordinating queue operations |
| **Follower** | A member following the leader, replicating the log, and eligible to participate in elections |
| **Commit** | A log entry that has satisfied Raft consensus |
| **Publisher confirm** | Signal sent by the broker to the producer about publish outcome per RabbitMQ confirm semantics |
| **Consumer ACK** | Signal sent by the consumer after processing a delivery per listener policy |

Do not conflate **written to one follower's memory/disk**, **committed by a majority**, **publisher confirm sent**, and **consumer completed business logic**. These are distinct milestones.

### 3.1. Quorum belongs to each individual queue

A five-node RabbitMQ cluster does not mean every quorum queue has five replicas. **The member list is managed per queue**. For example:

- `payments.completed.q` has members on A, B, and C.
- `notifications.email.q` has members on B, C, and D.
- Node E belongs to the cluster but is not a member of either queue above.

If A is lost, only the queues that have A as a member are directly affected in their replication group. Therefore, when evaluating fault tolerance, you must know the **actual membership and leader of each quorum queue**, not merely count cluster nodes.

### 3.2. Adding consumers does not add replicas

Three Spring Boot containers all running `@RabbitListener(queues = "payments.completed.q")` create multiple competing consumers receiving deliveries from **one queue**. That does not increase the number of Raft members.

Conversely, expanding members from three to five is a RabbitMQ operational action unrelated to the number of Java listeners. Increasing replicas mainly serves fault tolerance; increasing consumers serves message processing capacity, though database and downstream service limits must also be considered.

## 4. Majority quorum requirement

Suppose a quorum queue has **N members in its current configuration**. The minimum number of members required for a majority is:

```text
quorum(N) = floor(N / 2) + 1

Maximum members that can be lost while preserving quorum
= N - quorum(N)
```

Examples:

| N (members) | Minimum majority | Max lost members with quorum remaining | Notes |
|---:|---:|---:|---|
| 1 | 1 | 0 | No node fault tolerance |
| 2 | 2 | 0 | Losing one member loses quorum |
| 3 | 2 | 1 | Tolerates loss of one member |
| 4 | 3 | 1 | Tolerates no more failures than a group of 3 |
| 5 | 3 | 2 | Tolerates loss of two members |
| 7 | 4 | 3 | Higher fault tolerance, but higher overhead as well |

**Why are odd numbers usually chosen?** Do two and three members both tolerate at most one failure? **No:** two members require both to stay up, tolerating **0** failures; three members only require two, tolerating **1** failure. Similarly, four and five members both require three votes, yet five members tolerate two failures compared to one for four members. Thus, **3 or 5** members usually provide a better balance between fault tolerance and cost.

### 4.1. Three-replica example

With A, B, C:

```text
State 1: A ✓   B ✓   C ✓    → 3/3: quorum holds
State 2: A ✗   B ✓   C ✓    → 2/3: quorum holds
State 3: A ✓   B ✗   C ✗    → 1/3: quorum lost
State 4: A ✗   B ✗   C ✗    → 0/3: quorum lost
```

If A is the leader and stops, B and C can elect a new leader while quorum holds. Election, reconnection, and handling in-flight requests may cause a brief disruption that the application must tolerate.

If only A remains, the group lacks a majority. Having one member running and reachable over the network **is not enough** for the queue to keep confirming operations that require consensus.

### 4.2. Five-replica example

With A, B, C, D, E, the threshold is **3/5**. If two nodes are lost, the remaining three still form a quorum; if three are lost, only two remain, which is insufficient.

This is fault tolerance per **queue member**. If three containers are placed on the same physical machine and that machine fails, all three replicas can be lost simultaneously. Therefore, spread members across independent fault domains such as hosts or availability zones according to your reliability target.

### 4.3. Why can't the minority keep accepting writes?

Suppose a three-member group splits into side A and side B+C:

```mermaid
flowchart LR
    subgraph MIN["Minority partition: 1/3"]
      A["Node A"]
    end
    subgraph MAJ["Majority partition: 2/3"]
      B["Node B"]
      C["Node C"]
      B <--> C
    end
    A -. "Network partition" .- B
```

If both A and B+C could independently confirm writes, reconnecting the network would leave two potentially conflicting histories. Raft protects data safety by allowing only the majority side to make consensus decisions. Side A has no quorum, even if A was previously the leader.

**Core trade-off:** quorum queues prioritize the consistency of committed data; when a majority is lost, availability for consensus operations is impacted. There is no setting for "a quorum queue that always accepts writes even with only one replica left" while preserving the same consensus guarantees.

## 5. Quorum queues and failure scenarios

| Scenario (3-member queue) | Quorum intact? | What can happen |
|---|---|---|
| One follower temporarily down | Yes: 2/3 | The active leader can continue; the lost replica catches up upon return |
| Leader lost, two followers up | Yes: 2/3 | A new leader is elected; publish/consume may pause briefly during transition |
| Two members lost | No: 1/3 | The queue cannot continue normal consensus-requiring operations |
| 1 vs. 2 network partition | Only the 2/3 side has quorum | The majority side can continue after election; the minority cannot confirm conflicting writes |
| One member permanently lost | Temporarily: 2/3 | Requires a member recovery/replacement procedure, as losing one more member loses quorum |
| Spring Boot consumer crashes | Membership unchanged | Unacked deliveries can be redelivered once a consumer/connection recovers |
| Spring Boot producer crashes before receiving confirm | Indeterminate from producer's perspective | The broker may have committed the message; producer must handle uncertain state and potential duplicates |

### 5.1. Data safety and serviceability are distinct

Having quorum allows the queue to continue operating, but **does not mean every client can always stay connected**. Producers or consumers might point at a dead node or be cut off from the majority side. Applications need properly configured broker endpoints, load balancers, reconnect strategies, and timeouts.

With Spring AMQP, `CachingConnectionFactory` and listener containers provide library-level connection and recovery mechanisms; actual recovery also depends on network topology and how multiple broker nodes are exposed. During failover, an in-flight publish awaiting confirm can end with an uncertain outcome from the producer's standpoint. Retry mechanisms must be paired with idempotency.

### 5.2. A returning node does not automatically restore member count

A node joining the cluster is not automatically a replica of a new quorum queue. When a node rejoins or after replacing a host, verify whether it is still a member of the queue, whether it has caught up on the log, and whether topology membership has reached its target size.

Adding/removing members, replacing failed nodes, changing leader placement, and recovering from quorum loss must follow RabbitMQ operational procedures matching your version. **Never delete and redeclare a queue to "fix replication" while it holds important data**; deleting a queue has data-loss consequences and is not a safe way to modify membership.

## 6. Declaring a quorum queue with Spring AMQP

Spring AMQP supports declaring a quorum queue via the queue argument `x-queue-type = quorum`. Producer and consumer code using `RabbitTemplate` and `@RabbitListener` looks similar to regular queues; the primary differences lie in **broker topology and operational behavior**.

### 6.1. Preparing a RabbitMQ broker to test the API

If you only need to practice declaration, routing, and message handling, you can run a local broker:

```bash
docker run -d --rm --name rabbitmq-quorum-demo -p 5672:5672 -p 15672:15672 -e RABBITMQ_DEFAULT_USER=demo -e RABBITMQ_DEFAULT_PASS=demo-local-only rabbitmq:4-management
```

The management UI is at `http://localhost:15672`, with credentials `demo` / `demo-local-only`; the AMQP port is `5672`.

**Important limitation:** a quorum queue created on a **single-node** broker can only have **one member**, meaning `quorum(1) = 1`. This setup lets you test Spring AMQP, but **does not demonstrate replication or fault tolerance**. Real failover testing requires a properly configured multi-node RabbitMQ cluster, typically at least three nodes for a three-member group.

### 6.2. Dependencies and application.yml

In a Spring Boot application, use the AMQP starter and add Web for a demo endpoint:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: demo
    password: demo-local-only
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

This configuration enables publisher confirm and return capabilities when AMQP conditions are met. **Configuring properties alone does not tell your application whether a publish was confirmed**: you must actively observe confirm results, correlation, and returned messages.

### 6.3. Defining the queue, exchange, and binding

Create `PaymentMessagingConfiguration.java`:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PaymentMessagingConfiguration {
    public static final String EXCHANGE = "payments.events";
    public static final String QUEUE = "payments.completed.q";
    public static final String ROUTING_KEY = "payment.completed";

    @Bean
    DirectExchange paymentsExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue paymentsQuorumQueue() {
        return QueueBuilder.durable(QUEUE)
                .withArgument("x-queue-type", "quorum")
                .build();
    }

    @Bean
    Binding paymentsCompletedBinding(
            Queue paymentsQuorumQueue,
            DirectExchange paymentsExchange) {
        return BindingBuilder.bind(paymentsQuorumQueue)
                .to(paymentsExchange)
                .with(ROUTING_KEY);
    }
}
```

Two especially important details:

1. `x-queue-type: quorum` tells RabbitMQ to create a quorum queue. This queue type is designed to be **durable**, not a temporary `exclusive`/`auto-delete` queue.
2. `QueueBuilder.durable(...)` declares queue properties. It **does not set the member count**; member count comes from the cluster topology and membership configuration when the queue is created.

Spring Boot typically provides `RabbitAdmin` to declare `Queue`, `Exchange`, and `Binding` beans on the broker when connectivity and auto-declare conditions hold. If `payments.completed.q` **already exists as a classic queue**, adding `x-queue-type=quorum` in Java **does not convert it in place**. The broker will reject the declaration due to conflicting queue arguments. Changing a queue type that holds data requires a safe migration plan and appropriate pausing/draining/replay mechanisms.

### 6.4. Publishing with RabbitTemplate

Create `PaymentPublisher.java`:

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class PaymentPublisher {
    private final RabbitTemplate rabbitTemplate;

    public PaymentPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCompleted(String eventId) {
        rabbitTemplate.convertAndSend(
                PaymentMessagingConfiguration.EXCHANGE,
                PaymentMessagingConfiguration.ROUTING_KEY,
                eventId,
                new CorrelationData(eventId)
        );
    }
}
```

The example intentionally sends `String eventId` to focus on the message path. In real systems, send a payload with an explicit schema—such as `eventId`, `paymentId`, `occurredAt`, `eventType`, and `version`—and standardize the JSON converter across services.

`CorrelationData` helps distinguish publish requests when tracking confirms. Here, callbacks or confirmation futures are not yet handled: a normal return from `convertAndSend(...)` does not by itself prove the quorum queue committed the message, much less that a consumer processed it.

### 6.5. Consuming with @RabbitListener

Create `PaymentCompletedListener.java`:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentCompletedListener {
    @RabbitListener(queues = PaymentMessagingConfiguration.QUEUE)
    public void onPaymentCompleted(String eventId) {
        System.out.println("Process payment event: " + eventId);
    }
}
```

Even though the queue has multiple replicas, the consumer still registers against **one queue name** as usual. The Spring AMQP listener container interacts with the broker and handles acknowledgements according to configuration.

With Spring's standard `AcknowledgeMode.AUTO`, the container sends an ACK after the handler finishes normally. This is **different** from broker *auto-ack/no-ack*, where the broker does not wait for a consumer ACK. If the handler throws an exception, reject/requeue/retry behavior depends on the container configuration.

### 6.6. Demo endpoint and verification

Create `PaymentDemoController.java`:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PaymentDemoController {
    private final PaymentPublisher publisher;

    public PaymentDemoController(PaymentPublisher publisher) {
        this.publisher = publisher;
    }

    @PostMapping("/demo/payments/{eventId}/complete")
    public ResponseEntity<Void> completed(@PathVariable String eventId) {
        publisher.publishCompleted(eventId);
        return ResponseEntity.accepted().build();
    }
}
```

Place the classes in a package scanned by `@SpringBootApplication`, then run the application and send:

```bash
curl -X POST http://localhost:8080/demo/payments/event-1001/complete
```

Expected console output:

```text
Process payment event: event-1001
```

In the RabbitMQ Management UI, verify that `payments.completed.q` has **type = quorum**, a binding from `payments.events` with routing key `payment.completed`, the member/leader list (if exposed by your UI version), messages ready/unacknowledged counts, and publish/ack rates.

HTTP `202 Accepted` in the demo **only means the controller responded after invoking publish**. For an API to claim "the broker safely received it," you must track publisher confirms and design appropriate response or compensation handling.

## 7. How do you get three real replicas?

The Java code in section 6 runs against a single-node RabbitMQ and can also work against a multi-node cluster. **Replication is managed by the RabbitMQ cluster**, not by a publish loop in Java.

A three-member lab requires:

1. Having **three real RabbitMQ nodes** joined in the same cluster—for example A, B, and C—on independent environments suitable for testing node loss.
2. Declaring the quorum queue **after** the nodes are ready and verifying that the queue's member list contains all three members.
3. Connecting Spring Boot to the broker cluster with appropriate connection/recovery settings; sending messages and inspecting state via management.
4. Stopping one member (or isolating a node in the lab) and observing the leader, quorum, and how publishing/consuming continues.
5. Bringing the node back, verifying the member catches up on the log, and confirming the queue state recovers.

Depending on the RabbitMQ release, initial member count configuration and membership adjustment tools may vary. Always check **actual queue membership** before assuming a lab has three replicas. A three-node cluster does not automatically guarantee every queue has three members under all states and configurations.

### 7.1. Test scenarios with clear expectations

| Test | Expectation for a 3-member queue |
|---|---|
| All three nodes running | Quorum 3/3 |
| Stop one follower | 2/3 remaining, quorum intact; no leader election triggered if the leader stays up |
| Recover the follower | Member rejoins and syncs via broker mechanism |
| Stop leader while two followers stay up | New leader elected; application may need to reconnect/retry |
| Only one member left | Quorum lost; operations requiring consensus cannot complete normally |
| Restore enough members after outage | Verify quorum/leader, log replication, deliveries, and publisher confirms |

**Never test "losing two nodes" in production.** For real systems, run bounded drills in staging, observe recovery, measure latency, and document recovery procedures before rolling out broadly.

### 7.2. Initial size and changing membership

Quorum queues support configuring the initial member group size at declaration time and mechanisms to alter membership later. RabbitMQ can select eligible nodes for the initial group, though the final count still depends on the available cluster and configuration.

Distinguish clearly:

- **Adding a node to the cluster** is not equivalent to **adding a member to every quorum queue**.
- **Increasing consumers** does not increase replicas.
- **Growing from three to five members** lets the queue tolerate one additional node failure (two instead of one), at the cost of extra resources.
- **Shrinking members** changes the denominator N in majority calculations and requires controlled execution; never do it haphazardly when a cluster has already lost quorum.

A safe practice is to track target member count, current member count, node placement, and leader state for each queue. RabbitMQ admin tools provide commands to inspect and adjust membership; verify exact syntax and behavior against your deployed broker version.

## 8. Publisher confirms and consumer ACKs in quorum queues

Separate **reliability when a producer sends to the queue** from **reliability when a consumer processes the message**.

```mermaid
sequenceDiagram
    participant DB as Payment DB
    participant P as Payment producer
    participant R as Raft quorum queue
    participant C as Invoice consumer
    P->>DB: Write payment
    P->>R: Publish event
    R->>R: Replicate / commit via quorum
    R-->>P: Publisher confirm
    R->>C: Deliver message
    C->>C: Process business logic
    C-->>R: Consumer ACK
```

| Milestone | What is known | What is still unknown |
|---|---|---|
| `convertAndSend` returns | Code invoked send without a synchronous error at that point | Whether the broker has committed it |
| Publisher confirm ACK received for a message routed to a quorum queue | Broker confirms the publish per queue and confirm guarantees | Whether the consumer has finished business logic |
| Broker returns message (publisher return) | No matching target queue under mandatory/return rules | Cannot infer success from confirm alone |
| Consumer ACK after handler | Consumer reports delivery complete per handler logic | Whether database updates duplicated or another service still failed |

A quorum queue does not turn `RabbitTemplate` into a synchronous request/reply call to the consumer. If a producer loses connection before receiving a confirm, the publish outcome is **indeterminate** from the producer's view: the broker may have committed it even though the confirm never arrived. Resending can produce duplicate messages, requiring a stable `eventId` and safe duplicate handling.

### 8.1. Example registering callbacks to observe confirms and returns

You can add a diagnostic component for the template used in the example:

```java
import jakarta.annotation.PostConstruct;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class PublisherConfirmLogger {
    private final RabbitTemplate rabbitTemplate;

    public PublisherConfirmLogger(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @PostConstruct
    public void configureCallbacks() {
        rabbitTemplate.setConfirmCallback((data, ack, cause) -> {
            String id = data == null ? "unknown" : data.getId();
            System.out.printf(
                    "Publish id=%s confirmed=%s cause=%s%n",
                    id, ack, cause
            );
        });

        rabbitTemplate.setReturnsCallback(returned -> {
            System.err.printf(
                    "Unroutable exchange=%s routingKey=%s reason=%s%n",
                    returned.getExchange(),
                    returned.getRoutingKey(),
                    returned.getReplyText()
            );
        });
    }
}
```

This snippet illustrates observability and must run alongside the confirms/returns/mandatory configuration in section 6.2. In real applications, maintain **a single callback owner per template** and handle correlation, timeouts, callback failures, and controlled retry policies. Do not simply log callbacks and assume durable publishing is solved.

### 8.2. Consumer ACK and duplicate processing

Suppose a consumer receives `event-1001`, writes an invoice to the database, and then loses connection **before the broker receives the ACK**. RabbitMQ can redeliver the message. If the handler blindly issues a new invoice on every invocation, duplicate invoices will be created.

The solution pattern is **idempotency**: assign a unique `eventId` to each event, record a processed marker in the same database transaction as the business change when possible, and enforce uniqueness with a constraint to prevent duplicate application.

A conceptual example:

```text
transaction:
    insert processed_event(event_id = "event-1001")
       if event_id already exists → treat as already processed
    insert invoice(payment_id = ...)
commit
ACK after the transaction succeeds
```

With multiple consumer instances and race conditions, checking "does it exist yet" before inserting is insufficient. **A database unique constraint** and proper transaction boundaries protect the atomicity of the processed marker.

## 9. Retry, poison messages, and dead-lettering

Quorum queues are often chosen for critical events, so a failing message cannot be allowed to loop endlessly and consume resources.

- **Transient errors:** can be retried with bounded attempts and backoff.
- **Data/schema errors:** should not be retried forever; route to investigation or dead-lettering.
- **Redelivery due to failover/lost ACK:** does not mean the message is malformed; handlers must still be idempotent.
- **Poison message:** a message that repeatedly causes consumers to fail; quorum queues include mechanisms to track redelivery counts/delivery limits depending on broker version and policy.

In newer RabbitMQ versions, quorum queues can apply a default **delivery limit** and/or a `delivery-limit` policy; exact limits and behavior depend on the broker release. Once exceeded, if a DLX/DLQ is not appropriately configured, the message may be dropped. Always check your actual configuration rather than assuming "RabbitMQ will keep failing messages forever."

### 9.1. Dead-lettering for quorum queues

An example topology:

```mermaid
flowchart LR
    X["payments.events"] -->|"payment.completed"| Q[("payments.completed.q<br/>quorum")]
    Q -->|"reject / exceeded delivery limit<br/>per configuration"| D{"payments.dlx"}
    D -->|"payment.completed.dead"| L[("payments.completed.dlq")]
    L --> O["Investigation / replay"]
```

You must configure the DLX, dead-letter routing key, DLQ, and corresponding binding. Dead-lettering in RabbitMQ offers different strategies and delivery guarantees, where **at-most-once** and **at-least-once** dead-lettering (when supported by the release and configuration) are not equivalent. If events represent critical data, verify DLX behavior when the destination is temporarily unavailable and monitor dead-letter transfers.

When configuring listener error handling, avoid tight `NACK(requeue=true)` loops. Bound retries, apply backoff, set alerting thresholds, and establish a replay procedure after fixing the root cause.

## 10. Transactions and outbox: what quorum queues do not solve automatically

Quorum queues improve safety once a message **has entered the broker under its guarantees**, but they do not turn a business database write and a RabbitMQ publish into an automatic distributed transaction.

For example:

1. `Payment Service` commits a payment status in PostgreSQL.
2. The application attempts to publish `payment.completed` to RabbitMQ.
3. The connection drops before the broker confirms.

The payment is in the database, yet the producer does not know whether the event was written to the queue. Conversely, reversing the order risks delivering a message to a consumer even though the database ultimately rolls back.

The **Transactional Outbox** reduces this gap:

```mermaid
flowchart LR
    A["Payment Service"] --> B[("Database transaction:<br/>payment + outbox_event")]
    B --> C["Outbox publisher"]
    C --> D["RabbitTemplate<br/>publish + confirm"]
    D --> Q[("Quorum queue")]
    Q --> E["Idempotent invoice consumer"]
```

Within the same database transaction, the application writes the payment and an outbox record. A separate publisher process reads the outbox, publishes while tracking confirms, and marks the send status. If that process fails mid-step, the event may be republished, so consumers still need idempotency. This provides **at-least-once delivery with deduplication**, and should not be described as end-to-end exactly-once without corresponding business safeguards.

RabbitMQ channel transactions and database transactions belong to two independent domains; quorum replication does not commit them atomically together.

## 11. Observing quorum queues in operations

When assessing a quorum queue, do not just ask "how many nodes are running?" Observe **queue membership, the leader, and the specific queue's ability to reach a majority**.

| Check group | Data to observe | Questions |
|---|---|---|
| Membership | Member list, online members, group size | Does the queue actually have 1, 3, or 5 replicas? |
| Leader | Leader node, leader election status | Is there a healthy leader, or is leadership flapping? |
| Consensus | Quorum availability, replication/member lag per broker tools | Is a majority present to commit? |
| Producer | Publish rate, confirm rate/latency, returns, timeouts | Are messages confirmed or stuck in an uncertain state? |
| Consumer | Consumer count, deliver/ACK rate, unacknowledged | Where is processing at, and are messages held too long? |
| Backlog | Messages ready, message age, queue depth | Are consumers keeping up with producers? |
| Errors | Redelivery, retry, poison messages, DLQ depth | Are messages failing repeatedly or being dropped? |
| Resources | Disk, memory, network, I/O, node health | Is replication hitting a resource bottleneck? |

The RabbitMQ Management UI and RabbitMQ CLI/metrics tools expose per-queue observability depending on version. Spring Boot Actuator, Micrometer, tracing, and logs carrying `eventId` provide visibility from the application side.

### 11.1. Metrics for alerting

Set up alerts when:

- Online member count drops close to or below quorum.
- The leader changes frequently or a node fails repeatedly.
- Publisher confirm latency/timeouts spike abnormally.
- Queue backlog or message age exceeds business SLA thresholds.
- Redeliveries, listener errors, or DLQ depth rise continuously.
- Disk or inter-node networking becomes a bottleneck slowing replication.

A queue that still has quorum at the exact majority threshold (e.g., **2/3**) is in a **degraded redundancy** state: losing one more member loses quorum. That is why failed members should be restored promptly, even while the application keeps running.

### 11.2. Cost of replica count

Every replica consumes disk, network, CPU, and consensus overhead. Therefore:

- Do not default to five or seven replicas for every queue.
- Place members so a single infrastructure failure does not take out multiple replicas.
- Measure publish/consume rates, confirm latency, and backlog before and after changing membership.
- Consider partitioning load across multiple queues; adding replicas to **a single queue** does not directly increase that queue's consumption capacity.
- Test maintenance, leader loss, reconnect, and recovery scenarios before relying on an SLA.

## 12. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "The cluster has three nodes, so every quorum queue has three replicas." | Membership is configured and verified **per queue**. |
| "A new consumer is a replica of the queue." | Consumers process deliveries; replicas are Raft members on broker nodes. |
| "Two replicas can tolerate losing one node." | A group of two needs **2/2** for a majority; losing one loses quorum. |
| "As long as a leader is running, the queue always accepts writes." | The leader requires a quorum to make consensus decisions. |
| "Losing the leader definitely loses confirmed messages." | Under quorum queue guarantees while quorum holds, committed logs are preserved by Raft. |
| "Adding replicas makes consumers process each message twice as fast." | Replicas provide replication/fault tolerance; throughput depends on many other factors. |
| "A durable queue means data is replicated." | Durability and replication are two separate properties. |
| "Publisher confirm means the handler finished." | Confirm covers the broker stage; consumer ACK covers processing. |
| "Quorum queues guarantee system-wide exactly-once." | Producers can send duplicates when confirms are lost; consumers can redeliver when ACKs are lost. |
| "Convert a classic queue to quorum by editing x-queue-type." | Existing queues cannot generally be converted in place; a migration procedure is required. |
| "Having a DLQ guarantees poison messages are never lost." | Dead-lettering must be configured and target strategy/guarantees verified. |

## 13. Hands-on exercises

### Exercise 1 — Calculate quorum and fault tolerance

For group sizes `N = 1, 2, 3, 4, 5, 7`, compute `floor(N/2)+1` and the maximum number of members that can be lost while preserving quorum. Explain why odd sizes are usually more advantageous than the immediately preceding even size.

### Exercise 2 — Network partition scenario

A quorum queue has members A, B, and C. A is the leader, then gets partitioned from B+C. What can B+C do? Can A continue confirming publishes? After the network heals, how does Raft conceptually prevent two conflicting logs?

### Exercise 3 — One member vs. three members

Run the Spring Boot code from section 6 on a single-node Docker broker and inspect the queue type/membership in the Management UI. Then run the same code on a preconfigured three-node cluster. Explain why the exact same `Queue` bean works in both labs yet delivers different actual fault tolerance.

### Exercise 4 — Distinguish three confirmation milestones

Call `convertAndSend` with `CorrelationData` and observe the publisher confirm. Make the listener intentionally throw an exception. Identify when the broker confirms the publish, when the listener ACKs, and when the message can be redelivered. Describe how to detect unroutable messages if the binding key is wrong.

### Exercise 5 — Recovering from leader failure

In a three-member staging environment, stop the leader node. Track leader election time, publisher confirm latency, and unacknowledged deliveries. Propose Spring AMQP reconnect/retry settings and a database mechanism to detect duplicate events.

### Exercise 6 — Transactional design

Payment Service commits a payment and then publishes an event to a quorum queue. If it does not receive a confirm due to a network error, what should the system do? Design an outbox with a stable event ID and explain how the consumer prevents issuing two invoices for the same payment.

### Exercise 7 — Operational planning

A system has five broker nodes, yet a quorum queue only has three members. Two members of that queue fail simultaneously. Can the queue rely on the two remaining broker nodes outside its membership to immediately resume accepting writes? Specify which membership details you need and what recovery steps must follow broker procedures.

## 14. Summary of core knowledge

A RabbitMQ quorum queue replicates data across members and uses Raft to maintain **a single consistent commit history**. The minimum member count for a quorum is **`floor(N/2) + 1`**: three requires two, five requires three. If the leader is lost while a majority survives, the queue can elect a new leader; when majority is lost, normal consensus operations cannot proceed.

In Spring AMQP, declare the queue with `QueueBuilder.durable(...).withArgument("x-queue-type", "quorum")`; `RabbitTemplate` still publishes through exchanges/bindings and `@RabbitListener` still processes deliveries. **Quorum queues strengthen guarantees at the broker layer**, while a reliable asynchronous system also requires publisher confirms/returns, consumer ACKs, bounded retries, dead-lettering, idempotency, an outbox, and per-queue quorum observability.
