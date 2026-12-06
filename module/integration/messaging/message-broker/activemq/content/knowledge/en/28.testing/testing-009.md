# Testing Disconnections, Restarts, Failover, and Subscription Recovery

> **Chapter:** Testing  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and Artemis in asynchronous messaging with queues, topics, routing, and JMS; hands-on Java producers/consumers, acknowledgment, transactions, redelivery, DLQ, security, and reliable broker operations.  
> **Scope:** Building a repeatable test suite for four scenarios: **network disconnections, broker restarts, HA failover, and durable subscription recovery**. Primary examples use Artemis 2.x, Java 17, and Jakarta JMS; Classic sections describe failover transport and Classic-specific verification points.

## 1. Do Not Lump Every Failure Under "Broker Reconnect"

A producer sends a message to broker A, a consumer receives messages from a topic, and then the broker restarts. The application reconnects successfully, yet that is not enough to conclude the system recovered properly. Different states can occur:

- The producer sent and the broker committed, yet the response was lost. The producer does not know whether the message was received.
- The consumer received the message, yet the process died before JMS commit. The broker may redeliver.
- The consumer committed the DB, yet died before JMS ACK. The message may redeliver and the business effect risks repeating.
- The durable subscription had never been created, so messages published while the subscriber was offline have no backlog to recover.
- The client reconnected to another broker, yet the backup broker lacked the right state or was not configured for HA.
- The TCP connection reopened, yet authentication, authorization, or destination provisioning failed.

Tests must separate **transport recovery**, **broker/store recovery**, **client failover**, **subscription recovery**, and **business recovery**. These are distinct layers, each with its own pass criteria.

~~~mermaid
flowchart TD
    A["Network interruption"] --> B["Client detects connection failure"]
    C["Broker restart/crash"] --> B
    D["Primary failure"] --> E["HA backup activation"]
    B --> F["Reconnect / topology update"]
    E --> F
    F --> G["Recreate JMS session / consumer"]
    G --> H["Recover durable subscription backlog"]
    H --> I["Redelivery / transaction outcome"]
    I --> J["Idempotent business commit"]
~~~

**Test goal:** prove no messages are lost beyond the accepted RPO, messages can redeliver without creating duplicate side effects, consumers recover the exact subscription identity, and clients reconnect to the right topology.

## 2. Classifying Failures and Defining the Recovery Contract

| Failure | What is disrupted | Broker state | What must be proved |
|---|---|---|---|
| Client <-> broker network loss | TCP/TLS and JMS connection | Broker keeps running | Client detects failure, reconnects, recreates sessions/consumers |
| Broker A <-> broker B network loss | Bridge/cluster transport | Both brokers may keep running independently | Backlog, retries, duplicates, and routing after recovery |
| Graceful restart | Broker stopped and connections closed cleanly | Store shut down cleanly | Client reconnects; persistent messages/subscriptions survive |
| Process crash/kill | Abrupt disconnect, unclean shutdown | Broker must recover store | Journal/store recovery, redelivery, and data integrity |
| HA failover | Primary stops serving | Backup promoted per topology | Client switches nodes, state/queues recover per HA mode |
| Consumer process crash | Consumer fails to ACK/commit | Broker stays operational | Message redelivers; business idempotency |
| Subscriber offline | Consumer disconnects | Durable subscription remains if already created | Matching messages are retained and delivered when the same subscription returns |
| Subscription unsubscribed/deleted | Durable identity removed | Backlog may be discarded | Deletion is intentional and audited |

### 2.1. Defining RPO and RTO for Messaging

- **RPO (Recovery Point Objective):** amount of data/messages acceptable to lose in a specific failure scenario. Persistent messages committed to the broker store have stronger recovery expectations than non-persistent messages, though actual RPO also depends on disks, replication/shared-store, and failure domains.
- **RTO (Recovery Time Objective):** elapsed time from fault onset until producers/consumers resume proper operation.
- **Delivery guarantee:** at-most-once, at-least-once, or a specific flow semantic; never say "exactly-once" without defining boundaries.
- **Duplicate tolerance:** how many deliveries for the same event ID the system tolerates without repeating side effects.
- **Subscription retention:** how long messages are held while a subscriber is offline, maximum storage capacity, and when backlog expires.

Example billing contract:

| Property | Lab target |
|---|---|
| Producer local commit | p95 under 200 ms under normal conditions |
| Broker restart RTO | Consumer ready again within 60 seconds |
| Durable subscription | Retain matching events while subscriber is offline for 10 minutes |
| Consumer crash before ACK | Event redelivered after recovery |
| Duplicate handling | One event ID produces one business effect |
| Non-durable subscriber | No requirement to receive events published while offline |

These figures are **illustrative targets**. Real systems must set SLOs based on workload, topology, and business SLAs.

## 3. Distinguishing Producer ACK, Consumer ACK, and Durable Storage

### 3.1. Producer Timeout Does Not Prove a Message Never Reached the Broker

A producer sends a persistent message. The broker receives and commits the message to its store, yet the connection breaks before the response reaches the producer:

~~~text
Producer                 Broker
   |                        |
   |------ send M --------->|
   |                        | persist + commit M
   |<---- response ---------X  network lost
   |
   | timeout / connection failure
~~~

The producer only knows it **did not receive confirmation**. It cannot conclude the message went uncommitted. Retrying with a new ID can cause the broker to store both messages.

Therefore, every business event needs a stable `eventId`. When a producer retries, it resends the **same eventId**. Consumers store the eventId alongside the business effect via a unique constraint or inbox table.

### 3.2. Consumer Crashes Before and After Commit

| Crash point | State | Expected behavior |
|---|---|---|
| Before receive | Message remains in queue/subscription | Another consumer or restarted consumer receives |
| After receive, before JMS commit/ACK | Delivery unacknowledged | Broker redelivers once session/connection recovers |
| After DB commit, before JMS commit | Business effect exists, JMS delivery unacked | May redeliver; inbox/idempotency blocks duplicate side effect |
| After JMS commit | Broker received ACK/commit | Message not redelivered normally |
| During broker failover | Outcome may be unknown on client | Reconcile message ID/event ID and DB state, tolerate duplicates |

With a transacted consumer, the JMS transaction governs only that session's JMS operations. It **does not automatically include** database transactions inside the broker transaction. To survive crashes between the two commits, use inbox/idempotency or an appropriate transactional integration pattern.

### 3.3. Persistent vs. Non-Persistent

- `DeliveryMode.PERSISTENT` instructs the provider to store the message per durability contract; actual behavior still depends on broker store and HA policy.
- `DeliveryMode.NON_PERSISTENT` may be lost on broker/process failure per provider semantics and configuration.
- Durable topic subscriptions are an orthogonal dimension: they govern whether the subscription retains matching messages while the subscriber is offline.
- **Sending a persistent message to a non-durable subscription does not turn the subscription into a durable one.**

Test both dimensions independently: message persistence and subscription durability.

## 4. Recovering Topic Subscriptions: Identity Must Be Stable

### 4.1. Non-Durable Subscriptions

Non-durable subscribers normally receive events only while the subscription is active. If a subscriber is offline at publish time, it has no durable backlog to catch up upon reconnect. Use this when missing events during downtime is acceptable or state can be rebuilt from another source.

### 4.2. Durable Subscriptions

Durable subscriptions are identified by stable metadata per JMS/provider. For an **unshared durable subscription** in Jakarta JMS:

- Stable `clientID` for the logical subscriber.
- Stable `subscriptionName`.
- Consistent selector and subscription settings on reconnect.
- Closing a consumer/context does not delete the durable subscription.
- Call `unsubscribe(subscriptionName)` only when intentionally retiring the subscription after handling its backlog.

In Artemis, durable subscriptions are backed by queues bound to the topic/address. While the subscriber is offline, matching messages are held in that subscription queue per persistence/expiry policy. The broker must have routing type MULTICAST for the topic.

### 4.3. Selectors Are Part of the Subscription Contract

Suppose subscription `billing-v1` uses selector:

~~~sql
eventType = 'invoice.created'
~~~

If the service reconnects with the same `clientID` and `subscriptionName` but a different selector, the provider can reject recreating the subscription due to incompatible metadata. Never silently change a selector on a durable subscription that already holds backlog.

To change which messages are received:

1. Assess the existing subscription's backlog.
2. Decide whether to drain, replay, or retire the backlog.
3. Create a clearly named new subscription version, e.g., `billing-v2`.
4. Dual-run/cut over in a planned window so no events are lost.
5. Delete the old subscription only after reconciliation finishes.

### 4.4. Client ID and Subscription Name Are Not Arbitrary Queue Names

Never vary `clientID` by pod ID if you want to recover the same durable subscription. If each deployment generates a fresh client ID, the broker treats it as a brand-new subscriber and leaves old durable subscriptions behind. Backlogs pile up in orphaned queues, wasting storage and complicating operations.

When multiple instances need to share load, consider **shared durable subscriptions** per JMS 2.0/provider semantics. Never let multiple unshared durable consumers share one `clientID`/`subscriptionName` pair. Test ordering, concurrency, and consumer ownership before scaling.

## 5. Configuring the Artemis Lab: Multicast Address and Client Failover

### 5.1. Topic Address on the Broker

Inside `<addresses>` of Artemis `broker.xml`, ensure the topic uses routing type MULTICAST:

~~~xml
<address name="orders.events">
    <multicast/>
</address>
~~~

The durable subscription is created when the JMS client calls `createDurableConsumer` with client ID and subscription name. The broker needs appropriate security permissions to create/consume subscription queues per policy; never grant broad admin rights just for tests.

In recovery tests, do not guess and pre-declare an internal queue name if the broker creates its own durable queue. Inspect queues/subscriptions via the management API for your exact Artemis version.

### 5.2. Client URL with Artemis Core HA

Example URI for the **Artemis Core client**:

~~~text
tcp://mq-primary.internal:61616?ha=true&reconnectAttempts=-1&retryInterval=1000&retryIntervalMultiplier=2.0&maxRetryInterval=30000
~~~

Meaning:

- `ha=true` enables Core client HA behavior so the client uses topology/backup information advertised by the broker.
- `reconnectAttempts=-1` instructs unlimited reconnection retries per client policy.
- `retryInterval` is the initial retry interval.
- `retryIntervalMultiplier` scales the retry interval across failures.
- `maxRetryInterval` caps the maximum retry interval.

**This URI does not create an HA topology by itself.** The broker side must be configured as an HA pair/cluster (replication or shared store per architecture), and clients must receive valid backup/topology updates. A single broker with `ha=true` is still a single broker. If using static/discovery connectors, configure the release's exact topology and test with real clients.

Do not treat infinite reconnect as a substitute for alerting/RTO. The client may keep retrying while the application still lacks processing capacity during broker downtime.

### 5.3. Server-Side HA: Verify Real Config Rather Than Inferring from Client URLs

Artemis supports HA policies such as **replication** and **shared store**. Which to use depends on storage, latency, failure domains, and topology. Tests must verify at a minimum:

- Primary and backup belong to the same supported HA group/cluster configuration.
- Backup actually syncs/reads the store under the chosen mode.
- Network paths and authentication between brokers work.
- Clients receive backup endpoint/topology announcements.
- After primary loss, backup is promoted per policy; two active servers never accept writes contrary to design.
- Persistent messages and durable subscription queues survive failover.

Never treat a generic XML fragment as proof HA is ready. Use **broker configuration validation, management topology, startup logs, and failover tests** on your exact Artemis release.

### 5.4. Security for Clients and Backups

Clients must authenticate to the target node after failover. If a TLS certificate is valid only for the primary hostname while the backup has another hostname, failover can fail on hostname verification. Check SANs/trust chains for **every endpoint that can be advertised**.

Roles needed for durable subscriptions may include consume and permission to create durable queues/addresses depending on provisioning policy. Pre-provision destinations as broker admin if application users should only hold consume permissions.

## 6. ActiveMQ Classic: Failover Transport Differs from Artemis Core HA

ActiveMQ Classic clients typically use **Failover Transport**:

~~~text
failover:(tcp://classic-a.internal:61616,tcp://classic-b.internal:61616)?initialReconnectDelay=100&maxReconnectAttempts=-1&useExponentialBackOff=true
~~~

- `failover:(...)` lists transport endpoints the client may attempt.
- `initialReconnectDelay` sets the initial wait before retry.
- `maxReconnectAttempts=-1` specifies unlimited retries.
- `useExponentialBackOff=true` enables exponential backoff across retries.

This is **client transport failover**; it does not synchronize message stores between two independent brokers. The endpoints must belong to a valid server-side topology such as master/slave or a Classic release-appropriate HA/network mechanism. Listing two standalone brokers allows clients to reconnect to the second broker, yet messages stored on the first will not magically appear there.

### 6.1. Classic Durable Topic Subscriptions

Classic also uses client IDs and durable subscription names in JMS. Operating rules are similar:

- Use the same client ID and subscription name to reconnect to the same durable subscription.
- Do not unsubscribe when closing a connection temporarily.
- Inspect durable subscriber lists and pending queues/backlogs with the appropriate management tools.
- When using multiple brokers via Network of Brokers, distinguish **network demand forwarding** from broker HA; durable subscription forwarding needs dedicated tests matching network connector configuration.

Traditional Classic clients may use `javax.jms`; Spring Boot 3 requires `jakarta.jms`-compatible clients. Never mix dependencies/namespaces in the same lab.

## 7. Java/Jakarta JMS Lab: Publish, Durable Subscribe, Crash, and Recover

This lab uses Artemis **2.40.0**, Java 17, and Jakarta JMS 3.1. It tests **subscription recovery and transaction redelivery**, and does not replace server-side HA tests. The broker needs a MULTICAST topic `orders.events` and a lab user authorized to publish/consume durable subscriptions.

### 7.1. Project Layout

~~~text
jms-recovery-lab/
├── pom.xml
└── src/main/java/lab/RecoveryLab.java
~~~

`pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab</groupId>
    <artifactId>jms-recovery-lab</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.40.0</version>
        </dependency>
        <dependency>
            <groupId>jakarta.jms</groupId>
            <artifactId>jakarta.jms-api</artifactId>
            <version>3.1.0</version>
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
~~~

### 7.2. Test Program

File `src/main/java/lab/RecoveryLab.java`:

~~~java
package lab;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;
import jakarta.jms.Topic;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class RecoveryLab {
    private static final String TOPIC = "orders.events";
    private static final String CLIENT_ID = "billing-service";
    private static final String SUBSCRIPTION = "billing-v1";
    private static final String SELECTOR =
            "eventType = 'order.confirmed'";

    private RecoveryLab() {}

    public static void main(String[] args) {
        if (args.length == 0) {
            throw new IllegalArgumentException(
                    "init | publish <eventId> | consume | crash-before-commit | unsubscribe");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = required("BROKER_USER");
        String password = required("BROKER_PASSWORD");

        try (ActiveMQConnectionFactory factory =
                     new ActiveMQConnectionFactory(url)) {
            switch (args[0]) {
                case "init" -> initialize(factory, user, password);
                case "publish" -> {
                    if (args.length != 2) {
                        throw new IllegalArgumentException(
                                "publish <stable-eventId>");
                    }
                    publish(factory, user, password, args[1]);
                }
                case "consume" ->
                        consumeOne(factory, user, password, false);
                case "crash-before-commit" ->
                        consumeOne(factory, user, password, true);
                case "unsubscribe" ->
                        unsubscribe(factory, user, password);
                default -> throw new IllegalArgumentException(
                        "Unknown mode: " + args[0]);
            }
        }
    }

    private static void initialize(
            ConnectionFactory factory, String user, String password) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            context.setClientID(CLIENT_ID);
            Topic topic = context.createTopic(TOPIC);

            try (JMSConsumer ignored = context.createDurableConsumer(
                    topic, SUBSCRIPTION, SELECTOR, false)) {
                System.out.println("DURABLE_SUBSCRIPTION_READY"
                        + " clientId=" + CLIENT_ID
                        + " name=" + SUBSCRIPTION);
            }
        }
    }

    private static void publish(
            ConnectionFactory factory, String user, String password,
            String eventId) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Topic topic = context.createTopic(TOPIC);
            TextMessage message =
                    context.createTextMessage("OrderConfirmed");
            message.setStringProperty("eventId", eventId);
            message.setStringProperty(
                    "eventType", "order.confirmed");

            context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .send(topic, message);

            context.commit();
            System.out.println("PRODUCER_COMMITTED eventId=" + eventId);
        }
    }

    private static void consumeOne(
            ConnectionFactory factory, String user, String password,
            boolean crashBeforeCommit) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            context.setClientID(CLIENT_ID);
            Topic topic = context.createTopic(TOPIC);

            try (JMSConsumer consumer = context.createDurableConsumer(
                    topic, SUBSCRIPTION, SELECTOR, false)) {
                Message message = consumer.receive(15_000);
                if (message == null) {
                    System.out.println("NO_MESSAGE");
                    return;
                }

                String eventId = message.getStringProperty("eventId");
                System.out.println("RECEIVED eventId=" + eventId
                        + " deliveryCount="
                        + (message.propertyExists("JMSXDeliveryCount")
                           ? message.getIntProperty("JMSXDeliveryCount")
                           : 1));

                if (crashBeforeCommit) {
                    System.out.println("CRASHING_BEFORE_JMS_COMMIT");
                    // Lab only: abruptly stops process without calling
                    // context.commit() or graceful close.
                    Runtime.getRuntime().halt(23);
                }

                // ACK boundary demo. Production needs DB inbox/idempotency
                // and DB commit before committing the JMS session.
                context.commit();
                System.out.println("JMS_COMMITTED eventId=" + eventId);
            }
        }
    }

    private static void unsubscribe(
            ConnectionFactory factory, String user, String password) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            context.setClientID(CLIENT_ID);
            context.unsubscribe(SUBSCRIPTION);
            System.out.println("DURABLE_SUBSCRIPTION_REMOVED"
                    + " clientId=" + CLIENT_ID
                    + " name=" + SUBSCRIPTION);
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + key);
        }
        return value;
    }
}
~~~

### 7.3. Meaning of Each Mode

| Mode | Action | What it proves |
|---|---|---|
| `init` | Creates durable consumer then closes | Subscription identity is created and persists |
| `publish event-1` | Publishes persistent message and commits JMS | Event is stored by broker per persistence contract |
| `consume` | Receives one event then commits | Subscription recovers and consumer ACKs/commits |
| `crash-before-commit` | Receives message then halts process abruptly | Uncommitted message is redelivered |
| `unsubscribe` | Deletes durable subscription | Used only when intentionally retiring subscription |

**Critical conditions:**

- Run `init` **before** going offline; if the durable subscription does not yet exist, the broker has no subscription backlog to recover.
- Run `publish` while the subscriber is offline to prove message retention.
- Use the exact same `CLIENT_ID`, `SUBSCRIPTION`, and `SELECTOR` upon reconnect.
- `unsubscribe` deletes the durable subscription and can delete its backlog; never run it to "normally close a consumer."
- `Runtime.halt` is a lab process-crash test. It does not simulate host power loss or disk failure; the broker must detect the closed socket before redelivering.
- This code does not write to a DB; the `JMS_COMMITTED` log proves only that the JMS transaction committed, not external business effects.
- If reading `JMSXDeliveryCount`, verify provider support; values may start at 1 and increment on redelivery.

### 7.4. Running the Durable Recovery Test

PowerShell:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61616"
$env:BROKER_USER = "lab"
$env:BROKER_PASSWORD = "LAB_ONLY_PASSWORD"

mvn -q -DskipTests package

# 1. Create durable subscription first.
mvn -q exec:java "-Dexec.mainClass=lab.RecoveryLab" "-Dexec.args=init"

# 2. Subscriber offline: publish two persistent events.
mvn -q exec:java "-Dexec.mainClass=lab.RecoveryLab" "-Dexec.args=publish evt-1001"
mvn -q exec:java "-Dexec.mainClass=lab.RecoveryLab" "-Dexec.args=publish evt-1002"

# 3. Reconnect with same clientID + subscription name.
mvn -q exec:java "-Dexec.mainClass=lab.RecoveryLab" "-Dexec.args=consume"
mvn -q exec:java "-Dexec.mainClass=lab.RecoveryLab" "-Dexec.args=consume"
~~~

The subscriber is expected to receive the events published while offline. If an event does not appear, inspect the subscription queue, selector, expiry, message persistence, and broker store before blaming reconnect logic.

### 7.5. Running the Crash-Before-Commit Test

1. Generate and publish a new event, e.g., `evt-2001`.
2. Run the crashing consumer:

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.RecoveryLab" "-Dexec.args=crash-before-commit"
~~~

The process exits with code 23 after printing `RECEIVED` but before `JMS_COMMITTED`.
3. Wait for the broker to detect the closed connection and reclaim the uncommitted delivery.
4. Run `consume` again with the same clientID/subscription.
5. Verify the event is redelivered and commits cleanly.

Do not assume redelivery is instantaneous; detection/recovery has latency. If the broker has not reclaimed the session yet, inspect connection state and consumer count. Never delete the subscription to "clean up" before verifying the message.

## 8. Testing Network Interruptions and Reconnects

### 8.1. Different Levels of Disruption

| Simulation | How to induce in lab | Symptoms |
|---|---|---|
| TCP reset | Close socket/proxy between client and broker | Client receives connection failure quickly |
| Packet drop | Firewall drops traffic briefly | Timeout/heartbeat failure, retransmits |
| Increased latency | Network emulator adds delay | ACK/receive latency rises, reconnect may not trigger yet |
| One-way partition | Block one direction while keeping the reverse | Asymmetric heartbeat/response behavior, unpredictable timeouts |
| DNS endpoint change | Switch service DNS to another node in lab | Client reconnects per resolver/cache policy |
| Invalid TLS certificate | Swap in test cert with wrong SAN/CA | TLS handshake fails; retries cannot fix the cert |

Do not treat every timeout as a dead broker. The broker may be completely healthy while the return response path is blocked.

### 8.2. Repeatable Test Scenario

1. Start the lab broker and subscriber.
2. Record UTC timestamp, connection count, consumer count, queue depth, and last committed event ID.
3. Publish a stream with ascending sequence/eventIds.
4. Cut client connectivity for 10–30 seconds via a proxy or dedicated network namespace.
5. Keep producer/consumer running under their configured retry policies.
6. Restore the network.
7. Observe client reconnect, recreation of sessions/consumers, and queue backlog draining.
8. Reconcile event IDs: which committed, which redelivered, any gaps or duplicate business effects.
9. Repeat with latency, packet loss, and asymmetric partitions.

**Never run firewall or network-shaping commands on shared/production hosts.** Create a separate network namespace, container network, or test proxy to limit blast radius.

### 8.3. Expectations for Client Reconnect

Once transport recovers, the application may need to recreate:

- JMS connection/session/context.
- Producers/consumers.
- Listener containers or consumer subscriptions.
- Uncommitted transactions and business retry state.

Some clients/providers automatically recover connections and sessions per HA/reconnect policy, yet the application must still handle error callbacks and lifecycles. Never retain references to a closed or invalid JMSContext/consumer and continue using them as if nothing happened.

For Spring JMS, verify the listener container exhibits proper recovery/reconnect behavior, consumer count recovers, and readiness/health checks do not report healthy while listeners remain disconnected.

## 9. Testing Broker Restarts: Graceful and Abrupt Crash

### 9.1. Graceful Restart

Goal: the broker has time to close connections and shut down its store cleanly.

1. Publish persistent messages and commit.
2. Confirm the queue/subscription backlog reaches a known count.
3. Stop the broker via its supported service manager or CLI.
4. Verify the process stops completely and the store closes.
5. Start the same instance/store again.
6. Wait for the broker to report ready and clients to reconnect.
7. Consume and reconcile event IDs, counts, ordering, and durable subscriptions.

Passes when uncommitted/unacked persistent messages recover per semantics, durable subscriptions remain intact, and consumers resume processing.

### 9.2. Abrupt Process Crash

Abrupt crashes differ from graceful restarts:

- The process exits without running shutdown hooks.
- The broker must recover its journal/store upon restart.
- Client-side connections may detect the loss only after failure checks/timeouts.
- In-flight messages dispatched but unacked may redeliver.
- Recovery duration depends on store size, paging, journal, and configuration.

Run only on a lab broker. Use process/container kills inside an isolated environment; **never** delete journal/page/large-message files and never reuse a data directory while the old process is still running.

### 9.3. Verifying Persistence Using Event IDs

Generate a contiguous batch of messages with sequential IDs:

~~~text
evt-000001
evt-000002
...
evt-001000
~~~

After restart, consumers record received event IDs in test output. Compare:

- Total events acknowledged as committed by the producer.
- Total events committed by the consumer.
- Missing event set.
- Duplicate event set.
- Messages still sitting in queues/subscriptions.
- Whether any events moved to DLQ/expiry/scheduled queues.

Do not just compare queue depth before and after; queue depth can shrink because consumers ACKed or grow due to redeliveries, without verifying complete event identity.

## 10. Testing HA Failover: Reconnecting to Backup and Verifying State

### 10.1. Prerequisites to Call Something Failover

A client URL with `ha=true` or Classic `failover:(...)` does not create server HA. Before testing, you must have:

- Primary/backup or version-appropriate HA topology.
- Properly configured shared store or replication.
- Backup synchronized with sufficient state per policy.
- Clients informed of topology/backup endpoints.
- Working network/security among clients, primary, backup, and cluster nodes.
- Fencing/activation ensuring no two active writers violate design.

### 10.2. Artemis Core Client

Lab client URL:

~~~text
tcp://mq-primary:61616?ha=true&reconnectAttempts=-1&retryInterval=1000&retryIntervalMultiplier=2.0&maxRetryInterval=30000
~~~

Verify the broker advertises a valid topology and backup connector. If the client knows only the primary with no topology updates or backup endpoint, `ha=true` cannot guess the backup address.

Scenario:

1. Publish persistent messages and commit on primary.
2. Have a transacted consumer receive a message without committing.
3. Stop the primary per the failover test plan.
4. Observe backup activation and client topology update.
5. Wait for client reconnect; verify producer/consumer sessions recover.
6. Reconcile persistent messages, durable subscriptions, and redelivery.
7. Confirm two primaries are not accepting writes simultaneously.

### 10.3. Classic Failover Transport

Lab URI:

~~~text
failover:(tcp://classic-a:61616,tcp://classic-b:61616)?initialReconnectDelay=100&maxReconnectAttempts=-1&useExponentialBackOff=true
~~~

For a meaningful test, both endpoints must belong to a supported Classic HA/replication topology. If `classic-b` is a standalone broker, the client can reconnect successfully yet see none of the messages stored on A. **Transport failover is not data replication.**

### 10.4. Outcomes to Distinguish

| Outcome | Conclusion |
|---|---|
| Client reconnects to backup, message state intact | Failover and store/topology appear healthy; continue business checks |
| Client reconnects yet queue is empty | Possible wrong store/topology, or messages ACKed/expired/routed elsewhere; reconcile IDs |
| Client cannot find backup | Topology advertisement, connector URI, DNS/network, or HA config issue |
| Both brokers active | Severe fencing/split-brain bug; stop test and investigate |
| Consumer redelivers uncommitted event | Valid redelivery; requires idempotent handler |
| Producer retry creates duplicate | Expected when send outcome is unknown; requires eventId/dedupe |
| Client connected yet listener not receiving | Connection alone does not mean consumer recreated or subscription/ACL valid |

## 11. Testing Idempotency and Duplicates After Recovery

### 11.1. Inbox Table in the Same Transaction as Business Updates

PostgreSQL example:

~~~sql
CREATE TABLE processed_events (
    event_id VARCHAR(120) PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Consumer pseudocode:

~~~java
// Inside a single DB transaction:
boolean firstDelivery = inboxRepository.insertIfAbsent(eventId);

if (firstDelivery) {
    orderService.apply(event);
}
// Commit DB transaction before committing JMS session.
jmsContext.commit();
~~~

`insertIfAbsent` should be implemented as an atomic operation backed by a unique constraint, e.g.:

~~~sql
INSERT INTO processed_events(event_id)
VALUES (?)
ON CONFLICT (event_id) DO NOTHING;
~~~

If the insert affects 1 row, it is a new event and the business update executes **within the same DB transaction**. If 0 rows, the event was already processed and side effects do not repeat. Commit the JMS session only after the DB commit.

If the DB commits successfully yet the process dies before JMS commit, the message redelivers; the inbox unique constraint prevents repeating the side effect on the second pass.

### 11.2. Producer Retries Must Also Preserve Identity

A producer must never generate a new event ID on each retry. When original events are stored in a transactional outbox, the event ID is created once and the relay resends the exact same ID to the broker. On producer timeouts, the outbox retains the unconfirmed state and retries may create transport duplicates, while consumer deduplication protects business effects.

### 11.3. Broker Duplicate Detection Does Not Replace an Inbox

Artemis duplicate detection can help strip certain duplicates at the broker using duplicate IDs/caches. However:

- Caches have bounded sizes and scopes.
- Replays from external sources or DLQs can bypass the original duplicate path.
- Crashes between DB commit and JMS ACK still trigger redelivery.
- Duplicate detection has no visibility into database side effects.

Therefore, tests must include **eventId + DB unique constraint** even when broker duplicate detection is enabled.

## 12. End-to-End Test Matrix

| ID | Fault | Preconditions | Pass criteria |
|---|---|---|---|
| NET-01 | Client loses TCP for 15s | Reconnect policy enabled | Client reconnects, consumer recreated |
| NET-02 | Packet loss / high RTT | Isolated network lab | Timeouts/latency measured, no loss beyond RPO |
| NET-03 | Asymmetric partition | Test proxy/firewall | Outcomes classified; duplicates cause no duplicate side effects |
| BRK-01 | Graceful broker restart | Persistent backlog | Store/subscriptions recover, clients reconnect |
| BRK-02 | Broker process crash | Lab store holds data | Journal recovers, unacked messages redeliver |
| HA-01 | Primary failover | Synced HA pair | Backup activates, clients fail over, persistent state intact |
| HA-02 | Backup unreachable | HA lab | Alerts and RTO failure recorded, no false PASS |
| HA-03 | Split-brain guard | Fencing/test topology | Never two active writers |
| SUB-01 | Subscriber offline after durable sub created | Stable durable identity | Matching messages retained |
| SUB-02 | Reconnect with same clientID/name | Unchanged selector | Backlog dispatched |
| SUB-03 | Change selector on same subscription name | Existing backlog | Conflict detected, backlog not silently dropped |
| SUB-04 | Intentional unsubscribe | Backlog reconciled | Subscription removed cleanly, audited |
| ACK-01 | Consumer crash before JMS commit | Transacted session | Message redelivers |
| ACK-02 | Crash after DB commit before JMS commit | Inbox/unique constraint | Redelivery creates no duplicate business effect |
| ACK-03 | Producer loses response after commit | Stable eventId | Retry creates no duplicate side effect |
| CLS-01 | Classic failover URI | Classic HA topology | Client reconnects to stateful broker properly |
| CLS-02 | Classic reconnect to standalone broker | No replication | Test proves state does not auto-sync |

## 13. Designing Automated Tests and Avoiding False Positives

### 13.1. Every Test Needs Clear Markers

Attach `eventId` and `testRunId` to message properties. Log milestones:

~~~text
PUBLISHED eventId=evt-1001 runId=run-42
BROKER_RECONNECTED node=backup-b
SUBSCRIPTION_READY clientId=billing-service name=billing-v1
RECEIVED eventId=evt-1001 deliveryCount=2
DB_COMMITTED eventId=evt-1001 firstDelivery=false
JMS_COMMITTED eventId=evt-1001
~~~

These lines are an **illustrative test-harness log schema**, not Artemis default logs. Record UTC timestamps, broker nodes, and process IDs to correlate events.

### 13.2. Never Use Sleep Alone as a Recovery Condition

Instead of waiting a fixed 30 seconds and assuming the broker failed over, poll conditions with bounded timeouts:

- Backup broker reports active via management/health endpoint.
- Client connection/consumer counts recover.
- Durable subscription queue holds expected backlog.
- Expected event IDs have been received.
- Business DB holds exactly one row per event ID.

If the deadline expires unmet, fail the test with diagnostic snapshots. Never stretch timeouts indefinitely just to turn a test green.

### 13.3. Cleaning Up Test State Safely

- Use dedicated queues/topics/subscriptions per test run.
- Never delete a durable subscription before reading its backlog and reconciling event IDs.
- Call `unsubscribe` only once the test no longer needs the backlog.
- Never delete journal/page files via filesystem commands.
- Apply TTLs or cleanup policies only to explicitly identified test data; avoid using TTL to hide unhandled messages.
- Record the broker config revision for failure reproduction.

## 14. Metrics to Observe During Recovery

| Metric | Before fault | During fault | After recovery |
|---|---|---|---|
| Client connection state | Connected | Failed/retrying | Connected to right node |
| Broker node role | Primary/active | Backup activating | Single active per topology |
| Queue message count | Baseline | Backlog grows/held | Drains per consumer throughput |
| Delivering count | Normal | Possibly pending/recovering | Delivery/ACK stable |
| Durable subscription backlog | Per load | Grows while offline | Drains after reconnect |
| Redelivery count | Baseline | May spike | Returns to steady level |
| DLQ count | Baseline | May rise from poison messages | No abnormal growth |
| Disk/journal/page | Has headroom | May rise | Stabilizes/cleans up properly |
| Reconnect attempts | 0/low | Increases | Stops rising after recovery |
| Business inbox duplicates | 0 | Redeliveries may appear | One business effect per event ID |

Do not monitor `connection count` alone. A client can establish a connection yet fail to re-register the right subscription, hit a selector mismatch, or fail ACL checks.

## 15. Runbook When Subscriptions Fail to Recover

1. Confirm which broker is currently active and verify the client URL/topology.
2. Check whether the runtime's `clientID` and `subscriptionName` match the previous identity.
3. Confirm the durable subscription still exists; never invent a new identity to dodge an error.
4. Verify the selector matches the subscription metadata originally created.
5. Verify the destination is a topic/MULTICAST and check whether the subscription queue has backlog.
6. Check auth/ACL: consume and durable subscription/queue creation permissions if required.
7. Check message expiry, DLQ, purges, or administrative unsubscribes.
8. Confirm the client recreated its consumer after reconnect.
9. Reconcile event IDs across producer, subscription queue, consumer logs, and DB inbox.
10. Retire/recreate subscriptions only under a drain/replay plan with change approval.

If a subscriber reconnects with a new clientID, the broker may create a separate durable subscription while the old subscription retains its backlog. Never delete the old queue until ownership is identified and event handling is decided.

## 16. Anti-Patterns in Recovery Testing

- **Testing only graceful restarts:** skips journal recovery and abrupt connection drops.
- **Testing only TCP reconnects:** does not prove the HA backup holds state.
- **Using non-persistent messages to test persistence:** tests the wrong contract.
- **Not creating the durable subscription before publishing offline:** leaves no subscription backlog to recover.
- **Changing clientID per deployment:** leaves behind orphaned durable subscriptions.
- **Calling unsubscribe to "reset tests":** can wipe backlog and mask message loss.
- **Checking queue depth alone:** fails to reconcile event IDs and business commits.
- **Retrying producers with new IDs:** creates business duplicates.
- **ACKing before DB commit:** can lose business effects if the DB fails after ACK.
- **Calling a failover URI "HA":** client transport does not sync stores across standalone brokers.
- **Treating infinite reconnect as an SLA:** retrying forever does not meet recovery deadlines.
- **Using a single local broker to claim HA:** without a backup node, failover was never tested.
- **Testing only active subscribers:** ignores offline durable backlogs and selector identity.

## 17. Acceptance Checklist

- [ ] Defined RPO, RTO, duplicate tolerance, and subscription retention.
- [ ] Separated network interruptions, graceful restarts, abrupt crashes, and HA failover.
- [ ] Persistent messages are published in transacted sessions and committed.
- [ ] Transacted consumers are crash-tested before JMS commit with redelivery verified.
- [ ] DB inbox/idempotency is verified in the DB-commit-before-JMS-ACK window.
- [ ] Durable subscriptions are created before subscribers go offline.
- [ ] Reconnects reuse the exact `clientID`, subscription name, and selector.
- [ ] `unsubscribe` runs only when intentionally retiring a subscription.
- [ ] Artemis HA topology/backup state is verified; `ha=true` is not mistaken for creating HA.
- [ ] Classic failover transport is distinguished from replication/server HA.
- [ ] TLS certificates/SANs/ACLs are valid for every failover target node.
- [ ] Full partitions, packet loss, latency, and asymmetric failures are tested in an isolated network lab.
- [ ] Event IDs, message counts, redeliveries, DLQs, and business effects are reconciled.
- [ ] Metrics cover reconnects, consumer counts, subscription backlogs, oldest message age, disk, and node roles.
- [ ] Tests use bounded condition polling/deadlines rather than fixed sleeps as proof.
- [ ] Cleanup never deletes journals, paging files, or unreconciled durable backlogs.

## 18. Conclusion

**Disconnections, restarts, failover, and subscription recovery are four related tests that never substitute for one another.** Network reconnect restores only transport; broker restart must also recover the store; HA failover requires real server-side topology and backup state; durable subscriptions must preserve identity to catch up on backlog once online.

A valid test traces from **producer commit -> broker persistence -> consumer delivery -> business commit -> JMS ACK**, reconciles event IDs after every fault, and tolerates redeliveries/duplicates across uncertain windows. Artemis Core HA and Classic Failover Transport have distinct configurations, and both require proper server-side topologies. Only combining **persistent messages, durable subscriptions, transactions, idempotency, fault injection, and observability** proves that a messaging system recovers within its committed RPO/RTO.
