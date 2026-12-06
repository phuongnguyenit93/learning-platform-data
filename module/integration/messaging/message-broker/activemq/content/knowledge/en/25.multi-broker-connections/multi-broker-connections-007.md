# Artemis Core Bridge and Reliable Inter-Broker Forwarding

> **Chapter:** Multi-Broker Connections  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic/Artemis, asynchronous queue/topic messaging, JMS acknowledgment, transactions, redelivery, DLQ, and reliable operations.  
> **Primary scope:** **ActiveMQ Artemis Core bridge** between **two Artemis brokers**, not ActiveMQ Classic network connectors, JMS bridges, or a cluster connection. This lesson uses `broker.xml` compatible with the Artemis **2.57.0** model and Java 17/`jakarta.jms.*` to verify the forwarding path.

## 1. Problem: Data Enters Broker A, Yet Must Be Processed on Broker B

A system places **broker A** in the order-intake zone and **broker B** in the order-fulfillment zone. A Java producer sends `ShipmentRequested` commands to A; consumers on B must receive them. The A → B network may drop for several minutes, and both brokers have **independent stores**.

Requirements:

1. The producer only needs to send to **A**. It must not need to know B's endpoint or connection status.
2. B pauses or the network breaks: commands **durably committed** on A must wait, never disappearing just because the bridge is retrying.
3. B recovers: the bridge reconnects and **forwards the backlog** to an appropriate queue on B.
4. If B already accepted a command but the confirmation was lost in transit, the bridge may resend **without creating two copies in the target queue**, within the bounds of preserved duplicate detection.
5. Business consumers must still be **idempotent** in case of a crash between DB work and JMS ACK.

Lab diagram:

~~~mermaid
flowchart LR
    P["Java producer"] -->|"JMS PERSISTENT, commit"| AS["Broker A / source address lab.bridge.source"]
    AS --> AQ[("Source queue lab.bridge.source")]
    AQ -->|"Core bridge: remote Core protocol"| BA["Broker B / target address lab.bridge.target"]
    BA --> BQ[("Target queue lab.bridge.target")]
    BQ --> C["Java consumer: process + commit"]
    AQ -.->|"B down: wait, reconnect"| AQ
~~~

**A Core bridge is a broker-side mechanism:** It **consumes from an existing queue on A** and **forwards to an address on B**. Source and target **do not need to share a cluster**, do not share a journal/DB store, and typically each broker uses independent storage.

### End-of-Lesson Goals

You will be able to: configure both brokers, accurately explain `queue-name` and `forwarding-address`, analyze forwarding confirmation/duplicate detection, inspect backlog when the target fails, set sensible retry/flow-control/security options, and state the limits of broker-level "once-and-only-once."

## 2. Distinguishing Core Bridge from Similar Mechanisms

| Solution | Source/Target | Characteristics | When to Choose |
|---|---|---|---|
| **Artemis Core bridge** | **One source queue** on A → **target address** on B via Core protocol | Configured on source broker, reconnect and duplicate detection | Reliable forwarding between two Artemis brokers, including independent clusters/WAN |
| **Artemis cluster connection** | Multiple nodes in one Artemis cluster | Topology, load balancing/redistribution, uses internal bridges | Brokers in the same cluster architecture, cluster-level balancing/HA |
| **Artemis JMS bridge** | Two JMS providers (potentially different vendors) | JMS API, QoS modes, may need XA for once-and-only-once | Source/target are heterogeneous or only JMS API is available |
| **Artemis federation** | Upstream/downstream policies between brokers | Demand- and policy-driven forwarding | Want demand-based linking or federated architecture |
| **Artemis divert** | One source address → another address **in the same broker** | Copy/move by filter | Internal routing within a single broker |
| **Classic network of brokers** | ActiveMQ **Classic** brokers | OpenWire/`networkConnector`, different semantics | Classic systems; do not substitute for Artemis Core bridge XML |

**Do not mix XML:** `<bridge>` here resides in **Artemis `broker.xml`**; never put it in ActiveMQ Classic's `activemq.xml`. JMS producers/consumers are used **only to send and verify messages at both ends**, whereas the bridge itself runs over the Artemis Core protocol, **not a custom Java JMS process**.

## 3. Message Path and Confirmation Boundaries

Suppose a producer sends message `eventId=E100`:

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant A as Broker A: source queue
    participant BR as Core bridge
    participant B as Broker B: target address/queue
    participant C as Target consumer
    P->>A: send persistent E100
    P->>A: JMS transaction commit
    A-->>P: commit succeeded
    A->>BR: Message E100 from source queue
    BR->>B: Forward E100 + duplicate ID
    B->>B: Check duplicate-ID cache; route to target queue
    B-->>BR: Acknowledge/confirmation
    BR->>A: Source delivery confirmed
    B->>C: Deliver E100
    C->>C: Business processing
    C-->>B: JMS commit/ACK
~~~

**Do not read the diagram as an XA transaction spanning all three components.** The bridge forwards and receives confirmations asynchronously; there is a **window where the same message is still considered in transit/retained on A while a copy already exists on B**. If the connection drops in that window, A may resend. Duplicate detection on B handles that scenario.

### 3.1. Three Layers of "Success" to Measure Separately

| Success Signal | Proves | Does **Not** Prove |
|---|---|---|
| Producer receives successful JMS `commit()` on **A** | Broker A confirmed the send transaction to the source queue per durability policy | B received it or consumer B processed it |
| Bridge forwards and receives remote confirmation | The broker A→B forwarding stage was confirmed per bridge protocol | Consumer B's HTTP/DB business work committed |
| Consumer on **B** commits JMS after side effect | B confirmed the consumer's delivery | No duplicate side effects occurred in prior attempts |

If consumer B writes to the DB and dies before ACK, B can still redeliver even while the Core bridge is completely healthy. Hence "exactly once" in Core bridge docs means **once-and-only-once forwarding to the target broker within duplicate-detection conditions**, **not** exactly-once business processing.

### 3.2. Why Must the Source Queue Be Durable?

A **non-persistent** source message can vanish when A restarts. To guarantee survival across broker restarts in practice:

- The source queue exists durably on A.
- The producer sends with `DeliveryMode.PERSISTENT`.
- A has broker persistence enabled and healthy storage.
- The producer waits for `commit()` to succeed before treating the command as accepted.
- B has a durable target queue and matching broker persistence.
- Do not delete/purge the source queue or disable the bridge in ways that discard forwarding responsibility while backlog exists.

**A Core bridge does not "resurrect" messages already lost on A prior to forwarding.** It provides reliable **inter-broker** transit, not a replacement for source/target persistence.

## 4. Designing Address/Queue Names and Two Artemis Instances

To avoid confusing *address* with *queue*, the lab uses explicit names:

| Location | Type | Name | Purpose |
|---|---|---|---|
| Broker A | Source anycast **address** | `lab.bridge.source` | Producer sends commands to A |
| Broker A | Durable source **queue** | `lab.bridge.source` | Specific queue name for the bridge to consume |
| Broker A | Connector | `to-b-core` | Core endpoint on B |
| Broker A | Core bridge | `bridge-a-to-b` | Consumes from source queue and forwards |
| Broker B | Target anycast **address** | `lab.bridge.target` | Receives bridge-forwarded messages |
| Broker B | Durable target **queue** | `lab.bridge.target` | Consumer B receives commands |

Use one machine to illustrate the configuration, with:

~~~text
Broker A: tcp://127.0.0.1:61616
Broker B: tcp://127.0.0.1:61617
~~~

**Two ports on one host only test connectivity between two broker processes**, without proving host or WAN fault tolerance. Each instance must have **separate data/journal/bindings/paging/large-messages directories**; **never** point A/B to the same data folder when running two independent brokers. On two hosts, swap hostnames/ports and enable TLS/mTLS appropriately.

### 4.1. Preparing Two Separate Brokers

Use two independent Artemis instances created via standard setup. On B, ensure an **existing acceptor** listens on `127.0.0.1:61617` and **allows CORE**. When running two Artemis instances on one host, offset acceptor/management ports to avoid conflicts.

Do not add a new `<acceptor>` colliding on a port with another acceptor. If you need a fragment to understand B's acceptor URL:

~~~xml
<!-- Illustrative; edit/use existing acceptor, do not declare duplicates. -->
<acceptor name="artemis-core-b">
    tcp://0.0.0.0:61617?protocols=CORE
</acceptor>
~~~

**A bridge does not use a JMS Topic or OpenWire failover URI.** It connects over Core transport to the connector declared on A.

## 5. Configuring Broker B: Target Must Have an Actual Queue

On **B**, open `ARTEMIS_B/etc/broker.xml`. Inside the existing `<addresses>` section, create an anycast destination:

~~~xml
<address name="lab.bridge.target">
    <anycast>
        <queue name="lab.bridge.target">
            <durable>true</durable>
        </queue>
    </anycast>
</address>
~~~

Conditions to verify:

- Target **address** is named `lab.bridge.target` and target **queue** is named `lab.bridge.target`; if either mismatches, messages may fail to route to the intended queue.
- Broker B has `persistence-enabled=true` and reliable storage.
- If B enables security, the account used by the bridge has **send** permission on the target address.
- If consumer B uses a different user, that user has **consume** permission on the target queue.

**No-route warning:** A remote broker can **accept messages at an address that has no matching queue**, resulting in zero backlog for consumers. "Bridge connected" **does not mean** the business destination is provisioned. Always verify B has an **actual queue receiving messages**, especially with flow-control, filters, or differing routing types.

### 5.1. Duplicate Detection on the Target Broker

Artemis uses a **per-address duplicate-ID cache**. Inside B's `<address-settings>`, you can set a dedicated cache for the lab:

~~~xml
<address-setting match="lab.bridge.target">
    <id-cache-size>50000</id-cache-size>
    <address-full-policy>PAGE</address-full-policy>
</address-setting>
~~~

Inside B's `<core>`, verify the setting:

~~~xml
<persist-id-cache>true</persist-id-cache>
~~~

This is a supplemental fragment—**do not add a second `<core>` section**; if `persist-id-cache` is omitted, current Artemis defaults to **true**. When the cache is persisted, B can still detect duplicates across restarts. The cache is **bounded**: older IDs are evicted once capacity is exceeded; it does not guarantee infinite deduplication.

**Never set `id-cache-size=0`** on the target if bridge duplicate detection is required; `0` disables the cache and removes protection when the bridge resends.

## 6. Configuring Broker A: Source Queue and Core Bridge

### 6.1. Source Queue Consumed by the Bridge

On **A**, inside `<addresses>` of `ARTEMIS_A/etc/broker.xml`, declare:

~~~xml
<address name="lab.bridge.source">
    <anycast>
        <queue name="lab.bridge.source">
            <durable>true</durable>
        </queue>
    </anycast>
</address>
~~~

**`queue-name` in the bridge must match this exact queue name**, not an arbitrary address or guessed FQQN. The queue must **already exist when the bridge initializes**; if broker A auto-creates queues only after the bridge starts, the bridge may lack a valid source queue. Provision it explicitly before startup or reload the bridge via supported procedures.

**Do not attach another business consumer to the same source queue** expecting both that consumer and the bridge to receive copies: they compete on the same queue. To keep one local copy and forward one remote copy, use a multicast address with **two queues**, with the bridge consuming its own dedicated queue, or an explicit divert/fan-out design.

### 6.2. Connector to Broker B

Inside A's **existing** `<connectors>` section:

~~~xml
<connector name="to-b-core">tcp://127.0.0.1:61617</connector>
~~~

Connector `to-b-core` supplies host/port and transport protocol for the bridge. **This is not the source queue** or a cluster name; B must expose a reachable Core acceptor at that endpoint. For TLS, the connector needs SSL/truststore parameters or certificate settings supported by your version.

### 6.3. Complete Bridge on the Source Broker

Inside A's `<bridges>` section (**direct child of `<core>`**), place:

~~~xml
<bridge name="bridge-a-to-b">
    <queue-name>lab.bridge.source</queue-name>
    <forwarding-address>lab.bridge.target</forwarding-address>
    <routing-type>ANYCAST</routing-type>

    <ha>false</ha>
    <retry-interval>1000</retry-interval>
    <retry-interval-multiplier>2.0</retry-interval-multiplier>
    <max-retry-interval>10000</max-retry-interval>
    <initial-connect-attempts>-1</initial-connect-attempts>
    <reconnect-attempts>-1</reconnect-attempts>

    <use-duplicate-detection>true</use-duplicate-detection>
    <confirmation-window-size>262144</confirmation-window-size>
    <producer-window-size>1048576</producer-window-size>
    <concurrency>1</concurrency>

    <!-- Lab-ONLY credentials: provision this user on B. -->
    <user>bridge_lab</user>
    <password>lab-only-change-me</password>

    <static-connectors>
        <connector-ref>to-b-core</connector-ref>
    </static-connectors>
</bridge>
~~~

**These fragments belong in three separate sections on A**: `<addresses>`, `<connectors>`, and `<bridges>`. Do not copy into duplicate sections or create new roots. On instances with security/credentials enabled, account `bridge_lab` must be provisioned on **B** with matching password; sample secrets **must never** be used in production.

**Why set `routing-type=ANYCAST`?** The source receives JMS Queue traffic → anycast. B also provisioned an **anycast queue**. Leaving `routing-type` as `PASS` when origin messages carry a routing type mismatching B lets the bridge connect yet fail to route into the queue. Explicit `ANYCAST` makes the example straightforward to verify. When a multicast target needs fan-out, redesign the routing type accordingly.

### 6.4. Where Each Parameter Takes Effect

| Parameter | Meaning | Risk When Misunderstood |
|---|---|---|
| `name` | Bridge identifier, unique within broker A | Duplicate names cause config/management errors |
| `queue-name` | **Local queue on A** consumed by the bridge | Missing queue → bridge has no valid source |
| `forwarding-address` | **Target address on B** | Wrong address → no-route or wrong flow |
| `routing-type=ANYCAST` | Overrides routing type upon forwarding | If `PASS` preserves MULTICAST while B only has anycast, fails to route |
| `ha=false` | Does not discover/follow target HA topology | Does not make B HA; standalone labs use `false` |
| `initial-connect-attempts=-1` | Retries initial connection indefinitely | Finite count can give up if B boots slowly |
| `reconnect-attempts=-1` | Retries indefinitely after disconnect | Does not guarantee throughput; backlog still needs monitoring |
| `retry-interval` | Initial backoff 1,000 ms | Not end-to-end message transfer time |
| `retry-interval-multiplier=2.0` | Increases delay between retries | Forgetting a cap can cause overly long waits |
| `max-retry-interval=10000` | Caps backoff at 10 seconds | Not maximum outage duration |
| `use-duplicate-detection=true` | Sets duplicate ID if absent, supporting target dedup | Does not block business duplicates from new producer publishes |
| `confirmation-window-size=262144` | Core connection confirmation window | Poor flow-control sizing can stall traffic |
| `producer-window-size=1048576` | Bridge producer credit/flow control | Does not mean the source queue holds 1 MiB |
| `concurrency=1` | Single bridge worker for easy verification | Raising concurrency affects parallelism/order |
| `static-connectors` | Points to connector `to-b-core` | Not Classic's `failover:(...)` syntax |
| `user/password` | Identity for bridge to connect/write on B | Permission failure is a remote error, not a source sender error |

**Do not set `reconnect-attempts=-1` and abandon monitoring.** It keeps the bridge retrying after outages, which also means backlog can grow indefinitely if B dies. Enforce storage limits, queue age alerts, and operational runbooks.

## 7. Why Duplicate Detection Enables Once-and-Only-Once Forwarding

### 7.1. "Accepted but Unconfirmed" Is the Critical Failure Window

Consider the sequence:

~~~text
t0  A holds source message E100 unconfirmed by the bridge.
t1  Bridge forwards E100 with duplicate ID D100 to B.
t2  B records D100 in duplicate-ID cache and routes E100 to target queue.
t3  Network A↔B drops BEFORE confirmation reaches the bridge.
t4  A still treats E100 as unconfirmed and resends upon reconnect.
t5  B sees D100 already exists => drops duplicate forward, does not re-route.
t6  Bridge receives valid confirmation; source queue message is freed.
~~~

Without duplicate detection, a message can appear **twice on the target** if the bridge resends after confirmation loss. With duplicate detection, broker B checks the special Core property `_AMQ_DUPL_ID` and caches seen IDs per **target address**. On a cache hit, the retried message **is not routed as a new copy**.

### 7.2. Three Types of IDs to Distinguish

| Field | Who Creates / Owns It? | What It Is Used For |
|---|---|---|
| `eventId` | Application/domain | Business idempotency across producer retries, bridges, consumer replays |
| `JMSMessageID` | JMS provider/broker | Identifies one JMS message; can change after republish/replay |
| `_AMQ_DUPL_ID` | Artemis duplicate detection; bridge can auto-add | Broker B drops duplicate forwards within per-address cache |

**If the original message already carries a duplicate ID**, per docs the bridge will not generate another. Thus producers should only set `_AMQ_DUPL_ID` manually if they understand exact semantics and uniqueness; reusing an ID improperly can cause B to **drop valid messages**.

### 7.3. Cache Limits and Persistence

Artemis uses a **bounded circular cache per address**. Once new IDs exceed capacity, old IDs are evicted. If an outage lasts long enough or target traffic is heavy, old IDs get evicted and very late resends may no longer be caught as duplicates.

With `persist-id-cache=true` (current default), the cache is persisted, allowing B to recognize cached IDs across restarts. Still:

- Persisting the cache **does not make it infinite**.
- Administrative cache clearing, `id-cache-size=0`, or restoring old snapshots can break assumptions.
- If B delivers a message to a consumer that fails to ACK, B can **redeliver**; bridge duplicate detection does not block consumer redeliveries.
- If a producer sends a **new message** with the same `eventId` and a different duplicate ID, B can accept **both**.

Thus once-and-only-once forwarding is a **broker-tier guarantee** conditioned on durable storage and the duplicate-ID cache. **Business consumers still need an idempotency key** such as unique `(consumerGroup, eventId)` in the DB.

### 7.4. Observing Duplicate Detection

When broker B detects a duplicate, Artemis can log warning `AMQ222059`: duplicate message detected; message will not be routed. Do not treat every such warning as "message lost": during bridge resends, this is **intended duplicate suppression**. However, if warnings appear continuously for new valid `eventId`s, check for producers reusing duplicate IDs or misconfigured caches.

## 8. Throughput, Confirmation Window, and Backlog on Slow Networks

### 8.1. Confirmation Window vs. Producer Credit

- `confirmation-window-size`: byte window controlling confirmations from remote; governs recovery and confirmation cadence.
- `producer-window-size`: flow control between the bridge producer and broker B.
- `min-large-message-size`: threshold for large-message streaming across the bridge, not a memory quota.
- `retry-interval` / `connection-ttl`: governs retries and dead-connection detection, not queue limits.

**Note from Artemis documentation:** When a bridge sends to an address with `address-full-policy=BLOCK` and a configured `max-size-bytes`, ensure `confirmation-window-size <= max-size-bytes` to avoid **stalling** message flow due to confirmation/flow-control interaction. For example, a 256 KiB confirmation window should be verified if the destination uses `BLOCK` with `max-size-bytes=1 MiB`.

### 8.2. Backpressure Is Not Message Loss

If B stops or grants zero credit, bridge forwarding drops to 0 and backlog on A grows:

~~~text
Producer A:        400 msg/s
Bridge forwarding: 0 msg/s while B down
Backlog growth:    +400 msg/s
After 10 minutes:  ~240,000 messages (excluding TTL/expiry)
~~~

When B recovers, the bridge starts draining backlog, though it may need extra capacity to catch up with ingress; e.g., if the bridge moves 600 msg/s while producers keep sending 400 msg/s, net backlog drains at ~200 msg/s. Draining 240,000 messages takes roughly 1,200 seconds assuming constant rates and ignoring paging/large-message overhead.

**Measure A's disk and queue age**, because "broker A has not run out of heap" does not prevent paging/journal backlog from filling storage. `PAGE/BLOCK/FAIL` policies on source addresses, target addresses, and disk thresholds must be designed cohesively. Never enable `DROP` for mandatory commands just to keep the bridge "green."

### 8.3. Concurrency Is Not an Order-Preserving Switch

`concurrency=1` is the default and suits labs verifying sequence. Raising `concurrency>1` to utilize high-latency WAN links creates multiple bridge workers and parallel streams; throughput may increase, **but single-stream dispatch assumptions no longer hold**. Even with `concurrency=1`, multiple producers, priorities, scheduled messages, redeliveries, or parallel consumer processing on B can make **business commit order** differ from send order.

If per-order sequencing is needed, carry `aggregateId` and `sequence` in the message and enforce version checks/idempotency at the target system; do not infer "reliable bridge forwarding" guarantees global FIFO.

## 9. Java 17 / Jakarta JMS Lab: Publish on A and Consume on B

### 9.1. Prerequisites

- Artemis A running at `tcp://127.0.0.1:61616`, with A/B using **separate data directories**.
- Artemis B running at `tcp://127.0.0.1:61617` (or intentionally stopped for outage tests).
- A configured with `lab.bridge.source`, connector `to-b-core`, and bridge `bridge-a-to-b`.
- B configured with `lab.bridge.target` (anycast queue), duplicate cache, and appropriate `bridge_lab` permissions.
- Both instances run compatible Artemis versions, B's Core acceptor is exposed, and JMS clients can reach both A and B.
- Set environment variables `ARTEMIS_USER` and `ARTEMIS_PASSWORD` for the JMS test account on both brokers. The separate bridge account in XML is for the **broker-to-broker** link, not client credentials.

Illustrative Maven POM for the **lab app**, using Java 17/Jakarta Messaging:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <artemis.version>2.57.0</artemis.version>
</properties>
<dependencies>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>${artemis.version}</version>
    </dependency>
</dependencies>
~~~

In real environments, pin client/broker/JDK versions per your release compatibility matrix. The lab requires zero producer code changes when A forwards to B: **the bridge is configured on broker A**.

### 9.2. One Java Class Sufficient to Measure `eventId`, Source/Target, and Commits

File `ArtemisCoreBridgeLab.java`:

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.HashSet;
import java.util.Set;

public final class ArtemisCoreBridgeLab {
    private static final String A_URL = "tcp://127.0.0.1:61616";
    private static final String B_URL = "tcp://127.0.0.1:61617";

    private static final String SOURCE_QUEUE = "lab.bridge.source";
    private static final String TARGET_QUEUE = "lab.bridge.target";

    public static void main(String[] args) throws Exception {
        if (args.length != 3 ||
                !("send".equals(args[0]) || "receive".equals(args[0])) ||
                !args[1].matches("[A-Za-z0-9_-]{1,40}")) {
            usage();
            return;
        }

        int count;
        try {
            count = Integer.parseInt(args[2]);
        } catch (NumberFormatException failure) {
            usage();
            return;
        }

        if (count < 1 || count > 50) {
            throw new IllegalArgumentException("count must be 1..50");
        }

        String username = requiredEnv("ARTEMIS_USER");
        String password = requiredEnv("ARTEMIS_PASSWORD");

        boolean sending = "send".equals(args[0]);
        String url = sending ? A_URL : B_URL;

        ActiveMQConnectionFactory cf =
            new ActiveMQConnectionFactory(url);

        // Each process uses its own transacted JMSContext / session.
        try (JMSContext ctx = cf.createContext(
                username, password, JMSContext.SESSION_TRANSACTED)) {

            if (sending) {
                send(ctx, args[1], count);
            } else {
                receive(ctx, args[1], count);
            }
        }
    }

    private static void send(
            JMSContext ctx, String runId, int count) throws Exception {

        Queue queue = ctx.createQueue(SOURCE_QUEUE);
        var producer = ctx.createProducer()
            .setDeliveryMode(DeliveryMode.PERSISTENT);

        for (int seq = 1; seq <= count; seq++) {
            String eventId = runId + ":" + seq;
            String json = "{\"eventId\":\"" + eventId
                + "\",\"operation\":\"ShipOrder\",\"seq\":" + seq + "}";

            TextMessage message = ctx.createTextMessage(json);
            message.setStringProperty("eventId", eventId);
            message.setStringProperty("runId", runId);
            message.setIntProperty("seq", seq);

            try {
                producer.send(queue, message);
                ctx.commit();

                System.out.printf(
                    "A_SEND_COMMITTED eventId=%s JMSMessageID=%s%n",
                    eventId, message.getJMSMessageID());
            } catch (Exception failure) {
                try {
                    ctx.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static void receive(
            JMSContext ctx, String runId, int expected)
            throws Exception {

        Queue queue = ctx.createQueue(TARGET_QUEUE);
        // runId is validated so it is safe in the lab selector.
        String selector = "runId = '" + runId + "'";
        JMSConsumer consumer = ctx.createConsumer(queue, selector);

        Set<String> seen = new HashSet<>();
        int committed = 0;
        int duplicates = 0;

        try {
            while (committed < expected) {
                Message message = consumer.receive(3000);
                if (message == null) {
                    break; // Bridge still retrying or queue temporarily empty.
                }

                try {
                    if (!(message instanceof TextMessage text)) {
                        throw new IllegalArgumentException(
                            "Demo supports TextMessage only");
                    }

                    String eventId =
                        text.getStringProperty("eventId");
                    int seq = text.getIntProperty("seq");

                    if (!seen.add(eventId)) {
                        duplicates++;
                        System.out.println(
                            "DUPLICATE_OBSERVED " + eventId);
                    }

                    // Demo: log only; production needs an idempotent DB
                    // transaction keyed by (consumerGroup, eventId).
                    System.out.printf(
                        "B_RECEIVED id=%s seq=%d jmsId=%s "
                        + "redelivered=%s%n",
                        eventId, seq,
                        text.getJMSMessageID(),
                        text.getJMSRedelivered()
                    );

                    ctx.commit();
                    committed++;
                } catch (Exception failure) {
                    ctx.rollback();
                    throw failure;
                }
            }
        } finally {
            consumer.close();
        }

        System.out.printf(
            "B_COMMITTED=%d UNIQUE=%d DUPLICATES=%d EXPECTED=%d%n",
            committed, seen.size(), duplicates, expected);
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing environment variable " + key);
        }
        return value;
    }

    private static void usage() {
        System.out.println(
            "ArtemisCoreBridgeLab send|receive <runId> <1..50>");
    }
}
~~~

**Why not write a Java JMS "bridge service" in the app?** The Java lab above only sends to A and receives from B; there is zero application code reading A and writing B. When B still receives all `E100`s after bridge reconnect, that proves the configured broker bridge performed the forwarding.

**Test limitations:** `HashSet` only catches duplicates **within one receiver run**, not replacing a DB unique constraint across restarts. `receive(3000) == null` means no matching message arrived within 3 seconds, **not** that the target queue is permanently empty. `A_SEND_COMMITTED` confirms A, not that B has ACKed.

### 9.3. Why Does the Producer Not Set Duplicate IDs Manually?

Because the Core bridge configures:

~~~xml
<use-duplicate-detection>true</use-duplicate-detection>
~~~

it can automatically attach a duplicate ID before forwarding when none is present. Setting `_AMQ_DUPL_ID` arbitrarily in the lab client risks ID collisions causing B to drop valid messages. **Business `eventId`** is still set explicitly for end-to-end verification.

## 10. Three Reliability Verification Scenarios

### Scenario A — Happy Path

1. Start **B**, verify `lab.bridge.target` has a durable queue and Core acceptor listens on port 61617.
2. Start **A**, check logs showing the bridge connected to target; verify bridge name/source queue.
3. Confirm source/target queues have no leftover lab messages and no outside consumers.
4. Run `ArtemisCoreBridgeLab send HAPPY01 5`.
5. Observe after bridge processing: A's source queue drops to 0, B's target queue holds **5** messages (while consumer B has not run).
6. Run `ArtemisCoreBridgeLab receive HAPPY01 5`; expect `B_COMMITTED=5 UNIQUE=5 DUPLICATES=0`.
7. Verify B's target queue returns to 0 after JMS commit. If sender committed on A yet B has no messages, check bridge status, target address/routing, permissions, and no-route.

### Scenario B — Target B Stops Before Producer Sends

1. Use a new `runId`, e.g., `DOWN01`. **Cleanly stop broker B in the lab**, keeping B's store intact.
2. Broker A keeps running; the Core bridge enters retry/reconnect.
3. Run `ArtemisCoreBridgeLab send DOWN01 5`. Producer can still **commit to A** while A has capacity; it does not require B to be online immediately.
4. In A's console, confirm **5 unconfirmed messages** sit in the source queue (ready vs. delivering counts vary by in-flight state).
5. Start B. Wait for the bridge to reconnect and forward.
6. Before running receiver B, confirm target queue holds 5 messages and source queue cleared after confirmations; measure recovery latency.
7. Run `ArtemisCoreBridgeLab receive DOWN01 5`: expect five distinct `eventId`s, each ACKed once.

**What this proves:** Broker A safely retains messages while the target is offline; the bridge auto-reconnects when B returns. If the source queue hits TTL/expiry, paging/quota, producer FAIL/BLOCK, or gets purged during the outage, outcomes differ. **Retries do not override source data policies.**

### Scenario C — Failure Right After Target Accepts, Before Source Confirmation

This is the **window capable of producing duplicates without duplicate detection**, though difficult to trigger deterministically via ordinary stop commands.

Suitable procedure:

1. In a **disposable** environment, prepare durable A/B with persistent duplicate cache on B.
2. Use a dedicated batch of `eventId`s; keep consumer B off so target queue retains backlog.
3. Watch bridge confirmations and target queue; apply controlled fault injection on the A→B bridge link without corrupting journal or cache files.
4. After reconnect, reconcile `eventId`s on B, remaining source backlog, and duplicate-detection warnings on B (e.g., `AMQ222059`).
5. If a duplicate JMS message was routed on B, inspect cache size/persistence, bridge duplicate-detection flag, and whether it was a resend of the **same** message or a new business publish by the producer.

**Never promise every network cut produces `AMQ222059`.** Only when a fault lands strictly between target accept and source confirmation will the bridge resend a message B already saw. A run without the warning can still reflect a properly working bridge.

### Acceptance Table

| Metric | Happy Path | B Down Then Recovers | Lost Confirmation Window |
|---|---|---|---|
| Producer commit on A | Succeeds | Succeeds while A has capacity | Succeeds before fault test |
| Source queue retains unforwarded messages | Briefly | Yes, until B receives/confirms | Possible while B already accepted |
| Bridge reconnect | Not needed | **Yes** | **Yes** |
| Target queue before consumer runs | 5 | 5 after recovery | Should not hold 2 copies per `eventId` if ID remains cached |
| Unique business `eventId`s | 5 | 5 | 5 per batch |
| Consumer JMS commit on B | After receive | After reconnect | After recovery |
| Business idempotency needed | **Yes** | **Yes** | **Yes** |

## 11. Failure Matrix: Where Did It Break, Which Queue Must Be Inspected?

| Fault | Where to Start Investigating | Expectation / Action |
|---|---|---|
| Producer fails to connect to A | Acceptors/security on A, client JMS URL | No message committed by A; use controlled retry/outbox |
| A restarts after producer commit while B is down | A persistence/source queue | Unconfirmed persistent messages survive if storage is durable |
| B offline | Bridge retry status/logs on A, source queue age | A backlog grows; messages are not silently dropped |
| B online, yet bridge does not connect | Connector port/TLS/Auth on B | Check `to-b-core`, endpoint, bridge user/role |
| Bridge connected, yet B target queue empty | `forwarding-address`, `routing-type`, B address/queue binding | Fix no-route; do not infer business delivery from connected bridge |
| B accepted, yet A missed ACK | Bridge confirmation/reconnect, target duplicate cache | Duplicate detection blocks resend if ID remains in cache |
| B restarts and duplicate is routed | `persist-id-cache`, `id-cache-size`, snapshot/cache eviction | Size/persist cache properly; app idempotency required |
| Receiver B crashes before ACK | Target queue redelivery/DLQ | Message can redeliver; enforce business idempotency |
| Source queue has another app consumer | Source queue consumer count | Consumer and bridge compete, "stealing" remote copies |
| Not forwarding due to bridge filter | Filter expression and message properties | Non-matching messages can sit indefinitely on source queue |
| B enforces `BLOCK`, flow control stalls | Confirmation window, producer credit, address size | Verify `confirmation-window-size <= max-size-bytes` |
| A runs out of disk during outage | Disk/page/journal, source address policy | Throttle producers, add capacity; never delete journal/page files |
| Both brokers see same data via shared data dir | Instance persistence config | **Broken architecture**: Core bridge needs no shared store; separate immediately in lab |

### 11.1. Bridge Filters Can Silently Stall the Source Queue

An Artemis Core bridge can specify a filter:

~~~xml
<!-- Illustrative only; do not add to main lab: -->
<filter string="region = 'VN'"/>
~~~

The bridge then **consumes only messages matching the filter** from the source queue. Non-matching messages **remain in the queue**, never automatically routed elsewhere. Without another consumer, backlog builds up. To keep all messages locally while forwarding only a subset remotely, design a **dedicated bridge queue** with a queue filter at routing time, or an explicit fan-out model.

### 11.2. Source-to-Target Is One Hop, Not Bidirectional

Bridge A→B **does not** implicitly create path B→A. Configuring both directions on the same addresses without loop-prevention rules can bounce messages back and forth unexpectedly. Use explicit directional topologies, hop-count filters/properties, route ownership, and proper duplicate-detection/loop-prevention controls. A bounded duplicate cache **is not** a substitute for directional message lifecycles.

### 11.3. Downstream Failures Differ from Bridge Failures

If receiver B fails processing:

- The message is already on B and may redeliver/DLQ **on B**.
- The bridge does not "pull it back from B to A."
- A may have already ACKed the source once B accepted and confirmed.
- Investigate business errors via receiver logs/target queue/DLQ, **not** by resetting the bridge's `reconnect-attempts`.

## 12. Security, HA, and Production Parameter Choices

### 12.1. Bridge Remote Credentials

The demo config uses `bridge_lab` and a **lab-only** password. In production:

1. Provision a dedicated service identity granted only `send` permission on `lab.bridge.target` (or allowed addresses), never admin.
2. Enable TLS/mTLS for connector A→B, validating hostname/CA and least privilege.
3. Externalize secrets using Artemis/deployment-supported tooling; never commit plaintext passwords to repositories or log them.
4. If the brokers sit in different network zones, restrict Core endpoints with firewalls/ACLs and avoid exposing admin surfaces.
5. Verify that the identity used by JMS producer A differs from the remote bridge identity on B; never swap send/consume permissions without reviewing security semantics.

### 12.2. Bridge `ha=true` Does Not Turn Two Standalone Brokers into an HA Cluster

In the lab **B is a standalone broker**, so `ha=false` is set. When B genuinely participates in an Artemis HA/cluster topology and the bridge must follow target failover, `ha=true` can be paired with appropriate connectors/discovery. Simply setting `ha=true`, however, does not give B replicas, failover, shared-store, or quorum.

**If source A uses HA**, ensure bridge configuration and the source queue exist properly on the active node after failover. A Core bridge does not replace replication/shared-store policies for broker A.

### 12.3. Choosing Retry and Flow-Control Settings by SLA

| Decision | Guidance |
|---|---|
| `initial-connect-attempts=-1` | Keeps the bridge waiting for B at startup if SLA permits backlog |
| `reconnect-attempts=-1` | Auto-recovers after long outages; still requires alerts |
| Backoff from 1s to 10s | Prevents reconnect storms while balancing RTO |
| `concurrency=1` | Easy to reconcile sequentially; benchmark before increasing |
| `confirmation-window-size` | Align with target `BLOCK/max-size-bytes`; avoid arbitrarily huge values |
| `producer-window-size` | Reduces risk of bridge over-sending credits and causing memory pressure |
| Target `id-cache-size` | Large enough to retain IDs of retryable messages over the relevant window |
| `persist-id-cache=true` | Useful when B restarts while deduplication is still needed |
| Source A address-full/disk policy | Must hold backlog or fail producers per contract; never silently drop |

**Never treat numbers in this table as "universal optimal settings."** Measure real load: message sizes, outage backlog, p95/p99 latency, queue age, duplicate-cache churn, CPU/GC, and disk I/O.

## 13. Monitoring and Incident Runbooks

### 13.1. Required Metrics on A and B

**Broker A (source):**

- Queue count/delivering/ready for `lab.bridge.source`.
- Oldest message age and backlog growth rate while B is down.
- Bridge state: connected/disconnected, failures/reconnects, last successful confirmation, messages acknowledged/forwarded if exposed by management.
- Source journal/paging/free disk and producer send/commit latency.
- Alert if bridge down exceeds SLA or source queue message age crosses threshold.

**Broker B (target):**

- Target queue `lab.bridge.target` count/ready/delivering, enqueue/dequeue.
- Dup-ID cache size, `AMQ222059` duplicate warnings, persistence/restore status.
- Redelivery/DLQ, consumer failures, and business commit latency.
- Target address full/paging, disk utilization, Core acceptor/TLS/auth failures.

**Application:**

- `eventId`, `runId`, `JMSMessageID`, delivery count, business outcome, idempotency duplicate count.
- Do not put `eventId` in high-cardinality metric labels; use structured logs/tracing for investigation.
- If producer times out during commit on A, commit outcome is unknown: use a transactional outbox and keep `eventId` stable.

### 13.2. Procedure When B Is Offline for Several Minutes

1. Verify B truly cannot accept Core connections rather than the bridge failing auth/TLS; do not jump to conclusions from one socket timeout.
2. Observe whether **source queue on A retains backlog**; check message count and oldest age.
3. Estimate time to disk exhaustion from backlog/paging growth rate; throttle producers or expand storage if needed.
4. Restore B/network without purging the source queue or repeatedly restarting A to "force the bridge."
5. Watch the bridge reconnect; A's backlog drops while B's target queue rises before consumer ACK.
6. Reconcile business `eventId`s, duplicate-detection warnings, and target redelivery/DLQ.
7. If DLQ replay is needed on B, run the replay runbook **on B**; do not re-send the whole backlog from A once the bridge completed forwarding.

### 13.3. Pre-Production Acceptance Checklist

- [ ] Both A/B use independent storage, persistence enabled, durable source/target queues.
- [ ] Source queue exists **before bridge startup**; target address + queue use matching routing.
- [ ] Core connector and remote user/role work, TLS verified.
- [ ] Producer sends persistent messages and waits for commit; `messageId`/`eventId` tested.
- [ ] `use-duplicate-detection=true`; B has sufficient cache size/persistence.
- [ ] Finite vs. infinite retry/backoff chosen per SLA, with alerts.
- [ ] Target `BLOCK` cannot stall due to oversized confirmation window.
- [ ] Tested B down/restart, A restart, network interruptions, and duplicate windows on a disposable environment.
- [ ] Consumer B is idempotent, with redelivery/DLQ and version/schema contracts.
- [ ] Metrics exist for bridge state, source queue age, disk headroom, and operational runbooks.

## 14. Self-Check Exercises

1. Does `queue-name` in a Core bridge point to **queue A** or **queue B**? **Queue A**, which must exist when the bridge initializes.
2. Does `forwarding-address` name the target **queue** or **address**? **Address B**; B needs a queue with compatible routing.
3. Producer JMS commit succeeds on A while B is offline. Does that mean the producer must resend directly to B? **No**; source queue A and the bridge hold/forward while durability holds.
4. B accepted E100, yet confirmation was lost. How do you reduce the risk of B storing two copies of E100? **Duplicate detection** via `_AMQ_DUPL_ID` and target cache.
5. B crashes and recovers without a persisted cache. Is a resend guaranteed to be caught as a duplicate? **Not guaranteed**, depending on whether the cache survived or was lost.
6. If a producer explicitly sends E100 again as a **new message** without preserving duplicate ID, does bridge detection alone guarantee one business event? **No**, `eventId`/idempotency is required.
7. A's source queue has an additional business consumer. Does it receive an "independent copy" alongside the bridge? **No**, the consumer competes with the bridge for messages.
8. A bridge with `routing-type=PASS` carries an ANYCAST message to B which only has a multicast queue. Can it fail to route? **Yes**, align routing types.
9. The bridge forwarded successfully and A freed the message, yet consumer B rolls back repeatedly. Should you tune bridge retries or B's redelivery/DLQ? **B's redelivery/DLQ**.
10. Why is `concurrency=5` not automatically suitable when global ordering is needed? **Multiple parallel bridge workers** can alter receive/completion order.
11. Target address uses `BLOCK` with small max-size while bridge confirmation window is very large. What can happen? **Flow control stalls**; compare confirmation window against max-size.
12. Why does a Core bridge not replace a broker HA policy? Because it **moves messages between queues on different brokers**, without providing automatic shared-store/replication/quorum/fencing.

## 15. Official Documentation and Conclusion

- [Apache ActiveMQ Artemis — Core Bridges](https://artemis.apache.org/components/artemis/documentation/latest/core-bridges.html): `queue-name`, `forwarding-address`, retries, confirmation window, producer credits, duplicate detection, routing type, and connectors.
- [Apache ActiveMQ Artemis — Duplicate Message Detection](https://artemis.apache.org/components/artemis/documentation/latest/duplicate-detection.html): `_AMQ_DUPL_ID` property, per-address cache, eviction/persistence, and bridge resends.
- [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): queue vs. address, anycast/multicast, routing.
- [Apache ActiveMQ Artemis — Configuration Reference](https://artemis.apache.org/components/artemis/documentation/latest/configuration-index.html): bridge fields and version defaults.
- [Apache ActiveMQ Artemis — Configuration Reload](https://artemis.apache.org/components/artemis/documentation/latest/config-reload.html): which bridge configs reload dynamically and cases requiring verification.
- [Apache ActiveMQ Artemis — Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html): producer window/credits and backpressure interactions.
- [Apache ActiveMQ Artemis — JMS Bridge](https://artemis.apache.org/components/artemis/documentation/latest/jms-bridge.html): comparison when bridging non-Artemis JMS providers.

**Conclusion:** **An Artemis Core bridge consumes from a queue on broker A and forwards to an address on broker B over the Core protocol**. Reliable forwarding requires **source/target persistence**, **correct queue/address/routing**, **retry/reconnect**, **confirmation flow control**, and **preserved duplicate detection**. When B goes offline, backlog stays safely on A; when B returns, the bridge automatically forwards unconfirmed messages. Still, **bridge duplicate detection does not protect business side effects** once B delivers to a consumer: continue enforcing `eventId`, idempotency, clean JMS ACK boundaries, and clear DLQ/runbooks.
