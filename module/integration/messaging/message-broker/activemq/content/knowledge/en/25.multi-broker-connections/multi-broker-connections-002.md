# Network Connector, Duplex, Include/Exclude Destinations, and Network TTL

> **Chapter:** Multi-Broker Connections  
> **Scope:** **Apache ActiveMQ Classic 5.x**, the *Network of Brokers* mechanism based on `networkConnector`. This lesson analyzes demand-based message forwarding, `duplex`, the `dynamicallyIncludedDestinations` / `staticallyIncludedDestinations` / `excludedDestinations` group, and `networkTTL`. **Artemis does not use Classic's `NetworkConnector` configuration as-is**; choose bridges, cluster connections, or federation according to the Artemis topology.

## 1. A Network Connector Is Not a JMS Client Connection

Suppose a system has two Classic brokers:

- **Broker A** in the sales domain: producers send to `demo.orders.public`.
- **Broker B** in the processing domain: consumers receive from `demo.orders.public`.
- Only permitted destinations may be exchanged; the internal queue `demo.orders.internal.audit` **must not be forwarded** across the broker network.

Producers and consumers still connect to their respective brokers using JMS. The link joining the two brokers is a **broker-created network bridge**, not a Java `ConnectionFactory`.

```mermaid
flowchart LR
    P["Producer in domain A"] --> A[("Broker A\n61616")]
    A -->|"networkConnector\nstatic:(tcp://B:61617)"| B[("Broker B\n61617")]
    B --> C["Consumer in domain B"]
    A -. "demo.orders.internal.*\nnot forwarded" .-> X["Excluded"]
```

Classic's default mechanism is typically **demand forwarding**: broker A receives information about interested consumers on B (via **consumer advisories**) and creates a corresponding *network consumer* on A to forward messages to B.

**Key distinctions:**

- For **queues**, B's network consumer is **a competing consumption path** alongside local consumers on A. Forwarding a message to B does not mean the broker is replicating the entire queue to two places.
- For **topics**, the bridge forwards messages to serve subscriptions on the peer broker per network bridge semantics; it does not automatically create historical copies for a subscriber that does not yet exist.
- `networkConnector` **does not copy the journal**, does not replace HA replication, and does not automatically turn brokers A and B into a shared-state cluster. Closing the network bridge affects routing/consumer reachability, not deleting persisted messages stored in queues.

## 2. How a Bridge Forms by Demand

A directional connection configuration **A → B** establishes a bridge from A to B. When B has a consumer on an allowed queue, A can receive an advisory and create a network consumer to forward messages from A to B.

```mermaid
sequenceDiagram
    participant C as Consumer on B
    participant B as Broker B
    participant A as Broker A
    participant P as Producer on A
    C->>B: Subscribe demo.orders.public
    B-->>A: Consumer advisory / demand
    Note over A: Create network consumer for matching destination
    P->>A: send order-1
    A->>B: forward order-1
    B->>C: deliver order-1
```

In a **dynamic-only** test, open the consumer on B **before** the producer sends on A and wait for the bridge to receive the advisory. If A has no remote consumer and the queue is not in the static list, A may **keep the message in queue A**. Not seeing the message on B when no consumer exists **does not prove the network connector is broken**.

### Related Attributes

| Attribute | Practical Meaning | Notable Values |
| --- | --- | --- |
| `uri` | How the broker locates the remote broker | `static:(tcp://broker-b:61617)` |
| `name` | Identifier for the network connector/JMX | Set a **unique** name when multiple bridges exist |
| `duplex` | One transport connection used to establish a **bidirectional** bridge | `false` by default |
| `dynamicallyIncludedDestinations` | Forward matching destinations **only when demand exists** | Empty usually means dynamic is unrestricted except exclusions |
| `staticallyIncludedDestinations` | Creates forwarding demand **regardless of remote consumers** | Should not be used broadly for all queues |
| `excludedDestinations` | Excludes a destination from **dynamic forwarding** | Does **not** exclude destinations in *static include* |
| `networkTTL` | Maximum broker hops for messages/consumer subscriptions | Default is usually **1** |
| `conduitSubscriptions` | Merges duplicate subscription demand | `true` is usually default |
| `decreaseNetworkConsumerPriority` | Prioritizes local consumers over network consumers by distance | Default varies across Classic versions |

**Requirement for dynamic routing:** do not arbitrarily disable `advisorySupport` on the broker. If advisories are disabled, the bridge **cannot automatically discover new consumers** as expected; an explicit static topology is needed if advisories are intentionally omitted.

## 3. Two-Broker XML Sample: A Opens a Connector to B

Assume two **Classic instances** run on one lab machine or two separate hosts; port `61616` belongs to A and `61617` to B. Each instance must have its **own `brokerName`** and **separate persistence directory**.

### 3.1. Broker B: Open Only the Listener for Brokers and JMS Clients

Snippet in B's `activemq.xml`, placed inside `<broker>`:

```xml
<transportConnectors>
    <transportConnector
        name="openwire-b"
        uri="tcp://0.0.0.0:61617"/>
</transportConnectors>
```

Broker B does not need a reverse network connector to A if A already sets `duplex=true`. In real deployments, use B's hostname/DNS instead of `localhost` and configure appropriate ACLs/TLS.

### 3.2. Broker A: Include/Exclude and Duplex

Snippet in A's `activemq.xml`:

```xml
<transportConnectors>
    <transportConnector
        name="openwire-a"
        uri="tcp://0.0.0.0:61616"/>
</transportConnectors>

<networkConnectors>
    <networkConnector
        name="sales-to-processing"
        uri="static:(tcp://127.0.0.1:61617)"
        duplex="true"
        networkTTL="2"
        conduitSubscriptions="true"
        decreaseNetworkConsumerPriority="true">

        <dynamicallyIncludedDestinations>
            <queue physicalName="demo.orders.>"/>
            <topic physicalName="demo.events.>"/>
        </dynamicallyIncludedDestinations>

        <excludedDestinations>
            <queue physicalName="demo.orders.internal.>"/>
            <topic physicalName="demo.events.private.>"/>
        </excludedDestinations>

        <staticallyIncludedDestinations>
            <queue physicalName="demo.audit.forward"/>
        </staticallyIncludedDestinations>

    </networkConnector>
</networkConnectors>
```

**These are configuration snippets**, not complete `activemq.xml` files. Insert them into the right `<broker>` of two separate instances, without duplicating sections if the file already has them. Brokers A/B also require persistence, security, and remaining XML sections matching the Classic version in use.

### Interpreting Each Destination

| Destination Sent on A | Target State | Expected Outcome |
| --- | --- | --- |
| Queue `demo.orders.public` | Consumer exists on B | **Dynamic include**: eligible to forward A → B |
| Queue `demo.orders.internal.audit` | Consumer exists on B | **Dynamic exclude**: not forwarded through this bridge |
| Topic `demo.events.order` | Subscription exists on B | Dynamic include; forwarded for interested subscription |
| Topic `demo.events.private.secret` | Subscription exists on B | Excluded from dynamic forwarding |
| Queue `demo.audit.forward` | No consumer on B | **Static include**: can forward and store on B even without a consumer |
| Queue `demo.unlisted` | Consumer exists on B | Not in includes → not forwarded through this bridge |

In the sample configuration, `dynamicallyIncludedDestinations` restricts the **dynamic group**. `demo.audit.forward` is forwarded via **static include**, even though it is not in dynamic include.

**Precedence trap:** `excludedDestinations` **does not apply to `staticallyIncludedDestinations`**. Never put a sensitive queue in the static list and rely on a broader exclude to protect it. Remove it from the static list and use broker authorization/firewalls as the real protection layer.

**Wildcards:** ActiveMQ Classic uses `>` to match multiple destination name levels and `*` for a single level. Wildcards are supported with `dynamicallyIncludedDestinations` and `excludedDestinations`; do **not** assume wildcards work in `staticallyIncludedDestinations`. For static, list **specific destinations**.

## 4. `duplex=true`: Bidirectional Over One Connection

Not setting `duplex=true` does not mean every message always flows both ways. By default, a connector is **directional**; if broker A opens a connector to B, A → B is the active direction.

With `duplex=true`:

- Broker A establishes **one network transport connection** to B and through it sets up a **reverse bridge B → A**.
- B can forward messages back to A when A has consumers matching the corresponding filters/demand.
- The bridge configuration is propagated to the remote side to create the bidirectional half.
- Suitable when **only A can open outbound connections to B** due to NAT/firewalls or when B should not proactively open ports to A.

```mermaid
flowchart LR
    A[("Broker A\ninitiates TCP connection")] <-->|"duplex=true\none transport connection"| B[("Broker B")]
    CA["Consumer on A"] --> A
    B --> PB["Producer on B"]
```

### Do Not Over-Configure Reverse Connectors

Between two brokers, **one** `networkConnector duplex=true` on A is usually sufficient. If B also configures a `duplex=true` connector pointing back to A, unintended extra bridges/demand can form, wasting resources and increasing unpredictable routing.

Some topologies require **multiple network connectors** to isolate topic/queue traffic or increase capacity; in that case use **unique `name`s** and verify against duplicate routes. If each direction needs different rules (separate filters, separate policies), consider two intentionally designed **one-way connectors** rather than assuming one duplex connector gives two independent policy sets.

### Reverse-Direction Security

`duplex=true` creates a **bidirectional** forwarding path with the applied configuration scope. When enabling it on a config originally intended only for A → B, evaluate whether B → A should be allowed to accept `demo.orders.*`. Combine destination allowlists, users/roles on both brokers, and firewalls; **network TTL and excludes do not replace ACLs**.

## 5. Dynamic Include, Static Include, Exclude: Choosing Correctly

### 5.1. Dynamic: Forward Only on Demand

```xml
<networkConnector
    name="dynamic-only"
    uri="static:(tcp://broker-b:61617)">
    <dynamicallyIncludedDestinations>
        <queue physicalName="demo.orders.>"/>
        <topic physicalName="demo.events.>"/>
    </dynamicallyIncludedDestinations>
</networkConnector>
```

This fits when consumers can run across multiple brokers and network traffic should follow consumers. For queues, do not confuse this with **replication**. Transferred messages may be sent to B to serve consumers, and consumer moves combined with backlogs can create situations requiring ordering/prefetch control.

### 5.2. Static: Forward Even Without Remote Consumers

```xml
<networkConnector
    name="audit-forward"
    uri="static:(tcp://broker-b:61617)"
    staticBridge="true">
    <staticallyIncludedDestinations>
        <queue physicalName="demo.audit.forward"/>
    </staticallyIncludedDestinations>
</networkConnector>
```

With `staticBridge=true`, the connector **does not rely on advisories about remote consumers** and instead uses `staticallyIncludedDestinations` to generate demand. Useful when broker A is an ingress node and must push data to B so **B holds the backlog** even while workers are not yet running.

Do not set `staticBridge=true` while expecting the connector to automatically forward additional queues solely based on B's consumers. `staticBridge` is a topology choice, not an automatic reliability enhancer.

### 5.3. Exclude Is a Dynamic Filter, Not a Security Boundary

```xml
<excludedDestinations>
    <queue physicalName="demo.orders.internal.>"/>
    <topic physicalName="demo.events.private.>"/>
</excludedDestinations>
```

This is a filter within **a specific connector**. If broker A has another connector with a broad include, a destination excluded on the first connector can still be forwarded over the second path. To prevent data leakage, beyond filters you must verify:

- All active `networkConnectors` and alternate paths.
- Each connector's `staticallyIncludedDestinations`.
- The principal's `read/write` permissions on the remote broker, network connector credentials, and network segmentation.
- Virtual Topics, Composite Destinations, or virtual queues that can produce **physical destinations different** from the original topic/queue.

Do not use `excludedDestinations` as sole proof of data isolation.

## 6. `networkTTL`: Number of **Broker Hops**, Not Lifetime

`networkTTL` is the hop limit for **messages and consumer demand** across a Network of Brokers. The default is usually `1`. Chain example:

```mermaid
flowchart LR
    A[("Broker A")] -->|"hop 1"| B[("Broker B")]
    B -->|"hop 2"| C[("Broker C")]
    C --> D["Final consumer"]
```

- `networkTTL=1`: suitable for exchange between **two adjacent brokers**; demand at C may fail to propagate back to A through B, preventing A from forwarding to C's consumer.
- `networkTTL=2`: allows **two hops** A → B → C if configurations/filters on both links also permit it.
- In a mesh/cyclic network A–B–C–A, TTL prevents infinite looping paths, but **does not automatically guarantee business deduplication**, total ordering, or optimal routing.
- Higher TTL increases advisories/network subscriptions and routing choices; trading scalability for complexity.

**Do not confuse with JMS time-to-live**:

| Parameter | Unit | Applies To |
| --- | --- | --- |
| `networkTTL=2` | **Number of network hops** | Messages and consumer subscriptions across brokers |
| `messageTTL=2` | **Number of network hops** | Messages across the network, in Classic 5.9+ |
| `consumerTTL=2` | **Number of network hops** | Consumer demand/subscriptions across the network, in Classic 5.9+ |
| `producer.send(..., timeToLive=5000)` | **Milliseconds** | JMS message expiration after roughly 5 seconds |

Classic 5.9+ supports tuning `messageTTL` and `consumerTTL` independently. `networkTTL` affects both if they are not configured separately. In mesh topologies, setting `consumerTTL` very high lets demand reach the same consumer via multiple paths; design carefully to avoid dead routes/duplicate subscriptions.

### Warning When Splitting TTL

There is no universal formula "for N brokers set `networkTTL=N`" for every model. For a three-broker chain A–B–C, start with `2`, then verify:

1. Does the consumer on C create corresponding network consumers on B and A?
2. Do messages traverse the exact two hops without getting held on A/B?
3. If the consumer moves to B, do brokers avoid detours and prefer the local consumer?
4. Does the network have loops or parallel bridges causing duplicate demand?

In multi-consumer meshes, `suppressDuplicateQueueSubscriptions=true` can help limit duplicate demand under suitable conditions, alongside evaluating `conduitSubscriptions`/`decreaseNetworkConsumerPriority`. This is **routing tuning**, not a substitute for retry idempotency.

## 7. `conduitSubscriptions`, Selectors, and Unexpected Outcomes

By default `conduitSubscriptions=true` typically merges multiple subscriptions on the same destination into **a single network consumer**. This lowers demand subscription count/overhead, but for **queue consumers using different selectors on different brokers**, it can produce unintended distribution.

Example:

```text
A: producer sends messages color='red' and color='blue'
B: queue consumer selector color = 'red'
C: queue consumer selector color = 'blue'
A has network links to B and C
```

If the bridge merges demand and **does not evaluate selectors at A's side**, it may forward most messages to a broker lacking matching consumers; messages sit in queue B while consumer C needs them.

**Verified remediation approach**:

- In this queue-selector topology, test `conduitSubscriptions="false"` on the connector and measure routing when consumers have opposing selectors.
- Consider redesigning destinations (splitting queues by color/work type) instead of forcing the network bridge to filter complex business conditions.
- Do not blindly set `conduitSubscriptions=false` system-wide: it can increase demand subscriptions, network advisories, and broker overhead.

### Virtual Topics Can Also Skew Destination Assumptions

A Classic Virtual Topic consumer usually subscribes to a **physical queue** like `Consumer.A.VirtualTopic.Orders`. If the bridge only dynamically includes the **topic** `VirtualTopic.>` while actual demand comes from a virtual consumer queue, **there may be no matching advisory** to forward the topic as expected.

On supported Classic versions, configuring `useVirtualDestSubs=true` on the advisory emitter and relevant connectors may be needed for the bridge to see virtual destination consumers. Verify against the actual topology/version; do not assume a topic include automatically covers every consumer queue derived from a virtual topic.

## 8. Java JMS Probe: Send/Receive/Browse Across Two Brokers

Use **ActiveMQ Classic 5.x** with Java `javax.jms` and OpenWire to verify routing without adding complex producer/consumer logic. Maven example:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>5.19.0</version>
</dependency>
```

File `ClassicNetworkProbe.java`:

```java
import java.util.Enumeration;
import java.util.UUID;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.QueueBrowser;
import javax.jms.Session;
import javax.jms.TextMessage;

import org.apache.activemq.ActiveMQConnectionFactory;

public final class ClassicNetworkProbe {
    public static void main(String[] args) throws Exception {
        if (args.length < 3) {
            throw new IllegalArgumentException(
                "Usage: send|receive|browse A|B queueName");
        }

        String mode = args[0];
        String broker = args[1];
        String queueName = args[2];

        String url;
        if ("A".equals(broker)) {
            url = "tcp://127.0.0.1:61616";
        } else if ("B".equals(broker)) {
            url = "tcp://127.0.0.1:61617";
        } else {
            throw new IllegalArgumentException("Unknown broker: " + broker);
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        // Lab configures unauthenticated brokers. Production uses TLS + credentials.
        Connection connection = factory.createConnection();

        try {
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Queue queue = session.createQueue(queueName);

                switch (mode) {
                    case "send" -> {
                        MessageProducer producer =
                                session.createProducer(queue);
                        try {
                            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                            TextMessage message = session.createTextMessage(
                                    "probe-from-" + broker);
                            message.setStringProperty(
                                    "eventId", UUID.randomUUID().toString());
                            producer.send(message);
                            System.out.println(
                                    "Sent to " + broker + ": " + queueName);
                        } finally {
                            producer.close();
                        }
                    }
                    case "receive" -> {
                        MessageConsumer consumer =
                                session.createConsumer(queue);
                        try {
                            connection.start();
                            Message received = consumer.receive(15_000L);
                            if (received == null) {
                                System.out.println("No message within 15s");
                            } else {
                                System.out.println("Received on "
                                        + broker + ": eventId="
                                        + received.getStringProperty("eventId")
                                        + ", messageId="
                                        + received.getJMSMessageID());
                            }
                        } finally {
                            consumer.close();
                        }
                    }
                    case "browse" -> {
                        QueueBrowser browser = session.createBrowser(queue);
                        try {
                            connection.start();
                            Enumeration<?> it = browser.getEnumeration();
                            int count = 0;
                            while (it.hasMoreElements()) {
                                Message item = (Message) it.nextElement();
                                System.out.println("Pending eventId="
                                        + item.getStringProperty("eventId"));
                                count++;
                            }
                            System.out.println("Browsed " + count + " message(s)");
                        } finally {
                            browser.close();
                        }
                    }
                    default -> throw new IllegalArgumentException(
                            "Unknown mode: " + mode);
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

**Why include `browse`?** `receive` actually consumes and ACKs the message; `QueueBrowser` only observes. With static forwarding, browsing queue B after A sends proves the message arrived at queue B without a consumer processing it. Do not infer network state from a single `browse`: at that exact moment the broker might still be forwarding, especially right after the bridge reconnects.

### Test Commands When Running with Maven

Assuming the code is compiled and run with a classpath containing `activemq-client`; illustrative invocation syntax:

```text
# Terminal 1: open consumer B first, wait for demand to propagate across bridge
java ClassicNetworkProbe receive B demo.orders.public

# Terminal 2: while Terminal 1 is still waiting
java ClassicNetworkProbe send A demo.orders.public

# Test exclusion: consumer B waits but does not receive from A
java ClassicNetworkProbe receive B demo.orders.internal.audit
java ClassicNetworkProbe send A demo.orders.internal.audit

# Test static: no consumer B needed
java ClassicNetworkProbe send A demo.audit.forward
java ClassicNetworkProbe browse B demo.audit.forward
```

The `java` command must be run with the appropriate classpath via IDE/Maven or `-cp`; the block above focuses on the **logical** sequence of the verification cases. Do not run blocking `receive` and `send` sequentially in the same terminal expecting `receive` to run concurrently.

## 9. Verifying `duplex`, `TTL`, and Different Paths

### Lab A — Single Duplex Connector Between A/B

1. Configure `networkConnector duplex=true` only on A, with no reverse connector on B.
2. On A, run a consumer for queue `demo.orders.return`.
3. From B, send to `demo.orders.return`; wait for A's demand to reach B, then observe A receiving.
4. Disable `duplex` on A and restart the bridge in the lab; leave B → A unconfigured, verify B does not automatically forward in reverse.
5. Check the number of network bridges in JMX/logs: avoid two duplex connectors accidentally overlapping.

**PASS:** one connection establishes a bidirectional bridge when `duplex=true`; source B can serve consumer A when filters allow.

### Lab B — Dynamic Include and Exclude

1. Create a consumer on B for `demo.orders.public` before sending on A.
2. Send a message from A; confirm B receives it via the dynamic bridge.
3. Create a consumer on B for `demo.orders.internal.audit`, then send a message on A.
4. Confirm B does **not** receive it through this network connector; browse A to verify the message can still reside in queue A.
5. Test topics `demo.events.order` and `demo.events.private.secret` with subscriber B active; do not send before subscribing if testing dynamic forwarding.

**PASS:** only dynamic destinations matching include **and not matching exclude** trigger demand forwarding.

### Lab C — Static Include Without Consumer B

1. Ensure B has no active consumer on `demo.audit.forward`.
2. Send a persistent message from A to `demo.audit.forward`.
3. Browse the queue on B; the message can exist there because the static bridge creates demand even without an end consumer.
4. In another test config, put the same destination in both `excludedDestinations` **and static include**; observe that exclude does not override static. Then **remove static include** to block it for real.
5. If a static-only route is desired, test `staticBridge=true` with an explicit list.

**PASS:** accurately explains the difference between static forwarding and dynamic demand; does not treat exclude as an ACL.

### Lab D — Network TTL Across Three Brokers A–B–C

1. Create networks A → B and B → C with **distinct broker names**, each link including `demo.orders.>`.
2. Set `networkTTL=1` on the connectors, open consumer `demo.orders.public` only on C, and send on A; record path/queue depth.
3. Set `networkTTL=2` on the links, perform controlled restart/reconnect, repeat.
4. Observe consumer demand on B/A, messages on C, and bridge/hop metrics.
5. In cyclic topologies, inspect duplicate network subscriptions and routes; do not raise TTL indefinitely.

**PASS:** proves `networkTTL` governs **hop count**, not message expiration in seconds.

## 10. Diagnosing When the Bridge Does Not Forward as Expected

| Symptom | Causes to Check | Remediation |
| --- | --- | --- |
| A connects to B, but queue does not forward | No remote consumer/demand yet; dynamic include only | Open consumer B, wait for advisory; consider static include if non-demand forwarding is needed |
| Unrelated queues are still forwarded | Another connector has a broad include or static include | Audit **all** network connectors, not just one XML snippet |
| Excluded queue still appears on B | Queue is in `staticallyIncludedDestinations`; exclude applies only to dynamic | Remove from static include and enforce broker permissions |
| `duplex=true`, yet B does not send back | B lacks matching demand from A, or filters/authorization block it | Check consumer A, reverse bridge, role, destination name |
| Broker sees duplicate bridges | Both sides created duplex connectors or connector names collide | Keep topology intentional; unique bridge names |
| Broker C has consumer, but A does not route | `networkTTL`/`consumerTTL` insufficient for 2 hops | Adjust hop limit and verify demand propagation |
| Queue gets "stuck" with different selectors | `conduitSubscriptions=true` merges demand, selector not honored as expected at A | Test `conduitSubscriptions=false` or split destinations |
| Virtual Topic does not forward | Only topic included, while demand is on consumer queues | Check `useVirtualDestSubs` and virtual destination advisories |
| Dynamic routing stops after disabling advisories | Bridge lacks consumer advisories | Enable advisories or use `staticBridge` + explicit destinations |
| Duplicate messages / out-of-order | Intermediate bridge, redelivery, queue consumer competition | Idempotent consumers, review topology and ordering requirements |
| Network bridge up, but client send fails | Broker auth/TLS/transport differs from network demand | Verify connector credentials, protocol, destination ACL |
| Cross-broker request–reply fails on temp queue | `bridgeTempDestinations=false` or temp destination closed | Enable appropriately or design a fixed reply queue with explicit routing |

### Metrics to Measure

- JMX `NetworkConnector`: status, `Duplex`, `NetworkTTL`, `ConduitSubscriptions`, and connector config (fields may vary by version).
- Broker logs: network bridge started/stopped, reconnects, authentication/transport errors.
- Queue metrics **on both A and B**: `QueueSize`, `EnqueueCount`, `DequeueCount`, `ConsumerCount`, `InFlightCount`.
- Number of network consumers/demand subscriptions and advisory traffic; is the consumer actually active on B?
- End-to-end latency and `eventId`; avoid inferring solely from `JMSMessageID` or a single metric on one broker.

**Semantics warning:** A network bridge is an intermediate consumer/producer. Total ordering **is not preserved** across brokers; messages can move to the tail of the target queue or be redelivered during link interruptions. If once-only business effects are required, use stable event IDs and idempotency.

## 11. Differences from Artemis, Security, and Production Operations

`<networkConnector>`, `dynamicallyIncludedDestinations`, `excludedDestinations`, and `networkTTL` in this lesson belong to **ActiveMQ Classic**. In Artemis, multi-broker connectivity is organized via **cluster connections, bridges, federation**, and dedicated HA mechanisms; do not copy this XML into Artemis `broker.xml` expecting identical behavior.

Regarding Classic security:

- Broker A must be **authorized to connect** to B. A network connector can use `userName`/`password` for remote broker authentication, but do not hardcode secrets in VCS. For production use secret management/TLS and verify truststores/certificates.
- Grant appropriate permissions on destinations the bridge sends/receives; do not open wide `>` wildcards just to "silence errors".
- `excludedDestinations` and `networkTTL` **are not security layers** against data exposure. Other brokers may have different connectors/ACLs.
- Bridging temporary destinations (`bridgeTempDestinations`) supports cross-broker request–reply but generates extra advisories; disabling it reduces traffic when cross-broker request–reply is unneeded.
- Each broker has independent persistence, disk, ACLs, and failure domain. A bridge does not imply automatic HA failover for JMS clients; client failover transports and broker topology must be designed independently.

### Deployment Checklist

- [ ] Apply `networkConnector` XML only to **Classic**; recognize Artemis uses different configuration.
- [ ] Unique broker names, ports, DNS/TLS, and dedicated resources.
- [ ] Distinguish broker **network connectors** from **JMS client `ConnectionFactory`**.
- [ ] Choose **one-way** or **duplex** intentionally; avoid overlapping reverse bridges.
- [ ] Dynamic include only for destinations that require demand-driven forwarding.
- [ ] Static include only for destinations truly needing forwarding without remote consumers.
- [ ] Understand `excludedDestinations` does **not** override static include and does not replace ACLs.
- [ ] Avoid wildcards in static include unless confirmed supported by version/config.
- [ ] `networkTTL` covers hop count; not confused with JMS time-to-live.
- [ ] Tested `conduitSubscriptions`, selectors, virtual destinations, and mesh topologies.
- [ ] Dynamic bridges have proper advisories; `advisorySupport` not accidentally disabled.
- [ ] Monitoring in place for connectors, network demand, and destination metrics at both ends.
- [ ] Tested bridge crash/reconnect, consumer relocation, duplicates/ordering, and request–reply temp destinations if used.
- [ ] Designed idempotency, persistence, ACLs, and retries separately; do not treat Network of Brokers as default storage sync/HA.

## References

1. [Apache ActiveMQ Classic — Networks of Brokers](https://activemq.apache.org/components/classic/documentation/networks-of-brokers): network connector, duplex, included/excluded destinations, network TTL, conduit subscriptions, and advisory demand.
2. [Apache ActiveMQ Classic — Network Connector XBean Reference](https://activemq.apache.org/components/classic/documentation/xbean-xml-reference-50): connector attributes.
3. [Apache ActiveMQ Classic — JMX](https://activemq.apache.org/components/classic/documentation/jmx): inspecting network connector and destination statistics.
4. [Apache ActiveMQ Classic — Message Groups](https://activemq.apache.org/components/classic/documentation/message-groups): ordering considerations with multiple consumers/bridges.
5. [Apache ActiveMQ Artemis — Clusters](https://artemis.apache.org/components/artemis/documentation/latest/clusters.html): Artemis connection model, does not use Classic NetworkConnector XML.
