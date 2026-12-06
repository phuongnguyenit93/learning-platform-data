# Limitations of the Classic Jakarta Transition Client for Embedded Brokers and VM Transport

> **Chapter:** Classic and Artemis  
> **Scope:** Apache ActiveMQ Classic, specifically `activemq-client-jakarta` in the **5.18.x** line, during API migration from `javax.jms` to `jakarta.jms`. The lesson also contrasts with Classic 6.x and Artemis selection considerations.  
> **Core conclusion:** When using **ActiveMQ Classic 5.18.x + `activemq-client-jakarta`**, applications **should connect only to a broker running in a separate JVM over a network transport** (such as `tcp://`). **Embedded broker** configurations or **`vm://`** connections within the same JVM are **not supported**.

## 1. Context: What Changes When Moving to Jakarta Messaging?

ActiveMQ is a message broker that enables components to exchange messages asynchronously via **queues** (one message is processed by one consumer in a group), **topics** (distributed to matching subscriptions), and the JMS API. A system might have an application sending order events, a broker storing/forwarding messages, and another application consuming them.

In the Java ecosystem, the move from Java EE to Jakarta EE changed the messaging API namespace:

```java
// Application using JMS under the Java EE ecosystem:
import javax.jms.Connection;
import javax.jms.Message;

// Application using Jakarta Messaging under the Jakarta EE ecosystem:
import jakarta.jms.Connection;
import jakarta.jms.Message;
```

Common pitfall: ActiveMQ's implementation class is still named `org.apache.activemq.ActiveMQConnectionFactory`. Therefore, **having identical ActiveMQ class names does not mean two client releases using different JMS namespaces can coexist on the same classpath**.

ActiveMQ Classic 5.18 introduced initial support steps for JMS 2.0 and Jakarta Messaging 3.1; however, the 5.18 branch still has its broker and traditional client based on `javax.jms`. To allow `jakarta.jms` applications (such as Spring Framework 6 apps) to talk to a running Classic 5.18 broker, the project provides the transition artifact `activemq-client-jakarta`. This is a **transition client**, not a full Jakarta broker distribution.

### Quick Identification Table

| ActiveMQ Classic Line | Application-Side Artifact | JMS Namespace | Embedded Broker in Same JVM | `vm://` |
| --- | --- | --- | --- | --- |
| 5.18.x | `org.apache.activemq:activemq-client` | `javax.jms` | Yes, when paired with compatible broker | Yes |
| 5.18.1–5.18.x | `org.apache.activemq:activemq-client-jakarta` | `jakarta.jms` | **No** | **No** |
| 6.x | `org.apache.activemq:activemq-client` | `jakarta.jms` | Yes, with compatible 6.x broker and dependencies | Yes |

**Version note:** `activemq-client-jakarta` is a transition artifact officially documented starting in **5.18.1** within the 5.18 line; do not continue using this artifact when moving to **Classic 6.x**. Project documentation explicitly states the transition artifact was dropped in 6.x because the main `activemq-client` moved to Jakarta.

## 2. Understanding Embedded Brokers and the VM Transport

An **embedded broker** is a broker running *inside the same JVM process* as the application. For instance, a program can instantiate `org.apache.activemq.broker.BrokerService` to run a broker directly inside the application or test suite.

The **VM transport** (URI like `vm://brokerName`) is ActiveMQ Classic's *in-JVM* communication mechanism. It avoids network sockets and passes commands between components via in-process calls. With appropriate configuration, the first VM connection can even auto-create the broker if it does not already exist.

Example in a **pure `javax.jms` Classic 5.18** configuration:

```java
// Illustrative example for a 5.18 stack using javax.jms;
// DO NOT put this in an application using activemq-client-jakarta.
BrokerService broker = new BrokerService();
broker.setBrokerName("orders");
broker.setPersistent(false);  // suitable for demo/test only
broker.start();

// A compatible javax.jms client in the same JVM can use:
// new ActiveMQConnectionFactory("vm://orders?create=false");
```

In this environment, `vm://orders` requires the application and broker to share the same process and required classes. The URI parameter `create=false` only prevents the VM transport from auto-creating a new broker; it **does not turn the VM transport into a network connection** and does not resolve `javax.jms`/`jakarta.jms` conflicts.

## 3. Why Can't the 5.18.x Jakarta Transition Client Use Embedded or VM?

The limitation comes from **compatibility boundaries inside the JVM**, not from missing queue or topic features.

1. **The Classic 5.18.x broker belongs to the `javax.jms` generation.** Embedding the broker into an application requires server and client libraries to coexist on the same JVM classpath.
2. **`activemq-client-jakarta` is packaged for the `jakarta.jms` API.** It is intended for remote client connections. The ActiveMQ project explicitly states this artifact cannot be used in the same JVM with `activemq-client` or a `javax.jms`-based broker.
3. **`vm://` requires the client to interact directly with an in-JVM broker.** Since embedding a 5.18 broker in the transition client's JVM is unsupported, `vm://` is likewise not a valid option.

Attempting to mix dependencies can trigger errors such as classloading failures (`NoClassDefFoundError`), type incompatibilities (`ClassCastException`), method linkage errors (`NoSuchMethodError`), or transport initialization failures. **The exact error message depends on the classpath and initialization point**; do not treat one specific exception string as a guaranteed signature.

### Supported Architecture

```mermaid
flowchart LR
    subgraph APP["JVM A — Jakarta Application"]
        C["jakarta.jms + activemq-client-jakarta 5.18.x"]
    end
    subgraph BROKER["JVM B — Classic Broker 5.18.x"]
        B["javax.jms-based Broker"]
        Q["Queue / Topic"]
        B --> Q
    end
    C <-->|"TCP / OpenWire"| B
```

The two JVMs can run on **two different machines** or **the same machine**. For example, `tcp://127.0.0.1:61616` is valid when the application and broker are two **independent JVM processes** on the same host. A loopback address does **not** mean VM transport. Conversely, enabling a TCP connector on the broker **still does not make it valid** to embed the 5.18 broker inside a JVM running `activemq-client-jakarta`.

### Architecture to Avoid in Classic 5.18.x

```text
Single JVM
├── Application using jakarta.jms
├── activemq-client-jakarta:5.18.x
├── activemq-broker:5.18.x       <-- requires javax.jms stack
└── ConnectionFactory("vm://orders")  <-- unsupported
```

Adding `activemq-broker`, `activemq-all`, or `activemq-client` 5.18 to the classpath to make `vm://` "work" goes in the wrong direction: those artifacts create the exact incompatible combination the transition client warns against.

## 4. Hands-On: Java Using Jakarta Messaging to Connect Remotely to Classic 5.18

Goal: a standalone application sends a message to queue `demo.orders` and receives it back. **The Classic 5.18 broker runs in a separate JVM**. The example intentionally uses only basic JMS operations suited to the transition phase.

### 4.1. Start the Broker Separately

Install an **ActiveMQ Classic 5.18.x** distribution and launch the broker from its installation directory (e.g., on Linux/macOS):

```bash
# Terminal 1 — inside the ActiveMQ Classic installation directory:
bin/activemq console
```

On Windows, you can use `bin\activemq start`. Verify that the broker actually opens a TCP connector on the expected port, typically **61616** in the default configuration. Do not assume a port is open merely because the process started; check the logs and transport connector configuration.

For a local same-host run, the application uses:

```text
tcp://127.0.0.1:61616
```

In Docker or Kubernetes, `127.0.0.1` points to the current container/pod network namespace; specify the reachable hostname or service name accessible from the application process.

### 4.2. Client Application Maven Dependency

Minimal `pom.xml` for a Java 17 project:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example.messaging</groupId>
    <artifactId>classic-jakarta-remote</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>activemq-client-jakarta</artifactId>
            <version>5.18.3</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

**Why 5.18.3?** This is a concrete 5.18.x release so the example is reproducible, **not a claim that it is the latest release**. Real projects should pick a patch version aligned with security policies and compatibility testing. In this client application, **do not** add `activemq-broker:5.18.x`, `activemq-client:5.18.x`, or `activemq-all:5.18.x`.

### 4.3. Java Producer and Consumer

Create `src/main/java/example/messaging/JakartaRemoteDemo.java`:

```java
package example.messaging;

import jakarta.jms.Connection;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

import org.apache.activemq.ActiveMQConnectionFactory;

public final class JakartaRemoteDemo {
    private JakartaRemoteDemo() {}

    public static void main(String[] args) throws JMSException {
        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Queue orders = session.createQueue("demo.orders");

                MessageProducer producer = session.createProducer(orders);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                    producer.send(
                            session.createTextMessage("order-created:1001"));
                    System.out.println("Sent order-created:1001");
                } finally {
                    producer.close();
                }

                // Receive message: connection must be started before receive().
                connection.start();
                MessageConsumer consumer = session.createConsumer(orders);
                try {
                    Message received = consumer.receive(5000);
                    if (received instanceof TextMessage textMessage) {
                        System.out.println("Received: " + textMessage.getText());
                    } else if (received == null) {
                        throw new IllegalStateException(
                                "Timed out waiting for a message");
                    } else {
                        throw new IllegalStateException(
                                "Unexpected JMS message type: "
                                        + received.getClass().getName());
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

Run with Maven once the broker is ready:

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.JakartaRemoteDemo
```

Expected output in the demo app (assuming no other consumer is competing on the queue):

```text
Sent order-created:1001
Received: order-created:1001
```

**Explanation:** `jakarta.jms.*` is the application-side API; `org.apache.activemq.ActiveMQConnectionFactory` is the client class from the transition dependency. The `tcp://` URI opens a socket to the broker, speaking the ActiveMQ protocol over the network. The broker continues running with its `javax.jms` components **inside its own JVM**.

The default example assumes the broker accepts unauthenticated connections. If the broker requires authentication, use `factory.createConnection(username, password)` and retrieve credentials from environment variables or a secrets manager; never hardcode passwords in source code.

### 4.4. Same Queue, Different Deployment Model

In the example above, both producer and consumer sit in the same program for easy observation. In production, they can be split into two separate Jakarta services connecting to the Classic broker over TCP. A queue delivers each message to one consumer in a group; if an event must reach multiple independent processing groups, design an appropriate topic/subscription or fan-out mechanism.

## 5. Common Misconfigurations and How to Fix Them

### Mistake 1 — Replacing `tcp://` with `vm://`

```java
// Do not use with activemq-client-jakarta 5.18.x:
new ActiveMQConnectionFactory("vm://orders");
```

`vm://` is **not** "faster TCP." It locates a broker inside the **same JVM**. Consequences include transport initialization failure or classpath errors. The fix is to run the broker in a separate JVM and use a `tcp://host:port` URI (or `failover:(tcp://...)` when reconnect is needed).

### Mistake 2 — Embedding a 5.18 Broker and Only Changing the Connection URL to TCP

```java
// Invalid layout with the 5.18.x transition client:
BrokerService broker = new BrokerService();   // javax broker in the same JVM
broker.addConnector("tcp://127.0.0.1:61616");
broker.start();

var cf = new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
// Even though the URL is TCP, broker and transition client still share classpath/JVM.
```

TCP only changes the message transport channel; **the Java library conflict inside the same JVM remains**. The fix is to move the broker into a **separate JVM process** or upgrade the entire stack to a version that supports Jakarta on the broker side.

### Mistake 3 — Putting Both 5.18 Clients in the Same Dependency Tree

```xml
<!-- Incompatible combination on the same application classpath -->
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>5.18.3</version>
</dependency>
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client-jakarta</artifactId>
    <version>5.18.3</version>
</dependency>
```

Both artifacts provide ActiveMQ classes with the same fully qualified names but compiled against two different JMS API generations. Classpath resolution order may let the app compile while failing at runtime. Inspect the dependency tree and exclude the conflicting dependency:

```bash
mvn dependency:tree
```

Pay close attention to transitive dependencies pulled in by starters, pooling libraries, integration libraries, and `activemq-all`. **Do not try to "patch" this by adding both `javax.jms-api` and `jakarta.jms-api`**; the solution is selecting a single JMS stack compatible with your runtime.

### Mistake 4 — Using New Jakarta APIs Without Verifying Support Level

Do not interpret `jakarta.jms` as a guarantee that every Jakarta Messaging 3.1 feature is implemented in Classic 5.18. ActiveMQ documentation clearly marks initial support as **partial**; some operations can throw `UnsupportedOperationException`, including async send with `CompletionListener`, delivery delay, and shared topic consumers.

Applications should stick to features verified on the **exact artifact version**, especially when integrating frameworks that may invoke newer APIs under the hood. The hands-on example above uses `Connection`, `Session`, `MessageProducer.send`, and `MessageConsumer.receive` to avoid relying on incomplete transition features.

## 6. Spring Integration: Avoiding Accidental Embedded Broker Startup

A Spring Framework 6 / Spring Boot application on the `jakarta.jms` generation may need to communicate with a Classic 5.18 broker. While still using the transition client, the configuration target must be a **remote broker**:

```yaml
spring:
  activemq:
    broker-url: tcp://broker.internal.example:61616
    embedded:
      enabled: false
```

`broker.internal.example` is a placeholder; replace it with your real DNS name. Spring Boot auto-configures an embedded broker when the broker library is on the classpath and no broker URL is set. Therefore:

- Configure an **explicit broker URL** when using the Classic 5.18 transition client.
- Control the actual dependencies chosen by starters/BOMs, especially during a Spring Boot major version upgrade.
- Verify that the `ConnectionFactory` class implements `jakarta.jms.ConnectionFactory` and ensure the Classic 5.18 broker is not pulled into the application JVM.
- When moving to **Classic 6.x**, re-verify dependencies and broker-embedding capabilities against the 6.x compatibility matrix; do not reuse `activemq-client-jakarta`.

Spring configuration only manages wiring and lifecycle. It **cannot** make an in-JVM 5.18 transition client/broker pair a supported combination.

## 7. Choosing the Right Deployment Path for Your Needs

| Requirement | Recommended Path | Why |
| --- | --- | --- |
| `jakarta.jms` app where Classic 5.18 broker must stay | `activemq-client-jakarta` 5.18.x; broker in separate JVM; TCP/SSL connection | This is the exact transition scenario designed for support |
| `javax.jms` app needing embedded/VM on Classic 5.18 | Compatible `activemq-client` + `activemq-broker` 5.18.x | Same API generation within one JVM |
| Jakarta app needing embedded/VM with ActiveMQ Classic | Consider upgrading both broker and client to Classic 6.x using `activemq-client` | The 6.x line supports `jakarta.jms` and embedded/VM per official docs |
| Greenfield project needing Jakarta broker and embedded/native options | Evaluate **ActiveMQ Artemis** with its matching client/server | Artemis is a distinct broker product with its own libraries and configuration |

**Classic and Artemis are not interchangeable client artifacts.** Artemis also supports JMS queues/topics and its own deployment modes, but protocols, addresses/routing, client libraries, security settings, and redelivery behavior must be verified during migration. In particular, `vm://brokerName` discussed here is **ActiveMQ Classic's VM transport**; do not assume that exact syntax applies to Artemis.

For integration testing a Jakarta app + Classic 5.18, running the broker in a **separate process or container** accurately mirrors the supported architecture. Spin up the broker from a distribution, container, or dedicated test environment and run send/receive tests over TCP. Do not embed a 5.18 broker in the test JVM just to skip environment setup.

## 8. Ensuring Reliable Messaging When Moving from VM to TCP

Moving from `vm://` to `tcp://` changes the failure boundary: the network can drop, the broker can restart, and connections can break mid-send or mid-ack. Message handling behavior must therefore be explicit.

### 8.1. Acknowledgment and Transactions

In the Java example, `Session.AUTO_ACKNOWLEDGE` keeps the demo simple. For business processing, consider a **transacted session** so `commit()` happens only after business logic succeeds; on failure, `rollback()` lets the broker schedule redelivery according to policy.

```java
// Illustrative snippet inside a started Connection.
Session txSession = connection.createSession(
        true, Session.SESSION_TRANSACTED);
try {
    Queue queue = txSession.createQueue("demo.orders");
    MessageConsumer consumer = txSession.createConsumer(queue);
    try {
        Message msg = consumer.receive(5000);
        if (msg != null) {
            try {
                // validate(msg); applyBusinessRules(msg);
                // Commit only after required processing within the JMS session succeeds.
                txSession.commit();
            } catch (Exception processingError) {
                txSession.rollback();
                throw processingError;
            }
        }
    } finally {
        consumer.close();
    }
} finally {
    txSession.close();
}
```

This is a **local JMS session transaction**; it does not make external database writes and JMS acknowledgment a single atomic transaction. For systems with a DB, consider idempotency, outbox/inbox patterns, or appropriate transaction coordination. If using `CLIENT_ACKNOWLEDGE`, remember that `acknowledge()` can confirm **all messages consumed in the session**, not only the specific message on which it was called.

### 8.2. Redelivery, DLQ, and Idempotency

- A message may be redelivered after a rollback, processing failure, or connection loss depending on client/broker policies. Attach a **business ID** (e.g., `orderId`) so consumers handle duplicates safely.
- Configure **redelivery** policies (attempt count, wait interval, backoff) and a **dead-letter queue** on the operational broker. The DLQ isolates messages that repeatedly fail so they can be investigated or replayed under control.
- Do not assume "sent once" equals "business effect applied once." When reconnects occur or commit outcomes are uncertain, reconcile business state.

### 8.3. Connectivity, Security, and Observability

- Use `failover:(tcp://broker1:61616,tcp://broker2:61616)` when the broker architecture actually provides failover endpoints; carefully review reconnect intervals and timeouts. `failover:` does **not** make `vm://` valid for the transition client.
- Prefer TLS-secured transports (e.g., `ssl://` when the broker has SSL configured), authentication, destination authorization, and externalized secrets.
- Monitor connection counts, queue depth, consumer lag/processing latency, redelivery counts, DLQs, and socket errors. Isolating the broker into its own process also separates JVM lifecycles and enables independent broker administration and maintenance.

## 9. Quick Deployment Troubleshooting

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| `vm://...` connection fails | Using `activemq-client-jakarta` 5.18.x; VM requires an in-JVM embedded broker | Switch to a separate-JVM broker and a network URI |
| `NoClassDefFoundError` / `ClassCastException` / `NoSuchMethodError` involving JMS or ActiveMQ | Classpath mixes `javax.jms`, `jakarta.jms`, or both 5.18 ActiveMQ clients | Run `mvn dependency:tree`; keep only one stack |
| `Connection refused` to `tcp://...` | Broker not running, connector bound to wrong host/port, network/container blocked | Check broker logs, transport connector, host/port, and network policy |
| Authentication failure or unauthorized queue send | Incorrect credentials or ACLs | Configure broker users/roles and destination permissions |
| `UnsupportedOperationException` when using new JMS APIs | Feature only partially supported in current branch/version | Check release notes; change API usage or move to a supporting version |
| Duplicate processing after reconnect | Ambiguous redelivery/commit state or non-idempotent consumer | Attach business keys, design retry handling, and control transactions |
| Spring app accidentally starts an in-JVM broker | Broker dependency on classpath plus auto-embedded config | Specify remote `broker-url`, disable embedded mode, and audit dependencies |

**Recommended troubleshooting order:** (1) identify exact versions and artifacts, (2) verify the import namespace, (3) inspect the entire dependency tree, (4) confirm whether the broker runs in a separate JVM, (5) verify the transport URI and connection logs, and (6) verify ACK/transaction behavior once connected.

## 10. Exercises and Self-Check Questions

**Exercise A — Correct architecture:** Start a Classic 5.18 broker in a separate terminal/JVM. Use the Maven application above to connect to `tcp://127.0.0.1:61616`, send `order-created:1001` to `demo.orders`, and verify reading it back. Then stop the broker and observe the connection error. Explain why stopping the broker does not terminate the application JVM.

**Exercise B — Reading a dependency tree:** Suppose a starter pulls in `activemq-client:5.18.3` while the application declares `activemq-client-jakarta:5.18.3`. Explain why having both libraries is risky even if Java code only imports `jakarta.jms`, and propose a clean dependency tree.

**Exercise C — Choosing versions:** Given the requirement "a Jakarta application must embed the broker in the same JVM and use `vm://`," choose among three configurations: Classic 5.18 + transition client; aligned Classic 6.x client/broker; pure `javax.jms` Classic 5.18. Which configuration satisfies **both** Jakarta and embedded VM simultaneously? Give the reason from the compatibility table.

**Conceptual questions:**

1. Why can `tcp://localhost` be valid while `vm://localhost` is invalid for the 5.18.x transition client?
2. If you launch a 5.18 `BrokerService` inside the same JVM and connect via `tcp://127.0.0.1`, is the classpath issue solved?
3. Why does changing the namespace from `javax.jms` to `jakarta.jms` not mean every JMS 2.0 / Jakarta Messaging 3.1 feature is implemented?
4. After moving from VM to TCP, what additional aspects must be verified to avoid message loss or duplicate processing on reconnect?

**Answer key:** (1) TCP can cross JVM boundaries; VM is strictly in-JVM. (2) No, because the broker and transition client still coexist on an unsupported classpath. (3) API surface and feature implementation completeness are two separate matters. (4) Acknowledgment/transactions, redelivery/DLQ, reconnect handling, idempotency, and security.

## 11. Official Reference Documentation

1. Apache ActiveMQ — [Jakarta Messaging 3.1 & JMS 2.0 Support](https://activemq.apache.org/components/classic/documentation/jms2): table comparing artifacts, namespaces, embedded/VM support, and feature limitations.
2. Apache ActiveMQ — [VM Transport Reference](https://activemq.apache.org/components/classic/documentation/vm-transport-reference): in-JVM connection mechanics, `vm://`, `create`, and `waitForStart`.
3. Apache ActiveMQ — [How do I embed a Broker inside a Connection](https://activemq.apache.org/components/classic/documentation/how-do-i-embed-a-broker-inside-a-connection): `BrokerService`, differences between TCP and VM with embedded brokers.
4. Apache ActiveMQ — [Failover Transport Reference](https://activemq.apache.org/components/classic/documentation/failover-transport-reference): reconnect URI and failover limitations.
5. Apache ActiveMQ — [Run Broker](https://activemq.apache.org/components/classic/documentation/version-5-run-broker): running the broker in a separate process.
6. Spring Boot — [JMS Reference](https://docs.spring.io/spring-boot/reference/messaging/jms.html): configuring broker URLs, embedded Classic, and Artemis modes; verify against the **exact Spring Boot version** deployed.

> **Remember:** `activemq-client-jakarta` in **Classic 5.18.x** is a **transition client for remote communication**. If you need **an embedded broker / `vm://`** while still using `jakarta.jms`, choose a **unified Jakarta-capable server/client stack**, such as Classic 6.x per its version documentation, and test all features your application uses.
