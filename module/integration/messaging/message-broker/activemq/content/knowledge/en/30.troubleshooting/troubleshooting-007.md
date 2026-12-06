# Missing or Expired Messages Due to Delivery Mode, Subscriptions, or DROP Policies

> **Chapter:** Troubleshooting  
> **Scope:** Apache ActiveMQ Classic and Artemis in Java/JMS; investigating messages not reaching consumers, disappearing after restarts, not routing due to subscriptions, discarded by resource policies, or expiring before dispatch.  
> **Goal:** Trace a logical event from producer to broker, queue/subscription, and consumer; distinguish non-persistent delivery, non-durable topic subscriptions, selectors/no-route, TTL expiration, and DROP policies; conclude using event IDs and broker state.

## 1. "Producer Sent Successfully, Consumer Sees Nothing" Does Not Prove the Broker Lost Messages

Common causes:

- Producer sent **NON_PERSISTENT**; the broker does not guarantee message survival across crashes/restarts.
- Producer sent to a topic, yet the subscriber is **non-durable** or offline; topics do not retain copies for non-existent subscribers.
- Durable subscription was created with a different **clientID**, subscription name, or selector than before.
- Artemis topic address lacks a matching multicast queue/subscription; the message has no target queue to route to.
- Queue/address has **purge-on-no-consumers**, auto-delete, or a lifecycle policy clearing data when consumers disconnect.
- Message exceeded **JMSExpiration**; the broker dropped it or moved it to an expiry destination.
- Artemis address is full and **address-full-policy=DROP**, **page-full-policy=DROP**, or **disk-full-policy=DROP** is active.
- Classic producer flow control, async sends, or store/memory/temp usage caused the producer to block, time out, or miss confirmations the application assumed existed.
- Message still exists, yet selectors, **noLocal**, acknowledgments, transactions, or destination names prevent the consumer from receiving it.

Investigate sequentially:

```mermaid
flowchart TD
    P["Producer creates message"] --> S["send() / commit()"]
    S --> A{"Did broker receive and confirm?"}
    A -->|"Unclear / exception"| U["Check timeouts, async sends,<br/>transaction outcome"]
    A -->|"Confirmed"| R["Broker routes to destination"]
    R --> Q{"Matching queue/subscription exists?"}
    Q -->|"No"| N["No route / topic has no subscriber"]
    Q -->|"Yes"| D{"Persistent message + durable queue/subscription?"}
    D -->|"No"| V["Exists only while runtime/subscription active"]
    D -->|"Yes"| X{"TTL valid and not DROP?"}
    X -->|"No"| E["Expiry / DROP / policy discarded"]
    X -->|"Yes"| C["Consumer, selector, ack/transaction"]
    C --> F{"Committed/acked?"}
    F -->|"Yes"| DONE["Message processed/removed from queue"]
    F -->|"No"| RETRY["Pending / delivering / redelivery"]
```

A single `send()` call is not proof a consumer processed it. Even no exception on the producer does not prove the message routed to the **intended subscription**, has not expired, and remains in the queue.

## 2. Collect Evidence Before Changing Configuration

Pick one representative message and gather fields across producer, broker, and consumer:

| Field | Source | Question to answer |
|---|---|---|
| **eventId** | Application property | Which logical event is under investigation? |
| **JMSMessageID** | JMS provider after send | Which send attempt ID did the provider assign? |
| **JMSCorrelationID** | JMS header | Which request/workflow does the message belong to? |
| Destination | Producer and broker | Was it sent to the right queue/topic/address? |
| **JMSDeliveryMode** | Producer/consumer | Persistent or non-persistent? |
| **JMSExpiration** | JMS header | Is the message still valid at investigation time? |
| **JMSRedelivered**, **JMSXDeliveryCount** | Consumer/provider | Were there prior deliveries or rollbacks? |
| Client ID + subscription name | Subscriber | Is it attached to the right durable subscription? |
| Selector, **noLocal** | Consumer config | Does the message pass the filter criteria? |
| Send/commit result | Producer | Did send commit or is outcome UNKNOWN? |
| Queue depth, delivering, expiry/DLQ counts | Broker | Is it pending, in-flight, expired, or routed elsewhere? |

**Use `eventId` as the business reconciliation key.** `JMSMessageID` can change when producers resend or bridges/redrives create new messages. Do not search solely by message ID and conclude the event was never sent.

### 2.1. Pinpoint the exact broker, client, and protocol

Record broker/product/version, client artifact/version, JMS namespace (`javax.jms` vs. `jakarta.jms`), protocol, destination type, routing type, persistence store, delivery mode, TTL, transaction mode, async-send options, and subscription identity. Never apply Classic configurations to Artemis simply because both expose JMS APIs.

## 3. Delivery Mode: Persistent vs. Non-Persistent

JMS defines two delivery modes:

| Delivery mode | Meaning | Across broker restart/crash |
|---|---|---|
| **PERSISTENT** | Provider must store the message durably per broker/store semantics | Recoverable if destination/store and broker persistence are sound and send/transaction was confirmed |
| **NON_PERSISTENT** | Provider is not required to store durably | No guarantee messages survive broker failure/restart |

JMS producers default to `PERSISTENT` unless overridden. However, delivery mode can be changed at the producer level or per send call:

```java
producer.setDeliveryMode(jakarta.jms.DeliveryMode.NON_PERSISTENT);

// Override per message:
producer.send(
    message,
    jakarta.jms.DeliveryMode.NON_PERSISTENT,
    jakarta.jms.Message.DEFAULT_PRIORITY,
    0L
);
```

If producers or frameworks configure this elsewhere, read `message.getJMSDeliveryMode()` on a consumer or message browser to confirm the effective mode rather than assuming from method names or defaults.

### 3.1. Persistent still requires durable destinations and a broker store

To expect survival across restarts, verify all of the following together:

1. Producer sends `PERSISTENT`.
2. Target queue is durable, or topic has an existing durable subscription.
3. Broker persistence/store is enabled and healthy.
4. Producer transaction committed if using a transacted `Session`.
5. Broker processed the send under the confirmation semantics the app relies on.
6. Message has not expired, been purged, dropped, ACKed, or deleted by an administrator.

`PERSISTENT` cannot turn a non-durable topic subscription into a durable subscription. Nor does it auto-create queues/subscriptions to hold copies for future subscribers.

### 3.2. Persistent producer with explicit commit

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

public final class ReliablePublisher {

    public static void publish(
            ConnectionFactory factory,
            String eventId,
            String payload) throws Exception {

        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("orders.commands");
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                    TextMessage message = session.createTextMessage(payload);
                    message.setStringProperty("eventId", eventId);
                    message.setStringProperty("eventType", "OrderCreated");

                    producer.send(message);
                    session.commit();
                } catch (Exception failure) {
                    try {
                        session.rollback();
                    } catch (Exception rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                    throw failure;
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

If `commit` throws due to a dropped connection, the outcome may be **UNKNOWN**: the broker may have committed while confirmation never returned to the producer. Retrying the same logical event must preserve `eventId`, and consumers must be idempotent. Do not generate a new `eventId` per retry and count them as distinct events.

### 3.3. Classic: async sends can deprive producers of feedback

ActiveMQ Classic often sends non-persistent messages asynchronously. Producers can return without waiting for per-message broker acknowledgments; when resource limits are exceeded, the producer might not receive an immediate error. Classic provides `ProducerWindowSize` or `alwaysSyncSend` to control async producer feedback.

For persistent messages, synchronous sends usually wait for broker acknowledgments, yet `useAsyncSend` can alter this behavior. When investigating:

- Check whether the connection factory sets `useAsyncSend`.
- Check `ProducerWindowSize` or `alwaysSyncSend` if feedback is needed.
- Correlate send return timestamps with broker logs/store/queue state.
- Confirm whether the producer transaction committed or rolled back.
- Classify send timeouts as FAILED or UNKNOWN; never assume timeout guarantees not-sent.

### 3.4. Artemis: durable messages and durable queues

Artemis maps a JMS Queue to an address with an Anycast queue. For durable recovery, both the message must be durable/persistent and the queue must be durable. If the queue is configured with `durable="false"`, persistent delivery mode cannot make the queue durable.

```xml
<addresses>
    <address name="orders.commands">
        <anycast>
            <queue name="orders.commands" durable="true"/>
        </anycast>
    </address>
</addresses>
```

This is a `broker.xml` fragment; merge into the existing `addresses` section. Verify actual queue settings via the management API, since auto-create or deployment descriptors may create queues with unexpected attributes.

## 4. Topic Subscriptions: Persistent Messages Cannot Save Non-Durable Subscribers

### 4.1. Queues and Topics have different retention rules

| Model | When consumer is offline | Who receives the message? |
|---|---|---|
| Durable Queue | Messages stay pending in durable queue if persistent and unexpired | Next eligible consumer |
| Non-durable Topic subscription | Retains no copy while subscriber is inactive | Only subscribers active at publish time |
| Durable Topic subscription | Retains a copy per subscription while offline, if message is persistent | Exact subscription identity upon reconnect |
| Artemis Topic address with no subscription queue | No multicast queue to route to | Messages may be dropped due to no route |

With Topics, every subscription gets its own logical copy. Three durable subscribers require the broker to retain messages for each subscription until each processes/ACKs or expires.

### 4.2. Classic durable topic subscriptions need stable client ID and subscription name

In JMS, a durable subscription is identified by the pair of Connection `clientID` and subscription name. Upon application restart, it must reconnect with both exact values to reattach to the same subscription. Changing either can create a brand-new subscription showing an empty queue while old messages remain stranded on the original subscription.

The subscription must exist before publishers emit messages that must be retained. Newly created durable subscriptions do not retroactively receive topic messages published before they existed.

JMS 2.0 example:

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.MessageConsumer;
import jakarta.jms.Session;
import jakarta.jms.Topic;

public final class DurableTopicReader {

    public static void start(ConnectionFactory factory) throws Exception {
        Connection connection = factory.createConnection();
        try {
            connection.setClientID("billing-projection-v1");

            Session session = connection.createSession(
                false, Session.AUTO_ACKNOWLEDGE);
            Topic topic = session.createTopic("orders.events");
            MessageConsumer consumer =
                session.createDurableConsumer(topic, "billing-projection");

            connection.start();
            jakarta.jms.Message message = consumer.receive(5_000L);
            if (message != null) {
                System.out.println(message.getJMSMessageID());
            }
            consumer.close();
            session.close();
            // close() detaches consumer while retaining durable subscription.
            // Call unsubscribe only when intentionally deleting backlog/subscription.
            connection.close();
        } catch (Exception failure) {
            try {
                connection.close();
            } catch (Exception closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }
}
```

In real applications, listener containers manage lifecycle and reconnects. When deleting a durable subscription, `unsubscribe` deletes broker state held for that subscription; never invoke it during routine shutdown if offline messages must be retained.

### 4.3. Messages sent to durable subscribers must be persistent

```java
Topic topic = session.createTopic("orders.events");
MessageProducer producer = session.createProducer(topic);
producer.setDeliveryMode(DeliveryMode.PERSISTENT);

TextMessage event = session.createTextMessage("{\"orderId\":\"ORD-42\"}");
event.setStringProperty("eventId", "order-created:ORD-42:v1");
producer.send(event);
```

If subscribers go offline and the publisher sends `NON_PERSISTENT`, do not expect the broker to retain copies for delivery upon reconnect.

### 4.4. Artemis: every subscription is a multicast queue

Artemis maps a JMS Topic to an address of the same name; each subscription is represented by a multicast queue bound to that address. Subscription queue names derive from durability, client ID, and subscription name.

- Durable subscription queue + persistent message: broker has storage to retain messages for offline subscribers.
- Non-durable subscriptions typically use temporary queues deleted when the subscription closes.
- If the address has no bound queues, messages sent to the topic address have no route and may be dropped.
- Multiple durable subscribers receive separate copies rather than competing for a single copy like consumers on one queue.

```xml
<addresses>
    <address name="orders.events">
        <multicast>
            <queue name="orders-events-billing" durable="true"/>
        </multicast>
    </address>
</addresses>
```

This is a statically configured multicast queue; when using JMS durable subscriptions, prefer creating/reattaching via the JMS API so the broker manages identity by client ID and subscription name. Never pick an arbitrary queue name and assume JMS clients will automatically treat it as their durable subscription.

### 4.5. `purge-on-no-consumers` can delete messages when the last consumer disconnects

Artemis supports `purge-on-no-consumers` on queues. When set to `true`, the queue is purged when the last consumer detaches and accepts no new messages until a new consumer attaches. This suits queues simulating non-durable subscriptions, yet causes backlog loss if mistakenly applied to queues needing offline retention.

```xml
<addresses>
    <address name="orders.events.ephemeral">
        <multicast>
            <queue name="orders-events-live-only"
                   durable="true"
                   purge-on-no-consumers="true"/>
        </multicast>
    </address>
</addresses>
```

Inspect effective configuration and default overrides (`default-purge-on-no-consumers`) in `address-settings`. Do not enable this on durable business subscriptions/queues when messages must persist without active consumers.

### 4.6. Classic can auto-delete inactive durable subscribers if configured

Classic supports `offlineDurableSubscriberTimeout` and `offlineDurableSubscriberTaskSchedule`. If operations configures a positive timeout, the broker can delete durable subscriptions offline longer than that duration; the default `-1` disables automatic deletion.

```xml
<broker brokerName="classic-prod"
        offlineDurableSubscriberTimeout="86400000"
        offlineDurableSubscriberTaskSchedule="3600000">
    <!-- persistenceAdapter, transportConnectors, destinationPolicy... -->
</broker>
```

If messages disappear only for subscribers offline for extended periods, inspect these two attributes, the durable subscribers management view, and broker logs. Do not confuse subscriber cleanup with persistence store data loss.

### 4.7. Selectors and `noLocal` can also make messages vanish from a subscriber

JMS selectors deliver only messages whose properties match the predicate:

```java
MessageConsumer consumer =
    session.createDurableConsumer(
        topic,
        "billing-projection",
        "eventType = 'InvoiceCreated'",
        false
    );
```

If the producer sends `eventType="OrderCreated"`, this subscriber does not receive it. With durable subscriptions, non-matching messages do not stay queued waiting for a different selector. Classic also treats changing a durable subscription's selector as changing the subscription; verify identity/selector upon reconnect.

The `noLocal=true` parameter prevents a subscriber from receiving messages published on the same connection per JMS semantics. When investigating, compare selectors, `noLocal`, producer connection, and application properties—not just queue depth.

## 5. Artemis DROP Policies: Distinguish Three Different Limits

### 5.1. `address-full-policy`

When an address reaches `max-size-bytes` or `max-size-messages`:

| Policy | Behavior | Producer observes |
|---|---|---|
| PAGE | Pages additional messages to disk | Sends may continue; backlog uses paging store |
| DROP | Silently discards new messages when address is full | May receive no exception |
| FAIL | Drops messages and signals an error | Producer receives an exception |
| BLOCK | Blocks producer until capacity opens | `send()` may wait |

`PAGE` is Artemis's common default. Simply seeing queue depth stop growing does not prove `DROP`; inspect page files, address size, and effective address settings.

```xml
<address-settings>
    <address-setting match="orders.#">
        <max-size-bytes>104857600</max-size-bytes>
        <address-full-policy>DROP</address-full-policy>
    </address-setting>
</address-settings>
```

This configuration can cause messages to vanish without producer errors. In production, use it only if the business contract tolerates message loss with clear metrics/alerts. For reliable commands/events, consider `BLOCK`, `FAIL`, or `PAGE` according to capacity and flow-control design.

### 5.2. `page-full-policy` when paging reaches its page limit

`PAGE` moves backlog to disk, yet if `page-limit-bytes` or `page-limit-messages` is set, paging also has a ceiling. Since Artemis 2.28.0, `page-full-policy` determines what happens when the page limit is hit; valid values are `DROP` or `FAIL`.

```xml
<address-settings>
    <address-setting match="orders.#">
        <max-size-bytes>104857600</max-size-bytes>
        <address-full-policy>PAGE</address-full-policy>
        <page-size-bytes>10485760</page-size-bytes>
        <page-limit-bytes>1073741824</page-limit-bytes>
        <page-full-policy>DROP</page-full-policy>
    </address-setting>
</address-settings>
```

Here, the address begins paging above the memory threshold; once the page limit is reached, new messages can be silently dropped. If your broker version predates 2.28.0, verify option support before deploying.

### 5.3. `disk-full-policy` is a disk usage limit

`disk-full-policy` can be `BLOCK`, `FAIL`, or `DROP`, depending on address settings and disk monitoring. It handles the broker hitting its configured disk usage threshold and is distinct from `address-full-policy`.

```xml
<address-settings>
    <address-setting match="orders.#">
        <disk-full-policy>BLOCK</disk-full-policy>
    </address-setting>
</address-settings>
```

Check `max-disk-usage`/`min-disk-free` thresholds, filesystem free space, paging directory, and journal directory. If the filesystem truly runs out of space, the broker can suffer persistence errors or shut down protectively; never treat `BLOCK` as a substitute for capacity planning.

### 5.4. Address full from a slow queue is not the same as disk full

- `max-size-bytes` is an address limit that can trigger `PAGE`, `DROP`, `FAIL`, or `BLOCK`.
- `page-limit-bytes` caps how much data may be paged; `page-full-policy` governs behavior at that limit.
- `disk-full-policy` triggers when the broker reaches its disk usage threshold.
- `global-max-size`/`global-max-messages` can affect multiple addresses simultaneously.
- Slow consumers can force an address into paging even while plenty of disk space remains.

Identify which exact limit fired before changing policies. Simply raising `max-size-bytes` while disk is nearly full can turn a backlog into disk exhaustion.

## 6. Classic: Producer Flow Control Is Not Artemis DROP

ActiveMQ Classic uses **Producer Flow Control**. When destination memory limits or broker temp/store usage limits are exceeded, the broker normally throttles producers by withholding send/producer ACKs or throwing a `JMSException` depending on configuration.

- `producerFlowControl=true` is the common default throttling mechanism.
- `sendFailIfNoSpace=true` can make sends fail with `ResourceAllocationException`.
- `sendFailIfNoSpaceAfterTimeout` allows waiting briefly before throwing an exception.
- `producerFlowControl=false` alters throttling behavior; do not disable it merely to prevent producer blocking.
- Async non-persistent sends may not await broker acknowledgments; use `ProducerWindowSize` or `alwaysSyncSend` when applications need feedback.

```xml
<systemUsage>
    <systemUsage sendFailIfNoSpaceAfterTimeout="3000">
        <memoryUsage>
            <memoryUsage limit="20 mb"/>
        </memoryUsage>
        <storeUsage>
            <storeUsage limit="100 gb"/>
        </storeUsage>
        <tempUsage>
            <tempUsage limit="10 gb"/>
        </tempUsage>
    </systemUsage>
</systemUsage>
```

This is a `systemUsage` fragment for `activemq.xml`; values are illustrative. When Classic runs out of resources, producers block or receive exceptions—do not assume Classic silently drops messages like Artemis `address-full-policy=DROP`.

### 6.1. A blocked producer can be mistaken for lost messages

If `send()` has not returned, the message may be waiting on broker capacity. Inspect thread dumps, producer flow-control logs, store/memory/temp usage, and destination policies before retrying with a new event ID.

If a send times out or the connection drops, the outcome may be UNKNOWN. Retries must preserve `eventId` and be idempotent; otherwise, the first send may have been accepted before the response was lost.

## 7. TTL and Expiry: Messages May Expire Before Consumers Read Them

JMS producers specify TTL in milliseconds. The provider converts TTL into an absolute `JMSExpiration` timestamp; TTL `0` means no expiration per the JMS API.

```java
long ttlMs = 60_000L;

producer.send(
    message,
    jakarta.jms.DeliveryMode.PERSISTENT,
    jakarta.jms.Message.DEFAULT_PRIORITY,
    ttlMs
);

long expiration = message.getJMSExpiration();
System.out.println("JMSExpiration=" + expiration);
```

Do not call `Message.setJMSExpiration()` to override provider-managed headers. Read `getJMSExpiration()` after sending or from browsed/consumed messages depending on provider.

### 7.1. Producer and broker clocks must stay synchronized

`JMSExpiration` is a timestamp computed at send time. If the producer's clock runs ahead of the broker, messages may expire prematurely; if behind, messages may live longer than expected. Synchronize UTC clocks across producers, brokers, and consumers; log `publishedAt`, `JMSExpiration`, and `receivedAt` to compute message age.

### 7.2. Artemis: without an expiry address, expired messages are discarded

Artemis can route expired messages to an `expiry-address`. If no expiry address is configured (or left unset), expired messages are removed from the queue and dropped.

```xml
<address-settings>
    <address-setting match="orders.#">
        <expiry-address>ExpiryOrders</expiry-address>
        <auto-create-expiry-resources>false</auto-create-expiry-resources>
    </address-setting>
</address-settings>

<addresses>
    <address name="ExpiryOrders">
        <anycast>
            <queue name="ExpiryOrders" durable="true"/>
        </anycast>
    </address>
</addresses>
```

Provision expiry addresses/queues and ACLs before enabling TTL on producers. When `auto-create-expiry-resources=false`, resources must already exist as configured. Monitor the expiry queue; messages moved here no longer reside in the original queue.

### 7.3. Classic: expired messages do not go to the poison DLQ by default

Classic has a `processExpired` policy on its dead-letter strategy. Unless expired-message handling is enabled, expired messages may be discarded rather than placed in the DLQ. Thus, an empty DLQ does not prove no messages expired.

Separate two questions during investigation:

1. Did the message fail consumer processing past the retry limit?
2. Did the message exceed its TTL before dispatch?

DLQs handle poison/undeliverable messages; expiry destinations/policies handle expired messages.

## 8. Distinguish No-Route, DROP, Expiry, and ACK via Broker State

Use management/JMX/APIs matching your exact version to read state:

| State | Signal | How to verify |
|---|---|---|
| Message not yet confirmed by broker | Producer timeout, exception, async send | Producer logs, send/commit outcome, broker ingress logs |
| Message routed to queue | Queue message count rises or message is browsable | Queue management/browse |
| Message paging | Page files/address paging state grows | Paging directory, address metrics |
| Message DROPped | Ingress/send may show no exception while queue stops growing at limit | Effective DROP settings, limit metrics/logs |
| Message expired | `JMSExpiration` in the past, expiry counter/queue grows | Expiry destination and broker expiry metrics |
| Topic lacks subscribers | Artemis address has no multicast queue; Classic lacks matching durable/active subscriber | Subscription topology, `clientID`/`subscriptionName` |
| Message filtered out by subscriber selector | Properties do not match selector | Consumer selector and message properties |
| Message ACKed/committed | Queue depth drops, consumer succeeds | Consumer logs, transaction outcome, business DB |
| Message still in-flight | Delivering count rises, consumer has not ACKed | Consumer connection/session and transaction state |
| Message moved to DLQ | Source drops, dead-letter destination rises | DLQ browse and original destination metadata |

Do not assume every broker exposes a single counter named `droppedMessages`. If no dedicated counter exists, combine broker logs, effective configuration, queue/address counts, and producer confirmations to draw conclusions.

### 8.1. Artemis no-route can drop messages even when the address exists

A JMS Topic maps to an address + multicast queues. If address `orders.events` exists without any bound subscription queues, messages have no target queue and may be dropped.

You can configure `send-to-dla-on-no-route` to send unroutable messages to a dead-letter address; this option differs from `address-full-policy`:

```xml
<address-settings>
    <address-setting match="orders.#">
        <send-to-dla-on-no-route>true</send-to-dla-on-no-route>
        <dead-letter-address>UnroutedMessages</dead-letter-address>
    </address-setting>
</address-settings>
```

Use this when you need to preserve evidence of unrouted messages; provision the DLA queue and prevent loops. Never use DLA as a substitute for durable subscriptions: messages move into an investigation queue rather than creating per-offline-subscriber copies.

## 9. Runbook to Investigate a Specific Event

### Step 1 — Determine producer outcome

- Find `eventId`, destination, delivery mode, and TTL.
- Confirm whether `send()` returned or threw an exception/timeout.
- If using a transacted `Session`, confirm `commit()` completed.
- If using async send, note whether the producer waited for broker confirmation.
- If outcome is UNKNOWN, keep the same `eventId` for retries and check for duplicates before creating a new event.

### Step 2 — Check destination and subscriptions

- For Queues: verify exact queue name, durable flag, and routing type.
- For Topics: confirm subscription existed **before publish time**.
- For durable topics: confirm `clientID`, subscription name, selector, and durable identity match prior runs.
- For Artemis: inspect multicast subscription queues and `purge-on-no-consumers`.
- For Classic: inspect durable subscriber inventory and offline subscriber timeout.
- Check selectors, `noLocal`, consumer count, and destination auto-delete.

### Step 3 — Check persistence and resource policies

- Is the message `PERSISTENT` or `NON_PERSISTENT`?
- Is broker persistence/store enabled and healthy?
- What are Artemis `address-full-policy`, `page-full-policy`, and `disk-full-policy`?
- Were `max-size-bytes`, `page-limit-bytes`, global limits, or disk free space hit?
- Are Classic `producerFlowControl`, `systemUsage`, `memoryUsage`, `storeUsage`, or `tempUsage` throttling producers?
- Did any broker restart/crash occur near the send timestamp?

### Step 4 — Check expiry and dead-letter paths

- Read `JMSExpiration` and compare against the broker clock.
- Check Artemis `expiry-address` or Classic `processExpired`.
- Browse expiry queues and DLQs.
- Check scheduled delivery: is the message waiting for its delivery due time?
- Check whether redelivery/poison policies moved the message out of the source queue.

### Step 5 — Reconcile consumer and business state

- Did the consumer receive it? Log `JMSMessageID`, `eventId`, delivery count.
- Did the transaction commit/ACK? Were exceptions swallowed causing premature container commits?
- Does the DB show the corresponding business effect?
- If the message redelivered, did consumer idempotency preserve a single side effect?
- If the message sits in an expiry/DLQ/no-route queue, determine whether redrive is permitted or quarantine is required.

## 10. Test Suite to Reproduce Causes of Missing Messages

Run on an isolated staging broker using dedicated destinations/event IDs per test. Never intentionally set DROP, purge, or artificial disk limits in production.

### Test A — Persistent and non-persistent across broker restart

1. Send one persistent message and one non-persistent message to a durable queue.
2. Confirm queue depth and `JMSDeliveryMode`.
3. Stop the broker per the failure test scenario and restart on the same store.
4. Browse/consume the queue after restart.
5. Compare surviving event IDs.

**PASS:** persistent message recovers per store/destination contract; non-persistent message is not assumed to survive restart. Record provider/version and send confirmations.

### Test B — Offline durable Topic subscriber

1. Create a durable subscription with `clientID=billing-projection-v1`, name `billing-projection`.
2. Disconnect the subscriber while keeping the durable subscription.
3. Publish persistent messages to the topic.
4. Reconnect with the exact client ID/name and consume.
5. Reconcile every event ID.

**PASS:** subscriber receives persistent messages published while offline, provided TTL has not expired and the subscription was not unsubscribed/cleaned up.

### Test C — Offline non-durable Topic subscriber

1. Create a non-durable consumer and receive one message while active.
2. Disconnect the consumer.
3. Publish messages with no active subscribers.
4. Connect a new non-durable consumer.
5. Inspect messages published during the offline window.

**PASS:** the new consumer receives no backlog from its offline window. This is pub/sub semantics, not broker storage corruption.

### Test D — Wrong client ID or subscription name

1. Create durable subscription `clientID=A`, name `billing-v1`.
2. Disconnect, publish persistent messages.
3. Reconnect with `clientID=B` or name `billing-v2`.
4. Observe the new subscription lacks the old backlog.
5. Reconnect with the original identity and reconcile.

**PASS:** durable subscriptions have specific identities; changing ID/name does not adopt the prior subscription's backlog.

### Test E — Selectors and `noLocal`

1. Create a durable subscriber with selector `eventType = 'InvoiceCreated'`.
2. Publish `OrderCreated`, then `InvoiceCreated`.
3. Verify the subscriber receives only matching messages.
4. Test `noLocal=true` with a publisher on the same connection.
5. Verify excluded messages are explained by filtering rather than labeled broker loss.

**PASS:** selectors/`noLocal` explain why messages do not appear on a specific subscriber.

### Test F — Artemis `purge-on-no-consumers`

1. Provision a test multicast queue with `purge-on-no-consumers=true`.
2. Attach a consumer, send messages, and inspect the queue.
3. Detach the last consumer.
4. Reattach a consumer and browse the queue.
5. Compare with a queue without purge enabled.

**PASS:** clearly observe the queue purging when the last consumer detaches; never apply this setting to queues needing offline backlog retention.

### Test G — Artemis `address-full-policy`

1. Stop consumers so the address builds backlog.
2. Configure small `max-size-bytes` in staging and `address-full-policy=DROP`.
3. Send messages with sequential event IDs until the limit is reached.
4. Check producer outcome, queue count, address size, and broker logs.
5. Repeat with `FAIL`, `BLOCK`, and `PAGE` in separate runs.

**PASS:** distinguish silent drop, exceptions, producer blocking, and paging. Never use "producer threw no error" as the sole criterion.

### Test H — Artemis `page-full-policy` and disk policies

1. Use an Artemis version supporting `page-limit-bytes`/`page-full-policy` (2.28.0 or newer).
2. Configure `PAGE` address with a small page limit and `page-full-policy=DROP`.
3. Send messages until the page limit is reached.
4. Confirm messages past the limit follow the page-full policy.
5. Test `disk-full-policy` separately in an environment with a safely constrained disk quota.

**PASS:** do not confuse address memory thresholds, page limits, and filesystem disk thresholds.

### Test I — TTL and expiry routing

1. Send a persistent message with a 2-second TTL.
2. Keep consumers detached until the message expires.
3. On Artemis, configure `expiry-address` and target queue; on Classic, verify `processExpired`.
4. Browse source and expiry destinations after the tolerance window.
5. Compare `JMSExpiration`, broker clock, and event IDs.

**PASS:** expired messages are accounted for via expiry policy rather than confused with DLQ or DROP.

### Test J — Classic flow control and async producers

1. In staging, configure small `systemUsage` and `producerFlowControl=true`.
2. Stop consumers and send persistent messages to hit resource limits.
3. Observe producer blocking or `ResourceAllocationException` per configuration.
4. Test a non-persistent async producer; compare `ProducerWindowSize`/`alwaysSyncSend`.
5. Restore limits and verify the producer resumes sending.

**PASS:** understand how blocked/unconfirmed producers differ from silent broker DROP.

### Test results table

| Case | Delivery mode | Destination/subscription | Policy | Broker state | Event IDs | Result |
|---|---|---|---|---|---|---|
| A | Persistent / Non-persistent | Durable queue | Restart | Store recovered | | |
| B | Persistent | Durable topic | Subscriber offline | Subscription retained | | |
| C | Persistent | Non-durable topic | Subscriber offline | No offline queue | | |
| D | Persistent | Durable topic | Client ID/name changed | Different subscription | | |
| E | Persistent | Durable topic | Selector/noLocal | Filtered | | |
| F | Persistent | Multicast queue | Purge on no consumers | Queue purged | | |
| G | Persistent | Artemis address | address-full DROP | Address full | | |
| H | Persistent | Artemis paging | page-full DROP | Page limit reached | | |
| I | Persistent | Queue/address | TTL + expiry | Expired | | |
| J | Persistent/Non-persistent | Classic destination | Producer flow control | Resource limit | | |

## 11. Common Symptoms and Remediation Directions

| Symptom | Likely cause | Evidence to look for |
|---|---|---|
| Messages lost after broker restart | Non-persistent delivery or non-durable queue/store | `JMSDeliveryMode`, queue durability, persistence store |
| Durable topic subscriber misses messages sent while offline | Producer sent non-persistent or durable identity mismatch | Delivery mode, client ID, subscription name |
| New topic subscriber sees no old messages | Non-durable subscription or durable subscription created after publish time | Subscription inventory and creation timestamps |
| Durable subscription backlog vanishes after long outage | Classic offline durable subscriber timeout/cleanup or unsubscribe | Broker config, management view, audit |
| Artemis topic published yet no subscriber receives | No multicast subscription queue/no route | Address bindings, queue count, `send-to-dla-on-no-route` |
| Artemis queue empties when consumers disconnect | `purge-on-no-consumers=true` or queue auto-delete lifecycle | Queue attributes and address settings |
| Producer sees no errors yet queue stays flat | Artemis DROP policy or async send without confirmation | Effective DROP settings, producer send mode, broker metrics |
| Producer hangs while sending | Classic flow control or Artemis BLOCK/backpressure | Thread dumps, resource usage, producer ACKs, broker logs |
| Producer gets `ResourceAllocationException` | Classic `sendFailIfNoSpace` or provider resource limit | `systemUsage`, destination policy, exception cause |
| One durable subscriber misses messages while another receives them | Different selectors or different durable identities | Selector expressions, `clientID`/`subscriptionName` |
| Messages vanish after some time | TTL/`JMSExpiration` or expiry policy | `JMSExpiration`, clock sync, expiry queue |
| DLQ empty despite expired messages | Expired messages not configured to route to DLQ | Classic `processExpired`, Artemis `expiry-address` |
| Messages stay pending yet consumer receives nothing | Selector, `noLocal`, consumer disconnected, or destination mismatch | Queue browse, consumer count, selector |
| Queue depth drops yet business action incomplete | Consumer ACKed/committed before side effect or swallowed business error | Transaction boundaries, application audit |
| Only part of a batch lost when address full | Limit hit mid-batch, DROP/FAIL policy, or async send | Per-event IDs, address size, send confirmations |
| Messages missing from source queue | May have been ACKed, dead-lettered, expired, diverted, or bridged | DLQ/expiry/target queues, audit, broker topology |

## 12. Preventive Measures and Production Checklist

### Producer

- [ ] Explicitly select `PERSISTENT` for commands/events requiring durable storage.
- [ ] Assign stable `eventId` and persist to an outbox before publishing when delivery guarantees are needed.
- [ ] Set TTL from business deadlines; never set short TTLs just to "keep queues tidy."
- [ ] Know whether `send()` receives synchronous confirmation or is async; classify UNKNOWN outcomes.
- [ ] Use explicit transaction commits; never log "published" prior to commit.
- [ ] Never retry with a new event ID when the prior send outcome is unknown.

### Queue/Topic/Subscription

- [ ] Queues retaining offline backlog must be durable and receive persistent messages.
- [ ] Topics requiring offline subscribers must use durable subscriptions.
- [ ] Keep `clientID` and subscription name stable; enforce clear unsubscribe/retention workflows.
- [ ] Review selectors/`noLocal` as part of the routing contract.
- [ ] Artemis topic addresses must have matching multicast queues; avoid unrouted addresses.
- [ ] Never enable `purge-on-no-consumers` on queues retaining backlog.
- [ ] Classic durable subscriber timeouts must be set intentionally with alerts prior to cleanup.

### Broker/resource policies

- [ ] Set Artemis `address-full-policy` explicitly per business semantics; avoid `DROP` for reliable commands/events.
- [ ] When using `PAGE`, monitor page limits and `page-full-policy`.
- [ ] Alert on disk usage policy and filesystem free space well before critical thresholds.
- [ ] Provision and monitor expiry addresses/queues; distinguish expiry from DLQ.
- [ ] Measure Classic `producerFlowControl`, memory/store/temp usage, and async sends.
- [ ] Alert on blocked producers, resource allocation exceptions, address full, paging, disk usage, and dropped/expired messages.
- [ ] Test restarts, offline subscribers, DROP, TTL, and broker failovers in staging.

### Consumer and business layer

- [ ] Consumer logs `eventId`, destination, delivery mode, expiration, and delivery attempt.
- [ ] Consumer ACKs/commits only after durable business side effects succeed.
- [ ] Database enforces unique constraints/inbox tables to handle duplicates idempotently.
- [ ] DLQs and expiry queues have owners, retention, access controls, and redrive procedures.
- [ ] Never delete durable subscriptions or purge queues via unapproved operational actions.
- [ ] Reconcile broker queue state with outbox/DB during incidents.

## 13. Official References

1. [ActiveMQ Classic — Persistent and Non-persistent Delivery](https://activemq.apache.org/components/classic/documentation/what-is-the-difference-between-persistent-and-non-persistent-delivery): delivery mode semantics and survival across broker restarts.
2. [ActiveMQ Classic — Durable Queues and Topics](https://activemq.apache.org/components/classic/documentation/how-do-durable-queues-and-topics-work): durable topic identity, client ID, subscription name, and offline subscribers.
3. [ActiveMQ Classic — Producer Flow Control](https://activemq.apache.org/components/classic/documentation/producer-flow-control): memory/store/temp limits, producer blocking, async sends, and exceptions.
4. [ActiveMQ Classic — Manage Durable Subscribers](https://activemq.apache.org/components/classic/documentation/manage-durable-subscribers): offline durable subscriber timeouts and expiry handling.
5. [ActiveMQ Artemis — Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html): address-full, disk-full, expiry, no-route, and queue lifecycle settings.
6. [ActiveMQ Artemis — Paging](https://artemis.apache.org/components/artemis/documentation/latest/paging.html): PAGE/DROP/FAIL/BLOCK, page limits, and page-full policy.
7. [ActiveMQ Artemis — JMS/Core Mapping](https://artemis.apache.org/components/artemis/documentation/latest/jms-core-mapping.html): Topic → address/multicast queues; Queue → address/anycast queue.
8. [ActiveMQ Artemis — Message Expiry](https://artemis.apache.org/components/artemis/documentation/latest/message-expiry.html): TTL, expiry address, and expired message handling.
9. [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/3.1/): delivery modes, destinations, durable subscriptions, selectors, headers, and transaction semantics.

> **Takeaway:** When a message fails to reach a consumer, prove step-by-step that **the producer sent/committed**, **the broker routed it**, **the queue/subscription existed**, **delivery mode and durability matched**, **TTL remained valid**, and **no DROP/purge/filter policy intervened**. `PERSISTENT` cannot save a non-durable topic subscription; durable subscriptions cannot keep non-persistent messages across restarts; Artemis `DROP` can silently discard messages when address/page/disk limits are reached. Only after reconciling event IDs, broker state, and consumer transactions can you determine where the message was truly lost.
