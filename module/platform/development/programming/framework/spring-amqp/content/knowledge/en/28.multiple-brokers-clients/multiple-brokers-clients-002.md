# Configuring Multiple Connection Addresses and Node Selection

## 1. The Problem: One Application, Multiple RabbitMQ Connection Endpoints

In the **Multiple Brokers and Clients** chapter of the **SPRING_AMQP** module, we use `RabbitTemplate` to publish, `@RabbitListener` to consume, and exchanges, queues, and bindings to route asynchronous work. An application configured with only `host: rabbit-1` risks disruption when that specific node restarts or the network to it fails, even while other nodes in the cluster remain operational.

RabbitMQ lets an application know about **multiple connection addresses**:

```text
rabbit-1.internal:5672
rabbit-2.internal:5672
rabbit-3.internal:5672
```

When creating a connection, the client can try another node if the selected endpoint is unreachable. With Spring AMQP, this list is managed by `CachingConnectionFactory`, typically through Spring Boot's `spring.rabbitmq.addresses` property.

Two models must be distinguished:

- **Multiple nodes in the same cluster:** the nodes are entry points into one RabbitMQ cluster, sharing metadata for exchanges, queues, and bindings. Connecting through another node can help survive an entry-node failure. Availability of **queue data** still depends on queue type, replication, and quorum.
- **Multiple independent brokers/clusters:** each system has its own queues and data. An addresses list mixing both clusters **does not automatically synchronize messages** and can cause the application to read from or write to the wrong environment.

**Lesson objectives:** configure an address list, understand how the client selects nodes and reconnects, recognize failover limits, distinguish multiple clusters, and test reliability when sending/receiving messages across RabbitMQ nodes.

## 2. Understanding Connection and Routing Layers Correctly

```mermaid
flowchart LR
    A["Spring Boot App<br/>RabbitTemplate / @RabbitListener"] --> C["CachingConnectionFactory<br/>addresses list"]
    C -->|Current connection| N1["RabbitMQ Node A"]
    C -.->|Can try on reconnect| N2["RabbitMQ Node B"]
    C -.->|Can try on reconnect| N3["RabbitMQ Node C"]
    subgraph CL["One RabbitMQ cluster"]
        N1 --- N2
        N2 --- N3
    end
    N1 --> Q[("Exchange / Queue<br/>in cluster")]
    N2 --> Q
    N3 --> Q
```

| Layer | Mechanism | Responsibility |
| --- | --- | --- |
| Access point | `host:port`, DNS, TCP load balancer | Determines the endpoint for opening a TCP/TLS connection |
| AMQP connection | RabbitMQ Java client, `CachingConnectionFactory` | Tries addresses, authenticates, opens and caches connections/channels |
| Broker routing | Exchange, queue, binding, vhost | Determines which queue receives a message; broker routes to the queue leader |
| Recovery | Spring listener container, reconnect, retry | Resumes operation after connection failures |
| Business reliability | Publisher confirms/returns, ack, DLQ, idempotency | Reduces message loss and handles redelivered messages safely |

**Three things not to confuse:**

1. Configuring three addresses does **not** mean each message is round-robined across three nodes. `CachingConnectionFactory` holds onto and reuses healthy connections/channels.
2. Connecting to node B does **not** mean the queue leader resides on B. The broker can route internally between nodes.
3. Having three nodes in a cluster does **not** guarantee every queue has three copies. You must check queue type (e.g., quorum queue), replication, and quorum status; the `durable` attribute is only one part of durability.

## 3. Spring Boot: Configuring the Address List

With the `spring-boot-starter-amqp` dependency, a common configuration is:

```yaml
spring:
  rabbitmq:
    addresses: "rabbit-1.internal:5672,rabbit-2.internal:5672,rabbit-3.internal:5672"
    username: app_messaging
    password: ${RABBITMQ_PASSWORD}
    virtual-host: "/orders"
    connection-timeout: 5s
    requested-heartbeat: 30s
```

Explanation:

- `addresses`: RabbitMQ endpoints the client can try. For an HA cluster model, these endpoints should belong to **the same cluster** and serve the same business purpose.
- `username`/`password`: AMQP authentication; this example uses an environment variable to avoid putting secrets directly into the repository.
- `virtual-host`: namespace scope for exchanges, queues, and bindings. Selected nodes must support the same vhost and corresponding permissions.
- `connection-timeout`: timeout for establishing a TCP connection to one endpoint. This value does not guarantee the total time to find a working node will always be exactly 5 seconds.
- `requested-heartbeat`: AMQP heartbeat negotiated with the broker to detect broken connections; too small a value can trigger false positives on jittery networks.

**When using `addresses`, treat it as the primary source of endpoint selection** rather than relying simultaneously on `spring.rabbitmq.host` and `spring.rabbitmq.port`. Port `5672` is typically for plain AMQP; `15672` is the RabbitMQ web management port, not AMQP.

If the cluster enables TLS, also configure `spring.rabbitmq.ssl.*`, the appropriate AMQPS port (usually 5671), certificates, and hostname verification. **Changing the port alone does not enable TLS.** Endpoints in the same list must share consistent security/vhost policies or be configured appropriately per endpoint as supported by the version in use.

### 3.1. When the Application Has Multiple Replicas

Suppose 10 instances all configure A, B, C. If every connection prefers A and is long-lived, A may receive many more connections than B and C. Having the client vary the address attempt order helps distribute **new connections**, but does not distribute **messages per publish**.

A single process can open more than one connection depending on listener containers, publisher connections, cache modes, and configuration. Observe actual connection counts on each node rather than assuming "one application = one connection."

## 4. Node Selection and AddressShuffleMode

Spring AMQP provides the `AddressShuffleMode` option to control how the address list is tried when creating a connection. Enum/setter availability and default values must be verified against **the actual Spring AMQP version in use**.

| Mode | Practical meaning | Scenario |
| --- | --- | --- |
| `NONE` | Try in the declared list order | Want to prefer the node/endpoint closest to the app, then fall back to the next |
| `RANDOM` | Shuffle the address order when attempting a connection | Want multiple app instances not to pile onto the first entry point |
| `INORDER` | Rotate the starting point in declared order across connection attempts | Want cyclical entry-point distribution within a client |

This table describes **node attempt order when opening a connection**. It does not determine queue leaders, message-processing strategies, or periodic health checks across all nodes.

### 4.1. Java Configuration for CachingConnectionFactory

When you need to control the shuffle mode, you can create the connection factory explicitly:

```java
import org.springframework.amqp.rabbit.connection.AbstractConnectionFactory;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ClusterConnectionConfig {

    @Bean
    CachingConnectionFactory rabbitConnectionFactory() {
        CachingConnectionFactory cf = new CachingConnectionFactory();

        cf.setAddresses(
                "rabbit-1.internal:5672,rabbit-2.internal:5672,rabbit-3.internal:5672");
        cf.setUsername("app_messaging");
        cf.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        cf.setVirtualHost("/orders");

        cf.setAddressShuffleMode(
                AbstractConnectionFactory.AddressShuffleMode.RANDOM);

        return cf;
    }
}
```

**Important:** when defining a custom `ConnectionFactory` bean, Spring Boot may no longer apply all of its auto-configuration properties to that bean. In production, you must manually set/verify TLS, timeouts, heartbeats, publisher confirms, caching, and metrics. If you do not need to control shuffle mode, configuring via `spring.rabbitmq.addresses` is usually simpler.

### 4.2. What Happens When the Preferred Node Fails?

Suppose `NONE` is used with A, B, C:

1. Creating a connection tries A; if A is ready, the client connects to A.
2. If A is unreachable, the client can proceed to try B, then C according to connection creation rules.
3. If A fails after the app is already connected, the current channel/connection is interrupted, and Spring AMQP/the container attempts recovery.
4. If a new connection succeeds via B, the application can continue operating via B.
5. When A recovers, a healthy connection on B **does not automatically disconnect** just to switch back to A.

The actual sequence and outage duration depend on timeouts, heartbeats, the network stack, retry/backoff, containers, and client version. Never promise "0 ms failover" merely because multiple addresses are configured.

## 5. Publisher and Consumer Example on the Same Cluster

Spring Boot typically configures `RabbitTemplate` and listener containers to use the configured connection factory. You only need to declare the topology and handler methods.

### 5.1. Exchange, Queue, and Binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrdersMessagingConfig {

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange("orders.x", true, false);
    }

    @Bean
    Queue ordersWorkQueue() {
        return QueueBuilder.durable("orders.work").build();
    }

    @Bean
    Binding ordersWorkBinding(Queue ordersWorkQueue,
                              DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersWorkQueue)
                .to(ordersExchange)
                .with("order.work");
    }
}
```

This example uses a standard durable queue to illustrate topology. It **does not automatically configure a quorum queue**; for node HA requirements, design the appropriate queue type/replication and test under node or leader loss.

### 5.2. Sending Messages with RabbitTemplate

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class OrdersPublisher {
    private final RabbitTemplate template;

    OrdersPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void submit(String orderId) {
        template.convertAndSend("orders.x", "order.work", orderId);
    }
}
```

### 5.3. Receiving Messages with @RabbitListener

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrdersWorker {

    @RabbitListener(queues = "orders.work")
    public void process(String orderId) {
        // Replace with business service featuring transactions and idempotency.
        System.out.println("Processing: " + orderId);
    }
}
```

With a synchronous listener and Spring's `AcknowledgeMode.AUTO`, the container ACKs when the method returns normally. If the service fails and throws an exception, the container applies its reject/nack/requeue policy; **Spring AUTO differs from RabbitMQ auto-ack** (which corresponds to `NONE` in Spring).

If the connected node suddenly goes down:

- Consumers may pause receiving during reconnect; **unacknowledged** deliveries may be re-queued for delivery by the broker after the channel/connection closes.
- If a consumer already committed to the database before ACKing, the message may be redelivered. Use a business lock or an inbox/unique constraint for **idempotent** processing.
- Publishers may hit I/O errors or lose confirm results; distinguish messages never sent from messages the broker may have received whose confirm was lost.

**Multiple addresses only partially address connection availability**; they do not automatically provide exactly-once processing.

## 6. Avoid Mixing Multiple Independent Clusters in One List

Suppose there is an `orders` cluster in region A and an `analytics` cluster in region B. If the two are **independent**:

```yaml
# Design flaw if the two addresses belong to two independent clusters
spring:
  rabbitmq:
    addresses: "orders-cluster-node:5672,analytics-cluster-node:5672"
```

The initial connection might hit the orders cluster, while a subsequent reconnect hits analytics, where `orders.work` does not exist or holds different data. RabbitMQ will **not replicate queues and messages across two clusters just because they appear in the same `addresses` list**.

### 6.1. Two ConnectionFactory Beans for Two Clusters

When an application intentionally works with **two independent clusters**, isolate the clients for each cluster:

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MultiClusterRabbitConfig {

    private static CachingConnectionFactory createFactory(
            String addresses, String user, String password) {
        var cf = new CachingConnectionFactory();
        cf.setAddresses(addresses);
        cf.setUsername(user);
        cf.setPassword(password);
        cf.setVirtualHost("/");
        return cf;
    }

    @Bean("ordersConnectionFactory")
    CachingConnectionFactory ordersConnectionFactory() {
        return createFactory("orders-1:5672,orders-2:5672",
                "orders_app", System.getenv("ORDERS_RABBIT_PASSWORD"));
    }

    @Bean("analyticsConnectionFactory")
    CachingConnectionFactory analyticsConnectionFactory() {
        return createFactory("analytics-1:5672,analytics-2:5672",
                "analytics_app", System.getenv("ANALYTICS_RABBIT_PASSWORD"));
    }

    @Bean("ordersRabbitTemplate")
    RabbitTemplate ordersRabbitTemplate(
            @Qualifier("ordersConnectionFactory") ConnectionFactory cf) {
        return new RabbitTemplate(cf);
    }

    @Bean("analyticsListenerFactory")
    SimpleRabbitListenerContainerFactory analyticsListenerFactory(
            @Qualifier("analyticsConnectionFactory") ConnectionFactory cf) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(cf);
        factory.setConcurrentConsumers(2);
        return factory;
    }
}
```

Use the exact bean names:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
class CrossClusterClient {
    private final RabbitTemplate ordersTemplate;

    CrossClusterClient(
            @Qualifier("ordersRabbitTemplate") RabbitTemplate ordersTemplate) {
        this.ordersTemplate = ordersTemplate;
    }

    void publish(String orderId) {
        ordersTemplate.convertAndSend("orders.x", "order.created", orderId);
    }

    @RabbitListener(
        queues = "analytics.work",
        containerFactory = "analyticsListenerFactory")
    public void consumeAnalyticsJob(String jobId) {
        // Work belonging to the analytics cluster.
    }
}
```

When multiple `ConnectionFactory` beans exist, every default injection must be disambiguated explicitly with `@Qualifier`, `@Primary`, or dedicated beans. Ensure exchanges/queues/bindings are declared on **the right cluster/virtual host**, such as via `RabbitAdmin` beans bound to the appropriate factory; do not let one `RabbitAdmin` accidentally declare topology in both places.

This example illustrates connection isolation, **not cross-cluster replication**. If you need to move messages between clusters, evaluate RabbitMQ Federation/Shovel or a relay based on outbox and idempotency. Two separate `RabbitTemplate` beans also do not provide atomic cross-cluster transactions.

## 7. Selecting Nodes via Direct Addresses, DNS, or Load Balancer?

| Model | Advantages | Limits to measure |
| --- | --- | --- |
| **Direct address list** | Client knows multiple nodes and tries alternate entry points itself | Node changes require config updates; distribution depends on selection policy and reconnect timing |
| **A TCP load balancer** | Simple single endpoint, infrastructure-level health checks | LB itself must be HA; long TCP sessions, TLS, and idle timeouts must align |
| **DNS name with multiple records** | Easy endpoint updates via service discovery | DNS cache/TTL and how the Java client resolves names affect node switching |

AMQP uses **relatively long-lived connections**. A TCP load balancer should keep a connection pinned to a backend for the session's lifetime; you cannot switch nodes mid-connection without disrupting it. Neither DNS nor an LB guarantees a queue is available if the queue leader/quorum fails.

Some applications prefer nodes in the same availability zone. Choosing a nearby node can reduce network RTT, though the queue leader may still live in another zone. A live node accepting connections also does not mean a quorum queue has enough replicas to serve all operations.

### Can You Select Based on the Queue Leader?

Normally the client only needs to connect to any available node in the cluster. RabbitMQ can route operations to the queue leader. **Do not write custom logic trying to connect directly to each queue's leader** unless you have a clear operational reason, understand leader election dynamics, and have proper topology management. Leaders can move when nodes fail; pinning a host to an old leader makes configuration brittle.

## 8. Recovery After Connection Loss: Limits of Guarantees

### 8.1. Typical Scenarios

| Scenario | Impact | Mitigation |
| --- | --- | --- |
| First node in addresses is down before startup | Connection attempt to that node fails | Try next node; measure timeouts and retry counts |
| Connected node restarts | Current channel/connection closes | Spring AMQP/container reconnects and restores consumers; observe outage window |
| Broker receives publish but confirm is lost | Publisher is unsure whether publish succeeded | Use stable event/message IDs and controlled retries |
| Consumer commits DB then loses connection before ack | Delivery may be redelivered | Idempotency, unique constraints, or transactional inbox |
| All nodes become unreachable | Cannot establish a connection | Producer must persist business intent (outbox) if events cannot be lost |
| Node accepts TCP but quorum is insufficient | Some queues cannot serve requests | Monitor queue type/leader/quorum, not just TCP health |
| Wrong username/vhost/TLS | Handshake or authentication fails | Fix credentials/config; do not expect address shuffle to solve it |

Spring AMQP has its own connection and listener container recovery mechanisms. Avoid layering the RabbitMQ Java client's automatic recovery at the same level without verifying version compatibility, so two mechanisms do not race to recover channels/consumers.

### 8.2. Publisher Confirms and Returns

When you need to distinguish broker publish acknowledgment from unroutable messages, configure:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

When publishing with `CorrelationData`, the application can track confirms using the API appropriate for its version:

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class ReliableOrderPublisher {
    private final RabbitTemplate template;

    ReliableOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void publishEvent(String eventId, String orderId) {
        template.convertAndSend(
                "orders.x", "order.work", orderId,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                },
                new CorrelationData(eventId)
        );
    }
}
```

This example takes **`eventId` as input**, so retries of the same event reuse the same ID. The snippet initializes confirm tracking; you still need to configure callbacks/futures and message return handlers per your Spring AMQP version. Do not assume success just because `convertAndSend` returns; publisher confirms also **do not** prove a consumer has processed and committed the business work.

If critical publishes must not be lost when the entire cluster goes down, use a **transactional outbox** storing events in the DB, with a relay resending once the broker recovers. Because the relay may republish duplicates, consumers must be idempotent by event ID/business key.

### 8.3. Retries, Acknowledgments, and Dead-Lettering

On the consumer side, Spring's `AcknowledgeMode.AUTO` ACKs after the synchronous listener completes successfully. If the DB transaction committed but the ACK never reached the broker, the message may be redelivered; repeated side effects must not occur.

If a listener throws an exception:

- Transient errors should go through bounded retries with backoff to avoid hot requeue loops.
- Unrecoverable data errors should be rejected without requeue and routed to a configured DLQ.
- Monitor redeliveries, duplicate-handling counts, and dead-letters; adding more connection addresses **does not** replace a retry/DLQ strategy.
- If using a queue with only a single data copy on a failed node, an address list cannot recover lost messages. Design the right queue type and HA mechanism.

## 9. Observing Connections and Testing Node Failover

### 9.1. Knowing Which Node the Application Is Connected To

Monitor both **intended configuration** and **actual connections**:

- RabbitMQ Management/CLI: connections, channels, consumers per node, client names, source IPs, connection states.
- Application: reconnect logs, connection-closed events, authentication/TLS errors, publish exceptions, listener startup failures, and recovery duration.
- Broker: queue leader/quorum health, unacked messages, queue depth, publish/deliver/ack rates, blocked connections, memory/disk alarms.
- Business: unique succeeded events, duplicates, retries, DLQ sends, p95/p99 processing time, outage duration.

You can set a **connection name** to distinguish apps, environments, replicas, and client types on the RabbitMQ dashboard. Never put passwords or sensitive data in connection names or metric labels.

### 9.2. Game-Day Scenarios

| Test | Verification criteria |
| --- | --- |
| Stop node A before starting app | App tries surviving nodes and can publish/consume on the right cluster |
| Stop the currently connected node | Failure detection, reconnect, processing pause duration, and in-flight publisher confirms |
| Stop node while consumer is processing DB work | Unacked message redelivers safely without duplicate side effects |
| Bring node A back online | Healthy connection on B does not need random churning; app keeps operating |
| Stop the node hosting the queue leader | Does quorum/queue type satisfy requirements? Failover time and latency |
| Scale up application replicas | Connection distribution across nodes, channel pressure, and internal throughput |
| Misconfigure TLS/vhost/credentials on one endpoint | Failure is clearly surfaced rather than mistaken for a routing bug |
| Block network to all nodes | Producer handles outbox/retry, consumer stops safely, alert fires |
| Replay events after reconnect | Idempotency ensures business outcome applies only once |

Record **incident start time, reconnect time, queue depth, succeeded/duplicate/DLQ counts, and p99 latency**. A test showing "the app is still running" does not prove publishing and consuming recovered properly.

## 10. Common Design Mistakes

**Treating addresses as a message load balancer.** Connections are cached and long-lived; node attempt order only matters during connection creation/reconnect. Traffic to a queue leader is still routed internally by the broker.

**Mixing nodes from two independent clusters.** On failover, the app may encounter a different topology or read different data, with no automatic replication.

**Assuming every queue in a cluster has replicas.** Durable queues and cluster membership do not imply replication; verify quorum queues/queue types and actual configuration.

**Checking only the TCP port.** A node may accept connections while a queue is unavailable due to leader/quorum loss or permission/vhost errors.

**Retrying publishes with a new message ID.** A lost confirm may mean "broker received it, confirm was lost"; retries must preserve a stable ID so consumers do not apply business logic twice.

**Putting management port 15672 in AMQP addresses.** That is normally the HTTP Management API, not an AMQP listener.

**Setting timeouts too long or too short without measurement.** Too long delays detecting dead nodes; too short triggers unnecessary reconnects on jittery networks.

**Forgetting properties when creating a custom ConnectionFactory.** A custom bean can bypass properties Boot previously auto-configured: TLS, confirms, timeouts, connection caches.

**Never testing actual node failover.** Working on a laptop with one broker does not prove the system recovers in production with multiple nodes.

## 11. Practical Deployment Checklist

1. Confirm all addresses in **one list** belong to the same cluster and share the same virtual host/business purpose.
2. Choose `spring.rabbitmq.addresses` or a custom `CachingConnectionFactory`; control node attempt order if needed.
3. Check your Spring AMQP version when using `AddressShuffleMode`; do not rely on unverified default behavior.
4. Distinguish client endpoints from queue leaders; design replication/quorum to match node-loss SLAs.
5. With multiple independent clusters, create separate `ConnectionFactory`, `RabbitTemplate`, listener factory, and `RabbitAdmin` beans with explicit qualifiers.
6. Configure heartbeats, connection timeouts, TLS, authentication, and monitoring.
7. Enable publisher confirms/returns, retry/outbox, and stable message IDs for critical business flows.
8. Use consumer acknowledgments, idempotency, bounded retries, and DLQs.
9. Monitor per-node connection distribution, latency, reconnects, queue health, and unacked/redelivery counts.
10. Rehearse node shutdowns, leader transitions, network outages, and replica scaling, and measure actual recovery times.

A multi-address list helps Spring AMQP **find another RabbitMQ entry point when opening a connection**, while reliable asynchronous processing comes from combining the right cluster layout, queues, routing, delivery acknowledgments, retries, dead-lettering, and idempotency.

## References

- [Spring AMQP Reference — Connecting to RabbitMQ](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, connection addresses, and cluster mechanics.
- [Spring AMQP API — AbstractConnectionFactory](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/connection/AbstractConnectionFactory.html): address lists and `AddressShuffleMode` control.
- [Spring Boot Reference — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): Spring Boot configuration, `RabbitTemplate`, `@RabbitListener`.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): nodes, routing, partitions, and cluster limits.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): leaders, replication, and quorum.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): acks, confirms, and redelivery.
