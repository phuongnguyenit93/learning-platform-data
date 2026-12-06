# Building a Compatibility Matrix for Brokers, Clients, JDKs, and JMS API Versions

> **Scope:** Apache ActiveMQ Classic and Apache Artemis in Java systems using queues, topics, asynchronous messaging, and JMS/Jakarta Messaging. Version lines are referenced against Apache documentation as of **November 17, 2026**. Always verify the release page before deploying, as JDK requirements, library versions, and feature support levels may change in subsequent patch releases.

## 1. Why Build a Compatibility Matrix?

A Java application may compile cleanly and still fail to connect to the broker, or connect successfully yet misbehave on a JMS feature. That is because *compatibility* encompasses **four independent layers**:

1. **Broker:** the actual product and release running, such as ActiveMQ Classic 5.19.12, Classic 6.4.0, or Artemis 2.57.0.
2. **JDK:** the Java version running the broker process and the Java version running the client application process. The two processes may run on different JDKs.
3. **Java API:** `javax.jms` or `jakarta.jms`, along with the JMS 1.1, JMS 2.0, or Jakarta Messaging 3.x level implemented by the library.
4. **Network protocol:** OpenWire, Artemis Core, AMQP 1.0, STOMP, etc. Broker and client must speak the *same protocol*, even if the two sides use different Java APIs.

For example, a client using `jakarta.jms.ConnectionFactory` cannot automatically talk to any broker whose documentation mentions "Jakarta." It requires a **client provider** that implements that interface and speaks a protocol supported by the broker. Conversely, if a broker supports OpenWire, an older `javax.jms` application can continue communicating over the network even if a newer broker uses `jakarta.jms` on the Java side.

## 2. Distinguishing JMS, Jakarta Messaging, and Wire Protocols

| API Specification | Java Package | Notable Points | How to Read When Choosing Libraries |
|---|---|---|---|
| JMS 1.1 | `javax.jms` | `Connection` → `Session` → `MessageProducer`/`MessageConsumer` model; queues, topics, acknowledgment, transactions | Common in legacy Java EE applications and older ActiveMQ Classic setups |
| JMS 2.0 | `javax.jms` | Adds simplified API `JMSContext`, `JMSProducer`, `JMSConsumer`, and features like delivery delay and shared subscriptions | Must verify which methods the **provider** has actually implemented |
| Jakarta Messaging 2.0 | `javax.jms` | Specification name moved to Jakarta EE while retaining the old namespace | Do not infer from "Jakarta" in the version name that the package is `jakarta.jms` |
| Jakarta Messaging 3.0/3.1 | `jakarta.jms` | Changes Java namespace from `javax.jms` to `jakarta.jms`; fits modern Jakarta EE stacks | Must use a Jakarta client library version aligned with the application framework |

**Three common pitfalls:**

- `javax.jms.ConnectionFactory` and `jakarta.jms.ConnectionFactory` are **two different Java types**. You cannot cast between them; changing a single `import` line while keeping an old provider causes compilation or classloading errors.
- JMS and Jakarta Messaging define **application APIs and semantics**, not a shared TCP wire protocol. OpenWire, Core, and AMQP 1.0 are the protocols connecting client and broker.
- A "supports Jakarta Messaging 3.1" label **does not automatically guarantee every feature**. In particular, ActiveMQ Classic 5.18+/6.x lists several JMS 2.0/Jakarta Messaging 3.1 features as *partial*; you must check every feature you intend to use.

Connection layer diagram:

```text
Java Application
   |
   +-- import javax.jms.* or jakarta.jms.*       [API]
   |
   +-- ActiveMQ / Artemis / AMQP JMS provider    [Client library]
                    |
                    +-- OpenWire / Core / AMQP 1.0   [Network protocol]
                                      |
                             Classic or Artemis      [Broker]
```

## 3. Compatibility Table: **Broker ↔ JDK ↔ JMS**

The table below takes representative release lines from the official download pages. The JDK column refers to the **JVM running the broker**, not an automatic guarantee for every client application. Notation `[11,23)` in Apache documentation means from Java 11 up to, but not including, Java 23.

| Broker and Release Line | Broker JVM JDK Stated on Download Page | Dominant API/Namespace in Line | Typical Java Client | Status and Notes |
|---|---|---|---|---|
| **Classic 5.16.x** | Java 8 | JMS 1.1, `javax.jms` | `activemq-client` 5.16.x | Legacy line, no longer maintained; useful for identifying legacy systems |
| **Classic 5.17.x** | `[11,23)` | JMS 1.1, `javax.jms` | `activemq-client` 5.17.x | Older line, no longer maintained |
| **Classic 5.18.x** | `[11,23)` | Native broker `javax.jms`; client adds partial JMS 2.0, transition Jakarta client from 5.18.1 | `activemq-client` or `activemq-client-jakarta` | End-of-life line; JMS 2.0/3.1 support incomplete |
| **Classic 5.19.x**; e.g., **5.19.12** | `[11,23)`; 5.19.12 lists Java 11, 17, 21 | Broker compatible with JMS 1.1/`javax.jms`; clients available for `javax.jms` and `jakarta.jms` | `activemq-client` or `activemq-client-jakarta` | Active line at reference time; reasonable choice when staying on Classic 5.x |
| **Classic 6.0–6.2.x** | `[17,23)` | `jakarta.jms`, **partial** Jakarta Messaging 3.1/JMS 2.0 support | `activemq-client` 6.x | These lines are unmaintained; do not substitute 5.x `activemq-client-jakarta` |
| **Classic 6.3–6.4.x**; e.g., **6.4.0** | `[17,26)`; 6.4.0 lists Java 17, 21, 25 | `jakarta.jms`, **partial** Jakarta Messaging 3.1/JMS 2.0 support | `activemq-client` 6.3/6.4 | Active line at reference time; review the list of implemented JMS 2.0 features |
| **Artemis 2.57.0** | Java **17+** per release announcement | Two client variants: JMS 2.0/`javax.jms` and Jakarta Messaging 3.x/`jakarta.jms` | `artemis-jms-client` or `artemis-jakarta-client` | Artemis uses Core protocol for both providers; new Maven groupId as of 2.57.0 |

*(Wait—check line 57 of VI carefully: VI says `Maven groupId mới từ 2.57.0` — let's translate faithfully! Never alter factual claims in VI, translate literally: `new Maven groupId as of 2.57.0` or `Maven groupId new since 2.57.0`.)* Let's fix that in the content below right now before calling `write_file`.

**Notes on using this table:**

- The JDK ranges above reflect the **Apache-published matrix for Classic lines** or **Artemis's minimum requirement**. Java 17+ for Artemis does not mean every future Java version has been tested; choose an LTS version validated by the project.
- The product names Artemis and Classic are not two version series of the same broker. Never deduce that "Artemis 2.57" equals "Classic 6.4" or that their broker configuration files can be swapped.
- Always fetch the latest release details when preparing an upgrade. Patch releases can change underlying libraries, TLS settings, authentication behavior, or compatibility without changing the major version number.
- Running `activemq-client` 5.x on Java 17 does not turn its API into `jakarta.jms`; the namespace depends on the selected **artifact**.

## 4. Java Client Library Selection Table

| Application Needs | Sample Maven Coordinates | Application Namespace | Typical Protocol | Key Constraints |
|---|---|---|---|---|
| Classic 5.19 with legacy API | `org.apache.activemq:activemq-client:5.19.12` | `javax.jms` | OpenWire | Fits legacy JMS code; JMS 2.0 support is partial only |
| Classic 5.19 with new Jakarta code | `org.apache.activemq:activemq-client-jakarta:5.19.12` | `jakarta.jms` | OpenWire | **Remote client only**; do not place in the same JVM as `activemq-client` 5.x or an embedded 5.x broker based on `javax.jms` |
| Classic 6.4 | `org.apache.activemq:activemq-client:6.4.0` | `jakarta.jms` | OpenWire | From Classic 6.x onward, the transition module `activemq-client-jakarta` was removed |
| Artemis 2.57, JMS 2.0 | `org.apache.artemis:artemis-jms-client:2.57.0` | `javax.jms` | Artemis Core | Uses Artemis's JMS provider; points to an Artemis acceptor supporting Core |
| Artemis 2.57, Jakarta Messaging | `org.apache.artemis:artemis-jakarta-client:2.57.0` | `jakarta.jms` | Artemis Core | Suitable for modern Jakarta EE/Spring applications |
| JMS client over AMQP 1.0 | Choose an AMQP JMS provider matching the API version, such as Apache Qpid JMS | Depends on library version: `javax.jms` or `jakarta.jms` | AMQP 1.0 | Good when provider independence is desired, though message/destination mapping still requires testing |

**Maven change prone to errors when upgrading Artemis:** official **2.57.0** documentation uses groupId `org.apache.artemis`. Examples for older Artemis releases may use `org.apache.activemq`. When upgrading, update both **groupId** and **version** according to the actual release documentation. The implementation class package, such as `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory`, **does not necessarily change with the Maven groupId**.

Do not place multiple versions of the same client provider on the classpath to "increase compatibility." If two modules pull in different versions of the same API or implementation class, `NoSuchMethodError`, `ClassCastException`, or `LinkageError` can occur.

## 5. **Client ↔ Broker** Table by Actual Protocol

Legend: **✓** = documented connection path; **△** = potentially suitable but requires verifying protocol, version negotiation, and features; **✕** = not directly supported via that client's protocol. This is a **connectivity** table, not a certification of full JMS semantics.

| Outbound Client / Protocol | Classic 5.19.x | Classic 6.4.x | Artemis 2.57.0 | Explanation |
|---|:---:|:---:|:---:|---|
| Classic `activemq-client` 5.x / OpenWire | ✓ | △ | ✓ | Native to Classic 5.x; Artemis documents OpenWire library support from Classic 5.12.x upward; test separately against Classic 6.x |
| Classic `activemq-client-jakarta` 5.18.1+/5.19.x / OpenWire | ✓ | △ | △ | Intended for remote broker connections only; app API is `jakarta.jms` while wire protocol remains OpenWire |
| Classic `activemq-client` 6.x / OpenWire | △ | ✓ | △ | Native to Classic 6.x; connecting backward to Classic 5.x or across to Artemis requires validation and interop testing |
| Artemis `artemis-jms-client` or `artemis-jakarta-client` / Core | ✕ | ✕ | ✓ | Classic does not implement Artemis Core; changing `import` does not turn Core into OpenWire |
| AMQP 1.0 provider / AMQP 1.0 | ✓ | ✓ | ✓ | Both broker families support AMQP 1.0 when the appropriate connector/acceptor is enabled |

For this table to hold in practice, **the broker must open the right port and enable the right protocol**:

- Classic typically uses an OpenWire `transportConnector`, e.g., `tcp://broker-host:61616`; AMQP can be configured separately at `amqp://broker-host:5672`.
- Artemis has `acceptor` elements for Core, OpenWire, AMQP, etc. A single acceptor can enable multiple protocols, e.g., `tcp://0.0.0.0:61616?protocols=CORE,OPENWIRE,AMQP`, or separate acceptors/ports can be used.
- Port numbers are **configuration examples**, not an automatic way to identify a protocol. Both ends using port 61616 does not prove they are compatible.

### Differences to Test When Crossing Between the Two Brokers

| Item | Why a Successful Connection Still Does Not Guarantee Compatibility |
|---|---|
| Queues and topics | Artemis maps JMS queues/topics to addresses with routing types like `ANYCAST`/`MULTICAST`; destination names and auto-create rules must match configuration |
| Durable subscriptions | Verify `clientID`, subscription names, reconnect behavior, and retained backlogs |
| Acknowledgment and redelivery | `CLIENT_ACKNOWLEDGE`, rollback, and redelivery may follow different provider/broker policies |
| Transactions/XA | Connecting does not prove XA enlistment, commit, rollback, or recovery work properly |
| DLQ and retries | Retry intervals, delivery attempt counts, dead-letter queue names, and routing policies are broker configurations, not fully standardized by JMS |
| Headers, selectors, and message body | Verify `JMSCorrelationID`, `JMSXGroupID`, selectors, `TextMessage`/`BytesMessage`; over AMQP, check message transformation mechanisms |
| TLS and login | A matching protocol client still fails if truststores, authentication schemes, or send/consume permissions are incompatible |

Specifically, Classic using AMQP 1.0 offers `native`, `raw`, and `jms` transformer strategies; if the goal is to read corresponding JMS contents rather than an AMQP byte wrapper, check the `jms` option in the Classic documentation. Do not conclude payload compatibility merely from sending one simple text message successfully.

## 6. Selecting Combinations by Scenario

### Scenario A — Java 11 Application Using `javax.jms`, Classic 5.19 Broker

Keep the `javax.jms` API and use `org.apache.activemq:activemq-client:5.19.12` over OpenWire. This avoids upgrading to Jakarta just because the broker received patch updates. If code uses JMS 2.0 `JMSContext`, verify each method individually because Classic 5.19 support is **partial**.

### Scenario B — Spring 6/Jakarta Application, Broker Still Classic 5.19

For remote connections, choose `org.apache.activemq:activemq-client-jakarta:5.19.12` and `import jakarta.jms.*`. This transition client enables a Jakarta application to communicate over OpenWire with a Classic 5.x broker. Do not deploy it in the same JVM as an embedded `javax.jms`-based Classic 5.x broker; a separate-process model is required.

### Scenario C — Classic 6.4 Broker and Java 17 Application

Choose `org.apache.activemq:activemq-client:6.4.0`; code uses `jakarta.jms.*`. Do not use the `activemq-client-jakarta` coordinates from Classic 5.x. Check the JMS 2.0 support list: operations such as asynchronous send with `CompletionListener`, delivery delay, or shared topic consumers should not be assumed complete merely because the Jakarta 3.1 API exists.

### Scenario D — Artemis 2.57 and Java 17/21 Application

If code uses `javax.jms.*`, choose `org.apache.artemis:artemis-jms-client:2.57.0`. If code uses `jakarta.jms.*`, choose `org.apache.artemis:artemis-jakarta-client:2.57.0`. Both are providers using Artemis Core when connecting directly to Artemis; do not use them to connect to Classic. If cross-product interoperability is needed, consider OpenWire or AMQP 1.0 per the protocol matrix.

## 7. Hands-On Verification: Artemis 2.57 with Jakarta Messaging

Assume an Artemis broker is running at `tcp://localhost:61616`, the acceptor enables `CORE`, queue `orders.demo` exists with routing type `ANYCAST` (or the broker allows auto-creation), and an account has send/consume permissions. The following Java snippet verifies an **Artemis 2.57 + JDK 17 + `jakarta.jms` + Core** combination.

**Dependency section in `pom.xml`:**

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.artemis</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>2.57.0</version>
    </dependency>
</dependencies>
```

**Class `ArtemisCompatibilityDemo.java`:**

```java
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public class ArtemisCompatibilityDemo {
    public static void main(String[] args) {
        String username = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        if (username == null || password == null) {
            throw new IllegalStateException(
                "BROKER_USER and BROKER_PASSWORD must be configured");
        }

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://localhost:61616");

        try (JMSContext context =
                 factory.createContext(username, password, JMSContext.AUTO_ACKNOWLEDGE)) {
            Queue queue = context.createQueue("orders.demo");

            context.createProducer().send(queue, "order-123");
            String received =
                context.createConsumer(queue).receiveBody(String.class, 5000);

            if (!"order-123".equals(received)) {
                throw new IllegalStateException(
                    "Did not receive expected message: " + received);
            }
            System.out.println("PASS: Jakarta Messaging over Artemis Core");
        } finally {
            factory.close();
        }
    }
}
```

This test validates **connectivity, API type, routing to a queue, and basic send/receive**. It does not prove message durability, redelivery, XA, or DLQ. In real applications, reuse `ConnectionFactory` and avoid creating a new connection/consumer per message; this example illustrates a quick smoke check only.

To switch the example to Artemis's `javax.jms` variant, change the dependency to `artemis-jms-client` at version `2.57.0` and replace `import jakarta.jms.*` with `javax.jms.*`. **Do not** merely swap imports to move from Artemis to Classic: you must also change the provider factory and wire protocol.

## 8. Verifying the Matrix Before Upgrading

### 8.1. Static Verification Checklist

1. Record the exact **broker + patch version**, **client artifact + version**, **broker JDK**, **application JDK**, **JMS namespace**, and **protocol** in the deployment record.
2. Cross-check JVM requirements on the exact broker line's download page; cross-check **client** bytecode and transitive dependencies against the application JDK.
3. Inspect the classpath with `mvn dependency:tree` or equivalent: detect two providers/versions pulled simultaneously, unintended mixing of `javax.jms` and `jakarta.jms`, or `-all` jars mixed with individual Artemis jars.
4. Check acceptors/transport connectors, TLS, credentials, destination permissions, queue auto-creation behavior, and actual addresses.
5. For Classic 5.18+/6.x, list the **JMS 2.0/3.1 methods** actually invoked and check the feature implementation table; do not infer from the specification version name.

To interpret JDK errors, remember common class file versions: **52 = Java 8**, **55 = Java 11**, **61 = Java 17**, **65 = Java 21**. A class built for Java 17 will not run on JVM 11. Use `javap -verbose` on a class inside the actual jar to check its `major version` when needed.

### 8.2. Minimum Integration Test Suite

| Test Scenario | Observed PASS Condition |
|---|---|
| Login, TLS, and connection creation | Correct hostname/port/protocol, authentication succeeds; unauthorized accounts are properly rejected |
| Producer → queue → consumer | Payload and required headers reach the target destination and the message is consumed |
| Topic with durable subscription | A subscriber that disconnects and reconnects receives backlogged messages per policy |
| `CLIENT_ACKNOWLEDGE` and `AUTO_ACKNOWLEDGE` | Acknowledgment follows expected mode; unprocessed messages are not lost |
| Local transaction `commit`/`rollback` | Messages are confirmed or redelivered appropriately upon rollback |
| Redelivery and DLQ | After configured failure attempts, the message moves to the proper DLQ without unintended infinite loops |
| Reconnect / failover | Client recovers after broker restart or network drop within configured limits |
| Used JMS 2.0/Jakarta 3.x features | Methods execute properly without throwing `UnsupportedOperationException` or deviating from expected semantics |

If the architecture involves multiple client versions accessing one broker, run **each application version in an independent JVM** and test producer version A → consumer version B in both directions. Measure text and binary messages, selectors, expiration, priority, and header fields that the system actually depends on.

### 8.3. Results Tracking Matrix for Project Use

| Broker | Broker JDK | Client Artifact | App JDK | API Package | Wire Protocol | Features to Test | Result |
|---|---|---|---|---|---|---|---|
| Classic 5.19.12 | 17 | `activemq-client:5.19.12` | 11 | `javax.jms` | OpenWire | Queue, ack, rollback | Not run |
| Classic 5.19.12 | 17 | `activemq-client-jakarta:5.19.12` | 17 | `jakarta.jms` | OpenWire | Queue, topic, DLQ | Not run |
| Classic 6.4.0 | 21 | `activemq-client:6.4.0` | 17 | `jakarta.jms` | OpenWire | JMSContext, transaction, redelivery | Not run |
| Artemis 2.57.0 | 17 | `artemis-jakarta-client:2.57.0` | 21 | `jakarta.jms` | Core | Queue, durable topic, failover | Not run |

These sample rows illustrate **configuration combinations to evaluate**, not claims of completed testing. In real projects, record the exact patch version pinned in your BOM/lockfile, test environment, run date, and evidenced results.

## 9. Troubleshooting Common Compatibility Errors

| Symptom | First Suspect | Resolution |
|---|---|---|
| `UnsupportedClassVersionError` | Client jar or app built for a newer Java version than the running JVM | Check actual JDKs, `major version`, and release requirements; upgrade JVM or choose compatible artifact |
| `ClassNotFoundException: jakarta.jms...` or `NoClassDefFoundError` | Missing Jakarta API or wrong `javax.jms` provider selected | Align namespace across code, framework, and client dependency |
| `ClassCastException` between two `ConnectionFactory` instances | Mixing `javax.jms` and `jakarta.jms`, or multiple classloaders/providers | Use one consistent API family within each module/classloader |
| `NoSuchMethodError` / `LinkageError` | Duplicate jar versions, or BOM forcing mismatched API/provider versions | Inspect dependency tree and exclude conflicting dependencies |
| Timeout / "protocol mismatch" despite open port | Core client sending to an OpenWire-only connector, or vice versa | Check acceptor protocols and connection URL; do not guess from port number |
| `UnsupportedOperationException` on `JMSProducer` / shared consumer | Calling a JMS 2.0 feature not yet implemented by Classic | Check feature table for exact patch version; change API usage or consider another provider |
| Abnormal headers/body over AMQP | Difference in message mapping | Check AMQP transformer, message type, selectors, content type, and headers |
| Errors after upgrading to Artemis 2.57 | Maven dependency still uses old groupId, or Core handshake/auth changes | Switch Maven groupId to `org.apache.artemis` and read Core client upgrade notes |

## 10. Rules for Concluding Compatibility

A "broker – client" pair should be marked **verified** only when you can fully answer:

- **JDK:** Both the broker and application start on JDK versions compatible with all loaded jars.
- **API:** Code, framework, and provider share the `javax.jms` **or** `jakarta.jms` namespace; do not confuse "JMS 2.0" with "Jakarta 3.x."
- **Protocol:** Both sides support the same wire protocol, and port, encryption, and authentication settings match.
- **Behavior:** Features actually used by the application — queues, topics, acknowledgment, transactions, DLQ, failover — have passed integration tests.

For systems using ActiveMQ Classic and Artemis, version tables are the **starting point for selecting a configuration**; protocol- and message-behavior test results are the evidence needed to approve a production upgrade.

## Official Reference Documentation

1. Apache ActiveMQ Classic — [Download and Java/JMS Matrix by Line](https://activemq.apache.org/components/classic/download/).
2. Apache ActiveMQ Classic — [Jakarta Messaging 3.1 & JMS 2.0 Support](https://activemq.apache.org/components/classic/documentation/jms2) (including partially implemented features).
3. Apache ActiveMQ Classic — [AMQP 1.0 and JMS Mapping Strategies](https://activemq.apache.org/components/classic/documentation/amqp).
4. Apache Artemis — [Download, Version 2.57.0 and Java Requirements](https://artemis.apache.org/components/artemis/download/).
5. Apache Artemis — [The Client Classpath: Two Maven Clients JMS/Jakarta](https://artemis.apache.org/components/artemis/documentation/latest/client-classpath.html).
6. Apache Artemis — [Protocols and Interoperability](https://artemis.apache.org/components/artemis/documentation/latest/protocols-interoperability.html), covering OpenWire 5.12+, AMQP, Core, and acceptor configuration.
7. Apache Artemis — [Version History](https://artemis.apache.org/components/artemis/documentation/latest/versions.html), covering the groupId change and notes when upgrading to 2.57.0.
