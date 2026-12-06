# Evaluating Classic Upgrade vs. Migrating from Classic to Artemis

> **Chapter:** Broker Migration  
> **Scope:** Evaluating an in-place/version upgrade of Apache ActiveMQ Classic within the same product family versus planning a broker migration from Classic 5.x to ActiveMQ Artemis. Focuses on selection criteria, client/protocol compatibility, destination mapping, data migration, cutover, and rollback. Module context includes queues, topics, routing, JMS, producers/consumers, transactions, redelivery, DLQs, security, and operations.

## 1. Two Different Decisions: Upgrade or Migration?

**Upgrading Classic** moves a running broker to a newer Classic release. The broker remains within the same product family and generally keeps the existing persistence adapter and destination model; however, release-specific changes, Java runtime, dependencies, configuration, and store compatibility must be addressed.

**Migrating to Artemis** replaces the broker with a product that has a different architecture, message store, addressing model, and operational model. Artemis can accept OpenWire connections from many ActiveMQ Classic JMS clients, but that only solves part of wire-protocol compatibility. It does not turn KahaDB into an Artemis journal, nor does it automatically translate all Classic configurations or semantics.

| Criterion | Upgrading Classic | Migrating Classic → Artemis |
|---|---|---|
| Goal | Continue running Classic on a newer release | Move broker workloads to Artemis |
| Broker runtime | Older Classic → Newer Classic | Classic → Artemis |
| Message store | Follow per-version upgrade guides and active adapter rules | Different store; requires export/import or relay |
| Clients | Typically fewer changes, still requires testing | Can keep OpenWire initially, then change client/protocol later |
| Destination/config | Keep Classic model, update per release | Map queues/topics to addresses, routing types, and queues |
| Primary risks | Breaking changes, plugin/JVM/store upgrades | Semantic mismatch, data transfer, cutover, and client compatibility |
| Rollback | Restore snapshot compatible with the older Classic version | Point endpoints back to Classic and reconcile post-cutover events |
| Testing | Upgrade clone, regression, and load tests | Contract tests, reconciliation, load tests, cutover/rollback drills |

### 1.1. When Should You Only Upgrade Classic?

Upgrading within the same product family usually makes sense when:

- Applications rely heavily on Classic-specific features, plugins, or tooling not yet verified on Artemis.
- The transition window is tight, yet security fixes or bug fixes from a newer Classic release are needed.
- The current persistence adapter, topology, and operational processes still meet requirements.
- Clients use older APIs or dependencies that cannot be changed concurrently.
- There is not yet time to test topic mapping, durable subscriptions, virtual topics, selectors, transactions, and operational tooling.

Upgrades still require clone testing. Do not assume every Classic version can open the same store bidirectionally. Once a newer broker writes to the store, the ability for an older binary to reopen it must be verified per version; reliable rollback usually means restoring a pre-upgrade snapshot rather than swapping the executable back and opening a modified store.

### 1.2. When Should You Migrate to Artemis?

Migration is worth considering when:

- You need the address/routing architecture and unified multi-protocol support.
- You want Artemis clustering/federation/HA tailored to new requirements.
- You want to modernize clients, adopt Jakarta Messaging APIs, or standardize on AMQP 1.0.
- The cost of maintaining Classic-specific extensions exceeds migration cost.
- You have capacity to inventory semantics, migrate data, run compatibility tests, and rehearse cutover.

Do not choose Artemis solely based on default benchmarks. Throughput depends on message size, persistence, batching, acknowledgment, paging, producer rate, consumer concurrency, disk, and network. Benchmark on a representative workload.

## 2. Assessing Current State Before Choosing a Path

Build an inventory that can be cross-checked between source and target brokers. The inventory becomes the input for the test plan, mapping, and cutover checklist.

### 2.1. Broker, Runtime, and Dependencies

| Group | What to Record | Why It Matters |
|---|---|---|
| Broker | Classic version, `brokerName`, uptime, topology | Determines upgrade path and cutover boundaries |
| Runtime | Java version, JVM options, GC, heap, OS/container | Broker versions have different runtime requirements |
| Persistence | KahaDB, mKahaDB, JDBC, store path, disk | Determines backup and data migration strategy |
| Plugins | Broker plugins, interceptors, authentication modules | May lack equivalents or have different APIs |
| Transport | OpenWire, AMQP, STOMP, MQTT, SSL/TLS, VM | Identifies which clients require changes |
| Topology | Network connectors, discovery, bridges, HA, shared store | Avoids lost routes or routing loops |
| Security | Users, roles, ACLs, LDAP/JAAS, certificates | Prevents accidentally widening permissions on target |
| Operations | JMX, metrics, alerts, logs, backups, runbooks | Ensures target can be operated safely |

Record configuration after resolving environment variables, system properties, secret references, and included files. Reading only XML in source control can miss values injected at deploy time.

### 2.2. Destination and Subscription Inventory

For each queue/topic, record:

- Destination name, type (queue/topic/temporary destination), and business owner.
- Producer/consumer counts, enqueue/dequeue rates, backlog, message age.
- Durable subscriptions: client ID, subscription name, selector, `noLocal`, offline status.
- Virtual topics: topic name, `Consumer.*.VirtualTopic.*` pattern, consumer queues, and selectors.
- Wildcard subscriptions, composite destinations, destination options, and routing policies.
- Message priority, expiration/TTL, scheduled/delayed delivery, group ID, correlation ID.
- DLQ/expiry destinations and redelivery policies.
- Median/p95/p99 message size, payload type, and ratio of large messages.
- Message retention period, max backlog, and RPO.

Do not inventory only destinations currently holding messages. Empty queues dynamically created by applications can still appear after cutover; combine broker management, config, application source/config, and traffic logs.

### 2.3. Message Contract and Transactions

Collect sanitized message samples and record:

| Attribute | What to Verify |
|---|---|
| Body | `TextMessage`, `BytesMessage`, `MapMessage`, `ObjectMessage`, or custom payload |
| Headers | `JMSCorrelationID`, `JMSReplyTo`, `JMSType`, `JMSExpiration`, `JMSPriority` |
| Properties | Data types, reserved names, selector expressions |
| Delivery | Persistent/non-persistent, delivery delay, expiration |
| Transaction | Local JMS transaction, XA, coordinated DB transactions |
| Retry | Redelivery count, delay, exponential backoff, DLQ |
| Ordering | Per-queue FIFO, message groups, priority, concurrent consumers |
| Idempotency | Event ID/business key, inbox/outbox, duplicate detection |

Broker-generated `JMSMessageID` is not a stable business key for cross-broker reconciliation. Use a producer-generated `eventId` stored in a message property or body.

### 2.4. Measuring a Comparable Baseline

Capture the baseline over a representative load cycle:

- Producer send rate and send latency.
- Consumer delivery/ack rate and business processing latency.
- Queue depth, in-flight count, oldest message age, and DLQ arrivals.
- Broker CPU, heap, GC pauses, disk latency, store usage, and network.
- Connection/session/consumer counts, reconnects, and exception rates.
- Business transaction outcomes, duplicate rates, and retry rates.

Use the same dataset, message size, persistence, consumer concurrency, and test duration when comparing against the target. Changing the broker, client, JVM, and payload schema simultaneously makes it hard to isolate the cause of a regression.

## 3. Architectural Differences Affecting Migration

### 3.1. Message Stores Are Not Directly Compatible

Classic KahaDB has its own journal and index. Artemis uses a message journal along with bindings, paging, and large-message storage. The two store formats **cannot be substituted directly for one another**.

- Do not copy a KahaDB directory into an Artemis journal.
- Do not point Artemis at a Classic JDBC schema expecting it to read existing messages.
- Do not open the same writable store with two broker processes.
- Do not treat Artemis accepting OpenWire as proof that the message store has been migrated.

For KahaDB/mKahaDB, Apache ActiveMQ CLI Tools provides an export utility that converts the message store into an XML format Artemis can import. For other backends or special requirements, use an export/import workflow or a client/protocol relay, then reconcile.

### 3.2. Addressing and Routing Model

Classic treats queues, topics, and durable subscriptions as first-class destinations. Artemis stores queues and uses **address + routing type** for routing:

- **Anycast:** point-to-point model; a message is routed to a single queue.
- **Multicast:** publish/subscribe model; a message is routed to all matching subscription queues.

Conceptual mapping:

| Classic | Artemis Concept |
|---|---|
| JMS Queue `orders.new` | Address `orders.new` + anycast queue |
| JMS Topic `orders.events` | Address `orders.events` + multicast subscriptions |
| Durable topic subscription | Queue bound to a multicast address |
| Virtual topic consumer queue | Subscription queue/FQQN or OpenWire virtual-topic mapping |
| Destination policy | `address-settings`, queue/address configuration |
| DLQ/expiry policy | `dead-letter-address` and `expiry-address`/settings |

Do not just rename a queue to an address. You must define routing type, queue bindings, subscription ownership, auto-create/auto-delete behavior, selector filters, and security permissions.

### 3.3. Paging and Flow Control

The two brokers handle memory-exceeding backlogs differently. Classic uses cursor/store strategies to manage messages ready for dispatch; Artemis uses the journal and per-address paging. Therefore, re-evaluate:

- Memory limits, page size, `max-size-bytes`, and address-full policy.
- Producer flow control/blocking behavior.
- Consumer prefetch/window size and dispatch batching.
- Disk capacity, journal file size, paging directory, and large-message directory.
- Message age while paging, restart recovery time, and depaging speed.

Do not copy a memory limit or cursor policy value from Classic to Artemis and treat it as equivalent.

### 3.4. OpenWire Keeps Clients Working, Not Full Feature Parity

Artemis supports OpenWire so ActiveMQ Classic JMS clients can connect directly. Artemis documentation states that OpenWire JMS client libraries from ActiveMQ 5.12.x and newer can be used with Artemis; the broker needs an acceptor with OpenWire enabled.

This enables phased migration:

1. Keep OpenWire clients to minimize application changes during the initial cutover.
2. Run a compatibility suite for each client version and active feature.
3. Once the broker migration is stable, decide whether to migrate applications to Artemis Core JMS/Jakarta Messaging or AMQP.

OpenWire is a **compatibility path**, not a guarantee that every Classic plugin, advisory, destination option, or behavior works identically. Artemis documentation also explicitly notes that it does not aim to reimplement 100% of all Classic features.

### 3.5. JMS and Jakarta Messaging Are APIs, Not Wire Protocols

JMS/Jakarta Messaging defines programming APIs; they do not define a wire protocol. A client using `javax.jms` and a client using `jakarta.jms` are not binary/classpath compatible despite sharing JMS concepts.

- Spring Boot 2 and older Java EE apps typically use `javax.jms`.
- Spring Boot 3 uses `jakarta.jms`.
- Older Classic OpenWire clients are typically built on `javax.jms`; verify client versions/artifacts if applications have already moved to Jakarta.
- Artemis provides client/API artifacts matching the respective Jakarta Messaging generations.

Do not mass-replace `javax` imports with `jakarta` and consider the migration done. Choose the right client library, dependency tree, framework version, and broker protocol.

## 4. Compatibility Matrix to Test

Use this table as a checklist per workload; final status must come from tests on the exact version, client, and configuration.

| Feature | What to Verify on Artemis |
|---|---|
| Queue send/receive | Destination mapping, auto-create, anycast routing |
| Topic publish/subscribe | Multicast address and per-subscription queues |
| Durable subscription | Client ID, subscription name, offline backlog |
| Virtual topic | FQQN or `virtualTopicConsumerWildcards` for OpenWire |
| Selector | Property types, syntax, wildcards, and filter semantics |
| Message groups | `JMSXGroupID`, ordering, and consumer ownership |
| Exclusive/priority consumer | Consumer priority, exclusive behavior, and dispatch |
| Scheduled messages | Scheduled delivery header/property mapping |
| Expiration | TTL, `expiry-address`, and expiry handling |
| Redelivery | Delivery count, delay, retry policy, and DLQ |
| Advisory | OpenWire advisory compatibility and management notifications |
| Composite destination | Mapping to diverts/address routing if required |
| Temporary queue/topic | Lifecycle, connection ownership, and reply-to |
| ObjectMessage | Java serialization, class allowlist, and compatibility |
| XA | Transaction manager, recovery, resource identity, and crash tests |
| Network of Brokers | Redesign with appropriate Artemis clustering/federation or bridges |
| JMX/metrics | MBean names, metric names, dashboards, and automation |
| Security | Users/roles, address permissions, TLS, LDAP/JAAS integration |
| Client reconnect | Failover URI, reconnect timing, and in-flight behavior |

### 4.1. Virtual Topics Require Dedicated Testing

Classic example:

- Publisher sends to topic `VirtualTopic.Orders`.
- Consumer A reads queue `Consumer.A.VirtualTopic.Orders`.
- Consumer B reads queue `Consumer.B.VirtualTopic.Orders`.

In Artemis, consumer subscriptions can be represented as queues bound to a multicast address or accessed via FQQN. Example for subscription queue A:

```java
Queue subscriptionQueue =
    session.createQueue(
        "VirtualTopic.Orders::Consumer.A.VirtualTopic.Orders");
MessageConsumer consumer =
    session.createConsumer(subscriptionQueue);
```

If OpenWire clients cannot be modified yet, Artemis provides `virtualTopicConsumerWildcards` to translate Classic destinations into FQQNs. For the default `Consumer.*.` prefix, an example acceptor is:

```xml
<acceptors>
  <acceptor name="openwire">
    tcp://0.0.0.0:61616?protocols=OPENWIRE;virtualTopicConsumerWildcards=Consumer.*.%3E%3B2
  </acceptor>
</acceptors>
```

The characters `>` and `;` are URL-encoded as `%3E` and `%3B`. The mapping above is an example for the default naming convention; if applications use a different prefix/path, recalculate the filter and segment count. Test actual consumer destinations, selectors, offline backlog, and reconnect behavior.

## 5. Choosing a Migration Strategy

No single migration path fits every workload. Choose based on data volume, downtime tolerance, persistence adapter, client count, and duplicate tolerance.

| Strategy | How It Works | Best For | Limitations |
|---|---|---|---|
| **Stop-the-world + export/import** | Stop source, export data, import to target, switch endpoints | Migrating pending messages when a maintenance window is acceptable | Downtime depends on volume/import speed |
| **OpenWire cutover** | Configure Artemis OpenWire, switch broker endpoint, keep Classic clients | Replacing the broker first while minimizing client changes | Must test feature parity and client versions |
| **Application relay** | Consumer reads Classic, producer writes Artemis, reconcile by event ID | Stores unsupported by export tools or gradual cutovers | Duplicate window at the two-broker boundary |
| **Protocol bridge/federation** | Use appropriate bridge/federation to forward | Moving flows during a transition phase | Must manage routing, loops, duplicates, and ownership |
| **Domain-by-domain blue-green** | Migrate one group of destinations/services at a time | Large systems with separable ownership | Requires per-group mapping and observability |
| **Client migration post-broker** | Keep OpenWire initially, move gradually to Artemis-native/AMQP | Multi-wave modernization | Maintaining multiple client stacks during transition |

**Do not dual-write the same event to both brokers without idempotency and reconciliation.** Two sends do not share an atomic transaction: one broker may commit while the other fails. If fan-out is needed, use stateful outbox/relay with stable event IDs.

### 5.1. Choosing an Approach by Persistence Adapter

| Classic Source | Data Approach |
|---|---|
| KahaDB | Apache ActiveMQ CLI Tools export to Artemis XML, then `artemis data imp` |
| mKahaDB | CLI Tools supports `export mkahadb`; verify store/filter mapping |
| JDBC persistence | KahaDB exporter does not apply directly; use a relay or backend-verified export |
| Memory store | No durable store to recover; drain/relay if in-memory messages must be kept |
| Custom store/plugin | Verify plugin export support or build a tested adapter/relay |

The KahaDB exporter only handles KahaDB/mKahaDB. Do not pass a JDBC schema path to the exporter's `--source` expecting valid XML.

## 6. Migrating Messages from KahaDB to Artemis

### 6.1. Preparation

1. Clone the source broker and create an isolated Artemis target environment.
2. Identify queues/topics to migrate and filter patterns.
3. Back up KahaDB, configuration, and security material.
4. Cleanly stop the source broker before taking the store copy for export; do not run the exporter against a store being written by a running broker.
5. Verify the target already has suitable addresses/queues, routing types, security, and address settings.
6. Ensure the target receives no business producer/consumer traffic during test imports.
7. Record a manifest containing backup ID, broker version, queue list, expected counts, and event ID markers.

### 6.2. Exporting KahaDB

Apache ActiveMQ CLI Tools provides `export kahadb` and `export mkahadb`, producing XML formatted for Artemis import. Example exporting an entire KahaDB store:

```bash
./bin/export kahadb \
  --source /migration/source/kahadb \
  --target /migration/export/classic-store.xml
```

Exporting a subset of queues by pattern:

```bash
./bin/export kahadb \
  --source /migration/source/kahadb \
  --target /migration/export/orders-only.xml \
  --queuePattern 'orders.>'
```

You can use `--topicPattern` to filter topics and `--virtualTopicConsumerWildcards` to map virtual topic consumer queues to corresponding durable subscriptions. Verify syntax with `./bin/export help kahadb` on your exact CLI Tools version.

The exported XML does not automatically build a fully configured target broker. Address/queue policies, security, expiry, DLQ, acceptors, and plugins must be prepared and tested separately.

### 6.3. Importing into Artemis

Run the import from the created Artemis instance CLI; the target broker must be running and the import endpoint reachable on the migration network:

```bash
./artemis data imp \
  --input /migration/export/classic-store.xml \
  --host artemis-target.internal \
  --port 61616 \
  --user migration_user \
  --password "$ARTEMIS_MIGRATION_PASSWORD"
```

Inject credentials via a secret manager or job environment variables; never hardcode passwords into committed scripts. The migration user needs permissions to create/write the queues/addresses required by the import.

`artemis data imp` imports XML into a running Artemis broker. The `--transaction` option wraps the entire import in a single transaction; evaluate data size and transaction overhead before enabling it. For large datasets, test commit behavior, import duration, and retryability on staging.

### 6.4. Do Not Confuse Export/Import Tools

| Command / Tool | Data Source | Target |
|---|---|---|
| `activemq-cli-tools export kahadb` | Classic KahaDB | Produces XML format importable into Artemis |
| `activemq-cli-tools export mkahadb` | Classic MultiKahaDB | Produces XML format importable into Artemis |
| `artemis data exp` | Artemis store | Exports Artemis message data to XML |
| `artemis data imp` | Migration/import XML format | Imports messages into a running Artemis target |

`artemis data exp` cannot directly read Classic KahaDB. For KahaDB migration, use the dedicated Classic CLI Tools exporter and then import the XML into Artemis.

### 6.5. Post-Import Reconciliation

- Are queues/addresses and routing types mapped correctly?
- Do per-destination message totals make sense?
- Do persistent/non-persistent mode, priority, expiration, and timestamps match the contract?
- Did body/properties/headers retain their data types?
- Did virtual topic consumer queues map to the right durable subscriptions?
- Are messages with selectors still received by the expected consumers?
- Are DLQ/expiry destinations accurate?
- Do message groups and ordering satisfy the contract?
- Were messages already processed by consumers before the snapshot accidentally redelivered?
- How are missing/duplicate event IDs logged?

Matching queue counts alone do not prove data equivalence. Compare event ID sets or hashes/manifests per destination; for sensitive payloads, use hashes/metadata instead of storing raw bodies in reports.

## 7. Application Relay When Direct Export Is Unavailable

For JDBC stores or specialized backends, you can write a relay using JMS clients to read from Classic and send to Artemis. The two brokers do not share a transaction.

### 7.1. At-Least-Once Principles

1. Create the source consumer in a transacted session.
2. Receive a message from Classic.
3. Copy body, headers, and allowlisted properties to a new message.
4. Send a persistent message to Artemis in a target transacted session.
5. Commit the target session.
6. Only after the target commit succeeds, commit the source session to ACK the source message.
7. Log event ID, source destination, target destination, and relay status to an audit store.

If the target commits but the process dies before source ACK, the source message will be redelivered and the relay may send a duplicate to Artemis. Duplicate detection/idempotency is required on the target or business consumer. If the source ACKs before target send/commit, a target failure can lose the message.

### 7.2. Relay Pseudocode

```java
while (running) {
    Message sourceMessage = sourceConsumer.receive(timeout);

    if (sourceMessage == null) {
        continue;
    }

    String eventId = readStableEventId(sourceMessage);

    try {
        Message targetMessage = copyAllowedFields(
            sourceMessage, targetSession);

        targetMessage.setStringProperty("migrationEventId", eventId);
        targetProducer.send(targetMessage);

        targetSession.commit();  // Target durably received.
        sourceSession.commit();  // ACK source only after target commit.

        audit.recordForwarded(eventId);
    } catch (Exception failure) {
        rollbackQuietly(targetSession);
        rollbackQuietly(sourceSession);
        audit.recordRetry(eventId, failure);
        backoff();
    }
}
```

This is pseudocode, not a directly compilable Java class. Implementations must handle connection loss with **unknown outcome**: a target commit may succeed even if the client never receives the response. A stable event ID and duplicate detection are required.

### 7.3. Do Not Blindly Copy All Headers

Do not attempt to preserve provider-specific headers such as `JMSMessageID`, `JMSDestination`, or internal broker properties. The target broker will assign a new message ID/destination. Choose an allowlist containing:

- `eventId`, `correlationId`, business type/version.
- `JMSCorrelationID`, `JMSReplyTo` after destination mapping.
- `JMSPriority`, expiration/TTL per conversion rules.
- Application properties with supported data types.
- Bytes/text body or serialized payload per schema contract.

If the source uses `ObjectMessage`, verify Java class compatibility and deserialization policies. Do not enable unrestricted deserialization just to pass migration.

## 8. Configuring Target Artemis for OpenWire

### 8.1. Enabling the OpenWire Acceptor

In target Artemis `broker.xml`, configure an acceptor:

```xml
<acceptors>
  <acceptor name="openwire">
    tcp://0.0.0.0:61616?protocols=OPENWIRE
  </acceptor>
</acceptors>
```

This is a fragment inside the broker's `core` configuration; if the file already has `<acceptors>`, merge into the existing block. Do not bind to all network interfaces unnecessarily; enforce firewall, TLS, and network policies.

### 8.2. Anycast Queues and Multicast Topics

Example anycast address/queue for orders:

```xml
<addresses>
  <address name="orders.new">
    <anycast>
      <queue name="orders.new"/>
    </anycast>
  </address>
</addresses>
```

Example multicast address with subscription queues:

```xml
<addresses>
  <address name="orders.events">
    <multicast>
      <queue name="Consumer.A.orders.events"/>
      <queue name="Consumer.B.orders.events"/>
    </multicast>
  </address>
</addresses>
```

These fragments must be merged into `core` in `broker.xml`; do not create two duplicate `<addresses>` blocks. For durable subscriptions auto-created via JMS, test auto-create policies and queue naming instead of creating unnecessary manual bindings.

### 8.3. Address Settings for DLQ and Expiry

Example address settings for the orders queue group:

```xml
<address-settings>
  <address-setting match="orders.#">
    <dead-letter-address>DLQ</dead-letter-address>
    <expiry-address>ExpiryQueue</expiry-address>
    <max-delivery-attempts>5</max-delivery-attempts>
    <redelivery-delay>1000</redelivery-delay>
    <max-size-bytes>104857600</max-size-bytes>
    <address-full-policy>PAGE</address-full-policy>
  </address-setting>
</address-settings>
```

The thresholds are lab values, not production recommendations. You must provision the `DLQ` and `ExpiryQueue` addresses/queues, verify security permissions, and test retries/expiry. Classic's DLQ mapping might use individual DLQs per destination; a single shared address setting may not reproduce the legacy policy.

### 8.4. Virtual Topic Mapping for OpenWire

If Classic uses the default `Consumer.*.VirtualTopic.*` consumer queues, add the mapping parameter to the OpenWire acceptor:

```xml
<acceptors>
  <acceptor name="openwire">
    tcp://0.0.0.0:61616?protocols=OPENWIRE;virtualTopicConsumerWildcards=Consumer.*.%3E%3B2
  </acceptor>
</acceptors>
```

The characters `>` and `;` are URL-encoded as `%3E` and `%3B`. This mapping is an example for the default naming convention; if applications use a different prefix/path, recalculate the filter and segment count.

## 9. Testing OpenWire Clients Before Switching Endpoints

A smoke test confirms that the Classic client establishes a connection/session with the Artemis acceptor. The example uses the ActiveMQ Classic client on the `javax.jms` namespace; dependencies must match the existing application.

### 9.1. Maven Dependency for the Probe

```xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>activemq-client</artifactId>
  <version>5.18.5</version>
</dependency>
```

The version is an example illustrating a Classic OpenWire client; in a real migration, use your exact production client version and add other versions to the compatibility matrix. Do not upgrade clients simultaneously if you want to isolate broker migration risk.

### 9.2. Java Probe Sending and Receiving via Artemis

```java
import javax.jms.Connection;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import org.apache.activemq.ActiveMQConnectionFactory;

public final class OpenWireCompatibilityProbe {

    public static void main(String[] args) throws Exception {
        String brokerUrl = args.length > 0
            ? args[0]
            : "tcp://artemis-target.internal:61616";

        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(brokerUrl);

        try (Connection connection =
                 user == null
                    ? factory.createConnection()
                    : factory.createConnection(user, password)) {

            Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);

            try {
                Queue queue = session.createQueue("orders.new");
                MessageProducer producer = session.createProducer(queue);
                MessageConsumer consumer = session.createConsumer(queue);

                connection.start();

                TextMessage sent = session.createTextMessage(
                    "migration-probe");
                sent.setStringProperty(
                    "eventId", "migration-probe-0001");

                producer.send(sent);
                session.commit();

                Message received = consumer.receive(5000L);
                if (!(received instanceof TextMessage)) {
                    throw new IllegalStateException(
                        "Expected a TextMessage from Artemis");
                }

                TextMessage text = (TextMessage) received;
                if (!"migration-probe".equals(text.getText())) {
                    throw new IllegalStateException("Unexpected body");
                }

                if (!"migration-probe-0001".equals(
                        text.getStringProperty("eventId"))) {
                    throw new IllegalStateException("Missing eventId");
                }

                session.commit();
                producer.close();
                consumer.close();
            } catch (Exception failure) {
                session.rollback();
                throw failure;
            } finally {
                session.close();
            }
        }
    }
}
```

The probe checks basic OpenWire connectivity, send/receive, properties, and local JMS transactions. It does **not** prove compatibility for virtual topics, XA, advisories, scheduled messages, DLQs, selectors, ordering, or failover. Each feature requires dedicated tests.

If using this `javax.jms` client alongside a Spring Boot 3/Jakarta application, isolate the probe/module or use a compatible client/API; do not pull both namespaces into the same dependency graph just to run a test.

## 10. Testing Migration Against Business Contracts

### 10.1. Minimum Test Matrix

| Group | Test Case | Pass Criteria |
|---|---|---|
| Queue | Persistent send/receive, competing consumers | No event loss, distribution matches contract |
| Topic | Multiple subscribers, durable/offline subscriber | Each subscription receives the right event count |
| Virtual topic | Consumer A/B, offline backlog, selector | Correct mapping and queue ownership |
| Headers/properties | Priority, correlation ID, custom properties | Types and values preserved per contract |
| Transaction | Commit, rollback, crash mid-send/ACK | No event loss; duplicates handled |
| Redelivery | Retry, delay, max attempts | Correct delivery count and DLQ routing |
| Expiry | TTL expiration, expiry address | Expired messages go to the right destination |
| Ordering | Message group, concurrent consumers | Ordering within committed scope |
| Scheduled | Delay/delivery time | Messages do not arrive early/late outside SLA |
| Large message | Large payloads and disk pressure | Body readable, store/paging free of errors |
| Security | User/role, send/consume, TLS | Correct permissions without unintended widening |
| HA/failover | Kill active, restart, reconnect | RTO/RPO within thresholds |
| Load | Peak rate, burst, sustained backlog | Latency/throughput meets baseline/SLO |
| Operations | JMX/metrics/logs/alerts/backups | Runbooks work on target |

### 10.2. Comparing Against Baseline

Record the exact same measurements on Classic and Artemis:

- Producer and consumer throughput under the same load.
- p50/p95/p99 send latency and business processing latency.
- Queue backlog and oldest message age.
- CPU, heap, GC, disk write latency, store usage, paging.
- Consumer prefetch/window, in-flight count, and redelivery rate.
- Event ID reconciliation: missing, duplicate, unexpected.
- Reconnects, exceptions, and recovery time.

A target with higher throughput but rising DLQ counts, broken ordering, or p99 latency exceeding SLA is still a failed migration.

## 11. Phased Cutover

### 11.1. Phase 1 — Prepare Target

- Build an independent Artemis broker/HA topology.
- Configure acceptors/protocols, addresses/queues, security, TLS, DLQ/expiry, paging, and resource limits.
- Set up metrics, alerts, backups, and log routing.
- Verify OpenWire clients with exact production versions.
- Run the test matrix on staging.

### 11.2. Phase 2 — Data Trial Run

- Clone Classic data or generate a dataset with known event IDs.
- Run export/import or relay using the chosen strategy.
- Compare counts and event ID sets.
- Test selectors, durable subscriptions, virtual topics, and message properties.
- Run representative load and fault injection.
- Log discrepancies in a migration exception register.

### 11.3. Phase 3 — Quiesce Source and Cut Point

For stop-the-world migration:

1. Announce maintenance and block producers per plan.
2. Wait for active producer transactions to finish.
3. Stop/close consumers sequentially to avoid dual-broker processing.
4. Wait for in-flight messages and transactions to resolve or be explicitly recorded.
5. Cleanly stop Classic and take the final snapshot/export.
6. Record the last confirmed event ID/timestamp per producer partition or ledger.
7. Import the final data slice into Artemis.
8. Reconcile event IDs, queue mappings, DLQs, and subscription states.

Do not merely wait for `QueueSize=0`: durable subscribers may be offline, queues may hold scheduled messages, and in-flight messages can redeliver after restart.

### 11.4. Phase 4 — Switch Endpoints and Open Traffic

- Update DNS/service discovery/config endpoints for producers/consumers.
- Shift a controlled workload group if domain-based canary is supported.
- Verify connections, auth/TLS, queue routing, and metrics.
- Open producers/consumers per the cutover design; never allow consumers to process before target import finishes.
- Monitor backlog, oldest age, redeliveries, DLQs, and business commits.
- Record first/last event IDs on each side.

### 11.5. Phase 5 — Stabilize and Close Migration

- Keep Classic fenced/read-only or stopped per plan.
- Reconcile events, duplicates, and business side effects.
- Monitor through at least one critical load/retention cycle.
- Update runbooks, dashboards, alert routing, backup/restore, and service ownership.
- Decommission Classic infrastructure only after the rollback window closes and sign-off is granted.

## 12. Rollback and Handling Duplicate/Lost Messages

### 12.1. Rollback Before Artemis Receives Business Traffic

If the target has not yet received production producer/consumer traffic and created no side effects:

- Stop target Artemis.
- Preserve data/metrics/logs for investigation.
- Point endpoints back to Classic.
- Start Classic using the old store/verified snapshot.
- Check producers/consumers and backlogs before reopening traffic.

This is the simplest rollback because Classic remains the source of truth.

### 12.2. Rollback After Artemis Has Received Traffic

Once producers have sent messages to Artemis or consumers have committed DB updates from Artemis messages, you cannot simply flip endpoints back to Classic. You must:

1. Block producers/consumers in a controlled manner.
2. Identify event IDs committed in Artemis and DB side effects already executed.
3. Identify messages still pending/in-flight/DLQ in Artemis.
4. Choose reverse relay to Classic or forward-fix on Artemis.
5. Use idempotency/inbox tables to prevent duplicate processing.
6. Reconcile business databases before reopening traffic on the fallback broker.

Do not write messages back to Classic by copying the Artemis journal into KahaDB. Reverse relay is still cross-protocol/application-boundary transfer and carries duplicate risk.

### 12.3. Defining Rollback Gates Before Cutover

| Gate | Condition |
|---|---|
| **G0 — Pre-cutover** | Classic is still source of truth; target has received no production traffic |
| **G1 — Canary** | A small workload is running; event ID reconciliation and business DB match |
| **G2 — Partial cutover** | Multiple domains shifted; clear routing/ownership exists to roll back per domain |
| **G3 — Full cutover** | Artemis is source of truth; rollback requires replay/reconciliation and approval |
| **G4 — Rollback window closed** | Classic store/archive kept per retention; rollback only via DR/migration plan |

Define in advance who has authority to declare rollback, trigger criteria, and decision time limits. Never arbitrarily flip DNS without knowing which broker owns the latest events.

## 13. Common Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Copying KahaDB into Artemis journal | Target cannot read store | Use export/import or relay |
| Assuming OpenWire equals feature parity | Advisory/virtual destination/option behavior differs | Compatibility test each feature |
| Changing only the endpoint | Wrong queue/topic mapping or security | Build mappings and test destinations |
| Ignoring virtual topics | Consumers miss offline backlog | FQQN or `virtualTopicConsumerWildcards` |
| Changing `javax` to `jakarta` without checking deps | API/classpath incompatibility | Separate client migration from broker migration |
| Dual-writing two brokers without idempotency | Duplicates or data drift | Outbox/relay and event IDs |
| Source ACK before target commit | Message loss on target error | Commit target before source ACK; tolerate duplicates |
| Using queue count as sole reconciliation | Misses duplicates/missing events | Reconcile event IDs/business ledger |
| Importing while production consumers run | Side effects before import finishes | Import in isolation, open consumers after cutover gate |
| Leaving bidirectional connectors casually | Loops/duplicates/unclear ownership | Diagram topology and define data ownership |
| Not testing DLQ/expiry | Failed messages handled wrongly | Test poison messages, retries, expiry, and redrive |
| Not testing rollback after target writes | No idea how to revert safely | Rehearse pre- and post-cutover rollback |

## 14. Migration Acceptance Checklist

### Pre-Migration Assessment

- [ ] Clearly chose Classic in-place upgrade vs. Classic → Artemis.
- [ ] Inventoried brokers/clients/JVM/plugins/protocols/persistence/topology.
- [ ] Cataloged queues/topics/durables/virtual topics and workloads.
- [ ] Identified JMS API namespaces and client versions.
- [ ] Mapped addresses, routing types, queues, selectors, DLQ/expiry.
- [ ] Selected store migration tool or relay path.
- [ ] Captured throughput/latency/backlog/business-success baseline.
- [ ] Prepared backup/restore and rollback plan.

### Before Cutover

- [ ] Artemis acceptors/OpenWire clients tested with exact production versions.
- [ ] Destinations/security/TLS/HA/paging/flow control configured.
- [ ] Export/import or relay succeeded on staging.
- [ ] Virtual topics, durable subscriptions, selectors, transactions, redelivery, and DLQs tested.
- [ ] Event ID reconciliation shows no unexplained missing/duplicate events.
- [ ] Load/fault tests meet SLO.
- [ ] Monitoring, alerts, backups, runbooks, and owners ready.
- [ ] Rollback gates, decision owners, and maintenance window approved.

### Post-Cutover

- [ ] Producers/consumers connected to the right target endpoints.
- [ ] Business commits and event throughput are normal.
- [ ] Backlog/oldest age are not growing unexpectedly.
- [ ] DLQ/expiry/redelivery rates are not abnormally elevated.
- [ ] No unreconciled duplicate/missing events.
- [ ] TLS/security/authorization verified.
- [ ] Target backups run with restore evidence.
- [ ] Classic fenced/retained per rollback retention.
- [ ] Runbooks and dashboards updated.

## 15. Practice Exercises

1. A Classic system uses KahaDB, virtual topics, OpenWire clients, and multiple durable subscriptions. Would you choose an upgrade or an Artemis migration? List the data you need to inventory.
2. Why does Artemis accepting OpenWire clients not mean KahaDB stores can be copied directly?
3. A Classic queue is mapped to an Artemis address with multicast routing. What goes wrong semantically, and how do you fix it?
4. One producer uses Classic `javax.jms`, while another app has moved to Spring Boot 3/Jakarta. How do you design the test matrix and dependency separation?
5. For KahaDB, describe the export/import workflow and what must be verified after import.
6. For a JDBC store unsupported by the exporter, design an at-least-once relay and explain the crash window between target commit and source ACK.
7. How should virtual topic consumer `Consumer.A.VirtualTopic.Orders` be mapped in Artemis? When do you use FQQN vs. OpenWire wildcard mapping?
8. After cutover, Artemis processes some messages, but p99 latency exceeds SLO. What evidence must be gathered before deciding on rollback?
9. Why can't you just switch DNS back to Classic once Artemis has received new messages?
10. Propose rollback gates and a reconciliation plan for a multi-domain migration requiring zero lost business events and controlled duplicate delivery tolerance.

## 16. References

- [Apache ActiveMQ Artemis Migration Guide](https://artemis.apache.org/components/artemis/migration-documentation/): guide for migrating ActiveMQ 5.x to Artemis.
- [Key Differences from ActiveMQ 5](https://artemis.apache.org/components/artemis/migration-documentation/key-differences.html): differences in message store, paging, and addressing/routing.
- [Message Store Migration](https://artemis.apache.org/components/artemis/migration-documentation/message-store.html): KahaDB/mKahaDB export to Artemis XML.
- [Apache ActiveMQ CLI Tools](https://github.com/apache/activemq-cli-tools): `export kahadb`/`export mkahadb` commands and filters.
- [Artemis Data Tools](https://artemis.apache.org/components/artemis/documentation/latest/data-tools.html): `artemis data exp` and `artemis data imp`.
- [Artemis Protocols and Interoperability](https://artemis.apache.org/components/artemis/documentation/latest/protocols-interoperability.html): OpenWire, AMQP, MQTT, STOMP, and acceptors.
- [Artemis OpenWire](https://artemis.apache.org/components/artemis/documentation/latest/openwire.html): advisories, destination cache, and virtual topic mapping.
- [Virtual Topics Migration](https://artemis.apache.org/components/artemis/migration-documentation/VirtualTopics.html): JMS shared subscriptions, FQQN, and durable subscriber mapping.
- [Artemis Version History](https://artemis.apache.org/components/artemis/documentation/latest/versions.html): per-release upgrade steps.

**Key Takeaway:** Upgrading Classic and migrating to Artemis are two different projects. An upgrade stays in the same broker family but still requires checking release notes, runtime, and store compatibility; migration must address **incompatible message stores**, destination/routing mapping, OpenWire/JMS clients, virtual topics, transactions, DLQs, and operations. Choose the data path suited to your persistence adapter, test by business event ID, cut over with clear ownership, and prepare rollback before Artemis receives production traffic.
