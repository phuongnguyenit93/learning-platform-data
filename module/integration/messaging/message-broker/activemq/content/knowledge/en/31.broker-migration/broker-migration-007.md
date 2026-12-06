# Planning Migration of Backlogs, Durable Subscriptions, and In-Flight Messages

> **Chapter:** Broker Migration  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Exploring Apache ActiveMQ Classic and Artemis in asynchronous communication with queues, topics, routing, and JMS. Hands-on Java producers/consumers, acknowledgment, transactions, redelivery, DLQs, security, and reliable broker operations.  
> **Scope:** Planning and executing the migration of **pending messages**, **individual durable topic subscriptions**, and **unacknowledged deliveries** when replacing brokers, changing persistence stores, or migrating from ActiveMQ Classic to Artemis. The focus is data integrity and verifiable cutovers; never assume two message stores share a compatible format.

## 1. Why Backlogs and Delivery State Are the Hardest Part of Migration

A running broker holds messages in several distinct states:

- Messages accepted into a queue but not yet dispatched.
- Messages dispatched to a consumer, sitting in prefetch/client buffers or actively running in a callback.
- Messages processed by a consumer whose ACK/transaction commit has not yet completed.
- Scheduled messages awaiting delivery time, messages nearing expiration, paged messages, or large messages.
- Messages retained specifically for an offline durable topic subscription.
- Messages moved to a DLQ or expiry queue requiring retention/replay per policy.

Copying a data directory or checking queue depth once cannot prove all of these categories moved intact. Migration must answer three questions:

1. **Which side owns each message at cutover time?**
2. **Which messages are already ACKed/committed, and which can still redeliver?**
3. **Will each durable subscriber receive the exact backlog belonging to its own subscription?**

The goal is not merely getting the target broker to start. Post-cutover, applications must finish incomplete events accurately, drop zero messages, and detect/deduplicate any duplicates.

~~~mermaid
flowchart TD
    Q["Ready messages in queue"] --> X["Inventory + snapshot"]
    D["Delivering / prefetch / callback"] --> I["Quiesce and resolve in-flight"]
    T["Transacted / unacked"] --> I
    S["Durable subscription backlog"] --> M["Map per individual subscription"]
    I --> X
    M --> X
    X --> P["Export/import or wire transfer"]
    P --> V["Reconcile IDs, counts, order, TTL"]
    V --> C["Fence old broker and cutover"]
    C --> R["Monitor redelivery, duplicates, DLQ"]
~~~

## 2. Lock Down the Migration Type Before Picking Tools

The word "migration" can refer to very different tasks. Separate them before planning.

| Type | Example | Data Scope |
|---|---|---|
| **Broker upgrade** | Artemis 2.x to a newer Artemis release | Same broker family; follow upgrade guide and journal compatibility |
| **Store migration** | Classic KahaDB to Artemis journal | Must export/import or transfer messages over protocol |
| **Same-family broker replacement** | Classic node A to Classic node B | Can use compatible store migration or wire transfer |
| **Topology migration** | One broker split into multiple brokers/clusters | Must partition destinations, subscription ownership, and routing |
| **Client/protocol migration** | OpenWire client to Artemis Core/AMQP | Beyond backlog, APIs, headers, and semantics change |

**Do not copy a KahaDB journal into an Artemis journal directory.** The two brokers organize stores and paging differently; message stores are not drop-in interchangeable formats. KahaDB maintains its own journal and index, whereas Artemis uses an append-only journal and a different paging model. Moving store data requires a compatible export/import utility or reading messages from the source broker and sending them to the target broker.

Similarly, do not confuse `artemis upgrade` with Classic → Artemis migration. `artemis upgrade` refreshes configuration/scripts for **an existing Artemis instance** when moving between Artemis versions; it does not convert Classic KahaDB into an Artemis store.

### 2.1. Two Primary Data Transfer Methods

**Offline store export/import** fits when the source uses a tool-supported KahaDB/mKahaDB store and the broker can be stopped for a consistent store snapshot. Its strength is moving large backlogs without running a long consumer pump. Its limits are backend support, tool versions, destination mapping, and coverage of specialized subscriptions.

**Online wire transfer** fits when the source store has no direct export tool, destinations must be filtered selectively, or streams move gradually. A consumer reads the source and a producer writes the target; transactions, retries, idempotency, and checkpointing must be designed. This approach can migrate queue by queue or subscription by subscription, but requires handling duplicate windows and preserving order where required by business logic.

No single choice fits every system. Decide based on backend, message volume, allowed downtime, snapshot capability, and durable subscription semantics.

## 3. Build an Inventory Before Touching Data

### 3.1. Per-Destination Inventory

Build the full list from the source broker's management API/JMX/console rather than application configs alone:

| Attribute | What to Record | Why It Matters |
|---|---|---|
| Destination name and type | Queue, topic, virtual topic, composite | Determines routing and target mapping |
| Ready/message count | Waiting messages | Baseline backlog |
| Delivering/in-flight count | Dispatched, not yet ACKed | Must drain/rollback before export |
| Scheduled count | Awaiting delivery time | Delayed messages must not be missed |
| Expired/DLQ count | Retention and replay policy | Often needs separate mapping |
| Durable subscriptions | `clientID`, `subscriptionName`, selector | Each subscription owns a distinct backlog |
| Message size distribution | p50/p95/max, large messages | Plans transfer time and storage |
| Priority, expiry, group | Headers and policies | Can affect ordering/TTL |
| Producer/consumer counts | Client IDs, app versions, protocols | Plans quiesce/fencing |

In Artemis, you can inspect `MESSAGE_COUNT`, `DELIVERING_COUNT`, `SCHEDULED_COUNT`, and `MESSAGES_ACKED` via CLI/management. In Classic, use JMX/management console to capture queue size, dispatched, inflight, and durable subscriber details. Metric names vary across versions; save raw exports and capture timestamps.

### 3.2. Per-Message-Stream Inventory

If applications carry `eventId`, `aggregateId`, `sequence`, or `correlationId`, identify which field serves as the stable cross-migration identifier. `JMSMessageID` is typically generated by the broker/provider; when re-sent to the target broker, a new ID may be generated. Never use `JMSMessageID` as a cross-broker deduplication key unless your system explicitly defines and preserves it.

Use a stable business key such as:

~~~text
eventId = order-7842:shipment-created:v3
aggregateId = order-7842
sequence = 3
sourceDestination = shipment.events
~~~

Use `eventId` to reconcile source/target and deduplicate side effects. `JMSCorrelationID` correlates request/reply pairs and is not necessarily a unique event ID.

### 3.3. Snapshots with Clear Timestamps and Scope

Every inventory capture should record:

- Broker name, broker version, store backend, protocol, and timezone.
- UTC timestamp, producer/consumer status at capture time.
- Queue ready, delivering, scheduled counts; durable subscription backlogs per identity.
- DLQ/expiry queues and redelivery/expiration policies.
- Counts per destination and, if available, per `eventId`/partition.
- Snapshot/export file checksums and the approver responsible.

A snapshot taken while producers are active is merely an **observation at a point in time**, not a cutover boundary. Without freezing traffic, you need watermarks/checkpoints or incremental deltas to track messages produced after the snapshot.

## 4. Understanding Queue Backlogs, Durable Subscriptions, and In-Flight Deliveries

### 4.1. A Queue Backlog Is a Shared Stream

For a JMS queue, each message goes to one consumer in a competing group. Ready, undispatched messages can be browsed or exported using broker mechanisms. Once a consumer receives a message without yet ACKing it, the message is in delivering/in-flight state and may sit in client buffers.

Classic `prefetch` can pull many messages out of the ready state before the application finishes processing them. Thus a queue's `messageCount` can drop even though unfinished work has not decreased proportionally. Always inspect `dispatch/inflight/delivering` and ACK/transaction states too.

### 4.2. Durable Topic Subscriptions Have Independent Backlogs per Subscriber

This is the fundamental difference from queues. On a durable topic, every eligible durable subscriber receives **its own logical copy** of each message. Subscriptions are identified by the pair:

- `clientID`
- `subscriptionName` (durable subscriber name)

Classic retains persistent messages for durable subscribers while offline; when a subscriber reconnects, it resumes consuming accumulated messages. A topic with three durable subscriptions can hold three completely different backlogs depending on registration time, selectors, expiration, and individual ACKs.

Example:

| Subscription | `clientID` | `subscriptionName` | Selector | Backlog |
|---|---|---|---|---:|
| Billing | `billing-v1` | `billing-orders` | `eventType = 'OrderCreated'` | 120 |
| Search | `search-v2` | `search-orders` | No selector | 310 |
| Audit | `audit-v1` | `audit-all` | `priority >= 4` | 48 |

You cannot take Search's 310 messages and republish them once to the target topic hoping Billing and Audit will magically get the right backlogs. Republishing onto a multicast topic with all three target subscriptions active multiplies each message across every active target subscriber; migrating one backlog at a time by publishing to the topic can create duplicates or violate selectors. You must transfer **each individual subscription's backlog stream** into that specific subscription's target queue, or use a store exporter with verified mappings.

Classic does not support browsing a topic directly the way you browse a queue; use durable subscription/management views or access subscription-backed internal queues via broker-supported mechanisms. Do not assume a queue browser on a topic name lists durable copies.

### 4.3. In-Flight Deliveries Are Not Independent Streams You Can Copy

A dispatched, unacknowledged message remains the source broker's responsibility. It might be:

- Sitting in a prefetch/client buffer, not yet handed to application code.
- Inside a running callback executing business side effects.
- Inside a transacted session awaiting commit.
- Already processed with side effects committed, yet ACK was not sent or commit response was lost.
- Already ACKed on the broker, though the management snapshot hasn't updated yet.

You cannot lift an active "delivery lock" bound to a source broker connection/session and drop it onto the target broker as the same delivery attempt. During migration, either let those deliveries commit or perform a controlled rollback/session close so the source broker returns messages to redeliverable state. Only then should they be exported/transferred like normal backlog.

**Never take delivering counts on the source and add them to ready counts on the target without determining ACK status.** This is a common source of double-counting or lost messages at cutover.

## 5. ACKs, Transactions, and the In-Flight Window Before Cutover

### 5.1. Handling by Acknowledgment Mode

| Mode | ACK Boundary | Action Before Migration |
|---|---|---|
| `AUTO_ACKNOWLEDGE` | On synchronous `receive`, provider ACKs upon return; on listeners, ACKs per provider completion semantics | Stop producers, wait for active callbacks to finish, then cleanly close consumers and check delivering count |
| `CLIENT_ACKNOWLEDGE` | `Message.acknowledge()` can cumulatively ACK all received messages in the session | ACK only after side effects commit; for unACKed messages, stop consumers and let provider redeliver per verified semantics; never call rollback outside transacted sessions |
| `DUPS_OK_ACKNOWLEDGE` | ACKs may be delayed; duplicates are allowed | Include unACKed messages in inventory; downstream must be idempotent |
| `SESSION_TRANSACTED` | `Session.commit()` completes send/receive transactions; `rollback()` returns deliveries for redelivery | Commit completed work; roll back partial batches before stopping |

If the app uses a Spring listener container, the container owns the transaction. Never call `Session.commit()` from another thread or migration controller on a session managed by a listener. Stop the listener container via framework APIs, wait for active callbacks to complete, and then close connections.

### 5.2. Prefetch and Client Buffers

High Classic prefetch can drop ready queue counts even while consumers haven't finished processing. Artemis Core consumer windows can likewise buffer messages client-side. When planning cutover:

1. Stop producers from generating new messages.
2. Allow consumers to finish current callbacks within a bounded timeout.
3. Commit completed transactions.
4. Roll back incomplete transactions; close consumers/sessions in framework order.
5. Confirm `delivering/inflight` drops to 0 or document every remaining broker-held message.
6. Export the store only after cleanly stopping the source broker when tools require offline access.

Do not merely set concurrency to 0 and assume client buffers are empty. Track unACKed delivery counts and rollback outcomes.

### 5.3. The Uncertain Commit Window

If a consumer commits its DB update before the broker receives the ACK, the broker may redeliver. If a producer calls `commit()` and the connection drops right as the response returns, the client does not know whether the broker committed. Migration cannot infer commit outcomes from client exceptions alone.

Maintain a stable `eventId` and a downstream unique constraint/idempotency record. When retrying a batch with an uncertain outcome, resend with the same `eventId`; never mint a new ID for the same business event.

## 6. Classic → Artemis Mapping: Destinations and Durable Subscriptions

### 6.1. Queues, Topics, and Address Routing

Artemis uses addresses and queues with routing types:

| Classic Source | Artemis Target Model | Items to Check |
|---|---|---|
| JMS Queue `orders.in` | Address + **ANYCAST** queue | Queue name, routing, filters, consumers |
| JMS Topic `orders.events` | **MULTICAST** address | Each subscription has its own queue |
| Durable topic subscription | Queue bound to multicast address | Preserve `clientID`/name/selector and the right subscription's backlog |
| Classic Virtual Topic `VirtualTopic.Orders` | Multicast address + consumer queues | Map `Consumer.*` to FQQN |
| DLQ/expiry queue | Dedicated addresses/queues | Never mix into live business queues |

In Artemis, topic pub/sub uses a multicast address where each subscription gets its own queue. Point-to-point queues typically use anycast. Thus renaming destinations is not just swapping strings; you must create the right routing types and queue bindings.

Example configuration fragment for target Artemis queue and topic addresses:

~~~xml
<addresses>
    <address name="orders.pending">
        <anycast>
            <queue name="orders.pending"/>
        </anycast>
    </address>
    <address name="orders.events">
        <multicast/>
    </address>
</addresses>
~~~

This fragment belongs inside your existing `<addresses>` section. Durable topic queues are created/registered by subscriber identity and broker policy; do not invent internal queue names manually without checking management metadata.

### 6.2. Durable Subscriptions: Preserving Identity and Selectors

For each durable subscription, record verbatim:

- Topic name and `clientID`.
- Durable subscription name.
- Exact selector (including whitespace/data types if tooling stores them).
- `noLocal` if used by the application.
- Durable/shared subscription type and protocol/client API.
- Corresponding internal queue on the source broker and target queue on Artemis.
- Ready, delivering, and scheduled counts for the subscription.
- Corresponding expiry/redelivery/DLQ policies.

An active target consumer holding a durable subscription can lock the subscription identity or consume messages before reconciliation finishes. During import, provision target destinations/subscriptions while **keeping business consumers stopped** until data verification succeeds.

Never delete old durable subscriptions to "clean up the broker" before confirming backlog transfer and target subscriber operation. Unsubscribing usually destroys the subscription's queue and backlog.

### 6.3. Virtual Topics and FQQNs

Classic Virtual Topics typically use a topic like `VirtualTopic.Orders` and consumer queues like `Consumer.A.VirtualTopic.Orders`. Artemis can map consumer destinations to a Fully Qualified Queue Name (FQQN):

~~~xml
<!-- Acceptor fragment in ARTEMIS_INSTANCE/etc/broker.xml -->
<acceptor name="openwire">
    tcp://0.0.0.0:61616?protocols=OPENWIRE;virtualTopicConsumerWildcards=Consumer.*.%3E%3B2
</acceptor>
~~~

This mapping translates `Consumer.A.VirtualTopic.Orders` into the FQQN:

~~~text
VirtualTopic.Orders::Consumer.A.VirtualTopic.Orders
~~~

This example follows the default `Consumer.*.` convention; if your system uses custom prefixes/suffixes or wildcards, adjust the mapping and test with exact queue names. For virtual-topic consumer selectors, check `selectorAware` and Artemis queue filters. Do not apply virtual topic mappings to standard durable topic subscriptions; the two models use different identities and queues.

### 6.4. Message Attributes to Preserve or Map

| Attribute | Handling |
|---|---|
| Body/type | Preserve bytes/text/map; test `ObjectMessage` and custom serialization separately |
| Application properties | Copy supported properties, preserving data types |
| `JMSCorrelationID` | Preserve when used for request/reply or tracing |
| `JMSReplyTo` | Map to target destination; never blindly copy source destination object |
| `JMSType` | Preserve when used by applications |
| `JMSPriority` | Preserve or normalize per target policy |
| `JMSExpiration` | Compute remaining TTL; never resurrect already-expired messages |
| `JMSDeliveryMode` | Follow persistence transfer policy; log source mode if forcing persistent during transfer |
| `JMSMessageID` | Typically regenerated by target broker; reconcile via stable `eventId` |
| `JMSRedelivered` / delivery count | Cannot represent original delivery state on a fresh message; store source count in an audit property if needed |
| `JMSXGroupID` / sequence | Preserve when message grouping/ordering is used |

Do not copy all provider-specific headers/properties without inspection. Some properties are read-only or managed by the target broker. For `ObjectMessage`, verify identical classes/`serialVersionUID` and safe deserialization policies; consider migrating to schema-based payloads before migration.

## 7. Choosing Export/Import vs. Wire Transfer

### 7.1. Classic KahaDB/mKahaDB to Artemis

For Classic on KahaDB or mKahaDB, Apache ActiveMQ CLI Tools provides a utility to export the message store to the XML exchange format that Artemis can import. The tool supports destination filters and, from version 0.2.0 onward, virtual-topic consumer queue mapping. Match your tool version to your store backend and virtual topic conventions.

General offline workflow:

1. Freeze producers and resolve consumers/in-flight deliveries per section 5.
2. Cleanly stop the Classic broker; take an intact backup of the data directory before exporting.
3. Run the KahaDB exporter against **the stopped store copy**, selecting exact queues/subscriptions.
4. Save the XML export, checksums, logs, and destination mapping manifest.
5. Prepare target Artemis with pre-created addresses/queues, routing types, security, and policies.
6. Start Artemis; import XML into the running broker via CLI data import.
7. Reconcile counts and message IDs before enabling target consumers.

Example importing an XML file into Artemis:

~~~bash
cd /opt/artemis-instance
./bin/artemis data imp \
  --input /migration/classic-store-export.xml \
  --host artemis-target.internal \
  --port 61616 \
  --user migration-import \
  --verbose
~~~

The CLI prompts for a password if omitted from arguments. In production, prefer interactive prompts or environment secret injection; never write plaintext passwords into shell history or scripts. `artemis data imp` imports message data XML into a **running target broker**. `--transaction` wraps the entire import into a single final commit; use it only after testing on a comparable store size because huge transactions increase commit latency and resource usage.

`artemis data exp` exports message data from an **Artemis store** into exchange XML; it cannot read KahaDB natively. For Classic backends unsupported by the exporter or requiring custom selector/subscription handling, use a controlled wire transfer or a separately verified migration tool.

### 7.2. Verify Whether the Exporter Actually Covers Durable Subscriptions

Do not assume "export all queues" automatically exported every durable topic subscription. Verify the manifest and output for each subscription:

- Is the subscription represented as a queue in the export?
- Are selectors and destination mappings preserved?
- Which subscriber owns that backlog queue?
- Were non-matching messages filtered out as expected?
- Did virtual topic consumer queues keep their exact names/prefixes?
- Are standard durable subscriptions supported by your exporter version, or do they require dedicated handling?

Artemis documentation notes KahaDB exporter support for mapping **virtual topic consumer queues**. That is not a guarantee that every durable subscriber type, shared subscription, custom destination, or plugin maps automatically. For unverified subscription types, run a dedicated wire transfer stream.

### 7.3. Wire Transfer: Commit Ordering to Prevent Message Loss

A queue-transfer pump can use two transacted sessions: source receives in a transaction, target sends in a transaction. The safer order for at-least-once delivery is:

1. Receive from the source transaction.
2. Send copies into the target transaction.
3. Call `targetSession.commit()` so the target durably confirms the batch.
4. Only then call `sourceSession.commit()` to ACK the source.

If the target commit succeeds but the source commit fails or its response is lost, the source may redeliver and the target receives a duplicate. If you ACK source first and target send/commit fails, messages are lost. Never reverse commit order just to avoid duplicates; maintain a stable `eventId` and deduplicate on the consumer/target per business contract.

Having two transacted JMS sessions does not provide cross-broker exactly-once guarantees. Atomic two-resource commits require XA/a transaction manager and support from both providers; even with XA, you must test recovery logs and in-doubt transactions. For most migrations, at-least-once + idempotency is far easier to control.

## 8. Java/JMS Example: Migrating a Queue in Batches

Artemis supports OpenWire so ActiveMQ Classic JMS clients can connect directly to Artemis. Thus an example using `javax.jms` and the Classic client can consume from source Classic and send to target Artemis over OpenWire, provided acceptors/protocols and client versions are verified. The snippet below migrates **a single queue** and does not replace dedicated handling for durable topic subscriptions.

Artemis's default OpenWire acceptor typically listens on port 61616; if the target restricts protocols, confirm `OPENWIRE` is enabled:

~~~xml
<!-- Acceptor fragment in ARTEMIS_INSTANCE/etc/broker.xml -->
<acceptor name="openwire">
    tcp://0.0.0.0:61616?protocols=OPENWIRE
</acceptor>
~~~

### 8.1. Connection and Transaction Setup

Maven example using the ActiveMQ Classic client supporting `javax.jms`:

~~~xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>5.18.7</version>
</dependency>
~~~

Choose a client version compatible with your actual JDK and brokers. Supply URLs and credentials via environment variables/secret stores; never hardcode passwords.

~~~java
import javax.jms.*;
import org.apache.activemq.ActiveMQConnectionFactory;

String sourceUri = System.getenv("SOURCE_BROKER_URL");
String targetUri = System.getenv("TARGET_OPENWIRE_URL");

ConnectionFactory sourceFactory =
    new ActiveMQConnectionFactory(sourceUri);
ConnectionFactory targetFactory =
    new ActiveMQConnectionFactory(targetUri);

Connection sourceConnection = sourceFactory.createConnection(
    System.getenv("SOURCE_USER"), System.getenv("SOURCE_PASSWORD"));
Connection targetConnection = targetFactory.createConnection(
    System.getenv("TARGET_USER"), System.getenv("TARGET_PASSWORD"));

sourceConnection.start();
targetConnection.start();

Session sourceSession =
    sourceConnection.createSession(true, Session.SESSION_TRANSACTED);
Session targetSession =
    targetConnection.createSession(true, Session.SESSION_TRANSACTED);

Queue sourceQueue = sourceSession.createQueue("orders.pending");
Queue targetQueue = targetSession.createQueue("orders.pending");

MessageConsumer consumer = sourceSession.createConsumer(sourceQueue);
MessageProducer producer = targetSession.createProducer(targetQueue);
~~~

The target queue/address must be pre-created with **ANYCAST** routing before running the pump. Even if using Artemis auto-create, verify actual routing types and security policies; do not let a typo silently spin up a stray address.

### 8.2. Copying Body and Application Properties

Each provider can have proprietary headers. Broker-managed headers such as `JMSMessageID`, `JMSDestination`, `JMSRedelivered`, or delivery counts cannot simply be forced onto a new send. Create a new message for supported body types, copy allowlisted application properties, and let the target mint a new ID.

Helper example accepting only `TextMessage` and `BytesMessage`, halting the pump on other types instead of silently corrupting payloads:

~~~java
static Message copyBody(Message source, Session target)
        throws JMSException {

    if (source instanceof TextMessage) {
        return target.createTextMessage(
            ((TextMessage) source).getText());
    }

    if (source instanceof BytesMessage) {
        BytesMessage input = (BytesMessage) source;
        input.reset();

        BytesMessage output = target.createBytesMessage();
        byte[] buffer = new byte[8192];
        int read;

        while ((read = input.readBytes(buffer)) != -1) {
            output.writeBytes(buffer, 0, read);
        }
        return output;
    }

    throw new JMSException(
        "Unsupported body type; add an explicit codec before migration: "
        + source.getClass().getName());
}

static void copyProperties(Message source, Message target)
        throws JMSException {

    java.util.Enumeration<?> names = source.getPropertyNames();
    while (names.hasMoreElements()) {
        String name = (String) names.nextElement();

        // Target-broker delivery metadata must be generated fresh.
        if ("JMSXDeliveryCount".equals(name)
                || "JMSXUserID".equals(name)) {
            continue;
        }

        Object value = source.getObjectProperty(name);
        if (value instanceof String || value instanceof Boolean
                || value instanceof Byte || value instanceof Short
                || value instanceof Integer || value instanceof Long
                || value instanceof Float || value instanceof Double) {
            target.setObjectProperty(name, value);
        }
    }

    if (source.getJMSCorrelationID() != null) {
        target.setJMSCorrelationID(source.getJMSCorrelationID());
    }
    if (source.getJMSType() != null) {
        target.setJMSType(source.getJMSType());
    }
}
~~~

If your system uses `JMSXGroupID`/`JMSXGroupSeq`, `JMSReplyTo`, `MapMessage`, `ObjectMessage`, or custom headers, add explicit mapping and test with real consumers. `JMSReplyTo` must be mapped to the target queue/topic rather than copying the source destination object directly. For `ObjectMessage`, verify classpath, serialization compatibility, and deserialization allowlists.

### 8.3. Batch Transfer and TTL Preservation

The loop below illustrates committing target before source. `eventId` must be a stable application-generated property. Save `migrationSourceMessageId` for audit trails; it does not replace `eventId`.

~~~java
int batchSize = 100;
long migrated = 0;

while (true) {
    int inBatch = 0;

    while (inBatch < batchSize) {
        Message source = consumer.receive(500);
        if (source == null) {
            break;
        }

        String eventId = source.getStringProperty("eventId");
        if (eventId == null || eventId.isBlank()) {
            throw new JMSException(
                "Missing stable eventId; stop and define deduplication key");
        }

        long expiration = source.getJMSExpiration();
        long ttl = 0L;
        if (expiration > 0) {
            ttl = expiration - System.currentTimeMillis();
            if (ttl <= 0) {
                throw new JMSException(
                    "Expired source message requires explicit expiry handling: "
                    + eventId);
            }
        }

        Message copy = copyBody(source, targetSession);
        copyProperties(source, copy);
        if (source.getJMSMessageID() != null) {
            copy.setStringProperty("migrationSourceMessageId",
                source.getJMSMessageID());
        }
        copy.setStringProperty("migrationBatchEventId", eventId);
        copy.setIntProperty("migrationSourceDeliveryMode",
            source.getJMSDeliveryMode());

        // Persistent during transfer to protect target data.
        // Record source mode in a property for audit/reconciliation.
        producer.send(copy, DeliveryMode.PERSISTENT,
            source.getJMSPriority(), ttl);

        inBatch++;
    }

    if (inBatch == 0) {
        break;
    }

    targetSession.commit();  // Target must commit first.
    sourceSession.commit();  // Only then ACK source.
    migrated += inBatch;

    System.out.printf("Committed batch=%d total=%d%n",
        inBatch, migrated);
}
~~~

If TTL has already expired during migration, stop and route the message into an approved expiry/reconciliation workflow rather than reviving it with a fresh TTL. Even if the target sends persistently during migration to safeguard transit, `migrationSourceDeliveryMode` retains the original mode for audit. Whether to remain persistent post-cutover follows the application's delivery contract.

Production code must close consumer/session/connection in `finally`, persist per-batch checkpoints, record target-committed `eventId` sets, handle `JMSException` via controlled rollback, and halt on unknown commit outcomes. Never log full sensitive payloads.

### 8.4. Pump Duplicate Window

Suppose `targetSession.commit()` succeeds, yet the process crashes before `sourceSession.commit()`. Upon restart, the source redelivers the batch and the target receives a duplicate copy. This is expected at-least-once behavior, not a random broker bug.

How to handle it:

- Target/consumers record unique `eventId` or `(consumerName, eventId)` in the same transaction as business side effects.
- Batch checkpoints are marked complete only after both target commit and source commit are confirmed.
- If a source commit outcome is unknown, reconcile `eventId` sets across both brokers before deciding to replay or skip.
- If ordering by `aggregateId` is required, run a single pump per partition or preserve grouping/sequence checks on target consumers.

Do not scale up parallel pumps on the same queue unless FIFO is confirmed unnecessary; concurrent workers can invert commit order even when messages are received in order.

### 8.5. Batch Failure Rollback

Wrap the pump loop in the orchestrating method's `try/catch`. When receive/send fails before target commit is confirmed, roll back both sessions so the source returns deliveries and the target discards the uncommitted batch:

~~~java
catch (JMSException failure) {
    try {
        targetSession.rollback();
    } catch (JMSException rollbackTargetFailure) {
        failure.addSuppressed(rollbackTargetFailure);
    }

    try {
        sourceSession.rollback();
    } catch (JMSException rollbackSourceFailure) {
        failure.addSuppressed(rollbackSourceFailure);
    }

    throw failure;
}
~~~

If an error occurs **after target commit succeeded** but before source commit is confirmed, rolling back the source makes messages redeliverable while target rollback cannot undo an already-committed transaction. On restart, the pump may re-send messages already present on the target. Reconcile via `eventId` and idempotency records before resuming. If `targetSession.commit()` outcome is unknown due to connection loss during the response, mark the batch **in-doubt** and hold the checkpoint for reconciliation; never mark it failed and mint new `eventId`s.

## 9. Controlled-Stop Cutover Runbook

A safe cutover has **a single authoritative writer at any moment**. Never let producers write simultaneously to both brokers hoping backlogs converge; if dual-write is unavoidable, design a transactional outbox and reconciliation architecture explicitly.

### 9.1. Preparing the Target Before Cutover Day

- Create addresses/queues per mapping with exact `ANYCAST`/`MULTICAST` types and destination names.
- Create durable subscriptions/virtual-topic queues preserving selectors, client identities, and queue filters.
- Port security roles, users, TLS/acceptors, quotas, DLQ, expiry, redelivery, paging, max delivery attempts, and message expiry.
- Keep target consumers paused or revoke consume permissions until import/reconciliation completes.
- Verify target storage capacity for backlogs, large messages, scheduled messages, and DLQ retention.
- Rehearse on a production-sized snapshot copy; measure export, import, validation, and rollback durations.
- Prepare endpoint switches, DNS/config/secrets, firewall/ACLs, and source-fencing mechanisms.

### 9.2. Chronological Cutover Sequence

| Step | Action | Gate to Proceed |
|---|---|---|
| 1. Freeze ingress | Stop producers, schedulers, retry jobs, and publishing services | Producer count is 0; no outbox drain remaining |
| 2. Drain consumers | Let consumers finish active callbacks; commit succeeded transactions | No active business work in progress |
| 3. Resolve in-flight | Roll back partial batches, cleanly close sessions/connections | Delivering/inflight = 0 or exceptions explicitly logged |
| 4. Stop source | Cleanly stop source broker if exporting offline | Process stopped; store snapshot consistent |
| 5. Export/transfer | Run store exporter or wire pump per manifest | Export logs/checksums complete; source counts match manifest |
| 6. Import target | Import to target broker; keep business consumers stopped | Import exits cleanly; target queues/subscriptions exist |
| 7. Reconcile | Compare counts, IDs, headers, TTL, ordering, DLQ | Zero unexplained discrepancies |
| 8. Fence source | Block client reconnects, disable acceptors/credentials, or isolate network | No producer/consumer can mistakenly read/write old broker |
| 9. Switch endpoints | Point producers and consumers to target | Health checks, auth, send/receive smoke tests PASS |
| 10. Resume | Start producers/consumers per runbook | Backlog drains cleanly; no abnormal duplicates/loss |

Some systems start target consumers before producers to drain legacy backlogs before opening ingress; others start producers first to verify routing. Choose order by dependency, keeping the invariant that **two brokers never process the same logical subscription simultaneously**.

### 9.3. Watermarks When Producers Cannot Pause Long

If allowable downtime is shorter than export/import duration, use a two-phase approach:

1. Capture/export the initial backlog at watermark `W0`.
2. Switch producers to an outbox/checkpoint mechanism or bridge that precisely identifies messages after `W0`.
3. Transfer the snapshot backlog to the target.
4. Transfer the post-`W0` delta by sequence/`eventId`, ensuring zero gaps and proper deduplication.
5. Briefly pause ingress, lock final watermark `W1`, and transfer the remaining delta.
6. Reconcile source/target up to `W1` before fully opening traffic.

Only use this method when you have a **verifiable watermark** (sequence/offset/outbox ID) and dual-processing protection. Message timestamps are not safe watermarks under clock skew, delayed arrivals, or producer retries after snapshot time.

## 10. Migrating Durable Subscriptions Properly

### 10.1. Each Subscription Is an Independent Data Stream

Create an individual manifest per durable subscription:

~~~yaml
topic: orders.events
clientId: billing-v1
subscriptionName: billing-orders
selector: "eventType = 'OrderCreated'"
noLocal: false
sourceQueueOrSubscription: "<resolved-by-source-management>"
targetAddress: orders.events
targetQueueOrFqqn: "<resolved-on-artemis>"
readyCount: 120
deliveringCount: 0
scheduledCount: 0
~~~

Replace placeholders in the manifest with real queue/subscription names returned by the broker management API. Never guess internal queue names on Classic or Artemis based on another subscription.

### 10.2. Stopping and Migrating Each Subscription

1. Record `clientID`, subscription name, selector, topic, durable/shared type, and internal queue.
2. Stop the application subscriber on the source; wait for callbacks to finish.
3. Commit completed transactions; roll back partial ones; confirm zero active deliveries remain.
4. Run an exporter with tested mappings, or wire-consume that **exact subscription**.
5. Create/verify the target subscription with matching identity/selector; keep the target consumer stopped.
6. Load the backlog into the exact target subscription queue (FQQN/queue mapping) per manifest.
7. Compare counts and `eventId`s between source subscription and target queue.
8. After switching endpoints, enable only the target subscriber using the agreed identity.

Never read a durable backlog by temporarily subscribing to the shared topic and republishing each message to the target topic when multiple durable subscriptions exist. That can multiply every message into all subscriptions, even subscribers that never owned a copy on the source.

### 10.3. Virtual Topics Differ from Standard Durable Topic Subscriptions

Classic Virtual Topics typically create dedicated consumer queues named like `Consumer.A.VirtualTopic.Orders`. Each consumer queue holds a shared backlog for that queue's consumer group. On Artemis, that queue can be addressed by FQQN `VirtualTopic.Orders::Consumer.A.VirtualTopic.Orders`, and the OpenWire acceptor can map the convention via `virtualTopicConsumerWildcards`.

For standard JMS durable subscriptions, identity rests on `clientID + subscriptionName`; do not apply virtual-topic queue naming across every subscription. If using JMS 2 shared subscriptions, document shared/unshared semantics and test how Artemis creates queues. If an application changes `clientID` or subscription name post-migration, the broker may create a fresh subscription and old backlogs will not appear automatically.

### 10.4. Persistent and Non-Persistent Publications

Classic durable topic subscriptions retain **persistent** publications while a subscriber is offline. Non-persistent messages carry no guarantee of offline backlog retention. Therefore:

- Durable backlog inventories must separate delivery modes.
- Never infer subscriber expected counts solely from total producer send counts.
- If migration forces all transferred messages to persistent to protect transit, log the source mode for audit and align target contracts.
- Never "recover" lost pre-migration non-persistent publications by replaying from app logs unless business rules explicitly permit regenerating events.

## 11. Reconciliation: Proving All Data Arrived Intact

### 11.1. Cross-Checking per Destination and Subscription

| Check | Source | Target | Condition |
|---|---:|---:|---|
| Queue ready count | Snapshot/final export | Imported queue count | Any difference must be explained |
| Delivering count | Final source | Target before resume | Delivery locks do not cross brokers |
| Durable backlog | Each source subscription | Each target subscription queue | Compare per identity individually |
| Scheduled count | Source scheduled | Target scheduled/translated | No lost due times |
| DLQ/expiry count | Source DLQ/expiry | Target DLQ/expiry | Never mixed into live queues |
| Event ID set | Stable IDs | Stable IDs | Zero missing IDs; duplicates quantified |
| Payload checksum | Codec body hash | Codec body hash | Hashes match on samples or full set where feasible |

Never compare a topic's total publish count against the sum of all durable subscription queues and call that the original message count. One publication can spawn multiple logical copies across multiple durable subscriptions. Always compare **per individual queue/subscription**.

### 11.2. Checking Order and Deadlines

If business rules require per-`aggregateId` ordering, verify contiguous sequences per partition/key. Message priority, redelivery, and concurrent consumers can make observed order differ from publish order. Without application-assigned sequences, strict business ordering cannot be proved from `JMSMessageID` alone.

Verify:

- Expired messages were not resurrected by resetting TTL from zero.
- `JMSPriority`, group IDs, and group sequences are preserved per mapping.
- Scheduled/delayed messages were not prematurely converted to immediately ready.
- DLQs, expiry queues, and redelivery policies did not swap destinations.
- Bytes/text bodies, application properties, correlation IDs, and reply-to mappings match.
- `ObjectMessage`/custom codecs deserialize cleanly on target consumers.

### 11.3. Counters and Digests by eventId

When every message carries `eventId`, produce manifests sorted by destination and ID, then compare counts and digests. Pseudocode:

~~~text
for each logical stream:
    sourceIds = sorted(eventId from frozen source export)
    targetIds = sorted(eventId from target before consumers start)

    assert count(sourceIds) == count(targetIds)
    assert sourceIds == targetIds
    assert hash(sourceIds) == hash(targetIds)
~~~

If duplicates are an accepted result of at-least-once transfer, compare distinct ID sets and occurrence counts separately. Do not delete duplicates before saving the audit trail. If `eventId` is absent, compute checksums over `(destination, body hash, correlation, application properties)`, bearing in mind two distinct valid business messages can share identical payloads—so checksums do not replace unique business identities.

## 12. Rollback and Migration Abort Criteria

### 12.1. Before Opening Ingress on Target

If validation fails before producers/consumers shift to target:

1. Keep the source broker intact and fenced from new writes.
2. Stop target consumers and pumps.
3. Preserve logs, import manifests, counts, and transferred `eventId`s.
4. While the source still holds complete data, revert endpoints to source per cutover owner decision.
5. Reset/clean target only inside a migration environment confirmed free of business writes; never blindly purge destinations.
6. Investigate mappings, selectors, unsupported message types, or store exports before retrying.

### 12.2. After Target Has Received Business Writes

You cannot simply flip DNS back to the source. The target may have received new messages and consumers may have committed side effects, making the source stale. Rollback now becomes **a reverse migration**:

- Freeze ingress/consumers on the target.
- Lock final watermarks, `eventId`s, and unACKed transactions.
- Transfer new/pending messages from target back to source using the same at-least-once + dedup rules.
- Reconcile source/target and downstream side effects.
- Re-enable the source only after proving zero target consumers remain on the same logical stream.

Without a reverse-transfer plan and business idempotency, enforce a strict rollback window before cutover; once target receives new data, forward-fix may be safer than rollback.

### 12.3. Mandatory Stop-Cutover Conditions

- Source still has producers or consumers that cannot be fenced.
- Unexplained delivering/in-flight counts remain.
- Durable subscriptions lack clear identity or queue backlog mapping.
- Exporter omitted virtual topics/subscriptions or selector mappings.
- Unsupported message body types, or unexpected shifts in TTL/priority/scheduled delivery.
- Unexplained discrepancies in counts/`eventId` digests.
- Target disk capacity, security, or authorization is not ready.
- No handling plan for uncertain commit outcomes and duplicates.

## 13. Sample Migration Timeline for a Reference System

Suppose Classic has queue `orders.pending`, topic `orders.events`, three durable subscriptions Billing/Search/Audit, and DLQ `ActiveMQ.DLQ`. Target Artemis has configured addresses/queues.

| Phase | Tasks | Recorded Evidence |
|---|---|---|
| T-7 days | Inventory, rehearsal, destination mapping, message type tests | Manifest, export/import timings, checklist |
| T-1 day | Freeze configs, back up store, check disk and credentials | Backup IDs, checksums, broker versions |
| T0-30 min | Stop producers, drain consumers, roll back partial transactions | Producer=0, delivering=0, session statuses |
| T0 | Cleanly stop Classic; export KahaDB or start wire transfer | Export file/checksum, export logs |
| T+ | Import target; load each durable backlog into the right queue | Import logs, queue/subscription counts |
| T+ validation | Compare `eventId`s, payloads, TTL, priority, scheduled, DLQ | Reconciliation report |
| T+ cutover | Fence Classic, switch endpoints, start target consumers/producers | Connection audits, smoke tests |
| T+1 hour | Monitor redeliveries, duplicates, queue age, throughput | Metrics and incident logs |
| T+rollback window | Keep source snapshot read-only, do not purge | Owner sign-off |

### 13.1. Post-Cutover Smoke Tests

- Send a new event to the target queue; verify exactly one consumer processes it.
- Publish an event to the topic; verify each eligible durable subscription receives one copy.
- Disconnect one durable subscriber, publish a persistent event, reconnect it, and verify it receives the offline backlog.
- Send short-TTL and scheduled-delay messages; verify expiry/delivery timing.
- Roll back a transacted receive in a target lab; verify redelivery and delivery counts.
- Send a failing message past max delivery attempts; verify DLQ routing.
- Verify `eventId`, correlation, group ID, and payload codec on target consumers.

## 14. Pre-Sign-Off Checklist

### Data Inventory and Mapping

- [ ] Every queue/topic/virtual topic/DLQ/expiry destination has a manifest entry.
- [ ] Ready, delivering, scheduled, and in-flight counts recorded separately.
- [ ] Each durable subscription has its own `clientID`, name, selector, `noLocal`, type, and backlog.
- [ ] Target address/queue routing types (`ANYCAST`/`MULTICAST`) verified.
- [ ] Large messages, custom codecs, `ObjectMessage`, scheduled, and TTL tested separately.

### Cutover and Transactions

- [ ] Producer ingress frozen or tracked via reliable watermarks/deltas.
- [ ] Consumer callbacks drained; partial transacted batches rolled back.
- [ ] Delivering count equals 0 or exceptions tracked and resolved.
- [ ] Export run strictly against stopped broker/store snapshots when required by tools.
- [ ] Wire pump commits target before source and records checkpoints/`eventId`s.
- [ ] Source fenced before target takes full traffic.

### Reconciliation and Rollback

- [ ] Counts match per individual queue/subscription.
- [ ] `eventId` sets/digests, payloads, TTL, priority, and ordering verified.
- [ ] Duplicate window and downstream idempotency tested.
- [ ] DLQ/expiry/scheduled messages accounted for.
- [ ] Rollback/reverse-transfer plan ready for post-write target state.
- [ ] Source snapshot kept read-only through rollback window; never purged prior to sign-off.

## 15. Self-Check Questions

1. Why can't you copy a KahaDB journal directly into an Artemis journal?
2. Why can three durable subscriptions on the same topic hold three different backlogs?
3. Why is browsing a topic insufficient to prove durable subscription backlogs migrated?
4. How can a large prefetch reduce queue ready counts even though the application hasn't finished processing?
5. If target commit succeeds while source commit fails, what risk arises?
6. Why shouldn't `JMSMessageID` serve as a cross-broker idempotency key?
7. Why must `clientID`, subscription name, and selector be preserved?
8. Why can republishing each durable subscription's backlog onto a multicast topic create duplicates?
9. If producers cannot stop, what must watermarks rely on?
10. Once the target has accepted business writes, why can't you just point DNS back to the source?
11. How should messages that expire during migration be handled?
12. What proves a safe cutover: total queue count or per-logical-stream reconciliation?

**Answer Hints:** (1) Store formats/paging differ; (2) each subscriber holds copies based on subscription time, selectors, and ACKs; (3) topics aren't browsed like queues—check subscription queues; (4) dispatch/prefetch pulls messages into client buffers; (5) source redelivery creates target duplicates; (6) target may mint new IDs; (7) brokers use them to identify durable subscriptions; (8) multicast copies messages to all active subscriptions; (9) stable sequences/outboxes/offsets; (10) target already holds new messages and side effects; (11) preserve remaining TTL or route to expiry workflows; (12) reconciling counts, IDs, payloads, and states per queue/subscription.

## 16. Official Documentation

- [Apache ActiveMQ Artemis — Message Store Migration](https://artemis.apache.org/components/artemis/migration-documentation/message-store.html): KahaDB/mKahaDB export, XML exchange, and virtual-topic consumer mapping.
- [Apache ActiveMQ Artemis — Data Tools](https://artemis.apache.org/components/artemis/documentation/latest/data-tools.html): `artemis data exp`, `artemis data imp`, import flags, and live-broker notes.
- [Apache ActiveMQ Artemis — OpenWire](https://artemis.apache.org/components/artemis/documentation/latest/openwire.html): Classic JMS clients connecting to Artemis, acceptors, and virtual topic consumer mapping.
- [Apache ActiveMQ Artemis — Key Differences](https://artemis.apache.org/components/artemis/migration-documentation/key-differences.html): KahaDB vs. Artemis journal, paging, and address/routing model.
- [Apache ActiveMQ Artemis — Virtual Topics](https://artemis.apache.org/components/artemis/migration-documentation/VirtualTopics.html): FQQN and virtual-topic consumer queue mapping.
- [ActiveMQ Classic — Durable Queues and Topics](https://activemq.apache.org/components/classic/documentation/how-do-durable-queues-and-topics-work): durable queues, durable topics, `clientID`, and subscription names.
- [ActiveMQ Classic — Durable Topic Subscription Persistence](https://activemq.apache.org/components/classic/documentation/why-do-i-not-receive-messages-on-my-durable-topic-subscription): persistent delivery mode for offline subscribers.
- [Apache ActiveMQ CLI Tools](https://github.com/apache/activemq-cli-tools): utility exporting KahaDB/mKahaDB into Artemis XML format.

**Conclusion:** Reliable backlog migration must preserve **message ownership, ACK/transaction boundaries, and individual durable subscription backlogs**. Freeze ingress, resolve in-flight deliveries, export/import or wire-transfer by manifest, keep stable `eventId`s, reconcile each logical stream, and fence the old broker before opening the target. Embrace at-least-once delivery with verified idempotency; never treat two independent JMS transactions as cross-broker exactly-once.
