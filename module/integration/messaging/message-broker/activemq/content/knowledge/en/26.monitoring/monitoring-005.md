# Consumer Count, Connection Count, and Session Count

> **Chapter:** Monitoring  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — using Apache ActiveMQ Classic and Artemis for asynchronous communication with queues, topics, routing, and JMS; practicing Java producers/consumers, acknowledgment, transactions, redelivery, DLQs, security, and reliable broker operations.  
> **Focus:** Accurately explaining **three distinct count metrics**: how many connections are open, how many sessions exist, and how many consumers are registered to receive messages; extracting the right numbers from Artemis/Classic; correlating by queue and connection; detecting missing consumers, connection churn, session leaks, misconfigured Spring JMS, and cases where counts look “healthy” yet the application stops processing.

## 1. Three counts are not three names for the same number

A single JMS application can use **one Connection**, create **two Sessions**, and register **three MessageConsumers** on the same queue:

```mermaid
flowchart LR
    APP["JVM invoice-worker"] --> CON["JMS Connection C1"]
    CON --> S1["Session S1"]
    CON --> S2["Session S2"]
    S1 --> M1["Consumer A"]
    S1 --> M2["Consumer B"]
    S2 --> M3["Consumer C"]
    M1 --> Q["Queue: lab.monitor.jobs"]
    M2 --> Q
    M3 --> Q
```

With no other clients connected, the broker may report:

```text
ConnectionCount = 1   # C1 is one physical connection to the broker
SessionCount    = 2   # S1, S2 exist on C1
ConsumerCount   = 3   # A, B, C created and registered on the queue
```

**There is no rule that `connectionCount = sessionCount = consumerCount`.** One connection can hold many sessions, one session can hold many consumers, and a producer-only connection can have **zero consumers**.

### 1.1. Measurement levels and practical meaning

| Metric | Appropriate scope | What it counts | What it does NOT assert |
| --- | --- | --- | --- |
| **Connection count** | Broker/acceptor/connector; optionally per client/protocol | Client connections **currently open** to the broker | Does not equal the number of JVMs, pods, threads, or queue workers |
| **Session count** | Broker (Artemis), per connection/session; or app instrumentation | Provider-maintained sessions/processing contexts | Does not equal active processing threads or ACKed messages |
| **Consumer count** | **Queue** is the most important scope, then broker/connection | Consumer/subscription objects registered to receive | Does not mean consumers are executing business logic or ACKing |
| **Connection total since start** | Broker | Connections created over time since broker startup | Not the **current** connection count |
| **Session total since start** | Artemis broker | Sessions created since broker startup | Not the **current** session count |

In a multi-protocol system (Core, OpenWire, AMQP, MQTT), a “session” in broker management is an **internal provider object**. There is not always a 1:1 mapping to `jakarta.jms.Session` across every client type, especially AMQP/MQTT. To compare accurately, know which **protocol and provider** you are observing.

### 1.2. Distinguish three questions

- **“Is the worker still connected to the broker?”** Check connection count, connection list, remote address, and creation time.
- **“How many sessions is the client creating/holding?”** Check session count and the session list per connection.
- **“Does the queue have receivers?”** Check consumer count **on that exact queue** and active consumer details.
- **“Is the worker actually doing work?”** The three counts are **insufficient**; also check ACK rate, delivering/in-flight, backlog age, consumer last-acknowledged time, and application health.

**Do not substitute connection count for worker readiness.** A service account may hold an open connection while lacking permission to create a consumer on the queue; the broker will report an active connection with queue consumer count = 0.

## 2. How do counts change as JMS resources open and close?

### 2.1. Observable lifecycle

```mermaid
sequenceDiagram
    participant App as Java application
    participant Broker as Artemis broker
    App->>Broker: createConnection()
    Note over Broker: Δ connection = +1
    App->>Broker: createSession() twice
    Note over Broker: Δ session = +2
    App->>Broker: createConsumer() three times
    Note over Broker: Δ queue consumer = +3
    App->>Broker: close() three consumers
    Note over Broker: Δ queue consumer = -3
    App->>Broker: close() two sessions
    Note over Broker: Δ session = -2
    App->>Broker: close() connection
    Note over Broker: Δ connection = -1
```

This is the **expected change model** in an isolated lab after the broker finishes registration/cleanup. Management snapshots can lag or race with reconnects, so they do not necessarily change at the exact millisecond.

**Two common misconceptions:**

1. `Connection.start()` starts message delivery; it **does not create a second connection**. Creating a consumer can register the resource with the broker even before delivery starts.
2. `Session.close()`/`Connection.close()` releases child resources per JMS; if a client **crashes** instead of closing cleanly, the broker detects the dead connection only after its TTL/heartbeat expires, so counts drop with a delay.

### 2.2. Multiple consumers in one Session do not mean multithreaded processing

A JMS Session has **single-threaded** semantics. If you create three consumers where two sit on the same Session S1, do not cite consumer count = 3 to claim three business handlers are running concurrently.

```text
Connection C1:
  Session S1 -> Consumer A + Consumer B   (same sequential context)
  Session S2 -> Consumer C                (a separate context)
```

For true parallel processing, typically create **multiple independent Sessions**, each with its own consumer/worker. With Spring listener containers, each active invoker normally uses its own Session/MessageConsumer; inspect cache, transaction manager, and connection factory settings rather than guessing from thread counts.

### 2.3. Connection count does not equal application instance count

Suppose 10 Java pods each share one connection across 4 Sessions per pod:

```text
Application replicas      = 10
Physical connections      ≈ 10  (one connection per pod)
JMS sessions              ≈ 40
Queue consumers           ≈ 40  (if each Session creates one consumer)
```

If a connection pool opens 3 connections per pod, connection count can jump to **30** while consumer count stays unchanged. If each pod opens a connection purely to send via `JmsTemplate`, connection count rises while consumer count remains 0.

**The `≈` sign reminds you this is a configuration estimate, not a guaranteed measurement.** Temporary/reply-to sessions, connection caching, failover, or internal management can alter the numbers.

## 3. Artemis: authoritative data sources and measurement scopes

### 3.1. Broker control — current vs. total

Artemis exposes broker management via `ActiveMQServerControl`. Key attributes:

| JMX/management attribute | Corresponding API | Exact interpretation |
| --- | --- | --- |
| `ConnectionCount` | `getConnectionCount()` | Client connections currently connected to the broker **at read time** |
| `TotalConnectionCount` | `getTotalConnectionCount()` | Cumulative connections ever connected since broker start |
| `SessionCount` | `getSessionCount()` | Server sessions currently existing **at read time** |
| `TotalSessionCount` | `getTotalSessionCount()` | Cumulative sessions created since broker start |
| `TotalConsumerCount` | `getTotalConsumerCount()` | **Current total consumers** across all broker queues |

**Naming trap:** Artemis `TotalConsumerCount` reports **the current total consumers across active queues**, **not** a cumulative counter of “how many consumers were ever created since startup.” Do not confuse this `Total` with `TotalConnectionCount`/`TotalSessionCount`, which are cumulative totals over the broker's lifetime.

When the broker restarts, **total since start** counters start a new cycle. Do not take `rate`/deltas across a reset without handling restarts; never treat session total as an active session gauge.

### 3.2. Queue control — per-queue consumer count is more operationally meaningful than broker totals

Artemis `QueueControl` exposes:

- `ConsumerCount` / `getConsumerCount()`: number of consumers reading from **that specific queue**.
- `DeliveringCount` / `getDeliveringCount()`: messages currently being delivered to consumers by the broker and not yet completed per broker semantics.
- `MessageCount`: message backlog on the queue as accounted by the broker.
- `MessagesAdded`, `MessagesAcknowledged`: ingress/ACK counters for calculating throughput.
- `listConsumers` (via broker management): inspect consumer details such as connection ID, session ID, queue, protocol, `messagesInTransit`, `messagesDelivered`, `messagesAcknowledged`, and last ACK timestamp depending on version.

**Proper observation:** `ConsumerCount = 4` on `invoice.jobs` tells you four consumers are registered; it **does not** prove all four instances own keys for every `JMSXGroupID`, nor that every consumer is steadily ACKing.

### 3.3. Diagram tracing from Connection to Queue

```mermaid
flowchart LR
    B["Broker JMX: ConnectionCount"] --> LC["listConnections"]
    LC --> C1["connectionID=conn-17\nsessionCount=2"]
    C1 --> LS["listSessions(connectionID)"]
    LS --> SA["sessionID=s-1\nconsumerCount=2"]
    LS --> SB["sessionID=s-2\nconsumerCount=1"]
    SA --> L1["Consumer IDs A, B"]
    SB --> L2["Consumer ID C"]
    L1 --> Q["QueueControl\nConsumerCount=3"]
    L2 --> Q
```

An effective investigation order:

1. Open **Console → Connections**: search by `clientID`, `protocol`, or `remoteAddress`, and record `connectionID`.
2. Go to **Sessions** and filter by `connectionID`: count sessions and check how many consumers each session holds.
3. Go to **Consumers** and filter by `sessionID`/`queueName`: confirm actual queue, protocol, and delivery/ACK state.
4. Go to **Queues**: inspect `ConsumerCount` on the queue alongside `MessageCount` and `DeliveringCount`.

The Artemis Console provides navigation links across **Connections → Sessions → Consumers → Queues**. Do not stare only at broker totals on the Dashboard when you need to know **which queue is missing workers**.

### 3.4. JMX and Jolokia: reading attributes accurately

Default Artemis often uses a broker object name like:

```text
org.apache.activemq.artemis:broker="0.0.0.0"
```

**The `broker` name comes from `<name>` in `broker.xml`**; the example above is illustrative only. Inspect the real broker with JConsole/Console before running anything, and never hardcode `0.0.0.0` in production monitors.

Example **reading** five attributes via Jolokia in the Console **of a lab broker**, from a Unix shell using `curl` (curl prompts interactively for the password when `-u` specifies only the user):

```bash
curl -sS -u "$ADMIN_USER" \
  -H 'Origin: http://localhost' \
  -H 'Content-Type: application/json' \
  -X POST \
  --data '{"type":"read","mbean":"org.apache.activemq.artemis:broker=\"0.0.0.0\"","attribute":["ConnectionCount","SessionCount","TotalConsumerCount","TotalConnectionCount","TotalSessionCount"]}' \
  http://127.0.0.1:8161/console/jolokia
```

Jolokia typically returns values under the `value` field. Illustrative example values:

```json
{
  "value": {
    "ConnectionCount": 3,
    "SessionCount": 7,
    "TotalConsumerCount": 5,
    "TotalConnectionCount": 51,
    "TotalSessionCount": 102
  },
  "status": 200
}
```

This example shows the **data shape**, not real measured results. If HTTP/JMX is rejected, check management RBAC, the Jolokia origin allowlist, and a read-only account; **never disable authentication or expose remote Jolokia to the Internet** just to grab metrics.

**Fetching the connections table including per-connection `sessionCount`:**

```bash
curl -sS -u "$ADMIN_USER" \
  -H 'Origin: http://localhost' \
  -H 'Content-Type: application/json' \
  -X POST \
  --data '{"type":"exec","mbean":"org.apache.activemq.artemis:broker=\"0.0.0.0\"","operation":"listConnections","arguments":["",-1,-1]}' \
  http://127.0.0.1:8161/console/jolokia
```

Per the Artemis management API, `listConnections("", -1, -1)` returns a JSON string with `data` (connection list) and `count`; each entry includes `connectionID`, `sessionCount`, `protocol`, `remoteAddress`, and `creationTime`. Similarly call `listSessions("", -1, -1)` and `listConsumers("", -1, -1)` to trace consumers by session/connection. In production with many entries, **use filters/pageSize and read-only permissions** instead of fetching full lists continuously.

**Operations containing words like “close”, “destroy”, “remove”, or “reset” can cause disruptions.** Dashboards need metric read permissions, not permissions to modify/delete connections, sessions, or queues. On Windows PowerShell, shell commands with POSIX `\` line continuations and single quotes must be adapted to a single line or valid PowerShell quoting.

### 3.5. Metrics plugin: what is exported by default?

Artemis provides a Micrometer metrics plugin. According to the metric catalog in Artemis documentation:

| Scope | Logical metric name | Type | Notes |
| --- | --- | --- | --- |
| Broker | `connection.count` | **Gauge** | Current connections |
| Broker | `total.connection.count` | **Cumulative counter** over broker uptime | Connections ever created; resets on broker restart |
| Queue | `consumer.count` | **Gauge**, tagged `broker`, `address`, `queue` | Consumers registered per queue |
| Queue | `message.count` | Gauge | Backlog; correlate with consumer count |
| Queue | `delivering.message.count` | Gauge | Delivering/in-flight messages |
| Queue | `messages.acknowledged` | Counter | Calculate ACK/s from delta |
| **Broker session** | **No `session.count` in the published standard metric catalog** | Fetch via JMX/management | Do not assume Prometheus automatically has `session.count` |

Metrics **do not automatically expose a Prometheus HTTP endpoint** simply by adding a `<metrics>` block. You need an `ActiveMQMetricsPlugin` supplying a `MeterRegistry` to a suitable exporter, such as a compatible Prometheus plugin. Docs list `LoggingMetricsPlugin` (logs metrics for demos) and `SimpleMetricsPlugin` (in-memory/testing); do not treat those two as production Prometheus exporters.

**Scoped configuration example (snippet inside existing `<core>`, do not copy an entire broker config):**

```xml
<metrics>
    <jvm-memory>true</jvm-memory>
    <jvm-gc>true</jvm-gc>
    <jvm-threads>true</jvm-threads>
    <plugin class-name="org.apache.activemq.artemis.core.server.metrics.plugins.LoggingMetricsPlugin"/>
</metrics>
```

This is for **lab observation via logs**, not opening an HTTP scrape endpoint. Once a metrics plugin/exporter is active, inspect the **actual series names** at `/metrics` or `/prometheus`; do not assume dot-to-underscore conversion works identically across every registry and version.

## 4. ActiveMQ Classic: counts exist in JMX under different names

Classic 5.x provides `BrokerViewMBean` and `DestinationViewMBean`. Partial example ObjectNames:

```text
Broker MBean:
  org.apache.activemq:type=Broker,brokerName=localhost

Queue MBean:
  org.apache.activemq:type=Broker,brokerName=localhost,
      destinationType=Queue,destinationName=lab.monitor.jobs
```

Replace `localhost` with the real `brokerName` from broker config; never assume hostname always matches brokerName.

| Classic JMX attribute/API | Scope | Meaning |
| --- | --- | --- |
| `CurrentConnectionsCount` / `getCurrentConnectionsCount()` | Broker | **Currently active connections** |
| `TotalConnectionsCount` / `getTotalConnectionsCount()` | Broker | Connections served **since broker start** |
| `ConsumerCount` / `getConsumerCount()` | **Destination** | Consumers subscribed to that queue/topic |
| `QueueSubscribers` / `getQueueSubscribers()` | Broker | List of MBeans for queue subscriptions |
| `TopicSubscribers` / `getTopicSubscribers()` | Broker | List of active topic subscriptions |
| `InactiveDurableTopicSubscribers` | Broker | Durable topic subscriptions **currently inactive**, may still hold backlog |
| `TotalConsumerCount` | Broker | Broker-level total metric; **verify against broker version**, do not infer lifetime semantics from the word “Total” |
| **SessionCount** | Standard Classic broker | **No standard `SessionCount` attribute equivalent to Artemis on `BrokerViewMBean`** |

**Key point:** When a dashboard asks for session count on Classic, **do not invent a JMX attribute named `SessionCount`** on the broker MBean and expect to read it. You can instrument the client itself (Sessions created/closed), check version-specific JMX/connection metrics, or use event instrumentation; explicitly label that as an **application-side gauge**, not a standard broker-wide current session gauge.

### 4.1. Inspect the exact queue; do not substitute broker totals

In Classic's JConsole/Web Console:

1. Select `org.apache.activemq` → Broker → actual brokerName.
2. Read `CurrentConnectionsCount` and `TotalConnectionsCount`.
3. Select `destinationType=Queue, destinationName=lab.monitor.jobs` → `ConsumerCount`, `QueueSize`, `InFlightCount`, `EnqueueCount`, `DequeueCount`.
4. If `ConsumerCount=0` while the broker still has many connections, check whether those connections are producers/management connections and which queues the consumers actually subscribed to.

**Topic nuance:** A durable subscription can exist while the client is offline; it is **not an active consumer**. When investigating topics, distinguish `DurableTopicSubscribers` from `InactiveDurableTopicSubscribers` and Artemis queue consumer counts.

### 4.2. Watch out for advisory topics and network connectors

- Classic advisory topics can create consumers depending on protocol/client configuration; those consumers **do not process business queues**.
- Network connectors/bridges create subscriptions representing inter-broker routes; do not count them as worker instances.
- One app with multiple destination consumers or multiple `Session`s has a higher consumer count while keeping only one connection.
- In a network of brokers, **each broker has its own local connection/consumer counts**; summing without understanding the topology can double-count intermediate links.

**Never use `TotalConnectionsCount` to diagnose open connections**: after 10 hours, it may have served 20,000 connections while only 12 remain open right now.

## 5. Java 17 exercise: stepping counts up and down under controlled conditions

Goal: create a **+1 connection / +2 sessions / +3 consumers** delta on **one running Artemis broker** so you see where each count comes from. No messages need to be sent; consumers still register on the broker.

### 5.1. Prerequisites before running

- JDK 17, Maven, and a **dedicated Artemis broker** at `tcp://127.0.0.1:61616`.
- Pre-provisioned queue `lab.monitor.jobs`, routing **ANYCAST**; user with `consume` permission.
- A **read-only** management account for viewing Artemis Console/JMX, separate from the consume service account.
- Record **baseline** `ConnectionCount`, `SessionCount`, and queue `ConsumerCount` before starting the program. Other apps may already hold connections to the broker.
- Never use a production queue containing real work to spin up three experimental competing consumers; they could steal messages and skew distribution.

Queue configuration snippet inside the **existing** `<addresses>` block of `broker.xml`:

```xml
<addresses>
    <address name="lab.monitor.jobs">
        <anycast>
            <queue name="lab.monitor.jobs">
                <durable>true</durable>
            </queue>
        </anycast>
    </address>
</addresses>
```

Do not add a second `<addresses>` block if `broker.xml` already has one. On brokers with auto-creation enabled, `Session.createQueue(name)` still only creates a **client JMS destination handle**, not proof of permission to create physical queues.

### 5.2. Maven dependency (pinned demo version)

```xml
<!-- pom.xml -->
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example.messaging</groupId>
    <artifactId>artemis-count-probe</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.38.0</version>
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

The version is **an illustrative pinned example**, not a claim of being the latest. The code uses `jakarta.jms`; Classic 5.x typically uses `javax.jms` with `activemq-client`. Do not swap dependencies while keeping the same imports.

### 5.3. `src/main/java/example/messaging/CountTopologyLab.java`

```java
package example.messaging;

import java.io.BufferedReader;
import java.io.InputStreamReader;

import jakarta.jms.Connection;
import jakarta.jms.MessageConsumer;
import jakarta.jms.Queue;
import jakarta.jms.Session;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class CountTopologyLab {
    private static final String QUEUE = "lab.monitor.jobs";

    private CountTopologyLab() {}

    public static void main(String[] args) throws Exception {
        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = required("BROKER_USER");
        String pass = required("BROKER_PASSWORD");

        ActiveMQConnectionFactory cf =
                new ActiveMQConnectionFactory(url);
        BufferedReader input =
                new BufferedReader(new InputStreamReader(System.in));

        System.out.println(
                "BASELINE: read the 3 current counts before pressing ENTER");
        pause(input);

        try (Connection connection = cf.createConnection(user, pass)) {
            connection.start();
            System.out.println(
                "STAGE 1: +1 Connection; no Session/Consumer yet");
            pause(input);

            try (Session first =
                         connection.createSession(
                             false, Session.AUTO_ACKNOWLEDGE);
                 Session second =
                         connection.createSession(
                             false, Session.AUTO_ACKNOWLEDGE)) {

                System.out.println(
                    "STAGE 2: still 1 Connection, +2 Sessions, 0 Consumers");
                pause(input);

                Queue queue = first.createQueue(QUEUE);
                try (MessageConsumer c1 = first.createConsumer(queue);
                     MessageConsumer c2 = first.createConsumer(queue);
                     MessageConsumer c3 = second.createConsumer(queue)) {

                    System.out.println(
                        "STAGE 3: 1 Connection, 2 Sessions, "
                        + "3 queue Consumers");
                    System.out.println(
                        "S1 holds c1+c2, S2 holds c3. "
                        + "No messages sent/received in this lab.");
                    pause(input);
                }

                System.out.println(
                    "STAGE 4: closed 3 Consumers; "
                    + "still 1 Connection and 2 Sessions");
                pause(input);
            }

            System.out.println(
                "STAGE 5: closed 2 Sessions; 1 Connection remains");
            pause(input);
        }

        System.out.println(
            "STAGE 6: closed Connection; deltas of all 3 current counts return to 0");
        // Do not assume totalConnectionCount/totalSessionCount
        // return to previous values: those are counters since broker startup.
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env: " + key);
        }
        return value;
    }

    private static void pause(BufferedReader input) throws Exception {
        System.out.println("Read broker metrics, press ENTER to continue...");
        if (input.readLine() == null) {
            throw new IllegalStateException(
                "Standard input closed; requires an interactive terminal");
        }
    }
}
```

**Important points about the code:**

- Uses **one** `Connection` and **two** `Session`s. Three `MessageConsumer`s target the same queue, with **two consumers sharing one Session**. Registered consumer count does not indicate processing concurrency.
- Neither `receive()` nor `send()` is called, because the sole purpose is **counting resources**, not measuring throughput/ACKs.
- `try-with-resources` closes consumers first, then sessions, then the connection. After close steps, wait a few seconds for the broker to update snapshots.
- Once the connection closes cleanly, **current counts** return to baseline; however, `TotalConnectionCount` and `TotalSessionCount` **have increased** and do not drop on close.
- If run via an IDE/Maven with stdin closed, the program fails at `pause()`; use an interactive terminal or a tool supporting stdin.
- Additional resources may be created by the broker/client depending on protocol/implementation; track **deltas** and `listConnections`/`listSessions` rather than expecting absolute counts to match the example verbatim.
- The code contains no credentials; set `BROKER_USER`/`BROKER_PASSWORD` in your terminal environment.

### 5.4. Run command and expected delta table

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=example.messaging.CountTopologyLab
```

The multiline command with `\` is for POSIX shells. In PowerShell, run it on one line. **Each time the program pauses**, check Console/Jolokia and fill in the table:

| Stage | Δ broker ConnectionCount | Δ broker SessionCount | Δ queue ConsumerCount | Notes |
| --- | ---: | ---: | ---: | --- |
| Baseline | 0 | 0 | 0 | Captured before launch |
| Stage 1 | +1 | 0 | 0 | Connection created |
| Stage 2 | +1 | +2 | 0 | Two separate Sessions |
| Stage 3 | +1 | +2 | +3 | Three consumers registered |
| Stage 4 | +1 | +2 | 0 | Consumers closed |
| Stage 5 | +1 | 0 | 0 | Sessions closed |
| Stage 6 | 0 | 0 | 0 | Connection closed |

**The Δ columns are changes relative to baseline**, not total counts on a broker shared with other services. If numbers differ, check queue provisioning, consume permissions, management connection sources, and other active clients before assuming a client leak.

## 6. Spring JMS: one bean can create many consumers but few connections

Spring `@JmsListener` runs through a listener container, commonly `DefaultMessageListenerContainer` (DMLC). When configured with multiple listener invokers, the container can create **multiple Sessions and MessageConsumers**, even though every callback invokes **one singleton bean**.

```java
@Configuration
@EnableJms
public class MonitoringJmsConfig {

    @Bean
    DefaultJmsListenerContainerFactory workFactory(
            ConnectionFactory connectionFactory) {
        var factory = new DefaultJmsListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setPubSubDomain(false);
        factory.setSessionTransacted(true);
        factory.setConcurrency("3-3"); // fixed three invokers
        return factory;
    }
}

@Component
public class InvoiceListener {
    @JmsListener(
        id = "invoiceConsumer",
        destination = "lab.monitor.jobs",
        containerFactory = "workFactory"
    )
    public void onJob(String payload) {
        // Synchronous processing; container commits JMS when handler succeeds.
    }
}
```

**Points to understand clearly:**

- `concurrency="3-3"` sets **min=max=3 invokers** for the endpoint, targeting roughly three active consumers/Sessions when the connection is healthy.
- `concurrency="3"` on DMLC can mean **min=1, max=3**; to enforce three fixed consumers, use `"3-3"`.
- Containers may **share one Connection**, or pooling/caching may open connections under another policy; never assert that three invokers ⇒ three physical connections.
- Multiple pods/replicas multiply total queue consumer counts if all connect: e.g., 4 pods × 3 invokers ≈ 12 consumers; connection count may be near 4 or higher.
- The listener callback runs on each invoker's Session; **a Session is never used concurrently across threads**. Keep business state in local variables or the DB; the singleton bean must be thread-safe.
- If a listener hits an authorization error creating its consumer, a connection may still exist on the broker while queue `ConsumerCount=0` or lower than expected.
- For **topics**, independent subscribers are not competing consumers on the same queue; inspect shared subscriptions/virtual topics/MULTICAST queues individually instead of blindly bumping concurrency as with queues.

### 6.1. Measuring inside Spring and on the broker

You can inject `JmsListenerEndpointRegistry` to inspect how many invokers the container holds:

```java
JmsListenerEndpointRegistry registry = ...; // Spring-injected bean
DefaultMessageListenerContainer dmlc =
        (DefaultMessageListenerContainer)
        registry.getListenerContainer("invoiceConsumer");

int scheduled = dmlc.getScheduledConsumerCount();
int active = dmlc.getActiveConsumerCount();
int minimum = dmlc.getConcurrentConsumers();
int maximum = dmlc.getMaxConcurrentConsumers();
```

`scheduled`/`active` are **Spring-side snapshots** and do not match broker-side `QueueControl.ConsumerCount` identically during reconnects, recovery, or slow session cache refreshes. Compare both to locate whether an issue lies in the container, network, authentication, or broker dispatch.

### 6.2. Connection pools and session caches: high counts are not automatically leaks

A `CachingConnectionFactory` or pool can keep physical connections/sessions open **after application code closes logical resources** for reuse. In that case:

- Java called `close()`, yet the broker still sees the session/connection **held by the cache**, which can be intentional.
- The broker sees many sessions but few consumers if the session cache serves `JmsTemplate` sends.
- Pools have `maxConnections`/session cache size limits; compare the retained count against configured limits rather than expecting “zero after every method call.”
- Do not blindly increase `sessionCacheSize` or `maxConnections` to speed up resource creation before identifying DB or queue throughput bottlenecks.

**Conclusion:** “Count did not drop immediately” is a **symptom to classify**, not proof of a leak unless you check lifecycles, pools, and TTLs.

## 7. Interpreting abnormal patterns across the three counts

| Observation | Primary hypothesis | Verification |
| --- | --- | --- |
| `ConsumerCount=0` on a backed-up queue, `ConnectionCount>0` | Workers unregistered, wrong queue, ACL consume denied, container not started | Check `listConsumers`, session list, logs, queue name/FQQN |
| `ConnectionCount=0`, `SessionCount=0`, `ConsumerCount=0` | No clients connected or broker recently restarted/switched active | Check active broker/HA topology, load balancer, connection errors |
| `SessionCount rising steadily`, `ConnectionCount stable`, consumer count flat | App creating Sessions without closing, or oversized cache still warming | Trace session IDs per connection, creation times, client pools |
| `ConnectionCount rising steadily`, `SessionCount barely changing` | Connection leak, reconnect storm/slow cleanup, many producer connections | Client IDs, remote addresses, TTL, and total counters |
| `ConsumerCount surging` while `ACK/s` is flat | Idle/slow consumers, downstream bottleneck, group pinning, prefetch | Measure `deliveringCount`, last ACK, DB pool, worker CPU |
| `TotalConnectionCount` surging while `ConnectionCount` stays flat | Churn: continuous create–close/reconnect cycles | Per-minute delta of lifetime counter, broker restarts, and network logs |
| `ConsumerCount>0` yet `MessageCount` keeps climbing | Workers present but processing/ACKing too slowly, wrong selector, paused/scheduled | Measure ACK/s, per-consumer delivery, paused queue, selectors |
| All counts drop abruptly on primary | HA failover, broker restart, or partition | Check active/passive roles and metrics on the **new active broker** |
| Classic durable subscriber offline, consumer count 0 | Subscription remains stored without an active receiver | Inspect inactive durable subscriptions and backlog |
| Sum of queue consumer counts differs from broker total briefly | Snapshot skew, internal queues, or filtering | Collect at the same timestamp; compare versions/scopes |

**Specifically:** `ConsumerCount>0` does not guarantee useful work. A consumer can keep its connection alive while hung on an HTTP call, blocked on a DB transaction, or failing to ACK. Conversely, a queue with 0 consumers for 30 seconds can be **normal** for a service scheduled once nightly.

### 7.1. Connection churn: analyzing with deltas

Artemis example:

```text
t0: ConnectionCount=20; TotalConnectionCount=1000
t1: ConnectionCount=20; TotalConnectionCount=1600
Window: 10 minutes

Current connections steady at 20
Yet ~600 new connections opened over 600 seconds
=> Connection creation rate ~1 connection/second
```

Possible causes include opening a new JMS Connection per HTTP request, repeatedly instantiating connection factories, network failovers/reconnects, or pool shutdown/restart loops. **Do not conclude a leak** solely from a rising cumulative total; leaks typically show current resources climbing without release. High churn still burdens CPU/TLS handshakes and logging even while current count stays low.

If the broker restarts during the window, `TotalConnectionCount` resets so a negative delta is meaningless; rely on broker uptime, restart counters, or counter-reset-aware exporters.

### 7.2. Session leaks: do not look only at the Session/Connection ratio

```text
09:00: Connection=8, Session=16, QueueConsumer=12
09:10: Connection=8, Session=80, QueueConsumer=12
09:20: Connection=8, Session=144, QueueConsumer=12
```

This pattern **warrants investigation**: sessions grow by 64 every 10 minutes while consumer count stays unchanged. Code may be calling `createSession()` per request without closing, or an oversized cache/pool hasn't hit its cap yet.

Steps:

1. Filter `listConnections` by `remoteAddress/clientID` to find which connection has rising `sessionCount`.
2. Call `listSessionsAsJSON(connectionID)` or open the Sessions tab; note creation times and each session's `consumerCount`.
3. Inspect client code: does `createSession()` always pair with `try-with-resources` or `finally`/close?
4. Inspect pool/`CachingConnectionFactory` cache limits and eviction policies.
5. Only after confirming a leak, fix the code and verify session counts **stay flat** in a soak test.

**Do not mass-close sessions via the management API in production** without knowing whether those Sessions hold active transactions; doing so can trigger redeliveries and business timeouts.

### 7.3. Consumer count increases while throughput drops

If scaling consumers from 4 to 20 lifts ACK/s only from 100 to 105 while the DB pool hits 100%, active consumer count is not the bottleneck. Adding consumers can even worsen redeliveries, lock contention, and p99 latency.

Tune concurrency using queue age, ACK/s, service time, DB pools, and partitioning/distribution capability. **Count is a capacity indicator, not business success.**

## 8. Continuous monitoring and alerting: preserve true semantics

### 8.1. Gauges vs. counters

- **Gauges:** `ConnectionCount`, `SessionCount`, `ConsumerCount`; can move up or down at any moment. Never apply `rate()` to a gauge to report “connections per second.”
- **Since-start counters:** `TotalConnectionCount`, `TotalSessionCount`, `MessagesAcknowledged`; can reset on broker restart. Use **deltas/rates** within a window with reset handling.
- **Per-queue consumer count:** retain `broker`/`address`/`queue` tags; aggregating across all queues without context hides one workerless queue.
- **Unique identifiers:** `connectionID`, `sessionID`, and `consumerID` have high cardinality; record them in management logs/traces when investigating, **never as labels on Prometheus time series**.

### 8.2. Suggested metric schema

These are not necessarily default metric names emitted by brokers; this is an **organization-level normalized observability schema**:

```text
messaging_connections_current{broker,protocol,cluster,role}      gauge
messaging_connections_created_total{broker,protocol,cluster}   counter
messaging_sessions_current{broker,protocol,cluster}           gauge
messaging_sessions_created_total{broker,protocol,cluster}    counter
messaging_consumers_current{broker,address,queue,service}      gauge
messaging_queue_depth{broker,address,queue}                  gauge
messaging_queue_delivering{broker,address,queue}             gauge
messaging_messages_acknowledged_total{broker,address,queue}   counter
```

Artemis can supply part of this via its metrics plugin and session counts via a **JMX collector**. Classic requires a corresponding collector plus client-side session instrumentation. **Never document `messaging_sessions_current` as a “default broker metric”** if your exporter is not actually configured to emit it.

Note on **HA active/passive**: gauges on a passive backup may be low or 0 as normal behavior. Label `active role` on dashboards and switch to the **currently active broker**, avoiding false alerts for 0 connections on backups.

### 8.3. Alerting rules tied to business state

| Rule logic | When appropriate | Illustrative threshold |
| --- | --- | --- |
| Queue `ConsumerCount=0` **and** backlog rising | Online queues requiring continuous workers | Sustained 3–5 minutes, excluding maintenance |
| Actual consumers below configured minimum | Spring listener failed to register enough invokers | `current < expected_min` continuously for 5 minutes |
| Abnormal spike in connection churn | Reconnect storm, misconfigured connection creation | `connections_created/5m` > 3× baseline |
| Session/Connection ratio climbing steadily | Session leak/pool miss | Increasing across multiple 10–30 minute windows |
| ConsumerCount>0 yet ACK rate near 0, queue age rising | Worker alive but not progressing | 0 ACKs for 5 minutes while backlog exists |
| Consumer count rising, broker memory/DB pressure climbing | Over-concurrency | Pair with p99 latency, DB pool, and redelivery |
| Active broker role changes | HA failover | Log broker switch, re-evaluate counts after reconnect |

**Every threshold above is illustrative** and must be tuned to business hours, ingress volume, expected replicas, deployment strategy, and SLOs. Alerting `consumer=0` on a queue drained once nightly by cron is wrong when that behavior is intentional.

### 8.4. Is calculating Session/Connection ratios safe?

```text
sessions_per_connection = SessionCount / max(ConnectionCount, 1)
consumers_per_session   = TotalConsumerCount / max(SessionCount, 1)
```

Both ratios are **secondary indicators**, not protocol invariants:

- Producer-only connections or single-Session multi-consumer setups exist.
- Spring can multiplex many Sessions onto one connection, while pools can open connections with zero consumers.
- Different protocols map sessions differently.
- Gauges sampled at slightly different instants can shift ratios due to scrape skew.

Therefore, **compare trends within the same service/protocol/topology** rather than alerting globally whenever a ratio crosses a fixed constant.

## 9. Incident scenario: 20 connections yet 0 consumers

**Context:** `invoice.jobs` grows to 15,000 messages, `ConsumerCount=0`, `ConnectionCount=20`, `SessionCount=25`. The application logs “Connected to broker successfully”.

**Investigation workflow using the three counts:**

1. Select the **exact queue** `invoice.jobs`. Verify `QueueControl.ConsumerCount=0` and `messageCount`, avoiding confusion with a DLQ or another subscription.
2. Run `listConnections` to see which hosts/protocols/services own the 20 connections; they may all be producers or management tools.
3. Filter Sessions by `invoice-worker`'s connection. If zero Sessions exist, the app may not have started its listener container.
4. If Sessions exist yet `consumerCount=0`, check `createConsumer` errors: missing consume permission, bad selector, wrong queue name/FQQN, unprovisioned queue, or unstarted listener factory.
5. If queue consumer count briefly flickers up and back to 0, investigate reconnect storms, idle task scaling, uncaught exceptions, and broker connection TTL.
6. Once consumers appear, verify **ACK/s rises** and queue age falls. `ConsumerCount` moving from 0 to 4 **does not yet mean the incident is resolved**.
7. Record root cause and preventive checks: readiness tied to listener registration, expected consumer count, ACL tests, and alerts for backlog without consumers.

**Do not try to solve this by increasing `receiveTimeout`/`consumerWindowSize` when consumer creation permissions are being denied.** Nor should you “purge the queue” to zero out the backlog while workers are down.

## 10. Self-verification exercises

### Exercise A — Predicting the three current counts

One client opens 1 Connection and 3 Sessions: S1 has 2 consumers, S2 has 1 consumer, S3 has 0 consumers. No other clients exist.

**Question:** What connection/session/consumer counts do Artemis and the queue report? If S1 closes, which numbers change?

*Guidance:* Initially `1 / 3 / 3`. Closing S1 closes both of S1's consumers: leaving `1 / 2 / 1` after cleanup.

### Exercise B — Current vs. total after repeated reconnects

Artemis reports `ConnectionCount=12` and `TotalConnectionCount=900`. Five minutes later: `ConnectionCount=12`, `TotalConnectionCount=1500`, with no broker restart.

**Question:** Are 1,500 connections open simultaneously? What is the average creation rate?

*Guidance:* No. Current remains 12; 600 new connections opened over 300 seconds, roughly **2 connections/second**—investigate churn.

### Exercise C — Detecting a Session leak

Over 30 minutes: connections stay at 4, consumer count stays at 8, and sessions climb from 12 to 180. The app calls `createSession()` inside a REST request handler.

**Question:** What should you investigate before restarting the broker?

*Guidance:* List sessions per connection and creation time; inspect `close()`/try-with-resources and cache/pool configuration; after fixing, run a soak test and confirm session count stabilizes. Restarting hides the symptom without fixing the leak.

### Exercise D — Spring listener count

Three replicas run, each pod hosting one `DefaultMessageListenerContainer` with `concurrency="4-4"`, each invoker owning a Session+MessageConsumer, sharing one Connection per pod.

**Question:** Roughly what connection/session/consumer counts should you expect? What changes with `concurrency="4"`?

*Guidance:* Roughly **3 / 12 / 12**. With `"4"`, DMLC can scale **1..4** invokers per pod, so actual consumer count may be lower than 12.

### Exercise E — Consumer count does not guarantee throughput

A queue has 16 consumers, `ACK/s=0` for 10 minutes, and backlog age rises. The broker still shows 20 connections.

**Question:** Should we just add 16 more consumers?

*Guidance:* No. Inspect DB/API latency, blocked event loops, transactions, selectors, paused queues, scheduled delivery, ACLs, consumer last ACK, and in-flight counts; resolve the bottleneck.

### Exercise F — Classic differs from Artemis

A dashboard queries `SessionCount` on Classic 5.x `BrokerViewMBean` and cannot find it.

**Question:** Is this a broker bug or a wrong monitoring assumption? What is the alternative?

*Guidance:* There is no broker-wide `SessionCount` in that standard API. Instrument Session lifecycles in the Java client or an appropriate exporter, documenting the metric source rather than fabricating a JMX attribute.

### Exercise G — Classic offline durable subscriber

A Classic topic durable subscription remains stored while the client is offline. Topic `ConsumerCount` is 0.

**Question:** Can we conclude the subscription was deleted?

*Guidance:* No. Distinguish `InactiveDurableTopicSubscribers` from active subscribers; inspect the durable subscription's backlog, ClientID, and subscription identity.

### Exercise H — Which count must be filtered per queue?

Artemis has 200 total consumers, yet queue `payment.jobs` has `ConsumerCount=0` and `MessageCount=10000`.

**Question:** Should alerts use `TotalConsumerCount` or `QueueControl.ConsumerCount`?

*Guidance:* Use per-queue consumer count tagged with `queue/address` alongside backlog/rates; the broker total of 200 masks the missing workers on `payment.jobs`.

## 11. Operational checklist

1. Record the **active broker** and exact broker/queue names; never mix primary and backup snapshots.
2. Understand **current gauges** vs. **total since-start counters**; check for broker restarts.
3. Collect connection/session/consumer counts over the same interval; distinguish active state from delayed cleanup.
4. On Artemis, read broker-level `ConnectionCount`, `SessionCount`, `TotalConsumerCount` and queue-level `ConsumerCount`.
5. On Classic, read broker-level `CurrentConnectionsCount` and destination-level `ConsumerCount`; do not invent a broker-wide `SessionCount`.
6. Filter connections/sessions by `clientID`, `remoteAddress`, and `protocol`; separate internal/management clients where possible.
7. Map `ConnectionCount` to Session/Consumer ownership instead of assuming one resource per JVM.
8. Monitor `ACK/s`, queue age, `DeliveringCount`/`InFlightCount`, and DLQs; `count > 0` does not prove successful processing.
9. Compare Spring concurrency settings, replica counts, and connection/session pools before calling something a leak.
10. Protect JMX/Jolokia/Console with read-only RBAC, TLS, and network ACLs; avoid dynamic IDs in metric labels.
11. During scaling/restarts, document baseline shifts and allow for TTL/heartbeat cleanup.
12. Run a **create–close Connection/Session/Consumer** test on a lab queue to confirm exporters still match semantics after broker/client upgrades.

## 12. Official references

1. Apache ActiveMQ Artemis — [Management](https://artemis.apache.org/components/artemis/documentation/latest/management.html): JMX, Jolokia, `listConnections`, `listSessions`, `listConsumers`, and management filters.
2. Apache ActiveMQ Artemis — [ActiveMQServerControl Javadoc](https://artemis.apache.org/components/artemis/documentation/javadocs/javadoc-latest/org/apache/activemq/artemis/api/core/management/ActiveMQServerControl.html): `getConnectionCount`, `getSessionCount`, `getTotalSessionCount`, `getTotalConsumerCount`.
3. Apache ActiveMQ Artemis — [QueueControl Javadoc](https://artemis.apache.org/components/artemis/documentation/javadocs/javadoc-latest/org/apache/activemq/artemis/api/core/management/QueueControl.html): `getConsumerCount`, `getDeliveringCount`, `getMessagesAcknowledged`.
4. Apache ActiveMQ Artemis — [Metrics](https://artemis.apache.org/components/artemis/documentation/latest/metrics.html): `connection.count`, `total.connection.count`, queue `consumer.count`, and Micrometer exporter configuration.
5. Apache ActiveMQ Artemis — [Console](https://artemis.apache.org/components/artemis-console/documentation/latest/): navigating Connections → Sessions → Consumers → Queues.
6. Apache ActiveMQ Classic — [JMX](https://activemq.apache.org/components/classic/documentation/jmx): Broker/Destination MBeans, `ConsumerCount`, and connection statistics.
7. Apache ActiveMQ Classic — [BrokerViewMBean Javadoc](https://activemq.apache.org/components/classic/documentation/maven/apidocs/org/apache/activemq/broker/jmx/BrokerViewMBean.html): `CurrentConnectionsCount` and `TotalConnectionsCount`.
8. Apache ActiveMQ Classic — [ConnectionViewMBean Javadoc](https://activemq.apache.org/components/classic/documentation/maven/apidocs/org/apache/activemq/broker/jmx/ConnectionViewMBean.html): connection consumers/producers, client ID, and connection metadata.
9. Spring Framework — [DefaultMessageListenerContainer Javadoc](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/jms/listener/DefaultMessageListenerContainer.html): concurrency, active/scheduled invokers, resource lifecycle.
10. Jakarta Messaging — [Jakarta Messaging Specification 3.1](https://jakarta.ee/specifications/messaging/3.1/): Connection/Session/MessageConsumer and closing resources.

> **Conclusion:** `ConnectionCount` answers **how many client links are open**; `SessionCount` answers **how many JMS/provider contexts remain**; `ConsumerCount` answers **how many subscriptions/consumers are registered on a specific queue**. Never equate the three numbers or rely on one number to declare workers healthy. Proper monitoring **scopes by broker/queue/protocol, separates current from cumulative, traces connection → session → consumer**, and places counts alongside **ACK throughput, queue age, in-flight messages, and downstream health**.
