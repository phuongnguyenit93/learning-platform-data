# Choosing Between Keeping OpenWire or Switching to the Artemis Client

> **Chapter:** Broker Migration  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Exploring Apache ActiveMQ Classic and Artemis in asynchronous communication with queues, topics, routing, and JMS; hands-on Java producers/consumers, acknowledgment, transactions, redelivery, DLQs, security, and reliable broker operations.  
> **Focus:** Deciding whether to keep ActiveMQ Classic JMS clients speaking **OpenWire** with an Artemis broker or migrate to the **Artemis native client**. Distinguishing the `javax.jms`/`jakarta.jms` APIs from the OpenWire/Core wire protocols, understanding compatibility boundaries, configuring acceptors, changing dependencies/URIs, testing, and rolling out changes with rollback.

## 1. This Decision Actually Has Two Independent Axes

When migrating an ActiveMQ Classic broker to Artemis, many teams assume they must immediately rewrite dependencies and source code across every application. In reality, **Artemis supports OpenWire**, allowing existing ActiveMQ Classic JMS applications to connect directly to an Artemis broker over OpenWire. You can migrate the broker first, keep existing clients intact, and move applications to the native Artemis client in a separate wave. Artemis documentation confirms that applications using OpenWire JMS clients from ActiveMQ 5.12.x and later can connect to Artemis. [1]

To choose correctly, separate:

1. **The API the source code compiles against:** `javax.jms`, `jakarta.jms`, Artemis Core API, or Classic-specific APIs.
2. **The wire protocol over the network:** OpenWire or Artemis Core (in addition, Artemis supports AMQP, MQTT, and STOMP).

JMS/Jakarta Messaging is a programming API. JMS itself does not define a wire protocol. With the native Artemis JMS/Jakarta client, the JMS facade translates API calls into Core client operations sent over the network using the **Artemis Core protocol**. With Classic clients, the JMS API is implemented by the Classic provider and transmitted to the broker over **OpenWire**. [2]

```mermaid
flowchart TB
    subgraph A["Keep Classic client"]
      A1["Source: javax.jms"]
      A2["org.apache.activemq:activemq-client"]
      A3["OpenWire"]
      A1 --> A2 --> A3
    end
    subgraph B["Artemis native, keep javax"]
      B1["Source: javax.jms"]
      B2["artemis-jms-client"]
      B3["Artemis Core protocol"]
      B1 --> B2 --> B3
    end
    subgraph C["Artemis native, Jakarta"]
      C1["Source: jakarta.jms"]
      C2["artemis-jakarta-client"]
      C3["Artemis Core protocol"]
      C1 --> C2 --> C3
    end
    A3 --> D[("Artemis broker")]
    B3 --> D
    C3 --> D
```

**Key implication:** migrating the broker does not require changing clients simultaneously. Likewise, switching namespaces from `javax.jms` to `jakarta.jms` is not a prerequisite for the native Artemis client: native Artemis clients exist for both JMS 2.0 (`javax.jms`) and Jakarta Messaging 3.x (`jakarta.jms`). [2][3]

## 2. Three Client Options to Compare

| Option | Source API | Typical Dependency | Wire Protocol to Artemis | App Changes |
|---|---|---|---|---|
| A. Classic client keeping OpenWire | `javax.jms` | `org.apache.activemq:activemq-client` | OpenWire | Low: switch endpoint and verify compatibility |
| B. Artemis native JMS 2.0 | `javax.jms` | `org.apache.artemis:artemis-jms-client` | Artemis Core | Medium: switch provider factory/dependency/config |
| C. Artemis native Jakarta | `jakarta.jms` | `org.apache.artemis:artemis-jakarta-client` | Artemis Core | Higher: switch provider and API namespace |

### 2.1. Option A — Keep OpenWire

Choose this when:

- You need to migrate the broker first to reduce risk and preserve existing application binaries.
- Applications depend on `javax.jms`, Classic connection URIs, JNDI, or Classic extensions.
- You have many legacy apps/consumers that cannot be upgraded together.
- You want a compatibility phase to measure actual behavior on Artemis before modifying code.

The advantage is minimal application change. The drawback is continued reliance on the Classic client library and Artemis's OpenWire compatibility layer. Establishing a connection does not prove full parity across all provider-specific behaviors.

### 2.2. Option B — Artemis Native JMS 2.0

Choose this when you want native Core transport while the application must still compile against `javax.jms`, for example due to an existing framework or application server that has not moved to Jakarta.

This is a valuable intermediate step because:

- It preserves the JMS package used in source code.
- It removes the Classic client dependency from the application.
- It uses the native Artemis JMS provider and Core protocol.
- It defers the Jakarta namespace upgrade to a separate framework upgrade wave.

**Do not confuse Option B with OpenWire:** both can import `javax.jms.*`, but their provider factories and wire protocols differ.

### 2.3. Option C — Artemis Native Jakarta Messaging

Choose this when the application is ready for `jakarta.jms`, typically alongside a Jakarta-compatible framework/application server upgrade.

This fits new applications or those already migrated to Jakarta. It requires updating imports, dependencies, JNDI, and integration tests. You cannot simply swap JARs and expect `javax.jms.Connection` to become `jakarta.jms.Connection`; the two namespaces are completely distinct Java types.

### 2.4. Do Not Put Both Artemis Clients in the Same Module

`artemis-jms-client` and `artemis-jakarta-client` are mutually exclusive classpath choices. An application module should pick only the artifact matching its API namespace. If you need to test both, create two Maven modules or separate profiles/builds to prevent dependency conflicts and classpath errors.

## 3. When to Keep OpenWire vs. Switch Native

| Criterion | Keep OpenWire | Switch to Artemis Native |
|---|---|---|
| Broker cutover timeline | Ideal for migrating the broker first | Requires time for app edits and releases |
| Binary-only legacy apps | Often viable if protocol/features are compatible | Cannot change without source/build pipeline |
| Existing `javax.jms` | Unchanged | Can use `artemis-jms-client` to keep namespace |
| `jakarta.jms` | Not the Classic 5.x client namespace | Use `artemis-jakarta-client` |
| ActiveMQ-specific client APIs | Can continue using Classic extensions | Must replace with standard APIs or Artemis equivalents |
| Artemis Core API / native features | Not directly accessible via Classic JMS API | Can use Artemis JMS or Core API |
| Provider JNDI, connection URIs | May keep part of Classic config; must test | Usually requires changing provider class and URI/properties |
| Administration/metrics | Must adapt to Artemis broker even with OpenWire clients | Must adapt to Artemis broker |
| Performance optimization | Measure OpenWire compatibility path | Measure Core native path |
| Long-term maintenance cost | Maintains compatibility layer and Classic dependency | Aligns client with target broker |

**Practical recommendation:** use OpenWire as a **broker migration bridge** when you need to decouple concurrent changes; move applications to the native client incrementally once testing bandwidth allows. For new or Jakarta-ready apps, prefer the native Artemis client. Never decide solely on the assumption that "native is always faster"; benchmark with identical payloads, durability, transactions, concurrency, TLS, and workloads.

## 4. Configuring Artemis Acceptors for Both Client Types

Artemis uses **acceptors** instead of ActiveMQ Classic `transportConnector`s. One acceptor can enable one or multiple protocols. When `protocols` is omitted, defaults may accept all broker-supported protocols. For controlled migration, declare explicit protocols and ports in deployment configs. [1][4]

Example `etc/broker.xml` with two separate ports:

```xml
<configuration xmlns="urn:activemq"
               xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <!-- Illustrative fragment: preserve existing broker sections
       and merge into <acceptors>. -->
  <core xmlns="urn:activemq:core">
    <acceptors>
      <!-- Classic ActiveMQ JMS clients speaking OpenWire -->
      <acceptor name="openwire">
        tcp://0.0.0.0:61616?protocols=OPENWIRE
      </acceptor>

      <!-- Artemis native JMS/Jakarta clients speaking Core -->
      <acceptor name="core">
        tcp://0.0.0.0:61617?protocols=CORE
      </acceptor>
    </acceptors>
  </core>
</configuration>
```

To use a single port accepting both:

```xml
<acceptor name="mixed">
  tcp://0.0.0.0:61616?protocols=OPENWIRE,CORE
</acceptor>
```

Port numbers and acceptor names are examples. If the broker already has an acceptor bound to that port, modify the existing acceptor or pick another port; never bind two listeners to the same address/port.

Separating ports helps:

- Observe connection counts per protocol.
- Enforce firewall/network policies opening only needed protocols.
- Migrate one group of apps to Core while keeping OpenWire for the rest.
- Disable OpenWire cleanly once zero clients remain.

### 4.1. Verifying Acceptors Before Switching Applications

Before changing endpoints:

1. Confirm the broker starts cleanly with the acceptor configuration.
2. Check that listeners bind to the right IPs/ports.
3. Verify `protocols=OPENWIRE` for Classic clients.
4. Verify `protocols=CORE` for native Artemis clients.
5. Check TLS/authentication on both acceptors.
6. Run a dedicated client probe per protocol; never treat a successful connection on one protocol as proof for the other.

### 4.2. OpenWire-Specific Acceptor Options

The Artemis OpenWire acceptor exposes several options for compatibility and management:

| Option | Meaning |
|---|---|
| `supportAdvisory` | Enables/disables ActiveMQ-compatible advisory messages |
| `suppressInternalManagementObjects` | Controls whether advisory addresses/queues register in the management registry |
| `openWireDestinationCacheSize` | Destination cache size; defaults to 16 and must be a power of 2 |
| `maxInactivityDuration` | Inactivity timeout in milliseconds before closing idle connections |

Example:

```xml
<acceptor name="openwire">
  tcp://0.0.0.0:61616?protocols=OPENWIRE;supportAdvisory=true;suppressInternalManagementObjects=false;openWireDestinationCacheSize=64
</acceptor>
```

Artemis documentation notes `supportAdvisory` defaults to `true`, `suppressInternalManagementObjects` defaults to `true`, and the destination cache defaults to 16 entries. With many distinct destinations, consider raising the cache; values must be powers of 2 such as 16, 64, or 128. Change only after measuring destination counts and memory/performance impact. [5]

Do not copy all Classic URI options verbatim onto an Artemis acceptor. Some options belong to **client transport**, some to the **OpenWire wire format**, and others are Artemis acceptor parameters. Their names and semantics differ.

## 5. Option A: Keeping the ActiveMQ Classic Client and OpenWire

### 5.1. Maven Dependency

Example application currently using the Classic 5.x client:

```xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>activemq-client</artifactId>
  <version>5.19.12</version>
</dependency>
```

This version is an example for Classic 5.x projects. In production, use your organization's approved Classic client version tested against the target Artemis version; do not upgrade the client dependency simultaneously with broker migration without regression tests.

### 5.2. Connection URI

Targeting an Artemis OpenWire acceptor:

```java
import org.apache.activemq.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory(
                "tcp://artemis-host:61616");
```

If OpenWire wire format options are needed, Classic client URIs use the `wireFormat.` prefix:

```java
ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory(
                "tcp://artemis-host:61616"
                + "?wireFormat.maxInactivityDuration=30000"
                + "&wireFormat.tightEncodingEnabled=true");
```

`wireFormat.` is the required prefix for wire-format options in Classic connection URIs. For instance, `wireFormat.maxInactivityDuration` configures the OpenWire inactivity timeout. Never drop the prefix expecting the broker to understand the option. [6]

In real environments, obtain URLs via config/secret injection; never hardcode credentials in source code or logs.

### 5.3. Existing JMS Code Remains Mostly Unchanged

Example transacted producer using `javax.jms`:

```java
import org.apache.activemq.ActiveMQConnectionFactory;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

public final class ClassicOpenWireProducer {
    public static void main(String[] args) throws Exception {
        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        Connection connection = user == null || user.isBlank()
                ? factory.createConnection()
                : factory.createConnection(user, password);

        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        MessageProducer producer = null;

        try {
            Queue queue = session.createQueue("migration.orders");
            producer = session.createProducer(queue);
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);

            TextMessage message =
                    session.createTextMessage("{\"orderId\":\"O-501\"}");
            message.setStringProperty("eventId", "migration-O-501");

            producer.send(message);
            session.commit();

            System.out.println("COMMITTED " + message.getJMSMessageID());
        } catch (Exception failure) {
            try {
                session.rollback();
            } catch (Exception rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        } finally {
            if (producer != null) {
                producer.close();
            }
            session.close();
            connection.close();
        }
    }
}
```

When pointing the broker endpoint at an Artemis OpenWire acceptor, the factory class remains `org.apache.activemq.ActiveMQConnectionFactory` and the API stays `javax.jms`. This is the lowest-change broker migration path. Still, you must test destination mappings, message semantics, advisories, selectors, transactions, failover, and any extensions used by the app.

### 5.4. Keeping OpenWire Does Not Preserve All Classic Broker Semantics

Artemis is a different broker with its own address/queue model, management API, persistence, HA, and policies. OpenWire is a compatibility protocol allowing clients to talk; it does not turn Artemis into ActiveMQ Classic on the server side.

The following must be inventoried and tested separately:

- Classic Virtual Topics and consumer queue creation.
- Advisory topics and applications listening to advisories.
- Message groups, selectors, priority, expiration, scheduled delivery.
- Temporary destinations and request/reply.
- Local/XA transactions, rollback, and redelivery.
- DLQ/expiry routing, destination policies, and broker plugins.
- Client failover URIs, reconnect, discovery, and broker topology.
- JMX MBeans, management scripts, and monitoring exporters.
- `org.apache.activemq.*` classes outside the standard JMS API.

Specifically, never assume a feature works just because the OpenWire connection handshake succeeded.

## 6. OpenWire Compatibility Points to Configure and Test

### 6.1. Advisory Messages

Some Classic apps subscribe to advisories to track consumer/producer/destination lifecycles. Artemis OpenWire supports advisories. `supportAdvisory` and `suppressInternalManagementObjects` control advisory generation and whether internal objects are registered in the management registry. [5]

Example acceptor:

```xml
<acceptor name="openwire">
  tcp://0.0.0.0:61616?protocols=OPENWIRE;supportAdvisory=true;suppressInternalManagementObjects=false
</acceptor>
```

If apps do not use advisories, evaluate the overhead and need before disabling them. If they do, verify advisory contents and consumer behavior in the target environment; do not merely verify that advisory addresses appear in the console.

### 6.2. Virtual Topics

Classic Virtual Topics typically create a logical topic and dedicated queues per consumer group. Artemis OpenWire provides `virtualTopicConsumerWildcards` to translate Virtual Topic consumer destinations into Fully Qualified Queue Names (FQQNs) bound to multicast bindings.

A common default mapping example with prefix `Consumer.*` is:

```xml
<acceptor name="openwire">
  tcp://0.0.0.0:61616?protocols=OPENWIRE;virtualTopicConsumerWildcards=Consumer.*.%3E%3B2
</acceptor>
```

In the URL, `>` and `;` are percent-encoded as `%3E` and `%3B`. Per the documentation example, destination `Consumer.A.VirtualTopic.Orders` maps to the FQQN for address `VirtualTopic.Orders` and consumer queue `Consumer.A.VirtualTopic.Orders`. The actual mapping must match the wildcards/prefixes used in your Classic deployment. [5]

If consumers use selectors, check `selectorAware` in the mapping so selectors translate into filters on auto-created subscription queues. Do not enable the default mapping and assume all custom Virtual Topic variants work automatically.

### 6.3. Destination Cache

The OpenWire acceptor caches recently used destinations to avoid repeated lookups. Default is 16; increase to 64 if workloads hit many destinations and profiling confirms significant lookup/cache churn:

```xml
<acceptor name="openwire">
  tcp://0.0.0.0:61616?protocols=OPENWIRE;openWireDestinationCacheSize=64
</acceptor>
```

The value must be a power of 2. This is an OpenWire-path optimization, not a cap on how many queues/addresses the broker can create. [5]

### 6.4. Connection Inactivity

The OpenWire inactivity monitor uses heartbeats/keepalives and read-inactivity timeouts to detect dead connections. Artemis documentation states `maxInactivityDuration` defaults to 30,000 ms and initial delay defaults to 10,000 ms. During client-broker negotiation, the shorter interval may be selected. [5]

Test with:

- Idle connections across firewalls/NATs.
- Long GC pauses.
- Broker overload or connection storms.
- Client reconnect after network partitions.
- Heartbeat timeouts and duplicate/recovered transactions.

Do not set inactivity timeouts too low just for faster failure detection; brief pauses or GC can trigger disconnect storms.

## 7. Option B: Switching to Artemis Native JMS 2.0 While Keeping javax.jms

This is an important intermediate choice if applications have not yet moved to Jakarta.

### 7.1. Maven Dependency

```xml
<dependency>
  <groupId>org.apache.artemis</groupId>
  <artifactId>artemis-jms-client</artifactId>
  <version>2.57.0</version>
</dependency>
```

Artemis 2.57.0 documents `org.apache.artemis:artemis-jms-client` for JMS 2.0. [3]

### 7.2. Swapping the Provider Factory While Keeping the JMS Namespace

Code imports the Artemis factory:

```java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.Session;

ConnectionFactory factory =
        new ActiveMQConnectionFactory(
                "tcp://artemis-host:61617");

Connection connection = factory.createConnection();
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
```

Compared to OpenWire:

| Component | OpenWire | Artemis Native JMS 2.0 |
|---|---|---|
| Factory class | `org.apache.activemq.ActiveMQConnectionFactory` | `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory` |
| API imports | `javax.jms.*` | `javax.jms.*` |
| Maven group/artifact | `org.apache.activemq:activemq-client` | `org.apache.artemis:artemis-jms-client` |
| Protocol | OpenWire | Core |
| Client URL | Classic transport URI | Artemis client URI |

JMS business code like `createSession`, `createProducer`, `createConsumer`, `commit`, and `rollback` remains largely unchanged. Changes focus on the factory, dependencies, connection options, JNDI, and Classic-specific extensions.

### 7.3. No Need to Change Source Namespace Just to Drop OpenWire

If an app uses `javax.jms`, Artemis native JMS 2.0 provides an independent provider/protocol switch. Once stable on the native client, you can schedule the Jakarta upgrade in a separate release. Decoupling these two changes makes rollback and root-cause analysis much simpler.

## 8. Option C: Artemis Native Jakarta Messaging

### 8.1. Maven Dependency

```xml
<dependency>
  <groupId>org.apache.artemis</groupId>
  <artifactId>artemis-jakarta-client</artifactId>
  <version>2.57.0</version>
</dependency>
```

Artemis 2.57.0 documentation recommends this artifact for Jakarta Messaging 3.x. [3]

### 8.2. Factory and API Namespace

```java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.Session;

ConnectionFactory factory =
        new ActiveMQConnectionFactory(
                "tcp://artemis-host:61617");

Connection connection = factory.createConnection();
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
```

All `javax.jms.*` imports in source must change to `jakarta.jms.*`. Identical simple interface names do not make the two packages binary compatible.

### 8.3. Framework/Application Server Must Share the Namespace

Before choosing the Jakarta client, check:

- Whether your Spring Framework/Spring Boot version uses `jakarta.jms`.
- Whether your application server provides the matching Jakarta Messaging API.
- Whether JNDI resource factories use the right Artemis classes.
- Whether the JMS connection factory is container-managed or app-created.
- Whether the transaction manager enlists JMS resources properly.
- Whether legacy integration libraries still reference `javax.jms`.

Do not add both JMS APIs just to "make it compile". If a framework expects `javax.jms` while a provider bean implements `jakarta.jms.ConnectionFactory`, they are not interchangeable.

## 9. A Producer/Consumer Test Harness to Compare All Three Options

The same business logic should share identical payloads, destinations, transactions, and acknowledgments, changing only the provider client/protocol.

### 9.1. Transacted Consumer Sample

The business logic below keeps essentially the same structure across all three options. `javax.jms` namespace example:

```java
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

public final class TransactedConsumer {
    public static void consumeOne(ConnectionFactory factory)
            throws Exception {

        Connection connection = factory.createConnection();
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        MessageConsumer consumer = null;

        try {
            Queue queue = session.createQueue("migration.orders");
            consumer = session.createConsumer(queue);
            connection.start();

            Message message = consumer.receive(5000L);
            if (message == null) {
                session.rollback();
                return;
            }

            if (!(message instanceof TextMessage text)) {
                throw new IllegalArgumentException(
                        "Expected TextMessage");
            }

            String eventId = message.getStringProperty("eventId");
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("Missing eventId");
            }

            processIdempotently(eventId, text.getText());
            session.commit();
        } catch (Exception failure) {
            try {
                session.rollback();
            } catch (Exception rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        } finally {
            if (consumer != null) {
                consumer.close();
            }
            session.close();
            connection.close();
        }
    }

    private static void processIdempotently(
            String eventId, String body) {
        // Demo placeholder: production uses an inbox/unique key
        // and commits business side effects keyed by eventId.
        System.out.println("PROCESS " + eventId + " " + body);
    }
}
```

To use native Jakarta, change imports to `jakarta.jms.*` and compile in a module using `artemis-jakarta-client`. Because the factory is passed in as `ConnectionFactory`, processing logic does not depend on a concrete factory class.

### 9.2. Do Not Benchmark by Creating a Connection per Message

The snippet above creates a connection/session for clarity of lifecycle, but throughput benchmarks must reuse connections/sessions/producers/consumers using a realistic concurrency model. Opening a connection per message measures connection handshakes and resource churn rather than message throughput.

### 9.3. Attach Stable Event IDs

Every message should carry an immutable `eventId`. Reuse the same event IDs across rollback/failover tests to reconcile:

- Was the message sent successfully?
- Was it received twice?
- Did the consumer commit the transaction?
- Was the business side effect duplicated?
- After a broker restart, which events were recovered/replayed?

Do not use `JMSMessageID` as a business idempotency key if the application can republish the same event with a fresh `JMSMessageID`.

## 10. Differences to Inventory Before Dropping OpenWire

OpenWire compatibility reduces initial edits, but it does not replace a compatibility audit. Catalog every API and feature used by the application.

| Category | Test Question | Risk When Switching Native |
|---|---|---|
| API namespace | `javax.jms` or `jakarta.jms`? | Compile/runtime mismatch |
| Factory extensions | Does code call Classic-specific `ActiveMQConnectionFactory` methods? | Missing or differently named properties |
| URI options | Are `failover:`, `wireFormat.*`, or `jms.*` options used? | Artemis native URIs use a different option set |
| Destinations | Are physical queue/topic names mapped automatically? | Address/queue/routing-type may differ |
| Virtual Topics | Custom consumer queue prefixes or wildcards? | Must configure mappings/queue bindings |
| Advisories | Do apps listen to `ActiveMQ.Advisory.*`? | Must verify advisory support/behavior |
| Message groups | `JMSXGroupID`/group-close semantics used? | Test grouping, reassignment, and ordering |
| Selectors | Complex SQL selectors/special property types? | Test parsing/evaluation and subscription filters |
| Body types | `ObjectMessage`, `MapMessage`, `BytesMessage`, custom serialization? | Class compatibility/deserialization policies |
| Delivery | Priority, TTL, scheduled delivery, redelivery delay? | Policies and timing differ across providers |
| Transactions | Local transactions, XA, transacted sessions? | Enlistment/recovery/config differ |
| Temp destinations | Temporary queues/topics and request/reply? | Lifetime and cleanup differ |
| Durable subscriptions | Client ID, subscription name, shared durable? | Subscription identity/backlog migration |
| Failover | Classic failover URI, discovery, reconnect? | Topology/reconnect behavior differs |
| Management | JMX MBean names, advisories, management scripts? | Classic tooling no longer works as-is |
| Security | TLS, truststores, credentials, authorization? | Acceptor/role/permission mappings differ |
| Performance | Prefetch, producer windows, flow control? | Similarly named options may have different semantics |

### 10.1. ObjectMessage and Java Serialization

If the system uses `ObjectMessage` with custom Java classes, do not assume all client and broker versions share identical classpaths or deserialization policies. Native clients may enforce deserialization allow/deny lists, and message bodies remain tightly coupled to class versions.

For long-term migration, prefer versioned data contracts such as JSON, Avro, or Protobuf inside `TextMessage`/`BytesMessage` with schema compatibility tests. If `ObjectMessage` must remain, check classpaths, classloaders, serialization filters, and security policies on both producers and consumers.

### 10.2. XA and Transaction Managers

If the application uses XA/JTA, do not stop at testing local transacted sessions. Verify:

- Enlistment of the JMS resource into the transaction manager.
- Prepare/commit/rollback.
- Broker restart between prepare and commit.
- Recovery scans after application restarts.
- Heuristic outcomes and transaction log retention.
- The native provider's `XAConnectionFactory`.

Never conclude XA works just because `Session.commit()` passed in a smoke test. XA is its own compatibility gate.

### 10.3. JNDI

Classic and Artemis use different JNDI initial context factories. If the app uses JNDI, inventory `java.naming.factory.initial` and binding names `connectionFactory.*`, `queue.*`, and `topic.*`.

Artemis has its own client-side JNDI factory; documentation specifies `org.apache.activemq.artemis.jndi.ActiveMQInitialContextFactory`. [7]

Do not merely swap the URL in a properties file while overlooking provider factories, destination bindings, or naming conventions.

## 11. Destination Model: JMS Queue/Topic vs. Artemis Address/Queue

Classic typically exposes queues and topics directly by destination name. Artemis uses an address, queue, and routing-type model:

- A JMS Queue usually maps to an `anycast` address/queue.
- A JMS Topic usually maps to a `multicast` address with subscription queues.
- A single address can hold multiple queues/bindings.
- Address/queue names and routing types must be provisioned properly when not using auto-create.

Therefore, testing that a producer can send to `migration.orders` is insufficient. You must verify consumers bind to the intended queue, routing type, and durable subscription.

### 11.1. Provision Destinations Before Shifting Traffic

In staging, provision addresses/queues/topics using approved admin tooling or constrained auto-create policies. Verify:

- Address exists.
- Routing type is right (`anycast` or `multicast`).
- Queue binding has the exact name.
- Durability, filters, and dead-letter/expiry policies match.
- Producers and consumers see the same logical destination.
- Send/consume authorizations are configured separately.

Do not enable broad auto-create across production addresses without clear quotas/permissions; a destination typo can silently spin up garbage queues/addresses without immediate errors.

### 11.2. Message Groups and Ordering

If `JMSXGroupID` is used, test that messages for the same group pin to the same consumer as expected, how group ownership transfers when a consumer closes/disconnects, and within what scope ordering holds. Artemis supports message grouping via group identifiers, but test across your actual chosen protocol/client path. [8]

### 11.3. Topic Subscriptions

For durable/shared durable subscriptions, preserve:

- Client ID (where required by the subscription type).
- Subscription name.
- Durable/shared mode.
- Selector.
- Topic/address mapping.
- Subscription backlog.

Do not delete durable subscriptions to "clean up" during migration; doing so can destroy backlogs that still need processing.

## 12. Phased Migration Process

### Phase 0 — Inventory and Baseline

Catalog producers, consumers, application versions, client dependencies, API namespaces, broker URLs, destinations, and feature usage. Capture baselines:

- Producer accepted/committed rate.
- Consumer completion rate.
- p50/p95/p99 latency.
- Queue depth and oldest outstanding age.
- Redelivery, DLQ, expiry.
- Memory, disk/store, journal/page, CPU.
- Failover/reconnect time.
- Business event counts/unique IDs.

Never migrate production without a comparable baseline.

### Phase 1 — Migrate Broker, Keep OpenWire

1. Deploy Artemis and configure the OpenWire acceptor.
2. Keep Classic client dependencies on their exact tested versions.
3. Create destinations and security policies on Artemis.
4. Shift one canary producer/consumer over OpenWire.
5. Run the compatibility test matrix.
6. Measure latency/throughput/resource pressure.
7. Expand by application group.

This phase verifies **the Artemis broker with OpenWire clients**. Do not simultaneously change provider libraries, API namespaces, and broker policies.

### Phase 2 — Migrate an Application to Artemis Native JMS

1. Create a separate branch/build profile or module for the native client.
2. Swap the dependency to `artemis-jms-client` if keeping `javax.jms`.
3. Update provider factory/connection URI/JNDI.
4. Re-run functional, transaction, failure, and performance tests.
5. Canary a single rollback-capable instance/consumer group.
6. Compare metrics against the OpenWire baseline.
7. Roll out per application rather than across the entire fleet at once.

### Phase 3 — Migrate javax.jms to jakarta.jms If Needed

This is a dedicated source/framework change:

1. Upgrade framework/application server to Jakarta-compatible versions.
2. Update imports and dependencies to `artemis-jakarta-client`.
3. Update JNDI/provider wiring.
4. Run compile + integration tests.
5. Test transaction managers, MDB/listener containers, and shutdown lifecycles.
6. Canary and roll out.

Not every application has to move to Jakarta at once. Applications remaining on `javax.jms` can continue using Artemis native JMS 2.0 if that fits their dependency/framework constraints.

### Phase 4 — Retire OpenWire Once Zero Clients Remain

Disable the OpenWire acceptor only when:

- No application connections remain on OpenWire.
- No jobs/scripts/bridges/legacy services use Classic clients.
- Broker metrics/logs show zero OpenWire connections across a sufficiently long observation window.
- The rollback window has closed or an equivalent fallback exists.
- Security/firewalls are updated.
- Performance and business SLOs are stable on native clients.

Do not remove the acceptor just because a few newer services moved to native.

## 13. Cutover and Rollback Must Never Lose Messages

### 13.1. One Logical Queue Is Not Automatically Two Synced Broker Queues

Classic and Artemis brokers have separate persistence stores. If producers send some messages to Classic and others to Artemis, the two queues do not merge automatically. If consumers run on both brokers, work splits across two independent backlogs.

Before cutover, define ownership clearly:

- The old broker is owner until the freeze timestamp.
- Post-cutover, the new broker is owner.
- Which events were accepted/committed on which broker?
- How will old backlogs be drained, bridged, or replayed?
- Will rollback need to move messages back to the old broker?

### 13.2. Queue Cutover Procedure

1. Put producers into maintenance/admission control to halt new events during the cutover window.
2. Wait for open producer transactions/sends to finish.
3. Capture read-only counts and lists of pending/in-flight business IDs on the old broker.
4. Drain old consumers or move the backlog via a tested bridge/replay.
5. Verify the old broker holds zero unprocessed in-scope messages.
6. Switch producer endpoints to Artemis.
7. Start the chosen native/OpenWire consumers.
8. Send a canary event with a known ID and verify one business completion.
9. Reopen ingress.
10. Monitor accepted/completed rates, oldest age, redelivery, DLQs, and duplicate IDs.

If backlog cannot drain within the maintenance window, you need a clearly designed bridge/replay workflow with idempotency. Never copy journal files directly between two broker implementations.

### 13.3. Rollback Once Messages Exist on Artemis

Rollback is not merely changing `BROKER_URL` back to Classic:

- Stop new producers so Artemis backlog stops growing.
- Identify which messages Artemis received and which completed business processing.
- Drain Artemis or move/replay remaining messages back to Classic via a controlled mechanism.
- Use stable `eventId`/inbox tables to prevent duplicates.
- Reopen Classic producers/consumers only after backlog ownership is clear.
- Reconcile accepted, completed, failed, DLQ, and outstanding counts after rollback.

If both brokers accept traffic simultaneously without idempotency/reconciliation, duplicates or lost events can occur even when each broker behaves normally.

## 14. Mandatory Test Matrix Before Production

| Test Group | Scenario | Pass Criteria |
|---|---|---|
| Connectivity | Each client connects to the right acceptor | Correct protocol, auth, TLS |
| Queue | Persistent producer, competing consumers | No lost events; valid completions |
| Topic | Non-durable/durable/shared durable | Subscriptions/backlogs accurate |
| Selectors | Property types and complex selectors | Same message subset selected |
| Priority/TTL | Priority, expiration, scheduled delivery | Ordering/expiry per contract |
| Transactions | Commit, rollback, crash before commit | Proper recovery/redelivery |
| XA | Prepare, broker restart, recovery scan | Transaction manager recovers properly |
| Redelivery | Consumer crash and retry | Delivery count/DLQ policy enforced |
| Message groups | Multiple groups, consumer restart | Ordering/group reassignment valid |
| Virtual Topics | Topic producer, multiple consumer groups | Each group receives exact copies |
| Advisories | Producer/consumer create-close | Apps receive required advisories |
| Temporary destinations | Request/reply and connection close | Temporary resources cleaned up |
| ObjectMessage | Class/version/serialization filters | No class errors or security violations |
| Failover | Broker restart/network partition | Reconnects within RTO, no lost business events |
| Security | TLS, credentials, roles/permissions | Least privilege and cert validation |
| Performance | Steady, burst, sustained overload | Latency/throughput/resource SLOs met |
| Management | Metrics, JMX, alerts, scripts | Runbooks work on Artemis |

### 14.1. Passing Means More Than "Client Connected"

A migration test passes when:

- Producer sends/commits are confirmed per exact semantics.
- Consumers receive the right events and commit.
- Zero duplicate business effects occur.
- Rollback/redelivery operates per policy.
- Destinations and subscriptions are mapped accurately.
- Metrics/alerts reflect the target broker.
- Broker restarts/failovers stay within agreed RTO/RPO.
- Security and authorization are verified.
- Performance meets SLOs across all three load shapes.

## 15. Observability and Operations After Changing Clients

After migrating to Artemis, Classic admin tools are no longer the source of truth. Standardize dashboards around business metrics and Artemis management:

- Connection counts by protocol (OpenWire/Core).
- Producer/consumer counts per address/queue.
- Queue depth, delivering, scheduled, DLQ, expiry.
- Accepted/acknowledged/completed rates.
- Oldest outstanding age and E2E latency.
- Redeliveries/rollbacks.
- Memory, journal/store, paging/disk.
- Reconnects/failovers and connection churn.
- Client versions, app versions, broker version.

OpenWire traffic can be traced with logger `org.apache.activemq.artemis.core.protocol.openwire.OpenWireConnection` when investigating command exchanges; enable TRACE only briefly and under control as logs can grow very large. [5]

Do not take Classic JMX metric names and map them mechanically to Artemis. Define SLIs from business semantics first, then map each corresponding broker metric.

## 16. Common Migration Errors

| Symptom | Common Cause | Remediation |
|---|---|---|
| `ClassNotFoundException: javax.jms...` | JMS API/client dependency missing from classpath | Inspect dependency tree and namespace |
| `ClassCastException` between `javax.jms` and `jakarta.jms` | Mixing two API namespaces | Pick the matching client artifact and framework namespace |
| OpenWire client timeout on connect | Acceptor lacks `OPENWIRE`, wrong port/firewall/TLS | Check acceptor and protocol |
| Artemis native client protocol mismatch | Connecting to an OpenWire-only acceptor | Enable `CORE` or use the right acceptor |
| Producer sends ok, consumer gets nothing | Wrong destination/routing type/binding | Check address, queue, `anycast`/`multicast` |
| Virtual Topic consumer receives nothing | Wildcard/prefix mapping mismatch | Configure `virtualTopicConsumerWildcards`, selector mapping |
| Advisory app stops working | Advisory support or management visibility differs | Check `supportAdvisory` and `suppressInternalManagementObjects` |
| Failover behaves differently from Classic | URI/topology/discovery differences | Test reconnect/HA specifically per protocol/client |
| Duplicates after rollback | DB side effects committed before JMS ACK | Inbox/idempotency keyed by `eventId` |
| Performance degradation | Different persistence, transactions, prefetch/window, payloads | Benchmark with matching semantics and tune one variable at a time |
| JMX scripts fail | MBean names/operations differ across brokers | Switch to Artemis management API/JMX |
| Rollback loses backlog | Only switched endpoint, abandoned messages on Artemis | Drain/bridge/replay and reconcile ownership |

## 17. Decision Checklist

- [ ] Separated API namespace from wire protocol.
- [ ] Know whether apps use Classic `javax.jms`, Artemis JMS 2.0, or Jakarta Messaging 3.x.
- [ ] Verified minimum/actual Classic OpenWire client versions against target Artemis.
- [ ] Decided per application: keep OpenWire, Artemis native JMS 2.0, or Artemis Jakarta client.
- [ ] Configured `OPENWIRE` or `CORE` explicitly on Artemis acceptors.
- [ ] Kept both Artemis JMS client artifacts out of the same module classpath.
- [ ] Inventoried provider-specific APIs, JNDI, URI options, and destination semantics.
- [ ] Verified Virtual Topics/advisories/message groups/selectors/temporary destinations if used.
- [ ] Tested local transactions, XA if used, rollbacks, redelivery, and DLQs.
- [ ] Benchmarked with identical delivery mode, transactions, payloads, and concurrency.
- [ ] Established cutover ownership and a rollback/replay plan for backlogs.
- [ ] Verified TLS, authentication, authorization, and observability on the new broker.
- [ ] Retire OpenWire only after confirming zero client dependencies remain.

## 18. Conclusion

**Keeping OpenWire** is the broker migration option requiring the fewest application changes: Classic JMS clients remain on `javax.jms`, and Artemis speaks OpenWire. It works well for phased migrations, provided you test Classic extensions/semantics your apps depend on.

**Artemis native JMS 2.0** lets you swap the provider and protocol to Core while keeping `javax.jms`. **Artemis native Jakarta** uses `jakarta.jms` and fits frameworks/apps ready for Jakarta. The two native choices have distinct dependencies and must not be mixed in the same module.

A risk-reducing roadmap typically follows:

1. Migrate the broker while keeping OpenWire for legacy apps.
2. Migrate applications individually to Artemis native JMS 2.0 or Jakarta based on compatibility.
3. Disable OpenWire only after connection inventories confirm zero remaining clients on the protocol.
4. Use stable event IDs, idempotency, draining, and reconciliation so cutover/rollback never lose or duplicate business work.

## 19. Official References

1. [Apache Artemis — Protocols and Interoperability](https://artemis.apache.org/components/artemis/documentation/latest/protocols-interoperability.html) — OpenWire client compatibility, Core protocol, and acceptor configuration.
2. [Apache Artemis — Core Architecture](https://artemis.apache.org/components/artemis/documentation/latest/architecture.html) — JMS/Jakarta facade translated to Core operations; distinguishing JMS API from wire protocol.
3. [Apache Artemis — The Client Classpath](https://artemis.apache.org/components/artemis/documentation/latest/client-classpath) — Maven artifacts `artemis-jms-client` and `artemis-jakarta-client` for Artemis 2.57.0.
4. [Apache Artemis — Migration: Connectors](https://artemis.apache.org/components/artemis/migration-documentation/connectors.html) — mapping Classic transport connectors to Artemis acceptors.
5. [Apache Artemis — OpenWire](https://artemis.apache.org/components/artemis/documentation/latest/openwire.html) — advisories, inactivity monitoring, destination cache, and Virtual Topic consumer mapping.
6. [ActiveMQ Classic — Configuring Wire Formats](https://activemq.apache.org/components/classic/documentation/configuring-wire-formats) — OpenWire URI options and the `wireFormat.` prefix.
7. [Apache Artemis — Using JMS or Jakarta Messaging](https://artemis.apache.org/components/artemis/documentation/latest/using-jms) — Artemis JNDI factory and client connection configuration.
8. [Apache Artemis — Message Grouping](https://artemis.apache.org/components/artemis/documentation/latest/message-grouping.html) — group identifiers and consumer pinning semantics.
