# Evaluating Shovel and Federation as Broker Mechanisms Beyond RabbitTemplate

> **Chapter:** Multiple Brokers and Clients  
> **Technology:** Spring AMQP, RabbitMQ  
> **Focus:** When you need **Shovel** or **Federation** to link RabbitMQ brokers/clusters, how these two mechanisms differ from an application publishing via `RabbitTemplate`, and which delivery guarantees remain the application's responsibility.

## 1. The Problem: Two RabbitMQ Clusters, One Event Stream

Suppose the order service runs in region **A**, while the analytics service runs in region **B**. Each region has its own RabbitMQ instance, and you do not want to merge them into one cluster due to network latency, operational boundaries, and fault isolation. `OrderService` uses `RabbitTemplate` to publish `order.paid` events to an exchange on A; region B needs those events to update reports.

There are at least three approaches:

1. **Application publishes to B itself**: configure an additional `ConnectionFactory`/`RabbitTemplate` pointing to broker B, and let the application manage publishing, retries, and reconciliation per publish.
2. **RabbitMQ Shovel**: a broker-level plugin process that **consumes from a source and republishes to a target**, without changing producer code each time a new transfer link is added.
3. **RabbitMQ Federation**: broker B defines an **upstream** pointing to A, using links and policies to receive exchange streams or share queue messages on demand.

The latter two plugins are **not Spring AMQP APIs**. `RabbitTemplate` neither enables Shovel/Federation nor invokes them via `convertAndSend()`. Conversely, once an administrator configures those plugins, application code typically continues publishing/consuming with `RabbitTemplate` and `@RabbitListener` as usual, connecting solely to its local region's broker.

**Key decision question:** Do you want the application to **actively publish to multiple brokers**, do you want a **deterministic message pipe from a source queue to a target**, or do you want to **federate exchange/queue streams across independent brokers**?

### Learning Objectives

After this lesson, you will be able to distinguish the roles of `RabbitTemplate`, Shovel, Exchange Federation, and Queue Federation; design topologies with exchanges, queues, and bindings; write illustrative Shovel/Federation configurations in RabbitMQ; understand ACKs/confirms and conditions that cause duplicate or lost messages; and build testing, security, and observability checklists for cross-broker flows.

## 2. Boundary: What Does Spring AMQP Do vs. Broker Plugins?

```mermaid
flowchart LR
    S["OrderService Region A"] -->|"RabbitTemplate"| XA["Exchange A"]
    XA --> QA[("Business queue A")]
    XA --> QF[("Forward queue A")]
    QF -->|"Shovel: consume + republish"| XB["Exchange B"]
    XB --> QB[("Consumer queue B")]
    QB -->|"@RabbitListener"| C["AnalyticsService Region B"]
```

In this diagram, `RabbitTemplate` only publishes to **Exchange A**. It has no idea whether `Forward queue A`, Shovel, or broker B is running. A RabbitMQ plugin operates the **cross-broker bridge** on the system's behalf. Region B consumes from queue B using a normal listener.

| Layer | Component | Core responsibility | What NOT to expect |
| --- | --- | --- | --- |
| Publishing app | `RabbitTemplate`, `ConnectionFactory` | Serialize, publish to chosen exchange/routing key; handle confirms/returns, business logic, and idempotency. | Auto-discovering/federating all brokers from an ordinary publish. |
| Broker A | Exchange, queue, binding | Route/store messages per topology; deliver to consumers or Shovel. | Automatically forwarding messages to RabbitMQ B without a configured cross-broker mechanism. |
| Shovel | RabbitMQ Shovel plugin | Consume from source, publish to destination, manage connections/ACKs across both ends. | Executing DB transactions or guaranteeing exactly-once business effects. |
| Federation | RabbitMQ Federation plugin | Connect upstream/downstream, transfer messages via federated exchanges/queues by policy. | Syncing every queue, replaying full historical messages, or merging two clusters into one unified cluster. |
| Consuming app | `@RabbitListener` | Deserialize, write to database, ACK/retry/DLQ per business rules. | Broker protecting side effects from duplicate execution without idempotency. |

If both brokers belong to **the same RabbitMQ cluster**, clients can configure multiple node addresses for connection failover. That is a **node connectivity/failover** concern for *one cluster* and **differs** from bridging *two independent clusters*. Shovel/Federation solves message flow across brokers/clusters or virtual hosts; it does not replace quorum-queue replication within a cluster.

## 3. Shovel: A Message Pump from Source to Destination

**Shovel** is a RabbitMQ plugin that acts like a combined consumer and publisher: it connects to a source broker, fetches messages, republishes them to a target broker, and decides when to acknowledge the source message. A Shovel can link brokers across regions, two vhosts, or supported AMQP endpoints depending on version/config.

```text
Broker A                           Shovel                           Broker B

exchange A --> forward.queue --> consume --> publish/confirm --> exchange B
                                      |                              |
                                      +-- ACK source per ack-mode    +--> queue B
```

### 3.1. Shovel Consumes from a Queue—It Does Not Mirror the Queue

If you point Shovel directly at the business queue `orders.work` where `@RabbitListener` is already listening, Shovel and the listener become **competing consumers**. A message could be stolen by Shovel instead of processed by Service A. This is a very common topology mistake.

When you want **both local processing at A and a copy sent to B**, create a **dedicated forwarding queue** and bind it to the same exchange:

```text
                             +--> orders.local.queue   --> @RabbitListener at A
RabbitTemplate --> orders.events
                             +--> orders.bridge.queue  --> Shovel --> orders.events at B
```

Both queues are routed **independently** by the exchange according to bindings. Shovel drains `orders.bridge.queue` without stealing messages from local consumers. Conversely, if the goal is **migrating** backlog from queue A to B with no processing on A, Shovel can consume the designated source queue directly without an extra forwarding queue.

### 3.2. Three Important ACK Modes

| Shovel `ack-mode` | When does source ACK happen? | Trade-off |
| --- | --- | --- |
| `on-confirm` | **After the destination broker confirms the publish**. | Best for flows needing stronger data safety; can produce **duplicates** if destination received it yet source ACK was lost. |
| `on-publish` | After publishing to destination **without waiting for confirm**. | Risk of message loss if destination fails to receive/persist, since source already ACKed. |
| `no-ack` | Shovel consumer uses automatic acknowledgment on the source. | Fast, but can lose messages if Shovel crashes before sending to destination. |

`on-confirm` is the default option described in RabbitMQ's Shovel documentation. It provides **at-least-once transfer under proper operating conditions**, not exactly-once delivery. For example, Broker B confirms, then the Shovel → A link drops before the source ACK: A redelivers, Shovel publishes again, and B receives a copy. Publisher confirms also do not replace verifying **routing at B**: declare the right exchange and destination binding/queue, and monitor unroutable messages.

### 3.3. Dynamic Shovel vs. Static Shovel

- **Dynamic Shovel:** defined via runtime parameters or Management API/UI; can be created, updated, or deleted while the broker runs; suited for centralized operations, dynamic route changes, and definitions-based deployments.
- **Static Shovel:** declared in broker configuration files; fits file-managed environments, though changes tie into config/deployment lifecycles.

This lesson favors **dynamic Shovel** for operational examples. **Never put real connection secrets in Git or docs**: URIs with passwords can surface in runtime parameters, logs, management APIs, or backup tools. Use dedicated accounts, secret management, and infrastructure-provided TLS.

## 4. Example A: Spring AMQP Publishing Messages for Shovel to Forward to Region B

Assume two independent RabbitMQ brokers:

- **A (source):** `rabbit-a.internal:5672`.
- **B (destination):** `rabbit-b.internal:5672`.

Each broker has pre-configured virtual hosts and permissions. Hostnames are illustrative, not live running brokers.

### 4.1. Spring Boot Producer at A: Creating Two Independent Queues

Required dependency: `spring-boot-starter-amqp`. Spring Boot uses `spring.rabbitmq.*` to connect to Broker A.

```yaml
spring:
  rabbitmq:
    host: rabbit-a.internal
    port: 5672
    virtual-host: /
    # Fetch username/password from a secret manager or environment variables.
```

Topology at A:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RegionATopology {
    public static final String EXCHANGE = "orders.events";
    public static final String LOCAL_QUEUE = "orders.region-a.work";
    public static final String BRIDGE_QUEUE = "orders.bridge.to-region-b";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    Queue regionALocalQueue() {
        return QueueBuilder.durable(LOCAL_QUEUE).build();
    }

    @Bean
    Queue regionABridgeQueue() {
        return QueueBuilder.durable(BRIDGE_QUEUE).build();
    }

    @Bean
    Binding localBinding() {
        return BindingBuilder.bind(regionALocalQueue())
                .to(ordersExchange()).with("order.paid");
    }

    @Bean
    Binding bridgeBinding() {
        return BindingBuilder.bind(regionABridgeQueue())
                .to(ordersExchange()).with("order.paid");
    }
}
```

When `RabbitTemplate` publishes an `order.paid` message, Exchange A routes it to **both queues**. Shovel consumes only `orders.bridge.to-region-b`; local listeners at A use their own queue. Use durable queues and persistent messages matching data requirements, and evaluate queue types (such as quorum queues when replication is needed) per each cluster's SLA.

### 4.2. The Publisher Remains a Plain `RabbitTemplate`

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishPaid(String operationId, long orderId) {
        rabbitTemplate.convertAndSend(
                RegionATopology.EXCHANGE,
                "order.paid",
                operationId + "|" + orderId,
                message -> {
                    message.getMessageProperties().setMessageId(operationId);
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return message;
                });
    }
}
```

This example passes a minimal payload; in production, use JSON/Avro/Protobuf with proper schemas/versions. `operationId` stays stable across retries rather than minting a new UUID each time the same business intent is resent. This code **never calls Broker B** and imports zero `Shovel` classes.

### 4.3. Consumer at B: Destination Queue with B's Own Binding

For Shovel to republish into `orders.events` on B, **the exchange must exist on B** and queue B must be bound before messages arrive. The consuming app can declare its topology using standard Spring AMQP:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RegionBTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.region-b.analytics";

    @Bean
    DirectExchange regionBOrdersExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    Queue regionBAnalyticsQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding regionBAnalyticsBinding() {
        return BindingBuilder.bind(regionBAnalyticsQueue())
                .to(regionBOrdersExchange()).with("order.paid");
    }
}
```

On the instance running in B, `spring.rabbitmq.host` points to RabbitMQ B. Example consumer:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RegionBAnalyticsListener {
    @RabbitListener(queues = RegionBTopology.QUEUE)
    public void onPaid(String payload) {
        // Production: parse event, transaction + inbox/idempotency,
        // and return only after data updates commit.
        System.out.println("Analytics received: " + payload);
    }
}
```

`@RabbitListener` does not care whether messages reached queue B from a local app, Shovel, or Federation. However, **it still must be idempotent** if writing analytics has critical side effects, because source publishing, link forwarding, and broker delivery can all produce duplicates.

### 4.4. Declaring Shovel on the Broker Managing the Link

Example **Bash** commands for a test environment, using the RabbitMQ CLI on the broker running the Shovel plugin. **Never execute these in production without administrative authorization**:

```bash
# Enable plugins on the broker hosting Shovel (per cluster ops procedure).
rabbitmq-plugins enable rabbitmq_shovel rabbitmq_shovel_management

# Dynamic Shovel: consume from queue A, republish to exchange B.
rabbitmqctl set_parameter shovel orders-to-region-b '{
  "src-protocol": "amqp091",
  "src-uri": "amqp://rabbit-a.internal:5672/%2f",
  "src-queue": "orders.bridge.to-region-b",
  "dest-protocol": "amqp091",
  "dest-uri": "amqp://rabbit-b.internal:5672/%2f",
  "dest-exchange": "orders.events",
  "dest-exchange-key": "order.paid",
  "ack-mode": "on-confirm",
  "reconnect-delay": 5,
  "src-prefetch-count": 100
}'
```

This is an **illustrative AMQP 0-9-1 configuration**. URIs without credentials fall back to the RabbitMQ client's default login behavior; the `guest` account is usually blocked from remote access. In real deployments, provision dedicated accounts at both ends, secure secrets, and configure `amqps://`/CAs properly. On PowerShell/Windows, JSON quoting syntax differs from Bash; consult the corresponding RabbitMQ documentation.

Meaning of properties:

| Property | Meaning |
| --- | --- |
| `src-uri`, `dest-uri` | Two RabbitMQ endpoints; can be across two clusters, two vhosts, or two networks. |
| `src-queue` | Queue on A that Shovel **consumes**. Must pre-exist or be properly declared by topology. |
| `dest-exchange`, `dest-exchange-key` | Exchange and routing key used to **republish** on B. Target exchange must exist with valid bindings. |
| `ack-mode: on-confirm` | Waits for destination publish confirm before ACKing the source message. |
| `src-prefetch-count` | Caps unacked deliveries held by Shovel; impacts throughput and memory. |
| `reconnect-delay` | Wait interval between reconnect attempts when the link fails. |

A Shovel specifying `src-queue` **does not create another copy of the source queue**. While running, it drains message counts in `orders.bridge.to-region-b` via consume/ACK. If B goes down, backlog accumulates in the forwarding queue on A up to A's durability and capacity limits. Under disk/memory pressure or queue-length limits, publishing can still be blocked, dropped, or dead-lettered per policy.

## 5. Federation: Policy-Driven Upstream and Downstream Links

**Federation** also runs at the RabbitMQ broker layer, yet has different semantics from Shovel. A **downstream** broker/cluster declares one or more **upstream** endpoints and applies policies to the exchanges/queues it wants to link. Federation manages connections and message transfer **without forcing Spring producers to open multiple connections**.

```text
  Cluster A (upstream)                           Cluster B (downstream)

  producer -- RabbitTemplate --> orders.events  --federation link--> orders.events
                                                                  |
                                                         orders.region-b.analytics
                                                                  |
                                                             @RabbitListener
```

**Commonly confused direction:** Federation policies are configured on **downstream B**, yet messages usually flow **from upstream A to B**. "Upstream" names the source that B's link connects to—it does not mean B is the sender.

### 5.1. Exchange Federation: Selective Stream Replication

When B federates exchange `orders.events` with the same-named exchange on A:

- Bindings on B determine which message types B's apps care about. Federation **propagates binding info back up to A** and forwards matching messages asynchronously.
- Federation may use internal queues on A to buffer link messages; this is a **plugin-managed mechanism**, not an app-created forwarding queue like the Shovel example.
- Matching messages arrive at the federated exchange on B and route to B's queues per B's bindings. Independent queues on A still receive messages normally: this **copies the exchange stream**, unlike Shovel competing on a business queue.
- When B lacks a matching binding or before links/bindings converge, **do not assume historical events will replay**. Binding propagation is asynchronous with convergence delay.

Exchange Federation fits architectures where **region A emits events and multiple regions B/C consume subsets of those events**. However, it does not replicate the entire RabbitMQ topology, does not give A's publisher a multi-cluster transaction, and cannot federate the default exchange (`""`).

### 5.2. Queue Federation: Pulling Messages Where Consumers Need Them

Queue Federation differs from Exchange Federation:

- A downstream queue can pull messages from a **logically equivalent upstream queue** when **downstream has run out of local messages, has consumers waiting for work, and the upstream queue has excess messages**.
- This model **distributes consumption capacity of one logical queue** across brokers rather than broadcasting every event to every region.
- Messages can **move** across queues; never assume every federated queue holds an identical copy of messages. Ordering may shift as messages traverse different paths.
- Queue Federation is neither quorum-queue replication nor a complete backup. Mixing multiple queue federation links with exchange federation can yield unpredictable duplicates/routing; design and test specifically.

If the goal is **both A and B independently processing every event**, consider **Exchange Federation** or Shovel from a dedicated forwarding queue. If the goal is **workers in B helping drain A's backlog** when A lacks enough consumers, Queue Federation is a better fit.

## 6. Example B: Configuring Exchange Federation A → B

In this example, producer A continues using `RegionATopology.EXCHANGE` and `OrderEventPublisher` from Section 4. Broker B also has an `orders.events` exchange of the same type and queue `orders.region-b.analytics` bound with `order.paid`. **Queue `orders.bridge.to-region-b` is unnecessary when using Federation instead of Shovel**; remove the forwarding queue once committing to Federation to avoid duplicate transfers.

For readability, assume an administrator runs these commands on **Cluster B (downstream)** in a Bash-style shell:

```bash
# Run on B; enable plugins on appropriate nodes.
rabbitmq-plugins enable rabbitmq_federation rabbitmq_federation_management

# Declare upstream A. Upstream exchange defaults to the same name as on B.
rabbitmqctl set_parameter federation-upstream region-a '{
  "uri": "amqp://rabbit-a.internal:5672/%2f",
  "ack-mode": "on-confirm",
  "reconnect-delay": 5
}'

# Federate only the exchange named orders.events on B.
rabbitmqctl set_policy orders-from-region-a '^orders\.events$' \
  '{"federation-upstream":"region-a"}' --apply-to exchanges
```

**Note:** CLI snippets are configuration guides, not commands executed by the lesson itself. `--apply-to exchanges` is critical: pick the exact resource type; if a policy does not match an exchange, no link is created. For multiple upstreams, RabbitMQ supports upstream sets and other options; avoid combining multiple upstreams/routes needlessly, as duplicates can reach downstream along multiple paths.

Flow in this experiment:

1. B creates federated exchange `orders.events` and the `order.paid` queue/binding.
2. The Federation plugin on B connects to upstream A and establishes the link/bindings.
3. A uses `RabbitTemplate` to publish `order.paid` as before.
4. The consumer on B uses `@RabbitListener(queues = "orders.region-b.analytics")` as before.
5. If connectivity between A and B breaks, observe federation links, buffers, and recovery time; never assume B received every message simply because A's producer got confirms.

**Core difference from Shovel:** Exchange Federation has no app-managed `src-queue`; the plugin creates and manages link mechanics matching downstream bindings. With Shovel, operators choose **a specific source queue** and **a specific republish target**, making fixed transfer pipes easy to control.

## 7. Comparison Matrix: `RabbitTemplate`, Shovel, or Federation?

| Criterion | Multiple `RabbitTemplate` in app | Shovel | Exchange Federation | Queue Federation |
| --- | --- | --- | --- | --- |
| Execution layer | Java/Spring application. | RabbitMQ plugin. | RabbitMQ plugin. | RabbitMQ plugin. |
| Input source | App decides per publish. | Messages from a queue (or exchange via temp queue per Shovel config). | Upstream exchange stream matching downstream bindings. | Messages from upstream queue when downstream needs work. |
| Primary direction | Chosen by app code. | Explicit source → destination. | Upstream exchange → downstream exchange. | Upstream queue → downstream queue on consumer demand. |
| Copy or load-share? | Decided by app logic. | **Moves** consumed messages; use a dedicated source queue to copy. | **Copies exchange stream** to interested downstreams. | Shares backlog/consumer capacity; does not broadcast. |
| Topology management | App code/deployment. | Shovel parameters/config; target exchange/queue must still match. | Upstream parameter + policy on downstream. | Upstream parameter + policy on downstream. |
| Decouples app from cross-broker links | No; app knows multiple brokers. | Yes; app writes to local broker. | Yes; producer needs no downstream awareness. | Yes; consumer uses local queue. |
| Payload transformation control | Easy to add domain logic in app. | Only plugin-supported metadata/config; not a domain processor. | Preserves routing semantics; not a business transform pipeline. | Not for business transformations. |
| Duplicate risk | Retries across endpoints/timeouts. | Duplicates possible if target confirms before source ACK. | Duplicates possible via paths, retries/link topology. | Duplicates or reordering possible in cross-region setups. |
| Best fit | Conditional business-driven publishing, APIs/transforms. | Migrations, backlog draining, intentional queue relays, vhost/cluster bridges. | Distributing one exchange stream to independent regions. | Cross-region workers sharing backlog on demand. |

**Pragmatic rule:** choose **one primary mechanism per message route**. If an app dual-publishes directly to B while Shovel and Exchange Federation also forward the same event A → B, B can legitimately receive multiple copies **per topology**. Idempotency on B protects business side effects, yet cannot eliminate the cost and operational complexity of duplicate pipelines.

## 8. End-to-End Reliability: Cross-Broker Links Are Not Exactly-Once

For Shovel `on-confirm`, consider this scenario:

```mermaid
sequenceDiagram
    participant A as Broker A: forward queue
    participant S as Shovel
    participant B as Broker B
    participant C as Consumer B

    A->>S: Deliver event E
    S->>B: Republish E
    B-->>S: Publisher confirm ACK
    Note over S,A: Connection lost before source ACK is recorded
    A->>S: Redeliver E after recovery
    S->>B: Republish E again
    B->>C: Deliver E, possibly multiple times
    C->>C: Dedupe by operationId and commit business work once
```

**Waiting for confirms** reduces event loss when the destination fails, while introducing a window where **source ACK status is uncertain**. Reliable designs favor at-least-once transfer plus **idempotent consumers** over skipping ACKs to avoid duplicates.

Similarly, Federation links brokers over asynchronous networks, so test upstream/downstream partitions, leader changes, and connection timeouts. Exchange federation also has binding-sync latency; never claim it captures events published **before** the link and bindings existed. With Queue Federation, moving messages between queues can alter ordering as well as TTL/policy behavior; review retention and latency SLAs.

### 8.1. Boundaries to Verify Separately

| Boundary | Useful evidence | Does NOT prove |
| --- | --- | --- |
| Producer → A | Publisher confirms and mandatory returns on A. | B received it or processed business logic. |
| A queue → Shovel → B | Shovel status, `ack-mode`, unacked/backlog, destination confirms. | Consumer B committed its database. |
| A exchange → Federation → B | Federation links, bindings, queue depth on B, and test messages. | Every historical event will be replayed. |
| B queue → consumer | `@RabbitListener`, acknowledgments, retry/DLQ, database transactions. | Zero duplicate side effects without idempotency. |

If source data committed in Database A yet the publisher crashed before `RabbitTemplate.convertAndSend()`, Shovel/Federation **cannot forward an event that never entered RabbitMQ**. You need a transactional outbox in App A or an equivalent durable publishing mechanism.

### 8.2. Deduplication at B Remains Mandatory for Critical Business Logic

A clean design keeps `operationId` in payload/headers across A → B. Consumer B processes inside one DB transaction:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    operation_id VARCHAR(100) NOT NULL,
    PRIMARY KEY (consumer_name, operation_id)
);
```

```text
BEGIN DB TRANSACTION
  INSERT processed_events(consumer_name, operation_id)
    -- unique constraint: if already present, skip side effects
  UPDATE business_projection ...
COMMIT
-- Return normally only after the service method commits so the container ACKs.
```

Place the deduplication marker and business update inside **the same transaction**; avoid separate `SELECT exists` checks followed by inserts, which race when multiple consumers receive the same event. When calling external APIs outside a DB transaction, use downstream idempotency keys or reconciliation because a local DB transaction cannot roll back an already-sent email or payment.

## 9. Topology, Ordering, and Loop Risks

### 9.1. Loops Across Multiple Bridge Paths

A misconfiguration can create a loop:

```text
 A.orders.events -- Shovel A->B --> B.orders.events
        ^                                |
        +------- Shovel B->A ------------+
```

If both sides bind forwarding queues with the same routing key, messages bounce back and forth indefinitely, ballooning queue depths and duplicates. With Exchange Federation, the plugin limits loops via metadata/`max-hops`, yet **does not make multi-path topologies duplicate-free**; two different routes can still deliver the same event to B.

**Prevention:** document unidirectional flows clearly, separate target exchanges/routing keys/queues, control `max-hops` in Federation, avoid binding back into bridging queues, and test with an easily traceable event ID. In Shovel, you can enable version-appropriate forwarding metadata to trace hops; never replace business `operationId` with that header.

### 9.2. Do Not Promise Perfect Ordering Across Two Brokers

Even when Producer A publishes A1 then A2, business-effect ordering on B can shift due to multiple Shovel links, multiple consumers, prefetch, retries, redeliveries, routing, multi-path federation, or TTLs. When strict ordering per `orderId` is required, include a version/sequence number in the event and enforce ordering by **business key** in the consumer, or shard processing appropriately.

Regional queue policy differences also matter: A's queue type, TTL, max length, DLX, and replication are not automatically "inherited" intact across Shovel/Federation. With Queue Federation, TTL timers may reset when a message hops to another queue; review retention and event-latency SLAs.

## 10. Security, Access Control, and Operational Separation

Cross-broker links are **real network connections** authorized to read source queues and publish to targets. Treat them like privileged application service accounts, not implicitly trusted internal channels.

- **TLS:** use `amqps://` with certificate/hostname verification; never disable peer verification just to bypass connection errors.
- **Least privilege:** create dedicated accounts for Shovel/Federation with read/consume on source queues, write/publish on target exchanges, and configure permissions only if the plugin must declare resources.
- **Secrets:** avoid storing URIs with passwords in source code, training docs, logs, or tickets. Runtime parameters/definitions can expose sensitive info; restrict read access and rotate credentials.
- **Vhost isolation:** policies, parameters, queues, and exchanges are typically vhost-scoped. Specify exact vhost URIs and audit permission differences between A and B.
- **Operational ownership:** define who manages plugins, topology, restarts, alerts, disaster recovery, and route changes. `RabbitTemplate` code is not where Federation policies belong.
- **Cross-region data:** evaluate data/PII regulations and network latency; do not bridge entire exchanges if only a subset of events is needed.

In multi-node deployments, configure plugins consistently across appropriate nodes per RabbitMQ guidelines; verify how Shovel/Federation links are scheduled and fail over when a node stops. You can list multiple URIs for endpoints of the same cluster to improve reconnect resilience, yet **never treat independent clusters as one cluster by tossing arbitrary URIs into a single upstream**.

## 11. Observability: Seeing the A → B Pipeline, Not Just the Local Broker

| Symptom | What to diagnose | Next steps |
| --- | --- | --- |
| A's forwarding queue grows continuously; B sees no events | Shovel link stopped, credentials, firewall, missing target exchange, policy/resource limits on B. | Check Shovel status, reconnect logs, queue depth, verify B's topology. |
| A producer gets confirms, yet B has no messages | Missing binding on B, unmatched Federation policy, link not converged, wrong vhost/routing key. | Inspect exchanges/queues/bindings on B and Federation links; publish a test event after link is running. |
| A's business queue loses messages after enabling Shovel | Shovel consumes **the same queue** as Consumer A. | Create a dedicated forwarding queue bound to Exchange A. |
| B receives multiple copies of one `operationId` | At-least-once redelivery, multiple bridges, dual-publishing, or loops. | Inspect topology and inbox dedupe; trace event ID across every hop. |
| Link is up, yet latency spikes | Link bottlenecked by bandwidth/prefetch, slow confirms at B, queue disk pressure. | Measure backlog age, publish/confirm/ack throughput, tune settings. |
| Gap of missing events after recovery | Federation binding inactive when event fired, source queue lost/full, publisher failed to retry, short retention. | Audit link/binding timestamps, outbox, message retention, and trigger replay. |
| B's DLQ grows | Consumer receives messages but hits schema/DB errors; not necessarily a bridge bug. | Diagnose Consumer B, retry policy, and DLQ. |

Do not monitor only `"running"` status. Useful metrics include **source backlog, oldest message age, link throughput, unacked counts, reconnect counts, destination routing/queue depth, consumer lag, duplicate ratio, DLQ counts, and end-to-end latency by event ID**. On a forwarding queue, high Shovel consume rate does not prove Consumer B committed its side effects.

### 11.1. Minimum Test Matrix

1. **Happy path:** Publish `order.paid` on A; verify both A's local queue and B's queue receive it as designed, with no duplicate bridge path.
2. **B disconnected:** Keep A's publisher running; observe Shovel's source backlog or Federation link loss/recovery. Verify capacity during prolonged downtime.
3. **Target confirms, Shovel fails before source ACK:** Inject a fault/restart in a test environment; expect possible duplicates on B and verify business deduplication.
4. **Wrong routing key or missing exchange:** Test with demo topology, checking errors/returns/status; never assume `ack-mode: on-confirm` guarantees Consumer B receives it.
5. **Unmatched Federation policy:** Verify no link appears automatically; fix the pattern and verify bindings once the link runs.
6. **Two active bridge paths:** Intentionally configure in an isolated environment to observe duplicate/loop risk; then remove the redundant path.
7. **Consumer B crashes after DB commit before ACK:** Verify redelivery causes no duplicate side effects thanks to idempotency.

Run fault injection **only on test brokers**—never alter policies or sever networks on production clusters. Tests must verify **final business data outcomes**, not merely whether a message appeared in logs.

## 12. Decision Checklist and Summary

Before choosing a technology, answer:

1. **Data path:** Do you need an intentional pipe from one queue, a copy of an exchange stream in another region, or remote workers pulling backlog on demand?
2. **Logic ownership:** Is multi-broker publishing a business decision (region routing, transforms, distinct APIs) or pure infrastructure plumbing?
3. **Durability:** Where is backlog held when one end disconnects? Do you have publisher confirms/returns, durable topology, queue capacity, and replay if the source failed to publish?
4. **Duplicates:** Who owns idempotency when source ACKs/confirms are lost or topologies have multiple paths?
5. **Operations:** Who manages plugins, upstream parameters, policies, TLS, credentials, monitoring, retries, and route changes?

**Conclusion:** `RabbitTemplate` is **the API for a Spring app to send messages to a selected broker**. **Shovel** is a RabbitMQ-operated **message pump** that typically consumes from a queue and republishes to another broker; it suits bridges, migrations, and forwarding along explicit routes. **Federation** is a policy-driven **upstream/downstream link** suited for distributing exchange streams across regions or sharing message supply across federated queues. Both offload forwarding from the application, yet **neither replaces** business transactions, publisher confirms/consumer acknowledgments, idempotency, retries, DLQs, and end-to-end observability.

### References

- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel): consume/republish model and connection recovery behavior.
- [RabbitMQ — Configuring Dynamic Shovels](https://www.rabbitmq.com/docs/shovel-dynamic): `src-queue`, `dest-exchange`, `ack-mode`, reconnect, and runtime parameters.
- [RabbitMQ — Federation Plugin](https://www.rabbitmq.com/docs/federation): upstream/downstream, policies, and cross-cluster links.
- [RabbitMQ — Federated Exchanges](https://www.rabbitmq.com/docs/federated-exchanges): binding propagation, exchange linking, and replay limits.
- [RabbitMQ — Federated Queues](https://www.rabbitmq.com/docs/federated-queues): consumer demand, cross-queue message movement, and ordering/TTL caveats.
- [RabbitMQ — Federation Reference](https://www.rabbitmq.com/docs/federation-reference): parameters/policies, `ack-mode`, `max-hops`, and upstream sets.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): application publishing, publish confirms, and send error handling.
