# Broker Selection Criteria for New Systems and Existing JMS Systems

> **Chapter:** Classic and Artemis  
> **Scope:** Apache ActiveMQ Classic, Apache Artemis, Java applications using JMS/Jakarta Messaging, queues/topics, routing, acknowledgment, transactions, redelivery, dead-letter queues (DLQ), security, and broker operations.

## 1. Problem Statement: Choosing by System Constraints

Suppose an e-commerce platform has two requirements:

- When a customer places an order, the `Order` service sends a command to queue `orders.process`; each order should be processed by only one worker at a time.
- Once an order is accepted, the `Order` service publishes an `orders.created` event to `Inventory`, `Billing`, and `Notification`; each service group must receive its own copy of the event.

Both **ActiveMQ Classic** and **Artemis** can implement asynchronous messaging, JMS queues/topics, persistent messages, consumption acknowledgments, and error-handling mechanisms. Key differences lie in **broker architecture**, **protocols and client behavior**, **relied-upon features**, and **deployment and operational costs**.

There are two distinct decision problems:

1. **Greenfield systems:** you can redesign destinations, set message standards, pick clients, and deploy HA/monitoring from scratch. Artemis is often a strong candidate to evaluate first thanks to its address-based routing architecture, journal, and multi-protocol support. Even so, meeting requirements must still be proven via testing.
2. **Existing JMS systems in production:** applications, message contracts, client libraries, broker policies, and queued data already exist. The right decision might be **keeping Classic**, **upgrading Classic**, **putting new apps on Artemis**, or **migrating incrementally**. Compatibility costs and migration risks can outweigh expected technical benefits.

**Rule of thumb:** do not choose a broker based on absolute claims such as "Artemis is always faster" or "having OpenWire means 100% compatibility." Define **mandatory requirements**, measure under realistic workloads, and plan a fallback path if the change fails.

## 2. Properly Understanding ActiveMQ Classic and Artemis

| Aspect | ActiveMQ Classic | Apache Artemis | What to Evaluate |
|---|---|---|---|
| Architecture | Long-standing broker with direct JMS destination model; commonly uses KahaDB for persistence | Broker using **address + queue + routing type**; dedicated journal and paging mechanisms | Configuration, admin tools, and behavior under backlog growth will change |
| JMS | Fits traditional JMS 1.1 ecosystem; newer lines offer partial JMS 2.0/Jakarta Messaging support | Provides JMS 2.0 (`javax.jms`) and Jakarta Messaging 3.x (`jakarta.jms`) clients depending on artifact/version | Check actual APIs used and application namespaces |
| Protocols | OpenWire, AMQP, MQTT, STOMP, and corresponding transports | Core, OpenWire, AMQP 1.0, MQTT, STOMP | Must test exact **client + protocol + version** |
| Queues/topics | Defined via JMS destinations; supports virtual destinations, virtual topics, network of brokers | JMS queues typically map to **anycast**; JMS topics to **multicast** with subscription queues | Must accurately map durable subscriptions, selectors, and virtual topics |
| Storage | KahaDB and other options depending on configuration/version | Dedicated journal/paging; configurable storage options | Cannot copy a KahaDB directory directly into Artemis |
| HA and broker linking | Master/slave modes, network of brokers, failover transport depending on version | Clustering, federation, HA via replication/shared store, and client failover | Must test node, network, and storage failures under actual topology |
| Extensibility | Tooling, plugins, and integration patterns familiar to many legacy setups | Multi-protocol routing, address settings, and dedicated distribution/dispatch mechanisms | Do not infer throughput/latency from product name alone |
| Migration | Fewest changes if applications depend on Classic features | Has OpenWire adapter and migration guides, but not 1:1 drop-in replacement for every Classic feature | Build a complete dependency inventory before switching brokers |

**Version note:** Apache Artemis has become an independent Apache project. For Artemis artifacts starting at **2.50.0**, the Maven `groupId` moved to `org.apache.artemis` (older coordinates use relocation during the transition). Therefore, when reading older Maven examples using `org.apache.activemq`, consult documentation for the **exact version** rather than copying dependencies verbatim.

### 2.1. JMS API, Client Library, and Wire Protocol Are Three Separate Layers

`JMS` is the **application-side API/contract in Java**. Applications need a vendor-supplied `ConnectionFactory` to implement that API. `OpenWire`, `AMQP`, or `Core` are the **network wire protocols** between client and broker.

For instance, the same application using JMS operations like `createProducer`, `send`, `receive`, and `commit`:

- Traditional Classic clients typically connect over **OpenWire**.
- Native Artemis JMS clients typically connect over **Artemis Core**.
- A Classic client speaking OpenWire **can** connect to Artemis's OpenWire acceptor.

That last point **does not mean** every Classic-specific setting and behavior works identically. Specifically audit `ActiveMQ.*` headers, advisory messages, virtual topics, destination policies, prefetch, scheduled delivery, selectors, and plugins.

Furthermore, `javax.jms` and `jakarta.jms` are **two distinct compile-time namespaces**. Broker support for OpenWire does not fix imports or dependencies inside application code. When upgrading Spring/Jakarta EE, pick the matching client artifact, inspect the classpath, and test the JMS 2.0/3.x APIs actually invoked.

## 3. Decision Criteria That Must Be Verified

### 3.1. Compatibility with Existing Applications, Protocols, and Features

Before evaluating an alternative broker, build a **dependency inventory** per application:

| Survey Question | Examples to Record | Risk If Missed |
|---|---|---|
| Which client is used? | `activemq-client` 5.x, Artemis JMS client, Spring JMS, Camel, .NET/NMS apps | API/protocol mismatch or differing reconnect behaviors |
| Which JMS namespace? | `javax.jms` or `jakarta.jms` | Build failures, `ClassNotFoundException`, `ClassCastException` |
| Which destinations? | Queues, topics, durable/shared subscriptions, temporary queues, virtual topics | Misrouting, lost event copies, duplicate consumption |
| Broker-specific features? | `VirtualTopic.*`, `Consumer.*.VirtualTopic.*`, advisories, composite destinations, plugins | App runs but executes incorrect business logic |
| Acknowledgment/transaction mode? | `AUTO_ACKNOWLEDGE`, `CLIENT_ACKNOWLEDGE`, `SESSION_TRANSACTED`, XA | Lost or duplicated tasks on exceptions/crashes |
| Message properties? | `JMSCorrelationID`, `JMSReplyTo`, `JMSPriority`, `JMSExpiration`, custom properties | Broken request/reply, selectors, or TTL |
| Operational practices? | JMX scripts, web console, broker XML configs, DLQ redrive tools | Existing runbooks become unusable |
| Existing backlog data? | Queue backlogs, offline durable subscribers, DLQs, scheduled messages | Messages dropped during cutover |

Classify every item as:

- **Mandatory:** non-compatibility disqualifies the option, e.g., must preserve unconsumed durable messages.
- **Adaptable:** willing to adjust destination names, wildcard configs, or client libraries.
- **Optional:** improvements deferred until after cutover.

**Special case — virtual topics:** Classic commonly has producers send to `VirtualTopic.Orders` and consumers read `Consumer.Billing.VirtualTopic.Orders`. Artemis binds queues to multicast addresses and supports **FQQN** (`address::queue`) or translation options on the OpenWire acceptor. Test this with real queue names, selectors, and subscriptions; do not assume automatic compatibility.

### 3.2. Destinations and Routing: Queues/Topics Must Preserve Semantics

In JMS:

- **Queue (point-to-point):** one message is delivered to one of the queue's competing consumers at a time. On processing failure, it may be redelivered.
- **Topic (publish/subscribe):** each eligible subscription receives its own copy. Durable subscriptions retain matching messages while a subscriber is temporarily offline, per subscription contract conditions.

In Artemis, the corresponding mechanisms are:

| Purpose | Artemis Routing Type | Behavior |
|---|---|---|
| Distribute work across a worker pool | `ANYCAST` | Message is routed to one matching queue; consumers on that queue compete |
| Broadcast events to multiple service groups | `MULTICAST` | Message is routed to all subscription queues bound to the same address |
| Single message needing both work processing and event broadcast | Design explicit addresses/queues/producers or routing | Do not assume mixed configurations automatically mimic Classic queues/topics |

Example inside `<addresses>` in Artemis `broker.xml`:

```xml
<addresses>
  <!-- Order processing commands: workers compete on the same queue -->
  <address name="orders.process">
    <anycast>
      <queue name="orders.process"/>
    </anycast>
  </address>

  <!-- Order events: subscriptions receive independent copies -->
  <address name="orders.created">
    <multicast/>
  </address>
</addresses>
```

With `orders.created`, subscription queues can be created when consumers subscribe; **a topic with no matching subscription does not mean messages are saved for later replay**. Distinguish durable from non-durable subscribers and test offline states.

For applications spanning multiple protocols (JMS + AMQP or MQTT), check address mapping rules, destination names, routing types, headers/bodies, and permissions for each protocol. Do not assume a JMS topic and an MQTT topic of the same name share identical semantics.

### 3.3. Message Processing Guarantees: Acknowledgment, Transactions, Redelivery, DLQ

A "successfully sent" message answers only part of the question. Clearly define **when a message is considered received, processed, and eligible for redelivery**.

| Mechanism | What to Test on Both Brokers |
|---|---|
| `PERSISTENT` | When the broker acknowledges send; whether messages survive restarts/crashes under configured storage sync |
| `AUTO_ACKNOWLEDGE` | When a listener throws an error, whether the framework and session redeliver as expected |
| `CLIENT_ACKNOWLEDGE` | Session-wide ack scope and recovery when multiple messages are delivered |
| `SESSION_TRANSACTED` | `commit()` confirms receive/send; `rollback()` makes messages eligible for redelivery |
| XA/JTA | Commit timing, in-doubt transaction handling, coordinator/recovery after failure |
| Redelivery/backoff | Attempt count, wait delay, message ordering, and tight-retry-loop risk |
| DLQ | Target address/queue for failed messages, original headers, inspection, and controlled redrive |
| TTL/expiry | Where expired messages go; whether an expiry queue and monitoring exist |
| Message groups/ordering | Ordering by `JMSXGroupID`/group key across multiple consumers or failover |

A safe processing pattern for order commands is:

```mermaid
flowchart TD
    A[Producer sends orderId] --> B[Queue orders.process]
    B --> C[Consumer receives message]
    C --> D{Business processing succeeds?}
    D -->|Yes| E[Commit JMS session]
    D -->|Transient error| F[Rollback and delayed redelivery]
    F --> C
    D -->|Repeated errors past limit| G[DLQ and alert]
```

**Do not equate broker transactions with database transactions.** If a consumer commits to the database and crashes before `session.commit()`, the broker can redeliver the message. To avoid issuing two invoices or deducting inventory twice:

- Attach `eventId` or `orderId` as an **idempotency key** and enforce uniqueness or a processed marker in the database.
- When emitting messages alongside database updates, consider a **transactional outbox**.
- Use XA only if your infrastructure, framework, coordinator, and recovery procedures fully support it; weigh operational overhead.
- Never promise "end-to-end exactly-once" simply by choosing a broker or enabling `PERSISTENT`.

### 3.4. Latency, Throughput, and Backlog Load

Quantify at least these characteristics:

- **Load:** average and peak messages/second, producer/consumer counts, queue/topic/subscription counts.
- **Payload:** P50/P95/P99 size, maximum message size, body type (text/bytes/object).
- **SLA:** publish-to-consume P95/P99 latency, business processing time, recovery time.
- **Backlog:** hours consumers might be offline; required catch-up rate when consumers return.
- **Durability:** persistent vs. non-persistent; transactions, XA, or publisher confirms/commits.
- **Topology:** single node, multi-node, cross-site, network RTT, CPU/RAM/disk.

A local benchmark with 200-byte, non-persistent, non-transacted messages **does not represent** real load with 100 KB persistent messages, TLS, 10 durable subscriptions, and a slow consumer database.

Artemis uses a journal/paging and throttles producers via `address-full-policy`; Classic uses KahaDB/cursors and its own producer flow control. Test **disk I/O, paging capacity, backlog drain time, and backpressure behavior** rather than comparing only peak throughput on an empty queue.

### 3.5. HA, Failover, and Data Preservation

Mandatory questions:

1. If the broker or container is killed immediately after a producer receives send confirmation, does the message survive?
2. Does a node failure right as a consumer prepares to commit cause lost, duplicated, or stuck messages?
3. On network loss, how quickly do clients detect failure and reconnect?
4. Can split-brain cause two nodes to act as primary simultaneously? How does the topology prevent it?
5. If storage fills up or slows down, does the broker block producers, return errors, or exceed limits?
6. Upon full cluster restart, how are data and durable subscription metadata recovered?

Both Classic and Artemis provide HA/clustering options, but **configurations cannot be copied directly between them**. Classic's `network of brokers` is not a 1:1 match for Artemis clustering/federation; OpenWire `failover:(...)` does not make every reconnect or in-flight transaction recovery automatically safe. Rehearse the exact **broker + client + transaction + topology** combination intended for production.

### 3.6. Security and Operational Requirements

An option is viable only if operations can sustain:

- TLS/mTLS for client-broker traffic; hostname verification, certificate rotation, and compliant protocols/ciphers.
- Authentication and **send/consume/create/delete** authorization per queue/address; restrict auto-creation of destinations.
- Separate accounts per application; never share admin credentials.
- Secret management, security patching, SBOM/dependencies, and supported Java versions.
- Metrics, audit logs, tracing/correlation, backup/restore, recovery drills, and stuck-queue runbooks.
- Console/JMX/management API access control; remember MBean names, APIs, and admin UIs differ between Classic and Artemis.

Key metrics to monitor: `message-count`/queue depth, oldest message age, enqueue/dequeue rates, consumer count, in-flight/unacknowledged count, redelivery count, DLQ depth, expirations, paging, journal/disk usage, blocked/rejected sends, reconnects, and end-to-end latency. **A queue depth of 0 does not prove the system is healthy:** messages may be absent because producers are failing.

## 4. Weighted Selection Matrix

First eliminate options failing **mandatory** constraints (e.g., inability to preserve existing backlogs or regulatory compliance). Score remaining candidates from **1 to 5** per criterion, where 5 indicates the strongest fit backed by POC evidence. Weights below are starting points for discussion and can be tailored to your organization:

| Criterion | Weight: New System | Weight: Existing JMS System |
|---|---:|---:|
| Client, protocol, and feature compatibility | 15% | 30% |
| Delivery semantics and data integrity | 20% | 20% |
| HA, operational effort, migration/risk | 20% | 20% |
| Performance and growth headroom | 15% | 10% |
| Security, compliance, and upgrades | 15% | 10% |
| Long-term architectural fit | 15% | 10% |
| **Total** | **100%** | **100%** |

Formula:

```text
Score = sum (criterion_weight × criterion_score / 5)
Example: 15% × 4/5 + 20% × 5/5 + ... = percentage score.
```

Score only from concrete evidence such as POC logs, benchmarks with attached configurations, failover drill results, API compatibility lists, and migration cost estimates. Do not score Artemis higher merely because it is newer, nor Classic higher merely out of team familiarity.

### 4.1. Situational Decision Guidance

| Scenario | Candidate to Evaluate First | What Must Be Confirmed |
|---|---|---|
| New project, Java/JMS, needs queues + topics and multiple protocols | Try **Artemis** as primary candidate | Client/API, routing, security, HA, and POC meeting SLA |
| Stable Classic system heavily reliant on plugins, virtual topics, advisories, JMX scripts | **Maintain/upgrade Classic** short term; run separate migration evaluation | Version remains supported and meets security/ops requirements |
| Classic system constrained by backlogs, HA, or new architectural needs | Run an **Artemis POC** and compare total switching cost | Proven correct behavior and zero message loss |
| Many legacy OpenWire apps needing broker replacement with minimal client code changes | Test Artemis **OpenWire acceptor** | Every Classic-specific feature and failover behavior must be tested |
| Upgrading Spring/Jakarta EE | Evaluate **JMS/Jakarta namespaces** and client artifacts first | No mixing `javax.jms`/`jakarta.jms`; check JMS 2.0/3.x features |
| Active queues holding unconsumed data | Build a **data and rollback plan** before cutover | Reconcile message counts, durable subscriptions, DLQ, and replay |

## 5. Practice: Writing Producer/Consumer to Test JMS Compatibility

The sample below uses **`javax.jms`-style JMS** with operations present in JMS 1.1, allowing its core logic to be tested with compatible clients for both Classic and Artemis. Pick the dependency matching your broker version and namespace; if using `jakarta.jms`, change the imports and select the Jakarta artifact.

### 5.1. Creating `ConnectionFactory` by Provider

With the **traditional Classic client**:

```java
import javax.jms.ConnectionFactory;

ConnectionFactory cf =
    new org.apache.activemq.ActiveMQConnectionFactory(
        "tcp://localhost:61616"
    );
```

With the **Artemis Core JMS client**:

```java
import javax.jms.ConnectionFactory;

ConnectionFactory cf =
    new org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory(
        "tcp://localhost:61616"
    );
```

When **keeping the Classic client while connecting to Artemis**, the application-side `ConnectionFactory` remains Classic; the target broker must enable an **OpenWire acceptor**. This helps explore low-code-change migration paths. Port `61616` is just a common example; verify your running broker's configuration.

Example Maven dependency for Artemis using `javax.jms`:

```xml
<dependency>
  <groupId>org.apache.artemis</groupId>
  <artifactId>artemis-jms-client</artifactId>
  <version>2.57.0</version>
</dependency>
```

For `jakarta.jms`, choose `artemis-jakarta-client` and change imports to `jakarta.jms.*`. **Never mix namespaces into the same `ConnectionFactory`**. The version above illustrates modern coordinates; in real projects, pin a version tested by your organization and check release notes.

### 5.2. Producer: Sending Persistent Messages in a JMS Transaction

```java
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

public final class OrderProducer {
    public static void send(ConnectionFactory factory, String orderId)
            throws JMSException {
        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("orders.process");
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                    TextMessage message =
                            session.createTextMessage("{\"orderId\":\"" + orderId + "\"}");
                    message.setStringProperty("eventId", "order:" + orderId);
                    producer.send(message);
                    session.commit();
                } catch (JMSException | RuntimeException e) {
                    session.rollback();
                    throw e;
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

In production, use a JSON serializer instead of string concatenation. `session.commit()` marks the JMS transaction boundary; verify how send/commit timeouts report final status and provide duplicate prevention.

### 5.3. Consumer: Commit After Processing, Rollback on Failure

```java
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

public final class OrderConsumer {
    public static void consumeOne(ConnectionFactory factory)
            throws JMSException {
        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("orders.process");
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    connection.start();
                    Message message = consumer.receive(5_000);
                    if (message == null) {
                        return;
                    }
                    try {
                        if (!(message instanceof TextMessage)) {
                            throw new IllegalArgumentException("Unsupported body");
                        }
                        String eventId = message.getStringProperty("eventId");
                        String payload = ((TextMessage) message).getText();

                        // In production: idempotent processing by eventId in the database.
                        System.out.println(eventId + " => " + payload);

                        session.commit();
                    } catch (JMSException | RuntimeException e) {
                        session.rollback(); // broker may redeliver
                        throw e;
                    }
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

Suggested experiments:

1. Send 100 messages from the producer; consume them all and reconcile **100 unique `eventId` values**.
2. Deliberately throw an exception on one message and observe rollback, delay, `JMSRedelivered`/`JMSXDeliveryCount`, and DLQ.
3. Kill the consumer after a database write but before `session.commit()`, verifying business logic does not execute twice upon redelivery.
4. Restart the broker while persistent messages sit in the queue; verify the backlog survives.
5. Repeat the same test suite for Classic client → Classic, Classic client → Artemis/OpenWire, and Artemis JMS → Artemis (if among your candidates).

**Key point:** message state during a timeout or connection loss can be ambiguous on the client side. Design idempotent producer/consumer retries rather than assuming "no response means the broker did not persist it."

## 6. Example DLQ and Backpressure Policy on Artemis

The following is an **illustrative configuration snippet** placed inside the corresponding sections of Artemis `broker.xml` (not a complete file):

```xml
<address-settings>
  <address-setting match="orders.#">
    <dead-letter-address>DLQ</dead-letter-address>
    <redelivery-delay>2000</redelivery-delay>
    <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
    <max-redelivery-delay>30000</max-redelivery-delay>
    <max-delivery-attempts>5</max-delivery-attempts>

    <max-size-bytes>104857600</max-size-bytes>
    <address-full-policy>PAGE</address-full-policy>
  </address-setting>
</address-settings>

<addresses>
  <address name="orders.process">
    <anycast>
      <queue name="orders.process"/>
    </anycast>
  </address>

  <address name="DLQ">
    <anycast>
      <queue name="DLQ"/>
    </anycast>
  </address>
</addresses>
```

Meaning:

- When processing fails, the broker can redeliver with an exponentially increasing delay up to a cap.
- After exceeding the configured failure threshold, the message moves to **dead-letter address** `DLQ` for investigation.
- When in-memory messages for the address hit the limit, `PAGE` switches to disk paging. Plan **disk capacity** and backlog limits; paging is not infinite storage.
- The DLQ must have a dedicated consumer/investigation runbook. Redrive only after fixing the root cause, preserving `eventId` to avoid duplicate side effects.

In Classic, equivalent concepts typically live in **destination policies/redelivery policies/DLQ strategies**, with different property names and locations. Do not copy Artemis XML blocks into Classic.

## 7. POC Evaluation Process with Acceptance Criteria

A good POC goes beyond "Hello World." It uses **message schemas, subscription counts, transaction modes, persistence settings, client versions, and infrastructure environments** close to production.

### 7.1. Minimum Test Suite

| Test Category | How to Execute | Illustrative Acceptance Criteria |
|---|---|---|
| Routing | Send 1,000 events to a topic with 3 durable subscriptions | Each subscription receives all matching messages; no cross-group leakage |
| Competing queue | 4 consumers reading one queue of 1,000 commands | Total succeeded commands = 1,000; no duplicate side effects |
| Backlog | Stop consumers, build backlog for 30 minutes, restart them | Broker does not run out of disk/RAM; backlog drains within target window |
| Retry/DLQ | Feed a deterministically failing message | Attempt count matches policy; moves to DLQ; traceable metadata preserved |
| Broker restart | Restart/kill broker with persistent messages present | Messages recover per stated durability SLA |
| Failover | Kill primary, sever network, bring primary back | Measured RTO/RPO; zero message loss beyond acceptable bounds |
| Security | Have producer account read queue, consumer create/delete queue | All unauthorized operations are denied |
| Compatibility | Run legacy consumers, durable subscriptions, selectors, virtual topics, request/reply | Passes 100% of mandatory application cases |
| Performance | Measure throughput and P95/P99 latency at normal, peak, and overload | Meets business SLOs with growth headroom |

Numbers like `1,000` messages or `30 minutes` are **illustrative test inputs**, not Apache standards. Substitute real system measurements. Most importantly: verify **business correctness** first, then compare performance.

### 7.2. Recording Auditable Results

```text
Broker / version:
JDK / client artifact / JMS namespace / wire protocol:
Topology (nodes, HA, storage, network):
Workload (rate, payload, persistent, subscribers, transactions):
Metrics (throughput, P95/P99 latency, disk, CPU, RAM, DLQ):
Fault injected:
Observed duplicate / loss / redelivery / reconnect:
Pass/Fail:
Evidence (dashboards, logs, test output):
```

For legacy JMS migrations, also include **code and operational change cost**: number of apps modified, destination mappings, rewritten monitoring tools, cutover window, and rollback procedure.

## 8. Classic-to-Artemis Migration Plan When Needed

Do not migrate brokers in a single step by merely swapping connection URLs. Follow gated stages:

1. **Inventory:** export producers/consumers, queues/topics, durable subscriptions, virtual topics, selectors, DLQs, existing backlog, SSL config, plugins, broker networks, and operational scripts.
2. **Design mapping:** map Classic destinations to Artemis addresses/queues/routing; test `VirtualTopic`, FQQN, durable subscriptions, temporary reply queues, and custom headers.
3. **Choose client strategy:** keep OpenWire initially or transition gradually to the Artemis JMS/Jakarta client. Lock down exact artifact/JDK/framework support.
4. **Design HA and security:** configure broker instances, journal, paging, replication/shared storage if used, certificates, roles, and monitoring; build a staging environment.
5. **Handle in-broker data:** plan draining, export/import, or application-level bridging. **Classic's KahaDB and Artemis's journal cannot be swapped by copying directories.** Apache provides `activemq-cli-tools` supporting XML-based export/import for applicable cases; still test on a copy and reconcile messages.
6. **Controlled cutover:** throttle/pause producers per plan, establish a message watermark, switch subscribers, open producers on the new broker; reconcile counts, message/event IDs, DLQ, and consumer lag.
7. **Post-cutover monitoring:** compare SLAs, reconnect errors, duplicates, backlog, and oldest message age; maintain incident readiness and rollback readiness for a pre-agreed window.
8. **Rollback:** specify how data created in Artemis will be handled if reverting to Classic. Avoid letting **both brokers act as sources of truth concurrently** without a deduplication and reconciliation strategy.

**Common migration traps:**

- **OpenWire protocol compatibility does not equal full Classic feature parity.** Destination names, advisories, virtual topics, and properties must be tested specifically.
- **Durable subscriptions cannot be inferred from topic names alone.** Preserve `clientID`, subscription names, and corresponding backlog state.
- **Bridging or running two brokers in parallel can produce duplicates.** Design business-level idempotency, watermarks, and reconciliation.
- **Failover can cause resend/redelivery.** Do not treat callback counts as proof of once-only processing.
- **Prefetch, producer flow control, and paging parameters differ.** Start from operational targets, measure, and tune.
- **JMS `ObjectMessage` depends on Java serialization and classpaths.** Prefer explicit data contracts like JSON/Avro/Protobuf whenever refactoring is feasible.

## 9. Three Decision Scenarios

### Scenario A — New Order Processing and Notification System

The platform needs one order-processing queue and one event topic for three independent services. Infrastructure has no Classic constraints. The team is ready to manage metrics, DLQs, TLS, and failover.

**Recommendation:** start an Artemis POC with `orders.process` (anycast) and `orders.created` (multicast), using JSON messages, `eventId`, and idempotent consumers. Finalize only after gathering evidence on durable subscriptions, backlog handling, P95/P99 latency, and failover.

### Scenario B — Stable Classic System with Many Legacy Integrations

The system has numerous applications using Classic 5.x/OpenWire, `VirtualTopic.*`, consumers tied to `Consumer.*` names, Classic JMX monitoring, and no cutover window. Current SLAs are met.

**Recommendation:** prioritize upgrading to a supported Classic release, managing patches, tuning configuration, and building an inventory. Trial Artemis on a low-risk stream; migrate only when justified by clear operational, security, scale, or roadmap reasons and after proving compatibility.

### Scenario C — Existing JMS System Suffering Frequent Backlog Congestion

Traffic has surged; the broker frequently hits memory limits, some consumers run slowly, and retries trigger message storms. Swapping brokers alone may **not fix the root cause** if consumers or the database are the bottleneck.

**Recommendation:** first measure consumer processing time, database saturation, queue depth, redelivery rates, and payload sizes. Benchmark the exact workload on tuned Classic vs. Artemis; compare backpressure/paging behavior, backlog drain time, and HA cost. Decide based on total cost and measured results.

## 10. Pre-Approval Architecture Checklist

- [ ] Clearly documented queues, topics, durable subscriptions, routing, and message contracts.
- [ ] Verified clients, `javax.jms`/`jakarta.jms`, Java/framework versions, wire protocols, and dependencies.
- [ ] Listed and tested all Classic-specific features currently in use.
- [ ] Defined delivery guarantees, retries, DLQ, idempotency, and transaction boundaries.
- [ ] Obtained **persistent + TLS + backlog + transaction** benchmark results reflecting production.
- [ ] Rehearsed broker failures, network partitions, reconnects, disk full, and recovery.
- [ ] Verified security, observability, backup/restore, runbooks, and administrative access controls.
- [ ] For migrations, prepared mapping, backlog handling, message reconciliation, and a viable rollback plan.
- [ ] Documented assumptions, POC evidence, disqualifying criteria, owners, and review dates in the decision record.

**Practical conclusion:** for greenfield systems, Artemis is a strong first candidate due to its address/routing model and protocol ecosystem; for existing JMS systems, **compatibility risk and existing backlogs** usually carry the highest weight. Select a broker only with evidence that it meets your system's delivery semantics, SLAs, and operational capabilities.

## 11. Official Reference Documentation

1. [Apache Artemis — Core Architecture](https://artemis.apache.org/components/artemis/documentation/latest/architecture.html): architecture, Core API, JMS/Jakarta Messaging, and protocols.
2. [Apache Artemis — Migration Guide](https://artemis.apache.org/components/artemis/migration-documentation/): Classic/Artemis differences, mappings, and migration planning.
3. [Apache Artemis — Key Differences](https://artemis.apache.org/components/artemis/migration-documentation/key-differences.html): KahaDB, journal/paging, and address/routing.
4. [Apache Artemis — OpenWire](https://artemis.apache.org/components/artemis/documentation/latest/openwire.html): Classic clients connecting to Artemis and virtual topic translation.
5. [Apache Artemis — Virtual Topics Migration](https://artemis.apache.org/components/artemis/migration-documentation/VirtualTopics.html): FQQN and shared subscriptions.
6. [Apache Artemis — Message Store Migration](https://artemis.apache.org/components/artemis/migration-documentation/message-store.html): exporting/importing KahaDB data.
7. [Apache Artemis — Redelivery and DLQ](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): delays, attempt counts, and dead-letter addresses.
8. [Apache Artemis — Client Classpath](https://artemis.apache.org/components/artemis/documentation/latest/client-classpath): JMS and Jakarta Maven artifacts.
9. [Apache Artemis — Maven groupId Migration](https://artemis.apache.org/artemis-tlp-groupid-migration): artifact groupId change starting at 2.50.0.
10. [ActiveMQ Classic — Features Overview](https://activemq.apache.org/components/classic/documentation/features-overview), [JMS 2.0/Jakarta Support](https://activemq.apache.org/components/classic/documentation/jms2): Classic capabilities and limitations by version.

> **Remember:** configuration syntax, client artifacts, and default behaviors can change across versions. Every example in this lesson must be verified on your chosen version before applying to production.
