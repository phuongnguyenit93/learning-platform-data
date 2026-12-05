# Distinguishing a RabbitMQ Cluster from Multiple Independent Brokers

## 1. Both Have Multiple Servers, Yet the Two Models Are Very Different

In a **Spring AMQP** application, you may encounter two configurations that look quite similar at first glance:

- One `RabbitTemplate` connecting to the addresses `rabbit-1:5672`, `rabbit-2:5672`, and `rabbit-3:5672`.
- Two `RabbitTemplate` beans: one publishing to a RabbitMQ instance for orders, and one publishing to a RabbitMQ instance for audit.

The first case is usually **multiple nodes in a single RabbitMQ cluster**; the second case is usually **multiple independent brokers or clusters**. The difference lies not in the number of machines, but in **the scope of shared topology, message data, connections, and delivery acknowledgment responsibilities**.

A **RabbitMQ cluster** consists of multiple RabbitMQ nodes participating in **one logical broker system**. The nodes share definitions such as virtual hosts, exchanges, queues, bindings, users, and policies. An application can connect to different nodes to interact with the same cluster namespace, though whether message data is replicated depends on the **queue type** and configuration.

**Multiple independent brokers** are two or more RabbitMQ systems **that do not join the same cluster**. Each broker has its own topology, messages, users, connections, ACK/NACKs, DLQs, and operational state. Getting a message from broker A to broker B requires an **intentional forwarding/replication component**, such as Shovel, Federation, an application bridge, or an outbox relay.

This topic belongs to the **Multiple Brokers and Clients** chapter of the **SPRING_AMQP** module: using `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, publisher confirms, consumer acknowledgments, retries, dead-lettering, transactions, and observability to build reliable asynchronous processing.

### Learning Objectives

After this lesson, you will know how to:

1. Distinguish between a **cluster node**, an **independent broker**, and a **virtual host**.
2. Explain clearly what a cluster shares, and why not every queue has replicas on every node.
3. Use **a single `ConnectionFactory` with multiple endpoints** when connecting to a cluster.
4. Use **multiple `ConnectionFactory` beans, `RabbitTemplate` beans, and listener factories** when working with independent brokers.
5. Choose between a cluster, quorum queues, Shovel, Federation, or a bridge based on fault-tolerance scope and integration goals.
6. Handle publisher confirms, consumer ACKs, retries, DLQs, idempotency, and broker failover on error.

## 2. Model A: A Single RabbitMQ Cluster with Multiple Nodes

```mermaid
flowchart TD
    App["Spring Boot<br/>1 ConnectionFactory / RabbitTemplate"]
    LB["Node address list<br/>or TCP load balancer"]
    App --> LB
    subgraph Cluster["RabbitMQ cluster X (one logical broker)"]
        N1["Node rabbit-1"]
        N2["Node rabbit-2"]
        N3["Node rabbit-3"]
        Shared["Shared metadata:<br/>vhost, exchange, queue, binding, policy"]
        Q["Quorum queue orders.q<br/>leader + replica members"]
        N1 --- Shared
        N2 --- Shared
        N3 --- Shared
        N1 --- Q
        N2 --- Q
        N3 --- Q
    end
    LB --> N1
    LB --> N2
    LB --> N3
```

In a cluster, an exchange named `orders.exchange` inside virtual host `/orders` is **a single logical object**. Regardless of which node in the same cluster and vhost the app connects to, it interacts with the corresponding topology. When the queue leader resides on another node, RabbitMQ handles internal forwarding across the cluster.

A **specific AMQP TCP connection** connects to **only one node at a time**. Having three addresses in the client configuration does not mean one connection automatically broadcasts copies of a message to three nodes.

### 2.1. A Cluster Shares Metadata, but Stores Messages by Queue Type

| Component | Shared within the cluster? | Notes |
|---|---|---|
| Exchange, binding, queue definition | Yes, within the vhost namespace | Declared on one node, usable via another node |
| Virtual host, user, permission, policy | Yes, at the cluster level | Do not assume two independent clusters share permissions |
| Consumer connection and channel | No; connections are bound to the connected node | Losing a connection requires reconnect/recovery |
| Payload in a classic queue | **Not automatically replicated to every node** | Availability depends on the node hosting the queue |
| Payload in a quorum queue | Replicated across members via Raft | A majority of members must remain available per design |
| Publisher confirm and delivery tag | Scoped to each communication stream/channel | Not global state that can be carried over to another broker |

Avoid concluding that "a three-node cluster means every message has three copies." That is **false** for classic queues and also false when a quorum queue is not deployed with three members distributed across three nodes.

### 2.2. Classic Queues, Quorum Queues, and Streams

A **classic queue** on modern RabbitMQ is not replicated simply because a cluster exists. If the node storing that queue fails, the queue may become unavailable until the node or required data recovers. Legacy classic mirrored queues should not be treated as the default guarantee of modern RabbitMQ.

A **quorum queue** uses replication based on the Raft algorithm. A quorum queue with **3 members** typically needs at least **2 coordinating members** remaining to achieve a majority. If only one member remains, the queue no longer has the quorum required to continue serving under this model. Replicas should be spread across appropriate failure domains; three replicas on the same failure-prone infrastructure do not provide the intended fault tolerance.

**RabbitMQ Stream** has its own storage, retention, and replication mechanisms, serving log/event streams with different use cases from traditional queues. Do not apply classic/quorum queue semantics to infer all stream behaviors.

| Criterion | Classic queue | Quorum queue |
|---|---|---|
| Automatic message replication just from clustering | No | Yes, according to the quorum queue's member count and configuration |
| Failure point | Depends on the node holding the queue | Depends on quorum and member placement |
| Ordering and redelivery | Still affected by consumer, retry, and requeue | Still requires consumer, retry, and redelivery control |
| Overhead | Often lighter for certain workloads | Adds replica, I/O, and consensus overhead |
| Best suited for | Queue workloads not requiring quorum-style replication | Durable queues that must tolerate node loss within quorum limits |

**Cluster membership does not equal queue availability.** A node still listening on port 5672 does not prove a quorum queue has a leader, has a majority, is free of disk alarms, and can still publish/consume.

### 2.3. When a Node Fails

Suppose the app is connected to `rabbit-1` and this node stops:

1. The current TCP connection is lost; publishers and listener containers must recover their connections via an available endpoint.
2. Unacknowledged (unACKed) deliveries may be redelivered by the broker; consumers must process idempotently.
3. Publishes awaiting confirmation may be in an **unknown state as to whether the broker received them**; producer retries must tolerate duplicates.
4. A quorum queue can still operate if a majority remains and it can elect/maintain a leader; a classic queue residing solely on the dead node may become unavailable.
5. The app must verify processing capability for **the actual business queue**, rather than only checking which node responds to a ping.

Therefore, **node failover** within a cluster and **business recovery** are two distinct concerns.

## 3. Model B: Multiple Independent RabbitMQ Brokers

```mermaid
flowchart LR
    App["Spring Boot"]
    CF1["ordersConnectionFactory<br/>ordersRabbitTemplate"]
    CF2["auditConnectionFactory<br/>auditRabbitTemplate"]
    subgraph A["Broker / Cluster A"]
        EA["orders.exchange"] --> QA["orders.events"]
    end
    subgraph B["Broker / Cluster B"]
        EB["audit.exchange"] --> QB["audit.events"]
    end
    App --> CF1 --> EA
    App --> CF2 --> EB
```

Broker A and Broker B can be two standalone servers or **two separate clusters**, each with multiple nodes. The deciding factor is **no shared cluster membership**:

- Exchange `orders.exchange` on A is different from an exchange of the same name on B.
- Queue `orders.events` on A does not automatically contain messages from a queue of the same name on B.
- Creating queues, bindings, DLXs, vhosts, policies, and users on A does not create them on B.
- A publisher confirm from A does not confirm that B accepted the publish.
- A consumer ACK for a delivery on A cannot be used to ACK a delivery on B.
- B can continue operating when A goes down, but it **does not automatically take over A's backlog**.

### 3.1. Valid Reasons to Use Multiple Independent Brokers

| Need | Why separate brokers are needed | Additional work required |
|---|---|---|
| Resource isolation | Critical order messages do not compete for resources with audit | Separate connection pools, quotas, retries, and metrics |
| Organizational boundaries | Partners have their own RabbitMQ, the application has an internal RabbitMQ | TLS, credentials, vhosts, message contracts |
| Multiple geographic regions | Services run close to databases/consumers in each region | Event transfer mechanisms if cross-region flows exist |
| Disaster recovery | A standby system in a different failure domain | Data transfer, traffic cutover, RPO/RTO |
| System migration | Phased synchronization from an old broker to a new broker | Bridge, reconciliation, duplicate handling |
| Active-active by customer | Each group of customers belongs to a broker | Ownership rules, versioning, rebalancing |

Multiple brokers can increase isolation, but they also expand configuration surface area and error windows that must be handled.

## 4. Comparing the Two Architectures

| Characteristic | Multiple nodes in one cluster | Multiple independent brokers |
|---|---|---|
| Number of logical broker systems | One | Two or more |
| Exchange/queue/binding metadata | Shared across the cluster | Separate per broker |
| Same-named queue in the same vhost | One logical queue | Distinct queues |
| Queue data | Follows queue leader/replica placement, depending on queue type | Resides on the broker owning the queue |
| Replication | Determined by queue type features, e.g., quorum | **Not automatic** between two brokers |
| Spring AMQP connection configuration | Usually one connection factory with multiple node endpoints | Each broker has its own connection factory |
| Automatic message transfer between systems | Internal cluster routing to the queue | Must use Shovel/Federation/bridge/relay |
| Publisher confirm, consumer ACK | Scoped to cluster connections/channels | Independent per broker |
| Failure domain fit | Usually same infrastructure with stable inter-node connectivity | Can be isolated across datacenters/regions |
| Operations | Monitor membership, quorum, queue replicas | Monitor multiple systems and inter-broker links |

**How to verify:** use the RabbitMQ Management UI or `rabbitmqctl cluster_status` on each node to inspect membership. If all three nodes appear in the same cluster list, it is one cluster; if each broker has its own membership, they are independent clusters/brokers. DNS names, exchange names, or IP addresses **do not prove cluster membership**.

## 5. Spring Boot: One ConnectionFactory for Multiple Nodes in the Same Cluster

Example of a three-node cluster sharing the `/orders` vhost:

```yaml
spring:
  rabbitmq:
    addresses: rabbit-1.internal:5672,rabbit-2.internal:5672,rabbit-3.internal:5672
    virtual-host: /orders
    username: ${RABBIT_USERNAME}
    password: ${RABBIT_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
```

These are standard Spring Boot properties. Spring Boot creates connections from the endpoint list of **the same logical broker system**. Authentication credentials and the virtual host must match the target cluster.

Example of a producer that does not need to know which node hosts the queue leader:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.exchange",
                "order.created",
                orderId);
    }
}
```

The publisher sends to an exchange within the cluster; RabbitMQ distributes the message according to bindings. Configuring multiple addresses gives the client connection/reconnect options—it **does not publish the same message three times**.

### 5.1. Limits of Connection Failover

- A long-lived connection remains pinned to one node; when that node is lost, Spring AMQP needs time to recover and listeners may be interrupted.
- A lost publisher confirm does not prove the publish failed. The broker might have received it, then the TCP connection died before sending the confirm back to the producer.
- UnACKed messages when a connection closes may be redelivered; do not treat a callback finishing without an ACK as exactly-once.
- Switching to a second node cannot recover a classic queue that existed only on the failed node.
- A load balancer only balances/selects node endpoints; it **does not replace** queue replication or quorum rules.

Therefore, test **reconnect** and **queue availability** separately, while also using publisher confirms/returns, idempotency, and bounded retries.

## 6. Spring Boot: Multiple ConnectionFactory Beans for Independent Brokers

Suppose Broker A handles orders and Broker B handles audit. Each side may itself be its own cluster.

### 6.1. Application-Defined Properties

```yaml
app:
  brokers:
    orders:
      addresses: orders-rmq-1:5672,orders-rmq-2:5672
      virtual-host: /orders
      username: ${ORDERS_RABBIT_USER}
      password: ${ORDERS_RABBIT_PASSWORD}
    audit:
      addresses: audit-rmq-1:5672,audit-rmq-2:5672
      virtual-host: /audit
      username: ${AUDIT_RABBIT_USER}
      password: ${AUDIT_RABBIT_PASSWORD}
```

**The `app.brokers.*` keys are not Spring Boot properties that auto-configure two connection factories**. The application must read them and create the corresponding beans. Here, `orders-rmq-1/2` are assumed to belong to Cluster A; `audit-rmq-1/2` belong to Cluster B.

### 6.2. Creating Two CachingConnectionFactory Beans

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;

@Configuration
public class MultiBrokerConnections {

    @Bean("ordersConnectionFactory")
    @Primary
    CachingConnectionFactory ordersConnectionFactory(
            @Value("${app.brokers.orders.addresses}") String addresses,
            @Value("${app.brokers.orders.username}") String username,
            @Value("${app.brokers.orders.password}") String password,
            @Value("${app.brokers.orders.virtual-host}") String vhost) {
        return connectionFactory(addresses, username, password, vhost);
    }

    @Bean("auditConnectionFactory")
    CachingConnectionFactory auditConnectionFactory(
            @Value("${app.brokers.audit.addresses}") String addresses,
            @Value("${app.brokers.audit.username}") String username,
            @Value("${app.brokers.audit.password}") String password,
            @Value("${app.brokers.audit.virtual-host}") String vhost) {
        return connectionFactory(addresses, username, password, vhost);
    }

    private static CachingConnectionFactory connectionFactory(
            String addresses, String user, String password, String vhost) {
        CachingConnectionFactory cf = new CachingConnectionFactory();
        cf.setAddresses(addresses);
        cf.setUsername(user);
        cf.setPassword(password);
        cf.setVirtualHost(vhost);

        // Track publisher confirms separately for each broker.
        cf.setPublisherConfirmType(
                CachingConnectionFactory.ConfirmType.CORRELATED);
        cf.setPublisherReturns(true);
        return cf;
    }
}
```

The two factories create **two independent connection/channel groups**. `@Primary` here only designates Spring's default bean choice when an injection does not specify a name. It does not merge connections to the two brokers. For critical business paths, you should still select beans explicitly with `@Qualifier`.

In production, configure TLS, heartbeats, timeouts, connection names, cache/channel limits, and credentials separately for each broker. Never hardcode passwords in source code.

### 6.3. Creating Two RabbitTemplate Beans and Two Listener Factories

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiBrokerMessaging {

    @Bean("ordersRabbitTemplate")
    RabbitTemplate ordersTemplate(
            @Qualifier("ordersConnectionFactory") ConnectionFactory cf) {
        RabbitTemplate template = new RabbitTemplate(cf);
        template.setMandatory(true);
        return template;
    }

    @Bean("auditRabbitTemplate")
    RabbitTemplate auditTemplate(
            @Qualifier("auditConnectionFactory") ConnectionFactory cf) {
        RabbitTemplate template = new RabbitTemplate(cf);
        template.setMandatory(true);
        return template;
    }

    @Bean("ordersListenerFactory")
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            @Qualifier("ordersConnectionFactory") ConnectionFactory cf) {
        return newListenerFactory(cf);
    }

    @Bean("auditListenerFactory")
    SimpleRabbitListenerContainerFactory auditListenerFactory(
            @Qualifier("auditConnectionFactory") ConnectionFactory cf) {
        return newListenerFactory(cf);
    }

    private static SimpleRabbitListenerContainerFactory newListenerFactory(
            ConnectionFactory cf) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(cf);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

### 6.4. Sending and Receiving on the Right Broker

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class SeparateBrokerPublisher {
    private final RabbitTemplate ordersTemplate;
    private final RabbitTemplate auditTemplate;

    public SeparateBrokerPublisher(
            @Qualifier("ordersRabbitTemplate") RabbitTemplate ordersTemplate,
            @Qualifier("auditRabbitTemplate") RabbitTemplate auditTemplate) {
        this.ordersTemplate = ordersTemplate;
        this.auditTemplate = auditTemplate;
    }

    public void publishOrder(String orderId) {
        // Default exchange: queue orders.events on Broker A.
        ordersTemplate.convertAndSend("", "orders.events", orderId);
    }

    public void publishAudit(String auditText) {
        // Default exchange: queue audit.events on Broker B.
        auditTemplate.convertAndSend("", "audit.events", auditText);
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SeparateBrokerConsumers {

    @RabbitListener(
            queues = "orders.events",
            containerFactory = "ordersListenerFactory")
    public void onOrder(String orderId) {
        // Process and commit according to the business contract.
    }

    @RabbitListener(
            queues = "audit.events",
            containerFactory = "auditListenerFactory")
    public void onAudit(String auditText) {
        // Persist audit durably before returning successfully.
    }
}
```

This example assumes the queues are already **provisioned properly on each broker**. If you use `RabbitAdmin` to automatically declare queues/exchanges/bindings, you must configure **separate admins** and **restrict declarables** per broker (e.g., `adminsThatShouldDeclare` and `explicitDeclarationsOnly`), preventing admins from declaring every topology bean across all brokers.

In a multi-broker application, check Spring Boot auto-configuration so you do not accidentally use a default `RabbitAdmin` or listener factory pointing to the primary connection. Omitting `containerFactory` from the audit listener annotation could cause that listener to use Broker A simply because A is the default choice.

**Key distinction:** A `RabbitTemplate` is bound to **one ConnectionFactory**, so **a routing key does not automatically select the target broker**. The code calls `ordersTemplate` to send to A and `auditTemplate` to send to B. Exchanges/bindings only route **within the selected broker**.

## 7. Virtual Hosts Are Not Equivalent to Independent Brokers

A cluster can have `/orders` and `/audit` vhosts:

```text
Cluster X
  /orders
    orders.exchange -> orders.events
  /audit
    audit.exchange -> audit.events
```

Two vhosts are two **logical namespaces** with separate queues, exchanges, bindings, and permissions. However, they still share the same nodes and cluster resources. Therefore:

| Model | Namespace separation | Physical failure domain separation |
|---|---|---|
| Two queues in one vhost | Each queue has its own name | Not guaranteed |
| Two vhosts on the same cluster | Yes | No; still the same cluster |
| Two connection factories to the same cluster | Can use different vhosts/users | Does not create a new broker |
| Two independent clusters on separate infrastructure | Yes | Can be isolated, depending on deployment design |

If two vhosts both have a queue named `orders.events`, they remain two distinct logical queues. `ConnectionFactory.setVirtualHost(...)` determines which namespace the client accesses; **being in the same cluster** still does not make queues across two vhosts share messages.

## 8. When to Use a Cluster, Shovel, Federation, or a Bridge?

A cluster primarily solves **multiple nodes of a single logical broker**. Independent-broker models require dedicated mechanisms to **exchange messages between brokers**.

| Technology/Model | Core behavior | When to choose | Limitations |
|---|---|---|---|
| **RabbitMQ cluster** | Nodes jointly manage one logical broker; queues provide HA by queue type | Scaling nodes, distributing connections, topology-level HA | Does not create an independent DR cluster; network partitions and quorum remain concerns |
| **Shovel** | Consumes messages from one broker and publishes them to another as configured | Moving messages, migrations, bridging brokers across network boundaries | Requires monitoring forwarding/ACKs, retries, duplicates, and backlog |
| **Federation** | Links exchanges/queues across brokers via federation | Distributing messages across independent brokers, including cross-region | Does not make two brokers share metadata like a cluster |
| **Spring AMQP Bridge** | `@RabbitListener` reads A, `RabbitTemplate` publishes to B | Need schema transformation, filtering, enrichment, or business logic | No shared atomic transaction between A and B |
| **Multi-destination outbox relay** | Persists publish intent in DB, publishes per destination | Events must reach multiple brokers with auditable state | Each destination has its own ACK/timeout; requires idempotency |

**Shovel and Federation do not turn independent brokers into the same cluster.** Message exchange between them still involves latency, failure states, and delivery policies; it should not be called "consistent cluster-wide replication."

### 8.1. Lifecycle of an Application Bridge

```mermaid
sequenceDiagram
    autonumber
    participant A as Broker A
    participant L as Spring Bridge listener A
    participant B as Broker B
    participant C as Business consumer B
    A->>L: Deliver eventId=E-1001
    L->>B: RabbitTemplate B publish E-1001
    B-->>L: Publisher confirm ACK
    Note over L,B: Also check mandatory return if needed
    L-->>A: Consumer ACK source A
    B->>C: Deliver event E-1001
    C->>C: Commit business with idempotency
    C-->>B: Consumer ACK target B
```

There are three critical failure windows:

1. **ACKing A before receiving confirmation from B:** if the bridge crashes, A has already removed the delivery while B has not received it. This creates a risk of message loss.
2. **B confirms successfully, then the bridge crashes before ACKing A:** A may redeliver; the bridge publishes again, and B may receive a **duplicate** event.
3. **B times out or loses the connection before confirming:** the publish outcome may be unknown; B might have received it or not.

Design takeaway: a bridge should **only complete the source delivery after target handoff is confirmed according to contract**, while using a stable event ID and an idempotent consumer to tolerate duplicates. A system requiring zero long-term loss also needs durable state/outbox storage, retries, and reconciliation.

### 8.2. Source ACK and Target ACK Are Two Independent Protocols

Each delivery has a `deliveryTag` scoped to **the channel that received the message**. Channel A cannot ACK a delivery on B; channel B cannot ACK a delivery on A.

For a bridge:

- A's listener receives the delivery via `ordersConnectionFactory`.
- `auditRabbitTemplate` publishes to B via `auditConnectionFactory`.
- B's publisher confirm/return is sent back to the bridge.
- The bridge acknowledges the source delivery **on channel A** once handoff conditions are met.
- B's consumer processes the message and independently ACKs **the delivery on B**.

If the bridge uses `AcknowledgeMode.AUTO` and calls `auditTemplate.convertAndSend(...)` then **returns immediately**, Spring's ACK to A may occur before B sends its confirm. To prevent premature ACKs, await the appropriate publish/return outcome or use an async completion model with controlled acknowledgment. Waiting for confirms on a consumer thread incurs overhead; for high throughput, design a durable relay with backpressure.

## 9. Node Failover Differs from Broker Failover and Disaster Recovery

### 9.1. When a Node in a Cluster Stops

The application can attempt to reconnect to a surviving node. However, you must verify whether the queue remains available, what happens to unACKed messages, and whether publishes awaiting confirms could be duplicated.

For example, a 3-member quorum queue that loses 1 member but still has 2 active members can continue serving once the leader role stabilizes. If too many members are lost, even if the app connects to a live node, the queue still lacks quorum.

### 9.2. When Independent Broker A Stops

Having Broker B alive is **not enough** to take over A's workload. Shifting producers/consumers from A to B requires preparing:

- Queues/exchanges/bindings, policies, DLXs, users, and permissions for A's workload on B.
- A process to migrate or regenerate messages **already confirmed on A but not yet processed**.
- A mechanism to handle events not yet confirmed by A, such as an outbox.
- Ownership/partition key rules so two consumers do not process the same aggregate concurrently across A and B.
- Versioning and idempotency mechanisms when both sides might receive the same event.
- A failback plan to A after recovery, accounting for backlogs on both sides.

Simply changing the connection factory address from A to B can leave old events stranded on A while new events arrive on B. This risks out-of-order processing or dropped work.

### 9.3. RPO, RTO, and Failure Domains

For a disaster recovery solution, clearly define:

- **RPO:** the maximum amount of data that may be lost or require reconciliation after an incident.
- **RTO:** the target time to restore the processing flow.
- **Source of truth:** the DB/outbox, event store, or system capable of regenerating messages.
- **Replay mechanism:** stable event IDs, versions, ordered replay, deduplication.
- **Infrastructure independence:** whether nodes/brokers share power, storage, or network failure domains.

Having multiple independent brokers **does not automatically guarantee zero RPO or exactly-once**. Those properties depend on delivery mechanics, persistence, and reconciliation.

## 10. Publisher Confirms, Consumer ACKs, Retries, and DLQs per Broker

| Signal | Scope | Does not mean |
|---|---|---|
| Publisher confirm ACK from A | Published to broker/cluster A | Broker B received it or consumer A/B processed it |
| Publisher return from A | Publish could not be routed per return rules on A | Broker B or the business DB failed |
| Consumer ACK from A | Delivery on A's channel | Consumer on B processed it |
| Consumer NACK/reject from A | Delivery on A; requeued/rejected per A's configuration | Failed message automatically appears on B's DLQ |
| Publisher confirm ACK from B | Published to B | A has ACKed the source delivery |
| Consumer B DB transaction | B's data write committed | B's ACK definitely reached the broker |

A publisher confirm ACK only indicates that the broker accepted the publish under confirm semantics and the corresponding topology. If a message cannot be routed to any queue, a positive confirm can still occur. To detect unroutable messages when appropriate, enable `mandatory=true` and publisher returns, and check both.

### 10.1. One Event, Two Destinations

Suppose the application emits `E-1001` to A and B:

```text
E-1001 -> Broker A: publisher confirm ACK
E-1001 -> Broker B: timeout
```

Do not record a single aggregate status `SENT` for both. Record them separately:

| eventId | destination | state |
|---|---|---|
| `E-1001` | `orders-A` | `CONFIRMED` |
| `E-1001` | `audit-B` | `PENDING_OR_UNKNOWN` |

When B comes back online, the relay retries B using **the same eventId**. Because the timeout could have happened after B already received the message, consumer B must be idempotent.

### 10.2. Retries and Dead-Lettering Are Also Per-Broker

`basicNack(deliveryTag, false, false)` requests not to requeue the delivery; it is only routed to a DLQ **if the source queue on that exact broker has an appropriate DLX/routing setup**. Having a `orders.dead` DLQ on B does not automatically send messages rejected on A there.

A retry inside A's listener, a broker redelivery on A, a producer republish to B, and a bridge retry from A to B are **four different scenarios**. Manage attempt counts and final bounds. Retries without backoff or idempotency can cause hot loops or duplicate side effects.

### 10.3. Failure Between DB Commit and ACK

Consumer B can commit data successfully and then lose its connection before ACKing. When the broker redelivers the event, the new consumer must recognize that the event ID was already processed. Apply **transactions + unique keys/idempotency** in the DB; when business logic produces downstream events, use a **transactional outbox**. You cannot use a RabbitMQ ACK to form an atomic transaction spanning the application's DB or another broker.

## 11. Reliability When Transferring Messages Between Brokers

When source and destination are independent, a useful rule is to treat each hop as an acknowledgment boundary:

```text
Business DB commit
  -> event durably stored (outbox)
  -> publish to Broker A + confirm/return A
  -> delivery A
  -> forward to Broker B + confirm/return B
  -> ACK source delivery A
  -> delivery B
  -> consumer B commits DB with idempotency
  -> ACK delivery B
```

No single confirm/ACK covers this entire chain. Every crash between two milestones can produce an **unknown publish outcome** or a **duplicate**. The design must distinguish:

- **At-most-once:** accepts message loss to avoid resending; usually unsuitable for critical business operations.
- **At-least-once:** prioritizes zero drops, accepts redelivery, and handles duplicates via idempotency.
- **End-to-end exactly-once:** cannot be achieved solely via clustering, publisher confirms, or ACKs. Ensuring side effects happen only once requires an explicit business contract backed by state persistence/transactions/idempotency.

If the stream carries versioned events for the same order/customer, you also need an **ownership key** and ordering control: two independent brokers will not automatically merge the publish order of `O-1001:v1` on A with `O-1001:v2` on B.

## 12. Security and Observability in Multi-Broker Architectures

### 12.1. Resources and Connection Identities

- Use explicit bean names like `ordersRabbitTemplate` and `auditListenerFactory`; avoid accidentally injecting the primary broker.
- Separate users/credentials, vhosts, declare/read/write permissions, certificates, and network policies per broker when needed.
- Use TLS over untrusted networks; protect passwords in a secret manager or environment variables.
- Bound channel caches, connections, pools, prefetch, and concurrency separately per workload.
- If Broker B is slow, do not let all order-processing threads on A block waiting to publish to B: use timeouts, isolated worker pools, backpressure, or an outbox relay.

### 12.2. Monitoring a Cluster

| Scope | Suggested metrics |
|---|---|
| Node | Up/down, connection/channel count, memory alarm, disk alarm, network/CPU |
| Cluster | Membership, network partition, inter-node communication |
| Quorum queue | Leader, member placement, majority availability, replication health |
| Queue | `messages_ready`, `messages_unacknowledged`, consumer count |
| Client | Reconnects, publisher confirm timeout/NACK, returns, redeliveries, listener errors |

A node whose AMQP port is open but is under a disk/memory alarm may fail to handle publishes within SLA. Monitor **at the queue and business levels**, not just at the socket level.

### 12.3. Cross-Broker Monitoring

- Number of events pending forwarding and A → B latency.
- Counts of confirm ACKs, NACKs, returns, and timeouts **per broker**.
- Backlogs and errors in Shovel, Federation, or the bridge.
- Discrepancies in confirmed event IDs/sequences between source and destination.
- Duplicate/late event rates, replay counts, and per-aggregate gaps.
- DLQs and retries per source A/B; alerts for failures on each destination.

Logs should include `eventId`, `sourceBroker`, `destinationBroker`, exchange, routing key, queue, attempt, publish confirm/return, consumer status, and `traceId`. Do not log credentials or sensitive payloads.

## 13. Failure Scenarios and How to Diagnose Them

| Symptom | Common cause | First troubleshooting steps |
|---|---|---|
| Connected to second node but cannot read queue | Classic queue on lost node, or quorum queue lacks majority | Check queue type, leader, members, cluster health |
| Consumer reprocesses messages after node loss | Previously unACKed deliveries were redelivered | Check transactions, idempotency, redelivery |
| Publisher confirm ACK received but target queue has no message | Unroutable message or sent to wrong broker | Check mandatory returns, bean/template, bindings |
| Same-named queues on two hosts have different message counts | Two independent brokers or different vhosts | Check cluster membership and virtual host |
| Audit listener reads from the wrong source | Missing `containerFactory` or `@Qualifier` | Check the listener's connection factory |
| RabbitAdmin creates topology on both A and B | Declarables not scoped to an admin | Configure separate admins and target declarables |
| Broker B down stalls application A | Shared threads blocking on B send/wait | Add timeouts, executor isolation, outbox |
| Bridge loses messages | ACKing A before B publish confirm | Check ACK/confirm ordering, retries, reconciliation |
| Bridge sends duplicates | B received message, bridge failed before ACKing A | Use event IDs and consumer idempotency |
| DR cuts over to B but some orders have reversed states | A still had backlog while B processed newer messages | Enforce ownership, aggregate versioning, replay |
| B's DLQ does not contain failed messages from A | DLX only operates on A | Check DLX/bindings and separate forwarding |

## 14. Hands-on Exercises

### Exercise 1 — Identify Cluster Membership

Create three RabbitMQ nodes in the same cluster in a test environment. Verify membership using `rabbitmqctl cluster_status` or the Management UI. Connect Spring Boot via `spring.rabbitmq.addresses`, and publish and consume against the same topology through different nodes.

**Expected outcome:** exchanges and queues are shared logical objects; they do not appear as three independent copies just because the client has three endpoints.

### Exercise 2 — Classic Queue vs. Quorum Queue on Node Loss

Create a classic queue and a three-member quorum queue distributed across all three nodes. Stop an appropriate node in the test environment, and observe leader/member status along with publish/consume capability for each queue.

**Expected outcome:** understand that queue availability depends on queue type and quorum, not merely on whether at least one cluster node remains up.

### Exercise 3 — Two Independent Brokers with the Same Queue Name

Create independent Broker A and Broker B, each with a `demo.events` queue. Publish a message to A.

**Expected outcome:** B does not automatically receive the message. Use a template connected to B to publish a different message and verify that the two same-named queues are distinct objects.

### Exercise 4 — Configure Multiple ConnectionFactory Beans

Use `MultiBrokerConnections` and `MultiBrokerMessaging` from Section 6. Create `orders.events` on A and `audit.events` on B, then send two messages.

**Expected outcome:** the right listener on the right broker receives each message. Try omitting `containerFactory` on the audit listener to observe the default-bean selection bug.

### Exercise 5 — Forwarding with Publisher Confirms

Build a bridge from A to B. Only ACK source delivery A after receiving a publisher confirm ACK and no return from B. Intentionally disconnect B before confirm and let the bridge retry.

**Expected outcome:** the bridge does not treat the handoff as successful when B has not confirmed. Simulate a crash after B's confirm but before A's ACK and observe the duplicate possibility.

### Exercise 6 — Tracking Multi-Destination Events

Create an outbox delivery table with `eventId`, `destination`, `state`, `attempt`, and `confirmedAt`. Let A confirm ACK while B times out.

**Expected outcome:** A is `CONFIRMED`, while B remains pending/unknown. Retry B with the same event ID and verify that side effects are not applied twice.

### Exercise 7 — Are Two Vhosts Two Brokers?

Create `/orders` and `/audit` on the same cluster. Create a queue with the same name in both vhosts and connect to each vhost with valid credentials.

**Expected outcome:** queues and namespaces are isolated, yet cluster membership and failure domains remain shared.

### Exercise 8 — Plan Disaster Recovery

Simulate a total loss of Broker A while B remains running. List the topology to prepare, backlog to migrate, how to identify committed events, and rules to prevent concurrent processing of the same aggregate on both brokers.

**Expected outcome:** produce a concrete RPO/RTO and replay/ownership plan rather than merely swapping hostnames.

## 15. Self-Check Questions

1. Why are three RabbitMQ nodes in the same cluster still considered **one** logical broker?
2. Does RabbitMQ clustering automatically create three copies of every classic queue when there are three nodes?
3. At least how many active members does a three-member quorum queue need to maintain a majority?
4. Do two independent brokers with an exchange of the same name share messages?
5. Why doesn't a single `RabbitTemplate` automatically choose Broker B when the routing key is named `audit.events`?
6. When there are two connection factories, what are the roles of `@Qualifier` and `containerFactory`?
7. Do different vhosts on the same cluster create two physical failure domains?
8. Do Shovel and Federation turn two brokers into the same cluster?
9. Why should a bridge wait for a confirm from B before ACKing A's delivery? Why can duplicates still occur?
10. If a publisher times out on Broker B, can you be certain that B did not receive the event?
11. Why can switching traffic from Broker A to B without migrating the backlog corrupt business state?
12. Do publisher confirms, consumer ACKs, and database commits across two brokers form a single atomic transaction?

## Key Takeaways

- A **RabbitMQ cluster** is one multi-node logical broker: it shares topology/metadata, yet **does not automatically replicate every message**; queue type and quorum determine fault tolerance.
- **Multiple independent brokers** are multiple logical brokers: exchanges, queues, messages, users, confirms, consumer ACKs, and DLQs are all separate per broker.
- In Spring AMQP, **one cluster typically uses one ConnectionFactory with multiple endpoints**; multiple independent brokers use **multiple ConnectionFactory beans, RabbitTemplate beans, and listener factories** with explicit names.
- **Shovel, Federation, bridges, or outbox relays** move messages across brokers, but do not merge brokers into one cluster and do not automatically provide exactly-once delivery.
- During data transfer or failover, protect **publisher confirms/returns, timely consumer ACKs, idempotency, bounded retries, DLQs, event versioning, outbox, and reconciliation**.

## References

- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Shovel](https://www.rabbitmq.com/docs/shovel)
- [RabbitMQ — Federation](https://www.rabbitmq.com/docs/federation)
- [Spring AMQP — Connections](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Spring AMQP — Multiple Broker Support](https://docs.spring.io/spring-amqp/reference/amqp/multi-rabbit.html)
