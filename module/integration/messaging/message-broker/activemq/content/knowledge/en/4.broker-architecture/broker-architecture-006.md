# Differences Between a Standalone Broker and an Embedded Broker in an Application

> **Chapter:** Broker Architecture  
> **Scope:** Apache ActiveMQ Classic and Apache ActiveMQ Artemis in Java systems communicating asynchronously with queues, topics, and JMS/Jakarta Messaging.

## 1. Two Deployment Models for the Same Broker Role

A **message broker** receives messages from producers, stores/routes them via queues or topics, and dispatches them to consumers. Both ActiveMQ Classic and ActiveMQ Artemis can run as a separate service or be started directly from within a Java program.

The core distinction is **where the broker runs and who manages its lifecycle**:

- **Standalone/external broker:** runs in its **own process/JVM**—on a server, VM, container, or orchestration platform. Applications connect to the broker endpoint over a supported network protocol. The broker can outlive individual deployments or application restarts.
- **Embedded/in-process broker:** runs **in the same JVM** as the application; the application creates, configures, starts, and stops the broker via APIs or framework integration. The broker shares the application process's resources and failure domain.

Example: `OrderService` pushes `OrderCreated` to queue `orders.created`; `BillingService` consumes the message to issue an invoice. If the two services are separate processes, they typically connect to **one shared broker**. If each service embeds its own broker, they have **two independent queues**, even if both are named `orders.created`.

### Comparison Diagram

```mermaid
flowchart TB
    subgraph E["Embedded broker — single JVM"]
        direction LR
        EA["OrderService"] <-->|"in-VM or local TCP"| EB["Embedded ActiveMQ"]
    end
    subgraph S["Standalone broker — separate processes"]
        direction LR
        SA["OrderService JVM"] -->|"TCP / broker protocol"| SB["ActiveMQ Broker JVM"]
        SC["BillingService JVM"] <-->|"TCP / broker protocol"| SB
    end
```

**Standalone does not mean on a different physical machine:** a broker is still standalone if it runs in a separate container or JVM on the same host as the application. **Embedded does not mean memory-only:** an embedded broker can still enable persistence, a journal, and TCP connections. These two concepts describe **deployment boundaries**, not data durability directly.

## 2. Architectural and Operational Comparison

| Criterion | Standalone broker | Embedded broker |
| --- | --- | --- |
| **Process** | Separate JVM/process | Shares JVM with the application |
| **Lifecycle** | Started/stopped/upgraded independently | Usually starts/stops with the application |
| **Failure boundary** | Application crash does not directly crash the broker | Application or JVM crash also stops the embedded broker |
| **Resources** | Dedicated heap, GC, threads, CPU, and limits | Competes for resources with business logic |
| **Connectivity** | Typically uses TCP and supported broker protocols | Can use in-VM; can also expose TCP |
| **Sharing** | Multiple applications connect to the same broker/cluster | By default, each JVM has its own broker and destinations |
| **Application scaling** | Apps can scale while keeping a shared broker | Adding app replicas can create separate brokers |
| **Persistence** | Can use journal/disk/replication | Can also use journal/disk if configured |
| **High availability (HA)** | Easier to organize a dedicated broker tier, though **HA must still be configured** | Tied to app lifecycle; HA is complex as app scales |
| **Deployment/upgrades** | Requires managing a separate service, config, and endpoint | Packaged inside the app; fewer separate running services |
| **Security** | Must secure listeners, TLS, auth, and JMS permissions over the network | In-VM narrows network surface; exposing TCP still requires security |
| **Observability/operations** | Centralized measurement of queues, consumers, DLQs, journals | Broker metrics and logs mixed inside app process |
| **Latency** | Incurs network connection overhead | In-VM can cut network cost, though it competes for CPU/GC |
| **Typical use cases** | Multiple services, production workloads, centrally managed broker | Tests, demos, desktop tools, or single-JVM standalone apps |

**Neither model automatically guarantees “zero message loss.”** For both, durability depends on delivery mode, acknowledgment/commit timing, journal, disk, data sync settings, replication/failover, and duplicate handling.

### Three Misconceptions to Avoid

1. **Embedded ≠ in-memory.** `persistent=false` is a configuration choice, not an inherent property of an embedded broker.
2. **Standalone ≠ highly available.** A single standalone broker is still a single point of failure without a recovery or HA plan.
3. **Same queue name ≠ same queue.** `orders.created` on broker A and `orders.created` on broker B are two independent destinations unless linking/clustering/federation is configured.

## 3. How Queues, Topics, and Routing Behave Across Both Models

### 3.1. One Shared Broker: Multiple Services Accessing One Destination

Suppose three `OrderWorker` replicas read queue `orders.created` on **one standalone broker**:

```mermaid
flowchart LR
    P["Order API"] --> Q[("Shared broker\nQueue: orders.created")]
    Q --> W1["Worker #1"]
    Q --> W2["Worker #2"]
    Q --> W3["Worker #3"]
```

Queues follow the competing consumers model: each message is delivered to **one consumer at a time** per dispatch policy. If processing fails before commit/ack succeeds, the message can be redelivered, so handlers must be idempotent. Scaling workers does not create extra independent queues because workers still point to the same broker/destination.

For **topics**, the broker delivers messages to subscriptions per publish/subscribe policies. Durable subscriptions, backlogs, and routing must be understood within the configured broker/cluster scope.

### 3.2. Each Replica Embeds a Broker: Destinations Split Apart

```mermaid
flowchart TB
    LB["Load balancer"]
    LB --> A["App replica A"]
    LB --> B["App replica B"]
    A --> QA[("Broker A\norders.created")]
    B --> QB[("Broker B\norders.created")]
```

Without explicitly configured federation/clustering/network connectors:

- A producer attached to replica A sends to broker A; a consumer connected only to broker B **cannot see** that message.
- Message backlogs, DLQs, durable subscriptions, and queue metrics differ between the two brokers.
- Rolling restarts or autoscaling cause the number of brokers and message placement to fluctuate with replica count.
- Having two brokers use the same queue name **does not create one shared queue**.

ActiveMQ Classic supports inter-broker networking (network of brokers), and Artemis supports clustering/federation depending on features and versions. However, this is **additional distributed-system configuration**, not something that happens automatically by instantiating an embedded broker. This lesson focuses on choosing the deployment model rather than deep routing algorithms for those topologies.

## 4. Practical Examples With ActiveMQ Classic

To illustrate the lifecycle, the examples use **ActiveMQ Classic 5.x** and traditional JMS. The POM version is an example for a 5.x line; in real projects, align broker/client versions via dependency management and check supported JDKs.

### 4.1. Embedding a Broker Inside the Same JVM

Maven dependencies:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>activemq-broker</artifactId>
        <version>5.19.12</version>
    </dependency>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>activemq-client</artifactId>
        <version>5.19.12</version>
    </dependency>
</dependencies>
```

Java example starting a broker with `BrokerService`, then having a producer and consumer connect over the **`vm://`** transport inside one JVM:

```java
import javax.jms.Connection;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.broker.BrokerService;

public class EmbeddedClassicDemo {
    public static void main(String[] args) throws Exception {
        BrokerService broker = new BrokerService();
        broker.setBrokerName("orders-local");
        broker.setPersistent(false); // Temporary in-memory data for demo only
        broker.setUseJmx(false);     // Minimize management overhead in demo

        broker.start();
        broker.waitUntilStarted();   // Ensure broker is ready before client

        try {
            ActiveMQConnectionFactory factory =
                    new ActiveMQConnectionFactory(
                            "vm://orders-local?create=false");

            Connection connection = factory.createConnection();
            try {
                connection.start();
                Session session = connection.createSession(
                        false, Session.AUTO_ACKNOWLEDGE);

                Queue queue = session.createQueue("demo.orders");
                MessageProducer producer = session.createProducer(queue);
                producer.send(session.createTextMessage("ORDER-1001"));

                MessageConsumer consumer = session.createConsumer(queue);
                Message message = consumer.receive(2000);

                if (message instanceof TextMessage) {
                    System.out.println(
                            "Received: " + ((TextMessage) message).getText());
                } else {
                    System.out.println("No text message received");
                }
            } finally {
                connection.close();
            }
        } finally {
            broker.stop();
            broker.waitUntilStopped();
        }
    }
}
```

Key observations:

- `broker.start()` and `broker.stop()` live **inside the application lifecycle**, needing no separate ActiveMQ service.
- URL `vm://orders-local?create=false` uses Classic **VM transport** to connect to the broker started in the **same JVM**; `create=false` prevents the client from auto-creating another broker on a typo.
- `broker.setPersistent(false)` intentionally keeps the demo simple: the backlog in this broker **does not survive restarts**. In real systems, persistence and separate storage can be enabled, though that still does not separate the broker from the app process.
- `Session.AUTO_ACKNOWLEDGE` keeps the example brief; production apps should evaluate transactions, acknowledgments, redelivery, and DLQs based on reliability needs.

**Important:** this demo uses Classic 5.x APIs and the `javax.jms` client. Do not pair Classic 5.x's transitional Jakarta client `activemq-client-jakarta` with an embedded Classic 5.x broker in the same JVM; that client is intended for remote brokers. When moving to Classic 6.x, re-verify JMS namespaces and artifacts by version rather than copying the illustrative POM as-is.

### 4.2. Same Application, With a Standalone Broker

In the external model, the Classic broker is started/managed by a separate process, such as an ActiveMQ service deployed in infrastructure. The application **no longer creates `BrokerService`**; it simply connects to the configured endpoint:

```java
import javax.jms.Connection;
import org.apache.activemq.ActiveMQConnectionFactory;

public class ExternalClassicConnection {
    public static void main(String[] args) throws Exception {
        String brokerUrl = System.getenv("BROKER_URL");
        if (brokerUrl == null || brokerUrl.isEmpty()) {
            throw new IllegalStateException("BROKER_URL is required");
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        Connection connection = factory.createConnection();
        try {
            connection.start();
            System.out.println("Connected to external broker");
            // Create JMS sessions/producers/consumers here.
        } finally {
            connection.close();
        }
    }
}
```

Example external configuration:

```text
BROKER_URL=tcp://broker.internal:61616
```

The architectural difference is that the application only holds a **client connection**. If `OrderService` restarts or redeploys, the broker can keep running, retain queues, and serve other apps. However, retaining messages across broker failures still depends on configured persistence/HA, and the application must still handle reconnection, timeouts, and readiness.

`broker.internal:61616` is purely an illustrative placeholder. Real deployments must configure hosts, listeners, protocols, authentication, TLS, ACLs, and network policies per environment.

## 5. ActiveMQ Artemis: Two Similar Deployment Options

Artemis likewise supports running inside a Java process or as a separate broker service. What changes primarily is the **server startup API and acceptor configuration**, not the concept of process boundaries.

### 5.1. Embedding Artemis With `EmbeddedActiveMQ`

The following illustrates an **embedded server** in Artemis with temporary settings. You need compatible dependencies for `artemis-server` and the Artemis client aligned by version; starting with Artemis 2.50.0, the primary Maven groupId is `org.apache.artemis`.

```java
import org.apache.activemq.artemis.core.config.Configuration;
import org.apache.activemq.artemis.core.config.impl.ConfigurationImpl;
import org.apache.activemq.artemis.core.server.embedded.EmbeddedActiveMQ;

public class EmbeddedArtemisDemo {
    public static void main(String[] args) throws Exception {
        Configuration config = new ConfigurationImpl();
        config.setPersistenceEnabled(false); // For demo/test only
        config.setSecurityEnabled(false);    // Never use when exposing over network
        config.addAcceptorConfiguration("in-vm", "vm://0");

        EmbeddedActiveMQ server = new EmbeddedActiveMQ();
        server.setConfiguration(config);
        server.start();

        try {
            // Code in the same JVM can use an Artemis client
            // with a compatible in-VM transport, e.g. "vm://0".
            // Run producer/consumer here.
            System.out.println("Embedded Artemis started");
        } finally {
            server.stop();
        }
    }
}
```

Explanation:

- `EmbeddedActiveMQ` manages the broker **inside the current Java process**.
- `vm://0` is Artemis's **in-VM transport** address for an internal broker example; it is not a TCP endpoint for another JVM.
- `setPersistenceEnabled(false)` and `setSecurityEnabled(false)` only keep the demo brief. When an embedded broker exposes TCP or handles critical data, configure persistence, users/roles, and listener protection properly.
- If other processes need to connect, embedded Artemis **can** configure a TCP acceptor; this does not turn it into a standalone broker, because the broker still dies with the application JVM.

The `artemis-server` module provides the broker. Client modules such as `artemis-jms-client` or `artemis-jakarta-client` serve the **producer/consumer** side; pick the client matching your application's JMS generation. Never confuse a client library with a standalone broker service.

### 5.2. Running Artemis as a Separate Service

The standard deployment path creates a **broker instance**, manages it via a process/container/service manager, and points clients to an appropriate TCP acceptor. For example, the two components can run in separate containers:

```text
orders-app (Java)
  |
  | tcp://artemis-broker:61616
  v
artemis-broker (separate JVM)
  |-- address/queue/topic routing
  |-- journal / paging / DLQ settings
  |-- security settings
  |-- monitoring / metrics
```

The application only needs the provider client, broker URL, and valid credentials/permissions. A standalone broker needs durable volume storage to preserve its journal across container replacements; relying on ephemeral container storage will not satisfy recovery requirements.

Configuring queues, addresses, routing types (`anycast` for competing consumers, `multicast` for publish/subscribe in Artemis's model), persistence, paging, and DLQs belongs to the **broker instance** configuration, separate from building and deploying the Java service.

## 6. Lifecycle and Failure Boundaries: Decision Points for Production

### 6.1. Startup and Shutdown

| Phase | Embedded | Standalone |
| --- | --- | --- |
| **Startup** | Start broker, wait until ready, then open producer/consumer | Broker is operated separately; app connects/retries when broker is ready |
| **Readiness** | App should not report ready while embedded broker or listeners are unready | App checks connectivity; broker has its own health check |
| **Shutdown** | Stop accepting new work, drain/commit or roll back, close clients, then stop broker | App drains/closes clients; broker does not need to stop |
| **Upgrades** | Updating the app typically restarts the broker | App deployments and broker upgrades can follow separate schedules |
| **Crash** | JVM crash loses both app and broker | App crash does not shut down broker directly, though connections drop |

For embedded brokers, startup order is part of the application:

```text
Start JVM
  -> Load broker configuration
  -> Start embedded broker
  -> Verify broker ready
  -> Start JMS consumers/producers
  -> Mark application ready

Shutdown:
  -> Stop accepting new work
  -> Drain/finish/rollback in-flight messages
  -> Close JMS connections
  -> Stop embedded broker
  -> Exit JVM
```

If message processing has not committed when the JVM is killed, the message can be redelivered **if state and data remain after broker recovery**; for an in-memory-only broker whose process died, you cannot assume messages survive. This is why *acknowledgment/transactions* must be distinguished from *durability*.

### 6.2. Same JVM Means Same Failure Domain

Suppose the application allocates too much memory, hits `OutOfMemoryError`, or gets killed by the OS. With an embedded broker, the broker disappears with the process: other connected services can lose their messaging endpoint, all in-memory queues vanish, and the journal only survives if durably configured on persistent storage across restarts.

With standalone, that failure merely disconnects the client app. The broker keeps running and holding backlogs for other apps. Still, unbounded backlog growth remains a disk/memory risk: paging/flow-control policies, quotas, and monitoring are required.

### 6.3. Persistence Does Not Depend on Broker Placement

Distinguish two independent variables:

| Deployment style | Persistence disabled | Persistence enabled |
| --- | --- | --- |
| Embedded | Fast for tests; queue data may be lost when JVM stops | Can have an on-disk journal, but shares JVM lifecycle |
| Standalone | Used for ephemeral environments if data loss is acceptable | Has durable journal; needs proper storage and backups |

A persistent message is only preserved according to the specific guarantees of the broker/journal/configuration. Do not claim “sending PERSISTENT is 100% safe”; evaluate transaction commits, fsync, replication, filesystem, disk failures, and failover policies.

## 7. Application Scaling, HA, and When a Dedicated Broker Is Needed

### Case A — Integration Tests or Local Developer Demos

A test uses an embedded broker to create a queue, send messages, assert outcomes, and stop the broker. This is fast, has low infrastructure overhead, and makes temporary test data easy to manage.

Drawback: in-VM tests do not exercise full TCP disconnects, TLS, authentication, network partitions, failover, disk latency, or broker clusters. Production systems using standalone brokers should also run **integration tests against a real broker in a separate process/container**.

### Case B — Single Offline Application

A desktop tool or single-instance Java service may use an embedded broker for internal work without managing a separate ActiveMQ service.

Consider restart lifecycles, journal backups, disk limits, and potential future multi-instance deployments. If external systems ever connect over the network, the embedded setup takes on the operational duties of a shared broker.

### Case C — Multiple Microservices or Multi-Replica Scaling

Suppose you have `Order API`, `Payment Worker`, and `Email Worker`, each with multiple replicas sharing order queues/topics. A standalone broker is usually preferable because:

- Broker count is decoupled from application replica count.
- Every service gets a clear endpoint and destination namespace.
- Producer/consumer permissions and shared backlog/DLQ monitoring are easier to manage.
- Broker and application capacity can scale independently.

**A standalone broker must still be designed for HA if high availability is required.** A single broker container can still go down on host failure. Classic and Artemis provide clustering/replication/failover mechanisms with different characteristics; choose a topology based on version and RPO/RTO needs. Placing two brokers side by side without linking and data synchronization does not create a safe cluster.

## 8. Security, Resources, and Observability

### 8.1. Security

**Standalone brokers** normally expose network listeners. Require client authentication, per-queue or per-address send/receive authorization, TLS over untrusted networks, ingress restrictions, secret management, and auditing. Never expose message broker ports directly to the public Internet just because a connectivity test worked.

An **embedded broker** using in-VM only has a smaller network surface, yet any code running in the same JVM can interact with the broker internally. If an embedded broker opens a TCP listener, you must apply the same network/auth/TLS controls as standalone. Never copy `setSecurityEnabled(false)` from demos into production.

### 8.2. CPU, Heap, and Disk

- **Embedded:** broker heap and GC can compete with application request handlers, schedulers, or batch jobs; backlog spikes can directly degrade business latency.
- **Standalone:** the broker has its own JVM/heap, thread pools, storage quotas, and restart policies, though capacity planning is still needed. If co-located on the same host, broker and app still compete for OS-level CPU, RAM, and disk.
- **Both:** monitor queue depth, message age, consumer count, enqueue/dequeue rates, redeliveries, DLQs, journal/disk usage, paging, threads/heap/GC, and connection failures.

In production, process isolation typically makes root-cause analysis and tuning more effective. However, never take latency or throughput numbers for granted; benchmark under **realistic workloads, persistence, and message sizes**.

### 8.3. Governance and Configuration

With standalone, broker config files, secrets, TLS certs, retention policies, and journals normally belong to the infrastructure tier; application deployments only need endpoints and credentials. With embedded, broker configuration ships with the application artifact or application config, so every deploy must preserve valid broker settings.

If an app uses an embedded broker as shared infrastructure for other services, redeploying the **host application** becomes a system-wide messaging outage. Operational boundaries should therefore be decided upfront, not merely because the API supports embedding.

## 9. How to Decide for a New System

Work through these questions in order:

1. **Do multiple applications or replicas need to share queues/topics?** If yes, prefer a standalone broker or a clearly managed broker topology.
2. **Must messages survive application restarts?** If yes, durable persistence is mandatory; separating the broker usually makes lifecycle and storage management cleaner.
3. **Do you need HA, zero-downtime app rollouts, or centralized backlog control?** A dedicated broker makes organizing these capabilities easier, though HA still requires design and testing.
4. **Is this solely for unit/integration tests, demos, or a single internal JVM with no shared messaging?** Embedded can cut operational overhead.
5. **Are you opening a TCP listener for other services?** If yes, embedded still needs full auth, TLS, access controls, metrics, and shutdown planning because it is acting as shared infrastructure.

| Context | Initial option to consider | Primary reason |
| --- | --- | --- |
| Java tests lasting seconds/minutes | Embedded, persistence off if durable data is unneeded | Fast setup and teardown |
| Single-instance offline Java tool | Embedded, consider storage if queues must persist | Simple packaging |
| Multiple services exchanging queues/topics | Standalone | Shared endpoint and independent operations |
| Service scaling from 1 to multiple replicas | Standalone | Avoid creating isolated brokers/queues per replica |
| Workloads needing HA, backups, ACLs, and strict monitoring | Standalone with appropriate HA setup | Isolate failure domains and control operations |
| Existing embedded broker depended on by external services | Consider extracting to standalone | App restarts should not cause shared broker downtime |

Not every embedded broker must migrate to standalone. If a broker serves strictly unshared internal processing and tying its lifecycle to the app is intentional, embedded remains a valid choice.

## 10. Direct Comparison Lab

**Goal:** observe lifecycle differences, not just measure milliseconds per message.

**Part 1 — Embedded Classic**

1. Run `EmbeddedClassicDemo` from Section 4.1; confirm receipt of `ORDER-1001`.
2. Enable lifecycle logging; observe the broker starting and stopping with the Java process.
3. Keep `setPersistent(false)`; create a backlog, stop the JVM, restart, and check whether data remains. Run only in a test environment.
4. Misspell the broker name in `vm://...?create=false`; observe the connection error to understand in-JVM transport.

**Part 2 — Standalone Broker**

1. Run a Classic broker in a separate process/container with an authorized TCP listener.
2. Set `BROKER_URL` to run `ExternalClassicConnection`; the app only connects.
3. Stop/restart the Java client and verify the broker keeps running and maintains sessions/destinations per configuration.
4. Stop/restart the broker and observe client timeouts/reconnects. Retry with a producer/consumer configured for appropriate retries and verify acknowledgments.

**Part 3 — Scaling Trap**

1. Simulate two app processes, each embedding a separate broker.
2. Create identically named queues in both; send messages to A and listen only on B's consumer.
3. Confirm B does not automatically receive messages from A; explain the difference between **destination name** and **the broker hosting that destination**.
4. Switch both producer and consumer to the same standalone broker and observe messages flowing across process boundaries.

**Self-check questions:**

- Can an embedded broker enable persistence? **Yes**; persistence is a separate configuration setting.
- Are two app replicas each embedding a broker with queue `orders.created` sharing one queue? **No**, unless a linking/cluster topology is configured.
- Is a standalone broker automatically HA? **No**; it requires designed topology, storage, and failover.
- When an app embedding a broker is killed, does the broker survive in another process? **No**, because they share the same JVM.
- With in-VM transport, can another JVM connect directly via `vm://`? **No**; cross-process connections require an appropriate network listener and protocol.
- Where should DLQ policies, security, and monitoring be configured? **On the broker actually handling the messages**, whether standalone or embedded.

## 11. Design Checklist Before Choosing a Model

- [ ] Clearly define whether the broker is a **single-JVM** resource or a **shared** service.
- [ ] List producers, consumers, replica counts, and shared queues/topics.
- [ ] Decide whether the broker is allowed to stop during application deployments.
- [ ] Define persistence, journal/volume location, backup/restore policies, and target durability.
- [ ] Define reconnect, ack/transaction, redelivery, and DLQ behavior.
- [ ] Size CPU, heap, GC, disk, queue depth limits, and metric collection.
- [ ] Configure authentication/authorization/TLS whenever the broker exposes a network endpoint.
- [ ] If HA is needed, design explicit failover/replication and run failure drills.
- [ ] Test process restarts, shutdowns with in-flight messages, and multi-replica scaling.

## References

- [Apache ActiveMQ Classic — Broker Configuration URI](https://activemq.apache.org/components/classic/documentation/broker-configuration-uri).
- [Apache ActiveMQ Classic — VM Transport Reference](https://activemq.apache.org/components/classic/documentation/vm-transport-reference).
- [Apache ActiveMQ Artemis — Embedding Apache ActiveMQ Artemis](https://artemis.apache.org/components/artemis/documentation/latest/embedding-activemq.html).
- [Apache ActiveMQ Artemis — Configuring the Broker](https://artemis.apache.org/components/artemis/documentation/latest/configuration-index.html).
- [Apache ActiveMQ Artemis — Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html).
